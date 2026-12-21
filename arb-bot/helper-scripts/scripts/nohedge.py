"""The same fills without any hedge: in and out on Hyperliquid only. 2025 decides, 2026 is information."""
import sys, numpy as np, pandas as pd
w = sys.argv[1]
for y, n in (("2025", "fills_2025_hard"), ("2026", "fills_2026")):
    f = pd.read_parquet(f"{w}/{n}.parquet"); d = np.where(f.side > 0, 1, -1); f["free"] = d * (f.out / f.price - 1) - (1.5e-4 + 4.5e-4); f["m"] = (f.pnl - f.free) * f.usd
    print(f"{y}: {len(f)} fills | hedged ${(f.pnl * f.usd).sum():.0f}, won {(f.pnl > 0).mean():.0%}, worst {f.pnl.min():+.1%} | no hedge ${(f.free * f.usd).sum():.0f}, won {(f.free > 0).mean():.0%}, worst {f.free.min():+.1%}, worst three $ {(f.free * f.usd).sort_values().head(3).round().tolist()} (hedged {(f.pnl * f.usd).sort_values().head(3).round().tolist()})")
    for a, b in ((0, 5), (5, 30), (30, 120), (120, 600), (600, 1e9)): g = f[(f.secs >= a) & (f.secs < b)]; print(f"   closed after {a:>4}-{b:<6.0f} s: {len(g):3d} fills, hedged ${(g.pnl * g.usd).sum():6.0f}, no hedge ${(g.free * g.usd).sum():6.0f}, scatter of a result hedged {g.pnl.std():.2%}, no hedge {g.free.std():.2%}")
    c = (f.free * f.usd).groupby(f.coin).sum(); e = (f.free * f.usd).groupby(f.day).sum(); print(f"   no hedge: without best coin ${c.sum() - c.max():.0f}, without best day ${e.sum() - e.max():.0f}, days up {(e > 0).sum()} of {len(e)}, worst day ${e.min():.0f}")
