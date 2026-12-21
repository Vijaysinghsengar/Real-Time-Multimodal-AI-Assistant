"""End-to-end API integration tests covering all 5 voting phases."""

from __future__ import annotations

import base64
import secrets

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.config import settings
from backend.crypto.blind_signature import BlindSigPublicKey, blind_token, unblind_signature
from backend.crypto.paillier import PaillierPublicKey, create_encrypted_ballot
from backend.db import DatabaseManager, db_manager
from backend.main import app


def _make_synthetic_face_b64(seed: int = 1) -> str:
    img = np.full((160, 160, 3), 115 + seed * 5, dtype=np.uint8)
    cv2.circle(img, (80, 80), 52, (195, 175, 160), -1)
    cv2.circle(img, (62, 66), 7, (35, 35, 35), -1)
    cv2.circle(img, (98, 66), 7, (35, 35, 35), -1)
    cv2.ellipse(img, (80, 102), (18, 9), 0, 0, 180, (45, 35, 35), 2)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


@pytest.fixture()
def client(tmp_path):
    """Provide a TestClient backed by fresh isolated SQLite identity and ballot databases."""
    id_url = f"sqlite:///{(tmp_path / 'identity.db').as_posix()}"
    bal_url = f"sqlite:///{(tmp_path / 'ballots.db').as_posix()}"
    test_mgr = DatabaseManager(identity_url=id_url, ballot_url=bal_url)
    test_mgr.init_all()

    app.dependency_overrides[db_manager.get_identity_session] = test_mgr.get_identity_session
    app.dependency_overrides[db_manager.get_ballot_session] = test_mgr.get_ballot_session
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


def test_full_five_phase_election_flow(client: TestClient):
    admin_hdr = {"X-Admin-Key": settings.admin_api_key}

    # --- Phase 1: Admin creates election & uploads eligible voters ---
    elec_res = client.post(
        "/api/admin/elections",
        headers=admin_hdr,
        json={
            "election_id": "E2E-2026",
            "title": "E2E Test Election",
            "description": "Integration test",
            "candidates": [
                {"id": "c1", "name": "Alice", "party": "Alpha"},
                {"id": "c2", "name": "Bob", "party": "Beta"},
            ],
            "threshold": 2,
            "total_trustees": 3,
        },
    )
    assert elec_res.status_code == 200, elec_res.text
    elec_data = elec_res.json()
    paillier_pub = PaillierPublicKey.from_dict(elec_data["paillier_public_key"])
    blind_pub = BlindSigPublicKey.from_dict(elec_data["blind_signature_public_key"])
    shares = elec_data["trustee_shares"]
    assert len(shares) == 3

    upload_res = client.post(
        "/api/admin/eligibility/upload",
        headers=admin_hdr,
        json={
            "voters": [
                {"id_type": "AADHAAR", "national_id": "1111-2222-3333", "full_name": "Voter One"},
                {"id_type": "VOTER_ID", "national_id": "EPIC-999", "full_name": "Voter Two"},
            ]
        },
    )
    assert upload_res.status_code == 200
    assert upload_res.json()["added"] == 2

    # Ineligible voter registration must be rejected
    bad_reg = client.post(
        "/api/auth/register",
        json={
            "id_type": "AADHAAR",
            "national_id": "9999-0000-0000",
            "full_name": "Unknown",
            "contact": "u@example.com",
            "password": "Password123!",
        },
    )
    assert bad_reg.status_code == 403

    # Register Voter 1 with OpenCV face enrollment & Voter 2 without biometrics
    face_b64 = _make_synthetic_face_b64(seed=1)
    r1 = client.post(
        "/api/auth/register",
        json={
            "id_type": "AADHAAR",
            "national_id": "1111-2222-3333",
            "full_name": "Voter One",
            "contact": "v1@example.com",
            "password": "Password123!",
            "face_image_b64": face_b64,
        },
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["biometric"]["biometric_enrolled"] is True

    r2 = client.post(
        "/api/auth/register",
        json={
            "id_type": "VOTER_ID",
            "national_id": "EPIC-999",
            "full_name": "Voter Two",
            "contact": "v2@example.com",
            "password": "Password456!",
        },
    )
    assert r2.status_code == 200, r2.text

    # --- Phase 2 & 3 & 4 for both voters (both vote for Alice -> index 0) ---
    receipts = []
    voters_creds = [
        ("AADHAAR", "1111-2222-3333", "Password123!", face_b64),
        ("VOTER_ID", "EPIC-999", "Password456!", None),
    ]
    for idx, (id_type, nat_id, pwd, bio) in enumerate(voters_creds):
        login = client.post(
            "/api/auth/login",
            json={"id_type": id_type, "national_id": nat_id, "password": pwd, "delivery_channel": "SMS"},
        )
        assert login.status_code == 200
        l_data = login.json()

        mfa_payload = {"challenge_id": l_data["challenge_id"], "otp_code": l_data["demo_otp_code"]}
        if bio:
            mfa_payload["face_image_b64"] = bio
        mfa = client.post("/api/auth/verify-mfa", json=mfa_payload)
        assert mfa.status_code == 200, mfa.text
        jwt = mfa.json()["access_token"]

        # Phase 3: Blind token issuance
        anon_token = f"anon-{idx}-{secrets.token_hex(16)}"
        blinded, r_factor = blind_token(blind_pub, anon_token)
        tok_res = client.post(
            "/api/auth/issue-blind-token",
            headers={"Authorization": f"Bearer {jwt}"},
            json={"election_id": "E2E-2026", "blinded_message": str(blinded)},
        )
        assert tok_res.status_code == 200, tok_res.text
        unblinded_sig = unblind_signature(blind_pub, int(tok_res.json()["blind_signature"]), r_factor)

        # Attempting to get a second blind token must be blocked (one person, one vote)
        dup_tok = client.post(
            "/api/auth/issue-blind-token",
            headers={"Authorization": f"Bearer {jwt}"},
            json={"election_id": "E2E-2026", "blinded_message": str(blinded)},
        )
        assert dup_tok.status_code == 409

        # Phase 4: Client-side encrypted ballot + ZKP cast WITHOUT voter JWT!
        choice = 0  # Both vote for Alice
        enc_ballot = create_encrypted_ballot(paillier_pub, num_candidates=2, selected_index=choice)
        cast_res = client.post(
            "/api/ballots/cast",
            json={
                "election_id": "E2E-2026",
                "anonymous_token": anon_token,
                "unblinded_signature": str(unblinded_sig),
                **enc_ballot,
            },
        )
        assert cast_res.status_code == 200, cast_res.text
        receipt_hash = cast_res.json()["receipt_hash"]
        receipts.append(receipt_hash)

        # Replaying the exact same anonymous token must fail (nullifier spent)
        replay = client.post(
            "/api/ballots/cast",
            json={
                "election_id": "E2E-2026",
                "anonymous_token": anon_token,
                "unblinded_signature": str(unblinded_sig),
                **enc_ballot,
            },
        )
        assert replay.status_code == 409

        # Verify receipt Merkle inclusion
        ver = client.get(f"/api/ballots/verify/{receipt_hash}")
        assert ver.status_code == 200
        assert ver.json()["included_in_ledger"] is True

    # --- Phase 5: Close polls, submit 2-of-3 trustee shares, tally & audit ---
    close_res = client.post("/api/admin/elections/E2E-2026/close", headers=admin_hdr)
    assert close_res.status_code == 200

    # Only 1 share submitted -> tally must refuse
    s1 = client.post(
        "/api/admin/elections/submit-key-share",
        headers=admin_hdr,
        json={"election_id": "E2E-2026", "share": shares[0]},
    )
    assert s1.status_code == 200
    assert s1.json()["ready_to_tally"] is False

    early_tally = client.post(
        "/api/admin/elections/tally",
        headers=admin_hdr,
        json={"election_id": "E2E-2026"},
    )
    assert early_tally.status_code == 400

    # Submit 2nd share (meets 2-of-3 threshold)
    s2 = client.post(
        "/api/admin/elections/submit-key-share",
        headers=admin_hdr,
        json={"election_id": "E2E-2026", "share": shares[2]},
    )
    assert s2.status_code == 200
    assert s2.json()["ready_to_tally"] is True

    tally_res = client.post(
        "/api/admin/elections/tally",
        headers=admin_hdr,
        json={"election_id": "E2E-2026"},
    )
    assert tally_res.status_code == 200, tally_res.text
    tally = tally_res.json()

    assert tally["total_ballots_tallied"] == 2
    assert tally["candidates"][0]["votes"] == 2  # Alice
    assert tally["candidates"][1]["votes"] == 0  # Bob
    assert tally["audit"]["blockchain_valid"] is True
    assert tally["audit"]["reconciliation_matched"] is True
    assert tally["audit"]["valid_zkp_ballots"] == 2
