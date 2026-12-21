import sys, json, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, sim, grid
p = grid.load(); coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
pd.set_option("display.width", 220)
def show(name, **c):
    r = sim.run(p, sim.Cfg(**c), coef); s = sim.stats(r); t = r["trades"]; t["in"] = pd.to_datetime(t.t_in, unit="ms"); t["d"] = (t.t_out - t.t_in) / 8.64e7
    print("\n==", name, {k: round(float(v), 2) for k, v in s.items() if k in ("cagr", "dd", "trades", "win", "fund", "gap", "fees", "slip", "liq")}, "covered", round(r["covered"]))
    print("by month $:", t.groupby(t["in"].dt.strftime("%m")).pnl.sum().round(0).astype(int).to_dict())
    b = t.groupby("coin").pnl.agg(["sum", "size"]).sort_values("sum", ascending=False); print("coins", len(b), "top 8:", {k: int(v) for k, v in b["sum"].head(8).items()}, "bottom 5:", {k: int(v) for k, v in b["sum"].tail(5).items()}, "| share of profit from top 3 coins", round(b["sum"].head(3).sum() / b["sum"].sum(), 2))
    return t, r
t, r = show("best surviving AS+BN", venues=(2, 4), look=18, enter=.4, exit=0.0, hold=3.0, k=6, lev=2.0, delta=1.5)
print(t.sort_values("pnl", ascending=False)[["coin", "long", "short", "in", "d", "usd", "spread_in", "funding", "gap", "pnl", "why"]].round(2).head(14).to_string())
t, r = show("same, no exposure room (delta .6), k=3", venues=(2, 4), look=18, enter=.4, exit=0.0, hold=3.0, k=3, lev=2.0, delta=0.6)
print(t[t.why == "liquidated"][["coin", "long", "short", "in", "d", "usd", "spread_in", "funding", "gap", "pnl"]].round(2).to_string())
t, r = show("wiped out: k=2 lev 1", venues=(2, 4), look=6, enter=.2, exit=0.0, hold=3.0, k=2, lev=1.0, delta=1.5)
print(t[t.why == "liquidated"][["coin", "long", "short", "in", "d", "usd", "spread_in", "funding", "gap", "pnl"]].round(2).to_string())
