# rehearsal of final.py on 2025 ONLY: choose-window = first half, "test window" = second half. 2026 is not loaded.
import sys, os, json, pandas as pd
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import sim, grid, final
p = grid.load(dev_only=True); assert p["T"][-1] <= grid.DEV1
coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
fz = dict(venues=[2, 4], look=18, enter=.4, exit=.1, hold=3.0, k=3, lev=1.0, trim=9e9, im=0.5)
axes = dict(look=[6, 18], enter=[.2, .4], exit=[0.0, .1], hold=[3.0], k=[3, 4, 6, 8], lev=[.6, 1.0, 2.0], trim=[1.25, 1.5, 9e9], im=[.25, .5, 1.0])
mid = int(pd.Timestamp("2025-07-01").timestamp() * 1000)
final.report(p, fz, axes, coef, mid, grid.DEV1, mid)
