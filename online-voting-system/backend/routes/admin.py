"""Admin & Election Trustee Routes: Phase 1 (Setup & Eligibility) and Phase 5 (Threshold Tally)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.config import DATA_DIR, settings
from backend.crypto.auth_crypto import encrypt_profile_field, hash_national_id
from backend.crypto.paillier import (
    KeyShare,
    PaillierPublicKey,
    paillier_add_many,
    paillier_decrypt,
    reconstruct_private_key,
)
from backend.db import (
    ElectionState,
    EligibleVoterRecord,
    EncryptedBallotRecord,
    IdentityAuditLog,
    TrusteeShareSubmission,
    VoterProfile,
    db_manager,
)
from backend.schemas import (
    CreateElectionRequest,
    TallyRequest,
    TrusteeShareRequest,
    UploadEligibilityRequest,
)
from backend.services.election_service import (
    append_blockchain_block,
    audit_election_integrity,
    create_new_election,
    mask_id,
)
from backend.crypto.paillier import PaillierPrivateKey, split_private_key

router = APIRouter(prefix="/api/admin", tags=["Admin & Trustees"])


def require_admin(x_admin_key: Optional[str] = Header(default=None)):
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Key header",
        )


@router.post("/eligibility/upload", dependencies=[Depends(require_admin)])
def upload_eligible_voters(
    req: UploadEligibilityRequest,
    identity_db: Session = Depends(db_manager.get_identity_session),
):
    """Phase 1: Election authority uploads eligible voters (hashed IDs + encrypted metadata)."""
    added = 0
    skipped = 0
    for v in req.voters:
        id_hash = hash_national_id(v.national_id, settings.id_pepper)
        exists = identity_db.query(EligibleVoterRecord).filter_by(national_id_hash=id_hash).first()
        if exists:
            skipped += 1
            continue
        identity_db.add(
            EligibleVoterRecord(
                id_type=v.id_type,
                national_id_hash=id_hash,
                masked_id=mask_id(v.national_id),
                encrypted_metadata=encrypt_profile_field(
                    json.dumps({"full_name": v.full_name, "constituency": v.constituency}),
                    settings.profile_enc_key,
                ),
                is_registered=False,
            )
        )
        added += 1

    identity_db.add(
        IdentityAuditLog(
            event_type="ELIGIBILITY_UPLOAD",
            actor="admin",
            details_json=json.dumps({"added": added, "skipped": skipped}),
        )
    )
    identity_db.commit()
    return {"added": added, "skipped": skipped}


@router.post("/elections", dependencies=[Depends(require_admin)])
def create_election(
    req: CreateElectionRequest,
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 1: Create a new election, generate Paillier + BlindSig keys & Shamir trustee shares."""
    try:
        return create_new_election(
            ballot_db=ballot_db,
            election_id=req.election_id,
            title=req.title,
            description=req.description,
            candidates=[c.model_dump() for c in req.candidates],
            threshold=req.threshold,
            total_trustees=req.total_trustees,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/elections/{election_id}/close", dependencies=[Depends(require_admin)])
def close_election(
    election_id: str,
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 5: Close polls on the smart contract ledger before threshold decryption."""
    election = ballot_db.query(ElectionState).filter_by(election_id=election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    if election.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Election is already {election.status}")

    election.status = "CLOSED"
    election.closed_at = datetime.now(timezone.utc)
    tx = {
        "type": "CLOSE_POLLS",
        "election_id": election_id,
        "timestamp": election.closed_at.isoformat(),
    }
    blk = append_blockchain_block(ballot_db, election, [tx])
    ballot_db.commit()
    return {
        "election_id": election_id,
        "status": election.status,
        "block_index": blk.block_index,
        "block_hash": blk.block_hash,
    }


@router.post("/elections/submit-key-share", dependencies=[Depends(require_admin)])
def submit_trustee_key_share(
    req: TrusteeShareRequest,
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 5: A trustee submits their Shamir key share for threshold decryption."""
    election = ballot_db.query(ElectionState).filter_by(election_id=req.election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    if election.status == "OPEN":
        raise HTTPException(status_code=400, detail="Close polls before submitting decryption shares")

    try:
        share = KeyShare.from_dict(req.share)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Malformed key share: {exc}") from exc

    existing = (
        ballot_db.query(TrusteeShareSubmission)
        .filter_by(election_id=req.election_id, trustee_index=share.index)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Trustee #{share.index} already submitted a share")

    ballot_db.add(
        TrusteeShareSubmission(
            election_id=req.election_id,
            trustee_index=share.index,
            share_json=json.dumps(share.to_dict()),
        )
    )
    ballot_db.commit()

    count = (
        ballot_db.query(TrusteeShareSubmission)
        .filter_by(election_id=req.election_id)
        .count()
    )
    return {
        "election_id": req.election_id,
        "trustee_index": share.index,
        "shares_collected": count,
        "threshold_required": election.threshold,
        "ready_to_tally": count >= election.threshold,
    }


@router.post("/elections/tally", dependencies=[Depends(require_admin)])
def run_homomorphic_tally(
    req: TallyRequest,
    identity_db: Session = Depends(db_manager.get_identity_session),
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 5: Homomorphically sum encrypted ballots, threshold-decrypt only the sums, and audit."""
    election = ballot_db.query(ElectionState).filter_by(election_id=req.election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    if election.status == "OPEN":
        raise HTTPException(status_code=400, detail="Polls must be closed before tallying")

    submissions = (
        ballot_db.query(TrusteeShareSubmission)
        .filter_by(election_id=req.election_id)
        .all()
    )
    if len(submissions) < election.threshold:
        raise HTTPException(
            status_code=400,
            detail=f"Threshold not met: {len(submissions)}/{election.threshold} trustee shares collected",
        )

    pub = PaillierPublicKey.from_dict(json.loads(election.paillier_pub_json))
    shares = [KeyShare.from_dict(json.loads(s.share_json)) for s in submissions]
    try:
        priv = reconstruct_private_key(pub, shares)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    candidates = json.loads(election.candidates_json)
    ballots = (
        ballot_db.query(EncryptedBallotRecord)
        .filter_by(election_id=req.election_id)
        .all()
    )

    # Homomorphically multiply encrypted vote ciphertexts per candidate slot
    # Never decrypt individual ballots!
    results = []
    encrypted_sums = []
    for cand_idx, cand in enumerate(candidates):
        col_ciphertexts = [int(json.loads(b.ciphertexts_json)[cand_idx]) for b in ballots]
        agg_cipher = paillier_add_many(pub, col_ciphertexts)
        votes = paillier_decrypt(pub, priv, agg_cipher)
        encrypted_sums.append(str(agg_cipher))
        results.append({
            "candidate_id": cand["id"],
            "name": cand["name"],
            "party": cand.get("party", ""),
            "votes": votes,
        })

    # Discard reconstructed private key immediately after loop
    del priv

    audit = audit_election_integrity(identity_db, ballot_db, req.election_id)
    tally_payload = {
        "election_id": req.election_id,
        "total_ballots_tallied": len(ballots),
        "candidates": results,
        "homomorphic_encrypted_sums": encrypted_sums,
        "audit": audit,
        "tallied_at": datetime.now(timezone.utc).isoformat(),
    }

    election.status = "TALLIED"
    election.tally_result_json = json.dumps(tally_payload)
    tx = {
        "type": "RECORD_TALLY",
        "election_id": req.election_id,
        "results": results,
        "reconciliation_matched": audit["reconciliation_matched"],
        "timestamp": tally_payload["tallied_at"],
    }
    blk = append_blockchain_block(ballot_db, election, [tx])
    ballot_db.commit()

    tally_payload["tally_block_hash"] = blk.block_hash
    tally_payload["tally_block_index"] = blk.block_index
    return tally_payload


@router.get("/stats/{election_id}", dependencies=[Depends(require_admin)])
def get_admin_stats(
    election_id: str,
    identity_db: Session = Depends(db_manager.get_identity_session),
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Inspect identity vs ballot reconciliation stats without exposing voter-to-ballot links."""
    election = ballot_db.query(ElectionState).filter_by(election_id=election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    return audit_election_integrity(identity_db, ballot_db, election_id)


@router.get("/eligible-preview", dependencies=[Depends(require_admin)])
def list_eligible_preview(
    identity_db: Session = Depends(db_manager.get_identity_session),
):
    """List masked eligible voter records and registration status."""
    rows = identity_db.query(EligibleVoterRecord).order_by(EligibleVoterRecord.id.asc()).all()
    return {
        "eligible": [
            {
                "id": r.id,
                "id_type": r.id_type,
                "masked_id": r.masked_id,
                "is_registered": r.is_registered,
            }
            for r in rows
        ]
    }


@router.get("/demo-shares/{election_id}", dependencies=[Depends(require_admin)])
def get_demo_trustee_shares(election_id: str):
    """Demo-only helper to load seeded GEN-2026 trustee shares when OVS_EXPOSE_DEMO_OTP=true."""
    if not settings.expose_demo_otp:
        raise HTTPException(status_code=403, detail="Demo trustee vault disabled in production mode")
    vault_path = DATA_DIR / "demo_trustee_shares.json"
    if not vault_path.exists():
        raise HTTPException(status_code=404, detail="No demo trustee shares stored")
    data = json.loads(vault_path.read_text(encoding="utf-8"))
    if election_id not in data:
        raise HTTPException(status_code=404, detail="Demo shares not available for this election")
    return {"election_id": election_id, "trustee_shares": data[election_id]}

