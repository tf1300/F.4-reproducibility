#!/usr/bin/env python3
import argparse, requests, time
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="thesis/watermark/testdata/mix_marked.wav")
    ap.add_argument("--url",  default="http://localhost:8000/decode")
    ap.add_argument("--n",    type=int, default=200)
    args = ap.parse_args()

    data_path = Path(args.file)
    assert data_path.exists(), f"missing file: {data_path}"

    ok = 0
    with data_path.open("rb") as fbin:
        blob = fbin.read()
    for i in range(args.n):
        files = {"file": ("mix_marked.wav", blob, "audio/wav")}
        try:
            r = requests.post(args.url, files=files, timeout=10)
            if r.ok: ok += 1
        except Exception:
            pass
        # tiny pause to avoid hammering
        time.sleep(0.01)
    print(f"sent={args.n} ok={ok}")

if __name__ == "__main__":
    main()