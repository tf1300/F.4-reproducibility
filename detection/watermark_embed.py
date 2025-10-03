from __future__ import annotations
import hmac, hashlib, struct
import numpy as np
import soundfile as sf

def prf_bits(secret: bytes, track_id: int, w_idx: int, n: int) -> np.ndarray:
    """
    Deterministic ±1 PN code for window w_idx.
    Length n = window samples. HMAC-SHA256 PRF.
    """
    seed = struct.pack(">QQ", track_id & ((1<<64)-1), w_idx & ((1<<64)-1))
    digest = hmac.new(secret, seed, hashlib.sha256).digest()
    out = np.empty(n, dtype=np.float32)
    k = 0
    while k < n:
        digest = hashlib.sha256(digest).digest()
        for byte in digest:
            out[k] = 1.0 if (byte & 1) else -1.0
            k += 1
            if k == n:
                break
    return out

def bandlimit(code: np.ndarray, sr: int, band: tuple[float,float] | None) -> np.ndarray:
    """
    Simple FFT band-limit (e.g., 3–6 kHz). No windowing fanciness; fast and good enough.
    """
    if not band:
        return code
    lo, hi = band
    X = np.fft.rfft(code)
    freqs = np.fft.rfftfreq(code.shape[0], 1/sr)
    mask = (freqs >= lo) & (freqs <= hi)
    X[~mask] = 0
    y = np.fft.irfft(X, n=code.shape[0]).astype(np.float32)
    # Normalize to unit L2 so alpha scales in amplitude domain
    denom = np.linalg.norm(y) + 1e-12
    return (y / denom).astype(np.float32)

def embed_windowed(
    audio: np.ndarray, sr: int, track_id: int, secret: bytes,
    win_s: float = 2.0, hop_s: float = 1.0,
    alpha: float = 0.02, band: tuple[float,float] | None = (3000.0, 6000.0)
) -> np.ndarray:
    """
    Add PRF-based code per window. Mono float32 audio in [-1,1].
    Returns watermarked audio (same shape).
    """
    assert audio.ndim == 1, "mono expected"
    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    y = audio.astype(np.float32).copy()
    n = len(y)
    w_idx = 0
    for start in range(0, max(1, n - win + 1), hop):
        end = start + win
        if end > n:
            break
        code = prf_bits(secret, track_id, w_idx, win)
        code = bandlimit(code, sr, band)
        seg = y[start:end]
        # Scale code to seg energy
        seg_norm = np.linalg.norm(seg) + 1e-12
        y[start:end] = seg + alpha * seg_norm * code
        w_idx += 1
    # Hard-limit
    np.clip(y, -1.0, 1.0, out=y)
    return y

def encode_file(
    in_path: str, out_path: str, track_id: int, secret: bytes,
    win_s: float = 2.0, hop_s: float = 1.0,
    alpha: float = 0.02, band: tuple[float,float] | None = (3000.0, 6000.0)
) -> None:
    x, sr = sf.read(in_path, dtype="float32", always_2d=False)
    if x.ndim == 2:  # downmix
        x = x.mean(axis=1)
    y = embed_windowed(x, sr, track_id, secret, win_s, hop_s, alpha, band)
    sf.write(out_path, y, sr, subtype="PCM_16")