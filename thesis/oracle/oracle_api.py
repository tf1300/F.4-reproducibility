# ... existing imports ...
import os, time, hmac, hashlib, json
from fastapi import FastAPI, APIRouter, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from thesis.oracle.dao import DetectionRunsDAO, compute_payload_hash, canonical_json_bytes

app = FastAPI(title="Oracle")




# mount artifacts for convenience
app.mount("/artifacts", StaticFiles(directory="artifacts", html=False), name="artifacts")

# Metrics
REPORT_MATCH_TOTAL = Counter("report_match_total", "Total /reportMatch requests")
REPORT_MATCH_IDEMPOTENT_TOTAL = Counter("report_match_idempotent_total", "Idempotent /reportMatch requests")
REPORT_MATCH_PAYLOAD_BYTES = Counter("report_match_payload_bytes_total", "Total payload bytes produced")
REPORT_MATCH_LATENCY = Histogram("report_match_latency_seconds", "Latency for /reportMatch", buckets=(0.02,0.05,0.1,0.2,0.5,1,2,5))
WM_KEY_VERSION = Gauge("wm_key_version", "Active HMAC key version")

# Security / key management
ACTIVE_KEY_VERSION = int(os.getenv("KEY_VERSION", "1"))
WM_KEY_VERSION.set(ACTIVE_KEY_VERSION)
ACTIVE_SECRET_HEX = os.getenv("WATERMARK_KEY_HEX", "").strip()
if not ACTIVE_SECRET_HEX:
    raise RuntimeError("WATERMARK_KEY_HEX is required")
ACTIVE_SECRET = bytes.fromhex(ACTIVE_SECRET_HEX)
ALLOWED_KEYS = {ACTIVE_KEY_VERSION: ACTIVE_SECRET}

@app.on_event("startup")
async def _startup():
    dsn = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/postgres")
    app.state.dao = await DetectionRunsDAO.create(dsn)

@app.get("/")
def root():
    return {"ok": True}

@app.get("/health")
async def health():
    return {
        "ok": True,
        "key_version": app.state.key_version if hasattr(app.state, "key_version") else None,
    }

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

def canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

def hmac_hex(secret: bytes, payload: dict) -> str:
    return hmac.new(secret, canonical_json(payload), hashlib.sha256).hexdigest()

# ---- Types (lightweight) ----
from typing import Optional
from pydantic import BaseModel, Field
class Window(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)
class EvidenceManifest(BaseModel):
    track_id: str
    windows: list[Window]
    algo_version: str
    calibration: dict
    audio_sha256: str
    created_at: str
    signer: str
    key_version: int
    status: str
    cid: Optional[str] = None

# ---- Core endpoint ----

@app.post("/reportMatch")
async def report_match(manifest: EvidenceManifest):
    REPORT_MATCH_TOTAL.inc()
    start_time = time.time()

    payload_hash = compute_payload_hash(manifest.dict())

    inserted, row_id, returned_payload_hash = await app.state.dao.insert_if_absent(
        payload_hash=payload_hash,
        cid=manifest.cid,
        audio_sha256=manifest.audio_sha256,
        track_id=manifest.track_id,
        algo_version=manifest.algo_version,
        calibration_json=manifest.calibration,
        windows=manifest.windows,
        signer=manifest.signer,
        key_version=manifest.key_version,
    )

    if inserted:
        REPORT_MATCH_PAYLOAD_BYTES.inc(len(json.dumps(manifest.dict())))
    else:
        REPORT_MATCH_IDEMPOTENT_TOTAL.inc()

    REPORT_MATCH_LATENCY.observe(time.time() - start_time)

    return {"inserted": inserted, "row_id": row_id, "payload_hash": returned_payload_hash}



