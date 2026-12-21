import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import pandas as pd, xemm2_run as R
if __name__ == "__main__":
    d = sys.argv[1]; base = dict(qlat=[0.2], hlat=[0.32], edge=[2e-4, 4e-4, 8e-4]); out = []
    for nm, o in {"as the first test: 20 moves a second, any size at the best price": dict(step=[0.05], tol=[0.0], gap=[0.0], deep=[0.0]), "+ at most 5 moves a second": dict(step=[0.05], tol=[0.0], gap=[0.2], deep=[0.0]), "+ only moves over 0.5 bp": dict(step=[0.05], tol=[0.5e-4], gap=[0.2], deep=[0.0]),
                  "+ too big for the hedge: 5 bp worse": dict(step=[0.05], tol=[0.5e-4], gap=[0.2], deep=[5e-4]), "order never bigger than the hedge size shown": dict(step=[0.05], tol=[0.5e-4], gap=[0.2], deep=[5e-4], fit=[1.0]), "order at most half of it": dict(step=[0.05], tol=[0.5e-4], gap=[0.2], deep=[5e-4], fit=[0.5])}.items():
        ax = {**base, **o}; r = R.sweep(d, "HL", "LT", ax, 2); t = R.table(r, ax); t.insert(0, "case", nm); out.append(t.reset_index())
    print(pd.concat(out).set_index(["case", "edge"]).drop(columns=["order moves"]).to_string())
