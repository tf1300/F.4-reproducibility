import numpy as np

def merge_windows(windows, sr, hop_s, win_s, tol_frames=1):
    hop = int(round(hop_s*sr)); win = int(round(win_s*sr))
    tol_ms = int((tol_frames*hop)*1000/sr)
    # windows: list[(start_ms,end_ms)]
    if not windows: return []
    ws = sorted(windows)
    merged = [ws[0]]
    for s,e in ws[1:]:
        ps,pe = merged[-1]
        if s <= pe + tol_ms:
            merged[-1] = (ps, max(pe, e))
        else:
            merged.append((s,e))
    return merged

def per_source_totals(detections_by_source, sr, hop_s, win_s):
    out = {}
    for src, wins in detections_by_source.items():
        m = merge_windows(wins, sr, hop_s, win_s)
        total = sum(e - s for s,e in m)
        out[src] = {"merged": m, "millis": int(total)}
    return out
