"""Account test of SPEC-funding-minute.md. usage: minute_account.py dev   -> 2025 only, choose by the neighbourhood rule and freeze
                                                 minute_account.py final -> the one read of 2026 with the frozen setting"""
import itertools, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, minute
HERE = os.path.dirname(os.path.abspath(__file__)); COEF = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}
AX = dict(th=[.005, .01, .015, .02], side=["both", "shorts receive", "longs receive"], m=[1, 2, 5, 15], n=[1, 2, 5, 15], hedged=[False, True])
SLOTS, M = 4, 60000


def account(d, c, t0, t1, mult=2.0, drop=()):
    x = d[(d.S >= t0) & (d.S < t1) & (d.sig.abs() >= c["th"]) & ~d.sym.isin(drop)]
    if c["side"] != "both": x = x[(x.sig > 0) == (c["side"] == "shorts receive")]
    x = x.sort_values(["S", "vol"], ascending=[True, False]); E = 10000.0; busy = []; eq = [(t0, E)]; log = []
    lim = (np.fmin(x.vol, x.hvol) if c["hedged"] else x.vol).values * .002; unit = minute.nets(x, c["m"], c["n"], np.minimum(2500, lim), COEF, mult, c["hedged"])[0]
    for r, z, cap in zip(x.itertuples(), unit, lim):
        a, b = r.S - c["m"] * M, r.S + c["n"] * M
        for q in [q for q in busy if q[0] <= a]: E += q[1]; eq.append((q[0], E)); busy.remove(q)
        if not np.isfinite(z) or len(busy) >= SLOTS or any(q[2] == r.sym for q in busy) or E <= 0: continue
        usd = min(E / SLOTS, cap); busy.append((b, usd * max(z, -1.0 if not c["hedged"] else -9), r.sym)); log.append((r.sym, r.S, usd, z, usd * z))
    for q in sorted(busy): E += q[1]; eq.append((q[0], E))
    e = pd.Series([v for _, v in eq]); y = (t1 - t0) / (365 * 8.64e7); t = pd.DataFrame(log, columns=["sym", "S", "usd", "net", "pnl"])
    return dict(cagr=((max(E, 1e-9) / 10000) ** (1 / y) - 1) * 100, dd=(e / e.cummax() - 1).min() * 100, events=len(t), win=(t.net > 0).mean() * 100 if len(t) else np.nan, median=t.net.median() * 100 if len(t) else np.nan, worst=t.net.min() * 100 if len(t) else np.nan), t


if __name__ == "__main__":
    ms = lambda s: int(pd.Timestamp(s).timestamp() * 1000); d = pd.read_parquet(sim.DATA / "minute_events.parquet"); ff = os.path.join(HERE, "frozen_minute.json")
    if sys.argv[1] == "dev":
        d = d[d.y == 2025]; ks = list(AX); rec = {}
        for v in itertools.product(*AX.values()): rec[v] = account(d, dict(zip(ks, v)), ms("2025-01-01"), ms("2026-01-01"))[0]
        g = pd.DataFrame([{**dict(zip(ks, v)), **r} for v, r in rec.items()]); pd.set_option("display.width", 220); out = []
        for v, r in rec.items():
            near = [rec[q] for i, k in enumerate(ks) if k in ("th", "m", "n") for s in (-1, 1) if 0 <= AX[k].index(v[i]) + s < len(AX[k]) for q in [v[:i] + (AX[k][AX[k].index(v[i]) + s],) + v[i + 1:]]]
            out.append({**dict(zip(ks, v)), **r, "near_median": np.median([r["cagr"]] + [q["cagr"] for q in near]), "near_worst": min([r["cagr"]] + [q["cagr"] for q in near])})
        o = pd.DataFrame(out).sort_values("near_median", ascending=False)
        for h, x in g.groupby("hedged"): print("2025", "hedged" if h else "alone ", "| settings", len(x), "| profitable", int((x.cagr > 0).sum()), "| %/yr worst/median/best", *(round(z, 1) for z in (x.cagr.min(), x.cagr.median(), x.cagr.max())), "| at 20%+:", int((x.cagr >= 20).sum()))
        print(o.head(8).round(2).to_string(index=False)); b = o.iloc[0]; json.dump({k: (b[k].item() if hasattr(b[k], "item") else b[k]) for k in ks}, open(ff, "w")); print("frozen:", open(ff).read())
        r, t = account(d, {k: b[k] for k in ks}, ms("2025-01-01"), ms("2026-01-01")); s = t.groupby("sym").pnl.sum().sort_values(ascending=False); print("2025 best coins $", s.head(5).round().to_dict(), "worst $", s.tail(4).round().to_dict(), "| without best 3:", round(account(d, {k: b[k] for k in ks}, ms("2025-01-01"), ms("2026-01-01"), drop=s.index[:3])[0]["cagr"], 1))
    else:
        c = json.load(open(ff)); T = (ms("2026-01-01"), ms("2026-12-20 08:00"))
        with open(os.path.join(HERE, "holdout_reads.txt"), "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "MINUTE " + json.dumps(c) + "\n")
        r, t = account(d, c, *T); s = t.groupby("sym").pnl.sum().sort_values(ascending=False); r2 = account(d, c, *T, mult=4.0)[0]; r3 = account(d, c, *T, drop=s.index[:3])[0]
        print("frozen", c); print("2026 SEALED", {k: round(float(v), 2) for k, v in r.items()}); print("costs doubled again", {k: round(float(v), 2) for k, v in r2.items()}); print("without its best 3 coins", list(s.index[:3]), round(r3["cagr"], 1))
        print("by month $", t.assign(m=pd.to_datetime(t.S, unit="ms").dt.strftime("%m")).groupby("m").pnl.sum().round().astype(int).to_dict()); print("best $", s.head(5).round().to_dict(), "worst $", s.tail(5).round().to_dict())
        near = {f"{k}={x}": round(account(d, {**c, k: x}, *T)[0]["cagr"], 1) for k in ("th", "m", "n") for i in [AX[k].index(c[k])] for x in [AX[k][j] for j in (i - 1, i + 1) if 0 <= j < len(AX[k])]}; print("neighbours %/yr", near)
        print("PASS MARK"); [print("  ", "PASS" if v else "MISS", k) for k, v in {"20% a year": r["cagr"] >= 20, "worst drop under 20%": r["dd"] > -20, "positive without best 3 coins": r3["cagr"] > 0, "positive with costs doubled again": r2["cagr"] > 0, "median event positive": r["median"] > 0}.items()]
