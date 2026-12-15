# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「大盘」这一类：mkt_200ma、mkt_ftd、mkt_distribution、mkt_vix、mkt_lights、mkt_breadth、mkt_newhl、mkt_credit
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










def kl_r2(x):
    return None if x is None else round(x, 2)








def kl__weekly(daily):
    """日线按自然周合成周线（每周最后一个交易日收盘）。"""
    import datetime as _dt
    out, cur, key = [], None, None
    for b in daily:
        d = b["date"][:10]
        try:
            y, w, _ = _dt.date(int(d[:4]), int(d[5:7]), int(d[8:10])).isocalendar()
        except Exception:
            continue
        k = (y, w)
        if k != key:
            if cur:
                out.append(cur)
            cur, key = dict(b), k
        else:
            cur["high"] = max(cur["high"], b["high"]); cur["low"] = min(cur["low"], b["low"])
            cur["close"] = b["close"]; cur["date"] = b["date"]
    if cur:
        out.append(cur)
    return out


def kl_big_cycle(bars, name, k):
    """大周期体检：从这份数据里的最高收盘跌了多少、之后的反弹收回了这段跌幅的几成。
    只用已经走出来的 K 线；「掉头」= 收盘比反弹高点低 k 倍 ATR。"""
    if len(bars) < 30:
        return None
    closes = [b["close"] for b in bars]
    pi = max(range(len(closes)), key=lambda i: closes[i])
    P, last, a = closes[pi], closes[-1], kl_atr(bars)
    since = bars[0]["date"][:10]
    base = {"周期": name, "数据从": since, "大高点": {"日期": bars[pi]["date"][:10], "收盘": kl_r2(P)}, "现价离大高点": "%.1f%%" % ((last / P - 1) * 100)}
    if pi >= len(bars) - 1:
        base["中文"] = "%s：现在就在这份数据（%s 起）的最高收盘附近，没有从大高点跌下来。" % (name, since)
        base["English"] = "%s: price is at the highest close in this data (since %s); it has not come down from a major high." % ({"周线": "Weekly", "日线": "Daily"}[name], since)
        return base
    ti = min(range(pi, len(closes)), key=lambda i: closes[i])
    T = closes[ti]
    drop = 1 - T / P
    base["之后的最低收盘"] = {"日期": bars[ti]["date"][:10], "收盘": kl_r2(T), "跌了": "%.1f%%" % (drop * 100)}
    if drop < 0.2:
        base["中文"] = "%s：从 %s 的高点 %s 最多跌了 %.0f%%，不到两成，还算不上「跌了一大段」。" % (name, bars[pi]["date"][:10], kl_r2(P), drop * 100)
        base["English"] = "%s: from the %s high at %s the deepest close was down %.0f%%, less than 20%%, so this is not a major decline." % ({"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], kl_r2(P), drop * 100)
        return base
    lv = {f: T + (P - T) * f for f in (0.382, 0.5, 0.618)}
    base["反弹要收回的三档"] = {str(f): kl_r2(v) for f, v in lv.items()}
    if ti >= len(bars) - 1:
        base["中文"] = "%s：从 %s 的高点 %s 跌了 %.0f%%，现在就在最低收盘附近，还没有反弹。反弹要收回 0.382 得到 %s。" % (name, bars[pi]["date"][:10], kl_r2(P), drop * 100, kl_r2(lv[0.382]))
        base["English"] = "%s: down %.0f%% from the %s high at %s and sitting at the lowest close; no bounce yet. A bounce needs %s to retrace 0.382." % ({"周线": "Weekly", "日线": "Daily"}[name], drop * 100, bars[pi]["date"][:10], kl_r2(P), kl_r2(lv[0.382]))
        return base
    ri = max(range(ti, len(closes)), key=lambda i: closes[i])
    R = closes[ri]
    got = (R - T) / (P - T)
    turned = last <= R - k * a
    base["反弹高点"] = {"日期": bars[ri]["date"][:10], "收盘": kl_r2(R), "收回了几成": round(got, 2)}
    base["已经掉头"] = bool(turned)
    tier = "没收回 0.382" if got < 0.382 else "收回了 0.382、没到 0.5" if got < 0.5 else "收回了 0.5、没到 0.618" if got < 0.618 else "收回了 0.618 以上"
    tier_en = "has not retraced 0.382" if got < 0.382 else "retraced 0.382 but not 0.5" if got < 0.5 else "retraced 0.5 but not 0.618" if got < 0.618 else "retraced more than 0.618"
    zh = "%s：从 %s 的高点 %s 跌到 %s（跌了 %.0f%%），之后反弹最高收在 %s，收回了这段跌幅的 %.2f，%s（0.382 在 %s）。" % (
        name, bars[pi]["date"][:10], kl_r2(P), kl_r2(T), drop * 100, kl_r2(R), got, tier, kl_r2(lv[0.382]))
    en = "%s: from the %s high at %s it fell to %s (down %.0f%%); the bounce topped out at a close of %s, %.2f of the decline, so it %s (0.382 is at %s)." % (
        {"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], kl_r2(P), kl_r2(T), drop * 100, kl_r2(R), got, tier_en, kl_r2(lv[0.382]))
    if turned and got < 0.382:
        zh += "现在已经从反弹高点掉头，这是风控线。拿过去的数据试过（BTC、标普、纳指、半导体 ETF，另加纳指 1971 年起）：日线上跌两成以后，反弹没收回 0.382 就掉头的 50 次里，37 次后来创了新低；周线 12 次里 8 次。这不是一条干净的分界线，很多大跌是一路涨回前高、中间不掉头的，那种情况这条用不上。只当提醒，不当做空理由。"
        en += " It has now turned down from the bounce high; treat this as a risk line. On past data (BTC, S&P 500, Nasdaq, semiconductor ETF, plus the Nasdaq back to 1971): after a 20% decline, 37 of 50 daily bounces that failed below 0.382 went on to make a new low; 8 of 12 on the weekly chart. It is not a clean dividing line, and many big declines recovered straight to the old high without turning, where this does not apply. Use it as a warning, not as a reason to short."
    elif turned:
        zh += "现在已经从反弹高点掉头。"
        en += " It has now turned down from the bounce high."
    else:
        zh += "反弹还没掉头。"
        en += " The bounce has not turned down yet."
    base["中文"], base["English"] = zh + "（数据从 %s 起）" % since, en + " (Data starts %s.)" % since
    return base




kl__ETFS = set("QQQ SPY IWM DIA VOO VTI RSP MDY SMH SOXX XLK XLF XLE XLV XLY XLP XLI XLU XLB XLC XLRE XBI IBB KRE KBE ARKK EEM EFA FXI KWEB GLD SLV USO TLT HYG "
            "TQQQ SQQQ SOXL SOXS UPRO SPXU SPXL SPXS TNA TZA UDOW SDOW LABU LABD TECL TECS FNGU FNGD NVDL TSLL KORU YINN YANG QLD SSO PSQ SH".split())
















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
K._weekly = kl__weekly
K.big_cycle = kl_big_cycle
K._ETFS = kl__ETFS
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
















# ---------------------------------------------------------------- 二、止盈




















# ---------------------------------------------------------------- 三、进场






# ---------------------------------------------------------------- 五、加仓










# ---------------------------------------------------------------- 六、仓位








# ---------------------------------------------------------------- 四、选股（单只票能算的）




# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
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


def t4_r2(x):
    return None if x is None else round(float(x), 2)


def t4__usd(x):
    return "${:,.2f}".format(x)


def t4__pct(x):
    return "%s%%" % t4_r2(x)


def t4__sma_at(c, n, i):
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def t4__idx(ctx):
    return [b for b in (ctx.get("index") or []) if b.get("close")]


def t4__no_index(name):
    return {"算出来的": {"缺": "大盘（SPY）日线"},
            "中文": "%s：这一样要看大盘（标普 SPY）的日线，这次平台没有给大盘的数据，算不了。把 SPY 最近一年半的日线一起取来，我就能算。" % name,
            "English": "%s needs the S&P 500 (SPY) daily bars, which were not provided this time. Fetch about 18 months of SPY daily data and I can compute it." % name}


def t4__short(name, have, need, what):
    return {"算出来的": {"大盘日线有几根": have, "至少要几根": need},
            "中文": "%s：要至少 %d 根大盘日线才算得了（%s），这次只有 %d 根。把 SPY 的日线从更早取起就能算。" % (name, need, what, have),
            "English": "%s needs at least %d SPY daily bars (%s); only %d were provided." % (name, need, what, have)}


# ================================================================ 七、看大环境
def t4_mkt_200ma(ctx):
    ix = t4__idx(ctx); name = "指数在 200 日线上下"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 221:
        return t4__short(name, len(ix), 221, "200 日线再加一个月看方向")
    c = [b["close"] for b in ix]; i = len(c) - 1; m = t4__sma_at(c, 200, i); m_prev = t4__sma_at(c, 200, i - 20); last = c[-1]
    above = last > m; up = m > m_prev
    k = 0
    while k < len(c) - 200 and (c[i - k] > t4__sma_at(c, 200, i - k)) == above:
        k += 1
    num = {"大盘日期": ix[-1]["date"][:10], "SPY 收盘": t4_r2(last), "200 日线": t4_r2(m), "收盘在线上方": above, "离 200 日线": t4__pct((last / m - 1) * 100),
           "200 日线比一个月前": "高" if up else "低", "已经连着几天在这一边": k}
    zh = "指数在 200 日线上下（费伯）：SPY 最近收盘 %s，200 日线在 %s，%s %s，已经连着 %d 个交易日在这一边；200 日线比一个月前%s。照这一条，%s" % (
        t4__usd(last), t4__usd(m), "在线上方" if above else "在线下方", t4__pct(abs(last / m - 1) * 100), k, "高" if up else "低",
        "现在可以做多。" if above else "现在不开新的多单，等 SPY 收盘重新站上 %s 再说。" % t4__usd(m))
    if abs(last / m - 1) < 0.02:
        zh += "现在离线不到 2%，这种贴着线来回的时候最容易反复打脸。"
    en = "Index vs 200-day (Faber): SPY closed at %s, 200-day at %s, %s by %s for %d sessions. %s" % (
        t4__usd(last), t4__usd(m), "above" if above else "below", t4__pct(abs(last / m - 1) * 100), k, "Longs allowed." if above else "No new longs until SPY closes back above %s." % t4__usd(m))
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_ftd(ctx):
    ix = t4__idx(ctx); name = "跟进日"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 80:
        return t4__short(name, len(ix), 80, "要找最近一次调整的低点")
    if not any(b.get("volume") for b in ix[-60:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "跟进日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Follow-through day needs SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c)
    w0 = max(0, n - 60); lo_i = min(range(w0, n), key=lambda j: c[j]); lo = c[lo_i]
    pk = max(c[max(0, lo_i - 120):lo_i + 1]); drop = 1 - lo / pk
    num = {"最近 60 天最低收盘": {"日期": ix[lo_i]["date"][:10], "收盘": t4_r2(lo)}, "从之前高点跌了": t4__pct(drop * 100)}
    if drop < 0.07:
        num["算不算一次调整"] = False
        return {"算出来的": num, "中文": "跟进日：最近 60 天 SPY 最低收盘 %s（%s），离之前的高点只跌了 %s，不到 7%%，算不上一次调整，跟进日现在用不上（它是用来判断大跌以后能不能重新开始买的）。" % (
            t4__usd(lo), ix[lo_i]["date"][:10], t4__pct(drop * 100)),
            "English": "Follow-through day: SPY's deepest close in 60 days was only %s below the prior high, under 7%%, so there is no correction to confirm; the tool does not apply now." % t4__pct(drop * 100)}
    num["算不算一次调整"] = True
    day = n - lo_i                                 # 低点那天算第 1 天
    ftd = None
    for j in range(lo_i + 3, min(n, lo_i + 15)):   # 第 4 到第 15 天
        if c[j] / c[j - 1] - 1 >= 0.0125 and v[j] > v[j - 1]:
            ftd = j; break
    broke = ftd is not None and min(c[ftd + 1:] or [c[ftd]]) < lo
    num.update({"今天是反弹第几天": day, "跟进日": ({"日期": ix[ftd]["date"][:10], "那天涨了": t4__pct((c[ftd] / c[ftd - 1] - 1) * 100), "第几天": ftd - lo_i + 1} if ftd is not None else None),
                "跟进日之后又跌破低点": broke})
    if lo_i == n - 1:
        zh = "跟进日：SPY 从之前高点跌了 %s，今天收在这一轮的最低（%s），反弹还没开始。等出现第一天收涨，从那天往后数第 4 到第 15 天，有一天涨 1.25%% 以上、量比前一天大，才叫跟进日。" % (t4__pct(drop * 100), t4__usd(lo))
    elif ftd is not None and not broke:
        zh = "跟进日：这一轮 SPY 从高点跌了 %s，%s 收在最低 %s；反弹第 %d 天（%s）涨了 %s、量比前一天大，出了跟进日，之后也没再跌破 %s。照这一条，可以重新开始试着买。失败的跟进日不少，跌破 %s 就算这次失败。" % (
            t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), ftd - lo_i + 1, ix[ftd]["date"][:10], num["跟进日"]["那天涨了"], t4__usd(lo), t4__usd(lo))
    elif ftd is not None and broke:
        zh = "跟进日：这一轮在 %s 出过跟进日，但之后 SPY 又跌破了 %s 的低点，这次跟进日失败了，要等新的低点和新的跟进日。" % (ix[ftd]["date"][:10], t4__usd(lo))
    elif day < 4:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天。从第 4 天到第 15 天，等一天涨 1.25%% 以上、量比前一天大，才叫跟进日；中间跌破 %s 就重新数。" % (t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day, t4__usd(lo))
    elif day <= 15:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天，还没出跟进日（要涨 1.25%% 以上、量比前一天大）。窗口开到第 15 天，还剩 %d 天；中间跌破 %s 就重新数。" % (
            t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day, 15 - day, t4__usd(lo))
    else:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，到今天反弹已经第 %d 天，第 4 到第 15 天里没出跟进日。照这一条，这次反弹没被确认。" % (t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day)
    en = "Follow-through day: SPY fell %s; low close %s on %s; today is rally day %d. %s" % (
        t4__pct(drop * 100), t4__usd(lo), ix[lo_i]["date"][:10], day, ("FTD on %s." % ix[ftd]["date"][:10] + (" It has since failed (low undercut)." if broke else "")) if ftd is not None else "No FTD yet.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_distribution(ctx):
    ix = t4__idx(ctx); name = "派发日"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 30:
        return t4__short(name, len(ix), 30, "要数最近 25 个交易日")
    if not any(b.get("volume") for b in ix[-26:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "派发日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Distribution days need SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c); last = c[-1]
    days = []
    for j in range(n - 25, n):
        if c[j] / c[j - 1] - 1 <= -0.002 and v[j] > v[j - 1]:
            days.append(j)
    live = [j for j in days if max(c[j:]) < c[j] * 1.05]     # IBD：之后涨过那天收盘 5% 就划掉
    num = {"最近 25 个交易日的派发日": [{"日期": ix[j]["date"][:10], "跌了": t4__pct((c[j] / c[j - 1] - 1) * 100)} for j in days],
           "几个": len(days), "去掉之后已经涨回 5% 的还剩几个": len(live), "攒到五六个算走弱": len(live) >= 5}
    lvl = "还算数的攒到 %d 个，照这一条大盘在走弱，先别加新的多单。" % len(live) if len(live) >= 5 else ("还算数的 %d 个，快到五六个了，盯着。" % len(live) if len(live) >= 4 else "还算数的 %d 个，没到五六个。" % len(live))
    zh = "派发日（欧奈尔）：指数跌 0.2%% 以上而且量比前一天大算一个。SPY 最近 25 个交易日（约五周）里有 %d 个%s%s；%s" % (
        len(days), "（" + "、".join(ix[j]["date"][:10] for j in days) + "）" if days else "",
        "，其中 %d 个之后指数已经涨回 5%% 以上，划掉不算" % (len(days) - len(live)) if len(days) > len(live) else "", lvl)
    en = "Distribution days (O'Neil): down 0.2%%+ on higher volume. SPY has %d in the last 25 sessions, %d still counting (those followed by a 5%% rally drop off). %s" % (
        len(days), len(live), "Five or more: the market is under pressure." if len(live) >= 5 else "Fewer than five.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_vix(ctx):
    p = ctx["p"]; ix = t4__idx(ctx); rv = None
    if len(ix) >= 21:
        import math
        rets = [math.log(ix[j]["close"] / ix[j - 1]["close"]) for j in range(len(ix) - 20, len(ix))]
        mu = sum(rets) / len(rets); rv = (sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)) ** 0.5 * (252 ** 0.5) * 100
    ref = "（另外：SPY 最近 20 天实际的年化波动是 %s，这不是波动率指数，只能参考。）" % t4__pct(rv) if rv is not None else ""
    try:
        vix = float(p["vix"]) if p.get("vix") not in (None, "") else None
    except (TypeError, ValueError):
        vix = None
    if vix is None:
        return {"算出来的": {"缺": "波动率指数（VIX）最近的收盘", "SPY 最近 20 天实际年化波动": t4_r2(rv)},
                "中文": "波动率指数：要 VIX 最近一天的收盘，这次平台没有给，算不了。把 VIX 的数告诉我就行。%s" % ref,
                "English": "VIX: I need the latest VIX close, which was not provided. %s" % ("SPY's realized 20-day volatility is %s (not the VIX)." % t4__pct(rv) if rv is not None else "")}
    tag = "很高，市场在恐慌" if vix >= 30 else ("偏高" if vix >= 20 else ("偏低，市场比较松懈" if vix < 13 else "正常"))
    return {"算出来的": {"VIX": t4_r2(vix), "算哪一档": tag, "SPY 最近 20 天实际年化波动": t4_r2(rv)},
            "中文": "波动率指数：VIX 现在 %s，%s（30 以上算恐慌，很低算松懈）。这个只用来感觉情绪，不当买卖信号。%s" % (t4_r2(vix), tag, ref),
            "English": "VIX is %s: %s (30+ is fear, very low is complacency). Use it to read sentiment, not as a trade signal." % (t4_r2(vix), {"很高，市场在恐慌": "high, fear", "偏高": "elevated", "偏低，市场比较松懈": "low, complacent", "正常": "normal"}[tag])}


def t4__swing_lows(c, k=3):
    """波段低点：收盘比左右各 3 天的收盘都低（第 j 根要到 j+3 根收盘才看得出来）。"""
    return [j for j in range(k, len(c) - k) if c[j] < min(c[j - k:j]) and c[j] < min(c[j + 1:j + k + 1])]


def t4__red_light(c):
    """照我们测红灯时的写法（probe/大周期三步走_1125/改写版_1125.py 的 日线版，解除不要箱底）逐日重放。
    返回 (现在亮不亮, 亮在哪天, 走的哪条路, 明细)。"""
    n = len(c); ma = [None] * n; s = 0.0
    for i in range(n):
        s += c[i]
        if i >= 200: s -= c[i - 200]
        if i >= 199: ma[i] = s / 200
    sw = set(t4__swing_lows(c))
    def bottom(t):
        lows = sorted(c[j] for j in range(max(0, t - 65), t - 3) if j in sw)
        if not lows: return None
        m = len(lows); return lows[m // 2] if m % 2 else (lows[m // 2 - 1] + lows[m // 2]) / 2
    on, since, how = False, None, None; t = 230
    while t < n:
        bb = bottom(t)
        if bb is None: t += 1; continue
        pre = ma[t] - ma[t - 20] <= 0 and all(c[t - k] < ma[t - k] for k in range(10))
        cf = None; path = None
        if c[t] < bb and c[t] < ma[t] and c[t] / c[t - 10] - 1 < -0.10:
            cf, path = t, "急跌的（收在箱底和 200 日线下面，10 天跌了一成以上）"
        elif pre and c[t] < bb * 0.985:
            mn = c[t]; bounce = False
            for j in range(t + 1, min(t + 16, n)):
                if c[j] >= bb: break
                if c[j] > c[j - 1]: bounce = True
                if bounce and c[j] < mn: cf, path = j, "慢慢跌下来的（200 日线走平向下、跌破箱底 1.5%、反弹收不回又创新低）"; break
                mn = min(mn, c[j])
                if c[j] < bb and c[j] < ma[j] and c[j] / c[j - 10] - 1 < -0.10: cf, path = j, "急跌的（收在箱底和 200 日线下面，10 天跌了一成以上）"; break
            if cf is None: t += 1; continue
        if cf is None: t += 1; continue
        r = None
        for j in range(cf + 10, n):
            if all(c[j - k] > ma[j - k] for k in range(10)) and ma[j] > ma[j - 20]: r = j; break
        if r is None:
            on, since, how = True, cf, path; break
        t = r + 1
    t = n - 1
    return on, since, how, {"200 日线": t4_r2(ma[t]), "200 日线比 20 天前": "高" if ma[t] > ma[t - 20] else "不高", "箱底": t4_r2(bottom(t)), "10 天涨跌": t4__pct((c[t] / c[t - 10] - 1) * 100)}


def t4__yellow_light(wk):
    """周线逐周重放，返回 (现在亮不亮, 亮在哪周, 明细)。"""
    c = [b["close"] for b in wk]; n = len(c); ma = [None] * n
    for i in range(39, n):
        ma[i] = sum(c[i - 39:i + 1]) / 40
    on = False; since = None
    for w in range(92, n):
        if on:
            if c[w] > ma[w] and c[w - 1] > ma[w - 1] and ma[w] > ma[w - 1]:
                on = False; since = None
            continue
        if c[w] < min(c[w - 13:w]) and ma[w] < max(ma[w - 51:w + 1]):
            on = True; since = w
    w = n - 1
    return on, since, {"周收盘": t4_r2(c[w]), "之前 13 周最低周收盘": t4_r2(min(c[w - 13:w])), "40 周线": t4_r2(ma[w]), "40 周线过去 52 周最高": t4_r2(max(ma[w - 51:w + 1]))}


def t4_mkt_lights(ctx):
    ix = t4__idx(ctx); name = "大周期黄灯、红灯"
    sym = str(ctx["p"].get("symbol") or ctx["p"].get("_symbol") or "").upper()
    src, bars = "SPY", ix
    if not ix or len(ix) < 500:
        if sym in ctx["K"]._ETFS and len(ctx["daily_all"]) >= 500:
            src, bars = sym, ctx["daily_all"]
    if not bars:
        return t4__no_index(name)
    out = {"算的是": src}; zh_parts = []; en_parts = []
    # 黄灯
    wk = ctx["K"]._weekly(bars)
    try:
        last_d = _dt.date(*map(int, bars[-1]["date"][:10].split("-")))
        partial = last_d.weekday() < 4
    except Exception:
        partial = False
    if partial:
        wk = wk[:-1]
    yon = None
    if len(wk) >= 93:
        yon, ysince, ydet = t4__yellow_light(wk)
        out["黄灯"] = dict({"亮着": yon, "亮在哪周": wk[ysince]["date"][:10] if yon else None, "用到哪一周": wk[-1]["date"][:10] + ("（本周还没走完，用的是上一周）" if partial else "")}, **ydet)
    else:
        out["黄灯"] = {"算不了": "要至少 93 周的周线（约一年十个月的日线），这次只有 %d 周" % len(wk)}
    # 红灯
    c = [b["close"] for b in bars]; ron = None
    if len(c) >= 240:
        ron, rsince, rhow, rdet = t4__red_light(c)
        out["红灯"] = dict({"亮着": ron, "亮在哪天": bars[rsince]["date"][:10] if ron else None, "走的哪条路": rhow}, **rdet)
    else:
        out["红灯"] = {"算不了": "要至少 240 根日线，这次只有 %d 根" % len(c)}
    # 大周期体检（卡里那两句，原样带上）
    bc = [x for x in (ctx["K"].big_cycle(ctx["K"]._weekly(bars), "周线", 2), ctx["K"].big_cycle(bars, "日线", 3)) if x]
    out["大周期体检"] = [x.get("中文") for x in bc]
    rp = {None: None, (False, False): "0.5%（默认）", (True, False): "0.25%（黄灯减半）", (False, True): "0.125%（红灯减到四分之一）", (True, True): "0.125%（红灯减到四分之一）"}
    key = (bool(yon), bool(ron)) if (yon is not None and ron is not None) else None
    out["每笔风险照这套规则该用"] = rp.get(key)
    yz = "黄灯%s" % ("算不了（%s）" % out["黄灯"]["算不了"] if yon is None else ("亮着（%s 那周亮的）：周收盘跌破了之前 13 周的最低，40 周线也不再创新高，先不开新的多单，手里的不用因为这一条就卖" % out["黄灯"]["亮在哪周"] if yon else "没亮"))
    rz = "红灯%s" % ("算不了（%s）" % out["红灯"]["算不了"] if ron is None else ("亮着（%s 亮的，%s），按这套规则是减仓的信号，减多少由你定" % (out["红灯"]["亮在哪天"], out["红灯"]["走的哪条路"]) if ron else "没亮"))
    zh = "大周期黄灯、红灯（算的是 %s）：%s；%s。" % (src, yz, rz)
    if key:
        zh += "照这套规则，每笔风险用 %s。" % out["每笔风险照这套规则该用"]
    zh += "拿标普 1928–2021 年的数据试过：13 个大顶两种灯都亮了，但亮灯时一般已经离最高点跌了一成上下（黄灯 9.6%、红灯 13.7%）；虚惊也不少，黄灯 29 次、红灯 13 次。所以亮灯是「该小心了」，不是「大顶到了」，也不拿它当做空的理由。"
    if bc:
        zh += " " + " ".join(out["大周期体检"])
    en = "Big-cycle lights (%s): yellow %s, red %s. On S&P 500 data 1928–2021 both lights caught all 13 major tops, but typically after a 10%%-ish decline (yellow 9.6%%, red 13.7%%), with 29 and 13 false alarms. A light means be careful, not that the top is in; never a reason to short." % (
        src, "n/a" if yon is None else ("ON" if yon else "off"), "n/a" if ron is None else ("ON" if ron else "off"))
    return {"算出来的": out, "中文": zh, "English": en}


def t4__needs(name, what, how):
    return {"算出来的": {"要什么数": what},
            "中文": "%s：这一样要全市场的数（%s），平台现在给不了，单看这只票和大盘算不出来。%s" % (name, what, how),
            "English": "%s needs market-wide data (%s) that the platform does not provide; it cannot be computed from this ticker and SPY alone." % (name, what)}


def t4_mkt_breadth(ctx):
    p = ctx["p"]
    if p.get("pct_above_50ma") not in (None, ""):
        x = float(p["pct_above_50ma"])
        ix = t4__idx(ctx); hi_note = ""
        if len(ix) >= 252 and ix[-1]["close"] >= 0.98 * max(b["close"] for b in ix[-252:]):
            hi_note = "SPY 现在离一年新高不到 2%，" + ("指数在新高附近而多数票没跟上，这正是它要提醒的情况。" if x < 50 else "多数票也跟上了。")
        return {"算出来的": {"站上 50 日线的占比": t4_r2(x)},
                "中文": "宽度：全市场站上 50 日线的股票占 %s%%。%s只当提醒，不单独当开关。" % (t4_r2(x), hi_note),
                "English": "Breadth: %s%% of stocks are above their 50-day average. Use it as a warning, not a switch." % t4_r2(x)}
    return t4__needs("宽度", "全市场每只票是否站上 50 日线，或每天涨的家数、跌的家数", "给我「站上 50 日线的股票占多少」这个数（0~100）就能说。只当提醒，不当开关。")


def t4_mkt_newhl(ctx):
    p = ctx["p"]; rows = p.get("nhnl_days") or ([[p["new_highs"], p["new_lows"]]] if p.get("new_highs") not in (None, "") and p.get("new_lows") not in (None, "") else None)
    if rows:
        rows = [[float(a), float(b)] for a, b in rows]; k = 0
        for a, b in reversed(rows):
            if b > a: k += 1
            else: break
        return {"算出来的": {"最近一天新高": rows[-1][0], "最近一天新低": rows[-1][1], "新低多过新高已经连着几天": k},
                "中文": "新高新低：最近一天创一年新高的 %d 家、新低的 %d 家；新低多过新高已经连着 %d 天。这一条平时也常亮（我们试过：平时 7%%~8%% 的日子都亮着），只当提醒。" % (rows[-1][0], rows[-1][1], k),
                "English": "New highs/lows: latest %d highs vs %d lows; lows have exceeded highs for %d days. It flags often in normal times; use as a warning only." % (rows[-1][0], rows[-1][1], k)}
    return t4__needs("新高新低", "全市场每天创一年新高、新低的家数", "给我最近几天的「新高家数、新低家数」就能数连着几天新低多过新高。平时也常亮，只当提醒。")


def t4_mkt_credit(ctx):
    p = ctx["p"]; s = p.get("credit_spread")
    if isinstance(s, (int, float)):
        s = [s]
    if s:
        s = [float(x) for x in s]
        chg = s[-1] - s[0] if len(s) > 1 else None
        return {"算出来的": {"最近的利差": t4_r2(s[-1]), "这一段变了多少个百分点": t4_r2(chg), "几天": len(s)},
                "中文": "利差：公司债和国债的利差现在 %s 个百分点%s。快速拉大才是提醒（怕大熊市的人拿来减仓）；突发的急跌它来不及反应。" % (
                    t4_r2(s[-1]), "，这 %d 天变了 %+.2f 个百分点" % (len(s), chg) if chg is not None else ""),
                "English": "Credit spread is %s points%s. A rapid widening is the warning; it is too slow for sudden crashes." % (t4_r2(s[-1]), ", %+.2f over %d days" % (chg, len(s)) if chg is not None else "")}
    return t4__needs("利差", "公司债和国债的利差（比如高收益债利差）最近几周每天的数", "把最近几周的利差数给我（一串数，旧的在前），我就能看是不是在快速拉大。")


# ================================================================ 四、选股（单只票能算的）












# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md 第七节、第四节「我们」那一栏)
t4_TOOLS_EXT = {
    "mkt_200ma":        (t4_mkt_200ma, "指数在 200 日线上下", ["200日线", "大盘200日线", "费伯", "十个月线"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_ftd":          (t4_mkt_ftd, "跟进日", ["跟进日", "FTD", "follow-through"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_distribution": (t4_mkt_distribution, "派发日", ["派发日", "出货日", "distribution"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_vix":          (t4_mkt_vix, "波动率指数", ["VIX", "恐慌指数", "波动率"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_lights":       (t4_mkt_lights, "大周期黄灯、红灯", ["黄灯", "红灯", "大周期", "见顶了吗"], "看大环境", "试过：13 个大顶都亮了，但虚惊也多"),
    "mkt_breadth":      (t4_mkt_breadth, "宽度", ["市场宽度", "站上50日线的比例", "涨跌家数"], "看大环境", "试过·没试出（当开关或调仓位都没好处）"),
    "mkt_newhl":        (t4_mkt_newhl, "新高新低", ["新高新低家数", "新低多过新高"], "看大环境", "试过：2007 年提前亮了，但平时 7%~8% 的日子都亮着"),
    "mkt_credit":       (t4_mkt_credit, "利差", ["信用利差", "公司债利差"], "看大环境", "试过（在标普上）：2008 那段回撤 −55% → −34%，大涨那几年每年少赚 2 个多点"),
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
