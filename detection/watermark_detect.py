from __future__ import annotations
import numpy as np

try:
    from .encode import prf_bits, bandlimit
except Exception:
    from thesis.watermark.encode import prf_bits, bandlimit

def _stretch_linear(sig: np.ndarray, scale: float) -> np.ndarray:
    """
    Time-scale an array by 'scale' using linear interpolation to the original length.
    If scale>1, code is expanded; if <1, compressed. Output length == len(sig).
    """
    n = len(sig)
    if n == 0 or abs(scale - 1.0) < 1e-12:
        return sig.astype(np.float32, copy=False)
    xs = np.arange(n, dtype=np.float64) / scale
    xs = np.clip(xs, 0, n - 1)
    i0 = np.floor(xs).astype(np.int32)
    i1 = np.minimum(i0 + 1, n - 1)
    frac = xs - i0
    out = (1.0 - frac) * sig[i0] + frac * sig[i1]
    return out.astype(np.float32, copy=False)


def _bandlimit_fft(sig: np.ndarray, sr: int, band_hz: tuple[float, float]) -> np.ndarray:
    """Zero out-of-band freqs via FFT; returns float32."""
    if sig.size == 0:
        return sig
    lo, hi = band_hz
    X = np.fft.rfft(sig.astype(np.float32))
    freqs = np.fft.rfftfreq(sig.shape[0], 1.0 / sr)
    mask = (freqs >= lo) & (freqs <= hi)
    X[~mask] = 0
    y = np.fft.irfft(X, n=sig.shape[0])
    return y.astype(np.float32, copy=False)


def _corr_norm(a: np.ndarray, b: np.ndarray, norm_a: float | None = None) -> float:
    """Normalized dot product; accepts precomputed ||a|| as norm_a."""
    if norm_a is None:
        norm_a = np.linalg.norm(a)
    den = (norm_a * np.linalg.norm(b)) + 1e-9
    return 0.0 if den <= 0 else float(np.dot(a, b) / den)


def _prepare_audio_windows(x: np.ndarray, sr: int, win: int, hop: int, band: tuple[float, float]):
    """
    Bandlimit audio once; slice into fixed windows; return (windows, norms).
    windows: list[np.ndarray], each length==win; norms: np.ndarray of ||window||.
    """
    xb = _bandlimit_fft(x, sr, band)
    if len(xb) < win:
        return [], np.zeros(0, dtype=np.float32)
    nwin = 1 + (len(xb) - win) // hop
    starts = np.arange(nwin, dtype=np.int64) * hop
    wins = []
    norms = np.zeros(nwin, dtype=np.float32)
    for i in range(nwin):
        s = int(starts[i]); e = s + win
        w = xb[s:e]
        wins.append(w)
        norms[i] = np.linalg.norm(w)
    return wins, norms

def _search_scale_phase_coarse_fine(
    wins: list[np.ndarray],
    norms: np.ndarray,
    *,
    sr: int,
    band: tuple[float, float],
    win: int,
    hop: int,
    tau: float,
    secret: bytes,
    track_id: int,
    # coarse grid
    scale_min: float = 0.97,
    scale_max: float = 1.03,
    scale_step_coarse: float = 0.01,
    phase_steps_coarse: int = 4,
    # fine grid
    fine_halfwidth: float = 0.01,
    scale_step_fine: float = 0.001,
    phase_steps_fine: int = 8,
    # speed/robustness
    index_jitter: int = 1,
    probe_stride: int = 2,
):
    """
    Return best (scale, phase_fraction) maximizing detections above τ.
    Coarse pass probes every 'probe_stride' windows; fine pass uses all.
    """
    nwin = len(wins)
    # --- COARSE ---
    scales = np.arange(scale_min, scale_max + 1e-12, scale_step_coarse)
    phases = np.linspace(0.0, 1.0, num=max(2, phase_steps_coarse), endpoint=False)
    probe_idxs = np.arange(0, nwin, max(1, probe_stride))
    best = {"det": -1, "scale": 1.0, "phase": 0.0}
    best_margin = -1.0

    for s in scales:
        for ph in phases:
            dets = 0
            margin_sum = 0.0
            for wa in probe_idxs:
                xw = wins[wa]; norm_xw = norms[wa]
                # nearest original index for this scaled window index
                w0 = int(round(ph + wa * s))
                best_r = -1.0
                for dj in range(-index_jitter, index_jitter + 1):
                    idx = max(0, w0 + dj)
                    code = prf_bits(secret=secret, track_id=track_id, w_idx=idx, n=win)
                    code = _stretch_linear(code, s)
                    code = _bandlimit_fft(code, sr, band)
                    r = _corr_norm(xw, code, norm_a=norm_xw)
                    if r > best_r:
                        best_r = r
                if best_r > tau:
                    dets += 1
                    margin_sum += (best_r - tau)
            if dets > best["det"] or (dets == best["det"] and margin_sum > best_margin):
                best.update({"det": int(dets), "scale": float(s), "phase": float(ph)})
                best_margin = float(margin_sum)

    # --- FINE around coarse best ---
    s0, p0 = best["scale"], best["phase"]
    scales_f = np.arange(max(scale_min, s0 - fine_halfwidth),
                         min(scale_max, s0 + fine_halfwidth) + 1e-12,
                         scale_step_fine)
    phases_f = np.linspace(p0 - (1.0 / phase_steps_coarse),
                           p0 + (1.0 / phase_steps_coarse),
                           num=max(2, phase_steps_fine), endpoint=True) % 1.0

    best_f = {"det": -1, "scale": s0, "phase": p0}
    best_margin_f = -1.0
    for s in scales_f:
        for ph in phases_f:
            dets = 0
            margin_sum = 0.0
            for wa in range(nwin):
                xw = wins[wa]; norm_xw = norms[wa]
                w0 = int(round(ph + wa * s))
                best_r = -1.0
                for dj in range(-index_jitter, index_jitter + 1):
                    idx = max(0, w0 + dj)
                    code = prf_bits(secret=secret, track_id=track_id, w_idx=idx, n=win)
                    code = _stretch_linear(code, s)
                    code = _bandlimit_fft(code, sr, band)
                    r = _corr_norm(xw, code, norm_a=norm_xw)
                    if r > best_r:
                        best_r = r
                if best_r > tau:
                    dets += 1
                    margin_sum += (best_r - tau)
            if dets > best_f["det"] or (dets == best_f["det"] and margin_sum > best_margin_f):
                best_f.update({"det": int(dets), "scale": float(s), "phase": float(ph)})
                best_margin_f = float(margin_sum)

    return best_f["scale"], best_f["phase"], best_f["det"]

def decode_file_tempo_aware(
    wav_path: str,
    track_id: int,
    secret: bytes,
    *,
    tau: float,
    win_s: float,
    hop_s: float,
    band: tuple[float, float],
    sr: int = 44100,
    # coarse→fine knobs
    scale_min: float = 0.97,
    scale_max: float = 1.03,
    scale_step_coarse: float = 0.01,
    phase_steps_coarse: int = 4,
    fine_halfwidth: float = 0.01,
    scale_step_fine: float = 0.001,
    phase_steps_fine: int = 8,
    index_jitter: int = 1,
    probe_stride: int = 2,
):
    """Tempo-robust decode: search a single global (scale, phase), stretch PRF code; build windows/segments."""
    import soundfile as sf

    x, sr_in = sf.read(wav_path, always_2d=False)
    if x.ndim > 1:
        x = x[:, 0]
    if sr_in != sr:
        # light resample to target sr
        n_out = int(round(len(x) * (sr / sr_in)))
        xs = np.linspace(0, len(x) - 1, n_out)
        i0 = np.floor(xs).astype(np.int32)
        i1 = np.minimum(i0 + 1, len(x) - 1)
        frac = xs - i0
        x = ((1 - frac) * x[i0] + frac * x[i1]).astype(np.float32)

    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    if len(x) < win:
        return {"segments_ms": [], "windows_ms": [], "best": {"scale": 1.0, "phase": 0.0}}

    wins, norms = _prepare_audio_windows(x, sr, win, hop, band)
    if len(wins) == 0:
        return {"segments_ms": [], "windows_ms": [], "best": {"scale": 1.0, "phase": 0.0}}

    # search mapping
    s_best, p_best, _ = _search_scale_phase_coarse_fine(
        wins, norms,
        sr=sr, band=band, win=win, hop=hop, tau=tau,
        secret=secret, track_id=track_id,
        scale_min=scale_min, scale_max=scale_max,
        scale_step_coarse=scale_step_coarse, phase_steps_coarse=phase_steps_coarse,
        fine_halfwidth=fine_halfwidth, scale_step_fine=scale_step_fine, phase_steps_fine=phase_steps_fine,
        index_jitter=index_jitter, probe_stride=probe_stride,
    )

    # final pass: apply mapping to all windows
    nwin = len(wins)
    hits = np.zeros(nwin, dtype=np.bool_)
    for wa in range(nwin):
        xw = wins[wa]; norm_xw = norms[wa]
        w0 = int(round(p_best + wa * s_best))
        best_r = -1.0
        for dj in range(-index_jitter, index_jitter + 1):
            idx = max(0, w0 + dj)
            code = prf_bits(secret=secret, track_id=track_id, w_idx=idx, n=win)
            code = _stretch_linear(code, s_best)
            code = _bandlimit_fft(code, sr, band)
            r = _corr_norm(xw, code, norm_a=norm_xw)
            if r > best_r:
                best_r = r
        hits[wa] = (best_r > tau)

    # build windows/segments
    win_ms = int(round(win_s * 1000.0))
    hop_ms = int(round(hop_s * 1000.0))
    windows_ms = [(int(wa * hop_ms), int(wa * hop_ms) + win_ms) for wa, h in enumerate(hits) if h]
    segments_ms = []
    if windows_ms:
        cs, ce = windows_ms[0]
        for s_ms, e_ms in windows_ms[1:]:
            if s_ms <= ce:
                ce = e_ms
            else:
                segments_ms.append((cs, ce)); cs, ce = s_ms, e_ms
        segments_ms.append((cs, ce))

    return {
        "segments_ms": segments_ms,
        "windows_ms": windows_ms,
        "best": {"scale": float(s_best), "phase": float(p_best)},
    }

def decode_file_tempo_aware_fixed(
    wav_path: str,
    track_id: int,
    secret: bytes,
    scale: float,
    phase: float,
    *,
    tau: float,
    win_s: float,
    hop_s: float,
    band: tuple[float, float],
    sr: int = 44100,
    index_jitter: int = 1,
):
    """Use a pre-determined (scale, phase) to build windows/segments."""
    import soundfile as sf
    x, sr_in = sf.read(wav_path, always_2d=False)
    if x.ndim > 1:
        x = x[:, 0]
    if sr_in != sr:
        n_out = int(round(len(x) * (sr / sr_in)))
        xs = np.linspace(0, len(x) - 1, n_out)
        i0 = np.floor(xs).astype(np.int32)
        i1 = np.minimum(i0 + 1, len(x) - 1)
        frac = xs - i0
        x = ((1 - frac) * x[i0] + frac * x[i1]).astype(np.float32)

    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    if len(x) < win:
        return {"segments_ms": [], "windows_ms": []}

    wins, norms = _prepare_audio_windows(x, sr, win, hop, band)
    nwin = len(wins)
    hits = np.zeros(nwin, dtype=np.bool_)
    for wa in range(nwin):
        xw = wins[wa]; norm_xw = norms[wa]
        w0 = int(round(phase + wa * scale))
        best_r = -1.0
        for dj in range(-index_jitter, index_jitter + 1):
            idx = max(0, w0 + dj)
            code = prf_bits(secret=secret, track_id=track_id, w_idx=idx, n=win)
            code = _stretch_linear(code, scale)
            code = _bandlimit_fft(code, sr, band)
            r = _corr_norm(xw, code, norm_a=norm_xw)
            if r > best_r:
                best_r = r
        hits[wa] = (best_r > tau)

    win_ms = int(round(win_s * 1000.0))
    hop_ms = int(round(hop_s * 1000.0))
    windows_ms = [(int(wa * hop_ms), int(wa * hop_ms) + win_ms) for wa, h in enumerate(hits) if h]
    segments_ms = []
    if windows_ms:
        cs, ce = windows_ms[0]
        for s_ms, e_ms in windows_ms[1:]:
            if s_ms <= ce:
                ce = e_ms
            else:
                segments_ms.append((cs, ce)); cs, ce = s_ms, e_ms
        segments_ms.append((cs, ce))
    return {"segments_ms": segments_ms, "windows_ms": windows_ms}

def _windows_from_indices(hit_idxs, win_s, hop_s):
    wins = []
    for w in hit_idxs:
        start_ms = int(round(w * hop_s * 1000.0))
        end_ms   = int(round(start_ms + win_s * 1000.0))
        wins.append((start_ms, end_ms))
    return wins

def window_correlations(
    audio: np.ndarray, sr: int, track_id: int, secret: bytes,
    win_s: float = 2.0, hop_s: float = 1.0,
    band: tuple[float,float] | None = (3000.0, 6000.0)
) -> np.ndarray:
    """
    Returns r[w] = normalized correlation per window index.
    """
    assert audio.ndim == 1
    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    n = len(audio)
    rs = []
    w_idx = 0
    for start in range(0, max(1, n - win + 1), hop):
        end = start + win
        if end > n:
            break
        seg = audio[start:end].astype(np.float32)
        code = prf_bits(secret, track_id, w_idx, win)
        code = bandlimit(code, sr, band)
        # normalized correlation
        num = float(np.dot(seg, code))
        den = (np.linalg.norm(seg) + 1e-12) * (np.linalg.norm(code) + 1e-12)
        r = num / den
        rs.append(r)
        w_idx += 1
    return np.asarray(rs, dtype=np.float32)

def decide_windows(rs: np.ndarray, tau: float) -> np.ndarray:
    """
    Boolean decisions per window. You will calibrate tau via the script below.
    """
    return (rs > tau)

def merge_decisions_to_segments(
    decisions: np.ndarray, sr: int, win_s: float, hop_s: float
) -> list[tuple[int,int]]:
    """
    Merge adjacent True windows into (start_ms, end_ms) segments.
    """
    segs = []
    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    run_start = None
    for w, ok in enumerate(decisions.astype(bool)):
        if ok and run_start is None:
            run_start = w
        if (not ok) and (run_start is not None):
            start = int((run_start * hop) * 1000 / sr)
            end   = int(((w * hop) + (win - hop)) * 1000 / sr)
            segs.append((start, end))
            run_start = None
    if run_start is not None:
        w = len(decisions)
        start = int((run_start * hop) * 1000 / sr)
        end   = int(((w * hop) + (win - hop)) * 1000 / sr)
        segs.append((start, end))
    return segs

def decode_file(
    in_path: str, track_id: int, secret: bytes,
    tau: float, win_s: float = 2.0, hop_s: float = 1.0,
    band: tuple[float,float] | None = (3000.0, 6000.0)
) -> dict:
    """
    Returns dict with correlations, decisions, and merged segments.
    """
    import soundfile as sf
    x, sr = sf.read(in_path, dtype="float32", always_2d=False)
    if x.ndim == 2:
        x = x.mean(axis=1)
    rs = window_correlations(x, sr, track_id, secret, win_s, hop_s, band)
    dec = decide_windows(rs, tau)
    segs = merge_decisions_to_segments(dec, sr, win_s, hop_s)
    hit_idxs = np.where(dec)[0]
    result = {
        "sr": sr, "win_s": win_s, "hop_s": hop_s, "tau": float(tau),
        "r": rs.tolist(), "decisions": dec.astype(int).tolist(),
        "segments_ms": segs,
        "windows_ms": _windows_from_indices(hit_idxs, win_s, hop_s),
    }
    return result

def decode_file_tempo_robust_fft(
    wav_path: str,
    track_id: int,
    secret: bytes,
    *,
    tau: float,
    win_s: float,
    hop_s: float,
    band: tuple[float, float],
    sr: int = 44100,
):
    """Tempo-robust detection using frequency domain correlation"""
    import soundfile as sf
    from scipy import signal
    
    # Load audio
    x, sr_in = sf.read(wav_path, always_2d=False)
    if x.ndim > 1:
        x = x[:, 0]
    
    # Resample if needed
    if sr_in != sr:
        n_out = int(round(len(x) * (sr / sr_in)))
        x = signal.resample(x, n_out)
    
    win = int(round(win_s * sr))
    hop = int(round(hop_s * sr))
    
    # Compute STFT with overlapping windows
    nperseg = win
    noverlap = win - hop
    
    # Get frequency bins within band
    freqs = np.fft.rfftfreq(nperseg, 1/sr)
    band_mask = (freqs >= band[0]) & (freqs <= band[1])
    
    # Process in chunks
    n_windows = max(1, (len(x) - win) // hop + 1)
    detections = []
    
    for w_idx in range(n_windows):
        start = w_idx * hop
        end = min(start + win, len(x))
        if end - start < win:
            segment = np.pad(x[start:end], (0, win - (end - start)))
        else:
            segment = x[start:end]
        
        # Generate expected watermark for this window
        code = prf_bits(secret=secret, track_id=track_id, w_idx=w_idx, n=win)
        
        # Transform both to frequency domain
        seg_fft = np.fft.rfft(segment)
        code_fft = np.fft.rfft(code)
        
        # Apply band filter
        seg_fft_band = seg_fft[band_mask]
        code_fft_band = code_fft[band_mask]
        
        # Compute correlation in frequency domain
        # This is more robust to tempo changes
        correlation = np.abs(np.vdot(seg_fft_band, code_fft_band))
        correlation /= (np.linalg.norm(seg_fft_band) * np.linalg.norm(code_fft_band) + 1e-9)
        
        if correlation > tau:
            detections.append((w_idx * hop, w_idx * hop + win))
    
    # Convert to milliseconds
    win_ms = int(round(win_s * 1000))
    hop_ms = int(round(hop_s * 1000))
    windows_ms = [(int(s * 1000 / sr), int(s * 1000 / sr) + win_ms) for s, e in detections]
    
    # Merge overlapping segments
    segments_ms = []
    if windows_ms:
        cs, ce = windows_ms[0]
        for s, e in windows_ms[1:]:
            if s <= ce:
                ce = e
            else:
                segments_ms.append((cs, ce))
                cs, ce = s, e
        segments_ms.append((cs, ce))
    
    return {"segments_ms": segments_ms, "windows_ms": windows_ms}
