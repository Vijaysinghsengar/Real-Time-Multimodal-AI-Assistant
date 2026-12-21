"""Unit tests for Paillier HE, Shamir threshold sharing, ZKPs, Chaum blind signatures, blockchain, and biometrics."""

from __future__ import annotations

import copy
import json

import cv2
import numpy as np
import pytest

from backend.crypto.biometrics import (
    check_liveness,
    compare_face_descriptors,
    extract_face_descriptor,
)
from backend.crypto.blind_signature import (
    blind_token,
    generate_blind_sig_keypair,
    sign_blinded_message,
    unblind_signature,
    verify_blind_signature,
)
from backend.crypto.blockchain import (
    compute_tx_hash,
    create_block,
    get_merkle_proof,
    verify_chain,
    verify_merkle_proof,
)
from backend.crypto.paillier import (
    create_encrypted_ballot,
    generate_paillier_keypair,
    paillier_add_many,
    paillier_decrypt,
    paillier_encrypt,
    paillier_encrypt_with_r,
    prove_binary_choice,
    reconstruct_private_key,
    split_private_key,
    verify_encrypted_ballot,
)


def test_paillier_homomorphic_addition_and_threshold_decryption():
    pub, priv = generate_paillier_keypair(bits=512)
    shares = split_private_key(priv, threshold=2, total_shares=3)

    votes = [1, 0, 1, 1, 0]
    ciphertexts = [paillier_encrypt(pub, v) for v in votes]
    agg = paillier_add_many(pub, ciphertexts)

    # Insufficient shares (1 < 2) must fail
    with pytest.raises(ValueError):
        reconstruct_private_key(pub, [shares[0]])

    # Any 2-of-3 shares reconstruct and decrypt the homomorphic sum
    recovered_priv = reconstruct_private_key(pub, [shares[0], shares[2]])
    assert paillier_decrypt(pub, recovered_priv, agg) == 3


def test_zkp_ballot_validation_and_tamper_rejection():
    pub, _ = generate_paillier_keypair(bits=512)
    valid = create_encrypted_ballot(pub, num_candidates=3, selected_index=1)
    ok, msg = verify_encrypted_ballot(pub, valid, expected_candidates=3)
    assert ok, msg

    # Tamper a ciphertext -> binary ZKP must reject
    tampered = copy.deepcopy(valid)
    tampered["ciphertexts"][0] = str((int(tampered["ciphertexts"][0]) * 7) % pub.n2)
    ok_t, _ = verify_encrypted_ballot(pub, tampered, expected_candidates=3)
    assert not ok_t

    # Try voting for 2 candidates (both 1s) -> sum-to-1 ZKP must reject
    c0, r0 = paillier_encrypt_with_r(pub, 1)
    c1, r1 = paillier_encrypt_with_r(pub, 1)
    bad_sum_ballot = {
        "ciphertexts": [str(c0), str(c1)],
        "binary_proofs": [
            prove_binary_choice(pub, c0, 1, r0),
            prove_binary_choice(pub, c1, 1, r1),
        ],
        "sum_proof": valid["sum_proof"],
    }
    ok_s, _ = verify_encrypted_ballot(pub, bad_sum_ballot, expected_candidates=2)
    assert not ok_s


def test_chaum_blind_signature_lifecycle():
    pub, priv = generate_blind_sig_keypair(bits=512)
    token = "anon-token-9f8e7d6c5b4a"
    blinded, r = blind_token(pub, token)

    # Authority signs blinded payload
    blind_sig = sign_blinded_message(priv, blinded)
    # Client unblinds
    unblinded_sig = unblind_signature(pub, blind_sig, r)

    assert verify_blind_signature(pub, token, unblinded_sig)
    assert not verify_blind_signature(pub, "different-token", unblinded_sig)


def test_blockchain_merkle_proof_and_tamper_detection():
    txs = []
    for i in range(4):
        body = {"type": "CAST_BALLOT", "seq": i}
        txs.append({**body, "tx_hash": compute_tx_hash(body)})

    b0 = create_block(0, "2026-11-28T00:00:00Z", "0" * 64, [txs[0]], {"status": "OPEN"})
    b1 = create_block(1, "2026-11-28T00:01:00Z", b0.block_hash, txs[1:], {"status": "OPEN"})

    chain = [b0.to_dict(), b1.to_dict()]
    ok, err = verify_chain(chain)
    assert ok, err

    # Merkle inclusion proof for tx 2 inside block 1 (index 1 within b1.transactions)
    b1_hashes = [t["tx_hash"] for t in b1.transactions]
    proof = get_merkle_proof(b1_hashes, 1)
    assert verify_merkle_proof(b1_hashes[1], proof, b1.merkle_root)

    # Tampering transaction data breaks chain verification
    tampered_chain = copy.deepcopy(chain)
    tampered_chain[1]["transactions"][0]["seq"] = 999
    ok_bad, _ = verify_chain(tampered_chain)
    assert not ok_bad


def test_opencv_biometric_liveness_and_matching():
    # Generate a structured synthetic face-like image with strong edges & texture
    img = np.full((160, 160, 3), 120, dtype=np.uint8)
    cv2.circle(img, (80, 80), 55, (190, 175, 160), -1)
    cv2.circle(img, (60, 65), 8, (40, 40, 40), -1)
    cv2.circle(img, (100, 65), 8, (40, 40, 40), -1)
    cv2.ellipse(img, (80, 102), (20, 10), 0, 0, 180, (50, 40, 40), 2)

    live_ok, _, _ = check_liveness(img)
    assert live_ok

    desc1, _ = extract_face_descriptor(img)
    assert desc1 is not None

    # Slightly noisy second capture of same subject
    rng = np.random.default_rng(42)
    noisy = np.clip(img.astype(np.int16) + rng.integers(-6, 7, img.shape), 0, 255).astype(np.uint8)
    desc2, _ = extract_face_descriptor(noisy)
    assert desc2 is not None

    matched, score = compare_face_descriptors(json.dumps(desc1), desc2, threshold=0.84)
    assert matched and score >= 0.84
