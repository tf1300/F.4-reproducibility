#!/usr/bin/env python3
import re, sys, math, argparse, requests
from pathlib import Path

METRIC = "wm_decode_seconds_bucket"

def fetch_metrics(url: str) -> str:
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.text

def parse_buckets(text: str):
    # Matches: wm_decode_seconds_bucket{... le="0.1" ...} 123
    pat = re.compile(rf'^{METRIC}\{{[^}}]*le="([^"]+)"[^}}]*\}}\s+([0-9\.eE+-]+)$')
    buckets = {}
    for line in text.splitlines():
        m = pat.match(line.strip())
        if not m:
            continue
        le_str, val_str = m.groups()
        le = float("inf") if le_str == "+Inf" else float(le_str)
        buckets[le] = float(val_str)
    if not buckets:
        print(f"[ERR] No {METRIC} found in metrics stream", file=sys.stderr)
        sys.exit(2)
    return dict(sorted(buckets.items()))

def quantile_from_cumulative(buckets: dict[float, float], q: float) -> float:
    total = list(buckets.values())[-1]
    target = q * total
    for le, cum in buckets.items():
        if cum >= target:
            return le
    return math.inf

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics-url", default="http://localhost:9465/metrics")
    ap.add_argument("--out", default="docs/SLOS.md")
    args = ap.parse_args()

    text = fetch_metrics(args.metrics_url)
    buckets = parse_buckets(text)
    p50 = quantile_from_cumulative(buckets, 0.50)
    p95 = quantile_from_cumulative(buckets, 0.95)
    p99 = quantile_from_cumulative(buckets, 0.99)

    md = f"""# Decoder SLOs

- p50: **{p50:.3f}s**
- p95: **{p95:.3f}s**
- p99: **{p99:.3f}s**

_Source: Prometheus histogram `{METRIC}` at {args.metrics_url}._
"""
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md)
    print(f"Wrote {out}")

if __name__ == "__main__":
    main()