"""Voter Registration, MFA (OTP + OpenCV Biometrics), and Chaum Blind Token Issuance (Phases 1-3)."""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from backend.config import settings
from backend.crypto.auth_crypto import (
    create_jwt,
    decode_jwt,
    decrypt_profile_field,
    encrypt_profile_field,
    hash_national_id,
    hash_secret,
    verify_secret,
)
from backend.crypto.biometrics import (
    check_liveness,
    compare_face_descriptors,
    decode_base64_image,
    extract_face_descriptor,
)
from backend.crypto.blind_signature import BlindSigPrivateKey, sign_blinded_message
from backend.db import (
    ElectionState,
    EligibleVoterRecord,
    IdentityAuditLog,
    MfaChallenge,
    VoterProfile,
    db_manager,
)
from backend.schemas import (
    BlindTokenIssueRequest,
    LoginStartRequest,
    MfaVerifyRequest,
    VoterRegisterRequest,
)
from backend.services.election_service import mask_id

router = APIRouter(prefix="/api/auth", tags=["Voter Identity & Blind Tokens"])


def _get_current_voter(
    authorization: Optional[str] = Header(default=None),
    identity_db: Session = Depends(db_manager.get_identity_session),
) -> VoterProfile:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer JWT")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_jwt(token, settings.jwt_secret)
    if not payload or payload.get("role") != "voter":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    voter = identity_db.query(VoterProfile).filter_by(voter_uid=payload.get("sub")).first()
    if not voter:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Voter profile not found")
    return voter


@router.post("/register")
def register_voter(
    req: VoterRegisterRequest,
    identity_db: Session = Depends(db_manager.get_identity_session),
):
    """Phase 1: Verify ID against eligible voter registry and create encrypted voter profile."""
    id_hash = hash_national_id(req.national_id, settings.id_pepper)
    eligible = (
        identity_db.query(EligibleVoterRecord)
        .filter_by(national_id_hash=id_hash, id_type=req.id_type)
        .first()
    )
    if not eligible:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ID not found on the eligible voter roll for this ID type",
        )
    if eligible.is_registered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Voter ID is already registered",
        )

    face_desc_json: Optional[str] = None
    face_meta = {"biometric_enrolled": False}
    if req.face_image_b64:
        img = decode_base64_image(req.face_image_b64)
        if img is None:
            raise HTTPException(status_code=400, detail="Invalid face image encoding")
        live_ok, live_msg, metrics = check_liveness(img)
        if not live_ok:
            raise HTTPException(status_code=400, detail=f"Enrollment liveness failed: {live_msg}")
        desc, det_meta = extract_face_descriptor(img)
        if desc is None:
            raise HTTPException(status_code=400, detail="Could not extract facial descriptor")
        face_desc_json = json.dumps(desc)
        face_meta = {"biometric_enrolled": True, **det_meta, **metrics}

    voter_uid = str(uuid.uuid4())
    masked = mask_id(req.national_id)
    profile_payload = {
        "full_name": req.full_name,
        "contact": req.contact,
        "masked_id": masked,
    }
    voter = VoterProfile(
        voter_uid=voter_uid,
        id_type=req.id_type,
        national_id_hash=id_hash,
        encrypted_profile=encrypt_profile_field(json.dumps(profile_payload), settings.profile_enc_key),
        password_hash=hash_secret(req.password),
        face_descriptor_json=face_desc_json,
        has_voted=False,
    )
    eligible.is_registered = True
    identity_db.add(voter)
    identity_db.add(
        IdentityAuditLog(
            event_type="VOTER_REGISTERED",
            actor=voter_uid,
            details_json=json.dumps({"id_type": req.id_type, "biometric": face_meta["biometric_enrolled"]}),
        )
    )
    identity_db.commit()

    return {
        "voter_uid": voter_uid,
        "id_type": req.id_type,
        "masked_id": masked,
        "biometric": face_meta,
        "message": "Eligibility verified and encrypted voter profile created.",
    }


@router.post("/login")
def start_mfa_login(
    req: LoginStartRequest,
    identity_db: Session = Depends(db_manager.get_identity_session),
):
    """Phase 2 (Step A): Verify credentials, check `has_voted`, and dispatch OTP MFA challenge."""
    id_hash = hash_national_id(req.national_id, settings.id_pepper)
    voter = (
        identity_db.query(VoterProfile)
        .filter_by(national_id_hash=id_hash, id_type=req.id_type)
        .first()
    )
    if not voter or not verify_secret(voter.password_hash, req.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    challenge_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.otp_ttl_seconds)

    challenge = MfaChallenge(
        challenge_id=challenge_id,
        voter_uid=voter.voter_uid,
        otp_hash=hash_secret(otp_code),
        delivery_channel=req.delivery_channel,
        require_biometric=bool(voter.face_descriptor_json),
        expires_at=expires_at,
    )
    identity_db.add(challenge)
    identity_db.add(
        IdentityAuditLog(
            event_type="MFA_CHALLENGE_ISSUED",
            actor=voter.voter_uid,
            details_json=json.dumps({"channel": req.delivery_channel, "biometric_required": challenge.require_biometric}),
        )
    )
    identity_db.commit()

    response = {
        "challenge_id": challenge_id,
        "delivery_channel": req.delivery_channel,
        "require_biometric": challenge.require_biometric,
        "has_voted": voter.has_voted,
        "expires_in_seconds": settings.otp_ttl_seconds,
    }
    if settings.expose_demo_otp:
        response["demo_otp_code"] = otp_code
    return response


@router.post("/verify-mfa")
def verify_mfa(
    req: MfaVerifyRequest,
    identity_db: Session = Depends(db_manager.get_identity_session),
):
    """Phase 2 (Step B): Verify OTP (+ optional OpenCV biometric face & liveness), issue JWT."""
    challenge = identity_db.query(MfaChallenge).filter_by(challenge_id=req.challenge_id).first()
    if not challenge:
        raise HTTPException(status_code=404, detail="MFA challenge not found")

    now = datetime.now(timezone.utc)
    exp = challenge.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now > exp:
        raise HTTPException(status_code=400, detail="MFA challenge expired")
    if challenge.attempts >= 5:
        raise HTTPException(status_code=429, detail="Too many failed MFA attempts")

    if not verify_secret(challenge.otp_hash, req.otp_code.strip()):
        challenge.attempts += 1
        identity_db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid OTP code")

    challenge.otp_verified = True
    voter = identity_db.query(VoterProfile).filter_by(voter_uid=challenge.voter_uid).first()
    if not voter:
        raise HTTPException(status_code=404, detail="Voter not found")

    biometric_result = {"checked": False}
    if challenge.require_biometric:
        if not req.face_image_b64:
            raise HTTPException(
                status_code=400,
                detail="Biometric facial verification is enrolled for this voter; provide face_image_b64",
            )
        img1 = decode_base64_image(req.face_image_b64)
        img2 = decode_base64_image(req.face_frame2_b64) if req.face_frame2_b64 else None
        live_ok, live_msg, metrics = check_liveness(img1, prev_img=img2)
        if not live_ok:
            raise HTTPException(status_code=401, detail=f"Biometric liveness failed: {live_msg}")
        probe_vec, det_meta = extract_face_descriptor(img1)
        if probe_vec is None:
            raise HTTPException(status_code=401, detail="No face descriptor extracted")
        matched, score = compare_face_descriptors(voter.face_descriptor_json, probe_vec)
        biometric_result = {"checked": True, "matched": matched, "similarity": score, **det_meta, **metrics}
        if not matched:
            challenge.attempts += 1
            identity_db.commit()
            raise HTTPException(
                status_code=401,
                detail=f"Facial biometric mismatch (similarity={score})",
            )
        challenge.biometric_verified = True

    profile_data = json.loads(decrypt_profile_field(voter.encrypted_profile, settings.profile_enc_key))
    jwt_token = create_jwt(
        {"sub": voter.voter_uid, "role": "voter", "id_type": voter.id_type},
        settings.jwt_secret,
        expires_in_seconds=1800,
    )
    identity_db.add(
        IdentityAuditLog(
            event_type="MFA_VERIFIED",
            actor=voter.voter_uid,
            details_json=json.dumps({"biometric": biometric_result}),
        )
    )
    identity_db.commit()

    return {
        "access_token": jwt_token,
        "token_type": "bearer",
        "voter_uid": voter.voter_uid,
        "full_name": profile_data["full_name"],
        "masked_id": profile_data["masked_id"],
        "has_voted": voter.has_voted,
        "biometric": biometric_result,
    }


@router.post("/issue-blind-token")
def issue_blind_ballot_token(
    req: BlindTokenIssueRequest,
    voter: VoterProfile = Depends(_get_current_voter),
    identity_db: Session = Depends(db_manager.get_identity_session),
    ballot_db: Session = Depends(db_manager.get_ballot_session),
):
    """Phase 3 (Ballot Decoupling): Sign a blinded anonymous token and mark voter as `has_voted=True`.

    The authority NEVER learns the voter's unblinded ballot token, preserving ballot secrecy
    while strictly enforcing one-voter-one-vote.
    """
    election = ballot_db.query(ElectionState).filter_by(election_id=req.election_id).first()
    if not election:
        raise HTTPException(status_code=404, detail="Election not found")
    if election.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Election is {election.status}; tokens cannot be issued")

    try:
        blinded_int = int(req.blinded_message)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="blinded_message must be a decimal integer string") from exc

    # Atomic check-and-set to prevent concurrent double-issuance
    now = datetime.now(timezone.utc)
    stmt = (
        update(VoterProfile)
        .where(VoterProfile.voter_uid == voter.voter_uid, VoterProfile.has_voted.is_(False))
        .values(has_voted=True, checked_in_at=now)
    )
    res = identity_db.execute(stmt)
    if res.rowcount != 1:
        identity_db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Voter has already checked in and received a ballot token (one person, one vote)",
        )

    blind_priv = BlindSigPrivateKey.from_dict(
        json.loads(decrypt_profile_field(election.blind_sig_priv_enc, settings.profile_enc_key))
    )
    try:
        blind_signature = sign_blinded_message(blind_priv, blinded_int)
    except ValueError as exc:
        identity_db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    identity_db.add(
        IdentityAuditLog(
            event_type="BLIND_TOKEN_ISSUED",
            actor=voter.voter_uid,
            details_json=json.dumps({"election_id": req.election_id, "checked_in_at": now.isoformat()}),
        )
    )
    identity_db.commit()

    return {
        "election_id": req.election_id,
        "blind_signature": str(blind_signature),
        "voter_marked_voted": True,
        "message": "Voter marked as Voted in identity DB; blind signature issued without seeing token.",
    }
