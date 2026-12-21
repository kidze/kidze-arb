"""Hand-checked cases for research/wide_ticks.py (one coin, one day, prices made up)."""
import atexit, os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "research"))
import numpy as np, pandas as pd, wide_ticks as W
D0 = pd.Timestamp("2025-03-01", tz="UTC").timestamp(); bad = 0


def day(events, ref=None, X=.03, M=.01, **o):
    """events: extra Hyperliquid trades (second, price, coins, side); ref: changes of the reference price (second, price). Otherwise both trade at 100 every second."""
    out = tempfile.mkdtemp(prefix="wide_", dir=os.environ.get("TEMP")); atexit.register(shutil.rmtree, out, True); [os.makedirs(os.path.join(out, k)) for k in ("hl", "ref")]; sec = np.arange(0, 86400.0); rp = np.full(len(sec), 100.0)
    for t, p in ref or []: rp[sec >= t] = p
    H = np.column_stack([D0 + sec, rp.copy(), np.full(len(sec), 5.0), np.where(sec % 2 == 0, 1.0, -1.0)]); quiet = [(a, b) for a, b in o.pop("quiet", [])]; keep = np.ones(len(sec), bool)
    for a, b in quiet: keep &= ~((sec >= a) & (sec < b))
    H = np.vstack([H[keep], [(D0 + t, p, q, s) for t, p, q, s in events]]) if events else H[keep]; H = H[np.argsort(H[:, 0], kind="stable")]; np.save(os.path.join(out, "hl", "2025-03-01_AAA.npy"), H); np.save(os.path.join(out, "ref", "2025-03-01_AAA.npy"), np.column_stack([D0 + sec, rp]))
    return W.one((out, "2025-03-01_AAA", X, M, {**W.BASE, **o}))


def check(name, got, want):
    global bad; ok = got is not None and np.allclose(got, want, atol=2e-6); bad += not ok; print("pass" if ok else "FAIL", name, "" if ok else f"got {got}, expected {want}")


fee = 1.5e-4 + 4.5e-4 + 2 * 5.5e-4; back = lambda p, x2, h1, r2, d=1: d * (x2 * (1 - d * .001) / p - 1) - d * (r2 * (1 + d * .001) / (h1 * (1 - d * .001)) - 1) - fee
z = day([(5000.5, 96.0, 10.0, -1.0)]); check("harmless wick down: one fill", len(z), 1); check("  filled size is what really traded", z[0]["usd"], 960.0); check("  result", z[0]["pnl"], back(97.0, 100, 100, 100)); check("  closed when others have sold $960 after 5004.0, that is at 5007", z[0]["secs"], 6.5)
z = day([(5000.5, 104.5, 100.0, 1.0)]); check("harmless wick up: size limited to $2,000", z[0]["usd"], 2000.0); check("  result of a sale", z[0]["pnl"], back(103.0, 100, 100, 100, -1))
check("a trade exactly at our price does not fill", len(day([(5000.5, 97.0, 10.0, -1.0)])), 0); check("a buyer cannot fill our buy order", len(day([(5000.5, 96.0, 10.0, 1.0)])), 0); check("2.9% is not enough for an order at 3%", len(day([(5000.5, 97.1, 10.0, -1.0)])), 0)
z = day([(5000.5, 96.0, 10.0, -1.0)], ref=[(5001.0, 95.0)]); check("the others follow before our hedge: loss", z[0]["pnl"], back(97.0, 95, 95, 95)); check("  it really is a loss of about 2.5%", round(z[0]["pnl"], 3), -0.025)
z = day([(5000.5, 96.0, 10.0, -1.0)], ref=[(5002.0, 95.0)]); check("the others follow at the very trade that would be our hedge: loss", z[0]["pnl"], back(97.0, 95, 95, 95))
z = day([(5000.5, 96.0, 10.0, -1.0)], ref=[(5003.0, 95.0)]); check("the others follow after our hedge: still a gain", z[0]["pnl"], back(97.0, 95, 100, 95))
z = day([(5000.5, 96.0, 10.0, -1.0)], ref=[(5003.0, 95.0)], hedge=3.0); check("same with a hedge after 3 s: loss", z[0]["pnl"], back(97.0, 95, 95, 95))
z = day([(5000.2, 94.0, 10.0, -1.0)], ref=[(5000.0, 95.0)]); check("the fair price fell 5% just before: the old order at 97 is still there and is hit", (len(z), z[0]["price"]), (1, 97.0))
z = day([(5001.0, 94.0, 10.0, -1.0)], ref=[(5000.0, 95.0)], quiet=[(5000, 5002)]); check("one second later it has moved to 92.15 and is not hit", len(z), 0)
z = day([(5000.5, 96.0, 10.0, -1.0), (5000.9, 95.0, 2.0, -1.0), (5003.0, 96.0, 9.0, -1.0)]); check("trades within a second are added; a wick while the position is being closed (5003.0) does not count", (len(z), z[0]["usd"]), (1, 960 + 190.0))
z = day([(5000.5, 96.0, 10.0, -1.0), (5009.5, 96.0, 9.0, -1.0)]); check("a wick after closing is a new fill", (len(z), z[1]["usd"]), (2, 864.0))
z = day([(5000.5, 96.0, 10.0, -1.0), (5004.0, 97.5, 9.0, -1.0)] + [(5002.0 + i, 100.0, 5.0, 1.0) for i in range(9)], quiet=[(5001, 5011)]); check("purchases near the fair price do not let us out, only sales do (5011, then 5013 and 5015)", (z[0]["secs"], z[0]["pnl"]), (14.5, back(97.0, 100, 100, 100)))
z = day([(5000.5, 96.0, 10.0, -1.0), (5005.0, 99.7, 5.0, -1.0), (5007.0, 99.5, 10.0, -1.0)], quiet=[(5004, 5009)]); check("price on the way out is the average of the sales we need", z[0]["pnl"], back(97.0, (498.5 * 99.7 + 461.5 * 99.5) / 960, 100, 100))
z = day([(5000.5, 96.0, 10.0, -1.0), (5005.0, 100.0, 5.0, -1.0), (5007.0, 98.0, 10.0, -1.0)], ref=[(5006.0, 98.0)], quiet=[(5004, 5009)]); u = 500 / 960; check("the hedge is closed piece by piece at the same moments", z[0]["pnl"], back(97.0, u * 100 + (1 - u) * 98, 100, u * 100 + (1 - u) * 98))
z = day([(80000.5, 96.0, 10.0, -1.0)] + [(80001 + i, 96.0, 1.0, 1.0) for i in range(0, 6398, 1)], quiet=[(80001, 86400)]); check("price never comes back: closed at the end of the day", (z[0]["stuck"], round(z[0]["pnl"], 6)), (True, round(back(97.0, 96, 100, 100), 6)))
f = pd.DataFrame([dict(day="2025-03-01", coin="A", t=float(i), out=100.0, usd=1000.0, pnl=.02) for i in range(9)] + [dict(day="2025-03-01", coin="A", t=200.0, out=201.0, usd=1000.0, pnl=-.01)]); W.META = pd.DataFrame([dict(day="2025-03-01", sym="A", usd=1e6, past=1e6, moves5=40000, moves10=9000)])
k, d, cost, net = W.book(f, 2025, .01); check("at most seven positions at a time, then again after closing", (len(k), d.iloc[0]), (8, 7 * 20.0 - 10)); check("order moves: 18,000 minus $16,000 traded, at $0.0005, and $1 for the server", (cost.iloc[0], net.iloc[0]), (1.0, 130 - 1 - 1.0))
print("failed:", bad); sys.exit(bool(bad))
