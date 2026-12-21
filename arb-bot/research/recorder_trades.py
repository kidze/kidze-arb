"""Record every best bid/ask change AND every trade for coins listed on Lighter and at least one other exchange (public websockets, no keys).
Needed to judge "leave a limit order there, hedge on Lighter": a limit order is only filled by a real trade.
usage: recorder_trades.py <seconds> <out_dir> [smallest dollars traded a day, default 1000000]

Row: local receive time, row of the market, kind (0 quote, 1 trade), a, b, c, d
     quote: bid, ask, bid size, ask size        trade: price, size, +1 buyer was the taker / -1 seller was the taker, exchange time (ms)"""
import asyncio, json, os, pathlib, sys, time
import numpy as np, pandas as pd, websockets
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from names import canon

DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
secs, out = int(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
m = pd.read_parquet(DATA / "markets.parquet").query("live").copy()
m["coin"] = [canon(v, s) for v, s in zip(m.venue, m.sym)]; m = m.dropna(subset=["coin"])
d = pd.read_parquet(DATA / "daily.parquet", columns=["venue", "sym", "t", "usd"]); d = d[d.t < d.t.max()].sort_values("t").groupby(["venue", "sym"]).usd.apply(lambda x: x.tail(7).mean()).rename("vol").reset_index()
m = m.merge(d, on=["venue", "sym"], how="left"); m = m[m.vol >= (float(sys.argv[3]) if len(sys.argv) > 3 else 1e6)]
lt = set(m[m.venue == "LT"].coin); other = set(m[m.venue != "LT"].coin); m = m[m.coin.isin(lt & other)].sort_values(["venue", "sym"]).reset_index(drop=True)
m[["venue", "sym", "coin", "vol"]].to_parquet(out / "symbols.parquet")
ix = {(r.venue, r.sym): i for i, r in enumerate(m.itertuples())}; mid2 = {int(r.mid): i for i, r in enumerate(m.itertuples()) if r.venue == "LT"}
BUF, CNT, BYB, GAPS = [], {v: [0, 0] for v in ("HL", "LT", "AS", "BY")}, {}, []


def q(v, i, b, bs, a, as_):
    if i is not None and b and a: BUF.append((time.time(), i, 0, float(b), float(a), float(bs or 0), float(as_ or 0))); CNT[v][0] += 1
def tr(v, i, p, s, side, t):
    if i is not None: BUF.append((time.time(), i, 1, float(p), float(s), side, float(t))); CNT[v][1] += 1


def p_hl(d):
    x = d.get("data")
    if d.get("channel") == "bbo":
        b, a = x["bbo"]
        if b and a: q("HL", ix.get(("HL", x["coin"])), b["px"], b["sz"], a["px"], a["sz"])
    elif d.get("channel") == "trades" and isinstance(x, list):
        for z in x: tr("HL", ix.get(("HL", z["coin"])), z["px"], z["sz"], 1 if z["side"] == "B" else -1, z["time"])
def p_lt(d):
    if d.get("type") == "update/trade":                                                                       # only new trades, not the history sent on connecting
        for z in d.get("trades") or []: tr("LT", mid2.get(int(z["market_id"])), z["price"], z["size"], 1 if z["is_maker_ask"] else -1, z["timestamp"])
    elif "ticker" in d: t = d["ticker"]; q("LT", mid2.get(int(d["channel"].split(":")[1])), t["b"]["price"], t["b"]["size"], t["a"]["price"], t["a"]["size"])
def p_as(d):
    x = d.get("data") or {}
    if x.get("e") == "bookTicker": q("AS", ix.get(("AS", x["s"])), x["b"], x["B"], x["a"], x["A"])
    elif x.get("e") == "aggTrade": tr("AS", ix.get(("AS", x["s"])), x["p"], x["q"], -1 if x["m"] else 1, x["T"])
def p_by(d):
    t = str(d.get("topic", ""))
    if t.startswith("orderbook.1."):
        x = d["data"]; c = BYB.setdefault(x["s"], [None, None])
        if x.get("b"): c[0] = x["b"][0]
        if x.get("a"): c[1] = x["a"][0]
        if c[0] and c[1]: q("BY", ix.get(("BY", x["s"])), c[0][0], c[0][1], c[1][0], c[1][1])
    elif t.startswith("publicTrade."):
        for z in d["data"]: tr("BY", ix.get(("BY", z["s"])), z["p"], z["v"], 1 if z["S"] == "Buy" else -1, z["T"])


async def conn(name, rows, url, subs, parse, ping=None):
    while True:
        try:
            async with websockets.connect(url, open_timeout=20, max_size=2**25, ping_interval=20) as ws:
                for x in subs: await ws.send(json.dumps(x)); await asyncio.sleep(0.03)
                last = time.time()
                while True:
                    d = json.loads(await asyncio.wait_for(ws.recv(), 45))
                    if isinstance(d, dict) and d.get("type") == "ping": await ws.send('{"type":"pong"}')
                    else: parse(d)
                    if ping and time.time() - last > 20: await ws.send(json.dumps(ping)); last = time.time()
        except Exception as e:
            now = time.time(); GAPS.append((now, name)); [BUF.append((now, r, 0, np.nan, np.nan, 0.0, 0.0)) for r in rows]          # no quote while disconnected
            print(time.strftime("%H:%M:%S"), name, "reconnect", repr(e)[:140], flush=True); await asyncio.sleep(3)


async def main():
    g = {v: list(m.index[m.venue == v]) for v in ("HL", "LT", "AS", "BY")}; print({v: len(x) for v, x in g.items()}, "coins", m.coin.nunique(), flush=True); T = []
    T.append(conn("HL", g["HL"], "wss://api.hyperliquid.xyz/ws", [{"method": "subscribe", "subscription": {"type": k, "coin": m.sym[i]}} for i in g["HL"] for k in ("bbo", "trades")], p_hl, {"method": "ping"}))
    for k in range(0, len(g["AS"]), 60):
        r = g["AS"][k:k + 60]; T.append(conn(f"AS{k}", r, "wss://fstream.asterdex.com/stream?streams=" + "/".join(f"{m.sym[i].lower()}@{c}" for i in r for c in ("bookTicker", "aggTrade")), [], p_as))
    for k in range(0, len(g["LT"]), 40):
        r = g["LT"][k:k + 40]; T.append(conn(f"LT{k}", r, "wss://mainnet.zklighter.elliot.ai/stream", [{"type": "subscribe", "channel": f"{c}/{int(m.mid[i])}"} for i in r for c in ("ticker", "trade")], p_lt))
    for k in range(0, len(g["BY"]), 80):
        r = g["BY"][k:k + 80]; T.append(conn(f"BY{k}", r, "wss://stream.bybit.com/v5/public/linear", [{"op": "subscribe", "args": [f"{c}.{m.sym[i]}" for i in r[j:j + 20] for c in ("orderbook.1", "publicTrade")]} for j in range(0, len(r), 20)], p_by, {"op": "ping"}))
    tasks = [asyncio.create_task(t) for t in T]; t0, n = time.time(), 0
    while time.time() - t0 < secs:
        await asyncio.sleep(min(120, max(1, secs - (time.time() - t0)))); x = np.array(BUF, "f8"); BUF.clear()
        np.save(out / f"e{n:03d}.npy", x); n += 1; print(time.strftime("%H:%M:%S"), "part", n, "rows", len(x), {v: tuple(c) for v, c in CNT.items()}, flush=True)
    for t in tasks: t.cancel()
    print("DONE", {v: tuple(c) for v, c in CNT.items()}, "reconnects", len(GAPS), flush=True)

asyncio.run(main())
