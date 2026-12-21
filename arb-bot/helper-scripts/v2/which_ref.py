"""For the coin days with a fill: did the reference price in the test come from Bybit or, where Bybit does not have the coin, from Binance (which the live bot does not read)?
The test took the first that exists of: Bybit COINUSDT, Bybit 1000COINUSDT, Binance COINUSDT, Binance 1000COINUSDT, Bybit 10000COINUSDT (research/wide_ticks.py get).
usage: which_ref.py <fills parquet> [...]"""
import sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pandas as pd


def size(ex, day, s):
    """Size of the day's trade file in bytes (0: there is none). One request at a time, slowly: the site refuses fast series."""
    for wait in (0, 20, 40, 80, 160):
        time.sleep(1.2 + wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://datasets.tardis.dev/v1/{ex}/trades/{day.replace('-', '/')}/{s}.csv.gz", headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"}), timeout=60) as r:
                cr = r.headers.get("Content-Range", ""); return int(cr.split("/")[-1]) if "/" in cr else 10 ** 9
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return 0
            if e.code != 429: raise
    raise RuntimeError("the site keeps refusing")


def which(a):
    day, sym = a; base = sym[1:] if sym[:1] == "k" and sym[1:].isupper() else sym
    for ex, s in (("bybit", base + "USDT"), ("bybit", "1000" + base + "USDT")):
        if size(ex, day, s) >= 2000: return day, sym, ex, s
    return day, sym, "not Bybit", ""                     # then the test took Binance (or Bybit's 10000COIN, which no coin with a fill has)


if __name__ == "__main__":
    for fn in sys.argv[1:]:
        f = pd.read_parquet(fn); f["u"] = f.pnl * f.usd; todo = sorted(set(zip(f.day, f.coin)))
        with ThreadPoolExecutor(1) as ex: r = pd.DataFrame(list(ex.map(which, todo)), columns=["day", "coin", "ex", "ref"])
        f = f.merge(r, on=["day", "coin"]); g = f.groupby("ex").agg(fills=("u", "size"), dollars=("u", "sum"), coin_days=("coin", lambda x: len(set(zip(f.loc[x.index, "day"], x))))); print(fn.replace("\\", "/").split("/")[-1]); print(g.round(0).to_string())
        o = f[f.ex != "bybit"]; print(o[["day", "coin", "ex", "ref", "side", "X", "usd", "pnl", "u"]].round(4).to_string(index=False) if len(o) else "   every fill has a Bybit reference")
