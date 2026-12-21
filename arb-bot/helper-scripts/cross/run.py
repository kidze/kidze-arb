import sys, os, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, wt2 as W
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    out = sys.argv[1]
    with ProcessPoolExecutor(8, initializer=W.low) as ex:
        for year in ("2025", "2026"):
            W.META = pd.read_parquet(f"{out}/meta_{year}.parquet"); c = W.META[(W.META.far >= .015) & (W.META.past >= 2e5) & ~W.META.sym.str.contains(":")]; good = set(c.day + "_" + c.sym); names = [n for n in (os.path.basename(f)[:-4] for f in glob.glob(f"{out}/ref/{year}-*.npy")) if n in good]
            f = pd.DataFrame([y for z in ex.map(W.one, [(out, n, .03, .005, W.BASE) for n in names], chunksize=8) for y in z]); f, d, cost, net = W.book(f, year, .005); f["dollars"] = f.pnl * f.usd; f.to_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"fills_{year}.parquet"))
            # a buy order that lies above the last purchase price (the ask) when it comes into force would cross the market and be refused
            side = f.side; opp = np.where(side > 0, f.ask_at, f.bid_at); cross = side * (f.price - opp) >= 0; lastx = side * (f.price - f.last_at) >= 0; age = f.t - f.since
            print(f"{year}: fills {len(f)}, ${f.dollars.sum():.0f} | order would have crossed the last opposite trade when it was placed: {int(cross.sum())} fills, ${f.dollars[cross].sum():.0f} | crossed the last trade of any kind: {int(lastx.sum())}, ${f.dollars[lastx].sum():.0f}")
            gap = side * (f.before / f.price - 1); print("   how old was the order when hit, seconds:", {q: round(float(age.quantile(q)), 1) for q in (.1, .25, .5, .75, .9)}, "| dollars from orders younger than 1 s:", round(f.dollars[age < 1].sum()), "from", int((age < 1).sum()), "fills")
            print("   last trade before the hit was this far on the safe side of our order:", {q: f"{gap.quantile(q):+.1%}" for q in (0, .1, .25, .5, .75, .9)}, "| fills where it was already beyond our price:", int((gap <= 0).sum()), f"${f.dollars[gap <= 0].sum():.0f}")
            z = f[cross | lastx | (gap <= 0)]; print(z.assign(age=age, safe=gap, oppo=side * (opp / f.price - 1))[["day", "coin", "side", "usd", "age", "safe", "oppo", "dollars"]].round(3).to_string(index=False))
