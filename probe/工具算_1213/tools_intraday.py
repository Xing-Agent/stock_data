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
NEED_H1 = ("这样要看 1 小时线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日），我合成 1 小时线再算。现在只有日线，算不了。",
           "This tool needs hourly bars: add 5-minute data (intraday, last 60 trading days) and I will build the hourly chart. Daily data alone is not enough.")
NEED_M5 = ("这样要看 5 分钟线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日）。现在只有日线，算不了。",
           "This tool needs 5-minute bars (intraday, last 60 trading days). Daily data alone is not enough.")
H1_NOTE = "（1 小时线的时刻写的是那根收完的时间。）"
ALL_9_2 = "我们试过的这几样小挂件（拿过去的数据试了两轮），没有一样比「到了回踩区直接成交」好：止损能放近一点，但被扫掉的次数更多，总账没有变好。"
ALL_9_2_EN = "In our tests none of these hourly entry tweaks beat simply filling in the pullback zone: tighter stops, but more stop-outs, and no better overall."


def r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _no(name_zh, why_zh, why_en, num=None):
    return {"算出来的": num or {}, "中文": "%s：%s" % (name_zh, why_zh), "English": why_en}


def _size(ctx, entry, stop):
    cap, rp = ctx["capital"], ctx["risk_pct"]
    d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it (risk at most %s%% per trade)." % rp
    if d <= 0:
        return {}, "", ""
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": r2(cap * rp / 100.0), "每股风险": r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, buy %s shares (%s%% of the account)." % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh, en


def _t1(b):
    """1 小时线的时刻：tool_calc 合出来的 1 小时线用最后一根 5 分钟线的时间（比如 10:25），这里加 5 分钟写成「收完的时刻」（10:30）。说明那句见 H1_NOTE。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        hh, mm = int(s[11:13]), int(s[14:16]) + 5
        if mm >= 60: hh, mm = hh + 1, mm - 60
        return "%s %02d:%02d" % (s[:10], hh, mm)
    return s[:10]


def _tm(b):
    """K 线的时刻 HH:MM（认不出就 None）。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        return s[11:16]
    return None


def _sessions(m5):
    """按天分 5 分钟线。认得出 09:30 的，只留 09:30–15:59 的常规时段。返回 [(日期, [bars])]，以及是不是美股常规时段。"""
    days = {}
    for b in m5:
        days.setdefault(str(b["date"])[:10], []).append(b)
    has_open = any(_tm(b) == "09:30" for b in m5[-400:])
    out = []
    for d in sorted(days):
        bs = days[d]
        if has_open:
            bs = [b for b in bs if _tm(b) and "09:30" <= _tm(b) <= "15:59"]
        if bs:
            out.append((d, bs))
    return out, has_open


def _sma_list(c, n):
    out, s = [], 0.0
    for i, v in enumerate(c):
        s += v
        if i >= n:
            s -= c[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def _h1(ctx):
    h = ctx.get("h1") or []
    return h if len(h) >= 30 else None


# ---------------------------------------------------------------- 1 假跌破收回、二次确认
def ix_false_break2(ctx):
    nm = "假跌破收回、二次确认"
    h = _h1(ctx)
    if not h:
        return _no(nm, *NEED_H1)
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
        return _no(nm, "最近 10 个交易日（70 根 1 小时线）里没有「收盘跌破前低、3 根以内又收回」的情况，现在用不上。等出现了再算。",
                   "No close below an hourly swing low followed by a reclaim within 3 bars in the last 70 hourly bars.")
    ri, f, r, L = ev
    FL = min(b["low"] for b in h[f:r + 1])
    after = h[r + 1:]
    if any(b["close"] < FL for b in after):
        return _no(nm, "%s 那次跌破前低 %s 后收回过，但后来收盘又跌破了假跌破的最低点 %s，说明是真跌破，这次用不上。" % (_t1(h[f]), _usd(L), _usd(FL)),
                   "The reclaim failed: price later closed below the false-break low %s." % _usd(FL),
                   {"前低": r2(L), "假跌破最低点": r2(FL), "跌破那根": _t1(h[f])})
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
    num = {"前低": r2(L), "跌破那根": _t1(h[f]), "收回那根": _t1(h[r]), "假跌破最低点": r2(FL), "中间高点（进场触发价）": r2(mh),
           "回踩低点": r2(pl), "止损": r2(st), "止损离触发价": "%s%%" % r2((mh - st) / mh * 100), "1 小时 ATR": r2(a1)}
    num2, szh, sen = _size(ctx, mh, st); num.update(num2)
    if trig is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点 %s。" % (_t1(h[ti]), _usd(trig), _usd(mh))
        if ti < n - 1:
            state += "（是 %d 根以前的事，现价 %s，追进去止损就远了，按触发价算的风险会偏小。）" % (n - 1 - ti, _usd(h[-1]["close"]))
    elif pl is None:
        state = "收回以后还没出现回踩。规矩是等它回踩、不再破 %s，再收盘站上中间高点 %s 才进。" % (_usd(FL), _usd(mh))
    else:
        state = "已经回踩到 %s，没破假跌破的最低点 %s。等哪根 1 小时线收盘站上中间高点 %s 就进。" % (_usd(pl), _usd(FL), _usd(mh))
    zh = "%s：%s 那根 1 小时线收盘跌破前低 %s，%s 那根收回，假跌破的最低点是 %s。%s止损放在假跌破最低点下面一点，%s（离触发价 %s）。%s %s" % (
        nm + H1_NOTE, _t1(h[f]), _usd(L), _t1(h[r]), _usd(FL), state, _usd(st), num["止损离触发价"], szh, ALL_9_2)
    en = "False break with confirmation: broke %s, reclaimed; false-break low %s; trigger is an hourly close above %s; stop %s. %s %s" % (_usd(L), _usd(FL), _usd(mh), _usd(st), sen, ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 2 盘涨时数第几次回踩
def ix_count_pullback(ctx):
    nm = "盘涨时数第几次回踩"
    h = _h1(ctx)
    if not h:
        return _no(nm, *NEED_H1)
    K = ctx["K"]; h = h[-200:]; a1 = K.atr(h); buf = 0.1 * a1
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return _no(nm, "最近的 1 小时线里摆动低点太少，数不出回踩。", "Too few hourly swing lows to count pullbacks.")
    # 从最后一次「低点比前一个低」之后算起：起涨点 = 那个更低的低点
    start = 0
    for k in range(1, len(ls)):
        if h[ls[k]]["low"] <= h[ls[k - 1]]["low"]:
            start = k
    lows = ls[start:]
    s0 = lows[0]
    if any(b["close"] < h[s0]["low"] for b in h[s0 + 1:]):
        return _no(nm, "1 小时线上刚跌破了起涨点，现在不是「一推一回慢慢涨」的样子，用不上。", "Price closed below the start of the hourly up-leg: not a stair-step uptrend now.")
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
    num = {"起涨点": r2(h[s0]["low"]), "起涨那根": _t1(h[s0]), "已经走完的回踩次数": cnt, "现在在不在回踩里": in_pull,
           "这次算第几次": nxt if in_pull else None, "本次回踩低点（到现在为止）": r2(cur_low) if in_pull else None,
           "止损·放本次回踩低点下": r2(st_tight) if in_pull else None, "止损·放起涨点下": r2(st_wide), "日线行情": reg, "1 小时 ATR": r2(a1)}
    if in_pull:
        e = h[-1]["close"]
        num["按现价进·止损放本次低点下的距离"] = "%s%%" % r2((e - st_tight) / e * 100)
        num["按现价进·止损放起涨点下的距离"] = "%s%%" % r2((e - st_wide) / e * 100)
        num2, szh, sen = _size(ctx, e, st_tight); num.update(num2)
        if nxt <= 3:
            state = "现在是第 %d 次回踩，在规矩说的前三次以内。等这次回踩止跌（1 小时线收盘重新往上）再进；止损放本次回踩低点下面 %s（近，但最容易被扫），或者放起涨点下面 %s（远，安全一些）。上一个高点在 %s。" % (
                nxt, _usd(st_tight), _usd(st_wide), _usd(trig))
        else:
            state = "现在已经是第 %d 次回踩，超过了规矩说的前三次，照这个办法不再进。（「第四次上推往往最大」我们试的时候没看到：四次里第四次最大的占两成多，随便挑一次也有 25%%。）" % nxt
    else:
        szh = ""
        state = "现在不在回踩里（价格在最近的高点附近往上走）。到现在走完了 %d 次回踩；等下一次回踩出现，那就是第 %d 次%s。" % (cnt, cnt + 1, "" if cnt + 1 <= 3 else "，已经超过前三次，照规矩不再进")
    if reg != "上涨":
        state += "另外，日线现在是「%s」，不是规矩要的慢涨，这样工具用得要小心。" % reg
    zh = "%s：1 小时线上这一段从 %s（%s 那根）起涨。%s%s %s" % (nm + H1_NOTE, _usd(h[s0]["low"]), _t1(h[s0]), state, szh, ALL_9_2)
    en = "Counting pullbacks: the hourly leg started at %s; %d pullbacks completed; %s %s" % (_usd(h[s0]["low"]), cnt, "currently in pullback #%d." % nxt if in_pull else "not in a pullback now.", ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 3 窄幅孕线突破
def _support_near(ctx):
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


def ix_inside_bar(ctx):
    nm = "窄幅孕线突破"
    h = _h1(ctx)
    if not h:
        return _no(nm, *NEED_H1)
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    m = None
    for mi in (len(h) - 3, len(h) - 2):
        kids = h[mi + 1:]
        if all(b["high"] <= h[mi]["high"] and b["low"] >= h[mi]["low"] for b in kids):
            m = mi; break
    sup = _support_near(ctx)
    supzh = ("在日线支撑附近（%s %s）" % (sup[0], _usd(sup[1]))) if sup else "不在日线支撑附近（现价下方 1 个日线 ATR 以内没有前低或 20、50 日线）"
    if m is None:
        return _no(nm, "最近一两根 1 小时线没有缩在前一根里面，现在没有孕线，用不上。另外价格现在%s。" % supzh,
                   "No inside bar on the last one or two hourly bars.", {"日线支撑": {"哪条": sup[0], "价": r2(sup[1])} if sup else None})
    mb = h[m]; rng = mb["high"] - mb["low"]
    st = mb["low"] - buf; trig = mb["high"]
    num = {"母线": _t1(mb), "母线高点（进场触发价）": r2(trig), "母线低点": r2(mb["low"]), "止损": r2(st), "止损离触发价": "%s%%" % r2((trig - st) / trig * 100),
           "母线幅度是几个 1 小时 ATR": r2(rng / a1) if a1 else None, "缩在里面的根数": len(h) - 1 - m,
           "日线支撑": {"哪条": sup[0], "价": r2(sup[1])} if sup else None}
    num2, szh, sen = _size(ctx, trig, st); num.update(num2)
    narrow = rng <= 1.2 * a1
    zh = "%s：%s 收完的那根 1 小时线（高 %s、低 %s）后面 %d 根都缩在它里面。规矩是突破它的高点 %s 进，止损放它的低点下面 %s（离触发价 %s）。%s母线幅度是 %s 个 1 小时 ATR，%s。价格现在%s%s。%s %s" % (
        nm, _t1(mb), _usd(mb["high"]), _usd(mb["low"]), len(h) - 1 - m, _usd(trig), _usd(st), num["止损离触发价"],
        "", r2(rng / a1) if a1 else "-", "算窄" if narrow else "偏宽，不算典型的窄幅孕线", supzh,
        "" if sup else "，工具箱说要先回踩到支撑再用，现在不满足", szh, "我们试过：止损约 2%，胜率三到四成，被止损的七八成后来又涨回去了。" + ALL_9_2)
    en = "Inside bar: mother bar %s high %s low %s; buy above %s, stop %s. %s %s" % (_t1(mb), _usd(mb["high"]), _usd(mb["low"]), _usd(trig), _usd(st), sen, ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 4 小双底破中间高点
def ix_double_bottom(ctx):
    nm = "小双底破中间高点"
    h = _h1(ctx)
    if not h:
        return _no(nm, *NEED_H1)
    K = ctx["K"]; h = h[-120:]; a1 = K.atr(h); buf = 0.1 * a1
    tol = float(ctx["p"].get("tol_atr", 0.5))
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return _no(nm, "最近 120 根 1 小时线里摆动低点不到两个，认不出双底。", "Fewer than two hourly swing lows.")
    i1, i2 = ls[-2], ls[-1]
    l1, l2 = h[i1]["low"], h[i2]["low"]
    lo = min(l1, l2)
    if abs(l1 - l2) > tol * a1:
        return _no(nm, "最近两个 1 小时低点 %s 和 %s 差了 %s 个 1 小时 ATR，超过「差不多」的 %s 个，不算双底，用不上。" % (_usd(l1), _usd(l2), r2(abs(l1 - l2) / a1), tol),
                   "The last two hourly lows differ by more than %s hourly ATR: not a double bottom." % tol, {"低点一": r2(l1), "低点二": r2(l2)})
    mid = max(b["high"] for b in h[i1:i2 + 1])
    after = h[i2 + 1:]
    if any(b["close"] < lo for b in after):
        return _no(nm, "两个低点后来被收盘跌破了，双底失败，用不上。", "The double bottom failed: price closed below both lows.")
    hit = next((k for k, b in enumerate(after) if b["close"] > mid), None)
    st = lo - buf
    num = {"低点一": r2(l1), "低点一那根": _t1(h[i1]), "低点二": r2(l2), "低点二那根": _t1(h[i2]), "中间高点（进场触发价）": r2(mid),
           "止损": r2(st), "止损离触发价": "%s%%" % r2((mid - st) / mid * 100), "算差不多的宽度": "%s 个 1 小时 ATR" % tol}
    num2, szh, sen = _size(ctx, mid, st); num.update(num2)
    sup = _support_near(ctx)
    if hit is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点。" % (_t1(after[hit]), _usd(after[hit]["close"]))
    else:
        state = "还没触发：等哪根 1 小时线收盘站上中间高点 %s 再进（现价 %s）。" % (_usd(mid), _usd(h[-1]["close"]))
    zh = "%s：1 小时线上两个低点 %s（%s 那根）和 %s（%s 那根）差不多，中间的高点是 %s。%s止损放两个低点下面 %s（离触发价 %s）。%s%s %s" % (
        nm, _usd(l1), _t1(h[i1]), _usd(l2), _t1(h[i2]), _usd(mid), state, _usd(st), num["止损离触发价"],
        "" if sup else "注意：价格现在不在日线支撑附近，工具箱说这类挂件要在回踩区里用。", szh, "我们试过：止损反而更远（5%~8%），总账没变好。" + ALL_9_2)
    en = "Small double bottom: lows %s and %s, trigger close above %s, stop %s. %s %s" % (_usd(l1), _usd(l2), _usd(mid), _usd(st), sen, ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 5 1 小时 50 均线首次回踩
def ix_ma50_first(ctx):
    nm = "1 小时 50 均线首次回踩"
    h = _h1(ctx)
    if not h or len(h) < 70:
        return _no(nm, *NEED_H1) if not h else _no(nm, "1 小时线不到 70 根，算不了 50 均线。", "Need at least 70 hourly bars.")
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    c = [b["close"] for b in h]; ma = _sma_list(c, 50); n = len(h)
    up = ma[-1] > ma[-11]
    # 最后一次收盘在均线下面的那根之后，第一次碰到均线
    below = [i for i in range(50, n) if c[i] < ma[i]]
    s = below[-1] + 1 if below else 50
    touch = next((i for i in range(s + 1, n) if h[i]["low"] <= ma[i]), None)
    num = {"1 小时 50 均线（现在）": r2(ma[-1]), "均线向上": up, "收盘站上均线以来的根数": n - s, "现价": r2(c[-1])}
    if below and below[-1] == n - 1:
        return _no(nm, "最后一根 1 小时线收在 50 均线（%s）下面，不是「在均线上方第一次回踩」，用不上。" % _usd(ma[-1]), "Last hourly close is below the 50-hour average.", num)
    if not up:
        return _no(nm, "1 小时 50 均线（%s）现在不是向上的（比 10 根以前低），规矩要均线向上，用不上。" % _usd(ma[-1]), "The 50-hour average is not rising.", num)
    if touch is None:
        zh = "%s：1 小时 50 均线现在在 %s、向上，价格站上它 %d 根了，还没回踩碰过。等第一次回踩碰到均线、再出一根收在高位的阳线就进；止损放那次回踩的低点下面。现价离均线 %s%%。%s" % (
            nm, _usd(ma[-1]), n - s, r2((c[-1] - ma[-1]) / c[-1] * 100), ALL_9_2)
        return {"算出来的": num, "中文": zh, "English": "50-hour average at %s and rising; waiting for the first touch. %s" % (_usd(ma[-1]), ALL_9_2_EN)}
    sig = None
    for i in range(touch, n):
        b = h[i]; rg = b["high"] - b["low"]
        if b["close"] > b["open"] and rg > 0 and (b["close"] - b["low"]) / rg >= 2 / 3.0 and b["close"] >= ma[i]:
            sig = i; break
    low = min(b["low"] for b in h[touch:(sig if sig is not None else n - 1) + 1]); st = low - buf
    num.update({"第一次碰均线那根": _t1(h[touch]), "碰的时候均线在": r2(ma[touch]), "回踩低点": r2(low), "止损": r2(st)})
    if sig is not None:
        e = h[sig]["close"]; num.update({"信号那根": _t1(h[sig]), "进场价（信号那根收盘）": r2(e), "止损距离": "%s%%" % r2((e - st) / e * 100)})
        num2, szh, sen = _size(ctx, e, st); num.update(num2)
        state = "%s 那根第一次碰到均线（当时 %s），%s 那根是收在高位的阳线，收盘 %s，按规矩那时进；止损放回踩低点下面 %s（离进场 %s）。%s" % (
            _t1(h[touch]), _usd(ma[touch]), _t1(h[sig]), _usd(e), _usd(st), num["止损距离"],
            "" if sig == n - 1 else "这是 %d 根以前的信号，现价 %s。" % (n - 1 - sig, _usd(c[-1])))
    else:
        szh = ""
        state = "%s 那根第一次碰到均线（当时 %s），还没出现收在高位的阳线（收盘在这根的上面三分之一、而且收红）。等它出来就按那根收盘进，止损放回踩低点下面 %s。" % (
            _t1(h[touch]), _usd(ma[touch]), _usd(st))
    zh = "%s：1 小时 50 均线现在在 %s、向上。%s%s 我们试过：止损 1.9%%~2.9%%，胜率两成半到四成，被止损的七到八成半后来又涨回去了。%s" % (nm, _usd(ma[-1]), state, szh, ALL_9_2)
    return {"算出来的": num, "中文": zh, "English": "First pullback to the rising 50-hour average (now %s). %s" % (_usd(ma[-1]), ALL_9_2_EN)}


# ---------------------------------------------------------------- 6 回踩深浅 0.382
def _fib_on(bars, look=60):
    if len(bars) < look + 20:
        return None
    seg = bars[-look:]
    hi_i = max(range(len(seg)), key=lambda i: seg[i]["high"]); H = seg[hi_i]["high"]
    base = len(bars) - look + hi_i
    pre = bars[max(0, base - 120):base + 1]
    lo_i = min(range(len(pre)), key=lambda i: pre[i]["low"]); Lw = pre[lo_i]["low"]
    after = bars[base + 1:]
    pl = min((b["low"] for b in after), default=None)
    return dict(H=H, L=Lw, H日=_t1(bars[base]), L日=_t1(pre[lo_i]), PL=pl, after=len(after))


def ix_fib382(ctx):
    nm = "用回踩深浅决定拿不拿（0.382）"
    f = _fib_on(ctx["bars"])
    if not f or f["H"] <= f["L"]:
        return _no(nm, "日线不够，或者最近找不到一段上涨，算不了。", "Not enough data or no up-leg found.")
    H, L = f["H"], f["L"]; up = H - L
    lv = {"0.382": H - 0.382 * up, "0.5（相邻档）": H - 0.5 * up, "0.618（相邻档）": H - 0.618 * up}
    num = {"这段起点（低）": r2(L), "起点那天": f["L日"], "这段高点": r2(H), "高点那天": f["H日"], "涨了": "%s%%" % r2(up / L * 100),
           "回踩到这些价位": {k: r2(v) for k, v in lv.items()}}
    if f["after"] == 0 or f["PL"] is None:
        state = "最高点就是最后一根日线，还没回踩。回踩时看这三个价：0.382 是 %s，0.5 是 %s，0.618 是 %s。" % (_usd(lv["0.382"]), _usd(lv["0.5（相邻档）"]), _usd(lv["0.618（相邻档）"]))
    else:
        d = (H - f["PL"]) / up
        num.update({"这次回踩最低到": r2(f["PL"]), "回踩了这段涨幅的": "%s%%" % r2(d * 100)})
        if d <= 0.382:
            state = "高点之后最低回到 %s，回踩了这段涨幅的 %s%%，没破 0.382（%s），照这个办法算强势回踩，拿着。哪天收盘跌破 %s 再说。" % (_usd(f["PL"]), r2(d * 100), _usd(lv["0.382"]), _usd(lv["0.382"]))
        elif d <= 0.5:
            state = "高点之后最低回到 %s，回踩了 %s%%，破了 0.382（%s）但没到 0.5（%s）。照这个办法已经不算强势回踩，要不要拿着看你的止损。" % (_usd(f["PL"]), r2(d * 100), _usd(lv["0.382"]), _usd(lv["0.5（相邻档）"]))
        else:
            state = "高点之后最低回到 %s，回踩了 %s%%，超过一半（0.5 在 %s，0.618 在 %s）。照这个办法这段强势已经不成立了。" % (_usd(f["PL"]), r2(d * 100), _usd(lv["0.5（相邻档）"]), _usd(lv["0.618（相邻档）"]))
    extra = ""
    h = _h1(ctx)
    if h:
        g = _fib_on(h, 60)
        if g and g["H"] > g["L"] and g["PL"] is not None:
            dd = (g["H"] - g["PL"]) / (g["H"] - g["L"])
            num["1 小时线上这一段"] = {"低": r2(g["L"]), "高": r2(g["H"]), "回踩了": "%s%%" % r2(dd * 100), "0.382 在": r2(g["H"] - 0.382 * (g["H"] - g["L"]))}
            extra = "1 小时线上最近一小段（%s → %s）回踩了 %s%%。" % (_usd(g["L"]), _usd(g["H"]), r2(dd * 100))
    zh = "%s：日线上这一段从 %s（%s）涨到 %s（%s），涨了 %s%%。%s%s这样工具我们没试过，是行业里的经验说法（强势行情回踩一般只到 0.382）。" % (
        nm, _usd(L), f["L日"], _usd(H), f["H日"], r2(up / L * 100), state, extra)
    return {"算出来的": num, "中文": zh, "English": "Pullback depth: leg %s -> %s; 0.382 level %s. Not tested by us." % (_usd(L), _usd(H), _usd(lv["0.382"]))}


# ---------------------------------------------------------------- 7 先踩一下中轴再走
def ix_box_mid(ctx):
    nm = "先踩一下中轴再走"
    bars = ctx["bars"]; a = ctx["atr"]; W = int(ctx["p"].get("box_days", 40)); n = len(bars)
    b0 = None
    for t in range(n - 1, max(W, n - 41), -1):
        top = max(x["high"] for x in bars[t - W:t])
        if bars[t]["close"] > top and bars[t - 1]["close"] <= top:
            b0 = t; break
    if b0 is None:
        return _no(nm, "最近 40 个交易日里没有收盘突破前 %d 天箱体的情况，找不到「前一个箱体」，用不上。" % W, "No breakout from a %d-day box in the last 40 days." % W)
    box = bars[b0 - W:b0]; T = max(x["high"] for x in box); B = min(x["low"] for x in box); M = (T + B) / 2
    after = bars[b0 + 1:]
    num = {"突破那天": bars[b0]["date"][:10], "箱顶": r2(T), "箱底": r2(B), "中轴": r2(M), "箱子高度是几个日线 ATR": r2((T - B) / a), "现价": r2(ctx["last"]), "箱体看了几天": W}
    if any(x["close"] < B for x in after):
        return _no(nm, "%s 突破了箱顶 %s，后来收盘又跌回箱底 %s 下面，突破失败，用不上。" % (bars[b0]["date"][:10], _usd(T), _usd(B)), "Breakout failed back below the box low.", num)
    ti = next((k for k, x in enumerate(after) if x["low"] <= M), None)
    if ti is None:
        zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。到现在还没回踩到中轴（现价 %s，离中轴 %s%%）。规矩是等回踩到中轴、再站回去才进，止损放中轴下面。这样工具我们没试过。" % (
            nm, bars[b0]["date"][:10], W, _usd(T), _usd(B), _usd(M), _usd(ctx["last"]), r2((ctx["last"] - M) / ctx["last"] * 100))
        return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; waiting for a pullback to the mid. Not tested by us." % (bars[b0]["date"][:10], _usd(M))}
    tday = after[ti]; low = min(x["low"] for x in after[ti:]); st = min(low, M) - 0.5 * a
    num.update({"碰到中轴那天": tday["date"][:10], "回踩最低": r2(low), "止损（中轴或回踩低点下 0.5 个日线 ATR）": r2(st)})
    # 站回去：日线收盘在中轴上方（有 1 小时线就看 1 小时线收盘）
    back = None; how = "日线收盘"
    h = _h1(ctx)
    if h:
        hh = [x for x in h if x["date"][:10] >= tday["date"][:10]]
        k = next((i for i, x in enumerate(hh) if x["low"] <= M), None)
        if k is not None:
            j = next((i for i in range(k, len(hh)) if hh[i]["close"] > M and hh[i]["low"] > M - 0.5 * a), None)
            if j is not None:
                back = (_t1(hh[j]), hh[j]["close"]); how = "1 小时线收盘"
    if back is None and not h:
        j = next((i for i in range(ti, len(after)) if after[i]["close"] > M), None)
        if j is not None:
            back = (after[j]["date"][:10], after[j]["close"])
    if back:
        e = back[1]; num.update({"站回去那根": back[0], "怎么认的": how, "进场价（那根收盘）": r2(e), "止损距离": "%s%%" % r2((e - st) / e * 100)})
        num2, szh, sen = _size(ctx, e, st); num.update(num2)
        state = "%s 回踩碰到了中轴，%s %s 收在中轴上方（%s），按规矩那时进；止损放 %s（离进场 %s）。%s" % (tday["date"][:10], back[0], how, _usd(e), _usd(st), num["止损距离"], szh)
    else:
        state = "%s 回踩碰到了中轴，还没有站回去。等%s收在中轴 %s 上方再进，止损放 %s。" % (tday["date"][:10], "1 小时线" if h else "日线", _usd(M), _usd(st))
    zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。%s这样工具我们没试过。" % (nm, bars[b0]["date"][:10], W, _usd(T), _usd(B), _usd(M), state)
    return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; stop %s. Not tested by us." % (bars[b0]["date"][:10], _usd(M), _usd(st))}


# ---------------------------------------------------------------- 8 开盘 30 分钟洗盘反转 / 锚定均价收回
def _last_session(ctx, nm):
    m5 = ctx.get("m5") or []
    if not m5:
        return None, _no(nm, *NEED_M5)
    ss, us = _sessions(m5)
    if not us:
        return None, _no(nm, "这只票 24 小时交易（或者认不出美股 09:30 开盘），没有「开盘 30 分钟」，用不上。", "No regular-session open (24h market): not applicable.")
    if not ss or len(ss[-1][1]) < 12:
        return None, _no(nm, "最近一个交易日的 5 分钟线不够一小时，算不了。", "Not enough 5-minute bars in the last session.")
    return ss[-1], None


def ix_open_shakeout(ctx):
    nm = "开盘 30 分钟洗盘反转、锚定均价收回"
    s, err = _last_session(ctx, nm)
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
    num = {"日期": d, "开盘 30 分钟高点": r2(oh), "开盘 30 分钟低点": r2(ol), "收盘时的当天均价": r2(vw[-1]), "当天收盘": r2(bs[-1]["close"])}
    parts = []
    if rev is not None:
        sl = min(b["low"] for b in rest[brk:rev + 1]); e = rest[rev]["close"]; st = sl - 0.1 * a1
        num.update({"洗盘·跌破区间低点那根": rest[brk]["date"][:16], "洗盘·收回那根": rest[rev]["date"][:16], "洗盘·进场价": r2(e), "洗盘·止损": r2(st)})
        parts.append("开盘区间之后先跌破低点 %s（%s），%s 那根 5 分钟收盘收回到 %s，洗盘反转的进场价就是 %s，止损放洗下去的最低点下面 %s。" % (
            _usd(ol), rest[brk]["date"][11:16] or rest[brk]["date"], rest[rev]["date"][11:16] or rest[rev]["date"], _usd(e), _usd(e), _usd(st)))
    elif brk is not None:
        parts.append("开盘区间之后跌破了低点 %s，但一直没收回来，没有出现洗盘反转。" % _usd(ol))
    else:
        parts.append("开盘区间之后没跌破低点 %s，没有洗盘。" % _usd(ol))
    if reclaim is not None:
        num.update({"均价收回那根": bs[reclaim]["date"][:16], "收回时均价": r2(vw[reclaim])})
        parts.append("跌到当天均价下面以后，%s 那根收盘重新站上均价（当时 %s）。" % (bs[reclaim]["date"][11:16] or bs[reclaim]["date"], _usd(vw[reclaim])))
    else:
        parts.append("没有出现「跌到当天均价下面再收回」。")
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s。%s这是行业里的日内说法，我们没试过；我们试过的几样日内打法扣掉成本都是亏的，盯盘也照样用日线和 4 小时定方向、1 小时找进场。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, _usd(oh), _usd(ol), "".join(parts))
    return {"算出来的": num, "中文": zh, "English": "Opening 30-minute shakeout / VWAP reclaim for %s: range %s-%s. Not tested by us; our tested intraday methods lost money after costs." % (d, _usd(ol), _usd(oh))}


# ---------------------------------------------------------------- 9 小周期确认
def ix_ltf_confirm(ctx):
    nm = "小周期确认"
    h = _h1(ctx)
    p = ctx["p"]; K = ctx["K"]; bars = ctx["bars"]; a = ctx["atr"]
    if p.get("zone_low") and p.get("zone_high"):
        zl, zh_ = float(p["zone_low"]), float(p["zone_high"]); src = "你给的等待区"
    else:
        hs, ls = K.swings(bars[-120:], 3)
        lows = [bars[-120:][i]["low"] for i in ls if bars[-120:][i]["low"] < ctx["last"]]
        if not lows:
            return _no(nm, "日线上现价下方找不到前低当等待区。把你的等待区（上沿、下沿）告诉我再算。", "No daily support below price; give me your waiting zone.")
        zl = max(lows); zh_ = zl + a; src = "日线最近的前低 %s 到它上方 1 个日线 ATR" % _usd(zl)
    num = {"等待区下沿": r2(zl), "等待区上沿": r2(zh_), "等待区怎么来的": src, "现价": r2(ctx["last"])}
    if not h:
        z, e = NEED_H1
        st = "现价 %s %s等待区（%s ~ %s）。" % (_usd(ctx["last"]), "在" if zl <= ctx["last"] <= zh_ else "不在", _usd(zl), _usd(zh_))
        return {"算出来的": num, "中文": "%s：%s%s" % (nm, st, z), "English": e}
    a1 = K.atr(h[-100:]); buf = 0.1 * a1
    recent = h[-35:]                              # 大约最近 5 个交易日
    inz = [i for i, b in enumerate(recent) if b["low"] <= zh_ and b["high"] >= zl - a]
    if not inz:
        zh2 = "%s：等待区是 %s ~ %s（%s）。最近 5 个交易日 1 小时线都没进到等待区，现价 %s。先等价格回到这一带，再看 1 小时线止跌回升。" % (nm, _usd(zl), _usd(zh_), src, _usd(ctx["last"]))
        return {"算出来的": num, "中文": zh2, "English": "Price has not reached the daily zone %s-%s yet." % (_usd(zl), _usd(zh_))}
    seg = recent[inz[0]:]
    li = min(range(len(seg)), key=lambda i: seg[i]["low"]); LL = seg[li]["low"]; trig = seg[li]["high"]
    conf = next((k for k in range(li + 1, len(seg)) if seg[k]["close"] > trig), None)
    st = LL - buf
    num.update({"进区以后 1 小时最低": r2(LL), "最低那根": _t1(seg[li]), "止跌回升的触发价（最低那根的高点）": r2(trig), "止损": r2(st)})
    if LL < zl - a:
        state = "进区以后最低到 %s，已经跌穿等待区下沿 %s 一个日线 ATR 以上，等待区不成立了，先别进。" % (_usd(LL), _usd(zl))
        return {"算出来的": num, "中文": "%s：%s" % (nm, state), "English": "Price fell well through the zone: setup invalid."}
    if conf is not None:
        e = seg[conf]["close"]; num.update({"确认那根": _t1(seg[conf]), "进场价（确认那根收盘）": r2(e), "止损距离": "%s%%" % r2((e - st) / e * 100)})
        num2, szh, sen = _size(ctx, e, st); num.update(num2)
        old = len(seg) - 1 - conf
        state = "%s 收完的那根 1 小时线最低到 %s，%s 收完的那根收盘 %s 站上了它的高点 %s，算止跌回升，确认了；止损放这个低点下面 %s（离进场 %s）。%s%s" % (
            _t1(seg[li]), _usd(LL), _t1(seg[conf]), _usd(e), _usd(trig), _usd(st), num["止损距离"],
            "" if old == 0 else "这是 %d 根以前的确认，现价 %s。" % (old, _usd(ctx["last"])), szh)
    else:
        state = "进区以后 1 小时最低到 %s（%s），还没有收盘站上那根的高点 %s。站上了才算止跌回升、才进；止损放 %s。" % (_usd(LL), _t1(seg[li]), _usd(trig), _usd(st))
    zh = "%s：日线等待区是 %s ~ %s（%s）。%s这样工具我们没试过（小时线历史不够长）；我们试过的几样小时线挂件，止损能放近但被扫得更多，总账没变好。" % (nm, _usd(zl), _usd(zh_), src, state)
    return {"算出来的": num, "中文": zh, "English": "Lower-timeframe confirmation in zone %s-%s: trigger %s, stop %s. Not tested by us." % (_usd(zl), _usd(zh_), _usd(trig), _usd(st))}


# ---------------------------------------------------------------- 10 开盘区间突破
def ix_orb(ctx):
    nm = "开盘区间突破"
    s, err = _last_session(ctx, nm)
    if err:
        return err
    d, bs = s
    orb = bs[:6]; oh, ol = max(b["high"] for b in orb), min(b["low"] for b in orb); mid = (oh + ol) / 2
    rest = bs[6:]
    k = next((i for i, b in enumerate(rest) if b["high"] > oh), None)
    num = {"日期": d, "开盘 30 分钟高点（买点）": r2(oh), "开盘 30 分钟低点（止损）": r2(ol), "区间中间（紧一点的止损）": r2(mid),
           "区间幅度": "%s%%" % r2((oh - ol) / oh * 100), "当天收盘": r2(bs[-1]["close"])}
    num2, szh, sen = _size(ctx, oh, ol); num.update(num2)
    reg = ctx["K"].regime(ctx["bars"])
    if k is not None:
        res = bs[-1]["close"] - oh
        num.update({"突破那根": rest[k]["date"][:16], "按收盘平的结果（每股）": r2(res)})
        what = "那天 %s 突破了高点；照「收盘前平」算，每股%s %s。" % (rest[k]["date"][11:16] or rest[k]["date"], "赚" if res >= 0 else "亏", _usd(abs(res)))
    else:
        what = "那天没有突破开盘区间高点。"
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s（幅度 %s）。做法是突破高点买、止损放低点（紧一点放中间 %s）、收盘前平。%s日线现在是「%s」%s。%s我们拿 2016–2021 年的 5 分钟线试过九千多笔：胜率四成出头，扣掉成本每笔亏 0.1%% 左右，六年每年都亏；盯盘也照样用日线和 4 小时定方向。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, _usd(oh), _usd(ol), num["区间幅度"], _usd(mid), what, reg, "（行内说法要日线向上才做）" if reg != "上涨" else "", szh)
    return {"算出来的": num, "中文": zh, "English": "Opening range breakout for %s: buy above %s, stop %s, flat by the close. Our test: about 9,000 trades 2016-2021, lost ~0.1%% per trade after costs, every year negative." % (d, _usd(oh), _usd(ol))}


# ---------------------------------------------------------------- 清单
TOOLS_EXT = {
    "ix_false_break2": (ix_false_break2, "假跌破收回、二次确认", ["假跌破二次确认", "假跌破收回二次确认", "小周期假跌破"], "小周期挂件",
                        "试过·没试出：止损反而更远（3.8%~5.2%），总账没变好"),
    "ix_count_pullback": (ix_count_pullback, "盘涨时数第几次回踩", ["数回踩", "第几次回踩", "第三次回踩"], "小周期挂件",
                          "试过·没试出：止损放本次回踩低点时最近（1.2%~2.2%）但被扫得最多；「第四次上推往往最大」没看到"),
    "ix_inside_bar": (ix_inside_bar, "窄幅孕线突破", ["孕线", "孕线突破", "inside bar"], "小周期挂件",
                      "试过·没试出：止损约 2%，胜率三到四成，被止损的七八成是冤枉单"),
    "ix_double_bottom": (ix_double_bottom, "小双底破中间高点", ["小双底", "小时线双底"], "小周期挂件",
                         "试过·没试出：止损反而更远（5%~8%），总账没变好"),
    "ix_ma50_first": (ix_ma50_first, "1 小时 50 均线首次回踩", ["小时50均线", "1小时50均线", "50均线首次回踩"], "小周期挂件",
                      "试过·没试出：止损 1.9%~2.9%，胜率两成半到四成，冤枉单七到八成半"),
    "ix_fib382": (ix_fib382, "用回踩深浅决定拿不拿（0.382）", ["0.382", "回踩深浅", "斐波那契回撤"], "小周期挂件", "没试过"),
    "ix_box_mid": (ix_box_mid, "先踩一下中轴再走", ["踩中轴", "回踩中轴", "箱体中轴"], "小周期挂件", "没试过"),
    "ix_open_shakeout": (ix_open_shakeout, "开盘 30 分钟洗盘反转、锚定均价收回", ["开盘30分钟洗盘", "洗盘反转", "锚定均价", "VWAP收回"], "小周期挂件",
                         "没试过（我们试过的几样日内打法扣掉成本都是亏的）"),
    "ix_ltf_confirm": (ix_ltf_confirm, "小周期确认", ["三重滤网", "小时线确认"], "进场", "没试过（小时线历史不够长）"),
    "ix_orb": (ix_orb, "开盘区间突破", ["开盘区间", "ORB", "开盘30分钟", "开盘30分钟突破", "开盘30分钟区间突破"], "进场",
               "日内版试过·没试出：2016–2021 九千多笔，每笔亏 0.1% 左右，六年每年都亏"),
}
