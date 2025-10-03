from __future__ import annotations

import argparse
import dataclasses
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

# Heavy deps must exist in the decoder container

try:
    import numpy as np
    import soundfile as sf
except Exception as e:  # pragma: no cover (import checked in runtime, not tests)
    # Defer raising until runtime stage so tests that import this file can run with mocks
    _IMPORT_ERROR = e
else:
    _IMPORT_ERROR = None

# Import encode at call-time to keep import-time light for tests


def _import_encode():  # pragma: no cover
    from thesis.watermark.encode import encode_file  # type: ignore
    return encode_file


@dataclasses.dataclass(frozen=True)
class EncodeParams:
    win_s: float = 2.0
    hop_s: float = 1.0
    alpha: float = 0.02
    band_low: float = 3000.0
    band_high: float = 6000.0

    def as_kwargs(self) -> dict:
        return {
            "win_s": self.win_s,
            "hop_s": self.hop_s,
            "alpha": self.alpha,
            "band": (self.band_low, self.band_high),
        }


def parse_track_id(s: str) -> int:
    """Parse track id (hex like 0xABC... or decimal)."""
    s = s.strip()
    base = 16 if s.lower().startswith("0x") else 10
    try:
        val = int(s, base)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"Invalid track id: {s}") from e
    if val < 0:
        raise argparse.ArgumentTypeError("track id must be non-negative")
    return val


def parse_secret_hex(s: str, required_len_bytes: Optional[int] = 32, allow_any_len: bool = False) -> bytes:
    """Parse secret hex string, optionally enforcing exact length in bytes."""
    s = s.strip().lower()
    if s.startswith("0x"):
        s = s[2:]
    if len(s) % 2 != 0:
        raise argparse.ArgumentTypeError("secret hex must have even number of hex digits")
    try:
        b = bytes.fromhex(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError("secret hex contains non-hex characters") from e
    if not allow_any_len and required_len_bytes is not None and len(b) != required_len_bytes:
        raise argparse.ArgumentTypeError(
            f"secret must be exactly {required_len_bytes} bytes; got {len(b)} bytes"
        )
    return b


def mask_hex_secret(secret_hex: str) -> str:
    """Mask secret for logs; keeps prefix/suffix only."""
    s = secret_hex.strip()
    if s.startswith("0x"):
        s = s[2:]
    if len(s) <= 8:
        return "****"
    return f"0x{s[:4]}…{s[-4:]}"


def ensure_libsndfile_ok() -> None:
    """Quick sanity check mirroring the manual recipe."""
    if _IMPORT_ERROR:
        raise RuntimeError(
            f"Missing decoder deps (numpy/soundfile): {_IMPORT_ERROR}"
        )
    # Write a tiny buffer to a temp wav to confirm libsndfile works
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    try:
        x = np.zeros(4410, dtype="float32")
        sf.write(tmp.name, x, 44100)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def generate_sine(path: Path, freq: float, duration_s: float, sr: int, amp: float = 0.2) -> None:
    """Generate a mono sine wave wav file."""
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if sr <= 1000 or sr > 192000:
        raise ValueError("sr must be in a reasonable range (1000..192000)")
    if freq <= 0 or freq >= sr / 2:
        raise ValueError("freq must be in (0, Nyquist)")
    t = np.linspace(0.0, duration_s, int(duration_s * sr), endpoint=False)
    y = amp * np.sin(2 * np.pi * freq * t).astype("float32")
    sf.write(str(path), y, sr)


def encode_wm(in_wav: Path, out_wav: Path, track_id: int, secret: bytes, params: EncodeParams) -> None:
    encode_file = _import_encode()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    encode_file(str(in_wav), str(out_wav), track_id=track_id, secret=secret, **params.as_kwargs())


def build_ffmpeg_mix_cmd(stem_paths: Iterable[Path], out_path: Path) -> List[str]:
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p in stem_paths:
        cmd += ["-i", str(p)]
    cmd += ["-filter_complex", f"amix=inputs={len(list(stem_paths))}:normalize=0", str(out_path)]
    return cmd


def run_cmd(cmd: List[str]) -> None:
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}
{e}") from e


def build_manifest_cmd(mix_path: Path, out_json: Path, track_id_str: str, secret_hex: str) -> List[str]:
    return [
        sys.executable,
        "tools/build_manifest.py",
        str(mix_path),
        "--track-id",
        track_id_str,
        "--secret-hex",
        secret_hex,
        "--out",
        str(out_json),
    ]


def http_post_json(url: str, obj: dict, timeout_s: float = 10.0) -> Tuple[int, dict]:
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        code = resp.getcode()
        raw = resp.read()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            parsed = {"_raw": raw.decode("utf-8", errors="replace")}
        return code, parsed


def fetch_metrics(url: str, timeout_s: float = 5.0) -> str:
    with urllib.request.urlopen(url, timeout=timeout_s) as resp:
        return resp.read().decode("utf-8", errors="replace")


def grep_metrics(metrics_text: str, keys: Iterable[str]) -> dict:
    out = {}
    lines = metrics_text.splitlines()
    for k in keys:
        for line in lines:
            if line.startswith(k):
                out[k] = line.strip()
                break
    return out


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Watermark E2E orchestrator (run inside decoder container).")
    p.add_argument("--work-dir", default="thesis/watermark/testdata", help="where stems/mix are written")
    p.add_argument("--out-dir", default="artifacts", help="where manifest.json is written")
    p.add_argument("--track-id", required=True, type=parse_track_id, help="track id (hex like 0xABC.. or decimal)")
    p.add_argument("--track-id-str", default=None, help="override track id string passed to manifest (defaults to --track-id as provided)")
    p.add_argument("--secret-hex", required=True, help="secret key hex (32-byte)")
    p.add_argument("--allow-any-secret-len", action="store_true", help="disable strict 32-byte secret check")
    p.add_argument("--duration-s", type=float, default=6.0)
    p.add_argument("--sr", type=int, default=44100)
    p.add_argument("--freq-a", type=float, default=440.0)
    p.add_argument("--freq-b", type=float, default=660.0)
    p.add_argument("--win-s", type=float, default=2.0)
    p.add_argument("--hop-s", type=float, default=1.0)
    p.add_argument("--alpha", type=float, default=0.02)
    p.add_argument("--band-low", type=float, default=3000.0)
    p.add_argument("--band-high", type=float, default=6000.0)
    p.add_argument("--oracle-url", default=None, help="POST manifest here (optional). Beware: 'localhost' means *inside container*.")
    p.add_argument("--metrics-url", default=None, help="Fetch decoder metrics text (optional).")
    p.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    args = p.parse_args(argv)

    # Validate secret
    secret = parse_secret_hex(args.secret_hex, required_len_bytes=32, allow_any_len=args.allow_any_secret_len)
    secret_hex_masked = mask_hex_secret(args.secret_hex)

    params = EncodeParams(
        win_s=args.win_s, hop_s=args.hop_s, alpha=args.alpha, band_low=args.band_low, band_high=args.band_high
    )

    work = Path(args.work_dir)
    outd = Path(args.out_dir)
    stemA = work / "stemA.wav"
    stemB = work / "stemB.wav"
    stemA_marked = work / "stemA_marked.wav"
    stemB_marked = work / "stemB_marked.wav"
    mix_marked = work / "mix_marked.wav"
    manifest_path = outd / "manifest.json"

    track_id_str = args.track_id_str if args.track_id_str else (hex(args.track_id) if isinstance(args.track_id, int) else str(args.track_id))

    plan = {
        "work_dir": str(work),
        "out_dir": str(outd),
        "stems": [str(stemA), str(stemB)],
        "encoded": [str(stemA_marked), str(stemB_marked)],
        "mix_out": str(mix_marked),
        "manifest": str(manifest_path),
        "track_id": track_id_str,
        "secret_hex": secret_hex_masked,
        "encode_params": dataclasses.asdict(params),
        "oracle_url": args.oracle_url,
        "metrics_url": args.metrics_url,
    }

    if args.dry_run:
        print(json.dumps(plan, indent=2))
        return 0

    print("[1/7] Sanity: libsndfile / numpy / soundfile")
    ensure_libsndfile_ok()
    work.mkdir(parents=True, exist_ok=True)
    outd.mkdir(parents=True, exist_ok=True)

    print("[2/7] Generate stems")
    generate_sine(stemA, args.freq_a, args.duration_s, args.sr)
    generate_sine(stemB, args.freq_b, args.duration_s, args.sr)

    print("[3/7] Encode stems")
    encode_wm(stemA, stemA_marked, args.track_id, secret, params)
    encode_wm(stemB, stemB_marked, args.track_id, secret, params)

    print("[4/7] Mix marked stems via ffmpeg")
    cmd_mix = build_ffmpeg_mix_cmd([stemA_marked, stemB_marked], mix_marked)
    run_cmd(cmd_mix)

    print("[5/7] Build manifest with tools/build_manifest.py")
    cmd_manifest = build_manifest_cmd(mix_marked, manifest_path, track_id_str, args.secret_hex)
    run_cmd(cmd_manifest)

    print("[6/7] Quick verify manifest")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    windows = manifest.get("windows", [])
    print(f"manifest -> track_id={manifest.get('track_id')} windows={len(windows)} file={manifest_path}")

    if args.oracle_url:
        print(f"[7/7] POST to oracle: {args.oracle_url}")
        code, resp = http_post_json(args.oracle_url, manifest)
        print(f"oracle status={code}")
        # Print a compact view
        print(json.dumps(resp if isinstance(resp, dict) else {"_": resp}, indent=2)[:2000])

    if args.metrics_url:
        print(f"[extra] Fetch metrics: {args.metrics_url}")
        text = fetch_metrics(args.metrics_url)
        sel = grep_metrics(text, keys=["windows_positive_total", "wm_tau", "wm_alpha"])
        for k, v in sel.items():
            print(v)

    print("Done.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
