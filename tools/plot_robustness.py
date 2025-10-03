#!/usr/bin/env python3
import argparse, os, pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime

def fig_outdir(outdir: str) -> str:
    d = os.path.abspath(outdir)
    os.makedirs(d, exist_ok=True)
    return d

def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    need = {"transform","recall"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"robustness csv missing columns: {missing}")
    if "FPR" not in df.columns:
        df["FPR"] = float("nan")
    return df

def bar_plot(df: pd.DataFrame, col: str, out: str, title: str):
    plt.figure()
    ax = df.plot(kind="bar", x="transform", y=col, legend=False, rot=30)
    ax.set_title(title)
    ax.set_xlabel("transform")
    ax.set_ylabel(col)
    plt.tight_layout()
    plt.savefig(out, dpi=160)
    plt.close()

def main():
    ap = argparse.ArgumentParser(description="Generate robustness visualizations.")
    ap.add_argument("--csv", default="artifacts/robustness.csv", help="Path to robustness.csv")
    ap.add_argument("--outdir", default="docs/figs", help="Output directory for figures")
    ap.add_argument("--prefix", default="", help="Optional filename prefix")
    args = ap.parse_args()

    df = load_csv(args.csv)
    outdir = fig_outdir(args.outdir)
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    prefix = f"{args.prefix}_" if args.prefix else ""

    recall_png = os.path.join(outdir, f"{prefix}robustness_recall_{ts}.png")
    fpr_png    = os.path.join(outdir, f"{prefix}robustness_fpr_{ts}.png")

    bar_plot(df, "recall", recall_png, "recall by transform")
    if "FPR" in df.columns:
        bar_plot(df, "FPR", fpr_png, "FPR by transform")

    snap_csv = os.path.join(outdir, f"{prefix}robustness_snapshot_{ts}.csv")
    df.sort_values("transform").to_csv(snap_csv, index=False)

    print("Figures and snapshot:")
    print(" -", recall_png)
    if "FPR" in df.columns:
        print(" -", fpr_png)
    print(" -", snap_csv)

if __name__ == "__main__":
    main()
