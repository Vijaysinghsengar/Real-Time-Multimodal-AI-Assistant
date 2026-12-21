# CivicTrust — End-to-End Verifiable Online Voting System

An end-to-end verifiable online voting platform implementing all five phases of secure digital elections: **eligibility verification**, **multi-factor & biometric authentication**, **Chaum blind-signature ballot decoupling**, **client-side Paillier homomorphic encryption with Zero-Knowledge Proofs**, and **multi-key Shamir threshold tallying** recorded on an **immutable SHA-256 Merkle blockchain**.

---

## Architecture & Five-Phase Workflow

```
Phase 1: Registration & Eligibility      -> Identity DB (Argon2 + encrypted profile)
Phase 2: Multi-Factor Authentication     -> OTP + optional OpenCV face/liveness check -> JWT
Phase 3: Ballot Decoupling               -> Client blinds token -> Authority signs & sets has_voted=True -> Client unblinds
Phase 4: Client Encryption & Casting     -> Browser Paillier encrypts vote + ZKPs -> Decoupled Ballot Box -> SHA-256 Merkle Block + Receipt
Phase 5: Threshold Tallying & Auditing   -> Polls close -> t-of-n Trustee Shamir shares -> Homomorphic Sum Decryption & Reconciliation
```

### Physical & Cryptographic Separation
* **Database 1 (`identity.db` / `IDENTITY_DATABASE_URL`)**: Stores eligible voter hashes, encrypted voter profiles, MFA challenges, and `has_voted` status. **Never stores candidate choices or ballot tokens.**
* **Database 2 (`ballots.db` / `BALLOT_DATABASE_URL`)**: Stores election parameters, spent anonymous token nullifiers, Paillier ciphertexts + ZKPs, and the append-only SHA-256 blockchain ledger. **Never stores voter identities or JWTs.**

---

## Key Technologies Implemented

| Layer | Implementation in This Project |
| :--- | :--- |
| **Frontend** | Responsive HTML5 / CSS3 / Vanilla ES6 + WebCrypto + `BigInt` (`frontend/crypto.js`) |
| **Backend** | Python 3.11 + FastAPI + Pydantic v2 + Uvicorn (`backend/`) |
| **Databases** | Physically separated SQLAlchemy databases (`identity.db` & `ballots.db`; PostgreSQL-ready) |
| **Identity & Biometrics** | Argon2id password hashing, HS256 JWT, OTP MFA, OpenCV Haar/edge biometric & liveness checks |
| **Cryptography & Privacy** | Chaum RSA Blind Signatures, Paillier Homomorphic Encryption, Chaum-Pedersen 0/1 & Sum-to-1 ZKPs, Shamir $(t, n)$ Secret Sharing |
| **Tamper-Proof Storage** | Append-only SHA-256 Blockchain, Merkle Tree inclusion proofs, deterministic smart-contract transitions |
| **Deployment** | `Dockerfile`, `docker-compose.yml`, `.env.example` |

---

## Quick Start

### 1. Run Locally
```bash
cd online-voting-system
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```
Open **http://localhost:8000** in your browser.

On first startup, the app automatically seeds a ready-to-use demo election (`GEN-2026`) and sample eligible IDs:
* `AADHAAR`: `1234-5678-9012`
* `VOTER_ID`: `EPIC-2026-001`
* `STUDENT_ID`: `STU-2026-101`
* `EMPLOYEE_ID`: `EMP-2026-888`

### 2. Run Automated Tests
```bash
cd online-voting-system
pytest -v
```

### 3. Run with Docker
```bash
cd online-voting-system
docker compose up --build
```
