import sys, json, glob, os
import numpy as np, soundfile as sf

# Copied from encode.py
def prf_bits(secret: bytes, track_id: int, w_idx: int, n: int) -> np.ndarray:
    """
    Deterministic ±1 PN code for window w_idx.
    Length n = window samples. HMAC-SHA256 PRF.
    """
    import hmac, hashlib, struct # Moved here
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

# Copied from encode.py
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


def window_corrs(x, sr, track_id, secret, win_s=2.0, hop_s=1.0, band=(3000.0,6000.0)):
    win, hop = int(win_s*sr), int(hop_s*sr)
    rs = []
    w = 0
    for s in range(0, max(1, len(x)-win+1), hop):
        seg = x[s:s+win].astype(np.float32)
        code = bandlimit(prf_bits(secret, track_id, w, win), sr, band)
        r = float(np.dot(seg, code) / ((np.linalg.norm(seg)+1e-12)*(np.linalg.norm(code)+1e-12)))
        rs.append(r); w += 1
    return np.array(rs, dtype=np.float32)

if __name__ == "__main__":
    folder, track_id_hex, secret_hex = sys.argv[1], sys.argv[2], sys.argv[3]
    tid = int(track_id_hex, 16); secret = bytes.fromhex(secret_hex)
    R = []
    for p in glob.glob(os.path.join(folder, "*.wav")):
        x, sr = sf.read(p, dtype="float32", always_2d=False)
        if x.ndim == 2: x = x.mean(axis=1)
        R.append(window_corrs(x, sr, tid, secret))
    R = np.concatenate(R) if len(R) else np.array([0.0], dtype=np.float32)
    # pick very high quantile to crush FPR (tweak as needed)
    tau = float(np.quantile(R, 0.99999) + 0.02)
    out = {"track_id": track_id_hex, "tau": tau, "n_windows": int(R.size)}
    print(json.dumps(out, indent=2))