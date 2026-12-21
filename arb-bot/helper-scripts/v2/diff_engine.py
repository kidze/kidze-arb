import os, sys
sys.path[:0] = [r"arb-bot/tests", r"arb-bot/bot", r"arb-bot/research"]
import numpy as np, pandas as pd, test_bot as T
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    w = sys.argv[1]; f = pd.read_parquet(sys.argv[2]).reset_index(drop=True); todo = sorted(set(zip(f.day, f.coin)))
    with ProcessPoolExecutor(8) as ex: out = list(ex.map(T.replay, [(w, *k) for k in todo]))
    r = pd.DataFrame([y for z in out for y in z[0]]); r["side"] = r.side.map({"buy": 1, "sell": -1}); used = {}
    for i, x in f.iterrows():
        z = r[(r.day == x.day) & (r.coin == x.coin) & (r.side == x.side) & (abs(r.order - x.X) < 1e-9) & (abs(r.filled - x.t) < 1.5) & ~r.index.isin(list(used.values()))]
        if len(z): used[i] = z.index[0]
    pd.set_option("display.width", 250); f["u"] = f.pnl * f.usd; f["sec"] = f.t % 86400
    print("ONLY IN THE SIMULATOR"); print(f[~f.index.isin(list(used))][["day", "coin", "side", "X", "sec", "usd", "swept", "price", "away", "deep", "secs", "pnl", "u"]].round(4).to_string(index=False))
    r["sec"] = r.filled % 86400; print("ONLY IN THE ENGINE"); print(r[~r.index.isin(list(used.values()))][["day", "coin", "side", "order", "sec", "usd", "swept", "price", "fair", "seconds", "percent", "dollars"]].round(4).to_string(index=False))
    m = pd.DataFrame([dict(day=f.day[i], coin=f.coin[i], side=f.side[i], X=f.X[i], sec=f.sec[i], sim_usd=f.usd[i], eng_usd=r.usd[j], sim_price=f.price[i], eng_price=r.price[j], sim_pct=f.pnl[i] * 100, eng_pct=r.percent[j], sim_dollars=f.u[i], eng_dollars=r.dollars[j]) for i, j in used.items()])
    m["diff"] = m.eng_dollars - m.sim_dollars; print("THE SAME FILLS, biggest differences in dollars"); print(m.reindex(m["diff"].abs().sort_values(ascending=False).index).head(10).round(3).to_string(index=False)); print("sum of differences on the same fills:", round(m["diff"].sum()))
