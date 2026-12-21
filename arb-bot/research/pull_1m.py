"""One-minute candles from 20 minutes before to 20 minutes after every large funding payment (events.parquet). Public endpoints, no keys."""
import asyncio, os, sys
import aiohttp, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pull, minute
OUT = pull.DATA / "ev1m"; OUT.mkdir(exist_ok=True); M = 60000


async def one(s, v, sym, g, bad):
    f = OUT / f"{v}__{sym}.parquet"; old = pd.read_parquet(f) if f.exists() else None
    if old is not None: g = [t for t in g if t not in set(old.S)]
    if not g: return
    async def ev(t):
        a, b = t - 20 * M, t + 20 * M
        if v == "BY":
            r = await pull.req(s, v, 1, pull.BY + "kline", params=dict(category="linear", symbol=sym, interval="1", start=a, end=b, limit=60))
            if r.get("retCode") != 0: raise RuntimeError(f"{sym} {r.get('retMsg')}")
            x = [(int(k[0]), *(float(y) for y in k[1:5]), float(k[6])) for k in r["result"]["list"]]
        else:
            r = await pull.req(s, v, 1, pull.AS + "klines", params=dict(symbol=sym, interval="1m", startTime=a, endTime=b, limit=60)); x = [(k[0], *(float(y) for y in k[1:5]), float(k[7])) for k in r]
        return [(t, *k) for k in x]
    try: rows = [y for z in await asyncio.gather(*(ev(int(t)) for t in g)) for y in z]
    except Exception as e: bad.append(f"{v} {sym} {e!r}"); return
    new = pd.DataFrame(rows, columns=["S", "t", "o", "h", "l", "c", "usd"]); (pd.concat([old, new], ignore_index=True) if old is not None else new).to_parquet(f)


async def main():
    e = minute.events(); bad = []
    print("events", len(e), e.groupby("v").size().to_dict(), flush=True)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as s:
        # the same minutes on the other exchange too, so that a hedge can be priced
        both = {("BY", c): set() for c in e[e.v == "BY"].sym} | {("AS", c): set() for c in e[e.v == "AS"].sym}
        have = {v: {f.stem.split("__")[1] for f in (pull.DATA / "fund").glob(f"{v}__*")} for v in ("BY", "AS")}
        for r in e.itertuples():
            both[r.v, r.sym].add(r.S); o = "AS" if r.v == "BY" else "BY"
            if r.sym in have[o]: both.setdefault((o, r.sym), set()).add(r.S)
        print("requests", sum(map(len, both.values())), flush=True); await asyncio.gather(*(one(s, v, c, sorted(g), bad) for (v, c), g in both.items()))
    print("DONE files", len(list(OUT.glob("*.parquet"))), "failed", len(bad), bad[:5], flush=True); sys.exit(1 if bad else 0)

asyncio.run(main())
