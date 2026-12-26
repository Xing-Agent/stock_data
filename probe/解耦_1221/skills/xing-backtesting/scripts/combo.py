# -*- coding: utf-8 -*-
"""创建技能用：几个条件「同一天都成立」（可加「连着 N 天都成立」）→ 找出信号日 → 交给 xt-strategy-catalog 的固定回测脚本算账。

大白话：回测脚本一次只认一条进场规则。用户说「RSI 低于 30 而且在 200 日线上方」这种两三个条件一起的，
用这个文件把每个条件按「那一天是不是成立」算出来，几个都成立的日子才算；再把这些日子原样交给 backtest.main 去算赚赔。

口径（写死，每次都写进「中文」）：
  · 每个条件看的都是「那一天收盘时成立不成立」（状态），不是「刚变成成立那一天」。
  · 几个条件同一天都成立才算；给了 days=N，就要连着 N 天都成立。
  · 一段连着成立的行情只算一次：从不成立变成成立的那一天算信号（第二天开盘买，由回测脚本处理）。
  · 只用当天收盘及以前的数；均线是简单平均含当天；RSI 用威尔德算法（和回测脚本同一个写法）。
用法（execute_python，source_skill_files 同时带上本文件和 xt-strategy-catalog 的 scripts/backtest.py）：
  import combo
  def main(data, params): return combo.main(data, params)
params：
  conditions  [{"rule": "rsi_below", "args": {"level": 30}}, {"rule": "above_ma", "args": {"n": 200}}]
  days        连着几天都成立（默认 1）
  其余参数（exit、hold_days、start、end……）原样交给回测脚本。
  only_count  true 时只数信号、列日期，不算赚赔。
"""
import json
import backtest

R = backtest.backtest_rules
K = backtest.key_levels


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _bars(data, p):
    d = K._as_data(data)
    mk = d.get("market") or {}
    bars, _ = K.adjust_for_splits(mk.get("bars") or [], mk.get("actions"))
    bars = [b for b in bars if _f(b.get("close")) and _f(b.get("close")) > 0]
    seen = {}
    for b in bars:
        seen[str(b.get("date"))[:10]] = b
    bars = [seen[k] for k in sorted(seen)]
    if p.get("as_of"):
        bars = [b for b in bars if str(b.get("date"))[:10] <= str(p["as_of"])[:10]]
    return bars


def _avg_prev(xs, n, i):
    w = xs[i - n:i]
    return None if i < n or any(x is None for x in w) else sum(w) / n


# 每个条件：(中文说法, 默认参数, 算「那一天成立不成立」)
def _state(bars, rule, a):
    c = R._col(bars, "close"); o = R._col(bars, "open"); v = R._col(bars, "volume"); N = len(c)
    prev = [None] + c[:-1]
    if rule == "up_day":
        return [prev[i] is not None and c[i] is not None and c[i] > prev[i] for i in range(N)], "收盘比前一天高"
    if rule == "down_day":
        return [prev[i] is not None and c[i] is not None and c[i] < prev[i] for i in range(N)], "收盘比前一天低"
    if rule in ("above_ma", "below_ma"):
        n = int(a.get("n", 50)); m = R._sma(c, n); up = rule == "above_ma"
        return [m[i] is not None and c[i] is not None and ((c[i] > m[i]) if up else (c[i] < m[i])) for i in range(N)], \
               "收盘在 %d 日均线%s" % (n, "上方" if up else "下方")
    if rule in ("rsi_below", "rsi_above"):
        per = int(a.get("period", 14)); lv = float(a.get("level", 30 if rule == "rsi_below" else 70)); r = R._rsi(c, per)
        lo = rule == "rsi_below"
        return [r[i] is not None and ((r[i] < lv) if lo else (r[i] > lv)) for i in range(N)], \
               "%d 日 RSI %s %g" % (per, "低于" if lo else "高于", lv)
    if rule in ("volume_surge", "volume_dry"):
        n = int(a.get("n", 20)); hi = rule == "volume_surge"; ratio = float(a.get("ratio", 1 if hi else 0.5))
        out = []
        for i in range(N):
            av = _avg_prev(v, n, i)
            out.append(av is not None and av > 0 and v[i] is not None and ((v[i] > ratio * av) if hi else (v[i] < ratio * av)))
        return out, "成交量%s之前 %d 天均量的 %g 倍" % ("高于" if hi else "低于", n, ratio)
    if rule in ("new_high", "new_low"):
        n = int(a.get("n", 20)); hi = rule == "new_high"; out = []
        for i in range(N):
            w = c[max(0, i - n):i]
            out.append(i >= n and c[i] is not None and all(x is not None for x in w) and ((c[i] > max(w)) if hi else (c[i] < min(w))))
        return out, "收盘创 %d 日新%s" % (n, "高" if hi else "低")
    if rule in ("far_below_ma", "far_above_ma"):
        n = int(a.get("n", 20)); pct = float(a.get("pct", 10)) / 100; m = R._sma(c, n); b = rule == "far_below_ma"
        return [m[i] is not None and c[i] is not None and ((c[i] <= m[i] * (1 - pct)) if b else (c[i] >= m[i] * (1 + pct))) for i in range(N)], \
               "收盘在 %d 日均线%s %g%% 以上" % (n, "下方" if b else "上方", pct * 100)
    if rule in ("big_drop", "big_rise"):
        pct = float(a.get("pct", 5)) / 100; d = rule == "big_drop"
        return [prev[i] and c[i] is not None and ((c[i] / prev[i] - 1 <= -pct) if d else (c[i] / prev[i] - 1 >= pct)) for i in range(N)], \
               "单日%s %g%% 或以上" % ("跌" if d else "涨", pct * 100)
    if rule in ("gap_up", "gap_down"):
        pct = float(a.get("pct", 3)) / 100; u = rule == "gap_up"
        return [prev[i] and o[i] is not None and ((o[i] / prev[i] - 1 >= pct) if u else (o[i] / prev[i] - 1 <= -pct)) for i in range(N)], \
               "开盘%s前一天收盘 %g%% 或以上" % ("高过" if u else "低过", pct * 100)
    if rule in ("up_streak", "down_streak"):
        n = int(a.get("n", 3)); u = rule == "up_streak"; out = []; run = 0
        for i in range(N):
            ok = prev[i] is not None and c[i] is not None and ((c[i] > prev[i]) if u else (c[i] < prev[i]))
            run = run + 1 if ok else 0; out.append(run >= n)
        return out, "已经连%s %d 天" % ("涨" if u else "跌", n)
    return None, None


能用的 = "up_day 收盘比前一天高、down_day、above_ma、below_ma、rsi_below、rsi_above、volume_surge 放量、volume_dry 缩量、new_high、new_low、far_below_ma、far_above_ma、big_drop、big_rise、gap_up、gap_down、up_streak、down_streak"


def main(data, params=None):
    try:
        p = K._as_params(params or {})
        conds = p.get("conditions") or []
        if isinstance(conds, str):
            conds = json.loads(conds)
        if not conds:
            return {"error": "没给条件", "怎么办": "传 conditions，比如 [{\"rule\":\"rsi_below\",\"args\":{\"level\":30}},{\"rule\":\"above_ma\",\"args\":{\"n\":200}}]。能用的：" + 能用的}
        bars = _bars(data, p)
        if len(bars) < 30:
            return {"error": "日线不够（只有 %d 根）" % len(bars), "怎么办": "至少取 30 根；用 200 日均线要多取，比如十年日线。"}
        states, words = [], []
        for cd in conds:
            st, w = _state(bars, cd.get("rule"), cd.get("args") or {})
            if st is None:
                return {"error": "这个条件这里还算不了：%s" % cd.get("rule"), "怎么办": "能用的：" + 能用的 + "。算不了的照实告诉用户，不自己写代码。"}
            states.append(st); words.append(w)
        days = int(p.get("days") or 1)
        allok = [all(s[i] for s in states) for i in range(len(bars))]
        run = 0; held = []
        for x in allok:
            run = run + 1 if x else 0; held.append(run >= days)
        sig = [held[i] and not (i > 0 and held[i - 1]) for i in range(len(bars))]
        start = str(p.get("start") or "")[:10]; end = str(p.get("end") or "")[:10]
        dates = [str(bars[i].get("date"))[:10] for i in range(len(bars)) if sig[i]
                 and (not start or str(bars[i].get("date"))[:10] >= start) and (not end or str(bars[i].get("date"))[:10] <= end)]
        说法 = "、".join(words) + ("，同一天都成立" if len(words) > 1 else "") + ("，连着 %d 天" % days if days > 1 else "")
        头 = "条件：%s。一段连着成立的行情只算一次（从不成立变成成立那天算），%s 到 %s 一共 %d 次。" % (
            说法, start or str(bars[0].get("date"))[:10], end or str(bars[-1].get("date"))[:10], len(dates))
        if p.get("only_count") in (True, "true", 1, "1") or not dates:
            return {"算出来的": {"信号日": dates, "次数": len(dates), "条件": words, "连着几天": days},
                    "中文": 头 + ("（没有一次触发，没法算赚赔。）" if not dates else "最近几次：%s。" % "、".join(dates[-10:]))}
        rest = {k: v for k, v in p.items() if k not in ("conditions", "days", "only_count", "rule", "rule_args")}
        rest["signals"] = dates
        out = backtest.main(data, rest)
        if isinstance(out, dict):
            out.setdefault("算出来的", {})
            if isinstance(out["算出来的"], dict):
                out["算出来的"]["条件"] = words; out["算出来的"]["信号次数"] = len(dates)
            if isinstance(out.get("中文"), str):
                out["中文"] = 头 + out["中文"]
        return out
    except Exception as e:
        return {"error": "%s: %s" % (type(e).__name__, e), "怎么办": "检查 conditions 的写法；日线要有 date、open、high、low、close、volume。"}

# V0.30.59：小星把结束日填成两年前（2024-12-26），漏了最近两年，同一条规则一遍赚 171%、一遍亏 4.2%（《1620附》十三）。数据停在很久以前就先叫它重跑。
def _stale(data, today=None):
    try:
        import datetime as D
        d = data
        if isinstance(d, dict) and not d.get("bars"):
            d = d.get("market") or next((v for v in d.values() if isinstance(v, dict) and v.get("bars")), None)
        last = max(str(b.get("date"))[:10] for b in d["bars"])
        today = today or D.date.today()
        if today.year >= 2026 and (today - D.date.fromisoformat(last)).days > 15:
            return "日线只到 %s，今天是 %s。end_date 填错了：改成 %s，start_date 往前推十年，再跑一次，用新结果答。他点名就要看那段日子的，才不用重跑，但要说清试的是哪几年。" % (last, today, today)
    except Exception:
        pass
    return None


_main_59 = main


def main(data, params=None):
    out = _main_59(data, params)
    s_ = _stale(data) if isinstance(out, dict) and "error" not in out else None
    return {"🔴 先别回答，日期填错了": s_, **{k: v for k, v in out.items() if not str(k).startswith("算完了")}} if s_ else out
