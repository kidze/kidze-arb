"""Hand-checked cases for the bot's engine, version 2: two orders a side, the band, refused orders, cash, the way out through the book (also without one, and for two
positions at once), brake, feed loss, a coin that leaves the list, a restart."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import engine as E
E.ORDERS, E.SIZE, E.CASH = ((0.03, 0.01, 0.005), (0.05, 0.01, 0.02)), 2000.0, 10000.0     # version 2's settings, which these cases were checked by hand for; version 3's own rules: test_live_rules.py
bad = 0


def check(name, ok):
    global bad; bad += not ok; print("pass" if ok else "FAIL", name)


def make(n=1):
    """n coins, both exchanges at 100, usual ratio 1; orders in force: buy 97 and 95, sell 103 and 105."""
    cs = [E.Coin(f"C{i}", f"C{i}") for i in range(n)]; rows = []; e = E.Engine(cs, lambda r, c: rows.append(r)); t = 1e9 // 86400 * 86400 + 3600
    for c in cs: c.ph = c.pr = 100.0; c.ratio = 1.0; c.samples.extend([1.0] * 600); e.follow(c, t)
    e.tick(t + 1)
    return e, cs, rows, t + 10


def book(c, t, bid=99.9, ask=100.1, size=1e6): c.book = (t, [(bid, size)], [(ask, size)])


def lose(e, c, t):
    """A buy at 97 for $2,000, then Bybit falls to 91 and the bot gets out there: about -$125."""
    e.hl_trade(c, t, 96, 30, -1); c.pr = 91.0; e.tick(t + 1); book(c, t + 1.5, bid=91.0, ask=91.2); e.tick(t + 1.5); book(c, t + 2.3, bid=91.0, ask=91.2); e.tick(t + 2.3)


eq = lambda a, b: a is not None and abs(a - b) < 1e-9
# ---- fills
e, (c,), rows, t = make(); check("orders in force after half a second: 97, 95, 103, 105", [c.side(d, k).price_at(t) for d in (1, -1) for k in (0, 1)] == [97.0, 95.0, 103.0, 105.0] and e.moves == 4)
e.hl_trade(c, t, 97.0, 5, -1); check("a trade exactly at the order price does not count", not e.open)
e.hl_trade(c, t, 96.0, 50, 1); check("a buyer cannot hit the buy order", not e.open)
e.hl_trade(c, t, 96.0, 10, -1); e.hl_trade(c, t + .5, 95.0, 2, -1); e.hl_trade(c, t + 1.5, 95.0, 99, -1); check("trades within one second add up, the order at 95 is not hit by a trade at 95", len(e.open) == 1 and e.open[0]["swept"] == 960 + 190)
e.tick(t + .9); check("size not known before one second", e.open[0]["stage"] == "filling"); e.tick(t + 1); p = e.open[0]; n = 1150 / 97; check("then: what was swept, at most $2,000", p["stage"] == "holding" and eq(p["usd"], 1150) and eq(p["coins"], n))
book(c, t + 2, bid=98.0); e.tick(t + 2); check("book still 2% below: wait", p["stage"] == "holding"); book(c, t + 3, size=5); e.tick(t + 3); check("book back but too thin for all: wait", p["stage"] == "holding")
book(c, t + 4); e.tick(t + 4); check("book is back: market order sent", p["stage"] == "leaving"); book(c, t + 4.5); e.tick(t + 4.6); check("not done before 0.74 s", not rows)
book(c, t + 5, bid=99.8, size=8); e.tick(t + 5); check("thin book: only a part", not rows and eq(p["left"], n - 8)); book(c, t + 5.5, bid=99.7); e.tick(t + 5.5); out = (8 * 99.8 + (n - 8) * 99.7) / n
want = n * (out - 97) - n * (97 * 1.5e-4 + out * 4.5e-4); check(f"closed with the right result (${want:.2f})", len(rows) == 1 and abs(rows[0]["dollars"] - want) < 1e-6 and rows[0]["order"] == .03 and not e.open)
e.hl_trade(c, t + 5.8, 100.0, 1, 1); e.follow(c, t + 6); e.tick(t + 7); s = c.side(1); check("a new order only after the position is closed, and after the order delay", s.price_at(t + 6.4) is None and eq(s.price_at(t + 6.5), 97))
e, (c,), rows, t = make(); e.hl_trade(c, t, 104.0, 30, 1); e.tick(t + 1); book(c, t + 1.5); e.tick(t + 1.5); book(c, t + 2.3); e.tick(t + 2.3); n = 2000 / 103
check("a sale at 103, bought back at 100.1: $55.14", len(rows) == 1 and abs(rows[0]["dollars"] - (n * (103 - 100.1) - n * (103 * 1.5e-4 + 100.1 * 4.5e-4))) < 1e-6 and abs(rows[0]["dollars"] - 55.14) < .01 and rows[0]["side"] == "sell")
e, (c,), rows, t = make(); e.ref_trade(c, t, 98.9); e.hl_trade(c, t + .3, 96.9, 2, -1); e.hl_trade(c, t + .4, 96.5, 5, -1); e.hl_trade(c, t + .7, 96.2, 30, -1); e.tick(t + 1.3)
check("a move was on its way when the order was hit: after it lands (95.93) a trade at 96.2 adds nothing more", len(e.open) == 1 and eq(e.open[0]["usd"], 96.9 * 2 + 96.5 * 5) and eq(e.open[0]["price"], 97))
# ---- the band: the nearer order may come 1% closer or drift 0.5% farther, the deeper one 1% closer or 2% farther
e, (c,), rows, t = make(); e.ref_trade(c, t, 99.2); e.tick(t + 1); check("fair price 99.2: only the sell order at 103 (3.83% away) is moved", e.moves == 5 and eq(c.side(-1).price_at(t + .4), 103) and eq(c.side(-1).price_at(t + .5), 99.2 * 1.03) and eq(c.side(1).price_at(t + 1), 97))
e.ref_trade(c, t + 1, 98.9); e.tick(t + 2); check("fair price 98.9: the buy orders at 97 (1.92%) and 95 (3.94%) are moved, the sell orders stay", e.moves == 7 and eq(c.side(1).price_at(t + 1.5), 98.9 * .97) and eq(c.side(1, 1).price_at(t + 1.5), 98.9 * .95) and eq(c.side(-1, 1).price_at(t + 1.5), 105))
# ---- post-only: an order that would trade at once is refused
e, (c,), rows, t = make(); e.ref_trade(c, t, 104.0); e.tick(t + .6)
check("Bybit jumps to 104, Hyperliquid still at 100: the new buy order at 100.88 is refused and the old one is gone", e.refusals == 1 and c.side(1).price_at(t + .6) is None and c.side(1).want is None and eq(c.side(1, 1).price_at(t + .6), 98.8) and eq(c.side(-1).price_at(t + .6), 107.12))
m = e.moves; e.tick(t + 1); e.tick(t + 2); check("not tried again while the fair price is the same", e.moves == m); e.ref_trade(c, t + 2, 104.1); e.tick(t + 2.6); check("tried again when it changes, refused again", e.moves == m + 1 and e.refusals == 2)
e.hl_trade(c, t + 3, 104.0, 1, 1); e.ref_trade(c, t + 3.1, 104.2); e.tick(t + 4); check("Hyperliquid has followed: the order stands", eq(c.side(1).price_at(t + 3.6), 104.2 * .97) and e.refusals == 2 and not e.open)
# ---- two orders on one side
e, (c,), rows, t = make(); e.hl_trade(c, t, 96.0, 10, -1); e.hl_trade(c, t + .2, 94.0, 30, -1); e.tick(t + 1); e.tick(t + 1.2); u = sorted((p["s"].x, p["usd"]) for p in e.open)
check("one sweep through both: the nearer order gets $2,000, the deeper one what is left of $2,820", len(u) == 2 and u[0] == (.03, 2000.0) and u[1][0] == .05 and eq(u[1][1], 820))
e, (c,), rows, t = make(); e.hl_trade(c, t, 94.0, 15, -1); e.tick(t + 1); check("a sweep of $1,410 through both: all of it goes to the nearer order", len(e.open) == 1 and eq(e.open[0]["usd"], 1410) and c.side(1, 1).pos is None)
e, (c,), rows, t = make(); c.ph = 97.5; c.pr = 101.0; e.follow(c, t); e.tick(t + .5); e.hl_trade(c, t + 1, 94.0, 30, -1); e.tick(t + 2)
check("the nearer order is away (refused) when the sweep comes: the deeper one gets its full $2,000", len(e.open) == 1 and e.open[0]["s"].x == .05 and eq(e.open[0]["usd"], 2000) and eq(e.open[0]["price"], 95))
# ---- cash at leverage 1
e, cs, rows, t = make(7); [e.hl_trade(c, t, 96, q, -1) for c, q in zip(cs, (30, 30, 30, 30, 12, 30, 8))]; e.tick(t + 1)
check("$10,000 carries 4 x $2,000 + $1,152, not a further $2,000, but a later $768", [c.side(1).pos is not None for c in cs] == [True] * 5 + [False, True] and e.no_cash == 1 and eq(sum(p["usd"] for p in e.open), 9920))
# ---- emergency brake
e, cs, rows, t = make(6); stops = []; e.on_brake = lambda u, x: stops.append((u, x)); lose(e, cs[0], t); check("first loss of about $125: no brake", not stops and abs(rows[0]["dollars"] + 124.86) < .01)
lose(e, cs[1], t + 3); check("second: no orders for an hour", len(stops) == 1 and eq(stops[0][0], t + 5.3 + 3600) and stops[0][1] < -200); c = cs[5]; e.hl_trade(c, t + 7, 90, 30, -1); check("no order left on the other coins", c.side(1).pos is None)
e.hl_trade(c, t + 8, 100, 1, 1); e.follow(c, t + 100); check("none set during the hour", c.side(1).want is None); t2 = t + 5.3 + 3601; e.follow(c, t2); check("set again after it", c.side(1).want is not None)
e.tick(t2); e.tick(t2 + 1); tb = t2 + 5
for c in cs[2:5]: e.hl_trade(c, tb, 96, 30, -1); c.pr = 91.0
e.tick(tb + 1); check("three positions open at once", len(e.open) == 3)
for k, c in enumerate(cs[2:5]): book(c, tb + 2 + k, bid=91.0, ask=91.2); e.tick(tb + 2 + k); book(c, tb + 2.8 + k, bid=91.0, ask=91.2); e.tick(tb + 2.8 + k)
check("third loss: nothing; fourth: an hour; fifth, during that hour: more than $500 in the day, no orders until midnight", len(rows) == 5 and len(stops) == 3 and eq(stops[1][0], tb + 3.8 + 3600) and e.stop_until % 86400 == 0 and e.stop_until > tb + 7200)
# ---- feeds and prices that have come apart
e, (c,), rows, t = make(); e.pull(t); e.hl_trade(c, t + .4, 90, 10, -1); check("feed lost: the orders still count for half a second", len(e.open) == 2)
e, (c,), rows, t = make(); e.pull(t); e.hl_trade(c, t + 1, 90, 10, -1); check("then they are gone", not e.open); e.hl_trade(c, t + 1.5, 100, 1, 1); e.resume(); e.follow(c, t + 2); e.tick(t + 3); e.hl_trade(c, t + 3.5, 96, 10, -1); check("and come back", len(e.open) == 1)
e, (c,), rows, t = make(); c.ratio = 1.03; e.follow(c, t); e.hl_trade(c, t + .4, 90, 10, -1); check("prices 3% apart: the old orders still count for half a second", len(e.open) == 2); e, (c,), rows, t = make(); c.ratio = 1.03; e.follow(c, t); e.hl_trade(c, t + .6, 90, 10, -1); check("then the coin has no orders", not e.open)
e.hl_trade(c, t + 1, 100.5, 1, 1); c.ratio = 1.01; e.follow(c, t + 5); e.tick(t + 6); e.hl_trade(c, t + 6.5, 90, 10, -1); check("1% apart: orders are back around the new fair price", len(e.open) == 2 and eq(e.open[0]["price"], 100 * 1.01 * .97) and eq(e.open[1]["price"], 100 * 1.01 * .95))
e, (c,), rows, t = make(); c.par = c.ratio = .001; c.ph = .1; e.follow(c, t); check("a coin quoted in thousands is not apart", abs(c.side(1).want - .097) < 1e-12)
# ---- a position that does not come back
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); book(c, t + 2, bid=90.0); e.tick(t + 2); check("book 10% below the fair price: wait", e.open[0]["stage"] == "holding")
book(c, t + 86401, bid=90.0); e.tick(t + 86401); book(c, t + 86402, bid=90.0); e.tick(t + 86402); n = 2000 / 97; check("after a day: out at the market", len(rows) == 1 and abs(rows[0]["dollars"] - (n * (90 - 97) - n * (97 * 1.5e-4 + 90 * 4.5e-4))) < 1e-6)
# ---- no picture of the order book
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); book(c, t + 2); e.tick(t + 8); check("a picture of the book that is 6 s old is not used", e.open[0]["stage"] == "holding"); book(c, t + 8.5); e.tick(t + 8.6); check("a fresh one is", e.open[0]["stage"] == "leaving")
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); e.tick(t + 3600); check("no book at all: the position waits", len(e.open) == 1 and e.open[0]["stage"] == "holding"); e.tick(t + 86401); check("after a day it is given up even without a book", e.open[0]["stage"] == "leaving" and not rows)
e.tick(t + 86401 + 30); check("half a minute for a picture to come", not rows); e.tick(t + 86401 + 61); n = 2000 / 97; out = 96 * .99
check("then booked at the last trade, 1% worse", len(rows) == 1 and abs(rows[0]["dollars"] - (n * (out - 97) - n * (97 * 1.5e-4 + out * 4.5e-4))) < 1e-6 and not e.open)
# ---- two positions of one coin leave through the same picture of the book: the depth is not used twice
e, (c,), rows, t = make(); e.hl_trade(c, t, 96.0, 10, -1); e.hl_trade(c, t + .2, 94.0, 30, -1); e.tick(t + 1); e.tick(t + 1.2); deep = [(99.9, 15.0), (99.6, 100.0)]; c.book = (t + 2, deep, [(100.1, 1e6)]); e.tick(t + 2)
check("both see the book back (the second one counts what the first will take)", [p["stage"] for p in e.open] == ["leaving", "leaving"]); c.book = (t + 2.8, deep, [(100.1, 1e6)]); e.tick(t + 2.8); nA, r = 2000 / 97, {x["order"]: x for x in rows}
check("the nearer one takes the best 15 coins and some of the next level, the deeper one only the next level", len(rows) == 2 and eq(r[.03]["out"], (15 * 99.9 + (nA - 15) * 99.6) / nA) and eq(r[.05]["out"], 99.6))
# ---- requests that take orders away are counted
e, (c,), rows, t = make(); check("nothing taken away yet", e.cancels == 0); e.hl_trade(c, t, 96, 10, -1); e.tick(t + 1); check("hit for $960 of $2,000: the rest of the order is taken away (one request)", e.cancels == 1)
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); check("hit in full: nothing to take away", e.cancels == 0); e, (c,), rows, t = make(); e.pull(t); check("feed lost: four orders taken away", e.cancels == 4)
e, (c,), rows, t = make(); c.ph = 97.5; c.pr = 101.0; e.follow(c, t); e.tick(t + .5); check("a moved order that is refused: the old one is taken away with one more request", e.refusals == 1 and e.cancels == 1 and c.side(1).price_at(t + .6) is None)
# ---- a coin that has left the list
e, (c,), rows, t = make(); c.off = True; e.follow(c, t); e.tick(t + .6); e.hl_trade(c, t + 1, 90, 10, -1); check("no orders for a coin that has left the list", not e.open and all(x.want is None for x in c.sides))
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); c.off = True; book(c, t + 2); e.tick(t + 2); book(c, t + 3); e.tick(t + 3); check("but its open position is still closed by the rules", len(rows) == 1 and not e.open)
# ---- a restart
import json
e, (c,), rows, t = make(); e.hl_trade(c, t, 96, 30, -1); e.tick(t + 1); c.ph = 96.0; n = 2000 / 97; m = e.marks()
check("an open position is worth what the last trade price gives, after the fee out", len(m) == 1 and abs(m[0][1] - (n * (96 - 97) - n * (97 * 1.5e-4 + 96 * 4.5e-4))) < 1e-9)
saved = json.loads(json.dumps(e.snapshot())); c2 = E.Coin("C0", "C0"); rows2 = []; e2 = E.Engine([c2], lambda r, _: rows2.append(r)); e2.restore(saved, t + 50); c2.ph = c2.pr = 100.0; c2.ratio = 1.0
check("after a restart the position is there again", len(e2.open) == 1 and e2.open[0]["stage"] == "holding" and eq(e2.open[0]["usd"], 2000) and c2.side(1).pos is e2.open[0] and e2.count == e.count)
e2.follow(c2, t + 50); check("its order is not placed a second time, the other three are", c2.side(1).want is None and sum(x.want is not None for x in c2.sides) == 3)
book(c2, t + 51); e2.tick(t + 51); book(c2, t + 52); e2.tick(t + 52); check("and it is closed by the same rules, with the price and time of the original fill", len(rows2) == 1 and rows2[0]["filled"] == t and abs(rows2[0]["dollars"] - (n * (99.9 - 97) - n * (97 * 1.5e-4 + 99.9 * 4.5e-4))) < 1e-6)
e, cs, rows, t = make(3); lose(e, cs[0], t); lose(e, cs[1], t + 3); saved = json.loads(json.dumps(e.snapshot())); c2 = E.Coin("C2", "C2"); e2 = E.Engine([c2]); e2.restore(saved, t + 60); c2.ph = c2.pr = 100.0; c2.ratio = 1.0; e2.follow(c2, t + 60)
check("the emergency brake survives a restart", eq(e2.stop_until, e.stop_until) and len(e2.results) == 2 and all(x.want is None for x in c2.sides)); e2.follow(c2, e.stop_until + 1); check("and ends when it would have ended", all(x.want is not None for x in c2.sides))
print("failed:", bad); sys.exit(bool(bad))
