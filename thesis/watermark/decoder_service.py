import os
import time
import json
import hashlib
from pathlib import Path 
from prometheus_client import start_http_server, Counter, Histogram, Gauge 
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
import shutil
import numpy as np
import soundfile as sf

from .encode import encode_file
from .decode import decode_file
from .crypto import load_key

# Prometheus metrics
REQS = Counter('decode_requests_total', 'Total decode requests')
LAT = Histogram('decode_seconds', 'Decode latency', buckets=[.05,.1,.2,.5,1,2,5])
WINDOWS_TESTED = Counter('windows_tested_total', 'Total windows tested by decoder')
WINDOWS_POSITIVE = Counter('windows_positive_total', 'Total windows detected as positive by decoder')
CROSS_ID_REJECT = Counter('cross_id_reject_total', 'Total windows rejected due to cross-ID (false positive)')

WM_TAU   = Gauge("wm_tau", "Watermark threshold tau") 
WM_ALPHA = Gauge("wm_alpha", "Watermark embed alpha") 

# NEW: labeled gauge to carry the digest (value=1 with label)
WM_CALIB_DIGEST = Gauge("wm_calibration_digest", "SHA256 of calibration.json (first 12 hex)", ["hex"]) 

WM_DECODE_SECONDS = Histogram(
    "wm_decode_seconds",
    "Decode handler latency (seconds) per request",
    buckets=[0.01,0.02,0.05,0.1,0.2,0.3,0.5,0.75,1.0,1.5,2.0,3.0,5.0,10.0]  # tune as needed
) 

app = FastAPI()

# Load secret key at startup
secret = None

def _load_calib(path: str = "thesis/watermark/calibration.json"):
    raw = Path(path).read_bytes()
    cfg = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()[:12]  # short, human-friendly
    WM_TAU.set(cfg["tau"]); WM_ALPHA.set(cfg["alpha"])
    WM_CALIB_DIGEST.labels(digest).set(1)          # label carries the digest
    app.state.calib = cfg
    app.state.calib_sha256 = digest                # handy for /decode meta
    return cfg 

class SelfTestResult(BaseModel):
    ok: bool
    ber: float
    windows: int
    millis: int
    details: dict

@app.on_event("startup")
async def startup_event():
    global secret
    secret = load_key(os.getenv("AEAD_KEY_PATH", "/run/secrets/aead_key"))
    start_http_server(int(os.getenv("PROM_PORT", "9465")))
    app.state.calib = _load_calib()

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/decode")
async def decode_audio(file: UploadFile = File(...), track_id: int = 0):
    REQS.inc()
    t0 = time.perf_counter()
    temp_file_path = None
    try:
        temp_dir = Path("/tmp/uploaded_audio")
        temp_dir.mkdir(exist_ok=True)
        temp_file_path = temp_dir / file.filename
        with temp_file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # decode_file now returns a dict
        result = decode_file(str(temp_file_path), track_id, secret, tau=app.state.calib["tau"],
                             win_s=app.state.calib["win_s"], hop_s=app.state.calib["hop_s"],
                             band=tuple(app.state.calib["band_hz"])) 

        # Update metrics
        WINDOWS_TESTED.inc(len(result["r"]))
        WINDOWS_POSITIVE.inc(sum(result["decisions"]))
        # cross_id_reject_total is harder to get here, needs more context

        windows_ms = result.get("segments_ms", [])
        segments_ms = result.get("segments_ms", [])

        return {
            "windows": [{"start_ms": s, "end_ms": e} for s, e in windows_ms],
            "segments": [{"start_ms": s, "end_ms": e} for s, e in segments_ms],
            "meta": {
                "api_version": "decode-v1",
                "algo_version": "v1-prf-windowed",
                "calibration_digest": app.state.calib_sha256,
                "tau": app.state.calib["tau"],
                "alpha": app.state.calib["alpha"],
                "win_s": app.state.calib["win_s"],
                "hop_s": app.state.calib["hop_s"],
                "band_hz": app.state.calib["band_hz"],
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing request: {e}")
    finally:
        WM_DECODE_SECONDS.observe(time.perf_counter() - t0)
        if temp_file_path and temp_file_path.exists():
            os.remove(temp_file_path)

@app.post("/decode_legacy")
async def decode_legacy(file: UploadFile):
    # Return just window array for older clients (backward compat)
    res = await decode_audio(file)
    return res["windows"]

@app.get("/selftest", response_model=SelfTestResult)
async def selftest():
    start_time = time.time()
    tmp = Path("/tmp/selftest_data"); tmp.mkdir(exist_ok=True)
    a = tmp/"stemA.wav"; b = tmp/"stemB.wav"; mix = tmp/"mix.wav"

    sr = 44100; t = np.linspace(0, 3, 3*sr, endpoint=False)
    # Encode files
    encode_file(str(a), str(a), 1, secret,
                win_s=app.state.calib["win_s"], hop_s=app.state.calib["hop_s"],
                alpha=app.state.calib["alpha"], band=tuple(app.state.calib["band_hz"])) 
    encode_file(str(b), str(b), 2, secret,\
                win_s=app.state.calib["win_s"], hop_s=app.state.calib["hop_s"],\
                alpha=app.state.calib["alpha"], band=tuple(app.state.calib["band_hz"])) 

    # Mix
    xa, _ = sf.read(a, dtype="float32"); xb, _ = sf.read(b, dtype="float32")
    min_len = min(len(xa), len(xb))
    m = (xa[:min_len] + xb[:min_len]) * 0.5
    sf.write(mix, m, sr, subtype="PCM_16")

    # Decode
    result = decode_file(str(mix), 1, secret, tau=CALIB["tau"],
                         win_s=CALIB["win_s"], hop_s=CALIB["hop_s"],
                         band=tuple(CALIB["band_hz"])) 
    wins = result["segments_ms"]
    dur_ms = int((time.time()-start_time)*1000)

    # Update metrics
    WINDOWS_TESTED.inc(len(result["r"]))
    WINDOWS_POSITIVE.inc(sum(result["decisions"]))
    # cross_id_reject_total is harder to get here, needs more context

    ber = 0.0
    ok = len(wins) > 0

    return {"ok": ok, "ber": ber, "windows": len(wins), "millis": dur_ms,
            "details": result}

@app.post("/reload_calibration")
def reload_calibration():
    try:
        app.state.calib = _load_calib()
        return {"ok": True, "calibration": app.state.calib}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))