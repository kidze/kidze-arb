"""How often does the fair price itself jump so fast that a waiting order cannot be moved away? Bybit or Binance trades of the coin days already fetched (2025 only).
For each coin day: the largest move within 0.6 s (the order cannot react) and within 1.6 s (order and hedge too late)."""
import sys, os, glob, numpy as np, pandas as pd
w = sys.argv[1]; rows = []
for f in sorted(glob.glob(w + "/ref/2025-*.npy")):
    t, p = np.load(f).T; n = os.path.basename(f)[:-4]
    for h in (0.6, 1.6):
        k = np.searchsorted(t, t - h, "right") - 1; ok = k >= 0; r = np.abs(p[ok] / p[k[ok]] - 1); rows.append((n[:10], n[11:], h, r.max()))
d = pd.DataFrame(rows, columns=["day", "coin", "h", "jump"])
for h in (0.6, 1.6):
    z = d[d.h == h]; print(f"within {h} s:", {f"{x:.1%}": int((z.jump >= x).sum()) for x in (.01, .015, .02, .03, .04, .05, .07)}, "of", len(z), "coin days")
print(d[d.h == 0.6].sort_values("jump", ascending=False).head(12).round(4).to_string(index=False))
