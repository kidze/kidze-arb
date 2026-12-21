# Limit order on one exchange, hedged at once on another: rules (written 20:05 on 2026-12-20, before the long recording was looked at)

**Trade.** A limit order waits on one exchange. When somebody trades with it, the same number of coins is traded the other way with a market order on
the second exchange. The profit is the small price difference, minus fees. The danger: we are filled mostly when the price is already moving against us.

**Data.** Every best bid/ask change and every trade, recorded live. Recording 1: 35 minutes from 18:59, coins with at least $1M a day.
Recording 2: 2.5 hours from 20:03, coins with at least $0.2M a day, Lighter's trades included.

**Delays, from the exchanges' own documents, for a rented server next to them (the best a private person can get).** Hyperliquid 0.38 s for a post-only
order (corrected, was 0.2) and 0.2 s for a market order.
Lighter free account 0.3 s for market orders and for moving an order, 0 s for a new order. Lighter paid account 0.14 s and 0.028%. Bybit and Aster 0.02 s.
An order is moved at most 5 times a second and only for more than 0.5 bp.

**Choosing.** Recording 1 and the first 45 minutes of recording 2. Both directions, with and without Bybit's price as a warning. A setting qualifies only
if it makes money in every part of the choosing data. Among those, the one with the best average over itself and its neighbours is frozen.
If nothing qualifies, the idea is out and the rest is not needed.
Added 20:11, still before any look at recording 2: at least 10 fills are needed to qualify. Hyperliquid and Lighter allow about one order move for each
dollar traded; every move beyond that is charged $0.0005, their own price. Ten pairs are tried: Hyperliquid, Aster or Bybit hedged on Lighter (free or paid
account), Lighter (paid account, so without its 0.3 s wait) hedged on Bybit, Aster or Hyperliquid, and Hyperliquid or Aster hedged on Bybit.

**Test.** The rest of recording 2 (about 100 minutes), read once. Pass: more than $5.50 a day for each $10,000 of cash needed (20% a year), positive in
more than half of the 20-minute parts, and still positive with every delay 0.1 s longer.

**Corrected 20:40 after an independent review, before any look at recording 2.** What is open at the end is closed at market and charged for it; the result at
middle prices is shown only beside it. Orders sit on real price steps, and a trade at exactly our price counts only if nobody else was there during the last
second. Each delay includes how late that exchange's data arrives. When messages had to wait in line, only past trades are used to correct the time. Every result
is the average of three start moments. To qualify, a setting must make money in each recording after closing, and in each half of it at middle prices.
The test is one run over the rest of recording 2, closed at market at the end; its 20-minute parts are valued at middle prices.

# Choosing (20:56, recording 1 and the first 45 minutes of recording 2)

330 settings over ten pairs. Eight pairs have no setting that makes money. Lighter (paid account) hedged on Aster: 3 of 45 make money, none in every part.
**Lighter (paid account) hedged on Hyperliquid: 18 of 45 make money, 9 qualify.** Frozen by the rule: limit orders 0.24% from the fair price, moved when it has
changed by more than 0.05%, no warning. Recording 1 has no Lighter trades, so this pair was chosen on 45 minutes only.

Where its $7.33 came from: nearly all from ten seconds at 20:09, when Bitcoin jumped 1.6% in a minute (high to low 1.97%). In the last 365 days there were
13 separate jumps of that size, 97 of at least 1% and 210 of at least 0.75%. With more money the same ten seconds would have paid at most about $12.50
(up to $3,000 a coin); with up to $10,000 a coin it paid less. The slower the hedge, the less is left: $5.97 after 0.2 s, $4.28 after 0.38 s, $0.83 after
0.7 s, $0.02 after 1 s.

Added 21:01, before the test: one extra line for information only, with the hedge on Hyperliquid after 0.38 s instead of 0.2 s.

# A much longer test on an archive (rules written 21:26, before any price in it was loaded)

Forty-five minutes with one jump is too little to choose from, and 105 quiet minutes would be too little to judge. tardis.dev recorded both exchanges in Tokyo, next to
their servers, and gives away the first day of each month. Lighter starts in April 2026, so there are **eight full days: the first of May to December 2026.**

**Data.** Every best bid/ask change on both exchanges and every trade on Lighter. Coins: at least $0.2M a day on both exchanges on average over the seven days before
(35 to 59 coins a day; the archive has no stocks or metals of Hyperliquid). The clock is the arrival time at the server in Tokyo, which is what a bot there would see.
Same simulator, same fees and delays as "LT paid > HL" above, up to $1,000 a coin, three start moments. Each day starts flat and is closed at market at its end.

**Choosing: 1 May, 1 June, 1 July, 1 August.** Distance from the fair price 0.04, 0.08, 0.16, 0.24, 0.32 or 0.48%; moved after a change of 0.05 or 0.10%; no warning from Bybit.
A setting qualifies if it makes money in total and on at least three of the four days, after closing at market and paying for order moves, with at least 30 fills.
The best average over itself and its neighbours is frozen. If nothing qualifies, only the setting frozen at 20:56 is read on the test days.

**Test: 1 September, 1 October, 1 November, 1 December, read once,** for the setting frozen at 20:56 and for the newly chosen one. Pass marks, all needed:
1. at least 20% a year on the cash needed, after $1 a day for a rented server. Cash needed = the largest total position on one exchange at any moment (twice the cash as
   position on each side);
2. money on at least three of the four days;
3. still positive with every delay 0.1 s longer.
For information only: hedge after 0.38 s and 0.5 s, up to $3,000 a coin, and without the best coin.

**This longer test decides.** The rest of tonight's recording is still read once as planned and is shown next to it.

**Added 21:29, after looking only at the layout and the time stamps of 1 May, before any price was used or any result existed:**
- Two clocks. Lighter's own messages reach Tokyo 67 ms late in the middle case and up to 0.4 s late in busy moments, Hyperliquid's 164 ms and 0.5 s. So our order is hit
  on Lighter's own clock (and can be moved 0.02 s after the decision), we know about it only when the message arrives, and the hedge trades at the later of two moments: the
  prices visible 0.2 s after that, or the first prices on Hyperliquid's own clock that are newer than our order.
- A third distance for moving an order, 0.20%, because a whole day of small moves would cost more than it earns. It is skipped where it is not smaller than the distance from the fair price.
- Every Lighter account gets one free order move each 15 seconds (5,760 a day). They are counted as free before the $0.0005 for each extra move.

**Found 21:32: recording 2 has quotes for only 15 of 85 Lighter markets** (Lighter refused most of my subscriptions when I asked for quotes and trades together). So the choice
at 20:56 and the test on the rest of tonight's recording cover those 15 coins only. Recording 1 is complete (49 of 49). The archive has every coin. Also fixed before the
test: closing at market on the paid Lighter account costs 0.028%; it had been counted as free.

**Corrected 21:48, after looking at 1 May (a choosing day) and before anything else in the archive: the hedge is much slower than 0.2 s.** Single fills followed back to the
raw quotes show where the money comes from: the whole market jumps, Lighter follows at once, and Hyperliquid's quotes stay old for a moment. With the hedge after 0.2 s the bot still
gets the old price. But Hyperliquid holds market orders back on purpose so that the owners of old quotes can cancel first:
- their priority-fee page: the queue is sorted by arrival time plus a wait that shrinks by about 45 ms for each 0.01% paid, up to 0.08%; cancels never wait. Their latency page: a
  cancel takes about 0.38 s from sending to the answer. So a market order takes about **0.74 s without a fee and 0.38 s with the 0.08% fee**;
- a web search result says Glassnode measured 0.88 s (middle of 120 real market orders sent from Tokyo, March 2026); the page itself did not load, so this is not confirmed;
- my own measurement on 1 May, 740 sudden moves of at least 0.08% on Bybit in seven coins: the old quote is gone after 0.31 s (middle case), the first market order at the old price
  arrives after 0.52 s on Hyperliquid's own clock, which is about 0.68 s from sending to the answer.
The 0.2 s on another page of theirs does not fit any of this. From here on the hedge takes 0.74 s minus 0.045 s for each 0.01% of priority fee, and the fee is paid on every hedge.

**New grid for choosing (same four days, same rule):** priority fee 0, 0.04 or 0.08%; distance from the fair price after all fees 0.16, 0.24, 0.32, 0.48, 0.72, 1.0 or 1.5%; moved
after a change of 0.05, 0.10, 0.20 or 0.40% (smaller than the distance, at least 0.10% from a distance of 0.72% on). The test days, the pass marks and the setting frozen at 20:56 (now with
the real delay, without priority fee) stay as they are.

**Added 21:50, before the read of the rest of tonight's recording:** two more lines in that read, with the real delays (0.74 s without priority fee, 0.38 s with 0.08%). Its line
"as published" still uses the 0.2 s it was chosen with, which is now known to be too fast.

**Side check on 1 May, seven coins (BTC, ETH, SOL, DOGE, ZEC, XRP, HYPE), hedge on Bybit instead** (0.055%, 0.02 or 0.1 s): loses at every distance from 0.04 to 0.48%, between 0.12 and
0.31% of every dollar traded. Against a fast price Lighter does not overshoot; the price simply moves through the order.

# Results of both sealed tests (evening of 2026-12-20)

**Rest of tonight's recording** (1.75 hours, 15 coins, read once at 22:33): $2.39 as published with a hedge after 0.2 s, $9.23 at middle prices; -$3.84 with every delay 0.1 s longer. With the real hedge delay
of 0.74 s: -$28.24. **MISS.** (results/limit_hedge_test.log)
**Archive, 1 September to 1 December 2026** (40 to 59 coins a day, read once at 22:37, results/limit_hedge_archive_test.log):
- tonight's setting (0.24% away): -$499 a day. **MISS.**
- the archive's own choice (0.72% away, moves after 0.4%, pays 0.08% for a fast hedge): $13.20, -$6.68, -$22.30, $68.04 = $13.06 a day on $9,115, 48% a year on paper, but only two of four days up, -$0.93 a day with
  every delay 0.1 s longer, and -$6.37 a day without the best coin. **MISS** (needed three days and both checks).
The limit order close to the price is dead: the hedge on Hyperliquid is too slow. The further away the orders wait, the better it gets, which is the idea tested in SPEC-wide-orders.md.
