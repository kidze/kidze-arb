import sys, os
sys.path[:0] = [os.path.join(os.getcwd(), "arb-bot", x) for x in ("research", "tests")]
import numpy as np, sim, test_sim as ts
for lev in (.15, .16):
    n = 10000 * lev / 100; left1 = 5000 - n * 120; n2 = n * 100 / 220; left2 = left1 - n2 * 396; print(f"by hand, lev {lev}: short venue 5000 -> {left1:.0f} after the first jump, cut to {n2:.2f} coins -> {left2:.0f} after the second | margin needed at the old price {.05*n2*220:.0f}, at the high {.05*n2*616:.0f}")
    p = ts.panel(); p["F"][:, 0, 1] = 1e-4
    for k in "CHL": p[k][30:] = 220.0; p[k][31:] = 616.0
    print("   simulator: untrimmed", sim.run(p, sim.Cfg(**{**ts.BASE, "lev": lev}), ts.ZERO)["liqs"], "trimmed", sim.run(p, sim.Cfg(**{**ts.BASE, "lev": lev, "trim": 1.5}), ts.ZERO)["liqs"])
