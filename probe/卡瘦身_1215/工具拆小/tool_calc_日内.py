# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「日内」这一类：ix_false_break2、ix_count_pullback、ix_inside_bar、ix_double_bottom、ix_ma50_first、ix_fib382、ix_box_mid、ix_open_shakeout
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
t3_NEED_H1 = ("这样要看 1 小时线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日），我合成 1 小时线再算。现在只有日线，算不了。",
           "This tool needs hourly bars: add 5-minute data (intraday, last 60 trading days) and I will build the hourly chart. Daily data alone is not enough.")
t3_NEED_M5 = ("这样要看 5 分钟线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日）。现在只有日线，算不了。",
           "This tool needs 5-minute bars (intraday, last 60 trading days). Daily data alone is not enough.")
t3_H1_NOTE = "（1 小时线的时刻写的是那根收完的时间。）"
t3_ALL_9_2 = "我们试过的这几样小挂件（拿过去的数据试了两轮），没有一样比「到了回踩区直接成交」好：止损能放近一点，但被扫掉的次数更多，总账没有变好。"
t3_ALL_9_2_EN = "In our tests none of these hourly entry tweaks beat simply filling in the pullback zone: tighter stops, but more stop-outs, and no better overall."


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


def t3__sma_list(c, n):
    out, s = [], 0.0
    for i, v in enumerate(c):
        s += v
        if i >= n:
            s -= c[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def t3__h1(ctx):
    h = ctx.get("h1") or []
    return h if len(h) >= 30 else None


# ---------------------------------------------------------------- 1 假跌破收回、二次确认
def t3_ix_false_break2(ctx):
    nm = "假跌破收回、二次确认"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; h = h[-160:]; a1 = K.atr(h); buf = 0.1 * a1
    hs, ls = K.swings(h, 3)
    n = len(h); ev = None
    # 最近一次（只看最近 70 根，约 10 个交易日）：某根收盘跌破一个已确认的 1 小时摆动低点，3 根以内收盘收回
    for f in range(n - 1, max(3, n - 71), -1):
        refs = [i for i in ls if i + 3 < f]
        if not refs:
            continue
        L = h[refs[-1]]["low"]
        if h[f]["close"] < L and h[f - 1]["close"] >= L:
            for r in range(f + 1, min(n, f + 4)):
                if h[r]["close"] > L:
                    ev = (refs[-1], f, r, L); break
        if ev:
            break
    if not ev:
        return t3__no(nm, "最近 10 个交易日（70 根 1 小时线）里没有「收盘跌破前低、3 根以内又收回」的情况，现在用不上。等出现了再算。",
                   "No close below an hourly swing low followed by a reclaim within 3 bars in the last 70 hourly bars.")
    ri, f, r, L = ev
    FL = min(b["low"] for b in h[f:r + 1])
    after = h[r + 1:]
    if any(b["close"] < FL for b in after):
        return t3__no(nm, "%s 那次跌破前低 %s 后收回过，但后来收盘又跌破了假跌破的最低点 %s，说明是真跌破，这次用不上。" % (t3__t1(h[f]), t3__usd(L), t3__usd(FL)),
                   "The reclaim failed: price later closed below the false-break low %s." % t3__usd(FL),
                   {"前低": t3_r2(L), "假跌破最低点": t3_r2(FL), "跌破那根": t3__t1(h[f])})
    # 中间高点：收回以后到回踩低点之前的最高价
    seg = h[r:]
    trig = None; mh = None; pl = None; ti = None
    for k in range(1, len(seg)):
        prev_hi = max(b["high"] for b in seg[:k])
        hi_i = max(range(k), key=lambda i: seg[i]["high"])
        pull = [b["low"] for b in seg[hi_i + 1:k + 1]]
        if pull and min(pull) > FL and seg[k]["close"] > prev_hi and hi_i < k - 1:
            trig, mh, pl, ti = seg[k]["close"], prev_hi, min(seg[i]["low"] for i in range(hi_i + 1, k)), r + k
            break
    if mh is None:
        mh = max(b["high"] for b in seg)
        hi_i = max(range(len(seg)), key=lambda i: seg[i]["high"])
        pl = min((b["low"] for b in seg[hi_i + 1:]), default=None)
    st = FL - buf
    num = {"前低": t3_r2(L), "跌破那根": t3__t1(h[f]), "收回那根": t3__t1(h[r]), "假跌破最低点": t3_r2(FL), "中间高点（进场触发价）": t3_r2(mh),
           "回踩低点": t3_r2(pl), "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((mh - st) / mh * 100), "1 小时 ATR": t3_r2(a1)}
    num2, szh, sen = t3__size(ctx, mh, st); num.update(num2)
    if trig is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点 %s。" % (t3__t1(h[ti]), t3__usd(trig), t3__usd(mh))
        if ti < n - 1:
            state += "（是 %d 根以前的事，现价 %s，追进去止损就远了，按触发价算的风险会偏小。）" % (n - 1 - ti, t3__usd(h[-1]["close"]))
    elif pl is None:
        state = "收回以后还没出现回踩。规矩是等它回踩、不再破 %s，再收盘站上中间高点 %s 才进。" % (t3__usd(FL), t3__usd(mh))
    else:
        state = "已经回踩到 %s，没破假跌破的最低点 %s。等哪根 1 小时线收盘站上中间高点 %s 就进。" % (t3__usd(pl), t3__usd(FL), t3__usd(mh))
    zh = "%s：%s 那根 1 小时线收盘跌破前低 %s，%s 那根收回，假跌破的最低点是 %s。%s止损放在假跌破最低点下面一点，%s（离触发价 %s）。%s %s" % (
        nm + t3_H1_NOTE, t3__t1(h[f]), t3__usd(L), t3__t1(h[r]), t3__usd(FL), state, t3__usd(st), num["止损离触发价"], szh, t3_ALL_9_2)
    en = "False break with confirmation: broke %s, reclaimed; false-break low %s; trigger is an hourly close above %s; stop %s. %s %s" % (t3__usd(L), t3__usd(FL), t3__usd(mh), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 2 盘涨时数第几次回踩
def t3_ix_count_pullback(ctx):
    nm = "盘涨时数第几次回踩"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; h = h[-200:]; a1 = K.atr(h); buf = 0.1 * a1
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return t3__no(nm, "最近的 1 小时线里摆动低点太少，数不出回踩。", "Too few hourly swing lows to count pullbacks.")
    # 从最后一次「低点比前一个低」之后算起：起涨点 = 那个更低的低点
    start = 0
    for k in range(1, len(ls)):
        if h[ls[k]]["low"] <= h[ls[k - 1]]["low"]:
            start = k
    lows = ls[start:]
    s0 = lows[0]
    if any(b["close"] < h[s0]["low"] for b in h[s0 + 1:]):
        return t3__no(nm, "1 小时线上刚跌破了起涨点，现在不是「一推一回慢慢涨」的样子，用不上。", "Price closed below the start of the hourly up-leg: not a stair-step uptrend now.")
    cnt = len(lows) - 1                      # 起涨点之后，每个更高的低点算一次回踩
    lastlow = lows[-1]
    # 现在是不是又在回踩里：最后一个摆动高点之后价格低于它
    lasthi = [i for i in hs if i > lastlow]
    in_pull = bool(lasthi) and h[-1]["close"] < h[lasthi[-1]]["high"]
    reg = K.regime(ctx["bars"])
    cur_low = min(b["low"] for b in h[lasthi[-1]:]) if in_pull else h[lastlow]["low"]
    nxt = cnt + 1 if in_pull else cnt
    st_tight = cur_low - buf; st_wide = h[s0]["low"] - buf
    trig = h[lasthi[-1]]["high"] if in_pull else None
    num = {"起涨点": t3_r2(h[s0]["low"]), "起涨那根": t3__t1(h[s0]), "已经走完的回踩次数": cnt, "现在在不在回踩里": in_pull,
           "这次算第几次": nxt if in_pull else None, "本次回踩低点（到现在为止）": t3_r2(cur_low) if in_pull else None,
           "止损·放本次回踩低点下": t3_r2(st_tight) if in_pull else None, "止损·放起涨点下": t3_r2(st_wide), "日线行情": reg, "1 小时 ATR": t3_r2(a1)}
    if in_pull:
        e = h[-1]["close"]
        num["按现价进·止损放本次低点下的距离"] = "%s%%" % t3_r2((e - st_tight) / e * 100)
        num["按现价进·止损放起涨点下的距离"] = "%s%%" % t3_r2((e - st_wide) / e * 100)
        num2, szh, sen = t3__size(ctx, e, st_tight); num.update(num2)
        if nxt <= 3:
            state = "现在是第 %d 次回踩，在规矩说的前三次以内。等这次回踩止跌（1 小时线收盘重新往上）再进；止损放本次回踩低点下面 %s（近，但最容易被扫），或者放起涨点下面 %s（远，安全一些）。上一个高点在 %s。" % (
                nxt, t3__usd(st_tight), t3__usd(st_wide), t3__usd(trig))
        else:
            state = "现在已经是第 %d 次回踩，超过了规矩说的前三次，照这个办法不再进。（「第四次上推往往最大」我们试的时候没看到：四次里第四次最大的占两成多，随便挑一次也有 25%%。）" % nxt
    else:
        szh = ""
        state = "现在不在回踩里（价格在最近的高点附近往上走）。到现在走完了 %d 次回踩；等下一次回踩出现，那就是第 %d 次%s。" % (cnt, cnt + 1, "" if cnt + 1 <= 3 else "，已经超过前三次，照规矩不再进")
    if reg != "上涨":
        state += "另外，日线现在是「%s」，不是规矩要的慢涨，这样工具用得要小心。" % reg
    zh = "%s：1 小时线上这一段从 %s（%s 那根）起涨。%s%s %s" % (nm + t3_H1_NOTE, t3__usd(h[s0]["low"]), t3__t1(h[s0]), state, szh, t3_ALL_9_2)
    en = "Counting pullbacks: the hourly leg started at %s; %d pullbacks completed; %s %s" % (t3__usd(h[s0]["low"]), cnt, "currently in pullback #%d." % nxt if in_pull else "not in a pullback now.", t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 3 窄幅孕线突破
def t3__support_near(ctx):
    """日线上离现价最近的下方支撑：最近 120 天的摆动低点、20 日线、50 日线里，在现价下方 1 个日线 ATR 以内的那条。"""
    K = ctx["K"]; bars = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; last = c[-1]
    cand = []
    hs, ls = K.swings(bars[-120:], 3)
    for i in ls:
        cand.append(("日线前低", bars[-120:][i]["low"]))
    for n in (20, 50):
        if len(c) >= n:
            cand.append(("%d 日线" % n, sum(c[-n:]) / n))
    below = [(k, v) for k, v in cand if v <= last * 1.002 and last - v <= a]
    return max(below, key=lambda x: x[1]) if below else None


def t3_ix_inside_bar(ctx):
    nm = "窄幅孕线突破"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    m = None
    for mi in (len(h) - 3, len(h) - 2):
        kids = h[mi + 1:]
        if all(b["high"] <= h[mi]["high"] and b["low"] >= h[mi]["low"] for b in kids):
            m = mi; break
    sup = t3__support_near(ctx)
    supzh = ("在日线支撑附近（%s %s）" % (sup[0], t3__usd(sup[1]))) if sup else "不在日线支撑附近（现价下方 1 个日线 ATR 以内没有前低或 20、50 日线）"
    if m is None:
        return t3__no(nm, "最近一两根 1 小时线没有缩在前一根里面，现在没有孕线，用不上。另外价格现在%s。" % supzh,
                   "No inside bar on the last one or two hourly bars.", {"日线支撑": {"哪条": sup[0], "价": t3_r2(sup[1])} if sup else None})
    mb = h[m]; rng = mb["high"] - mb["low"]
    st = mb["low"] - buf; trig = mb["high"]
    num = {"母线": t3__t1(mb), "母线高点（进场触发价）": t3_r2(trig), "母线低点": t3_r2(mb["low"]), "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((trig - st) / trig * 100),
           "母线幅度是几个 1 小时 ATR": t3_r2(rng / a1) if a1 else None, "缩在里面的根数": len(h) - 1 - m,
           "日线支撑": {"哪条": sup[0], "价": t3_r2(sup[1])} if sup else None}
    num2, szh, sen = t3__size(ctx, trig, st); num.update(num2)
    narrow = rng <= 1.2 * a1
    zh = "%s：%s 收完的那根 1 小时线（高 %s、低 %s）后面 %d 根都缩在它里面。规矩是突破它的高点 %s 进，止损放它的低点下面 %s（离触发价 %s）。%s母线幅度是 %s 个 1 小时 ATR，%s。价格现在%s%s。%s %s" % (
        nm, t3__t1(mb), t3__usd(mb["high"]), t3__usd(mb["low"]), len(h) - 1 - m, t3__usd(trig), t3__usd(st), num["止损离触发价"],
        "", t3_r2(rng / a1) if a1 else "-", "算窄" if narrow else "偏宽，不算典型的窄幅孕线", supzh,
        "" if sup else "，工具箱说要先回踩到支撑再用，现在不满足", szh, "我们试过：止损约 2%，胜率三到四成，被止损的七八成后来又涨回去了。" + t3_ALL_9_2)
    en = "Inside bar: mother bar %s high %s low %s; buy above %s, stop %s. %s %s" % (t3__t1(mb), t3__usd(mb["high"]), t3__usd(mb["low"]), t3__usd(trig), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 4 小双底破中间高点
def t3_ix_double_bottom(ctx):
    nm = "小双底破中间高点"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; h = h[-120:]; a1 = K.atr(h); buf = 0.1 * a1
    tol = float(ctx["p"].get("tol_atr", 0.5))
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return t3__no(nm, "最近 120 根 1 小时线里摆动低点不到两个，认不出双底。", "Fewer than two hourly swing lows.")
    i1, i2 = ls[-2], ls[-1]
    l1, l2 = h[i1]["low"], h[i2]["low"]
    lo = min(l1, l2)
    if abs(l1 - l2) > tol * a1:
        return t3__no(nm, "最近两个 1 小时低点 %s 和 %s 差了 %s 个 1 小时 ATR，超过「差不多」的 %s 个，不算双底，用不上。" % (t3__usd(l1), t3__usd(l2), t3_r2(abs(l1 - l2) / a1), tol),
                   "The last two hourly lows differ by more than %s hourly ATR: not a double bottom." % tol, {"低点一": t3_r2(l1), "低点二": t3_r2(l2)})
    mid = max(b["high"] for b in h[i1:i2 + 1])
    after = h[i2 + 1:]
    if any(b["close"] < lo for b in after):
        return t3__no(nm, "两个低点后来被收盘跌破了，双底失败，用不上。", "The double bottom failed: price closed below both lows.")
    hit = next((k for k, b in enumerate(after) if b["close"] > mid), None)
    st = lo - buf
    num = {"低点一": t3_r2(l1), "低点一那根": t3__t1(h[i1]), "低点二": t3_r2(l2), "低点二那根": t3__t1(h[i2]), "中间高点（进场触发价）": t3_r2(mid),
           "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((mid - st) / mid * 100), "算差不多的宽度": "%s 个 1 小时 ATR" % tol}
    num2, szh, sen = t3__size(ctx, mid, st); num.update(num2)
    sup = t3__support_near(ctx)
    if hit is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点。" % (t3__t1(after[hit]), t3__usd(after[hit]["close"]))
    else:
        state = "还没触发：等哪根 1 小时线收盘站上中间高点 %s 再进（现价 %s）。" % (t3__usd(mid), t3__usd(h[-1]["close"]))
    zh = "%s：1 小时线上两个低点 %s（%s 那根）和 %s（%s 那根）差不多，中间的高点是 %s。%s止损放两个低点下面 %s（离触发价 %s）。%s%s %s" % (
        nm, t3__usd(l1), t3__t1(h[i1]), t3__usd(l2), t3__t1(h[i2]), t3__usd(mid), state, t3__usd(st), num["止损离触发价"],
        "" if sup else "注意：价格现在不在日线支撑附近，工具箱说这类挂件要在回踩区里用。", szh, "我们试过：止损反而更远（5%~8%），总账没变好。" + t3_ALL_9_2)
    en = "Small double bottom: lows %s and %s, trigger close above %s, stop %s. %s %s" % (t3__usd(l1), t3__usd(l2), t3__usd(mid), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 5 1 小时 50 均线首次回踩
def t3_ix_ma50_first(ctx):
    nm = "1 小时 50 均线首次回踩"
    h = t3__h1(ctx)
    if not h or len(h) < 70:
        return t3__no(nm, *t3_NEED_H1) if not h else t3__no(nm, "1 小时线不到 70 根，算不了 50 均线。", "Need at least 70 hourly bars.")
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    c = [b["close"] for b in h]; ma = t3__sma_list(c, 50); n = len(h)
    up = ma[-1] > ma[-11]
    # 最后一次收盘在均线下面的那根之后，第一次碰到均线
    below = [i for i in range(50, n) if c[i] < ma[i]]
    s = below[-1] + 1 if below else 50
    touch = next((i for i in range(s + 1, n) if h[i]["low"] <= ma[i]), None)
    num = {"1 小时 50 均线（现在）": t3_r2(ma[-1]), "均线向上": up, "收盘站上均线以来的根数": n - s, "现价": t3_r2(c[-1])}
    if below and below[-1] == n - 1:
        return t3__no(nm, "最后一根 1 小时线收在 50 均线（%s）下面，不是「在均线上方第一次回踩」，用不上。" % t3__usd(ma[-1]), "Last hourly close is below the 50-hour average.", num)
    if not up:
        return t3__no(nm, "1 小时 50 均线（%s）现在不是向上的（比 10 根以前低），规矩要均线向上，用不上。" % t3__usd(ma[-1]), "The 50-hour average is not rising.", num)
    if touch is None:
        zh = "%s：1 小时 50 均线现在在 %s、向上，价格站上它 %d 根了，还没回踩碰过。等第一次回踩碰到均线、再出一根收在高位的阳线就进；止损放那次回踩的低点下面。现价离均线 %s%%。%s" % (
            nm, t3__usd(ma[-1]), n - s, t3_r2((c[-1] - ma[-1]) / c[-1] * 100), t3_ALL_9_2)
        return {"算出来的": num, "中文": zh, "English": "50-hour average at %s and rising; waiting for the first touch. %s" % (t3__usd(ma[-1]), t3_ALL_9_2_EN)}
    sig = None
    for i in range(touch, n):
        b = h[i]; rg = b["high"] - b["low"]
        if b["close"] > b["open"] and rg > 0 and (b["close"] - b["low"]) / rg >= 2 / 3.0 and b["close"] >= ma[i]:
            sig = i; break
    low = min(b["low"] for b in h[touch:(sig if sig is not None else n - 1) + 1]); st = low - buf
    num.update({"第一次碰均线那根": t3__t1(h[touch]), "碰的时候均线在": t3_r2(ma[touch]), "回踩低点": t3_r2(low), "止损": t3_r2(st)})
    if sig is not None:
        e = h[sig]["close"]; num.update({"信号那根": t3__t1(h[sig]), "进场价（信号那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        state = "%s 那根第一次碰到均线（当时 %s），%s 那根是收在高位的阳线，收盘 %s，按规矩那时进；止损放回踩低点下面 %s（离进场 %s）。%s" % (
            t3__t1(h[touch]), t3__usd(ma[touch]), t3__t1(h[sig]), t3__usd(e), t3__usd(st), num["止损距离"],
            "" if sig == n - 1 else "这是 %d 根以前的信号，现价 %s。" % (n - 1 - sig, t3__usd(c[-1])))
    else:
        szh = ""
        state = "%s 那根第一次碰到均线（当时 %s），还没出现收在高位的阳线（收盘在这根的上面三分之一、而且收红）。等它出来就按那根收盘进，止损放回踩低点下面 %s。" % (
            t3__t1(h[touch]), t3__usd(ma[touch]), t3__usd(st))
    zh = "%s：1 小时 50 均线现在在 %s、向上。%s%s 我们试过：止损 1.9%%~2.9%%，胜率两成半到四成，被止损的七到八成半后来又涨回去了。%s" % (nm, t3__usd(ma[-1]), state, szh, t3_ALL_9_2)
    return {"算出来的": num, "中文": zh, "English": "First pullback to the rising 50-hour average (now %s). %s" % (t3__usd(ma[-1]), t3_ALL_9_2_EN)}


# ---------------------------------------------------------------- 6 回踩深浅 0.382
def t3__fib_on(bars, look=60):
    if len(bars) < look + 20:
        return None
    seg = bars[-look:]
    hi_i = max(range(len(seg)), key=lambda i: seg[i]["high"]); H = seg[hi_i]["high"]
    base = len(bars) - look + hi_i
    pre = bars[max(0, base - 120):base + 1]
    lo_i = min(range(len(pre)), key=lambda i: pre[i]["low"]); Lw = pre[lo_i]["low"]
    after = bars[base + 1:]
    pl = min((b["low"] for b in after), default=None)
    return dict(H=H, L=Lw, H日=t3__t1(bars[base]), L日=t3__t1(pre[lo_i]), PL=pl, after=len(after))


def t3_ix_fib382(ctx):
    nm = "用回踩深浅决定拿不拿（0.382）"
    f = t3__fib_on(ctx["bars"])
    if not f or f["H"] <= f["L"]:
        return t3__no(nm, "日线不够，或者最近找不到一段上涨，算不了。", "Not enough data or no up-leg found.")
    H, L = f["H"], f["L"]; up = H - L
    lv = {"0.382": H - 0.382 * up, "0.5（相邻档）": H - 0.5 * up, "0.618（相邻档）": H - 0.618 * up}
    num = {"这段起点（低）": t3_r2(L), "起点那天": f["L日"], "这段高点": t3_r2(H), "高点那天": f["H日"], "涨了": "%s%%" % t3_r2(up / L * 100),
           "回踩到这些价位": {k: t3_r2(v) for k, v in lv.items()}}
    if f["after"] == 0 or f["PL"] is None:
        state = "最高点就是最后一根日线，还没回踩。回踩时看这三个价：0.382 是 %s，0.5 是 %s，0.618 是 %s。" % (t3__usd(lv["0.382"]), t3__usd(lv["0.5（相邻档）"]), t3__usd(lv["0.618（相邻档）"]))
    else:
        d = (H - f["PL"]) / up
        num.update({"这次回踩最低到": t3_r2(f["PL"]), "回踩了这段涨幅的": "%s%%" % t3_r2(d * 100)})
        if d <= 0.382:
            state = "高点之后最低回到 %s，回踩了这段涨幅的 %s%%，没破 0.382（%s），照这个办法算强势回踩，拿着。哪天收盘跌破 %s 再说。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.382"]), t3__usd(lv["0.382"]))
        elif d <= 0.5:
            state = "高点之后最低回到 %s，回踩了 %s%%，破了 0.382（%s）但没到 0.5（%s）。照这个办法已经不算强势回踩，要不要拿着看你的止损。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.382"]), t3__usd(lv["0.5（相邻档）"]))
        else:
            state = "高点之后最低回到 %s，回踩了 %s%%，超过一半（0.5 在 %s，0.618 在 %s）。照这个办法这段强势已经不成立了。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.5（相邻档）"]), t3__usd(lv["0.618（相邻档）"]))
    extra = ""
    h = t3__h1(ctx)
    if h:
        g = t3__fib_on(h, 60)
        if g and g["H"] > g["L"] and g["PL"] is not None:
            dd = (g["H"] - g["PL"]) / (g["H"] - g["L"])
            num["1 小时线上这一段"] = {"低": t3_r2(g["L"]), "高": t3_r2(g["H"]), "回踩了": "%s%%" % t3_r2(dd * 100), "0.382 在": t3_r2(g["H"] - 0.382 * (g["H"] - g["L"]))}
            extra = "1 小时线上最近一小段（%s → %s）回踩了 %s%%。" % (t3__usd(g["L"]), t3__usd(g["H"]), t3_r2(dd * 100))
    zh = "%s：日线上这一段从 %s（%s）涨到 %s（%s），涨了 %s%%。%s%s这样工具我们没试过，是行业里的经验说法（强势行情回踩一般只到 0.382）。" % (
        nm, t3__usd(L), f["L日"], t3__usd(H), f["H日"], t3_r2(up / L * 100), state, extra)
    return {"算出来的": num, "中文": zh, "English": "Pullback depth: leg %s -> %s; 0.382 level %s. Not tested by us." % (t3__usd(L), t3__usd(H), t3__usd(lv["0.382"]))}


# ---------------------------------------------------------------- 7 先踩一下中轴再走
def t3_ix_box_mid(ctx):
    nm = "先踩一下中轴再走"
    bars = ctx["bars"]; a = ctx["atr"]; W = int(ctx["p"].get("box_days", 40)); n = len(bars)
    b0 = None
    for t in range(n - 1, max(W, n - 41), -1):
        top = max(x["high"] for x in bars[t - W:t])
        if bars[t]["close"] > top and bars[t - 1]["close"] <= top:
            b0 = t; break
    if b0 is None:
        return t3__no(nm, "最近 40 个交易日里没有收盘突破前 %d 天箱体的情况，找不到「前一个箱体」，用不上。" % W, "No breakout from a %d-day box in the last 40 days." % W)
    box = bars[b0 - W:b0]; T = max(x["high"] for x in box); B = min(x["low"] for x in box); M = (T + B) / 2
    after = bars[b0 + 1:]
    num = {"突破那天": bars[b0]["date"][:10], "箱顶": t3_r2(T), "箱底": t3_r2(B), "中轴": t3_r2(M), "箱子高度是几个日线 ATR": t3_r2((T - B) / a), "现价": t3_r2(ctx["last"]), "箱体看了几天": W}
    if any(x["close"] < B for x in after):
        return t3__no(nm, "%s 突破了箱顶 %s，后来收盘又跌回箱底 %s 下面，突破失败，用不上。" % (bars[b0]["date"][:10], t3__usd(T), t3__usd(B)), "Breakout failed back below the box low.", num)
    ti = next((k for k, x in enumerate(after) if x["low"] <= M), None)
    if ti is None:
        zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。到现在还没回踩到中轴（现价 %s，离中轴 %s%%）。规矩是等回踩到中轴、再站回去才进，止损放中轴下面。这样工具我们没试过。" % (
            nm, bars[b0]["date"][:10], W, t3__usd(T), t3__usd(B), t3__usd(M), t3__usd(ctx["last"]), t3_r2((ctx["last"] - M) / ctx["last"] * 100))
        return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; waiting for a pullback to the mid. Not tested by us." % (bars[b0]["date"][:10], t3__usd(M))}
    tday = after[ti]; low = min(x["low"] for x in after[ti:]); st = min(low, M) - 0.5 * a
    num.update({"碰到中轴那天": tday["date"][:10], "回踩最低": t3_r2(low), "止损（中轴或回踩低点下 0.5 个日线 ATR）": t3_r2(st)})
    # 站回去：日线收盘在中轴上方（有 1 小时线就看 1 小时线收盘）
    back = None; how = "日线收盘"
    h = t3__h1(ctx)
    if h:
        hh = [x for x in h if x["date"][:10] >= tday["date"][:10]]
        k = next((i for i, x in enumerate(hh) if x["low"] <= M), None)
        if k is not None:
            j = next((i for i in range(k, len(hh)) if hh[i]["close"] > M and hh[i]["low"] > M - 0.5 * a), None)
            if j is not None:
                back = (t3__t1(hh[j]), hh[j]["close"]); how = "1 小时线收盘"
    if back is None and not h:
        j = next((i for i in range(ti, len(after)) if after[i]["close"] > M), None)
        if j is not None:
            back = (after[j]["date"][:10], after[j]["close"])
    if back:
        e = back[1]; num.update({"站回去那根": back[0], "怎么认的": how, "进场价（那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        state = "%s 回踩碰到了中轴，%s %s 收在中轴上方（%s），按规矩那时进；止损放 %s（离进场 %s）。%s" % (tday["date"][:10], back[0], how, t3__usd(e), t3__usd(st), num["止损距离"], szh)
    else:
        state = "%s 回踩碰到了中轴，还没有站回去。等%s收在中轴 %s 上方再进，止损放 %s。" % (tday["date"][:10], "1 小时线" if h else "日线", t3__usd(M), t3__usd(st))
    zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。%s这样工具我们没试过。" % (nm, bars[b0]["date"][:10], W, t3__usd(T), t3__usd(B), t3__usd(M), state)
    return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; stop %s. Not tested by us." % (bars[b0]["date"][:10], t3__usd(M), t3__usd(st))}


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


def t3_ix_open_shakeout(ctx):
    nm = "开盘 30 分钟洗盘反转、锚定均价收回"
    s, err = t3__last_session(ctx, nm)
    if err:
        return err
    d, bs = s; a1 = ctx["K"].atr(ctx["h1"][-100:]) if ctx.get("h1") else ctx["atr"] / 3
    orb = bs[:6]; oh, ol = max(b["high"] for b in orb), min(b["low"] for b in orb)
    rest = bs[6:]
    # 洗盘反转：开盘区间之后先跌破区间低点，再有一根 5 分钟收盘回到区间低点上方
    brk = next((i for i, b in enumerate(rest) if b["low"] < ol), None)
    rev = None
    if brk is not None:
        rev = next((i for i in range(brk, len(rest)) if rest[i]["close"] > ol), None)
    # 当天均价（从开盘起按成交量加权）
    pv = v = 0.0; vw = []
    for b in bs:
        tp = (b["high"] + b["low"] + b["close"]) / 3; pv += tp * b["volume"]; v += b["volume"]; vw.append(pv / v if v else tp)
    reclaim = None
    for i in range(7, len(bs)):
        if bs[i]["close"] > vw[i] and any(bs[k]["close"] < vw[k] for k in range(6, i)):
            reclaim = i; break
    num = {"日期": d, "开盘 30 分钟高点": t3_r2(oh), "开盘 30 分钟低点": t3_r2(ol), "收盘时的当天均价": t3_r2(vw[-1]), "当天收盘": t3_r2(bs[-1]["close"])}
    parts = []
    if rev is not None:
        sl = min(b["low"] for b in rest[brk:rev + 1]); e = rest[rev]["close"]; st = sl - 0.1 * a1
        num.update({"洗盘·跌破区间低点那根": rest[brk]["date"][:16], "洗盘·收回那根": rest[rev]["date"][:16], "洗盘·进场价": t3_r2(e), "洗盘·止损": t3_r2(st)})
        parts.append("开盘区间之后先跌破低点 %s（%s），%s 那根 5 分钟收盘收回到 %s，洗盘反转的进场价就是 %s，止损放洗下去的最低点下面 %s。" % (
            t3__usd(ol), rest[brk]["date"][11:16] or rest[brk]["date"], rest[rev]["date"][11:16] or rest[rev]["date"], t3__usd(e), t3__usd(e), t3__usd(st)))
    elif brk is not None:
        parts.append("开盘区间之后跌破了低点 %s，但一直没收回来，没有出现洗盘反转。" % t3__usd(ol))
    else:
        parts.append("开盘区间之后没跌破低点 %s，没有洗盘。" % t3__usd(ol))
    if reclaim is not None:
        num.update({"均价收回那根": bs[reclaim]["date"][:16], "收回时均价": t3_r2(vw[reclaim])})
        parts.append("跌到当天均价下面以后，%s 那根收盘重新站上均价（当时 %s）。" % (bs[reclaim]["date"][11:16] or bs[reclaim]["date"], t3__usd(vw[reclaim])))
    else:
        parts.append("没有出现「跌到当天均价下面再收回」。")
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s。%s这是行业里的日内说法，我们没试过；我们试过的几样日内打法扣掉成本都是亏的，盯盘也照样用日线和 4 小时定方向、1 小时找进场。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, t3__usd(oh), t3__usd(ol), "".join(parts))
    return {"算出来的": num, "中文": zh, "English": "Opening 30-minute shakeout / VWAP reclaim for %s: range %s-%s. Not tested by us; our tested intraday methods lost money after costs." % (d, t3__usd(ol), t3__usd(oh))}


# ---------------------------------------------------------------- 9 小周期确认


# ---------------------------------------------------------------- 10 开盘区间突破


# ---------------------------------------------------------------- 清单
t3_TOOLS_EXT = {
    "ix_false_break2": (t3_ix_false_break2, "假跌破收回、二次确认", ["假跌破二次确认", "假跌破收回二次确认", "小周期假跌破"], "小周期挂件",
                        "试过·没试出：止损反而更远（3.8%~5.2%），总账没变好"),
    "ix_count_pullback": (t3_ix_count_pullback, "盘涨时数第几次回踩", ["数回踩", "第几次回踩", "第三次回踩"], "小周期挂件",
                          "试过·没试出：止损放本次回踩低点时最近（1.2%~2.2%）但被扫得最多；「第四次上推往往最大」没看到"),
    "ix_inside_bar": (t3_ix_inside_bar, "窄幅孕线突破", ["孕线", "孕线突破", "inside bar"], "小周期挂件",
                      "试过·没试出：止损约 2%，胜率三到四成，被止损的七八成是冤枉单"),
    "ix_double_bottom": (t3_ix_double_bottom, "小双底破中间高点", ["小双底", "小时线双底"], "小周期挂件",
                         "试过·没试出：止损反而更远（5%~8%），总账没变好"),
    "ix_ma50_first": (t3_ix_ma50_first, "1 小时 50 均线首次回踩", ["小时50均线", "1小时50均线", "50均线首次回踩"], "小周期挂件",
                      "试过·没试出：止损 1.9%~2.9%，胜率两成半到四成，冤枉单七到八成半"),
    "ix_fib382": (t3_ix_fib382, "用回踩深浅决定拿不拿（0.382）", ["0.382", "回踩深浅", "斐波那契回撤"], "小周期挂件", "没试过"),
    "ix_box_mid": (t3_ix_box_mid, "先踩一下中轴再走", ["踩中轴", "回踩中轴", "箱体中轴"], "小周期挂件", "没试过"),
    "ix_open_shakeout": (t3_ix_open_shakeout, "开盘 30 分钟洗盘反转、锚定均价收回", ["开盘30分钟洗盘", "洗盘反转", "锚定均价", "VWAP收回"], "小周期挂件",
                         "没试过（我们试过的几样日内打法扣掉成本都是亏的）"),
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
