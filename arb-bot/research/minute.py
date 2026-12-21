"""Be there only for the funding payment: event table and account test. Rules in SPEC-funding-minute.md.

Price in = last trade before S - m minutes, price out = last trade before S + n minutes. Holding at S receives the payment."""
import itertools, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
D, M = sim.DATA, 60000
IDX = {"AS": 2, "BY": 3}
INS, OUTS = (1, 2, 5, 15), (1, 2, 5, 15)


def events():
    """Every payment whose PREVIOUS payment was at least 0.5%. sig = previous payment (known), rate = the payment at S (not known before S)."""
    out = []
    for v in IDX:
        for f in (D / "fund").glob(f"{v}__*.parquet"):
            x = pd.read_parquet(f, columns=["t", "rate"]).sort_values("t"); x["sig"], x["tsig"] = x.rate.shift(1), x.t.shift(1); x = x[(x.sig.abs() >= .005) & (x.t - x.tsig >= 30 * M) & (x.t - x.tsig <= 9 * 60 * M)]
            if not len(x): continue
            c = pd.read_parquet(D / "c4h" / f.name, columns=["t", "usd"]).sort_values("t"); c["vol"] = c.usd.rolling(42, min_periods=6).sum() / 7
            x["tsig"] = x.tsig.astype("int64"); x = pd.merge_asof(x.sort_values("tsig"), c[["vol"]].assign(tsig=c.t + 14400000), on="tsig"); out.append(x.assign(v=v, sym=f.stem.split("__")[1]))
    e = pd.concat(out, ignore_index=True); e = e[e.vol >= 2e6]; e["S"] = (e.t + 30000) // M * M; e["y"] = pd.to_datetime(e.t, unit="ms").dt.year; return e


def table():
    """One row per event with prices before and after on the paying exchange, and on the other one when the coin trades there."""
    e = events()
    px = {}
    for f in (D / "ev1m").glob("*.parquet"):
        v, s = f.stem.split("__"); x = pd.read_parquet(f); x = x[x.usd > 0]; x["k"] = (x.t - x.S) // M; px[v, s] = x.set_index(["S", "k"]).c.sort_index()
    out = []
    for r in e.itertuples():
        o = "AS" if r.v == "BY" else "BY"; row = dict(v=r.v, sym=r.sym, S=r.S, sig=r.sig, rate=r.rate, vol=r.vol, y=r.y)
        for tag, key in (("", (r.v, r.sym)), ("h", (o, r.sym))):
            z = px.get(key); q = z.loc[r.S] if z is not None and r.S in z.index.get_level_values(0) else None
            # the last trade before the moment: the newest candle that closed by then, at most 3 minutes old
            f = lambda k: next((q[j] for j in range(k, k - 4, -1) if j in q.index), np.nan) if q is not None else np.nan
            for m in INS: row[f"{tag}in{m}"] = f(-m - 1)
            for n in OUTS: row[f"{tag}out{n}"] = f(n - 1)
        row["hrate"] = row["hvol"] = np.nan
        out.append(row)
    d = pd.DataFrame(out)
    for (v, s), g in d.groupby(["v", "sym"]):                # what the other exchange settles at the same moment (zero when it settles nothing then)
        f = D / "fund" / f"{'AS' if v == 'BY' else 'BY'}__{s}.parquet"
        if f.exists():
            h = pd.read_parquet(f, columns=["t", "rate"]); h = h.assign(S=(h.t + 30000) // M * M).groupby("S").rate.sum(); d.loc[g.index, "hrate"] = h.reindex(g.S).fillna(0).values
            c = pd.read_parquet(D / "c4h" / f.name, columns=["t", "usd"]).sort_values("t"); z = (c.usd.rolling(42, min_periods=6).sum() / 7).values        # its own 7-day volume, known 4h before S
            k = np.searchsorted(c.t.values + 14400000, g.S.values - 14400000, "right") - 1; d.loc[g.index, "hvol"] = np.where(k >= 0, z[np.maximum(k, 0)], np.nan)
    return d


def nets(d, m, n, usd, coef, mult=2.0, hedged=False):
    """Result of each event as a share of one side's dollars, after costs."""
    side = -np.sign(d.sig.values); j = d.v.map(IDX).values; o = np.where(j == 3, 2, 3)
    def cost(k, vol): a, b, c = np.array([coef[x] for x in k]).T; return 2 * (sim.FEE[k] + mult / 1e4 * np.exp(a + b * np.log(np.maximum(usd, 1000.0)) + c * np.log(np.maximum(vol, 1e5))))
    g = -side * d.rate.values + side * (d[f"out{n}"] / d[f"in{m}"] - 1).values; c = cost(j, d.vol.values)
    if hedged: g = g - side * (d[f"hout{n}"] / d[f"hin{m}"] - 1).values + side * d.hrate.values; c = np.where(d.hvol.values >= 2e6, c + cost(o, d.hvol.values), np.nan)          # each exchange at its own volume, both at least $2M a day
    return g - c, g


if __name__ == "__main__":
    coef = {int(k): v for k, v in json.load(open(D / "cost.json")).items()}; f = D / "minute_events.parquet"
    d = pd.read_parquet(f) if f.exists() else table(); d.to_parquet(f); d = d[d.y == 2025].copy(); pd.set_option("display.width", 220)          # 2025 only
    print("2025 events", len(d), d.groupby("v").size().to_dict(), "| with both prices", int(np.isfinite(d.in1 * d.out1).sum()), "| hedgeable", int(np.isfinite(d.hin1 * d.hout1).sum()))
    for hedged in (False, True):
        rows = []
        for th, sgn, m, n in itertools.product((.005, .01, .015, .02), ("both", "shorts receive", "longs receive"), INS, OUTS):
            x = d[(d.sig.abs() >= th) & ((sgn == "both") | ((d.sig > 0) == (sgn == "shorts receive")))]; net, g = nets(x, m, n, np.minimum(2500, .002 * (np.fmin(x.vol, x.hvol) if hedged else x.vol).values), coef, hedged=hedged); ok = np.isfinite(net)
            if ok.sum() >= 20: rows.append(dict(at_least=f"{th*100:g}%", side=sgn, before=m, after=n, events=int(ok.sum()), got=(np.sign(x.sig.values[ok]) * x.rate.values[ok]).mean() * 100, before_costs=g[ok].mean() * 100, net=net[ok].mean() * 100, median=np.median(net[ok]) * 100, win=(net[ok] > 0).mean() * 100, worst=net[ok].min() * 100))
        r = pd.DataFrame(rows); print("\n", "HEDGED on the other exchange" if hedged else "ALONE", "| average per event in % of one side | versions", len(r), "| with a positive average:", int((r.net > 0).sum()))
        if len(r): print(r[(r.side == "both")].pivot_table(index=["at_least", "before"], columns="after", values="net").round(2).to_string()); print(r.sort_values("net", ascending=False).head(6).round(2).to_string(index=False))
