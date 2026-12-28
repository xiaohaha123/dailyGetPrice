# -*- coding: utf-8 -*-
"""策略10: OBV 能量潮 - OBV 短/长均线金叉开多, 死叉平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "28_obv_trend"
STRATEGY_NAME = "OBV能量潮趋势策略"
STRATEGY_DESC = "OBV 短期均线(10日)上穿长期均线(30日)开多, 下穿平仓"

SHORT_PERIOD = 10
LONG_PERIOD = 30


def backtest(df):
    if len(df) < LONG_PERIOD + 1:
        return [], []
    df = df.copy()
    direction = df["close"].diff().apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    df["obv"] = (direction * df["volume"]).cumsum()
    df["obv_short"] = df["obv"].rolling(SHORT_PERIOD).mean()
    df["obv_long"] = df["obv"].rolling(LONG_PERIOD).mean()

    buy_signals = []
    sell_signals = []
    for i in range(LONG_PERIOD, len(df)):
        if str(df["obv_short"].iloc[i-1]) == "nan" or str(df["obv_long"].iloc[i-1]) == "nan":
            continue
        if df["obv_short"].iloc[i-1] <= df["obv_long"].iloc[i-1] and df["obv_short"].iloc[i] > df["obv_long"].iloc[i]:
            buy_signals.append(i)
        elif df["obv_short"].iloc[i-1] >= df["obv_long"].iloc[i-1] and df["obv_short"].iloc[i] < df["obv_long"].iloc[i]:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
