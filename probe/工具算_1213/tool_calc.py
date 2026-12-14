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

try:                                    # 合进卡以后和 key_levels.py 在同一个目录
    import key_levels as K
except Exception:                       # 现在还在 probe/ 里
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills_v2", "xing-ta-master", "scripts"))
    import key_levels as K


def r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _sma(c, n):
    return sum(c[-n:]) / n if len(c) >= n else None


def _atr(bars, n=14):
    return K.atr(bars, n)


def _since(bars, entry_date):
    """进场以来的那几根（含进场那天）。没给日期就只有最后一根。"""
    if not entry_date:
        return bars[-1:]
    seg = [b for b in bars if b["date"][:10] >= str(entry_date)[:10]]
    return seg or bars[-1:]


def _default_stop(bars, a, side):
    if side == "short":
        return max(b["high"] for b in bars[-10:]) + 0.5 * a
    return min(b["low"] for b in bars[-10:]) - 0.5 * a


def _shares(capital, risk_pct, per_share_risk):
    if not capital or not per_share_risk or per_share_risk <= 0:
        return None
    return int(float(capital) * float(risk_pct) / 100.0 / per_share_risk)


def _size_note(ctx, stop):
    """按「一笔最多亏本金的 x%」反推股数的那一句。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    d = abs(e - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it from this stop distance (rule: risk at most %s%% of the account per trade)." % rp
    n = _shares(cap, rp, d)
    afford = int(cap // e) if e > 0 else 0
    n2 = min(n, afford) if n is not None else None
    num = {"本金": cap, "一笔最多亏": r2(cap * rp / 100.0), "每股风险": r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": r2(n2 * e / cap * 100) if n2 is not None and cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (
        _usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk per trade (%s): risk per share %s, buy %s shares, about %s%% of the account." % (
        _usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, num["占本金"])
    if n is not None and n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
        en += " (Risk allows %s shares but cash covers only %s.)" % (n, afford)
    return num, zh, en


# ---------------------------------------------------------------- 一、止损
def stop_pct(ctx):
    e = ctx["entry"]; tiers = {"7%": r2(e * 0.93), "8%": r2(e * 0.92), "5%（相邻档）": r2(e * 0.95), "10%（相邻档）": r2(e * 0.90)}
    st = e * 0.93; num, szh, sen = _size_note(ctx, st)
    return {"算出来的": dict({"进场价": r2(e), "止损价": tiers, "止损距离是几个 ATR": r2(e * 0.07 / ctx["atr"])}, **num),
            "中文": "按固定百分比：进场价 %s，止损放在下方 7%% 也就是 %s（用 8%% 就是 %s），收盘或盘中到了就走。这只票一天正常波动约 %s，7%% 相当于 %s 天的正常波动。%s" % (
                _usd(e), _usd(st), _usd(e * 0.92), _usd(ctx["atr"]), r2(e * 0.07 / ctx["atr"]), szh),
            "English": "Fixed-percent stop: entry %s, stop 7%% below at %s (8%% would be %s). %s" % (_usd(e), _usd(st), _usd(e * 0.92), sen)}


def stop_atr(ctx):
    e, a = ctx["entry"], ctx["atr"]; tiers = {"1.5 倍": r2(e - 1.5 * a), "2 倍（默认）": r2(e - 2 * a), "3 倍": r2(e - 3 * a)}
    st = e - 2 * a; num, szh, sen = _size_note(ctx, st)
    return {"算出来的": dict({"进场价": r2(e), "ATR（14 天）": r2(a), "止损价": tiers, "止损距离": "%s%%" % r2(2 * a / e * 100)}, **num),
            "中文": "按 ATR 倍数：这只票一天正常波动（ATR）约 %s。进场价 %s，止损放在下方 2 倍 ATR 也就是 %s（离进场 %s%%）；想紧一点用 1.5 倍 %s，想松一点用 3 倍 %s。%s" % (
                _usd(a), _usd(e), _usd(st), r2(2 * a / e * 100), _usd(e - 1.5 * a), _usd(e - 3 * a), szh),
            "English": "ATR stop: ATR is about %s. Entry %s, stop 2 ATR below at %s (%s%% away); 1.5 ATR = %s, 3 ATR = %s. %s" % (
                _usd(a), _usd(e), _usd(st), r2(2 * a / e * 100), _usd(e - 1.5 * a), _usd(e - 3 * a), sen)}


def stop_ma(ctx):
    c = ctx["closes"]; last = c[-1]; m = {n: _sma(c, n) for n in (10, 20, 50)}
    rows = {}
    for n, v in m.items():
        if v is not None:
            rows["%d 日线" % n] = {"现在在": r2(v), "收盘在它上方": last > v, "离现价": "%s%%" % r2((last - v) / last * 100)}
    use = 50 if m[50] and last > m[50] else (20 if m[20] and last > m[20] else None)
    if use is None:
        zh = "按收盘跌破均线走：现在收盘 %s 已经在 20 日线（%s）和 50 日线（%s）下面，照这个办法现在就该不在场。要等收盘重新站回均线上方才谈进场。" % (_usd(last), _usd(m[20] or 0), _usd(m[50] or 0))
        en = "MA-close stop: the close %s is already below the 20-day (%s) and 50-day (%s) averages, so by this rule you would be out now." % (_usd(last), _usd(m[20] or 0), _usd(m[50] or 0))
        return {"算出来的": rows, "中文": zh, "English": en}
    st = m[use]; num, szh, sen = _size_note(ctx, st)
    return {"算出来的": dict({"各条均线": rows, "用哪条": "%d 日线" % use}, **num),
            "中文": "按收盘跌破均线走：50 日线现在在 %s，20 日线在 %s。波段用 50 日线、短线用 20 日线：哪天收盘收在线下面，第二天开盘走；盘中刺破不算。均线每天会动，每天收盘后看一眼新的位置。以今天的线位算，离现价 %s%%。%s" % (
                _usd(m[50] or 0), _usd(m[20] or 0), r2((last - st) / last * 100), szh),
            "English": "MA-close stop: 50-day at %s, 20-day at %s. Exit next open after a close below the line; intraday dips do not count. The line moves every day. %s" % (_usd(m[50] or 0), _usd(m[20] or 0), sen)}


def stop_time(ctx):
    e = ctx["entry"]; st = ctx["stop"]; R = e - st; seg = ctx["since"]; days = len(seg)
    best = max(b["high"] for b in seg) - e; now = ctx["last"] - e
    num = {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "0.5 倍风险对应的价": r2(e + 0.5 * R), "拿了几个交易日": days if ctx["held"] else 0,
           "最高浮盈是几倍风险": r2(best / R) if R > 0 and ctx["held"] else None, "现在浮盈是几倍风险": r2(now / R) if R > 0 and ctx["held"] else None}
    if not ctx["held"]:
        zh = "按时间止损：进场价 %s、止损 %s，一倍风险是 %s。规矩是进场满 15 个交易日，最高浮盈从没到过 %s（0.5 倍风险），而且那时还浮亏，就走。把进场日期告诉我，我帮你数到第几天了。另一种更紧的写法（来自《华尔街幽灵》，我们试过也没看出好处）：进场 3 天收盘还没高出成本半个 ATR（也就是 %s）就走。" % (
            _usd(e), _usd(st), _usd(R), _usd(e + 0.5 * R), _usd(e + 0.5 * ctx["atr"]))
        en = "Time stop: entry %s, stop %s, 1R = %s. Rule: after 15 trading days, if the best open profit never reached %s (0.5R) and the trade is under water, exit. Tell me your entry date and I will count the days." % (_usd(e), _usd(st), _usd(R), _usd(e + 0.5 * R))
    else:
        hit = days >= 15 and best < 0.5 * R and now < 0
        zh = "按时间止损：你进场 %s 个交易日了，最高浮盈到过 %s 倍风险，现在是 %s 倍。规矩是满 15 天、最高没到过 0.5 倍、而且还浮亏就走。%s" % (
            days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "三条都中了，照这个办法该走了。" if hit else "现在还没到该走的条件。")
        en = "Time stop: %s trading days in, best open profit %sR, now %sR. %s" % (days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "All three conditions are met: exit." if hit else "Exit conditions are not met yet.")
        num["照这个办法现在该走"] = hit
    return {"算出来的": num, "中文": zh, "English": en}


def stop_chandelier(ctx):
    a = ctx["atr"]; seg = ctx["since"]; hh = max(b["high"] for b in seg); e = ctx["entry"]
    tiers = {"2.5 倍": r2(hh - 2.5 * a), "3 倍（默认）": r2(hh - 3 * a), "3.5 倍": r2(hh - 3.5 * a)}; st = hh - 3 * a
    num, szh, sen = _size_note(ctx, st)
    broke = ctx["held"] and ctx["last"] < st
    if broke:
        return {"算出来的": {"进场以来最高": r2(hh), "ATR": r2(a), "止损价": tiers, "现价": r2(ctx["last"]), "已经跌破": True},
                "中文": "吊灯止损：进场以来最高价 %s，减 3 倍 ATR（%s）得 %s。现价 %s 已经在这条线下面，照这个办法早就该走了，现在不该还拿着。" % (_usd(hh), _usd(3 * a), _usd(st), _usd(ctx["last"])),
                "English": "Chandelier stop: highest high %s minus 3 ATR = %s. Price %s is already below it; by this rule you should be out." % (_usd(hh), _usd(st), _usd(ctx["last"]))}
    return {"算出来的": dict({"进场以来最高": r2(hh), "ATR": r2(a), "止损价": tiers, "在成本上方": st > e}, **num),
            "中文": "吊灯止损：%s最高价 %s，减 3 倍 ATR（%s）得 %s。这条线只上移不下移：以后每创一次新高，就用新的最高价重算一次；收盘跌破就走。%s%s" % (
                "进场以来" if ctx["held"] else "今天的", _usd(hh), _usd(3 * a), _usd(st), "现在这条线已经在你成本上方，等于锁住了利润。" if st > e and ctx["held"] else "", szh),
            "English": "Chandelier stop: highest high %s minus 3 ATR (%s) = %s. It only moves up; recompute on each new high and exit on a close below. %s" % (_usd(hh), _usd(3 * a), _usd(st), sen)}


def stop_sar(ctx):
    b = ctx["bars"][-120:]; af0, afm = 0.02, 0.2
    up = b[1]["close"] >= b[0]["close"]; sar = b[0]["low"] if up else b[0]["high"]; ep = b[0]["high"] if up else b[0]["low"]; af = af0
    for i in range(1, len(b)):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, b[i - 1]["low"], b[i - 2]["low"] if i > 1 else b[i - 1]["low"])
            if b[i]["low"] < sar:
                up = False; sar = ep; ep = b[i]["low"]; af = af0
            elif b[i]["high"] > ep:
                ep = b[i]["high"]; af = min(af + af0, afm)
        else:
            sar = max(sar, b[i - 1]["high"], b[i - 2]["high"] if i > 1 else b[i - 1]["high"])
            if b[i]["high"] > sar:
                up = True; sar = ep; ep = b[i]["high"]; af = af0
            elif b[i]["low"] < ep:
                ep = b[i]["low"]; af = min(af + af0, afm)
    nxt = sar + af * (ep - sar)
    nxt = min(nxt, b[-1]["low"], b[-2]["low"]) if up else max(nxt, b[-1]["high"], b[-2]["high"])   # 标准做法：不许越过最近两天的低点 / 高点
    last = ctx["last"]
    if up:
        num, szh, sen = _size_note(ctx, nxt)
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格下方，是看涨状态，明天的止损点位在 %s（离现价 %s%%）。它每天往上贴近一点，哪天最低价碰到它就走。%s" % (_usd(nxt), r2((last - nxt) / last * 100), szh)
        en = "Parabolic SAR (0.02 / 0.2): the indicator is below price (bullish); tomorrow's stop is %s. It tightens daily; exit when the low touches it. %s" % (_usd(nxt), sen)
    else:
        num = {}
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格上方（%s），是看跌状态。照这个办法现在不该拿着多单；要等价格涨过 %s、指标翻到下面才算重新看涨。" % (_usd(nxt), _usd(nxt))
        en = "Parabolic SAR: the indicator is above price at %s (bearish). By this rule you would not hold a long; it flips bullish above %s." % (_usd(nxt), _usd(nxt))
    return {"算出来的": dict({"明天的 SAR": r2(nxt), "状态": "看涨" if up else "看跌"}, **num), "中文": zh, "English": en}


def _passed(ctx, level):
    """已经拿着时：进场以来最高有没有到过这个价。"""
    return ctx["held"] and max(b["high"] for b in ctx["since"]) >= level


def stop_breakeven(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; t = e + 1.5 * R
    if _passed(ctx, t):
        hh = max(b["high"] for b in ctx["since"])
        if ctx.get("last") is not None and ctx["last"] < e:      # 到过平一半的价位，但现在已经跌回成本下面（跑批-2《647》）
            return {"算出来的": {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "平一半的价": r2(t), "进场以来最高": r2(hh), "已经到过": True, "现价": r2(ctx["last"]), "现价在成本下面": True},
                    "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半、止损挪到成本，跌回成本 %s 时剩下的就该保本出场了。现在价格 %s 已经在成本下面：没照做的话，现在按原来的止损 %s 管，不要往下挪。" % (
                        _usd(e), _usd(st), _usd(R), _usd(t), _usd(hh), _usd(e), _usd(ctx["last"]), _usd(st)),
                    "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Under this method half came off there and the rest was stopped out at cost %s. The price is now %s, below cost: if that was not done, manage it with the original stop at %s and do not move it lower." % (_usd(t), _usd(hh), _usd(e), _usd(ctx["last"]), _usd(st))}
        return {"算出来的": {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "平一半的价": r2(t), "进场以来最高": r2(hh), "已经到过": True, "现在的止损该在": r2(e)},
                "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半，剩下的止损现在应该在成本价 %s；还没做的话现在补上。" % (
                    _usd(e), _usd(st), _usd(R), _usd(t), _usd(hh), _usd(e)),
                "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Half should be off and the stop on the rest should now sit at %s." % (_usd(t), _usd(hh), _usd(e))}
    return {"算出来的": {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "涨到这个价平一半并把止损挪到成本": r2(t), "挪完以后的止损": r2(e)},
            "中文": "挪到成本（我们的默认做法）：进场 %s、止损 %s，一倍风险 %s。涨到 %s（1.5 倍风险）先平一半，同时把剩下那一半的止损从 %s 挪到成本价 %s。挪完以后这笔最坏也不亏。" % (
                _usd(e), _usd(st), _usd(R), _usd(t), _usd(st), _usd(e)),
            "English": "Move to breakeven (our default): entry %s, stop %s, 1R = %s. At %s (1.5R) sell half and move the stop on the rest to %s." % (_usd(e), _usd(st), _usd(R), _usd(t), _usd(e))}


# ---------------------------------------------------------------- 二、止盈
def tp_rr(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st
    lv = {"1.5 倍（默认：平一半）": r2(e + 1.5 * R), "2 倍": r2(e + 2 * R), "3 倍": r2(e + 3 * R)}
    if _passed(ctx, e + 2 * R):
        hh = max(b["high"] for b in ctx["since"]); got3 = hh >= e + 3 * R
        return {"算出来的": {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "目标价": lv, "进场以来最高": r2(hh), "2 倍已经到过": True, "3 倍已经到过": got3},
                "中文": "按固定盈亏比：你进场 %s、当时的止损 %s，一倍风险 %s，2 倍目标 %s、3 倍目标 %s。进场以来最高到过 %s，%s。照这个办法到了就该全平；现在还拿着，就等于已经换成别的办法在拿了，可以改用「跟着均线走」或「吊灯止损」来管剩下的。" % (
                    _usd(e), _usd(st), _usd(R), _usd(e + 2 * R), _usd(e + 3 * R), _usd(hh), "两个目标都到过了" if got3 else "2 倍目标已经到过了，3 倍还没到"),
                "English": "Fixed reward-to-risk: targets %s (2R) and %s (3R); the high since entry is %s, so %s." % (_usd(e + 2 * R), _usd(e + 3 * R), _usd(hh), "both were reached" if got3 else "2R was reached")}
    return {"算出来的": {"进场价": r2(e), "止损": r2(st), "一倍风险": r2(R), "目标价": lv, "2 倍离现价": "%s%%" % r2(2 * R / e * 100)},
            "中文": "按固定盈亏比：进场 %s、止损 %s，一倍风险是 %s。涨到 %s（2 倍风险）或 %s（3 倍风险）全平。我们默认的做法是 %s（1.5 倍）先平一半、剩下的止损挪到成本。" % (
                _usd(e), _usd(st), _usd(R), _usd(e + 2 * R), _usd(e + 3 * R), _usd(e + 1.5 * R)),
            "English": "Fixed reward-to-risk: entry %s, stop %s, 1R = %s. Take all off at %s (2R) or %s (3R). Our default is half off at %s (1.5R)." % (_usd(e), _usd(st), _usd(R), _usd(e + 2 * R), _usd(e + 3 * R), _usd(e + 1.5 * R))}


def tp_pct(ctx):
    e = ctx["entry"]; a = ctx["atr"]
    return {"算出来的": {"进场价": r2(e), "涨 20%": r2(e * 1.2), "涨 25%": r2(e * 1.25), "20% 相当于几天的正常波动": r2(e * 0.2 / a)},
            "中文": "涨两成到两成半就卖（欧奈尔）：从买点 %s 算，%s 到 %s 之间全部卖出。这只票一天正常波动约 %s，涨 20%% 相当于 %s 天的正常波动。" % (
                _usd(e), _usd(e * 1.2), _usd(e * 1.25), _usd(a), r2(e * 0.2 / a)),
            "English": "Sell at +20%% to +25%% (O'Neil): from %s that is %s to %s." % (_usd(e), _usd(e * 1.2), _usd(e * 1.25))}


def tp_ma_trail(ctx):
    c = ctx["closes"]; last = c[-1]; e = ctx["entry"]; volp = ctx["atr"] / last * 100
    use = 10 if volp >= 5 else (20 if volp >= 2.8 else 50)
    m = {n: _sma(c, n) for n in (10, 20, 50)}
    return {"算出来的": {"10 日线": r2(m[10]), "20 日线": r2(m[20]), "50 日线": r2(m[50]), "这只票一天波动": "%s%%" % r2(volp), "建议用": "%d 日线" % use,
                      "这条线在成本上方": (m[use] or 0) > e},
            "中文": "跟着均线走：这只票一天波动约 %s%%，%s，用 %d 日线，现在在 %s。浮盈大了以后，哪天收盘跌破这条线，第二天开盘走；盘中刺破不算。（10 日线 %s、20 日线 %s、50 日线 %s，每天收盘后会变。）" % (
                r2(volp), "算波动大的" if use == 10 else ("算中等的" if use == 20 else "算稳的"), use, _usd(m[use] or 0), _usd(m[10] or 0), _usd(m[20] or 0), _usd(m[50] or 0)),
            "English": "Trail with a moving average: daily range is about %s%%, so use the %d-day, now at %s. Exit the open after a close below it." % (r2(volp), use, _usd(m[use] or 0))}


def tp_prev_low(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    lows = [(i, b[i]["low"]) for i in ls if b[i]["low"] < last][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "跟着前低走：最近没有确认过的回踩低点（要等低点右边走完 5 根才算确认），现在没法用这样工具。", "English": "Trail under swing lows: no confirmed swing low yet."}
    i, lv = lows[-1]; st = lv - 0.5 * a; rising = len(lows) >= 2 and lows[-1][1] > lows[-2][1]
    return {"算出来的": {"最近几个确认的回踩低点": [{"日期": b[j]["date"][:10], "价": r2(v)} for j, v in lows], "止损放在": r2(st), "低点在抬高": rising, "离现价": "%s%%" % r2((last - st) / last * 100)},
            "中文": "跟着前低走：最近一个确认的回踩低点是 %s 的 %s，止损放在它下面半个 ATR，也就是 %s。%s以后每出一个更高的回踩低点（要等右边走完 5 根才算），就把止损挪到新低点下面。" % (
                b[i]["date"][:10], _usd(lv), _usd(st), "低点在一个比一个高，趋势还在。" if rising else "注意：最近这个低点没有比前一个高，趋势已经不算在抬高。"),
            "English": "Trail under swing lows: latest confirmed swing low %s on %s; stop at %s (half an ATR below). Move it up on each higher swing low." % (_usd(lv), b[i]["date"][:10], _usd(st))}


def _resist(ctx):
    b = ctx["bars"][-250:]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    cl = K.cluster([(i, b[i]["high"]) for i in hs], 0.5 * a)
    return sorted([(v, cnt, b[i]["date"][:10]) for v, cnt, i in cl if v > last])


def tp_resistance(ctx):
    res = _resist(ctx); e, st, last = ctx["entry"], ctx["stop"], ctx["last"]; R = e - st
    if not res:
        return {"算出来的": {}, "中文": "到压力位先平：现价上方一年内没有前高，这只票在一年新高附近，没有现成的压力位可用。可以改用「形态量出来的目标」或者「跟着均线走」。",
                "English": "Take profit at resistance: no prior high above price within a year; use a measured target or a trailing average instead."}
    rows = [{"价": r2(v), "碰过几次": c, "最近一次": d, "离现价": "%s%%" % r2((v - last) / last * 100), "是几倍风险": r2((v - e) / R) if R > 0 else None} for v, c, d in res[:3]]
    v0 = res[0][0]
    if ctx["held"] and v0 <= e:
        return {"算出来的": {"上方的压力位": rows, "成本": r2(e)},
                "中文": "到压力位先平：现价上方最近的压力在 %s（一年内碰过 %s 次），但它在你的成本 %s 下面，涨到那里你也还是亏的。所以这样工具现在帮不上「止盈」，这个位置只能当成反弹可能受阻的地方。" % (_usd(v0), res[0][1], _usd(e)),
                "English": "Take profit at resistance: the nearest resistance %s is below your cost %s, so reaching it would still be a loss." % (_usd(v0), _usd(e))}
    return {"算出来的": {"上方的压力位": rows},
            "中文": "到压力位先平：上方最近的压力在 %s（一年内碰过 %s 次，最近一次 %s），离现价 %s%%，相当于 %s 倍风险。第一目标放在这里，到了先平一半。%s" % (
                _usd(v0), res[0][1], res[0][2], r2((v0 - last) / last * 100), rows[0]["是几倍风险"],
                "注意：这个位置还不到 1.3 倍风险，空间太小，不划算。" if rows[0]["是几倍风险"] is not None and rows[0]["是几倍风险"] < 1.3 else ""),
            "English": "Take profit at resistance: nearest resistance %s (touched %s times in a year), %s%% above price, %sR." % (_usd(v0), res[0][1], r2((v0 - last) / last * 100), rows[0]["是几倍风险"])}


def _box(ctx, n):
    b = ctx["bars"][-n - 1:-1]          # 今天以前的 n 天（不含今天），和「突破当天买」一个口径
    return max(x["high"] for x in b), min(x["low"] for x in b)


def tp_measured(ctx):
    out = {}
    for n in (20, 40, 60):
        top, bot = _box(ctx, n); out["看 %d 天" % n] = {"箱顶": r2(top), "箱底": r2(bot), "箱高": r2(top - bot), "量出来的目标": r2(top + (top - bot))}
    top, bot = _box(ctx, 40)
    return {"算出来的": out,
            "中文": "形态量出来的目标：今天以前 40 天的箱体是 %s 到 %s，高 %s。从箱顶往上量一倍，目标是 %s。%s（看 20 天的箱体，目标是 %s；看 60 天是 %s。）" % (
                _usd(bot), _usd(top), _usd(top - bot), _usd(2 * top - bot),
                "今天收盘 %s 已经站上箱顶，这个目标现在作数。" % _usd(ctx["last"]) if ctx["last"] > top else "这个目标要等真的收盘突破 %s 以后才作数；现在还在箱子里，只是预估。" % _usd(top),
                _usd(out["看 20 天"]["量出来的目标"]), _usd(out["看 60 天"]["量出来的目标"])),
            "English": "Measured move: the 40-day box is %s to %s (height %s); projected target %s, valid only after a close above %s." % (_usd(bot), _usd(top), _usd(top - bot), _usd(2 * top - bot), _usd(top))}


def tp_fib(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5)
    if not hs or not ls:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    hi = hs[-1]; lo_c = [i for i in ls if i < hi]
    if not lo_c:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    lo = lo_c[-1]; A, B = b[lo]["low"], b[hi]["high"]; pull = min(x["low"] for x in b[hi:]); d = B - A
    t1, t2 = pull + 1.272 * d, pull + 1.618 * d
    return {"算出来的": {"前一段涨": {"从": r2(A), "到": r2(B), "日期": [b[lo]["date"][:10], b[hi]["date"][:10]], "涨了": r2(d)}, "回调最低": r2(pull), "1.272 倍": r2(t1), "1.618 倍": r2(t2)},
            "中文": "斐波那契扩展：前一段从 %s（%s）涨到 %s（%s），涨了 %s；之后回调最低到 %s。从回调低点往上量，1.272 倍在 %s，1.618 倍在 %s，在这两个位置分批平。" % (
                _usd(A), b[lo]["date"][:10], _usd(B), b[hi]["date"][:10], _usd(d), _usd(pull), _usd(t1), _usd(t2)),
            "English": "Fibonacci extension: prior swing %s to %s; pullback low %s; 1.272x at %s, 1.618x at %s." % (_usd(A), _usd(B), _usd(pull), _usd(t1), _usd(t2))}


def tp_climax(ctx):
    b = ctx["bars"]; a = ctx["atr"]; v20 = sum(x["volume"] for x in b[-21:-1]) / 20.0 if len(b) > 21 else 0; t = b[-1]
    rng = t["high"] - t["low"]; up = t["close"] > t["open"]; ratio = t["volume"] / v20 if v20 else None
    hit = bool(up and ratio and ratio >= 2.5 and rng >= 1.8 * a)
    res = _resist(ctx); near = res and (res[0][0] - t["close"]) <= 0.8 * a
    return {"算出来的": {"今天的量是 20 日均量的几倍": r2(ratio), "今天振幅是几个 ATR": r2(rng / a), "今天收涨": up, "算不算放量大阳线（量 ≥2.5 倍、振幅 ≥1.8 个 ATR、收涨）": hit,
                      "离上方压力不到 0.8 个 ATR": bool(near), "对应的门槛": {"量要到": r2(2.5 * v20), "振幅要到": r2(1.8 * a)}},
            "中文": "放量就先走一部分（《华尔街幽灵》规则三）：今天的量是 20 日均量的 %s 倍，振幅是 %s 个 ATR，%s。门槛是量 2.5 倍以上、振幅 1.8 个 ATR 以上、而且是涨的。%s个股财报后 3 天不用这条，那时放量常常是起点。" % (
                r2(ratio), r2(rng / a), "收涨" if up else "收跌", "今天算，照这个办法收盘前平一半；明天不创新高、又收破今天实体一半就清掉。" if hit else "今天不算，不用动。"),
            "English": "Sell into a volume climax (Phantom of the Pits rule 3): today's volume is %sx the 20-day average and the range is %s ATR. Threshold: 2.5x volume, 1.8 ATR range, up day. %s" % (
                r2(ratio), r2(rng / a), "Today qualifies: sell half before the close." if hit else "Today does not qualify.")}


# ---------------------------------------------------------------- 三、进场
def entry_pullback_ma(ctx):
    c = ctx["closes"]; last = c[-1]; b = ctx["bars"]; v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0 if len(b) > 51 else 0
    rows = {}
    for n in (10, 20, 50):
        v = _sma(c, n)
        if v:
            rows["%d 日线" % n] = {"价": r2(v), "离现价": "%s%%" % r2((last - v) / last * 100), "现价在它上方": last > v}
    volok = v50 and b[-1]["volume"] < 0.7 * v50
    m20 = _sma(c, 20); a = ctx["atr"]; st = (m20 or last) - a
    num, szh, sen = _size_note(dict(ctx, entry=m20 or last), st)
    return {"算出来的": dict({"均线": rows, "今天的量是 50 日均量的": "%s%%" % r2(b[-1]["volume"] / v50 * 100) if v50 else None, "算缩量（不到七成）": bool(volok), "按 20 日线进的止损（线下一个 ATR）": r2(st)}, **num),
            "中文": "回踩均线买：10 日线在 %s、20 日线在 %s、50 日线在 %s。等价格回到线附近、而且量缩到平时的七成以下、当天收在线上方，再进。以 20 日线为例：在 %s 附近进，止损放线下一个 ATR 也就是 %s。今天的量是平时的 %s%%，%s。%s" % (
                _usd(rows.get("10 日线", {}).get("价") or 0), _usd(rows.get("20 日线", {}).get("价") or 0), _usd(rows.get("50 日线", {}).get("价") or 0), _usd(m20 or 0), _usd(st),
                r2(b[-1]["volume"] / v50 * 100) if v50 else "—", "算缩量" if volok else "不算缩量", szh),
            "English": "Buy the pullback to a moving average: 10-day %s, 20-day %s, 50-day %s. Wait for price to return on light volume (under 70%% of average) and close above the line. Using the 20-day: enter near %s, stop %s. %s" % (
                _usd(rows.get("10 日线", {}).get("价") or 0), _usd(rows.get("20 日线", {}).get("价") or 0), _usd(rows.get("50 日线", {}).get("价") or 0), _usd(m20 or 0), _usd(st), sen)}


def entry_breakout_day(ctx):
    b = ctx["bars"]; top = max(x["high"] for x in b[-41:-1]); v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0; t = b[-1]
    broke = t["close"] > top; volx = t["volume"] / v50 if v50 else None; lim = top * 1.05; a = ctx["atr"]; st = top - a
    num, szh, sen = _size_note(dict(ctx, entry=top), st)
    return {"算出来的": dict({"箱顶（前 40 天最高）": r2(top), "最高追到（突破价上方 5%）": r2(lim), "今天收盘站上了箱顶": broke, "量够不够（1.5 倍以上）": bool(broke and (volx or 0) >= 1.5), "今天算不算放量突破": bool(broke and (volx or 0) >= 1.5), "今天的量是 50 日均量的几倍": r2(volx), "量要到（1.5 倍）": r2(1.5 * v50), "止损（箱顶下一个 ATR）": r2(st)}, **num),
            "中文": "突破当天买：箱顶在 %s（前 40 天最高）。哪天放量（量到 50 日均量的 1.5 倍以上，也就是 %s 股以上）收盘站上去，当天买；但价格超过 %s（突破价上方 5%%）就不追了。止损放箱顶下面一个 ATR，%s。今天%s。%s" % (
                _usd(top), "{:,.0f}".format(1.5 * v50), _usd(lim), _usd(st),
                ("收盘已经放量突破，量是平时的 %s 倍，条件满足" % r2(volx) if (volx or 0) >= 1.5 else "收盘站上去了，但量只有平时的 %s 倍、不到 1.5 倍，按规矩不算，不买" % r2(volx)) if broke else "还没突破", szh),
            "English": "Buy the breakout day: box top %s. Buy on a close above it with volume at least 1.5x average, but do not chase above %s. Stop %s. %s" % (_usd(top), _usd(lim), _usd(st), sen)}


def entry_false_break(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b[:-1], 5); a = ctx["atr"]; t = b[-1]
    lows = [b[i]["low"] for i in ls][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "假跌破收回：最近没有确认过的前低，现在没法用。", "English": "False-break reclaim: no confirmed prior low."}
    lv = lows[-1]; hit = t["low"] < lv and t["close"] > lv; st = min(t["low"], lv) - 0.3 * a
    return {"算出来的": {"前低": r2(lv), "今天最低": r2(t["low"]), "今天收盘": r2(t["close"]), "今天算不算（刺破前低又收回上方）": hit, "止损（假跌破最低点下 0.3 个 ATR）": r2(st) if hit else None},
            "中文": "假跌破收回：前低在 %s。要等价格跌破它、又在当天或几天内收盘收回到它上方，收回那天买，止损放在刺破的最低点下面一点。今天%s。提醒：这样工具要挑这只票自己大周期在涨的时候用，在跌的票上抄假跌破是亏的。" % (
                _usd(lv), "最低到 %s、收盘 %s，算收回了，止损放 %s" % (_usd(t["low"]), _usd(t["close"]), _usd(st)) if hit else "还没出现"),
            "English": "False-break reclaim: prior low %s. Wait for a break below it and a close back above; buy that day with a stop just under the spike low. %s" % (_usd(lv), "Today qualifies; stop %s." % _usd(st) if hit else "Not triggered today.")}


# ---------------------------------------------------------------- 五、加仓
def _alloc(ctx, weights, risk_stop_first):
    """按第一笔的风险定总量：第一笔 = 总量 × w1，第一笔打到止损亏的钱 = 本金 × risk_pct。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    if not cap:
        return None
    d = abs(e - risk_stop_first)
    n1 = _shares(cap, rp, d) or 0
    total = int(n1 / weights[0]) if weights[0] else 0
    return [n1] + [int(total * w) for w in weights[1:]]


def add_pyramid(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; lv = [e, e + 1.5 * R, e + 3 * R]; w = [0.5, 0.3, 0.2]; sh = _alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    avg = sum(lv[i] * w[i] for i in range(3))
    if _passed(ctx, lv[1]):
        hh = max(b["high"] for b in ctx["since"]); n_passed = 2 if hh >= lv[2] else 1
        return {"算出来的": {"三笔": rows, "进场以来最高": r2(hh), "已经过去的加仓位": n_passed},
                "中文": "金字塔加仓（5 成、3 成、2 成）：照你 %s 的进场价，第二笔该在 %s、第三笔该在 %s 加。进场以来最高到过 %s，%s。过去的价位不要追着补：现价 %s 离它们已经远了，现在补等于把成本抬高。要加，等它横出一个新平台、再突破时再说。" % (
                    _usd(lv[0]), _usd(lv[1]), _usd(lv[2]), _usd(hh), "两个加仓位都已经过去了" if n_passed == 2 else "第二笔的位置已经过去了", _usd(ctx["last"])),
                "English": "Pyramid adds were due at %s and %s; the high since entry is %s, so %s. Do not chase them now." % (_usd(lv[1]), _usd(lv[2]), _usd(hh), "both have passed" if n_passed == 2 else "the first has passed")}
    return {"算出来的": {"三笔": rows, "三笔买满后的平均成本": r2(avg), "买满后止损至少挪到": r2(lv[1])},
            "中文": "金字塔加仓（5 成、3 成、2 成）：第一笔 %s 进%s；涨到 %s（赚 1.5 倍风险、第一笔止损已经挪到成本）加第二笔%s；再涨到 %s 加第三笔%s。三笔买满后平均成本是 %s，止损至少挪到第二笔的价 %s，这样回调下来整笔不亏。亏着的时候不加。" % (
                _usd(lv[0]), "，%s 股" % sh[0] if sh else "", _usd(lv[1]), "，%s 股" % sh[1] if sh else "", _usd(lv[2]), "，%s 股" % sh[2] if sh else "", _usd(avg), _usd(lv[1])),
            "English": "Pyramid 50/30/20: first buy %s; add at %s (+1.5R, first stop at breakeven); add again at %s. Average cost %s; stop at least at %s once full." % (_usd(lv[0]), _usd(lv[1]), _usd(lv[2]), _usd(avg), _usd(lv[1]))}


def add_oneil(ctx):
    e = ctx["entry"]; st = e * 0.93; lv = [e, e * 1.0225, e * 1.045]; w = [0.5, 0.3, 0.2]; sh = _alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    return {"算出来的": {"三笔": rows, "不再加的线（突破价上方 5%）": r2(e * 1.05), "止损（买点下 7%）": r2(st)},
            "中文": "欧奈尔的加法：突破价 %s 买一半%s；涨到 %s（+2%% 到 +2.5%%）加三成%s；再涨到 %s 加两成%s。价格超过 %s（突破价上方 5%%）就不再加。止损统一放买点下方 7%%，%s。前提是大盘顺风、突破当天放量。" % (
                _usd(e), "，%s 股" % sh[0] if sh else "", _usd(lv[1]), "，%s 股" % sh[1] if sh else "", _usd(lv[2]), "，%s 股" % sh[2] if sh else "", _usd(e * 1.05), _usd(st)),
            "English": "O'Neil adds: half at the pivot %s, 30%% at %s, 20%% at %s; no adds above %s. Stop 7%% below at %s." % (_usd(e), _usd(lv[1]), _usd(lv[2]), _usd(e * 1.05), _usd(st))}


def add_turtle(ctx):
    e, a = ctx["entry"], ctx["atr"]; cap = ctx["capital"]; unit = int(cap * 0.01 / a) if cap else None
    rows = [{"第几份": i + 1, "价": r2(e + 0.5 * a * i), "加完后所有份的止损": r2(e + 0.5 * a * i - 2 * a), "股数": unit} for i in range(4)]
    if unit and unit * e * 4 > cap:
        can = int(cap // (unit * e)) if unit * e > 0 else 0
        return {"算出来的": {"ATR": r2(a), "四份": rows, "每份的大小": "%s 股，约占本金 %s%%" % (unit, r2(unit * e / cap * 100)), "现金够买几份": can},
                "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR = %s 股，一份就要占本金的 %s%%。四份加满要 %s%% 的本金，你的现金%s。这只票波动太小，照搬海龟的四份加法不合适；海龟原本是用在带杠杆的期货上的。价位照旧给你：第一份 %s，之后每涨 %s 加一份，在 %s、%s、%s。" % (
                    unit, r2(unit * e / cap * 100), r2(unit * e * 4 / cap * 100), "只够 %s 份" % can if can else "连一份都不够", _usd(e), _usd(0.5 * a), _usd(rows[1]["价"]), _usd(rows[2]["价"]), _usd(rows[3]["价"])),
                "English": "Turtle adds: one unit is %s shares (%s%% of the account); four units would need %s%% of the account, more than your cash. The method was built for leveraged futures." % (unit, r2(unit * e / cap * 100), r2(unit * e * 4 / cap * 100))}
    return {"算出来的": {"ATR": r2(a), "四份": rows, "每份的大小": "账户的 1% ÷ ATR" + ("= %s 股" % unit if unit else "")},
            "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR%s。第一份 %s 进；每涨半个 ATR（%s）加一份，依次在 %s、%s、%s，最多四份。每加一份，所有份的止损一起上移到最新那份下方 2 个 ATR（四份买满时止损在 %s）。提醒：四份全打到止损大约亏账户的 5%%，比我们默认的一笔 0.5%% 大得多，震荡行情里加完就回吐。" % (
                "，你的账户是每份 %s 股" % unit if unit else "", _usd(e), _usd(0.5 * a), _usd(rows[1]["价"]), _usd(rows[2]["价"]), _usd(rows[3]["价"]), _usd(rows[3]["加完后所有份的止损"])),
            "English": "Turtle adds: unit = 1%% of the account / ATR. Enter at %s, add a unit every half ATR (%s) up to four; all stops move to 2 ATR below the newest unit." % (_usd(e), _usd(0.5 * a))}


def add_box3(ctx):
    """Lin 实盘的做法（2026-12-13）：箱底进、中轴走稳加、放量突破后回踩不破再加；4 : 4 : 2。还在试。"""
    a = ctx["atr"]; n = int(ctx["p"].get("box_days", 40)); top, bot = _box(ctx, n); mid = (top + bot) / 2.0; h = top - bot; last = ctx["last"]
    ok = h >= 2.5 * a
    e1, e2, e3 = bot + 0.25 * a, mid, top; s1 = bot - 0.3 * a; w = [0.4, 0.4, 0.2]
    sh = _alloc(dict(ctx, entry=e1), w, s1)
    avg2 = (e1 * w[0] + e2 * w[1]) / (w[0] + w[1]); avg3 = e1 * w[0] + e2 * w[1] + e3 * w[2]
    hard2 = (e2 - a) >= avg2 + 0.1 * a; hard3 = (e3 - a) >= avg3 + 0.1 * a
    pos = (last - bot) / h if h > 0 else 0.5
    where = "箱底附近" if pos <= 0.25 else ("箱底到中轴之间" if pos < 0.5 else ("中轴到箱顶之间" if pos <= 1 else "已经在箱顶上方"))
    rows = [{"第几笔": 1, "在哪": "箱底附近", "价": r2(e1), "占比": "4 成", "股数": sh[0] if sh else None, "止损": r2(s1)},
            {"第几笔": 2, "在哪": "中轴（连着 2 天收在上方、缩量）", "价": r2(e2), "占比": "4 成", "股数": sh[1] if sh else None, "加完回调一个 ATR 还不亏": hard2},
            {"第几笔": 3, "在哪": "放量突破后回踩箱顶不破", "价": r2(e3), "占比": "2 成", "股数": sh[2] if sh else None, "加完回调一个 ATR 还不亏": hard3}]
    zh = "按箱体分三笔加（4 : 4 : 2）：今天以前 %d 天的箱体是 %s 到 %s，中轴 %s，现价 %s 在%s。" % (n, _usd(bot), _usd(top), _usd(mid), _usd(last), where)
    if not ok:
        zh += "这个箱体只有 %s 个 ATR 高，太窄（要 2.5 个以上），不适合用这套加法。" % r2(h / a)
    else:
        zh += "第一笔在箱底附近 %s 进%s，止损 %s。第二笔等价格连着 2 天收在中轴 %s 上方、而且是缩量的，再加%s。第三笔等放量突破箱顶 %s 以后不追，回踩箱顶不破、收阳再加%s；6 天不回踩就不加这一笔。" % (
            _usd(e1), "，%s 股" % sh[0] if sh else "", _usd(s1), _usd(e2), "，%s 股" % sh[1] if sh else "", _usd(e3), "，%s 股" % sh[2] if sh else "")
        zh += "前两笔的平均成本是 %s：就算后来没突破、掉回来，在中轴附近走也基本不亏。三笔买满平均成本 %s。" % (_usd(avg2), _usd(avg3))
        if not hard3:
            zh += "注意：第三笔加完以后，回调一个 ATR 整笔会回到成本附近，这一笔要少加或不加。"
    return {"算出来的": {"箱体": {"看几天": n, "箱顶": r2(top), "箱底": r2(bot), "中轴": r2(mid), "箱高是几个 ATR": r2(h / a), "够不够宽": ok, "现价在": where},
                      "三笔": rows, "前两笔平均成本": r2(avg2), "三笔平均成本": r2(avg3)},
            "中文": zh,
            "English": "Three-step box adds (40/40/20): %d-day box %s to %s, midline %s. First buy near the bottom at %s (stop %s); add at the midline %s after two closes above it on light volume; add last on a pullback that holds the box top %s after a high-volume breakout. Average cost after two buys: %s." % (
                n, _usd(bot), _usd(top), _usd(mid), _usd(e1), _usd(s1), _usd(e2), _usd(e3), _usd(avg2))}


# ---------------------------------------------------------------- 六、仓位
def size_fixed_risk(ctx):
    e, st = ctx["entry"], ctx["stop"]; num, szh, sen = _size_note(ctx, st)
    return {"算出来的": dict({"进场价": r2(e), "止损": r2(st)}, **num),
            "中文": "每笔亏固定比例（我们的默认做法）：进场 %s、止损 %s。%s止损越远，买得越少；不是拿本金除以股价买满。" % (_usd(e), _usd(st), szh),
            "English": "Fixed-fraction risk (our default): entry %s, stop %s. %s" % (_usd(e), _usd(st), sen)}


def size_vol(ctx):
    a, e, cap = ctx["atr"], ctx["entry"], ctx["capital"]
    if not cap:
        return {"算出来的": {"ATR": r2(a)}, "中文": "按波动定份数：每份 = 账户的 1%% ÷ 这只票的 ATR（现在约 %s）。把本金告诉我，我算出一份是多少股。" % _usd(a),
                "English": "Volatility sizing: one unit = 1%% of the account / ATR (about %s). Tell me your account size." % _usd(a)}
    n = int(cap * 0.01 / a); afford = int(cap // e)
    if n > afford:
        return {"算出来的": {"ATR": r2(a), "按公式一份的股数": n, "按公式一份占本金": "%s%%" % r2(n * e / cap * 100), "现金最多够买": afford},
                "中文": "按波动定份数：这只票一天正常波动约 %s，很小。照公式每份 = 本金 %s 的 1%% ÷ ATR = %s 股，要占本金的 %s%%，一份就超过你的全部本金了。所以这只票用这样工具不合适：最多只能买 %s 股（把现金用完），而且不建议一只票买满。波动这么小的票，改用「每笔亏固定比例」来算更合适。" % (
                    _usd(a), _usd(cap), n, r2(n * e / cap * 100), afford),
                "English": "Volatility sizing: ATR is only %s, so one unit (%s shares) would exceed the whole account. Cash covers at most %s shares; use fixed-fraction risk sizing for a stock this quiet." % (_usd(a), n, afford)}
    return {"算出来的": {"ATR": r2(a), "一份的股数": n, "一份占本金": "%s%%" % r2(n * e / cap * 100), "现金最多够买": afford},
            "中文": "按波动定份数：这只票一天正常波动约 %s。每份 = 本金 %s 的 1%% ÷ ATR = %s 股，约占本金 %s%%。意思是这只票正常波动一天，你的账户大约动 1%%。波动大的票自然买得少。" % (
                _usd(a), _usd(cap), n, r2(n * e / cap * 100)),
            "English": "Volatility sizing: ATR about %s; one unit = 1%% of %s / ATR = %s shares (about %s%% of the account)." % (_usd(a), _usd(cap), n, r2(n * e / cap * 100))}


def size_equal(ctx):
    e, cap = ctx["entry"], ctx["capital"]; n = int(ctx["p"].get("n_positions", 10))
    if not cap:
        return {"算出来的": {}, "中文": "每只一样多的钱：把本金和打算同时拿几只告诉我，我算每只买多少股。", "English": "Equal-dollar sizing: tell me your account size and how many positions you plan to hold."}
    each = cap / n; sh = int(each // e); st = ctx["stop"]; loss = sh * (e - st)
    return {"算出来的": {"打算拿几只": n, "每只的钱": r2(each), "这只买几股": sh, "按默认止损打到会亏": r2(loss), "相当于本金的": "%s%%" % r2(loss / cap * 100)},
            "中文": "每只一样多的钱：本金 %s 分 %d 只，每只 %s，这只票买 %s 股。提醒：这种分法不看止损远近，这一笔要是打到止损（%s）会亏 %s，占本金 %s%%；波动大的票亏得多。" % (
                _usd(cap), n, _usd(each), sh, _usd(st), _usd(loss), r2(loss / cap * 100)),
            "English": "Equal-dollar sizing: %s across %d positions = %s each, %s shares here. If stopped at %s the loss is %s (%s%% of the account)." % (_usd(cap), n, _usd(each), sh, _usd(st), _usd(loss), r2(loss / cap * 100))}


def size_half_kelly(ctx):
    p = ctx["p"]; w = p.get("win_rate"); pay = p.get("payoff")
    if w is None or pay is None:
        return {"算出来的": {}, "中文": "半凯利：要先知道你这套做法的胜率和盈亏比（平均赚的 ÷ 平均亏的）。把这两个数告诉我（至少要 30 笔以上的记录才靠谱），我算给你。没有记录就别用这样工具。",
                "English": "Half Kelly needs your win rate and payoff ratio (average win / average loss) from at least 30 trades."}
    w = float(w); w = w / 100.0 if w > 1 else w; pay = float(pay); k = w - (1 - w) / pay; hk = k / 2.0
    return {"算出来的": {"胜率": w, "盈亏比": pay, "凯利": "%s%%" % r2(k * 100), "半凯利": "%s%%" % r2(hk * 100)},
            "中文": "半凯利：胜率 %s%%、盈亏比 %s，凯利算出来是 %s%%，用一半是 %s%%。%s提醒：这个数对胜率和盈亏比非常敏感，记录少的时候会算得偏大；它比我们默认的一笔 0.5%% 大很多，新手别用。" % (
                r2(w * 100), pay, r2(k * 100), r2(hk * 100), "算出来是负的，说明这套做法长期是亏的，不该下注。" if k <= 0 else "意思是一笔最多拿本金的这么多去冒险。"),
            "English": "Half Kelly: win rate %s%%, payoff %s, Kelly %s%%, half Kelly %s%%." % (r2(w * 100), pay, r2(k * 100), r2(hk * 100))}


# ---------------------------------------------------------------- 四、选股（单只票能算的）
def sel_52w(ctx):
    b = ctx["bars"][-252:]; hh = max(x["high"] for x in b); last = ctx["last"]; off = (hh - last) / hh * 100
    return {"算出来的": {"一年最高": r2(hh), "现价": r2(last), "离一年新高": "%s%%" % r2(off), "算不算（离新高不到 5%）": off <= 5},
            "中文": "创一年新高：一年最高 %s，现价 %s，离新高 %s%%。%s" % (_usd(hh), _usd(last), r2(off), "在 5% 以内，符合这一条。" if off <= 5 else "超过 5%，不符合这一条。"),
            "English": "52-week high: high %s, price %s, %s%% below. %s" % (_usd(hh), _usd(last), r2(off), "Within 5%: qualifies." if off <= 5 else "More than 5% below: does not qualify.")}


def sel_template(ctx):
    c = ctx["closes"]; b = ctx["bars"][-252:]; last = c[-1]
    if len(c) < 222:
        return {"算出来的": {}, "中文": "走势模板：要一年以上的日线才算得了，这只票的数据不够。", "English": "Trend template needs more than a year of daily data."}
    m50, m150, m200 = _sma(c, 50), _sma(c, 150), _sma(c, 200); m200p = sum(c[-222:-22]) / 200.0
    lo, hi = min(x["low"] for x in b), max(x["high"] for x in b)
    chk = [("股价在 50 日线上方", last > m50), ("股价在 150 日线上方", last > m150), ("股价在 200 日线上方", last > m200), ("50 日线在 150 日线上方", m50 > m150),
           ("150 日线在 200 日线上方", m150 > m200), ("200 日线比一个月前高", m200 > m200p), ("比一年低点高出三成以上", last >= lo * 1.3), ("离一年高点不到 25%", last >= hi * 0.75)]
    n = sum(1 for _, v in chk if v); miss = [k for k, v in chk if not v]
    return {"算出来的": {"逐条": [{"条件": k, "过了": bool(v)} for k, v in chk], "过了几条": "%d / 8" % n, "50 日线": r2(m50), "150 日线": r2(m150), "200 日线": r2(m200), "一年低点": r2(lo), "一年高点": r2(hi)},
            "中文": "走势模板（米奈尔维尼）：8 条里过了 %d 条。%s（第 9 条「相对强度排名 70 以上」要和全市场比，这里没算。）" % (n, "全过了，走势符合模板。" if not miss else "没过的：" + "、".join(miss) + "。"),
            "English": "Trend template (Minervini): %d of 8 checks pass. %s" % (n, "All pass." if not miss else "Failing: %d checks." % len(miss))}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
TOOLS = {
    "stop_pct":        (stop_pct, "固定百分比止损", ["固定百分比", "7%止损", "8%止损"], "止损", "试过·没试出：两段时间都没看出比默认做法好"),
    "stop_atr":        (stop_atr, "ATR 倍数止损", ["ATR倍数", "ATR止损", "两倍ATR"], "止损", "试过·没试出"),
    "stop_ma":         (stop_ma, "收盘跌破均线", ["均线止损", "跌破50日线", "跌破20日线"], "止损", "试过·没试出"),
    "stop_time":       (stop_time, "时间止损", ["时间止损"], "止损", "试过·没试出：15 天、3 天两种写法都是，早早赶走的单子里有一两成后来涨起来了"),
    "stop_chandelier": (stop_chandelier, "吊灯止损", ["吊灯", "chandelier"], "止损", "试过·没试出"),
    "stop_sar":        (stop_sar, "抛物线（SAR）", ["SAR", "抛物线"], "止损", "试过·没试出"),
    "stop_breakeven":  (stop_breakeven, "挪到成本", ["保本", "挪成本", "保本止损"], "止损", "默认做法（试过·站住）"),
    "tp_rr":           (tp_rr, "固定盈亏比", ["盈亏比", "2R", "3R"], "止盈", "试过·没试出"),
    "tp_pct":          (tp_pct, "涨两成到两成半就卖", ["涨20%卖", "两成"], "止盈", "试过·没试出"),
    "tp_ma_trail":     (tp_ma_trail, "跟着均线走", ["均线跟踪", "均线止盈"], "止盈", "试过·没试出（2008 那段更好，另一段更差）"),
    "tp_prev_low":     (tp_prev_low, "跟着前低走", ["前低", "抬高的低点"], "止盈", "试过·没试出"),
    "tp_resistance":   (tp_resistance, "到压力位先平", ["压力位", "前高止盈"], "止盈", "试过·没试出"),
    "tp_measured":     (tp_measured, "形态量出来的目标", ["量度目标", "等距"], "止盈", "试过·没试出：只在 2015–2021 好"),
    "tp_fib":          (tp_fib, "斐波那契扩展", ["斐波那契", "1.618"], "止盈", "试过·没试出"),
    "tp_climax":       (tp_climax, "放量就先走一部分", ["放量减仓", "高潮式上涨", "放量大阳线"], "止盈", "试过·没试出：影响很小，两段有正有负"),
    "entry_pullback_ma": (entry_pullback_ma, "回踩均线买", ["回踩均线", "回踩20日线", "回踩50日线"], "进场", "试过·没试出"),
    "entry_breakout_day": (entry_breakout_day, "突破当天买", ["突破买", "追突破"], "进场", "试过·没试出：两段时间每笔都不如等回踩"),
    "entry_false_break": (entry_false_break, "假跌破收回", ["假跌破", "弹簧", "spring"], "进场", "试过·没试出；要挑这只票自己在涨的时候用"),
    "add_pyramid":     (add_pyramid, "金字塔加仓", ["金字塔"], "加仓", "试过·没试出"),
    "add_oneil":       (add_oneil, "欧奈尔的加法", ["欧奈尔加仓"], "加仓", "试过·没试出"),
    "add_turtle":      (add_turtle, "海龟的加法", ["海龟加仓"], "加仓", "试过·没试出：赚得更多，最深亏也更深"),
    "add_box3":        (add_box3, "按箱体分三笔加", ["箱体加仓", "箱底中轴突破", "4:4:2"], "加仓", "试过：不会多赚，好处是回撤小（比一次下满最深亏损约一半）；箱底那一笔要挑这只票自己大周期在涨的时候"),
    "size_fixed_risk": (size_fixed_risk, "每笔亏固定比例", ["固定风险", "按止损算股数"], "仓位", "默认做法"),
    "size_vol":        (size_vol, "按波动定份数", ["按ATR定仓位", "波动仓位"], "仓位", "试过·没试出"),
    "size_equal":      (size_equal, "每只一样多的钱", ["等金额", "平均分"], "仓位", "试过·没试出"),
    "size_half_kelly": (size_half_kelly, "半凯利", ["凯利", "kelly"], "仓位", "没试过"),
    "sel_52w":         (sel_52w, "创一年新高", ["52周新高", "一年新高"], "选股", "试过·没试出"),
    "sel_template":    (sel_template, "走势模板", ["趋势模板", "米奈尔维尼模板"], "选股", "试过·没试出"),
}


def _load_ext():
    """同目录下的 tools_*.py（各 chat 分头写的）：每个文件给一个 TOOLS_EXT，格式和 TOOLS 一样。"""
    import glob, importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    for path in sorted(glob.glob(os.path.join(here, "tools_*.py"))):
        try:
            sp = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
            for k, v in getattr(m, "TOOLS_EXT", {}).items():
                if k not in TOOLS:
                    TOOLS[k] = v
        except Exception:
            continue


_load_ext()


def _find(name):
    s = str(name or "").strip()
    if s in TOOLS:
        return s
    low = s.lower().replace(" ", "")
    for k, (_, zh, alias, _, _) in TOOLS.items():
        if low == zh.replace(" ", "").lower() or low in [x.lower().replace(" ", "") for x in alias]:
            return k
    for k, (_, zh, alias, _, _) in TOOLS.items():
        if low and (low in zh.replace(" ", "").lower() or any(low in x.lower() or x.lower() in low for x in alias)):
            return k
    return None


def _main(data, params=None):
    p = K._as_params(params)
    if str(p.get("tool", "")).lower() in ("list", "清单", ""):
        return {"能算的工具": [{"代号": k, "名字": v[1], "哪一类": v[3], "我们试的结果": v[4]} for k, v in TOOLS.items()],
                "怎么用": "params 里传 tool（代号或名字）；要算股数再传 capital；已经拿着的传 entry、entry_date。"}
    key = _find(p.get("tool"))
    if not key:
        return {"error": "工具箱里没有叫「%s」的能算的工具" % p.get("tool"), "能算的工具": [v[1] for v in TOOLS.values()],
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
    bars = daily[-260:]; a = _atr(bars); last = bars[-1]["close"]
    fn, zh, _, cat, status = TOOLS[key]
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
            stop = _default_stop(be, _atr(be), side)
        else:
            stop = _default_stop(bars, a, side)
    else:
        stop = _default_stop(bars, a, side)
    stop_note = None
    if side == "long" and stop >= entry:
        stop_note = "%s的止损 %s 在进场价 %s 上方，没法用，这里改按「进场价下方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法（前 10 天最低 − 半个 ATR）得出", r2(stop), r2(entry), r2(entry - a))
        stop = entry - a
    if side == "short" and stop <= entry:
        stop_note = "%s的止损 %s 在进场价 %s 下方，没法用，这里改按「进场价上方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法得出", r2(stop), r2(entry), r2(entry + a))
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
           "since": _since(bars, p.get("entry_date")), "held": bool(p.get("entry_date")),
           "daily_all": daily, "m5": m5, "h1": K.merge(m5, 12) if m5 else [], "index": idx, "K": K}
    out = fn(ctx)
    res = {"工具": zh, "哪一类": cat, "数据到": bars[-1]["date"][:10], "现价": r2(last), "ATR（14 天）": r2(a),
           "用的进场价": r2(entry), "用的止损": r2(stop) if (not p.get("stop") or stop_note) else "%s（用户给的）" % r2(stop),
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


def main(data, params=None):
    try:
        return _main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照工具箱的文字说明回答，并说明这次没算出具体价位。"}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin), json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
