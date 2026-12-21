"""Far-order bot on PAPER, version 3: live prices, fake money, the exchange's own rules. It has no keys and cannot send an order.
One wallet on Hyperliquid, one waiting order a side on every coin, 3% from the fair price; Bybit is only read. The rules are in engine.py and SPEC-wide-orders.md ("Version 3").
usage: bot.py run [hours]     runs until it is stopped (or for that many hours); started again, it carries on with the same book: open positions, emergency brake and counters included
       bot.py report          the results so far
Files, all in the book's folder (arb-bot/book, or the folder named in BOT_DATA):
  fills.csv        one line per finished trade            state.json     the counters and the account
  open.json        open positions and what the brake counts, written at every change
  resting.json     the orders that would be on the exchange, written once a minute: after a crash or a power cut the next start checks what happened to them
  errors.log       every message the bot could not handle, with the reason
  cases/           for each trade: all trades around it with the accounts (public on Hyperliquid) and every picture of the order book until it was closed
  engine.json, books/ARB3/summary.json     the status the kidze-td dashboard shows (same file layout as the desk's books)
  bot.lock         held while the bot runs: a second copy stops at once"""
import asyncio, collections, csv, json, os, pathlib, statistics, sys, time, traceback
import aiohttp, websockets
import engine as E

DATA = pathlib.Path(os.environ.get("BOT_DATA") or pathlib.Path(__file__).resolve().parent.parent / "book")
BOOK = "ARB3"                                           # the book's name on the dashboard. New rules or a new account = a new name; this book's files stay
MIN_VOLUME = 2e5                                        # dollars a coin must have traded on Hyperliquid in the last 24 hours
HL, HL_WS, BY, BY_WS = "https://api.hyperliquid.xyz/info", "wss://api.hyperliquid.xyz/ws", "https://api.bybit.com/v5/market", "wss://stream.bybit.com/v5/public/linear"
RENEW, TIMER, TRIGGERS = 150.0, 300.0, 10              # the exchange's cancel-all timer: a real bot sets it five minutes ahead and renews it every 150 seconds; the exchange fires it at most 10 times a day
PLACE = 0.3                                             # seconds the exchange needs to put an order on its book once the request has arrived (its documentation: about 0.38 s from a nearby computer, all in)
STOP = 0.35                                             # the account 35% under its highest value: the book is closed for good
FREE = 10000                                            # requests a new address gets for nothing; beyond that one per dollar traded, the rest costs E.MOVE_COST each
FIELDS = ["filled", "closed", "coin", "side", "order", "usd", "swept", "price", "fair", "out", "seconds", "dollars", "percent", "fund", "blind"]
COUNTS = ["moves", "refused", "cancels", "no_cash", "margin_no", "too_small", "traded", "triggers"]       # what the engine counts, carried over a restart
utc = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
say = lambda *a: print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


class Broken(Exception):
    """Too many messages the bot could not handle: stop, do not carry on blind."""


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, path)


def read(path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def only_one():
    """A second copy of the bot on the same book would count everything twice: the first one holds a lock on bot.lock."""
    DATA.mkdir(parents=True, exist_ok=True)
    f = open(DATA / "bot.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"another copy of the bot already runs on {DATA}")
    return f


class Bot:
    def __init__(self):
        (DATA / "cases").mkdir(parents=True, exist_ok=True)
        (DATA / "books" / BOOK).mkdir(parents=True, exist_ok=True)
        self.old = dict({k: 0 for k in COUNTS}, traded=0.0, brakes=0, hours=0.0, down=0.0, errors=0, renewals=0, setup=0, blind=0, busiest=0, fees=0.0, trades=0, won=0,
                        peak=E.ACCOUNT, worst=0.0, opened=None, halted=None, day=None, day_triggers=0)
        self.old.update({k: v for k, v in (read(DATA / "state.json") or {}).items() if k in self.old})
        self.began, self.down, self.late, self.who, self.books, self.brakes, self.errors = time.time(), 0.0, [], {}, {}, 0, 0
        self.offset, self.seen = 0.0, {"HL": 0.0, "BY": 0.0}
        self.sockets, self.asked, self.silent = {}, {}, {}          # the two connections; when a coin's order book was last asked for; how often it had to be asked again
        self.state, self.stopped, self.fired = "start", time.time(), False       # start / on / checking / cancelled (the bot took its orders away) / cut (it cannot reach the exchange)
        self.dead_at, self.trips, self.renewals, self.setup, self.blind = 0.0, collections.deque(maxlen=60), 0, 0, 0     # when the exchange's timer fires; round trips to the exchange, seconds
        self.fresh, self.gap, self.tids, self.last_t, self.holes = set(), False, {}, {}, []      # coins whose next trades message repeats old trades; a connection was lost before; trade ids seen; last trade time per coin
        self.minute, self.busiest, self.fees, self.trades, self.won = [0, 0], 0, 0.0, 0, 0       # requests in the running minute
        self.good = time.time()                                                                    # last moment both price feeds were alive

    def now(self):
        return time.time() + self.offset

    # ---- the account
    def total(self, k):
        e = self.e
        return self.old[k] + {"moves": e.moves, "refused": e.refusals, "cancels": e.cancels, "no_cash": e.no_cash, "margin_no": e.margin_no, "too_small": e.too_small, "traded": e.traded, "triggers": e.timer_fired,
                              "brakes": self.brakes, "errors": self.errors, "renewals": self.renewals, "setup": self.setup, "blind": self.blind, "fees": self.fees, "trades": self.trades, "won": self.won}[k]

    def requests(self):
        """Every request a real bot would send: orders placed, moved or taken away, the timer's renewals, and one leverage setting per coin."""
        return self.total("moves") + self.total("cancels") + self.total("renewals") + self.total("setup")

    def cost(self):
        return max(0.0, self.requests() - FREE - self.total("traded")) * E.MOVE_COST

    # ---- start: which coins, and how wrong is this computer's clock
    async def clock(self, http):
        best = None
        for _ in range(7):
            a = time.time()
            async with http.get(f"{BY}/time") as r:
                d = await r.json()
            b = time.time()
            if best is None or b - a < best[0]:
                best = (b - a, int(d["result"]["timeNano"]) / 1e9 - (a + b) / 2)
        self.offset = best[1]

    async def coins(self, http):
        async with http.post(HL, json={"type": "metaAndAssetCtxs"}) as r:
            meta, ctx = await r.json()
        async with http.get(f"{BY}/tickers?category=linear") as r:
            last = {x["symbol"]: float(x["lastPrice"]) for x in (await r.json())["result"]["list"] if x["lastPrice"]}
        out, none = [], []
        for u, c in zip(meta["universe"], ctx):
            if u.get("isDelisted") or u.get("onlyIsolated") or u.get("marginMode") or float(c["dayNtlVlm"]) < MIN_VOLUME or not c.get("midPx"):
                continue                                                            # a coin that allows no shared margin is left out: the margin rule here is the shared one
            name = u["name"]
            base, unit = (name[1:], 1000) if name[:1] == "k" and name[1:].isupper() else (name, 1)
            for sym, f in ((base, 1), ("1000" + base, 1000), (base + "1000", 1000), ("10000" + base, 10000), ("1000000" + base, 1000000), ({"PUMP": "PUMPFUN"}.get(base, base), 1)):
                p = last.get(sym + "USDT")
                if p and abs(p / f * unit / float(c["midPx"]) - 1) < 0.05:          # the same name can be another coin: prices must agree
                    k = E.Coin(name, sym + "USDT", unit / f)
                    k.dec, k.lev = int(u["szDecimals"]), min(E.LEVERAGE, int(u["maxLeverage"]))
                    out.append(k)
                    break
            else:
                none.append(name)
        return out, none

    # ---- what the engine reports
    def closed(self, row, c):
        new = not (DATA / "fills.csv").exists()
        pos = self.leaving.pop((c.name, row["filled"]), {})
        row = dict(row, fund=pos.get("fund", 0.0), blind=int(bool(pos.get("blind"))))
        with open(DATA / "fills.csv", "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow({k: (f"{v:.6f}" if k in ("filled", "closed") else f"{v:.8g}") if isinstance(v, float) else v for k, v in row.items()})
        (DATA / "cases" / f"{int(row['filled'])}_{c.name}.json").write_text(json.dumps(dict(row=row, hyperliquid=list(self.who.get(c.name, ())), bybit=list(c.ref_tape), books=list(self.books.get(c.name, ())))))
        self.trades += 1
        self.won += row["dollars"] > 0
        self.fees += row["usd"] * E.FEE_MAKER + row["usd"] / row["price"] * row["out"] * E.FEE_TAKER
        say(f"{row['side']} {c.name}: ${row['usd']:,.2f} at {row['price']:.6g} ({(row['price'] / row['fair'] - 1) * 100:+.1f}% from fair), out after {row['seconds']:.0f} s, result ${row['dollars']:+.2f} ({row['percent']:+.2f}%)"
            + (" | found afterwards: hit while the bot could not see the trades" if row["blind"] else ""))

    def braked(self, until, lost):
        self.brakes += 1
        say(f"EMERGENCY BRAKE: ${lost:,.0f}, no orders until {time.strftime('%H:%M', time.localtime(until - self.offset))}")

    def changed(self):
        for o in self.e.open:
            if "usd" in o:
                self.leaving[(o["c"].name, o["t"])] = o                             # kept so that the fill's line can say what funding it paid and whether it was found afterwards
        write(DATA / "open.json", self.e.snapshot())

    def send(self, name, msg):
        ws = self.sockets.get(name)
        if ws is not None:
            async def go():
                try:
                    await ws.send(json.dumps(msg))
                except Exception:
                    pass                                                            # the connection is being rebuilt; everything is asked for again there
            asyncio.ensure_future(go())

    def book_wish(self, c, on):
        self.asked[c.name] = time.time()
        self.send("HL", {"method": "subscribe" if on else "unsubscribe", "subscription": {"type": "l2Book", "coin": c.name, "fast": True}})    # without "fast" a picture comes only every 18 seconds

    def error(self, name, d):
        """A message the bot could not handle. Written down with the reason; the bot carries on, but not blind for ever."""
        self.errors += 1
        with open(DATA / "errors.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {name}\n{traceback.format_exc()}{json.dumps(d)[:2000]}\n\n")
        if self.errors <= 5:
            say(f"ERROR in a message from {name}: {traceback.format_exc().strip().splitlines()[-1][:160]} (details in errors.log)")
        if self.errors > 50:
            raise Broken(f"{self.errors} messages could not be handled, see {DATA / 'errors.log'}")

    def book_off(self, c):
        if not any(p["c"] is c for p in self.e.open):                               # two orders of one coin can be open at the same time: the book is needed until the last one is closed
            c.book = None
            self.book_wish(c, False)

    # ---- messages
    def hl_message(self, d):
        ch, x = d.get("channel"), d.get("data")
        if ch == "trades":
            c = self.e.coins.get(x[0]["coin"]) if x else None
            if c is None:
                return
            repeat = c.name in self.fresh                                           # on connecting Hyperliquid first repeats the last 30 trades of the coin
            self.fresh.discard(c.name)
            ids = self.tids.setdefault(c.name, collections.deque(maxlen=400))
            known, since = set(ids), self.last_t.get(c.name, self.t0)
            if repeat:
                x = sorted(x, key=lambda z: (z["time"], z["tid"]))
                if self.gap and len(x) >= 30 and x[0]["time"] / 1000 > since:       # more trades than the repeat holds: what lies between is looked up in the minute candles
                    self.holes.append((c.name, since, x[0]["time"] / 1000, None))
            for z in x:
                t = z["time"] / 1000
                if z["tid"] in known or (repeat and t < since):
                    c.ph = c.ph or float(z["px"])
                    continue
                ids.append(z["tid"])
                if not repeat:
                    self.late.append(self.now() - t)
                self.who.setdefault(c.name, collections.deque(maxlen=600)).append((t, float(z["px"]), float(z["sz"]), z["side"], *z.get("users", ())))
                n = self.e.count
                self.e.hl_trade(c, t, float(z["px"]), float(z["sz"]), 1 if z["side"] == "B" else -1)
                if repeat and self.e.count > n:                                     # an order was hit while the connection was down: the bot learns it only now
                    self.e.open[-1]["blind"] = True
                    self.blind += 1
                self.last_t[c.name] = max(since, t)
        elif ch == "bbo":
            c = self.e.coins.get(x["coin"])
            if c:
                b, a = x["bbo"]
                c.bid, c.ask = (float(b["px"]) if b else None), (float(a["px"]) if a else None)
        elif ch == "l2Book":
            c = self.e.coins.get(x["coin"])
            if c:
                c.book = (self.now(), *([(float(l["px"]), float(l["sz"])) for l in side] for side in x["levels"]))
                self.books.setdefault(c.name, collections.deque(maxlen=400)).append((x["time"] / 1000, *c.book))
        elif ch == "error" and self.errors < 5:
            self.errors += 1
            say("Hyperliquid answered with an error:", str(x)[:200])

    def by_message(self, d):
        t = d.get("topic", "")
        if t.startswith("publicTrade."):
            for c in self.by_ref.get(t[12:], ()):
                self.e.ref_trade(c, self.now(), float(d["data"][-1]["p"]))

    def subs(self, name):
        """What to ask an exchange for, from the coin list as it is now."""
        if name == "HL":
            return [{"method": "subscribe", "subscription": {"type": k, "coin": c}} for c in self.e.coins for k in ("trades", "bbo")]
        refs = sorted(self.by_ref)
        return [{"op": "subscribe", "args": [f"publicTrade.{s}" for s in refs[i:i + 10]]} for i in range(0, len(refs), 10)]

    async def feed(self, name, url, take, ping):
        while True:
            try:
                async with websockets.connect(url, open_timeout=20, max_size=2**24, ping_interval=20) as ws:
                    self.sockets[name] = ws
                    if name == "HL":
                        self.fresh = set(self.e.coins)
                        for c in self.e.coins.values():
                            c.bid = c.ask = None                                    # the best bid and ask of before the break are not to be trusted
                    for s in self.subs(name):
                        await ws.send(json.dumps(s))
                        await asyncio.sleep(0.03)
                    if name == "HL":
                        for c in {p["c"] for p in self.e.open}:
                            self.book_wish(c, True)
                    last = time.time()
                    while True:
                        d = json.loads(await asyncio.wait_for(ws.recv(), 30))
                        self.seen[name] = time.time()
                        try:
                            take(d)
                        except Exception:
                            self.error(name, d)                                     # a programming error or an unexpected message is not a lost connection
                        if time.time() - last > 20:
                            await ws.send(json.dumps(ping))
                            last = time.time()
            except (asyncio.CancelledError, Broken):
                raise
            except Exception as e:
                say(name, "connection lost:", repr(e)[:120])
                self.seen[name], self.sockets[name] = 0.0, None
                if name == "HL":
                    self.gap = True
                await asyncio.sleep(2)

    # ---- the connection to the exchange: can the bot cancel, and when does the exchange's own timer fire
    async def reach(self, http, limit):
        """One small real request to Hyperliquid. Seconds it took there and back, or None if no answer came in time."""
        a = time.time()
        try:
            async with http.post(HL, json={"type": "exchangeStatus"}, timeout=aiohttp.ClientTimeout(total=limit)) as r:
                await r.json()
                return time.time() - a if r.status == 200 else None
        except Exception:
            return None

    async def renew(self, http):
        """Once a minute a real bot renews the exchange's cancel-all timer. Here a small real request stands for it: if it gets through, the timer is two minutes ahead again."""
        while True:
            rt = await self.reach(http, 3.0)
            if rt is not None and self.state != "start":
                self.trips.append(rt)
                if not self.e.dead and self.day_triggers < TRIGGERS:
                    self.dead_at, self.renewals = self.now() + TIMER, self.renewals + 1
                    self.rest()
                slow = sorted(self.trips)[int(len(self.trips) * 0.9)] + PLACE
                E.T_ORDER = max(0.5, round(slow, 2))                                # a slow line makes the paper orders slow too: never faster than planned
            await asyncio.sleep(RENEW)

    def rest(self):
        """The orders as they would stand on the exchange now, for the next start."""
        write(DATA / "resting.json", dict(t=self.now(), dead=self.dead_at, orders=[[c.name, s.d, s.x, s.live[-1][1], c.ratio] for c in self.e.coins.values() for s in c.sides if s.pos is None and s.live and s.live[-1][1] is not None]))

    async def lost(self, http):
        """A price feed has been silent for three seconds."""
        can = await self.reach(http, 1.5)
        t = time.time()
        if all(t - s < 3 for s in self.seen.values()):
            self.state = "on"                                                       # only a hiccup: the orders were never touched
            return self.e.resume()
        if can is not None:
            self.e.pull(self.now())
            self.state = "cancelled"
            say("a price feed is silent: orders taken away")
        else:
            self.state, self.fired = "cut", False
            say(f"this computer cannot reach Hyperliquid: the orders stay there until the exchange's timer takes them away at {time.strftime('%H:%M:%S', time.localtime(self.dead_at - self.offset))}")

    def fire(self, when):
        """The exchange's timer has taken all orders away (no request of the bot's)."""
        self.e.pull(self.now(), at=when)
        self.fired, self.day_triggers = True, self.day_triggers + 1
        say(f"the exchange's timer took the orders away ({self.day_triggers} of {TRIGGERS} times allowed today)")
        if self.day_triggers >= TRIGGERS:
            self.e.stop_until = max(self.e.stop_until, (self.now() // 86400 + 1) * 86400)
            say("the exchange fires its timer no more today: no orders until midnight UTC")

    async def beat(self, http):
        """Ten times a second: watch the feeds, let the engine work."""
        while True:
            t = time.time()
            ok = all(t - s < 3 for s in self.seen.values())
            if ok:
                self.good = t
            if not ok and self.state == "on":
                self.state, self.stopped, self.e.paused = "checking", t, True       # no order is moved on prices that may be old; whether the orders can be taken away is found out next
                asyncio.ensure_future(self.lost(http))
            elif self.state == "cut" and not self.fired and self.now() >= self.dead_at:
                self.fire(self.dead_at)
            elif ok and self.state in ("start", "cancelled", "cut"):
                if self.state != "start":
                    self.down += t - self.stopped
                    say("both feeds are back" + (": the orders were still there" if self.state == "cut" and not self.fired else ""))
                self.state = "on"
                self.e.resume()
            if ok and self.state == "on":
                now = self.now()
                n = self.e.moves + self.e.cancels
                self.e.tick(now)
                k = int(t // 60)
                self.minute = [k, 0] if k != self.minute[0] else self.minute
                self.minute[1] += self.e.moves + self.e.cancels - n
                self.busiest = max(self.busiest, self.minute[1])
                for c in {p["c"] for p in self.e.open}:                              # a position is open and no fresh picture of its order book comes: ask for it again
                    if (c.book is None or now - c.book[0] > E.STALE) and t - self.asked.get(c.name, 0) > 10:
                        self.book_wish(c, False)
                        self.book_wish(c, True)
                        self.silent[c.name] = self.silent.get(c.name, 0) + 1
                        if self.silent[c.name] % 6 == 1:
                            say(f"no fresh order book for {c.name} while a position is open: asked for it again ({self.silent[c.name]} times so far)")
            await asyncio.sleep(0.1)

    async def gaps(self, http):
        """After a lost connection or a restart: the stretch the bot did not see is looked up in Hyperliquid's one-minute candles. An order a candle went through counts as hit, in full
        (the candle does not say how much traded there). At most 40 look-ups a minute: the exchange limits them."""
        while True:
            await asyncio.sleep(1.5)
            if not self.holes:
                continue
            name, a, b, orders = self.holes.pop(0)
            c = self.e.coins.get(name)
            if c is None or b <= a:
                continue
            b = min(b, a + TIMER + RENEW)                                           # the exchange's timer had taken the orders away by then at the latest
            sides = [(s, s.price_at(a), None) for s in c.sides] if orders is None else [(s, p, r) for d, x, p, r in orders for s in c.sides if s.d == d and abs(s.x - x) < 1e-9]
            sides = [(s, p, r) for s, p, r in sides if p is not None and s.pos is None]
            if not sides:
                continue
            try:
                async with http.post(HL, json={"type": "candleSnapshot", "req": {"coin": name, "interval": "1m", "startTime": int(a // 60) * 60000, "endTime": int(b * 1000)}}) as r:
                    k = await r.json()
                lo, hi = min(float(z["l"]) for z in k), max(float(z["h"]) for z in k)
            except Exception as e:
                say(f"could not look up what {name} did while the bot was away ({repr(e)[:80]}): counted as not hit")
                continue
            for s, p, r in sides:
                if s.pos is None and (lo < p if s.d > 0 else hi > p) and (r or c.ratio):
                    self.e.hit(c, s, a, p, r)
                    self.blind += 1
                    say(f"{name}: the {'buy' if s.d > 0 else 'sell'} order at {p:.6g} was hit while the bot was away (the minute candles went to {lo if s.d > 0 else hi:.6g}): counted in full")

    async def hourly(self, http):
        """Funding at every full hour for positions that are open then; every five minutes the coins in which the exchange lets no new position be opened."""
        hour = int(self.now() // 3600)
        while True:
            await asyncio.sleep(300 - self.now() % 300 + 5)
            try:
                async with http.post(HL, json={"type": "perpsAtOpenInterestCap"}) as r:
                    cap = set(await r.json())
                for c in self.e.coins.values():
                    c.capped = c.name in cap
                if int(self.now() // 3600) != hour:
                    hour = int(self.now() // 3600)
                    if any("usd" in o for o in self.e.open):
                        async with http.post(HL, json={"type": "metaAndAssetCtxs"}) as r:
                            meta, ctx = await r.json()
                        self.e.fund({u["name"]: float(x["funding"]) for u, x in zip(meta["universe"], ctx) if x.get("funding")})
                        self.changed()
            except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError, TypeError) as e:
                say("could not read the capped coins or the funding, carrying on:", repr(e)[:120])

    # ---- writing things down
    def account(self):
        eq = self.e.equity()
        self.old["peak"] = max(self.old["peak"], eq)
        self.old["worst"] = min(self.old["worst"], eq / self.old["peak"] - 1)
        if not self.e.dead and eq <= self.old["peak"] * (1 - STOP):
            self.e.halt(self.now())
            self.old["halted"] = utc(time.time())
            say(f"THE BOOK IS CLOSED FOR GOOD: the account (${eq:,.2f}) is {STOP:.0%} under its highest value (${self.old['peak']:,.2f}). No orders any more; open positions are closed at market.")
        return eq

    def save(self):
        eq, marks = self.account(), self.e.marks()
        s = dict({k: self.total(k) for k in COUNTS + ["brakes", "errors", "renewals", "setup", "blind", "fees", "trades", "won"]}, hours=self.old["hours"] + (time.time() - self.began) / 3600, down=self.old["down"] + self.down / 3600,
                 busiest=max(self.old["busiest"], self.busiest), peak=self.old["peak"], worst=self.old["worst"], opened=self.old["opened"], halted=self.old["halted"], day=self.old["day"], day_triggers=self.day_triggers,
                 open=len(marks), open_usd=sum(o["usd"] for o, _ in marks), open_worth=sum(v or 0.0 for _, v in marks), banked=self.e.banked, funding=self.e.funding, requests=self.requests(), cost=self.cost(), equity=eq,
                 size=self.e.size, margin=self.e.margin(), order_delay=E.T_ORDER, round_trip=statistics.median(self.trips) if self.trips else None)
        write(DATA / "state.json", s)
        self.changed()
        return s

    def show(self):
        """The status files the kidze-td dashboard reads (the desk's layout: one summary per book)."""
        e, eq = self.e, self.e.equity()
        pos = [dict(coin=o["c"].name, weight=round(o["d"] * o["left"] * (o["c"].ph or o["price"]) / eq, 6), contracts=o["d"] * o["left"], price=o["c"].ph or o["price"], notional=round(o["d"] * o["left"] * (o["c"].ph or o["price"]), 2))
               for o in e.open if "usd" in o and eq > 0]
        n = sum(not c.off for c in e.coins.values())
        note = "closed for good at its drawdown stop" if e.dead else "no prices: orders are away" if self.state != "on" else "emergency brake: no orders for now" if e.stop_until > self.now() else ""
        write(DATA / "books" / BOOK / "summary.json", dict(
            schema=1, book=BOOK, title="far orders on Hyperliquid", source=f"one order a side on {n} coins, 3% from the fair price, ${e.size:,.0f} each", money="paper", status="halted" if e.dead else "active", note=note,
            stop_pct=-STOP * 100, halted_utc=self.old["halted"], opened_utc=self.old["opened"], start_capital=E.ACCOUNT, nav=round(eq, 2), peak_nav=round(self.old["peak"], 2), ret_pct=round((eq / E.ACCOUNT - 1) * 100, 4),
            dd_pct=round(min(0.0, eq / self.old["peak"] - 1) * 100, 4), max_dd_pct=round(self.old["worst"] * 100, 4), gross=round(sum(abs(p["notional"]) for p in pos) / eq, 4) if eq > 0 else 0.0, positions=pos,
            fees_paid=round(self.total("fees") + self.cost(), 2), funding_paid=round(e.funding, 2), n_fills=self.total("trades"), last_bar_close_utc=utc(self.good), beat="prices seen",
            speed=dict(last_s=round(self.trips[-1], 3), median_s=round(statistics.median(self.trips), 3), n=len(self.trips)) if self.trips else None, updated_utc=utc(time.time())))
        write(DATA / "engine.json", dict(schema=1, pid=os.getpid(), started_utc=utc(self.began), updated_utc=utc(time.time()), status="ok" if self.state == "on" else self.state, books=[BOOK]))

    async def refresh(self, http):
        """Once a day: coins that now trade enough join; coins that no longer do get no new orders (an open position is still closed by the rules). The order size follows the account."""
        coins, _ = await self.coins(http)
        new = {c.name: c for c in coins}
        added = [c for n, c in new.items() if n not in self.e.coins]
        for c in added:
            self.e.coins[c.name] = c
            if c.ref not in self.by_ref:
                self.send("BY", {"op": "subscribe", "args": [f"publicTrade.{c.ref}"]})
            self.by_ref.setdefault(c.ref, []).append(c)
            for k in ("trades", "bbo"):
                self.send("HL", {"method": "subscribe", "subscription": {"type": k, "coin": c.name}})
        self.setup += len(added)                                                    # a real bot sets the leverage of a new coin once: one request
        gone = [n for n, c in self.e.coins.items() if n not in new and not c.off]
        for n, c in self.e.coins.items():
            c.off = n not in new
            if n in new:
                c.dec, c.lev = new[n].dec, new[n].lev
        say(f"coin list read again: {len(new)} coins | new: {', '.join(c.name for c in added) or 'none'} | no orders any more: {', '.join(gone) or 'none'} | each order now ${self.e.resize():,.2f}")

    def build(self, coins):
        """The engine for these coins, with the open positions, the emergency brake and the account of the last run."""
        saved = read(DATA / "open.json") or {}
        for o in saved.get("open", ()):
            if o["coin"] not in {c.name for c in coins}:                            # a position in a coin that has left the list is still looked after
                coins.append(E.Coin(o["coin"], o["ref"], o["par"]))
                coins[-1].off = True
        self.e = E.Engine(coins, self.closed, lambda c: self.book_wish(c, True), self.book_off)
        self.e.on_brake, self.e.on_change, self.e.paid = self.braked, self.changed, self.cost
        self.e.paused, self.t0, self.by_ref, self.leaving = True, self.now(), {}, {}
        for c in coins:
            self.by_ref.setdefault(c.ref, []).append(c)
        self.e.restore(saved, self.now())
        self.e.resize()
        self.day_triggers = self.old["day_triggers"] if self.old["day"] == int(self.now() // 86400) else 0
        if self.old["opened"] is None:
            self.old["opened"], self.setup = utc(time.time()), sum(not c.off for c in coins)      # a real bot sets the leverage of every coin once before its first order
        rest = read(DATA / "resting.json")
        if rest and rest.get("orders") and self.now() - rest["t"] > 5:              # the last run's orders stayed on the exchange until its timer fired: were they hit meanwhile?
            by = collections.defaultdict(list)
            for name, d, x, p, r in rest["orders"]:
                by[name].append((d, x, p, r))
            end = min(rest["dead"], self.now())
            self.holes += [(name, rest["t"], end, o) for name, o in by.items() if name in self.e.coins]
            if self.now() >= rest["dead"]:
                self.e.timer_fired += 1
                self.day_triggers += 1
            return len(by), end - rest["t"]
        return 0, 0.0

    async def run(self, hours):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
            await self.clock(http)
            coins, none = await self.coins(http)
            away = self.build(coins)
            e = self.e
            say(f"book {BOOK} in {DATA} | {len(coins)} coins | no partner on Bybit: {', '.join(none) or 'none'} | this computer's clock is {-self.offset * 1000:+.0f} ms off (corrected)"
                f" | account ${e.equity():,.2f}, each order ${e.size:,.2f}" + (f" | carrying on with {len(e.open)} open positions" if e.open else "") + (" | the emergency brake is still on" if e.stop_until > self.now() else "")
                + (" | THE BOOK IS CLOSED FOR GOOD (drawdown stop)" if e.dead else "")
                + (f" | the last run's {away[0]} coins with orders were on the exchange for another {away[1]:.0f} s: looking up whether they were hit" if away[0] else ""))
            jobs = [self.feed("HL", HL_WS, self.hl_message, {"method": "ping"}), self.feed("BY", BY_WS, self.by_message, {"op": "ping"}), self.beat(http), self.renew(http), self.gaps(http), self.hourly(http)]
            jobs = [asyncio.create_task(j) for j in jobs]
            try:
                n, day = 0, int(self.now() // 86400)
                self.old["day"] = day
                while time.time() - self.began < hours * 3600:
                    await asyncio.sleep(min(15, max(0.1, hours * 3600 - (time.time() - self.began))))
                    for j in jobs:
                        if j.done():
                            j.result()                                              # a programming error must stop the bot, not hide
                    n += 1
                    self.account()
                    self.show()
                    if n % 4 == 0:
                        s = self.save()
                    if n % 40 == 1:
                        late = sorted(self.late)
                        cs = list(e.coins.values())
                        say(f"running {(time.time() - self.began) / 3600:.1f} h | account ${e.equity():,.2f} | coins ready {sum(c.ratio is not None for c in cs)}, each order ${e.size:,.2f}, margin held ${e.margin():,.0f}"
                            f" | orders placed or moved {e.moves:,} times (refused {e.refusals:,}, of these for margin {e.margin_no}), taken away {e.cancels:,}, busiest minute {self.busiest} | trades done {self.trades} (won {self.won}), open {len(e.open)}"
                            f" | prices apart: {', '.join(c.name for c in cs if e.apart(c)) or 'none'} | capped by the exchange: {', '.join(c.name for c in cs if c.capped) or 'none'}"
                            f" | Hyperliquid trades arrive {late[len(late) // 2] * 1000 if late else 0:.0f} ms late, a request takes {statistics.median(self.trips) * 1000 if self.trips else 0:.0f} ms there and back, an order counts after {E.T_ORDER:.2f} s"
                            + (f" | timer fired {e.timer_fired} times, hits found afterwards {self.blind}" if e.timer_fired or self.blind else "") + (f" | messages not understood: {self.errors}" if self.errors else ""))
                        self.late.clear()
                    try:                                                            # a failed look-up must not end a run of weeks: the old clock correction and coin list stay
                        if n % 40 == 0:
                            await self.clock(http)
                        if int(self.now() // 86400) != day:
                            day = self.old["day"] = int(self.now() // 86400)
                            self.day_triggers = 0
                            await self.refresh(http)
                    except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError, TypeError) as x:
                        say("could not read the time or the coin list, carrying on:", repr(x)[:120])
            finally:
                for j in jobs:
                    j.cancel()
                self.save()
                self.show()


def report():
    s = read(DATA / "state.json")
    if not s:
        return print("nothing yet")
    rows = list(csv.DictReader(open(DATA / "fills.csv"))) if (DATA / "fills.csv").exists() else []
    won = [float(r["dollars"]) for r in rows]
    days = s["hours"] / 24
    net = s["equity"] - E.ACCOUNT
    print(f"paper book {BOOK}, version 3: ${E.ACCOUNT:,.0f}, one order a side 3% from the fair price, ${s['size']:,.2f} each (the orders of one side = {E.EXPOSURE:g} x the account), margin held ${s['margin']:,.0f}"
          f" | running {s['hours']:.1f} hours, of which {s['down']:.2f} without prices | trades {len(rows)}, won {sum(w > 0 for w in won)}")
    print(f"closed trades ${s['banked']:+.2f} (after the exchange's fees ${s['fees']:.2f} and funding ${s['funding']:+.2f})" + (f" + {s['open']} open positions (${s['open_usd']:,.0f}) worth ${s['open_worth']:+.2f} at the last prices" if s.get("open") else "")
          + f" - requests ${s['cost']:.2f} ({s['requests']:,} sent: {s['moves']:,} orders placed or moved, of which {s['refused']:,} refused, {s['cancels']:,} taken away, {s['renewals']:,} timer renewals, {s['setup']} leverage settings;"
          f" free: {FREE:,} + one per dollar traded, ${s['traded']:,.0f}) = ${net:+.2f}" + (f" = {net / E.ACCOUNT * 100 / days:+.3f}% a day = {net / E.ACCOUNT * 100 / days * 365:+.0f}% a year" if days >= 1 else "")
          + f" | account ${s['equity']:,.2f}, highest ${s['peak']:,.2f}, deepest fall {s['worst']:.2%} | busiest minute {s['busiest']} requests | the exchange's timer fired {s['triggers']} times, hits found afterwards {s['blind']}"
          f" | cancelled for margin when hit {s['no_cash']}, refused for margin {s['margin_no']} | emergency brake {s['brakes']} times" + (f" | messages not understood: {s['errors']}" if s.get("errors") else "")
          + (f" | CLOSED FOR GOOD on {s['halted']}" if s.get("halted") else ""))
    if days >= 1:
        print(f"pass mark after 30 days of running: at least ${164 * days / 30:,.0f} by now (20% a year), still positive without the best day, at least 15 trades")
    for r in rows[-15:]:
        print(f"  {time.strftime('%m-%d %H:%M:%S', time.localtime(float(r['filled'])))}  {r['side']:4s} {r['coin']:10s} ${float(r['usd']):8,.2f}  {float(r['seconds']):7.1f} s  ${float(r['dollars']):+8.2f}" + ("  (found afterwards)" if r.get("blind") == "1" else ""))


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"]:
        lock = only_one()
        try:
            asyncio.run(Bot().run(float(sys.argv[2]) if len(sys.argv) > 2 else 1e9))
        except KeyboardInterrupt:
            say("stopped")
    elif sys.argv[1:2] == ["report"]:
        report()
    else:
        print(__doc__)
