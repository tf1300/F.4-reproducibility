#!/usr/bin/env python3
import argparse, json, sys, re, os

def die(msg, code=1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)

def warn(msg):
    print(f"WARN:  {msg}", file=sys.stderr)

def main():
    ap = argparse.ArgumentParser(description="Validate manifest and registry without running the pipeline.")
    ap.add_argument("--manifest", required=True, help="Path to artifacts/manifest.json")
    ap.add_argument("--registry", required=True, help="Path to registry/source_wallets.json")
    ap.add_argument("--allow-empty-windows", action="store_true",
                    help="Permit manifests with zero windows (default: fail).")
    args = ap.parse_args()

    # ---- Load files
    try:
        with open(args.manifest, "r") as f:
            manifest = json.load(f)
    except Exception as e:
        die(f"Cannot read manifest JSON: {e}")

    try:
        with open(args.registry, "r") as f:
            registry = json.load(f)
    except Exception as e:
        die(f"Cannot read registry JSON: {e}")

    errors = 0

    # ---- Manifest checks
    if "track_id" not in manifest:
        print("ERROR: manifest missing 'track_id'", file=sys.stderr)
        errors += 1

    windows = manifest.get("windows")
    if not isinstance(windows, list):
        print("ERROR: manifest 'windows' missing or not a list", file=sys.stderr)
        errors += 1
        windows = []

    if not args.allow_empty_windows and len(windows) == 0:
        print("ERROR: manifest has zero windows (use --allow-empty-windows to bypass)", file=sys.stderr)
        errors += 1

    # Extract source_ids present in windows
    source_ids = []
    for w in windows:
        if isinstance(w, dict):
            sid = w.get("source_id") or manifest.get("track_id")
            if sid:
                source_ids.append(sid)

    if not source_ids and not args.allow_empty_windows:
        print("ERROR: no source_id or track_id found in manifest", file=sys.stderr)
        errors += 1

    # ---- Registry checks
    if not isinstance(registry, dict) or len(registry) == 0:
        print("ERROR: registry is empty or not an object {source_id: address}", file=sys.stderr)
        errors += 1

    # Basic address shape check (0x + 40 hex). Not enforcing EIP-55 checksum by default.
    addr_re = re.compile(r"^0x[a-fA-F0-9]{40}$")
    bad_keys = [k for k, v in registry.items() if not isinstance(v, str) or not addr_re.match(v)]
    if bad_keys:
        print(f"ERROR: registry has non-hex/invalid addresses for keys: {bad_keys}", file=sys.stderr)
        errors += 1

    # Ensure every source_id in manifest has a wallet
    missing_map = sorted({sid for sid in set(source_ids) if sid not in registry})
    if missing_map:
        print(f"ERROR: missing source_id → wallet mappings: {missing_map}", file=sys.stderr)
        errors += 1

    # Optional niceties
    if "track_id" in manifest and isinstance(manifest.get("track_id"), str) and not manifest["track_id"]:
        warn("track_id is an empty string")

    # ---- Final
    if errors:
        sys.exit(1)
    print("OK: manifest/registry validation passed")

if __name__ == "__main__":
    main()
