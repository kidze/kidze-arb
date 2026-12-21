import os, sys
root = sys.argv[2]; sys.path[:0] = [root + "/bot", root + "/research", root + "/tests"]
import numpy as np, pandas as pd, test_bot as T
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    w = sys.argv[1]; f = pd.read_parquet(f"{w}/fills_2026.parquet"); days = sorted(f.day.unique()); todo = sorted(set(zip(f.day, f.coin)))
    with ProcessPoolExecutor(8) as ex: r = pd.DataFrame([y for z in ex.map(T.replay, [(w, *k) for k in todo]) for y in z])
    r["s"] = r.side.map({"buy": 1, "sell": -1}); used = set(); out = []
    for x in f.itertuples():
        z = r[(r.day == x.day) & (r.coin == x.coin) & (r.s == x.side) & (abs(r.filled - x.t) < 1.5) & ~r.index.isin(used)]
        if len(z): y = z.iloc[0]; used.add(z.index[0]); out.append((x.day, x.coin, x.side, round(x.usd), round(y.usd), round(x.pnl * 100, 2), round(y.percent, 2), round(x.secs), round(y.seconds), round((y.price / x.price - 1) * 100, 2)))
        else: out.append((x.day, x.coin, x.side, round(x.usd), None, round(x.pnl * 100, 2), None, round(x.secs), None, None))
    o = pd.DataFrame(out, columns=["day", "coin", "side", "usd_sim", "usd_bot", "pct_sim", "pct_bot", "sec_sim", "sec_bot", "price_diff%"]); print(f"all 2026: simulator {len(f)}, bot {len(r)}, same {o.usd_bot.notna().sum()}"); print("dollars: simulator", round((f.pnl * f.usd).sum()), "bot", round(r.dollars.sum())); both = o[o.usd_bot.notna()]; print("same fills: mean result", both.pct_sim.mean().round(2), both.pct_bot.mean().round(2))
    print("not in the bot:"); print(o[o.usd_bot.isna()].to_string(index=False)); e = r[~r.index.isin(used)]; print("only in the bot:"); print(e.assign(t=pd.to_datetime(e.filled, unit="s").dt.strftime("%H:%M:%S"))[["day", "t", "coin", "side", "usd", "percent", "seconds"]].round(2).to_string(index=False))
    both = both.assign(diff=both.pct_bot - both.pct_sim).sort_values("diff"); print("largest differences:"); print(pd.concat([both.head(5), both.tail(8)]).to_string(index=False))
