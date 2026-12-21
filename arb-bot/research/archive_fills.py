# Follow single fills back to the raw csv rows. Choosing days only. usage: arch_fills.py <csv folder> <npy folder> <day> <coin> <edge bp> <move bp> <how many>
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, archive_run as A, xemm2_clocks as C
csv, npy, day, coin, e, o, n = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]) / 1e4, float(sys.argv[6]) / 1e4, int(sys.argv[7]); assert day in A.CHOOSE
H, Q, T = (np.load(f"{npy}/{day}/{coin}_{k}.npy") for k in "HQT"); d0 = pd.Timestamp(day, tz="UTC").timestamp(); D = C.Day(H, None, Q, T, d0 + 5, min(H[-1, 0], Q[-1, 5]) - 5); y = D.run(**A.FIX, edge=e, tol=o, qlat=.02, hlat=.2); print(coin, {k: round(float(v), 2) for k, v in y.items() if k not in ("log", "busiest")})
c = ["timestamp", "local_timestamp", "bid_price", "ask_price", "bid_amount", "ask_amount"]; h, q, t = (pd.read_csv(f"{csv}/{day}/{coin}_{k}.csv.gz") for k in ("HL_book_ticker", "LT_book_ticker", "LT_trades")); last = -9
for a, d, usd, cash, pos, p in y["log"]:
    if a - last < 60: continue
    last = a; n -= 1
    if n < 0: break
    us = a * 1e6; z = t[(t.timestamp - us).abs() < 400000]; arr = z.local_timestamp.min() if len(z) else us; hh = h[(h.local_timestamp > us - 600000) & (h.local_timestamp < us + 1200000)]; k = h[h.local_timestamp <= arr + 200000].iloc[-1]; b = h[h.local_timestamp <= us - 20000].iloc[-1]; g = D.ratio[min(int((a - D.t0) / .1), len(D.ratio) - 1)]
    print(f"\n{pd.Timestamp(a, unit='s')} {'BUY' if d > 0 else 'SELL'} ${usd:,.0f} at {p:.6g} on Lighter | usual ratio Lighter/Hyperliquid {g:.5f} | Hyperliquid seen before {b.bid_price:.6g}/{b.ask_price:.6g}, {(p / (g * (b.bid_price if d > 0 else b.ask_price)) - 1) * 1e4:+.1f} bp from it | hedge 0.2 s after the message at {(k.bid_price if d > 0 else k.ask_price):.6g} -> {((k.bid_price * g / p - 1) if d > 0 else (p / (k.ask_price * g) - 1)) * 1e4:+.1f} bp before fees")
    q1 = q[(q.local_timestamp > us - 1000000) & (q.local_timestamp < us + 60e6)]; q1 = q1.assign(mid=(q1.bid_price + q1.ask_price) / 2); w = [(s, q1[q1.local_timestamp <= us + s * 1e6]) for s in (-.5, 0, .5, 2, 10, 59)]; print("   Lighter middle price, bp from our price, at -0.5 s, 0, +0.5, +2, +10, +59 s:", [round((x.mid.iloc[-1] / p - 1) * 1e4, 1) if len(x) else None for s, x in w], "| trades within 0.4 s:", len(z), f"${(z.price * z.amount).sum():,.0f}", "from %.6g to %.6g" % (z.price.max(), z.price.min()) if len(z) else "")
    hm = [(s, h[h.local_timestamp <= us + s * 1e6].iloc[-1]) for s in (-.5, 0, .5, 2, 10, 59)]; print("   Hyperliquid middle price x ratio, same moments:                              ", [round(((x.bid_price + x.ask_price) / 2 * g / p - 1) * 1e4, 1) for s, x in hm])
