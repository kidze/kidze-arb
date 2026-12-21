"""Far-order bot on PAPER, version 2: live prices, fake money. It has no keys and cannot send an order.
One wallet on Hyperliquid, two waiting orders a side (3% and 5% from the fair price); Bybit is only read. The rules are in engine.py and SPEC-wide-orders.md.
usage: bot.py run [hours]     runs until Ctrl+C or for that many hours; started again, it carries on with the same book, open positions and emergency brake included
       bot.py report          the results so far
Files: data_v2/fills.csv (one line per finished trade), data_v2/state.json (counters), data_v2/open.json (open positions and what the brake counts, written at every change),
data_v2/errors.log (every message the bot could not handle, with the reason), data_v2/cases/ (for each trade: all trades around it with the accounts, which are public on Hyperliquid, and
every picture of the order book until it was closed, to check it later). The first version's book stays in data/ and is not touched."""
import asyncio, collections, csv, json, os, pathlib, sys, time, traceback
import aiohttp, websockets
import engine as E

DATA = pathlib.Path(os.environ.get("BOT_DATA") or pathlib.Path(__file__).resolve().parent / "data_v2")
MIN_VOLUME = 2e5                                        # dollars a coin must have traded on Hyperliquid in the last 24 hours
HL, HL_WS, BY, BY_WS = "https://api.hyperliquid.xyz/info", "wss://api.hyperliquid.xyz/ws", "https://api.bybit.com/v5/market", "wss://stream.bybit.com/v5/public/linear"
FIELDS = ["filled", "closed", "coin", "side", "order", "usd", "swept", "price", "fair", "out", "seconds", "dollars", "percent"]
say = lambda *a: print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


class Broken(Exception):
    """Too many messages the bot could not handle: stop, do not carry on blind."""


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, path)


class Bot:
    def __init__(self):
        (DATA / "cases").mkdir(parents=True, exist_ok=True)
        self.offset, self.seen, self.old = 0.0, {"HL": 0.0, "BY": 0.0}, {"moves": 0, "refused": 0, "cancels": 0, "no_cash": 0, "brakes": 0, "traded": 0.0, "hours": 0.0, "down": 0.0, "errors": 0}
        if (DATA / "state.json").exists():
            self.old.update({k: v for k, v in json.loads((DATA / "state.json").read_text()).items() if k in self.old})
        self.began, self.down, self.late, self.won, self.who, self.books, self.brakes, self.errors = time.time(), 0.0, [], [], {}, {}, 0, 0
        self.sockets, self.asked, self.silent = {}, {}, {}          # the two connections; when a coin's order book was last asked for; how often it had to be asked again

    def now(self):
        return time.time() + self.offset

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
            if u.get("isDelisted") or float(c["dayNtlVlm"]) < MIN_VOLUME or not c.get("midPx"):
                continue
            name = u["name"]
            base, unit = (name[1:], 1000) if name[:1] == "k" and name[1:].isupper() else (name, 1)
            for sym, f in ((base, 1), ("1000" + base, 1000), (base + "1000", 1000), ("10000" + base, 10000), ("1000000" + base, 1000000), ({"PUMP": "PUMPFUN"}.get(base, base), 1)):
                p = last.get(sym + "USDT")
                if p and abs(p / f * unit / float(c["midPx"]) - 1) < 0.05:          # the same name can be another coin: prices must agree
                    out.append(E.Coin(name, sym + "USDT", unit / f))
                    break
            else:
                none.append(name)
        return out, none

    # ---- what the engine reports
    def closed(self, row, c):
        new = not (DATA / "fills.csv").exists()
        with open(DATA / "fills.csv", "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow({k: (f"{v:.6f}" if k in ("filled", "closed") else f"{v:.8g}") if isinstance(v, float) else v for k, v in row.items()})
        (DATA / "cases" / f"{int(row['filled'])}_{c.name}.json").write_text(json.dumps(dict(row=row, hyperliquid=list(self.who.get(c.name, ())), bybit=list(c.ref_tape), books=list(self.books.get(c.name, ())))))
        self.won.append(row["dollars"])
        say(f"{row['side']} {c.name}: ${row['usd']:,.0f} at {row['price']:.6g} ({(row['price'] / row['fair'] - 1) * 100:+.1f}% from fair, the order at {row['order']:.0%}), out after {row['seconds']:.0f} s, result ${row['dollars']:+.2f} ({row['percent']:+.2f}%)")

    def braked(self, until, lost):
        self.brakes += 1
        say(f"EMERGENCY BRAKE: ${lost:,.0f}, no orders until {time.strftime('%H:%M', time.localtime(until - self.offset))}")

    def changed(self):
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
            for z in x:
                c, t = self.e.coins.get(z["coin"]), z["time"] / 1000
                if c is None:
                    continue
                if t < self.hl_since:                                               # on connecting Hyperliquid first repeats old trades
                    c.ph = c.ph or float(z["px"])
                    continue
                self.late.append(self.now() - t)
                self.who.setdefault(c.name, collections.deque(maxlen=600)).append((t, float(z["px"]), float(z["sz"]), z["side"], *z.get("users", ())))
                self.e.hl_trade(c, t, float(z["px"]), float(z["sz"]), 1 if z["side"] == "B" else -1)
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
            return [{"method": "subscribe", "subscription": {"type": "trades", "coin": c}} for c in self.e.coins]
        refs = sorted(self.by_ref)
        return [{"op": "subscribe", "args": [f"publicTrade.{s}" for s in refs[i:i + 10]]} for i in range(0, len(refs), 10)]

    async def feed(self, name, url, take, ping):
        while True:
            try:
                async with websockets.connect(url, open_timeout=20, max_size=2**24, ping_interval=20) as ws:
                    self.sockets[name] = ws
                    if name == "HL":
                        self.hl_since = self.now() - 1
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
                await asyncio.sleep(2)

    async def beat(self):
        """Ten times a second: watch the feeds, let the engine work."""
        while True:
            t = time.time()
            ok = all(t - s < 3 for s in self.seen.values())
            if not ok and not self.e.paused:
                self.e.pull(self.now())
                self.stopped = t
                say("a price feed is silent: orders taken away")
            elif ok and self.e.paused:
                self.e.resume()
                self.down += t - self.stopped
                say("both feeds are back")
            if ok:
                now = self.now()
                self.e.tick(now)
                for c in {p["c"] for p in self.e.open}:                              # a position is open and no fresh picture of its order book comes: ask for it again
                    if (c.book is None or now - c.book[0] > E.STALE) and t - self.asked.get(c.name, 0) > 10:
                        self.book_wish(c, False)
                        self.book_wish(c, True)
                        self.silent[c.name] = self.silent.get(c.name, 0) + 1
                        if self.silent[c.name] % 6 == 1:
                            say(f"no fresh order book for {c.name} while a position is open: asked for it again ({self.silent[c.name]} times so far)")
            await asyncio.sleep(0.1)

    def save(self):
        marks = self.e.marks()
        s = dict(moves=self.old["moves"] + self.e.moves, refused=self.old["refused"] + self.e.refusals, cancels=self.old["cancels"] + self.e.cancels, no_cash=self.old["no_cash"] + self.e.no_cash,
                 brakes=self.old["brakes"] + self.brakes, traded=self.old["traded"] + self.e.traded, hours=self.old["hours"] + (time.time() - self.began) / 3600, down=self.old["down"] + self.down / 3600,
                 errors=self.old["errors"] + self.errors, open=len(marks), open_usd=sum(o["usd"] for o, _ in marks), open_worth=sum(v or 0.0 for _, v in marks))
        write(DATA / "state.json", s)
        self.changed()

    async def refresh(self, http):
        """Once a day: coins that now trade enough join; coins that no longer do get no new orders (an open position is still closed by the rules)."""
        coins, _ = await self.coins(http)
        new = {c.name: c for c in coins}
        added = [c for n, c in new.items() if n not in self.e.coins]
        for c in added:
            self.e.coins[c.name] = c
            if c.ref not in self.by_ref:
                self.send("BY", {"op": "subscribe", "args": [f"publicTrade.{c.ref}"]})
            self.by_ref.setdefault(c.ref, []).append(c)
            self.send("HL", {"method": "subscribe", "subscription": {"type": "trades", "coin": c.name}})
        gone = [n for n, c in self.e.coins.items() if n not in new and not c.off]
        for n, c in self.e.coins.items():
            c.off = n not in new
        say(f"coin list read again: {len(new)} coins | new: {', '.join(c.name for c in added) or 'none'} | no orders any more: {', '.join(gone) or 'none'}")

    def build(self, coins):
        """The engine for these coins, with the open positions and the emergency brake of the last run."""
        saved = json.loads((DATA / "open.json").read_text()) if (DATA / "open.json").exists() else {}
        for o in saved.get("open", ()):
            if o["coin"] not in {c.name for c in coins}:                            # a position in a coin that has left the list is still looked after
                coins.append(E.Coin(o["coin"], o["ref"], o["par"]))
                coins[-1].off = True
        self.e = E.Engine(coins, self.closed, lambda c: self.book_wish(c, True), self.book_off)
        self.e.on_brake, self.e.on_change = self.braked, self.changed
        self.e.paused, self.stopped, self.hl_since, self.by_ref = True, time.time(), self.now(), {}
        for c in coins:
            self.by_ref.setdefault(c.ref, []).append(c)
        self.e.restore(saved, self.now())

    async def run(self, hours):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
            await self.clock(http)
            coins, none = await self.coins(http)
            self.build(coins)
            say(f"{len(coins)} coins | no partner on Bybit: {', '.join(none) or 'none'} | this computer's clock is {-self.offset * 1000:+.0f} ms off (corrected)"
                + (f" | carrying on with {len(self.e.open)} open positions" if self.e.open else "") + (" | the emergency brake is still on" if self.e.stop_until > self.now() else ""))
            jobs = [self.feed("HL", HL_WS, self.hl_message, {"method": "ping"}), self.feed("BY", BY_WS, self.by_message, {"op": "ping"}), self.beat()]
            jobs = [asyncio.create_task(j) for j in jobs]
            try:
                n = 0
                while time.time() - self.began < hours * 3600:
                    await asyncio.sleep(min(60, max(0.1, hours * 3600 - (time.time() - self.began))))
                    for j in jobs:
                        if j.done():
                            j.result()                                              # a programming error must stop the bot, not hide
                    self.save()
                    n += 1
                    if n % 10 == 1:
                        late = sorted(self.late)
                        coins = list(self.e.coins.values())
                        ready = sum(c.ratio is not None for c in coins)
                        say(f"running {(time.time() - self.began) / 3600:.1f} h | coins ready {ready} | orders placed or moved {self.e.moves:,} times (refused {self.e.refusals:,}), taken away {self.e.cancels:,} | trades done {len(self.won)} (${sum(self.won):+.2f}), open {len(self.e.open)}, no cash for {self.e.no_cash} | prices apart: {', '.join(c.name for c in coins if self.e.apart(c)) or 'none'} | Hyperliquid trades arrive {late[len(late) // 2] * 1000 if late else 0:.0f} ms late"
                            + (f" | messages not understood: {self.errors}" if self.errors else ""))
                        self.late.clear()
                    try:                                                            # a failed look-up must not end a run of weeks: the old clock correction and coin list stay
                        if n % 10 == 0:
                            await self.clock(http)
                        if n % 1440 == 0:
                            await self.refresh(http)
                    except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError, TypeError) as e:
                        say("could not read the time or the coin list, carrying on:", repr(e)[:120])
            finally:
                for j in jobs:
                    j.cancel()
                self.save()


def report():
    s = json.loads((DATA / "state.json").read_text()) if (DATA / "state.json").exists() else None
    if not s:
        return print("nothing yet")
    rows = list(csv.DictReader(open(DATA / "fills.csv"))) if (DATA / "fills.csv").exists() else []
    won = [float(r["dollars"]) for r in rows]
    asked = s["moves"] + s.get("cancels", 0)                                 # every order placed, moved or taken away is a request to the exchange
    moves = max(0.0, asked - s["traded"]) * E.MOVE_COST                      # one free request for every dollar traded; each one beyond costs $0.0005
    server = s["hours"] / 24
    worth = s.get("open_worth", 0.0)                                         # open positions count at the last trade prices: a run must not look better because its losers are still open
    net = sum(won) + worth - moves - server
    print(f"paper book, version 2: ${E.CASH:,.0f}, orders of ${E.SIZE:,.0f} at {' and '.join(f'{o[0]:.0%}' for o in E.ORDERS)} from the fair price | running {s['hours']:.1f} hours, of which {s['down']:.2f} without prices | trades {len(rows)}, won {sum(w > 0 for w in won)}")
    print(f"result ${sum(won):+.2f}" + (f" + {s['open']} open positions (${s.get('open_usd', 0):,.0f}) worth ${worth:+.2f} at the last prices" if s.get("open") else "")
          + f" - requests ${moves:.2f} ({s['moves']:,} orders placed or moved, of which {s.get('refused', 0):,} refused, and {s.get('cancels', 0):,} taken away) - server ${server:.2f} = ${net:+.2f}"
          + (f" = {net / E.CASH * 100 / s['hours'] * 24:+.2f}% a day" if s["hours"] >= 24 else "") + f" | no cash for {s.get('no_cash', 0)} fills | emergency brake {s.get('brakes', 0)} times"
          + (f" | messages not understood: {s['errors']}" if s.get("errors") else ""))
    for o in E.ORDERS:
        w = [float(r["dollars"]) for r in rows if abs(float(r["order"]) - o[0]) < 1e-9]
        print(f"  order at {o[0]:.0%}: {len(w)} trades, ${sum(w):+.2f}")
    if s["hours"] >= 24:
        print(f"pass mark after 30 days of running: at least ${164 * s['hours'] / 720:,.0f} by now (20% a year), still positive without the best day, at least 15 trades, brake at most twice")
    for r in rows[-15:]:
        print(f"  {time.strftime('%m-%d %H:%M:%S', time.localtime(float(r['filled'])))}  {r['side']:4s} {r['coin']:10s} {float(r['order']):.0%}  ${float(r['usd']):7,.0f}  {float(r['seconds']):7.1f} s  ${float(r['dollars']):+8.2f}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"]:
        try:
            asyncio.run(Bot().run(float(sys.argv[2]) if len(sys.argv) > 2 else 1e9))
        except KeyboardInterrupt:
            say("stopped")
    elif sys.argv[1:2] == ["report"]:
        report()
    else:
        print(__doc__)
