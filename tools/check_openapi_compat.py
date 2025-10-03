#!/usr/bin/env python3
import sys, json, argparse
from pathlib import Path

def load(p): return json.loads(Path(p).read_text())

def paths_methods(spec):
    out = set()
    for path, methods in (spec.get("paths") or {}).items():
        for m in methods.keys():
            out.add((path, m.lower()))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default="docs/openapi.oracle.baseline.json")
    ap.add_argument("--current",  default="docs/openapi.oracle.json")
    ap.add_argument("--ignore", nargs="*", default=[], help="paths to ignore")
    args = ap.parse_args()

    base = load(args.baseline)
    curr = load(args.current)
    b = {(p,m) for (p,m) in paths_methods(base) if p not in args.ignore}
    c = {(p,m) for (p,m) in paths_methods(curr) if p not in args.ignore}

    missing = sorted(b - c)
    if missing:
        print("[FAIL] Missing endpoints since baseline:")
        for p,m in missing: print(f" - {m.upper()} {p}")
        sys.exit(2)

    print("[PASS] OpenAPI is backward compatible wrt baseline (paths/methods).")
    sys.exit(0)

if __name__ == "__main__":
    main()