# -*- coding: utf-8 -*-
"""策略9: Z-Score 均值回归 - 价格偏离均值 < -2 标准差开多, 回归到 0 平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "11_mean_reversion_zscore"
STRATEGY_NAME = "Z-Score均值回归策略"
STRATEGY_DESC = "Z-Score < -2 (超卖) 开多, Z-Score > 0 回归平仓"

PERIOD = 20
BUY_THRESHOLD = -2.0
SELL_THRESHOLD = 0.0


def backtest(df):
    if len(df) < PERIOD + 1:
        return [], []
    df = df.copy()
    df["ma"] = df["close"].rolling(PERIOD).mean()
    df["std"] = df["close"].rolling(PERIOD).std()
    df["zscore"] = (df["close"] - df["ma"]) / df["std"].replace(0, 1e-10)

    buy_signals = []
    sell_signals = []
    for i in range(PERIOD, len(df)):
        if str(df["zscore"].iloc[i]) == "nan":
            continue
        if df["zscore"].iloc[i-1] >= BUY_THRESHOLD and df["zscore"].iloc[i] < BUY_THRESHOLD:
            buy_signals.append(i)
        elif df["zscore"].iloc[i-1] <= SELL_THRESHOLD and df["zscore"].iloc[i] > SELL_THRESHOLD:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
