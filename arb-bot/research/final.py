"""The one read of sealed 2026, for one frozen setting. Every read is logged. Written before any 2026 result was known.

usage: final.py A|B. frozen_A.json = {"cfg": {...the setting...}, "axes": {...the grid it was chosen from...}}. Neighbours = one step along every axis."""
import dataclasses, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, grid


def neighbours(fz, axes):
    for k, v in axes.items():
        v = sorted(v); i = v.index(fz[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(v): yield k, v[j]


def report(p, fz, axes, coef, t0, t1, dev_end):
    """t0..t1 = the test window, dev_end = last moment of the window used for choosing."""
    cfg = sim.Cfg(**{**fz, "venues": tuple(fz["venues"])})
    def go(q=p, a=t0, b=t1, **k): return sim.run(q, dataclasses.replace(cfg, **k), coef, t0=a, t1=b)
    def line(n, r):
        s = sim.stats(r)
        print(f"{n:34s} {s['cagr']:7.1f}%/yr  worst drop {s['dd']:6.1f}%  trades {s['trades']:4d}  win {s['win']:3.0f}%  funding {s['fund']:6.1f}  gap {s['gap']:6.1f}  fees {s['fees']:6.1f}  slippage {s['slip']:6.1f}  liquidations {s['liq']}  one-side size {s['gross']:.2f}x")
        return s
    dev = line("2025 (used for choosing)", go(a=int(p["T"][0]), b=dev_end)); base = go(); b = line("TEST WINDOW", base)
    s2 = line("test, slippage doubled", go(cost=2.0)); s3 = line("test, every order 4h late", go(late=1)); tr = base["trades"]
    line("for information: patient orders", go(cost=.5, plan=.5, feemult=.5))        # half the fees and slippage. Not part of the pass mark
    if len(tr) == 0: print("no trades in the test window"); return dict(ok={}, base=base)
    top = tr.groupby("coin").pnl.sum().sort_values(ascending=False); q = dict(p); q["LIQ"] = p["LIQ"].copy(); q["LIQ"][:, np.isin(p["coins"], list(top.index[:3]))] = 0
    s4 = line(f"test without {', '.join(top.index[:3])}", go(q=q)); near = {}
    for k, x in neighbours(fz, axes): near[f"{k}={x if x < 9e8 else 'none'}"] = sim.stats(go(**{k: x}))
    print("neighbours, %/yr (liquidations):", {k: f"{v['cagr']:.1f} ({v['liq']})" for k, v in near.items()})
    e = pd.Series(base["eq"], pd.to_datetime(base["T"], unit="ms")); m = e.resample("ME").last(); print("by month %:", (m / m.shift(1).fillna(10000) - 1).mul(100).round(1).tolist())
    print("best coins $", top.head(5).round(0).to_dict(), "worst $", top.tail(5).round(0).to_dict())
    print(tr.assign(pair=tr.long + ">" + tr.short).groupby("pair").agg(n=("pnl", "size"), pnl=("pnl", "sum"), funding=("funding", "sum"), gap=("gap", "sum")).round(0).sort_values("pnl", ascending=False).head(12).to_string())
    ok = {"1. 20% a year": b["cagr"] >= 20, "2. 10% with slippage doubled and with 4h delay": min(s2["cagr"], s3["cagr"]) >= 10, "3. no liquidation in 2025 or the test window": dev["liq"] + b["liq"] == 0,
          "4. positive without its best 3 coins": s4["cagr"] > 0, "5. all neighbours positive": min(v["cagr"] for v in near.values()) > 0}
    print("\nPASS MARK"); [print("  ", "PASS" if v else "MISS", k) for k, v in ok.items()]
    return dict(ok=ok, base=base, eq=e, trades=tr)


if __name__ == "__main__":
    which = sys.argv[1]; here = os.path.dirname(os.path.abspath(__file__)); z = json.load(open(os.path.join(here, f"frozen_{which}.json"))); fz, axes = z["cfg"], z["axes"]
    coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
    with open(os.path.join(here, "holdout_reads.txt"), "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + which + " " + json.dumps(fz) + "\n")
    p = grid.load(dev_only=False); print("frozen:", fz)
    last = [int(p["T"][np.flatnonzero(np.isfinite(p["C"][:, :, j]).any(1)).max()]) for j in fz["venues"]]       # Binance's archive ends 2026-11-30
    r = report(p, fz, axes, coef, grid.DEV1, min(last), grid.DEV1)
    if r["ok"]: r["trades"].to_parquet(sim.DATA / f"final_trades_{which}.parquet"); r["eq"].to_frame("eq").to_parquet(sim.DATA / f"final_eq_{which}.parquet")
