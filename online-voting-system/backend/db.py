"""Separated SQLAlchemy databases: Identity DB (voters & MFA) vs Ballot/Ledger DB (votes & blockchain).

Keeping voter identities and cast ballots in physically separate databases enforces
architectural ballot decoupling so even database inspection cannot correlate a voter
with an encrypted ballot.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


# --- Database 1: Identity & Eligibility Registry ---

class IdentityBase(DeclarativeBase):
    pass


class EligibleVoterRecord(IdentityBase):
    __tablename__ = "eligible_registry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_type = Column(String(32), nullable=False)  # AADHAAR | VOTER_ID | STUDENT_ID | EMPLOYEE_ID
    national_id_hash = Column(String(64), unique=True, nullable=False, index=True)
    masked_id = Column(String(64), nullable=False)
    encrypted_metadata = Column(Text, nullable=False)
    is_registered = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class VoterProfile(IdentityBase):
    __tablename__ = "voter_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    voter_uid = Column(String(36), unique=True, nullable=False, index=True)
    id_type = Column(String(32), nullable=False)
    national_id_hash = Column(String(64), unique=True, nullable=False, index=True)
    encrypted_profile = Column(Text, nullable=False)  # Encrypted name, contact, masked ID
    password_hash = Column(String(256), nullable=False)
    face_descriptor_json = Column(Text, nullable=True)  # Optional OpenCV biometric vector
    has_voted = Column(Boolean, default=False, nullable=False)
    checked_in_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class MfaChallenge(IdentityBase):
    __tablename__ = "mfa_challenges"

    challenge_id = Column(String(36), primary_key=True)
    voter_uid = Column(String(36), nullable=False, index=True)
    otp_hash = Column(String(128), nullable=False)
    delivery_channel = Column(String(32), nullable=False)
    require_biometric = Column(Boolean, default=False, nullable=False)
    biometric_verified = Column(Boolean, default=False, nullable=False)
    otp_verified = Column(Boolean, default=False, nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class IdentityAuditLog(IdentityBase):
    __tablename__ = "identity_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(64), nullable=False)
    actor = Column(String(64), nullable=False)
    details_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


# --- Database 2: Anonymous Ballots & Blockchain Ledger ---

class BallotBase(DeclarativeBase):
    pass


class ElectionState(BallotBase):
    __tablename__ = "elections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    election_id = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(32), default="OPEN", nullable=False)  # OPEN | CLOSED | TALLIED
    candidates_json = Column(Text, nullable=False)
    paillier_pub_json = Column(Text, nullable=False)
    blind_sig_pub_json = Column(Text, nullable=False)
    # Blind-sig private key encrypted at rest for the issuing module
    blind_sig_priv_enc = Column(Text, nullable=False)
    threshold = Column(Integer, nullable=False)
    total_trustees = Column(Integer, nullable=False)
    tally_result_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)


class SpentTokenNullifier(BallotBase):
    __tablename__ = "spent_token_nullifiers"

    token_hash = Column(String(64), primary_key=True)
    election_id = Column(String(64), nullable=False, index=True)
    spent_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class EncryptedBallotRecord(BallotBase):
    __tablename__ = "encrypted_ballots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    election_id = Column(String(64), nullable=False, index=True)
    receipt_hash = Column(String(64), unique=True, nullable=False, index=True)
    blind_token_hash = Column(String(64), unique=True, nullable=False)
    ciphertexts_json = Column(Text, nullable=False)
    zkp_json = Column(Text, nullable=False)
    block_index = Column(Integer, nullable=False)
    tx_index = Column(Integer, nullable=False)
    cast_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class BlockchainBlockRecord(BallotBase):
    __tablename__ = "blockchain_blocks"
    __table_args__ = (UniqueConstraint("election_id", "block_index", name="uq_election_block_idx"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    block_index = Column(Integer, nullable=False)
    election_id = Column(String(64), nullable=False, index=True)
    timestamp = Column(String(64), nullable=False)
    prev_hash = Column(String(64), nullable=False)
    merkle_root = Column(String(64), nullable=False)
    contract_state_hash = Column(String(64), nullable=False)
    block_hash = Column(String(64), nullable=False)
    transactions_json = Column(Text, nullable=False)


class TrusteeShareSubmission(BallotBase):
    __tablename__ = "trustee_share_submissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    election_id = Column(String(64), nullable=False, index=True)
    trustee_index = Column(Integer, nullable=False)
    share_json = Column(Text, nullable=False)
    submitted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DatabaseManager:
    """Manages connections and sessions for both separated databases."""

    def __init__(self, identity_url: str | None = None, ballot_url: str | None = None):
        self.identity_engine = _make_engine(identity_url or settings.identity_db_url)
        self.ballot_engine = _make_engine(ballot_url or settings.ballot_db_url)
        self.IdentitySession = sessionmaker(bind=self.identity_engine, autoflush=False, expire_on_commit=False)
        self.BallotSession = sessionmaker(bind=self.ballot_engine, autoflush=False, expire_on_commit=False)

    def init_all(self) -> None:
        IdentityBase.metadata.create_all(bind=self.identity_engine)
        BallotBase.metadata.create_all(bind=self.ballot_engine)

    def get_identity_session(self) -> Generator[Session, None, None]:
        db = self.IdentitySession()
        try:
            yield db
        finally:
            db.close()

    def get_ballot_session(self) -> Generator[Session, None, None]:
        db = self.BallotSession()
        try:
            yield db
        finally:
            db.close()


db_manager = DatabaseManager()
