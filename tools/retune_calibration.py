#!/usr/bin/env python3
import json, argparse
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="thesis/watermark/calibration.json")
    ap.add_argument("--tau", type=float)
    ap.add_argument("--alpha", type=float)
    ap.add_argument("--win_s", type=float)
    ap.add_argument("--hop_s", type=float)
    ap.add_argument("--band", nargs=2, type=float, metavar=("LOW_HZ","HIGH_HZ"))
    args = ap.parse_args()

    p = Path(args.file)
    cfg = json.loads(p.read_text())
    if args.tau   is not None: cfg["tau"]   = args.tau
    if args.alpha is not None: cfg["alpha"] = args.alpha
    if args.win_s is not None: cfg["win_s"] = args.win_s
    if args.hop_s is not None: cfg["hop_s"] = args.hop_s
    if args.band  is not None: cfg["band_hz"] = [float(args.band[0]), float(args.band[1])]
    p.write_text(json.dumps(cfg, indent=2, sort_keys=True))
    print("wrote", p, "→", json.dumps(cfg, sort_keys=True))

if __name__ == "__main__":
    main()
