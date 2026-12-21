"""FastAPI entrypoint for the CivicTrust Cryptographic Online Voting System."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.db import db_manager
from backend.routes import admin, auth, ballots
from backend.services.election_service import seed_demo_data_if_empty

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db_manager.init_all()
    id_db = db_manager.IdentitySession()
    bal_db = db_manager.BallotSession()
    try:
        seed_demo_data_if_empty(id_db, bal_db)
    finally:
        id_db.close()
        bal_db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "End-to-end verifiable online voting platform implementing 5-phase voting: "
        "Eligibility Verification, MFA + OpenCV Biometrics, Chaum Blind Signature Decoupling, "
        "Client-Side Paillier Encryption + ZKPs, and Shamir Threshold Homomorphic Tallying "
        "on an immutable SHA-256 Merkle Blockchain."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin.router)
app.include_router(auth.router)
app.include_router(ballots.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": settings.app_name}


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
