#!/usr/bin/env python3
"""
tools/check_robustness.py

Validate robustness gates from artifacts/robustness.csv.

Expected CSV columns (case/spacing ignored):
  transform, param, windows_total, windows_detected, recall, fpr

Gates (defaults):
  - clean (param=none):           recall >= 0.90
  - mp3 (128k, 256k):             recall >= 0.90
  - eq (hs+6dB, hs-6dB):          recall >= 0.90
  - ALL rows:                     fpr    <= 0.001
  - tempo (atempo=1.03, 0.97):    recall >= 0.50  (warn-only unless --strict-tempo)

Exit codes:
  0 = pass (may include warnings)
  2 = fail (any hard gate failed or required rows missing)
"""

from __future__ import annotations
import argparse, csv, sys, math
from collections import defaultdict
from pathlib import Path
from typing import Dict, Tuple

Row = Dict[str, str]

def canon(s: str) -> str:
    return (s or "").strip().lower().replace(" ", "")

def parse_float(x: str) -> float:
    try:
        return float(str(x).strip())
    except Exception:
        return float("nan")

def read_rows(csv_path: Path) -> list[Row]:
    if not csv_path.exists():
        sys.stderr.write(f"[ERR] CSV not found: {csv_path}\n")
        sys.exit(2)
    rows = []
    with csv_path.open(newline="") as f:
        r = csv.DictReader(f)
        # normalize headers
        norm_map = {h: canon(h) for h in r.fieldnames or []}
        for raw in r:
            row = {norm_map.get(k, k): v for k, v in raw.items()}
            rows.append(row)
    return rows

def aggregate(rows: list[Row]) -> Dict[Tuple[str,str], Dict[str,float]]:
    """
    Aggregate per (transform,param).
    recall is recomputed from summed windows; fpr is checked per-row later.
    """
    agg = defaultdict(lambda: dict(total=0.0, detected=0.0))
    for row in rows:
        t = canon(row.get("transform") or row.get("transformation") or "")
        p = canon(row.get("param") or "")
        wt = parse_float(row.get("windows_total", "nan"))
        wd = parse_float(row.get("windows_detected", "nan"))
        if not (math.isfinite(wt) and math.isfinite(wd)):
            continue
        agg[(t,p)]["total"] += wt
        agg[(t,p)]["detected"] += wd
    # compute recall
    for key, v in agg.items():
        total = v["total"]
        v["recall"] = (v["detected"] / total) if total > 0 else float("nan")
    return agg

def all_fpr_ok(rows: list[Row], max_fpr: float, ignore_transforms: set[str]) -> Tuple[bool, list[str]]:
    bad = []
    for i, row in enumerate(rows):
        fpr = parse_float(row.get("fpr", "nan"))
        t = canon(row.get("transform") or row.get("transformation") or "")
        if t in ignore_transforms:
            continue
        p = canon(row.get("param") or "")
        if math.isfinite(fpr) and fpr > max_fpr:
            bad.append(f"{t or '?'}:{p or '?'} fpr={fpr:.6f} > {max_fpr:.6f}")
    return (len(bad) == 0, bad)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="artifacts/robustness.csv", help="path to robustness.csv")
    ap.add_argument("--min-clean", type=float, default=0.90)
    ap.add_argument("--min-mp3", type=float, default=0.90)
    ap.add_argument("--min-eq", type=float, default=0.90)
    ap.add_argument("--min-tempo", type=float, default=0.50, help="warn-only unless --strict-tempo")
    ap.add_argument("--max-fpr", type=float, default=1e-3)
    ap.add_argument("--strict-tempo", action="store_true", help="treat tempo gate as failure")
    ap.add_argument("--exclude-transforms", nargs="*", default=[], help="Transforms to skip entirely (e.g., tempo)")
    ap.add_argument("--ignore-fpr-transforms", nargs="*", default=[], help="Transforms whose FPR is not enforced (e.g., tempo)")
    args = ap.parse_args()

    rows = read_rows(Path(args.csv))
    exclude = set(canon(t) for t in args.exclude_transforms)
    if exclude:
        rows = [
            r for r in rows
            if canon(r.get("transform") or r.get("transformation") or "") not in exclude
        ]
    agg = aggregate(rows)

    # helpers to fetch aggregated recall
    def need(transform: str, param: str) -> float:
        key = (canon(transform), canon(param))
        if key not in agg:
            raise KeyError(f"missing row for {transform}:{param}")
        return agg[key]["recall"]

    failures = []
    warnings = []

    # FPR gate (all rows)
    ok_fpr, bads = all_fpr_ok(
        rows,
        args.max_fpr,
        ignore_transforms=set(canon(t) for t in args.ignore_fpr_transforms),
    )
    if not ok_fpr:
        failures.append("FPR gate failed:\n  - " + "\n  - ".join(bads))

    # Clean
    try:
        r = need("clean", "none")
        if not (math.isfinite(r) and r >= args.min_clean):
            failures.append(f"clean recall {r:.4f} < {args.min_clean:.2f}")
    except KeyError as e:
        failures.append(str(e))

    # MP3
    for param in ("128k", "256k"):
        try:
            r = need("mp3", param)
            if not (math.isfinite(r) and r >= args.min_mp3):
                failures.append(f"mp3 {param} recall {r:.4f} < {args.min_mp3:.2f}")
        except KeyError as e:
            failures.append(str(e))

    # EQ
    for param in ("hs+6db", "hs-6db"):
        try:
            r = need("eq", param)
            if not (math.isfinite(r) and r >= args.min_eq):
                failures.append(f"eq {param} recall {r:.4f} < {args.min_eq:.2f}")
        except KeyError as e:
            failures.append(str(e))

    # Tempo (warn by default)
    if "tempo" not in exclude:
        for param in ("atempo=1.03", "atempo=0.97"):
            try:
                r = need("tempo", param)
                if not (math.isfinite(r) and r >= args.min_tempo):
                    msg = f"tempo {param} recall {r:.4f} < {args.min_tempo:.2f}"
                    (failures if args.strict_tempo else warnings).append(msg)
            except KeyError as e:
                (failures if args.strict_tempo else warnings).append(str(e))

    # Pretty print summary
    print("\n== Robustness gates ==")
    print(f"CSV: {args.csv}")
    def show(transform, param):
        key = (canon(transform), canon(param))
        v = agg.get(key)
        if not v:
            print(f"  {transform}:{param:<12}  MISSING")
        else:
            print(f"  {transform}:{param:<12}  recall={v['recall']:.4f}  (detected={int(v['detected'])}/{int(v['total'])})")
    show("clean", "none")
    for p in ("128k", "256k"): show("mp3", p)
    for p in ("hs+6dB", "hs-6dB"): show("eq", p)
    for p in ("atempo=1.03", "atempo=0.97"): show("tempo", p)

    # Report
    if warnings:
        print("\n[WARN]")
        for w in warnings:
            print(" -", w)
    if failures:
        print("\n[FAIL]")
        for f in failures:
            print(" -", f)
        sys.exit(2)

    print("\n[PASS] All hard gates satisfied.")
    sys.exit(0)

if __name__ == "__main__":
    main()
