# -*- coding: utf-8 -*-
"""策略5: 抛物线 SAR - 价格穿越 SAR 转向, SAR 在价格下方持仓, 在上方平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "18_parabolic_sar"
STRATEGY_NAME = "抛物线SAR策略"
STRATEGY_DESC = "SAR 翻多(价格上穿SAR)开多, SAR 翻空(价格下穿SAR)平仓"

AF_INIT = 0.02
AF_MAX = 0.2
AF_STEP = 0.02


def backtest(df):
    if len(df) < 5:
        return [], []
    high = df["high"].values
    low = df["low"].values
    close = df["close"].values
    n = len(df)

    sar = [0.0] * n
    af = AF_INIT
    ep = high[0]
    trend = 1

    if n >= 2:
        sar[1] = low[0]
        ep = max(high[0], high[1])

    for i in range(2, n):
        sar[i] = sar[i-1] + af * (ep - sar[i-1])
        if trend == 1:
            if low[i] < sar[i]:
                trend = -1
                sar[i] = ep
                ep = low[i]
                af = AF_INIT
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + AF_STEP, AF_MAX)
                if low[i-1] < sar[i]:
                    sar[i] = low[i-1]
                if low[i-2] < sar[i]:
                    sar[i] = low[i-2]
        else:
            if high[i] > sar[i]:
                trend = 1
                sar[i] = ep
                ep = high[i]
                af = AF_INIT
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + AF_STEP, AF_MAX)
                if high[i-1] > sar[i]:
                    sar[i] = high[i-1]
                if high[i-2] > sar[i]:
                    sar[i] = high[i-2]

    buy_signals = []
    sell_signals = []
    prev_trend = trend
    for i in range(2, n):
        if trend == 1 and prev_trend == -1:
            buy_signals.append(i)
        elif trend == -1 and prev_trend == 1:
            sell_signals.append(i)
        prev_trend = trend
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
