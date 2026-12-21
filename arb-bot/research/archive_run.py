"""The limit-order idea (Lighter paid account, hedge on Hyperliquid) on the free sample days of tardis.dev. Rules: SPEC-limit-hedge.md, "A much longer test".
usage: archive_run.py convert <csv folder> <npy folder> <day> [day ...]        three csv files per coin -> H, Q and T arrays
       archive_run.py choose  <npy folder> <out.parquet>                       1 May to 1 August, all settings
       archive_run.py final   <npy folder> <out.parquet>                       the one read of 1 September to 1 December"""
import glob, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xemm2 as X, xemm2_clocks as C
CHOOSE, TEST = [f"2026-{m:02d}-01" for m in (5, 6, 7, 8)], [f"2026-{m:02d}-01" for m in (9, 10, 11, 12)]
EDGE, TOL, PRIO = [16e-4, 24e-4, 32e-4, 48e-4, 72e-4, 100e-4, 150e-4], [5e-4, 10e-4, 20e-4, 40e-4], [0.0, 4e-4, 8e-4]
GRID = [(e, t) for e in EDGE for t in TOL if t < e and (e < 72e-4 or t >= 10e-4)]
FIX = dict(mfee=0.4e-4, hfee=4.5e-4, mtake=2.8e-4, fit=0.5)                     # Lighter paid account and Hyperliquid, smallest volume tier
PHASES, FREE, PRICE = (0.0, 0.033, 0.067), 5760, 0.0005                         # start moments; free order moves a day; dollars for each extra one


def hedge(prio):
    """Seconds from sending a market order on Hyperliquid to its answer, and the fee for being that fast (their own numbers, see SPEC)."""
    return dict(hlat=0.74 - 450 * prio, prio=prio)


def low():
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)


def convert(a):
    src, dst, day, coin = a; out = os.path.join(dst, day, coin)
    if os.path.exists(out + "_T.npy"): return None
    p = lambda v, k: os.path.join(src, day, f"{coin}_{v}_{k}.csv.gz"); os.makedirs(os.path.dirname(out), exist_ok=True); up = np.maximum.accumulate
    if not all(os.path.exists(p(*k)) for k in (("HL", "book_ticker"), ("LT", "book_ticker"), ("LT", "trades"))): return f"{day} {coin} not downloaded"
    c = ["timestamp", "local_timestamp", "bid_price", "ask_price", "bid_amount", "ask_amount"]
    for v, nm in (("HL", "H"), ("LT", "Q")):
        x = pd.read_csv(p(v, "book_ticker"), usecols=c)[c].to_numpy("f8"); own, arr = up(x[:, 0] / 1e6), up(x[:, 1] / 1e6); np.save(f"{out}_{nm}.npy", np.column_stack([arr if v == "HL" else own, x[:, 2:6], own if v == "HL" else arr]))
    t = pd.read_csv(p("LT", "trades"), usecols=["timestamp", "local_timestamp", "side", "price", "amount"]); np.save(out + "_T.npy", np.column_stack([up(t.timestamp / 1e6), t.price, t.amount, np.where(t.side == "buy", 1.0, -1.0), t.local_timestamp / 1e6]).astype("f8"))


def coinday(a):
    """One coin on one day for a list of runs: (name, settings for Day.run)."""
    folder, day, coin, runs = a; p = os.path.join(folder, day, coin); H, Q, T = (np.load(f"{p}_{k}.npy") for k in "HQT"); d0 = pd.Timestamp(day, tz="UTC").timestamp(); r = []
    if len(H) < 1000 or len(Q) < 1000 or len(T) < 1: return r
    t1 = min(H[-1, 0], Q[-1, 5], d0 + 86400) - 5
    for k, o in enumerate(PHASES):
        D = C.Day(H, None, Q, T, d0 + 5 + o, t1)
        for nm, s in runs:
            y = D.run(**FIX, **s); lg = y.pop("log"); b = y.pop("busiest"); y.update(day=day, coin=coin, phase=k, name=nm, edge=s["edge"], tol=s["tol"], share=float(np.isfinite(D.h[:, 0] * D.m[:, 0]).mean()))
            if k == 0: y["path"] = [(q[0], abs(q[4]) * q[5]) for q in lg]; y["perfill"] = [(q[0], q[1], q[2], q[5], q[3]) for q in lg]; y["minutes"] = np.bincount(((b - d0) // 60).astype(int).clip(0, 1440), minlength=1441).tolist() if len(b) else None
            r.append(y)
    return r


def many(folder, days, runs, workers):
    todo = [(folder, d, os.path.basename(f)[:-6], runs) for d in days for f in glob.glob(os.path.join(folder, d, "*_T.npy"))]; todo.sort(key=lambda a: -os.path.getsize(os.path.join(a[0], a[1], a[2] + "_Q.npy")))
    with ProcessPoolExecutor(workers, initializer=low) as ex: return pd.DataFrame([y for z in ex.map(coinday, todo) for y in z])


def perday(r):
    """Dollars per day and setting, averaged over the start moments, after paying for order moves."""
    g = r.groupby(["name", "edge", "tol", "day", "phase"])[["pnl", "mid", "fills", "usd", "moves", "left"]].sum().groupby(level=[0, 1, 2, 3]).mean().reset_index()
    g["extra"] = PRICE * (g.moves - g.usd - FREE).clip(lower=0); g["net"] = g.pnl - g.extra; return g


def cash(r):
    """The largest total position on one exchange at any moment (first start moment)."""
    best = 0.0
    for day, z in r[(r.phase == 0) & (r.fills > 0)].groupby("day"):
        e = sorted((t, i, v) for i, p in enumerate(z.path) for t, v in p); now = {}; tot = 0.0
        for t, i, v in e: tot += v - now.get(i, 0.0); now[i] = v; best = max(best, tot)
    return best


if __name__ == "__main__":
    W8 = int(os.environ.get("ARB_WORKERS", 8)); what = sys.argv[1]
    if what == "convert":
        src, dst = sys.argv[2:4]
        with ProcessPoolExecutor(W8, initializer=low) as ex:
            todo = [(src, dst, d, os.path.basename(f).split("_LT_trades")[0]) for d in sys.argv[4:] for f in glob.glob(os.path.join(src, d, "*_LT_trades.csv.gz"))]; bad = [x for x in ex.map(convert, todo) if x]
        print(time.strftime("%H:%M:%S"), "converted", len(todo) - len(bad), "coin days;", bad[:5]); sys.exit(bool(bad))
    folder, out = sys.argv[2:4]
    if what == "choose":
        r = many(folder, CHOOSE, [(f"{p * 1e4:.0f}", dict(edge=e, tol=t, qlat=0.02, **hedge(p))) for p in PRIO for e, t in GRID], W8); r.to_parquet(out); r["prio"] = r.name.astype(float) / 1e4; K = ["name", "edge", "tol"]; g = perday(r); N = g.pivot_table(index=K, columns="day", values="net"); S = g.groupby(K)[["net", "pnl", "mid", "fills", "usd", "moves", "extra"]].sum(); S["days up"] = (N > 0).sum(axis=1)
        S["cash"] = [cash(r[(r.name == n) & (r.edge == e) & (r.tol == t)]) for n, e, t in S.index]; S["%/yr"] = (S.net / N.shape[1] - 1) * 365 / S.cash * 100; print("coin days", r.groupby("day").coin.nunique().to_dict()); print(N.round(2).join(S.round(1)).to_string()); ok = []; P = [f"{p * 1e4:.0f}" for p in PRIO]
        step = lambda A, x: [A[j] for j in (A.index(x) - 1, A.index(x) + 1) if 0 <= j < len(A)]
        for n, e, t in S.index:
            near = [x for x in [(n, a, t) for a in step(EDGE, e)] + [(n, e, a) for a in step(TOL, t)] + [(a, e, t) for a in step(P, n)] if x in S.index]
            if S.net[(n, e, t)] > 0 and S["days up"][(n, e, t)] >= 3 and S.fills[(n, e, t)] >= 30: ok.append((round(np.mean([S.net[(n, e, t)]] + [S.net[x] for x in near]), 2), dict(prio=float(n) / 1e4, edge=e, tol=t)))
        print("settings that make money in total:", int((S.net > 0).sum()), "of", len(S), "| qualify:", len(ok)); [print("  ", *x) for x in sorted(ok, key=lambda x: -x[0])[:8]]
    if what == "final":
        here = os.path.dirname(os.path.abspath(__file__)); frozen = json.load(open(os.path.join(here, "frozen_limit_hedge_archive.json")))
        with open(os.path.join(here, "holdout_reads.txt"), "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " LIMIT-HEDGE-ARCHIVE " + json.dumps(frozen) + "\n")
        V = {"real delays": {}, "every delay 0.1 s longer": dict(qlat=0.12, late=0.1), "info: hedge after 0.2 s": dict(hlat=0.20), "info: hedge after 0.38 s, free": dict(hlat=0.38, prio=0.0), "info: up to $3,000 a coin": dict(cap=3000.0), "info: own fills known at once": dict(known=0.003)}
        runs = [(f"{z['name']} | {v}", {**dict(edge=z["edge"], tol=z["tol"], qlat=0.02, **hedge(z["prio"])), **e}) for z in frozen for v, e in V.items()]; [q.__setitem__("hlat", q["hlat"] + q.pop("late", 0.0)) for _, q in runs]; r = many(folder, TEST, runs, W8); r.to_parquet(out); print("coins", r.groupby("day").coin.nunique().to_dict())
        for z in frozen:
            res = {}
            for v in V:
                x = r[r.name == f"{z['name']} | {v}"]; g = perday(x); c = cash(x); y = (g.net.mean() - 1) * 365 / c * 100 if c else 0.0; res[v] = (g, y, x); m = x[(x.phase == 0) & x.minutes.notna()].groupby("day").minutes.apply(lambda q: np.sum(q.tolist(), axis=0).max())
                print(f"{z['name']:14s} {v:30s} $ per day {g.net.round(2).tolist()} mean {g.net.mean():7.2f} | at middle prices {g.mid.mean():7.2f} | fills {g.fills.sum():5.0f} traded ${g.usd.sum():9,.0f} | order moves {g.moves.sum():9,.0f} cost ${g.extra.sum():6.2f}, most in a minute {m.max():,.0f} | cash needed ${c:7,.0f} | {y:6.1f}%/yr after the server")
            g, y, x = res["real delays"]; b = x.groupby("coin").pnl.sum() / len(PHASES); print(f"   best coins {b.sort_values().tail(4).round(2).to_dict()} worst {b.sort_values().head(4).round(2).to_dict()} | without the best coin $ {(g.net.sum() - b.max()) / len(g):.2f} a day")
            for nm, ok in (("1. at least 20% a year after the server", y >= 20), ("2. money on at least three of four days", (g.net > 0).sum() >= 3), ("3. still positive with delays 0.1 s longer", res["every delay 0.1 s longer"][0].net.sum() > 0)): print("  ", "PASS" if ok else "MISS", nm)
