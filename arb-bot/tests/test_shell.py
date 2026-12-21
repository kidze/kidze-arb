"""The bot's shell without a network: a restart keeps the open positions and the emergency brake, a message the bot cannot handle is written down and not taken for a lost connection,
the report counts open positions and every request. (The trading rules themselves: test_engine.py.)"""
import contextlib, io, json, os, shutil, sys, tempfile
tmp = tempfile.mkdtemp(prefix="arb_shell_"); os.environ["BOT_DATA"] = tmp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import bot as B, engine as E
bad = 0


def check(name, ok):
    global bad; bad += not ok; print("pass" if ok else "FAIL", name)


def coin(name="AAA"):
    c = E.Coin(name, name + "USDT"); c.ph = c.pr = 100.0; c.ratio = 1.0; c.samples.extend([1.0] * 600); return c


try:
    b = B.Bot(); c = coin(); b.build([c]); e = b.e; e.paused = False; t = b.now() // 86400 * 86400 + 3600; e.follow(c, t); e.tick(t + 1)
    e.hl_trade(c, t + 10, 96, 30, -1); e.tick(t + 11); check("a position is written to disk the moment its size is known", len(json.loads((B.DATA / "open.json").read_text())["open"]) == 1); b.save()
    s = json.loads((B.DATA / "state.json").read_text()); check("the counters show it as open, worth what the last price gives", s["open"] == 1 and s["open_usd"] == 2000 and s["open_worth"] < -20 and s["moves"] == 4)
    # a restart with a coin list that no longer has the coin
    b2 = B.Bot(); b2.build([coin("BBB")]); e2 = b2.e; c2 = e2.coins.get("AAA")
    check("after a restart the position is back, also when its coin has left the list (no new orders there)", c2 is not None and c2.off and len(e2.open) == 1 and e2.open[0]["usd"] == 2000 and c2.ref == "AAAUSDT" and "AAAUSDT" in b2.by_ref)
    check("the counters carry on", b2.old["moves"] == 4)
    c2.ph = c2.pr = 100.0; c2.ratio = 1.0; e2.paused = False; now = b2.now(); c2.book = (now, [(99.9, 1e6)], [(100.1, 1e6)]); e2.tick(now); c2.book = (now + 1, [(99.9, 1e6)], [(100.1, 1e6)]); e2.tick(now + 1)
    rows = list(B.csv.DictReader(open(B.DATA / "fills.csv"))); n = 2000 / 97; want = n * (99.9 - 97) - n * (97 * 1.5e-4 + 99.9 * 4.5e-4)
    check(f"it is closed by the rules and written to fills.csv (${want:.2f})", len(rows) == 1 and abs(float(rows[0]["dollars"]) - want) < 1e-4 and rows[0]["coin"] == "AAA" and not json.loads((B.DATA / "open.json").read_text())["open"])
    check("a case file is kept for it", len(list((B.DATA / "cases").glob("*_AAA.json"))) == 1)
    # the emergency brake over a restart
    e2.stop_until = now + 1800; e2.results[99] = (now, -250.0); b2.save(); b3 = B.Bot(); b3.build([coin("BBB")]); check("the emergency brake is kept over a restart", abs(b3.e.stop_until - (now + 1800)) < 1e-6 and 99 in b3.e.results)
    # messages
    b3.e.paused = False; out = io.StringIO()
    with contextlib.redirect_stdout(out):
        for bad_msg in ({"channel": "trades", "data": [{"coin": "BBB"}]}, {"channel": "l2Book", "data": {"coin": "BBB"}}):
            try: b3.hl_message(bad_msg)
            except Exception: b3.error("HL", bad_msg)
    check("a message the bot cannot handle is written to errors.log with the reason", b3.errors == 2 and "KeyError" in (B.DATA / "errors.log").read_text() and "ERROR in a message" in out.getvalue())
    b3.errors = 50; stopped = False
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            try: b3.hl_message({"channel": "trades", "data": [{"coin": "BBB"}]})
            except Exception: b3.error("HL", {})
        except B.Broken: stopped = True
    check("after 50 of them the bot stops instead of carrying on blind", stopped)
    now = b3.now(); b3.hl_since = now - 1; b3.hl_message({"channel": "trades", "data": [{"coin": "BBB", "time": int(now * 1000), "px": "100.5", "sz": "2", "side": "B", "users": ["0xa", "0xb"]}]})
    b3.hl_message({"channel": "l2Book", "data": {"coin": "BBB", "time": int(now * 1000), "levels": [[{"px": "100.4", "sz": "3", "n": 1}], [{"px": "100.6", "sz": "4", "n": 2}]]}})
    cb = b3.e.coins["BBB"]; check("a trade and a picture of the book are read as Hyperliquid sends them", cb.ph == 100.5 and cb.book[1] == [(100.4, 3.0)] and cb.book[2] == [(100.6, 4.0)])
    b3.by_message({"topic": "publicTrade.BBBUSDT", "data": [{"p": "100.1", "T": 1}, {"p": "100.2", "T": 2}]}); check("of several Bybit trades in one message the last one counts", cb.pr == 100.2)
    # the report
    b3.e.moves, b3.e.cancels = 6000, 500; b3.save(); out = io.StringIO()
    with contextlib.redirect_stdout(out): B.report()
    r = out.getvalue(); s = json.loads((B.DATA / "state.json").read_text()); cost = max(0.0, s["moves"] + s["cancels"] - s["traded"]) * E.MOVE_COST
    check(f"the report charges every request beyond one per dollar traded (${cost:.2f})", f"requests ${cost:.2f}" in r and "taken away" in r and "trades 1, won 1" in r)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("failed:", bad); sys.exit(bool(bad))
