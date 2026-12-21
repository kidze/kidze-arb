"""Money formula checked against numbers worked out by hand, plus a look-ahead check. Run: py -3.14 tests/test_sim.py"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "research"))
import sim

ZERO = {j: (np.log(1e-12), 0.0, 0.0) for j in range(5)}            # no slippage
ONEBP = {j: (np.log(1.0), 0.0, 0.0) for j in range(5)}             # exactly 1 bp per fill


def panel(nt=60, nc=1):
    s = (nt, nc, 5)
    p = dict(T=np.arange(1, nt + 1) * 14400000, coins=np.array([f"C{i}" for i in range(nc)]), C=np.full(s, 100.0), F=np.zeros(s), LIQ=np.full(s, 1e9))
    p["H"], p["L"] = p["C"].copy(), p["C"].copy()
    return p

BASE = dict(venues=(0, 1), look=6, fast=3, k=1, lev=1.0, delta=9, enter=0.1, exit=0.05, floor=0, mult=0.0, start=10000.0)


def test_funding_by_hand():
    """Venue 1 pays shorts 0.01% per bar from bar 0 on. First full window ends at t=5, so we open at t=5 and collect bars 6..59."""
    p = panel(); p["F"][:, 0, 1] = 1e-4
    r = sim.run(p, sim.Cfg(**BASE), ONEBP)
    n = 10000 / 100                                                # 1x equity: 100 coins a side
    fees = 10000 * 4.5e-4 * 2                                      # venue 0 is free, venue 1 charges 4.5 bp to open and to close
    slip = 10000 * 1e-4 * 4                                        # 1 bp on four fills
    fund = 10000 * 1e-4 * (59 - 5)                                 # 54 settlements after the open, none at the open
    assert abs(r["eq"][-1] - (10000 + fund - fees - slip)) < 1e-6, (r["eq"][-1], 10000 + fund - fees - slip)
    t = r["trades"].iloc[0]; assert len(r["trades"]) == 1 and t.long == "LT" and t.short == "HL" and abs(t.funding - fund) < 1e-9


def test_gap_by_hand():
    """Long at 100 / short at 102, both end at 90: long loses 10 a coin, short gains 12 a coin, net +2 a coin."""
    p = panel(); p["F"][:, 0, 1] = 1e-4; p["C"][:20, 0, 1] = 102.0; p["C"][20:, 0, :2] = 90.0; p["H"], p["L"] = p["C"].copy(), p["C"].copy()
    r = sim.run(p, sim.Cfg(**BASE), ZERO); t = r["trades"].iloc[0]
    assert abs(t.gap - 100 * 2.0) < 1e-9, t.gap


def test_losing_side():
    """Wrong way round: the spread flips after we open, we pay it until the fast window drops under the exit level."""
    p = panel(); p["F"][:10, 0, 1] = 1e-4; p["F"][10:, 0, 1] = -3e-4
    r = sim.run(p, sim.Cfg(**BASE), ZERO); t = r["trades"].iloc[0]
    # open at t=5, collect 6..9 (+4 x 0.01%), then pay 0.03% at t=10. Fast mean of bars 8,9,10 = -0.0033% -> out at t=10
    assert t.t_out == p["T"][10] and abs(t.funding - 10000 * (4e-4 - 3e-4)) < 1e-9, (t.funding, t.t_out)


def test_no_gain_at_the_open():
    """A huge payment settling exactly when we open must not be collected."""
    p = panel(); p["F"][:6, 0, 1] = 1e-4; p["F"][5, 0, 1] = 1e-3
    r = sim.run(p, sim.Cfg(**BASE), ZERO); assert abs(r["trades"].funding.sum()) < 1e-9


def test_liquidation():
    """Price falls 60% inside a bar on both venues, closes 20% down. Long venue holds half the money at 2x, so it is wiped out."""
    p = panel(); p["F"][:, 0, 1] = 1e-4
    p["L"][30, 0, :] = 40.0; p["C"][30:, 0, :] = 80.0; p["H"][31:], p["L"][31:] = 80.0, 80.0
    r = sim.run(p, sim.Cfg(**BASE), ZERO); t = r["trades"].iloc[0]
    assert r["liqs"] == 1 and t.why == "liquidated"
    # long leg sold at the low (-60 a coin), short leg bought back at the close (+20 a coin): -40 x 100 coins, then 1.5% penalty
    assert abs(t.gap - (-60 + 20) * 100) < 1e-6, t.gap
    # the long venue held 5,000 and lost more than that. Nothing is forgiven: total equity falls by the full hand-worked loss
    assert r["covered"] > 0 and r["cash"].min() >= 0
    k = list(p["T"]).index(t.t_out); fund = 10000 * 1e-4 * 24 + 8000 * 1e-4; fees = (10000 + 8000) * 4.5e-4; pen = 0.015 * 100 * 80
    assert k == 30 and abs(t.pnl - (fund - 4000 - pen - fees)) < 1e-6, (t.pnl, fund - 4000 - pen - fees)
    assert abs(r["trades"].pnl.sum() - (r["eq"][-1] - 10000)) < 5, "equity and trades disagree by more than the transfer fees"
    q = sim.run(p, sim.Cfg(**{**BASE, "lev": 0.5}), ZERO); assert q["liqs"] == 0            # half the size survives


STOP = {**BASE, "lev": 0.5, "stop": 0.5, "stopslip": 0.0, "cool": 6}                        # 50 coins a side


def test_stop_on_both():
    """Both venues run up 80% inside a bar: both legs close at +50%, the hedge costs nothing, the coin rests for 6 bars."""
    p = panel(100); p["F"][:, 0, 1] = 1e-4; p["H"][30, 0, :] = 180.0
    r = sim.run(p, sim.Cfg(**STOP), ZERO); t = r["trades"]
    assert t.why.iloc[0] == "stop" and abs(t.gap.iloc[0]) < 1e-9 and r["liqs"] == 0 and t.t_out.iloc[0] == p["T"][30]
    assert t.t_in.iloc[1] == p["T"][36], "reopened too early"
    r = sim.run(p, sim.Cfg(**{**STOP, "stopslip": 0.01}), ZERO); t = r["trades"].iloc[0]
    fees = (50 * 100 + 50 * 150) * 4.5e-4                                                # the short venue charges 4.5 bp on 5,000 in and 7,500 out
    assert abs(t.pnl - (t.funding - 2 * 0.01 * 50 * 150 - fees)) < 1e-6, t.pnl           # plus 1% of 50 coins x 150 on each leg


def test_stop_on_one_venue_only():
    """Only the short venue spikes to 180. The long venue tops at 110 and closes at 100: its leg is sold at 105, not at 150."""
    p = panel(); p["F"][:, 0, 1] = 1e-4; p["H"][30, 0, 1] = 180.0; p["H"][30, 0, 0] = 110.0
    t = sim.run(p, sim.Cfg(**STOP), ZERO)["trades"].iloc[0]; assert t.why == "stop" and abs(t.gap - 50 * (5 - 50)) < 1e-6, t.gap
    # mirror image: only the long venue crashes to 20, the short venue dips to 90 and closes at 100
    p = panel(); p["F"][:, 0, 1] = 1e-4; p["L"][30, 0, 0] = 20.0; p["L"][30, 0, 1] = 90.0
    t = sim.run(p, sim.Cfg(**STOP), ZERO)["trades"].iloc[0]; assert t.why == "stop" and abs(t.gap - 50 * (-50 + 5)) < 1e-6, t.gap


def test_lucky_spike_is_not_booked():
    """A spike that only helps us (long venue up, or short venue down) must not create a profit."""
    p = panel(); p["F"][:, 0, 1] = 1e-4; p["H"][30, 0, 0] = 180.0; p["L"][40, 0, 1] = 20.0
    t = sim.run(p, sim.Cfg(**STOP), ZERO)["trades"]; assert len(t) == 1 and t.why.iloc[0] == "end" and abs(t.gap.iloc[0]) < 1e-9


def test_trim_by_hand():
    """Price doubles at t=30. 20 coins worth 4,000 are cut back to 10 coins worth 2,000, for 4.5 bp on the 2,000 sold on the paying venue.
    (At 50 coins the short venue would be liquidated by the doubling itself, so the size is kept small here.)"""
    p = panel(); p["F"][:, 0, 1] = 1e-4; p["C"][30:] = 200.0; p["H"][30:], p["L"][30:] = 200.0, 200.0
    r = sim.run(p, sim.Cfg(**{**BASE, "lev": 0.2, "trim": 1.5}), ZERO); t = r["trades"].iloc[0]
    fund = 20 * 100 * 1e-4 * 24 + 20 * 200 * 1e-4 + 10 * 200 * 1e-4 * 29                  # t=6..29, then t=30 still on 20 coins, then 31..59 on 10
    fees = (2000 + 2000 + 2000) * 4.5e-4                                                  # in, trim, out
    assert r["liqs"] == 0 and r["trims"] == 1 and len(r["trades"]) == 1, (r["liqs"], r["trims"])
    assert abs(t.funding - fund) < 1e-9 and abs(t.pnl - (fund - fees)) < 1e-9, (t.funding, fund, t.pnl)


def test_trim_survives_a_squeeze():
    """The COAI case: the coin goes x2.2 and then x2.8 in the next bar. Untrimmed the short venue is wiped out, trimmed it lives."""
    p = panel(); p["F"][:, 0, 1] = 1e-4
    for k in "CHL": p[k][30:] = 220.0; p[k][31:] = 616.0
    # lev .15 = 15 coins. Short venue 5000 - 15 x 120 = 3200, cut to 6.82 coins, minus 6.82 x 396 = 500 left, margin needed at 616 is 210: lives
    c = {**BASE, "lev": 0.15}
    assert sim.run(p, sim.Cfg(**c), ZERO)["liqs"] == 1 and sim.run(p, sim.Cfg(**{**c, "trim": 1.5}), ZERO)["liqs"] == 0
    # lev .16 leaves 200 against 224 needed at the high: wiped out even when trimmed
    assert sim.run(p, sim.Cfg(**{**c, "lev": 0.16, "trim": 1.5}), ZERO)["liqs"] == 1


def test_late_orders_are_late_everywhere():
    """Price doubles at bar 30 and stays. On time the cut to half size is made at bar 30, one bar late at bar 31: one more bar of funding on the half
    that should be gone = 15 coins x 200 x 0.01% = 0.30. Opening one bar later costs one bar of 30 coins x 100 x 0.01% = 0.30."""
    p = panel(); p["F"][:, 0, 1] = 1e-4
    for k in "CHL": p[k][30:] = 200.0
    c = {**BASE, "lev": 0.3, "trim": 1.5}; a, b = sim.run(p, sim.Cfg(**c), ZERO), sim.run(p, sim.Cfg(**{**c, "late": 1}), ZERO)
    fa, fb = a["trades"].funding.sum(), b["trades"].funding.sum()
    assert a["trims"] == b["trims"] == 1 and a["liqs"] == b["liqs"] == 0
    assert b["trades"].t_in[0] - a["trades"].t_in[0] == 14400000 and abs((fb - fa) - (0.30 - 0.30)) < 1e-9, (fa, fb)
    for k in "CHL": p[k][31:] = 100.0                      # the price is back one bar later: a late order finds nothing to cut
    assert sim.run(p, sim.Cfg(**c), ZERO)["trims"] == 1 and sim.run(p, sim.Cfg(**{**c, "late": 1}), ZERO)["trims"] == 0


def test_doubled_cost_keeps_the_same_trades():
    """The doubled-slippage test must pay twice for the same decisions, not pick other trades."""
    p = panel(); p["F"][:, 0, 1] = 1e-4; c = {**BASE, "mult": 1.2, "hold": 3.0, "enter": 0.05}
    # expected 18 bp over 3 days against 1.2 x 13 bp planned: opens. If the doubled cost leaked into the plan (1.2 x 17 bp) it would not open
    a, b = sim.run(p, sim.Cfg(**c), ONEBP), sim.run(p, sim.Cfg(**{**c, "cost": 2.0}), ONEBP)
    assert len(a["trades"]) == len(b["trades"]) == 1 and abs(a["parts"][3] + 4.0) < 1e-6 and abs(b["parts"][3] + 8.0) < 1e-6, (a["parts"], b["parts"])


def test_gain_gone_at_the_close_does_not_save_the_venue():
    """Both coins crash 60% inside a bar. Coin 0 (long on venue 0) stays down 20%, coin 1 (short on venue 0) is back at the close. Counting coin 1 at
    its best moment would save venue 0. It must not. Coin 1 itself is closed at the bar's close, not at its high."""
    p = panel(nc=2); p["F"][:, 0, 1] = 1e-4; p["F"][:, 1, 0] = 1e-4
    c = {**BASE, "k": 2, "lev": 1.6}; q = sim.run(p, sim.Cfg(**c), ZERO); assert q["liqs"] == 0 and len(q["trades"]) == 2          # 80 coins each
    p["L"][30, :, :] = 40.0; p["H"][30, 1, :] = 105.0; p["C"][30:, 0, :] = 80.0; p["H"][31:, 0], p["L"][31:, 0] = 80.0, 80.0
    r = sim.run(p, sim.Cfg(**c), ZERO); t = r["trades"][r["trades"].why == "liquidated"].set_index("coin"); assert len(t) == 2, r["trades"]
    assert t.long["C1"] == "HL" and t.short["C1"] == "LT" and abs(t.gap["C1"]) < 1e-6 and abs(t.gap["C0"] + 40 * 80) < 1e-6, t


def test_money_in_transit_counts_for_size():
    """A transfer leaves at bar 30. A position opened at bar 31 is sized on the whole account, transfer included."""
    p = panel(nc=2); p["F"][:, 0, 1] = 1e-4; p["F"][29:, 1, 1] = 1e-4            # coin 1: the 6-bar mean passes 10% a year with the third payment, at bar 31
    for k in "CHL": p[k][30:, 0] = 140.0
    r = sim.run(p, sim.Cfg(**{**BASE, "k": 2, "lev": 0.8}), ZERO); t = r["trades"].set_index("coin")
    assert list(p["T"]).index(t.t_in["C1"]) == 31 and abs(t.usd["C1"] - 0.4 * r["eq"][30]) < 2, (t.usd["C1"], 0.4 * r["eq"][30])


def test_needs_cash_on_both_venues():
    """A venue without cash cannot take a new trade, whatever the other venue holds."""
    p = panel(); p["F"][:, 0, 1] = 1e-4
    assert len(sim.run(p, sim.Cfg(**{**BASE, "lev": 2.1}), ZERO)["trades"]) == 0            # 5,000 a venue < 25% of 21,000
    assert len(sim.run(p, sim.Cfg(**{**BASE, "lev": 1.9}), ZERO)["trades"]) == 1


def test_money_is_conserved():
    """Equity must equal start + funding + gap - fees - slippage - penalties - transfer fees."""
    rng = np.random.default_rng(1); p = panel(400, 12)
    w = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, (400, 12, 1)), 0)); p["C"] = w * (1 + rng.normal(0, 0.001, (400, 12, 5)))
    p["H"], p["L"] = p["C"] * 1.01, p["C"] * 0.99; p["F"] = rng.normal(0, 1e-4, (400, 12, 5)) + np.repeat(rng.normal(0, 3e-4, (10, 12, 5)), 40, 0)      # spreads change every 40 bars
    r = sim.run(p, sim.Cfg(look=12, fast=6, k=4, lev=0.8, enter=0.2, exit=0.0, floor=0, mult=0.0), ONEBP)
    gap = r["eq"][-1] - 10000 - r["parts"].sum()
    assert len(r["trades"]) > 20, f"only {len(r['trades'])} trades, the test would prove little"
    assert r["liqs"] == 0 and gap <= 1e-6 and abs(gap - round(gap)) < 1e-6 and gap > -800, gap                          # only the $1 transfer fees are left over
    assert abs(r["trades"].pnl.sum() - r["parts"].sum()) < 1e-6


def test_no_look_ahead():
    """Cutting or scrambling everything after t must not change anything the account did up to t."""
    rng = np.random.default_rng(2); p = panel(300, 10)
    p["C"] = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, (300, 10, 1)), 0)) * (1 + rng.normal(0, 0.001, (300, 10, 5))); p["H"], p["L"] = p["C"] * 1.01, p["C"] * 0.99
    p["F"] = rng.normal(0, 2e-4, (300, 10, 5)) + rng.normal(0, 2e-4, (1, 10, 5)); c = sim.Cfg(look=12, fast=6, k=4, enter=0.2, exit=0.0, floor=0, mult=0.0)
    full = sim.run(p, c, ONEBP)["eq"]
    for cut in (60, 150, 222):
        q = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in p.items()}
        for k in ("C", "H", "L", "F", "LIQ"): q[k][cut + 1:] = q[k][cut + 1:] * rng.uniform(0.2, 5)
        assert np.allclose(sim.run(q, c, ONEBP)["eq"][:cut + 1], full[:cut + 1], rtol=0, atol=1e-9), cut


if __name__ == "__main__":
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try: f(); print("pass", k)
            except AssertionError as e: bad += 1; print("FAIL", k, e)
    sys.exit(bad)
