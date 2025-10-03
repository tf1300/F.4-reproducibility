#!/usr/bin/env python3
import argparse, json, math, os, re, sys, csv
from collections import defaultdict

HEX_ADDR_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")

def eprint(*a): print(*a, file=sys.stderr)

def load_json(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        eprint(f"ERROR: cannot read JSON {path}: {e}")
        sys.exit(1)

def to_str_key(x):
    # normalize source_id to string keys
    if isinstance(x, (int, float)):  # 1.0 → "1"
        if isinstance(x, float) and x.is_integer():
            return str(int(x))
        return str(x)
    return str(x)

def get_wallet(registry, source_id):
    s = to_str_key(source_id)
    # try exact string key
    if s in registry:
        return registry[s]
    # try raw key if present
    if source_id in registry:
        return registry[source_id]
    return None

def validate_wallet(addr: str, strict=False):
    if not isinstance(addr, str) or not HEX_ADDR_RE.match(addr):
        return False
    if strict:
        try:
            # optional EIP-55 check when strict and eth_utils is available
            from eth_utils import to_checksum_address
            return addr == to_checksum_address(addr)
        except Exception:
            # if eth_utils not installed, fall back to hex shape check only
            return HEX_ADDR_RE.match(addr) is not None
    return True

def largest_remainder_bps(weights, total_bps=10000):
    total = sum(weights.values())
    if total <= 0:
        eprint("ERROR: total weight is zero; nothing to allocate.")
        sys.exit(1)
    # initial floors + remainders
    floors = {}
    rema = {}
    for k, w in weights.items():
        exact = (w * total_bps) / total
        floors[k] = int(math.floor(exact))
        rema[k] = exact - floors[k]
    allocated = sum(floors.values())
    # distribute leftovers by largest remainder
    leftover = total_bps - allocated
    for k in sorted(rema.keys(), key=lambda x: rema[x], reverse=True)[:leftover]:
        floors[k] += 1
    return floors  # sums exactly to total_bps

def parse_args():
    ap = argparse.ArgumentParser(
        description="Build split.csv (wallet,bps) from a manifest and a registry."
    )
    ap.add_argument("manifest", help="Path to artifacts/manifest.json")
    ap.add_argument("out_csv", help="Path to write artifacts/split.csv")
    ap.add_argument("--registry", default="registry/source_wallets.json",
                    help="Path to registry JSON mapping source_id -> wallet")
    ap.add_argument("--millis-per-window", type=int, default=int(os.environ.get("MILLIS_PER_WINDOW", 1000)),
                    help="Default ms per detection window if duration is absent (default: 1000)")
    ap.add_argument("--payee-cap", type=int, default=int(os.environ.get("PAYEE_CAP", 50)),
                    help="Max number of payees; keep top by weight (default: 50)")
    ap.add_argument("--strict-checksum", action="store_true",
                    help="Enforce EIP-55 checksum if eth_utils is available")
    return ap.parse_args()

def main():
    args = parse_args()
    man = load_json(args.manifest)
    reg = load_json(args.registry)

    windows = man.get("windows", [])
    if not isinstance(windows, list):
        eprint("ERROR: manifest.windows missing or not a list.")
        sys.exit(1)
    if len(windows) == 0:
        eprint("ERROR: manifest has zero windows; cannot build split.")
        sys.exit(1)

    # Aggregate per-source weights (ms) and counts
    weight_ms = defaultdict(int)
    counts = defaultdict(int)

    # manifest-level fallback (legacy path)
    manifest_track = man.get("track_id")

    for w in windows:
        if not isinstance(w, dict):
            continue

        # Derive a source_id in priority order; last resort: manifest.track_id
        sid = (
            w.get("source_id")
            or w.get("id")
            or w.get("track_id")
            or manifest_track
        )
        if not sid:
            eprint("ERROR: window missing source_id/id/track_id and no manifest.track_id fallback")
            sys.exit(1)

        # Normalize and store back for downstream use
        if isinstance(sid, int):
            sid = f"0x{sid:016X}"
        else:
            sid = str(sid)
        w["source_id"] = sid  # make explicit

        # Duration: prefer explicit, else start/end, else --millis-per-window
        dur = None
        for key in ("duration_ms", "millis", "duration"):
            v = w.get(key)
            if isinstance(v, (int, float)) and v >= 0:
                dur = int(round(v))
                break
        if dur is None:
            s_ms = w.get("start_ms"); e_ms = w.get("end_ms")
            if isinstance(s_ms, (int, float)) and isinstance(e_ms, (int, float)) and e_ms >= s_ms:
                dur = int(round(e_ms - s_ms))
            else:
                dur = args.millis_per_window

        weight_ms[sid] += max(0, int(dur))
        counts[sid] += 1

    # If too many payees, keep top by weight
    items = sorted(weight_ms.items(), key=lambda kv: kv[1], reverse=True)
    if len(items) > args.payee_cap:
        kept = dict(items[:args.payee_cap])
        dropped = items[args.payee_cap:]
        eprint(f"INFO: payee-cap triggered ({args.payee_cap}); dropping {len(dropped)} lowest-weight sources.")
        weight_ms = kept
        # adjust counts accordingly (best-effort)
        counts = {sid: counts[sid] for sid in weight_ms.keys()}

    # Map to wallets
    mapping = {}
    for sid in weight_ms.keys():
        wallet = get_wallet(reg, sid)
        if wallet is None:
            eprint(f"ERROR: no wallet mapping for source_id={sid!r} in registry {args.registry}")
            sys.exit(1)
        if not validate_wallet(wallet, strict=args.strict_checksum):
            eprint(f"ERROR: invalid wallet address for source_id={sid!r}: {wallet}")
            sys.exit(1)
        mapping[sid] = wallet

    # Allocate BPS that sum to 10000
    bps_by_sid = largest_remainder_bps(weight_ms, total_bps=10000)
    sum_bps = sum(bps_by_sid.values())
    assert sum_bps == 10000, f"internal error: sum_bps={sum_bps}"

    # Prepare rows: wallet,bps (contract parser expects these two; header included)
    rows = []
    for sid, wallet in mapping.items():
        rows.append((wallet, bps_by_sid[sid]))

    # Sort by bps desc for determinism (then by wallet)
    rows.sort(key=lambda x: (-x[1], x[0].lower()))

    # Write CSV
    out_dir = os.path.dirname(os.path.abspath(args.out_csv))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["wallet", "bps"])
        for wallet, bps in rows:
            w.writerow([wallet, str(int(bps))])

    # Human-readable summary to stderr + gate line to stdout for your runner
    total_ms = sum(weight_ms.values())
    eprint(f"OK: payees={len(rows)} total_ms={total_ms} ms")
    # the runner greps for this:
    print("sum_bps=10000")

if __name__ == "__main__":
    main()
