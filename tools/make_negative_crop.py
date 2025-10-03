#!/usr/bin/env python3
# tools/make_negative_crop.py
import json, wave, struct
from pathlib import Path

CALIB = Path("thesis/watermark/calibration.json")
OUT   = Path("artifacts/crop_negative.wav")

def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    calib = json.loads(CALIB.read_text())
    win_s = float(calib.get("win_s", 2.0))
    sr    = int(calib.get("sr", 44100))

    dur_s = max(0.25, 0.5 * win_s)     # strictly < win_s
    nframes = int(dur_s * sr)

    # 16-bit PCM silence
    with wave.open(str(OUT), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)              # 16-bit
        w.setframerate(sr)
        silence_frame = struct.pack("<h", 0)
        w.writeframes(silence_frame * nframes)

    print(f"Wrote {OUT} ({dur_s:.3f}s) < win_s={win_s:.3f}s @ {sr} Hz")

if __name__ == "__main__":
    main()