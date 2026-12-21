"""1 December 2026: every simulated 3% fill next to what three real accounts got in the same coin within the same seconds."""
import sys, glob, numpy as np, pandas as pd
w, acc = sys.argv[1:3]; f = pd.read_parquet(f"{w}/fills_2026.parquet"); f = f[f.day == "2026-12-01"].sort_values("t"); day0 = pd.Timestamp("2026-12-01", tz="UTC").timestamp(); A = {}
for p in sorted(glob.glob(acc + "/acct_*.parquet")):
    a = pd.read_parquet(p); a["px"] = a.px.astype(float); a["sz"] = a.sz.astype(float); a["s"] = np.where(a.side == "B", 1, -1); a["t"] = a.time / 1000; d = a[(a.t >= day0) & (a.t < day0 + 86400)]; A[p.split("acct_")[1][:6]] = d; print(p.split("acct_")[1][:10], "1 December:", len(d), "fills on", d.coin.nunique(), "coins, net $", round(d.pnl.sum() - d.fee.sum()))
print("\nsimulated:", len(f), "fills, $", round((f.pnl * f.usd).sum()))
for x in f.itertuples():
    out = []
    for n, d in A.items():
        z = d[(d.coin == x.coin) & (abs(d.t - x.t) < 2) & ~d.crossed & (d.s == x.side)]
        if len(z):
            px = (z.px * z.sz).sum() / z.sz.sum(); q = d[(d.coin == x.coin) & (d.t > z.t.min()) & (d.t < z.t.max() + 900) & (d.s == -x.side)].sort_values("t"); got = np.minimum(q.sz.cumsum(), z.sz.sum()).diff().fillna(np.minimum(q.sz, z.sz.sum())) if len(q) else None
            res = f", closed {x.side * ((q.px * got).sum() / got.sum() / px - 1):+.2%}" if got is not None and got.sum() > 0 else ""; beyond = x.side * (x.price - px) / x.price >= -1e-9; out.append(f"{n} ${(z.px * z.sz).sum():.0f} at {px:.6g} ({'as deep as mine or deeper' if beyond else 'closer to the price'}){res}")
    print(f"{pd.to_datetime(x.t, unit='s'):%H:%M:%S} {x.coin:7s} {'buy ' if x.side > 0 else 'sell'} at {x.price:.6g} ${x.usd:5.0f} {x.pnl:+.2%} | " + ("; ".join(out) or "none of the three"))
