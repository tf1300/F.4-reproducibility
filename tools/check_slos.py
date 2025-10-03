#!/usr/bin/env python3
import re, sys, math, argparse, requests

METRIC = "wm_decode_seconds_bucket"

def fetch(url):
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.text

def parse_buckets(text):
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
        print(f"[ERR] No {METRIC} found in metrics", file=sys.stderr)
        sys.exit(2)
    return dict(sorted(buckets.items()))

def quantile(buckets, q):
    total = list(buckets.values())[-1]
    tgt = q * total
    for le, cum in buckets.items():
        if cum >= tgt:
            return le
    return math.inf

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics-url", default="http://localhost:9465/metrics")
    ap.add_argument("--max-p99", type=float, default=0.20, help="seconds")
    ap.add_argument("--max-p95", type=float, default=0.15, help="seconds")
    ap.add_argument("--max-p50", type=float, default=0.10, help="seconds")
    args = ap.parse_args()

    b = parse_buckets(fetch(args.metrics_url))
    p50 = quantile(b, 0.50); p95 = quantile(b, 0.95); p99 = quantile(b, 0.99)
    print(f"p50={p50:.3f}s p95={p95:.3f}s p99={p99:.3f}s")

    fails = []
    if p99 > args.max_p99: fails.append(f"p99 {p99:.3f}s > {args.max_p99:.3f}s")
    if p95 > args.max_p95: fails.append(f"p95 {p95:.3f}s > {args.max_p95:.3f}s")
    if p50 > args.max_p50: fails.append(f"p50 {p50:.3f}s > {args.max_p50:.3f}s")

    if fails:
        print("[FAIL] SLOs:", "; ".join(fails))
        sys.exit(2)
    print("[PASS] SLOs within thresholds.")
    sys.exit(0)

if __name__ == "__main__":
    main()
