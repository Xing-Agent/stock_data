# -*- coding: utf-8 -*-
"""《1073》跑批-6：回测底座。口径写死，同样的输入跑多少遍都是同一个结果。

大白话：用户说「某只票按某个规矩买、某个规矩卖，过去几年赚多少」，模型不许自己写代码算，只能调这个脚本。
进场信号（哪些天该买）由别的文件给（跑批-5 的 backtest_rules.py），或者直接传日期；这里只管「怎么成交、怎么卖、怎么算账」。

口径（写死，每次都在「中文」里交代一句）：
  · 信号在当天收盘定，第二天开盘买。最后一根 K 线上的信号没有第二天，不成交。
  · 默认一次只拿一笔：手上的还没卖，新信号不算（allow_overlap=true 时允许同时拿几笔，最多 max_positions 笔，默认 5，每笔用当时账户的 1/5）。
  · 每次买、每次卖各扣 0.05%（手续费加滑点）。
  · 收益连着乘：账户每天按收盘价记一次账，总收益、年化、最深回撤都从这条账户线算；一次只拿一笔时，等于每笔收益连乘。
  · 价格按拆股复权（平台给了拆股记录才折）；分红没算进去（日线里没有分红）。
  · 出场可以叠着用，谁先到用谁：
      止损（百分比或几倍 ATR，ATR 用信号那天为止的 14 天）——盘中碰到就按止损价卖，开盘就跳到止损下面按开盘价卖；
      到目标（百分比或几倍 ATR）——盘中碰到按目标价卖，开盘就跳过去按开盘价卖；同一天止损和目标都碰到，按先碰止损算（保守）；
      拿 N 天 / 最多拿 N 天——进场那天算第 1 天，第 N 天收盘卖；
      收盘跌破某条均线——那天收盘看到，第二天开盘卖。
    什么出场都没给时，默认「拿 20 个交易日」，并在「中文」里说明。
  · 数据最后一天还没卖的，按最后一根收盘价算，标「还没卖」。
  · 「今天」= 数据里最后一根 K 线的日期；不用电脑时间，不用随机数（对照组用写死种子的自带随机数，每次一样）。
对照：随机挑同样多的日子当信号，其余规则一模一样，重抽 100 次，看本策略排在第几。

入口：
  run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None)  —— 给别的脚本用
  main(data, params)  —— 给卡用，接口同 tool_calc.py
params：
  signals / entry_dates   进场信号的日期列表（YYYY-MM-DD）
  rule, rule_args         或者用 backtest_rules.py 里的规则名和参数（那个文件在的时候）
  exit                    {"hold_days": 5, "max_days": 20, "stop_pct": 8, "stop_atr": 2, "target_pct": 20, "target_atr": 3, "exit_below_ma": 50}（也可以直接放在 params 顶层）
  start, end              只看这段时间里的信号（账户也从 start 算起）
  as_of                   只用这一天及以前的数
  allow_overlap, max_positions
"""
import json, os, sys

try:
    import key_levels as K
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills_v2", "xing-ta-master", "scripts"))
    import key_levels as K

COST = 0.0005          # 每次买、每次卖各扣 0.05%
ATR_N = 14
RANDOM_REPS = 100
RANDOM_SEED = 20211231
TRADE_LIST_MAX = 30
DEFAULT_HOLD = 20
口径 = ("每笔算法：信号当天收盘定、第二天开盘买；%s；每次买卖各扣 0.05%%；收益连着乘（账户每天按收盘记账）；价格按拆股复权，分红没算；"
      "同一天止损和目标都碰到按先碰止损算。")


def r2(x):
    return None if x is None else round(float(x), 2)


def _pct(x):
    return "%+.2f%%" % (x * 100)


# ---------------------------------------------------------------- 写死的随机数（对照组用）
class _Rng:
    """64 位线性同余，自己写的，跟 Python 版本无关，同一个种子永远同一串数。"""
    def __init__(self, seed):
        self.x = (int(seed) * 6364136223846793005 + 1442695040888963407) % (1 << 64)

    def below(self, n):
        self.x = (self.x * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        return (self.x >> 33) % n

    def sample(self, pool, k):
        pool = list(pool); k = min(k, len(pool))
        for i in range(k):
            j = i + self.below(len(pool) - i)
            pool[i], pool[j] = pool[j], pool[i]
        return sorted(pool[:k])


# ---------------------------------------------------------------- 小零件
def _d(b):
    return b["date"][:10]


def _atr_at(bars, i, n=ATR_N):
    lo = max(0, i - n + 1); trs = []
    for j in range(lo, i + 1):
        pc = bars[j - 1]["close"] if j else bars[j]["close"]
        b = bars[j]; trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    return sum(trs) / len(trs)


def _ma_series(closes, n):
    out = [None] * len(closes); s = 0.0
    for i, c in enumerate(closes):
        s += c
        if i >= n:
            s -= closes[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _norm_exit(ex):
    ex = dict(ex or {}); out = {}
    for k in ("hold_days", "max_days", "exit_below_ma"):
        if ex.get(k) not in (None, "", 0, "0"):
            out[k] = int(float(ex[k]))
    for k in ("stop_pct", "stop_atr", "target_pct", "target_atr"):
        if ex.get(k) not in (None, "", 0, "0"):
            out[k] = abs(float(ex[k]))
    return out


def _exit_words(ex):
    w = []
    if "stop_pct" in ex: w.append("跌 %s%% 止损" % r2(ex["stop_pct"]))
    if "stop_atr" in ex: w.append("跌 %s 个 ATR 止损" % r2(ex["stop_atr"]))
    if "target_pct" in ex: w.append("涨 %s%% 止盈" % r2(ex["target_pct"]))
    if "target_atr" in ex: w.append("涨 %s 个 ATR 止盈" % r2(ex["target_atr"]))
    if "exit_below_ma" in ex: w.append("收盘跌破 %d 日均线第二天开盘卖" % ex["exit_below_ma"])
    if "hold_days" in ex: w.append("拿 %d 天（进场那天算第 1 天）收盘卖" % ex["hold_days"])
    if "max_days" in ex: w.append("最多拿 %d 天" % ex["max_days"])
    return "、".join(w) + ("，谁先到用谁" if len(w) > 1 else "")


def _signal_index(bars, sig):
    """信号可以是：和 bars 一样长的真假列表；下标列表；日期列表；或者一个吃 bars 吐这些的函数。返回下标集合。"""
    if callable(sig):
        sig = sig(bars)
    if sig is None:
        return set()
    sig = list(sig)
    if sig and all(isinstance(x, bool) for x in sig):
        return {i for i, x in enumerate(sig[:len(bars)]) if x}
    pos = {_d(b): i for i, b in enumerate(bars)}
    out = set()
    for x in sig:
        if isinstance(x, bool):
            continue
        if isinstance(x, int):
            if 0 <= x < len(bars): out.add(x)
        elif isinstance(x, dict) and (x.get("date") or x.get("日期")):
            i = pos.get(str(x.get("date") or x.get("日期"))[:10]); out.add(i) if i is not None else None
        else:
            i = pos.get(str(x)[:10]); out.add(i) if i is not None else None
    return out


# ---------------------------------------------------------------- 核心：模拟
def _simulate(bars, sig_idx, ex, allow_overlap, max_positions, i0, i1):
    """在 bars[i0..i1] 这段里跑。返回 (逐笔, 每天账户值, 没成交的信号数)。"""
    slots = max(1, int(max_positions)) if allow_overlap else 1
    closes = [b["close"] for b in bars]
    ma = _ma_series(closes, ex["exit_below_ma"]) if "exit_below_ma" in ex else None
    cash = 1.0; pos = []; trades = []; eq = []; 跳过 = 0
    sig = sorted(i for i in sig_idx if i0 <= i <= i1)
    sig_set = set(sig)
    for t in range(i0, i1 + 1):
        b = bars[t]
        # 1) 开盘：先处理昨天定下的「第二天开盘卖」，再处理开盘跳空碰止损 / 目标，再开新仓
        still = []
        for p in pos:
            if p.get("sell_open") == t:
                px = b["open"]; cash += p["sh"] * px * (1 - COST); p.update(out_i=t, out_px=px, how="跌破%d日均线" % ex["exit_below_ma"]); trades.append(p)
            else:
                still.append(p)
        pos = still
        if t - 1 in sig_set and t - 1 >= i0:
            if (not allow_overlap and pos) or len(pos) >= slots or b["open"] <= 0:
                跳过 += 1
            else:
                eq_now = cash + sum(p["sh"] * bars[t - 1]["close"] for p in pos)
                alloc = min(cash, eq_now / slots)
                px = b["open"]; sh = alloc / (px * (1 + COST)); cash -= alloc
                a = _atr_at(bars, t - 1)
                stop = None; tgt = None
                if "stop_pct" in ex: stop = px * (1 - ex["stop_pct"] / 100.0)
                if "stop_atr" in ex:
                    s2 = px - ex["stop_atr"] * a; stop = s2 if stop is None else max(stop, s2)
                if "target_pct" in ex: tgt = px * (1 + ex["target_pct"] / 100.0)
                if "target_atr" in ex:
                    t2 = px + ex["target_atr"] * a; tgt = t2 if tgt is None else min(tgt, t2)
                days = [ex[k] for k in ("hold_days", "max_days") if k in ex]
                pos.append({"sig_i": t - 1, "in_i": t, "in_px": px, "sh": sh, "stop": stop, "tgt": tgt, "last_day": t + min(days) - 1 if days else None,
                            "alloc": alloc})
        # 2) 盘中和收盘
        still = []
        for p in pos:
            px = how = None
            o, h, l, c = b["open"], b["high"], b["low"], b["close"]
            if p["stop"] is not None and t > p["in_i"] and o <= p["stop"]:
                px, how = o, "止损（开盘跳空）"
            elif p["tgt"] is not None and t > p["in_i"] and o >= p["tgt"]:
                px, how = o, "到目标（开盘跳空）"
            elif p["stop"] is not None and l <= p["stop"]:
                px, how = p["stop"], "止损"
            elif p["tgt"] is not None and h >= p["tgt"]:
                px, how = p["tgt"], "到目标"
            elif p["last_day"] is not None and t >= p["last_day"]:
                px, how = c, "拿满天数"
            if px is not None:
                cash += p["sh"] * px * (1 - COST); p.update(out_i=t, out_px=px, how=how); trades.append(p); continue
            if ma is not None and ma[t] is not None and c < ma[t] and "sell_open" not in p:
                if t + 1 <= i1:
                    p["sell_open"] = t + 1
            still.append(p)
        pos = still
        eq.append(cash + sum(p["sh"] * b["close"] for p in pos))
    for p in pos:   # 数据到头还没卖
        p.update(out_i=i1, out_px=bars[i1]["close"], how="还没卖（按最后收盘价算）"); trades.append(p)
    for p in trades:
        p["ret"] = p["out_px"] * (1 - COST) / (p["in_px"] * (1 + COST)) - 1
    trades.sort(key=lambda p: (p["in_i"], p["sig_i"]))
    return trades, eq, 跳过


def _stats(bars, trades, eq, i0, i1):
    n = len(trades); rets = [p["ret"] for p in trades]
    win = [r for r in rets if r > 0]; loss = [r for r in rets if r < 0]
    yrs = max((_date(bars[i1]) - _date(bars[i0])).days / 365.25, 1e-9)
    tot = eq[-1] - 1
    cagr = eq[-1] ** (1 / yrs) - 1 if eq[-1] > 0 and yrs >= 0.5 else None
    peak = eq[0]; pk_i = i0; mdd = 0.0; mdd_a = mdd_b = i0
    for k, v in enumerate(eq):
        if v > peak: peak, pk_i = v, i0 + k
        dd = v / peak - 1
        if dd < mdd: mdd, mdd_a, mdd_b = dd, pk_i, i0 + k
    yearly = {}; prev = 1.0; cur_y = None
    for k, v in enumerate(eq):
        y = _d(bars[i0 + k])[:4]
        if cur_y is None: cur_y = y
        if y != cur_y:
            yearly[cur_y] = eq[k - 1] / prev - 1; prev = eq[k - 1]; cur_y = y
    yearly[cur_y] = eq[-1] / prev - 1
    return {"笔数": n, "胜率": (len(win) / n) if n else None, "每笔平均": (sum(rets) / n) if n else None,
            "总收益": tot, "年化": cagr, "最深回撤": mdd, "最深回撤从": _d(bars[mdd_a]), "最深回撤到": _d(bars[mdd_b]),
            "利润因子": (sum(win) / -sum(loss)) if loss else (None if not win else float("inf")),
            "最好一笔": max(rets) if rets else None, "最差一笔": min(rets) if rets else None, "逐年": yearly,
            "平均拿几天": (sum(p["out_i"] - p["in_i"] + 1 for p in trades) / n) if n else None}


def _date(b):
    import datetime as _dt
    return _dt.date.fromisoformat(_d(b))


def run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None, with_random=True):
    """回测底座的干净入口。bars 要已经复权、按日期排好（main 会帮你做）。返回 dict（数字），中文由 main 拼。"""
    ex = _norm_exit(exit_rule); 默认 = False
    if not ex:
        ex = {"hold_days": DEFAULT_HOLD}; 默认 = True
    i0 = 0; i1 = len(bars) - 1
    if start:
        i0 = next((i for i, b in enumerate(bars) if _d(b) >= str(start)[:10]), len(bars))
    if end:
        i1 = max((i for i, b in enumerate(bars) if _d(b) <= str(end)[:10]), default=-1)
    if i1 - i0 < 1:
        return {"error": "这段时间里没有 K 线"}
    sig = _signal_index(bars, entry_signal)
    in_win = sorted(i for i in sig if i0 <= i <= i1)
    尾 = [i for i in in_win if i == i1]
    trades, eq, 跳过 = _simulate(bars, set(in_win), ex, allow_overlap, max_positions, i0, i1)
    st = _stats(bars, trades, eq, i0, i1)
    out = {"出场": ex, "出场是默认": 默认, "一次只拿一笔": not allow_overlap, "最多同时几笔": (max_positions if allow_overlap else 1),
           "起": _d(bars[i0]), "止": _d(bars[i1]), "信号天数": len(in_win), "拿着时来的信号（没算）": 跳过,
           "最后一天的信号（没有第二天，没成交）": len(尾), "成绩": st,
           "逐笔": [{"信号日": _d(bars[p["sig_i"]]), "买入日": _d(bars[p["in_i"]]), "买入价": r2(p["in_px"]), "卖出日": _d(bars[p["out_i"]]),
                    "卖出价": r2(p["out_px"]), "怎么卖的": p["how"], "这笔赚亏": "%.2f%%" % (p["ret"] * 100), "拿了几天": p["out_i"] - p["in_i"] + 1}
                   for p in trades]}
    if with_random and st["笔数"]:
        pool = [i for i in range(i0, i1)]          # 有第二天的日子
        rng = _Rng(RANDOM_SEED); tots = []; avgs = []; wins = []; ns = []
        for _ in range(RANDOM_REPS):
            pick = rng.sample(pool, st["笔数"])
            tr, e2, _ = _simulate(bars, set(pick), ex, allow_overlap, max_positions, i0, i1)
            s2 = _stats(bars, tr, e2, i0, i1)
            tots.append(s2["总收益"]); ns.append(s2["笔数"])
            if s2["笔数"]:
                avgs.append(s2["每笔平均"]); wins.append(s2["胜率"])
        def med(x):
            x = sorted(x); return x[len(x) // 2] if x else None
        out["随机对照"] = {"重抽次数": RANDOM_REPS, "种子": RANDOM_SEED, "每次挑几天": st["笔数"], "随机实际成交笔数_中位": med(ns),
                       "总收益_中位": med(tots), "每笔平均_中位": med(avgs), "胜率_中位": med(wins),
                       "本策略总收益比几成随机高": sum(1 for x in tots if x < st["总收益"]) / len(tots),
                       "本策略每笔平均比几成随机高": (sum(1 for x in avgs if x < st["每笔平均"]) / len(avgs)) if avgs else None}
    return out


# ---------------------------------------------------------------- 给卡用的入口
def _get_signals(bars, p):
    for k in ("signals", "entry_dates", "signal_dates"):
        if p.get(k):
            v = p[k]
            if isinstance(v, str):
                v = [x.strip() for x in v.replace("，", ",").split(",") if x.strip()]
            return v, "你给的 %d 个日期" % len(v), None
    if p.get("rule"):
        try:
            import importlib
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            R = importlib.import_module("backtest_rules")
        except Exception:
            return None, None, "进场规则的文件（backtest_rules.py）还没装上，没法按规则名「%s」找信号。先把信号日期列出来传 signals。" % p["rule"]
        args = p.get("rule_args") or {}
        for fn_name in ("signals", "run_rule", "get_signals"):
            fn = getattr(R, fn_name, None)
            if callable(fn):
                try:
                    return fn(bars, p["rule"], **args), "规则「%s」" % p["rule"], None
                except TypeError:
                    pass
        fn = getattr(R, str(p["rule"]), None)
        if callable(fn):
            return fn(bars, **args), "规则「%s」" % p["rule"], None
        return None, None, "进场规则文件里没有叫「%s」的规则。" % p["rule"]
    return None, None, "没给进场信号：传 signals（日期列表），或者传 rule（规则名）和 rule_args。"


def _zh(res, src, sym_note):
    st = res["成绩"]; n = st["笔数"]; ex = res["出场"]
    head = "回测（%s 到 %s，进场：%s；出场：%s%s）：" % (res["起"], res["止"], src, _exit_words(ex), "——你没说怎么卖，这里默认拿 20 个交易日" if res["出场是默认"] else "")
    if not n:
        return head + "这段时间里一笔都没成交（信号 %d 个）。" % res["信号天数"] + " " + 口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿几笔")
    s = head + "一共 %d 笔，赚钱的 %d 笔（胜率 %.0f%%），每笔平均 %s，最好一笔 %s，最差一笔 %s，平均拿 %.1f 天。" % (
        n, round(st["胜率"] * n), st["胜率"] * 100, _pct(st["每笔平均"]), _pct(st["最好一笔"]), _pct(st["最差一笔"]), st["平均拿几天"])
    pf = st["利润因子"]
    s += "账户连着算：总收益 %s%s，最深回撤 %s（%s 到 %s），利润因子 %s。" % (
        _pct(st["总收益"]), "，年化 %s" % _pct(st["年化"]) if st["年化"] is not None else "（不到半年，不算年化）", _pct(st["最深回撤"]),
        st["最深回撤从"], st["最深回撤到"], ("%.2f" % pf) if pf not in (None, float("inf")) else ("没有亏的单子" if pf == float("inf") else "算不了"))
    s += "逐年：" + "，".join("%s 年 %s" % (y, _pct(v)) for y, v in st["逐年"].items()) + "。"
    if n < 20:
        s += "只有 %d 笔，次数太少，只能当参考。" % n
    if res["拿着时来的信号（没算）"]:
        s += "另有 %d 个信号来的时候手上还拿着，没算。" % res["拿着时来的信号（没算）"]
    if res["最后一天的信号（没有第二天，没成交）"]:
        s += "最后一天的信号还没有第二天开盘，没成交。"
    rd = res.get("随机对照")
    if rd and rd["每笔平均_中位"] is not None:
        s += "对照：随机挑 %d 个日子进、卖法一样，重抽 %d 次，每笔平均的中位是 %s、总收益中位 %s；本策略每笔平均比 %.0f%% 的随机高，总收益比 %.0f%% 的随机高。" % (
            rd["每次挑几天"], rd["重抽次数"], _pct(rd["每笔平均_中位"]), _pct(rd["总收益_中位"]), rd["本策略每笔平均比几成随机高"] * 100, rd["本策略总收益比几成随机高"] * 100)
    s += 口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿最多 %d 笔、每笔用账户的 1/%d" % (res["最多同时几笔"], res["最多同时几笔"]))
    if sym_note:
        s += sym_note
    return s


def _en(res):
    st = res["成绩"]; n = st["笔数"]
    if not n:
        return "Backtest %s to %s: no trades." % (res["起"], res["止"])
    return ("Backtest %s to %s: %d trades, win rate %.0f%%, average %s per trade, total %s, max drawdown %s. Signal at close, buy next open, "
            "one position at a time, 0.05%% cost each side, returns compounded, split-adjusted prices (no dividends).") % (
        res["起"], res["止"], n, st["胜率"] * 100, _pct(st["每笔平均"]), _pct(st["总收益"]), _pct(st["最深回撤"]))


def _jsonable(x):
    if isinstance(x, float):
        if x != x: return None
        if x == float("inf"): return "没有亏的单子"
        return round(x, 6)
    if isinstance(x, dict): return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [_jsonable(v) for v in x]
    return x


def _main(data, params=None):
    p = K._as_params(params)
    d = K._as_data(data)
    if isinstance(d, dict): d.pop("_from_refs", None)
    mk = (d or {}).get("market") or {}
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板重取一次日线，key 叫 market，interval 用 1d，取够回测要的那几年。"}
    bars, splits = K.adjust_for_splits(mk["bars"], mk.get("actions"))
    bars = [b for b in bars if b["open"] > 0 and b["close"] > 0]
    if p.get("as_of"):
        bars = [b for b in bars if _d(b) <= str(p["as_of"])[:10]]
    # 同一天重复的只留最后一根
    seen = {}
    for b in bars: seen[_d(b)] = b
    bars = [seen[k] for k in sorted(seen)]
    if len(bars) < 30:
        return {"error": "日线不够（%d 根）" % len(bars), "怎么办": "取够回测要的那几年的日线再调。"}
    sig, src, err = _get_signals(bars, p)
    if err:
        return {"error": err, "怎么办": "先把进场信号定下来（用进场规则文件，或者把日期列出来），再调回测。"}
    ex = p.get("exit") if isinstance(p.get("exit"), dict) else {k: p[k] for k in ("hold_days", "max_days", "stop_pct", "stop_atr", "target_pct", "target_atr", "exit_below_ma") if k in p}
    ov = str(p.get("allow_overlap", "")).lower() in ("1", "true", "yes", "是")
    res = run(bars, sig, ex, allow_overlap=ov, max_positions=int(p.get("max_positions") or 5), start=p.get("start"), end=p.get("end"))
    if res.get("error"):
        return {"error": res["error"], "怎么办": "检查 start、end 是不是在数据范围里。"}
    note = ""
    if not splits and mk.get("actions") is None:
        note = "（平台没给拆股记录：如果这段时间里拆过股，价格会断开，结果不准。）"
    big = [i for i in range(1, len(bars)) if bars[i - 1]["close"] > 0 and (bars[i]["close"] / bars[i - 1]["close"] >= 1.8 or bars[i]["close"] / bars[i - 1]["close"] <= 1 / 1.8)]
    if big:
        note += "（数据里有 %d 天单日涨跌超过八成，比如 %s，多半是拆股没折，结果可能不准。）" % (len(big), _d(bars[big[0]]))
    zh = _zh(res, src, note)
    trades = res.pop("逐笔")
    res["逐笔_最近%d笔" % TRADE_LIST_MAX] = trades[-TRADE_LIST_MAX:]
    if len(trades) > TRADE_LIST_MAX:
        zh += "下面的逐笔只列最近 %d 笔（一共 %d 笔）。" % (TRADE_LIST_MAX, len(trades))
    return {"算出来的": _jsonable(res), "中文": zh, "English": _en(res)}


def main(data, params=None):
    try:
        return _main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就明说这次没算出来，不要自己写代码算。"}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin), json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
