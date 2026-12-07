"""Run the MU backtest, compare it to buy-and-hold, and save the results.

Usage:
    python src/backtest.py                      # MU, 2015 to today
    python src/backtest.py --ticker NVDA --start 2018-01-01
    python src/backtest.py --csv data/mu.csv    # use your own OHLC file
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from strategy import Params, run_backtest, stats

RESULTS = Path(__file__).resolve().parent.parent / "results"


def load_prices(ticker: str, start: str, end: str | None, csv: str | None) -> pd.DataFrame:
    if csv:
        df = pd.read_csv(csv, parse_dates=["Date"], index_col="Date")
    else:
        import yfinance as yf

        df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close"]].dropna().sort_index()
    if df.empty:
        raise SystemExit(f"No price data for {ticker}. Check the ticker or your connection.")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", default="MU")
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default=None)
    ap.add_argument("--csv", default=None, help="CSV with Date,Open,High,Low,Close")
    args = ap.parse_args()

    p = Params()
    df = load_prices(args.ticker, args.start, args.end, args.csv)
    equity, trades = run_backtest(df, p)

    bh = df["Close"].loc[equity.index]
    bh = bh / bh.iloc[0]
    bh.name = "buy_and_hold"

    s_strat, s_bh = stats(equity, trades), stats(bh)
    table = pd.DataFrame({"Strategy": s_strat, "Buy & hold": s_bh})
    print(f"\n{args.ticker}  {equity.index[0].date()} to {equity.index[-1].date()}\n")
    print(table.to_string())

    RESULTS.mkdir(exist_ok=True)
    pd.DataFrame(trades).to_csv(RESULTS / "trades.csv", index=False)
    (RESULTS / "summary.json").write_text(
        json.dumps({"ticker": args.ticker, "params": vars(p),
                    "strategy": s_strat, "buy_and_hold": s_bh}, indent=2, default=str)
    )

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 1]})
    ax1.plot(equity, label="Strategy", lw=1.6)
    ax1.plot(bh, label="Buy & hold", lw=1.2, alpha=0.7)
    ax1.set_yscale("log")
    ax1.set_ylabel("Growth of $1 (log)")
    ax1.set_title(f"{args.ticker}: EMA trend strategy vs buy & hold")
    ax1.legend()
    ax1.grid(alpha=0.3)
    ax2.fill_between(equity.index, (equity / equity.cummax() - 1) * 100, 0, alpha=0.5,
                     label="Strategy")
    ax2.fill_between(bh.index, (bh / bh.cummax() - 1) * 100, 0, alpha=0.3,
                     label="Buy & hold")
    ax2.set_ylabel("Drawdown %")
    ax2.legend(loc="lower left")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(RESULTS / "equity_curve.png", dpi=120)
    print(f"\nSaved trades.csv, summary.json and equity_curve.png to {RESULTS}")


if __name__ == "__main__":
    main()
