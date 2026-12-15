# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）·只含「形态」这一类：pat_box、pat_cup、pat_bottom、pat_upthrust、pat_top、pat_wedge、pat_flag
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
def t5_r2(x):
    return None if x is None else round(float(x), 2)


def t5__usd(x):
    return "${:,.2f}".format(x)


def t5__vavg(b, n, end):
    """end 那根之前 n 根的均量（不含 end）。"""
    seg = b[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def t5__size(ctx, entry, stop, frac=1.0):
    """按「一笔最多亏本金的 x%」从进场价和止损算股数。frac：这一笔只买计划的几成（先进一半时传 0.5）。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp
    if d <= 0:
        return {}, ""
    n = int(float(cap) * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    first = int(n2 * frac)
    num = {"本金": cap, "一笔最多亏": t5_r2(cap * rp / 100.0), "每股风险": t5_r2(d), "整笔股数": n2, "这一笔先买": first, "整笔占本金": "%s%%" % t5_r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）：每股风险 %s，整笔 %s 股（约占本金 %s%%）" % (t5__usd(cap), rp, t5__usd(cap * rp / 100.0), t5__usd(d), n2, t5_r2(n2 * entry / cap * 100))
    zh += "，这一笔先买 %s 股。" % first if frac < 1 else "。"
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh


def t5__swings(b, n):
    """左右各 n 根确认过的摆动高低点（最后 n 根还没确认的不算——那几根以后的数下单时还不知道）。"""
    hs, ls = [], []
    for i in range(n, len(b) - n):
        win = b[i - n:i + n + 1]
        if b[i]["high"] == max(x["high"] for x in win) and all(x["high"] < b[i]["high"] for x in b[i - n:i]):
            hs.append(i)
        if b[i]["low"] == min(x["low"] for x in win) and all(x["low"] > b[i]["low"] for x in b[i - n:i]):
            ls.append(i)
    return hs, ls


def t5__line(i1, v1, i2, v2, i):
    return v1 + (v2 - v1) * (i - i1) / float(i2 - i1) if i2 != i1 else v1


def t5__fit(pts):
    """最小二乘直线：pts = [(i, v)]，返回 (斜率, 截距)。"""
    n = float(len(pts)); sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts); sxy = sum(p[0] * p[1] for p in pts); den = n * sxx - sx * sx
    if den == 0:
        return 0.0, sy / n
    k = (n * sxy - sx * sy) / den
    return k, (sy - k * sx) / n


def t5__date(b, i):
    return b[i]["date"][:10]


def t5__out(num, zh, en):
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 1. 箱体 / 平台突破
def t5__find_box(b, a, n_list):
    """在最后一根之前（不含今天）找像样的箱子：箱高 2~6 个 ATR，上沿、下沿附近（0.25 ATR 内）各碰过至少 2 次（连着几根碰算一次）。
    返回最长的那个：(看几天, 箱顶, 箱底, 上沿碰几次, 下沿碰几次)；没有返回 None。"""
    best = None
    for n in n_list:
        if len(b) < n + 2:
            continue
        seg = b[-n - 1:-1]; top = max(x["high"] for x in seg); bot = min(x["low"] for x in seg); h = top - bot
        if not (2 * a <= h <= 6 * a):
            continue
        def touches(cond):
            c = 0; prev = False
            for x in seg:
                now = cond(x)
                if now and not prev:
                    c += 1
                prev = now
            return c
        nt = touches(lambda x: x["high"] >= top - 0.25 * a); nb = touches(lambda x: x["low"] <= bot + 0.25 * a)
        if nt >= 2 and nb >= 2:
            best = (n, top, bot, nt, nb)
    return best


def t5_pat_box(ctx):
    """箱体 / 平台突破。认法和成立 / 失败照形态库第 7 行：上下各碰 2 次、箱高 2~6 ATR；放量（50 日均量 1.4 倍）收盘突破上沿 0.3 ATR 才算成立；
    突破后 3 天内收盘跌回上沿下方算失败。计划照形态库「认出来以后怎么做」第 7 行：突破收盘先进一半，回踩上沿收阳补另一半；止损在上沿下方 1~1.5 ATR；目标 = 箱高往上量（最弱的一种目标）。
    也看最近 5 天里有没有已经突破过的箱子（那时候的买点是回踩上沿）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; p = ctx["p"]
    nl = [int(p["box_days"])] if p.get("box_days") else [20, 30, 40, 60]
    # 先看最近 5 天有没有突破（箱子用突破那天之前的数）
    hit = None
    for back in range(0, 5):
        sub = b[:len(b) - back]
        if len(sub) < 70:
            break
        bx = t5__find_box(sub, ctx["K"].atr(sub[:-1], 14), nl)
        if not bx:
            continue
        t = sub[-1]; n, top, bot, nt, nb = bx; aa = ctx["K"].atr(sub[:-1], 14); v50 = t5__vavg(sub, 50, len(sub) - 1)
        if t["close"] > top + 0.3 * aa and v50 > 0 and t["volume"] >= 1.4 * v50:
            hit = (back, bx, t, t["volume"] / v50, aa)
            break
    bx = t5__find_box(b, a, nl)
    if hit:
        back, (n, top, bot, nt, nb), t, vx, aa = hit
        after = b[len(b) - back:] if back else []
        fail = any(x["close"] < top for x in after[:3])
        h = top - bot; st1, st15 = top - 1.0 * a, top - 1.5 * a; tgt = top + h; e1 = t["close"]
        num, szh = t5__size(ctx, e1, st1, 0.5)
        state = "今天" if back == 0 else "%d 个交易日前（%s）" % (back, t["date"][:10])
        nums = {"认出来了": "箱体向上突破", "突破那天": t["date"][:10], "箱子看了几天": n, "箱顶": t5_r2(top), "箱底": t5_r2(bot), "箱高是几个 ATR": t5_r2(h / a),
                "上沿碰了几次": nt, "下沿碰了几次": nb, "突破那天量是 50 日均量的几倍": t5_r2(vx), "突破那天收盘": t5_r2(e1),
                "回踩补仓的位置（上沿）": t5_r2(top), "止损（上沿下方 1 / 1.5 个 ATR）": {"1 倍": t5_r2(st1), "1.5 倍": t5_r2(st15)}, "箱高量出来的目标": t5_r2(tgt),
                "突破后 3 天内跌回上沿（算失败）": fail}
        nums.update(num)
        if fail:
            zh = "箱体突破：%s放量突破了 %d 天的箱子（箱顶 %s、箱底 %s），但之后 3 天里有收盘跌回箱顶下方，照形态库算突破失败。现价 %s。失败的突破不追；收盘再跌回箱子里 0.5 个 ATR（%s）以下，原来进了的就该走。" % (
                state, n, t5__usd(top), t5__usd(bot), t5__usd(last), t5__usd(top - 0.5 * a))
        else:
            zh = "箱体突破：%s放量（%s 倍 50 日均量）收盘突破了最近 %d 天的箱子，箱顶 %s、箱底 %s（高 %s 个 ATR）。照形态库的做法：突破那天收盘 %s 先进一半；等价格回踩箱顶 %s 附近、收阳再补另一半（我们的默认做法就是只等这个回踩）。止损放在箱顶下方 1 个 ATR %s（松一点 1.5 个 ATR %s）。箱高往上量的目标是 %s（这是最弱的一种目标，只当参考）。突破后 3 天内收盘跌回箱顶下方就算失败。%s" % (
                state, t5_r2(vx), n, t5__usd(top), t5__usd(bot), t5_r2(h / a), t5__usd(e1), t5__usd(top), t5__usd(st1), t5__usd(st15), t5__usd(tgt), szh)
        en = "Box breakout %s: %d-day box %s-%s; buy half on the breakout close %s, add on a pullback to %s that closes up; stop %s (1 ATR below the top); measured target %s.%s" % (
            "today" if back == 0 else "%d days ago" % back, n, t5__usd(bot), t5__usd(top), t5__usd(e1), t5__usd(top), t5__usd(st1), t5__usd(tgt), " The breakout has failed." if fail else "")
        return t5__out(nums, zh, en)
    if not bx:
        return t5__out({"认出来了": "没有"}, "箱体 / 平台：最近 20~60 天里认不出像样的箱子（要上沿、下沿各碰过至少 2 次，箱高在 2~6 个 ATR 之间；这只票一个 ATR 约 %s）。现在用不上这样工具；可以过几天再看。" % t5__usd(a),
                    "No valid box (needs at least two touches of both edges and a height of 2-6 ATR) in the last 20-60 days.")
    n, top, bot, nt, nb = bx; h = top - bot; trig = top + 0.3 * a; pos = (last - bot) / h
    where = "箱底附近" if pos <= 0.25 else ("箱子中间" if pos < 0.75 else ("箱顶附近" if pos <= 1 else "箱顶上方（还没放量收盘确认）"))
    if last < bot:
        where = "已经跌到箱底下方"
    st1 = top - 1.0 * a; num, szh = t5__size(ctx, trig, st1, 0.5)
    nums = {"认出来了": "箱体（还没突破）", "箱子看了几天": n, "箱顶": t5_r2(top), "箱底": t5_r2(bot), "箱高是几个 ATR": t5_r2(h / a), "上沿碰了几次": nt, "下沿碰了几次": nb,
            "现价在": where, "算突破要收盘高过": t5_r2(trig), "而且量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * t5__vavg(b, 50, len(b))),
            "突破后回踩补仓的位置": t5_r2(top), "止损（箱顶下方 1 个 ATR）": t5_r2(st1), "箱底（认错：收盘跌破就不是平台了）": t5_r2(bot), "箱高量出来的目标": t5_r2(top + h)}
    nums.update(num)
    zh = "箱体 / 平台：最近 %d 天在 %s 到 %s 之间来回（上沿碰了 %d 次、下沿 %d 次，箱高 %s 个 ATR），现价 %s 在%s，还没突破。三个关键位置：① 突破——要放量（50 日均量 1.4 倍以上）收盘高过 %s 才算；② 买点——突破后回踩箱顶 %s 收阳（我们默认就等这个回踩）；③ 认错——突破后止损放在箱顶下方 1 个 ATR %s；没突破之前收盘跌破箱底 %s，就不是平台了。现在条件还不满足，要等突破。%s" % (
        n, t5__usd(bot), t5__usd(top), nt, nb, t5_r2(h / a), t5__usd(last), where, t5__usd(trig), t5__usd(top), t5__usd(st1), t5__usd(bot), szh)
    en = "Box (no breakout yet): %d-day box %s-%s. Breakout needs a close above %s on 1.4x average volume; buy the pullback to %s; stop %s; below %s it is no longer a base." % (n, t5__usd(bot), t5__usd(top), t5__usd(trig), t5__usd(top), t5__usd(st1), t5__usd(bot))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 2. 杯柄
def t5_pat_cup(ctx):
    """杯柄，照形态库第 6 行：先涨 30% 以上；圆弧形回调 12%~33%（不是 V 形：杯底在杯身中间那一半，而且杯身至少三成的日子收在下半截）；
    右边回到左杯沿附近（差 10% 以内）；柄在杯身上半部、5~20 个交易日、缩量。成立 = 放量（50 日均量 1.4 倍）收盘突破柄的高点；
    失败 = 柄跌到杯身中线下方，或突破后收盘跌回柄的低点下方。计划照第 6 行：追价不超过 5%，止损在柄的低点下方 0.2 ATR、且不超过进场价 8%，目标 = 杯身高度从突破点往上量。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; nb_ = len(b)
    hs, ls = t5__swings(b, 5); cand = []
    for iL in hs:
        if iL < 40 or iL > nb_ - 30:
            continue
        L = b[iL]["high"]; pre = min(x["low"] for x in b[max(0, iL - 130):iL])
        if L < 1.3 * pre:
            continue
        # 杯底：左杯沿之后的最低点；右杯沿：杯底之后、到「柄」开始前的最高点
        rest = b[iL + 1:]
        ib = iL + 1 + min(range(len(rest)), key=lambda k: rest[k]["low"]); bottom = b[ib]["low"]; depth = (L - bottom) / L
        if not (0.12 <= depth <= 0.33) or ib >= nb_ - 6:
            continue
        right = b[ib + 1:]
        iR = ib + 1 + max(range(len(right)), key=lambda k: right[k]["high"]); R = b[iR]["high"]
        if R < L * 0.90 or R > L * 1.05:
            continue
        span = iR - iL
        if span < 25:
            continue
        mid = (L + bottom) / 2.0; frac_low = sum(1 for x in b[iL:iR + 1] if x["close"] < mid) / float(span + 1)
        round_ok = (iL + 0.25 * span <= ib <= iL + 0.75 * span) and frac_low >= 0.3
        cand.append((iL, ib, iR, L, bottom, R, depth, round_ok, pre))
    if not cand:
        return t5__out({"认出来了": "没有"}, "杯柄：最近一年里认不出杯子——要先涨 30%% 以上，再回调 12%%~33%%，然后右边涨回到左杯沿附近。这只票现在不像（现价 %s）。用不上这样工具。" % t5__usd(last),
                    "No cup: needs a 30%+ advance, a 12-33% rounded pullback and a recovery to near the left rim within the last year.")
    iL, ib, iR, L, bottom, R, depth, round_ok, pre = cand[-1]
    mid = (L + bottom) / 2.0; hlen = nb_ - 1 - iR
    base = {"左杯沿": t5_r2(L), "左杯沿日期": t5__date(b, iL), "杯底": t5_r2(bottom), "杯底日期": t5__date(b, ib), "杯深": "%s%%" % t5_r2(depth * 100), "右杯沿（柄的高点）": t5_r2(R),
            "右杯沿日期": t5__date(b, iR), "杯身中线": t5_r2(mid), "杯子之前涨了": "%s%%" % t5_r2((L / pre - 1) * 100), "像圆弧（不是 V 形）": round_ok}
    if not round_ok:
        base["认出来了"] = "有杯子的样子，但更像 V 形"
        return t5__out(base, "杯柄：%s 到 %s 有一个杯子的样子（左杯沿 %s、杯底 %s、深 %s%%），但杯底来得太急、杯身在下半截停留太少，更像 V 形急跌急涨——形态库说这种不算杯。用不上这样工具。" % (
            t5__date(b, iL), t5__date(b, iR), t5__usd(L), t5__usd(bottom), t5_r2(depth * 100)), "Looks V-shaped rather than a rounded cup; does not qualify.")
    if hlen < 5:
        base.update({"认出来了": "杯身（柄还没出来）", "柄已经走了几天": hlen})
        return t5__out(base, "杯柄：杯身已经走出来了——左杯沿 %s（%s）、杯底 %s（深 %s%%）、右边涨回到 %s。柄还没出来：要等在 %s 下方小幅缩量回落 5~20 天、低点守在杯身中线 %s 之上，柄才算成形。现在还不能买，过一两周再看。" % (
            t5__usd(L), t5__date(b, iL), t5__usd(bottom), t5_r2(depth * 100), t5__usd(R), t5__usd(R), t5__usd(mid)), "Cup formed; handle not yet (needs 5-20 days of light-volume drift above the cup midpoint %s)." % t5__usd(mid))
    h = b[iR + 1:]; hlow = min(x["low"] for x in h); hhigh = max([R] + [x["high"] for x in h[:-1]]) if len(h) > 1 else R
    t = b[-1]; v50 = t5__vavg(b, 50, nb_ - 1); hv = sum(x["volume"] for x in h) / len(h); vbase = t5__vavg(b, 50, iR + 1)
    base.update({"柄已经走了几天": hlen, "柄的低点": t5_r2(hlow), "柄的高点（买点）": t5_r2(hhigh), "柄里的均量是之前 50 日均量的几倍": t5_r2(hv / vbase) if vbase else None})
    if hlow < mid or hlen > 20:
        base["认出来了"] = "柄坏了"
        why = "柄跌到了杯身中线 %s 下方" % t5__usd(mid) if hlow < mid else "柄已经走了 %d 天，超过 4 周" % hlen
        return t5__out(base, "杯柄：杯子是有的（左杯沿 %s、杯底 %s），但%s，形态库算失败。用不上这样工具。" % (t5__usd(L), t5__usd(bottom), why), "Cup with a failed handle (%s)." % ("below the midpoint" if hlow < mid else "too long"))
    st = max(hlow - 0.2 * a, hhigh * 0.92); cap5 = hhigh * 1.05; tgt = hhigh + (L - bottom)
    broke = t["close"] > hhigh and v50 > 0 and t["volume"] >= 1.4 * v50
    e = t["close"] if broke else hhigh; num, szh = t5__size(ctx, e, st)
    base.update({"认出来了": "杯柄" + ("（今天放量突破）" if broke else "（柄已成形，等突破）"), "算突破要收盘高过": t5_r2(hhigh), "量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * v50),
                 "追价不超过": t5_r2(cap5), "止损（柄低下方 0.2 ATR，最多 8%）": t5_r2(st), "杯身高度往上量的目标": t5_r2(tgt), "失败：收盘跌回柄的低点下方": t5_r2(hlow)})
    base.update(num)
    if broke:
        zh = "杯柄：今天放量（%s 倍 50 日均量）收盘 %s，突破了柄的高点 %s，照形态库算成立。买：追价不超过 %s（高 5%%）；止损 %s（柄的低点 %s 下方 0.2 个 ATR，最多离进场 8%%）；目标是杯身高度往上量 %s（最弱的一种目标，只当参考）。之后收盘跌回 %s 下方就算失败。%s" % (
            t5_r2(t["volume"] / v50), t5__usd(t["close"]), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(hlow), t5__usd(tgt), t5__usd(hlow), szh)
    else:
        zh = "杯柄：认出来了，柄已经成形——左杯沿 %s（%s）、杯底 %s（深 %s%%）、柄在 %s 到 %s 之间走了 %d 天%s。现价 %s，还没突破。买点：放量（50 日均量 1.4 倍，约 %s 股）收盘高过柄的高点 %s；追价不超过 %s。止损 %s；目标 %s（最弱的一种目标）。柄跌破杯身中线 %s 就作废。%s" % (
            t5__usd(L), t5__date(b, iL), t5__usd(bottom), t5_r2(depth * 100), t5__usd(hlow), t5__usd(hhigh), hlen, "、量是缩的" if vbase and hv < vbase else "（但柄里的量没缩，弱一点）", t5__usd(last), int(1.4 * v50), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(tgt), t5__usd(mid), szh)
    en = "Cup with handle: rim %s, bottom %s, handle %s-%s. Buy a close above %s on 1.4x volume (chase no more than %s); stop %s; target %s.%s" % (
        t5__usd(L), t5__usd(bottom), t5__usd(hlow), t5__usd(hhigh), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(tgt), " Breakout today." if broke else "")
    return t5__out(base, zh, en)


# ---------------------------------------------------------------- 3. 双底 / 头肩底
def t5_pat_bottom(ctx):
    """双底 / 头肩底。形态库没有这一行，照工具箱第九节「关键位置」那格：颈线（突破才算）、右底或右肩低点（认错）；适合跌了很久、恐慌之后的筑底。
    补的写法（行内惯例，写明）：摆动点左右各 5 根；之前从 120 天高点跌了 20% 以上；最低的那个底就是这段时间的最低处、右边的底在最近 60 根内；突破颈线超过 15 根的算已经走完；
    双底 = 两个低点相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两底之间的最高点；
    头肩底 = 三个低点，中间（头）比两边低至少 1 个 ATR，两肩相差不超过 1.5 个 ATR，颈线 = 两个反弹高点连成的线。
    成立 = 收盘高过颈线 0.25 ATR（放量更好）；止损 = 右底 / 右肩低点下方 0.25 ATR；目标 = 形态高度从颈线往上量（最弱的一种目标）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = t5__swings(b, 5); ls = [i for i in ls if i >= n - look]; found = None
    # 头肩底优先（最近的那个）
    for k in range(len(ls) - 3, -1, -1):
        i1, i2, i3 = ls[k], ls[k + 1], ls[k + 2]
        l1, l2, l3 = b[i1]["low"], b[i2]["low"], b[i3]["low"]
        if not (l2 < min(l1, l3) - a and abs(l1 - l3) <= 1.5 * a and i2 - i1 >= 5 and i3 - i2 >= 5):
            continue
        p1 = max(range(i1, i2 + 1), key=lambda i: b[i]["high"]); p2 = max(range(i2, i3 + 1), key=lambda i: b[i]["high"])
        top120 = max(x["high"] for x in b[max(0, i1 - 120):i1 + 1])
        if l1 > top120 * 0.8 or i3 < n - 60 or l2 > min(x["low"] for x in b[n - look:]) + 0.5 * a:
            continue
        found = ("头肩底", [(i1, l1), (i2, l2), (i3, l3)], (p1, b[p1]["high"]), (p2, b[p2]["high"]), i3, top120); break
    if not found:
        for k in range(len(ls) - 2, -1, -1):
            i1, i2 = ls[k], ls[k + 1]; l1, l2 = b[i1]["low"], b[i2]["low"]
            if abs(l1 - l2) > a or i2 - i1 < 10:
                continue
            pk = max(range(i1, i2 + 1), key=lambda i: b[i]["high"])
            if b[pk]["high"] - max(l1, l2) < 2 * a:
                continue
            top120 = max(x["high"] for x in b[max(0, i1 - 120):i1 + 1])
            if min(l1, l2) > top120 * 0.8 or i2 < n - 60 or min(l1, l2) > min(x["low"] for x in b[n - look:]) + 0.5 * a:
                continue
            found = ("双底", [(i1, l1), (i2, l2)], (pk, b[pk]["high"]), (pk, b[pk]["high"]), i2, top120); break
    if not found:
        return t5__out({"认出来了": "没有"}, "双底 / 头肩底：最近 %d 天里认不出——要先从高点跌两成以上，再出现两个差不多高的低点（双底），或者中间更低、两边差不多的三个低点（头肩底）。这只票现在不像。用不上这样工具。" % look,
                    "No double bottom / inverse head-and-shoulders in the last %d days (needs a 20%%+ decline first)." % look)
    kind, lows, (pa, va), (pb, vb), ilast, top120 = found
    neck_now = t5__line(pa, va, pb, vb, n - 1) if pa != pb else va
    right_low = lows[-1][1]; st = right_low - 0.25 * a; trig = neck_now + 0.25 * a; head = min(v for _, v in lows)
    height = (va + vb) / 2.0 - head; tgt = neck_now + height
    after = b[ilast + 1:]; broke_i = None
    for k, x in enumerate(after):
        nk = t5__line(pa, va, pb, vb, ilast + 1 + k) if pa != pb else va
        if x["close"] > nk + 0.25 * a:
            broke_i = ilast + 1 + k; break
    failed = last < right_low
    if broke_i is not None and n - 1 - broke_i > 15:
        return t5__out({"认出来了": "没有（上一个%s %s 就突破走完了）" % (kind, t5__date(b, broke_i))}, "双底 / 头肩底：最近没有正在形成的。上一个%s在 %s 已经突破颈线走完了，现在离那时 %d 个交易日，不算新的买点。用不上这样工具。" % (kind, t5__date(b, broke_i), n - 1 - broke_i),
                    "No active pattern; the last %s completed on %s." % (kind, t5__date(b, broke_i)))
    nums = {"认出来了": kind, "之前的高点（120 天内）": t5_r2(top120), "跌了": "%s%%" % t5_r2((1 - head / top120) * 100),
            "几个低点": [{"日期": t5__date(b, i), "价": t5_r2(v)} for i, v in lows], "颈线现在在": t5_r2(neck_now), "颈线是水平的": pa == pb or abs(va - vb) < 0.25 * a,
            "算成立要收盘高过": t5_r2(trig), "止损（右%s低点下方 0.25 ATR）" % ("底" if kind == "双底" else "肩"): t5_r2(st), "形态高度往上量的目标": t5_r2(tgt)}
    if failed:
        nums["状态"] = "失败（跌破了右边的低点）"
        zh = "%s：最近有过（低点 %s），但现价 %s 已经跌破右%s的低点 %s，形态失败。用不上这样工具。" % (kind, "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in lows), t5__usd(last), "底" if kind == "双底" else "肩", t5__usd(right_low))
        return t5__out(nums, zh, "%s failed: price is below the right low %s." % (kind, t5__usd(right_low)))
    if broke_i is not None:
        e = max(last, trig) if broke_i < n - 1 else b[broke_i]["close"]; num, szh = t5__size(ctx, last, st); nums.update(num)
        nums["状态"] = "已经突破颈线（%s）" % t5__date(b, broke_i)
        zh = "%s：认出来了，%s收盘站上了颈线（颈线现在约 %s），照工具箱算成立。现价 %s。买点在颈线附近（回踩不破更稳）；认错的位置是右%s低点下方 0.25 个 ATR %s；形态高度往上量的目标 %s（最弱的一种目标）。%s" % (
            kind, "今天" if broke_i == n - 1 else t5__date(b, broke_i) + " ", t5__usd(neck_now), t5__usd(last), "底" if kind == "双底" else "肩", t5__usd(st), t5__usd(tgt), szh)
        if last > neck_now + 2 * a:
            zh += "注意：现价已经离颈线 %s 个 ATR，追进去止损太远，等回踩颈线再说。" % t5_r2((last - neck_now) / a)
    else:
        num, szh = t5__size(ctx, trig, st); nums.update(num); nums["状态"] = "还没突破颈线"
        zh = "%s：认出来了，还没成立。几个低点：%s；颈线现在约 %s。要收盘高过 %s（颈线上方 0.25 个 ATR，放量更好）才算成立，那时买；认错的位置是右%s低点下方 0.25 个 ATR %s；目标 %s（形态高度往上量，最弱的一种目标）。现价 %s，还要再涨 %s%% 才到颈线。%s" % (
            kind, "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in lows), t5__usd(neck_now), t5__usd(trig), "底" if kind == "双底" else "肩", t5__usd(st), t5__usd(tgt), t5__usd(last), t5_r2((trig / last - 1) * 100), szh)
    en = "%s: neckline about %s; confirmed on a close above %s; stop %s; measured target %s." % ("Double bottom" if kind == "双底" else "Inverse head and shoulders", t5__usd(neck_now), t5__usd(trig), t5__usd(st), t5__usd(tgt))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 4. 顶部假突破（上冲回落）
def t5_pat_upthrust(ctx):
    """顶部假突破，照形态库第 1 行：冲过前高（前 20~60 根里的摆动高点），收盘又跌回前高下方；长上影（占当天振幅一半以上）；当天放量（这里取 50 日均量 1.2 倍以上）。
    成立 = 当天收盘收回；失败 = 之后任一天收盘站到前高上方 0.25 ATR。看最近 5 根。
    对多单：这是减仓、别追的提醒。想空的价位照形态库第 1 行：收回当天收盘或次日反抽到上影一半；止损 = 假突破最高点上方 0.25 ATR；第一目标 = 最近的摆动低点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); hit = None
    for back in range(0, 5):
        i = n - 1 - back
        if i < 70:
            break
        hs, ls = t5__swings(b[:i], 5); prior = [j for j in hs if i - 60 <= j <= i - 3]
        if not prior:
            continue
        j = max(prior, key=lambda k: b[k]["high"]); ph = b[j]["high"]; x = b[i]; rng = x["high"] - x["low"]
        v50 = t5__vavg(b, 50, i)
        if x["high"] > ph and x["close"] < ph and rng > 0 and (x["high"] - max(x["open"], x["close"])) >= 0.5 * rng and v50 > 0 and x["volume"] >= 1.2 * v50:
            hit = (i, j, ph, x, x["volume"] / v50); break
    if not hit:
        return t5__out({"认出来了": "没有"}, "顶部假突破：最近 5 个交易日没有出现「冲过前高、收盘又跌回来、留长上影、放量」的那根 K 线。现在没有这个提醒。",
                    "No upthrust (push above a prior high that closes back below it with a long upper wick on volume) in the last 5 sessions.")
    i, j, ph, x, vx = hit; back = n - 1 - i
    after = b[i + 1:]; failed = any(y["close"] > ph + 0.25 * a for y in after)
    ls_ = [k for k in t5__swings(b[:i + 1], 5)[1] if k < i]; low = b[ls_[-1]]["low"] if ls_ else min(y["low"] for y in b[max(0, i - 20):i])
    st = x["high"] + 0.25 * a; half = (x["high"] + max(x["open"], x["close"])) / 2.0
    nums = {"认出来了": "顶部假突破" + ("（已经失败）" if failed else ""), "那根 K 线": x["date"][:10], "冲过的前高": t5_r2(ph), "前高日期": t5__date(b, j), "那天最高": t5_r2(x["high"]),
            "那天收盘": t5_r2(x["close"]), "上影占当天振幅": "%s%%" % t5_r2((x["high"] - max(x["open"], x["close"])) / (x["high"] - x["low"]) * 100), "量是 50 日均量的几倍": t5_r2(vx),
            "失败线（收盘站上它就作废）": t5_r2(ph + 0.25 * a), "最近的摆动低点": t5_r2(low), "想空的参考：止损": t5_r2(st), "想空的参考：反抽到上影一半": t5_r2(half)}
    if failed:
        zh = "顶部假突破：%s 那天冲过前高 %s 又收回，但之后已经有收盘站上 %s（前高上方 0.25 个 ATR），照形态库算作废——往上突破反而成立了。这个提醒取消。" % (x["date"][:10], t5__usd(ph), t5__usd(ph + 0.25 * a))
        return t5__out(nums, zh, "The upthrust on %s has failed (a later close above %s)." % (x["date"][:10], t5__usd(ph + 0.25 * a)))
    zh = "顶部假突破：%s冲过前高 %s（%s 的高点），最高到 %s，收盘又跌回 %s，上影占当天振幅 %s，量是 50 日均量的 %s 倍。拿着多单的：这是减仓、别追的提醒，不是让你全卖；收盘站上 %s（前高上方 0.25 个 ATR）这个提醒就作废。想空的参考价位：反抽到上影一半 %s 附近，止损 %s（那天最高上方 0.25 个 ATR），第一目标是最近的摆动低点 %s。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
        "今天" if back == 0 else "%d 个交易日前（%s）那天" % (back, x["date"][:10]), t5__usd(ph), t5__date(b, j), t5__usd(x["high"]), t5__usd(x["close"]), nums["上影占当天振幅"], t5_r2(vx), t5__usd(ph + 0.25 * a), t5__usd(half), t5__usd(st), t5__usd(low))
    en = "Upthrust on %s: pushed above the prior high %s to %s and closed back at %s on %sx volume. For longs: trim / do not chase; cancelled on a close above %s. Short reference: entry near %s, stop %s, first target %s." % (
        x["date"][:10], t5__usd(ph), t5__usd(x["high"]), t5__usd(x["close"]), t5_r2(vx), t5__usd(ph + 0.25 * a), t5__usd(half), t5__usd(st), t5__usd(low))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 5. 三重顶 / 头肩顶 / 双顶（颈线）
def t5_pat_top(ctx):
    """三重顶 / 头肩顶 / 双顶，照形态库第 3、4 行（双顶照第 3 行的两个顶）：
    前提 = 涨了很久（最高顶比之前一年的最低点高三成以上）；摆动点左右各 5 根，往回看 120 天；几个顶要在这段时间的最高处、最后一个顶在最近 60 根内；
    跌破颈线超过 15 根、或作废超过 10 根的算已经走完，不再提醒。
    头肩顶 = 头比两肩高 1 个 ATR 以上、两肩相差不超过 1.5 个 ATR，颈线 = 两个回落低点连线；三重顶 = 三个顶相差不超过 1 个 ATR；双顶 = 两个顶相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两顶之间的最低点。
    成立 = 收盘跌破颈线 0.25 ATR（头肩顶 0.3 ATR）；作废 = 收盘站上最高顶 0.5 ATR（头肩顶：跌破后 3 天内收回颈线也算）。
    对多单：减仓提醒（个股上我们只当这个用）。想空的参考照形态库：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR，目标 = 形态高度的一半（头肩顶 0.6 倍）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = t5__swings(b, 5); hs = [i for i in hs if i >= n - look]; found = None

    def trough(i, j):
        k = min(range(i, j + 1), key=lambda q: b[q]["low"]); return k, b[k]["low"]
    for k in range(len(hs) - 3, -1, -1):
        i1, i2, i3 = hs[k], hs[k + 1], hs[k + 2]; h1, h2, h3 = b[i1]["high"], b[i2]["high"], b[i3]["high"]
        if i2 - i1 < 5 or i3 - i2 < 5:
            continue
        if h2 > max(h1, h3) + a and abs(h1 - h3) <= 1.5 * a:
            found = ("头肩顶", [(i1, h1), (i2, h2), (i3, h3)], trough(i1, i2), trough(i2, i3)); break
        if max(h1, h2, h3) - min(h1, h2, h3) <= a:
            found = ("三重顶", [(i1, h1), (i2, h2), (i3, h3)], trough(i1, i2), trough(i2, i3)); break
    if not found:
        for k in range(len(hs) - 2, -1, -1):
            i1, i2 = hs[k], hs[k + 1]; h1, h2 = b[i1]["high"], b[i2]["high"]
            if abs(h1 - h2) <= a and i2 - i1 >= 10:
                tr = trough(i1, i2)
                if max(h1, h2) - tr[1] >= 2 * a:
                    found = ("双顶", [(i1, h1), (i2, h2)], tr, tr); break
    if not found:
        return t5__out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 %d 天里认不出——要两三个差不多高的顶（或者中间那个明显更高的头肩顶），中间有回落。这只票现在不像。现在没有这个提醒。" % look,
                    "No double / triple top or head-and-shoulders in the last %d days." % look)
    kind, tops, (ta, va), (tb, vb) = found
    if tops[-1][0] < n - 60 or max(v for _, v in tops) < max(x["high"] for x in b[n - look:]) - 0.5 * a:
        return t5__out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 60 天没有正在形成的顶——几个差不多高的顶要出在这段时间的最高处。现在没有这个提醒。",
                    "No top formation at the recent highs in the last 60 days.")
    hi = max(v for _, v in tops); i_first = tops[0][0]; yr_low = min(x["low"] for x in b[max(0, i_first - 250):i_first + 1])
    if hi < 1.3 * yr_low:
        return t5__out({"认出来了": "形状像%s，但前面没涨多少" % kind, "最高顶": t5_r2(hi), "之前一年最低": t5_r2(yr_low)},
                    "%s：形状有点像（顶在 %s），但之前一年只涨了 %s%%，不算「涨了很久」——形态库说这时更像上涨途中的普通箱体，最容易认混。现在不当顶部提醒用。" % (kind, "、".join(t5__usd(v) for _, v in tops), t5_r2((hi / yr_low - 1) * 100)),
                    "Shape resembles a %s but there was no long advance before it; treat as an ordinary range." % kind)
    neck_now = t5__line(ta, va, tb, vb, n - 1) if ta != tb else va
    brk = 0.3 if kind == "头肩顶" else 0.25; trig = neck_now - brk * a; inval = hi + 0.5 * a
    height = hi - (va + vb) / 2.0; tgt = neck_now - (0.6 if kind == "头肩顶" else 0.5) * height
    ilast = tops[-1][0]; broke_i = None
    for k in range(ilast + 1, n):
        nk = t5__line(ta, va, tb, vb, k) if ta != tb else va
        if b[k]["close"] < nk - brk * a:
            broke_i = k; break
    dead_i = next((k for k in range(ilast + 1, n) if b[k]["close"] > inval), None); dead = dead_i is not None
    if kind == "头肩顶" and broke_i is not None and not dead:
        dead_i = next((k for k in range(broke_i + 1, min(n, broke_i + 4)) if b[k]["close"] > (t5__line(ta, va, tb, vb, k) if ta != tb else va)), None); dead = dead_i is not None
    if (dead and n - 1 - dead_i > 10) or (not dead and broke_i is not None and n - 1 - broke_i > 15):
        return t5__out({"认出来了": "没有（上一个已经%s）" % ("作废" if dead else "跌破走完")}, "三重顶 / 头肩顶 / 双顶：最近没有正在形成的。上一个%s在 %s 就已经%s了，现在不算新的提醒。" % (kind, t5__date(b, dead_i if dead else broke_i), "作废" if dead else "跌破颈线走完"),
                    "No active top; the last %s already %s." % (kind, "failed" if dead else "completed"))
    nums = {"认出来了": kind, "几个顶": [{"日期": t5__date(b, i), "价": t5_r2(v)} for i, v in tops], "颈线现在在": t5_r2(neck_now), "算成立要收盘跌破": t5_r2(trig),
            "作废线（收盘站上）": t5_r2(inval), "之前一年涨了": "%s%%" % t5_r2((hi / yr_low - 1) * 100),
            "想空的参考：回踩颈线受阻的止损（颈线上方 1 个 ATR）": t5_r2(neck_now + a), "想空的参考：目标": t5_r2(tgt)}
    tops_s = "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in tops)
    if dead:
        nums["状态"] = "作废"
        zh = "%s：顶在 %s，但之后已经收盘站上 %s（最高顶上方 0.5 个 ATR）%s，照形态库算作废，变成看涨的平台突破了。这个提醒取消。" % (kind, tops_s, t5__usd(inval), "，或者跌破后 3 天内又收回颈线" if kind == "头肩顶" else "")
        return t5__out(nums, zh, "%s invalidated." % kind)
    if broke_i is not None:
        nums["状态"] = "已经跌破颈线（%s）" % t5__date(b, broke_i)
        zh = "%s：顶在 %s，%s收盘跌破了颈线（现在约 %s），照形态库算成立。拿着多单的：这是该减仓的提醒（个股上我们只当这个用）。想空的参考：不追颈线破位，等反抽到颈线 %s 附近受阻再说，止损颈线上方 1 个 ATR %s，目标 %s（形态高度的 %s）；收盘站上 %s 作废。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
            kind, tops_s, "今天" if broke_i == n - 1 else t5__date(b, broke_i) + " ", t5__usd(neck_now), t5__usd(neck_now), t5__usd(neck_now + a), t5__usd(tgt), "0.6 倍" if kind == "头肩顶" else "一半", t5__usd(inval))
    else:
        nums["状态"] = "还没跌破颈线"
        zh = "%s：认出来了，还没成立。顶在 %s；颈线现在约 %s，现价 %s。收盘跌破 %s（颈线下方 %s 个 ATR）才算成立；收盘站上 %s 就作废。拿着多单的：现在是该警惕、不该再加仓的位置；跌破颈线时减仓。想空的参考：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR %s，目标 %s。" % (
            kind, tops_s, t5__usd(neck_now), t5__usd(last), t5__usd(trig), brk, t5__usd(inval), t5__usd(neck_now + a), t5__usd(tgt))
    en = "%s: tops at %s; neckline about %s; confirmed on a close below %s; invalidated above %s. For longs: a trim signal." % (
        {"头肩顶": "Head and shoulders top", "三重顶": "Triple top", "双顶": "Double top"}[kind], ", ".join(t5__usd(v) for _, v in tops), t5__usd(neck_now), t5__usd(trig), t5__usd(inval))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 6. 上升楔形
def t5_pat_wedge(ctx):
    """上升楔形，照形态库第 2 行：高点、低点都在抬高，下面的线更陡，两条线越走越近；量越来越小；至少碰线 5 次。
    写法：最近 30~80 根里，用摆动点（左右各 3 根）拟合上下两条线；上下各碰至少 2 次、合计至少 5 次，每个摆动点离线不超过 0.5 ATR；两条都往上（上轨这段至少涨 2 个 ATR），
    下线斜率 > 上线斜率；现在的宽度比起点窄三成以上；后一半均量 < 前一半；现价还在两条线附近（下轨下方 2 ATR 到上轨上方 0.5 ATR 之间）。
    成立 = 收盘跌破下轨 0.3 ATR（放量）；作废 = 连续两天收盘站上上轨 0.5 ATR。
    对多单：涨势末段的提醒，跌破下轨时走。想空的参考：止损在最后一个高点上方 0.3 ATR，第一目标 = 楔形里第一个明显低点，第二目标 = 楔形起点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); best = None
    for L in (80, 60, 40, 30):
        if n < L + 5:
            continue
        s0 = n - L; seg = b[s0:]; hs, ls = t5__swings(seg, 3)
        if len(hs) < 2 or len(ls) < 2 or len(hs) + len(ls) < 5:
            continue
        ku, cu = t5__fit([(i, seg[i]["high"]) for i in hs]); kl, cl = t5__fit([(i, seg[i]["low"]) for i in ls])
        if not (ku > 0 and kl > ku):
            continue
        w0 = (ku * 0 + cu) - (kl * 0 + cl); w1 = (ku * (L - 1) + cu) - (kl * (L - 1) + cl)
        if not (w0 > 0 and 0 < w1 <= 0.7 * w0) or ku * (L - 1) < 2 * a:
            continue
        if max(abs(seg[i]["high"] - (ku * i + cu)) for i in hs) > 0.5 * a or max(abs(seg[i]["low"] - (kl * i + cl)) for i in ls) > 0.5 * a:
            continue
        lo_now_ = kl * (L - 1) + cl; up_now_ = ku * (L - 1) + cu
        if not (lo_now_ - 2 * a <= seg[-1]["close"] <= up_now_ + 0.5 * a):
            continue
        half = L // 2; v1 = sum(x["volume"] for x in seg[:half]) / half; v2 = sum(x["volume"] for x in seg[half:]) / (L - half)
        if v2 >= v1:
            continue
        best = (L, s0, ku, cu, kl, cl, hs, ls, v2 < v1, v2 / v1 if v1 else None, w0, w1); break
    if not best:
        return t5__out({"认出来了": "没有"}, "上升楔形：最近 30~80 天里认不出——要高点低点都在抬高、下面那条线比上面那条陡、两条线越走越近，而且至少碰线 5 次。这只票现在不像。现在没有这个提醒。",
                    "No rising wedge in the last 30-80 days.")
    L, s0, ku, cu, kl, cl, hs, ls, vdown, vr, w0, w1 = best
    up_now = ku * (L - 1) + cu; lo_now = kl * (L - 1) + cl; trig = lo_now - 0.3 * a; inval = up_now + 0.5 * a
    seg = b[s0:]; lastH = max(seg[i]["high"] for i in hs[-1:]); st = lastH + 0.3 * a
    first_low = seg[ls[0]]["low"]; start = seg[0]["low"]
    t = b[-1]; v50 = t5__vavg(b, 50, n - 1); broke = t["close"] < trig; volok = v50 > 0 and t["volume"] >= 1.2 * v50
    two_up = n >= 2 and all(b[k]["close"] > (ku * (k - s0) + cu) + 0.5 * a for k in (n - 2, n - 1))
    nums = {"认出来了": "上升楔形", "看了几天": L, "从哪天起": t5__date(b, s0), "上轨现在在": t5_r2(up_now), "下轨现在在": t5_r2(lo_now), "碰线几次": len(hs) + len(ls),
            "宽度从起点收窄到": "%s%%" % t5_r2(w1 / w0 * 100), "后一半的量比前一半少": vdown, "算成立要收盘跌破": t5_r2(trig), "作废（连续两天收盘站上）": t5_r2(inval),
            "想空的参考：止损（最后一个高点上方 0.3 ATR）": t5_r2(st), "想空的参考：第一目标（楔形里第一个明显低点）": t5_r2(first_low), "第二目标（楔形起点）": t5_r2(start)}
    if two_up:
        nums["状态"] = "作废"
        return t5__out(nums, "上升楔形：最近两天收盘都站上了上轨 0.5 个 ATR（%s），照形态库算作废。这个提醒取消。" % t5__usd(inval), "Rising wedge invalidated (two closes above %s)." % t5__usd(inval))
    if broke:
        nums["状态"] = "今天跌破下轨" + ("（放量）" if volok else "（量没放出来，弱一点）")
        zh = "上升楔形：最近 %d 天高点低点都在抬高、两条线越走越近（宽度收窄到起点的 %s%%%s）。今天收盘 %s 跌破了下轨（%s）0.3 个 ATR%s，算成立。拿着多单的：这是涨势末段的提醒，照这个办法该走。想空的参考：止损 %s，第一目标 %s，第二目标 %s。这样形态我们没试过，是经验。" % (
            L, t5_r2(w1 / w0 * 100), "，量也越来越小" if vdown else "", t5__usd(t["close"]), t5__usd(lo_now), "、放量" if volok else "（形态库要放量，这次量没放出来，弱一点）", t5__usd(st), t5__usd(first_low), t5__usd(start))
    else:
        nums["状态"] = "还没跌破下轨"
        zh = "上升楔形：认出来了，还没成立。最近 %d 天（从 %s 起）高点低点都在抬高，但下面那条线更陡，两条线越走越近（宽度收窄到起点的 %s%%%s）。上轨现在约 %s，下轨约 %s，现价 %s。收盘跌破 %s（下轨下方 0.3 个 ATR，最好放量）才算成立；连续两天收盘站上 %s 就作废。拿着多单的：现在别加仓，跌破下轨时走。这样形态我们没试过，是经验。" % (
            L, t5__date(b, s0), t5_r2(w1 / w0 * 100), "，量也越来越小" if vdown else "，不过量没有缩", t5__usd(up_now), t5__usd(lo_now), t5__usd(last), t5__usd(trig), t5__usd(inval))
    en = "Rising wedge over %d days: upper line %s, lower line %s; confirmed on a close below %s; invalidated by two closes above %s. For longs: exit on the break." % (L, t5__usd(up_now), t5__usd(lo_now), t5__usd(trig), t5__usd(inval))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 7. 旗形
def t5_pat_flag(ctx):
    """旗形（上涨中继为主；熊市旗形只认出来、给关键位置，做空计划去做空那一类）。形态库没有这一行，照工具箱第九节：旗的上沿（做多）或下沿（做空）；急涨或急跌之后的短暂横盘；横太久的不是旗。
    补的写法（行内惯例，写明）：旗杆 = 15 根以内涨了至少 15% 且至少 4 个 ATR；旗面 = 旗杆之后 5~20 根，回撤不超过旗杆的一半，旗面里的均量比旗杆小；
    买点 = 收盘突破旗面的最高价（放量更好）；止损 = 旗面最低价下方 0.25 ATR；目标 = 旗杆高度从突破点往上量（最弱的一种目标）。
    熊市旗形反过来：旗杆跌 15% 以上，旗面反弹不超过旗杆的一半，下沿 = 旗面最低价。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b)
    for fl in range(5, 21):                     # 旗面多长（最后 fl 根，含今天）
        f0 = n - fl; flag = b[f0:]; pole_end = f0 - 1
        if pole_end < 20:
            break
        for pl in range(3, 16):
            p0 = pole_end - pl
            if p0 < 0:
                break
            lo, hi = b[p0]["low"], b[pole_end]["high"]; up = hi / lo - 1 if lo > 0 else 0
            plo, phi = b[pole_end]["low"], b[p0]["high"]; dn = 1 - plo / phi if phi > 0 else 0
            fhi = max(x["high"] for x in flag[:-1]) if fl > 1 else flag[0]["high"]; flo = min(x["low"] for x in flag[:-1]) if fl > 1 else flag[0]["low"]
            pv = sum(x["volume"] for x in b[p0:pole_end + 1]) / (pl + 1); fv = sum(x["volume"] for x in flag) / fl
            if up >= 0.15 and hi - lo >= 4 * a and hi == max(x["high"] for x in b[p0:pole_end + 1]) and fhi <= hi * 1.01 and (hi - flo) <= 0.5 * (hi - lo) and fv < pv:
                t = b[-1]; v50 = t5__vavg(b, 50, n - 1); broke = t["close"] > fhi; st = flo - 0.25 * a; tgt = fhi + (hi - lo)
                e = t["close"] if broke else fhi; num, szh = t5__size(ctx, e, st)
                nums = {"认出来了": "上涨旗形" + ("（今天突破）" if broke else "（等突破）"), "旗杆": {"从": t5__date(b, p0), "到": t5__date(b, pole_end), "低": t5_r2(lo), "高": t5_r2(hi), "涨了": "%s%%" % t5_r2(up * 100)},
                        "旗面": {"走了几天": fl, "上沿（买点）": t5_r2(fhi), "下沿": t5_r2(flo), "回撤了旗杆的": "%s%%" % t5_r2((hi - flo) / (hi - lo) * 100)},
                        "旗面均量是旗杆的几倍": t5_r2(fv / pv), "止损（旗面最低下方 0.25 ATR）": t5_r2(st), "旗杆高度往上量的目标": t5_r2(tgt)}
                nums.update(num)
                if broke:
                    zh = "上涨旗形：%s 到 %s 急涨了 %s%%（旗杆 %s → %s），之后横了 %d 天、回撤了旗杆的 %s%%、量缩了。今天收盘 %s 突破了旗面上沿 %s%s。买：止损 %s（旗面最低下方 0.25 个 ATR），目标 %s（旗杆高度往上量，最弱的一种目标）。上涨旗形我们没试过，是经验。%s" % (
                        t5__date(b, p0), t5__date(b, pole_end), t5_r2(up * 100), t5__usd(lo), t5__usd(hi), fl - 1, t5_r2((hi - flo) / (hi - lo) * 100), t5__usd(t["close"]), t5__usd(fhi), "，放量" if v50 and t["volume"] >= 1.4 * v50 else "（量没放出来，弱一点）", t5__usd(st), t5__usd(tgt), szh)
                else:
                    zh = "上涨旗形：认出来了，还没突破。%s 到 %s 急涨了 %s%%（%s → %s），之后横了 %d 天，旗面在 %s 到 %s 之间，回撤了旗杆的 %s%%，量是旗杆时的 %s 倍。买点：收盘突破旗面上沿 %s（放量更好）；止损 %s；目标 %s（最弱的一种目标）。再横超过 4 周就不算旗了；收盘跌破 %s 也作废。上涨旗形我们没试过，是经验。%s" % (
                        t5__date(b, p0), t5__date(b, pole_end), t5_r2(up * 100), t5__usd(lo), t5__usd(hi), fl, t5__usd(flo), t5__usd(fhi), t5_r2((hi - flo) / (hi - lo) * 100), t5_r2(fv / pv), t5__usd(fhi), t5__usd(st), t5__usd(tgt), t5__usd(flo), szh)
                en = "Bull flag: pole %s to %s (+%s%%), flag %s-%s for %d days. Buy a close above %s; stop %s; target %s.%s" % (t5__usd(lo), t5__usd(hi), t5_r2(up * 100), t5__usd(flo), t5__usd(fhi), fl, t5__usd(fhi), t5__usd(st), t5__usd(tgt), " Breakout today." if broke else "")
                return t5__out(nums, zh, en)
            if dn >= 0.15 and phi - plo >= 4 * a and plo == min(x["low"] for x in b[p0:pole_end + 1]) and flo >= plo * 0.99 and (fhi - plo) <= 0.5 * (phi - plo) and fv < pv:
                t = b[-1]; broke = t["close"] < flo
                nums = {"认出来了": "熊市旗形" + ("（今天跌破下沿）" if broke else "（还在旗面里）"), "旗杆": {"从": t5__date(b, p0), "到": t5__date(b, pole_end), "高": t5_r2(phi), "低": t5_r2(plo), "跌了": "%s%%" % t5_r2(dn * 100)},
                        "旗面": {"走了几天": fl, "上沿": t5_r2(fhi), "下沿（跌破才算）": t5_r2(flo)}}
                zh = "熊市旗形：%s 到 %s 急跌了 %s%%（%s → %s），之后反弹横了 %d 天，旗面在 %s 到 %s 之间。%s拿着多单的：这是急跌后的弱反弹，别在这里抄底加仓。熊市旗形下破我们试过·没试出；要做空的计划去问做空那一类。" % (
                    t5__date(b, p0), t5__date(b, pole_end), t5_r2(dn * 100), t5__usd(phi), t5__usd(plo), fl, t5__usd(flo), t5__usd(fhi), "今天收盘 %s 跌破了下沿 %s。" % (t5__usd(t["close"]), t5__usd(flo)) if broke else "收盘跌破下沿 %s 才算下破。" % t5__usd(flo))
                return t5__out(nums, zh, "Bear flag: pole %s to %s (-%s%%), flag %s-%s. A close below %s is the break; short plans are in the short-selling tools." % (t5__usd(phi), t5__usd(plo), t5_r2(dn * 100), t5__usd(flo), t5__usd(fhi), t5__usd(flo)))
    return t5__out({"认出来了": "没有"}, "旗形：最近认不出——要先在 15 天内急涨（或急跌）至少 15%%、而且至少 4 个 ATR（这只票一个 ATR 约 %s），之后横 5~20 天、回撤不超过一半、量缩。这只票现在不像。用不上这样工具。" % t5__usd(a),
                "No flag: needs a 15%+ (and 4+ ATR) move within 15 days followed by a 5-20 day tight, low-volume pause.")


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第九节「我们」那一栏）
t5_TOOLS_EXT = {
    "pat_box":        (t5_pat_box, "箱体 / 平台突破", ["箱体突破", "平台突破", "箱体", "平台", "达瓦斯箱体", "darvas"], "形态", "试过·站住：突破后等回踩，两段时间每笔平均都是正的"),
    "pat_cup":        (t5_pat_cup, "杯柄", ["杯柄形态", "杯子", "cup and handle", "带柄杯"], "形态", "没试过"),
    "pat_bottom":     (t5_pat_bottom, "双底 / 头肩底", ["双底", "头肩底", "W底", "W 底", "倒头肩"], "形态", "没试过"),
    "pat_upthrust":   (t5_pat_upthrust, "顶部假突破（上冲回落）", ["顶部假突破", "上冲回落", "假突破", "upthrust", "冲高回落"], "形态", "试过：四种顶部形态里只有它两段时间都比随便挑日子做空好；做空本身仍然只在长熊里赚过"),
    "pat_top":        (t5_pat_top, "三重顶 / 头肩顶 / 双顶", ["三重顶", "头肩顶", "双顶", "M头", "M 头", "颈线"], "形态", "试过·没试出：照着做空和随便挑日子做空分不开；个股上只当多单减仓的提醒"),
    "pat_wedge":      (t5_pat_wedge, "上升楔形", ["楔形", "上升楔形", "rising wedge"], "形态", "没试过"),
    "pat_flag":       (t5_pat_flag, "旗形", ["旗形", "上涨旗形", "熊市旗形", "旗形整理", "flag"], "形态", "熊市旗形下破：试过·没试出；上涨旗形：没试过"),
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
