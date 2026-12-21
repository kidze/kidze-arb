import sys, json, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, sim, grid
p = grid.load(); coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}; pd.set_option("display.width", 230)
B = dict(look=6, enter=.2, exit=0.0, hold=3.0, k=6, lev=2.0, trim=1.5, im=.4)
for v in ((0, 3), (0, 4), (0, 2, 4)):
    r = sim.run(p, sim.Cfg(venues=v, **B), coef); s = sim.stats(r); t = r["trades"]; t["in"] = pd.to_datetime(t.t_in, unit="ms"); t["d"] = (t.t_out - t.t_in) / 8.64e7
    e = pd.Series(r["eq"], pd.to_datetime(r["T"], unit="ms")); m = e.resample("ME").last()
    print("\n==", "+".join(sim.VEN[i] for i in v), {k: round(float(x), 1) for k, x in s.items() if k in ("cagr", "dd", "trades", "win", "fund", "gap", "fees", "slip", "liq", "gross")})
    print("by month %:", (m / m.shift(1).fillna(10000) - 1).mul(100).round(1).tolist())
    b = t.groupby("coin").pnl.sum().sort_values(ascending=False); print("coins", len(b), "top 10:", {k: int(x) for k, x in b.head(10).items()}, "bottom 5:", {k: int(x) for k, x in b.tail(5).items()}, "| top 3 share", round(b.head(3).sum() / b.sum(), 2))
    iv = {x: i for i, x in enumerate(sim.VEN)}; ci = {c: i for i, c in enumerate(p["coins"])}; ti = {x: i for i, x in enumerate(p["T"])}
    t["liq_long"] = [p["LIQ"][ti[a], ci[c], iv[x]] / 1e6 for a, c, x in zip(t.t_in, t.coin, t.long)]; t["liq_short"] = [p["LIQ"][ti[a], ci[c], iv[x]] / 1e6 for a, c, x in zip(t.t_in, t.coin, t.short)]
    print("direction:", t.groupby(["long", "short"]).pnl.agg(["size", "sum"]).round(0).to_dict("index")); print(t.sort_values("pnl", ascending=False)[["coin", "long", "short", "in", "d", "usd", "spread_in", "funding", "gap", "pnl", "liq_long", "liq_short", "why"]].round(2).head(8).to_string())
