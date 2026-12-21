"""Record the best bid and ask of every shared perp on 4 venues once a second (public websockets, no keys).
usage: recorder.py <seconds> <out_dir>"""
import asyncio, json, os, pathlib, sys, time
import numpy as np, pandas as pd, websockets
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from names import canon

DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
secs, out = int(sys.argv[1]), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
m = pd.read_parquet(DATA / "markets.parquet").query("live")
m["coin"] = [canon(v, s) for v, s in zip(m.venue, m.sym)]
m = m.dropna(subset=["coin"])
n = m.groupby("coin").venue.nunique()
m = m[m.coin.isin(n[n >= 2].index)].sort_values(["venue", "sym"]).reset_index(drop=True)
ix = {(r.venue, r.sym): i for i, r in enumerate(m.itertuples())}
mid2sym = {int(r.mid): r.sym for r in m[m.venue == "LT"].itertuples()}
m[["venue", "sym", "coin"]].to_parquet(out / "symbols.parquet")
Q = np.full((len(m), 4), np.nan, "f8")          # bid, ask, bid size, ask size
SEEN = np.full(len(m), np.nan)                   # when this quote last changed
ALIVE = {}                                       # connection -> time of its last message
OWNER = {}                                       # row -> connection
MSG = {"HL": 0, "LT": 0, "AS": 0, "BY": 0}


def put(v, s, b, bs, a, as_):
    i = ix.get((v, s))
    if i is not None:
        Q[i] = [float(x) if x not in ("", None) else np.nan for x in (b, a, bs, as_)]; SEEN[i] = time.time()


async def conn(name, v, url, subs, rows, parse, ping=None):
    for r in rows:
        OWNER[r] = name
    while True:
        try:
            async with websockets.connect(url, open_timeout=20, max_size=2**25, ping_interval=20) as ws:
                for x in subs:
                    await ws.send(json.dumps(x)); await asyncio.sleep(0.03)
                last = time.time()
                while True:
                    raw = await asyncio.wait_for(ws.recv(), 45)
                    ALIVE[name] = time.time(); MSG[v] += 1
                    d = json.loads(raw)
                    if isinstance(d, dict) and d.get("type") == "ping":
                        await ws.send('{"type":"pong"}')
                    else:
                        parse(d)
                    if ping and time.time() - last > 20:
                        await ws.send(json.dumps(ping)); last = time.time()
        except Exception as e:
            Q[rows] = np.nan
            print(time.strftime("%H:%M:%S"), name, "reconnect", repr(e)[:140], flush=True)
            await asyncio.sleep(3)


def p_hl(d):
    if d.get("channel") == "bbo":
        x = d["data"]; b, a = x["bbo"]
        if b and a: put("HL", x["coin"], b["px"], b["sz"], a["px"], a["sz"])
def p_lt(d):
    if "ticker" in d:
        t = d["ticker"]; put("LT", mid2sym.get(int(d["channel"].split(":")[1])), t["b"]["price"], t["b"]["size"], t["a"]["price"], t["a"]["size"])
def p_as(d):
    x = d.get("data") or {}
    if x.get("e") == "bookTicker": put("AS", x["s"], x["b"], x["B"], x["a"], x["A"])
BYB = {}
def p_by(d):
    if str(d.get("topic", "")).startswith("orderbook.1."):
        x = d["data"]; c = BYB.setdefault(x["s"], [None, None])
        if x.get("b"): c[0] = x["b"][0]
        if x.get("a"): c[1] = x["a"][0]
        if c[0] and c[1]: put("BY", x["s"], c[0][0], c[0][1], c[1][0], c[1][1])


async def sampler():
    buf, t0, k = [], time.time(), 0
    while time.time() - t0 < secs:
        await asyncio.sleep(1 - time.time() % 1)
        now = time.time()
        q = Q.copy()
        for r, nme in OWNER.items():
            if now - ALIVE.get(nme, 0) > 10: q[r] = np.nan     # a silent connection is not a quote
        buf.append(np.column_stack([np.full(len(q), now), q, now - SEEN]).astype("f8"))
        if len(buf) == 600:
            np.save(out / f"q{k:03d}.npy", np.stack(buf)); k += 1; buf = []
            print(time.strftime("%H:%M:%S"), "chunk", k, "quoted", int(np.isfinite(q[:, 0]).sum()), "of", len(q), MSG, flush=True)
    if buf: np.save(out / f"q{k:03d}.npy", np.stack(buf))
    print("DONE", MSG, flush=True)


async def main():
    g = {v: list(m.index[m.venue == v]) for v in ("HL", "LT", "AS", "BY")}
    print({v: len(x) for v, x in g.items()}, "coins", m.coin.nunique(), flush=True)
    T = [conn("HL", "HL", "wss://api.hyperliquid.xyz/ws", [{"method": "subscribe", "subscription": {"type": "bbo", "coin": m.sym[i]}} for i in g["HL"]], g["HL"], p_hl, {"method": "ping"}),
         conn("AS", "AS", "wss://fstream.asterdex.com/stream?streams=!bookTicker", [], g["AS"], p_as)]
    for k in range(0, len(g["LT"]), 80):
        r = g["LT"][k:k + 80]
        T.append(conn(f"LT{k}", "LT", "wss://mainnet.zklighter.elliot.ai/stream", [{"type": "subscribe", "channel": f"ticker/{int(m.mid[i])}"} for i in r], r, p_lt))
    for k in range(0, len(g["BY"]), 120):
        r = g["BY"][k:k + 120]
        T.append(conn(f"BY{k}", "BY", "wss://stream.bybit.com/v5/public/linear", [{"op": "subscribe", "args": [f"orderbook.1.{m.sym[i]}" for i in r[j:j + 40]]} for j in range(0, len(r), 40)], r, p_by, {"op": "ping"}))
    tasks = [asyncio.create_task(t) for t in T]
    await sampler()
    for t in tasks: t.cancel()

asyncio.run(main())
