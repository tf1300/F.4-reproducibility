#!/usr/bin/env python3
import argparse, json, hashlib, subprocess, sys, time, pathlib
def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def ipfs_add(p: pathlib.Path) -> str:
    # relies on your existing ipfs scripts; fallback to ipfs cli
    out = subprocess.check_output(["ipfs","add","-Q",str(p)], text=True).strip()
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=pathlib.Path)
    ap.add_argument("--artifacts", default="artifacts", type=pathlib.Path)
    args = ap.parse_args()
    m = json.loads(args.manifest.read_text())
    m["audio_sha256"] = m.get("audio_sha256") or sha256_file(args.manifest.parent / "audio.wav")
    m.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    tmp = args.artifacts / f"manifest.{int(time.time())}.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(m, indent=2))
    cid = ipfs_add(tmp)
    print(json.dumps({"cid": cid, "audio_sha256": m["audio_sha256"], "path": str(tmp)}, indent=2))
if __name__ == "__main__":
    sys.exit(main())
