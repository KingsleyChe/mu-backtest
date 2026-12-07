# MU Backtest: EMA Trend Strategy with ATR Risk Management

A Python backtest of a long-only trend-following strategy on Micron Technology (MU) daily price data, compared against buy-and-hold.

The project grew out of earlier intraday experiments with a VWAP breakout strategy on MU in TradingView. That version lost money: about 70% of trades were stopped out within a bar because a fixed 0.5% stop was far too tight for MU's volatility. This version keeps the lessons from that and rebuilds the test in Python:

| Lesson from the intraday version | How it's handled here |
|---|---|
| Fixed-percent stops got hit by normal noise | Stop and target scale with volatility (ATR) |
| Took signals against the trend | Only enters when price is above the 200-day EMA |
| Re-entered right after a loss and got whipsawed twice | Cooldown period after a losing trade |
| Too many low-quality signals | Daily bars and an EMA crossover instead of every VWAP cross |

## Strategy rules

- **Entry:** 20-day EMA crosses above the 50-day EMA **and** the close is above the 200-day EMA
- **Exit (first to trigger):**
  - Stop loss at entry − 2 × ATR(14)
  - Take profit at entry + 4 × ATR(14)
  - 20-day EMA falls back below the 50-day EMA
- **Cooldown:** wait 5 bars after a losing trade
- **Costs:** 5 bps (0.05%) per side

All parameters live in the `Params` dataclass in [`src/strategy.py`](src/strategy.py).

## Avoiding common backtest mistakes

- **No look-ahead:** signals use the close of day *t* and fill at the open of day *t+1*. A unit test checks that changing future prices never changes past results.
- **Gaps:** if the price opens past the stop, the trade fills at the open, not at the stop price.
- **Conservative intrabar order:** if a day touches both the stop and the target, the stop is assumed to have been hit first.
- **Transaction costs** are included on both entry and exit.

## Run it

```bash
git clone https://github.com/KingsleyChe/mu-backtest.git
cd mu-backtest
pip install -r requirements.txt
python src/backtest.py
```

Options:

```bash
python src/backtest.py --ticker NVDA --start 2018-01-01   # another stock or period
python src/backtest.py --csv data/mu.csv                  # your own Date,Open,High,Low,Close file
pytest                                                    # run the tests
```

Outputs go to `results/`:
- `trades.csv`: every trade with entry/exit dates, prices, return and exit reason
- `summary.json`: performance stats for the strategy and for buy-and-hold
- `equity_curve.png`: growth of $1 and drawdowns compared with buy-and-hold

## Results

<!-- Paste the table printed by `python src/backtest.py` here and commit results/equity_curve.png -->

_Run `python src/backtest.py` and paste the printed table here._

Metrics reported: total return, CAGR, Sharpe ratio, max drawdown, number of trades, win rate, average win and loss, profit factor, and exposure (share of days in the market).

## Limitations

- One stock and one parameter set. Results may not hold for other stocks or periods, and tuning parameters on this same data would overfit.
- Daily bars can't show the order of moves within a day, so stop and target fills are estimates.
- Long-only, fully invested per trade, with no position sizing or slippage model beyond the fixed fee.

## Tech

Python · pandas · NumPy · matplotlib · yfinance · pytest
