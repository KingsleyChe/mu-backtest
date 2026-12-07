import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from strategy import Params, run_backtest, stats  # noqa: E402


def synthetic(n=1500, seed=0, drift=0.0004):
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(drift, 0.025, n)))
    open_ = close * np.exp(rng.normal(0, 0.005, n))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.02, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.02, n))
    idx = pd.bdate_range("2015-01-01", periods=n)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close}, index=idx)


def test_runs_and_produces_trades():
    eq, trades = run_backtest(synthetic())
    assert len(trades) > 0
    assert (eq > 0).all()
    s = stats(eq, trades)
    assert 0 <= s["win_rate_pct"] <= 100


def test_no_lookahead():
    """Changing prices after day k must not change any result before day k."""
    df = synthetic(seed=1)
    k = 1000
    altered = df.copy()
    altered.iloc[k:] *= 3.0
    eq1, _ = run_backtest(df)
    eq2, _ = run_backtest(altered)
    cut = df.index[k - 1]
    pd.testing.assert_series_equal(eq1.loc[:cut], eq2.loc[:cut])


def test_fees_reduce_returns():
    df = synthetic(seed=2)
    eq_free, _ = run_backtest(df, Params(fee_bps=0))
    eq_fee, _ = run_backtest(df, Params(fee_bps=20))
    assert eq_fee.iloc[-1] < eq_free.iloc[-1]
