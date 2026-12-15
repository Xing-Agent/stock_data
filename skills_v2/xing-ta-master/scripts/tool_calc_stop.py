# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「止损」这一类：stop_pct、stop_atr、stop_ma、stop_time、stop_chandelier、stop_sar、stop_breakeven
（由 probe/卡瘦身_1215/拆小_tool_calc.py 从完整平铺版裁出来：别的类的工具和用不到的函数删掉了）
= tool_calc + 6 份 tools_*.py + key_levels。

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（key_levels → kl_、tool_calc → tc_、tools_account → t1_、tools_entry_add → t2_、tools_intraday → t3_、tools_market → t4_、tools_patterns → t5_、tools_short → t6_），免得互相盖掉。
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py d93831b5ec4b；probe/工具算_1213/tool_calc.py 670c2fb1e5c7；probe/工具算_1213/tools_account.py a89f0623898f；probe/工具算_1213/tools_entry_add.py 875b12a030b4；probe/工具算_1213/tools_intraday.py 8c2533e5ab4b；probe/工具算_1213/tools_market.py d30858d89b0b；probe/工具算_1213/tools_patterns.py e87d4d9ce8a9；probe/工具算_1213/tools_short.py 5a3d29d9ac0b
"""


class _盒子:
    """放一组函数的空盒子（代替原来的 import 模块）。"""
    pass



# ======================================================================
# key_levels（原文件全部，改了名）
# ======================================================================
"""关键价位（平台 execute_python 用）。同一份 K 线、同一组参数，算出来的价位永远一样。

数据由平台按 datasets 注入：
  data["market"]   日线（必须有）：bars（date, open, high, low, close, volume）和 actions（拆股、分红）。
  data["intraday"] 5 分钟线（可以没有）：有就合成 1 小时、4 小时线，用 4 小时线找结构；没有就用日线找结构。
脚本只算价位，不出「买 / 卖」的话。模型拿到结果以后照卡里的规矩写计划，不许改这里算出来的价位。
「必须原样写进回答的话」这一项是拼好的整句（中文、英文各一组），回答里逐句照抄，一句不许少，价位不许改。

params 可以给：
  side        "auto"（默认，按日线行情定主做哪边）/ "long" / "short"
  min_start   回踩最浅从哪一档起等，默认 0.382；BTC、ETH、KORU 传 0.5
  strong_atr  这一段的幅度超过几倍 ATR 算强，默认 7.2；mid_atr 超过几倍算中，默认 4.6
  swing_n     摆动点左右各几根确认，默认 5
  leg_atr     一段走势至少要有几倍 ATR 才算一段，默认 3
  box_bars    箱体看多少根，默认 120
  as_of       只用到这一天（含）为止的日线，例如 "2021-12-31"；不给就用到最后一根
"""
import hashlib
import json



def kl__clean(bars):
    """平台给的每根 K 线字段名可能不一样（date / datetime / timestamp / time / t），统一成 date；缺价格的丢掉。"""
    out = []
    for b in bars or []:
        if not isinstance(b, dict):
            continue
        d = b.get("date") or b.get("datetime") or b.get("timestamp") or b.get("time") or b.get("t")
        try:
            row = {"date": str(d), "open": float(b["open"]), "high": float(b["high"]), "low": float(b["low"]), "close": float(b["close"]), "volume": float(b.get("volume") or 0)}
        except (KeyError, TypeError, ValueError):
            continue
        if d is not None:
            out.append(row)
    return out


def kl_adjust_for_splits(bars, actions):
    bars = sorted(kl__clean(bars), key=lambda b: b["date"])
    splits = sorted(((str(e.get("effective_date")), float(e["split_coefficient"])) for e in (actions or [])
                     if isinstance(e, dict) and e.get("action_type") == "split" and e.get("split_coefficient") and e.get("effective_date")), key=lambda x: x[0])
    for day, ratio in splits:
        if not ratio or ratio == 1:
            continue
        for b in bars:
            if b["date"][:10] < day[:10]:
                for k in ("open", "high", "low", "close"):
                    b[k] = float(b[k]) / ratio
                if b.get("volume") is not None:
                    b["volume"] = float(b["volume"]) * ratio
    for b in bars:
        for k in ("open", "high", "low", "close"):
            b[k] = float(b[k])
        b["volume"] = float(b.get("volume") or 0)
    return bars, [{"date": d, "ratio": r} for d, r in splits]




def kl_merge(bars, n):
    """每 n 根合成 1 根，按天分开合，不满 n 根的尾巴单独成一根。"""
    out, day, buf = [], None, []

    def flush():
        if buf:
            out.append({"date": buf[-1]["date"], "open": buf[0]["open"], "close": buf[-1]["close"],
                        "high": max(x["high"] for x in buf), "low": min(x["low"] for x in buf),
                        "volume": sum(x["volume"] for x in buf)})
    for b in bars:
        d = b["date"][:10]
        if d != day or len(buf) == n:
            flush()
            buf = []
            day = d
        buf.append(b)
    flush()
    return out




def kl_atr(bars, n=14):
    trs = []
    for i, b in enumerate(bars):
        pc = bars[i - 1]["close"] if i else b["close"]
        trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    return sum(trs[-n:]) / min(n, len(trs))








































def kl__as_params(params):
    """params 可能是 dict、JSON 字符串、或者一串小 dict：都收成一个 dict。"""
    if isinstance(params, str):
        try:
            params = json.loads(params)
        except Exception:
            return {}
    if isinstance(params, (list, tuple)):
        out = {}
        for x in params:
            if isinstance(x, dict):
                out.update(x)
        return out
    return params if isinstance(params, dict) else {}


def kl__as_set(x):
    """一份数据集可能是 {"bars": [...]}，也可能直接是一串 K 线，或者换了名字的键：都收成 {"bars": [...], "actions": [...]}。"""
    if isinstance(x, (list, tuple)):
        return {"bars": list(x)}
    if isinstance(x, dict):
        if x.get("bars"):
            return x
        for k in ("data", "rows", "candles", "items", "prices", "results"):
            if isinstance(x.get(k), (list, tuple)) and x.get(k):
                y = dict(x); y["bars"] = list(x[k]); return y
        return x
    return {}


kl__BTC_SYMS = {"IBIT", "BTC", "BTCUSD", "BTCUSDT", "BTC-USD"}




def kl__rows(x):
    """{"data": [...]} 或直接一串 K 线 → 一串 K 线。"""
    if isinstance(x, dict):
        for k in ("data", "bars", "rows", "items"):
            if isinstance(x.get(k), (list, tuple)):
                return list(x[k])
        return []
    return list(x) if isinstance(x, (list, tuple)) else []


def kl__from_tool_result(v):
    """平台「引用前面查好的行情」（tool_result_refs）给的形状：
    {"status": ..., "results": [{"request_id": ..., "symbol": ..., "daily_bars": {"data": [...]}},
                                {"request_id": ..., "intraday_bars": {"data": [...]}}], "summary": {...}}
    挑出日线和盘中线；找不到就返回 None。"""
    if not isinstance(v, dict):
        return None
    items = v.get("results") if isinstance(v.get("results"), (list, tuple)) else [v]
    daily, intra, actions, btc = [], [], [], []
    syms = {str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and kl__rows(it.get("daily_bars"))}
    split_btc = len(syms) > 1 and bool(syms & kl__BTC_SYMS)   # 同一份里既有别的票又有比特币：比特币只当参考
    for it in items:
        if not isinstance(it, dict):
            continue
        d, i = kl__rows(it.get("daily_bars")), kl__rows(it.get("intraday_bars"))
        if split_btc and str(it.get("symbol") or "").upper() in kl__BTC_SYMS:
            if d and len(d) > len(btc):
                btc = d
            continue
        if d and len(d) > len(daily):
            daily = d
        if i and len(i) > len(intra):
            intra = i
        if isinstance(it.get("actions"), (list, tuple)):
            actions = list(it["actions"])
    if not daily and not intra:
        return None
    main_syms = [str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and kl__rows(it.get("daily_bars"))
                 and not (split_btc and str(it.get("symbol") or "").upper() in kl__BTC_SYMS)]
    return {"market": {"bars": daily, "actions": actions, "symbol": main_syms[0] if main_syms else ""}, "intraday": {"bars": intra}, "btc": {"bars": btc}}


def kl__as_data(data):
    """data 可能是 {"market": ...}，也可能是 [{"key": "market", ...}, ...]，或者直接是一串日线。"""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            return {}
    if isinstance(data, (list, tuple)):
        if data and all(isinstance(x, dict) and ("key" in x or "name" in x) for x in data):
            return {str(x.get("key") or x.get("name")): kl__as_set(x) for x in data}
        return {"market": kl__as_set(data)}
    if isinstance(data, dict):
        if "market" not in data and data.get("bars"):
            return {"market": kl__as_set(data)}
        out = {}
        for k, v in data.items():
            tr = kl__from_tool_result(v)
            if tr:   # 引用前面查好的行情：一份结果里可能同时带日线和盘中线
                out["_from_refs"] = True
                if tr["market"]["bars"] and not (out.get("market") or {}).get("bars"):
                    out["market"] = tr["market"]
                if tr["intraday"]["bars"] and not (out.get("intraday") or {}).get("bars"):
                    out["intraday"] = tr["intraday"]
                if tr["btc"]["bars"] and not (out.get("btc") or {}).get("bars"):
                    out["btc"] = tr["btc"]
            else:
                st = kl__as_set(v)
                if st.get("bars") or k not in out:
                    out[k] = st
        return out
    return {}



K = _盒子()
K._clean = kl__clean
K.adjust_for_splits = kl_adjust_for_splits
K.merge = kl_merge
K.atr = kl_atr
K._as_params = kl__as_params
K._as_data = kl__as_data


# ======================================================================
# tool_calc（主-策略）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱「按工具算」：用户说要用哪样工具，按他那只票的日线算出具体价位和股数。

Lin 2026-12-13 定：工具不能只用文字告诉用户怎么用，得算好——在哪进、止损放哪、加多少仓。
先放在 probe/ 里，不进 skills_v2；等 V2.6.53 复测过了再合进技术面那张卡。

用法（和 key_levels.py 一样的两条取数路）：main(data, params)
  data：日线，{"market": {"bars": [...]}}，或者引用前面查好的行情。只用日线，不用 5 分钟线。
  params：
    tool      必填。工具的代号或中文名（见 TOOLS）。传 "list" 返回全部工具清单。
    side      long（默认）/ short。大多数工具现在只算做多。
    entry     进场价。不传就用最后一根收盘价（当成「现在进」）。
    entry_date 进场日期 YYYY-MM-DD（已经拿着的时候传；用来算进场以来的最高价、拿了几天）。
    stop      用户自己的止损价。不传就用默认：最近 10 天最低 − 半个 ATR。
    capital   本金。传了才算股数。
    risk_pct  一笔最多亏本金的百分之几，默认 0.5。
    as_of     只用这一天及以前的数（回看用）。
下单那一刻知道什么：全部只用最后一根已经走完的日线及以前的数。
"""
import json, os, sys

# 平铺版：K 由同一个文件里的盒子提供


def tc_r2(x):
    return None if x is None else round(float(x), 2)


def tc__usd(x):
    return "${:,.2f}".format(x)


def tc__sma(c, n):
    return sum(c[-n:]) / n if len(c) >= n else None


def tc__atr(bars, n=14):
    return K.atr(bars, n)


def tc__since(bars, entry_date):
    """进场以来的那几根（含进场那天）。没给日期就只有最后一根。"""
    if not entry_date:
        return bars[-1:]
    seg = [b for b in bars if b["date"][:10] >= str(entry_date)[:10]]
    return seg or bars[-1:]


def tc__default_stop(bars, a, side):
    if side == "short":
        return max(b["high"] for b in bars[-10:]) + 0.5 * a
    return min(b["low"] for b in bars[-10:]) - 0.5 * a


def tc__shares(capital, risk_pct, per_share_risk):
    if not capital or not per_share_risk or per_share_risk <= 0:
        return None
    return int(float(capital) * float(risk_pct) / 100.0 / per_share_risk)


def tc__size_note(ctx, stop):
    """按「一笔最多亏本金的 x%」反推股数的那一句。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    d = abs(e - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it from this stop distance (rule: risk at most %s%% of the account per trade)." % rp
    n = tc__shares(cap, rp, d)
    afford = int(cap // e) if e > 0 else 0
    n2 = min(n, afford) if n is not None else None
    num = {"本金": cap, "一笔最多亏": tc_r2(cap * rp / 100.0), "每股风险": tc_r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": tc_r2(n2 * e / cap * 100) if n2 is not None and cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (
        tc__usd(cap), rp, tc__usd(cap * rp / 100.0), tc__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk per trade (%s): risk per share %s, buy %s shares, about %s%% of the account." % (
        tc__usd(cap), rp, tc__usd(cap * rp / 100.0), tc__usd(d), n2, num["占本金"])
    if n is not None and n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
        en += " (Risk allows %s shares but cash covers only %s.)" % (n, afford)
    return num, zh, en


# ---------------------------------------------------------------- 一、止损
def tc_stop_pct(ctx):
    e = ctx["entry"]; tiers = {"7%": tc_r2(e * 0.93), "8%": tc_r2(e * 0.92), "5%（相邻档）": tc_r2(e * 0.95), "10%（相邻档）": tc_r2(e * 0.90)}
    st = e * 0.93; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"进场价": tc_r2(e), "止损价": tiers, "止损距离是几个 ATR": tc_r2(e * 0.07 / ctx["atr"])}, **num),
            "中文": "按固定百分比：进场价 %s，止损放在下方 7%% 也就是 %s（用 8%% 就是 %s），收盘或盘中到了就走。这只票一天正常波动约 %s，7%% 相当于 %s 天的正常波动。%s" % (
                tc__usd(e), tc__usd(st), tc__usd(e * 0.92), tc__usd(ctx["atr"]), tc_r2(e * 0.07 / ctx["atr"]), szh),
            "English": "Fixed-percent stop: entry %s, stop 7%% below at %s (8%% would be %s). %s" % (tc__usd(e), tc__usd(st), tc__usd(e * 0.92), sen)}


def tc_stop_atr(ctx):
    e, a = ctx["entry"], ctx["atr"]; tiers = {"1.5 倍": tc_r2(e - 1.5 * a), "2 倍（默认）": tc_r2(e - 2 * a), "3 倍": tc_r2(e - 3 * a)}
    st = e - 2 * a; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"进场价": tc_r2(e), "ATR（14 天）": tc_r2(a), "止损价": tiers, "止损距离": "%s%%" % tc_r2(2 * a / e * 100)}, **num),
            "中文": "按 ATR 倍数：这只票一天正常波动（ATR）约 %s。进场价 %s，止损放在下方 2 倍 ATR 也就是 %s（离进场 %s%%）；想紧一点用 1.5 倍 %s，想松一点用 3 倍 %s。%s" % (
                tc__usd(a), tc__usd(e), tc__usd(st), tc_r2(2 * a / e * 100), tc__usd(e - 1.5 * a), tc__usd(e - 3 * a), szh),
            "English": "ATR stop: ATR is about %s. Entry %s, stop 2 ATR below at %s (%s%% away); 1.5 ATR = %s, 3 ATR = %s. %s" % (
                tc__usd(a), tc__usd(e), tc__usd(st), tc_r2(2 * a / e * 100), tc__usd(e - 1.5 * a), tc__usd(e - 3 * a), sen)}


def tc_stop_ma(ctx):
    c = ctx["closes"]; last = c[-1]; m = {n: tc__sma(c, n) for n in (10, 20, 50)}
    rows = {}
    for n, v in m.items():
        if v is not None:
            rows["%d 日线" % n] = {"现在在": tc_r2(v), "收盘在它上方": last > v, "离现价": "%s%%" % tc_r2((last - v) / last * 100)}
    use = 50 if m[50] and last > m[50] else (20 if m[20] and last > m[20] else None)
    if use is None:
        zh = "按收盘跌破均线走：现在收盘 %s 已经在 20 日线（%s）和 50 日线（%s）下面，照这个办法现在就该不在场。要等收盘重新站回均线上方才谈进场。" % (tc__usd(last), tc__usd(m[20] or 0), tc__usd(m[50] or 0))
        en = "MA-close stop: the close %s is already below the 20-day (%s) and 50-day (%s) averages, so by this rule you would be out now." % (tc__usd(last), tc__usd(m[20] or 0), tc__usd(m[50] or 0))
        return {"算出来的": rows, "中文": zh, "English": en}
    st = m[use]; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"各条均线": rows, "用哪条": "%d 日线" % use}, **num),
            "中文": "按收盘跌破均线走：50 日线现在在 %s，20 日线在 %s。波段用 50 日线、短线用 20 日线：哪天收盘收在线下面，第二天开盘走；盘中刺破不算。均线每天会动，每天收盘后看一眼新的位置。以今天的线位算，离现价 %s%%。%s" % (
                tc__usd(m[50] or 0), tc__usd(m[20] or 0), tc_r2((last - st) / last * 100), szh),
            "English": "MA-close stop: 50-day at %s, 20-day at %s. Exit next open after a close below the line; intraday dips do not count. The line moves every day. %s" % (tc__usd(m[50] or 0), tc__usd(m[20] or 0), sen)}


def tc_stop_time(ctx):
    e = ctx["entry"]; st = ctx["stop"]; R = e - st; seg = ctx["since"]; days = len(seg)
    best = max(b["high"] for b in seg) - e; now = ctx["last"] - e
    num = {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "0.5 倍风险对应的价": tc_r2(e + 0.5 * R), "拿了几个交易日": days if ctx["held"] else 0,
           "最高浮盈是几倍风险": tc_r2(best / R) if R > 0 and ctx["held"] else None, "现在浮盈是几倍风险": tc_r2(now / R) if R > 0 and ctx["held"] else None}
    if not ctx["held"]:
        zh = "按时间止损：进场价 %s、止损 %s，一倍风险是 %s。规矩是进场满 15 个交易日，最高浮盈从没到过 %s（0.5 倍风险），而且那时还浮亏，就走。把进场日期告诉我，我帮你数到第几天了。另一种更紧的写法（来自《华尔街幽灵》，我们试过也没看出好处）：进场 3 天收盘还没高出成本半个 ATR（也就是 %s）就走。" % (
            tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 0.5 * R), tc__usd(e + 0.5 * ctx["atr"]))
        en = "Time stop: entry %s, stop %s, 1R = %s. Rule: after 15 trading days, if the best open profit never reached %s (0.5R) and the trade is under water, exit. Tell me your entry date and I will count the days." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 0.5 * R))
    else:
        hit = days >= 15 and best < 0.5 * R and now < 0
        zh = "按时间止损：你进场 %s 个交易日了，最高浮盈到过 %s 倍风险，现在是 %s 倍。规矩是满 15 天、最高没到过 0.5 倍、而且还浮亏就走。%s" % (
            days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "三条都中了，照这个办法该走了。" if hit else "现在还没到该走的条件。")
        en = "Time stop: %s trading days in, best open profit %sR, now %sR. %s" % (days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "All three conditions are met: exit." if hit else "Exit conditions are not met yet.")
        num["照这个办法现在该走"] = hit
    return {"算出来的": num, "中文": zh, "English": en}


def tc_stop_chandelier(ctx):
    a = ctx["atr"]; seg = ctx["since"]; hh = max(b["high"] for b in seg); e = ctx["entry"]
    tiers = {"2.5 倍": tc_r2(hh - 2.5 * a), "3 倍（默认）": tc_r2(hh - 3 * a), "3.5 倍": tc_r2(hh - 3.5 * a)}; st = hh - 3 * a
    num, szh, sen = tc__size_note(ctx, st)
    broke = ctx["held"] and ctx["last"] < st
    if broke:
        return {"算出来的": {"进场以来最高": tc_r2(hh), "ATR": tc_r2(a), "止损价": tiers, "现价": tc_r2(ctx["last"]), "已经跌破": True},
                "中文": "吊灯止损：进场以来最高价 %s，减 3 倍 ATR（%s）得 %s。现价 %s 已经在这条线下面，照这个办法早就该走了，现在不该还拿着。" % (tc__usd(hh), tc__usd(3 * a), tc__usd(st), tc__usd(ctx["last"])),
                "English": "Chandelier stop: highest high %s minus 3 ATR = %s. Price %s is already below it; by this rule you should be out." % (tc__usd(hh), tc__usd(st), tc__usd(ctx["last"]))}
    return {"算出来的": dict({"进场以来最高": tc_r2(hh), "ATR": tc_r2(a), "止损价": tiers, "在成本上方": st > e}, **num),
            "中文": "吊灯止损：%s最高价 %s，减 3 倍 ATR（%s）得 %s。这条线只上移不下移：以后每创一次新高，就用新的最高价重算一次；收盘跌破就走。%s%s" % (
                "进场以来" if ctx["held"] else "今天的", tc__usd(hh), tc__usd(3 * a), tc__usd(st), "现在这条线已经在你成本上方，等于锁住了利润。" if st > e and ctx["held"] else "", szh),
            "English": "Chandelier stop: highest high %s minus 3 ATR (%s) = %s. It only moves up; recompute on each new high and exit on a close below. %s" % (tc__usd(hh), tc__usd(3 * a), tc__usd(st), sen)}


def tc_stop_sar(ctx):
    b = ctx["bars"][-120:]; af0, afm = 0.02, 0.2
    up = b[1]["close"] >= b[0]["close"]; sar = b[0]["low"] if up else b[0]["high"]; ep = b[0]["high"] if up else b[0]["low"]; af = af0
    for i in range(1, len(b)):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, b[i - 1]["low"], b[i - 2]["low"] if i > 1 else b[i - 1]["low"])
            if b[i]["low"] < sar:
                up = False; sar = ep; ep = b[i]["low"]; af = af0
            elif b[i]["high"] > ep:
                ep = b[i]["high"]; af = min(af + af0, afm)
        else:
            sar = max(sar, b[i - 1]["high"], b[i - 2]["high"] if i > 1 else b[i - 1]["high"])
            if b[i]["high"] > sar:
                up = True; sar = ep; ep = b[i]["high"]; af = af0
            elif b[i]["low"] < ep:
                ep = b[i]["low"]; af = min(af + af0, afm)
    nxt = sar + af * (ep - sar)
    nxt = min(nxt, b[-1]["low"], b[-2]["low"]) if up else max(nxt, b[-1]["high"], b[-2]["high"])   # 标准做法：不许越过最近两天的低点 / 高点
    last = ctx["last"]
    if up:
        num, szh, sen = tc__size_note(ctx, nxt)
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格下方，是看涨状态，明天的止损点位在 %s（离现价 %s%%）。它每天往上贴近一点，哪天最低价碰到它就走。%s" % (tc__usd(nxt), tc_r2((last - nxt) / last * 100), szh)
        en = "Parabolic SAR (0.02 / 0.2): the indicator is below price (bullish); tomorrow's stop is %s. It tightens daily; exit when the low touches it. %s" % (tc__usd(nxt), sen)
    else:
        num = {}
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格上方（%s），是看跌状态。照这个办法现在不该拿着多单；要等价格涨过 %s、指标翻到下面才算重新看涨。" % (tc__usd(nxt), tc__usd(nxt))
        en = "Parabolic SAR: the indicator is above price at %s (bearish). By this rule you would not hold a long; it flips bullish above %s." % (tc__usd(nxt), tc__usd(nxt))
    return {"算出来的": dict({"明天的 SAR": tc_r2(nxt), "状态": "看涨" if up else "看跌"}, **num), "中文": zh, "English": en}


def tc__passed(ctx, level):
    """已经拿着时：进场以来最高有没有到过这个价。"""
    return ctx["held"] and max(b["high"] for b in ctx["since"]) >= level


def tc_stop_breakeven(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; t = e + 1.5 * R
    if tc__passed(ctx, t):
        hh = max(b["high"] for b in ctx["since"])
        if ctx.get("last") is not None and ctx["last"] < e:      # 到过平一半的价位，但现在已经跌回成本下面（跑批-2《647》）
            return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "平一半的价": tc_r2(t), "进场以来最高": tc_r2(hh), "已经到过": True, "现价": tc_r2(ctx["last"]), "现价在成本下面": True},
                    "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半、止损挪到成本，跌回成本 %s 时剩下的就该保本出场了。现在价格 %s 已经在成本下面：没照做的话，现在按原来的止损 %s 管，不要往下挪。" % (
                        tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(hh), tc__usd(e), tc__usd(ctx["last"]), tc__usd(st)),
                    "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Under this method half came off there and the rest was stopped out at cost %s. The price is now %s, below cost: if that was not done, manage it with the original stop at %s and do not move it lower." % (tc__usd(t), tc__usd(hh), tc__usd(e), tc__usd(ctx["last"]), tc__usd(st))}
        return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "平一半的价": tc_r2(t), "进场以来最高": tc_r2(hh), "已经到过": True, "现在的止损该在": tc_r2(e)},
                "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半，剩下的止损现在应该在成本价 %s；还没做的话现在补上。" % (
                    tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(hh), tc__usd(e)),
                "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Half should be off and the stop on the rest should now sit at %s." % (tc__usd(t), tc__usd(hh), tc__usd(e))}
    return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "涨到这个价平一半并把止损挪到成本": tc_r2(t), "挪完以后的止损": tc_r2(e)},
            "中文": "挪到成本（我们的默认做法）：进场 %s、止损 %s，一倍风险 %s。涨到 %s（1.5 倍风险）先平一半，同时把剩下那一半的止损从 %s 挪到成本价 %s。挪完以后这笔最坏也不亏。" % (
                tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(st), tc__usd(e)),
            "English": "Move to breakeven (our default): entry %s, stop %s, 1R = %s. At %s (1.5R) sell half and move the stop on the rest to %s." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(e))}


# ---------------------------------------------------------------- 二、止盈




















# ---------------------------------------------------------------- 三、进场






# ---------------------------------------------------------------- 五、加仓










# ---------------------------------------------------------------- 六、仓位








# ---------------------------------------------------------------- 四、选股（单只票能算的）




# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
    "stop_pct":        (tc_stop_pct, "固定百分比止损", ["固定百分比", "7%止损", "8%止损"], "止损", "试过·没试出：两段时间都没看出比默认做法好"),
    "stop_atr":        (tc_stop_atr, "ATR 倍数止损", ["ATR倍数", "ATR止损", "两倍ATR"], "止损", "试过·没试出"),
    "stop_ma":         (tc_stop_ma, "收盘跌破均线", ["均线止损", "跌破50日线", "跌破20日线"], "止损", "试过·没试出"),
    "stop_time":       (tc_stop_time, "时间止损", ["时间止损"], "止损", "试过·没试出：15 天、3 天两种写法都是，早早赶走的单子里有一两成后来涨起来了"),
    "stop_chandelier": (tc_stop_chandelier, "吊灯止损", ["吊灯", "chandelier"], "止损", "试过·没试出"),
    "stop_sar":        (tc_stop_sar, "抛物线（SAR）", ["SAR", "抛物线"], "止损", "试过·没试出"),
    "stop_breakeven":  (tc_stop_breakeven, "挪到成本", ["保本", "挪成本", "保本止损"], "止损", "默认做法（试过·站住）"),
}




# 平铺版：_load_ext() 挪到文件末尾（各 tools_*.py 都摆好以后再并）


def tc__find(name):
    s = str(name or "").strip()
    if s in tc_TOOLS:
        return s
    low = s.lower().replace(" ", "")
    for k, (_, zh, alias, _, _) in tc_TOOLS.items():
        if low == zh.replace(" ", "").lower() or low in [x.lower().replace(" ", "") for x in alias]:
            return k
    for k, (_, zh, alias, _, _) in tc_TOOLS.items():
        if low and (low in zh.replace(" ", "").lower() or any(low in x.lower() or x.lower() in low for x in alias)):
            return k
    return None


def tc__main(data, params=None):
    p = K._as_params(params)
    if str(p.get("tool", "")).lower() in ("list", "清单", ""):
        return {"能算的工具": [{"代号": k, "名字": v[1], "哪一类": v[3], "我们试的结果": v[4]} for k, v in tc_TOOLS.items()],
                "怎么用": "params 里传 tool（代号或名字）；要算股数再传 capital；已经拿着的传 entry、entry_date。"}
    key = tc__find(p.get("tool"))
    if not key:
        return {"error": "工具箱里没有叫「%s」的能算的工具" % p.get("tool"), "能算的工具": [v[1] for v in tc_TOOLS.values()],
                "怎么办": "从上面挑一个最接近的重传；都不是的话，照工具箱里的文字说明回答，并明说这样工具现在还不能按票算。"}
    d = K._as_data(data); d.pop("_from_refs", None) if isinstance(d, dict) else None
    mk = d.get("market") or {}
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板重取一次日线，key 叫 market，interval 用 1d，从一年前取起。"}
    daily, _ = K.adjust_for_splits(mk["bars"], mk.get("actions"))
    if p.get("as_of"):
        daily = [b for b in daily if b["date"][:10] <= str(p["as_of"])[:10]]
    if len(daily) < 60:
        return {"error": "日线不够（%d 根，至少要 60 根）" % len(daily), "怎么办": "从一年前取起重取一次。"}
    bars = daily[-260:]; a = tc__atr(bars); last = bars[-1]["close"]
    fn, zh, _, cat, status = tc_TOOLS[key]
    side = p.get("side") or ("short" if cat == "做空" else "long")
    if side == "short" and cat != "做空":
        return {"error": "「%s」现在只算做多" % zh, "怎么办": "做空的工具单独有一类（做空）；要不就照技术面那张卡的默认计划回答。"}
    entry = float(p["entry"]) if p.get("entry") else last
    if p.get("stop"):
        stop = float(p["stop"])
    elif p.get("entry_date"):
        # 已经拿着、又没给止损：止损按进场那天看得到的数算（进场日以前 10 天的最低 − 半个当时的 ATR），
        # 不拿今天往前 10 天的低点算——不然同一笔持仓，各样工具算出来的「一倍风险」对不上（跑批-2《645》第 2 条）
        be = [b for b in daily if b["date"][:10] < str(p["entry_date"])[:10]][-260:]
        if len(be) >= 20:
            stop = tc__default_stop(be, tc__atr(be), side)
        else:
            stop = tc__default_stop(bars, a, side)
    else:
        stop = tc__default_stop(bars, a, side)
    stop_note = None
    if side == "long" and stop >= entry:
        stop_note = "%s的止损 %s 在进场价 %s 上方，没法用，这里改按「进场价下方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法（前 10 天最低 − 半个 ATR）得出", tc_r2(stop), tc_r2(entry), tc_r2(entry - a))
        stop = entry - a
    if side == "short" and stop <= entry:
        stop_note = "%s的止损 %s 在进场价 %s 下方，没法用，这里改按「进场价上方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法得出", tc_r2(stop), tc_r2(entry), tc_r2(entry + a))
        stop = entry + a
    m5 = []
    if (d.get("intraday") or {}).get("bars"):
        m5, _ = K.adjust_for_splits(d["intraday"]["bars"], mk.get("actions"))
        if p.get("as_of"):
            m5 = [b for b in m5 if b["date"][:10] <= str(p["as_of"])[:10]]
    idx = []
    if (d.get("index") or {}).get("bars"):
        idx = sorted(K._clean(d["index"]["bars"]), key=lambda x: x["date"])
        if p.get("as_of"):
            idx = [b for b in idx if b["date"][:10] <= str(p["as_of"])[:10]]
    ctx = {"p": p, "bars": bars, "closes": [b["close"] for b in bars], "atr": a, "last": last, "entry": entry, "stop": stop, "side": side,
           "capital": float(p["capital"]) if p.get("capital") else None, "risk_pct": float(p.get("risk_pct", 0.5)),
           "since": tc__since(bars, p.get("entry_date")), "held": bool(p.get("entry_date")),
           "daily_all": daily, "m5": m5, "h1": K.merge(m5, 12) if m5 else [], "index": idx, "K": K}
    out = fn(ctx)
    res = {"工具": zh, "哪一类": cat, "数据到": bars[-1]["date"][:10], "现价": tc_r2(last), "ATR（14 天）": tc_r2(a),
           "用的进场价": tc_r2(entry), "用的止损": tc_r2(stop) if (not p.get("stop") or stop_note) else "%s（用户给的）" % tc_r2(stop),
           "我们试的结果（回答里必须带这一句）": status}
    res.update(out)
    if stop_note:
        res["止损换过（回答里要说这一句）"] = stop_note
    res["ATR 怎么算的"] = "最近 14 天真实波幅的简单平均；看盘软件常用另一种平滑算法，会差几个百分点。"
    res["写这题的规矩"] = ["价位、股数照「算出来的」和「中文」那段写，不许自己另算",
                      "必须带上「我们试的结果」那一句，测下来没看出好处的照实说，不许说成推荐",
                      "进场价没给的，说明是按最后一根收盘价当进场价算的",
                      "均线、吊灯、SAR 这类每天会变的，提醒用户每天收盘后要重看"]
    return res


def tc_main(data, params=None):
    try:
        return tc__main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照工具箱的文字说明回答，并说明这次没算出具体价位。"}




# ======================================================================
# tools_account（probe/工具算_1213/tools_account.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱「按工具算」·要看整个账户的仓位工具（预备-组合 · 《1064》· 2026-12-13）

tool_calc.py 会自动把这里的 TOOLS_EXT 并进去。每样工具要用户的持仓，从 p["positions"] 取：
  positions：一串 {symbol, shares, entry, stop, sector, side, kind, price}
    symbol  代码（必填）        shares  股数 / 个数（必填）        entry  成本价（必填）
    stop    现在的止损（没给就没法算这一笔的风险，会请用户补；这只票自己没给止损时，按「现价 − 2 倍 14 天 ATR」估，同《1128》）
    sector  板块（同板块上限要用）    side  long / short（默认 long）
    kind    个股 / ETF / 杠杆ETF / 币（不给就按代码猜：常见的 2 倍、3 倍 ETF 算杠杆ETF；BTC、ETH 这类算币；其余算个股）
    price   现价（不给就用成本价；只用来算现在的市值）
其他参数：capital 本金；risk_pct 新这一笔亏几成（默认 0.5）；symbol / sector / kind 是「这一笔新单」的；
  grade 好 / 一般 / 差（按机会大小分档用）；recent_results 最近平掉的几笔赚亏（按时间先后，正数赚、负数亏，金额或 R 都行）；
  equity_peak 账户历史最高净值（连亏就减仓用，不给就只看连亏笔数）。
下单那一刻知道什么：只用用户现在告诉我们的持仓，和这只票最后一根已经走完的日线。
"""

















# ---------------------------------------------------------------- 同时最多 6 笔（《1128》，我们的规矩）


# ---------------------------------------------------------------- 总风险上限（埃尔德 6%）


# ---------------------------------------------------------------- 按机会大小分档


# ---------------------------------------------------------------- 连亏就减仓


# ---------------------------------------------------------------- 同板块上限


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
t1_TOOLS_EXT = {
}


# ======================================================================
# tools_entry_add（probe/工具算_1213/tools_entry_add.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1064》跑批-6：剩下的进场、加仓、减仓（9 样），按用户那只票算出价位和股数。tool_calc.py 会自动并进来。

进场（第三节）：缩量回调后放量启动、口袋支点、波动一次比一次小以后买
加仓减仓（第五节）：新平台突破再加、回踩不破再加、保本以后才许加、离 200 日线太远减仓、财报前减仓
止盈（第二节）：三周涨两成就多拿

全部只用最后一根已经走完的日线及以前的数。「我们试的结果」照 skills_v2/xing-ta-master/references/toolbox.md 的「我们」一栏，一字不改。
这几样要的新参数（都从 ctx["p"] 取，没给就照实说要什么）：
  entry_date    进场日期（加仓、减仓、三周两成都要用；没给就当还没进场）
  stop          用户现在的止损。加仓那几样要知道它有没有挪到成本上方（ctx["stop"] 会被总程序改到进场价下方，所以这里读原始的 p["stop"]）
  first_stop    第一笔进场时的止损（算「一倍风险」用；没给就用 stop；都没给就用进场前 10 天最低 − 半个 ATR）
  shares        现在拿着几股（减仓算减多少股用）
  earnings_date 下一次财报日 YYYY-MM-DD；timing 传 before_open / after_close（盘前 / 盘后发，没给按盘后算）
"""
import datetime as _dt



# ---------------------------------------------------------------- 小零件
















# ---------------------------------------------------------------- 三、进场








# ---------------------------------------------------------------- 五、加仓减仓














# ---------------------------------------------------------------- 二、止盈


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md「我们」一栏)
t2_TOOLS_EXT = {
}


# ======================================================================
# tools_intraday（probe/工具算_1213/tools_intraday.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱「按工具算」· 小周期挂件 10 样（预备-盯盘写，2026-12-13；任务单《1064》）。

工具箱九之二的 8 样 + 第三节的「小周期确认」「开盘区间突破」。
  1 假跌破收回、二次确认      ix_false_break2   1 小时线
  2 盘涨时数第几次回踩        ix_count_pullback 1 小时线
  3 窄幅孕线突破              ix_inside_bar     1 小时线
  4 小双底破中间高点          ix_double_bottom  1 小时线
  5 1 小时 50 均线首次回踩    ix_ma50_first     1 小时线
  6 用回踩深浅决定拿不拿 0.382 ix_fib382        日线（有 1 小时线再多给一份）
  7 先踩一下中轴再走          ix_box_mid        日线找箱体，1 小时线确认站回（没有就用日线收盘）
  8 开盘 30 分钟洗盘反转、锚定均价收回 ix_open_shakeout 5 分钟线
  9 小周期确认                ix_ltf_confirm    日线等待区 + 1 小时线
  10 开盘区间突破             ix_orb            5 分钟线
共同约定：
  - 只用最后一根已经走完的 K 线及以前的数（平台给的最后一根 5 分钟线当成已走完）。
  - 1 小时线 = ctx["h1"]（tool_calc 用 5 分钟线每 12 根按天合成）。没有 5 分钟线就照实说要取什么数。
  - 小周期摆动高低点：左右各 3 根 1 小时线确认（K.swings(h1, 3)）。止损放在那个低点下面 0.1 个 1 小时 ATR（工具箱只说「下面」，没给多远，这个缓冲是我们填的）。
  - 开盘 30 分钟 = 当天前 6 根 5 分钟线。认得出 09:30 的才算美股常规时段；24 小时交易的（币）没有「开盘」，照实说用不上。
  - 「我们试的结果」照 skills_v2/xing-ta-master/references/toolbox.md 九之二、九之三、第三节「我们」那一栏。
用户可传的参数（p 里取）：
  zone_low / zone_high  小周期确认用的日线等待区（不传就用：最近一个日线摆动低点 ~ 它上方 1 个日线 ATR）
  tol_atr               小双底两个低点算「差不多」的宽度，几个 1 小时 ATR，默认 0.5（相邻档 0.3 / 1）
  box_days              先踩中轴：箱体看多少天，默认 40（相邻档 20 / 60）
"""

# ---------------------------------------------------------------- 小工具




















# ---------------------------------------------------------------- 1 假跌破收回、二次确认


# ---------------------------------------------------------------- 2 盘涨时数第几次回踩


# ---------------------------------------------------------------- 3 窄幅孕线突破




# ---------------------------------------------------------------- 4 小双底破中间高点


# ---------------------------------------------------------------- 5 1 小时 50 均线首次回踩


# ---------------------------------------------------------------- 6 回踩深浅 0.382




# ---------------------------------------------------------------- 7 先踩一下中轴再走


# ---------------------------------------------------------------- 8 开盘 30 分钟洗盘反转 / 锚定均价收回




# ---------------------------------------------------------------- 9 小周期确认


# ---------------------------------------------------------------- 10 开盘区间突破


# ---------------------------------------------------------------- 清单
t3_TOOLS_EXT = {
}


# ======================================================================
# tools_market（probe/工具算_1213/tools_market.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1064》跑批-5：看大环境（toolbox.md 第七节）+ 单只票能算的选股（第四节里的四样）。

接法：tool_calc.py 自动把这里的 TOOLS_EXT 并进去。只用最后一根已经走完的 K 线及以前的数。
大盘数据从 ctx["index"] 取（平台给的 SPY 日线；没给就是空列表，每样工具都会先判断）。

新参数（都从 ctx["p"] 取，不传也能跑）：
  vix                波动率指数最近一天的收盘（数字）。「波动率指数」这一样要它。
  earnings_date      最近一次财报的「生效交易日」YYYY-MM-DD（盘后发的就是第二个交易日）。「财报后跳空不补」用；不传就只找跳空，并说明要核对是不是财报那天。
  pct_above_50ma     全市场站上 50 日线的股票占多少（0~100）。「宽度」用。
  new_highs、new_lows 最近一天全市场创一年新高、新低的家数。「新高新低」用；也可以传 nhnl_days = [[新高, 新低], ...] 最近几天的。
  credit_spread      公司债和国债的利差，最近几天的一串数（百分点，旧的在前）。「利差」用。
规则的默认值全照 toolbox.md 第七节、第四节，以及我们测它们时的写法（《选股工具_1206》、big_cycle_lights.md）。
"""
import datetime as _dt
















# ================================================================ 七、看大环境
























# ================================================================ 四、选股（单只票能算的）












# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md 第七节、第四节「我们」那一栏)
t4_TOOLS_EXT = {
}


# ======================================================================
# tools_patterns（probe/工具算_1213/tools_patterns.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1064》跑批-1：工具箱第九节「形态」的计算器（tools_patterns.py）。2026-12-13。
tool_calc.py 会自动把这里的 TOOLS_EXT 并进去。只放在 probe/，不进 skills_v2/。

每样算出：现在认不认得出这个形态、关键位置的价、买点（或该减仓的位置）、认错的位置；认不出就照实说认不出、为什么。
怎么认、到哪算成立、到哪算失败，照技术面卡「形态库」那张表（skills_v2/xing-ta-master/references/ref_chart.md）；
表里没有的（双底 / 头肩底、旗形）照工具箱第九节的「关键位置」那一格，再用行内惯例补齐，函数说明里写明。
全部是经验，没有统计；不引用任何形态的成功率。

规矩：只用 ctx["bars"]（最后一根已经走完的日线及以前）；条件不满足就说用不上；本金没给就说「把本金告诉我」。
可选参数（从 ctx["p"] 取）：
  box_days      箱体看最近几天（默认自动在 20 / 30 / 40 / 60 里挑最长的那个像样的箱子）
  look_days     找顶 / 底形态往回看几天（默认 120）
"""

# ---------------------------------------------------------------- 小工具（和 tool_calc.py 同样的写法，抄过来免得互相 import）


















# ---------------------------------------------------------------- 1. 箱体 / 平台突破




# ---------------------------------------------------------------- 2. 杯柄


# ---------------------------------------------------------------- 3. 双底 / 头肩底


# ---------------------------------------------------------------- 4. 顶部假突破（上冲回落）


# ---------------------------------------------------------------- 5. 三重顶 / 头肩顶 / 双顶（颈线）


# ---------------------------------------------------------------- 6. 上升楔形


# ---------------------------------------------------------------- 7. 旗形


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第九节「我们」那一栏）
t5_TOOLS_EXT = {
}


# ======================================================================
# tools_short（probe/工具算_1213/tools_short.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱第八节「做空专用」7 样的计算器（跑批-4 · 2026-12-13 · 《1064》）。

接法：tool_calc.py 会自动把这里的 TOOLS_EXT 并进去；类别都是「做空」，side 自动是 short。
每个函数只用最后一根已经走完的日线及以前的数。价位、股数全部按做空算：止损在上面，目标在下面。
股数 = 本金 × 一笔最多亏的百分比 ÷（止损 − 进场）；本金没给就请用户给。
每段「中文」第一句都是做空的风险（toolbox.md 第八节的规矩），并提一句也可以用板块或指数 ETF。

用到的参数（都从 p 里取，可不传）：
  sector_returns  挑最弱的板块空才用：{"XLE": -12.3, "XLF": -4.1, ...} 各板块 ETF 过去三个月涨跌（%），平台给不了时由用户提供。
"""



# ---------------------------------------------------------------- 小工具
















# ---------------------------------------------------------------- 1. 第四阶段才空


# ---------------------------------------------------------------- 2. 头肩顶跌破后反抽




# ---------------------------------------------------------------- 3. 反弹到下行的 50 日线


# ---------------------------------------------------------------- 4. 熊市旗形下破


# ---------------------------------------------------------------- 5. 假突破诱多后空


# ---------------------------------------------------------------- 6. 挑最弱的板块空


# ---------------------------------------------------------------- 7. 最后一个平台失败




# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第八节「我们」那一栏）
t6_TOOLS_EXT = {
}


# ---- 平铺版的 _load_ext：按文件名顺序，把各 tools_*.py 的 TOOLS_EXT 并进 TOOLS（同代号先到先得，和原来一样）
for _k, _v in t1_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t2_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t3_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t4_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t5_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t6_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v

main = tc_main
TOOLS = tc_TOOLS


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
