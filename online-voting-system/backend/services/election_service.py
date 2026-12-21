"""Election lifecycle, blockchain appending, and audit helpers."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.config import DATA_DIR, settings
from backend.crypto.auth_crypto import encrypt_profile_field, hash_national_id
from backend.crypto.blind_signature import generate_blind_sig_keypair
from backend.crypto.blockchain import (
    compute_tx_hash,
    create_block,
    verify_chain,
)
from backend.crypto.paillier import (
    PaillierPublicKey,
    generate_paillier_keypair,
    split_private_key,
)
from backend.db import (
    BlockchainBlockRecord,
    ElectionState,
    EligibleVoterRecord,
    EncryptedBallotRecord,
    VoterProfile,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def mask_id(raw_id: str) -> str:
    cleaned = raw_id.strip()
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return "*" * (len(cleaned) - 4) + cleaned[-4:]


def append_blockchain_block(
    ballot_db: Session,
    election: ElectionState,
    transactions: List[Dict[str, Any]],
) -> BlockchainBlockRecord:
    """Append an immutable block to the election's SHA-256 blockchain ledger."""
    existing_blocks = (
        ballot_db.query(BlockchainBlockRecord)
        .filter(BlockchainBlockRecord.election_id == election.election_id)
        .order_by(BlockchainBlockRecord.block_index.asc())
        .all()
    )
    if existing_blocks:
        last = existing_blocks[-1]
        next_index = last.block_index + 1
        prev_hash = last.block_hash
    else:
        next_index = 0
        prev_hash = "0" * 64

    stamped_txs: List[Dict[str, Any]] = []
    for tx in transactions:
        body = {k: v for k, v in tx.items() if k != "tx_hash"}
        tx_hash = compute_tx_hash(body)
        stamped = {**body, "tx_hash": tx_hash}
        stamped_txs.append(stamped)

    ballot_count = (
        ballot_db.query(EncryptedBallotRecord)
        .filter(EncryptedBallotRecord.election_id == election.election_id)
        .count()
    )
    contract_state = {
        "election_id": election.election_id,
        "status": election.status,
        "ballot_count": ballot_count,
    }
    block = create_block(
        index=next_index,
        timestamp=_now_iso(),
        prev_hash=prev_hash,
        transactions=stamped_txs,
        contract_state=contract_state,
    )
    record = BlockchainBlockRecord(
        block_index=block.index,
        election_id=election.election_id,
        timestamp=block.timestamp,
        prev_hash=block.prev_hash,
        merkle_root=block.merkle_root,
        contract_state_hash=block.contract_state_hash,
        block_hash=block.block_hash,
        transactions_json=json.dumps(block.transactions),
    )
    ballot_db.add(record)
    ballot_db.flush()
    return record


def get_election_chain_dicts(ballot_db: Session, election_id: str) -> List[Dict[str, Any]]:
    records = (
        ballot_db.query(BlockchainBlockRecord)
        .filter(BlockchainBlockRecord.election_id == election_id)
        .order_by(BlockchainBlockRecord.block_index.asc())
        .all()
    )
    return [
        {
            "index": r.block_index,
            "timestamp": r.timestamp,
            "prev_hash": r.prev_hash,
            "merkle_root": r.merkle_root,
            "contract_state_hash": r.contract_state_hash,
            "block_hash": r.block_hash,
            "transactions": json.loads(r.transactions_json),
        }
        for r in records
    ]


def create_new_election(
    ballot_db: Session,
    election_id: str,
    title: str,
    description: str,
    candidates: List[Dict[str, str]],
    threshold: int = 2,
    total_trustees: int = 3,
) -> Dict[str, Any]:
    """Initialize an election, cryptographic keys, Shamir shares, and Genesis Smart Contract block."""
    if threshold > total_trustees:
        raise ValueError("threshold cannot exceed total_trustees")
    existing = (
        ballot_db.query(ElectionState)
        .filter(ElectionState.election_id == election_id)
        .first()
    )
    if existing:
        raise ValueError(f"Election '{election_id}' already exists")

    paillier_pub, paillier_priv = generate_paillier_keypair(bits=settings.paillier_bits)
    shares = split_private_key(paillier_priv, threshold=threshold, total_shares=total_trustees)
    blind_pub, blind_priv = generate_blind_sig_keypair(bits=settings.blind_sig_bits)

    election = ElectionState(
        election_id=election_id,
        title=title,
        description=description,
        status="OPEN",
        candidates_json=json.dumps(candidates),
        paillier_pub_json=json.dumps(paillier_pub.to_dict()),
        blind_sig_pub_json=json.dumps(blind_pub.to_dict()),
        blind_sig_priv_enc=encrypt_profile_field(
            json.dumps(blind_priv.to_dict()), settings.profile_enc_key
        ),
        threshold=threshold,
        total_trustees=total_trustees,
    )
    ballot_db.add(election)
    ballot_db.flush()

    genesis_tx = {
        "type": "CONTRACT_DEPLOY",
        "election_id": election_id,
        "title": title,
        "candidates": candidates,
        "threshold": threshold,
        "total_trustees": total_trustees,
        "paillier_pub_n": str(paillier_pub.n),
        "blind_sig_pub_n": str(blind_pub.n),
        "timestamp": _now_iso(),
    }
    genesis_block = append_blockchain_block(ballot_db, election, [genesis_tx])
    ballot_db.commit()

    return {
        "election_id": election_id,
        "title": title,
        "status": election.status,
        "candidates": candidates,
        "paillier_public_key": paillier_pub.to_dict(),
        "blind_signature_public_key": blind_pub.to_dict(),
        "trustee_shares": [s.to_dict() for s in shares],
        "genesis_block_hash": genesis_block.block_hash,
    }


def seed_demo_data_if_empty(identity_db: Session, ballot_db: Session) -> Dict[str, Any] | None:
    """Seed a ready-to-explore demo election and sample eligible voter IDs on first launch."""
    if ballot_db.query(ElectionState).count() > 0:
        return None

    created = create_new_election(
        ballot_db=ballot_db,
        election_id="GEN-2026",
        title="2026 Civic Digital Governance & Council Election",
        description=(
            "End-to-end verifiable online election using Chaum blind signatures, "
            "client-side Paillier homomorphic encryption with ZKPs, and a SHA-256 Merkle ledger."
        ),
        candidates=[
            {
                "id": "cand-1",
                "name": "Dr. Aanya Sharma",
                "party": "Open Digital Alliance",
                "platform": "Zero-trust civic infrastructure & open public audits",
            },
            {
                "id": "cand-2",
                "name": "Marcus Vance",
                "party": "Civic Progress Party",
                "platform": "Green smart grids & decentralized community budgeting",
            },
            {
                "id": "cand-3",
                "name": "Elena Rostova",
                "party": "Independent Coalition",
                "platform": "Privacy-preserving public health & education grants",
            },
        ],
        threshold=2,
        total_trustees=3,
    )

    sample_voters = [
        ("AADHAAR", "1234-5678-9012", "Rohan Verma", "District North"),
        ("VOTER_ID", "EPIC-2026-001", "Priya Nair", "District Central"),
        ("STUDENT_ID", "STU-2026-101", "Alex Chen", "University Campus"),
        ("EMPLOYEE_ID", "EMP-2026-888", "Jordan Taylor", "Tech Hub"),
    ]
    for id_type, nat_id, full_name, constituency in sample_voters:
        id_hash = hash_national_id(nat_id, settings.id_pepper)
        if not identity_db.query(EligibleVoterRecord).filter_by(national_id_hash=id_hash).first():
            identity_db.add(
                EligibleVoterRecord(
                    id_type=id_type,
                    national_id_hash=id_hash,
                    masked_id=mask_id(nat_id),
                    encrypted_metadata=encrypt_profile_field(
                        json.dumps({"full_name": full_name, "constituency": constituency}),
                        settings.profile_enc_key,
                    ),
                    is_registered=False,
                )
            )
    identity_db.commit()
    if settings.expose_demo_otp:
        vault_path = DATA_DIR / "demo_trustee_shares.json"
        vault_path.write_text(
            json.dumps({created["election_id"]: created["trustee_shares"]}, indent=2),
            encoding="utf-8",
        )
    return created


def audit_election_integrity(identity_db: Session, ballot_db: Session, election_id: str) -> Dict[str, Any]:
    """Run full cryptographic and reconciliation audit across both separated databases."""
    election = ballot_db.query(ElectionState).filter_by(election_id=election_id).first()
    if not election:
        raise ValueError("Election not found")

    chain = get_election_chain_dicts(ballot_db, election_id)
    chain_ok, chain_err = verify_chain(chain)

    ballots = ballot_db.query(EncryptedBallotRecord).filter_by(election_id=election_id).all()
    pub = PaillierPublicKey.from_dict(json.loads(election.paillier_pub_json))
    candidates = json.loads(election.candidates_json)

    from backend.crypto.paillier import verify_encrypted_ballot

    valid_zkps = 0
    for b in ballots:
        payload = {
            "ciphertexts": json.loads(b.ciphertexts_json),
            **json.loads(b.zkp_json),
        }
        ok, _ = verify_encrypted_ballot(pub, payload, len(candidates))
        if ok:
            valid_zkps += 1

    checked_in_voters = identity_db.query(VoterProfile).filter(VoterProfile.has_voted.is_(True)).count()
    registered_voters = identity_db.query(VoterProfile).count()
    eligible_total = identity_db.query(EligibleVoterRecord).count()

    return {
        "election_id": election_id,
        "status": election.status,
        "blockchain_valid": chain_ok,
        "blockchain_error": chain_err,
        "total_blocks": len(chain),
        "total_ballots_cast": len(ballots),
        "valid_zkp_ballots": valid_zkps,
        "total_voters_checked_in": checked_in_voters,
        "registered_voters": registered_voters,
        "eligible_voters": eligible_total,
        "reconciliation_matched": len(ballots) == checked_in_voters,
    }
