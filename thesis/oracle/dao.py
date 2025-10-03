# thesis/oracle/dao.py
from __future__ import annotations
import json, hashlib, asyncio
from typing import Any, Dict, Optional, Tuple
import asyncpg

def canonical_json_bytes(obj: Dict[str, Any]) -> bytes:
    # Stable serialization for hashing/signing
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")

def compute_payload_hash(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()

class DetectionRunsDAO:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    @classmethod
    async def create(cls, dsn: str) -> "DetectionRunsDAO":
        pool = await asyncpg.create_pool(dsn, statement_cache_size=0)
        return cls(pool)

    async def insert_if_absent(
        self,
        *,
        payload_hash: str,
        cid: Optional[str],
        audio_sha256: str,
        track_id: str,
        algo_version: str,
        calibration_json: Dict[str, Any],
        windows: List[Dict[str, Any]],
        signer: str,
        key_version: int,
    ) -> Tuple[bool, Optional[int], str]:
        """
        Returns: (inserted, row_id, payload_hash)
        inserted=False means idempotent (already present).
        """
        

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                try:
                    row = await conn.fetchrow(
                        """
                        INSERT INTO evidence_manifest
                          (payload_hash, cid, audio_sha256, track_id, algo_version, calibration, windows, signer, key_version, status)
                        VALUES
                          ($1, $2, $3, $4, $5, $6::jsonb, $7::jsonb, $8, $9, 'provisional')
                        RETURNING id
                        """,
                        payload_hash,
                        cid,
                        audio_sha256,
                        track_id,
                        algo_version,
                        json.dumps(calibration_json),
                        json.dumps([w.dict() for w in windows]),
                        signer,
                        key_version,
                    )
                except asyncpg.exceptions.UniqueViolationError:
                    row = None # Indicate that no new row was inserted due to conflict
        if row:
            return True, int(row["id"]), payload_hash

        # Idempotent path: fetch existing row id
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id FROM evidence_manifest WHERE payload_hash = $1",
                payload_hash,
            )
        return False, (int(row["id"]) if row else None), payload_hash
