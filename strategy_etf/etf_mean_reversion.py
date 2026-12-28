# -*- coding: utf-8 -*-
"""
ETF 20日通道突破策略回测
======================
对 2 只 ETF (恒生科技ETF易方达 513010、创业板ETF易方达 159915) 进行回测:
  - 20 日通道: 上轨 = 过去 20 日最高价, 下轨 = 过去 20 日最低价
  - 价格突破上轨 → 开多 (用全部资金买入)
  - 价格跌破下轨 → 平仓 (全部卖出)
  - 统计每次交易盈亏, 汇总总收益

输出: etf_mean_reversion.md (回测报告 + K线图)

用法:
  python -m strategy_etf.etf_mean_reversion
"""

import os
import sys
import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import akshare as ak
except ImportError as e:
    sys.exit(f"缺少依赖: {e.name}\n请运行: pip install akshare")

import requests
_orig_request = requests.Session.request
def _patched_request(self, method, url, **kwargs):
    if kwargs.get("timeout") is None:
        kwargs["timeout"] = 15
    return _orig_request(self, method, url, **kwargs)
requests.Session.request = _patched_request


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "output_etf")
ETF_LIST = [
    ("513010", "sh513010", "恒生科技ETF易方达"),
    ("159915", "sz159915", "创业板ETF易方达"),
]

CHANNEL_DAYS = 20        # 通道天数
INITIAL_CAPITAL = 10000.0  # 初始资金 (元)


def fetch_etf_daily(sina_symbol: str):
    """获取 ETF 日线数据"""
    try:
        df = ak.fund_etf_hist_sina(symbol=sina_symbol)
        if df is not None and len(df) > 0:
            df = df[["date", "open", "high", "low", "close", "volume"]].copy()
            df = df.sort_values("date").reset_index(drop=True)
            for c in ["open", "high", "low", "close", "volume"]:
                df[c] = df[c].astype(float)
            return df
    except Exception as e:
        print(f"  获取失败: {e}")
    return None


def backtest(df, code, name):
    """回测: 20日通道突破上轨开多, 跌破下轨平仓"""
    if df is None or len(df) < CHANNEL_DAYS + 1:
        return None

    trades = []
    position = 0       # 持仓数量
    cash = INITIAL_CAPITAL
    buy_price = 0.0
    buy_date = ""
    buy_idx = 0

    for i in range(CHANNEL_DAYS, len(df)):
        row = df.iloc[i]
        # 过去 CHANNEL_DAYS 日 (不含今日) 的最高价和最低价
        prev = df.iloc[i - CHANNEL_DAYS : i]
        upper = prev["high"].max()
        lower = prev["low"].min()

        if position == 0:
            # 突破上轨 → 开多
            if row["close"] > upper:
                buy_price = row["close"]
                buy_date = str(row["date"])
                buy_idx = i
                position = cash / buy_price
                cash = 0.0
        else:
            # 跌破下轨 → 平仓
            if row["close"] < lower:
                sell_price = row["close"]
                sell_date = str(row["date"])
                proceeds = position * sell_price
                pnl = (sell_price - buy_price) * position
                pnl_pct = (sell_price - buy_price) / buy_price * 100
                trades.append({
                    "buy_date": buy_date,
                    "buy_price": buy_price,
                    "sell_date": sell_date,
                    "sell_price": sell_price,
                    "pnl": pnl,
                    "pnl_pct": pnl_pct,
                    "hold_days": i - buy_idx,
                })
                cash = proceeds
                position = 0
                buy_price = 0.0

    # 如果还持仓, 用最后收盘价计算浮动盈亏
    floating_pnl = 0.0
    if position > 0:
        last_close = df.iloc[-1]["close"]
        floating_pnl = (last_close - buy_price) * position

    # 统计
    total_trades = len(trades)
    win_trades = sum(1 for t in trades if t["pnl"] > 0)
    lose_trades = sum(1 for t in trades if t["pnl"] <= 0)
    total_pnl = sum(t["pnl"] for t in trades) + floating_pnl
    win_rate = win_trades / total_trades * 100 if total_trades > 0 else 0
    avg_pnl_pct = sum(t["pnl_pct"] for t in trades) / total_trades if total_trades > 0 else 0
    max_win = max((t["pnl"] for t in trades), default=0)
    max_loss = min((t["pnl"] for t in trades), default=0)
    total_return_pct = total_pnl / INITIAL_CAPITAL * 100

    return {
        "code": code,
        "name": name,
        "df": df,
        "trades": trades,
        "total_trades": total_trades,
        "win_trades": win_trades,
        "lose_trades": lose_trades,
        "total_pnl": total_pnl,
        "floating_pnl": floating_pnl,
        "win_rate": win_rate,
        "avg_pnl_pct": avg_pnl_pct,
        "max_win": max_win,
        "max_loss": max_loss,
        "total_return_pct": total_return_pct,
        "final_capital": INITIAL_CAPITAL + total_pnl,
        "data_start": str(df.iloc[0]["date"]),
        "data_end": str(df.iloc[-1]["date"]),
        "data_rows": len(df),
        "still_holding": position > 0,
    }


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    today = datetime.date.today()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    print(f"ETF {CHANNEL_DAYS}日通道突破策略回测")
    print(f"策略: 突破上轨(过去{CHANNEL_DAYS}日最高价)开多, 跌破下轨(过去{CHANNEL_DAYS}日最低价)平仓")
    print(f"初始资金: {INITIAL_CAPITAL} 元")
    print()

    results = []
    for code, sina_sym, name in ETF_LIST:
        print(f"获取 {code} {name}...")
        df = fetch_etf_daily(sina_sym)
        if df is None or len(df) == 0:
            print(f"  无数据")
            continue
        print(f"  {len(df)} 行, 日期 {df.iloc[0]['date']} ~ {df.iloc[-1]['date']}")

        result = backtest(df, code, name)
        if result:
            results.append(result)
            print(f"  交易次数: {result['total_trades']}, 盈利: {result['win_trades']}, 亏损: {result['lose_trades']}")
            print(f"  总盈亏: {result['total_pnl']:.2f} 元 ({result['total_return_pct']:+.2f}%)")
            print(f"  胜率: {result['win_rate']:.1f}%")
            if result["still_holding"]:
                print(f"  (当前持仓, 浮动盈亏: {result['floating_pnl']:.2f} 元)")
            print()

    # 生成报告
    out_path = os.path.join(OUTPUT_DIR, "etf_mean_reversion.md")
    img_dir = os.path.join(OUTPUT_DIR, "etf_mean_reversion_img")
    if results:
        os.makedirs(img_dir, exist_ok=True)
        for f in os.listdir(img_dir):
            if f.endswith(".png"):
                try:
                    os.remove(os.path.join(img_dir, f))
                except OSError:
                    pass

    with open(out_path, "w", encoding="utf-8") as f:
        if results:
            f.write(f"# ETF {CHANNEL_DAYS}日通道突破策略回测报告\n\n")
            f.write(f"- 生成时间: {now}\n")
            f.write(f"- 策略: 突破上轨(过去{CHANNEL_DAYS}日最高价)开多, 跌破下轨(过去{CHANNEL_DAYS}日最低价)平仓\n")
            f.write(f"- 初始资金: {INITIAL_CAPITAL} 元\n\n")

            f.write("## 汇总\n\n")
            f.write("| 代码 | 名称 | 数据区间 | 交易次数 | 盈利 | 亏损 | 胜率 | 总盈亏 | 收益率 | 最终资金 |\n")
            f.write("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
            for r in results:
                f.write(f"| {r['code']} | {r['name']} | {r['data_start']}~{r['data_end']} | "
                        f"{r['total_trades']} | {r['win_trades']} | {r['lose_trades']} | "
                        f"{r['win_rate']:.1f}% | {r['total_pnl']:.2f} | "
                        f"{r['total_return_pct']:+.2f}% | {r['final_capital']:.2f} |\n")
            f.write("\n")

            f.write("## 详细交易记录\n\n")
            for r in results:
                f.write(f"### {r['code']} {r['name']}\n\n")
                f.write(f"- 数据区间: {r['data_start']} ~ {r['data_end']} ({r['data_rows']} 行)\n")
                f.write(f"- 交易次数: {r['total_trades']} (盈利 {r['win_trades']}, 亏损 {r['lose_trades']})\n")
                f.write(f"- 总盈亏: {r['total_pnl']:.2f} 元 (收益率 {r['total_return_pct']:+.2f}%)\n")
                f.write(f"- 胜率: {r['win_rate']:.1f}%\n")
                f.write(f"- 平均每笔收益率: {r['avg_pnl_pct']:+.2f}%\n")
                f.write(f"- 单笔最大盈利: {r['max_win']:.2f} 元\n")
                f.write(f"- 单笔最大亏损: {r['max_loss']:.2f} 元\n")
                if r["still_holding"]:
                    f.write(f"- 当前状态: 持仓中 (浮动盈亏: {r['floating_pnl']:.2f} 元)\n")
                f.write("\n")

                if r["trades"]:
                    f.write("| 买入日 | 买入价 | 卖出日 | 卖出价 | 持仓天数 | 盈亏 | 收益率 |\n")
                    f.write("| --- | --- | --- | --- | --- | --- | --- |\n")
                    for t in r["trades"]:
                        f.write(f"| {t['buy_date']} | {t['buy_price']:.4f} | {t['sell_date']} | "
                                f"{t['sell_price']:.4f} | {t['hold_days']} | {t['pnl']:.2f} | "
                                f"{t['pnl_pct']:+.2f}% |\n")
                else:
                    f.write("无交易记录\n")
                f.write("\n")

            # 画K线图 (每张图约半年的数据, 约120个交易日)
            f.write("## K线图\n\n")
            try:
                import matplotlib
                matplotlib.use("Agg")
                matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
                matplotlib.rcParams["axes.unicode_minus"] = False
                import mplfinance as mpf
                import pandas as pd
                import matplotlib.pyplot as plt

                CHUNK_SIZE = 120  # 每张图约120个交易日(约半年)

                for r in results:
                    f.write(f"### {r['code']} {r['name']}\n\n")
                    try:
                        df = r["df"].copy()
                        df["date"] = pd.to_datetime(df["date"])
                        pdf = df.set_index("date")[["open", "high", "low", "close", "volume"]].copy()
                        pdf.columns = ["Open", "High", "Low", "Close", "Volume"]
                        pdf = pdf.astype(float)

                        # 只展示最近一次完整交易(开仓+平仓), 如果当前持仓则展示当前开仓
                        recent_trades = r["trades"][-1:] if r["trades"] else []
                        # 找最近一次开仓的日期
                        if recent_trades:
                            last_trade = recent_trades[0]
                            last_buy_dt = pd.to_datetime(last_trade["buy_date"])
                            # 从开仓日前30个交易日开始展示
                            buy_pos = pdf.index.get_loc(last_buy_dt)
                            show_start = max(0, buy_pos - 30)
                            show_pdf = pdf.iloc[show_start:]
                        elif r["still_holding"]:
                            # 当前持仓但无完整交易记录(理论上不会, 但兜底)
                            show_pdf = pdf.iloc[-120:]
                        else:
                            show_pdf = pdf.iloc[-60:]

                        png_name = f"{r['code']}_{r['name']}.png"
                        png_path = os.path.join(img_dir, png_name)

                        mc = mpf.make_marketcolors(up="#d32f2f", down="#2e7d32",
                                                   edge="inherit", wick="inherit")
                        style = mpf.make_mpf_style(base_mpf_style="charles", marketcolors=mc,
                                                   rc={"font.sans-serif": ["Microsoft YaHei", "SimHei"],
                                                       "axes.unicode_minus": False})
                        fig, axes = mpf.plot(show_pdf, type="candle", style=style, figsize=(14, 8),
                                             returnfig=True, tight_layout=True,
                                             warn_too_much_data=500)
                        ax = axes[0]
                        ax.yaxis.tick_left()
                        ax.spines["right"].set_visible(False)

                        # 只标注最近一次交易的买入卖出点
                        for t in recent_trades:
                            try:
                                buy_dt = pd.to_datetime(t["buy_date"])
                                sell_dt = pd.to_datetime(t["sell_date"])
                                if buy_dt in show_pdf.index:
                                    idx = list(show_pdf.index).index(buy_dt)
                                    row = show_pdf.iloc[idx]
                                    rng = row["High"] - row["Low"]
                                    off = max(rng * 1.0, row["Low"] * 0.015)
                                    ax.scatter([idx], [row["Low"] - off], marker="^",
                                               color="#d32f2f", s=120, zorder=10,
                                               edgecolors="black", linewidths=0.8)
                                if sell_dt in show_pdf.index:
                                    idx = list(show_pdf.index).index(sell_dt)
                                    row = show_pdf.iloc[idx]
                                    rng = row["High"] - row["Low"]
                                    off = max(rng * 1.0, row["High"] * 0.015)
                                    ax.scatter([idx], [row["High"] + off], marker="v",
                                               color="#2e7d32", s=120, zorder=10,
                                               edgecolors="black", linewidths=0.8)
                            except (ValueError, KeyError):
                                pass

                        show_start_date = str(show_pdf.index[0].date())
                        show_end_date = str(show_pdf.index[-1].date())
                        # 图表收益率 = 最近一次开仓到现在的收益
                        if recent_trades:
                            last_trade = recent_trades[0]
                            chart_pnl_pct = last_trade["pnl_pct"]
                        else:
                            chart_pnl_pct = 0.0
                        title = (f"{r['code']} {r['name']}  最近交易  "
                                 f"{show_start_date}~{show_end_date}  "
                                 f"图表收益{chart_pnl_pct:+.2f}%")
                        ax.set_title(title, fontsize=12, fontweight="bold")
                        fig.savefig(png_path, dpi=100)
                        import matplotlib.pyplot as plt
                        plt.close(fig)

                        f.write(f"![{r['code']} {r['name']}](etf_mean_reversion_img/{png_name})\n\n")
                    except Exception as e:
                        f.write(f"[绘图失败: {e}]\n\n")
            except ImportError:
                pass
        else:
            f.write("")

    print(f"{'='*60}")
    print(f"回测完成")
    for r in results:
        print(f"  {r['code']} {r['name']}: 交易{r['total_trades']}次, "
              f"胜率{r['win_rate']:.1f}%, 收益{r['total_return_pct']:+.2f}%")
    print(f"报告: {out_path}")


if __name__ == "__main__":
    main()
