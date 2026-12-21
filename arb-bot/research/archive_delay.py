# How fast does the profit die when the hedge on Hyperliquid is slower? Choosing days only. usage: arch_delay.py <npy> <day> ...
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, archive_run as A
if __name__ == "__main__":
    days = sys.argv[2:]; assert set(days) <= set(A.CHOOSE)
    runs = [(f"{hl:.2f}", dict(edge=e, tol=o, qlat=0.02, hlat=hl)) for e, o in ((16e-4, 10e-4), (24e-4, 20e-4), (48e-4, 20e-4)) for hl in (0.05, 0.2, 0.3, 0.38, 0.5, 0.7, 0.9, 1.5)]; r = A.many(sys.argv[1], days, runs, 6); g = A.perday(r)
    z = g.pivot_table(index=["edge", "tol"], columns="name", values="net", aggfunc="sum").round(1); z.columns = [f"{c} s" for c in z]; print("net $ over", len(days), "day(s), by how long after the message the hedge trades"); print(z.to_string()); m = r[r.coin == "MEGA"].groupby(["edge", "tol", "name"]).pnl.sum().unstack() / 3; print("of that MEGA"); print(m.round(1).to_string())
