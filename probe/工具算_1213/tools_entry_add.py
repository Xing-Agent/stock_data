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

try:
    from tool_calc import r2, _usd, _sma, _size_note, _shares
except Exception:  # 被 tool_calc 自动加载时，tool_calc 还没加载完，按同样的写法再定义一份
    def r2(x):
        return None if x is None else round(float(x), 2)

    def _usd(x):
        return "${:,.2f}".format(x)

    def _sma(c, n):
        return sum(c[-n:]) / n if len(c) >= n else None

    def _shares(capital, risk_pct, per_share_risk):
        if not capital or not per_share_risk or per_share_risk <= 0:
            return None
        return int(float(capital) * float(risk_pct) / 100.0 / per_share_risk)

    def _size_note(ctx, stop):
        cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
        d = abs(e - stop)
        if not cap:
            return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
                "Tell me your account size and I will size it from this stop distance (rule: risk at most %s%% of the account per trade)." % rp
        n = _shares(cap, rp, d); afford = int(cap // e) if e > 0 else 0
        n2 = min(n, afford) if n is not None else None
        num = {"本金": cap, "一笔最多亏": r2(cap * rp / 100.0), "每股风险": r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
               "占本金": r2(n2 * e / cap * 100) if n2 is not None and cap else None}
        zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
        en = "With %s and %s%% risk per trade (%s): risk per share %s, buy %s shares, about %s%% of the account." % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
        if n is not None and n > afford:
            zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
            en += " (Risk allows %s shares but cash covers only %s.)" % (n, afford)
        return num, zh, en


# ---------------------------------------------------------------- 小零件
def _d(b):
    return b["date"][:10]


def _vavg(bars, n, end=None):
    """bars[end-n:end] 的平均量（end 默认是最后一根之前，不含今天）。"""
    end = len(bars) - 1 if end is None else end
    seg = bars[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def _trend_note(ctx):
    """这只票自己的日线趋势：收盘在 50 日线上、50 日线比 10 天前高 → 上涨趋势。"""
    c = ctx["closes"]
    m50 = _sma(c, 50); m50p = sum(c[-60:-10]) / 50.0 if len(c) >= 60 else None
    up = bool(m50 and m50p and c[-1] > m50 and m50 > m50p)
    return up, m50


def _index_down(ctx):
    """大盘（SPY）收盘在 200 日线下 → 算大盘在跌。没给大盘数据返回 None。"""
    ix = ctx.get("index") or []
    if len(ix) < 200:
        return None
    c = [x["close"] for x in ix]
    return c[-1] < sum(c[-200:]) / 200.0


def _first_stop(ctx):
    """第一笔的止损：first_stop → stop → 进场前 10 天最低 − 半个 ATR。返回 (价, 从哪来的)。"""
    p = ctx["p"]; e = ctx["entry"]
    for k, nm in (("first_stop", "你给的第一笔止损"), ("stop", "你给的止损")):
        v = p.get(k)
        try:
            v = float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            v = None
        if v is not None and v < e:
            return v, nm
    bars = ctx["daily_all"]; ed = p.get("entry_date")
    upto = [b for b in bars if ed and _d(b) < str(ed)[:10]]
    pre = upto[-10:] or ctx["bars"][-10:]
    a = ctx["K"].atr(upto[-(14 + 1):]) if len(upto) >= 2 else ctx["atr"]   # 进场那时候的 ATR（进场前一天为止的 14 天），不用今天的
    est = min(b["low"] for b in pre) - 0.5 * a
    if est >= e:   # 进场价比那 10 天的最低还低（多半是低吸进的），估出来的止损在进场价上方，没法用
        return e - a, "按进场价下方一个 ATR 估的"
    return est, "按进场前 10 天最低减半个 ATR 估的"


def _user_stop(ctx):
    v = ctx["p"].get("stop")
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _held_shares(ctx):
    v = ctx["p"].get("shares")
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _need_entry_date(name):
    zh = "%s：这个工具是给已经拿着的单子用的。把你的进场日期和进场价告诉我（还有现在的止损），我才能按你那一笔算。" % name
    return {"算出来的": {}, "中文": zh, "English": "%s needs an open position: tell me your entry date, entry price and current stop." % name}


# ---------------------------------------------------------------- 三、进场
def entry_vol_dryup(ctx):
    """缩量回调后放量启动（拉希克）：连着回调 3~7 天、量越来越小；第一根放量（50 日均量的 1.3 倍以上）阳线越过前一天高点时买。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; up, m50 = _trend_note(ctx); v50 = _vavg(b, 50)
    # 今天之前（或含今天）的连续回调：收盘一天比一天低
    def run_end(k):
        n = 0
        while k - n - 1 >= 0 and b[k - n]["close"] < b[k - n - 1]["close"]:
            n += 1
        return n
    trig_today = t["close"] > t["open"] and t["high"] > b[-2]["high"] and v50 and t["volume"] >= 1.3 * v50
    k = len(b) - 2 if trig_today else len(b) - 1        # 今天是放量阳线的话，回调段到昨天为止
    n = run_end(k)
    seg = b[k - n + 1:k + 1] if n else []
    shrink = len(seg) >= 3 and seg[-1]["volume"] < seg[0]["volume"] and \
        sum(x["volume"] for x in seg[len(seg) // 2:]) / max(1, len(seg) - len(seg) // 2) < sum(x["volume"] for x in seg[:max(1, len(seg) // 2)]) / max(1, len(seg) // 2)
    setup = 3 <= n <= 7 and shrink
    plow = min(x["low"] for x in seg) if seg else t["low"]
    st = plow - 0.5 * a
    num = {"这只票在上涨趋势里（收在 50 日线上、50 日线向上）": up, "50 日线": r2(m50), "连着回调了几天": n,
           "回调里的量越来越小": bool(shrink), "回调最低": r2(plow), "放量要到（50 日均量的 1.3 倍）": r2(1.3 * v50) if v50 else None}
    if not up:
        zh = "缩量回调后放量启动：这只票现在不在上涨趋势里（收盘 %s，50 日线 %s%s），这个工具是给上涨趋势里的短回调用的，下跌趋势里出现多半只是反弹，现在用不上。" % (
            _usd(t["close"]), _usd(m50 or 0), "" if (m50 and t["close"] > m50) else "，收在线下")
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: the stock is not in an uptrend now, so this setup does not apply."}
    if trig_today and setup:
        ent = max(t["open"], b[-2]["high"])          # 越过前一天高点那一刻的价（开盘就跳过去的按开盘价）
        num, szh, sen = _merge_size(num, ctx, ent, st)
        num.update({"今天算触发": True, "进场价（越过昨天高点那一刻）": r2(ent), "今天收盘": r2(t["close"]), "止损（回调最低下半个 ATR）": r2(st)})
        zh = "缩量回调后放量启动：前面连着回调了 %d 天、量一天比一天小，回调最低 %s；今天放量（量是 50 日均量的 %s 倍）收阳、盘中越过了昨天的高点 %s，算触发。规矩是越过那一刻买，按 %s 算（今天收在 %s）；止损放回调最低下面半个 ATR，%s。%s" % (
            n, _usd(plow), r2(t["volume"] / v50), _usd(b[-2]["high"]), _usd(ent), _usd(t["close"]), _usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: %d-day pullback on shrinking volume, triggered today above %s; entry %s, stop %s. %s" % (n, _usd(b[-2]["high"]), _usd(ent), _usd(st), sen)}
    if setup:
        trig = t["high"]; num, szh, sen = _merge_size(num, ctx, trig, st)
        num.update({"今天算触发": False, "等的价（越过今天最高）": r2(trig), "止损（回调最低下半个 ATR）": r2(st)})
        zh = "缩量回调后放量启动：已经连着回调 %d 天、量一天比一天小，回调最低 %s，样子对了。还差最后一步：等哪天放量（量到 %s 股以上，平时的 1.3 倍）收阳、并且越过前一天高点——明天就是越过 %s。越过那天进，止损放 %s（回调最低下面半个 ATR）。回调拉长到 7 天以上还没启动，就不算这个样子了。%s" % (
            n, _usd(plow), "{:,.0f}".format(1.3 * v50), _usd(trig), _usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: setup in place (%d down days on shrinking volume). Buy on an up day above %s with volume at least %s; stop %s. %s" % (n, _usd(trig), "{:,.0f}".format(1.3 * v50), _usd(st), sen)}
    why = "现在没有在回调" if n == 0 else ("只回调了 %d 天，要 3~7 天" % n if n < 3 else ("回调了 %d 天，超过 7 天就不算短回调了" % n if n > 7 else "回调了 %d 天，但量没有越缩越小" % n))
    zh = "缩量回调后放量启动：这只票在上涨趋势里，但%s，样子还没出来。要等它连着跌 3~7 天、量一天比一天小，再出一根放量（平时的 1.3 倍以上）越过前一天高点的阳线，那天才进。" % why
    return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: uptrend, but no qualifying pullback yet (%s down days)." % n}


def _merge_size(num, ctx, entry, stop):
    s, szh, sen = _size_note(dict(ctx, entry=entry), stop)
    out = dict(num); out.update(s)
    return out, szh, sen


def entry_pocket_pivot(ctx):
    """口袋支点（莫拉莱斯和卡彻）：还在平台里，某天上涨的量比过去 10 天里任何一天下跌的量都大。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; c = ctx["closes"]
    top40 = max(x["high"] for x in b[-41:-1]); bot40 = min(x["low"] for x in b[-41:-1])
    prev10 = b[-11:-1]
    downs = [x["volume"] for j, x in enumerate(prev10) if x["close"] < b[len(b) - 12 + j]["close"]]
    vmax = max(downs) if downs else 0.0
    in_base = t["close"] <= top40 * 1.0 and (top40 - bot40) <= 0.35 * top40
    m10, m50 = _sma(c, 10), _sma(c, 50)
    above = bool(m50 and t["close"] > m50)
    up_day = t["close"] > b[-2]["close"]
    hit = bool(up_day and vmax and t["volume"] > vmax and in_base and above)
    mk = _index_down(ctx)
    st = t["low"] - 0.5 * a
    num = {"平台（前 40 天）": {"顶": r2(top40), "底": r2(bot40), "深": "%s%%" % r2((top40 - bot40) / top40 * 100)}, "还在平台里": bool(in_base),
           "收在 50 日线上方": above, "50 日线": r2(m50), "过去 10 天下跌日的最大量": r2(vmax), "今天收涨": up_day, "今天的量": r2(t["volume"]),
           "今天算口袋支点": hit, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这个工具在大盘跌的时候别用。" if mk else "")
    if not in_base:
        zh = "口袋支点：这个工具要股价还在平台里（还没突破）的时候用。前 40 天的平台是 %s 到 %s，%s，现在用不上。" % (
            _usd(bot40), _usd(top40), "今天已经收在平台顶上方，算突破了，改看「突破当天买」或「突破后等回踩」" if t["close"] > top40 else "这个区间太宽（深 %s%%，超过三成五），不算平台" % r2((top40 - bot40) / top40 * 100))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: price is not inside a base now, so it does not apply."}
    if not above:
        zh = "口袋支点：还在平台里，但收盘 %s 在 50 日线 %s 下面，这时候放量上涨多半是反弹，不算。等收回 50 日线上方再看。" % (_usd(t["close"]), _usd(m50 or 0))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: inside the base but below the 50-day line; not valid."}
    if hit:
        num, szh, sen = _merge_size(num, ctx, t["close"], st)
        num["止损（今天最低下半个 ATR）"] = r2(st)
        zh = "口袋支点：股价还在平台里（%s 到 %s），今天收涨，量 %s 股，比过去 10 天里最大的那根下跌量 %s 股还大，算口袋支点。按今天收盘 %s 进，比突破平台顶 %s 早一步；止损放今天最低下面半个 ATR，%s。%s%s" % (
            _usd(bot40), _usd(top40), "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), _usd(t["close"]), _usd(top40), _usd(st), szh, mk_zh)
        return {"算出来的": num, "中文": zh, "English": "Pocket pivot today: up-day volume %s beats the largest down-day volume of the last 10 days (%s). Entry %s, stop %s. %s" % (
            "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), _usd(t["close"]), _usd(st), sen)}
    zh = "口袋支点：股价还在平台里（%s 到 %s），收在 50 日线上方。今天%s。门槛是：哪天收涨、而且量超过 %s 股（过去 10 天里最大的那根下跌量），那天收盘进，止损放当天最低下面半个 ATR。%s" % (
        _usd(bot40), _usd(top40), "收跌，不算" if not up_day else "收涨但量 %s 股没超过门槛" % "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), mk_zh)
    return {"算出来的": num, "中文": zh, "English": "Pocket pivot: in a base above the 50-day; wait for an up day with volume above %s." % "{:,.0f}".format(vmax)}


def entry_vcp(ctx):
    """波动一次比一次小以后买（米勒维尼）：平台里的回调一次比一次浅，量也缩，突破最后那个小高点买。"""
    b = ctx["bars"][-130:]; a = ctx["atr"]; last = ctx["last"]; up, m50 = _trend_note(ctx)
    hs, ls = ctx["K"].swings(b, 3)
    piv = ctx["K"].zigzag(b, hs, ls, 1.0 * a)
    # 一次「收缩」= 一个高点到它后面的低点
    cons = []
    for j in range(len(piv) - 1):
        if piv[j][1] == "H" and piv[j + 1][1] == "L":
            hi, lo = piv[j][2], piv[j + 1][2]
            vol = sum(x["volume"] for x in b[piv[j][0]:piv[j + 1][0] + 1]) / max(1, piv[j + 1][0] - piv[j][0] + 1)
            cons.append({"高点日期": _d(b[piv[j][0]]), "高点": hi, "低点日期": _d(b[piv[j + 1][0]]), "低点": lo, "回调": (hi - lo) / hi * 100, "量": vol, "_i": piv[j][0]})
    # 从最近往前，取回调一次比一次浅的那一串（至少 2 次）
    seq = []
    for cc in reversed(cons):
        if not seq or cc["回调"] > seq[0]["回调"]:
            seq.insert(0, cc)
        else:
            break
    seq = seq[-4:]
    rows = [{"高点": r2(x["高点"]), "高点日期": x["高点日期"], "低点": r2(x["低点"]), "低点日期": x["低点日期"], "回调": "%s%%" % r2(x["回调"])} for x in seq]
    num = {"这只票在上涨趋势里": up, "最近几次回调（从早到晚）": rows}
    if not up:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：这个工具是给强势股的中继平台用的。这只票现在不在上涨趋势里（收在 50 日线 %s %s，或 50 日线没在往上走），现在用不上。" % (
            _usd(m50 or 0), "下面" if (m50 and last < m50) else "附近"), "English": "VCP: the stock is not in an uptrend now, so it does not apply."}
    if len(seq) < 2:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：最近半年里认不出「回调一次比一次浅」的样子（要至少两次回调、后一次比前一次浅）。现在用不上，等平台走出来再看。",
                "English": "VCP: no sequence of shrinking pullbacks found in the last six months."}
    vol_shrink = seq[-1]["量"] < seq[0]["量"]
    last_c = seq[-1]; pivot = last_c["高点"]; st = last_c["低点"] - 0.5 * a
    after = b[[x["_i"] for x in seq][-1]:]
    broke = last > pivot
    loose = seq[-1]["回调"] > 15
    num.update({"量也在缩": bool(vol_shrink), "买点（最后那次回调的高点）": r2(pivot), "止损（最后那次回调的低点下半个 ATR）": r2(st), "已经收盘突破": broke,
                "最后那次回调还超过 15%（不够紧）": loose})
    num2, szh, sen = _merge_size(num, ctx, pivot, st)
    shape = "、".join(x["回调"] for x in rows)
    zh = "波动一次比一次小以后买：最近 %d 次回调分别是 %s，一次比一次浅%s。买点在最后那次回调的高点 %s：哪天放量收盘站上去就买，止损放最后那次回调的低点下面半个 ATR，也就是 %s。" % (
        len(rows), shape, "，量也在缩" if vol_shrink else "，但量没有跟着缩（这一条不够好）", _usd(pivot), _usd(st))
    if broke:
        zh += "现价 %s 已经在买点上方%s。" % (_usd(last), "，离买点超过 5%，不追了" if last > pivot * 1.05 else "，还在买点上方 5% 以内")
    else:
        zh += "现价 %s，还差 %s%% 到买点。" % (_usd(last), r2((pivot - last) / last * 100))
    if loose:
        zh += "注意：最后那次回调还有 %s%%，不够紧（一般要收到 10%% 以内），松垮的平台别用这个工具。" % r2(seq[-1]["回调"])
    return {"算出来的": num2, "中文": zh + szh, "English": "VCP: pullbacks %s shrinking; pivot %s, stop %s. %s" % (shape, _usd(pivot), _usd(st), sen)}


# ---------------------------------------------------------------- 五、加仓减仓
def _bases(daily, a):
    """数平台：从最近一次收盘站上 200 日线算起，每段「连续 15 天以上没创新高、回撤不到 35%」后再创新高，算一个平台。
    返回 (平台列表, 现在是不是正在一个平台里)。"""
    c = [x["close"] for x in daily]
    if len(c) < 220:
        return None, None
    start = 200
    for i in range(len(c) - 1, 199, -1):
        if c[i] < sum(c[i - 199:i + 1]) / 200.0:
            start = i + 1; break
    if start >= len(daily) - 1:          # 最后一根还收在 200 日线下：这一轮上涨还没开始
        return [], None
    out = []; hh = daily[start]["high"]; hh_i = start; low = hh
    for i in range(start + 1, len(daily)):
        x = daily[i]
        if x["high"] > hh:
            if i - hh_i >= 15 and (hh - low) / hh <= 0.35:
                out.append({"从": _d(daily[hh_i]), "到": _d(daily[i - 1]), "顶": hh, "底": low, "突破日": _d(x)})
            hh, hh_i, low = x["high"], i, x["low"]
        else:
            low = min(low, x["low"])
    cur = None
    if len(daily) - 1 - hh_i >= 10 and (hh - low) / hh <= 0.35:
        cur = {"从": _d(daily[hh_i]), "顶": hh, "底": low, "天数": len(daily) - 1 - hh_i}
    return out, cur


def c_below200(ctx):
    c = ctx["closes"]
    return len(c) >= 200 and c[-1] < sum(c[-200:]) / 200.0


def add_new_base(ctx):
    """新平台突破再加（达瓦斯、欧奈尔）：涨了一段、横出一个新平台，再突破时加。前提：第一笔止损已经在成本上方；别用：已经是第四五个平台。"""
    if not ctx["held"]:
        return _need_entry_date("新平台突破再加")
    e = ctx["entry"]; a = ctx["atr"]; us = _user_stop(ctx); last = ctx["last"]
    bases, cur = _bases(ctx["daily_all"], a)
    num = {"进场价": r2(e), "你现在的止损": r2(us) if us is not None else "没给", "止损在成本上方": bool(us is not None and us >= e)}
    if bases is None:
        return {"算出来的": num, "中文": "新平台突破再加：要一年以上的日线才数得出平台，这只票的数据不够。", "English": "New-base add: not enough history to count bases."}
    if c_below200(ctx):
        return {"算出来的": num, "中文": "新平台突破再加：现价收在 200 日线下面，不在一轮上涨里，没有新平台可加。", "English": "New-base add: price is below the 200-day line; no advancing base."}
    since = [x for x in bases if x["突破日"] >= str(ctx["p"].get("entry_date"))[:10]]
    nth = len(bases) + (1 if cur else 0)
    num.update({"这一轮上涨里第几个平台（从站上 200 日线算起）": nth, "进场以后突破过的平台": [{"顶": r2(x["顶"]), "底": r2(x["底"]), "突破日": x["突破日"]} for x in since]})
    gate = "" if (us is not None and us >= e) else ("先说前提：你的止损%s，还没挪到成本 %s 以上。这个工具要第一笔已经保本才加，现在不该加。下面的价位先给你备着。" % (
        "没告诉我" if us is None else "在 %s" % _usd(us), _usd(e)))
    late = "注意：这已经是这一轮上涨里第 %d 个平台，第四五个平台以后突破常常是最后一冲，别再加。" % nth if nth >= 4 else ""
    if cur:
        top, bot = cur["顶"], cur["底"]; st = bot - 0.5 * a
        num.update({"现在的平台": {"从": cur["从"], "横了几天": cur["天数"], "顶": r2(top), "底": r2(bot)}, "加仓价（收盘站上平台顶）": r2(top), "加的那部分止损（平台底下半个 ATR）": r2(st)})
        num2, szh, sen = _merge_size(num, ctx, top, st)
        zh = gate + "新平台突破再加：从 %s 起横了 %d 天，新平台是 %s 到 %s。哪天放量收盘站上 %s 就加，加的那部分止损放平台底下面半个 ATR，%s；加完以后整笔的止损至少挪到第一笔的成本 %s。这是这一轮上涨里第 %d 个平台。%s%s" % (
            cur["从"], cur["天数"], _usd(bot), _usd(top), _usd(top), _usd(st), _usd(e), nth, late, szh)
        return {"算出来的": num2, "中文": zh, "English": "New-base add: current base %s to %s (%d days). Add on a close above %s; stop for the add %s. Base #%d. %s" % (_usd(bot), _usd(top), cur["天数"], _usd(top), _usd(st), nth, sen)}
    cnt = "这一轮上涨里已经走完 %d 个平台。" % nth if nth else "这一轮上涨里还没走出过完整的平台。"
    zh = gate + "新平台突破再加：现在没有在横盘（最近一次新高到现在不到 10 天，或者回撤超过三成五），没有新平台可加。等它涨完一段、横出 15 天以上的平台再看。%s%s" % (cnt, late)
    return {"算出来的": num, "中文": zh, "English": "New-base add: no new base forming right now."}


def add_pullback_50(ctx):
    """回踩不破再加（欧奈尔）：第一次回到 50 日线（10 周线）、缩量守住时加。别用：放量跌破的。"""
    if not ctx["held"]:
        return _need_entry_date("回踩不破再加")
    b = ctx["bars"]; a = ctx["atr"]; c = ctx["closes"]; e = ctx["entry"]; us = _user_stop(ctx); t = b[-1]
    if len(c) < 60:
        return {"算出来的": {}, "中文": "回踩不破再加：要 60 根以上日线才算得出 50 日线，数据不够。", "English": "Needs at least 60 daily bars."}
    ma = [sum(c[i - 49:i + 1]) / 50.0 for i in range(49, len(c))]; off = 49
    m50 = ma[-1]; v50 = _vavg(b, 50)
    ed = str(ctx["p"].get("entry_date"))[:10]
    idx = [i for i in range(len(b)) if _d(b[i]) >= ed and i >= off]
    touches = [i for i in idx if b[i]["low"] <= ma[i - off] * 1.01]
    broke = [i for i in idx if b[i]["close"] < ma[i - off] and v50 and b[i]["volume"] >= 1.2 * v50]
    today_touch = t["low"] <= m50 * 1.01; hold = t["close"] >= m50; quiet = v50 and t["volume"] < v50
    first = len([i for i in touches if i < len(b) - 1]) == 0
    st = m50 - a
    num = {"进场价": r2(e), "50 日线": r2(m50), "离现价": "%s%%" % r2((ctx["last"] - m50) / ctx["last"] * 100), "进场以后碰过 50 日线几次（含今天）": len(touches),
           "进场以后放量跌破过": bool(broke), "今天碰到 50 日线（1% 以内）": bool(today_touch), "今天收在线上": bool(hold), "今天缩量（不到 50 日均量）": bool(quiet),
           "加的那部分止损（50 日线下一个 ATR）": r2(st)}
    gate = "" if (us is not None and us >= e) else "前提：这个工具要第一笔已经赚钱、止损挪到成本上方才加（你的止损%s）。" % ("没告诉我" if us is None else "在 %s，还在成本 %s 下面" % (_usd(us), _usd(e)))
    if broke:
        zh = "回踩不破再加：进场以后 %s 那天已经放量收破 50 日线，这个工具不用在放量跌破过的票上，现在不加。" % _d(b[broke[-1]])
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: the stock already broke the 50-day line on heavy volume since entry; do not add."}
    if today_touch and hold and quiet and first:
        num2, szh, sen = _merge_size(num, ctx, t["close"], st)
        zh = "回踩不破再加：进场以后第一次回到 50 日线（%s），今天最低 %s 碰到了、收盘 %s 守在线上，量只有平时的 %s%%，算缩量守住。照这个办法今天收盘加，加的那部分止损放 50 日线下面一个 ATR，%s。%s" % (
            _usd(m50), _usd(t["low"]), _usd(t["close"]), r2(t["volume"] / v50 * 100), _usd(st), szh)
        return {"算出来的": num2, "中文": gate + zh, "English": "Pullback add: first test of the 50-day (%s) held on light volume today; add at %s, stop %s. %s" % (_usd(m50), _usd(t["close"]), _usd(st), sen)}
    if not first:
        zh = "回踩不破再加：进场以后已经回到过 50 日线 %d 次，这个工具只算第一次回踩；第二三次再回来，守住的把握小很多。现在 50 日线在 %s。" % (len([i for i in touches if i < len(b) - 1]), _usd(m50))
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: only the first test of the 50-day counts; this one is not the first."}
    zh = "回踩不破再加：50 日线现在在 %s，离现价 %s%%，进场以后还没回来碰过。等哪天价格回到线附近（1%% 以内）、收盘守在线上、量比平时小，那天收盘加；加的那部分止损放线下一个 ATR（按今天的线位是 %s）。放量跌破就不加了。50 日线每天会动，每天收盘后看一眼。" % (
        _usd(m50), r2((ctx["last"] - m50) / ctx["last"] * 100), _usd(st))
    return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: wait for the first light-volume test of the 50-day line (now %s); add on a close that holds it." % _usd(m50)}


def add_after_breakeven(ctx):
    """保本以后才许加：第一笔的止损挪到成本之后，才考虑加。"""
    if not ctx["held"]:
        return _need_entry_date("保本以后才许加")
    e = ctx["entry"]; us = _user_stop(ctx); fs, src = _first_stop(ctx); R = e - fs; seg = ctx["since"]
    hh = max(x["high"] for x in seg); tgt = e + 1.5 * R
    num = {"进场价": r2(e), "第一笔止损": r2(fs), "从哪来": src, "一倍风险": r2(R), "进场以来最高": r2(hh), "默认挪成本的价（1.5 倍风险）": r2(tgt),
           "到过挪成本的价": hh >= tgt, "你现在的止损": r2(us) if us is not None else "没给"}
    if us is not None and us >= e and ctx["last"] < us:
        num["现在许加"] = False
        zh = "保本以后才许加：你的止损 %s 在成本上方，但现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (_usd(us), _usd(ctx["last"]))
    elif us is not None and us >= e:
        num["现在许加"] = True
        zh = "保本以后才许加：你的止损 %s 已经在成本 %s 上方，第一笔最坏也不亏了，许加。加的时候按加的那一笔自己的止损算股数，加完以后整笔的止损不低于成本。具体在哪加，看「新平台突破再加」或「回踩不破再加」。" % (_usd(us), _usd(e))
    elif ctx["last"] < fs:
        num["现在许加"] = False
        zh = "保本以后才许加：第一笔止损 %s（%s），现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (_usd(fs), src, _usd(ctx["last"]))
    elif hh >= tgt and ctx["last"] < e:
        num["现在许加"] = False
        zh = "保本以后才许加：进场以来最高到过 %s，过了挪成本的价 %s（1.5 倍风险）；照默认做法，那时止损就该挪到成本 %s，这笔回到成本时就该保本出场了。现在价格 %s，已经在成本下面、亏着，不加。" % (
            _usd(hh), _usd(tgt), _usd(e), _usd(ctx["last"]))
    elif hh >= tgt:
        num["现在许加"] = "先挪止损"
        zh = "保本以后才许加：进场以来最高到过 %s，过了我们默认挪成本的价 %s（1.5 倍风险）。照默认做法，止损应该已经挪到成本 %s 了%s。先把止损挪到成本，挪完就许加。" % (
            _usd(hh), _usd(tgt), _usd(e), "，你给的止损是 %s，还没挪" % _usd(us) if us is not None else "")
    else:
        num["现在许加"] = False
        zh = "保本以后才许加：进场 %s，第一笔止损 %s（%s），一倍风险 %s。进场以来最高 %s，还没到挪成本的价 %s（1.5 倍风险）。止损还在成本下面，现在不许加；等涨到 %s、平一半并把止损挪到成本以后再说。" % (
            _usd(e), _usd(fs), src, _usd(R), _usd(hh), _usd(tgt), _usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Add only after breakeven: entry %s, 1R %s, breakeven trigger %s; adding is %s." % (
        _usd(e), _usd(R), _usd(tgt), "allowed" if num["现在许加"] is True else "not allowed yet")}


def trim_far_200(ctx):
    """减仓：离 200 日线太远（经验）：股价比 200 日线高出一半以上，又出现天量却涨不动，先减三分之一。别用：刚启动的票。"""
    b = ctx["bars"]; a = ctx["atr"]; c = ctx["closes"]; last = ctx["last"]
    if len(c) < 200:
        return {"算出来的": {}, "中文": "离 200 日线太远减仓：要 200 根以上日线，这只票的数据不够。", "English": "Needs at least 200 daily bars."}
    m200 = sum(c[-200:]) / 200.0; far = last >= 1.5 * m200; ratio = last / m200 - 1
    vmax = max(x["volume"] for x in b[-252:-5]) if len(b) > 30 else 0
    cand = []
    for j in range(len(b) - 5, len(b)):
        x = b[j]; prev = b[j - 1]["close"]
        if vmax and x["volume"] >= vmax and (x["close"] - prev) < 0.3 * a:
            cand.append(j)
    sh = _held_shares(ctx); cut = sh // 3 if sh else None
    num = {"200 日线": r2(m200), "现价比 200 日线高": "%s%%" % r2(ratio * 100), "高出一半的线": r2(1.5 * m200), "过了这条线": far,
           "一年里的天量（最近 5 天以前）": r2(vmax), "最近 5 天有没有天量却涨不动": [_d(b[j]) for j in cand], "照这个办法该减": bool(far and cand), "减几股（三分之一）": cut}
    if not far:
        zh = "离 200 日线太远减仓：200 日线在 %s，现价 %s %s，还没到高出一半（%s）。这一条现在不用管。" % (
            _usd(m200), _usd(last), ("比它高 %s%%" % r2(ratio * 100)) if ratio >= 0 else ("在它下面 %s%%" % r2(-ratio * 100)), _usd(1.5 * m200))
    elif cand:
        j = cand[-1]
        chg = b[j]["close"] - b[j - 1]["close"]
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，过了一半；%s 那天出了一年来最大的量（%s 股），收盘却%s，算天量涨不动。照这个办法先减三分之一%s。" % (
            _usd(last), _usd(m200), r2(ratio * 100), _d(b[j]), "{:,.0f}".format(b[j]["volume"]), ("只涨了 %s" % _usd(chg)) if chg >= 0 else ("跌了 %s" % _usd(-chg)),
            "，你拿着 %s 股，减 %s 股" % (sh, cut) if sh else "（把你拿着几股告诉我，我算减多少股）")
    else:
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，已经过了一半，离得很远了。但最近 5 天没出现天量涨不动（量要超过一年里的最大量 %s 股、价格涨不到 0.3 个 ATR），先不减；出现那天再减三分之一。" % (
            _usd(last), _usd(m200), r2(ratio * 100), "{:,.0f}".format(vmax))
    return {"算出来的": num, "中文": zh, "English": "Trim when far above the 200-day: price is %s%% above the 200-day (%s). %s" % (
        r2(ratio * 100), _usd(m200), "Trim one third." if (far and cand) else "No trim signal now.")}


def trim_pre_earnings(ctx):
    """减仓：财报前（经验）：财报前浮盈不到 1 倍风险的先平；到过第一目标的只留四分之一。"""
    p = ctx["p"]; ed = p.get("earnings_date")
    if not ctx["held"]:
        return _need_entry_date("财报前减仓")
    if not ed:
        return {"算出来的": {}, "中文": "财报前减仓：要知道下一次财报是哪天（盘前发还是盘后发）。把财报日期告诉我，我按你这一笔算该平多少。",
                "English": "Pre-earnings trim: tell me the next earnings date (and whether it is before the open or after the close)."}
    try:
        edd = _dt.date.fromisoformat(str(ed)[:10])
    except ValueError:
        return {"算出来的": {}, "中文": "财报前减仓：财报日期「%s」看不懂，请按 2021-07-27 这样的格式给。" % ed, "English": "Unreadable earnings date."}
    before_open = str(p.get("timing", "")).lower() in ("before_open", "bmo", "盘前")
    asof = _dt.date.fromisoformat(_d(ctx["bars"][-1]))
    e = ctx["entry"]; fs, src = _first_stop(ctx); R = e - fs; last = ctx["last"]; hh = max(x["high"] for x in ctx["since"])
    pr = (last - e) / R if R > 0 else 0; tgt = e + 1.5 * R; hit_t = hh >= tgt
    sh = _held_shares(ctx)
    act_day = "财报前一个交易日收盘前" if before_open else "财报当天收盘前"
    num = {"财报日": str(edd), "盘前还是盘后": "盘前发" if before_open else ("盘后发" if str(p.get("timing", "")).lower() in ("after_close", "amc", "盘后") else "盘后发（你没说，按盘后算）"), "离今天几个自然日": (edd - asof).days,
           "进场价": r2(e), "第一笔止损": r2(fs), "一倍风险": r2(R), "现在浮盈是几倍风险": r2(pr), "第一目标（1.5 倍风险）": r2(tgt), "到过第一目标": hit_t,
           "最晚什么时候动": act_day}
    if edd < asof:
        return {"算出来的": num, "中文": "财报前减仓：你给的财报日 %s 已经过了（数据到 %s）。把下一次的财报日告诉我。" % (edd, asof), "English": "That earnings date has passed."}
    if hit_t:
        keep = sh // 4 if sh else None
        num.update({"照这个办法": "只留四分之一", "留几股": keep, "平几股": (sh - keep) if sh else None})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔到过第一目标 %s（1.5 倍风险），照这个办法财报前只留四分之一%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, _usd(tgt), "：拿着 %s 股，平 %s 股、留 %s 股" % (sh, sh - keep, keep) if sh else "（把拿着几股告诉我，我算平多少）")
    elif pr < 1:
        num.update({"照这个办法": "全平", "平几股": sh})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔现在浮盈只有 %s 倍风险（现价 %s，进场 %s，一倍风险 %s），不到 1 倍，照这个办法财报前先全平%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, r2(pr), _usd(last), _usd(e), _usd(R), "，%s 股都平掉" % sh if sh else "")
    else:
        num.update({"照这个办法": "这条规矩没说要动"})
        zh = "财报前减仓：财报在 %s（%s）。你这一笔浮盈 %s 倍风险，过了 1 倍，但还没到过第一目标 %s。这条规矩只管两头（不到 1 倍的全平、到过第一目标的留四分之一），这种情况没说要减；照你原来的止损拿着。" % (
            edd, num["盘前还是盘后"], r2(pr), _usd(tgt))
    zh += "第一笔止损是%s。" % src if src.startswith("按") else ""
    return {"算出来的": num, "中文": zh, "English": "Pre-earnings trim: earnings %s; open profit %sR; %s." % (edd, r2(pr), num["照这个办法"])}


# ---------------------------------------------------------------- 二、止盈
def hold_8w(ctx):
    """三周涨两成就多拿（欧奈尔）：突破后 3 周内就涨了 20%，至少拿满 8 周再看。别用：大盘转弱时。"""
    if not ctx["held"]:
        e = ctx["entry"]
        return {"算出来的": {"进场价": r2(e), "涨两成的价": r2(e * 1.2)},
                "中文": "三周涨两成就多拿：从突破买进那天算，3 周（15 个交易日）以内就涨到买价的 1.2 倍（按 %s 买就是 %s），就至少拿满 8 周再看，中间不因为涨了两成就卖。把你的买进日期和价格告诉我，我帮你看中没中、要拿到哪天。" % (_usd(e), _usd(e * 1.2)),
                "English": "Hold 8 weeks after a fast 20%% gain: if price reaches %s within 15 trading days of entry, hold at least 8 weeks." % _usd(e * 1.2)}
    e = ctx["entry"]; seg = ctx["since"]; last = ctx["last"]
    first15 = seg[:15]; tgt = e * 1.2
    hit = [x for x in first15 if x["high"] >= tgt]
    ed = _dt.date.fromisoformat(_d(seg[0])); until = ed + _dt.timedelta(weeks=8)
    asof = _dt.date.fromisoformat(_d(ctx["bars"][-1]))
    mk = _index_down(ctx)
    num = {"进场价": r2(e), "涨两成的价": r2(tgt), "进场以来第几个交易日": len(seg), "前 15 个交易日里到过两成": bool(hit),
           "第一次到的日期": _d(hit[0]) if hit else None, "至少拿到": str(until) if hit else None, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这条在大盘转弱时不用，照平常的止损走。" if mk else "")
    if hit:
        left = (until - asof).days
        zh = "三周涨两成就多拿：你 %s 进场，%s 就涨到了 %s（买价的 1.2 倍），是第 %d 个交易日，算中了。照这个办法至少拿到 %s（8 周）再看，%s。这期间不因为涨了两成就卖；但原来的止损照样管着，跌破了还是要走。%s" % (
            seg[0]["date"][:10], _d(hit[0]), _usd(tgt), seg.index(hit[0]) + 1, until, "还有 %d 天" % left if left > 0 else "已经拿满了，按平常的止盈走", mk_zh)
    elif len(seg) <= 15:
        zh = "三周涨两成就多拿：你进场第 %d 个交易日，进场以来最高 %s，还没到 %s（两成）。还剩 %d 个交易日，这期间到了就至少拿满 8 周（到 %s）。%s" % (
            len(seg), _usd(max(x["high"] for x in seg)), _usd(tgt), 15 - len(seg), until, mk_zh)
    else:
        zh = "三周涨两成就多拿：进场头 15 个交易日里最高只到 %s，没到两成（%s），这一条不适用，照平常的止盈走。" % (_usd(max(x["high"] for x in first15)), _usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Fast-gain hold: %s." % ("hit, hold until %s" % until if hit else "not triggered")}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md「我们」一栏)
TOOLS_EXT = {
    "entry_vol_dryup":   (entry_vol_dryup, "缩量回调后放量启动", ["缩量回调", "放量启动", "缩量回调放量"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_pocket_pivot": (entry_pocket_pivot, "口袋支点", ["pocket pivot", "口袋"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_vcp":         (entry_vcp, "波动一次比一次小以后买", ["VCP", "波动收缩", "收缩形态"], "进场", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_new_base":      (add_new_base, "新平台突破再加", ["新平台加仓", "平台突破加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_pullback_50":   (add_pullback_50, "回踩不破再加", ["回踩加仓", "回踩50日线加仓", "10周线加仓"], "加仓", "试过，次数太少，下不了结论"),
    "add_after_breakeven": (add_after_breakeven, "保本以后才许加", ["保本再加", "保本后加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "trim_far_200":      (trim_far_200, "离 200 日线太远减仓", ["离200日线太远", "乖离减仓", "减仓：离 200 日线太远"], "减仓", "试过，次数太少，下不了结论"),
    "trim_pre_earnings": (trim_pre_earnings, "财报前减仓", ["财报前", "减仓：财报前"], "减仓", "试过：大亏的单子变少，平均每笔几乎没变"),
    "hold_8w":           (hold_8w, "三周涨两成就多拿", ["8周规则", "八周", "三周两成"], "止盈", "试过：在我们的出场里几乎碰不到（多数单子涨到两成之前已经先平了一半）"),
}
