"""Same-exchange carry: hold the coin itself, short its perpetual, collect funding when longs pay. 2025 only (DEV).

This is an UPPER BOUND: the gap between coin and perpetual is taken as unchanged, all equity is at work (one side = 1x equity),
no idle margin, no borrow cost. Fees and slippage on all four fills are charged. If the bound misses the bar, the real thing does too."""
import itertools, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, grid

SPOTFEE = {3: 10e-4, 4: 10e-4, 2: 10e-4}                    # entry tier spot taker fee: Bybit 0.10%, Binance 0.10%, Aster assumed the same


def bound(p, j, spot, coef, look=18, fast=6, enter=0.2, exit=0.05, hold=7.0, mult=1.5, k=8, floor=2e6, t0=0, t1=None, full=1.0):
    F, C, LIQ = np.nan_to_num(p["F"][:, :, j]), p["C"][:, :, j], p["LIQ"][:, :, j]; t1 = t1 or len(p["T"])
    cs = np.vstack([np.zeros((1, F.shape[1])), np.cumsum(F, 0)]); cn = np.vstack([np.zeros((1, F.shape[1])), np.cumsum(np.isfinite(p["F"][:, :, j]) & np.isfinite(C), 0)])
    E = 10000.0; pos = {}; eq = []; parts = np.zeros(2); n = 0; used = []; by = {}
    for t in range(t0, t1):
        for i, usd in pos.items(): g = usd * F[t, i]; E += g; parts[0] += g; by[i] = by.get(i, 0) + g
        def m(w): return np.where(cn[t + 1] - cn[max(t + 1 - w, 0)] >= w, (cs[t + 1] - cs[max(t + 1 - w, 0)]) / w * sim.YR, np.nan)
        s, f = m(look), m(fast)
        def cost(i, usd): return usd * (sim.FEE[j] + SPOTFEE[j] + 2 * sim.slip_bps(usd, LIQ[t, i] if LIQ[t, i] > 0 else 2e5, coef[j]) / 1e4)
        for i in [i for i in pos if not (f[i] >= exit) or not np.isfinite(C[t, i])]: c = cost(i, pos.pop(i)); E -= c; parts[1] -= c; by[i] -= c
        usd = full * E / k; e = np.minimum(s, f); rt = 2 * (sim.FEE[j] + SPOTFEE[j] + 2 * sim.slip_bps(usd, LIQ[t], coef[j]) / 1e4)
        for i in np.argsort(-np.nan_to_num(e, nan=-9)):
            if len(pos) >= k or not e[i] >= enter: break
            if i in pos or not spot[i] or LIQ[t, i] < floor or e[i] * hold / 365 < mult * rt[i] or not np.isfinite(C[t, i]): continue
            c = cost(i, usd); E -= c; parts[1] -= c; by[i] = by.get(i, 0) - c; pos[i] = usd; n += 1
        eq.append(E); used.append(len(pos) / k)
    y = len(eq) / sim.YR; top = sorted(by.values())[::-1]
    return dict(cagr=((eq[-1] / 10000) ** (1 / y) - 1) * 100, fund=parts[0] / 100 / y, cost=parts[1] / 100 / y, trades=n, used=np.mean(used), top3=sum(top[:3]) / max(1e-9, sum(top)))


if __name__ == "__main__":
    import urllib.request
    q = json.load(urllib.request.urlopen("https://api.bybit.com/v5/market/instruments-info?category=spot&limit=1000", timeout=30))["result"]["list"]
    import names
    spot = {names.canon("BY", x["symbol"]) for x in q if x["quoteCoin"] in ("USDT", "USDC")}
    p = grid.load(); coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
    has = np.array([c in spot for c in p["coins"]]); print("coins with a Bybit spot market now:", int(has.sum()), "of", len(has))
    rows = []
    for (nm, j, sp), look, enter, exit, hold, k in itertools.product([("Bybit, coins with spot there", 3, has), ("Binance, same coins", 4, has), ("Bybit, ANY coin (bound)", 3, np.ones(len(has), bool))], [6, 18, 42], [0.1, 0.2, 0.4], [0.0, 0.05, 0.1], [7.0, 14.0], [4, 8]):
        rows.append(dict(set=nm, look=look, enter=enter, exit=exit, hold=hold, k=k, **bound(p, j, sp, coef, look=look, enter=enter, exit=exit, hold=hold, k=k)))
    d = pd.DataFrame(rows); pd.set_option("display.width", 220)
    print(d.groupby("set").cagr.describe()[["count", "min", "50%", "max"]].round(1).to_string()); print(d.sort_values("cagr", ascending=False).groupby("set").head(3).round(2).to_string())
