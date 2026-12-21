"""Application settings loaded from environment variables with safe development defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("OVS_DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    app_name: str = "CivicTrust Cryptographic Online Voting System"
    identity_db_url: str = os.getenv(
        "IDENTITY_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'identity.db').as_posix()}"
    )
    ballot_db_url: str = os.getenv(
        "BALLOT_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'ballots.db').as_posix()}"
    )
    jwt_secret: str = os.getenv("OVS_JWT_SECRET", "dev-jwt-secret-change-in-production-32bytes")
    id_pepper: str = os.getenv("OVS_ID_PEPPER", "dev-national-id-pepper-change-in-production")
    profile_enc_key: str = os.getenv("OVS_PROFILE_KEY", "dev-profile-encryption-key-change-me")
    admin_api_key: str = os.getenv("OVS_ADMIN_KEY", "admin-secret-demo-key")
    paillier_bits: int = int(os.getenv("OVS_PAILLIER_BITS", "512"))
    blind_sig_bits: int = int(os.getenv("OVS_BLIND_SIG_BITS", "1024"))
    otp_ttl_seconds: int = int(os.getenv("OVS_OTP_TTL_SECONDS", "300"))
    expose_demo_otp: bool = os.getenv("OVS_EXPOSE_DEMO_OTP", "true").lower() == "true"


settings = Settings()
