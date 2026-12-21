"""Only information, both years already opened: dollars by how fast the orders follow and how fast the hedge is (chosen setting 3%, 0.5%)."""
import sys, json, os, glob
sys.path.insert(0, "arb-bot/research"); import numpy as np, pandas as pd, wide_ticks as W
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    out = sys.argv[1]
    with ProcessPoolExecutor(10, initializer=W.low) as ex:
        for year in ("2025", "2026"):
            W.META = pd.read_parquet(f"{out}/meta_{year}.parquet"); c = W.META[(W.META.far >= .015) & (W.META.past >= 2e5) & ~W.META.sym.str.contains(":")]; good = set(c.day + "_" + c.sym); names = [n for n in (os.path.basename(f)[:-4] for f in glob.glob(f"{out}/ref/{year}-*.npy")) if n in good]
            for mv in (0.2, 0.35, 0.5, 0.7, 1.0, 1.5, 2.0):
                row = []
                for hg in (0.5, 1.0, 2.0):
                    r = [y for z in ex.map(W.one, [(out, n, .03, .005, {**W.BASE, "move": mv, "hedge": hg}) for n in names], chunksize=8) for y in z]; f, d, cost, net = W.book(pd.DataFrame(r), year, .005); row.append(f"${net.sum():6.0f} ({len(f)} fills, {np.mean(f.pnl > 0):.0%} won, worst {f.pnl.min():+.0%})")
                print(year, f"orders follow after {mv:4.2f} s | hedge after 0.5 / 1 / 2 s:", " | ".join(row), flush=True)
