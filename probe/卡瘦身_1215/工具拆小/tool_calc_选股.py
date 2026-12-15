# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「选股」这一类：sel_52w、sel_template、sel_rs_line、sel_first_two、sel_earnings_gap、sel_contraction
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
























kl__ETFS = set("QQQ SPY IWM DIA VOO VTI RSP MDY SMH SOXX XLK XLF XLE XLV XLY XLP XLI XLU XLB XLC XLRE XBI IBB KRE KBE ARKK EEM EFA FXI KWEB GLD SLV USO TLT HYG "
            "TQQQ SQQQ SOXL SOXS UPRO SPXU SPXL SPXS TNA TZA UDOW SDOW LABU LABD TECL TECS FNGU FNGD NVDL TSLL KORU YINN YANG QLD SSO PSQ SH".split())
kl__COINS = set("IBIT ETHA FBTC GBTC ETHE BITO BTC ETH BTCUSD ETHUSD BTCUSDT ETHUSDT".split())
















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
K._ETFS = kl__ETFS
K._COINS = kl__COINS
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
















# ---------------------------------------------------------------- 二、止盈




















# ---------------------------------------------------------------- 三、进场






# ---------------------------------------------------------------- 五、加仓










# ---------------------------------------------------------------- 六、仓位








# ---------------------------------------------------------------- 四、选股（单只票能算的）
def tc_sel_52w(ctx):
    b = ctx["bars"][-252:]; hh = max(x["high"] for x in b); last = ctx["last"]; off = (hh - last) / hh * 100
    return {"算出来的": {"一年最高": tc_r2(hh), "现价": tc_r2(last), "离一年新高": "%s%%" % tc_r2(off), "算不算（离新高不到 5%）": off <= 5},
            "中文": "创一年新高：一年最高 %s，现价 %s，离新高 %s%%。%s" % (tc__usd(hh), tc__usd(last), tc_r2(off), "在 5% 以内，符合这一条。" if off <= 5 else "超过 5%，不符合这一条。"),
            "English": "52-week high: high %s, price %s, %s%% below. %s" % (tc__usd(hh), tc__usd(last), tc_r2(off), "Within 5%: qualifies." if off <= 5 else "More than 5% below: does not qualify.")}


def tc_sel_template(ctx):
    c = ctx["closes"]; b = ctx["bars"][-252:]; last = c[-1]
    if len(c) < 222:
        return {"算出来的": {}, "中文": "走势模板：要一年以上的日线才算得了，这只票的数据不够。", "English": "Trend template needs more than a year of daily data."}
    m50, m150, m200 = tc__sma(c, 50), tc__sma(c, 150), tc__sma(c, 200); m200p = sum(c[-222:-22]) / 200.0
    lo, hi = min(x["low"] for x in b), max(x["high"] for x in b)
    chk = [("股价在 50 日线上方", last > m50), ("股价在 150 日线上方", last > m150), ("股价在 200 日线上方", last > m200), ("50 日线在 150 日线上方", m50 > m150),
           ("150 日线在 200 日线上方", m150 > m200), ("200 日线比一个月前高", m200 > m200p), ("比一年低点高出三成以上", last >= lo * 1.3), ("离一年高点不到 25%", last >= hi * 0.75)]
    n = sum(1 for _, v in chk if v); miss = [k for k, v in chk if not v]
    return {"算出来的": {"逐条": [{"条件": k, "过了": bool(v)} for k, v in chk], "过了几条": "%d / 8" % n, "50 日线": tc_r2(m50), "150 日线": tc_r2(m150), "200 日线": tc_r2(m200), "一年低点": tc_r2(lo), "一年高点": tc_r2(hi)},
            "中文": "走势模板（米奈尔维尼）：8 条里过了 %d 条。%s（第 9 条「相对强度排名 70 以上」要和全市场比，这里没算。）" % (n, "全过了，走势符合模板。" if not miss else "没过的：" + "、".join(miss) + "。"),
            "English": "Trend template (Minervini): %d of 8 checks pass. %s" % (n, "All pass." if not miss else "Failing: %d checks." % len(miss))}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
    "sel_52w":         (tc_sel_52w, "创一年新高", ["52周新高", "一年新高"], "选股", "试过·没试出"),
    "sel_template":    (tc_sel_template, "走势模板", ["趋势模板", "米奈尔维尼模板"], "选股", "试过·没试出"),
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
























# ================================================================ 四、选股（单只票能算的）
def t4__align(ctx):
    ix = {b["date"][:10]: b["close"] for b in t4__idx(ctx)}
    rows = [(b["date"][:10], b["close"], ix[b["date"][:10]]) for b in ctx["daily_all"] if b["date"][:10] in ix and ix[b["date"][:10]]]
    return rows


def t4_sel_rs_line(ctx):
    name = "强弱线先创新高"
    if not t4__idx(ctx):
        return t4__no_index(name)
    rows = t4__align(ctx)
    if len(rows) < 140:
        return t4__short(name, len(rows), 140, "要这只票和 SPY 对得上日子的半年以上")
    rs = [c / s for _, c, s in rows]; px = [c for _, c, _ in rows]; n = len(rs)
    def is_hi(arr, j):
        return arr[j] >= max(arr[max(0, j - 125):j + 1]) - 1e-12
    hit = [j for j in range(n - 10, n) if is_hi(rs, j)]
    px_hi = max(px[-126:]); px_new = is_hi(px, n - 1)
    ok = bool(hit) and not px_new
    sp = [s for _, _, s in rows]; spy_off = (1 - sp[-1] / max(sp[-63:])) * 100
    num = {"强弱线最近 10 天里创过半年新高": bool(hit), "创新高的那几天": [rows[j][0] for j in hit], "股价今天创了半年新高": px_new,
           "股价半年最高收盘": t4_r2(px_hi), "离半年最高": t4__pct((px[-1] / px_hi - 1) * 100), "符合": ok, "SPY 离三个月最高收盘跌了": t4__pct(spy_off),
           "大盘在回调（跌了 5% 以上，这一样最适合的时候）": spy_off >= 5}
    if ok:
        zh = "强弱线先创新高（欧奈尔）：这只票对大盘的比值线最近 10 天里创了半年新高（%s），股价还没有（半年最高收盘 %s，现在离它 %s）。符合这一条。股价收盘过 %s，就是强弱线领先的那次突破。" % (
            rows[hit[-1]][0], t4__usd(px_hi), t4__pct((px[-1] / px_hi - 1) * 100), t4__usd(px_hi))
    elif hit and px_new:
        zh = "强弱线先创新高：强弱线和股价今天都创了半年新高，是一起创的，不算「强弱线先」。"
    else:
        zh = "强弱线先创新高：最近 10 天里这只票对大盘的比值线没有创半年新高，不符合这一条。"
    zh += "SPY 现在离三个月最高收盘跌了 %s，%s" % (t4__pct(spy_off), "正是大盘回调、找下一批龙头的时候。" if spy_off >= 5 else "大盘没在回调，这一样最适合用在大盘回调的时候。")
    en = "RS line new high first (O'Neil): RS line new 6-month high in last 10 days: %s; price at a new 6-month high today: %s. %s" % (
        "yes" if hit else "no", "yes" if px_new else "no", "Qualifies." if ok else "Does not qualify.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4__breakouts(b, win=20):
    """照默认做法的箱体突破（《543》找突破）：收盘过前 20 天最高 + 0.3 ATR、量 > 1.4 倍 50 天均量、箱子高 2~6 个 ATR、上下沿各碰过两次。"""
    n = len(b); tr = []; out = []; last = -99
    for i in range(n):
        pc = b[i - 1]["close"] if i else b[i]["close"]
        tr.append(max(b[i]["high"] - b[i]["low"], abs(b[i]["high"] - pc), abs(b[i]["low"] - pc)))
    for i in range(max(win, 51), n):
        a1 = sum(tr[i - 15:i - 1]) / 14
        top = max(x["high"] for x in b[i - win:i]); bot = min(x["low"] for x in b[i - win:i])
        va = sum(x["volume"] for x in b[i - 50:i]) / 50
        if not (b[i]["close"] > top + 0.3 * a1 and b[i]["volume"] > 1.4 * va and 2 * a1 <= top - bot <= 6 * a1):
            continue
        if i - last < win:
            continue
        if sum(1 for x in b[i - win:i] if x["high"] >= top - 0.25 * a1) < 2 or sum(1 for x in b[i - win:i] if x["low"] <= bot + 0.25 * a1) < 2:
            continue
        out.append(i); last = i
    return out


def t4_sel_first_two(ctx):
    b = ctx["daily_all"]; c = [x["close"] for x in b]; n = len(c)
    if n < 260:
        return {"算出来的": {"日线有几根": n}, "中文": "只做头两个平台：要一年以上的日线才数得清站上 200 日线以后的平台，这只票的数据不够。", "English": "Needs more than a year of daily data."}
    if not any(x["volume"] for x in b[-60:]):
        return {"算出来的": {"缺": "成交量"}, "中文": "只做头两个平台：认平台突破要看成交量，这次的数据里没有量。", "English": "Needs volume data."}
    ma = [None] * n; s = 0.0
    for i in range(n):
        s += c[i]
        if i >= 200: s -= c[i - 200]
        if i >= 199: ma[i] = s / 200
    if c[-1] <= ma[-1]:
        return {"算出来的": {"收盘在 200 日线上方": False, "200 日线": t4_r2(ma[-1])},
                "中文": "只做头两个平台（温斯坦、米奈尔维尼）：现在收盘 %s 在 200 日线（%s）下面，这一条用不上：要先站上 200 日线，之后的第 1、2 个平台突破才做。" % (t4__usd(c[-1]), t4__usd(ma[-1])),
                "English": "First two bases: price is below the 200-day (%s); the rule only applies after the stock is back above it." % t4__usd(ma[-1])}
    st = n - 1
    while st > 199 and c[st - 1] > ma[st - 1]:
        st -= 1
    ev = [i for i in t4__breakouts(b) if i >= st]
    top = max(x["high"] for x in b[-20:]); bot = min(x["low"] for x in b[-20:]); a = ctx["atr"]
    nxt = len(ev) + 1
    num = {"站上 200 日线那天": b[st]["date"][:10], "之后已经突破过几个平台": len(ev), "每次突破": [{"日期": b[i]["date"][:10], "收盘": t4_r2(c[i])} for i in ev],
           "下一个平台算第几个": nxt, "还能做": nxt <= 2, "现在这 20 天的箱顶": t4_r2(top), "箱底": t4_r2(bot), "突破要收在": t4_r2(top + 0.3 * a)}
    if nxt <= 2:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台%s。下一个算第 %d 个，还在可以做的范围里。现在最近 20 天的箱顶 %s、箱底 %s，收盘过 %s 而且放量（比 50 天均量大四成以上），就是这个平台的突破。" % (
            b[st]["date"][:10], len(ev), "（" + "、".join(b[i]["date"][:10] for i in ev) + "）" if ev else "", nxt, t4__usd(top), t4__usd(bot), t4__usd(top + 0.3 * a))
    else:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台（%s），下一个算第 %d 个，照这一条不做了，它是用来躲开涨了很久的票的。" % (
            b[st]["date"][:10], len(ev), "、".join(b[i]["date"][:10] for i in ev), nxt)
    zh += "（平台突破照我们默认做法的认法：收盘过前 20 天最高、放量、箱子上下沿各碰过两次。）"
    en = "First two bases: since crossing above the 200-day on %s the stock has broken out of %d base(s); the next would be #%d, %s." % (b[st]["date"][:10], len(ev), nxt, "still allowed" if nxt <= 2 else "skip by this rule")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_sel_earnings_gap(ctx):
    b = ctx["daily_all"]; n = len(b); p = ctx["p"]; ed = str(p.get("earnings_date") or "")[:10]
    sym = str(p.get("symbol") or p.get("_symbol") or "").upper()
    if sym and (sym in ctx["K"]._ETFS or sym in ctx["K"]._COINS):
        return {"算出来的": {"品种": sym}, "中文": "财报后跳空不补：%s 是基金或币，没有财报，这一条用不上（它是给业绩超预期的成长股用的）。" % sym,
                "English": "%s is a fund or coin with no earnings; this tool does not apply." % sym}
    if ed:
        js = [i for i in range(1, n) if b[i]["date"][:10] == ed]
        if not js:
            return {"算出来的": {"财报日": ed}, "中文": "财报后跳空不补：你给的财报日 %s 在这份日线里找不到（可能不是交易日，或者数据没取到那天），换成财报后第一个交易日再传一次。" % ed,
                    "English": "Earnings date %s is not in the daily data." % ed}
        cand = js; told = True
    else:
        cand = [i for i in range(max(1, n - 42), n) if b[i]["open"] >= b[i - 1]["close"] * 1.05]; told = False
    rows = []
    for i in cand:
        g = b[i]["open"] / b[i - 1]["close"] - 1; fill = b[i - 1]["close"]; lo = min(x["low"] for x in b[i:]); days = n - 1 - i
        rows.append(dict(i=i, 日期=b[i]["date"][:10], 跳空=t4__pct(g * 100), 补缺口的价=t4_r2(fill), 之后最低=t4_r2(lo), 补了没有=lo <= fill, 过了几个交易日=days, g=g))
    if not rows:
        return {"算出来的": {"最近两个月有没有高开 5% 以上的": False},
                "中文": "财报后跳空不补：最近两个月（42 个交易日）这只票没有一天开盘比前一天收盘高 5% 以上，这一条现在用不上。",
                "English": "Earnings gap: no open 5%+ above the prior close in the last two months; the tool does not apply now."}
    r = rows[-1]
    num = {k: v for k, v in r.items() if k not in ("i", "g")}
    if told and r["g"] < 0.05:
        zh = "财报后跳空不补：财报后第一个交易日 %s 开盘只比前一天收盘高 %s，不到 5%%，不算这一条要的跳空。" % (r["日期"], r["跳空"])
    elif r["过了几个交易日"] > 42:
        zh = "财报后跳空不补：%s 那次跳空 %s 已经是两个多月以前（%d 个交易日），过了这一条看的窗口。" % (r["日期"], r["跳空"], r["过了几个交易日"])
    elif r["补了没有"]:
        zh = "财报后跳空不补：%s 开盘跳空 %s，但之后最低到过 %s，已经回到跳空前一天的收盘 %s，缺口补上了，不符合这一条。" % (r["日期"], r["跳空"], t4__usd(r["之后最低"]), t4__usd(r["补缺口的价"]))
    else:
        zh = "财报后跳空不补：%s 开盘跳空 %s，到今天 %d 个交易日，最低只到 %s，一直没跌回跳空前一天的收盘 %s，缺口没补，符合这一条。认错线就是 %s：哪天跌到那里，缺口就补了。" % (
            r["日期"], r["跳空"], r["过了几个交易日"], t4__usd(r["之后最低"]), t4__usd(r["补缺口的价"]), t4__usd(r["补缺口的价"]))
    if not told:
        zh += "（这是按价格找到的跳空，我没有财报日历，要核对一下 %s 是不是财报后的第一个交易日；不是财报引起的跳空，不算这一条。）" % r["日期"]
    ix = t4__idx(ctx)
    if len(ix) >= 200:
        cc = [x["close"] for x in ix]; m = sum(cc[-200:]) / 200
        if cc[-1] < m:
            zh += "另外 SPY 现在在 200 日线下面，大盘转弱时这一条不适合用。"
    en = "Earnings gap not filled: gap of %s on %s; fill level %s; lowest since %s; %s." % (r["跳空"], r["日期"], t4__usd(r["补缺口的价"]), t4__usd(r["之后最低"]), "filled" if r["补了没有"] else "not filled")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_sel_contraction(ctx):
    b = ctx["bars"]; c = ctx["closes"]
    if len(b) < 60:
        return {"算出来的": {}, "中文": "波动收窄：要至少 60 根日线。", "English": "Needs at least 60 daily bars."}
    def rng(k):
        return sum((x["high"] - x["low"]) / x["close"] for x in b[-k:]) / k * 100
    r10, r50 = rng(10), rng(50); ratio = r10 / r50 if r50 > 0 else None
    above = sum(1 for i in range(len(c) - 60, len(c)) if i >= 49 and c[i] > sum(c[i - 49:i + 1]) / 50)
    hi10 = max(x["high"] for x in b[-10:]); lo10 = min(x["low"] for x in b[-10:])
    num = {"最近 10 天日均波幅": t4__pct(r10), "最近 50 天日均波幅": t4__pct(r50), "10 天是 50 天的几成": t4_r2(ratio),
           "算收窄（小于 0.7）": ratio is not None and ratio < 0.7, "相邻档": {"0.6": ratio is not None and ratio < 0.6, "0.8": ratio is not None and ratio < 0.8},
           "过去 60 天收在 50 日线上方的天数": above, "是不是强势股的中继平台（八成以上）": above >= 48, "最近 10 天最高": t4_r2(hi10), "最近 10 天最低": t4_r2(lo10)}
    ok = ratio is not None and ratio < 0.7
    zh = "波动收窄（米奈尔维尼）：最近 10 天平均每天的波幅是 %s，最近 50 天是 %s，10 天是 50 天的 %s 倍。%s" % (
        t4__pct(r10), t4__pct(r50), t4_r2(ratio), "小于 0.7，算收窄。" if ok else "不到收窄的程度（要小于 0.7）。")
    zh += "过去 60 天里有 %d 天收在 50 日线上方，%s" % (above, "是它适合的强势股中继平台。" if above >= 48 else "不到八成，不算强势股的中继平台，这一条在这种票上不太适用。")
    if ok:
        zh += "收窄以后看的是往哪边出：收盘过最近 10 天最高 %s 是向上，跌破最低 %s 就不算。" % (t4__usd(hi10), t4__usd(lo10))
    en = "Volatility contraction: 10-day average range %s vs 50-day %s (ratio %s). %s" % (t4__pct(r10), t4__pct(r50), t4_r2(ratio), "Contracted." if ok else "Not contracted (needs < 0.7).")
    return {"算出来的": num, "中文": zh, "English": en}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md 第七节、第四节「我们」那一栏)
t4_TOOLS_EXT = {
    "sel_rs_line":      (t4_sel_rs_line, "强弱线先创新高", ["强弱线", "RS线", "相对强度线"], "选股", "试过，次数太少，下不了结论"),
    "sel_first_two":    (t4_sel_first_two, "只做头两个平台", ["头两个平台", "第几个平台", "早期平台"], "选股", "试过·没试出"),
    "sel_earnings_gap": (t4_sel_earnings_gap, "财报后跳空不补", ["财报跳空", "跳空不补", "财报后漂移"], "选股", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "sel_contraction":  (t4_sel_contraction, "波动收窄", ["收窄", "VCP", "波幅收窄"], "选股", "试过，次数太少，下不了结论"),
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
