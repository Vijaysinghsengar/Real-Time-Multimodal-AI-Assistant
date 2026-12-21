"""Paillier Homomorphic Encryption, Shamir Threshold Secret Sharing, and Zero-Knowledge Proofs.

Implements:
1. Paillier additively homomorphic cryptosystem.
2. Shamir (t, n) threshold secret sharing over a prime field for multi-key trustee decryption.
3. Non-interactive Chaum-Pedersen / CDS disjunctive Zero-Knowledge Proof (proving each
   encrypted choice is 0 or 1 without revealing which) and Sum-to-1 ZKP (proving exactly
   one candidate is selected).
"""

from __future__ import annotations

import hashlib
import math
import secrets
from dataclasses import dataclass
from typing import List, Sequence, Tuple


# --- Number Theory Helpers ---

def _is_probable_prime(n: int, rounds: int = 40) -> bool:
    """Miller-Rabin primality test."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small_primes:
        if n == p:
            return True
        if n % p == 0:
            return False

    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1

    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def generate_prime(bits: int) -> int:
    """Generate a cryptographically strong random prime of `bits` length."""
    if bits < 16:
        raise ValueError("Prime bit length must be >= 16")
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if _is_probable_prime(candidate):
            return candidate


def lcm(a: int, b: int) -> int:
    return (a * b) // math.gcd(a, b)


def modinv(a: int, m: int) -> int:
    return pow(a, -1, m)


def _random_coprime(n: int) -> int:
    while True:
        r = secrets.randbelow(n - 1) + 1
        if math.gcd(r, n) == 1:
            return r


def _fiat_shamir_challenge(*parts: int, bits: int = 128) -> int:
    """Deterministic SHA-256 Fiat-Shamir challenge across integer inputs."""
    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"|")
    digest = int.from_bytes(h.digest(), "big")
    return digest & ((1 << bits) - 1)


# --- Paillier Cryptosystem ---

@dataclass(frozen=True)
class PaillierPublicKey:
    n: int
    g: int

    @property
    def n2(self) -> int:
        return self.n * self.n

    def to_dict(self) -> dict:
        return {"n": str(self.n), "g": str(self.g)}

    @classmethod
    def from_dict(cls, data: dict) -> "PaillierPublicKey":
        return cls(n=int(data["n"]), g=int(data["g"]))


@dataclass(frozen=True)
class PaillierPrivateKey:
    lam: int
    mu: int
    n: int

    def to_dict(self) -> dict:
        return {"lam": str(self.lam), "mu": str(self.mu), "n": str(self.n)}

    @classmethod
    def from_dict(cls, data: dict) -> "PaillierPrivateKey":
        return cls(lam=int(data["lam"]), mu=int(data["mu"]), n=int(data["n"]))


def generate_paillier_keypair(bits: int = 512) -> Tuple[PaillierPublicKey, PaillierPrivateKey]:
    """Generate a Paillier keypair with modulus bit-size `bits`."""
    if bits < 256:
        raise ValueError("Paillier modulus must be at least 256 bits")
    half = bits // 2
    while True:
        p = generate_prime(half)
        q = generate_prime(bits - half)
        if p == q:
            continue
        n = p * q
        phi = (p - 1) * (q - 1)
        if math.gcd(n, phi) == 1:
            break

    g = n + 1
    lam = lcm(p - 1, q - 1)
    n2 = n * n
    u = pow(g, lam, n2)
    l_u = (u - 1) // n
    mu = modinv(l_u, n)
    return PaillierPublicKey(n=n, g=g), PaillierPrivateKey(lam=lam, mu=mu, n=n)


def paillier_encrypt_with_r(pub: PaillierPublicKey, m: int) -> Tuple[int, int]:
    """Encrypt integer m in [0, n) and return (ciphertext, randomness r)."""
    if not (0 <= m < pub.n):
        raise ValueError("Plaintext out of range [0, n)")
    r = _random_coprime(pub.n)
    n2 = pub.n2
    c = (pow(pub.g, m, n2) * pow(r, pub.n, n2)) % n2
    return c, r


def paillier_encrypt(pub: PaillierPublicKey, m: int) -> int:
    c, _ = paillier_encrypt_with_r(pub, m)
    return c


def paillier_add(pub: PaillierPublicKey, c1: int, c2: int) -> int:
    """Homomorphically add two Paillier ciphertexts: E(m1) * E(m2) mod n^2 = E(m1 + m2)."""
    return (c1 * c2) % pub.n2


def paillier_add_many(pub: PaillierPublicKey, ciphertexts: Sequence[int]) -> int:
    """Homomorphically sum a sequence of ciphertexts."""
    if not ciphertexts:
        return paillier_encrypt(pub, 0)
    n2 = pub.n2
    acc = 1
    for c in ciphertexts:
        acc = (acc * (int(c) % n2)) % n2
    return acc


def paillier_decrypt(pub: PaillierPublicKey, priv: PaillierPrivateKey, c: int) -> int:
    """Decrypt a Paillier ciphertext."""
    n2 = pub.n2
    u = pow(int(c), priv.lam, n2)
    l_u = (u - 1) // pub.n
    return (l_u * priv.mu) % pub.n


# --- Shamir (t, n) Threshold Secret Sharing ---

@dataclass(frozen=True)
class KeyShare:
    index: int
    value: int
    prime: int
    threshold: int
    total_shares: int

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "value": str(self.value),
            "prime": str(self.prime),
            "threshold": self.threshold,
            "total_shares": self.total_shares,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KeyShare":
        return cls(
            index=int(data["index"]),
            value=int(data["value"]),
            prime=int(data["prime"]),
            threshold=int(data["threshold"]),
            total_shares=int(data["total_shares"]),
        )


def split_private_key(
    priv: PaillierPrivateKey,
    threshold: int = 2,
    total_shares: int = 3,
) -> List[KeyShare]:
    """Split Paillier secret exponent `lam` into (t, n) Shamir shares over a prime field."""
    if not (1 <= threshold <= total_shares):
        raise ValueError("Require 1 <= threshold <= total_shares")

    # Choose prime P strictly greater than lam
    prime_bits = priv.lam.bit_length() + 16
    prime = generate_prime(prime_bits)
    while prime <= priv.lam:
        prime = generate_prime(prime_bits + 8)

    # Polynomial f(x) = lam + a_1*x + ... + a_{t-1}*x^{t-1} mod prime
    coeffs = [priv.lam] + [secrets.randbelow(prime) for _ in range(threshold - 1)]

    shares: List[KeyShare] = []
    for x in range(1, total_shares + 1):
        y = 0
        x_pow = 1
        for coeff in coeffs:
            y = (y + coeff * x_pow) % prime
            x_pow = (x_pow * x) % prime
        shares.append(
            KeyShare(
                index=x,
                value=y,
                prime=prime,
                threshold=threshold,
                total_shares=total_shares,
            )
        )
    return shares


def reconstruct_private_key(pub: PaillierPublicKey, shares: Sequence[KeyShare]) -> PaillierPrivateKey:
    """Reconstruct PaillierPrivateKey from at least `threshold` distinct Shamir shares."""
    if not shares:
        raise ValueError("No key shares supplied")
    threshold = shares[0].threshold
    prime = shares[0].prime

    # Deduplicate by index
    unique = {}
    for s in shares:
        if s.prime != prime or s.threshold != threshold:
            raise ValueError("Mismatched share parameters")
        unique[s.index] = s.value
    if len(unique) < threshold:
        raise ValueError(f"Need at least {threshold} distinct shares, got {len(unique)}")

    selected = list(unique.items())[:threshold]
    lam = 0
    for i, (x_i, y_i) in enumerate(selected):
        num = 1
        den = 1
        for j, (x_j, _) in enumerate(selected):
            if i == j:
                continue
            num = (num * (-x_j)) % prime
            den = (den * (x_i - x_j)) % prime
        lagrange = (num * modinv(den, prime)) % prime
        lam = (lam + y_i * lagrange) % prime

    n2 = pub.n2
    u = pow(pub.g, lam, n2)
    l_u = (u - 1) // pub.n
    if math.gcd(l_u, pub.n) != 1:
        raise ValueError("Invalid key shares: reconstructed key failed verification")
    mu = modinv(l_u, pub.n)
    return PaillierPrivateKey(lam=lam, mu=mu, n=pub.n)


# --- Zero-Knowledge Proofs for Encrypted Ballots ---

def prove_binary_choice(pub: PaillierPublicKey, c: int, m: int, r: int) -> dict:
    """Create a disjunctive Fiat-Shamir ZKP proving c encrypts m in {0, 1}."""
    if m not in (0, 1):
        raise ValueError("Choice must be 0 or 1")

    n = pub.n
    n2 = pub.n2
    g_inv = modinv(pub.g, n2)
    u = [c % n2, (c * g_inv) % n2]

    sim = 1 - m
    e_sim = secrets.randbits(128)
    z_sim = _random_coprime(n)
    u_sim_inv = modinv(u[sim], n2)
    a_sim = (pow(z_sim, n, n2) * pow(u_sim_inv, e_sim, n2)) % n2

    w = _random_coprime(n)
    a_real = pow(w, n, n2)

    a = [0, 0]
    a[sim] = a_sim
    a[m] = a_real

    challenge = _fiat_shamir_challenge(n, pub.g, c, a[0], a[1], bits=128)
    mod_2_128 = 1 << 128
    e_real = (challenge - e_sim) % mod_2_128
    z_real = (w * pow(r, e_real, n)) % n

    e = [0, 0]
    z = [0, 0]
    e[sim] = e_sim
    e[m] = e_real
    z[sim] = z_sim
    z[m] = z_real

    return {
        "a0": str(a[0]),
        "a1": str(a[1]),
        "e0": str(e[0]),
        "e1": str(e[1]),
        "z0": str(z[0]),
        "z1": str(z[1]),
    }


def verify_binary_choice(pub: PaillierPublicKey, c: int, proof: dict) -> bool:
    """Verify a disjunctive ZKP that c encrypts 0 or 1."""
    try:
        n = pub.n
        n2 = pub.n2
        c = int(c) % n2
        if math.gcd(c, n2) != 1:
            return False

        a0 = int(proof["a0"]) % n2
        a1 = int(proof["a1"]) % n2
        e0 = int(proof["e0"])
        e1 = int(proof["e1"])
        z0 = int(proof["z0"])
        z1 = int(proof["z1"])
    except (KeyError, TypeError, ValueError):
        return False

    mod_2_128 = 1 << 128
    if not (0 <= e0 < mod_2_128 and 0 <= e1 < mod_2_128):
        return False
    if not (0 < z0 < n and 0 < z1 < n):
        return False
    if math.gcd(z0, n) != 1 or math.gcd(z1, n) != 1:
        return False

    expected = _fiat_shamir_challenge(n, pub.g, c, a0, a1, bits=128)
    if (e0 + e1) % mod_2_128 != expected:
        return False

    g_inv = modinv(pub.g, n2)
    u0 = c
    u1 = (c * g_inv) % n2

    lhs0 = pow(z0, n, n2)
    rhs0 = (a0 * pow(u0, e0, n2)) % n2
    if lhs0 != rhs0:
        return False

    lhs1 = pow(z1, n, n2)
    rhs1 = (a1 * pow(u1, e1, n2)) % n2
    return lhs1 == rhs1


def prove_sum_one(pub: PaillierPublicKey, ciphertexts: Sequence[int], rs: Sequence[int]) -> dict:
    """Prove in ZK that the homomorphic sum of `ciphertexts` encrypts 1."""
    n = pub.n
    n2 = pub.n2
    c_total = paillier_add_many(pub, ciphertexts)
    r_prod = 1
    for r in rs:
        r_prod = (r_prod * int(r)) % n

    w = _random_coprime(n)
    a = pow(w, n, n2)
    e = _fiat_shamir_challenge(n, pub.g, c_total, a, bits=128)
    z = (w * pow(r_prod, e, n)) % n
    return {"a": str(a), "e": str(e), "z": str(z)}


def verify_sum_one(pub: PaillierPublicKey, ciphertexts: Sequence[int], proof: dict) -> bool:
    """Verify ZK proof that sum of `ciphertexts` equals 1."""
    try:
        n = pub.n
        n2 = pub.n2
        c_total = paillier_add_many(pub, ciphertexts)
        a = int(proof["a"]) % n2
        e = int(proof["e"])
        z = int(proof["z"])
    except (KeyError, TypeError, ValueError):
        return False

    if not (0 <= e < (1 << 128)) or not (0 < z < n) or math.gcd(z, n) != 1:
        return False

    expected_e = _fiat_shamir_challenge(n, pub.g, c_total, a, bits=128)
    if e != expected_e:
        return False

    g_inv = modinv(pub.g, n2)
    u = (c_total * g_inv) % n2
    lhs = pow(z, n, n2)
    rhs = (a * pow(u, e, n2)) % n2
    return lhs == rhs


def create_encrypted_ballot(
    pub: PaillierPublicKey,
    num_candidates: int,
    selected_index: int,
) -> dict:
    """Encrypt a one-hot vote vector and generate all ZK validity proofs."""
    if not (0 <= selected_index < num_candidates):
        raise ValueError("Selected candidate index out of range")

    ciphertexts: List[int] = []
    randomness: List[int] = []
    binary_proofs: List[dict] = []

    for idx in range(num_candidates):
        bit = 1 if idx == selected_index else 0
        c, r = paillier_encrypt_with_r(pub, bit)
        ciphertexts.append(c)
        randomness.append(r)
        binary_proofs.append(prove_binary_choice(pub, c, bit, r))

    sum_proof = prove_sum_one(pub, ciphertexts, randomness)
    return {
        "ciphertexts": [str(c) for c in ciphertexts],
        "binary_proofs": binary_proofs,
        "sum_proof": sum_proof,
    }


def verify_encrypted_ballot(
    pub: PaillierPublicKey,
    ballot_payload: dict,
    expected_candidates: int,
) -> Tuple[bool, str]:
    """Verify that an encrypted ballot has valid length, 0/1 proofs, and sum-to-1 proof."""
    try:
        raw_c = ballot_payload["ciphertexts"]
        binary_proofs = ballot_payload["binary_proofs"]
        sum_proof = ballot_payload["sum_proof"]
    except (KeyError, TypeError):
        return False, "Missing encrypted ballot fields"

    if len(raw_c) != expected_candidates or len(binary_proofs) != expected_candidates:
        return False, "Ballot candidate count mismatch"

    ciphertexts = [int(x) for x in raw_c]
    for i, (c, p) in enumerate(zip(ciphertexts, binary_proofs)):
        if not verify_binary_choice(pub, c, p):
            return False, f"Invalid binary ZKP for candidate slot {i}"

    if not verify_sum_one(pub, ciphertexts, sum_proof):
        return False, "Invalid sum-to-1 ZKP"

    return True, "Valid encrypted ballot and zero-knowledge proofs"
