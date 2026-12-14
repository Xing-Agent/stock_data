# -*- coding: utf-8 -*-
"""收益和涨跌的算术（跑批-4 · 2026-12-14 · 《1073》）。平台 execute_python 用，入口 main(data, params)，接口照 tool_calc.py。

同样的输入，跑多少遍都是同一个结果：不用随机数，不用当前时间——「今天」一律是数据里最后一根日线的日期。

data（和 tool_calc.py 一样，引用前面查好的行情也行）：
  data["market"]   这只票的日线（必须有）：bars（date, open, high, low, close, volume），actions（拆股 split、分红 dividend）
  data["compare"]  只有「对比」才要：另一只票的日线，格式一样（也认 "market2"、"benchmark"、"index"）

params：
  calc     要算什么（中文英文都认）：
           "涨跌" / "change"   某段时间涨跌多少、年化、最深回撤（年化、回撤也走这一项）
           "拿N天" / "hold"    某天买入、拿 N 个交易日卖出赚多少
           "定投" / "dca"      每月定投固定金额到现在值多少
           "对比" / "compare"  两只票同一段时间比
           "一笔" / "trade"    一笔买卖的盈亏和盈亏比（不用日线也能算）
           "list"              列出能算什么
  period   时间段："5y"（过去五年）、"1y"、"6m"、"3m"、"ytd"（今年以来）、"max"（全部数据）；也认「过去五年」「5年」「半年」这类中文
  start / end   起止日期（"2020-03-23"）；给了 start 就不看 period
  symbol / symbol2   票的代码，只用来写话
  拿N天：buy_date、n、buy_at（"close" 默认 / "open"）
  定投：amount（每月投多少，默认 1000）；从 start 或 period 的头一个月起，到最后一根日线
  一笔：entry、exit（不给就用最后收盘）、shares、stop、target、fee_pct（每次买卖扣多少 %，默认 0）、side（"long" 默认 / "short"）
  as_of    只用到这一天为止的日线

口径（写死，每次都在输出里交代）：
  · 价格先按拆股复权；有分红数据就再按分红复权（分红再投进去），两种涨跌都给；没有分红数据就只算价格涨跌，并照实说。
  · 「过去 N 年」= 最后一根日线往前数整 N 年的那一天，那天不是交易日就取之后第一个交易日；起点、终点都用收盘价。
  · 「今年以来」的起点 = 去年最后一个交易日的收盘（和行情网站、券商一样）。
  · 年化 =（1 + 总涨跌）^（365.25 ÷ 起止相隔的日历天数）− 1。
  · 最深回撤 = 这段时间里收盘价从前高往下跌得最深的一次，写明前高日期、最低日期、有没有涨回前高。
  · 拿 N 天：买入那天算第 1 天，第 N 个交易日收盘卖；买入价默认用买入那天收盘（可改开盘）。
  · 定投：每个月第一个交易日按收盘价买，可以买零股；钱一次投完，不留现金；不扣手续费。年化用内部收益率（按每笔钱投进去的日子算）。
  · 不扣滑点和手续费（「一笔」里可以自己传 fee_pct）。
"""
import json, os, sys, math, datetime as _dt

try:
    import key_levels as K
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills_v2", "xing-ta-master", "scripts"))
    import key_levels as K


# ---------------------------------------------------------------- 小工具
def r2(x):
    return None if x is None else round(float(x), 2)


def r4(x):
    return None if x is None else round(float(x), 4)


def pct(x):
    return None if x is None else "%s%%" % format(round(x * 100, 2), ".2f")


def usd(x):
    return ("-$" if x < 0 else "$") + "{:,.2f}".format(abs(x))


def _d(s):
    return _dt.date(int(s[:4]), int(s[5:7]), int(s[8:10]))


def _minus(day, years=0, months=0):
    """日历上往前数 years 年 months 个月；那天不存在（比如 2 月 29 日）就往前退到这个月最后一天。"""
    y, m = day.year - years, day.month - months
    while m <= 0:
        m += 12; y -= 1
    dd = day.day
    while True:
        try:
            return _dt.date(y, m, dd)
        except ValueError:
            dd -= 1


_ZH_N = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _period(p, last):
    """返回 (起始日期, 说法)。"""
    s = str(p or "").strip().lower().replace(" ", "")
    if s in ("", "max", "all", "全部", "全部数据", "上市以来"):
        return None, "全部数据"
    if s in ("ytd", "今年", "今年以来"):
        return "YTD", "今年以来"
    if s in ("半年", "过去半年"):
        return _minus(last, months=6), "过去半年"
    for zh, n in _ZH_N.items():
        s = s.replace(zh, str(n))
    s = s.replace("过去", "").replace("最近", "").replace("近", "")
    num = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    try:
        n = float(num) if num else 1.0
    except ValueError:
        n = 1.0
    if any(x in s for x in ("y", "年")):
        yrs = int(n); mos = int(round((n - yrs) * 12))
        return _minus(last, years=yrs, months=mos), "过去 %s 年" % (int(n) if n == int(n) else n)
    if any(x in s for x in ("m", "月")):
        return _minus(last, months=int(n)), "过去 %d 个月" % int(n)
    if any(x in s for x in ("w", "周")):
        return last - _dt.timedelta(days=7 * int(n)), "过去 %d 周" % int(n)
    raise ValueError("period")


def _first_on_or_after(bars, day):
    for i, b in enumerate(bars):
        if _d(b["date"]) >= day:
            return i
    return None


def _last_on_or_before(bars, day):
    j = None
    for i, b in enumerate(bars):
        if _d(b["date"]) <= day:
            j = i
        else:
            break
    return j


def _load(mk, as_of):
    """拆股复权，再按分红复权。返回 (价格复权的日线, 含分红的收盘价序列 or None, 分红几次, 拆股几次)。"""
    raw = sorted(K._clean(mk.get("bars")), key=lambda b: b["date"])
    acts = mk.get("actions") or []
    daily, _ = K.adjust_for_splits(raw, acts)
    if as_of:
        daily = [b for b in daily if b["date"][:10] <= str(as_of)[:10]]
    nsplit = sum(1 for e in acts if isinstance(e, dict) and e.get("action_type") == "split" and e.get("split_coefficient") not in (None, 1, 1.0))
    divs = sorted(((str(e.get("effective_date"))[:10], float(e.get("cash_amount") or 0)) for e in acts
                   if isinstance(e, dict) and e.get("action_type") == "dividend" and e.get("effective_date") and float(e.get("cash_amount") or 0) > 0))
    has_div_data = isinstance(mk.get("actions"), (list, tuple))   # 带了公司行动数据（哪怕这段时间一次分红都没有）
    if not has_div_data:
        return daily, None, 0, nsplit
    # 分红因子用没复权的收盘价算（比例和拆股无关）：除息日那天的收益算成（收盘 + 每股分红）÷ 前一天收盘，
    # 等于把除息日以前的价格都乘上 收盘 ÷（收盘 + 每股分红）
    raw_close = {b["date"][:10]: b["close"] for b in raw}; rd = sorted(raw_close)
    fac = [1.0] * len(daily); dates = [b["date"][:10] for b in daily]; used = 0
    for ex, cash in divs:
        k = next((x for x in rd if x >= ex), None)
        if k is None or raw_close[k] <= 0:
            continue
        f = raw_close[k] / (raw_close[k] + cash); used += 1
        for i, dd in enumerate(dates):
            if dd < ex:
                fac[i] *= f
    tr = [b["close"] * f for b, f in zip(daily, fac)]
    return daily, tr, used, nsplit


def _jumps(daily):
    out = []
    for a, b in zip(daily, daily[1:]):
        if a["close"] > 0:
            ch = b["close"] / a["close"] - 1
            if ch <= -0.4 or ch >= 1.0:
                out.append((b["date"][:10], ch))
    return out


def _mdd(dates, closes):
    peak = closes[0]; pi = 0; best = (0.0, 0, 0)
    for i, c in enumerate(closes):
        if c > peak:
            peak = c; pi = i
        dd = c / peak - 1
        if dd < best[0]:
            best = (dd, pi, i)
    dd, pi, ti = best
    rec = None
    if dd < 0:
        for i in range(ti + 1, len(closes)):
            if closes[i] >= closes[pi]:
                rec = i; break
    return dd, pi, ti, rec


def _window(daily, p, last_day):
    if p.get("start"):
        sday = _d(str(p["start"])); how = "从 %s 起" % str(p["start"])[:10]
    else:
        sday, how = _period(p.get("period"), last_day)
    eday = _d(str(p["end"])) if p.get("end") else last_day
    notes = []
    i1 = _last_on_or_before(daily, eday)
    if sday == "YTD":                         # 今年以来：起点 = 去年最后一个交易日的收盘（行情网站、券商都这么算）
        jan1 = _dt.date(last_day.year, 1, 1)
        i0 = _last_on_or_before(daily, jan1 - _dt.timedelta(days=1))
        if i0 is None:
            i0 = 0; notes.append("数据里没有去年最后一个交易日，起点只能用今年第一个交易日 %s 的收盘。" % daily[0]["date"][:10])
        return i0, i1, jan1, how, notes
    i0 = 0 if sday is None else _first_on_or_after(daily, sday)
    if sday is not None and _d(daily[0]["date"]) > sday:
        notes.append("数据只从 %s 开始，比要的起点 %s 晚，起点只能用 %s。" % (daily[0]["date"][:10], sday.isoformat(), daily[0]["date"][:10]))
        i0 = 0
    return i0, i1, sday, how, notes


def _caliber(has_tr):
    return "算法：价格按拆股复权%s；起点、终点都用收盘价；年化 =（1 + 总涨跌）^（365.25 ÷ 相隔日历天数）− 1；不扣手续费。" % (
        "，「含分红」再按分红复权（分红再投进去）" if has_tr else "；没拿到分红数据，只算价格涨跌")


# ---------------------------------------------------------------- 1. 涨跌、年化、回撤
def calc_change(daily, tr, p, ndiv, sym, extra_notes):
    last_day = _d(daily[-1]["date"])
    i0, i1, sday, how, notes = _window(daily, p, last_day)
    if i0 is None or i1 is None or i1 <= i0:
        return {"error": "这段时间里没有日线", "怎么办": "检查起止日期，或者重取覆盖这段时间的日线。"}
    sub = daily[i0:i1 + 1]; dates = [b["date"][:10] for b in sub]; cl = [b["close"] for b in sub]
    days = (_d(dates[-1]) - _d(dates[0])).days
    pr = cl[-1] / cl[0] - 1; ann = (1 + pr) ** (365.25 / days) - 1 if days >= 30 and pr > -1 else None
    trr = tann = None
    if tr is not None:
        t = tr[i0:i1 + 1]; trr = t[-1] / t[0] - 1; tann = (1 + trr) ** (365.25 / days) - 1 if days >= 30 and trr > -1 else None
    base = tr[i0:i1 + 1] if tr is not None else cl
    dd, pi, ti, rec = _mdd(dates, base)
    num = {"起点": {"日期": dates[0], "收盘": r2(cl[0])}, "终点": {"日期": dates[-1], "收盘": r2(cl[-1])}, "相隔日历天数": days, "交易日数": len(sub),
           "价格涨跌": pct(pr), "价格年化": pct(ann), "含分红涨跌": pct(trr), "含分红年化": pct(tann), "这段时间分红次数": ndiv if tr is not None else None,
           "最深回撤": pct(dd), "回撤前高日期": dates[pi], "回撤最低日期": dates[ti], "涨回前高的日期": dates[rec] if rec is not None else ("还没涨回" if dd < 0 else None)}
    main_r, main_a = (trr, tann) if trr is not None else (pr, ann)
    zh = "%s%s（%s 到 %s，%d 个交易日）%s%s" % (sym, how, dates[0], dates[-1], len(sub), "含分红一共" if trr is not None else "一共", ("涨了 " + pct(main_r)) if main_r >= 0 else ("跌了 " + pct(-main_r)))
    if main_a is not None:
        zh += "，折成每年 %s" % pct(main_a)
    zh += "。"
    if trr is not None and ndiv == 0:
        zh += "这段时间没有分红，含分红和只看价格一样（%s 到 %s）。" % (usd(cl[0]), usd(cl[-1]))
    elif trr is not None:
        zh += "只看价格是 %s（%s 到 %s）。" % (pct(pr), usd(cl[0]), usd(cl[-1]))
    else:
        zh += "价格从 %s 到 %s。" % (usd(cl[0]), usd(cl[-1]))
    if days < 30:
        zh += "时间不到一个月，不折算年化。"
    if dd < 0:
        zh += "中间最深跌过 %s：从 %s 的高点跌到 %s，%s。" % (pct(-dd), dates[pi], dates[ti], ("%s 涨回前高" % dates[rec]) if rec is not None else "到最后一根日线还没涨回前高")
    else:
        zh += "这段时间没有比前高更低的收盘。"
    zh += "".join(notes + extra_notes) + _caliber(tr is not None)
    en = "%s %s to %s: %s total%s; max drawdown %s (%s to %s)." % (sym or "This stock", dates[0], dates[-1], pct(main_r), (", %s a year" % pct(main_a)) if main_a is not None else "", pct(dd), dates[pi], dates[ti])
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 2. 拿 N 天
def calc_hold(daily, tr, p, ndiv, sym, extra_notes):
    if not p.get("buy_date") or not p.get("n"):
        return {"error": "缺买入日期或拿几天", "怎么办": "传 buy_date（例如 \"2020-03-23\"）和 n（拿几个交易日）。"}
    n = int(p["n"]); at = str(p.get("buy_at") or "close").lower()
    if n < 1:
        return {"error": "拿几天要 ≥ 1", "怎么办": "n 传 1 以上的整数；买入那天算第 1 天。"}
    i = _first_on_or_after(daily, _d(str(p["buy_date"])))
    if i is None:
        return {"error": "买入日期在数据之后", "怎么办": "检查日期，或者重取到那天为止的日线。"}
    note = [] if daily[i]["date"][:10] == str(p["buy_date"])[:10] else ["%s 不是交易日，改用之后第一个交易日 %s。" % (str(p["buy_date"])[:10], daily[i]["date"][:10])]
    j = i + n - 1
    if j >= len(daily):
        return {"error": "拿不满 %d 天：买入后数据只有 %d 个交易日" % (n, len(daily) - i), "怎么办": "改小 n，或者等数据更新。"}
    bp = daily[i]["open"] if at == "open" else daily[i]["close"]; sp = daily[j]["close"]
    r = sp / bp - 1
    tr_r = None
    if tr is not None:
        # 含分红：买入价按同一天的复权比例折算
        f_i = tr[i] / daily[i]["close"]; tr_r = (sp * tr[j] / daily[j]["close"]) / (bp * f_i) - 1
    lows = [b["low"] for b in daily[i:j + 1]]; highs = [b["high"] for b in daily[i:j + 1]]
    num = {"买入日": daily[i]["date"][:10], "买入价": r2(bp), "买入价用的是": "开盘" if at == "open" else "收盘", "卖出日（第 %d 个交易日）" % n: daily[j]["date"][:10], "卖出价（收盘）": r2(sp),
           "收益": pct(r), "含分红收益": pct(tr_r), "持有期间最低": r2(min(lows)), "持有期间最高": r2(max(highs)), "期间最多浮亏": pct(min(0.0, min(lows) / bp - 1)), "期间最多浮盈": pct(max(highs) / bp - 1)}
    main = tr_r if tr_r is not None else r
    lo_r = min(lows) / bp - 1; hi_r = max(highs) / bp - 1
    swing = ("中间最多浮亏 %s、最多浮盈 %s（按每天最低、最高价）。" % (pct(-lo_r), pct(hi_r))) if lo_r < 0 else ("中间没有跌破过买入价，最多浮盈 %s（按每天最高价）。" % pct(hi_r))
    zh = "%s%s 按%s %s 买入，买入那天算第 1 天，拿到第 %d 个交易日 %s 收盘 %s 卖出，%s%s。%s%s算法：买入那天算第 1 天，第 N 个交易日收盘卖；%s不扣手续费。" % (
        sym, daily[i]["date"][:10], "开盘价" if at == "open" else "收盘价", usd(bp), n, daily[j]["date"][:10], usd(sp), "含分红" if tr_r is not None else "", ("赚了 " + pct(main)) if main >= 0 else ("亏了 " + pct(-main)),
        swing, "".join(note + extra_notes), "价格按拆股复权；" if tr is None else "价格按拆股、分红复权；")
    en = "%s bought %s at %s, sold on trading day %d (%s) at %s: %s." % (sym or "Stock", daily[i]["date"][:10], usd(bp), n, daily[j]["date"][:10], usd(sp), pct(main))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 3. 定投
def _xirr(flows):
    """flows：[(日期, 金额)]，投入为负、最后的市值为正。二分法，结果确定。"""
    t0 = flows[0][0]
    def npv(r):
        return sum(v / (1 + r) ** ((d - t0).days / 365.25) for d, v in flows)
    lo, hi = -0.99, 10.0
    if npv(lo) * npv(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def calc_dca(daily, tr, p, ndiv, sym, extra_notes):
    amt = float(p.get("amount") or 1000); last_day = _d(daily[-1]["date"])
    i0, i1, sday, how, notes = _window(daily, p, last_day)
    if i0 is None or i1 is None or i1 <= i0:
        return {"error": "这段时间里没有日线", "怎么办": "检查起止日期，或者重取覆盖这段时间的日线。"}
    px = tr if tr is not None else [b["close"] for b in daily]
    buys = []; seen = set()
    for i in range(i0, i1 + 1):
        ym = daily[i]["date"][:7]
        if ym not in seen:
            seen.add(ym); buys.append(i)
    # 起点那个月如果起点不是这个月第一个交易日，也照样在起点那天买（第一期）
    sh = 0.0; sh_real = 0.0; flows = []; rows = []
    for i in buys:
        q = amt / px[i]; sh += q; sh_real += amt / daily[i]["close"]; flows.append((_d(daily[i]["date"]), -amt))
        rows.append({"日期": daily[i]["date"][:10], "价": r2(daily[i]["close"]), "买了几股": r4(amt / daily[i]["close"])})
    val = sh * px[i1]; inv = amt * len(buys); gain = val - inv
    flows.append((_d(daily[i1]["date"]), val)); irr = _xirr(flows)
    # 同样的总额在第一期一次买进
    lump = inv / px[buys[0]] * px[i1]
    num = {"每月投": amt, "期数": len(buys), "第一期": daily[buys[0]]["date"][:10], "最后一期": daily[buys[-1]]["date"][:10], "算到": daily[i1]["date"][:10], "总投入": r2(inv),
           "现在值": r2(val), "赚了": r2(gain), "收益率": pct(gain / inv), "年化（内部收益率）": pct(irr), "按当天价格实际买到的股数": r4(sh_real), "加上分红再买的，相当于几股（按最后收盘算）": r4(val / daily[i1]["close"]),
           "对照：同样的总额在第一期一次买进，现在值": r2(lump), "前三期": rows[:3], "最后三期": rows[-3:]}
    zh = "%s从 %s 起每月定投 %s（每个月第一个交易日按收盘价买，可以买零股），到 %s 一共投了 %d 期、%s，现在值 %s，%s %s（%s），折成年化 %s。" % (
        sym, daily[buys[0]]["date"][:10], usd(amt), daily[i1]["date"][:10], len(buys), usd(inv), usd(val), "赚了" if gain >= 0 else "亏了", usd(abs(gain)), pct(gain / inv), pct(irr) if irr is not None else "算不出")
    zh += "对照一下：同样 %s 如果在第一期一次买进，现在值 %s。" % (usd(inv), usd(lump))
    zh += "".join(notes + extra_notes) + "算法：%s每月第一个交易日收盘买；年化用内部收益率（按每笔钱投进去的日子算）；不扣手续费。" % ("价格按拆股、分红复权，分红再投进去；" if tr is not None else "价格按拆股复权，没拿到分红数据，分红没算进去；")
    en = "Investing %s a month in %s from %s to %s: %d payments, %s in, worth %s now (%s; annualized %s)." % (usd(amt), sym or "this stock", daily[buys[0]]["date"][:10], daily[i1]["date"][:10], len(buys), usd(inv), usd(val), pct(gain / inv), pct(irr))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 4. 两只票对比
def calc_compare(daily, tr, p, ndiv, sym, extra_notes, other):
    daily2, tr2, ndiv2, _ = other; sym2 = str(p.get("symbol2") or "另一只")
    d1 = {b["date"][:10]: i for i, b in enumerate(daily)}; d2 = {b["date"][:10]: i for i, b in enumerate(daily2)}
    common = sorted(set(d1) & set(d2))
    if len(common) < 20:
        return {"error": "两只票重合的交易日太少（%d 天）" % len(common), "怎么办": "两只票取同一段时间的日线再算。"}
    A = [daily[d1[x]] for x in common]; B = [daily2[d2[x]] for x in common]
    ta = [tr[d1[x]] for x in common] if tr is not None else None; tb = [tr2[d2[x]] for x in common] if tr2 is not None else None
    use_tr = ta is not None and tb is not None
    last_day = _d(common[-1])
    i0, i1, sday, how, notes = _window(A, p, last_day)
    if i0 is None or i1 is None or i1 <= i0:
        return {"error": "这段时间里两只票没有共同的日线", "怎么办": "检查起止日期。"}
    res = []
    for nm, bars, t in ((sym or "这只", A, ta), (sym2, B, tb)):
        cl = [b["close"] for b in bars[i0:i1 + 1]]; base = t[i0:i1 + 1] if use_tr else cl
        r = base[-1] / base[0] - 1; days = (_d(common[i1]) - _d(common[i0])).days
        ann = (1 + r) ** (365.25 / days) - 1 if days >= 30 and r > -1 else None
        dd, pi, ti, rec = _mdd(common[i0:i1 + 1], base)
        res.append({"票": nm, "起点收盘": r2(cl[0]), "终点收盘": r2(cl[-1]), "涨跌": pct(r), "年化": pct(ann), "最深回撤": pct(dd), "回撤前高日期": common[i0 + pi], "回撤最低日期": common[i0 + ti], "_r": r, "_dd": dd})
    diff = res[0]["_r"] - res[1]["_r"]
    num = {"起点": common[i0], "终点": common[i1], "共同交易日": i1 - i0 + 1, "口径": "含分红" if use_tr else "只算价格", "两只": [{k: v for k, v in x.items() if not k.startswith("_")} for x in res],
           "差多少（前一只减后一只，百分点）": r2(diff * 100)}
    zh = "%s（%s 到 %s，两只票都有数的 %d 个交易日）%s：%s %s%s，中间最深跌 %s；%s %s%s，中间最深跌 %s。%s比%s%s %s 个百分点。" % (
        how if how != "全部数据" else "两只票重合的全部数据", common[i0], common[i1], i1 - i0 + 1, "含分红" if use_tr else "只算价格",
        res[0]["票"], res[0]["涨跌"], ("，年化 %s" % res[0]["年化"]) if res[0]["年化"] else "", pct(-res[0]["_dd"]),
        res[1]["票"], res[1]["涨跌"], ("，年化 %s" % res[1]["年化"]) if res[1]["年化"] else "", pct(-res[1]["_dd"]),
        res[0]["票"], res[1]["票"], "多" if diff >= 0 else "少", r2(abs(diff) * 100))
    if not use_tr:
        zh += "（至少有一只没拿到分红数据，所以两只都只比价格，免得一只含分红一只不含。）"
    zh += "".join(notes + extra_notes) + "算法：只用两只票都有交易的日子；起点、终点都用收盘价；年化 =（1 + 总涨跌）^（365.25 ÷ 相隔日历天数）− 1；不扣手续费。"
    en = "%s to %s: %s %s vs %s %s (max drawdown %s vs %s)." % (common[i0], common[i1], res[0]["票"], res[0]["涨跌"], res[1]["票"], res[1]["涨跌"], res[0]["最深回撤"], res[1]["最深回撤"])
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 5. 一笔买卖
def calc_trade(p, last_close, sym):
    side = str(p.get("side") or "long").lower(); sgn = -1 if side == "short" else 1
    try:
        e = float(p["entry"])
    except (KeyError, TypeError, ValueError):
        return {"error": "缺进场价 entry", "怎么办": "传 entry（买入价）；卖出价 exit 不给就用最后一根日线的收盘。"}
    x = float(p["exit"]) if p.get("exit") not in (None, "") else last_close
    if x is None:
        return {"error": "缺卖出价 exit，也没有日线可用", "怎么办": "传 exit，或者带上日线。"}
    sh = float(p.get("shares") or 0); fee = float(p.get("fee_pct") or 0) / 100.0
    r = sgn * (x / e - 1) - 2 * fee
    num = {"方向": "做空" if sgn < 0 else "做多", "进场价": r2(e), "出场价": r2(x), "出场价来自": "你给的" if p.get("exit") not in (None, "") else "最后一根日线收盘", "每股盈亏": r2(sgn * (x - e)),
           "收益率（扣费后）": pct(r), "每次买卖扣": "%s%%" % (fee * 100)}
    zh = "%s%s：%s %s，%s %s，每股%s %s，收益率 %s" % (sym, "这笔空单" if sgn < 0 else "这笔", "卖出开仓" if sgn < 0 else "买入", usd(e), "买回平仓" if sgn < 0 else "卖出", usd(x),
                                               "赚" if sgn * (x - e) >= 0 else "亏", usd(abs(x - e)), pct(r))
    if sh:
        pnl = sh * (sgn * (x - e)) - sh * (e + x) * fee; num.update({"股数": sh, "总盈亏": r2(pnl), "投入（按进场价）": r2(sh * e)})
        zh += "；%s 股一共%s %s" % (format(sh, "g"), "赚" if pnl >= 0 else "亏", usd(abs(pnl)))
    zh += "（%s）。" % ("没扣手续费" if fee == 0 else "每次买卖扣 %s%%" % (fee * 100))
    if p.get("stop") not in (None, ""):
        st = float(p["stop"]); risk = sgn * (e - st)
        if risk <= 0:
            zh += "你给的止损 %s 在%s，没法算风险。" % (usd(st), "进场价上方" if sgn > 0 else "进场价下方")
        else:
            num.update({"止损": r2(st), "每股风险": r2(risk), "这笔赚了几倍风险": r2(sgn * (x - e) / risk)})
            zh += "止损在 %s，每股风险 %s，这笔%s相当于 %s 倍风险。" % (usd(st), usd(risk), "赚的" if sgn * (x - e) >= 0 else "亏的", r2(abs(sgn * (x - e) / risk)))
            if sh:
                lossf = sh * risk + sh * (e + st) * fee; num["碰到止损会亏"] = r2(lossf)
                zh += "%s 股碰到止损会亏 %s%s。" % (format(sh, "g"), usd(lossf), "（没算手续费）" if fee == 0 else "（含两次手续费）")
            if p.get("target") not in (None, ""):
                tg = float(p["target"]); rew = sgn * (tg - e)
                num.update({"目标": r2(tg), "每股能赚": r2(rew), "盈亏比": r2(rew / risk) if rew > 0 else None})
                zh += ("目标 %s，每股能赚 %s，盈亏比 %s 比 1。" % (usd(tg), usd(rew), r2(rew / risk))) if rew > 0 else "你给的目标 %s 在进场价%s，算不了盈亏比。" % (usd(tg), "下方" if sgn > 0 else "上方")
    zh += "算法：收益率 = %s；盈亏比 = %s。" % ("（卖出开仓价 − 买回价）÷ 卖出开仓价" if sgn < 0 else "（卖出价 − 买入价）÷ 买入价",
        "（进场 − 目标）÷（止损 − 进场）" if sgn < 0 else "（目标 − 进场）÷（进场 − 止损）")
    en = "%s trade: entry %s, exit %s, return %s." % ("Short" if sgn < 0 else "Long", usd(e), usd(x), pct(r))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 入口
CALCS = {
    "change": ("涨跌", ["涨跌", "涨了多少", "跌了多少", "年化", "回撤", "最深回撤", "change", "return", "performance", "drawdown"]),
    "hold": ("拿N天", ["拿n天", "拿几天", "持有", "hold"]),
    "dca": ("定投", ["定投", "每月", "dca"]),
    "compare": ("对比", ["对比", "比较", "compare", "vs"]),
    "trade": ("一笔", ["一笔", "盈亏", "盈亏比", "trade", "pnl"]),
}


def _find(x):
    s = str(x or "").strip().lower().replace(" ", "")
    for k, (zh, al) in CALCS.items():
        if s == k or s == zh.lower() or s in [a.lower() for a in al]:
            return k
    for k, (zh, al) in CALCS.items():
        if any(a.lower() in s for a in al):
            return k
    return None


KNOWN = {"calc", "period", "start", "end", "symbol", "symbol2", "buy_date", "n", "buy_at", "amount", "entry", "exit", "shares", "stop", "target", "fee_pct", "side", "as_of"}
TAG = "以上由固定脚本计算，同样的问题每次结果相同。"
EXAMPLES = {"涨跌": {"calc": "涨跌", "period": "5y", "symbol": "AAPL"}, "拿N天": {"calc": "拿N天", "buy_date": "2020-03-23", "n": 5},
            "定投": {"calc": "定投", "amount": 1000, "period": "5y"}, "对比": {"calc": "对比", "period": "3y", "symbol": "AAPL", "symbol2": "QQQ"},
            "一笔": {"calc": "一笔", "entry": 100, "exit": 112, "shares": 50, "stop": 95, "target": 120}}


def _main(data, params=None):
    p = K._as_params(params)
    bad = sorted(k for k in p if k not in KNOWN)
    if bad:
        return {"error": "不认识的参数名：%s" % "、".join(bad), "认得的参数名": sorted(KNOWN), "正确的例子": EXAMPLES,
                "怎么办": "把参数名改成上面认得的再调一次；不要自己换一个近似的名字，也不要去掉它凑合着算。"}
    if p.get("buy_at") not in (None, "", "open", "close"):
        return {"error": "buy_at 只认 open 或 close", "怎么办": "传 \"close\"（默认，买入那天收盘价）或 \"open\"（开盘价）。"}
    if p.get("side") not in (None, "", "long", "short"):
        return {"error": "side 只认 long 或 short", "怎么办": "做多传 \"long\"（默认），做空传 \"short\"。"}
    c = str(p.get("calc", "")).lower()
    if c in ("list", "清单", ""):
        return {"能算的": {k: v[0] for k, v in CALCS.items()}, "怎么用": "params 里传 calc（涨跌 / 拿N天 / 定投 / 对比 / 一笔），再按要算的传 period 或 start、buy_date 和 n、amount、symbol2、entry 这些。"}
    key = _find(c)
    if not key:
        return {"error": "没有叫「%s」的算法" % p.get("calc"), "能算的": [v[0] for v in CALCS.values()], "怎么办": "从上面挑一个重传。"}
    sym = (str(p.get("symbol")) + " ") if p.get("symbol") else ""
    d = K._as_data(data); d = d if isinstance(d, dict) else {}; d.pop("_from_refs", None)
    mk = d.get("market") or {}
    if key == "trade":
        last = None
        if mk.get("bars"):
            daily, _, _, _ = _load(mk, p.get("as_of")); last = daily[-1]["close"] if daily else None
        return _tag(calc_trade(p, last, sym))
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板取日线，key 叫 market，interval 用 1d，起点取到要算的那段之前，并带上公司行动（include_actions）。"}
    daily, tr, ndiv, nsplit = _load(mk, p.get("as_of"))
    if len(daily) < 2:
        return {"error": "日线不够（%d 根）" % len(daily), "怎么办": "重取一段更长的日线。"}
    extra = []
    j = _jumps(daily)
    if j:
        extra.append("提醒：%s 这%s天收盘比前一天%s，可能是拆股没调好，这段结果要打个问号。" % ("、".join(x[0] for x in j[:3]), "几" if len(j) > 1 else "一", "变动超过四成或翻倍"))
    try:
        if key == "change":
            out = calc_change(daily, tr, p, ndiv, sym, extra)
        elif key == "hold":
            out = calc_hold(daily, tr, p, ndiv, sym, extra)
        elif key == "dca":
            out = calc_dca(daily, tr, p, ndiv, sym, extra)
        else:
            o = d.get("compare") or d.get("market2") or d.get("benchmark") or d.get("index") or {}
            if not o.get("bars"):
                return {"error": "对比要两只票：没有第二只的日线", "怎么办": "再取一份日线，key 叫 compare，和 market 同一段时间。"}
            out = calc_compare(daily, tr, p, ndiv, sym.strip(), extra, _load(o, p.get("as_of")))
    except ValueError:
        return {"error": "看不懂时间段「%s」" % p.get("period"), "怎么办": "period 传 5y、1y、6m、ytd、max 这类，或者直接传 start、end 日期。"}
    if "error" not in out:
        out["算出来的"]["数据到"] = daily[-1]["date"][:10]
    return _tag(out)


def _tag(out):
    if isinstance(out, dict) and "中文" in out:
        out["中文"] = out["中文"] + TAG; out["English"] = out.get("English", "") + " Calculated by a fixed script: the same question always gives the same result."
    return out


def main(data, params=None):
    try:
        return _main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实说这次没算出来，不要自己估一个数。"}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin), json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
