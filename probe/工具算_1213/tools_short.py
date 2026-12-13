# -*- coding: utf-8 -*-
"""工具箱第八节「做空专用」7 样的计算器（跑批-4 · 2026-12-13 · 《1064》）。

接法：tool_calc.py 会自动把这里的 TOOLS_EXT 并进去；类别都是「做空」，side 自动是 short。
每个函数只用最后一根已经走完的日线及以前的数。价位、股数全部按做空算：止损在上面，目标在下面。
股数 = 本金 × 一笔最多亏的百分比 ÷（止损 − 进场）；本金没给就请用户给。
每段「中文」第一句都是做空的风险（toolbox.md 第八节的规矩），并提一句也可以用板块或指数 ETF。

用到的参数（都从 p 里取，可不传）：
  sector_returns  挑最弱的板块空才用：{"XLE": -12.3, "XLF": -4.1, ...} 各板块 ETF 过去三个月涨跌（%），平台给不了时由用户提供。
"""

RISK = "先说风险：个股破位以后多数会 V 形涨回来，还有财报、消息跳空，空单可能一夜亏过止损；也可以改用板块或指数 ETF 来空。"
RISK_EN = "Risk first: most single-stock breakdowns snap back, and earnings or news gaps can jump past your stop; consider a sector or index ETF instead."


# ---------------------------------------------------------------- 小工具
def r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _sma(c, n, i=None):
    i = len(c) - 1 if i is None else i
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def _vol_avg(bars, n, end=None):
    """end（不含）以前 n 根的平均量。"""
    end = len(bars) if end is None else end
    v = [b.get("volume") or 0 for b in bars[max(0, end - n):end]]
    return sum(v) / len(v) if v and sum(v) > 0 else None


def _size(ctx, entry, stop):
    """做空的股数。返回 (数字, 中文, 英文)。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = stop - entry
    if d <= 0:
        return {}, "", ""
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把能空多少股算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size the short from this stop distance (risk at most %s%% per trade)." % rp
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": r2(cap * rp / 100.0), "每股风险": r2(d), "按风险算的股数": n, "本金最多够空": afford, "建议空的股数": n2,
           "占本金": r2(n2 * entry / cap * 100) if cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，空 %s 股，约占本金 %s%%。" % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, short %s shares (about %s%% of the account)." % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能空 %s 股，但按本金只够 %s 股，以本金为准。）" % (n, afford)
    return num, zh, en


def _index_state(ctx, n=200):
    """大盘（SPY）收盘在 n 日线上 / 下；没给大盘数据返回 None。"""
    idx = ctx.get("index") or []
    if len(idx) < n:
        return None, None, None
    c = [b["close"] for b in idx]; m = _sma(c, n)
    return c[-1] < m, r2(c[-1]), r2(m)


def _idx_text(weak, last, m, n, need_weak=True):
    if weak is None:
        return "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘在走弱。"
    if weak:
        return "大盘这一条满足：SPY 收盘 %s 在 %d 日线 %s 下方。" % (_usd(last), n, _usd(m))
    return "大盘这一条不满足：SPY 收盘 %s 还在 %d 日线 %s 上方，大盘没走弱%s。" % (_usd(last), n, _usd(m), "，这时候空个股更容易被拉回来" if need_weak else "")


def _out(num, zh, en):
    return {"算出来的": num, "中文": RISK + zh, "English": RISK_EN + " " + en}


# ---------------------------------------------------------------- 1. 第四阶段才空
def short_stage4(ctx):
    """温斯坦第四阶段：周收盘在 30 周线下方，而且 30 周线已经掉头向下；大盘也在走弱（SPY 在 30 周线下）。
    进场：条件都满足时按最后收盘空；止损放在 30 周线上方半个 ATR（价格重新站回 30 周线就说明认错）。"""
    K = ctx["K"]; w = K._weekly(ctx["daily_all"])
    if len(w) < 35:
        return _out({"周线有几根": len(w)}, "第四阶段才空：要 35 周以上的周线才能算 30 周线，这只票现在只有 %d 周，没法用。" % len(w),
                    "Stage-4 short: needs at least 35 weekly bars; only %d available." % len(w))
    wc = [b["close"] for b in w]; m = _sma(wc, 30); m1 = _sma(wc, 30, len(wc) - 2); m4 = _sma(wc, 30, len(wc) - 5)
    below = wc[-1] < m; down = m < m1 and m < m4
    iw = ctx.get("index") or []; iweak = None; im = None; ic = None
    if iw:
        iww = K._weekly(iw)
        if len(iww) >= 30:
            ic = iww[-1]["close"]; im = _sma([b["close"] for b in iww], 30); iweak = ic < im
    a = ctx["atr"]; e = ctx["last"]; st = m + 0.5 * a
    num = {"周收盘": r2(wc[-1]), "30 周线": r2(m), "30 周线 1 周前": r2(m1), "30 周线 4 周前": r2(m4), "周收盘在 30 周线下": below, "30 周线在往下走": down,
           "大盘在 30 周线下": iweak, "SPY 周收盘": r2(ic), "SPY 30 周线": r2(im)}
    if iweak is None:
        itxt = "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘也在走弱。"
    else:
        itxt = ("大盘 SPY 周收盘 %s 在 30 周线 %s 下方，大盘也在走弱。" % (_usd(ic), _usd(im))) if iweak else ("大盘 SPY 周收盘 %s 还在 30 周线 %s 上方，大盘没走弱，这一条不满足。" % (_usd(ic), _usd(im)))
    far = below and (m - e) / m > 0.15
    if below and down and far:
        z1 = m * 0.95; sz, szh, sen = _size(ctx, z1, st); num.update({"离 30 周线": "%s%%" % r2((m - e) / m * 100), "等反弹空的区间": [r2(z1), r2(m)], "止损（30 周线上方半个 ATR）": r2(st)}); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s但现价已经在 30 周线下方 %s%%，跌得太远了，这时候追空止损要放得很远、很容易碰上反弹。照温斯坦的做法，等它反弹到 30 周线下方一点（%s 到 %s）、过不去再空，止损放在 30 周线上方半个 ATR，也就是 %s。30 周线每周会动，到时按新的位置算；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            _usd(wc[-1]), _usd(m), _usd(m4), itxt, r2((m - e) / m * 100), _usd(z1), _usd(m), _usd(st), szh)
        en = "Stage-4 short: in stage 4 (weekly close %s below a falling 30-week line %s), but price is %s%% below the line. Wait for a rally into %s-%s and short there, stop %s. %s" % (_usd(wc[-1]), _usd(m), r2((m - e) / m * 100), _usd(z1), _usd(m), _usd(st), sen)
        return _out(num, zh, en)
    if below and down:
        num.update({"进场价（最后收盘）": r2(e), "止损（30 周线上方半个 ATR）": r2(st), "止损距离": "%s%%" % r2((st - e) / e * 100)})
        sz, szh, sen = _size(ctx, e, st); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s按最后收盘 %s 空，止损放在 30 周线上方半个 ATR，也就是 %s（离进场 %s%%）；周收盘重新站回 30 周线就认错。30 周线每周会动，每周收盘后看一眼新的位置；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            _usd(wc[-1]), _usd(m), _usd(m4), itxt, _usd(e), _usd(st), r2((st - e) / e * 100), szh)
        en = "Stage-4 short: weekly close %s is below a falling 30-week average %s. Short at %s, stop %s (half an ATR above the 30-week line). %s" % (_usd(wc[-1]), _usd(m), _usd(e), _usd(st), sen)
    else:
        why = []
        if not below:
            why.append("周收盘 %s 还在 30 周线 %s 上方" % (_usd(wc[-1]), _usd(m)))
        if not down:
            why.append("30 周线还没掉头向下（现在 %s，1 周前 %s，4 周前 %s）" % (_usd(m), _usd(m1), _usd(m4)))
        zh = "第四阶段才空：现在还不是第四阶段——%s。要等周收盘跌破 30 周线（现在在 %s），而且这条线已经往下走，才谈空。%s" % ("；".join(why), _usd(m), itxt)
        en = "Stage-4 short: not in stage 4 yet (weekly close %s vs 30-week %s; line falling: %s). Wait for a weekly close below a falling 30-week line." % (_usd(wc[-1]), _usd(m), down)
    return _out(num, zh, en)


# ---------------------------------------------------------------- 2. 头肩顶跌破后反抽
def _hs_top(ctx):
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


def short_hs_retest(ctx):
    """跌破颈线后反弹回颈线附近、过不去再空。进场区：颈线下方 0.25 个 ATR 到颈线；止损：颈线上方 1 个 ATR 和右肩之间取低的那个；
    目标：颈线往下量一个头的高度。前提：头部比一年前高三成以上（前面涨了很久）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; t = len(b) - 1; s = _hs_top(ctx)
    if not s:
        return _out({}, "头肩顶跌破后反抽：最近半年里认不出头肩顶（要三个高点、中间最高、两肩差不多高，右肩在最近半年里），这只票现在用不上这样工具。",
                    "Head-and-shoulders retest short: no head-and-shoulders top found in the past year.")
    neck = s["neck"]; tgt = neck - s["head"]; d = lambda i: b[i]["date"][:10]
    pre = b[max(0, s["h"] - 250)]["close"]; long_run = s["H"] >= 1.3 * pre
    brk = [i for i in range(s["r"] + 1, t + 1) if b[i]["close"] < neck]
    num = {"左肩": {"日期": d(s["l"]), "价": r2(s["L"])}, "头": {"日期": d(s["h"]), "价": r2(s["H"])}, "右肩": {"日期": d(s["r"]), "价": r2(s["R"])},
           "颈线": r2(neck), "量出来的目标": r2(tgt), "前面涨了很久（头比一年前高三成以上）": long_run}
    head = "头肩顶跌破后反抽：左肩 %s（%s）、头 %s（%s）、右肩 %s（%s），颈线约 %s。" % (_usd(s["L"]), d(s["l"]), _usd(s["H"]), d(s["h"]), _usd(s["R"]), d(s["r"]), _usd(neck))
    if not long_run:
        chg = (s["H"] / pre - 1) * 100
        head += "注意：头部%s，前面没有涨很久，这个头肩顶的分量不够。" % ("比一年前只高了 %s%%" % r2(chg) if chg >= 0 else "比一年前还低 %s%%" % r2(-chg))
    if not brk:
        zh = head + "现在收盘 %s 还没跌破颈线，先不空。等收盘跌破 %s，再等它反弹回颈线附近、过不去时空。" % (_usd(last), _usd(neck))
        return _out(num, zh, "H&S retest short: neckline %s not broken yet (close %s). Wait for a break, then a failed rally back to the neckline." % (_usd(neck), _usd(last)))
    i0 = brk[0]; lo = min(x["low"] for x in b[i0:t + 1]); st = min(neck + a, s["R"]); z1, z2 = neck - 0.25 * a, neck
    num.update({"跌破颈线那天": d(i0), "跌破以后的最低": r2(lo), "反抽空的区间": [r2(z1), r2(z2)], "止损": r2(st)})
    if last > neck + 0.5 * a:
        zh = head + "%s 收盘跌破过颈线，但现在 %s 已经站回颈线上方，跌破失败了，这个形态作废，不空。" % (d(i0), _usd(last))
        return _out(num, zh, "H&S retest short: the neckline break on %s failed; price %s is back above it. Pattern void." % (d(i0), _usd(last)))
    today = b[t]; at_neck = today["high"] >= z1 and today["close"] < neck
    if at_neck:
        sz, szh, sen = _size(ctx, last, st); num.update(sz); num["今天算不算反抽到颈线没过去"] = True
        zh = head + "%s 跌破颈线，今天反弹最高到 %s、收在 %s，碰到颈线没站上去，就是要等的反抽。按收盘 %s 空，止损 %s，目标 %s（颈线往下量一个头的高度）。%s" % (
            d(i0), _usd(today["high"]), _usd(last), _usd(last), _usd(st), _usd(tgt), szh)
        return _out(num, zh, "H&S retest short: broke the neckline on %s and today failed at it. Short %s, stop %s, target %s. %s" % (d(i0), _usd(last), _usd(st), _usd(tgt), sen))
    num["今天算不算反抽到颈线没过去"] = False
    if (neck - last) / neck > 0.15:
        zh = head + "%s 收盘跌破颈线，现价 %s 已经在颈线下方 %s%%，跌远了，回抽到颈线的机会不大，这一回不用这样工具了；要空得换别的办法（比如反弹到下行的 50 日线）。" % (d(i0), _usd(last), r2((neck - last) / neck * 100))
        return _out(num, zh, "H&S retest short: price %s is already %s%% below the neckline %s; a retest is unlikely." % (_usd(last), r2((neck - last) / neck * 100), _usd(neck)))
    sz, szh, sen = _size(ctx, z2 - 0.1 * a, st); num.update(sz)
    zh = head + "%s 收盘跌破颈线，现价 %s 在颈线下方 %s%%。不追着空，等它反弹到 %s 到 %s 这一段、收不上颈线时再空，止损 %s，目标 %s。%s" % (
        d(i0), _usd(last), r2((neck - last) / neck * 100), _usd(z1), _usd(z2), _usd(st), _usd(tgt), szh)
    return _out(num, zh, "H&S retest short: neckline %s broke on %s. Wait for a rally into %s-%s that fails; stop %s, target %s." % (_usd(neck), d(i0), _usd(z1), _usd(z2), _usd(st), _usd(tgt)))


# ---------------------------------------------------------------- 3. 反弹到下行的 50 日线
def short_ma50_rally(ctx):
    """已经跌破 50 日线、50 日线向下（比 10 天前低），缩量反弹回来碰线（最高到线下方 0.25 个 ATR 以内）、收阴而且收在线下。
    进场：收盘空；止损：50 日线和今天最高价里高的那个，再加 0.5 个 ATR。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1
    m = _sma(c, 50); m10 = _sma(c, 50, t - 10)
    if m is None or m10 is None:
        return _out({}, "反弹到下行的 50 日线：日线不够 60 根，算不了 50 日线。", "50-day rally short: not enough history.")
    down = m < m10; broke = any(c[i] < _sma(c, 50, i) for i in range(t - 40, t + 1) if _sma(c, 50, i))
    today = b[t]; touch = today["high"] >= m - 0.25 * a; red = today["close"] < today["open"] and today["close"] < m
    v5 = _vol_avg(b, 5, t + 1); v50 = _vol_avg(b, 50, t - 4); quiet = (v5 is not None and v50 is not None and v5 < v50)
    num = {"50 日线": r2(m), "10 天前的 50 日线": r2(m10), "50 日线向下": down, "最近两个月收盘跌破过 50 日线": broke, "今天最高": r2(today["high"]),
           "今天收盘": r2(today["close"]), "碰到线（最高到线下 0.25 个 ATR 以内）": touch, "收阴而且收在线下": red, "最近 5 天比之前 50 天缩量": quiet}
    if not down or not broke:
        zh = "反弹到下行的 50 日线：前提不满足——%s。这样工具只在已经跌破、而且 50 日线往下走的票上用。" % (
            "50 日线还在往上走（现在 %s，10 天前 %s）" % (_usd(m), _usd(m10)) if not down else "最近两个月收盘没跌破过 50 日线")
        return _out(num, zh, "50-day rally short: preconditions not met (line falling: %s, broke below: %s)." % (down, broke))
    if c[-1] > m:
        zh = "反弹到下行的 50 日线：今天收盘 %s 已经站上 50 日线 %s，反弹过了线，不是要等的样子，不空。" % (_usd(c[-1]), _usd(m))
        return _out(num, zh, "50-day rally short: price closed above the 50-day line; no short.")
    if touch and red:
        st = max(m, today["high"]) + 0.5 * a; sz, szh, sen = _size(ctx, c[-1], st); num.update({"进场价": r2(c[-1]), "止损": r2(st)}); num.update(sz)
        zh = "反弹到下行的 50 日线：50 日线 %s 在往下走（10 天前 %s），今天反弹最高 %s 碰到线、收阴收在 %s。%s按收盘 %s 空，止损 %s（线和今天最高里高的那个再加半个 ATR）。%s" % (
            _usd(m), _usd(m10), _usd(today["high"]), _usd(c[-1]), "" if quiet else "注意：这次反弹没有缩量（最近 5 天比之前放量），分量差一点。", _usd(c[-1]), _usd(st), szh)
        return _out(num, zh, "50-day rally short: today tagged the falling 50-day line %s and closed red at %s. Short %s, stop %s. %s" % (_usd(m), _usd(c[-1]), _usd(c[-1]), _usd(st), sen))
    st = m + 0.5 * a
    zh = "反弹到下行的 50 日线：前提满足（50 日线 %s 往下走，之前跌破过），但今天%s。等它缩量反弹到 %s 附近、当天收阴收在线下再空，止损大约放在 %s（线上方半个 ATR，到时按当天最高价再调）。现价离线 %s%%。" % (
        _usd(m), "最高 %s 没碰到线" % _usd(today["high"]) if not touch else "碰到了线但没收阴", _usd(m), _usd(st), r2((m - c[-1]) / c[-1] * 100))
    return _out(num, zh, "50-day rally short: set-up valid; wait for a quiet rally into %s that closes red below it. Stop about %s." % (_usd(m), _usd(st)))


# ---------------------------------------------------------------- 4. 熊市旗形下破
def short_bear_flag(ctx):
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
            pv = _vol_avg(b, 10, end - n + 1); fv = _vol_avg(b, n, end + 1)
            if pv and fv and fv >= pv:
                continue
            best = dict(n=n, end=end, ftop=ftop, fbot=fbot, drop=drop, ptop=ptop, brk_today=brk_today); break
        if best:
            break
    weak, ic, im = _index_state(ctx, 50)
    if not best:
        return _out({"大盘在 50 日线下": weak}, "熊市旗形下破：最近认不出旗形（要先 10 天内急跌 3 个 ATR 以上，再缩量横 10~20 天、横盘高度不到跌幅一半），这只票现在用不上。" + _idx_text(weak, ic, im, 50),
                    "Bear-flag short: no bear flag found (needs a sharp 3-ATR drop then a quiet 10-20 day drift).")
    f = best; trig = f["fbot"] - 0.1 * a; st = f["ftop"] + 0.25 * a; tgt = f["fbot"] - f["drop"]; today = b[t]
    if tgt <= 0.3 * f["fbot"]:
        tgt = None
    v50 = _vol_avg(b, 50, t); loud = v50 and (today.get("volume") or 0) >= 1.5 * v50
    num = {"旗杆跌了": r2(f["drop"]), "旗杆是几个 ATR": r2(f["drop"] / a), "横了几天": f["n"], "横盘上沿": r2(f["ftop"]), "横盘下沿": r2(f["fbot"]),
           "挂单价（下沿下方 0.1 个 ATR）": r2(trig), "止损（上沿上方 0.25 个 ATR）": r2(st), "目标（往下量一个旗杆）": r2(tgt) if tgt else "量出来低于下沿的三成，不用", "大盘在 50 日线下": weak}
    if f["brk_today"] and today["close"] < f["fbot"]:
        sz, szh, sen = _size(ctx, today["close"], st); num.update(sz); num["今天放量跌破"] = bool(loud)
        zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），然后横了 %d 天（%s 到 %s）。今天收盘 %s 跌破下沿%s。%s按收盘 %s 空，止损 %s，目标 %s。%s" % (
            _usd(f["drop"]), r2(f["drop"] / a), f["n"], _usd(f["fbot"]), _usd(f["ftop"]), _usd(today["close"]),
            "，而且放量" if loud else "，但量不够（要 50 日均量 1.5 倍以上），分量差一点", _idx_text(weak, ic, im, 50), _usd(today["close"]), _usd(st), _usd(tgt) if tgt else "（量出来太低，不用，改看前低）", szh)
        return _out(num, zh, "Bear-flag short: broke the flag low %s today. Short %s, stop %s, target %s. %s" % (_usd(f["fbot"]), _usd(today["close"]), _usd(st), _usd(tgt) if tgt else "n/a", sen))
    sz, szh, sen = _size(ctx, trig, st); num.update(sz)
    zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），现在横了 %d 天，横盘在 %s 到 %s。还没跌破。可以在 %s 挂空单（跌破下沿才成交），最好跌破那天放量；止损 %s，目标 %s。%s%s" % (
        _usd(f["drop"]), r2(f["drop"] / a), f["n"], _usd(f["fbot"]), _usd(f["ftop"]), _usd(trig), _usd(st), _usd(tgt) if tgt else "（量出来太低，不用，改看前低）", _idx_text(weak, ic, im, 50), szh)
    return _out(num, zh, "Bear-flag short: flag %s-%s after a %s drop. Sell-stop at %s, stop %s, target %s. %s" % (_usd(f["fbot"]), _usd(f["ftop"]), _usd(f["drop"]), _usd(trig), _usd(st), _usd(tgt) if tgt else "n/a", sen))


# ---------------------------------------------------------------- 5. 假突破诱多后空
def short_upthrust(ctx):
    """今天最高刺穿过去 40~60 天（两三个月）的箱顶，收盘又收回箱顶下方，而且收在全天低位（下面三成）。
    进场：收盘空；止损：今天最高上方 0.25 个 ATR；目标：箱子中轴、箱底。前提：熊市（这只票自己在跌：收盘在 200 日线下，或卡里的日线行情是「下跌」）。"""
    b = ctx["bars"]; a = ctx["atr"]; t = len(b) - 1; c = ctx["closes"]; K = ctx["K"]; today = b[t]
    warn = "提醒：要挑这只票自己在跌的时候做，在涨的时候做是亏的。"
    m200 = _sma(c, 200) if len(c) >= 200 else None; reg = K.regime(b)
    falling = (m200 is not None and c[-1] < m200) or reg == "下跌"
    rows = {}; hit = None
    for n in (40, 60):
        box = b[t - n:t]; top = max(x["high"] for x in box); bot = min(x["low"] for x in box)
        rng = today["high"] - today["low"]; lowpart = rng > 0 and today["close"] <= today["low"] + 0.3 * rng
        ok = today["high"] > top and today["close"] < top and lowpart
        rows["看 %d 天" % n] = {"箱顶": r2(top), "箱底": r2(bot), "今天刺穿又收回、收在低位": ok}
        if ok and hit is None:
            hit = (n, top, bot)
    num = {"箱子": rows, "今天最高": r2(today["high"]), "今天收盘": r2(today["close"]), "200 日线": r2(m200), "卡里的日线行情": reg, "这只票自己在跌": falling}
    if not hit:
        top60 = rows["看 60 天"]["箱顶"]
        zh = "假突破诱多后空：今天没有出现（要最高价刺穿两三个月的箱顶 %s，收盘又收回箱顶下面、收在全天低位）。%s这只票现在%s。%s" % (
            _usd(top60), "今天最高 %s、收盘 %s。" % (_usd(today["high"]), _usd(today["close"])), "在跌（收盘在 200 日线下或日线行情是下跌）" if falling else "不是在跌，就算出现也不该做", warn)
        return _out(num, zh, "Upthrust short: not triggered today (needs a poke above the %s box top and a close back below near the day's low)." % _usd(top60))
    n, top, bot = hit; st = today["high"] + 0.25 * a; mid = (top + bot) / 2
    num.update({"用的箱子": "%d 天" % n, "进场价": r2(c[-1]), "止损": r2(st), "第一目标（中轴）": r2(mid), "第二目标（箱底）": r2(bot)})
    if not falling:
        zh = "假突破诱多后空：今天形态出现了——最高 %s 刺穿 %d 天箱顶 %s，收盘 %s 收回、收在全天低位。但这只票现在不是在跌（收盘在 200 日线 %s 上方，日线行情「%s」），照我们试的结果这时候不该做。%s" % (
            _usd(today["high"]), n, _usd(top), _usd(c[-1]), _usd(m200) if m200 else "（数据不够）", reg, warn)
        return _out(num, zh, "Upthrust short: the pattern printed today, but the stock is not in a downtrend, so we would not take it.")
    sz, szh, sen = _size(ctx, c[-1], st); num.update(sz)
    zh = "假突破诱多后空：今天最高 %s 刺穿了 %d 天的箱顶 %s，收盘 %s 又收回箱顶下面、收在全天低位。这只票自己在跌（%s）。按收盘 %s 空，止损 %s（今天最高上方 0.25 个 ATR），第一目标箱子中轴 %s，第二目标箱底 %s。%s%s工具箱里说这样工具更适合用在板块或指数 ETF 上。" % (
        _usd(today["high"]), n, _usd(top), _usd(c[-1]), "收盘在 200 日线 %s 下方" % _usd(m200) if m200 and c[-1] < m200 else "日线行情是下跌", _usd(c[-1]), _usd(st), _usd(mid), _usd(bot), szh, warn)
    return _out(num, zh, "Upthrust short: poked above the %d-day box top %s and closed back near the low at %s. Short %s, stop %s, targets %s / %s. Only take it when the stock itself is falling. %s" % (
        n, _usd(top), _usd(c[-1]), _usd(c[-1]), _usd(st), _usd(mid), _usd(bot), sen))


# ---------------------------------------------------------------- 6. 挑最弱的板块空
def short_weakest_sector(ctx):
    """要排出过去三个月最弱的板块 ETF，得有十来只板块 ETF 的数；平台只给这一只和大盘，所以只能算这一只：
    过去 63 天涨跌、比 SPY 弱多少、有没有破位（收盘跌破之前 60 天最低）。用户在 p["sector_returns"] 给了各板块三个月涨跌（%），就顺便排一下。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1; p = ctx["p"]
    if len(c) < 64:
        return _out({}, "挑最弱的板块空：日线不够三个月，算不了。", "Weakest-sector short: not enough history.")
    r3 = (c[-1] / c[-64] - 1) * 100; idx = ctx.get("index") or []; rel = None
    if len(idx) >= 64:
        ir = (idx[-1]["close"] / idx[-64]["close"] - 1) * 100; rel = r3 - ir
    low60 = min(x["low"] for x in b[t - 60:t]); broke = c[-1] < low60
    weak, ic, im = _index_state(ctx, 200)
    num = {"这只过去三个月涨跌": "%s%%" % r2(r3), "比 SPY 强弱（百分点）": r2(rel), "之前 60 天最低": r2(low60), "收盘跌破了（破位）": broke, "大盘在 200 日线下": weak}
    rank_txt = ""
    sr = p.get("sector_returns")
    if isinstance(sr, dict) and sr:
        try:
            sym = str(p.get("symbol") or "这只")
            allr = dict({k: float(v) for k, v in sr.items()}); allr.setdefault(sym, r3)
            order = sorted(allr.items(), key=lambda x: x[1]); pos = [k for k, _ in order].index(sym) + 1
            num["板块排名（从最弱数）"] = "%d / %d" % (pos, len(order)); num["最弱的三只"] = [(k, r2(v)) for k, v in order[:3]]
            rank_txt = "按你给的各板块三个月涨跌，这只排倒数第 %d（共 %d 只），最弱的三只是 %s。" % (pos, len(order), "、".join("%s %s%%" % (k, r2(v)) for k, v in order[:3]))
        except Exception:
            rank_txt = ""
    if not rank_txt:
        rank_txt = "要知道它是不是最弱的那个，得有十来只板块 ETF（比如 XLK、XLF、XLE、XLV、XLY、XLP、XLI、XLB、XLU、XLRE、XLC）过去三个月的涨跌来排，平台现在只给这一只，排不了；你可以把各板块的涨跌告诉我，或者只把这一只当参考。"
    head = "挑最弱的板块空：这只过去三个月 %s%%%s。" % (r2(r3), "，比大盘%s %s 个百分点" % ("弱" if rel < 0 else "强", r2(abs(rel))) if rel is not None else "（没有大盘数据，比不了强弱）")
    tail = "提醒：熊市见底的时候，最弱的板块往往反弹最猛。" + _idx_text(weak, ic, im, 200)
    if broke:
        st = max(low60 + 0.5 * a, c[-1] + 0.5 * a); sz, szh, sen = _size(ctx, c[-1], st); num.update({"进场价": r2(c[-1]), "止损（跌破的那条线上方半个 ATR）": r2(st)}); num.update(sz)
        zh = head + "收盘 %s 跌破了之前 60 天最低 %s，算破位。%s如果它确实是最弱的那个，按收盘 %s 空，止损 %s（重新站回跌破的那条线上方就认错）。%s%s" % (_usd(c[-1]), _usd(low60), rank_txt, _usd(c[-1]), _usd(st), szh, tail)
        return _out(num, zh, "Weakest-sector short: 3-month return %s%%; broke below the 60-day low %s. Short %s, stop %s. Ranking needs the other sector ETFs. %s" % (r2(r3), _usd(low60), _usd(c[-1]), _usd(st), sen))
    zh = head + "还没破位（之前 60 天最低在 %s，现价 %s），照规矩破位才空。%s%s" % (_usd(low60), _usd(c[-1]), rank_txt, tail)
    return _out(num, zh, "Weakest-sector short: 3-month return %s%%; no breakdown yet (60-day low %s). Ranking needs the other sector ETFs." % (r2(r3), _usd(low60)))


# ---------------------------------------------------------------- 7. 最后一个平台失败
def _bases(bars, K):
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


def short_last_base(ctx):
    """涨了很久以后的第四、五个平台，突破失败、放量跌回：最近 15 天里收盘站上过最近一个平台的高点，现在收盘又跌回高点下方，
    跌回那天量 ≥ 50 日均量 1.5 倍。进场：收盘空；止损：失败突破的最高价上方 0.25 个 ATR。前提：大盘转弱（SPY 在 50 日线下）。"""
    K = ctx["K"]; allb = ctx["daily_all"][-500:]; a = ctx["atr"]; t = len(allb) - 1; c = [x["close"] for x in allb]; d = lambda i: allb[i]["date"][:10]
    if len(allb) < 120:
        return _out({}, "最后一个平台失败：日线不够半年，数不了平台。", "Late-stage base failure: not enough history.")
    done, cur = _bases(allb, K); lo = min(x["low"] for x in allb); gain = c[-1] / lo - 1
    weak, ic, im = _index_state(ctx, 50)
    num = {"从这段最低点算涨了": "%s%%" % r2(gain * 100), "走完的平台个数": len(done), "各平台": [{"高点日期": d(h), "高点价": r2(H), "突破日期": d(k)} for h, H, k in done[-5:]]}
    if not done:
        return _out(num, "最后一个平台失败：从这两年的最低点往后数，还没有走完的平台（回撤 8% 以上、横 5 周以上再突破），谈不上「涨了很久以后的第四五个平台」，用不上。",
                    "Late-stage base failure: no completed bases since the low.")
    h, H, k = done[-1]; nb = len(done)
    recent = [i for i in range(max(k, t - 15), t + 1)]; fail = c[-1] < H and k >= t - 15
    v50 = _vol_avg(allb, 50, t); loud = v50 and (allb[t].get("volume") or 0) >= 1.5 * v50
    num.update({"最近一个平台高点": r2(H), "突破那天": d(k), "现在收盘": r2(c[-1]), "突破后又跌回高点下方": fail, "今天放量": bool(loud), "大盘在 50 日线下": weak})
    late = nb >= 4
    lead = "最后一个平台失败：从这段最低点 %s 算已经涨了 %s%%，数下来走完了 %d 个平台，最近一个高点 %s（%s 突破）。" % (_usd(lo), r2(gain * 100), nb, _usd(H), d(k))
    if not late:
        lead += "现在才第 %d 个，还不到「第四五个」，就算突破失败，也不是这样工具说的那种顶部。" % nb
    if fail:
        hi = max(x["high"] for x in allb[k:t + 1]); st = hi + 0.25 * a; num["失败突破的最高价"] = r2(hi)
        sz, szh, sen = {}, "", ""
        if late and loud:
            num.update({"进场价": r2(c[-1]), "止损": r2(st)}); sz, szh, sen = _size(ctx, c[-1], st); num.update(sz)
        zh = lead + "突破以后最高到 %s，现在收盘 %s 又跌回平台高点下方%s。%s%s" % (
            _usd(hi), _usd(c[-1]), "，今天放量" if loud else "，但今天没放量（要 50 日均量 1.5 倍以上）", _idx_text(weak, ic, im, 50),
            ("按收盘 %s 空，止损 %s（失败突破的最高价上方 0.25 个 ATR）。%s" % (_usd(c[-1]), _usd(st), szh)) if (late and loud) else
            ("先不空：等哪天放量收在平台高点 %s 下方再空，止损放在 %s（失败突破的最高价上方 0.25 个 ATR）。" % (_usd(H), _usd(st)) if late else ""))
        return _out(num, zh, "Late-stage base failure: base #%d high %s broke out on %s and price is back below at %s. %s" % (nb, _usd(H), d(k), _usd(c[-1]), ("Short %s, stop %s. %s" % (_usd(c[-1]), _usd(st), sen)) if (late and loud) else ("Wait for a high-volume close below %s; stop %s." % (_usd(H), _usd(st)) if late else "Too early in the run to call it a top.")))
    if cur:
        ch, CH, clow = cur
        zh = lead + "现在在做第 %d 个平台（高点 %s，%s，回撤到过 %s）。要等它突破 %s 以后又放量跌回下方才算%s。%s" % (
            nb + 1, _usd(CH), d(ch), _usd(clow), _usd(CH), "，那时已经是第 %d 个平台，够得上「涨了很久以后」" % (nb + 1) if nb + 1 >= 4 else "；不过那时才第 %d 个平台，还偏早" % (nb + 1), _idx_text(weak, ic, im, 50))
        return _out(num, zh, "Late-stage base failure: building base #%d (high %s). Wait for a breakout above it that fails on volume." % (nb + 1, _usd(CH)))
    zh = lead + "现价 %s 还在最近一个平台高点上方，没有失败。%s" % (_usd(c[-1]), _idx_text(weak, ic, im, 50))
    return _out(num, zh, "Late-stage base failure: price %s is holding above the last base high %s; no failure." % (_usd(c[-1]), _usd(H)))


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第八节「我们」那一栏）
TOOLS_EXT = {
    "short_stage4":         (short_stage4, "第四阶段才空", ["第四阶段", "温斯坦做空", "跌破30周线", "stage 4"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_hs_retest":      (short_hs_retest, "头肩顶跌破后反抽", ["头肩顶反抽", "颈线反抽", "头肩顶做空"], "做空", "试过：只在 2008 那样持续的大熊市里赚，其余大多数年份亏"),
    "short_ma50_rally":     (short_ma50_rally, "反弹到下行的 50 日线", ["反弹到50日线", "50日线做空", "下行50日线"], "做空", "试过·没试出"),
    "short_bear_flag":      (short_bear_flag, "熊市旗形下破", ["熊旗", "熊市旗形", "下降旗形"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_upthrust":       (short_upthrust, "假突破诱多后空", ["假突破做空", "诱多", "上冲回落", "upthrust"], "做空", "试过，次数太少，下不了结论；要挑这只票自己在跌的时候做，在涨的时候做是亏的"),
    "short_weakest_sector": (short_weakest_sector, "挑最弱的板块空", ["最弱板块", "空最弱的板块", "弱势板块做空"], "做空", "试过，次数太少，下不了结论"),
    "short_last_base":      (short_last_base, "最后一个平台失败", ["最后一个平台", "末期平台失败", "第四个平台失败"], "做空", "试过，次数太少，下不了结论"),
}
