# -*- coding: utf-8 -*-
"""
ETF 策略汇总报告
================
运行所有 10 个策略, 汇总各策略收益率和最近开仓情况。
输出: etf_summary.md
"""
import os
import sys
import datetime
import importlib.util

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ETF_DIR = os.path.join(BASE_DIR, "strategy_etf")
sys.path.insert(0, ETF_DIR)

from _etf_base import fetch_all_etf, generate_report, OUTPUT_DIR, INITIAL_CAPITAL

STRATEGIES = [
    ("etf_mean_reversion", "etf_mean_reversion", "ETF20日通道突破策略", "突破20日最高价开多, 跌破20日最低价平仓"),
    ("01_double_ma", "01_double_ma", "双均线趋势策略", "MA5 上穿 MA20 金叉开多, MA5 下穿 MA20 死叉平仓"),
    ("06_macd_trend", "06_macd_trend", "MACD趋势策略", "DIF 上穿 DEA 金叉开多, DIF 下穿 DEA 死叉平仓"),
    ("29_adx_trend_filter", "29_adx_trend_filter", "ADX趋势过滤策略", "ADX>25 确认趋势, +DI 上穿 -DI 开多, 下穿平仓"),
    ("30_supertrend", "30_supertrend", "SuperTrend超级趋势策略", "ATR 动态上下轨, 上穿上轨开多, 跌破下轨平仓"),
    ("18_parabolic_sar", "18_parabolic_sar", "抛物线SAR策略", "SAR 翻多开多, SAR 翻空平仓"),
    ("02_boll_breakout", "02_boll_breakout", "布林带突破策略", "突破上轨开多, 跌破中轨平仓"),
    ("67_squeeze_channel_breakout", "67_squeeze_channel_breakout", "窄幅压缩突破策略", "布林带收缩后突破上轨开多, 跌破中轨平仓"),
    ("03_rsi_mean_reversion", "03_rsi_mean_reversion", "RSI均值回归策略", "RSI<30 超卖开多, RSI>70 超买平仓"),
    ("11_mean_reversion_zscore", "11_mean_reversion_zscore", "Z-Score均值回归策略", "Z-Score<-2 开多, Z-Score>0 平仓"),
    ("28_obv_trend", "28_obv_trend", "OBV能量潮趋势策略", "OBV 短期均线上穿长期均线开多, 下穿平仓"),
]


def load_strategy_backtest(strategy_file):
    """从策略文件加载 backtest 函数"""
    script_path = os.path.join(ETF_DIR, strategy_file + ".py")
    spec = importlib.util.spec_from_file_location(strategy_file, script_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # etf_mean_reversion.py 的 backtest 签名不同, 需要适配
    if strategy_file == "etf_mean_reversion":
        CHANNEL_DAYS = mod.CHANNEL_DAYS
        def adapter(df):
            if df is None or len(df) < CHANNEL_DAYS + 1:
                return [], []
            buy_signals = []
            sell_signals = []
            position = 0
            for i in range(CHANNEL_DAYS, len(df)):
                prev = df.iloc[i - CHANNEL_DAYS:i]
                upper = prev["high"].max()
                lower = prev["low"].min()
                if position == 0 and df.iloc[i]["close"] > upper:
                    buy_signals.append(i)
                    position = 1
                elif position == 1 and df.iloc[i]["close"] < lower:
                    sell_signals.append(i)
                    position = 0
            return buy_signals, sell_signals
        return adapter
    return mod.backtest


def main():
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"\n{'='*60}")
    print(f"ETF 策略汇总报告 - 共 {len(STRATEGIES)} 个策略")
    print(f"{'='*60}\n")

    etf_data = fetch_all_etf()
    if not etf_data:
        print("无数据, 退出")
        return

    all_results = []

    for sid, sfile, sname, sdesc in STRATEGIES:
        print(f"\n--- {sname} ---")
        try:
            backtest_fn = load_strategy_backtest(sfile)
            img_subdir = f"{sfile}_img"
            results = generate_report(sid, sname, sdesc, etf_data, backtest_fn, img_subdir)
            for r in results:
                all_results.append({
                    "strategy_id": sid,
                    "strategy_name": sname,
                    "strategy_desc": sdesc,
                    **r,
                })
        except Exception as e:
            import traceback
            print(f"  策略执行失败: {e}")
            traceback.print_exc()

    # 生成汇总报告, 按 ETF 分类
    out_path = os.path.join(OUTPUT_DIR, "etf_summary.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# ETF 策略汇总报告\n\n")
        f.write(f"- 生成时间: {now}\n")
        f.write(f"- 初始资金: {INITIAL_CAPITAL} 元\n")
        f.write(f"- 策略数量: {len(STRATEGIES)}\n")
        f.write(f"- ETF 数量: {len(etf_data)}\n\n")

        # 按 ETF 分组
        etf_groups = {}
        for r in all_results:
            key = r["code"]
            if key not in etf_groups:
                etf_groups[key] = []
            etf_groups[key].append(r)

        # 每个 ETF 一个章节
        for code, items in etf_groups.items():
            etf_name = items[0]["name"]
            data_start = items[0]["data_start"]
            data_end = items[0]["data_end"]
            f.write(f"## {code} {etf_name}\n\n")
            f.write(f"- 数据区间: {data_start} ~ {data_end}\n\n")

            # 收益率汇总表
            f.write("### 各策略收益率\n\n")
            f.write("| 策略 | 交易次数 | 盈利 | 亏损 | 胜率 | 总收益率 | 图表收益率 | 状态 |\n")
            f.write("| --- | --- | --- | --- | --- | --- | --- | --- |\n")
            for r in sorted(items, key=lambda x: -x["total_return_pct"]):
                status = "持仓中" if r["still_holding"] else "空仓"
                f.write(f"| {r['strategy_name']} | {r['total_trades']} | {r['win_trades']} | "
                        f"{r['lose_trades']} | {r['win_rate']:.1f}% | "
                        f"{r['total_return_pct']:+.2f}% | {r['chart_pnl_pct']:+.2f}% | {status} |\n")
            f.write("\n")

            # 最近开仓情况
            f.write("### 最近开仓情况\n\n")
            f.write("| 策略 | 最近开仓日 | 开仓价 | 当前价/平仓价 | 持仓天数 | 浮盈/盈亏 | 收益率 |\n")
            f.write("| --- | --- | --- | --- | --- | --- | --- |\n")
            for r in items:
                if r["trades"]:
                    last_trade = r["trades"][-1]
                    if r["still_holding"]:
                        last_close = r["df"].iloc[-1]["close"]
                        pnl = (last_close - last_trade["buy_price"]) * (INITIAL_CAPITAL / last_trade["buy_price"])
                        pnl_pct = (last_close - last_trade["buy_price"]) / last_trade["buy_price"] * 100
                        hold_days = len(r["df"]) - 1 - r["df"].index[r["df"]["date"].astype(str) == last_trade["buy_date"]][0] if len(r["df"].index[r["df"]["date"].astype(str) == last_trade["buy_date"]]) > 0 else 0
                        f.write(f"| {r['strategy_name']} | {last_trade['buy_date']} | "
                                f"{last_trade['buy_price']:.4f} | {last_close:.4f} | "
                                f"{hold_days} | {pnl:.2f} | {pnl_pct:+.2f}% |\n")
                    else:
                        f.write(f"| {r['strategy_name']} | {last_trade['buy_date']} | "
                                f"{last_trade['buy_price']:.4f} | {last_trade['sell_price']:.4f} | "
                                f"{last_trade['hold_days']} | {last_trade['pnl']:.2f} | "
                                f"{last_trade['pnl_pct']:+.2f}% |\n")
                else:
                    f.write(f"| {r['strategy_name']} | 无 | - | - | - | - | - |\n")
            f.write("\n")

    print(f"\n{'='*60}")
    print(f"汇总报告: {out_path}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
