#!/usr/bin/env python3
import json, argparse, hashlib, time
from pathlib import Path
from thesis.watermark.decode import decode_file

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", help="Path to *encoded* (watermarked) WAV")
    ap.add_argument("--track-id", required=True, help="e.g., 0xA1A2A3A4A5A6A7A8")
    ap.add_argument("--secret-hex", required=True, help="32-byte hex secret used at embed time")
    ap.add_argument("--calib", default="thesis/watermark/calibration.json")
    ap.add_argument("--algo-version", default="prf-win-v1")
    ap.add_argument("--signer", default="oracle @node-01")
    ap.add_argument("--key-version", type=int, default=1)
    ap.add_argument("--status", default="provisional")
    ap.add_argument("--out", default="artifacts/manifest.json")
    args = ap.parse_args()

    calib = json.loads(Path(args.calib).read_text())
    secret = bytes.fromhex(args.secret_hex.replace("0x",""))
    track_id_int = int(args.track_id, 16)

    res = decode_file(
        args.audio, track_id_int, secret,
        tau=calib["tau"], win_s=calib["win_s"], hop_s=calib["hop_s"],
        band=tuple(calib["band_hz"])
    )
    windows = [{"start_ms": s, "end_ms": e} for (s, e) in res["segments_ms"]]

    manifest = {
        "track_id": args.track_id,
        "windows": windows,
        "algo_version": args.algo_version,
        "calibration": {k: calib[k] for k in ["tau","alpha","sr","win_s","hop_s","band_hz"]},
        "audio_sha256": sha256_file(Path(args.audio)),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "signer": args.signer,
        "key_version": args.key_version,
        "status": args.status
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(manifest, indent=2))
    print(args.out)

if __name__ == "__main__":
    main()