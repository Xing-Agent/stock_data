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


def r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _pct(x):
    return "%s%%" % r2(x)


def _sma_at(c, n, i):
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def _idx(ctx):
    return [b for b in (ctx.get("index") or []) if b.get("close")]


def _no_index(name):
    return {"算出来的": {"缺": "大盘（SPY）日线"},
            "中文": "%s：这一样要看大盘（标普 SPY）的日线，这次平台没有给大盘的数据，算不了。把 SPY 最近一年半的日线一起取来，我就能算。" % name,
            "English": "%s needs the S&P 500 (SPY) daily bars, which were not provided this time. Fetch about 18 months of SPY daily data and I can compute it." % name}


def _short(name, have, need, what):
    return {"算出来的": {"大盘日线有几根": have, "至少要几根": need},
            "中文": "%s：要至少 %d 根大盘日线才算得了（%s），这次只有 %d 根。把 SPY 的日线从更早取起就能算。" % (name, need, what, have),
            "English": "%s needs at least %d SPY daily bars (%s); only %d were provided." % (name, need, what, have)}


# ================================================================ 七、看大环境
def mkt_200ma(ctx):
    ix = _idx(ctx); name = "指数在 200 日线上下"
    if not ix:
        return _no_index(name)
    if len(ix) < 221:
        return _short(name, len(ix), 221, "200 日线再加一个月看方向")
    c = [b["close"] for b in ix]; i = len(c) - 1; m = _sma_at(c, 200, i); m_prev = _sma_at(c, 200, i - 20); last = c[-1]
    above = last > m; up = m > m_prev
    k = 0
    while k < len(c) - 200 and (c[i - k] > _sma_at(c, 200, i - k)) == above:
        k += 1
    num = {"大盘日期": ix[-1]["date"][:10], "SPY 收盘": r2(last), "200 日线": r2(m), "收盘在线上方": above, "离 200 日线": _pct((last / m - 1) * 100),
           "200 日线比一个月前": "高" if up else "低", "已经连着几天在这一边": k}
    zh = "指数在 200 日线上下（费伯）：SPY 最近收盘 %s，200 日线在 %s，%s %s，已经连着 %d 个交易日在这一边；200 日线比一个月前%s。照这一条，%s" % (
        _usd(last), _usd(m), "在线上方" if above else "在线下方", _pct(abs(last / m - 1) * 100), k, "高" if up else "低",
        "现在可以做多。" if above else "现在不开新的多单，等 SPY 收盘重新站上 %s 再说。" % _usd(m))
    if abs(last / m - 1) < 0.02:
        zh += "现在离线不到 2%，这种贴着线来回的时候最容易反复打脸。"
    en = "Index vs 200-day (Faber): SPY closed at %s, 200-day at %s, %s by %s for %d sessions. %s" % (
        _usd(last), _usd(m), "above" if above else "below", _pct(abs(last / m - 1) * 100), k, "Longs allowed." if above else "No new longs until SPY closes back above %s." % _usd(m))
    return {"算出来的": num, "中文": zh, "English": en}


def mkt_ftd(ctx):
    ix = _idx(ctx); name = "跟进日"
    if not ix:
        return _no_index(name)
    if len(ix) < 80:
        return _short(name, len(ix), 80, "要找最近一次调整的低点")
    if not any(b.get("volume") for b in ix[-60:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "跟进日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Follow-through day needs SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c)
    w0 = max(0, n - 60); lo_i = min(range(w0, n), key=lambda j: c[j]); lo = c[lo_i]
    pk = max(c[max(0, lo_i - 120):lo_i + 1]); drop = 1 - lo / pk
    num = {"最近 60 天最低收盘": {"日期": ix[lo_i]["date"][:10], "收盘": r2(lo)}, "从之前高点跌了": _pct(drop * 100)}
    if drop < 0.07:
        num["算不算一次调整"] = False
        return {"算出来的": num, "中文": "跟进日：最近 60 天 SPY 最低收盘 %s（%s），离之前的高点只跌了 %s，不到 7%%，算不上一次调整，跟进日现在用不上（它是用来判断大跌以后能不能重新开始买的）。" % (
            _usd(lo), ix[lo_i]["date"][:10], _pct(drop * 100)),
            "English": "Follow-through day: SPY's deepest close in 60 days was only %s below the prior high, under 7%%, so there is no correction to confirm; the tool does not apply now." % _pct(drop * 100)}
    num["算不算一次调整"] = True
    day = n - lo_i                                 # 低点那天算第 1 天
    ftd = None
    for j in range(lo_i + 3, min(n, lo_i + 15)):   # 第 4 到第 15 天
        if c[j] / c[j - 1] - 1 >= 0.0125 and v[j] > v[j - 1]:
            ftd = j; break
    broke = ftd is not None and min(c[ftd + 1:] or [c[ftd]]) < lo
    num.update({"今天是反弹第几天": day, "跟进日": ({"日期": ix[ftd]["date"][:10], "那天涨了": _pct((c[ftd] / c[ftd - 1] - 1) * 100), "第几天": ftd - lo_i + 1} if ftd is not None else None),
                "跟进日之后又跌破低点": broke})
    if lo_i == n - 1:
        zh = "跟进日：SPY 从之前高点跌了 %s，今天收在这一轮的最低（%s），反弹还没开始。等出现第一天收涨，从那天往后数第 4 到第 15 天，有一天涨 1.25%% 以上、量比前一天大，才叫跟进日。" % (_pct(drop * 100), _usd(lo))
    elif ftd is not None and not broke:
        zh = "跟进日：这一轮 SPY 从高点跌了 %s，%s 收在最低 %s；反弹第 %d 天（%s）涨了 %s、量比前一天大，出了跟进日，之后也没再跌破 %s。照这一条，可以重新开始试着买。失败的跟进日不少，跌破 %s 就算这次失败。" % (
            _pct(drop * 100), ix[lo_i]["date"][:10], _usd(lo), ftd - lo_i + 1, ix[ftd]["date"][:10], num["跟进日"]["那天涨了"], _usd(lo), _usd(lo))
    elif ftd is not None and broke:
        zh = "跟进日：这一轮在 %s 出过跟进日，但之后 SPY 又跌破了 %s 的低点，这次跟进日失败了，要等新的低点和新的跟进日。" % (ix[ftd]["date"][:10], _usd(lo))
    elif day < 4:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天。从第 4 天到第 15 天，等一天涨 1.25%% 以上、量比前一天大，才叫跟进日；中间跌破 %s 就重新数。" % (_pct(drop * 100), ix[lo_i]["date"][:10], _usd(lo), day, _usd(lo))
    elif day <= 15:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天，还没出跟进日（要涨 1.25%% 以上、量比前一天大）。窗口开到第 15 天，还剩 %d 天；中间跌破 %s 就重新数。" % (
            _pct(drop * 100), ix[lo_i]["date"][:10], _usd(lo), day, 15 - day, _usd(lo))
    else:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，到今天反弹已经第 %d 天，第 4 到第 15 天里没出跟进日。照这一条，这次反弹没被确认。" % (_pct(drop * 100), ix[lo_i]["date"][:10], _usd(lo), day)
    en = "Follow-through day: SPY fell %s; low close %s on %s; today is rally day %d. %s" % (
        _pct(drop * 100), _usd(lo), ix[lo_i]["date"][:10], day, ("FTD on %s." % ix[ftd]["date"][:10] + (" It has since failed (low undercut)." if broke else "")) if ftd is not None else "No FTD yet.")
    return {"算出来的": num, "中文": zh, "English": en}


def mkt_distribution(ctx):
    ix = _idx(ctx); name = "派发日"
    if not ix:
        return _no_index(name)
    if len(ix) < 30:
        return _short(name, len(ix), 30, "要数最近 25 个交易日")
    if not any(b.get("volume") for b in ix[-26:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "派发日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Distribution days need SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c); last = c[-1]
    days = []
    for j in range(n - 25, n):
        if c[j] / c[j - 1] - 1 <= -0.002 and v[j] > v[j - 1]:
            days.append(j)
    live = [j for j in days if max(c[j:]) < c[j] * 1.05]     # IBD：之后涨过那天收盘 5% 就划掉
    num = {"最近 25 个交易日的派发日": [{"日期": ix[j]["date"][:10], "跌了": _pct((c[j] / c[j - 1] - 1) * 100)} for j in days],
           "几个": len(days), "去掉之后已经涨回 5% 的还剩几个": len(live), "攒到五六个算走弱": len(live) >= 5}
    lvl = "还算数的攒到 %d 个，照这一条大盘在走弱，先别加新的多单。" % len(live) if len(live) >= 5 else ("还算数的 %d 个，快到五六个了，盯着。" % len(live) if len(live) >= 4 else "还算数的 %d 个，没到五六个。" % len(live))
    zh = "派发日（欧奈尔）：指数跌 0.2%% 以上而且量比前一天大算一个。SPY 最近 25 个交易日（约五周）里有 %d 个%s%s；%s" % (
        len(days), "（" + "、".join(ix[j]["date"][:10] for j in days) + "）" if days else "",
        "，其中 %d 个之后指数已经涨回 5%% 以上，划掉不算" % (len(days) - len(live)) if len(days) > len(live) else "", lvl)
    en = "Distribution days (O'Neil): down 0.2%%+ on higher volume. SPY has %d in the last 25 sessions, %d still counting (those followed by a 5%% rally drop off). %s" % (
        len(days), len(live), "Five or more: the market is under pressure." if len(live) >= 5 else "Fewer than five.")
    return {"算出来的": num, "中文": zh, "English": en}


def mkt_vix(ctx):
    p = ctx["p"]; ix = _idx(ctx); rv = None
    if len(ix) >= 21:
        import math
        rets = [math.log(ix[j]["close"] / ix[j - 1]["close"]) for j in range(len(ix) - 20, len(ix))]
        mu = sum(rets) / len(rets); rv = (sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)) ** 0.5 * (252 ** 0.5) * 100
    ref = "（另外：SPY 最近 20 天实际的年化波动是 %s，这不是波动率指数，只能参考。）" % _pct(rv) if rv is not None else ""
    try:
        vix = float(p["vix"]) if p.get("vix") not in (None, "") else None
    except (TypeError, ValueError):
        vix = None
    if vix is None:
        return {"算出来的": {"缺": "波动率指数（VIX）最近的收盘", "SPY 最近 20 天实际年化波动": r2(rv)},
                "中文": "波动率指数：要 VIX 最近一天的收盘，这次平台没有给，算不了。把 VIX 的数告诉我就行。%s" % ref,
                "English": "VIX: I need the latest VIX close, which was not provided. %s" % ("SPY's realized 20-day volatility is %s (not the VIX)." % _pct(rv) if rv is not None else "")}
    tag = "很高，市场在恐慌" if vix >= 30 else ("偏高" if vix >= 20 else ("偏低，市场比较松懈" if vix < 13 else "正常"))
    return {"算出来的": {"VIX": r2(vix), "算哪一档": tag, "SPY 最近 20 天实际年化波动": r2(rv)},
            "中文": "波动率指数：VIX 现在 %s，%s（30 以上算恐慌，很低算松懈）。这个只用来感觉情绪，不当买卖信号。%s" % (r2(vix), tag, ref),
            "English": "VIX is %s: %s (30+ is fear, very low is complacency). Use it to read sentiment, not as a trade signal." % (r2(vix), {"很高，市场在恐慌": "high, fear", "偏高": "elevated", "偏低，市场比较松懈": "low, complacent", "正常": "normal"}[tag])}


def _swing_lows(c, k=3):
    """波段低点：收盘比左右各 3 天的收盘都低（第 j 根要到 j+3 根收盘才看得出来）。"""
    return [j for j in range(k, len(c) - k) if c[j] < min(c[j - k:j]) and c[j] < min(c[j + 1:j + k + 1])]


def _red_light(c):
    """照我们测红灯时的写法（probe/大周期三步走_1125/改写版_1125.py 的 日线版，解除不要箱底）逐日重放。
    返回 (现在亮不亮, 亮在哪天, 走的哪条路, 明细)。"""
    n = len(c); ma = [None] * n; s = 0.0
    for i in range(n):
        s += c[i]
        if i >= 200: s -= c[i - 200]
        if i >= 199: ma[i] = s / 200
    sw = set(_swing_lows(c))
    def bottom(t):
        lows = sorted(c[j] for j in range(max(0, t - 65), t - 3) if j in sw)
        if not lows: return None
        m = len(lows); return lows[m // 2] if m % 2 else (lows[m // 2 - 1] + lows[m // 2]) / 2
    on, since, how = False, None, None; t = 230
    while t < n:
        bb = bottom(t)
        if bb is None: t += 1; continue
        pre = ma[t] - ma[t - 20] <= 0 and all(c[t - k] < ma[t - k] for k in range(10))
        cf = None; path = None
        if c[t] < bb and c[t] < ma[t] and c[t] / c[t - 10] - 1 < -0.10:
            cf, path = t, "急跌的（收在箱底和 200 日线下面，10 天跌了一成以上）"
        elif pre and c[t] < bb * 0.985:
            mn = c[t]; bounce = False
            for j in range(t + 1, min(t + 16, n)):
                if c[j] >= bb: break
                if c[j] > c[j - 1]: bounce = True
                if bounce and c[j] < mn: cf, path = j, "慢慢跌下来的（200 日线走平向下、跌破箱底 1.5%、反弹收不回又创新低）"; break
                mn = min(mn, c[j])
                if c[j] < bb and c[j] < ma[j] and c[j] / c[j - 10] - 1 < -0.10: cf, path = j, "急跌的（收在箱底和 200 日线下面，10 天跌了一成以上）"; break
            if cf is None: t += 1; continue
        if cf is None: t += 1; continue
        r = None
        for j in range(cf + 10, n):
            if all(c[j - k] > ma[j - k] for k in range(10)) and ma[j] > ma[j - 20]: r = j; break
        if r is None:
            on, since, how = True, cf, path; break
        t = r + 1
    t = n - 1
    return on, since, how, {"200 日线": r2(ma[t]), "200 日线比 20 天前": "高" if ma[t] > ma[t - 20] else "不高", "箱底": r2(bottom(t)), "10 天涨跌": _pct((c[t] / c[t - 10] - 1) * 100)}


def _yellow_light(wk):
    """周线逐周重放，返回 (现在亮不亮, 亮在哪周, 明细)。"""
    c = [b["close"] for b in wk]; n = len(c); ma = [None] * n
    for i in range(39, n):
        ma[i] = sum(c[i - 39:i + 1]) / 40
    on = False; since = None
    for w in range(92, n):
        if on:
            if c[w] > ma[w] and c[w - 1] > ma[w - 1] and ma[w] > ma[w - 1]:
                on = False; since = None
            continue
        if c[w] < min(c[w - 13:w]) and ma[w] < max(ma[w - 51:w + 1]):
            on = True; since = w
    w = n - 1
    return on, since, {"周收盘": r2(c[w]), "之前 13 周最低周收盘": r2(min(c[w - 13:w])), "40 周线": r2(ma[w]), "40 周线过去 52 周最高": r2(max(ma[w - 51:w + 1]))}


def mkt_lights(ctx):
    ix = _idx(ctx); name = "大周期黄灯、红灯"
    sym = str(ctx["p"].get("symbol") or ctx["p"].get("_symbol") or "").upper()
    src, bars = "SPY", ix
    if not ix or len(ix) < 500:
        if sym in ctx["K"]._ETFS and len(ctx["daily_all"]) >= 500:
            src, bars = sym, ctx["daily_all"]
    if not bars:
        return _no_index(name)
    out = {"算的是": src}; zh_parts = []; en_parts = []
    # 黄灯
    wk = ctx["K"]._weekly(bars)
    try:
        last_d = _dt.date(*map(int, bars[-1]["date"][:10].split("-")))
        partial = last_d.weekday() < 4
    except Exception:
        partial = False
    if partial:
        wk = wk[:-1]
    yon = None
    if len(wk) >= 93:
        yon, ysince, ydet = _yellow_light(wk)
        out["黄灯"] = dict({"亮着": yon, "亮在哪周": wk[ysince]["date"][:10] if yon else None, "用到哪一周": wk[-1]["date"][:10] + ("（本周还没走完，用的是上一周）" if partial else "")}, **ydet)
    else:
        out["黄灯"] = {"算不了": "要至少 93 周的周线（约一年十个月的日线），这次只有 %d 周" % len(wk)}
    # 红灯
    c = [b["close"] for b in bars]; ron = None
    if len(c) >= 240:
        ron, rsince, rhow, rdet = _red_light(c)
        out["红灯"] = dict({"亮着": ron, "亮在哪天": bars[rsince]["date"][:10] if ron else None, "走的哪条路": rhow}, **rdet)
    else:
        out["红灯"] = {"算不了": "要至少 240 根日线，这次只有 %d 根" % len(c)}
    # 大周期体检（卡里那两句，原样带上）
    bc = [x for x in (ctx["K"].big_cycle(ctx["K"]._weekly(bars), "周线", 2), ctx["K"].big_cycle(bars, "日线", 3)) if x]
    out["大周期体检"] = [x.get("中文") for x in bc]
    rp = {None: None, (False, False): "0.5%（默认）", (True, False): "0.25%（黄灯减半）", (False, True): "0.125%（红灯减到四分之一）", (True, True): "0.125%（红灯减到四分之一）"}
    key = (bool(yon), bool(ron)) if (yon is not None and ron is not None) else None
    out["每笔风险照这套规则该用"] = rp.get(key)
    yz = "黄灯%s" % ("算不了（%s）" % out["黄灯"]["算不了"] if yon is None else ("亮着（%s 那周亮的）：周收盘跌破了之前 13 周的最低，40 周线也不再创新高，先不开新的多单，手里的不用因为这一条就卖" % out["黄灯"]["亮在哪周"] if yon else "没亮"))
    rz = "红灯%s" % ("算不了（%s）" % out["红灯"]["算不了"] if ron is None else ("亮着（%s 亮的，%s），按这套规则是减仓的信号，减多少由你定" % (out["红灯"]["亮在哪天"], out["红灯"]["走的哪条路"]) if ron else "没亮"))
    zh = "大周期黄灯、红灯（算的是 %s）：%s；%s。" % (src, yz, rz)
    if key:
        zh += "照这套规则，每笔风险用 %s。" % out["每笔风险照这套规则该用"]
    zh += "拿标普 1928–2021 年的数据试过：13 个大顶两种灯都亮了，但亮灯时一般已经离最高点跌了一成上下（黄灯 9.6%、红灯 13.7%）；虚惊也不少，黄灯 29 次、红灯 13 次。所以亮灯是「该小心了」，不是「大顶到了」，也不拿它当做空的理由。"
    if bc:
        zh += " " + " ".join(out["大周期体检"])
    en = "Big-cycle lights (%s): yellow %s, red %s. On S&P 500 data 1928–2021 both lights caught all 13 major tops, but typically after a 10%%-ish decline (yellow 9.6%%, red 13.7%%), with 29 and 13 false alarms. A light means be careful, not that the top is in; never a reason to short." % (
        src, "n/a" if yon is None else ("ON" if yon else "off"), "n/a" if ron is None else ("ON" if ron else "off"))
    return {"算出来的": out, "中文": zh, "English": en}


def _needs(name, what, how):
    return {"算出来的": {"要什么数": what},
            "中文": "%s：这一样要全市场的数（%s），平台现在给不了，单看这只票和大盘算不出来。%s" % (name, what, how),
            "English": "%s needs market-wide data (%s) that the platform does not provide; it cannot be computed from this ticker and SPY alone." % (name, what)}


def mkt_breadth(ctx):
    p = ctx["p"]
    if p.get("pct_above_50ma") not in (None, ""):
        x = float(p["pct_above_50ma"])
        ix = _idx(ctx); hi_note = ""
        if len(ix) >= 252 and ix[-1]["close"] >= 0.98 * max(b["close"] for b in ix[-252:]):
            hi_note = "SPY 现在离一年新高不到 2%，" + ("指数在新高附近而多数票没跟上，这正是它要提醒的情况。" if x < 50 else "多数票也跟上了。")
        return {"算出来的": {"站上 50 日线的占比": r2(x)},
                "中文": "宽度：全市场站上 50 日线的股票占 %s%%。%s只当提醒，不单独当开关。" % (r2(x), hi_note),
                "English": "Breadth: %s%% of stocks are above their 50-day average. Use it as a warning, not a switch." % r2(x)}
    return _needs("宽度", "全市场每只票是否站上 50 日线，或每天涨的家数、跌的家数", "给我「站上 50 日线的股票占多少」这个数（0~100）就能说。只当提醒，不当开关。")


def mkt_newhl(ctx):
    p = ctx["p"]; rows = p.get("nhnl_days") or ([[p["new_highs"], p["new_lows"]]] if p.get("new_highs") not in (None, "") and p.get("new_lows") not in (None, "") else None)
    if rows:
        rows = [[float(a), float(b)] for a, b in rows]; k = 0
        for a, b in reversed(rows):
            if b > a: k += 1
            else: break
        return {"算出来的": {"最近一天新高": rows[-1][0], "最近一天新低": rows[-1][1], "新低多过新高已经连着几天": k},
                "中文": "新高新低：最近一天创一年新高的 %d 家、新低的 %d 家；新低多过新高已经连着 %d 天。这一条平时也常亮（我们试过：平时 7%%~8%% 的日子都亮着），只当提醒。" % (rows[-1][0], rows[-1][1], k),
                "English": "New highs/lows: latest %d highs vs %d lows; lows have exceeded highs for %d days. It flags often in normal times; use as a warning only." % (rows[-1][0], rows[-1][1], k)}
    return _needs("新高新低", "全市场每天创一年新高、新低的家数", "给我最近几天的「新高家数、新低家数」就能数连着几天新低多过新高。平时也常亮，只当提醒。")


def mkt_credit(ctx):
    p = ctx["p"]; s = p.get("credit_spread")
    if isinstance(s, (int, float)):
        s = [s]
    if s:
        s = [float(x) for x in s]
        chg = s[-1] - s[0] if len(s) > 1 else None
        return {"算出来的": {"最近的利差": r2(s[-1]), "这一段变了多少个百分点": r2(chg), "几天": len(s)},
                "中文": "利差：公司债和国债的利差现在 %s 个百分点%s。快速拉大才是提醒（怕大熊市的人拿来减仓）；突发的急跌它来不及反应。" % (
                    r2(s[-1]), "，这 %d 天变了 %+.2f 个百分点" % (len(s), chg) if chg is not None else ""),
                "English": "Credit spread is %s points%s. A rapid widening is the warning; it is too slow for sudden crashes." % (r2(s[-1]), ", %+.2f over %d days" % (chg, len(s)) if chg is not None else "")}
    return _needs("利差", "公司债和国债的利差（比如高收益债利差）最近几周每天的数", "把最近几周的利差数给我（一串数，旧的在前），我就能看是不是在快速拉大。")


# ================================================================ 四、选股（单只票能算的）
def _align(ctx):
    ix = {b["date"][:10]: b["close"] for b in _idx(ctx)}
    rows = [(b["date"][:10], b["close"], ix[b["date"][:10]]) for b in ctx["daily_all"] if b["date"][:10] in ix and ix[b["date"][:10]]]
    return rows


def sel_rs_line(ctx):
    name = "强弱线先创新高"
    if not _idx(ctx):
        return _no_index(name)
    rows = _align(ctx)
    if len(rows) < 140:
        return _short(name, len(rows), 140, "要这只票和 SPY 对得上日子的半年以上")
    rs = [c / s for _, c, s in rows]; px = [c for _, c, _ in rows]; n = len(rs)
    def is_hi(arr, j):
        return arr[j] >= max(arr[max(0, j - 125):j + 1]) - 1e-12
    hit = [j for j in range(n - 10, n) if is_hi(rs, j)]
    px_hi = max(px[-126:]); px_new = is_hi(px, n - 1)
    ok = bool(hit) and not px_new
    sp = [s for _, _, s in rows]; spy_off = (1 - sp[-1] / max(sp[-63:])) * 100
    num = {"强弱线最近 10 天里创过半年新高": bool(hit), "创新高的那几天": [rows[j][0] for j in hit], "股价今天创了半年新高": px_new,
           "股价半年最高收盘": r2(px_hi), "离半年最高": _pct((px[-1] / px_hi - 1) * 100), "符合": ok, "SPY 离三个月最高收盘跌了": _pct(spy_off),
           "大盘在回调（跌了 5% 以上，这一样最适合的时候）": spy_off >= 5}
    if ok:
        zh = "强弱线先创新高（欧奈尔）：这只票对大盘的比值线最近 10 天里创了半年新高（%s），股价还没有（半年最高收盘 %s，现在离它 %s）。符合这一条。股价收盘过 %s，就是强弱线领先的那次突破。" % (
            rows[hit[-1]][0], _usd(px_hi), _pct((px[-1] / px_hi - 1) * 100), _usd(px_hi))
    elif hit and px_new:
        zh = "强弱线先创新高：强弱线和股价今天都创了半年新高，是一起创的，不算「强弱线先」。"
    else:
        zh = "强弱线先创新高：最近 10 天里这只票对大盘的比值线没有创半年新高，不符合这一条。"
    zh += "SPY 现在离三个月最高收盘跌了 %s，%s" % (_pct(spy_off), "正是大盘回调、找下一批龙头的时候。" if spy_off >= 5 else "大盘没在回调，这一样最适合用在大盘回调的时候。")
    en = "RS line new high first (O'Neil): RS line new 6-month high in last 10 days: %s; price at a new 6-month high today: %s. %s" % (
        "yes" if hit else "no", "yes" if px_new else "no", "Qualifies." if ok else "Does not qualify.")
    return {"算出来的": num, "中文": zh, "English": en}


def _breakouts(b, win=20):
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


def sel_first_two(ctx):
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
        return {"算出来的": {"收盘在 200 日线上方": False, "200 日线": r2(ma[-1])},
                "中文": "只做头两个平台（温斯坦、米奈尔维尼）：现在收盘 %s 在 200 日线（%s）下面，这一条用不上：要先站上 200 日线，之后的第 1、2 个平台突破才做。" % (_usd(c[-1]), _usd(ma[-1])),
                "English": "First two bases: price is below the 200-day (%s); the rule only applies after the stock is back above it." % _usd(ma[-1])}
    st = n - 1
    while st > 199 and c[st - 1] > ma[st - 1]:
        st -= 1
    ev = [i for i in _breakouts(b) if i >= st]
    top = max(x["high"] for x in b[-20:]); bot = min(x["low"] for x in b[-20:]); a = ctx["atr"]
    nxt = len(ev) + 1
    num = {"站上 200 日线那天": b[st]["date"][:10], "之后已经突破过几个平台": len(ev), "每次突破": [{"日期": b[i]["date"][:10], "收盘": r2(c[i])} for i in ev],
           "下一个平台算第几个": nxt, "还能做": nxt <= 2, "现在这 20 天的箱顶": r2(top), "箱底": r2(bot), "突破要收在": r2(top + 0.3 * a)}
    if nxt <= 2:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台%s。下一个算第 %d 个，还在可以做的范围里。现在最近 20 天的箱顶 %s、箱底 %s，收盘过 %s 而且放量（比 50 天均量大四成以上），就是这个平台的突破。" % (
            b[st]["date"][:10], len(ev), "（" + "、".join(b[i]["date"][:10] for i in ev) + "）" if ev else "", nxt, _usd(top), _usd(bot), _usd(top + 0.3 * a))
    else:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台（%s），下一个算第 %d 个，照这一条不做了，它是用来躲开涨了很久的票的。" % (
            b[st]["date"][:10], len(ev), "、".join(b[i]["date"][:10] for i in ev), nxt)
    zh += "（平台突破照我们默认做法的认法：收盘过前 20 天最高、放量、箱子上下沿各碰过两次。）"
    en = "First two bases: since crossing above the 200-day on %s the stock has broken out of %d base(s); the next would be #%d, %s." % (b[st]["date"][:10], len(ev), nxt, "still allowed" if nxt <= 2 else "skip by this rule")
    return {"算出来的": num, "中文": zh, "English": en}


def sel_earnings_gap(ctx):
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
        rows.append(dict(i=i, 日期=b[i]["date"][:10], 跳空=_pct(g * 100), 补缺口的价=r2(fill), 之后最低=r2(lo), 补了没有=lo <= fill, 过了几个交易日=days, g=g))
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
        zh = "财报后跳空不补：%s 开盘跳空 %s，但之后最低到过 %s，已经回到跳空前一天的收盘 %s，缺口补上了，不符合这一条。" % (r["日期"], r["跳空"], _usd(r["之后最低"]), _usd(r["补缺口的价"]))
    else:
        zh = "财报后跳空不补：%s 开盘跳空 %s，到今天 %d 个交易日，最低只到 %s，一直没跌回跳空前一天的收盘 %s，缺口没补，符合这一条。认错线就是 %s：哪天跌到那里，缺口就补了。" % (
            r["日期"], r["跳空"], r["过了几个交易日"], _usd(r["之后最低"]), _usd(r["补缺口的价"]), _usd(r["补缺口的价"]))
    if not told:
        zh += "（这是按价格找到的跳空，我没有财报日历，要核对一下 %s 是不是财报后的第一个交易日；不是财报引起的跳空，不算这一条。）" % r["日期"]
    ix = _idx(ctx)
    if len(ix) >= 200:
        cc = [x["close"] for x in ix]; m = sum(cc[-200:]) / 200
        if cc[-1] < m:
            zh += "另外 SPY 现在在 200 日线下面，大盘转弱时这一条不适合用。"
    en = "Earnings gap not filled: gap of %s on %s; fill level %s; lowest since %s; %s." % (r["跳空"], r["日期"], _usd(r["补缺口的价"]), _usd(r["之后最低"]), "filled" if r["补了没有"] else "not filled")
    return {"算出来的": num, "中文": zh, "English": en}


def sel_contraction(ctx):
    b = ctx["bars"]; c = ctx["closes"]
    if len(b) < 60:
        return {"算出来的": {}, "中文": "波动收窄：要至少 60 根日线。", "English": "Needs at least 60 daily bars."}
    def rng(k):
        return sum((x["high"] - x["low"]) / x["close"] for x in b[-k:]) / k * 100
    r10, r50 = rng(10), rng(50); ratio = r10 / r50 if r50 > 0 else None
    above = sum(1 for i in range(len(c) - 60, len(c)) if i >= 49 and c[i] > sum(c[i - 49:i + 1]) / 50)
    hi10 = max(x["high"] for x in b[-10:]); lo10 = min(x["low"] for x in b[-10:])
    num = {"最近 10 天日均波幅": _pct(r10), "最近 50 天日均波幅": _pct(r50), "10 天是 50 天的几成": r2(ratio),
           "算收窄（小于 0.7）": ratio is not None and ratio < 0.7, "相邻档": {"0.6": ratio is not None and ratio < 0.6, "0.8": ratio is not None and ratio < 0.8},
           "过去 60 天收在 50 日线上方的天数": above, "是不是强势股的中继平台（八成以上）": above >= 48, "最近 10 天最高": r2(hi10), "最近 10 天最低": r2(lo10)}
    ok = ratio is not None and ratio < 0.7
    zh = "波动收窄（米奈尔维尼）：最近 10 天平均每天的波幅是 %s，最近 50 天是 %s，10 天是 50 天的 %s 倍。%s" % (
        _pct(r10), _pct(r50), r2(ratio), "小于 0.7，算收窄。" if ok else "不到收窄的程度（要小于 0.7）。")
    zh += "过去 60 天里有 %d 天收在 50 日线上方，%s" % (above, "是它适合的强势股中继平台。" if above >= 48 else "不到八成，不算强势股的中继平台，这一条在这种票上不太适用。")
    if ok:
        zh += "收窄以后看的是往哪边出：收盘过最近 10 天最高 %s 是向上，跌破最低 %s 就不算。" % (_usd(hi10), _usd(lo10))
    en = "Volatility contraction: 10-day average range %s vs 50-day %s (ratio %s). %s" % (_pct(r10), _pct(r50), r2(ratio), "Contracted." if ok else "Not contracted (needs < 0.7).")
    return {"算出来的": num, "中文": zh, "English": en}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md 第七节、第四节「我们」那一栏)
TOOLS_EXT = {
    "mkt_200ma":        (mkt_200ma, "指数在 200 日线上下", ["200日线", "大盘200日线", "费伯", "十个月线"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_ftd":          (mkt_ftd, "跟进日", ["跟进日", "FTD", "follow-through"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_distribution": (mkt_distribution, "派发日", ["派发日", "出货日", "distribution"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_vix":          (mkt_vix, "波动率指数", ["VIX", "恐慌指数", "波动率"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_lights":       (mkt_lights, "大周期黄灯、红灯", ["黄灯", "红灯", "大周期", "见顶了吗"], "看大环境", "试过：13 个大顶都亮了，但虚惊也多"),
    "mkt_breadth":      (mkt_breadth, "宽度", ["市场宽度", "站上50日线的比例", "涨跌家数"], "看大环境", "试过·没试出（当开关或调仓位都没好处）"),
    "mkt_newhl":        (mkt_newhl, "新高新低", ["新高新低家数", "新低多过新高"], "看大环境", "试过：2007 年提前亮了，但平时 7%~8% 的日子都亮着"),
    "mkt_credit":       (mkt_credit, "利差", ["信用利差", "公司债利差"], "看大环境", "试过（在标普上）：2008 那段回撤 −55% → −34%，大涨那几年每年少赚 2 个多点"),
    "sel_rs_line":      (sel_rs_line, "强弱线先创新高", ["强弱线", "RS线", "相对强度线"], "选股", "试过，次数太少，下不了结论"),
    "sel_first_two":    (sel_first_two, "只做头两个平台", ["头两个平台", "第几个平台", "早期平台"], "选股", "试过·没试出"),
    "sel_earnings_gap": (sel_earnings_gap, "财报后跳空不补", ["财报跳空", "跳空不补", "财报后漂移"], "选股", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "sel_contraction":  (sel_contraction, "波动收窄", ["收窄", "VCP", "波幅收窄"], "选股", "试过，次数太少，下不了结论"),
}
