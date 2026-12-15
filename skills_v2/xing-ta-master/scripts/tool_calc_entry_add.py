# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「进场加仓」这一类：entry_pullback_ma、entry_breakout_day、entry_false_break、add_pyramid、add_oneil、add_turtle、add_box3、entry_vol_dryup、entry_pocket_pivot、entry_vcp、add_new_base、add_pullback_50、add_after_breakeven、trim_far_200、trim_pre_earnings、ix_ltf_confirm、ix_orb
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


def kl_sma(vals, n, i):
    return sum(vals[i - n + 1:i + 1]) / n if i >= n - 1 else None


def kl_atr(bars, n=14):
    trs = []
    for i, b in enumerate(bars):
        pc = bars[i - 1]["close"] if i else b["close"]
        trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    return sum(trs[-n:]) / min(n, len(trs))


def kl_regime(bars):
    """卡里的日线行情三分法。"""
    c = [b["close"] for b in bars]
    i = len(c) - 1
    if i < 53:
        return "数据不够"
    m20, m50, m20p = kl_sma(c, 20, i), kl_sma(c, 50, i), kl_sma(c, 20, i - 3)
    if c[i] > m20 > m50 and m20 > m20p:
        return "上涨"
    if c[i] < m20 < m50 and m20 < m20p:
        return "下跌"
    return "震荡"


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


def kl_zigzag(bars, hs, ls, min_move):
    """把摆动点连成一段一段：相邻两个拐点至少差 min_move，同向的只留更极端的那个。"""
    pts = sorted([(i, "H", bars[i]["high"]) for i in hs] + [(i, "L", bars[i]["low"]) for i in ls])
    piv = []
    for i, t, v in pts:
        if not piv:
            piv.append((i, t, v))
            continue
        pi, pt, pv = piv[-1]
        if t == pt:
            if (t == "H" and v > pv) or (t == "L" and v < pv):
                piv[-1] = (i, t, v)
        elif abs(v - pv) >= min_move:
            piv.append((i, t, v))
    return piv


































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
K.regime = kl_regime
K.swings = kl_swings
K.zigzag = kl_zigzag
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












def tc__passed(ctx, level):
    """已经拿着时：进场以来最高有没有到过这个价。"""
    return ctx["held"] and max(b["high"] for b in ctx["since"]) >= level




# ---------------------------------------------------------------- 二、止盈












def tc__box(ctx, n):
    b = ctx["bars"][-n - 1:-1]          # 今天以前的 n 天（不含今天），和「突破当天买」一个口径
    return max(x["high"] for x in b), min(x["low"] for x in b)








# ---------------------------------------------------------------- 三、进场
def tc_entry_pullback_ma(ctx):
    c = ctx["closes"]; last = c[-1]; b = ctx["bars"]; v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0 if len(b) > 51 else 0
    rows = {}
    for n in (10, 20, 50):
        v = tc__sma(c, n)
        if v:
            rows["%d 日线" % n] = {"价": tc_r2(v), "离现价": "%s%%" % tc_r2((last - v) / last * 100), "现价在它上方": last > v}
    volok = v50 and b[-1]["volume"] < 0.7 * v50
    m20 = tc__sma(c, 20); a = ctx["atr"]; st = (m20 or last) - a
    num, szh, sen = tc__size_note(dict(ctx, entry=m20 or last), st)
    return {"算出来的": dict({"均线": rows, "今天的量是 50 日均量的": "%s%%" % tc_r2(b[-1]["volume"] / v50 * 100) if v50 else None, "算缩量（不到七成）": bool(volok), "按 20 日线进的止损（线下一个 ATR）": tc_r2(st)}, **num),
            "中文": "回踩均线买：10 日线在 %s、20 日线在 %s、50 日线在 %s。等价格回到线附近、而且量缩到平时的七成以下、当天收在线上方，再进。以 20 日线为例：在 %s 附近进，止损放线下一个 ATR 也就是 %s。今天的量是平时的 %s%%，%s。%s" % (
                tc__usd(rows.get("10 日线", {}).get("价") or 0), tc__usd(rows.get("20 日线", {}).get("价") or 0), tc__usd(rows.get("50 日线", {}).get("价") or 0), tc__usd(m20 or 0), tc__usd(st),
                tc_r2(b[-1]["volume"] / v50 * 100) if v50 else "—", "算缩量" if volok else "不算缩量", szh),
            "English": "Buy the pullback to a moving average: 10-day %s, 20-day %s, 50-day %s. Wait for price to return on light volume (under 70%% of average) and close above the line. Using the 20-day: enter near %s, stop %s. %s" % (
                tc__usd(rows.get("10 日线", {}).get("价") or 0), tc__usd(rows.get("20 日线", {}).get("价") or 0), tc__usd(rows.get("50 日线", {}).get("价") or 0), tc__usd(m20 or 0), tc__usd(st), sen)}


def tc_entry_breakout_day(ctx):
    b = ctx["bars"]; top = max(x["high"] for x in b[-41:-1]); v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0; t = b[-1]
    broke = t["close"] > top; volx = t["volume"] / v50 if v50 else None; lim = top * 1.05; a = ctx["atr"]; st = top - a
    num, szh, sen = tc__size_note(dict(ctx, entry=top), st)
    return {"算出来的": dict({"箱顶（前 40 天最高）": tc_r2(top), "最高追到（突破价上方 5%）": tc_r2(lim), "今天收盘站上了箱顶": broke, "量够不够（1.5 倍以上）": bool(broke and (volx or 0) >= 1.5), "今天算不算放量突破": bool(broke and (volx or 0) >= 1.5), "今天的量是 50 日均量的几倍": tc_r2(volx), "量要到（1.5 倍）": tc_r2(1.5 * v50), "止损（箱顶下一个 ATR）": tc_r2(st)}, **num),
            "中文": "突破当天买：箱顶在 %s（前 40 天最高）。哪天放量（量到 50 日均量的 1.5 倍以上，也就是 %s 股以上）收盘站上去，当天买；但价格超过 %s（突破价上方 5%%）就不追了。止损放箱顶下面一个 ATR，%s。今天%s。%s" % (
                tc__usd(top), "{:,.0f}".format(1.5 * v50), tc__usd(lim), tc__usd(st),
                ("收盘已经放量突破，量是平时的 %s 倍，条件满足" % tc_r2(volx) if (volx or 0) >= 1.5 else "收盘站上去了，但量只有平时的 %s 倍、不到 1.5 倍，按规矩不算，不买" % tc_r2(volx)) if broke else "还没突破", szh),
            "English": "Buy the breakout day: box top %s. Buy on a close above it with volume at least 1.5x average, but do not chase above %s. Stop %s. %s" % (tc__usd(top), tc__usd(lim), tc__usd(st), sen)}


def tc_entry_false_break(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b[:-1], 5); a = ctx["atr"]; t = b[-1]
    lows = [b[i]["low"] for i in ls][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "假跌破收回：最近没有确认过的前低，现在没法用。", "English": "False-break reclaim: no confirmed prior low."}
    lv = lows[-1]; hit = t["low"] < lv and t["close"] > lv; st = min(t["low"], lv) - 0.3 * a
    return {"算出来的": {"前低": tc_r2(lv), "今天最低": tc_r2(t["low"]), "今天收盘": tc_r2(t["close"]), "今天算不算（刺破前低又收回上方）": hit, "止损（假跌破最低点下 0.3 个 ATR）": tc_r2(st) if hit else None},
            "中文": "假跌破收回：前低在 %s。要等价格跌破它、又在当天或几天内收盘收回到它上方，收回那天买，止损放在刺破的最低点下面一点。今天%s。提醒：这样工具要挑这只票自己大周期在涨的时候用，在跌的票上抄假跌破是亏的。" % (
                tc__usd(lv), "最低到 %s、收盘 %s，算收回了，止损放 %s" % (tc__usd(t["low"]), tc__usd(t["close"]), tc__usd(st)) if hit else "还没出现"),
            "English": "False-break reclaim: prior low %s. Wait for a break below it and a close back above; buy that day with a stop just under the spike low. %s" % (tc__usd(lv), "Today qualifies; stop %s." % tc__usd(st) if hit else "Not triggered today.")}


# ---------------------------------------------------------------- 五、加仓
def tc__alloc(ctx, weights, risk_stop_first):
    """按第一笔的风险定总量：第一笔 = 总量 × w1，第一笔打到止损亏的钱 = 本金 × risk_pct。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    if not cap:
        return None
    d = abs(e - risk_stop_first)
    n1 = tc__shares(cap, rp, d) or 0
    total = int(n1 / weights[0]) if weights[0] else 0
    return [n1] + [int(total * w) for w in weights[1:]]


def tc_add_pyramid(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; lv = [e, e + 1.5 * R, e + 3 * R]; w = [0.5, 0.3, 0.2]; sh = tc__alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": tc_r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    avg = sum(lv[i] * w[i] for i in range(3))
    if tc__passed(ctx, lv[1]):
        hh = max(b["high"] for b in ctx["since"]); n_passed = 2 if hh >= lv[2] else 1
        return {"算出来的": {"三笔": rows, "进场以来最高": tc_r2(hh), "已经过去的加仓位": n_passed},
                "中文": "金字塔加仓（5 成、3 成、2 成）：照你 %s 的进场价，第二笔该在 %s、第三笔该在 %s 加。进场以来最高到过 %s，%s。过去的价位不要追着补：现价 %s 离它们已经远了，现在补等于把成本抬高。要加，等它横出一个新平台、再突破时再说。" % (
                    tc__usd(lv[0]), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(hh), "两个加仓位都已经过去了" if n_passed == 2 else "第二笔的位置已经过去了", tc__usd(ctx["last"])),
                "English": "Pyramid adds were due at %s and %s; the high since entry is %s, so %s. Do not chase them now." % (tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(hh), "both have passed" if n_passed == 2 else "the first has passed")}
    return {"算出来的": {"三笔": rows, "三笔买满后的平均成本": tc_r2(avg), "买满后止损至少挪到": tc_r2(lv[1])},
            "中文": "金字塔加仓（5 成、3 成、2 成）：第一笔 %s 进%s；涨到 %s（赚 1.5 倍风险、第一笔止损已经挪到成本）加第二笔%s；再涨到 %s 加第三笔%s。三笔买满后平均成本是 %s，止损至少挪到第二笔的价 %s，这样回调下来整笔不亏。亏着的时候不加。" % (
                tc__usd(lv[0]), "，%s 股" % sh[0] if sh else "", tc__usd(lv[1]), "，%s 股" % sh[1] if sh else "", tc__usd(lv[2]), "，%s 股" % sh[2] if sh else "", tc__usd(avg), tc__usd(lv[1])),
            "English": "Pyramid 50/30/20: first buy %s; add at %s (+1.5R, first stop at breakeven); add again at %s. Average cost %s; stop at least at %s once full." % (tc__usd(lv[0]), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(avg), tc__usd(lv[1]))}


def tc_add_oneil(ctx):
    e = ctx["entry"]; st = e * 0.93; lv = [e, e * 1.0225, e * 1.045]; w = [0.5, 0.3, 0.2]; sh = tc__alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": tc_r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    return {"算出来的": {"三笔": rows, "不再加的线（突破价上方 5%）": tc_r2(e * 1.05), "止损（买点下 7%）": tc_r2(st)},
            "中文": "欧奈尔的加法：突破价 %s 买一半%s；涨到 %s（+2%% 到 +2.5%%）加三成%s；再涨到 %s 加两成%s。价格超过 %s（突破价上方 5%%）就不再加。止损统一放买点下方 7%%，%s。前提是大盘顺风、突破当天放量。" % (
                tc__usd(e), "，%s 股" % sh[0] if sh else "", tc__usd(lv[1]), "，%s 股" % sh[1] if sh else "", tc__usd(lv[2]), "，%s 股" % sh[2] if sh else "", tc__usd(e * 1.05), tc__usd(st)),
            "English": "O'Neil adds: half at the pivot %s, 30%% at %s, 20%% at %s; no adds above %s. Stop 7%% below at %s." % (tc__usd(e), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(e * 1.05), tc__usd(st))}


def tc_add_turtle(ctx):
    e, a = ctx["entry"], ctx["atr"]; cap = ctx["capital"]; unit = int(cap * 0.01 / a) if cap else None
    rows = [{"第几份": i + 1, "价": tc_r2(e + 0.5 * a * i), "加完后所有份的止损": tc_r2(e + 0.5 * a * i - 2 * a), "股数": unit} for i in range(4)]
    if unit and unit * e * 4 > cap:
        can = int(cap // (unit * e)) if unit * e > 0 else 0
        return {"算出来的": {"ATR": tc_r2(a), "四份": rows, "每份的大小": "%s 股，约占本金 %s%%" % (unit, tc_r2(unit * e / cap * 100)), "现金够买几份": can},
                "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR = %s 股，一份就要占本金的 %s%%。四份加满要 %s%% 的本金，你的现金%s。这只票波动太小，照搬海龟的四份加法不合适；海龟原本是用在带杠杆的期货上的。价位照旧给你：第一份 %s，之后每涨 %s 加一份，在 %s、%s、%s。" % (
                    unit, tc_r2(unit * e / cap * 100), tc_r2(unit * e * 4 / cap * 100), "只够 %s 份" % can if can else "连一份都不够", tc__usd(e), tc__usd(0.5 * a), tc__usd(rows[1]["价"]), tc__usd(rows[2]["价"]), tc__usd(rows[3]["价"])),
                "English": "Turtle adds: one unit is %s shares (%s%% of the account); four units would need %s%% of the account, more than your cash. The method was built for leveraged futures." % (unit, tc_r2(unit * e / cap * 100), tc_r2(unit * e * 4 / cap * 100))}
    return {"算出来的": {"ATR": tc_r2(a), "四份": rows, "每份的大小": "账户的 1% ÷ ATR" + ("= %s 股" % unit if unit else "")},
            "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR%s。第一份 %s 进；每涨半个 ATR（%s）加一份，依次在 %s、%s、%s，最多四份。每加一份，所有份的止损一起上移到最新那份下方 2 个 ATR（四份买满时止损在 %s）。提醒：四份全打到止损大约亏账户的 5%%，比我们默认的一笔 0.5%% 大得多，震荡行情里加完就回吐。" % (
                "，你的账户是每份 %s 股" % unit if unit else "", tc__usd(e), tc__usd(0.5 * a), tc__usd(rows[1]["价"]), tc__usd(rows[2]["价"]), tc__usd(rows[3]["价"]), tc__usd(rows[3]["加完后所有份的止损"])),
            "English": "Turtle adds: unit = 1%% of the account / ATR. Enter at %s, add a unit every half ATR (%s) up to four; all stops move to 2 ATR below the newest unit." % (tc__usd(e), tc__usd(0.5 * a))}


def tc_add_box3(ctx):
    """Lin 实盘的做法（2026-12-13）：箱底进、中轴走稳加、放量突破后回踩不破再加；4 : 4 : 2。还在试。"""
    a = ctx["atr"]; n = int(ctx["p"].get("box_days", 40)); top, bot = tc__box(ctx, n); mid = (top + bot) / 2.0; h = top - bot; last = ctx["last"]
    ok = h >= 2.5 * a
    e1, e2, e3 = bot + 0.25 * a, mid, top; s1 = bot - 0.3 * a; w = [0.4, 0.4, 0.2]
    sh = tc__alloc(dict(ctx, entry=e1), w, s1)
    avg2 = (e1 * w[0] + e2 * w[1]) / (w[0] + w[1]); avg3 = e1 * w[0] + e2 * w[1] + e3 * w[2]
    hard2 = (e2 - a) >= avg2 + 0.1 * a; hard3 = (e3 - a) >= avg3 + 0.1 * a
    pos = (last - bot) / h if h > 0 else 0.5
    where = "箱底附近" if pos <= 0.25 else ("箱底到中轴之间" if pos < 0.5 else ("中轴到箱顶之间" if pos <= 1 else "已经在箱顶上方"))
    rows = [{"第几笔": 1, "在哪": "箱底附近", "价": tc_r2(e1), "占比": "4 成", "股数": sh[0] if sh else None, "止损": tc_r2(s1)},
            {"第几笔": 2, "在哪": "中轴（连着 2 天收在上方、缩量）", "价": tc_r2(e2), "占比": "4 成", "股数": sh[1] if sh else None, "加完回调一个 ATR 还不亏": hard2},
            {"第几笔": 3, "在哪": "放量突破后回踩箱顶不破", "价": tc_r2(e3), "占比": "2 成", "股数": sh[2] if sh else None, "加完回调一个 ATR 还不亏": hard3}]
    zh = "按箱体分三笔加（4 : 4 : 2）：今天以前 %d 天的箱体是 %s 到 %s，中轴 %s，现价 %s 在%s。" % (n, tc__usd(bot), tc__usd(top), tc__usd(mid), tc__usd(last), where)
    if not ok:
        zh += "这个箱体只有 %s 个 ATR 高，太窄（要 2.5 个以上），不适合用这套加法。" % tc_r2(h / a)
    else:
        zh += "第一笔在箱底附近 %s 进%s，止损 %s。第二笔等价格连着 2 天收在中轴 %s 上方、而且是缩量的，再加%s。第三笔等放量突破箱顶 %s 以后不追，回踩箱顶不破、收阳再加%s；6 天不回踩就不加这一笔。" % (
            tc__usd(e1), "，%s 股" % sh[0] if sh else "", tc__usd(s1), tc__usd(e2), "，%s 股" % sh[1] if sh else "", tc__usd(e3), "，%s 股" % sh[2] if sh else "")
        zh += "前两笔的平均成本是 %s：就算后来没突破、掉回来，在中轴附近走也基本不亏。三笔买满平均成本 %s。" % (tc__usd(avg2), tc__usd(avg3))
        if not hard3:
            zh += "注意：第三笔加完以后，回调一个 ATR 整笔会回到成本附近，这一笔要少加或不加。"
    return {"算出来的": {"箱体": {"看几天": n, "箱顶": tc_r2(top), "箱底": tc_r2(bot), "中轴": tc_r2(mid), "箱高是几个 ATR": tc_r2(h / a), "够不够宽": ok, "现价在": where},
                      "三笔": rows, "前两笔平均成本": tc_r2(avg2), "三笔平均成本": tc_r2(avg3)},
            "中文": zh,
            "English": "Three-step box adds (40/40/20): %d-day box %s to %s, midline %s. First buy near the bottom at %s (stop %s); add at the midline %s after two closes above it on light volume; add last on a pullback that holds the box top %s after a high-volume breakout. Average cost after two buys: %s." % (
                n, tc__usd(bot), tc__usd(top), tc__usd(mid), tc__usd(e1), tc__usd(s1), tc__usd(e2), tc__usd(e3), tc__usd(avg2))}


# ---------------------------------------------------------------- 六、仓位








# ---------------------------------------------------------------- 四、选股（单只票能算的）




# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
    "entry_pullback_ma": (tc_entry_pullback_ma, "回踩均线买", ["回踩均线", "回踩20日线", "回踩50日线"], "进场", "试过·没试出"),
    "entry_breakout_day": (tc_entry_breakout_day, "突破当天买", ["突破买", "追突破"], "进场", "试过·没试出：两段时间每笔都不如等回踩"),
    "entry_false_break": (tc_entry_false_break, "假跌破收回", ["假跌破", "弹簧", "spring"], "进场", "试过·没试出；要挑这只票自己在涨的时候用"),
    "add_pyramid":     (tc_add_pyramid, "金字塔加仓", ["金字塔"], "加仓", "试过·没试出"),
    "add_oneil":       (tc_add_oneil, "欧奈尔的加法", ["欧奈尔加仓"], "加仓", "试过·没试出"),
    "add_turtle":      (tc_add_turtle, "海龟的加法", ["海龟加仓"], "加仓", "试过·没试出：赚得更多，最深亏也更深"),
    "add_box3":        (tc_add_box3, "按箱体分三笔加", ["箱体加仓", "箱底中轴突破", "4:4:2"], "加仓", "试过：不会多赚，好处是回撤小（比一次下满最深亏损约一半）；箱底那一笔要挑这只票自己大周期在涨的时候"),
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
t2__sma = tc__sma   # 平铺版：原来 from tool_calc import _sma
t2__size_note = tc__size_note   # 平铺版：原来 from tool_calc import _size_note


# ---------------------------------------------------------------- 小零件
def t2__d(b):
    return b["date"][:10]


def t2__vavg(bars, n, end=None):
    """bars[end-n:end] 的平均量（end 默认是最后一根之前，不含今天）。"""
    end = len(bars) - 1 if end is None else end
    seg = bars[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def t2__trend_note(ctx):
    """这只票自己的日线趋势：收盘在 50 日线上、50 日线比 10 天前高 → 上涨趋势。"""
    c = ctx["closes"]
    m50 = t2__sma(c, 50); m50p = sum(c[-60:-10]) / 50.0 if len(c) >= 60 else None
    up = bool(m50 and m50p and c[-1] > m50 and m50 > m50p)
    return up, m50


def t2__index_down(ctx):
    """大盘（SPY）收盘在 200 日线下 → 算大盘在跌。没给大盘数据返回 None。"""
    ix = ctx.get("index") or []
    if len(ix) < 200:
        return None
    c = [x["close"] for x in ix]
    return c[-1] < sum(c[-200:]) / 200.0


def t2__first_stop(ctx):
    """第一笔的止损：first_stop → stop → 进场前 10 天最低 − 半个 ATR。返回 (价, 从哪来的)。"""
    p = ctx["p"]; e = ctx["entry"]
    for k, nm in (("first_stop", "你给的第一笔止损"), ("stop", "你给的止损")):
        v = p.get(k)
        try:
            v = float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            v = None
        if v is not None and v < e:
            return v, nm
    bars = ctx["daily_all"]; ed = p.get("entry_date")
    upto = [b for b in bars if ed and t2__d(b) < str(ed)[:10]]
    pre = upto[-10:] or ctx["bars"][-10:]
    a = ctx["K"].atr(upto[-(14 + 1):]) if len(upto) >= 2 else ctx["atr"]   # 进场那时候的 ATR（进场前一天为止的 14 天），不用今天的
    est = min(b["low"] for b in pre) - 0.5 * a
    if est >= e:   # 进场价比那 10 天的最低还低（多半是低吸进的），估出来的止损在进场价上方，没法用
        return e - a, "按进场价下方一个 ATR 估的"
    return est, "按进场前 10 天最低减半个 ATR 估的"


def t2__user_stop(ctx):
    v = ctx["p"].get("stop")
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def t2__held_shares(ctx):
    v = ctx["p"].get("shares")
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def t2__need_entry_date(name):
    zh = "%s：这个工具是给已经拿着的单子用的。把你的进场日期和进场价告诉我（还有现在的止损），我才能按你那一笔算。" % name
    return {"算出来的": {}, "中文": zh, "English": "%s needs an open position: tell me your entry date, entry price and current stop." % name}


# ---------------------------------------------------------------- 三、进场
def t2_entry_vol_dryup(ctx):
    """缩量回调后放量启动（拉希克）：连着回调 3~7 天、量越来越小；第一根放量（50 日均量的 1.3 倍以上）阳线越过前一天高点时买。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; up, m50 = t2__trend_note(ctx); v50 = t2__vavg(b, 50)
    # 今天之前（或含今天）的连续回调：收盘一天比一天低
    def run_end(k):
        n = 0
        while k - n - 1 >= 0 and b[k - n]["close"] < b[k - n - 1]["close"]:
            n += 1
        return n
    trig_today = t["close"] > t["open"] and t["high"] > b[-2]["high"] and v50 and t["volume"] >= 1.3 * v50
    k = len(b) - 2 if trig_today else len(b) - 1        # 今天是放量阳线的话，回调段到昨天为止
    n = run_end(k)
    seg = b[k - n + 1:k + 1] if n else []
    shrink = len(seg) >= 3 and seg[-1]["volume"] < seg[0]["volume"] and \
        sum(x["volume"] for x in seg[len(seg) // 2:]) / max(1, len(seg) - len(seg) // 2) < sum(x["volume"] for x in seg[:max(1, len(seg) // 2)]) / max(1, len(seg) // 2)
    setup = 3 <= n <= 7 and shrink
    plow = min(x["low"] for x in seg) if seg else t["low"]
    st = plow - 0.5 * a
    num = {"这只票在上涨趋势里（收在 50 日线上、50 日线向上）": up, "50 日线": t2_r2(m50), "连着回调了几天": n,
           "回调里的量越来越小": bool(shrink), "回调最低": t2_r2(plow), "放量要到（50 日均量的 1.3 倍）": t2_r2(1.3 * v50) if v50 else None}
    if not up:
        zh = "缩量回调后放量启动：这只票现在不在上涨趋势里（收盘 %s，50 日线 %s%s），这个工具是给上涨趋势里的短回调用的，下跌趋势里出现多半只是反弹，现在用不上。" % (
            t2__usd(t["close"]), t2__usd(m50 or 0), "" if (m50 and t["close"] > m50) else "，收在线下")
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: the stock is not in an uptrend now, so this setup does not apply."}
    if trig_today and setup:
        ent = max(t["open"], b[-2]["high"])          # 越过前一天高点那一刻的价（开盘就跳过去的按开盘价）
        num, szh, sen = t2__merge_size(num, ctx, ent, st)
        num.update({"今天算触发": True, "进场价（越过昨天高点那一刻）": t2_r2(ent), "今天收盘": t2_r2(t["close"]), "止损（回调最低下半个 ATR）": t2_r2(st)})
        zh = "缩量回调后放量启动：前面连着回调了 %d 天、量一天比一天小，回调最低 %s；今天放量（量是 50 日均量的 %s 倍）收阳、盘中越过了昨天的高点 %s，算触发。规矩是越过那一刻买，按 %s 算（今天收在 %s）；止损放回调最低下面半个 ATR，%s。%s" % (
            n, t2__usd(plow), t2_r2(t["volume"] / v50), t2__usd(b[-2]["high"]), t2__usd(ent), t2__usd(t["close"]), t2__usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: %d-day pullback on shrinking volume, triggered today above %s; entry %s, stop %s. %s" % (n, t2__usd(b[-2]["high"]), t2__usd(ent), t2__usd(st), sen)}
    if setup:
        trig = t["high"]; num, szh, sen = t2__merge_size(num, ctx, trig, st)
        num.update({"今天算触发": False, "等的价（越过今天最高）": t2_r2(trig), "止损（回调最低下半个 ATR）": t2_r2(st)})
        zh = "缩量回调后放量启动：已经连着回调 %d 天、量一天比一天小，回调最低 %s，样子对了。还差最后一步：等哪天放量（量到 %s 股以上，平时的 1.3 倍）收阳、并且越过前一天高点——明天就是越过 %s。越过那天进，止损放 %s（回调最低下面半个 ATR）。回调拉长到 7 天以上还没启动，就不算这个样子了。%s" % (
            n, t2__usd(plow), "{:,.0f}".format(1.3 * v50), t2__usd(trig), t2__usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: setup in place (%d down days on shrinking volume). Buy on an up day above %s with volume at least %s; stop %s. %s" % (n, t2__usd(trig), "{:,.0f}".format(1.3 * v50), t2__usd(st), sen)}
    why = "现在没有在回调" if n == 0 else ("只回调了 %d 天，要 3~7 天" % n if n < 3 else ("回调了 %d 天，超过 7 天就不算短回调了" % n if n > 7 else "回调了 %d 天，但量没有越缩越小" % n))
    zh = "缩量回调后放量启动：这只票在上涨趋势里，但%s，样子还没出来。要等它连着跌 3~7 天、量一天比一天小，再出一根放量（平时的 1.3 倍以上）越过前一天高点的阳线，那天才进。" % why
    return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: uptrend, but no qualifying pullback yet (%s down days)." % n}


def t2__merge_size(num, ctx, entry, stop):
    s, szh, sen = t2__size_note(dict(ctx, entry=entry), stop)
    out = dict(num); out.update(s)
    return out, szh, sen


def t2_entry_pocket_pivot(ctx):
    """口袋支点（莫拉莱斯和卡彻）：还在平台里，某天上涨的量比过去 10 天里任何一天下跌的量都大。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; c = ctx["closes"]
    top40 = max(x["high"] for x in b[-41:-1]); bot40 = min(x["low"] for x in b[-41:-1])
    prev10 = b[-11:-1]
    downs = [x["volume"] for j, x in enumerate(prev10) if x["close"] < b[len(b) - 12 + j]["close"]]
    vmax = max(downs) if downs else 0.0
    in_base = t["close"] <= top40 * 1.0 and (top40 - bot40) <= 0.35 * top40
    m10, m50 = t2__sma(c, 10), t2__sma(c, 50)
    above = bool(m50 and t["close"] > m50)
    up_day = t["close"] > b[-2]["close"]
    hit = bool(up_day and vmax and t["volume"] > vmax and in_base and above)
    mk = t2__index_down(ctx)
    st = t["low"] - 0.5 * a
    num = {"平台（前 40 天）": {"顶": t2_r2(top40), "底": t2_r2(bot40), "深": "%s%%" % t2_r2((top40 - bot40) / top40 * 100)}, "还在平台里": bool(in_base),
           "收在 50 日线上方": above, "50 日线": t2_r2(m50), "过去 10 天下跌日的最大量": t2_r2(vmax), "今天收涨": up_day, "今天的量": t2_r2(t["volume"]),
           "今天算口袋支点": hit, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这个工具在大盘跌的时候别用。" if mk else "")
    if not in_base:
        zh = "口袋支点：这个工具要股价还在平台里（还没突破）的时候用。前 40 天的平台是 %s 到 %s，%s，现在用不上。" % (
            t2__usd(bot40), t2__usd(top40), "今天已经收在平台顶上方，算突破了，改看「突破当天买」或「突破后等回踩」" if t["close"] > top40 else "这个区间太宽（深 %s%%，超过三成五），不算平台" % t2_r2((top40 - bot40) / top40 * 100))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: price is not inside a base now, so it does not apply."}
    if not above:
        zh = "口袋支点：还在平台里，但收盘 %s 在 50 日线 %s 下面，这时候放量上涨多半是反弹，不算。等收回 50 日线上方再看。" % (t2__usd(t["close"]), t2__usd(m50 or 0))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: inside the base but below the 50-day line; not valid."}
    if hit:
        num, szh, sen = t2__merge_size(num, ctx, t["close"], st)
        num["止损（今天最低下半个 ATR）"] = t2_r2(st)
        zh = "口袋支点：股价还在平台里（%s 到 %s），今天收涨，量 %s 股，比过去 10 天里最大的那根下跌量 %s 股还大，算口袋支点。按今天收盘 %s 进，比突破平台顶 %s 早一步；止损放今天最低下面半个 ATR，%s。%s%s" % (
            t2__usd(bot40), t2__usd(top40), "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), t2__usd(t["close"]), t2__usd(top40), t2__usd(st), szh, mk_zh)
        return {"算出来的": num, "中文": zh, "English": "Pocket pivot today: up-day volume %s beats the largest down-day volume of the last 10 days (%s). Entry %s, stop %s. %s" % (
            "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), t2__usd(t["close"]), t2__usd(st), sen)}
    zh = "口袋支点：股价还在平台里（%s 到 %s），收在 50 日线上方。今天%s。门槛是：哪天收涨、而且量超过 %s 股（过去 10 天里最大的那根下跌量），那天收盘进，止损放当天最低下面半个 ATR。%s" % (
        t2__usd(bot40), t2__usd(top40), "收跌，不算" if not up_day else "收涨但量 %s 股没超过门槛" % "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), mk_zh)
    return {"算出来的": num, "中文": zh, "English": "Pocket pivot: in a base above the 50-day; wait for an up day with volume above %s." % "{:,.0f}".format(vmax)}


def t2_entry_vcp(ctx):
    """波动一次比一次小以后买（米勒维尼）：平台里的回调一次比一次浅，量也缩，突破最后那个小高点买。"""
    b = ctx["bars"][-130:]; a = ctx["atr"]; last = ctx["last"]; up, m50 = t2__trend_note(ctx)
    hs, ls = ctx["K"].swings(b, 3)
    piv = ctx["K"].zigzag(b, hs, ls, 1.0 * a)
    # 一次「收缩」= 一个高点到它后面的低点
    cons = []
    for j in range(len(piv) - 1):
        if piv[j][1] == "H" and piv[j + 1][1] == "L":
            hi, lo = piv[j][2], piv[j + 1][2]
            vol = sum(x["volume"] for x in b[piv[j][0]:piv[j + 1][0] + 1]) / max(1, piv[j + 1][0] - piv[j][0] + 1)
            cons.append({"高点日期": t2__d(b[piv[j][0]]), "高点": hi, "低点日期": t2__d(b[piv[j + 1][0]]), "低点": lo, "回调": (hi - lo) / hi * 100, "量": vol, "_i": piv[j][0]})
    # 从最近往前，取回调一次比一次浅的那一串（至少 2 次）
    seq = []
    for cc in reversed(cons):
        if not seq or cc["回调"] > seq[0]["回调"]:
            seq.insert(0, cc)
        else:
            break
    seq = seq[-4:]
    rows = [{"高点": t2_r2(x["高点"]), "高点日期": x["高点日期"], "低点": t2_r2(x["低点"]), "低点日期": x["低点日期"], "回调": "%s%%" % t2_r2(x["回调"])} for x in seq]
    num = {"这只票在上涨趋势里": up, "最近几次回调（从早到晚）": rows}
    if not up:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：这个工具是给强势股的中继平台用的。这只票现在不在上涨趋势里（收在 50 日线 %s %s，或 50 日线没在往上走），现在用不上。" % (
            t2__usd(m50 or 0), "下面" if (m50 and last < m50) else "附近"), "English": "VCP: the stock is not in an uptrend now, so it does not apply."}
    if len(seq) < 2:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：最近半年里认不出「回调一次比一次浅」的样子（要至少两次回调、后一次比前一次浅）。现在用不上，等平台走出来再看。",
                "English": "VCP: no sequence of shrinking pullbacks found in the last six months."}
    vol_shrink = seq[-1]["量"] < seq[0]["量"]
    last_c = seq[-1]; pivot = last_c["高点"]; st = last_c["低点"] - 0.5 * a
    after = b[[x["_i"] for x in seq][-1]:]
    broke = last > pivot
    loose = seq[-1]["回调"] > 15
    num.update({"量也在缩": bool(vol_shrink), "买点（最后那次回调的高点）": t2_r2(pivot), "止损（最后那次回调的低点下半个 ATR）": t2_r2(st), "已经收盘突破": broke,
                "最后那次回调还超过 15%（不够紧）": loose})
    num2, szh, sen = t2__merge_size(num, ctx, pivot, st)
    shape = "、".join(x["回调"] for x in rows)
    zh = "波动一次比一次小以后买：最近 %d 次回调分别是 %s，一次比一次浅%s。买点在最后那次回调的高点 %s：哪天放量收盘站上去就买，止损放最后那次回调的低点下面半个 ATR，也就是 %s。" % (
        len(rows), shape, "，量也在缩" if vol_shrink else "，但量没有跟着缩（这一条不够好）", t2__usd(pivot), t2__usd(st))
    if broke:
        zh += "现价 %s 已经在买点上方%s。" % (t2__usd(last), "，离买点超过 5%，不追了" if last > pivot * 1.05 else "，还在买点上方 5% 以内")
    else:
        zh += "现价 %s，还差 %s%% 到买点。" % (t2__usd(last), t2_r2((pivot - last) / last * 100))
    if loose:
        zh += "注意：最后那次回调还有 %s%%，不够紧（一般要收到 10%% 以内），松垮的平台别用这个工具。" % t2_r2(seq[-1]["回调"])
    return {"算出来的": num2, "中文": zh + szh, "English": "VCP: pullbacks %s shrinking; pivot %s, stop %s. %s" % (shape, t2__usd(pivot), t2__usd(st), sen)}


# ---------------------------------------------------------------- 五、加仓减仓
def t2__bases(daily, a):
    """数平台：从最近一次收盘站上 200 日线算起，每段「连续 15 天以上没创新高、回撤不到 35%」后再创新高，算一个平台。
    返回 (平台列表, 现在是不是正在一个平台里)。"""
    c = [x["close"] for x in daily]
    if len(c) < 220:
        return None, None
    start = 200
    for i in range(len(c) - 1, 199, -1):
        if c[i] < sum(c[i - 199:i + 1]) / 200.0:
            start = i + 1; break
    if start >= len(daily) - 1:          # 最后一根还收在 200 日线下：这一轮上涨还没开始
        return [], None
    out = []; hh = daily[start]["high"]; hh_i = start; low = hh
    for i in range(start + 1, len(daily)):
        x = daily[i]
        if x["high"] > hh:
            if i - hh_i >= 15 and (hh - low) / hh <= 0.35:
                out.append({"从": t2__d(daily[hh_i]), "到": t2__d(daily[i - 1]), "顶": hh, "底": low, "突破日": t2__d(x)})
            hh, hh_i, low = x["high"], i, x["low"]
        else:
            low = min(low, x["low"])
    cur = None
    if len(daily) - 1 - hh_i >= 10 and (hh - low) / hh <= 0.35:
        cur = {"从": t2__d(daily[hh_i]), "顶": hh, "底": low, "天数": len(daily) - 1 - hh_i}
    return out, cur


def t2_c_below200(ctx):
    c = ctx["closes"]
    return len(c) >= 200 and c[-1] < sum(c[-200:]) / 200.0


def t2_add_new_base(ctx):
    """新平台突破再加（达瓦斯、欧奈尔）：涨了一段、横出一个新平台，再突破时加。前提：第一笔止损已经在成本上方；别用：已经是第四五个平台。"""
    if not ctx["held"]:
        return t2__need_entry_date("新平台突破再加")
    e = ctx["entry"]; a = ctx["atr"]; us = t2__user_stop(ctx); last = ctx["last"]
    bases, cur = t2__bases(ctx["daily_all"], a)
    num = {"进场价": t2_r2(e), "你现在的止损": t2_r2(us) if us is not None else "没给", "止损在成本上方": bool(us is not None and us >= e)}
    if bases is None:
        return {"算出来的": num, "中文": "新平台突破再加：要一年以上的日线才数得出平台，这只票的数据不够。", "English": "New-base add: not enough history to count bases."}
    if t2_c_below200(ctx):
        return {"算出来的": num, "中文": "新平台突破再加：现价收在 200 日线下面，不在一轮上涨里，没有新平台可加。", "English": "New-base add: price is below the 200-day line; no advancing base."}
    since = [x for x in bases if x["突破日"] >= str(ctx["p"].get("entry_date"))[:10]]
    nth = len(bases) + (1 if cur else 0)
    num.update({"这一轮上涨里第几个平台（从站上 200 日线算起）": nth, "进场以后突破过的平台": [{"顶": t2_r2(x["顶"]), "底": t2_r2(x["底"]), "突破日": x["突破日"]} for x in since]})
    gate = "" if (us is not None and us >= e) else ("先说前提：你的止损%s，还没挪到成本 %s 以上。这个工具要第一笔已经保本才加，现在不该加。下面的价位先给你备着。" % (
        "没告诉我" if us is None else "在 %s" % t2__usd(us), t2__usd(e)))
    late = "注意：这已经是这一轮上涨里第 %d 个平台，第四五个平台以后突破常常是最后一冲，别再加。" % nth if nth >= 4 else ""
    if cur:
        top, bot = cur["顶"], cur["底"]; st = bot - 0.5 * a
        num.update({"现在的平台": {"从": cur["从"], "横了几天": cur["天数"], "顶": t2_r2(top), "底": t2_r2(bot)}, "加仓价（收盘站上平台顶）": t2_r2(top), "加的那部分止损（平台底下半个 ATR）": t2_r2(st)})
        num2, szh, sen = t2__merge_size(num, ctx, top, st)
        zh = gate + "新平台突破再加：从 %s 起横了 %d 天，新平台是 %s 到 %s。哪天放量收盘站上 %s 就加，加的那部分止损放平台底下面半个 ATR，%s；加完以后整笔的止损至少挪到第一笔的成本 %s。这是这一轮上涨里第 %d 个平台。%s%s" % (
            cur["从"], cur["天数"], t2__usd(bot), t2__usd(top), t2__usd(top), t2__usd(st), t2__usd(e), nth, late, szh)
        return {"算出来的": num2, "中文": zh, "English": "New-base add: current base %s to %s (%d days). Add on a close above %s; stop for the add %s. Base #%d. %s" % (t2__usd(bot), t2__usd(top), cur["天数"], t2__usd(top), t2__usd(st), nth, sen)}
    cnt = "这一轮上涨里已经走完 %d 个平台。" % nth if nth else "这一轮上涨里还没走出过完整的平台。"
    zh = gate + "新平台突破再加：现在没有在横盘（最近一次新高到现在不到 10 天，或者回撤超过三成五），没有新平台可加。等它涨完一段、横出 15 天以上的平台再看。%s%s" % (cnt, late)
    return {"算出来的": num, "中文": zh, "English": "New-base add: no new base forming right now."}


def t2_add_pullback_50(ctx):
    """回踩不破再加（欧奈尔）：第一次回到 50 日线（10 周线）、缩量守住时加。别用：放量跌破的。"""
    if not ctx["held"]:
        return t2__need_entry_date("回踩不破再加")
    b = ctx["bars"]; a = ctx["atr"]; c = ctx["closes"]; e = ctx["entry"]; us = t2__user_stop(ctx); t = b[-1]
    if len(c) < 60:
        return {"算出来的": {}, "中文": "回踩不破再加：要 60 根以上日线才算得出 50 日线，数据不够。", "English": "Needs at least 60 daily bars."}
    ma = [sum(c[i - 49:i + 1]) / 50.0 for i in range(49, len(c))]; off = 49
    m50 = ma[-1]; v50 = t2__vavg(b, 50)
    ed = str(ctx["p"].get("entry_date"))[:10]
    idx = [i for i in range(len(b)) if t2__d(b[i]) >= ed and i >= off]
    touches = [i for i in idx if b[i]["low"] <= ma[i - off] * 1.01]
    broke = [i for i in idx if b[i]["close"] < ma[i - off] and v50 and b[i]["volume"] >= 1.2 * v50]
    today_touch = t["low"] <= m50 * 1.01; hold = t["close"] >= m50; quiet = v50 and t["volume"] < v50
    first = len([i for i in touches if i < len(b) - 1]) == 0
    st = m50 - a
    num = {"进场价": t2_r2(e), "50 日线": t2_r2(m50), "离现价": "%s%%" % t2_r2((ctx["last"] - m50) / ctx["last"] * 100), "进场以后碰过 50 日线几次（含今天）": len(touches),
           "进场以后放量跌破过": bool(broke), "今天碰到 50 日线（1% 以内）": bool(today_touch), "今天收在线上": bool(hold), "今天缩量（不到 50 日均量）": bool(quiet),
           "加的那部分止损（50 日线下一个 ATR）": t2_r2(st)}
    gate = "" if (us is not None and us >= e) else "前提：这个工具要第一笔已经赚钱、止损挪到成本上方才加（你的止损%s）。" % ("没告诉我" if us is None else "在 %s，还在成本 %s 下面" % (t2__usd(us), t2__usd(e)))
    if broke:
        zh = "回踩不破再加：进场以后 %s 那天已经放量收破 50 日线，这个工具不用在放量跌破过的票上，现在不加。" % t2__d(b[broke[-1]])
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: the stock already broke the 50-day line on heavy volume since entry; do not add."}
    if today_touch and hold and quiet and first:
        num2, szh, sen = t2__merge_size(num, ctx, t["close"], st)
        zh = "回踩不破再加：进场以后第一次回到 50 日线（%s），今天最低 %s 碰到了、收盘 %s 守在线上，量只有平时的 %s%%，算缩量守住。照这个办法今天收盘加，加的那部分止损放 50 日线下面一个 ATR，%s。%s" % (
            t2__usd(m50), t2__usd(t["low"]), t2__usd(t["close"]), t2_r2(t["volume"] / v50 * 100), t2__usd(st), szh)
        return {"算出来的": num2, "中文": gate + zh, "English": "Pullback add: first test of the 50-day (%s) held on light volume today; add at %s, stop %s. %s" % (t2__usd(m50), t2__usd(t["close"]), t2__usd(st), sen)}
    if not first:
        zh = "回踩不破再加：进场以后已经回到过 50 日线 %d 次，这个工具只算第一次回踩；第二三次再回来，守住的把握小很多。现在 50 日线在 %s。" % (len([i for i in touches if i < len(b) - 1]), t2__usd(m50))
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: only the first test of the 50-day counts; this one is not the first."}
    zh = "回踩不破再加：50 日线现在在 %s，离现价 %s%%，进场以后还没回来碰过。等哪天价格回到线附近（1%% 以内）、收盘守在线上、量比平时小，那天收盘加；加的那部分止损放线下一个 ATR（按今天的线位是 %s）。放量跌破就不加了。50 日线每天会动，每天收盘后看一眼。" % (
        t2__usd(m50), t2_r2((ctx["last"] - m50) / ctx["last"] * 100), t2__usd(st))
    return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: wait for the first light-volume test of the 50-day line (now %s); add on a close that holds it." % t2__usd(m50)}


def t2_add_after_breakeven(ctx):
    """保本以后才许加：第一笔的止损挪到成本之后，才考虑加。"""
    if not ctx["held"]:
        return t2__need_entry_date("保本以后才许加")
    e = ctx["entry"]; us = t2__user_stop(ctx); fs, src = t2__first_stop(ctx); R = e - fs; seg = ctx["since"]
    hh = max(x["high"] for x in seg); tgt = e + 1.5 * R
    num = {"进场价": t2_r2(e), "第一笔止损": t2_r2(fs), "从哪来": src, "一倍风险": t2_r2(R), "进场以来最高": t2_r2(hh), "默认挪成本的价（1.5 倍风险）": t2_r2(tgt),
           "到过挪成本的价": hh >= tgt, "你现在的止损": t2_r2(us) if us is not None else "没给"}
    if us is not None and us >= e and ctx["last"] < us:
        num["现在许加"] = False
        zh = "保本以后才许加：你的止损 %s 在成本上方，但现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (t2__usd(us), t2__usd(ctx["last"]))
    elif us is not None and us >= e:
        num["现在许加"] = True
        zh = "保本以后才许加：你的止损 %s 已经在成本 %s 上方，第一笔最坏也不亏了，许加。加的时候按加的那一笔自己的止损算股数，加完以后整笔的止损不低于成本。具体在哪加，看「新平台突破再加」或「回踩不破再加」。" % (t2__usd(us), t2__usd(e))
    elif ctx["last"] < fs:
        num["现在许加"] = False
        zh = "保本以后才许加：第一笔止损 %s（%s），现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (t2__usd(fs), src, t2__usd(ctx["last"]))
    elif hh >= tgt and ctx["last"] < e:
        num["现在许加"] = False
        zh = "保本以后才许加：进场以来最高到过 %s，过了挪成本的价 %s（1.5 倍风险）；照默认做法，那时止损就该挪到成本 %s，这笔回到成本时就该保本出场了。现在价格 %s，已经在成本下面、亏着，不加。" % (
            t2__usd(hh), t2__usd(tgt), t2__usd(e), t2__usd(ctx["last"]))
    elif hh >= tgt:
        num["现在许加"] = "先挪止损"
        zh = "保本以后才许加：进场以来最高到过 %s，过了我们默认挪成本的价 %s（1.5 倍风险）。照默认做法，止损应该已经挪到成本 %s 了%s。先把止损挪到成本，挪完就许加。" % (
            t2__usd(hh), t2__usd(tgt), t2__usd(e), "，你给的止损是 %s，还没挪" % t2__usd(us) if us is not None else "")
    else:
        num["现在许加"] = False
        zh = "保本以后才许加：进场 %s，第一笔止损 %s（%s），一倍风险 %s。进场以来最高 %s，还没到挪成本的价 %s（1.5 倍风险）。止损还在成本下面，现在不许加；等涨到 %s、平一半并把止损挪到成本以后再说。" % (
            t2__usd(e), t2__usd(fs), src, t2__usd(R), t2__usd(hh), t2__usd(tgt), t2__usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Add only after breakeven: entry %s, 1R %s, breakeven trigger %s; adding is %s." % (
        t2__usd(e), t2__usd(R), t2__usd(tgt), "allowed" if num["现在许加"] is True else "not allowed yet")}


def t2_trim_far_200(ctx):
    """减仓：离 200 日线太远（经验）：股价比 200 日线高出一半以上，又出现天量却涨不动，先减三分之一。别用：刚启动的票。"""
    b = ctx["bars"]; a = ctx["atr"]; c = ctx["closes"]; last = ctx["last"]
    if len(c) < 200:
        return {"算出来的": {}, "中文": "离 200 日线太远减仓：要 200 根以上日线，这只票的数据不够。", "English": "Needs at least 200 daily bars."}
    m200 = sum(c[-200:]) / 200.0; far = last >= 1.5 * m200; ratio = last / m200 - 1
    vmax = max(x["volume"] for x in b[-252:-5]) if len(b) > 30 else 0
    cand = []
    for j in range(len(b) - 5, len(b)):
        x = b[j]; prev = b[j - 1]["close"]
        if vmax and x["volume"] >= vmax and (x["close"] - prev) < 0.3 * a:
            cand.append(j)
    sh = t2__held_shares(ctx); cut = sh // 3 if sh else None
    num = {"200 日线": t2_r2(m200), "现价比 200 日线高": "%s%%" % t2_r2(ratio * 100), "高出一半的线": t2_r2(1.5 * m200), "过了这条线": far,
           "一年里的天量（最近 5 天以前）": t2_r2(vmax), "最近 5 天有没有天量却涨不动": [t2__d(b[j]) for j in cand], "照这个办法该减": bool(far and cand), "减几股（三分之一）": cut}
    if not far:
        zh = "离 200 日线太远减仓：200 日线在 %s，现价 %s %s，还没到高出一半（%s）。这一条现在不用管。" % (
            t2__usd(m200), t2__usd(last), ("比它高 %s%%" % t2_r2(ratio * 100)) if ratio >= 0 else ("在它下面 %s%%" % t2_r2(-ratio * 100)), t2__usd(1.5 * m200))
    elif cand:
        j = cand[-1]
        chg = b[j]["close"] - b[j - 1]["close"]
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，过了一半；%s 那天出了一年来最大的量（%s 股），收盘却%s，算天量涨不动。照这个办法先减三分之一%s。" % (
            t2__usd(last), t2__usd(m200), t2_r2(ratio * 100), t2__d(b[j]), "{:,.0f}".format(b[j]["volume"]), ("只涨了 %s" % t2__usd(chg)) if chg >= 0 else ("跌了 %s" % t2__usd(-chg)),
            "，你拿着 %s 股，减 %s 股" % (sh, cut) if sh else "（把你拿着几股告诉我，我算减多少股）")
    else:
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，已经过了一半，离得很远了。但最近 5 天没出现天量涨不动（量要超过一年里的最大量 %s 股、价格涨不到 0.3 个 ATR），先不减；出现那天再减三分之一。" % (
            t2__usd(last), t2__usd(m200), t2_r2(ratio * 100), "{:,.0f}".format(vmax))
    return {"算出来的": num, "中文": zh, "English": "Trim when far above the 200-day: price is %s%% above the 200-day (%s). %s" % (
        t2_r2(ratio * 100), t2__usd(m200), "Trim one third." if (far and cand) else "No trim signal now.")}


def t2_trim_pre_earnings(ctx):
    """减仓：财报前（经验）：财报前浮盈不到 1 倍风险的先平；到过第一目标的只留四分之一。"""
    p = ctx["p"]; ed = p.get("earnings_date")
    if not ctx["held"]:
        return t2__need_entry_date("财报前减仓")
    if not ed:
        return {"算出来的": {}, "中文": "财报前减仓：要知道下一次财报是哪天（盘前发还是盘后发）。把财报日期告诉我，我按你这一笔算该平多少。",
                "English": "Pre-earnings trim: tell me the next earnings date (and whether it is before the open or after the close)."}
    try:
        edd = _dt.date.fromisoformat(str(ed)[:10])
    except ValueError:
        return {"算出来的": {}, "中文": "财报前减仓：财报日期「%s」看不懂，请按 2021-07-27 这样的格式给。" % ed, "English": "Unreadable earnings date."}
    before_open = str(p.get("timing", "")).lower() in ("before_open", "bmo", "盘前")
    asof = _dt.date.fromisoformat(t2__d(ctx["bars"][-1]))
    e = ctx["entry"]; fs, src = t2__first_stop(ctx); R = e - fs; last = ctx["last"]; hh = max(x["high"] for x in ctx["since"])
    pr = (last - e) / R if R > 0 else 0; tgt = e + 1.5 * R; hit_t = hh >= tgt
    sh = t2__held_shares(ctx)
    act_day = "财报前一个交易日收盘前" if before_open else "财报当天收盘前"
    num = {"财报日": str(edd), "盘前还是盘后": "盘前发" if before_open else ("盘后发" if str(p.get("timing", "")).lower() in ("after_close", "amc", "盘后") else "盘后发（你没说，按盘后算）"), "离今天几个自然日": (edd - asof).days,
           "进场价": t2_r2(e), "第一笔止损": t2_r2(fs), "一倍风险": t2_r2(R), "现在浮盈是几倍风险": t2_r2(pr), "第一目标（1.5 倍风险）": t2_r2(tgt), "到过第一目标": hit_t,
           "最晚什么时候动": act_day}
    if edd < asof:
        return {"算出来的": num, "中文": "财报前减仓：你给的财报日 %s 已经过了（数据到 %s）。把下一次的财报日告诉我。" % (edd, asof), "English": "That earnings date has passed."}
    if hit_t:
        keep = sh // 4 if sh else None
        num.update({"照这个办法": "只留四分之一", "留几股": keep, "平几股": (sh - keep) if sh else None})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔到过第一目标 %s（1.5 倍风险），照这个办法财报前只留四分之一%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, t2__usd(tgt), "：拿着 %s 股，平 %s 股、留 %s 股" % (sh, sh - keep, keep) if sh else "（把拿着几股告诉我，我算平多少）")
    elif pr < 1:
        num.update({"照这个办法": "全平", "平几股": sh})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔现在浮盈只有 %s 倍风险（现价 %s，进场 %s，一倍风险 %s），不到 1 倍，照这个办法财报前先全平%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, t2_r2(pr), t2__usd(last), t2__usd(e), t2__usd(R), "，%s 股都平掉" % sh if sh else "")
    else:
        num.update({"照这个办法": "这条规矩没说要动"})
        zh = "财报前减仓：财报在 %s（%s）。你这一笔浮盈 %s 倍风险，过了 1 倍，但还没到过第一目标 %s。这条规矩只管两头（不到 1 倍的全平、到过第一目标的留四分之一），这种情况没说要减；照你原来的止损拿着。" % (
            edd, num["盘前还是盘后"], t2_r2(pr), t2__usd(tgt))
    zh += "第一笔止损是%s。" % src if src.startswith("按") else ""
    return {"算出来的": num, "中文": zh, "English": "Pre-earnings trim: earnings %s; open profit %sR; %s." % (edd, t2_r2(pr), num["照这个办法"])}


# ---------------------------------------------------------------- 二、止盈


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md「我们」一栏)
t2_TOOLS_EXT = {
    "entry_vol_dryup":   (t2_entry_vol_dryup, "缩量回调后放量启动", ["缩量回调", "放量启动", "缩量回调放量"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_pocket_pivot": (t2_entry_pocket_pivot, "口袋支点", ["pocket pivot", "口袋"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_vcp":         (t2_entry_vcp, "波动一次比一次小以后买", ["VCP", "波动收缩", "收缩形态"], "进场", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_new_base":      (t2_add_new_base, "新平台突破再加", ["新平台加仓", "平台突破加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_pullback_50":   (t2_add_pullback_50, "回踩不破再加", ["回踩加仓", "回踩50日线加仓", "10周线加仓"], "加仓", "试过，次数太少，下不了结论"),
    "add_after_breakeven": (t2_add_after_breakeven, "保本以后才许加", ["保本再加", "保本后加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "trim_far_200":      (t2_trim_far_200, "离 200 日线太远减仓", ["离200日线太远", "乖离减仓", "减仓：离 200 日线太远"], "减仓", "试过，次数太少，下不了结论"),
    "trim_pre_earnings": (t2_trim_pre_earnings, "财报前减仓", ["财报前", "减仓：财报前"], "减仓", "试过：大亏的单子变少，平均每笔几乎没变"),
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
t3_NEED_H1 = ("这样要看 1 小时线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日），我合成 1 小时线再算。现在只有日线，算不了。",
           "This tool needs hourly bars: add 5-minute data (intraday, last 60 trading days) and I will build the hourly chart. Daily data alone is not enough.")
t3_NEED_M5 = ("这样要看 5 分钟线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日）。现在只有日线，算不了。",
           "This tool needs 5-minute bars (intraday, last 60 trading days). Daily data alone is not enough.")


def t3_r2(x):
    return None if x is None else round(float(x), 2)


def t3__usd(x):
    return "${:,.2f}".format(x)


def t3__no(name_zh, why_zh, why_en, num=None):
    return {"算出来的": num or {}, "中文": "%s：%s" % (name_zh, why_zh), "English": why_en}


def t3__size(ctx, entry, stop):
    cap, rp = ctx["capital"], ctx["risk_pct"]
    d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it (risk at most %s%% per trade)." % rp
    if d <= 0:
        return {}, "", ""
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": t3_r2(cap * rp / 100.0), "每股风险": t3_r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": t3_r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (t3__usd(cap), rp, t3__usd(cap * rp / 100.0), t3__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, buy %s shares (%s%% of the account)." % (t3__usd(cap), rp, t3__usd(cap * rp / 100.0), t3__usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh, en


def t3__t1(b):
    """1 小时线的时刻：tool_calc 合出来的 1 小时线用最后一根 5 分钟线的时间（比如 10:25），这里加 5 分钟写成「收完的时刻」（10:30）。说明那句见 H1_NOTE。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        hh, mm = int(s[11:13]), int(s[14:16]) + 5
        if mm >= 60: hh, mm = hh + 1, mm - 60
        return "%s %02d:%02d" % (s[:10], hh, mm)
    return s[:10]


def t3__tm(b):
    """K 线的时刻 HH:MM（认不出就 None）。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        return s[11:16]
    return None


def t3__sessions(m5):
    """按天分 5 分钟线。认得出 09:30 的，只留 09:30–15:59 的常规时段。返回 [(日期, [bars])]，以及是不是美股常规时段。"""
    days = {}
    for b in m5:
        days.setdefault(str(b["date"])[:10], []).append(b)
    has_open = any(t3__tm(b) == "09:30" for b in m5[-400:])
    out = []
    for d in sorted(days):
        bs = days[d]
        if has_open:
            bs = [b for b in bs if t3__tm(b) and "09:30" <= t3__tm(b) <= "15:59"]
        if bs:
            out.append((d, bs))
    return out, has_open




def t3__h1(ctx):
    h = ctx.get("h1") or []
    return h if len(h) >= 30 else None


# ---------------------------------------------------------------- 1 假跌破收回、二次确认


# ---------------------------------------------------------------- 2 盘涨时数第几次回踩


# ---------------------------------------------------------------- 3 窄幅孕线突破




# ---------------------------------------------------------------- 4 小双底破中间高点


# ---------------------------------------------------------------- 5 1 小时 50 均线首次回踩


# ---------------------------------------------------------------- 6 回踩深浅 0.382




# ---------------------------------------------------------------- 7 先踩一下中轴再走


# ---------------------------------------------------------------- 8 开盘 30 分钟洗盘反转 / 锚定均价收回
def t3__last_session(ctx, nm):
    m5 = ctx.get("m5") or []
    if not m5:
        return None, t3__no(nm, *t3_NEED_M5)
    ss, us = t3__sessions(m5)
    if not us:
        return None, t3__no(nm, "这只票 24 小时交易（或者认不出美股 09:30 开盘），没有「开盘 30 分钟」，用不上。", "No regular-session open (24h market): not applicable.")
    if not ss or len(ss[-1][1]) < 12:
        return None, t3__no(nm, "最近一个交易日的 5 分钟线不够一小时，算不了。", "Not enough 5-minute bars in the last session.")
    return ss[-1], None




# ---------------------------------------------------------------- 9 小周期确认
def t3_ix_ltf_confirm(ctx):
    nm = "小周期确认"
    h = t3__h1(ctx)
    p = ctx["p"]; K = ctx["K"]; bars = ctx["bars"]; a = ctx["atr"]
    if p.get("zone_low") and p.get("zone_high"):
        zl, zh_ = float(p["zone_low"]), float(p["zone_high"]); src = "你给的等待区"
    else:
        hs, ls = K.swings(bars[-120:], 3)
        lows = [bars[-120:][i]["low"] for i in ls if bars[-120:][i]["low"] < ctx["last"]]
        if not lows:
            return t3__no(nm, "日线上现价下方找不到前低当等待区。把你的等待区（上沿、下沿）告诉我再算。", "No daily support below price; give me your waiting zone.")
        zl = max(lows); zh_ = zl + a; src = "日线最近的前低 %s 到它上方 1 个日线 ATR" % t3__usd(zl)
    num = {"等待区下沿": t3_r2(zl), "等待区上沿": t3_r2(zh_), "等待区怎么来的": src, "现价": t3_r2(ctx["last"])}
    if not h:
        z, e = t3_NEED_H1
        st = "现价 %s %s等待区（%s ~ %s）。" % (t3__usd(ctx["last"]), "在" if zl <= ctx["last"] <= zh_ else "不在", t3__usd(zl), t3__usd(zh_))
        return {"算出来的": num, "中文": "%s：%s%s" % (nm, st, z), "English": e}
    a1 = K.atr(h[-100:]); buf = 0.1 * a1
    recent = h[-35:]                              # 大约最近 5 个交易日
    inz = [i for i, b in enumerate(recent) if b["low"] <= zh_ and b["high"] >= zl - a]
    if not inz:
        zh2 = "%s：等待区是 %s ~ %s（%s）。最近 5 个交易日 1 小时线都没进到等待区，现价 %s。先等价格回到这一带，再看 1 小时线止跌回升。" % (nm, t3__usd(zl), t3__usd(zh_), src, t3__usd(ctx["last"]))
        return {"算出来的": num, "中文": zh2, "English": "Price has not reached the daily zone %s-%s yet." % (t3__usd(zl), t3__usd(zh_))}
    seg = recent[inz[0]:]
    li = min(range(len(seg)), key=lambda i: seg[i]["low"]); LL = seg[li]["low"]; trig = seg[li]["high"]
    conf = next((k for k in range(li + 1, len(seg)) if seg[k]["close"] > trig), None)
    st = LL - buf
    num.update({"进区以后 1 小时最低": t3_r2(LL), "最低那根": t3__t1(seg[li]), "止跌回升的触发价（最低那根的高点）": t3_r2(trig), "止损": t3_r2(st)})
    if LL < zl - a:
        state = "进区以后最低到 %s，已经跌穿等待区下沿 %s 一个日线 ATR 以上，等待区不成立了，先别进。" % (t3__usd(LL), t3__usd(zl))
        return {"算出来的": num, "中文": "%s：%s" % (nm, state), "English": "Price fell well through the zone: setup invalid."}
    if conf is not None:
        e = seg[conf]["close"]; num.update({"确认那根": t3__t1(seg[conf]), "进场价（确认那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        old = len(seg) - 1 - conf
        state = "%s 收完的那根 1 小时线最低到 %s，%s 收完的那根收盘 %s 站上了它的高点 %s，算止跌回升，确认了；止损放这个低点下面 %s（离进场 %s）。%s%s" % (
            t3__t1(seg[li]), t3__usd(LL), t3__t1(seg[conf]), t3__usd(e), t3__usd(trig), t3__usd(st), num["止损距离"],
            "" if old == 0 else "这是 %d 根以前的确认，现价 %s。" % (old, t3__usd(ctx["last"])), szh)
    else:
        state = "进区以后 1 小时最低到 %s（%s），还没有收盘站上那根的高点 %s。站上了才算止跌回升、才进；止损放 %s。" % (t3__usd(LL), t3__t1(seg[li]), t3__usd(trig), t3__usd(st))
    zh = "%s：日线等待区是 %s ~ %s（%s）。%s这样工具我们没试过（小时线历史不够长）；我们试过的几样小时线挂件，止损能放近但被扫得更多，总账没变好。" % (nm, t3__usd(zl), t3__usd(zh_), src, state)
    return {"算出来的": num, "中文": zh, "English": "Lower-timeframe confirmation in zone %s-%s: trigger %s, stop %s. Not tested by us." % (t3__usd(zl), t3__usd(zh_), t3__usd(trig), t3__usd(st))}


# ---------------------------------------------------------------- 10 开盘区间突破
def t3_ix_orb(ctx):
    nm = "开盘区间突破"
    s, err = t3__last_session(ctx, nm)
    if err:
        return err
    d, bs = s
    orb = bs[:6]; oh, ol = max(b["high"] for b in orb), min(b["low"] for b in orb); mid = (oh + ol) / 2
    rest = bs[6:]
    k = next((i for i, b in enumerate(rest) if b["high"] > oh), None)
    num = {"日期": d, "开盘 30 分钟高点（买点）": t3_r2(oh), "开盘 30 分钟低点（止损）": t3_r2(ol), "区间中间（紧一点的止损）": t3_r2(mid),
           "区间幅度": "%s%%" % t3_r2((oh - ol) / oh * 100), "当天收盘": t3_r2(bs[-1]["close"])}
    num2, szh, sen = t3__size(ctx, oh, ol); num.update(num2)
    reg = ctx["K"].regime(ctx["bars"])
    if k is not None:
        res = bs[-1]["close"] - oh
        num.update({"突破那根": rest[k]["date"][:16], "按收盘平的结果（每股）": t3_r2(res)})
        what = "那天 %s 突破了高点；照「收盘前平」算，每股%s %s。" % (rest[k]["date"][11:16] or rest[k]["date"], "赚" if res >= 0 else "亏", t3__usd(abs(res)))
    else:
        what = "那天没有突破开盘区间高点。"
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s（幅度 %s）。做法是突破高点买、止损放低点（紧一点放中间 %s）、收盘前平。%s日线现在是「%s」%s。%s我们拿 2016–2021 年的 5 分钟线试过九千多笔：胜率四成出头，扣掉成本每笔亏 0.1%% 左右，六年每年都亏；盯盘也照样用日线和 4 小时定方向。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, t3__usd(oh), t3__usd(ol), num["区间幅度"], t3__usd(mid), what, reg, "（行内说法要日线向上才做）" if reg != "上涨" else "", szh)
    return {"算出来的": num, "中文": zh, "English": "Opening range breakout for %s: buy above %s, stop %s, flat by the close. Our test: about 9,000 trades 2016-2021, lost ~0.1%% per trade after costs, every year negative." % (d, t3__usd(oh), t3__usd(ol))}


# ---------------------------------------------------------------- 清单
t3_TOOLS_EXT = {
    "ix_ltf_confirm": (t3_ix_ltf_confirm, "小周期确认", ["三重滤网", "小时线确认"], "进场", "没试过（小时线历史不够长）"),
    "ix_orb": (t3_ix_orb, "开盘区间突破", ["开盘区间", "ORB", "开盘30分钟", "开盘30分钟突破", "开盘30分钟区间突破"], "进场",
               "日内版试过·没试出：2016–2021 九千多笔，每笔亏 0.1% 左右，六年每年都亏"),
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
