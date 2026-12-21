"""Recorded pictures of Hyperliquid's order book (20 levels a side, about two a second; free at tardis.dev for the first day of each month) for the coin days on which the test has a fill.
With them the way out of a position is priced against the real book instead of against the trades that followed (tests/test_bot.py with books=<folder>).
usage: wide2_books.py get <folder for the books> <fills parquet of 'wide2.py final'> [more fills files]
       wide2_books.py look <folder for the books> <fills parquet>      what the book looked like at the fills: dollars within 0.5% of the fair price, seconds until $2,000 were there"""
import io, os, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

LEVELS = 20


def get(a):
    out, day, coin = a; f = os.path.join(out, f"{day}_{coin}.npz")
    if os.path.exists(f): return None
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://datasets.tardis.dev/v1/hyperliquid/book_snapshot_25/{day.replace('-', '/')}/{coin}.csv.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as r: b = r.read()
        x = pd.read_csv(io.BytesIO(b), compression="gzip"); t = x.timestamp.values / 1e6; o = np.argsort(t, kind="stable")
        side = lambda s: np.stack([np.column_stack([x[f"{s}[{i}].price"].values, x[f"{s}[{i}].amount"].values]) for i in range(LEVELS)], axis=1)[o].astype(np.float32)
        np.savez_compressed(f + ".part.npz", t=t[o], bids=side("bids"), asks=side("asks")); os.replace(f + ".part.npz", f); return f"{day} {coin}: {len(t):,} pictures, {len(b) / 1e6:.1f} MB"
    except urllib.error.HTTPError as e: return f"{day} {coin}: NO BOOK ({e.code})"
    except Exception as e: return f"{day} {coin}: FAILED {e!r}"[:160]


def load(folder, day, coin):
    """(time of each picture, bids [n, level, (price, coins)], asks) or None."""
    f = os.path.join(folder, f"{day}_{coin}.npz")
    if not os.path.exists(f): return None
    z = np.load(f); return z["t"], z["bids"], z["asks"]


def levels(side, i):
    """One side of picture i as [(price, coins), ...], best price first."""
    return [(p, q) for p, q in side[i].tolist() if p == p and q == q and q > 0]


if __name__ == "__main__":
    what, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); f = pd.concat([pd.read_parquet(x)[["day", "coin"]] for x in sys.argv[3:]]); todo = sorted(set(zip(f.day, f.coin)))
    if what == "get":
        with ThreadPoolExecutor(4) as ex:
            for r in ex.map(get, [(out, d, c) for d, c in todo]):
                if r: print(r, flush=True)
        have = sum(os.path.exists(os.path.join(out, f"{d}_{c}.npz")) for d, c in todo); print(f"coin days with a fill {len(todo)} | books here {have}")
