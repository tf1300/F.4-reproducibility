#!/usr/bin/env python3
"""
Read robustness.csv and emit sim/params.json for the modeling grid.

Expected CSV columns (case-insensitive):
  - Transform    (e.g., Clean, MP3 128 kbps, EQ ±6 dB, Tempo ±3%)
  - Recall       (float; 0..1)
  - FPR          (optional float; 0..1)

Outputs JSON with keys used by sim/run_grid.py:
{
  "detection": {
    "recall_base": <mean recall over non-tempo rows>,
    "recall_tempo": <mean recall over tempo rows or recall_base if none>,
    "fpr": <max FPR across rows (0 if absent)>,
    "tau": <from calibration.json if present, else --tau/0.02587>,
    "alpha": <from calibration.json if present, else --alpha/0.02>,
    "transforms": [{"name","recall","fpr","is_tempo"}, ...]
  },
  "econ": {
    "R": <default 1.0>,
    "royalty_rate": <default 0.1>
  },
  "grid": {
    "F_values": [1,3,10],
    "p": {"min":0.0,"max":1.0,"n":51},
    "C": {"min":0.0,"max":0.5,"n":51},
    "ce": {"min":0.0,"max":0.5,"n":51}
  },
  "seed": <int>
}
"""
import argparse, csv, json, math, os, re, sys
from statistics import mean

NUM_RE = re.compile(r"[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?")

def parse_float(val, default=None):
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    # tolerate inputs like "~1.00", "≈ 0", etc.
    m = NUM_RE.search(s.replace("~", "").replace("≈", ""))
    if not m:
        return default
    try:
        return float(m.group(0))
    except Exception:
        return default

def load_calibration(path, fallback_tau, fallback_alpha):
    if path and os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                j = json.load(f)
            tau = float(j.get("tau", fallback_tau))
            alpha = float(j.get("alpha", fallback_alpha))
            return tau, alpha
        except Exception:
            pass
    return fallback_tau, fallback_alpha

def is_tempo_row(name: str) -> bool:
    n = name.lower()
    return "tempo" in n or "time-stretch" in n or "% speed" in n

def main():
    ap = argparse.ArgumentParser(description="Extract modeling params from robustness.csv")
    ap.add_argument("csv_in", help="Path to artifacts/robustness.csv")
    ap.add_argument("json_out", help="Path to write sim/params.json")
    ap.add_argument("--calibration", default="calibration.json",
                    help="Calibration file containing tau/alpha (default: calibration.json if present)")
    ap.add_argument("--tau", type=float, default=0.02587, help="Fallback tau if calibration not found")
    ap.add_argument("--alpha", type=float, default=0.02, help="Fallback alpha if calibration not found")
    ap.add_argument("--royalty-rate", type=float, default=0.10, help="Royalty rate r (fraction of R)")
    ap.add_argument("--R", type=float, default=1.0, help="Revenue scale R")
    ap.add_argument("--C-max", type=float, default=0.5, help="Max licensing cost C as fraction of R")
    ap.add_argument("--ce-max", type=float, default=0.5, help="Max evasion cost c_e as fraction of R")
    ap.add_argument("--grid-n", type=int, default=51, help="Grid points per axis")
    ap.add_argument("--F", type=float, nargs="+", default=[1, 3, 10], help="Penalty multipliers")
    ap.add_argument("--seed", type=int, default=42, help="Random seed for sim")
    args = ap.parse_args()

    # Load CSV
    rows = []
    with open(args.csv_in, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        # normalize headers
        headers = {h.lower(): h for h in r.fieldnames or []}
        tf = headers.get("transform") or headers.get("transform ")
        rf = headers.get("recall")
        ff = headers.get("fpr")
        if not tf or not rf:
            print("ERROR: CSV must have Transform and Recall columns", file=sys.stderr)
            sys.exit(1)
        for row in r:
            name = (row.get(tf) or "").strip()
            rec = parse_float(row.get(rf), default=None)
            fpr = parse_float(row.get(ff), default=None) if ff else None
            if name == "" or rec is None:
                continue
            rows.append({"name": name, "recall": max(0.0, min(1.0, rec)), "fpr": None if fpr is None else max(0.0, min(1.0, fpr))})

    if not rows:
        print("ERROR: no usable rows in CSV", file=sys.stderr)
        sys.exit(1)

    # Classify tempo vs base
    tempo_recs = [r["recall"] for r in rows if is_tempo_row(r["name"])]
    base_recs  = [r["recall"] for r in rows if not is_tempo_row(r["name"])]

    recall_base = mean(base_recs) if base_recs else mean([r["recall"] for r in rows])
    recall_tempo = mean(tempo_recs) if tempo_recs else recall_base

    # Aggregate FPR
    fprs = [r["fpr"] for r in rows if r["fpr"] is not None]
    fpr = max(fprs) if fprs else 0.0

    tau, alpha = load_calibration(args.calibration, args.tau, args.alpha)

    out = {
        "detection": {
            "recall_base": round(recall_base, 6),
            "recall_tempo": round(recall_tempo, 6),
            "fpr": round(fpr, 8),
            "tau": tau,
            "alpha": alpha,
            "transforms": [
                {
                    "name": r["name"],
                    "recall": r["recall"],
                    "fpr": (0.0 if r["fpr"] is None else r["fpr"]),
                    "is_tempo": is_tempo_row(r["name"])
                }
                for r in rows
            ]
        },
        "econ": {
            "R": args.R,
            "royalty_rate": args.royalty_rate
        },
        "grid": {
            "F_values": args.F,
            "p":  {"min": 0.0, "max": 1.0, "n": int(args.grid_n)},
            "C":  {"min": 0.0, "max": float(args.C_max), "n": int(args.grid_n)},
            "ce": {"min": 0.0, "max": float(args.ce_max), "n": int(args.grid_n)}
        },
        "seed": int(args.seed)
    }

    # Ensure output dir exists
    os.makedirs(os.path.dirname(os.path.abspath(args.json_out)) or ".", exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    # Brief stdout summary
    print(f"OK: recall_base={out['detection']['recall_base']}, recall_tempo={out['detection']['recall_tempo']}, fpr={out['detection']['fpr']}")
    print(f"Wrote {args.json_out}")

if __name__ == "__main__":
    main()
