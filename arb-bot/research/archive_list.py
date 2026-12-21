"""Which files are needed from the free sample days of tardis.dev (the first day of each month, no key needed), and how big they are.
For each day: coins that traded at least $0.2M a day on Lighter AND Hyperliquid on average over the seven days BEFORE it. Only file sizes are asked for here.
usage: archive_list.py <folder with lighter.json and hyperliquid.json from api.tardis.dev> <out.parquet>"""
import json, os, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from names import canon
DATA = pathlib.Path(os.environ["ARB_DATA"]); here = pathlib.Path(sys.argv[1]); URL = "https://datasets.tardis.dev/v1/"
DAYS = [f"2026-{m:02d}-01" for m in range(5, 13)]
m = pd.read_parquet(DATA / "markets.parquet").copy(); m["coin"] = [canon(v, s) for v, s in zip(m.venue, m.sym)]; m = m.dropna(subset=["coin"]); m = m[m.venue.isin(["LT", "HL"])]
d = pd.read_parquet(DATA / "daily.parquet", columns=["venue", "sym", "t", "usd"]); d = d[d.venue.isin(["LT", "HL"])]; have = {e: {x["id"]: x for x in json.load(open(here / f"{e}.json"))["datasets"]["symbols"]} for e in ("lighter", "hyperliquid")}; rows = []
for day in DAYS:
    t = int(pd.Timestamp(day, tz="UTC").timestamp() * 1000); w = d[(d.t >= t - 7 * 86400000) & (d.t < t)].groupby(["venue", "sym"]).usd.agg(["sum", "size"]); w = w[w["size"] >= 5]; vol = (w["sum"] / w["size"]).rename("vol").reset_index()
    x = m.merge(vol, on=["venue", "sym"]); x = x[x.vol >= 2e5].sort_values("vol", ascending=False).drop_duplicates(["venue", "coin"]); a, b = x[x.venue == "LT"].set_index("coin"), x[x.venue == "HL"].set_index("coin")
    for coin in sorted(set(a.index) & set(b.index)):
        i, s = str(int(a.mid[coin])), b.sym[coin].upper()
        if i not in have["lighter"] or s not in have["hyperliquid"]: print("not in the archive", day, coin, i, s); continue
        rows += [(day, coin, "LT", "book_ticker", f"lighter/book_ticker/{day.replace('-', '/')}/{i}"), (day, coin, "LT", "trades", f"lighter/trades/{day.replace('-', '/')}/{i}"), (day, coin, "HL", "book_ticker", f"hyperliquid/book_ticker/{day.replace('-', '/')}/{urllib.request.quote(s, safe='')}")]
f = pd.DataFrame(rows, columns=["day", "coin", "venue", "kind", "path"])


def size(p):
    for k in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL + p + ".csv.gz", headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"}), timeout=30); return int(r.headers.get("Content-Range", "/-1").split("/")[-1])
        except Exception as e: err = e; time.sleep(1 + k)
    return -int(getattr(err, "code", 1))


with ThreadPoolExecutor(12) as ex: f["bytes"] = list(ex.map(size, f.path))
f.to_parquet(sys.argv[2]); g = f[f.bytes > 0]; print("coins per day", f.groupby("day").coin.nunique().to_dict()); print("GB per day", (g.groupby("day").bytes.sum() / 1e9).round(2).to_dict()); print("GB by type", (g.groupby(["venue", "kind"]).bytes.sum() / 1e9).round(2).to_dict(), "total", round(g.bytes.sum() / 1e9, 2))
print("missing files", f[f.bytes <= 0].groupby(["day", "venue", "kind", "bytes"]).size().to_dict()); print(g.sort_values("bytes", ascending=False).head(6)[["day", "coin", "venue", "kind", "bytes"]].to_string(index=False))
