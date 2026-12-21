"""Hand-checked cases for research/wide2.py: one coin on one made-up day for the fills, and a made-up list of fills for the account rules."""
import atexit, os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "research"))
import numpy as np, pandas as pd, wide2 as W
D0 = pd.Timestamp("2025-03-01", tz="UTC").timestamp(); bad = 0; NEW = dict(near=.01, far=.005)


def day(events, ref=None, quiet=(), **o):
    """events: extra Hyperliquid trades (second, price, coins, side); ref: changes of the reference price (second, price); quiet: (from, to) seconds without the ordinary Hyperliquid trades.
    Otherwise both exchanges trade at the reference price every second, on Hyperliquid 5 coins, buyers and sellers in turn."""
    out = tempfile.mkdtemp(prefix="wide2_", dir=os.environ.get("TEMP")); atexit.register(shutil.rmtree, out, True); [os.makedirs(os.path.join(out, k)) for k in ("hl", "ref")]; sec = np.arange(0, 86400.0); rp = np.full(len(sec), 100.0)
    for t, p in ref or []: rp[sec >= t] = p
    H = np.column_stack([D0 + sec, rp.copy(), np.full(len(sec), 5.0), np.where(sec % 2 == 0, 1.0, -1.0)]); keep = np.ones(len(sec), bool)
    for a, b in quiet: keep &= ~((sec >= a) & (sec < b))
    H = np.vstack([H[keep], [(D0 + t, p, q, s) for t, p, q, s in events]]) if events else H[keep]; H = H[np.argsort(H[:, 0], kind="stable")]; np.save(os.path.join(out, "hl", "2025-03-01_AAA.npy"), H); np.save(os.path.join(out, "ref", "2025-03-01_AAA.npy"), np.column_stack([D0 + sec, rp]))
    return W.one((out, "2025-03-01_AAA", {**W.BASE, **NEW, **o}))


def check(name, got, want):
    global bad; ok = got is not None and np.allclose(got, want, atol=2e-6); bad += not ok; print("pass" if ok else "FAIL", name, "" if ok else f"got {got}, expected {want}")


fee = 1.5e-4 + 4.5e-4
# ---- fills and the way out
z, moved = day([(5000.5, 96.0, 10.0, -1.0)]); check("harmless wick down: one fill, two orders placed in the day", (len(z), moved), (1, 2)); check("  size is what really traded beyond the order", z[0]["usd"], 960.0); check("  at the order price", z[0]["price"], 97.0)
check("  result: out at 100 less 0.1% slippage, fees of 0.06%", z[0]["pnl"], 100 * .999 / 97 - 1 - fee); check("  out when sellers had traded $960 from four seconds after the hit", z[0]["secs"], 6.5)
z, _ = day([(5000.5, 104.5, 100.0, 1.0)]); check("harmless wick up: size limited to $2,000", z[0]["usd"], 2000.0); check("  result of a sale", z[0]["pnl"], -(100 * 1.001 / 103 - 1) - fee)
check("a trade exactly at our price does not fill", len(day([(5000.5, 97.0, 10.0, -1.0)])[0]), 0); check("a buyer cannot fill our buy order", len(day([(5000.5, 96.0, 10.0, 1.0)])[0]), 0)
z, _ = day([(5000.5, 96.0, 10.0, -1.0)], X=.05, near=.01, far=.02); check("the order at 5% is not reached by a trade 4% away", len(z), 0); z, _ = day([(5000.5, 94.0, 10.0, -1.0)], X=.05, near=.01, far=.02); check("but by one 6% away, at 95", z[0]["price"], 95.0)
# ---- the band
z, moved = day([(5100.5, 102.5, 10.0, 1.0), (5200.5, 96.5, 10.0, -1.0)], ref=[(5000, 99.2)]); z = sorted(z, key=lambda r: r["t"])
check("fair price falls to 99.2: the sell order (3.83% away) has followed to 102.18, the buy order (2.22%) stayed at 97; three orders placed or moved", [r["price"] for r in z] + [moved], [99.2 * 1.03, 97.0, 3])
z, moved = day([(5200.5, 96.5, 10.0, -1.0)], ref=[(5000, 99.2)], near=.005); check("with the old band (0.5% closer) the buy order had moved to 96.22 and the same trade misses it", (len(z), moved), (0, 4))
# ---- a moved order that would trade at once is refused
ev = [(5000.2, 100.0, 5.0, 1.0), (5005.5, 96.0, 10.0, -1.0), (5100.5, 100.0, 10.0, -1.0)]; z, _ = day(ev, ref=[(5000, 104.0), (5020, 104.1)], quiet=[(5000, 5010)])
check("Bybit jumps to 104, Hyperliquid still trades at 100: the buy order at 100.88 is refused, the old one is gone, a wick to 96 finds nothing; after the next change the order stands (100.977)", [r["price"] for r in z], [104.1 * .97])
z, _ = day(ev, ref=[(5000, 104.0), (5020, 104.1)], quiet=[(5000, 5010)], cross=0); check("the first test would have counted a fill at 100.88 there", sorted(r["price"] for r in z)[:1], [104 * .97])
# ---- the account
cols = ["day", "coin", "side", "t", "out", "usd", "swept", "pnl", "X", "stuck"]; fill = lambda coin, t, out, usd, pnl, X=.03, side=1, swept=None: ("2025-03-01", coin, side, D0 + t, D0 + out, usd, usd if swept is None else swept, pnl, X, False)
META = pd.DataFrame(dict(day=["2025-03-01"], sym=["AAA"], past=[1e6], far=[.05])); counts = pd.DataFrame(dict(day=["2025-03-01"], sym=["AAA"], m_100_50=[1000], m_100_200=[500], m_50_50=[3000])); book = lambda rows, **o: W.book(pd.DataFrame(rows, columns=cols), META, 2025, {**NEW, **o}, counts)
b = book([fill(f"C{k}", 100 + k, 1000, 2000.0, .01) for k in range(6)]); check("$10,000 carries five orders of $2,000, the sixth is dropped", (len(b[0]), b[4]), (5, 1))
b = book([fill("A", 100, 110, 300.0, .02)]); check("one fill of $300 that earns 2%: $6, less 400 order moves that the $600 traded do not cover ($0.20), less $1 for the server", (b[1].sum(), b[2].sum(), b[3].sum()), (6.0, .2, 4.8))
b = book([fill("A", 100, 110, 300.0, .02)], layers=[{}, dict(X=.05, near=.01, far=.02)]); check("two orders a side: the moves of both bands are paid (1,500 - 600)", b[2].sum(), .45); b = book([fill("A", 100, 110, 300.0, .02)], near=.005); check("the old band moves three times as often", b[2].sum(), 1.2)
loss = lambda c, t: fill(c, t, t + 10, 2000.0, -.07); b = book([loss("A", 100), loss("B", 200), loss("C", 300), loss("D", 3900), loss("E", 4000), loss("F", 8000)])
check("brake: two losses of $140 within the hour stop the third fill; after the hour two more bring the day below -$500 and stop everything until midnight", ("".join(sorted(b[0].coin)) == "ABDE", b[6], b[3].sum()), (True, 2, -560 - 1.0))
b = book([loss("A", 100), loss("B", 200), loss("C", 300)], brake=None); check("without the brake all three are taken", len(b[0]), 3)
b = book([loss("A", 100), loss("B", 105), loss("C", 109), loss("D", 113), loss("E", 300)]); check("positions that were already open still count: four losses at once are $560 in the day, nothing more until midnight", (len(b[0]), b[6]), (4, 1))
# ---- a deeper order gets what the nearer one left of a sweep
rows = [fill("A", 100, 110, 2000.0, .02, swept=3780.0), fill("A", 100.2, 110, 2000.0, .04, X=.05, swept=2820.0), fill("B", 100, 110, 1410.0, .02, swept=1410.0), fill("B", 100, 110, 1410.0, .04, X=.05, swept=1410.0),
        fill("C", 100, 110, 2000.0, .02, swept=5000.0), fill("C", 102, 110, 2000.0, .04, X=.05, swept=2500.0), fill("D", 100, 110, 2000.0, -.02, side=-1, swept=5000.0), fill("D", 100.5, 110, 2000.0, .04, X=.05, swept=2500.0)]
a = W.absorb(pd.DataFrame(rows, columns=cols)); got = {(r.coin, r.X): r.usd for r in a.itertuples()}
check("one sweep of $3,780 of which $2,820 went beyond the deeper order: $2,000 and $820", (got[("A", .03)], got[("A", .05)]), (2000.0, 820.0)); check("a sweep of $1,410 through both: nothing is left for the deeper order", ("B", .05) in got, False)
check("two seconds later, or on the other side of the book: untouched", (got[("C", .05)], got[("D", .05)]), (2000.0, 2000.0))
print("failed:", bad); sys.exit(bool(bad))
