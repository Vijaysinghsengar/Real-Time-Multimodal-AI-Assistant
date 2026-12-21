"""Pydantic request and response schemas for the Online Voting System API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CandidateInput(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    party: str = Field(default="Independent", max_length=128)
    platform: str = Field(default="", max_length=512)


class CreateElectionRequest(BaseModel):
    election_id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=3, max_length=256)
    description: str = Field(default="", max_length=1024)
    candidates: List[CandidateInput] = Field(..., min_length=2, max_length=20)
    threshold: int = Field(default=2, ge=1, le=10)
    total_trustees: int = Field(default=3, ge=1, le=10)


class EligibleVoterInput(BaseModel):
    id_type: str = Field(..., pattern="^(AADHAAR|VOTER_ID|STUDENT_ID|EMPLOYEE_ID)$")
    national_id: str = Field(..., min_length=4, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=128)
    constituency: str = Field(default="General", max_length=128)


class UploadEligibilityRequest(BaseModel):
    voters: List[EligibleVoterInput] = Field(..., min_length=1, max_length=500)


class VoterRegisterRequest(BaseModel):
    id_type: str = Field(..., pattern="^(AADHAAR|VOTER_ID|STUDENT_ID|EMPLOYEE_ID)$")
    national_id: str = Field(..., min_length=4, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=128)
    contact: str = Field(..., min_length=3, max_length=128)
    password: str = Field(..., min_length=6, max_length=128)
    face_image_b64: Optional[str] = None


class LoginStartRequest(BaseModel):
    id_type: str = Field(..., pattern="^(AADHAAR|VOTER_ID|STUDENT_ID|EMPLOYEE_ID)$")
    national_id: str = Field(..., min_length=4, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)
    delivery_channel: str = Field(default="SMS", pattern="^(SMS|EMAIL)$")


class MfaVerifyRequest(BaseModel):
    challenge_id: str
    otp_code: str = Field(..., min_length=4, max_length=12)
    face_image_b64: Optional[str] = None
    face_frame2_b64: Optional[str] = None


class BlindTokenIssueRequest(BaseModel):
    election_id: str
    blinded_message: str  # Decimal string integer in Z_N*


class CastBallotRequest(BaseModel):
    election_id: str
    anonymous_token: str = Field(..., min_length=16, max_length=256)
    unblinded_signature: str  # Decimal string integer
    ciphertexts: List[str]
    binary_proofs: List[Dict[str, Any]]
    sum_proof: Dict[str, Any]


class TrusteeShareRequest(BaseModel):
    election_id: str
    share: Dict[str, Any]


class TallyRequest(BaseModel):
    election_id: str
