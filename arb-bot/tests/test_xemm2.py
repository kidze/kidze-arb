"""Hand-checked cases for xemm2.run. Hedge exchange H and limit-order exchange Q both quote 99.99 / 100.01 unless a case changes it."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "research"))
import xemm2 as X

def quotes(changes=(), bid=99.99, ask=100.01, size=1000.0, end=60.0):
    r = [(t, bid, ask, size, size) for t in np.arange(0, end, 1.0)]
    for t, b, a, bs, as_ in changes: r = [q for q in r if not (t <= q[0])] + [(t, b, a, bs, as_)] + [(u, b, a, bs, as_) for u in np.arange(np.ceil(t + 1e-9), end, 1.0)]
    return np.array(sorted(r), "f8")
NO = np.zeros((0, 4))
def go(T=NO, H=None, Q=None, **k):
    o = dict(mfee=0.0, hfee=0.0, edge=10e-4, qlat=0.2, hlat=0.3, t0=0.0, t1=60.0, win=20.0, step=0.1, tol=0.5e-4, gap=0.2, cap=1000.0, deep=0.0); o.update(k)
    return X.run(quotes() if H is None else H, quotes() if Q is None else Q, np.array(T, "f8").reshape(-1, 4), **o)
BUY, SELL = 99.99 * (1 - 10e-4), 100.01 * (1 + 10e-4)                     # our two prices with an edge of 10 bp

def test_nothing_happens_without_trades(): z = go(); assert z["fills"] == 0 and z["mid"] == 0
def test_a_seller_through_our_price_fills_us_at_our_price():
    z = go([(30.0, 99.80, 5.0, -1)]); assert z["fills"] == 1 and abs(z["usd"] - 5 * BUY) < 1e-9
    assert abs(z["mid"] - 5 * (99.99 - BUY)) < 1e-9                        # bought at BUY, sold at 99.99, the rest valued at equal middle prices
def test_a_buyer_through_our_price_fills_our_sell(): z = go([(30.0, 100.20, 5.0, 1)]); assert z["fills"] == 1 and abs(z["mid"] - 5 * (SELL - 100.01)) < 1e-9
def test_a_trade_above_our_bid_does_not_fill(): assert go([(30.0, 99.95, 5.0, -1)])["fills"] == 0
def test_a_buyer_does_not_fill_our_bid(): assert go([(30.0, 99.80, 5.0, 1)])["fills"] == 0
def test_fees_on_both_sides():
    z = go([(30.0, 99.70, 5.0, -1)], mfee=2e-4, hfee=3e-4); p = 99.99 * (1 - 15e-4); assert abs(z["mid"] - (5 * (99.99 - p) - 2e-4 * 5 * p - 3e-4 * 5 * 99.99)) < 1e-9
def test_the_order_is_missing_until_it_arrives():
    # the usual ratio exists after 10 seconds, the first order counts 0.2 s after that
    assert go([(10.15, 99.80, 5.0, -1)])["fills"] == 0 and go([(10.6, 99.80, 5.0, -1)])["fills"] == 1
def test_an_old_order_stays_until_the_move_arrives():
    H = quotes([(30.0, 98.99, 99.01, 1000, 1000)]); Q = quotes([(40.0, 98.99, 99.01, 1000, 1000)])      # the hedge price drops 1% at 30.0, the other exchange follows later
    z = go([(30.1, 99.80, 5.0, -1)], H=H, Q=Q); assert z["fills"] == 1 and abs(z["mid"] - 5 * (98.99 - BUY)) < 1e-9        # our old bid was still there: bought at the old price, hedged at the new one
    assert go([(30.6, 99.80, 5.0, -1)], H=H)["fills"] == 0                 # by then the order has moved down
def test_the_hedge_uses_the_price_after_the_delay():
    H = quotes([(30.2, 99.49, 99.51, 1000, 1000)]); z = go([(30.0, 99.80, 5.0, -1)], H=H); assert abs(z["log"][0][3] - 5 * (99.49 - BUY)) < 1e-9
def test_never_more_than_the_seller_sold_nor_than_the_cap():
    assert abs(go([(30.0, 99.80, 2.0, -1)])["usd"] - 2 * BUY) < 1e-9; z = go([(30.0, 99.80, 50.0, -1), (31.0, 99.80, 50.0, -1)]); assert abs(z["usd"] - 1000) < 1e-6
def test_one_order_is_filled_once():
    z = go([(30.0, 99.80, 6.0, -1), (30.01, 99.80, 6.0, -1)]); assert abs(z["usd"] - 1000) < 1e-6
def test_too_big_for_the_hedge_pays_more():
    H = quotes(size=1.0); a, b = go([(30.0, 99.80, 5.0, -1)], H=H), go([(30.0, 99.80, 5.0, -1)], H=H, deep=5e-4); assert abs((a["mid"] - b["mid"]) - 4 * 99.99 * 5e-4) < 1e-9
def test_order_size_follows_the_hedge_size(): z = go([(30.0, 99.80, 50.0, -1)], H=quotes(size=4.0), fit=0.5); assert abs(z["usd"] - 2 * BUY) < 1e-9
def test_an_ask_below_our_bid_fills_us():
    Q = quotes([(30.0, 99.60, 99.70, 3.0, 3.0), (30.05, 99.99, 100.01, 1000, 1000)]); z = go(Q=Q); assert z["fills"] == 1 and abs(z["usd"] - 3 * BUY) < 1e-9
def test_post_only_is_refused_when_it_would_cross():
    # The hedge price jumps 2% at 30.0, so we want to bid just under Q's ask (100.01). That order arrives at 30.2, but Q's ask has fallen to 99.95 at 30.15.
    H = quotes([(30.0, 101.99, 102.01, 1000, 1000)]); T = [(30.3, 99.90, 5.0, -1)]; assert go(T, H=H)["fills"] == 1            # ask did not fall: the order is there and is hit
    assert go(T, H=H, Q=quotes([(30.15, 99.90, 99.95, 1000, 1000)]))["fills"] == 0                                              # ask fell: the order was refused, and the old one (99.89) is gone
def test_bybit_warning_pulls_the_order_away():
    ref = quotes([(29.0, 98.99, 99.01, 1, 1)])[:, :3]; assert go([(30.0, 99.80, 5.0, -1)], ref=ref, refedge=10e-4)["fills"] == 0 and go([(30.0, 99.80, 5.0, -1)], ref=quotes()[:, :3], refedge=10e-4)["fills"] == 1
def test_no_look_ahead():
    r = np.random.default_rng(3); t = np.arange(0, 60, 0.25); w = 100 * np.exp(np.cumsum(r.normal(0, 3e-4, len(t)))); mk = lambda n, e: np.column_stack([t, w * (1 + r.normal(0, n, len(t))) - .01, w * (1 + r.normal(0, n, len(t))) + .03, np.full(len(t), 9.0), np.full(len(t), 9.0)])
    H, Q = mk(1e-4, 0), mk(2e-4, 0); T = np.column_stack([t + .1, w * (1 + r.normal(0, 2e-3, len(t))), np.full(len(t), 2.0), r.choice([-1, 1], len(t))]); a = go(T, H=H, Q=Q, edge=1e-4)
    H2, Q2, T2 = H.copy(), Q.copy(), T.copy(); c = 40.0
    for x in (H2, Q2): x[x[:, 0] > c, 1:3] *= 1.05
    T2[T2[:, 0] > c, 1] *= 0.9; b = go(T2, H=H2, Q=Q2, edge=1e-4); f = lambda z: [o for o in z["log"] if o[0] < c - 0.35]; assert len(f(a)) > 5 and f(a) == f(b)

def test_closing_at_market_is_charged():
    z = go([(30.0, 99.80, 5.0, -1)], mtake=4.5e-4, hfee=0.0); assert abs((z["mid"] - z["pnl"]) - 5 * (0.01 + 0.01 + 4.5e-4 * 100)) < 1e-9          # half of both spreads and the market fee
    z = go([(30.0, 99.80, 5.0, -1), (40.0, 100.20, 5.0, 1)], mtake=4.5e-4); assert z["fills"] == 2 and z["left"] < 1e-9 and abs(z["mid"] - z["pnl"]) < 1e-9      # nothing open, nothing to pay
def test_orders_sit_on_real_price_steps():
    z = go([(30.0, 99.80, 5.0, -1)], tick=0.05); assert abs(z["usd"] - 5 * 99.85) < 1e-9                                                          # 99.890 wanted, 99.85 is the step below
    z = go([(30.0, 100.30, 5.0, 1)], tick=0.05); assert abs(z["usd"] - 5 * 100.15) < 1e-9                                                         # 100.110 wanted, 100.15 is the step above
def test_at_our_price_only_if_nobody_was_there_in_the_last_second():
    T = [(30.5, 99.85, 5.0, -1)]; far = quotes(bid=99.80, ask=100.20); assert go(T, Q=far, tick=0.05)["fills"] == 1                                # our 99.85 stands alone in front of 99.80
    Q = quotes([(29.9, 99.85, 100.20, 50, 50), (30.4, 99.80, 100.20, 50, 50)], bid=99.80, ask=100.20); assert go(T, Q=Q, tick=0.05)["fills"] == 0  # others stood at 99.85 until 0.1 s before
    assert go([(30.5, 99.80, 5.0, -1)], Q=Q, tick=0.05)["fills"] == 1                                                                             # a trade through our price fills us anyway
def test_hedges_at_the_same_moment_share_the_size_shown():
    T = [(30.0, 99.80, 2.0, -1), (30.01, 99.80, 2.0, -1)]; H = quotes(size=3.0); a, b = go(T, H=H), go(T, H=H, deep=5e-4); assert a["fills"] == 2 and abs((a["mid"] - b["mid"]) - 1 * 99.99 * 5e-4) < 1e-9
def test_value_at_given_moments():
    z = go([(30.0, 99.80, 5.0, -1), (40.0, 100.20, 5.0, 1)], marks=[20.0, 35.0, 50.0]); a = 5 * (99.99 - BUY); assert z["marks"][0] == 0 and abs(z["marks"][1] - a) < 1e-9 and abs(z["marks"][2] - z["mid"]) < 1e-9
def test_time_correction_uses_only_the_past():
    import pandas as pd
    r = np.random.default_rng(5); s = pd.DataFrame(dict(venue=["BY"])); ex = np.sort(r.uniform(0, 600, 6000)); arr = np.maximum.accumulate(ex + 0.02 + np.interp(ex, [200, 210, 230, 260], [0, 2.0, 2.0, 0]) + r.uniform(0, .01, 6000))
    x = np.column_stack([arr, np.zeros(6000), (np.arange(6000) % 3 == 0).astype(float), np.ones(6000), np.ones(6000), np.ones(6000), ex * 1000]); a, b = x.copy(), x[x[:, 0] < 220].copy(); X.unqueue(a, s); X.unqueue(b, s)
    assert len(b) > 1000 and np.array_equal(a[:len(b), 0], b[:, 0]) and np.abs(a[:, 0] - ex).max() < 0.5                                         # same times with and without the future, and close to the truth

def test_waiting_in_line_is_taken_off_again():
    import pandas as pd
    s = pd.DataFrame(dict(venue=["BY", "LT"])); ex = np.arange(0, 100, 0.1); wait = np.where((ex > 50) & (ex < 60), 3.0, 0.0); arr = np.maximum.accumulate(ex + 0.02 + wait)
    by = np.column_stack([arr, np.zeros_like(ex), (np.arange(len(ex)) % 2).astype(float), np.full(len(ex), 1.0), np.full(len(ex), 1.0), np.full(len(ex), 1.0), np.where(np.arange(len(ex)) % 2 == 1, ex * 1000, 1.0)])
    lt = by.copy(); lt[:, 1] = 1; lt[:, 0] = ex + 0.05; x = np.concatenate([by, lt]); x = x[np.argsort(x[:, 0], kind="stable")]; b = X.unqueue(x, s)
    assert abs(b[0] - 20) < 1e-6 and abs(b[1] - 50) < 1e-6; z = x[x[:, 1] == 0]; e = np.abs(z[:, 0] - (ex + 0.02)); assert e[(ex > 50.2) & (ex < 60)].max() < 0.11 and e[ex > 64].max() < 1e-6 and (np.diff(z[:, 0]) >= 0).all()      # back to the normal 20 ms
    z = x[x[:, 1] == 1]; assert np.abs(z[:, 0] - (ex + 0.05)).max() < 1e-9                                                                                          # the other exchange is untouched

if __name__ == "__main__":
    n = bad = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            n += 1
            try: v(); print("pass", k)
            except AssertionError as e: bad += 1; print("FAIL", k, e)
    print(f"{n - bad} of {n} pass"); sys.exit(bad > 0)
