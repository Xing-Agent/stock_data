# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「做空」这一类：short_stage4、short_hs_retest、short_ma50_rally、short_bear_flag、short_upthrust、short_weakest_sector、short_last_base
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
K._weekly = kl__weekly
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

t6_RISK = "先说风险：个股破位以后多数会 V 形涨回来，还有财报、消息跳空，空单可能一夜亏过止损；也可以改用板块或指数 ETF 来空。"
t6_RISK_EN = "Risk first: most single-stock breakdowns snap back, and earnings or news gaps can jump past your stop; consider a sector or index ETF instead."


# ---------------------------------------------------------------- 小工具
def t6_r2(x):
    return None if x is None else round(float(x), 2)


def t6__usd(x):
    return "${:,.2f}".format(x)


def t6__sma(c, n, i=None):
    i = len(c) - 1 if i is None else i
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def t6__vol_avg(bars, n, end=None):
    """end（不含）以前 n 根的平均量。"""
    end = len(bars) if end is None else end
    v = [b.get("volume") or 0 for b in bars[max(0, end - n):end]]
    return sum(v) / len(v) if v and sum(v) > 0 else None


def t6__size(ctx, entry, stop):
    """做空的股数。返回 (数字, 中文, 英文)。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = stop - entry
    if d <= 0:
        return {}, "", ""
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把能空多少股算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size the short from this stop distance (risk at most %s%% per trade)." % rp
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": t6_r2(cap * rp / 100.0), "每股风险": t6_r2(d), "按风险算的股数": n, "本金最多够空": afford, "建议空的股数": n2,
           "占本金": t6_r2(n2 * entry / cap * 100) if cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，空 %s 股，约占本金 %s%%。" % (t6__usd(cap), rp, t6__usd(cap * rp / 100.0), t6__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, short %s shares (about %s%% of the account)." % (t6__usd(cap), rp, t6__usd(cap * rp / 100.0), t6__usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能空 %s 股，但按本金只够 %s 股，以本金为准。）" % (n, afford)
    return num, zh, en


def t6__index_state(ctx, n=200):
    """大盘（SPY）收盘在 n 日线上 / 下；没给大盘数据返回 None。"""
    idx = ctx.get("index") or []
    if len(idx) < n:
        return None, None, None
    c = [b["close"] for b in idx]; m = t6__sma(c, n)
    return c[-1] < m, t6_r2(c[-1]), t6_r2(m)


def t6__idx_text(weak, last, m, n, need_weak=True):
    if weak is None:
        return "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘在走弱。"
    if weak:
        return "大盘这一条满足：SPY 收盘 %s 在 %d 日线 %s 下方。" % (t6__usd(last), n, t6__usd(m))
    return "大盘这一条不满足：SPY 收盘 %s 还在 %d 日线 %s 上方，大盘没走弱%s。" % (t6__usd(last), n, t6__usd(m), "，这时候空个股更容易被拉回来" if need_weak else "")


def t6__out(num, zh, en):
    return {"算出来的": num, "中文": t6_RISK + zh, "English": t6_RISK_EN + " " + en}


# ---------------------------------------------------------------- 1. 第四阶段才空
def t6_short_stage4(ctx):
    """温斯坦第四阶段：周收盘在 30 周线下方，而且 30 周线已经掉头向下；大盘也在走弱（SPY 在 30 周线下）。
    进场：条件都满足时按最后收盘空；止损放在 30 周线上方半个 ATR（价格重新站回 30 周线就说明认错）。"""
    K = ctx["K"]; w = K._weekly(ctx["daily_all"])
    if len(w) < 35:
        return t6__out({"周线有几根": len(w)}, "第四阶段才空：要 35 周以上的周线才能算 30 周线，这只票现在只有 %d 周，没法用。" % len(w),
                    "Stage-4 short: needs at least 35 weekly bars; only %d available." % len(w))
    wc = [b["close"] for b in w]; m = t6__sma(wc, 30); m1 = t6__sma(wc, 30, len(wc) - 2); m4 = t6__sma(wc, 30, len(wc) - 5)
    below = wc[-1] < m; down = m < m1 and m < m4
    iw = ctx.get("index") or []; iweak = None; im = None; ic = None
    if iw:
        iww = K._weekly(iw)
        if len(iww) >= 30:
            ic = iww[-1]["close"]; im = t6__sma([b["close"] for b in iww], 30); iweak = ic < im
    a = ctx["atr"]; e = ctx["last"]; st = m + 0.5 * a
    num = {"周收盘": t6_r2(wc[-1]), "30 周线": t6_r2(m), "30 周线 1 周前": t6_r2(m1), "30 周线 4 周前": t6_r2(m4), "周收盘在 30 周线下": below, "30 周线在往下走": down,
           "大盘在 30 周线下": iweak, "SPY 周收盘": t6_r2(ic), "SPY 30 周线": t6_r2(im)}
    if iweak is None:
        itxt = "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘也在走弱。"
    else:
        itxt = ("大盘 SPY 周收盘 %s 在 30 周线 %s 下方，大盘也在走弱。" % (t6__usd(ic), t6__usd(im))) if iweak else ("大盘 SPY 周收盘 %s 还在 30 周线 %s 上方，大盘没走弱，这一条不满足。" % (t6__usd(ic), t6__usd(im)))
    far = below and (m - e) / m > 0.15
    if below and down and far:
        z1 = m * 0.95; sz, szh, sen = t6__size(ctx, z1, st); num.update({"离 30 周线": "%s%%" % t6_r2((m - e) / m * 100), "等反弹空的区间": [t6_r2(z1), t6_r2(m)], "止损（30 周线上方半个 ATR）": t6_r2(st)}); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s但现价已经在 30 周线下方 %s%%，跌得太远了，这时候追空止损要放得很远、很容易碰上反弹。照温斯坦的做法，等它反弹到 30 周线下方一点（%s 到 %s）、过不去再空，止损放在 30 周线上方半个 ATR，也就是 %s。30 周线每周会动，到时按新的位置算；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            t6__usd(wc[-1]), t6__usd(m), t6__usd(m4), itxt, t6_r2((m - e) / m * 100), t6__usd(z1), t6__usd(m), t6__usd(st), szh)
        en = "Stage-4 short: in stage 4 (weekly close %s below a falling 30-week line %s), but price is %s%% below the line. Wait for a rally into %s-%s and short there, stop %s. %s" % (t6__usd(wc[-1]), t6__usd(m), t6_r2((m - e) / m * 100), t6__usd(z1), t6__usd(m), t6__usd(st), sen)
        return t6__out(num, zh, en)
    if below and down:
        num.update({"进场价（最后收盘）": t6_r2(e), "止损（30 周线上方半个 ATR）": t6_r2(st), "止损距离": "%s%%" % t6_r2((st - e) / e * 100)})
        sz, szh, sen = t6__size(ctx, e, st); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s按最后收盘 %s 空，止损放在 30 周线上方半个 ATR，也就是 %s（离进场 %s%%）；周收盘重新站回 30 周线就认错。30 周线每周会动，每周收盘后看一眼新的位置；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            t6__usd(wc[-1]), t6__usd(m), t6__usd(m4), itxt, t6__usd(e), t6__usd(st), t6_r2((st - e) / e * 100), szh)
        en = "Stage-4 short: weekly close %s is below a falling 30-week average %s. Short at %s, stop %s (half an ATR above the 30-week line). %s" % (t6__usd(wc[-1]), t6__usd(m), t6__usd(e), t6__usd(st), sen)
    else:
        why = []
        if not below:
            why.append("周收盘 %s 还在 30 周线 %s 上方" % (t6__usd(wc[-1]), t6__usd(m)))
        if not down:
            why.append("30 周线还没掉头向下（现在 %s，1 周前 %s，4 周前 %s）" % (t6__usd(m), t6__usd(m1), t6__usd(m4)))
        zh = "第四阶段才空：现在还不是第四阶段——%s。要等周收盘跌破 30 周线（现在在 %s），而且这条线已经往下走，才谈空。%s" % ("；".join(why), t6__usd(m), itxt)
        en = "Stage-4 short: not in stage 4 yet (weekly close %s vs 30-week %s; line falling: %s). Wait for a weekly close below a falling 30-week line." % (t6__usd(wc[-1]), t6__usd(m), down)
    return t6__out(num, zh, en)


# ---------------------------------------------------------------- 2. 头肩顶跌破后反抽
def t6__hs_top(ctx):
    """最近一年里找头肩顶：三个相邻的摆动高点（左右各 5 根），中间最高，两肩高度差不超过头部高出颈线部分的一半，
    两肩之间的两个低点连成颈线（取两者平均当水平颈线）。返回最近的一个。"""
    K = ctx["K"]; b = ctx["bars"]; hs, ls = K.swings(b, 5); best = None
    for x in range(len(hs) - 2):
        l, h, r = hs[x], hs[x + 1], hs[x + 2]
        L, H, R = b[l]["high"], b[h]["high"], b[r]["high"]
        if not (H > L and H > R):
            continue
        t1 = [i for i in ls if l < i < h]; t2 = [i for i in ls if h < i < r]
        if not t1 or not t2:
            continue
        n1 = min(b[i]["low"] for i in t1); n2 = min(b[i]["low"] for i in t2); neck = (n1 + n2) / 2.0
        head = H - neck
        if head <= 0 or abs(L - R) > 0.5 * head or min(L, R) <= neck + 0.25 * head or r - l < 20:
            continue
        if r < len(b) - 130:                      # 右肩要在最近半年里
            continue
        best = dict(l=l, h=h, r=r, L=L, H=H, R=R, neck=neck, n1=n1, n2=n2, head=head)
    return best


def t6_short_hs_retest(ctx):
    """跌破颈线后反弹回颈线附近、过不去再空。进场区：颈线下方 0.25 个 ATR 到颈线；止损：颈线上方 1 个 ATR 和右肩之间取低的那个；
    目标：颈线往下量一个头的高度。前提：头部比一年前高三成以上（前面涨了很久）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; t = len(b) - 1; s = t6__hs_top(ctx)
    if not s:
        return t6__out({}, "头肩顶跌破后反抽：最近半年里认不出头肩顶（要三个高点、中间最高、两肩差不多高，右肩在最近半年里），这只票现在用不上这样工具。",
                    "Head-and-shoulders retest short: no head-and-shoulders top found in the past year.")
    neck = s["neck"]; tgt = neck - s["head"]; d = lambda i: b[i]["date"][:10]
    pre = b[max(0, s["h"] - 250)]["close"]; long_run = s["H"] >= 1.3 * pre
    brk = [i for i in range(s["r"] + 1, t + 1) if b[i]["close"] < neck]
    num = {"左肩": {"日期": d(s["l"]), "价": t6_r2(s["L"])}, "头": {"日期": d(s["h"]), "价": t6_r2(s["H"])}, "右肩": {"日期": d(s["r"]), "价": t6_r2(s["R"])},
           "颈线": t6_r2(neck), "量出来的目标": t6_r2(tgt), "前面涨了很久（头比一年前高三成以上）": long_run}
    head = "头肩顶跌破后反抽：左肩 %s（%s）、头 %s（%s）、右肩 %s（%s），颈线约 %s。" % (t6__usd(s["L"]), d(s["l"]), t6__usd(s["H"]), d(s["h"]), t6__usd(s["R"]), d(s["r"]), t6__usd(neck))
    if not long_run:
        chg = (s["H"] / pre - 1) * 100
        head += "注意：头部%s，前面没有涨很久，这个头肩顶的分量不够。" % ("比一年前只高了 %s%%" % t6_r2(chg) if chg >= 0 else "比一年前还低 %s%%" % t6_r2(-chg))
    if not brk:
        zh = head + "现在收盘 %s 还没跌破颈线，先不空。等收盘跌破 %s，再等它反弹回颈线附近、过不去时空。" % (t6__usd(last), t6__usd(neck))
        return t6__out(num, zh, "H&S retest short: neckline %s not broken yet (close %s). Wait for a break, then a failed rally back to the neckline." % (t6__usd(neck), t6__usd(last)))
    i0 = brk[0]; lo = min(x["low"] for x in b[i0:t + 1]); st = min(neck + a, s["R"]); z1, z2 = neck - 0.25 * a, neck
    num.update({"跌破颈线那天": d(i0), "跌破以后的最低": t6_r2(lo), "反抽空的区间": [t6_r2(z1), t6_r2(z2)], "止损": t6_r2(st)})
    if last > neck + 0.5 * a:
        zh = head + "%s 收盘跌破过颈线，但现在 %s 已经站回颈线上方，跌破失败了，这个形态作废，不空。" % (d(i0), t6__usd(last))
        return t6__out(num, zh, "H&S retest short: the neckline break on %s failed; price %s is back above it. Pattern void." % (d(i0), t6__usd(last)))
    today = b[t]; at_neck = today["high"] >= z1 and today["close"] < neck
    if at_neck:
        sz, szh, sen = t6__size(ctx, last, st); num.update(sz); num["今天算不算反抽到颈线没过去"] = True
        zh = head + "%s 跌破颈线，今天反弹最高到 %s、收在 %s，碰到颈线没站上去，就是要等的反抽。按收盘 %s 空，止损 %s，目标 %s（颈线往下量一个头的高度）。%s" % (
            d(i0), t6__usd(today["high"]), t6__usd(last), t6__usd(last), t6__usd(st), t6__usd(tgt), szh)
        return t6__out(num, zh, "H&S retest short: broke the neckline on %s and today failed at it. Short %s, stop %s, target %s. %s" % (d(i0), t6__usd(last), t6__usd(st), t6__usd(tgt), sen))
    num["今天算不算反抽到颈线没过去"] = False
    if (neck - last) / neck > 0.15:
        zh = head + "%s 收盘跌破颈线，现价 %s 已经在颈线下方 %s%%，跌远了，回抽到颈线的机会不大，这一回不用这样工具了；要空得换别的办法（比如反弹到下行的 50 日线）。" % (d(i0), t6__usd(last), t6_r2((neck - last) / neck * 100))
        return t6__out(num, zh, "H&S retest short: price %s is already %s%% below the neckline %s; a retest is unlikely." % (t6__usd(last), t6_r2((neck - last) / neck * 100), t6__usd(neck)))
    sz, szh, sen = t6__size(ctx, z2 - 0.1 * a, st); num.update(sz)
    zh = head + "%s 收盘跌破颈线，现价 %s 在颈线下方 %s%%。不追着空，等它反弹到 %s 到 %s 这一段、收不上颈线时再空，止损 %s，目标 %s。%s" % (
        d(i0), t6__usd(last), t6_r2((neck - last) / neck * 100), t6__usd(z1), t6__usd(z2), t6__usd(st), t6__usd(tgt), szh)
    return t6__out(num, zh, "H&S retest short: neckline %s broke on %s. Wait for a rally into %s-%s that fails; stop %s, target %s." % (t6__usd(neck), d(i0), t6__usd(z1), t6__usd(z2), t6__usd(st), t6__usd(tgt)))


# ---------------------------------------------------------------- 3. 反弹到下行的 50 日线
def t6_short_ma50_rally(ctx):
    """已经跌破 50 日线、50 日线向下（比 10 天前低），缩量反弹回来碰线（最高到线下方 0.25 个 ATR 以内）、收阴而且收在线下。
    进场：收盘空；止损：50 日线和今天最高价里高的那个，再加 0.5 个 ATR。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1
    m = t6__sma(c, 50); m10 = t6__sma(c, 50, t - 10)
    if m is None or m10 is None:
        return t6__out({}, "反弹到下行的 50 日线：日线不够 60 根，算不了 50 日线。", "50-day rally short: not enough history.")
    down = m < m10; broke = any(c[i] < t6__sma(c, 50, i) for i in range(t - 40, t + 1) if t6__sma(c, 50, i))
    today = b[t]; touch = today["high"] >= m - 0.25 * a; red = today["close"] < today["open"] and today["close"] < m
    v5 = t6__vol_avg(b, 5, t + 1); v50 = t6__vol_avg(b, 50, t - 4); quiet = (v5 is not None and v50 is not None and v5 < v50)
    num = {"50 日线": t6_r2(m), "10 天前的 50 日线": t6_r2(m10), "50 日线向下": down, "最近两个月收盘跌破过 50 日线": broke, "今天最高": t6_r2(today["high"]),
           "今天收盘": t6_r2(today["close"]), "碰到线（最高到线下 0.25 个 ATR 以内）": touch, "收阴而且收在线下": red, "最近 5 天比之前 50 天缩量": quiet}
    if not down or not broke:
        zh = "反弹到下行的 50 日线：前提不满足——%s。这样工具只在已经跌破、而且 50 日线往下走的票上用。" % (
            "50 日线还在往上走（现在 %s，10 天前 %s）" % (t6__usd(m), t6__usd(m10)) if not down else "最近两个月收盘没跌破过 50 日线")
        return t6__out(num, zh, "50-day rally short: preconditions not met (line falling: %s, broke below: %s)." % (down, broke))
    if c[-1] > m:
        zh = "反弹到下行的 50 日线：今天收盘 %s 已经站上 50 日线 %s，反弹过了线，不是要等的样子，不空。" % (t6__usd(c[-1]), t6__usd(m))
        return t6__out(num, zh, "50-day rally short: price closed above the 50-day line; no short.")
    if touch and red:
        st = max(m, today["high"]) + 0.5 * a; sz, szh, sen = t6__size(ctx, c[-1], st); num.update({"进场价": t6_r2(c[-1]), "止损": t6_r2(st)}); num.update(sz)
        zh = "反弹到下行的 50 日线：50 日线 %s 在往下走（10 天前 %s），今天反弹最高 %s 碰到线、收阴收在 %s。%s按收盘 %s 空，止损 %s（线和今天最高里高的那个再加半个 ATR）。%s" % (
            t6__usd(m), t6__usd(m10), t6__usd(today["high"]), t6__usd(c[-1]), "" if quiet else "注意：这次反弹没有缩量（最近 5 天比之前放量），分量差一点。", t6__usd(c[-1]), t6__usd(st), szh)
        return t6__out(num, zh, "50-day rally short: today tagged the falling 50-day line %s and closed red at %s. Short %s, stop %s. %s" % (t6__usd(m), t6__usd(c[-1]), t6__usd(c[-1]), t6__usd(st), sen))
    st = m + 0.5 * a
    zh = "反弹到下行的 50 日线：前提满足（50 日线 %s 往下走，之前跌破过），但今天%s。等它缩量反弹到 %s 附近、当天收阴收在线下再空，止损大约放在 %s（线上方半个 ATR，到时按当天最高价再调）。现价离线 %s%%。" % (
        t6__usd(m), "最高 %s 没碰到线" % t6__usd(today["high"]) if not touch else "碰到了线但没收阴", t6__usd(m), t6__usd(st), t6_r2((m - c[-1]) / c[-1] * 100))
    return t6__out(num, zh, "50-day rally short: set-up valid; wait for a quiet rally into %s that closes red below it. Stop about %s." % (t6__usd(m), t6__usd(st)))


# ---------------------------------------------------------------- 4. 熊市旗形下破
def t6_short_bear_flag(ctx):
    """急跌（旗杆：10 天内跌 ≥ 3 个 ATR）以后缩量横 10~20 天（横盘高度不到旗杆的一半，横盘均量低于旗杆均量），放量（≥ 50 日均量 1.5 倍）收盘跌破横盘下沿。
    挂单：横盘下沿下方 0.1 个 ATR；止损：横盘上沿上方 0.25 个 ATR；目标：下沿往下量一个旗杆。前提：大盘在跌（SPY 在 50 日线下）。"""
    b = ctx["bars"]; a = ctx["atr"]; t = len(b) - 1; best = None
    for n in range(20, 9, -1):                      # 先找长的
        for brk_today in (True, False):
            end = t - 1 if brk_today else t        # 横盘到昨天为止（今天可能是跌破日）
            fl = b[end - n + 1:end + 1]
            if len(fl) < n or end - n - 10 < 0:
                continue
            ftop = max(x["high"] for x in fl); fbot = min(x["low"] for x in fl)
            pole = b[end - n - 9:end - n + 1]; ptop = max(x["high"] for x in pole); pbot = pole[-1]["close"]
            drop = ptop - min(x["low"] for x in pole)
            if drop < 3 * a or (ftop - fbot) > 0.5 * drop or ftop > ptop:
                continue
            pv = t6__vol_avg(b, 10, end - n + 1); fv = t6__vol_avg(b, n, end + 1)
            if pv and fv and fv >= pv:
                continue
            best = dict(n=n, end=end, ftop=ftop, fbot=fbot, drop=drop, ptop=ptop, brk_today=brk_today); break
        if best:
            break
    weak, ic, im = t6__index_state(ctx, 50)
    if not best:
        return t6__out({"大盘在 50 日线下": weak}, "熊市旗形下破：最近认不出旗形（要先 10 天内急跌 3 个 ATR 以上，再缩量横 10~20 天、横盘高度不到跌幅一半），这只票现在用不上。" + t6__idx_text(weak, ic, im, 50),
                    "Bear-flag short: no bear flag found (needs a sharp 3-ATR drop then a quiet 10-20 day drift).")
    f = best; trig = f["fbot"] - 0.1 * a; st = f["ftop"] + 0.25 * a; tgt = f["fbot"] - f["drop"]; today = b[t]
    if tgt <= 0.3 * f["fbot"]:
        tgt = None
    v50 = t6__vol_avg(b, 50, t); loud = v50 and (today.get("volume") or 0) >= 1.5 * v50
    num = {"旗杆跌了": t6_r2(f["drop"]), "旗杆是几个 ATR": t6_r2(f["drop"] / a), "横了几天": f["n"], "横盘上沿": t6_r2(f["ftop"]), "横盘下沿": t6_r2(f["fbot"]),
           "挂单价（下沿下方 0.1 个 ATR）": t6_r2(trig), "止损（上沿上方 0.25 个 ATR）": t6_r2(st), "目标（往下量一个旗杆）": t6_r2(tgt) if tgt else "量出来低于下沿的三成，不用", "大盘在 50 日线下": weak}
    if f["brk_today"] and today["close"] < f["fbot"]:
        sz, szh, sen = t6__size(ctx, today["close"], st); num.update(sz); num["今天放量跌破"] = bool(loud)
        zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），然后横了 %d 天（%s 到 %s）。今天收盘 %s 跌破下沿%s。%s按收盘 %s 空，止损 %s，目标 %s。%s" % (
            t6__usd(f["drop"]), t6_r2(f["drop"] / a), f["n"], t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(today["close"]),
            "，而且放量" if loud else "，但量不够（要 50 日均量 1.5 倍以上），分量差一点", t6__idx_text(weak, ic, im, 50), t6__usd(today["close"]), t6__usd(st), t6__usd(tgt) if tgt else "（量出来太低，不用，改看前低）", szh)
        return t6__out(num, zh, "Bear-flag short: broke the flag low %s today. Short %s, stop %s, target %s. %s" % (t6__usd(f["fbot"]), t6__usd(today["close"]), t6__usd(st), t6__usd(tgt) if tgt else "n/a", sen))
    sz, szh, sen = t6__size(ctx, trig, st); num.update(sz)
    zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），现在横了 %d 天，横盘在 %s 到 %s。还没跌破。可以在 %s 挂空单（跌破下沿才成交），最好跌破那天放量；止损 %s，目标 %s。%s%s" % (
        t6__usd(f["drop"]), t6_r2(f["drop"] / a), f["n"], t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(trig), t6__usd(st), t6__usd(tgt) if tgt else "（量出来太低，不用，改看前低）", t6__idx_text(weak, ic, im, 50), szh)
    return t6__out(num, zh, "Bear-flag short: flag %s-%s after a %s drop. Sell-stop at %s, stop %s, target %s. %s" % (t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(f["drop"]), t6__usd(trig), t6__usd(st), t6__usd(tgt) if tgt else "n/a", sen))


# ---------------------------------------------------------------- 5. 假突破诱多后空
def t6_short_upthrust(ctx):
    """今天最高刺穿过去 40~60 天（两三个月）的箱顶，收盘又收回箱顶下方，而且收在全天低位（下面三成）。
    进场：收盘空；止损：今天最高上方 0.25 个 ATR；目标：箱子中轴、箱底。前提：熊市（这只票自己在跌：收盘在 200 日线下，或卡里的日线行情是「下跌」）。"""
    b = ctx["bars"]; a = ctx["atr"]; t = len(b) - 1; c = ctx["closes"]; K = ctx["K"]; today = b[t]
    warn = "提醒：要挑这只票自己在跌的时候做，在涨的时候做是亏的。"
    m200 = t6__sma(c, 200) if len(c) >= 200 else None; reg = K.regime(b)
    falling = (m200 is not None and c[-1] < m200) or reg == "下跌"
    rows = {}; hit = None
    for n in (40, 60):
        box = b[t - n:t]; top = max(x["high"] for x in box); bot = min(x["low"] for x in box)
        rng = today["high"] - today["low"]; lowpart = rng > 0 and today["close"] <= today["low"] + 0.3 * rng
        ok = today["high"] > top and today["close"] < top and lowpart
        rows["看 %d 天" % n] = {"箱顶": t6_r2(top), "箱底": t6_r2(bot), "今天刺穿又收回、收在低位": ok}
        if ok and hit is None:
            hit = (n, top, bot)
    num = {"箱子": rows, "今天最高": t6_r2(today["high"]), "今天收盘": t6_r2(today["close"]), "200 日线": t6_r2(m200), "卡里的日线行情": reg, "这只票自己在跌": falling}
    if not hit:
        top60 = rows["看 60 天"]["箱顶"]
        zh = "假突破诱多后空：今天没有出现（要最高价刺穿两三个月的箱顶 %s，收盘又收回箱顶下面、收在全天低位）。%s这只票现在%s。%s" % (
            t6__usd(top60), "今天最高 %s、收盘 %s。" % (t6__usd(today["high"]), t6__usd(today["close"])), "在跌（收盘在 200 日线下或日线行情是下跌）" if falling else "不是在跌，就算出现也不该做", warn)
        return t6__out(num, zh, "Upthrust short: not triggered today (needs a poke above the %s box top and a close back below near the day's low)." % t6__usd(top60))
    n, top, bot = hit; st = today["high"] + 0.25 * a; mid = (top + bot) / 2
    num.update({"用的箱子": "%d 天" % n, "进场价": t6_r2(c[-1]), "止损": t6_r2(st), "第一目标（中轴）": t6_r2(mid), "第二目标（箱底）": t6_r2(bot)})
    if not falling:
        zh = "假突破诱多后空：今天形态出现了——最高 %s 刺穿 %d 天箱顶 %s，收盘 %s 收回、收在全天低位。但这只票现在不是在跌（收盘在 200 日线 %s 上方，日线行情「%s」），照我们试的结果这时候不该做。%s" % (
            t6__usd(today["high"]), n, t6__usd(top), t6__usd(c[-1]), t6__usd(m200) if m200 else "（数据不够）", reg, warn)
        return t6__out(num, zh, "Upthrust short: the pattern printed today, but the stock is not in a downtrend, so we would not take it.")
    sz, szh, sen = t6__size(ctx, c[-1], st); num.update(sz)
    zh = "假突破诱多后空：今天最高 %s 刺穿了 %d 天的箱顶 %s，收盘 %s 又收回箱顶下面、收在全天低位。这只票自己在跌（%s）。按收盘 %s 空，止损 %s（今天最高上方 0.25 个 ATR），第一目标箱子中轴 %s，第二目标箱底 %s。%s%s工具箱里说这样工具更适合用在板块或指数 ETF 上。" % (
        t6__usd(today["high"]), n, t6__usd(top), t6__usd(c[-1]), "收盘在 200 日线 %s 下方" % t6__usd(m200) if m200 and c[-1] < m200 else "日线行情是下跌", t6__usd(c[-1]), t6__usd(st), t6__usd(mid), t6__usd(bot), szh, warn)
    return t6__out(num, zh, "Upthrust short: poked above the %d-day box top %s and closed back near the low at %s. Short %s, stop %s, targets %s / %s. Only take it when the stock itself is falling. %s" % (
        n, t6__usd(top), t6__usd(c[-1]), t6__usd(c[-1]), t6__usd(st), t6__usd(mid), t6__usd(bot), sen))


# ---------------------------------------------------------------- 6. 挑最弱的板块空
def t6_short_weakest_sector(ctx):
    """要排出过去三个月最弱的板块 ETF，得有十来只板块 ETF 的数；平台只给这一只和大盘，所以只能算这一只：
    过去 63 天涨跌、比 SPY 弱多少、有没有破位（收盘跌破之前 60 天最低）。用户在 p["sector_returns"] 给了各板块三个月涨跌（%），就顺便排一下。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1; p = ctx["p"]
    if len(c) < 64:
        return t6__out({}, "挑最弱的板块空：日线不够三个月，算不了。", "Weakest-sector short: not enough history.")
    r3 = (c[-1] / c[-64] - 1) * 100; idx = ctx.get("index") or []; rel = None
    if len(idx) >= 64:
        ir = (idx[-1]["close"] / idx[-64]["close"] - 1) * 100; rel = r3 - ir
    low60 = min(x["low"] for x in b[t - 60:t]); broke = c[-1] < low60
    weak, ic, im = t6__index_state(ctx, 200)
    num = {"这只过去三个月涨跌": "%s%%" % t6_r2(r3), "比 SPY 强弱（百分点）": t6_r2(rel), "之前 60 天最低": t6_r2(low60), "收盘跌破了（破位）": broke, "大盘在 200 日线下": weak}
    rank_txt = ""
    sr = p.get("sector_returns")
    if isinstance(sr, dict) and sr:
        try:
            sym = str(p.get("symbol") or "这只")
            allr = dict({k: float(v) for k, v in sr.items()}); allr.setdefault(sym, r3)
            order = sorted(allr.items(), key=lambda x: x[1]); pos = [k for k, _ in order].index(sym) + 1
            num["板块排名（从最弱数）"] = "%d / %d" % (pos, len(order)); num["最弱的三只"] = [(k, t6_r2(v)) for k, v in order[:3]]
            rank_txt = "按你给的各板块三个月涨跌，这只排倒数第 %d（共 %d 只），最弱的三只是 %s。" % (pos, len(order), "、".join("%s %s%%" % (k, t6_r2(v)) for k, v in order[:3]))
        except Exception:
            rank_txt = ""
    if not rank_txt:
        rank_txt = "要知道它是不是最弱的那个，得有十来只板块 ETF（比如 XLK、XLF、XLE、XLV、XLY、XLP、XLI、XLB、XLU、XLRE、XLC）过去三个月的涨跌来排，平台现在只给这一只，排不了；你可以把各板块的涨跌告诉我，或者只把这一只当参考。"
    head = "挑最弱的板块空：这只过去三个月 %s%%%s。" % (t6_r2(r3), "，比大盘%s %s 个百分点" % ("弱" if rel < 0 else "强", t6_r2(abs(rel))) if rel is not None else "（没有大盘数据，比不了强弱）")
    tail = "提醒：熊市见底的时候，最弱的板块往往反弹最猛。" + t6__idx_text(weak, ic, im, 200)
    if broke:
        st = max(low60 + 0.5 * a, c[-1] + 0.5 * a); sz, szh, sen = t6__size(ctx, c[-1], st); num.update({"进场价": t6_r2(c[-1]), "止损（跌破的那条线上方半个 ATR）": t6_r2(st)}); num.update(sz)
        zh = head + "收盘 %s 跌破了之前 60 天最低 %s，算破位。%s如果它确实是最弱的那个，按收盘 %s 空，止损 %s（重新站回跌破的那条线上方就认错）。%s%s" % (t6__usd(c[-1]), t6__usd(low60), rank_txt, t6__usd(c[-1]), t6__usd(st), szh, tail)
        return t6__out(num, zh, "Weakest-sector short: 3-month return %s%%; broke below the 60-day low %s. Short %s, stop %s. Ranking needs the other sector ETFs. %s" % (t6_r2(r3), t6__usd(low60), t6__usd(c[-1]), t6__usd(st), sen))
    zh = head + "还没破位（之前 60 天最低在 %s，现价 %s），照规矩破位才空。%s%s" % (t6__usd(low60), t6__usd(c[-1]), rank_txt, tail)
    return t6__out(num, zh, "Weakest-sector short: 3-month return %s%%; no breakdown yet (60-day low %s). Ranking needs the other sector ETFs." % (t6_r2(r3), t6__usd(low60)))


# ---------------------------------------------------------------- 7. 最后一个平台失败
def t6__bases(bars, K):
    """从这段日线的最低点往后数平台：一个摆动高点（左右各 5 根）之后回撤 ≥ 8%，至少横 25 个交易日（5 周），后来收盘又站上这个高点 = 一个平台走完。
    返回 [(平台高点位置, 高点价, 突破那天位置)] 和还没走完的那个（高点位置、高点价、回撤到的最低）。"""
    lo_i = min(range(len(bars)), key=lambda i: bars[i]["low"]); hs, _ = K.swings(bars, 5); hs = [i for i in hs if i > lo_i]
    done = []; cur = None; i = 0
    while i < len(hs):
        h = hs[i]; H = bars[h]["high"]; j = h + 1; low = H; brk = None
        while j < len(bars):
            low = min(low, bars[j]["low"])
            if bars[j]["close"] > H:
                brk = j; break
            j += 1
        if low <= 0.92 * H and brk is not None and brk - h >= 25:
            done.append((h, H, brk)); i = next((k for k, x in enumerate(hs) if x > brk), len(hs)); continue
        if brk is None:
            if low <= 0.92 * H:
                cur = (h, H, low)
            break
        i += 1
    return done, cur


def t6_short_last_base(ctx):
    """涨了很久以后的第四、五个平台，突破失败、放量跌回：最近 15 天里收盘站上过最近一个平台的高点，现在收盘又跌回高点下方，
    跌回那天量 ≥ 50 日均量 1.5 倍。进场：收盘空；止损：失败突破的最高价上方 0.25 个 ATR。前提：大盘转弱（SPY 在 50 日线下）。"""
    K = ctx["K"]; allb = ctx["daily_all"][-500:]; a = ctx["atr"]; t = len(allb) - 1; c = [x["close"] for x in allb]; d = lambda i: allb[i]["date"][:10]
    if len(allb) < 120:
        return t6__out({}, "最后一个平台失败：日线不够半年，数不了平台。", "Late-stage base failure: not enough history.")
    done, cur = t6__bases(allb, K); lo = min(x["low"] for x in allb); gain = c[-1] / lo - 1
    weak, ic, im = t6__index_state(ctx, 50)
    num = {"从这段最低点算涨了": "%s%%" % t6_r2(gain * 100), "走完的平台个数": len(done), "各平台": [{"高点日期": d(h), "高点价": t6_r2(H), "突破日期": d(k)} for h, H, k in done[-5:]]}
    if not done:
        return t6__out(num, "最后一个平台失败：从这两年的最低点往后数，还没有走完的平台（回撤 8% 以上、横 5 周以上再突破），谈不上「涨了很久以后的第四五个平台」，用不上。",
                    "Late-stage base failure: no completed bases since the low.")
    h, H, k = done[-1]; nb = len(done)
    recent = [i for i in range(max(k, t - 15), t + 1)]; fail = c[-1] < H and k >= t - 15
    v50 = t6__vol_avg(allb, 50, t); loud = v50 and (allb[t].get("volume") or 0) >= 1.5 * v50
    num.update({"最近一个平台高点": t6_r2(H), "突破那天": d(k), "现在收盘": t6_r2(c[-1]), "突破后又跌回高点下方": fail, "今天放量": bool(loud), "大盘在 50 日线下": weak})
    late = nb >= 4
    lead = "最后一个平台失败：从这段最低点 %s 算已经涨了 %s%%，数下来走完了 %d 个平台，最近一个高点 %s（%s 突破）。" % (t6__usd(lo), t6_r2(gain * 100), nb, t6__usd(H), d(k))
    if not late:
        lead += "现在才第 %d 个，还不到「第四五个」，就算突破失败，也不是这样工具说的那种顶部。" % nb
    if fail:
        hi = max(x["high"] for x in allb[k:t + 1]); st = hi + 0.25 * a; num["失败突破的最高价"] = t6_r2(hi)
        sz, szh, sen = {}, "", ""
        if late and loud:
            num.update({"进场价": t6_r2(c[-1]), "止损": t6_r2(st)}); sz, szh, sen = t6__size(ctx, c[-1], st); num.update(sz)
        zh = lead + "突破以后最高到 %s，现在收盘 %s 又跌回平台高点下方%s。%s%s" % (
            t6__usd(hi), t6__usd(c[-1]), "，今天放量" if loud else "，但今天没放量（要 50 日均量 1.5 倍以上）", t6__idx_text(weak, ic, im, 50),
            ("按收盘 %s 空，止损 %s（失败突破的最高价上方 0.25 个 ATR）。%s" % (t6__usd(c[-1]), t6__usd(st), szh)) if (late and loud) else
            ("先不空：等哪天放量收在平台高点 %s 下方再空，止损放在 %s（失败突破的最高价上方 0.25 个 ATR）。" % (t6__usd(H), t6__usd(st)) if late else ""))
        return t6__out(num, zh, "Late-stage base failure: base #%d high %s broke out on %s and price is back below at %s. %s" % (nb, t6__usd(H), d(k), t6__usd(c[-1]), ("Short %s, stop %s. %s" % (t6__usd(c[-1]), t6__usd(st), sen)) if (late and loud) else ("Wait for a high-volume close below %s; stop %s." % (t6__usd(H), t6__usd(st)) if late else "Too early in the run to call it a top.")))
    if cur:
        ch, CH, clow = cur
        zh = lead + "现在在做第 %d 个平台（高点 %s，%s，回撤到过 %s）。要等它突破 %s 以后又放量跌回下方才算%s。%s" % (
            nb + 1, t6__usd(CH), d(ch), t6__usd(clow), t6__usd(CH), "，那时已经是第 %d 个平台，够得上「涨了很久以后」" % (nb + 1) if nb + 1 >= 4 else "；不过那时才第 %d 个平台，还偏早" % (nb + 1), t6__idx_text(weak, ic, im, 50))
        return t6__out(num, zh, "Late-stage base failure: building base #%d (high %s). Wait for a breakout above it that fails on volume." % (nb + 1, t6__usd(CH)))
    zh = lead + "现价 %s 还在最近一个平台高点上方，没有失败。%s" % (t6__usd(c[-1]), t6__idx_text(weak, ic, im, 50))
    return t6__out(num, zh, "Late-stage base failure: price %s is holding above the last base high %s; no failure." % (t6__usd(c[-1]), t6__usd(H)))


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第八节「我们」那一栏）
t6_TOOLS_EXT = {
    "short_stage4":         (t6_short_stage4, "第四阶段才空", ["第四阶段", "温斯坦做空", "跌破30周线", "stage 4"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_hs_retest":      (t6_short_hs_retest, "头肩顶跌破后反抽", ["头肩顶反抽", "颈线反抽", "头肩顶做空"], "做空", "试过：只在 2008 那样持续的大熊市里赚，其余大多数年份亏"),
    "short_ma50_rally":     (t6_short_ma50_rally, "反弹到下行的 50 日线", ["反弹到50日线", "50日线做空", "下行50日线"], "做空", "试过·没试出"),
    "short_bear_flag":      (t6_short_bear_flag, "熊市旗形下破", ["熊旗", "熊市旗形", "下降旗形"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_upthrust":       (t6_short_upthrust, "假突破诱多后空", ["假突破做空", "诱多", "上冲回落", "upthrust"], "做空", "试过，次数太少，下不了结论；要挑这只票自己在跌的时候做，在涨的时候做是亏的"),
    "short_weakest_sector": (t6_short_weakest_sector, "挑最弱的板块空", ["最弱板块", "空最弱的板块", "弱势板块做空"], "做空", "试过，次数太少，下不了结论"),
    "short_last_base":      (t6_short_last_base, "最后一个平台失败", ["最后一个平台", "末期平台失败", "第四个平台失败"], "做空", "试过，次数太少，下不了结论"),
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
