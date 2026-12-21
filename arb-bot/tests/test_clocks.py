"""The two-clock version must give exactly the old result when both clocks are the same, and react later when messages arrive later.
usage: test_clocks.py <recording 2>      (uses only its first 45 minutes, the choosing part)"""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "research"))
import numpy as np, pandas as pd, xemm2 as X, xemm2_clocks as C

if __name__ == "__main__":
    d = sys.argv[1]; t = np.load(sorted(glob.glob(d + "/e*.npy"))[0])[0, 0]; s, M, (t0, t1) = X.load(d, t, t + 2700); n = same = fills = 0; worst = 0.0; late = []
    for coin in ("ZEC", "NEAR", "ADA", "1000PEPE", "PEPE", "BTC", "SOL", "XRP", "ZRO", "MON"):
        a, b = s.index[(s.coin == coin) & (s.venue == "LT")], s.index[(s.coin == coin) & (s.venue == "HL")]
        if not len(a) or not len(b): continue
        (Q, T), (H, _) = M[a[0]], M[b[0]]
        if len(Q) < 50 or len(H) < 50: print(coin, "has no quotes here, skipped"); continue
        H6 = np.column_stack([H, H[:, 0] - 0.16]); Qx = np.column_stack([Q, Q[:, 0]]); T5 = np.column_stack([T, T[:, 0]]); D = C.Day(H6, Q, Qx, T5, t0, t1)
        for edge, tol in ((2e-4, 2e-4), (8e-4, 5e-4), (24e-4, 5e-4)):
            for hl in (0.2, 0.5):
                o = X.run(H, Q, T, 0.4e-4, 4.5e-4, edge, 0.04, hl, t0, t1, tol=tol, fit=0.5, tick=X.step_of(Q)); w = D.run(0.4e-4, 4.5e-4, edge, 0.04, hl, tol); n += 1; fills += o["fills"]; worst = max(worst, abs(o["pnl"] - w["pnl"])); same += o["fills"] == w["fills"] and o["moves"] == w["moves"] and abs(o["pnl"] - w["pnl"]) < 1e-9
        Lx = np.column_stack([Q[:, 0] - 0.3, Q[:, 1:], Q[:, 0]]); L5 = np.column_stack([T[:, 0] - 0.3, T[:, 1:], T[:, 0]]); w0, w1 = D.run(0.4e-4, 4.5e-4, 8e-4, 0.04, 0.2, 5e-4), C.Day(H6, Q, Lx, L5, t0, t1).run(0.4e-4, 4.5e-4, 8e-4, 0.04, 0.2, 5e-4); late.append((coin, round(w0["pnl"], 2), round(w1["pnl"], 2)))
    print(f"same clocks: {same} of {n} runs identical to the old simulator ({fills} fills, largest difference ${worst:.1e})"); print("Lighter's messages 0.3 s late, result before and after:", late)
    # by hand: buy order 100 waiting, sold into at own time 1000.0, message arrives 1000.3, hedge visible at 1000.5; the hedge price falls at 1000.45 on arrival
    g = np.arange(0, 1001.0, 0.05); H = np.column_stack([g, np.full(len(g), 100.0), np.full(len(g), 100.02), np.full(len(g), 50.0), np.full(len(g), 50.0), g - 0.1]); H[H[:, 0] >= 1000.45, 1:3] -= 1.0
    Q = np.column_stack([g, np.full(len(g), 99.99), np.full(len(g), 100.03), np.full(len(g), 5.0), np.full(len(g), 5.0)]); Qx = np.column_stack([Q, g]); ok = 0
    for arr, want in ((1000.05, 100.0), (1000.3, 99.0)):
        D = C.Day(H, Q, Qx, np.array([[1000.0, 99.0, 1.0, -1.0, arr]]), 0.0, 1003.0); r = D.run(0.0, 0.0, 10e-4, 0.04, 0.2, 5e-4); got = (r["log"][0][3] + r["log"][0][2]) / (r["log"][0][2] / r["log"][0][5]) if r["fills"] else None; ok += got is not None and abs(got - want) < 1e-6; print(f"by hand: message arrives at {arr}: hedge sold at {got}, expected {want}")
    sys.exit(0 if same == n and ok == 2 else 1)
