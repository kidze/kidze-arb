# kidze-arb

A paper-trading bot for one idea: waiting orders far from the fair price on Hyperliquid.

On about 100 coins it keeps post-only buy orders 3% and 5% below the fair price and sell orders 3% and 5% above it.
The fair price is the coin's last trade on Bybit times the usual ratio of the two exchanges. Now and then a large
market order runs through a thin order book and hits one of these orders; the bot closes the position at market
when the price is back, usually seconds later. One account on one exchange; Bybit is only read.

**Paper only.** The bot reads public price feeds. It holds no key and has no code that can send an order.

- `arb-bot/SPEC-wide-orders.md`: every rule, every test and every number, in the order they were written.
- `arb-bot/bot/engine.py`: the trading rules. The same code runs live and on recorded trades.
- `arb-bot/bot/bot.py`: the live paper bot (`python bot.py run`, `python bot.py report`).
- `arb-bot/tests/`: hand-checked cases for the rules, and replays against recorded trades and order books.
- `arb-bot/research/`: the scripts behind the numbers in the rule sheet.
- `arb-bot/results/`: their saved output, and the books of finished paper runs.
- The other `SPEC*.md` files are ideas that were tested and dropped.
