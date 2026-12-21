"""Immutable SHA-256 Blockchain Ledger, Merkle Trees, and Smart-Contract Tally State."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


def canonical_json(obj: Any) -> str:
    """Deterministic JSON serialization for cryptographic hashing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def compute_merkle_root(hashes: List[str]) -> str:
    """Compute SHA-256 Merkle root over a list of transaction hashes."""
    if not hashes:
        return sha256_hex("EMPTY_MERKLE_TREE")
    level = list(hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: List[str] = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}:{level[i + 1]}"
            next_level.append(sha256_hex(combined))
        level = next_level
    return level[0]


def get_merkle_proof(hashes: List[str], target_index: int) -> List[Dict[str, str]]:
    """Generate a Merkle inclusion proof for `hashes[target_index]`."""
    if not hashes or not (0 <= target_index < len(hashes)):
        return []
    proof: List[Dict[str, str]] = []
    level = list(hashes)
    idx = target_index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        is_right = idx % 2 == 1
        sibling_idx = idx - 1 if is_right else idx + 1
        proof.append({
            "position": "left" if is_right else "right",
            "hash": level[sibling_idx],
        })
        next_level: List[str] = []
        for i in range(0, len(level), 2):
            next_level.append(sha256_hex(f"{level[i]}:{level[i + 1]}"))
        level = next_level
        idx //= 2
    return proof


def verify_merkle_proof(leaf_hash: str, proof: List[Dict[str, str]], merkle_root: str) -> bool:
    """Verify a Merkle inclusion proof against a block's Merkle root."""
    current = leaf_hash
    for step in proof:
        sibling = step.get("hash", "")
        pos = step.get("position")
        if pos == "left":
            current = sha256_hex(f"{sibling}:{current}")
        elif pos == "right":
            current = sha256_hex(f"{current}:{sibling}")
        else:
            return False
    return current == merkle_root


@dataclass
class Block:
    index: int
    timestamp: str
    prev_hash: str
    transactions: List[Dict[str, Any]]
    merkle_root: str
    contract_state_hash: str
    block_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "prev_hash": self.prev_hash,
            "transactions": self.transactions,
            "merkle_root": self.merkle_root,
            "contract_state_hash": self.contract_state_hash,
            "block_hash": self.block_hash,
        }


def compute_tx_hash(tx: Dict[str, Any]) -> str:
    return sha256_hex(canonical_json(tx))


def compute_block_hash(
    index: int,
    timestamp: str,
    prev_hash: str,
    merkle_root: str,
    contract_state_hash: str,
) -> str:
    payload = canonical_json({
        "index": index,
        "timestamp": timestamp,
        "prev_hash": prev_hash,
        "merkle_root": merkle_root,
        "contract_state_hash": contract_state_hash,
    })
    return sha256_hex(payload)


def create_block(
    index: int,
    timestamp: str,
    prev_hash: str,
    transactions: List[Dict[str, Any]],
    contract_state: Dict[str, Any],
) -> Block:
    tx_hashes = [tx.get("tx_hash") or compute_tx_hash(tx) for tx in transactions]
    merkle_root = compute_merkle_root(tx_hashes)
    contract_state_hash = sha256_hex(canonical_json(contract_state))
    block_hash = compute_block_hash(
        index=index,
        timestamp=timestamp,
        prev_hash=prev_hash,
        merkle_root=merkle_root,
        contract_state_hash=contract_state_hash,
    )
    return Block(
        index=index,
        timestamp=timestamp,
        prev_hash=prev_hash,
        transactions=transactions,
        merkle_root=merkle_root,
        contract_state_hash=contract_state_hash,
        block_hash=block_hash,
    )


def verify_chain(blocks: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
    """Verify full cryptographic integrity of an ordered list of blockchain blocks."""
    if not blocks:
        return True, None

    expected_prev = "0" * 64
    for pos, blk in enumerate(blocks):
        if blk["index"] != pos:
            return False, f"Block index mismatch at position {pos}: got {blk['index']}"
        if blk["prev_hash"] != expected_prev:
            return False, f"Broken prev_hash link at block {pos}"

        txs = blk["transactions"]
        tx_hashes: List[str] = []
        for tx in txs:
            # Verify transaction hash if present
            stored_tx_hash = tx.get("tx_hash")
            tx_body = {k: v for k, v in tx.items() if k != "tx_hash"}
            recomputed_tx_hash = compute_tx_hash(tx_body)
            if stored_tx_hash and stored_tx_hash != recomputed_tx_hash:
                return False, f"Tampered transaction detected in block {pos}"
            tx_hashes.append(stored_tx_hash or recomputed_tx_hash)

        recomputed_merkle = compute_merkle_root(tx_hashes)
        if recomputed_merkle != blk["merkle_root"]:
            return False, f"Merkle root mismatch at block {pos}"

        recomputed_hash = compute_block_hash(
            index=blk["index"],
            timestamp=blk["timestamp"],
            prev_hash=blk["prev_hash"],
            merkle_root=blk["merkle_root"],
            contract_state_hash=blk["contract_state_hash"],
        )
        if recomputed_hash != blk["block_hash"]:
            return False, f"Block hash mismatch at block {pos}"

        expected_prev = blk["block_hash"]

    return True, None
