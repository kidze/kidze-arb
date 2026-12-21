import sys, os, time
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, archive_run as A, xemm2_clocks as C, pandas as pd
f = sys.argv[1]
for coin in sys.argv[2:]:
    t = time.time(); H, Q, T = (np.load(f"{f}/2026-05-01/{coin}_{k}.npy") for k in "HQT"); d0 = pd.Timestamp("2026-05-01", tz="UTC").timestamp(); a = time.time(); D = C.Day(H, None, Q, T, d0 + 5, d0 + 86395); b = time.time(); y = D.run(**A.FIX, edge=24e-4, tol=5e-4, qlat=.02, hlat=.2); c = time.time()
    print(coin, "rows H %d Q %d T %d" % (len(H), len(Q), len(T)), "| load %.1f prepare %.1f run %.1f s" % (a - t, b - a, c - b), "| tick", D.tick, "lag HL %.3f" % D.lag, "|", {k: round(float(v), 2) for k, v in y.items() if k not in ("log", "busiest")})
