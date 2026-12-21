"""One read of the rest of recording 2 with the frozen setting (SPEC-limit-hedge.md).
usage: xemm2_final.py <recording 2> <seconds used for choosing>      reads frozen_limit_hedge.json = {"dir": "HL > LT free", "edge": 4e-4, "tol": 5e-4, "warn": 12e-4}"""
import glob, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xemm2_choose as C

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__)); d, secs = sys.argv[1], float(sys.argv[2]); z = json.load(open(os.path.join(here, "frozen_limit_hedge.json"))); v = C.DIRS[z["dir"]][0]
    files = sorted(glob.glob(os.path.join(d, "e*.npy"))); t0, t1 = np.load(files[0])[0, 0], np.load(files[-1])[-1, 0]; lo = t0 + secs - 300; hours = (t1 - lo - 300) / 3600; n = int(round(hours * 3)); ends = list(np.linspace(lo + 300, t1 - 5, n + 1)[1:])
    with open(os.path.join(here, "holdout_reads.txt"), "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " LIMIT-HEDGE " + json.dumps(z) + "\n")
    print("frozen", z, f"| {hours:.2f} hours"); res = {}
    for nm, e in (("as published", {}), ("every delay 0.1 s longer", dict(qlat=0.1, hlat=0.1)), ("info: hedge 0.18 s later", dict(hlat=0.18)), ("info: real delay, 0.74 s", dict(hlat=0.54)), ("info: 0.38 s for 0.08% more", dict(hlat=0.18, hfee=8e-4))):
        r = C.many(d, [z["dir"]], lo=lo, hi=t1 + 1, edges=[z["edge"]], tols=[z["tol"]], warns=[z["warn"] or None], extra=e, workers=12, marks=ends); g = C.net(r, v).iloc[0]; res[nm] = g; parts = np.diff([0.0] + [g[f"mark{q}"] for q in range(n)]) - g.extra / n; g["parts"] = parts
        print(f"{nm:28s} closed at market ${g.net:7.2f} = ${g.net / hours * 24:7.2f} a day | at middle prices ${g.mid:7.2f} | 20-minute parts $ {parts.round(2).tolist()} | fills {g.fills:.0f} | traded ${g.usd:,.0f} | order moves {g.moves:.0f}, extra cost ${g.extra:.2f} | open at the end ${g.left:,.0f}")
        if not e: c = r.groupby("coin").pnl.sum().sort_values(); print("   best coins", c.tail(4).round(2).to_dict(), "worst", c.head(4).round(2).to_dict())
    a, b = res["as published"], res["every delay 0.1 s longer"]
    for nm, ok in (("more than $5.50 a day", a.net / hours * 24 > 5.5), ("positive in more than half of the parts", (a.parts > 0).mean() > 0.5), ("still positive with delays 0.1 s longer", b.net > 0)): print("  ", "PASS" if ok else "MISS", nm)
