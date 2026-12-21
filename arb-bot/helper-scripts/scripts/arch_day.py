# All settings on given CHOOSING days. usage: arch_day.py <npy> <out.parquet> <day> ...
import sys, os, time
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, archive_run as A
if __name__ == "__main__":
    days = sys.argv[3:]; assert set(days) <= set(A.CHOOSE); t = time.time()
    r = A.many(sys.argv[1], days, [("base", dict(edge=e, tol=o, qlat=0.02, hlat=0.20)) for e, o in A.GRID], 6); r.to_parquet(sys.argv[2]); g = A.perday(r); print("seconds", round(time.time() - t), "coins", r.coin.nunique())
    S = g.groupby(["edge", "tol"])[["net", "pnl", "mid", "fills", "usd", "moves", "extra", "left"]].sum(); S["cash"] = [A.cash(r[(r.edge == e) & (r.tol == o)]) for e, o in S.index]; print(S.round(1).to_string())
    for e, o in ((24e-4, 5e-4), (48e-4, 20e-4)):
        z = r[(r.edge == e) & (r.tol == o)]; b = z.groupby("coin")[["pnl", "fills", "usd", "moves"]].mean(); print("\nedge", e * 1e4, "move", o * 1e4, "| coins with fills", int((b.fills > 0).sum()), "up", int((b.pnl > 0).sum()), "down", int((b.pnl < 0).sum())); print(b.sort_values("pnl", ascending=False).head(8).round(2).to_string()); print(b.sort_values("pnl").head(4).round(2).to_string())
