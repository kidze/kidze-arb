# HINDSIGHT ceiling, run after the sealed reads. Only usable to say "even the luckiest choice would have made X". Never to pick a setting.
import sys, os, json, itertools
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, sim, grid
from concurrent.futures import ProcessPoolExecutor
P = None
def init():
    global P; P = grid.load(dev_only=False)
    import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
def job(c):
    coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
    end = min(int(P["T"][np.flatnonzero(np.isfinite(P["C"][:, :, j]).any(1)).max()]) for j in c["venues"])
    r = sim.run(P, sim.Cfg(**c), coef, t0=grid.DEV1, t1=end); return {**c, **sim.stats(r)}
if __name__ == "__main__":
    nm = lambda v: "+".join(sim.VEN[i] for i in v); SETS = [(0, 1), (1, 2), (0, 1, 2), (1, 3), (1, 4), (0, 1, 3), (0, 1, 4)]
    with ProcessPoolExecutor(int(os.environ["ARB_WORKERS"]), initializer=init) as ex:
        a = [dict(venues=v, **dict(zip(grid.AXES, x))) for v in SETS for x in itertools.product(*grid.AXES.values())]
        g = pd.DataFrame(ex.map(job, a, chunksize=4))
        free = dict(look=[6, 12, 18], enter=[.05, .2], exit=[0.0], hold=[3.0], k=[4, 8, 16], lev=[1.0, 2.0, 3.0], trim=[1.25, 9e9], im=[.25], cost=[0.0], plan=[0.0], feemult=[0.0])
        z = pd.DataFrame(ex.map(job, [dict(venues=v, **dict(zip(free, x))) for v in SETS for x in itertools.product(*free.values())], chunksize=4))
    print("2026 with real costs, all 972 settings per set:")
    for v, h in g.groupby("venues"): s = h[h.liq == 0]; print(f"  {nm(v):10s} median {h.cagr.median():5.1f} | best that was never liquidated {s.cagr.max():5.1f} | share of settings at 20% or more {(h.cagr >= 20).mean()*100:.1f}% | positive {(h.cagr > 0).mean()*100:.0f}%")
    print("2026 if trading were completely FREE (no fees, no slippage):")
    for v, h in z.groupby("venues"): s = h[h.liq == 0]; print(f"  {nm(v):10s} median {h.cagr.median():5.1f} | best that was never liquidated {s.cagr.max() if len(s) else float('nan'):5.1f} | liquidated in {(h.liq > 0).mean()*100:.0f}% of settings")
