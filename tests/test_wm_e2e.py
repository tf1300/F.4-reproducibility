import json
import types
from pathlib import Path
import builtins

import tools.wm_e2e as wm


def test_parse_track_id_hex_and_decimal():
    assert wm.parse_track_id("0xA") == 10
    assert wm.parse_track_id("42") == 42


def test_parse_track_id_invalid():
    try:
        wm.parse_track_id("-1")
        assert False, "expected failure"
    except Exception as e:
        assert "non-negative" in str(e)


def test_parse_secret_hex_exact_len():
    # 32 bytes => 64 hex chars
    s = "ab" * 32
    b = wm.parse_secret_hex(s)
    assert isinstance(b, bytes) and len(b) == 32


def test_parse_secret_hex_len_enforced():
    try:
        wm.parse_secret_hex("aa" * 31)  # 31 bytes
        assert False, "expected failure on length"
    except Exception as e:
        assert "exactly 32 bytes" in str(e)


def test_mask_hex_secret():
    masked = wm.mask_hex_secret("0x1234567890abcdef")
    assert masked.startswith("0x1234") and masked.endswith("cdef")
    assert "567890ab" not in masked  # middle masked


def test_build_ffmpeg_mix_cmd():
    stems = [Path("a.wav"), Path("b.wav")]
    out = Path("mix.wav")
    cmd = wm.build_ffmpeg_mix_cmd(stems, out)
    assert cmd[:3] == ["ffmpeg", "-y", "-loglevel"]
    assert "a.wav" in cmd and "b.wav" in cmd and "mix.wav" in cmd
    assert any("amix=inputs=2" in x for x in cmd)


def test_build_manifest_cmd():
    cmd = wm.build_manifest_cmd(Path("mix.wav"), Path("artifacts/manifest.json"), "0xAA", "0xdeadbeef")
    s = " ".join(cmd)
    assert "tools/build_manifest.py" in s
    assert "--track-id 0xAA" in s
    assert "--secret-hex 0xdeadbeef" in s
    assert "--out artifacts/manifest.json" in s


def test_http_post_json_and_metrics_are_mockable(monkeypatch):
    class FakeResp:
        def __init__(self, code, body):
            self._code = code
            self._body = body
        def getcode(self):
            return self._code
        def read(self):
            return self._body
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=10.0):
        if isinstance(req, str) and req.endswith("/metrics"):
            return FakeResp(200, b"wm_alpha 0.02\nwindows_positive_total 7\n")
        else:
            return FakeResp(200, b'{"ok":true,"match":"yes"}')

    monkeypatch.setattr(wm.urllib.request, "urlopen", fake_urlopen)

    code, obj = wm.http_post_json("http://x/reportMatch", {"a": 1})
    assert code == 200 and obj["ok"] is True

    text = wm.fetch_metrics("http://x/metrics")
    assert "wm_alpha" in text
    sel = wm.grep_metrics(text, keys=["windows_positive_total", "wm_tau", "wm_alpha"])
    assert sel["windows_positive_total"].endswith("7")
    assert sel["wm_alpha"].startswith("wm_alpha")


def test_dry_run_outputs_plan(tmp_path, monkeypatch):
    # Avoid importing heavy deps in this test by bypassing runtime stages with --dry-run
    args = [
        "--track-id", "0xA1",
        "--secret-hex", "aa"*32,
        "--work-dir", str(tmp_path / "td"),
        "--out-dir", str(tmp_path / "art"),
        "--dry-run",
    ]
    # Capture stdout
    out = []

    def fake_print(*a, **k):
        out.append(" ".join(str(x) for x in a))

    monkeypatch.setattr(wm, "print", fake_print)
    rc = wm.main(args)
    assert rc == 0
    # The last print is the JSON plan
    plan = json.loads(out[-1])
    assert plan["track_id"].lower().startswith("0x")
    assert plan["secret_hex"].startswith("0x") and "…" in plan["secret_hex"]
    assert plan["mix_out"].endswith("mix_marked.wav")
