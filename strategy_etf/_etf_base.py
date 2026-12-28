# -*- coding: utf-8 -*-
"""
ETF 策略公共模块
===============
提供数据获取、回测框架、画图、报告生成等公共功能, 供各策略脚本复用。
"""

import os
import sys
import datetime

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

INITIAL_CAPITAL = 10000.0


def fetch_etf_daily(sina_symbol):
    """获取 ETF 日线数据, 返回含 date/open/high/low/close/volume 的 DataFrame"""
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


def fetch_all_etf():
    """获取所有 ETF 数据, 返回 {code: (df, code, name)} 字典"""
    data = {}
    for code, sina_sym, name in ETF_LIST:
        print(f"获取 {code} {name}...")
        df = fetch_etf_daily(sina_sym)
        if df is not None and len(df) > 0:
            data[code] = (df, code, name)
            print(f"  {len(df)} 行, {df.iloc[0]['date']} ~ {df.iloc[-1]['date']}")
    return data


def make_trades_from_signals(df, buy_signals, sell_signals):
    """根据买入/卖出信号列表生成交易记录

    Args:
        df: 日线 DataFrame
        buy_signals: 买入日期索引列表 (在 df 中的位置)
        sell_signals: 卖出日期索引列表

    Returns:
        (trades, still_holding, floating_pnl, last_buy_idx)
    """
    trades = []
    position = 0
    cash = INITIAL_CAPITAL
    buy_price = 0.0
    buy_date = ""
    buy_idx = 0

    all_signals = [(i, "buy") for i in buy_signals] + [(i, "sell") for i in sell_signals]
    all_signals.sort(key=lambda x: x[0])

    for idx, action in all_signals:
        if idx >= len(df):
            continue
        row = df.iloc[idx]
        if action == "buy" and position == 0:
            buy_price = row["close"]
            buy_date = str(row["date"])
            buy_idx = idx
            position = cash / buy_price
            cash = 0.0
        elif action == "sell" and position > 0:
            sell_price = row["close"]
            sell_date = str(row["date"])
            pnl = (sell_price - buy_price) * position
            pnl_pct = (sell_price - buy_price) / buy_price * 100
            trades.append({
                "buy_date": buy_date,
                "buy_price": buy_price,
                "sell_date": sell_date,
                "sell_price": sell_price,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
                "hold_days": idx - buy_idx,
            })
            cash = position * sell_price
            position = 0
            buy_price = 0.0

    floating_pnl = 0.0
    still_holding = position > 0
    if still_holding:
        last_close = df.iloc[-1]["close"]
        floating_pnl = (last_close - buy_price) * position

    return trades, still_holding, floating_pnl, buy_idx if still_holding else None


def calc_stats(trades, floating_pnl):
    """计算统计指标"""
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
    }


def plot_etf_chart(df, trades, still_holding, last_buy_idx, code, name, strategy_name,
                   out_png, chart_pnl_pct):
    """绘制 K 线图, 只展示最近一次交易

    Args:
        df: 完整日线数据
        trades: 交易列表
        still_holding: 是否持仓
        last_buy_idx: 当前持仓的开仓索引 (None 表示最近完整交易)
        code/name: ETF 代码/名称
        strategy_name: 策略名称
        out_png: 输出路径
        chart_pnl_pct: 图表收益率
    """
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    import mplfinance as mpf
    import pandas as pd
    import matplotlib.pyplot as plt

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    pdf = df.set_index("date")[["open", "high", "low", "close", "volume"]].copy()
    pdf.columns = ["Open", "High", "Low", "Close", "Volume"]
    pdf = pdf.astype(float)

    # 决定展示范围: 展示最近一次完整交易 + 当前持仓(如有), 标2-3个三角
    mark_trades = []
    if still_holding and last_buy_idx is not None:
        # 当前持仓: 展示范围从最近一次完整交易的买入日(或当前开仓日前30天)开始
        if trades:
            last_trade = trades[-1]
            buy_dt = pd.to_datetime(last_trade["buy_date"])
            sell_dt = pd.to_datetime(last_trade["sell_date"])
            current_buy_dt = pdf.index[last_buy_idx]
            # 展示范围: 从上次交易买入日前30天 到 末尾
            buy_pos = pdf.index.get_loc(buy_dt)
            show_start = max(0, buy_pos - 30)
            show_pdf = pdf.iloc[show_start:]
            # 标3个点: 上次买入、上次卖出、当前买入
            if buy_dt in show_pdf.index:
                mark_trades.append(("buy", list(show_pdf.index).index(buy_dt)))
            if sell_dt in show_pdf.index:
                mark_trades.append(("sell", list(show_pdf.index).index(sell_dt)))
            if current_buy_dt in show_pdf.index:
                mark_trades.append(("buy", list(show_pdf.index).index(current_buy_dt)))
        else:
            # 无完整交易, 只标当前买入
            show_start = max(0, last_buy_idx - 30)
            show_pdf = pdf.iloc[show_start:]
            current_buy_dt = pdf.index[last_buy_idx]
            if current_buy_dt in show_pdf.index:
                mark_trades.append(("buy", list(show_pdf.index).index(current_buy_dt)))
    elif trades:
        # 空仓: 展示最近一次完整交易
        last_trade = trades[-1]
        buy_dt = pd.to_datetime(last_trade["buy_date"])
        buy_pos = pdf.index.get_loc(buy_dt)
        show_start = max(0, buy_pos - 30)
        show_pdf = pdf.iloc[show_start:]
        sell_dt = pd.to_datetime(last_trade["sell_date"])
        if buy_dt in show_pdf.index:
            mark_trades.append(("buy", list(show_pdf.index).index(buy_dt)))
        if sell_dt in show_pdf.index:
            mark_trades.append(("sell", list(show_pdf.index).index(sell_dt)))
    else:
        show_pdf = pdf.iloc[-60:]
        mark_trades = []

    mc = mpf.make_marketcolors(up="#d32f2f", down="#2e7d32", edge="inherit", wick="inherit")
    style = mpf.make_mpf_style(base_mpf_style="charles", marketcolors=mc,
                               rc={"font.sans-serif": ["Microsoft YaHea", "SimHei"],
                                   "axes.unicode_minus": False})
    fig, axes = mpf.plot(show_pdf, type="candle", style=style, figsize=(14, 8),
                         returnfig=True, tight_layout=True, warn_too_much_data=500)
    ax = axes[0]
    ax.yaxis.tick_left()
    ax.spines["right"].set_visible(False)

    for action, idx in mark_trades:
        row = show_pdf.iloc[idx]
        rng = row["High"] - row["Low"]
        if action == "buy":
            off = max(rng * 1.0, row["Low"] * 0.015)
            ax.scatter([idx], [row["Low"] - off], marker="^",
                       color="#d32f2f", s=120, zorder=10,
                       edgecolors="black", linewidths=0.8)
        else:
            off = max(rng * 1.0, row["High"] * 0.015)
            ax.scatter([idx], [row["High"] + off], marker="v",
                       color="#2e7d32", s=120, zorder=10,
                       edgecolors="black", linewidths=0.8)

    show_start_date = str(show_pdf.index[0].date())
    show_end_date = str(show_pdf.index[-1].date())
    title = (f"{code} {name}  {strategy_name}  {show_start_date}~{show_end_date}  "
             f"图表收益{chart_pnl_pct:+.2f}%")
    ax.set_title(title, fontsize=12, fontweight="bold")
    fig.savefig(out_png, dpi=100)
    plt.close(fig)


def generate_report(strategy_id, strategy_name, strategy_desc, etf_data, backtest_fn,
                   img_subdir):
    """生成单个策略的回测报告

    Args:
        strategy_id: 策略 ID (如 "double_ma")
        strategy_name: 策略名称
        strategy_desc: 策略描述
        etf_data: {code: (df, code, name)} 字典
        backtest_fn: 回测函数, 接收 df, 返回 (buy_signals, sell_signals)
        img_subdir: 图片子目录名

    Returns:
        list of dict: 每个 ETF 的汇总信息 (供 summary 用)
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    img_dir = os.path.join(OUTPUT_DIR, img_subdir)
    os.makedirs(img_dir, exist_ok=True)
    for f in os.listdir(img_dir):
        if f.endswith(".png"):
            try:
                os.remove(os.path.join(img_dir, f))
            except OSError:
                pass

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    results = []

    for code, (df, etf_code, name) in etf_data.items():
        buy_signals, sell_signals = backtest_fn(df)
        trades, still_holding, floating_pnl, last_buy_idx = make_trades_from_signals(
            df, buy_signals, sell_signals)
        stats = calc_stats(trades, floating_pnl)

        # 图表收益率 = 最近一次开仓到现在
        if still_holding and last_buy_idx is not None:
            last_close = df.iloc[-1]["close"]
            buy_price = df.iloc[last_buy_idx]["close"]
            chart_pnl_pct = (last_close - buy_price) / buy_price * 100
        elif trades:
            chart_pnl_pct = trades[-1]["pnl_pct"]
        else:
            chart_pnl_pct = 0.0

        result = {
            "code": code,
            "name": name,
            "df": df,
            "trades": trades,
            "still_holding": still_holding,
            "last_buy_idx": last_buy_idx,
            "chart_pnl_pct": chart_pnl_pct,
            **stats,
            "data_start": str(df.iloc[0]["date"]),
            "data_end": str(df.iloc[-1]["date"]),
            "data_rows": len(df),
        }
        results.append(result)

        print(f"  {code} {name}: 交易{stats['total_trades']}次, "
              f"胜率{stats['win_rate']:.1f}%, 收益{stats['total_return_pct']:+.2f}%"
              f"{' (持仓中)' if still_holding else ''}")

    # 生成 md
    out_path = os.path.join(OUTPUT_DIR, f"{strategy_id}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# {strategy_name} 回测报告\n\n")
        f.write(f"- 生成时间: {now}\n")
        f.write(f"- 策略: {strategy_desc}\n")
        f.write(f"- 初始资金: {INITIAL_CAPITAL} 元\n\n")

        f.write("## 汇总\n\n")
        f.write("| 代码 | 名称 | 数据区间 | 交易次数 | 盈利 | 亏损 | 胜率 | 总盈亏 | 收益率 | 最终资金 | 状态 |\n")
        f.write("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
        for r in results:
            status = "持仓中" if r["still_holding"] else "空仓"
            f.write(f"| {r['code']} | {r['name']} | {r['data_start']}~{r['data_end']} | "
                    f"{r['total_trades']} | {r['win_trades']} | {r['lose_trades']} | "
                    f"{r['win_rate']:.1f}% | {r['total_pnl']:.2f} | "
                    f"{r['total_return_pct']:+.2f}% | {r['final_capital']:.2f} | {status} |\n")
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
                # 如果当前持仓, 追加一行
                if r["still_holding"] and r["last_buy_idx"] is not None:
                    last_close = r["df"].iloc[-1]["close"]
                    buy_price = r["df"].iloc[r["last_buy_idx"]]["close"]
                    buy_date = str(r["df"].iloc[r["last_buy_idx"]]["date"])
                    hold_days = len(r["df"]) - 1 - r["last_buy_idx"]
                    floating_pnl = (last_close - buy_price) * (INITIAL_CAPITAL / buy_price)
                    floating_pct = (last_close - buy_price) / buy_price * 100
                    f.write(f"| {buy_date} | {buy_price:.4f} | 持仓中 | "
                            f"{last_close:.4f} | {hold_days} | {floating_pnl:.2f} | "
                            f"{floating_pct:+.2f}% |\n")
            else:
                if r["still_holding"] and r["last_buy_idx"] is not None:
                    f.write("| 买入日 | 买入价 | 卖出日 | 卖出价 | 持仓天数 | 盈亏 | 收益率 |\n")
                    f.write("| --- | --- | --- | --- | --- | --- | --- |\n")
                    last_close = r["df"].iloc[-1]["close"]
                    buy_price = r["df"].iloc[r["last_buy_idx"]]["close"]
                    buy_date = str(r["df"].iloc[r["last_buy_idx"]]["date"])
                    hold_days = len(r["df"]) - 1 - r["last_buy_idx"]
                    floating_pnl = (last_close - buy_price) * (INITIAL_CAPITAL / buy_price)
                    floating_pct = (last_close - buy_price) / buy_price * 100
                    f.write(f"| {buy_date} | {buy_price:.4f} | 持仓中 | "
                            f"{last_close:.4f} | {hold_days} | {floating_pnl:.2f} | "
                            f"{floating_pct:+.2f}% |\n")
                else:
                    f.write("无交易记录\n")
            f.write("\n")

        f.write("## K线图\n\n")
        for r in results:
            png_name = f"{r['code']}_{r['name']}.png"
            png_path = os.path.join(img_dir, png_name)
            try:
                plot_etf_chart(r["df"], r["trades"], r["still_holding"],
                               r["last_buy_idx"], r["code"], r["name"],
                               strategy_name, png_path, r["chart_pnl_pct"])
                f.write(f"### {r['code']} {r['name']}\n\n")
                f.write(f"![{r['code']} {r['name']}]({img_subdir}/{png_name})\n\n")
            except Exception as e:
                f.write(f"### {r['code']} {r['name']}\n\n[绘图失败: {e}]\n\n")

    print(f"报告: {out_path}")
    return results


def run_strategy(strategy_id, strategy_name, strategy_desc, backtest_fn):
    """运行单个策略的完整流程: 获取数据 → 回测 → 生成报告"""
    print(f"\n{'='*60}")
    print(f"策略: {strategy_name}")
    print(f"说明: {strategy_desc}")
    print(f"{'='*60}")

    etf_data = fetch_all_etf()
    if not etf_data:
        print("无数据, 跳过")
        return None

    img_subdir = f"{strategy_id}_img"
    results = generate_report(strategy_id, strategy_name, strategy_desc, etf_data,
                              backtest_fn, img_subdir)
    return results
