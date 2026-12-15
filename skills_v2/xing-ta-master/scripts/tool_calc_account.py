# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「账户」这一类：acct_slots、acct_total_risk、acct_grade、acct_losing_streak、acct_sector_cap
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

t1_LEV = {"TQQQ", "SQQQ", "QLD", "QID", "SOXL", "SOXS", "UPRO", "SPXU", "SPXL", "SPXS", "SSO", "SDS", "TNA", "TZA", "UWM", "TWM", "LABU", "LABD",
       "FAS", "FAZ", "TECL", "TECS", "FNGU", "FNGD", "NUGT", "DUST", "JNUG", "JDST", "UDOW", "SDOW", "DDM", "DXD", "UVXY", "SVXY", "UCO", "SCO",
       "BOIL", "KOLD", "YINN", "YANG", "TMF", "TMV", "NVDL", "TSLL", "CONL", "MSTU", "MSTX", "BITX", "ETHU", "USD", "ROM", "CURE", "DPST", "WEBL"}
t1_COIN = {"BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT", "BTC-USD", "ETH-USD", "SOL", "SOLUSD", "SOLUSDT", "SOL-USD", "XRP", "DOGE"}


def t1__r2(x):
    return None if x is None else round(float(x), 2)


def t1__usd(x):
    return "${:,.2f}".format(x)


def t1__kind(sym, given=None):
    if given:
        g = str(given)
        if "币" in g or g.lower() in ("crypto", "coin"):
            return "币"
        if "杠杆" in g or g.lower() in ("leveraged", "leveraged etf"):
            return "杠杆ETF"
        if g.upper() == "ETF":
            return "ETF"
        return "个股"
    s = str(sym or "").upper().replace(" ", "")
    if s in t1_COIN or s.endswith("USDT") or s.startswith("BTC") or s.startswith("ETH"):
        return "币"
    if s in t1_LEV:
        return "杠杆ETF"
    return "个股"


def t1__slots(kind):
    return 2 if kind in ("杠杆ETF", "币") else 1


def t1__持仓(ctx):
    """把 p["positions"] 理成干净的一串；返回 (持仓, 缺了什么的提醒)。"""
    raw = ctx["p"].get("positions")
    if raw is None:
        return None, []
    if isinstance(raw, str):
        import json
        try:
            raw = json.loads(raw)
        except Exception:
            return None, ["持仓的格式我读不懂"]
    out, miss = [], []
    me = str(ctx["p"].get("symbol") or "").upper()
    for x in raw or []:
        try:
            sym = str(x.get("symbol") or x.get("代码") or "").upper()
            sh = float(x.get("shares") or x.get("股数") or 0)
            en = float(x.get("entry") or x.get("成本") or 0)
        except Exception:
            miss.append("有一笔的格式读不懂"); continue
        if not sym or sh <= 0 or en <= 0:
            miss.append("%s 缺股数或成本价" % (sym or "有一笔")); continue
        side = str(x.get("side") or "long").lower(); side = "short" if side in ("short", "空", "做空") else "long"
        st = x.get("stop", x.get("止损"))
        st = float(st) if st not in (None, "", "None") else None
        估 = False
        if st is None and sym == me:                      # 就是现在看的这只：按现价 − 2 倍 ATR 估
            st = ctx["last"] - 2 * ctx["atr"] if side == "long" else ctx["last"] + 2 * ctx["atr"]; 估 = True
        if st is None:
            miss.append("%s 没给止损" % sym)
        pr = x.get("price") or x.get("现价")
        pr = float(pr) if pr not in (None, "") else (ctx["last"] if sym == me else en)
        k = t1__kind(sym, x.get("kind"))
        if side == "long":
            risk = None if st is None else max(0.0, sh * (en - st))
            保本 = st is not None and st >= en
        else:
            risk = None if st is None else max(0.0, sh * (st - en))
            保本 = st is not None and st <= en
        out.append(dict(symbol=sym, shares=sh, entry=en, stop=st, 止损是估的=估, side=side, kind=k, 名额=t1__slots(k), risk=risk, 已推保本=保本,
                        sector=str(x.get("sector") or x.get("板块") or "").strip() or None, 市值=sh * pr))
    return out, miss


def t1__要持仓(name):
    zh = ("%s：要看你手上已经拿着的单子才算得了。请把持仓告诉我，每一笔要：代码、股数、成本价、现在的止损"
          "（算板块上限还要板块）。比如：AAPL 100 股、成本 150、止损 140、科技。没有持仓就说「空仓」。" % name)
    return {"算出来的": {"缺": "持仓"}, "中文": zh,
            "English": "%s needs your current holdings: symbol, shares, cost and current stop for each (plus sector for the sector cap)." % name}


def t1__新单(ctx):
    """这一笔新单：按默认规矩算的风险金额（本金没给就只能给百分比）。"""
    cap, rp, e, st = ctx["capital"], ctx["risk_pct"], ctx["entry"], ctx["stop"]
    d = abs(e - st)
    if not cap:
        return dict(风险=None, 股数=None, 每股风险=d)
    n = int(cap * rp / 100.0 / d) if d > 0 else 0
    n = min(n, int(cap // e)) if e > 0 else n
    return dict(风险=n * d, 股数=n, 每股风险=d)


# ---------------------------------------------------------------- 同时最多 6 笔（《1128》，我们的规矩）
def t1_acct_slots(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("同时最多几笔")
    side = ctx["side"]; me = str(ctx["p"].get("symbol") or "").upper()
    k_new = t1__kind(me, ctx["p"].get("kind")); need = t1__slots(k_new)
    same = [x for x in pos if x["side"] == side]
    used = sum(x["名额"] for x in same); left = 6 - used
    已有 = [x for x in same if x["symbol"] == me]
    lines = ["%s %s（占 %d 个%s）" % (x["symbol"], x["kind"], x["名额"], "，已推保本也照算" if x["已推保本"] else "") for x in same]
    num = {"同方向已用名额": used, "上限": 6, "还剩": max(left, 0), "这一笔要占": need, "这一笔的品种": k_new,
           "放得下": left >= need, "逐笔": [{"代码": x["symbol"], "品种": x["kind"], "占几个": x["名额"], "已推保本": x["已推保本"]} for x in same]}
    方向 = "多单" if side == "long" else "空单"
    if 已有:
        head = "你手上已经拿着 %s 了，这一笔是在原来那笔上加，不另占名额（加仓要不要做，看加仓那几样工具）。" % me
        ok = True
    elif left >= need:
        head = "放得下：同方向（%s）已经用了 %d 个名额（上限 6），还剩 %d 个；这一笔是%s，要占 %d 个。" % (方向, used, left, k_new, need)
        ok = True
    else:
        head = ("满了：同方向（%s）已经用了 %d 个名额（上限 6），只剩 %d 个；这一笔是%s，要占 %d 个，放不下。"
                "方向、等待区、扳机、止损、目标位照常看，但先别下单：要做这一笔，先平掉手上一笔，或者等一笔走完。"
                "超了以后一次大跌可能一起亏，亏的会比单笔 0.5%% 多得多。挑哪一笔平，你自己定。" % (方向, used, max(left, 0), k_new, need))
        ok = False
    zh = head + ("现在手上：" + "；".join(lines) + "。" if lines else "现在同方向没有持仓。") + \
        "规矩：多单、空单分开数；个股和普通 ETF 一笔占 1 个，杠杆 ETF 和币一笔占 2 个（这一条是经验，没拿历史试过）；推了保本的照样占名额，直到全部平掉。"
    if miss:
        zh += "另外：" + "；".join(miss) + "（不影响数名额）。"
    return {"算出来的": num, "中文": zh,
            "English": "Position slots: %d of 6 used on the %s side; this %s needs %d. %s" % (used, side, k_new, need, "Fits." if ok else "Full: close one first or wait.")}


# ---------------------------------------------------------------- 总风险上限（埃尔德 6%）
def t1_acct_total_risk(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("总风险上限")
    cap = ctx["capital"]; lim = float(ctx["p"].get("total_risk_limit", 6)); lim = int(lim) if lim == int(lim) else lim
    known = [x for x in pos if x["risk"] is not None]; unk = [x["symbol"] for x in pos if x["risk"] is None]
    now = sum(x["risk"] for x in known); new = t1__新单(ctx)
    num = {"手上全部打到止损会亏": t1__r2(now), "这一笔按默认规矩会再亏": t1__r2(new["风险"]), "上限（占本金）": "%s%%" % lim,
           "没给止损、没算进去的": unk, "逐笔": [{"代码": x["symbol"], "打到止损会亏": t1__r2(x["risk"]), "止损是估的": x["止损是估的"]} for x in pos]}
    if not cap:
        zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损，一共会亏 %s。把本金告诉我，我就能算出这占本金几成、离 %s%% 的线还差多少、这一笔还能不能下。" % (t1__usd(now), lim))
        if unk: zh += "这几笔没给止损，没算进去：%s。" % "、".join(unk)
        return {"算出来的": num, "中文": zh + "我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。",
                "English": "Total open risk if every stop is hit: %s. Give me your account size to compare with the %s%% cap." % (t1__usd(now), lim)}
    pct_now = now / cap * 100; pct_new = (now + (new["风险"] or 0)) / cap * 100; room = cap * lim / 100 - now
    num.update({"现在占本金": "%s%%" % t1__r2(pct_now), "加上这一笔占本金": "%s%%" % t1__r2(pct_new), "离上限还能亏": t1__r2(max(room, 0))})
    if pct_new <= lim:
        verdict = "加上这一笔是 %s%%，没到 %s%% 的线，可以下。" % (t1__r2(pct_new), lim)
    elif pct_now < lim:
        sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0
        verdict = "加上这一笔是 %s%%，超了 %s%% 的线；要守这条线，这一笔最多买 %d 股（能亏 %s）。" % (t1__r2(pct_new), lim, sh, t1__usd(room)); num["守线最多买"] = sh
    else:
        verdict = "现在已经 %s%%，到线了，这一笔先别下。" % t1__r2(pct_now)
    zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损一共会亏 %s，占本金（%s）的 %s%%。%s推了保本的（止损在成本或以上）算 0。" % (t1__usd(now), t1__usd(cap), t1__r2(pct_now), verdict))
    if unk: zh += "这几笔没给止损，没算进去，实际只会更多：%s。" % "、".join(unk)
    if any(x["止损是估的"] for x in pos): zh += "这只票你没给止损，按现价减 2 倍日均波动估的。"
    zh += "提醒：我们现在的规矩用的是「同时最多 6 笔」，不是这条；我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。"
    return {"算出来的": num, "中文": zh, "English": "Total open risk %s (%s%% of %s); with this trade %s%% vs a %s%% cap." % (t1__usd(now), t1__r2(pct_now), t1__usd(cap), t1__r2(pct_new), lim)}


# ---------------------------------------------------------------- 按机会大小分档
def t1_acct_grade(ctx):
    g = str(ctx["p"].get("grade") or "").strip(); cap = ctx["capital"]; e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    档 = {"好": 1.5, "一般": 1.0, "差": 0.5}
    if g not in 档:
        return {"算出来的": {"分档": "好 1.5% / 一般 1% / 差 0.5%"},
                "中文": "按机会大小分档：好机会一笔亏 1.5%%，一般的 1%%，差的 0.5%%。你觉得这一笔算好、一般还是差？告诉我，再加上本金，我按止损 %s 算股数。"
                        "提醒：我们拿历史试过，按进场前的几样特征（大周期共振、区间长短、强弱、前一段、量、碰顶次数）事先挑，两段时间都挑不准；多下的那部分主要是下得多，不是挑得准。" % t1__usd(st),
                "English": "Opportunity grading: good 1.5%, normal 1%, weak 0.5% risk. Tell me which this is."}
    rp = 档[g]
    if not cap:
        return {"算出来的": {"这一档亏几成": "%s%%" % rp}, "中文": "按机会大小分档：你定的是「%s」，一笔最多亏本金的 %s%%。把本金告诉我，我按止损 %s 算股数。" % (g, rp, t1__usd(st)),
                "English": "Grade %s: risk %s%% per trade. Tell me your account size." % (g, rp)}
    n = min(int(cap * rp / 100 / d), int(cap // e)) if d > 0 else 0; n0 = min(int(cap * 0.5 / 100 / d), int(cap // e)) if d > 0 else 0
    zh = ("按机会大小分档：你定的是「%s」，一笔最多亏 %s%%（%s）。进场 %s、止损 %s，每股风险 %s，买 %d 股，约占本金 %s%%。"
          "按我们默认的 0.5%% 是 %d 股。提醒：这只票要是打到止损，会亏 %s；连着亏几笔时，好档那几笔亏得是平常的三倍。"
          "我们试的：按进场前的特征事先分好坏，两段时间都分不准。这一档是你自己定的，判断的依据（比如你对这家公司的了解）只有你知道。" % (
              g, rp, t1__usd(cap * rp / 100), t1__usd(e), t1__usd(st), t1__usd(d), n, t1__r2(n * e / cap * 100), n0, t1__usd(n * d)))
    return {"算出来的": {"这一档亏几成": "%s%%" % rp, "股数": n, "按默认 0.5% 的股数": n0, "打到止损会亏": t1__r2(n * d), "占本金": "%s%%" % t1__r2(n * e / cap * 100)},
            "中文": zh, "English": "Grade %s: %s%% risk, %d shares (default 0.5%% would be %d)." % (g, rp, n, n0)}


# ---------------------------------------------------------------- 连亏就减仓
def t1_acct_losing_streak(ctx):
    p = ctx["p"]; res = p.get("recent_results"); cap = ctx["capital"]; peak = p.get("equity_peak")
    if res is None and peak is None:
        return {"算出来的": {"缺": "最近几笔的赚亏、账户最高净值"},
                "中文": "连亏就减仓：连亏 4 笔，或者账户从最高点回撤 8%，每笔的风险减半，赚回来再恢复。请告诉我最近平掉的几笔各是赚是亏（按时间先后），"
                        "以及账户最高的时候有多少钱，我算现在该不该减。",
                "English": "Losing-streak cut: tell me your last closed trades (win/loss in order) and your peak equity."}
    if isinstance(res, str):
        res = [x for x in res.replace("，", ",").split(",") if x.strip()]
    vals = []
    for x in res or []:
        try: vals.append(float(x))
        except Exception:
            s = str(x)
            vals.append(-1.0 if ("亏" in s or "损" in s) else (1.0 if "赚" in s else 0.0))
    streak = 0
    for v in reversed(vals):
        if v < 0: streak += 1
        else: break
    dd = None
    if peak and cap:
        dd = max(0.0, (float(peak) - cap) / float(peak) * 100)
    cut = streak >= 4 or (dd is not None and dd >= 8)
    rp = ctx["risk_pct"] / 2 if cut else ctx["risk_pct"]
    why = []
    if streak >= 4: why.append("已经连亏 %d 笔" % streak)
    if dd is not None and dd >= 8: why.append("账户从最高点回撤了 %s%%" % t1__r2(dd))
    e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    n = min(int(cap * rp / 100 / d), int(cap // e)) if (cap and d > 0) else None
    zh = "连亏就减仓：最近连着亏了 %d 笔%s。" % (streak, "，账户离最高点回撤 %s%%" % t1__r2(dd) if dd is not None else "（账户最高净值没给，只看连亏笔数）")
    if cut:
        zh += "%s，到线了：这一笔的风险减半，从 %s%% 降到 %s%%。" % ("、".join(why), ctx["risk_pct"], rp)
        zh += ("按止损 %s 算，买 %d 股。" % (t1__usd(st), n)) if n is not None else "把本金告诉我，我算减半以后买几股。"
        zh += "赚回来（账户回到最高点附近）再恢复。"
    else:
        zh += "还没到线（连亏 4 笔或回撤 8%%），照常按 %s%% 下。" % ctx["risk_pct"]
        if n is not None: zh += "按止损 %s 算，买 %d 股。" % (t1__usd(st), n)
    zh += "我们试的：放在它适用的情况里，两段时间也没看出稳定的好处；我们这套做法正常就会回撤一两成，回撤线定得太近会一直在减仓。"
    return {"算出来的": {"连亏几笔": streak, "从最高点回撤": None if dd is None else "%s%%" % t1__r2(dd), "要不要减": cut, "这一笔亏几成": "%s%%" % rp, "股数": n},
            "中文": zh, "English": "Losing streak %d%s: %s; risk %s%% this trade." % (streak, "" if dd is None else ", drawdown %s%%" % t1__r2(dd), "cut in half" if cut else "no cut", rp)}


# ---------------------------------------------------------------- 同板块上限
def t1_acct_sector_cap(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("同板块上限")
    sec = str(ctx["p"].get("sector") or "").strip()
    if not sec:
        secs = sorted({x["sector"] for x in pos if x["sector"]})
        return {"算出来的": {"缺": "这一笔的板块"}, "中文": "同板块上限：同一个板块最多 3 笔，而且这几笔加起来最多亏账户的 3%%。这一笔是哪个板块？告诉我%s。" % (
                    "（你手上已有：" + "、".join(secs) + "）" if secs else ""), "English": "Sector cap: tell me this trade's sector."}
    cap = ctx["capital"]; side = ctx["side"]; maxn = int(ctx["p"].get("sector_max_trades", 3)); maxr = float(ctx["p"].get("sector_max_risk", 3)); maxr = int(maxr) if maxr == int(maxr) else maxr
    same = [x for x in pos if x["sector"] == sec and x["side"] == side]
    nos = [x["symbol"] for x in pos if not x["sector"]]
    r_now = sum(x["risk"] for x in same if x["risk"] is not None); unk = [x["symbol"] for x in same if x["risk"] is None]
    new = t1__新单(ctx)
    num = {"板块": sec, "同板块已有几笔": len(same), "笔数上限": maxn, "同板块打到止损会亏": t1__r2(r_now), "风险上限（占本金）": "%s%%" % maxr,
           "同板块的": [x["symbol"] for x in same]}
    parts = ["同板块上限：「%s」这个板块你手上已经有 %d 笔%s，上限 %d 笔。" % (sec, len(same), "（" + "、".join(num["同板块的"]) + "）" if same else "", maxn)]
    ok = len(same) < maxn
    if not ok:
        parts.append("笔数已经满了，这一笔先别下。")
    if cap:
        pct_now = r_now / cap * 100; pct_new = (r_now + (new["风险"] or 0)) / cap * 100
        num.update({"现在占本金": "%s%%" % t1__r2(pct_now), "加上这一笔占本金": "%s%%" % t1__r2(pct_new)})
        parts.append("这几笔全部打到止损会亏 %s，占本金 %s%%；加上这一笔是 %s%%（上限 %s%%）。" % (t1__usd(r_now), t1__r2(pct_now), t1__r2(pct_new), maxr))
        if ok and pct_new > maxr:
            room = cap * maxr / 100 - r_now
            if room <= 0: parts.append("风险已经到线，这一笔先别下。"); ok = False
            else:
                sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0; num["守线最多买"] = sh
                parts.append("要守这条线，这一笔最多买 %d 股。" % sh)
        elif ok:
            parts.append("两条线都没到，可以下。")
    else:
        parts.append("这几笔全部打到止损会亏 %s。把本金告诉我，我算这占本金几成、还能不能下。" % t1__usd(r_now))
    if unk: parts.append("这几笔没给止损，风险没算进去：%s。" % "、".join(unk))
    if nos: parts.append("这几笔没写板块，没算进来：%s。" % "、".join(nos))
    parts.append("我们试的：放在它适用的情况里，两段时间也没看出稳定的好处。")
    num["能下"] = ok
    return {"算出来的": num, "中文": "".join(parts), "English": "Sector cap for %s: %d of %d trades; %s." % (sec, len(same), maxn, "ok" if ok else "full")}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
t1_TOOLS_EXT = {
    "acct_slots":         (t1_acct_slots, "同时最多 6 笔", ["同时最多几笔", "6笔", "名额", "持仓笔数上限", "最多拿几只"], "仓位",
                           "我们的规矩：同时最多 6 笔两段时间都站得住；杠杆 ETF 和币一笔算两笔是经验，没拿历史试过"),
    "acct_total_risk":    (t1_acct_total_risk, "总风险上限", ["总风险", "6%规则", "埃尔德6%", "组合风险上限"], "仓位",
                           "试过：十只票左右的账户里几乎碰不到这条线，加不加一个样"),
    "acct_grade":         (t1_acct_grade, "按机会大小分档", ["分档", "好机会多下", "ABC档", "A档B档"], "仓位", "试过·没试出"),
    "acct_losing_streak": (t1_acct_losing_streak, "连亏就减仓", ["连亏减仓", "回撤减仓", "手风不顺减仓"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "acct_sector_cap":    (t1_acct_sector_cap, "同板块上限", ["板块上限", "同一板块最多几笔", "行业上限"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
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
