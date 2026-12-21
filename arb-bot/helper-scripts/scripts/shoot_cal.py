# Is tonight's overshoot on Lighter (20:09) visible in 1-minute candles? Window 19:50 to 20:20 only, the sealed part starts at 20:47.
import asyncio, os, sys, calendar, time
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import aiohttp, numpy as np, pandas as pd, pull
pull.LIM["LT"] = pull.Limiter(40, 2); d = sys.argv[1]
async def candles(S, v, sym, mid, t0, t1):      # 1-minute candles, at most 499 a call
    if v == "HL":
        r = await pull.req(S, v, 22, pull.HL, {"type": "candleSnapshot", "req": {"coin": sym, "interval": "1m", "startTime": t0, "endTime": t1}}); return [(x["t"], *(float(x[k]) for k in "ohlc")) for x in r or []]
    if v == "LT":
        r = await pull.req(S, v, 1, pull.LT + "candles", params=dict(market_id=mid, resolution="1m", start_timestamp=t0, end_timestamp=t1, count_back=500)); return [(x["t"], x["o"], x["h"], x["l"], x["c"]) for x in r.get("c") or []]
    r = await pull.req(S, v, 1, pull.BY + "kline", params=dict(category="linear", symbol=sym, interval="1", start=t0, end=t1, limit=1000)); return [(int(x[0]), *(float(y) for y in x[1:5])) for x in r["result"]["list"]]
async def main():
    s = pd.read_parquet(d + "/symbols.parquet"); m = pd.read_parquet(os.environ["ARB_DATA"] + "/markets.parquet"); mid = {r.sym: r.mid for r in m[m.venue == "LT"].itertuples()}
    t0 = calendar.timegm((2026, 12, 20, 12, 50, 0)) * 1000; t1 = t0 + 30 * 60000; out = []
    async with aiohttp.ClientSession() as S:
        async def one(v, coin, sym):
            try: r = await candles(S, v, sym, int(mid[sym]) if v == "LT" else None, t0, t1); out.extend([(v, coin, *k[:5]) for k in r if t0 <= k[0] < t1])
            except Exception as e: print("failed", v, sym, repr(e)[:100])
        both = set(s[s.venue == "LT"].coin) & set(s[s.venue == "HL"].coin); await asyncio.gather(*(one(r.venue, r.coin, r.sym) for r in s.itertuples() if r.coin in both and r.venue in ("LT", "BY", "HL")))
    k = pd.DataFrame(out, columns=["v", "coin", "t", "o", "h", "l", "c"]); k.to_parquet(os.path.join(os.environ["ARB_DATA"], "shoot_cal.parquet")); print(k.groupby("v").coin.nunique().to_dict())
    T = calendar.timegm((2026, 12, 20, 13, 8, 0)) * 1000; rows = []
    for coin, g in k.groupby("coin"):
        p = {v: x.set_index("t") for v, x in g.groupby("v")}
        if "LT" not in p: continue
        for ref in ("BY", "HL"):
            if ref not in p: continue
            r = (p["LT"].c / p[ref].c)[lambda z: z.index < T].median(); j = p["LT"].join(p[ref], rsuffix="_r", how="inner"); j = j[(j.index >= T) & (j.index < T + 5 * 60000)]
            rows.append((coin, ref, ((j.h / (j.h_r * r) - 1) * 1e4).max(), ((1 - j.l / (j.l_r * r)) * 1e4).max()))
    w = pd.DataFrame(rows, columns=["coin", "ref", "above", "below"]).pivot(index="coin", columns="ref", values=["above", "below"]).round(1); w.columns = [f"{a} {b}" for a, b in w.columns]
    w["most"] = w[["above BY", "below BY"]].max(axis=1); print("how far Lighter's extreme went beyond the other exchange's in the same minute, 20:08-20:12, in hundredths of a percent"); print(w.sort_values("most", ascending=False).head(16).to_string()); print("coins beyond 24:", int((w.most >= 24).sum()), "beyond 10:", int((w.most >= 10).sum()), "of", len(w))
asyncio.run(main())
