import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import pandas as pd, xemm2_run as R
if __name__ == "__main__":
    d = sys.argv[1]; b = dict(tol=[0.5e-4], gap=[0.2], fit=[0.5]); E = [1e-4, 2e-4, 4e-4, 8e-4, 16e-4]
    for nm, v, o in (("HL, free Lighter", "HL", dict(qlat=[0.2], hlat=[0.31])), ("HL, paid Lighter", "HL", dict(qlat=[0.2], hlat=[0.15], hfee=[2.8e-4])), ("AS, free Lighter", "AS", dict(qlat=[0.02], hlat=[0.31]))):
        for rn, f in (("no warning", dict(ref=[False])), ("Bybit warning", dict(ref=[True], refedge=[1e-4, 3e-4, 6e-4, 12e-4]))):
            ax = {**b, **o, "edge": E, **f}; r = R.sweep(d, v, "LT", ax, 2); t = R.table(r, ax); ok = t[(t["$ part 0"] > 0) & (t["$ part 1"] > 0)]
            print(f"\n### {nm}, {rn}: {len(ok)} of {len(t)} settings positive in both halves"); print(t.drop(columns=["order moves"]).to_string())
