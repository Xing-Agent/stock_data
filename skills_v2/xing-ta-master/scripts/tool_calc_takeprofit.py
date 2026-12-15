# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「止盈」这一类：tp_rr、tp_pct、tp_ma_trail、tp_prev_low、tp_resistance、tp_measured、tp_fib、tp_climax、hold_8w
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




def kl_swings(bars, n):
    """左右各 n 根确认过的摆动高点、低点。并列时取最早的一根。"""
    hs, ls = [], []
    for i in range(n, len(bars) - n):
        win = bars[i - n:i + n + 1]
        if bars[i]["high"] == max(x["high"] for x in win) and all(x["high"] < bars[i]["high"] for x in bars[i - n:i]):
            hs.append(i)
        if bars[i]["low"] == min(x["low"] for x in win) and all(x["low"] > bars[i]["low"] for x in bars[i - n:i]):
            ls.append(i)
    return hs, ls




def kl_cluster(levels, width):
    """把靠得近（width 以内）的价位并成一档，返回 (中心价, 碰过几次, 最近一次的位置)。"""
    out = []
    for i, v in sorted(levels, key=lambda x: x[1]):
        if out and v - out[-1]["hi"] <= width:
            g = out[-1]
            g["vals"].append(v)
            g["hi"] = v
            g["last"] = max(g["last"], i)
        else:
            out.append({"vals": [v], "hi": v, "last": i})
    return [(sum(g["vals"]) / len(g["vals"]), len(g["vals"]), g["last"]) for g in out]
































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
K.swings = kl_swings
K.cluster = kl_cluster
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






# ---------------------------------------------------------------- 一、止损












def tc__passed(ctx, level):
    """已经拿着时：进场以来最高有没有到过这个价。"""
    return ctx["held"] and max(b["high"] for b in ctx["since"]) >= level




# ---------------------------------------------------------------- 二、止盈
def tc_tp_rr(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st
    lv = {"1.5 倍（默认：平一半）": tc_r2(e + 1.5 * R), "2 倍": tc_r2(e + 2 * R), "3 倍": tc_r2(e + 3 * R)}
    if tc__passed(ctx, e + 2 * R):
        hh = max(b["high"] for b in ctx["since"]); got3 = hh >= e + 3 * R
        return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "目标价": lv, "进场以来最高": tc_r2(hh), "2 倍已经到过": True, "3 倍已经到过": got3},
                "中文": "按固定盈亏比：你进场 %s、当时的止损 %s，一倍风险 %s，2 倍目标 %s、3 倍目标 %s。进场以来最高到过 %s，%s。照这个办法到了就该全平；现在还拿着，就等于已经换成别的办法在拿了，可以改用「跟着均线走」或「吊灯止损」来管剩下的。" % (
                    tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(hh), "两个目标都到过了" if got3 else "2 倍目标已经到过了，3 倍还没到"),
                "English": "Fixed reward-to-risk: targets %s (2R) and %s (3R); the high since entry is %s, so %s." % (tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(hh), "both were reached" if got3 else "2R was reached")}
    return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "目标价": lv, "2 倍离现价": "%s%%" % tc_r2(2 * R / e * 100)},
            "中文": "按固定盈亏比：进场 %s、止损 %s，一倍风险是 %s。涨到 %s（2 倍风险）或 %s（3 倍风险）全平。我们默认的做法是 %s（1.5 倍）先平一半、剩下的止损挪到成本。" % (
                tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(e + 1.5 * R)),
            "English": "Fixed reward-to-risk: entry %s, stop %s, 1R = %s. Take all off at %s (2R) or %s (3R). Our default is half off at %s (1.5R)." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(e + 1.5 * R))}


def tc_tp_pct(ctx):
    e = ctx["entry"]; a = ctx["atr"]
    return {"算出来的": {"进场价": tc_r2(e), "涨 20%": tc_r2(e * 1.2), "涨 25%": tc_r2(e * 1.25), "20% 相当于几天的正常波动": tc_r2(e * 0.2 / a)},
            "中文": "涨两成到两成半就卖（欧奈尔）：从买点 %s 算，%s 到 %s 之间全部卖出。这只票一天正常波动约 %s，涨 20%% 相当于 %s 天的正常波动。" % (
                tc__usd(e), tc__usd(e * 1.2), tc__usd(e * 1.25), tc__usd(a), tc_r2(e * 0.2 / a)),
            "English": "Sell at +20%% to +25%% (O'Neil): from %s that is %s to %s." % (tc__usd(e), tc__usd(e * 1.2), tc__usd(e * 1.25))}


def tc_tp_ma_trail(ctx):
    c = ctx["closes"]; last = c[-1]; e = ctx["entry"]; volp = ctx["atr"] / last * 100
    use = 10 if volp >= 5 else (20 if volp >= 2.8 else 50)
    m = {n: tc__sma(c, n) for n in (10, 20, 50)}
    return {"算出来的": {"10 日线": tc_r2(m[10]), "20 日线": tc_r2(m[20]), "50 日线": tc_r2(m[50]), "这只票一天波动": "%s%%" % tc_r2(volp), "建议用": "%d 日线" % use,
                      "这条线在成本上方": (m[use] or 0) > e},
            "中文": "跟着均线走：这只票一天波动约 %s%%，%s，用 %d 日线，现在在 %s。浮盈大了以后，哪天收盘跌破这条线，第二天开盘走；盘中刺破不算。（10 日线 %s、20 日线 %s、50 日线 %s，每天收盘后会变。）" % (
                tc_r2(volp), "算波动大的" if use == 10 else ("算中等的" if use == 20 else "算稳的"), use, tc__usd(m[use] or 0), tc__usd(m[10] or 0), tc__usd(m[20] or 0), tc__usd(m[50] or 0)),
            "English": "Trail with a moving average: daily range is about %s%%, so use the %d-day, now at %s. Exit the open after a close below it." % (tc_r2(volp), use, tc__usd(m[use] or 0))}


def tc_tp_prev_low(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    lows = [(i, b[i]["low"]) for i in ls if b[i]["low"] < last][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "跟着前低走：最近没有确认过的回踩低点（要等低点右边走完 5 根才算确认），现在没法用这样工具。", "English": "Trail under swing lows: no confirmed swing low yet."}
    i, lv = lows[-1]; st = lv - 0.5 * a; rising = len(lows) >= 2 and lows[-1][1] > lows[-2][1]
    return {"算出来的": {"最近几个确认的回踩低点": [{"日期": b[j]["date"][:10], "价": tc_r2(v)} for j, v in lows], "止损放在": tc_r2(st), "低点在抬高": rising, "离现价": "%s%%" % tc_r2((last - st) / last * 100)},
            "中文": "跟着前低走：最近一个确认的回踩低点是 %s 的 %s，止损放在它下面半个 ATR，也就是 %s。%s以后每出一个更高的回踩低点（要等右边走完 5 根才算），就把止损挪到新低点下面。" % (
                b[i]["date"][:10], tc__usd(lv), tc__usd(st), "低点在一个比一个高，趋势还在。" if rising else "注意：最近这个低点没有比前一个高，趋势已经不算在抬高。"),
            "English": "Trail under swing lows: latest confirmed swing low %s on %s; stop at %s (half an ATR below). Move it up on each higher swing low." % (tc__usd(lv), b[i]["date"][:10], tc__usd(st))}


def tc__resist(ctx):
    b = ctx["bars"][-250:]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    cl = K.cluster([(i, b[i]["high"]) for i in hs], 0.5 * a)
    return sorted([(v, cnt, b[i]["date"][:10]) for v, cnt, i in cl if v > last])


def tc_tp_resistance(ctx):
    res = tc__resist(ctx); e, st, last = ctx["entry"], ctx["stop"], ctx["last"]; R = e - st
    if not res:
        return {"算出来的": {}, "中文": "到压力位先平：现价上方一年内没有前高，这只票在一年新高附近，没有现成的压力位可用。可以改用「形态量出来的目标」或者「跟着均线走」。",
                "English": "Take profit at resistance: no prior high above price within a year; use a measured target or a trailing average instead."}
    rows = [{"价": tc_r2(v), "碰过几次": c, "最近一次": d, "离现价": "%s%%" % tc_r2((v - last) / last * 100), "是几倍风险": tc_r2((v - e) / R) if R > 0 else None} for v, c, d in res[:3]]
    v0 = res[0][0]
    if ctx["held"] and v0 <= e:
        return {"算出来的": {"上方的压力位": rows, "成本": tc_r2(e)},
                "中文": "到压力位先平：现价上方最近的压力在 %s（一年内碰过 %s 次），但它在你的成本 %s 下面，涨到那里你也还是亏的。所以这样工具现在帮不上「止盈」，这个位置只能当成反弹可能受阻的地方。" % (tc__usd(v0), res[0][1], tc__usd(e)),
                "English": "Take profit at resistance: the nearest resistance %s is below your cost %s, so reaching it would still be a loss." % (tc__usd(v0), tc__usd(e))}
    return {"算出来的": {"上方的压力位": rows},
            "中文": "到压力位先平：上方最近的压力在 %s（一年内碰过 %s 次，最近一次 %s），离现价 %s%%，相当于 %s 倍风险。第一目标放在这里，到了先平一半。%s" % (
                tc__usd(v0), res[0][1], res[0][2], tc_r2((v0 - last) / last * 100), rows[0]["是几倍风险"],
                "注意：这个位置还不到 1.3 倍风险，空间太小，不划算。" if rows[0]["是几倍风险"] is not None and rows[0]["是几倍风险"] < 1.3 else ""),
            "English": "Take profit at resistance: nearest resistance %s (touched %s times in a year), %s%% above price, %sR." % (tc__usd(v0), res[0][1], tc_r2((v0 - last) / last * 100), rows[0]["是几倍风险"])}


def tc__box(ctx, n):
    b = ctx["bars"][-n - 1:-1]          # 今天以前的 n 天（不含今天），和「突破当天买」一个口径
    return max(x["high"] for x in b), min(x["low"] for x in b)


def tc_tp_measured(ctx):
    out = {}
    for n in (20, 40, 60):
        top, bot = tc__box(ctx, n); out["看 %d 天" % n] = {"箱顶": tc_r2(top), "箱底": tc_r2(bot), "箱高": tc_r2(top - bot), "量出来的目标": tc_r2(top + (top - bot))}
    top, bot = tc__box(ctx, 40)
    return {"算出来的": out,
            "中文": "形态量出来的目标：今天以前 40 天的箱体是 %s 到 %s，高 %s。从箱顶往上量一倍，目标是 %s。%s（看 20 天的箱体，目标是 %s；看 60 天是 %s。）" % (
                tc__usd(bot), tc__usd(top), tc__usd(top - bot), tc__usd(2 * top - bot),
                "今天收盘 %s 已经站上箱顶，这个目标现在作数。" % tc__usd(ctx["last"]) if ctx["last"] > top else "这个目标要等真的收盘突破 %s 以后才作数；现在还在箱子里，只是预估。" % tc__usd(top),
                tc__usd(out["看 20 天"]["量出来的目标"]), tc__usd(out["看 60 天"]["量出来的目标"])),
            "English": "Measured move: the 40-day box is %s to %s (height %s); projected target %s, valid only after a close above %s." % (tc__usd(bot), tc__usd(top), tc__usd(top - bot), tc__usd(2 * top - bot), tc__usd(top))}


def tc_tp_fib(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5)
    if not hs or not ls:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    hi = hs[-1]; lo_c = [i for i in ls if i < hi]
    if not lo_c:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    lo = lo_c[-1]; A, B = b[lo]["low"], b[hi]["high"]; pull = min(x["low"] for x in b[hi:]); d = B - A
    t1, t2 = pull + 1.272 * d, pull + 1.618 * d
    return {"算出来的": {"前一段涨": {"从": tc_r2(A), "到": tc_r2(B), "日期": [b[lo]["date"][:10], b[hi]["date"][:10]], "涨了": tc_r2(d)}, "回调最低": tc_r2(pull), "1.272 倍": tc_r2(t1), "1.618 倍": tc_r2(t2)},
            "中文": "斐波那契扩展：前一段从 %s（%s）涨到 %s（%s），涨了 %s；之后回调最低到 %s。从回调低点往上量，1.272 倍在 %s，1.618 倍在 %s，在这两个位置分批平。" % (
                tc__usd(A), b[lo]["date"][:10], tc__usd(B), b[hi]["date"][:10], tc__usd(d), tc__usd(pull), tc__usd(t1), tc__usd(t2)),
            "English": "Fibonacci extension: prior swing %s to %s; pullback low %s; 1.272x at %s, 1.618x at %s." % (tc__usd(A), tc__usd(B), tc__usd(pull), tc__usd(t1), tc__usd(t2))}


def tc_tp_climax(ctx):
    b = ctx["bars"]; a = ctx["atr"]; v20 = sum(x["volume"] for x in b[-21:-1]) / 20.0 if len(b) > 21 else 0; t = b[-1]
    rng = t["high"] - t["low"]; up = t["close"] > t["open"]; ratio = t["volume"] / v20 if v20 else None
    hit = bool(up and ratio and ratio >= 2.5 and rng >= 1.8 * a)
    res = tc__resist(ctx); near = res and (res[0][0] - t["close"]) <= 0.8 * a
    return {"算出来的": {"今天的量是 20 日均量的几倍": tc_r2(ratio), "今天振幅是几个 ATR": tc_r2(rng / a), "今天收涨": up, "算不算放量大阳线（量 ≥2.5 倍、振幅 ≥1.8 个 ATR、收涨）": hit,
                      "离上方压力不到 0.8 个 ATR": bool(near), "对应的门槛": {"量要到": tc_r2(2.5 * v20), "振幅要到": tc_r2(1.8 * a)}},
            "中文": "放量就先走一部分（《华尔街幽灵》规则三）：今天的量是 20 日均量的 %s 倍，振幅是 %s 个 ATR，%s。门槛是量 2.5 倍以上、振幅 1.8 个 ATR 以上、而且是涨的。%s个股财报后 3 天不用这条，那时放量常常是起点。" % (
                tc_r2(ratio), tc_r2(rng / a), "收涨" if up else "收跌", "今天算，照这个办法收盘前平一半；明天不创新高、又收破今天实体一半就清掉。" if hit else "今天不算，不用动。"),
            "English": "Sell into a volume climax (Phantom of the Pits rule 3): today's volume is %sx the 20-day average and the range is %s ATR. Threshold: 2.5x volume, 1.8 ATR range, up day. %s" % (
                tc_r2(ratio), tc_r2(rng / a), "Today qualifies: sell half before the close." if hit else "Today does not qualify.")}


# ---------------------------------------------------------------- 三、进场






# ---------------------------------------------------------------- 五、加仓










# ---------------------------------------------------------------- 六、仓位








# ---------------------------------------------------------------- 四、选股（单只票能算的）




# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
    "tp_rr":           (tc_tp_rr, "固定盈亏比", ["盈亏比", "2R", "3R"], "止盈", "试过·没试出"),
    "tp_pct":          (tc_tp_pct, "涨两成到两成半就卖", ["涨20%卖", "两成"], "止盈", "试过·没试出"),
    "tp_ma_trail":     (tc_tp_ma_trail, "跟着均线走", ["均线跟踪", "均线止盈"], "止盈", "试过·没试出（2008 那段更好，另一段更差）"),
    "tp_prev_low":     (tc_tp_prev_low, "跟着前低走", ["前低", "抬高的低点"], "止盈", "试过·没试出"),
    "tp_resistance":   (tc_tp_resistance, "到压力位先平", ["压力位", "前高止盈"], "止盈", "试过·没试出"),
    "tp_measured":     (tc_tp_measured, "形态量出来的目标", ["量度目标", "等距"], "止盈", "试过·没试出：只在 2015–2021 好"),
    "tp_fib":          (tc_tp_fib, "斐波那契扩展", ["斐波那契", "1.618"], "止盈", "试过·没试出"),
    "tp_climax":       (tc_tp_climax, "放量就先走一部分", ["放量减仓", "高潮式上涨", "放量大阳线"], "止盈", "试过·没试出：影响很小，两段有正有负"),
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

t2_r2 = tc_r2   # 平铺版：原来 from tool_calc import r2
t2__usd = tc__usd   # 平铺版：原来 from tool_calc import _usd


# ---------------------------------------------------------------- 小零件
def t2__d(b):
    return b["date"][:10]






def t2__index_down(ctx):
    """大盘（SPY）收盘在 200 日线下 → 算大盘在跌。没给大盘数据返回 None。"""
    ix = ctx.get("index") or []
    if len(ix) < 200:
        return None
    c = [x["close"] for x in ix]
    return c[-1] < sum(c[-200:]) / 200.0










# ---------------------------------------------------------------- 三、进场








# ---------------------------------------------------------------- 五、加仓减仓














# ---------------------------------------------------------------- 二、止盈
def t2_hold_8w(ctx):
    """三周涨两成就多拿（欧奈尔）：突破后 3 周内就涨了 20%，至少拿满 8 周再看。别用：大盘转弱时。"""
    if not ctx["held"]:
        e = ctx["entry"]
        return {"算出来的": {"进场价": t2_r2(e), "涨两成的价": t2_r2(e * 1.2)},
                "中文": "三周涨两成就多拿：从突破买进那天算，3 周（15 个交易日）以内就涨到买价的 1.2 倍（按 %s 买就是 %s），就至少拿满 8 周再看，中间不因为涨了两成就卖。把你的买进日期和价格告诉我，我帮你看中没中、要拿到哪天。" % (t2__usd(e), t2__usd(e * 1.2)),
                "English": "Hold 8 weeks after a fast 20%% gain: if price reaches %s within 15 trading days of entry, hold at least 8 weeks." % t2__usd(e * 1.2)}
    e = ctx["entry"]; seg = ctx["since"]; last = ctx["last"]
    first15 = seg[:15]; tgt = e * 1.2
    hit = [x for x in first15 if x["high"] >= tgt]
    ed = _dt.date.fromisoformat(t2__d(seg[0])); until = ed + _dt.timedelta(weeks=8)
    asof = _dt.date.fromisoformat(t2__d(ctx["bars"][-1]))
    mk = t2__index_down(ctx)
    num = {"进场价": t2_r2(e), "涨两成的价": t2_r2(tgt), "进场以来第几个交易日": len(seg), "前 15 个交易日里到过两成": bool(hit),
           "第一次到的日期": t2__d(hit[0]) if hit else None, "至少拿到": str(until) if hit else None, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这条在大盘转弱时不用，照平常的止损走。" if mk else "")
    if hit:
        left = (until - asof).days
        zh = "三周涨两成就多拿：你 %s 进场，%s 就涨到了 %s（买价的 1.2 倍），是第 %d 个交易日，算中了。照这个办法至少拿到 %s（8 周）再看，%s。这期间不因为涨了两成就卖；但原来的止损照样管着，跌破了还是要走。%s" % (
            seg[0]["date"][:10], t2__d(hit[0]), t2__usd(tgt), seg.index(hit[0]) + 1, until, "还有 %d 天" % left if left > 0 else "已经拿满了，按平常的止盈走", mk_zh)
    elif len(seg) <= 15:
        zh = "三周涨两成就多拿：你进场第 %d 个交易日，进场以来最高 %s，还没到 %s（两成）。还剩 %d 个交易日，这期间到了就至少拿满 8 周（到 %s）。%s" % (
            len(seg), t2__usd(max(x["high"] for x in seg)), t2__usd(tgt), 15 - len(seg), until, mk_zh)
    else:
        zh = "三周涨两成就多拿：进场头 15 个交易日里最高只到 %s，没到两成（%s），这一条不适用，照平常的止盈走。" % (t2__usd(max(x["high"] for x in first15)), t2__usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Fast-gain hold: %s." % ("hit, hold until %s" % until if hit else "not triggered")}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md「我们」一栏)
t2_TOOLS_EXT = {
    "hold_8w":           (t2_hold_8w, "三周涨两成就多拿", ["8周规则", "八周", "三周两成"], "止盈", "试过：在我们的出场里几乎碰不到（多数单子涨到两成之前已经先平了一半）"),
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
