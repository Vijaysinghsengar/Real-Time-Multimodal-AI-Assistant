"""Decoupled Ballot Box, Receipt Verification, and Public Blockchain Audit Routes (Phases 4 & 5)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.crypto.blind_signature import BlindSigPublicKey, verify_blind_signature
from backend.crypto.blockchain import get_merkle_proof, sha256_hex, verify_merkle_proof
from backend.crypto.paillier import PaillierPublicKey, verify_encrypted_ballot
from backend.db import (
    BlockchainBlockRecord,
    ElectionState,
    EncryptedBallotRecord,
    SpentTokenNullifier,
    TrusteeShareSubmission,
    db_manager,
)
from backend.schemas import CastBallotRequest
from backend.services.election_service import (
    append_blockchain_block,
    audit_election_integrity,
    get_election_chain_dicts,
)

router = APIRouter(prefix="/api/ballots", tags=["Anonymous Ballots & Public Ledger"])


@router.get("/elections")
def list_elections(ballot_db: Session = Depends(db_manager.get_ballot_session)):
    """Public list of elections and their cryptographic public parameters."""
    elections = ballot_db.query(ElectionState).order_by(ElectionState.created_at.desc()).all()
    items = []
    for e in elections:
        ballot_count = ballot_db.query(EncryptedBallotRecord).filter_by(election_id=e.election_id).count()
        shares_count = ballot_db.query(TrusteeShareSubmission).filter_by(election_id=e.election_id).count()
        items.append({
            "election_id": e.election_id,
            "title": e.title,
            "description": e.description,
            "status": e.status,
            "candidates": json.loads(e.candidates_json),
            "paillier_public_key": json.loads(e.paillier_pub_json),
            "blind_signature_public_key": json.loads(e.blind_sig_pub_json),
            "threshold": e.threshold,
            "total_trustees": e.total_trustees,
            "shares_collected": shares_count,
            "total_ballots_cast": ballot_count,
            "tally_result": json.loads(e.tally_result_json) if e.tally_result_json else None,
        })
    return {"elections": items}


@router.get("/elections/{election_id}")
def get_election(election_id: str, ballot_db: Session = Depends(db_manager.get_ballot_session)):
    e = ballot_db.query(ElectionState).filter_by(election_id=election_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Election not found")
    ballot_count = ballot_db.query(EncryptedBallotRecord).filter_by(election_id=e.election_id).count()
    shares_count = ballot_db.query(TrusteeShareSubmission).filter_by(election_id=e.election_id).count()
    return {
        "election_id": e.election_id,
        "title": e.title,
        "description": e.description,
        "status": e.status,
        "candidates": json.loads(e.candidates_json),
        "paillier_public_key": json.loads(e.paillier_pub_json),
        "blind_signature_public_key": json.loads(e.blind_sig_pub_json),
        "threshold": e.threshold,
        "total_trustees": e.total_trustees,
        "shares_collected": shares_count,
        "total_ballots_cast": ballot_count,
        "tally_result": json.loads(e.tally_result_json) if e.tally_result_json else None,
    }


@router.post("/cast")
def cast_anonymous_ballot(
    req: CastBallotRequest,
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 4: Cast an encrypted, zero-knowledge-proven ballot using an unblinded anonymous token.

    This endpoint receives NO voter identity or JWT. It verifies:
    1. Election is OPEN.
    2. Chaum RSA blind signature is valid for `anonymous_token`.
    3. `anonymous_token` has never been spent before (nullifier uniqueness).
    4. All Paillier ciphertexts satisfy 0/1 binary ZKPs and Sum-to-1 ZKP.
    5. Appends ballot to the immutable SHA-256 blockchain and returns a receipt + Merkle proof.
    """
    election = ballot_db.query(ElectionState).filter_by(election_id=req.election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    if election.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Election is {election.status}; polls are closed")

    # 1. Verify unblinded Chaum signature
    blind_pub = BlindSigPublicKey.from_dict(json.loads(election.blind_sig_pub_json))
    if not verify_blind_signature(blind_pub, req.anonymous_token, req.unblinded_signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid anonymous ballot token signature",
        )

    # 2. Verify Zero-Knowledge Proofs on client-encrypted ballot
    paillier_pub = PaillierPublicKey.from_dict(json.loads(election.paillier_pub_json))
    candidates = json.loads(election.candidates_json)
    ballot_payload = {
        "ciphertexts": req.ciphertexts,
        "binary_proofs": req.binary_proofs,
        "sum_proof": req.sum_proof,
    }
    zkp_ok, zkp_msg = verify_encrypted_ballot(paillier_pub, ballot_payload, len(candidates))
    if not zkp_ok:
        raise HTTPException(status_code=400, detail=f"Ballot ZKP verification failed: {zkp_msg}")

    # 3. Record token nullifier atomically to prevent double-spending the anonymous token
    token_hash = sha256_hex(f"{req.election_id}|{req.anonymous_token}")
    ballot_db.add(SpentTokenNullifier(token_hash=token_hash, election_id=req.election_id))
    try:
        ballot_db.flush()
    except IntegrityError as exc:
        ballot_db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Anonymous ballot token has already been spent",
        ) from exc

    cast_ts = datetime.now(timezone.utc).isoformat()
    tx_body = {
        "type": "CAST_BALLOT",
        "election_id": req.election_id,
        "token_nullifier": token_hash,
        "ciphertexts": req.ciphertexts,
        "zkp": {
            "binary_proofs": req.binary_proofs,
            "sum_proof": req.sum_proof,
        },
        "timestamp": cast_ts,
    }

    blk = append_blockchain_block(ballot_db, election, [tx_body])
    txs = json.loads(blk.transactions_json)
    tx_index = 0
    receipt_hash = txs[tx_index]["tx_hash"]

    ballot_db.add(
        EncryptedBallotRecord(
            election_id=req.election_id,
            receipt_hash=receipt_hash,
            blind_token_hash=token_hash,
            ciphertexts_json=json.dumps(req.ciphertexts),
            zkp_json=json.dumps(tx_body["zkp"]),
            block_index=blk.block_index,
            tx_index=tx_index,
        )
    )
    ballot_db.commit()

    tx_hashes = [t["tx_hash"] for t in txs]
    merkle_proof = get_merkle_proof(tx_hashes, tx_index)

    return {
        "receipt_hash": receipt_hash,
        "election_id": req.election_id,
        "block_index": blk.block_index,
        "block_hash": blk.block_hash,
        "merkle_root": blk.merkle_root,
        "merkle_proof": merkle_proof,
        "cast_at": cast_ts,
        "zkp_verified": True,
    }


@router.get("/verify/{receipt_hash}")
def verify_ballot_receipt(
    receipt_hash: str,
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Publicly verify that a voter's receipt hash is anchored in the immutable Merkle ledger."""
    record = ballot_db.query(EncryptedBallotRecord).filter_by(receipt_hash=receipt_hash).first()
    if not record:
        raise HTTPException(status_code=404, detail="Receipt hash not found in ballot box")

    blk = (
        ballot_db.query(BlockchainBlockRecord)
        .filter_by(election_id=record.election_id, block_index=record.block_index)
        .first()
    )
    if not blk:
        raise HTTPException(status_code=500, detail="Associated blockchain block missing")

    txs = json.loads(blk.transactions_json)
    tx_hashes = [t["tx_hash"] for t in txs]
    proof = get_merkle_proof(tx_hashes, record.tx_index)
    included = verify_merkle_proof(receipt_hash, proof, blk.merkle_root)

    return {
        "receipt_hash": receipt_hash,
        "election_id": record.election_id,
        "included_in_ledger": included,
        "block_index": blk.block_index,
        "block_hash": blk.block_hash,
        "merkle_root": blk.merkle_root,
        "merkle_proof": proof,
        "cast_at": record.cast_at.isoformat(),
        "note": "Receipt confirms ballot inclusion without revealing candidate choice.",
    }


@router.get("/ledger/{election_id}")
def get_blockchain_ledger(
    election_id: str,
    identity_db: Session = Depends(db_manager.get_identity_session),
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Public Blockchain Explorer & End-to-End Audit Dashboard data."""
    election = ballot_db.query(ElectionState).filter_by(election_id=election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")

    chain = get_election_chain_dicts(ballot_db, election_id)
    audit = audit_election_integrity(identity_db, ballot_db, election_id)
    return {
        "election_id": election_id,
        "audit": audit,
        "blocks": chain,
    }
