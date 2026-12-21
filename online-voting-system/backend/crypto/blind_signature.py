"""Chaum RSA Blind Signatures for Ballot Decoupling (Phase 3).

Protocol:
1. Election Authority holds RSA keypair (N, e, d) and publishes (N, e).
2. Authenticated voter generates a random anonymous `token` locally.
3. Voter computes m = H(token) in Z_N*, picks blinding factor r in Z_N*,
   and sends m' = (m * r^e) mod N to the Authority.
4. Authority checks eligibility & `has_voted == False`, marks `has_voted = True`,
   and signs s' = (m')^d mod N without ever seeing `token` or `m`.
5. Voter unblinds locally: s = (s' * r^-1) mod N.
6. Voter submits (token, s) with encrypted ballot to the decoupled Ballot Box,
   which verifies s^e mod N == H(token) and checks `token` is unspent.
"""

from __future__ import annotations

import hashlib
import math
import secrets
from dataclasses import dataclass
from typing import Tuple

from backend.crypto.paillier import generate_prime, modinv


@dataclass(frozen=True)
class BlindSigPublicKey:
    n: int
    e: int

    def to_dict(self) -> dict:
        return {"n": str(self.n), "e": str(self.e)}

    @classmethod
    def from_dict(cls, data: dict) -> "BlindSigPublicKey":
        return cls(n=int(data["n"]), e=int(data["e"]))


@dataclass(frozen=True)
class BlindSigPrivateKey:
    n: int
    e: int
    d: int

    def to_dict(self) -> dict:
        return {"n": str(self.n), "e": str(self.e), "d": str(self.d)}

    @classmethod
    def from_dict(cls, data: dict) -> "BlindSigPrivateKey":
        return cls(n=int(data["n"]), e=int(data["e"]), d=int(data["d"]))


def generate_blind_sig_keypair(bits: int = 1024) -> Tuple[BlindSigPublicKey, BlindSigPrivateKey]:
    """Generate an RSA keypair for Chaum blind signatures."""
    e = 65537
    half = bits // 2
    while True:
        p = generate_prime(half)
        q = generate_prime(bits - half)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(e, phi) == 1:
            n = p * q
            d = modinv(e, phi)
            return BlindSigPublicKey(n=n, e=e), BlindSigPrivateKey(n=n, e=e, d=d)


def hash_token_to_group(token: str, n: int) -> int:
    """Deterministic Full-Domain-like SHA-256 mapping of token string into Z_N*."""
    byte_len = max(16, (n.bit_length() - 1) // 8)
    buf = bytearray()
    counter = 0
    while len(buf) < byte_len:
        h = hashlib.sha256()
        h.update(b"OVS-BLIND-V1|")
        h.update(token.encode("utf-8"))
        h.update(b"|")
        h.update(str(counter).encode("ascii"))
        buf.extend(h.digest())
        counter += 1
    m = int.from_bytes(buf[:byte_len], "big") % n
    if m <= 1:
        m += 2
    while math.gcd(m, n) != 1:
        m = (m + 1) % n
    return m


def blind_token(pub: BlindSigPublicKey, token: str) -> Tuple[int, int]:
    """Client-side: blind an anonymous token. Returns (blinded_message, blinding_factor_r)."""
    m = hash_token_to_group(token, pub.n)
    while True:
        r = secrets.randbelow(pub.n - 2) + 2
        if math.gcd(r, pub.n) == 1:
            break
    blinded = (m * pow(r, pub.e, pub.n)) % pub.n
    return blinded, r


def sign_blinded_message(priv: BlindSigPrivateKey, blinded_message: int) -> int:
    """Authority-side: sign a blinded message without seeing the underlying token."""
    bm = int(blinded_message) % priv.n
    if bm <= 1 or math.gcd(bm, priv.n) != 1:
        raise ValueError("Invalid blinded message")
    return pow(bm, priv.d, priv.n)


def unblind_signature(pub: BlindSigPublicKey, blind_sig: int, r: int) -> int:
    """Client-side: remove blinding factor r to obtain valid signature on `token`."""
    r_inv = modinv(int(r), pub.n)
    return (int(blind_sig) * r_inv) % pub.n


def verify_blind_signature(pub: BlindSigPublicKey, token: str, signature: int) -> bool:
    """Ballot-Box-side: verify unblinded RSA signature on anonymous token."""
    try:
        sig = int(signature)
    except (TypeError, ValueError):
        return False
    if not (0 < sig < pub.n):
        return False
    expected = hash_token_to_group(token, pub.n)
    recovered = pow(sig, pub.e, pub.n)
    return recovered == expected
