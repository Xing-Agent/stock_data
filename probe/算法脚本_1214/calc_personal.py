# -*- coding: utf-8 -*-
"""V3 小星用的个人算数（跑批-6 · 主-策略 12-15 14:30 · 设计稿《1087》第二节第 3 条）。

大白话：用户问「我这几只占得多不多」「要是跌 10% 我亏多少」「按我的规矩能买几股、止损放哪」「哪几只超了上限、要减多少」，
这几样都是算术，模型不许自己算，调这个脚本，拿到数字再写大白话。只给数，不给买卖建议。

口径（写死）：
  · 现价：data 里这只票的日线最后一根收盘；没给行情就用 params（这只持仓自己的 price，或顶层的 price）；都没有就按成本算并说明。
  · 账户总额：给了 account_value（或 capital）就用它；没给就是「持仓市值合计 + cash」，cash 也没给就只按持仓合计算，并说明。
  · 板块：只用 params 里每只持仓自己带的 sector，不自己猜；没给板块的单独算一组「没给板块」。
  · 止损没给时：用这只票日线的 14 天 ATR，进场价下方 2 倍 ATR，照实说是估的（同 tools_account）。
  · 股数一律往下取整；要减的股数往上取整（减完才确实回到上限内）。
  · 「今天」= 行情最后一根 K 线；不看电脑时间，不用随机数。同样的输入，每次结果一样。

params：
  calc            算哪一样：concentration（集中度）、scenario（假设涨跌）、size（按规则算股数和止损）、over_limit（超上限）
  positions       持仓：一串 {symbol 代码, shares 股数, cost 成本价（也认 entry）, price 现价（可不给）, sector 板块（可不给）}
  account_value   账户总额（也认 capital）；cash 现金（没给账户总额时，用 持仓市值 + cash）
  —— scenario：move_pct 涨跌几个百分点（跌 10% 写 -10）；symbol 只动这一只（不给就是全部持仓一起动）；也可以给 moves {代码: 涨跌%}
  —— size：symbol、entry 进场价（不给就用现价）、stop 止损价（不给就按 2 倍 ATR 估）、risk_pct 每笔最多亏账户的百分之几、max_single_pct 单只最多占百分之几
  —— over_limit：max_single_pct 单只上限（%），max_sector_pct 同板块上限（%，可不给）
  as_of           只用这一天及以前的行情
data：每只票的日线，key 用代码（比如 {"NVDA": {...}, "AAPL": {...}}）；只算一只的时候也认 key 叫 market。
"""
import json, math, os, sys

try:
    import key_levels as K
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills_v2", "xing-ta-master", "scripts"))
    import key_levels as K


CALCS = {"concentration": "集中度", "scenario": "假设涨跌", "size": "按规则算股数和止损", "over_limit": "超上限"}
CALC_ALIAS = {"集中度": "concentration", "持仓集中度": "concentration", "假设涨跌": "scenario", "假设": "scenario", "压力测试": "scenario",
              "算股数": "size", "股数": "size", "按规则算股数和止损": "size", "超上限": "over_limit", "超了": "over_limit"}
TOP_KEYS = ("calc", "positions", "account_value", "capital", "cash", "move_pct", "symbol", "moves", "entry", "stop", "price",
            "risk_pct", "max_single_pct", "max_sector_pct", "as_of", "tool")
POS_KEYS = ("symbol", "shares", "cost", "entry", "price", "sector", "name")
例子 = '{"calc": "concentration", "positions": [{"symbol": "NVDA", "shares": 100, "cost": 120, "sector": "半导体"}], "cash": 20000}'
ATR_N, ATR_MULT = 14, 2.0
固定标识 = "以上由固定脚本计算，同样的问题每次结果相同。"


def r2(x):
    return None if x is None else round(float(x), 2)


def usd(x):
    return ("-$" if x < 0 else "$") + "{:,.2f}".format(abs(x))


def pc(x, nd=1):
    return ("%." + str(nd) + "f%%") % (x * 100)


def spc(x, nd=1):
    return ("%+." + str(nd) + "f%%") % (x * 100)


def _f(v, name):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError("「%s」要是数字，现在是 %r" % (name, v))
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("「%s」不是有效数字" % name)
    return x


# ---------------------------------------------------------------- 行情
def _bars_for(d, sym, only_one):
    """从 data 里找这只票的日线：key 是代码（不分大小写）；只算一只时也认 market。返回复权后的日线或 []。"""
    want = str(sym).upper()
    for k, v in d.items():
        if str(k).upper() == want and isinstance(v, dict) and v.get("bars"):
            b, _ = K.adjust_for_splits(v["bars"], v.get("actions")); return b
    if only_one and isinstance(d.get("market"), dict) and d["market"].get("bars"):
        v = d["market"]; b, _ = K.adjust_for_splits(v["bars"], v.get("actions")); return b
    return []


def _cut(bars, as_of):
    bars = [b for b in bars if b.get("close") and b["close"] > 0]
    if as_of:
        bars = [b for b in bars if b["date"][:10] <= str(as_of)[:10]]
    return bars


def _atr(bars, n=ATR_N):
    if len(bars) < n + 1:
        return None
    trs = []
    for i in range(len(bars) - n, len(bars)):
        h, l, pcl = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(h - l, abs(h - pcl), abs(l - pcl)))
    return sum(trs) / n


# ---------------------------------------------------------------- 持仓
def _positions(p, d):
    raw = p.get("positions")
    if raw in (None, "", []):
        return None, "没给持仓（positions）。"
    if isinstance(raw, str):
        raw = json.loads(raw)
    if isinstance(raw, dict):
        raw = [dict(v, symbol=k) if isinstance(v, dict) else {"symbol": k, "shares": v} for k, v in raw.items()]
    syms = [str(x.get("symbol", "")).upper() for x in raw if isinstance(x, dict)]
    only_one = len(set(syms)) == 1
    out = []; notes = []; dates = set()
    for i, x in enumerate(raw):
        if not isinstance(x, dict):
            raise ValueError("持仓第 %d 条不是 {代码, 股数, 成本} 这种格式" % (i + 1))
        bad = [k for k in x if k not in POS_KEYS]
        if bad:
            raise KeyError("持仓里不认识的名字：%s。每只持仓认的：%s。" % ("、".join(bad), "、".join(POS_KEYS)))
        sym = str(x.get("symbol") or "").upper().strip()
        if not sym:
            raise ValueError("持仓第 %d 条没写代码（symbol）" % (i + 1))
        sh = _f(x.get("shares"), sym + " 的股数")
        cost = x.get("cost", x.get("entry"))
        cost = _f(cost, sym + " 的成本") if cost not in (None, "") else None
        bars = _cut(_bars_for(d, sym, only_one), p.get("as_of"))
        if bars:
            px, src = bars[-1]["close"], "日线 %s 收盘" % bars[-1]["date"][:10]; dates.add(bars[-1]["date"][:10])
        elif x.get("price") not in (None, ""):
            px, src = _f(x["price"], sym + " 的现价"), "你给的现价"
        elif cost is not None:
            px, src = cost, "没有现价，按成本算"
            notes.append("%s 没有行情也没给现价，按成本 %s 算。" % (sym, usd(cost)))
        else:
            raise ValueError("%s 没有行情、没给现价、也没给成本，没法算市值" % sym)
        out.append({"symbol": sym, "shares": sh, "cost": cost, "price": px, "price_from": src, "value": sh * px,
                    "sector": (str(x["sector"]).strip() or None) if x.get("sector") not in (None, "") else None, "bars": bars})
    # 同一个代码写了几条：合成一条（股数相加，成本按股数加权）
    merged = {}
    for x in out:
        m = merged.get(x["symbol"])
        if m is None:
            merged[x["symbol"]] = dict(x)
        else:
            tot = m["shares"] + x["shares"]
            if m["cost"] is not None and x["cost"] is not None and tot:
                m["cost"] = (m["cost"] * m["shares"] + x["cost"] * x["shares"]) / tot
            m["shares"] = tot; m["value"] = tot * m["price"]; m["sector"] = m["sector"] or x["sector"]
            notes.append("%s 写了不止一条，合成一条算（股数相加）。" % x["symbol"])
    if len(dates) > 1:
        notes.append("几只票的行情不是同一天的（%s 到 %s）。" % (min(dates), max(dates)))
    return list(merged.values()), " ".join(notes)


def _account(p, pos):
    hold = sum(x["value"] for x in pos)
    av = p.get("account_value", p.get("capital"))
    if av not in (None, ""):
        av = _f(av, "账户总额")
        note = "" if av >= hold else "你给的账户总额 %s 比持仓市值合计 %s 还小，请核一下。" % (usd(av), usd(hold))
        return av, "你给的账户总额", note
    if p.get("cash") not in (None, ""):
        c = _f(p["cash"], "现金")
        return hold + c, "持仓市值合计 + 现金 %s" % usd(c), ""
    return hold, "只按持仓市值合计（没给现金和账户总额）", "没给现金和账户总额，占比都是占「持仓合计」的，不是占整个账户的。"


# ---------------------------------------------------------------- ① 集中度
def concentration(p, d):
    pos, note = _positions(p, d)
    if pos is None:
        return _need(note)
    acct, acct_src, n2 = _account(p, pos)
    pos.sort(key=lambda x: (-x["value"], x["symbol"]))
    rows = [{"代码": x["symbol"], "股数": x["shares"], "现价": r2(x["price"]), "现价从哪来": x["price_from"], "市值": r2(x["value"]),
             "占比": pc(x["value"] / acct), "板块": x["sector"] or "没给"} for x in pos]
    top3 = pos[:3]; t3 = sum(x["value"] for x in top3)
    sec = {}
    for x in pos:
        sec.setdefault(x["sector"] or "没给板块", []).append(x)
    srows = sorted(({"板块": k, "几只": len(v), "市值": r2(sum(y["value"] for y in v)), "占比": pc(sum(y["value"] for y in v) / acct),
                     "_v": sum(y["value"] for y in v), "代码": [y["symbol"] for y in v]} for k, v in sec.items()), key=lambda r: (-r["_v"], r["板块"]))
    for r in srows: r.pop("_v")
    big = pos[0]
    zh = "持仓集中度（账户总额 %s，%s）：一共 %d 只。最大的是 %s，占 %s；前三只（%s）合计占 %s。" % (
        usd(acct), acct_src, len(pos), big["symbol"], pc(big["value"] / acct), "、".join(x["symbol"] for x in top3), pc(t3 / acct))
    with_sec = [r for r in srows if r["板块"] != "没给板块"]
    if with_sec:
        zh += "按板块：" + "；".join("%s %d 只占 %s" % (r["板块"], r["几只"], r["占比"]) for r in with_sec) + "。"
    if any(r["板块"] == "没给板块" for r in srows):
        r = [r for r in srows if r["板块"] == "没给板块"][0]
        zh += "有 %d 只没给板块（%s），合计占 %s，没算进任何板块。" % (r["几只"], "、".join(r["代码"]), r["占比"])
    zh += "大白话：%s" % ("钱主要压在 %s 这一只上。" % big["symbol"] if big["value"] / acct >= 0.4 else
                        ("前三只占了大头。" if t3 / acct >= 0.6 else "比较分散，没有一只特别重。"))
    en = "Concentration (account %s): %d holdings; the largest is %s at %s; the top three add up to %s." % (usd(acct), len(pos), big["symbol"], pc(big["value"] / acct), pc(t3 / acct))
    return _out({"账户总额": r2(acct), "账户总额从哪来": acct_src, "每只": rows, "前三只合计占": pc(t3 / acct), "按板块": srows}, zh, en, note, n2)


# ---------------------------------------------------------------- ② 假设涨跌
def scenario(p, d):
    pos, note = _positions(p, d)
    if pos is None:
        return _need(note)
    acct, acct_src, n2 = _account(p, pos)
    moves = {}
    if p.get("moves") not in (None, ""):
        mv = p["moves"] if isinstance(p["moves"], dict) else json.loads(p["moves"])
        moves = {str(k).upper(): _f(v, "%s 的涨跌" % k) / 100.0 for k, v in mv.items()}
        what = "按你给的每只涨跌"
    elif p.get("move_pct") not in (None, ""):
        m = _f(p["move_pct"], "move_pct") / 100.0
        if p.get("symbol"):
            moves = {str(p["symbol"]).upper(): m}; what = "%s%s %s" % (str(p["symbol"]).upper(), "涨" if m >= 0 else "跌", pc(abs(m), 0))
        else:
            moves = {x["symbol"]: m for x in pos}; what = "全部持仓都%s %s" % ("涨" if m >= 0 else "跌", pc(abs(m), 0))
    else:
        return _need("没说涨跌多少：给 move_pct（跌 10% 写 -10），想只动一只再加 symbol；或者给 moves（每只各涨跌多少）。")
    miss = [s for s in moves if s not in {x["symbol"] for x in pos}]
    if miss:
        return _need("你说的 %s 不在持仓里。" % "、".join(miss))
    rows = []; tot = 0.0
    for x in sorted(pos, key=lambda x: (-x["value"], x["symbol"])):
        if x["symbol"] not in moves:
            continue
        ch = x["value"] * moves[x["symbol"]]; tot += ch
        rows.append({"代码": x["symbol"], "涨跌": spc(moves[x["symbol"]], 1), "市值从": r2(x["value"]), "变成": r2(x["value"] + ch), "账户多少钱": r2(ch)})
    zh = "假设%s：账户%s %s，是账户总额 %s 的 %s。" % (what, "多" if tot >= 0 else "少", usd(abs(tot)), usd(acct), spc(tot / acct, 2))
    if len(rows) > 1:
        zh += "其中" + "，".join("%s %s" % (r["代码"], usd(r["账户多少钱"])) for r in rows[:5]) + ("，其余 %d 只见明细" % (len(rows) - 5) if len(rows) > 5 else "") + "。"
    if not p.get("symbol") and p.get("moves") in (None, "") and len(pos) > 1:
        zh += "这是按每只都涨跌同样幅度算的，没按各只和大盘的联动程度折算；真碰上大盘跌这么多，个股可能跌得更多或更少。"
    en = "If %s: the account changes by %s, %s of %s." % (what, usd(tot), spc(tot / acct, 2), usd(acct))
    return _out({"账户总额": r2(acct), "账户总额从哪来": acct_src, "账户变多少钱": r2(tot), "账户变百分之几": spc(tot / acct, 2), "每只": rows}, zh, en, note, n2)


# ---------------------------------------------------------------- ③ 按规则算股数和止损
def size(p, d):
    sym = str(p.get("symbol") or "").upper()
    if not sym:
        return _need("没说算哪只（symbol）。")
    rp = p.get("risk_pct"); mp = p.get("max_single_pct")
    if rp in (None, "") and mp in (None, ""):
        return _need("没给你的规则：每笔最多亏账户的百分之几（risk_pct），单只最多占百分之几（max_single_pct），至少给一条。")
    pos = []; note = ""
    if p.get("positions") not in (None, "", []):
        pos, note = _positions(p, d)
    if p.get("account_value", p.get("capital")) in (None, "") and p.get("cash") in (None, "") and not pos:
        return _need("没给账户总额（account_value）。按规则算股数要知道账户多大。")
    acct, acct_src, n2 = _account(p, pos)
    only_one = not pos or all(x["symbol"] == sym for x in pos)
    bars = _cut(_bars_for(d, sym, only_one), p.get("as_of"))
    have = next((x for x in pos if x["symbol"] == sym), None)
    if p.get("entry") not in (None, ""):
        entry, esrc = _f(p["entry"], "进场价"), "你给的进场价"
    elif bars:
        entry, esrc = bars[-1]["close"], "按现价，日线 %s 收盘" % bars[-1]["date"][:10]
    elif p.get("price") not in (None, ""):
        entry, esrc = _f(p["price"], "price"), "按你给的现价"
    elif have is not None:
        entry, esrc = have["price"], "按持仓里的价（%s）" % have["price_from"]
    else:
        return _need("没有进场价：给 entry，或者给这只票的日线。")
    if p.get("stop") not in (None, ""):
        stop, ssrc, est = _f(p["stop"], "止损价"), "你给的止损", False
    else:
        a = _atr(bars)
        if a is None:
            return _need("没给止损，也没有够 15 根的日线来估（要用 14 天 ATR 的 2 倍估）。给 stop，或者给这只票的日线。")
        stop, ssrc, est = entry - ATR_MULT * a, "估的：进场价下方 2 倍 ATR，14 天 ATR %s，日线到 %s" % (usd(a), bars[-1]["date"][:10]), True
    if stop >= entry:
        return _need("止损 %s 不在进场价 %s 下面（这里只算做多）。" % (usd(stop), usd(entry)))
    risk_ps = entry - stop
    have_v = have["shares"] * entry if have else 0.0
    cand = {}; why = {}
    if rp not in (None, ""):
        rp = _f(rp, "risk_pct"); budget = acct * rp / 100.0; k = "每笔最多亏 %s%%" % _g(rp)
        cand[k] = int(math.floor(budget / risk_ps + 1e-9)); why[k] = "最多亏 %s" % usd(budget)
    if mp not in (None, ""):
        mp = _f(mp, "max_single_pct"); room = acct * mp / 100.0 - have_v; k = "单只最多占 %s%%" % _g(mp)
        cand[k] = max(0, int(math.floor(room / entry + 1e-9)))
        why[k] = "上限 %s%s" % (usd(acct * mp / 100.0), "，已经拿着 %s 股约 %s" % (_g(have["shares"]), usd(have_v)) if have else "")
    rule = min(cand, key=lambda k: (cand[k], k)); n = cand[rule]
    maxloss = n * risk_ps
    num = {"代码": sym, "账户总额": r2(acct), "账户总额从哪来": acct_src, "进场价": r2(entry), "进场价从哪来": esrc, "止损": r2(stop), "止损从哪来": ssrc,
           "止损是估的": est, "每股风险": r2(risk_ps), "每条规则允许的股数": cand, "取更小的": n, "卡住的是哪条": rule,
           "照这个股数，碰到止损最多亏": r2(maxloss), "占账户": pc(n * entry / acct, 2) if acct else None}
    zh = "%s 按你的规则：进场 %s（%s）；止损 %s（%s）；每股风险 %s。" % (sym, usd(entry), esrc, usd(stop), ssrc, usd(risk_ps))
    zh += "按每条规则：" + "；".join("%s（%s）最多 %s 股" % (k, why[k], "{:,}".format(v)) for k, v in cand.items()) + "。"
    if n <= 0:
        zh += "两条里更小的是 0 股（卡住的是「%s」），按你的规则这笔现在买不了。" % rule
    else:
        zh += "取更小的：%s 股（卡住的是「%s」），约占账户 %s；碰到止损最多亏 %s。" % ("{:,}".format(n), rule, pc(n * entry / acct, 2), usd(maxloss))
    if est:
        zh += "止损是按 2 倍 ATR 估的，不是你定的；你有自己的止损价就告诉我，重算。"
    en = "%s: entry %s, stop %s%s; the rules allow %s shares (binding rule: %s); max loss at the stop %s." % (
        sym, usd(entry), usd(stop), " (estimated at 2 x ATR)" if est else "", n, "risk per trade" if rule.startswith("每笔") else "single-position cap", usd(maxloss))
    return _out(num, zh, en, note, n2)


# ---------------------------------------------------------------- ④ 超上限
def over_limit(p, d):
    pos, note = _positions(p, d)
    if pos is None:
        return _need(note)
    if p.get("max_single_pct") in (None, "") and p.get("max_sector_pct") in (None, ""):
        return _need("没给上限：单只最多占百分之几（max_single_pct），同板块最多占百分之几（max_sector_pct，可不给）。")
    acct, acct_src, n2 = _account(p, pos)
    num = {"账户总额": r2(acct), "账户总额从哪来": acct_src}; zh = "按你的上限（账户总额 %s）：" % usd(acct); parts = []
    if p.get("max_single_pct") not in (None, ""):
        mp = _f(p["max_single_pct"], "max_single_pct"); cap = acct * mp / 100.0; over = []
        for x in sorted(pos, key=lambda x: (-x["value"], x["symbol"])):
            if x["value"] > cap + 1e-9:
                cut = int(math.ceil((x["value"] - cap) / x["price"] - 1e-9))
                over.append({"代码": x["symbol"], "占比": pc(x["value"] / acct), "超出": pc((x["value"] - cap) / acct), "超出多少钱": r2(x["value"] - cap),
                             "要减几股才回到上限内": cut, "减完占": pc((x["value"] - cut * x["price"]) / acct), "按的现价": r2(x["price"])})
        num["单只上限"] = "%s%%" % _g(mp); num["超了单只上限的"] = over
        if over:
            parts.append("单只上限 %s%%，超了 %d 只：" % (_g(mp), len(over)) + "；".join(
                "%s 占 %s，超 %s，按现价 %s 大约减 %s 股回到上限内" % (o["代码"], o["占比"], o["超出"], usd(o["按的现价"]), "{:,}".format(o["要减几股才回到上限内"])) for o in over))
        else:
            parts.append("单只上限 %s%%，没有一只超（最大的 %s 占 %s）" % (_g(mp), max(pos, key=lambda x: (x["value"], x["symbol"]))["symbol"], pc(max(x["value"] for x in pos) / acct)))
    if p.get("max_sector_pct") not in (None, ""):
        sp = _f(p["max_sector_pct"], "max_sector_pct"); cap = acct * sp / 100.0; sec = {}
        for x in pos:
            if x["sector"]:
                sec.setdefault(x["sector"], []).append(x)
        so = []
        for k in sorted(sec, key=lambda k: (-sum(y["value"] for y in sec[k]), k)):
            v = sum(y["value"] for y in sec[k])
            if v > cap + 1e-9:
                so.append({"板块": k, "代码": [y["symbol"] for y in sec[k]], "占比": pc(v / acct), "超出": pc((v - cap) / acct), "超出多少钱": r2(v - cap)})
        num["同板块上限"] = "%s%%" % _g(sp); num["超了同板块上限的"] = so
        nos = [x["symbol"] for x in pos if not x["sector"]]
        if nos: num["没给板块的（没算）"] = nos
        if so:
            parts.append("同板块上限 %s%%，超了：" % _g(sp) + "；".join("%s（%s）占 %s，超 %s，约 %s" % (s["板块"], "、".join(s["代码"]), s["占比"], s["超出"], usd(s["超出多少钱"])) for s in so))
        else:
            parts.append("同板块上限 %s%%，没有板块超" % _g(sp))
        if nos:
            parts.append("没给板块的 %s 没算进板块" % "、".join(nos))
    zh += "；".join(parts) + "。只是按上限算的数，减不减、减哪只你自己定。"
    en = "Against your caps (account %s): %s over the single-position cap." % (usd(acct), len(num.get("超了单只上限的", [])))
    return _out(num, zh, en, note, n2)


# ---------------------------------------------------------------- 外壳
def _g(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def _need(msg):
    return {"error": msg, "怎么办": "把缺的补上再调。正确的例子：" + 例子}


def _out(num, zh, en, *notes):
    n = " ".join(x for x in notes if x)
    if n:
        zh += "（" + n + "）"; num["提醒"] = n
    return {"算出来的": num, "中文": zh + 固定标识, "English": en + " Computed by a fixed script: the same question always gives the same result."}


def _main(data, params=None):
    p = K._as_params(params)
    bad = [k for k in p if k not in TOP_KEYS]
    if bad:
        return {"error": "不认识的参数名：%s。认得的：%s。" % ("、".join(bad), "、".join(x for x in TOP_KEYS if x != "tool")), "怎么办": "照认得的名字重传，不要猜。正确的例子：" + 例子}
    c = str(p.get("calc") or "").strip()
    c = CALC_ALIAS.get(c, c.lower())
    if c not in CALCS:
        return {"error": "不认识的算法「%s」。能算的：%s。" % (p.get("calc"), "、".join("%s（%s）" % (k, v) for k, v in CALCS.items())), "怎么办": "正确的例子：" + 例子}
    d = K._as_data(data) if data not in (None, "", {}, []) else {}
    if isinstance(d, dict): d.pop("_from_refs", None)
    try:
        return {"concentration": concentration, "scenario": scenario, "size": size, "over_limit": over_limit}[c](p, d or {})
    except KeyError as e:
        return {"error": str(e).strip("'\""), "怎么办": "照认得的名字重传。正确的例子：" + 例子}
    except ValueError as e:
        return {"error": str(e), "怎么办": "把这一项改对再调。"}


def main(data, params=None):
    try:
        return _main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就明说这次没算出来，不要自己算。"}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin), json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
