import json
from fastapi.testclient import TestClient
from thesis.watermark.decoder_service import app

def test_decode_response_shape(tmp_path):
    client = TestClient(app)
    # Minimal 0.5*win_s negative sample guarantees zero windows
    # (Assumes calibration.json present and loaded at startup)
    import json as _json
    from pathlib import Path
    cal = _json.loads(Path("thesis/watermark/calibration.json").read_text())
    import numpy as np, soundfile as sf
    sr = 44100
    dur = max(0.25, 0.5*float(cal["win_s"]))
    x = np.zeros(int(sr*dur), dtype="float32")
    wav = tmp_path/"neg.wav"
    sf.write(wav, x, sr)

    r = client.post("/decode", files={"file": ("neg.wav", wav.read_bytes(), "audio/wav")})
    assert r.status_code == 200
    out = r.json()
    for k in ("windows", "segments", "meta"):
        assert k in out
    assert isinstance(out["windows"], list)
    assert isinstance(out["segments"], list)
    m = out["meta"]
    for k in ("algo_version","tau","alpha","win_s","hop_s","band_hz"):
        assert k in m