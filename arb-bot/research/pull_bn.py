"""Binance perps from the public file archive (data.binance.vision), never from its trading API. Full months only, so it ends 2026-11-30."""
import asyncio, io, os, re, sys, time, zipfile
import aiohttp, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from names import canon
from pull import DATA
B = "https://data.binance.vision/data/futures/um/monthly/"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
MONTHS = [str(m) for m in pd.period_range("2025-01", "2026-11", freq="M")]
sem = asyncio.Semaphore(16); miss = []


async def fetch(s, url):
    for k in range(6):
        async with sem:
            try:
                async with s.get(url) as r:
                    if r.status == 404: return None
                    if r.status == 200: return await r.read()
            except (aiohttp.ClientError, asyncio.TimeoutError): pass
        await asyncio.sleep(2 * (k + 1))
    miss.append(url); return None


async def symbols(s):
    out, mark = [], ""
    while True:
        async with s.get(S3, params=dict(prefix="data/futures/um/monthly/fundingRate/", delimiter="/", marker=mark)) as r: t = await r.text()
        got = re.findall(r"<Prefix>data/futures/um/monthly/fundingRate/([A-Z0-9]+)/</Prefix>", t); out += got
        if "<IsTruncated>true" not in t or not got: return sorted(set(out))
        mark = f"data/futures/um/monthly/fundingRate/{got[-1]}/"


def read(b):
    z = zipfile.ZipFile(io.BytesIO(b)); d = pd.read_csv(z.open(z.namelist()[0]), header=None, dtype=str)
    return d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float)           # some months carry a header row


async def one(s, sym):
    f, c = await asyncio.gather(asyncio.gather(*(fetch(s, f"{B}fundingRate/{sym}/{sym}-fundingRate-{m}.zip") for m in MONTHS)),
                                asyncio.gather(*(fetch(s, f"{B}klines/{sym}/4h/{sym}-4h-{m}.zip") for m in MONTHS)))
    f, c = [read(x) for x in f if x], [read(x) for x in c if x]
    if not f or not c: return None
    f, c = pd.concat(f), pd.concat(c)
    f = pd.DataFrame({"t": f[0].astype("int64"), "rate": f[2], "aux": f[1]}).drop_duplicates("t").sort_values("t")
    c = pd.DataFrame({"t": c[0].astype("int64"), "o": c[1], "h": c[2], "l": c[3], "c": c[4], "usd": c[7]}).drop_duplicates("t").sort_values("t")
    f.to_parquet(DATA / "fund" / f"BN__{sym}.parquet"); c.to_parquet(DATA / "c4h" / f"BN__{sym}.parquet")
    return dict(venue="BN", sym=sym, coin=canon("BY", sym), mid=0, live=True, days=len(c) // 6, t0=int(c.t.min()))


async def main():
    coins = set(pd.read_parquet(DATA / "universe.parquet").coin)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as s:
        sy = [x for x in await symbols(s) if canon("BY", x) in coins]; print("Binance symbols to fetch", len(sy), flush=True)
        r = [x for x in await asyncio.gather(*(one(s, x) for x in sy)) if x]
    pd.DataFrame(r).to_parquet(DATA / "universe_bn.parquet"); print("DONE", len(r), "markets, files that failed:", len(miss), miss[:3]); sys.exit(bool(miss))

asyncio.run(main())
