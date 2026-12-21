# one-at-a-time sensitivity on 2025 only
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import pandas as pd, sim, grid
from concurrent.futures import ProcessPoolExecutor
BASE = dict(look=6, fast=6, enter=.2, exit=0.0, hold=3.0, mult=1.5, k=6, lev=2.0, trim=1.5, im=.25, delta=.6, floor=2e6, maxfrac=.002, pastgap=.05, maxgap=.03, maxspread=10.0)
STAR = dict(look=[3, 12, 18, 42], fast=[1, 2, 3], enter=[.05, .1, .4, .8], exit=[-.1, -.05, .05, .1], hold=[1.0, 2.0, 5.0, 10.0], mult=[1.0, 2.0, 3.0], k=[3, 4, 8, 12, 16], lev=[1.0, 1.5, 3.0, 4.0], trim=[1.25, 2.0, 9e9], im=[.15, .4, .5, 1.0],
            delta=[.3, 1.0, 1.5, 3.0], floor=[5e5, 1e6, 5e6, 1e7, 3e7], maxfrac=[.0005, .001, .005], pastgap=[.02, .1, .3], maxspread=[2.0, 4.0, 30.0], late=[1, 2], cost=[0.0, 2.0, 3.0], stop=[.25, .5])
if __name__ == "__main__":
    sets = eval(sys.argv[1]); jobs = [dict(venues=v, **BASE) for v in sets] + [{**BASE, "venues": v, k: x} for v in sets for k, xs in STAR.items() for x in xs]
    tags = [(v, "BASE", "") for v in sets] + [(v, k, x) for v in sets for k, xs in STAR.items() for x in xs]
    with ProcessPoolExecutor(6, initializer=grid.init) as ex: r = list(ex.map(grid.job, jobs, chunksize=2))
    d = pd.DataFrame([dict(set="+".join(sim.VEN[i] for i in v), what=k, value=x, text=f"{z['cagr']:.1f} / {z['dd']:.1f} / {z['trades']}" + (f" L{z['liq']}" if z["liq"] else "")) for (v, k, x), z in zip(tags, r)])
    print("yearly % / worst drop % / trades (L = liquidations)"); print(d.pivot_table(index=["what", "value"], columns="set", values="text", aggfunc="first", sort=False).to_string())
