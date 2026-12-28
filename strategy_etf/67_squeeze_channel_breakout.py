# -*- coding: utf-8 -*-
"""策略7: 窄幅压缩突破 - 布林带收缩后突破上轨开多, 跌破中轨平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "67_squeeze_channel_breakout"
STRATEGY_NAME = "窄幅压缩通道突破策略"
STRATEGY_DESC = "布林带带宽收缩至历史低位后, 价格突破上轨开多, 跌破中轨平仓"

BOLL_PERIOD = 20
BOLL_STD = 2.0
SQUEEZE_PERIOD = 120
SQUEEZE_RATIO = 0.6


def backtest(df):
    if len(df) < max(BOLL_PERIOD, SQUEEZE_PERIOD) + 1:
        return [], []
    df = df.copy()
    df["ma"] = df["close"].rolling(BOLL_PERIOD).mean()
    df["std"] = df["close"].rolling(BOLL_PERIOD).std()
    df["upper"] = df["ma"] + BOLL_STD * df["std"]
    df["lower"] = df["ma"] - BOLL_STD * df["std"]
    df["bandwidth"] = (df["upper"] - df["lower"]) / df["ma"]
    df["bw_min"] = df["bandwidth"].rolling(SQUEEZE_PERIOD).min()
    df["bw_max"] = df["bandwidth"].rolling(SQUEEZE_PERIOD).max()
    df["bw_rank"] = df["bandwidth"].rolling(SQUEEZE_PERIOD).rank(pct=True)

    buy_signals = []
    sell_signals = []
    for i in range(max(BOLL_PERIOD, SQUEEZE_PERIOD), len(df)):
        if str(df["upper"].iloc[i-1]) == "nan" or str(df["bw_rank"].iloc[i]) == "nan":
            continue
        # 带宽处于历史低位 (rank < 0.3) 时视为压缩状态
        is_squeezed = df["bw_rank"].iloc[i-1] < SQUEEZE_RATIO
        if is_squeezed and df["close"].iloc[i-1] <= df["upper"].iloc[i-1] and df["close"].iloc[i] > df["upper"].iloc[i]:
            buy_signals.append(i)
        elif df["close"].iloc[i-1] >= df["ma"].iloc[i-1] and df["close"].iloc[i] < df["ma"].iloc[i]:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
