"""Orders far away from the price, to catch freak wicks on one exchange. Rules: SPEC-wide-orders.md.
usage: wide.py 2025 [events.parquet]                  choosing
       wide.py 2026 '{"HL": 0.03, "LT": 0.05}'        the one read (is written to holdout_reads.txt); the first one decides"""
import json, os, pathlib, sys, time
import numpy as np, pandas as pd
DATA = pathlib.Path(os.environ["ARB_DATA"]); VEN = ["LT", "HL", "AS", "BY", "BN"]; MAKER, TAKER, SLIP, SIZE = [0, 1.5e-4, 0, 2e-4, 2e-4], [0, 4.5e-4, 4e-4, 5.5e-4, 5e-4], 10e-4, 1000.0
Y26 = int(pd.Timestamp("2026-01-01").timestamp() * 1000)


def events(z, sel, v, X):
    """Certain fills on exchange v at distance X in the chosen candles, with the result of each as a fraction."""
    C, H, L, Q, T = z["C"], z["H"], z["L"], z["LIQ"], z["T"]; oth = [j for j in range(5) if j != v]
    with np.errstate(all="ignore"):
        ratio = C[:-1, :, v:v + 1] / C[:-1][:, :, oth]; lo, hi = np.nanmin(L[1:][:, :, oth] * ratio, axis=2), np.nanmax(H[1:][:, :, oth] * ratio, axis=2); q = np.where(np.isfinite(ratio) & np.isfinite(C[1:][:, :, oth]), Q[:-1][:, :, oth], 0.0)
        r = q.argmax(2); pick = lambda a: np.take_along_axis(a, r[:, :, None], 2)[:, :, 0]; gap = C[1:, :, v] / pick(C[1:][:, :, oth] * ratio) - 1; ok = (Q[:-1, :, v] >= 2e5) & (pick(q) >= 1e6) & sel[1:, None]
        fee = MAKER[v] + TAKER[v] + 2 * np.array(TAKER)[np.array(oth)[r]] + 3 * SLIP; b, s = ok & (L[1:, :, v] < (1 - X) * lo), ok & (H[1:, :, v] > (1 + X) * hi)
    out = [dict(t=T[k + 1], coin=z["coins"][i], side=d, hedge=VEN[oth[r[k, i]]], past=(1 - L[k + 1, i, v] / lo[k, i]) if d > 0 else H[k + 1, i, v] / hi[k, i] - 1, gap=gap[k, i], res=X + d * gap[k, i] - fee[k, i]) for m, d in ((b, 1), (s, -1)) for k, i in np.argwhere(m)]
    return pd.DataFrame(out, columns=["t", "coin", "side", "hedge", "past", "gap", "res"]), ok


def lever(v, coins, sym):
    """Largest leverage per coin: Hyperliquid's own list (3 if unknown), 10 elsewhere."""
    if VEN[v] != "HL": return np.full(len(coins), 10.0)
    m = pd.read_parquet(DATA / "markets.parquet"); m = m[m.venue == "HL"].drop_duplicates("sym").set_index("sym").maxlev.to_dict(); return np.array([float(m.get(str(x)) or 3.0) if np.isfinite(float(m.get(str(x)) or 3.0)) else 3.0 for x in sym[:, v]])


def line(e, ok, years, lev):
    e = e.dropna(subset=["res"]); n = len(e)
    if not n: return dict(fills=0)
    same = e.groupby("t").size().max() * SIZE / 5; wait = (ok * 2 * SIZE / lev).sum(1).max(); cash = same + wait; tot = e.res.sum() * SIZE; mid = e.t.lt(np.quantile([e.t.min(), e.t.max()], .5)); best = e.groupby("coin").res.sum().sort_values(ascending=False)
    return dict(fills=n, coins=e.coin.nunique(), win=round((e.res > 0).mean() * 100), mean=round(e.res.mean() * 100, 2), worst=round(e.res.min() * 100, 1), dollars=round(tot), cash=round(cash), yr=round(tot / years / cash * 100, 1), best3=round(best.head(3).sum() * SIZE), candles=e.t.nunique())


if __name__ == "__main__":
    z = np.load(DATA / "panel.npz", allow_pickle=True); z = {k: z[k] for k in ("T", "coins", "C", "H", "L", "LIQ", "sym")}; y26 = z["T"] > Y26
    if sys.argv[1] == "2025":
        rows, keep = [], []
        for v in range(5):
            for X in (.01, .02, .03, .05, .10):
                e, ok = events(z, ~y26, v, X); h = [e[(e.t <= Y26 - 184 * 86400000)].res.sum() * SIZE, e[(e.t > Y26 - 184 * 86400000)].res.sum() * SIZE]; rows.append(dict(on=VEN[v], X=f"{X:.0%}", **line(e, ok, 1.0, lever(v, z["coins"], z["sym"])), first_half=round(h[0]), second_half=round(h[1]))); keep.append(e.assign(on=VEN[v], X=X))
        print("2025, $1,000 an order"); print(pd.DataFrame(rows).to_string(index=False)); k = pd.concat(keep)
        if len(sys.argv) > 2: k.to_parquet(sys.argv[2])
        print("\nbiggest candles at 5%:"); w = k[k.X == .05]; print(w.assign(day=pd.to_datetime(w.t, unit="ms").dt.strftime("%Y-%m-%d %H:%M")).groupby(["on", "day"]).res.agg(["size", "sum"]).sort_values("size", ascending=False).head(12).round(2).to_string())
    else:
        picks = json.loads(sys.argv[2]); here = os.path.dirname(os.path.abspath(__file__)); yrs = (z["T"][-1] - Y26) / 365 / 86400000; rows, keep = [], []
        with open(os.path.join(here, "holdout_reads.txt"), "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " WIDE " + json.dumps(picks) + "\n")
        for n, X in picks.items():
            v = VEN.index(n); e, ok = events(z, y26, v, X); half = Y26 + (z["T"][-1] - Y26) / 2; b = e.groupby("coin").res.sum().sort_values(ascending=False); rows.append(dict(on=n, X=f"{X:.0%}", **line(e, ok, yrs, lever(v, z["coins"], z["sym"])), first_half=round(e[e.t <= half].res.sum() * SIZE), second_half=round(e[e.t > half].res.sum() * SIZE), without_best3=round((e.res.sum() - b.head(3).sum()) * SIZE))); keep.append(e.assign(on=n, X=X))
        print(f"2026 ({yrs * 365:.0f} days), $1,000 an order"); print(pd.DataFrame(rows).to_string(index=False)); k = pd.concat(keep); k.to_parquet(DATA / "wide_2026.parquet"); w = k[k.on == next(iter(picks))]; w = w.assign(month=pd.to_datetime(w.t, unit="ms").dt.strftime("%m")); print("\nby month", next(iter(picks)), w.groupby("month").res.agg(["size", "sum"]).assign(dollars=lambda q: (q["sum"] * SIZE).round()).drop(columns="sum").T.to_string()); print("worst", w.sort_values("res").head(6)[["coin", "side", "past", "gap", "res"]].round(3).to_string(index=False)); print("best coins", (w.groupby("coin").res.sum().sort_values(ascending=False).head(6) * SIZE).round().to_dict())
