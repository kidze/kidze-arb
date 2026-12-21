import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import pandas as pd, xemm2_run as R
if __name__ == "__main__":
    d = sys.argv[1]; hrs = float(sys.argv[2])
    for nm, v, o in (("HL, free Lighter", "HL", dict(qlat=[0.2], hlat=[0.31])),):
        for rn, f in (("no warning", dict(ref=[False])), ("Bybit warning", dict(ref=[True], refedge=[3e-4, 12e-4]))):
            ax = dict(gap=[0.2], fit=[0.5], **o, edge=[2e-4, 4e-4, 8e-4, 16e-4, 24e-4], tol=[0.5e-4, 2e-4, 5e-4, 10e-4], **f); r = R.sweep(d, v, "LT", ax, 2); k = [a for a in ax if r[a].nunique() > 1]
            r["limit"] = 0.0005 * (r.moves - r.usd)                                        # extra order moves beyond 1 per dollar traded cost $0.0005 each
            t = R.table(r, ax); t["$ after paying for extra moves"] = (t["$ all"] - 0.0005 * (t["order moves"] - t["$ traded"]).clip(lower=0)).round(2)
            ok = t[(t["$ part 0"] > 0) & (t["$ part 1"] > 0)]; print(f"\n### {nm}, {rn}: {len(ok)} of {len(t)} positive in both halves before the order limit, {int((t['$ after paying for extra moves'] > 0).sum())} positive after it"); print(t.drop(columns=["$ open"]).sort_values("$ after paying for extra moves", ascending=False).head(12).to_string())
