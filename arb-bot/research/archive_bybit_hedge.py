# Same limit orders on Lighter, but fair price and hedge from Bybit (0.055% fee, fast). Bybit's quotes are taken from its trades, half a basis point either side. 1 May, seven coins.
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, xemm2_clocks as C
src, npy, day = sys.argv[1], sys.argv[2], "2026-05-01"; d0 = pd.Timestamp(day, tz="UTC").timestamp(); rows = []
for coin in ("BTC", "ETH", "SOL", "DOGE", "ZEC", "XRP", "HYPE"):
    b = pd.read_csv(f"{src}/bybit_trades_2026_05_01_{coin}USDT.csv.gz", usecols=["timestamp", "local_timestamp", "price"]); up = np.maximum.accumulate; o, a, p = up(b.timestamp.values / 1e6), up(b.local_timestamp.values / 1e6), b.price.values
    keep = np.append(np.diff(p) != 0, True); H = np.column_stack([a, p * (1 - .5e-4), p * (1 + .5e-4), np.full(len(p), 1e12), np.full(len(p), 1e12), o])[keep]; Q, T = (np.load(f"{npy}/{day}/{coin}_{k}.npy") for k in "QT"); D = C.Day(H, None, Q, T, d0 + 5, min(H[-1, 0], Q[-1, 5]) - 5)
    for known, nm in ((None, "message"), (0.003, "at once")):
        for e, t in ((4e-4, 5e-4), (8e-4, 5e-4), (16e-4, 5e-4), (24e-4, 5e-4), (48e-4, 10e-4)):
            for hl in (0.02, 0.1): y = D.run(0.4e-4, 5.5e-4, e, 0.02, hl, t, fit=0.0, mtake=2.8e-4, known=known, hown=hl); rows.append((coin, nm, hl, e * 1e4, y["pnl"], y["fills"], y["usd"], y["moves"]))
r = pd.DataFrame(rows, columns=["coin", "own fills known", "hedge after s", "edge bp", "pnl", "fills", "usd", "moves"]); g = r.groupby(["own fills known", "hedge after s", "edge bp"])[["pnl", "fills", "usd", "moves"]].sum().round(1); g["bp"] = (g.pnl / g.usd * 1e4).round(1); print(g.to_string()); print(r[(r["edge bp"] == 24) & (r["hedge after s"] == 0.02)].pivot_table(index="coin", columns="own fills known", values="pnl").round(2).T.to_string())
