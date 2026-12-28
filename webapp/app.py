# -*- coding: utf-8 -*-
"""
dailyGetPrice 策略运行与结果查看 Web 界面
========================================
启动: python webapp/app.py
浏览器访问: http://127.0.0.1:5000

功能:
  - 股票/期货双主页, 单独或一键执行所有策略
  - 轮询式获取脚本运行日志(稳定可靠)
  - 在线查看生成的 md 结果文件
"""
import os
import sys
import json
import subprocess
import threading
import queue
import glob
import uuid
import time
import re
import urllib.parse
from flask import Flask, render_template, jsonify, request, send_file

# 强制 stdout/stderr 用 utf-8 (解决 Windows 控制台中文乱码)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

app = Flask(__name__)

PYTHON = sys.executable

STOCKS_DIR = os.path.join(BASE_DIR, "strategy_stocks")
FUTURES_DIR = os.path.join(BASE_DIR, "strategy_futures")
ETF_DIR = os.path.join(BASE_DIR, "strategy_etf")
STOCKS_OUT = os.path.join(BASE_DIR, "output_stocks")
FUTURES_OUT = os.path.join(BASE_DIR, "output_futures")
ETF_OUT = os.path.join(BASE_DIR, "output_etf")
FUTURES_PATTERN_OUT = os.path.join(BASE_DIR, "strategy_futures_output")
CONS_CSV = os.path.join(STOCKS_DIR, "1000_2000_stocks.xlsx")

# 全局任务表: task_id -> {queue, done, error, start_time, name, tab, is_all, sid}
TASKS = {}
TASKS_LOCK = threading.Lock()

# 每个 tab 当前正在运行的任务 (task_id): "stocks" -> task_id, "futures" -> task_id
RUNNING = {"stocks": None, "futures": None, "etf": None}
RUNNING_LOCK = threading.Lock()

STOCK_STRATEGIES = [
    {
        "id": "beyond_daily20",
        "name": "突破20日新高(含涨停基因)",
        "script": "get_beyond_daily20.py",
        "args": [CONS_CSV] if os.path.exists(CONS_CSV) else [],
        "md": "beyond_daily20.md",
        "shared_data": True,
        "lookback": 110,
    },
    {
        "id": "beyond_daily20_2",
        "name": "突破20日新高(无涨停基因)",
        "script": "get_beyond_daily20_2.py",
        "args": [CONS_CSV] if os.path.exists(CONS_CSV) else [],
        "md": "beyond_daily20_2.md",
        "shared_data": True,
        "lookback": 80,
    },
    {
        "id": "limit_up_then_down",
        "name": "前5日涨停后回调8%",
        "script": "get_limit_up_then_down.py",
        "args": [CONS_CSV] if os.path.exists(CONS_CSV) else [],
        "md": "limit_up_then_down.md",
        "shared_data": True,
        "lookback": 90,
    },
    {
        "id": "new_low_60",
        "name": "近60日收盘价新低",
        "script": "get_new_low_60.py",
        "args": [CONS_CSV] if os.path.exists(CONS_CSV) else [],
        "md": "new_low_60.md",
        "shared_data": True,
        "lookback": 130,
    },
]

GET_PRICE_FUTURES_DEP = {
    "id": "get_price_futures",
    "name": "期货日线数据获取(前置)",
    "script": "get_price_futures.py",
    "args": [],
    "md": None,
}

FUTURES_STRATEGIES = [
    {
        "id": "pattern_fullscan",
        "name": "K线形态扫描",
        "script": "pattern_fullscan_futures.py",
        "args": [],
        "md": "fullscan_index.md",
        "md_dir": os.path.join(FUTURES_PATTERN_OUT, "fullscan"),
        "needs_latest_csv": True,
        "deps": [GET_PRICE_FUTURES_DEP],
    },
    {
        "id": "daily_20_latest_open",
        "name": "海龟最新开仓信号",
        "script": "daily_20_latest_open_futures.py",
        "args": [],
        "md": "latest_open.md",
        "md_dir": os.path.join(FUTURES_PATTERN_OUT, "latest_open"),
        "needs_latest_csv": True,
        "deps": [GET_PRICE_FUTURES_DEP],
    },
    {
        "id": "extreme_60",
        "name": "近60日极值附近",
        "script": "extreme_60_futures.py",
        "args": [],
        "md": "extreme_60_futures.md",
        "md_dir": os.path.join(FUTURES_PATTERN_OUT, "extreme_60"),
        "needs_latest_csv": True,
        "deps": [GET_PRICE_FUTURES_DEP],
    },
]

ETF_STRATEGIES = [
    {
        "id": "etf_summary",
        "name": "ETF策略汇总(跑全部10个策略)",
        "script": "run_all_strategies.py",
        "args": [],
        "md": "etf_summary.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "01_double_ma",
        "name": "双均线趋势策略",
        "script": "01_double_ma.py",
        "args": [],
        "md": "01_double_ma.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "06_macd_trend",
        "name": "MACD趋势策略",
        "script": "06_macd_trend.py",
        "args": [],
        "md": "06_macd_trend.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "29_adx_trend_filter",
        "name": "ADX趋势过滤策略",
        "script": "29_adx_trend_filter.py",
        "args": [],
        "md": "29_adx_trend_filter.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "30_supertrend",
        "name": "SuperTrend超级趋势策略",
        "script": "30_supertrend.py",
        "args": [],
        "md": "30_supertrend.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "18_parabolic_sar",
        "name": "抛物线SAR策略",
        "script": "18_parabolic_sar.py",
        "args": [],
        "md": "18_parabolic_sar.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "02_boll_breakout",
        "name": "布林带突破策略",
        "script": "02_boll_breakout.py",
        "args": [],
        "md": "02_boll_breakout.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "67_squeeze_channel_breakout",
        "name": "窄幅压缩突破策略",
        "script": "67_squeeze_channel_breakout.py",
        "args": [],
        "md": "67_squeeze_channel_breakout.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "03_rsi_mean_reversion",
        "name": "RSI均值回归策略",
        "script": "03_rsi_mean_reversion.py",
        "args": [],
        "md": "03_rsi_mean_reversion.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "11_mean_reversion_zscore",
        "name": "Z-Score均值回归策略",
        "script": "11_mean_reversion_zscore.py",
        "args": [],
        "md": "11_mean_reversion_zscore.md",
        "md_dir": ETF_OUT,
    },
    {
        "id": "28_obv_trend",
        "name": "OBV能量潮趋势策略",
        "script": "28_obv_trend.py",
        "args": [],
        "md": "28_obv_trend.md",
        "md_dir": ETF_OUT,
    },
]


def _find_latest_futures_csv():
    pattern = os.path.join(FUTURES_OUT, "futures_main_daily_*.csv")
    files = glob.glob(pattern)
    if not files:
        return None
    files.sort(reverse=True)
    return files[0]


def _resolve_chain(strategy):
    chain = []
    for d in strategy.get("deps", []):
        chain.append(d)
    chain.append(strategy)
    return chain


def _worker(task_id, strategies, base_dir):
    """后台线程: 依次执行策略, 日志推入队列"""
    q = TASKS[task_id]["queue"]
    try:
        seen = set()
        for s in strategies:
            chain = _resolve_chain(s)
            for step in chain:
                if id(step) in seen:
                    continue
                seen.add(id(step))
                q.put(f"\n{'='*60}\n>>> 运行: {step['name']} ({step['script']})\n{'='*60}\n")
                args = list(step.get("args", []))
                if step.get("needs_latest_csv"):
                    csv = _find_latest_futures_csv()
                    if csv:
                        args = [csv]
                    else:
                        q.put("[跳过] 未找到 futures_main_daily_*.csv\n")
                        continue
                cmd = [PYTHON, step["script"]] + args
                q.put(f"$ {' '.join(cmd)}\n")
                try:
                    proc = subprocess.Popen(
                        cmd, cwd=base_dir,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, encoding="utf-8", errors="replace", bufsize=1,
                        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
                    for line in iter(proc.stdout.readline, ""):
                        q.put(line)
                    proc.wait()
                    q.put(f"\n[退出码 {proc.returncode}]\n")
                except Exception as e:
                    q.put(f"\n[执行异常] {e}\n")
        q.put("__DONE__")
    except Exception as e:
        q.put(f"\n[worker 异常] {e}\n")
        q.put("__DONE__")
    finally:
        TASKS[task_id]["done"] = True
        tab = TASKS[task_id].get("tab")
        if tab:
            with RUNNING_LOCK:
                if RUNNING.get(tab) == task_id:
                    RUNNING[tab] = None


def _worker_shared_stocks(task_id, strategies):
    """股票共享数据 worker: 先抓一次数据, 多策略共用, 避免重复抓取"""
    q = TASKS[task_id]["queue"]
    try:
        import io
        import contextlib
        buf = io.StringIO()

        # 1. 一次性抓取所有股票数据 (取最大 lookback) - 进度直接推队列
        max_lookback = max((s.get("lookback", 90) for s in strategies), default=110)
        q.put(f"\n{'='*60}\n>>> 一次性抓取股票数据 (lookback={max_lookback}天)\n{'='*60}\n")
        sys.path.insert(0, STOCKS_DIR)
        from _stock_data import fetch_all_stocks, load_cons
        codes, name_dict = load_cons()
        total = len(codes)
        q.put(f"  共 {total} 只成分股, 开始抓取...\n")

        def progress_cb(done, tot, code, name, ok):
            if done % 50 == 0 or done == tot:
                q.put(f"  [{done}/{tot}] 已抓取 {done} 只\n")

        stock_data = fetch_all_stocks(lookback_days=max_lookback, progress_cb=progress_cb)
        q.put(f"  抓取完成: {len(stock_data)}/{total} 只有数据\n")

        # 2. 依次运行策略, 共享数据 - print 重定向到 buf, 每个策略完成后推队列
        import importlib.util
        with contextlib.redirect_stdout(buf):
            for s in strategies:
                print(f"\n{'='*60}\n>>> 运行: {s['name']} ({s['script']})\n{'='*60}\n")
                script_path = os.path.join(STOCKS_DIR, s["script"])
                print(f"$ python {s['script']} {s.get('args', [])}")
                try:
                    mod_name = s["script"].replace(".py", "")
                    spec = importlib.util.spec_from_file_location(mod_name, script_path)
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    fn_name = "run_" + mod_name[4:] if mod_name.startswith("get_") else "run_" + mod_name
                    run_fn = getattr(mod, fn_name)
                    cons_arg = s.get("args", [None])[0] if s.get("args") else None
                    run_fn(cons_arg, stock_data=stock_data)
                    print(f"\n[完成]")
                except Exception as e:
                    import traceback
                    print(f"\n[执行异常] {e}")
                    print(traceback.format_exc())

                # 把缓冲区内容推入队列, 然后清空
                q.put(buf.getvalue())
                buf.truncate(0)
                buf.seek(0)

        q.put("__DONE__")
    except Exception as e:
        import traceback
        q.put(f"\n[worker 异常] {e}\n")
        q.put(traceback.format_exc())
        q.put("__DONE__")
    finally:
        TASKS[task_id]["done"] = True
        with RUNNING_LOCK:
            if RUNNING.get("stocks") == task_id:
                RUNNING["stocks"] = None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/strategies")
def api_strategies():
    return jsonify({
        "stocks": [{"id": s["id"], "name": s["name"], "script": s["script"],
                    "md": s.get("md")} for s in STOCK_STRATEGIES],
        "futures": [{"id": s["id"], "name": s["name"], "script": s["script"],
                     "md": s.get("md")} for s in FUTURES_STRATEGIES],
        "etf": [{"id": s["id"], "name": s["name"], "script": s["script"],
                 "md": s.get("md")} for s in ETF_STRATEGIES],
    })


@app.route("/api/start/<tab>/<sid>")
def api_start_one(tab, sid):
    """启动单个策略, 返回 task_id"""
    if tab == "stocks":
        strategies = STOCK_STRATEGIES
        base_dir = STOCKS_DIR
    elif tab == "futures":
        strategies = FUTURES_STRATEGIES
        base_dir = FUTURES_DIR
    elif tab == "etf":
        strategies = ETF_STRATEGIES
        base_dir = ETF_DIR
    else:
        return jsonify({"error": "unknown tab"}), 400

    target = next((s for s in strategies if s["id"] == sid), None)
    if not target:
        return jsonify({"error": "strategy not found"}), 404

    # 股票: 单独执行也用共享 worker (一次抓数据 + 1 个策略分析)
    if tab == "stocks":
        with RUNNING_LOCK:
            existing_tid = RUNNING.get(tab)
            if existing_tid and not TASKS.get(existing_tid, {}).get("done", True):
                existing_task = TASKS.get(existing_tid, {})
                # 如果该策略已在跑, 直接返回现有 task_id
                if (existing_task.get("is_all") or existing_task.get("sid") == sid):
                    return jsonify({"task_id": existing_tid, "name": target["name"],
                                    "skipped": True})
                # 其他策略在跑, 仍允许启动新共享 worker (各自抓数据, 互不干扰)
        task_id = str(uuid.uuid4())[:8]
        with TASKS_LOCK:
            TASKS[task_id] = {
                "queue": queue.Queue(),
                "done": False,
                "error": None,
                "start_time": time.time(),
                "name": target["name"],
                "tab": tab,
                "is_all": False,
                "sid": sid,
            }
        with RUNNING_LOCK:
            RUNNING[tab] = task_id
        t = threading.Thread(target=_worker_shared_stocks,
                             args=(task_id, [target]), daemon=True)
        t.start()
        return jsonify({"task_id": task_id, "name": target["name"]})

    # 期货: 用普通 worker (subprocess)
    task_id = str(uuid.uuid4())[:8]
    with TASKS_LOCK:
        TASKS[task_id] = {
            "queue": queue.Queue(),
            "done": False,
            "error": None,
            "start_time": time.time(),
            "name": target["name"],
            "tab": tab,
            "is_all": False,
            "sid": sid,
        }
    with RUNNING_LOCK:
        RUNNING[tab] = task_id
    t = threading.Thread(target=_worker, args=(task_id, [target], base_dir), daemon=True)
    t.start()
    return jsonify({"task_id": task_id, "name": target["name"]})


@app.route("/api/start_all/<tab>")
def api_start_all(tab):
    """启动某页所有策略:
    - 股票: 用共享数据 worker, 一次抓取 + 3 策略复用, 返回单 task_id
    - 期货: 每个策略独立 task (deps 自动先跑 get_price_futures)
    - ETF: 每个策略独立 task
    """
    if tab == "stocks":
        strategies = STOCK_STRATEGIES
        base_dir = STOCKS_DIR
    elif tab == "futures":
        strategies = FUTURES_STRATEGIES
        base_dir = FUTURES_DIR
    elif tab == "etf":
        strategies = ETF_STRATEGIES
        base_dir = ETF_DIR
    else:
        return jsonify({"error": "unknown tab"}), 400

    # 股票: 用共享数据 worker (一次抓取, 多策略复用)
    if tab == "stocks":
        # 检查是否已有任务在跑 (单独或一键)
        with RUNNING_LOCK:
            existing_tid = RUNNING.get(tab)
        if existing_tid and not TASKS.get(existing_tid, {}).get("done", True):
            existing_task = TASKS.get(existing_tid, {})
            # 如果是同一个一键执行在跑, 返回 skipped
            if existing_task.get("is_all"):
                return jsonify({
                    "tasks": [{"sid": s["id"], "name": s["name"], "skipped": True,
                               "task_id": existing_tid} for s in strategies],
                    "name": "一键执行(共享数据)",
                    "shared": True,
                    "task_id": existing_tid,
                    "skipped": True,
                })
            # 如果是单独任务在跑, 启动新共享 worker 跑剩余策略 (各自抓数据)
        task_id = str(uuid.uuid4())[:8]
        with TASKS_LOCK:
            TASKS[task_id] = {
                "queue": queue.Queue(),
                "done": False,
                "error": None,
                "start_time": time.time(),
                "name": "一键执行(共享数据)",
                "tab": tab,
                "is_all": True,
                "sid": None,
            }
        with RUNNING_LOCK:
            RUNNING[tab] = task_id
        t = threading.Thread(target=_worker_shared_stocks,
                             args=(task_id, strategies), daemon=True)
        t.start()
        return jsonify({
            "tasks": [{"sid": s["id"], "name": s["name"], "skipped": False,
                       "task_id": task_id} for s in strategies],
            "name": "一键执行(共享数据)",
            "shared": True,
            "task_id": task_id,
        })

    # 期货: 每个策略独立 task
    results = []
    with RUNNING_LOCK:
        existing_tid = RUNNING.get(tab)
    for s in strategies:
        is_running = False
        if existing_tid and not TASKS.get(existing_tid, {}).get("done", True):
            existing_task = TASKS.get(existing_tid, {})
            if (existing_task.get("is_all") or existing_task.get("sid") == s["id"]):
                is_running = True
        if is_running:
            results.append({"sid": s["id"], "name": s["name"], "skipped": True,
                            "task_id": existing_tid})
            continue
        task_id = str(uuid.uuid4())[:8]
        with TASKS_LOCK:
            TASKS[task_id] = {
                "queue": queue.Queue(),
                "done": False,
                "error": None,
                "start_time": time.time(),
                "name": s["name"],
                "tab": tab,
                "is_all": False,
                "sid": s["id"],
            }
        with RUNNING_LOCK:
            RUNNING[tab] = task_id
        t = threading.Thread(target=_worker, args=(task_id, [s], base_dir), daemon=True)
        t.start()
        results.append({"sid": s["id"], "name": s["name"], "skipped": False,
                        "task_id": task_id})
    return jsonify({"tasks": results, "name": "一键执行"})


@app.route("/api/running")
def api_running():
    """返回各 tab 当前正在运行的任务信息 (供刷新后恢复)"""
    result = {"stocks": None, "futures": None, "etf": None}
    with RUNNING_LOCK:
        for tab in ("stocks", "futures", "etf"):
            tid = RUNNING.get(tab)
            if tid and not TASKS.get(tid, {}).get("done", True):
                task = TASKS.get(tid, {})
                result[tab] = {
                    "task_id": tid,
                    "name": task.get("name", ""),
                    "is_all": task.get("is_all", False),
                    "sid": task.get("sid"),
                    "elapsed": round(time.time() - task.get("start_time", time.time()), 1),
                }
    return jsonify(result)


@app.route("/api/poll/<task_id>")
def api_poll(task_id):
    """轮询获取任务日志, 返回新日志行和状态"""
    with TASKS_LOCK:
        task = TASKS.get(task_id)
    if not task:
        return jsonify({"error": "task not found"}), 404

    lines = []
    q = task["queue"]
    while True:
        try:
            item = q.get_nowait()
        except queue.Empty:
            break
        if item == "__DONE__":
            break
        lines.append(item)

    return jsonify({
        "lines": lines,
        "done": task["done"],
        "elapsed": round(time.time() - task["start_time"], 1),
    })


@app.route("/api/results/<tab>")
def api_results(tab):
    files = []
    if tab == "stocks":
        if os.path.isdir(STOCKS_OUT):
            for f in sorted(os.listdir(STOCKS_OUT)):
                if f.endswith(".md"):
                    p = os.path.join(STOCKS_OUT, f)
                    files.append({"name": f, "path": p,
                                  "mtime": int(os.path.getmtime(p)),
                                  "size": os.path.getsize(p)})
    elif tab == "futures":
        fs_dir = os.path.join(FUTURES_PATTERN_OUT, "fullscan")
        if os.path.isdir(fs_dir):
            for f in sorted(os.listdir(fs_dir)):
                if f.endswith(".md"):
                    p = os.path.join(fs_dir, f)
                    files.append({"name": f"形态扫描/{f}", "path": p,
                                  "mtime": int(os.path.getmtime(p)),
                                  "size": os.path.getsize(p)})
        lo_dir = os.path.join(FUTURES_PATTERN_OUT, "latest_open")
        if os.path.isdir(lo_dir):
            for f in sorted(os.listdir(lo_dir)):
                if f.endswith(".md"):
                    p = os.path.join(lo_dir, f)
                    files.append({"name": f"海龟开仓/{f}", "path": p,
                                  "mtime": int(os.path.getmtime(p)),
                                  "size": os.path.getsize(p)})
        ex_dir = os.path.join(FUTURES_PATTERN_OUT, "extreme_60")
        if os.path.isdir(ex_dir):
            for f in sorted(os.listdir(ex_dir)):
                if f.endswith(".md"):
                    p = os.path.join(ex_dir, f)
                    files.append({"name": f"极值附近/{f}", "path": p,
                                  "mtime": int(os.path.getmtime(p)),
                                  "size": os.path.getsize(p)})
    elif tab == "etf":
        if os.path.isdir(ETF_OUT):
            for f in sorted(os.listdir(ETF_OUT)):
                if f.endswith(".md"):
                    p = os.path.join(ETF_OUT, f)
                    files.append({"name": f, "path": p,
                                  "mtime": int(os.path.getmtime(p)),
                                  "size": os.path.getsize(p)})
    files.sort(key=lambda x: -x["mtime"])
    return jsonify({"files": files})


@app.route("/api/md")
def api_md():
    path = request.args.get("path", "")
    if not path or not os.path.isabs(path):
        return jsonify({"error": "invalid path"}), 400
    try:
        common = os.path.commonpath([os.path.abspath(path), BASE_DIR])
    except ValueError:
        return jsonify({"error": "invalid path"}), 400
    if common != BASE_DIR:
        return jsonify({"error": "path outside base"}), 400
    if not os.path.isfile(path):
        return jsonify({"error": "not found"}), 404
    try:
        with open(path, encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    # 把 md 里的相对路径图片转成 /api/preview_image?path=<绝对路径> 的可访问 URL
    md_dir = os.path.dirname(path)
    def _replace_img(m):
        alt = m.group(1)
        src = m.group(2)
        if src.startswith(("http://", "https://", "data:")):
            return m.group(0)
        if os.path.isabs(src):
            full = src
        else:
            full = os.path.normpath(os.path.join(md_dir, src))
        esc = urllib.parse.quote(full, safe="")
        return f"![{alt}](/api/preview_image?path={esc})"
    content = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _replace_img, content)
    return jsonify({"content": content, "path": path})


@app.route("/api/preview_image")
def api_preview_image():
    path = request.args.get("path", "")
    if not path or not os.path.isabs(path):
        return jsonify({"error": "invalid path"}), 400
    try:
        common = os.path.commonpath([os.path.abspath(path), BASE_DIR])
    except ValueError:
        return jsonify({"error": "invalid path"}), 400
    if common != BASE_DIR:
        return jsonify({"error": "path outside base"}), 400
    if not os.path.isfile(path):
        return jsonify({"error": "not found"}), 404
    import mimetypes
    mime, _ = mimetypes.guess_type(path)
    if not mime:
        mime = "image/png"
    return send_file(path, mimetype=mime)


if __name__ == "__main__":
    print("=" * 60)
    print("dailyGetPrice 策略运行平台")
    print("=" * 60)
    print(f"工作目录: {BASE_DIR}")
    print(f"Python:   {PYTHON}")
    print(f"访问地址: http://127.0.0.1:5000")
    print("=" * 60)

    # 关闭 Flask 的请求日志 (终端不再输出 GET/POST 日志, 避免滚动闪屏)
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    # 后台延迟 1.5 秒后自动打开浏览器
    import threading
    import webbrowser
    def _open_browser():
        time.sleep(1.5)
        try:
            webbrowser.open("http://127.0.0.1:5000")
        except Exception:
            pass
    threading.Thread(target=_open_browser, daemon=True).start()

    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
