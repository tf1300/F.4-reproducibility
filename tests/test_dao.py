import asyncio, os, json, pytest
from thesis.oracle.dao import DetectionRunsDAO, compute_payload_hash

@pytest.mark.asyncio
async def test_insert_idempotent(tmp_path):
    dsn = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/postgres")
    dao = await DetectionRunsDAO.create(dsn)
    payload = {"tokenId": 1, "sources": ["0xA"], "millis": [1000], "algo_version": "prf-win-v1"}
    sig = "deadbeef"
    ins1 = await dao.insert_if_absent(
        manifest_cid=None, payload=payload, signature=sig, key_version=1,
        token_id=1, sources=["0xA"], millis=[1000]
    )
    ins2 = await dao.insert_if_absent(
        manifest_cid=None, payload=payload, signature=sig, key_version=1,
        token_id=1, sources=["0xA"], millis=[1000]
    )
    assert ins1[0] is True and ins2[0] is False
    assert ins1[2] == ins2[2]  # payload_hash
