# kidze-arb

> **Status: retired on 22 December 2026. The idea does not pay on a real account. It was never traded with real money.**
>
> Hyperliquid holds margin for a waiting order exactly as for an open position. Version 2 of the bot kept 392 orders of
> $2,000 waiting on a $10,000 account, which the exchange would refuse, so its profit figures (still in the rule sheet
> and in the logs) are withdrawn. Version 3 follows the exchange's rule, with orders of about $70 to $110 each. On 12 busy
> recorded days of 2025 it made $4 to $6 a day after costs; over the 52 days to 21 December 2026 its hits brought about as
> much as its order moves cost. The goal was 20% a year.

A paper-trading experiment for one idea: waiting orders far from the fair price on Hyperliquid.

On about 100 coins the bot keeps post-only buy orders below and sell orders above the fair price (3% and 5% away in
version 2, 3% in version 3). The fair price is the coin's last trade on Bybit times the usual ratio of the two exchanges.
Now and then a large market order runs through a thin order book and hits one of these orders; the bot closes the position
at market when the price is back, usually seconds later. One account on one exchange; Bybit is only read.

**Paper only.** The bot reads public price feeds. It holds no key and has no code that can send an order.

**State of the code.** `main` stands between two versions: the rules (`engine.py`) are version 3, the live bot (`bot.py`) is
still version 2 and does not run with them. The last version that runs as a whole is commit `d2b84da` (version 2, with the
margin fault described above). The unfinished, untested version 3 bot is on the branch `wip-version-3-bot`. Never done for
version 3: the test on the recorded days of 2026 and on the crash night of 10 October 2025.

- `arb-bot/SPEC-wide-orders.md`: every rule, every test and every number, in the order they were written. Read its last
  two sections first: they correct the earlier ones.
- `arb-bot/bot/engine.py`: the trading rules, the same code for live prices and recorded trades.
- `arb-bot/bot/bot.py`: the live paper bot.
- `arb-bot/tests/`: hand-checked cases for the rules, and replays against recorded trades and order books.
- `arb-bot/research/`: the scripts behind the numbers in the rule sheet. The market data itself is not in the repo.
- `arb-bot/results/`: their saved output, and the books of finished paper runs.
- The other `SPEC*.md` files are ideas that were tested and dropped.
