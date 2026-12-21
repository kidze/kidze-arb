"""Information on both opened years: what happens with other order sizes (cash = five times the order), and how wide the result per day scatters."""
import sys, os, glob
import numpy as np, pandas as pd, wide_ticks as W
from concurrent.futures import ProcessPoolExecutor
def job(a):
    W.SIZE = a[0]; return W.one(a[1])
if __name__ == "__main__":
    out = sys.argv[1]; D = {}
    with ProcessPoolExecutor(8, initializer=W.low) as ex:
        for year in ("2025", "2026"):
            W.META = pd.read_parquet(f"{out}/meta_{year}.parquet"); c = W.META[(W.META.far >= .015) & (W.META.past >= 2e5) & ~W.META.sym.str.contains(":")]; good = set(c.day + "_" + c.sym); names = [n for n in (os.path.basename(f)[:-4] for f in glob.glob(f"{out}/ref/{year}-*.npy")) if n in good]
            for size in (500, 1000, 2000, 5000, 10000, 20000):
                r = [y for z in ex.map(job, [(float(size), (out, n, .03, .005, W.BASE)) for n in names], chunksize=8) for y in z]; W.SIZE = float(size); f, d, cost, net = W.book(pd.DataFrame(r), year, .005); D[(year, size)] = net
                print(year, f"order ${size:6,d}, cash ${size * 5:7,d}: fills {len(f)}, mean {(f.pnl * f.usd).sum() / f.usd.sum():+.2%} of the dollars, net ${net.sum():7.0f} in 12 days = {net.sum() / 12 / (size * 5):.2%} a day, median time to close {f.secs.median():.0f} s, worst fill ${(f.pnl * f.usd).min():.0f}", flush=True)
    rng = np.random.default_rng(0)
    for year in ("2025", "2026"):
        x = D[(year, 2000)].values; b = rng.choice(x, (20000, 12)).mean(axis=1); print(year, "dollars a day, $2,000 orders: mean", round(x.mean()), "| 90% range of the mean from 12 days", np.percentile(b, [5, 95]).round(), "| median day", round(np.median(x)), "| worst day", round(x.min()))
