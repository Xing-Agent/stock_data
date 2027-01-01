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
import datetime as _dt

TIERS = [0.382, 0.5, 0.618]
DEAD = 0.618   # 底线：收盘跌破回撤 0.618，这一段不再当回调看


def _clean(bars):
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


def adjust_for_splits(bars, actions):
    bars = sorted(_clean(bars), key=lambda b: b["date"])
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


def check_jumps(bars):
    odd = []
    for a, b in zip(bars, bars[1:]):
        if a["close"] > 0:
            chg = b["close"] / a["close"] - 1
            if chg <= -0.4 or chg >= 1.0:
                odd.append({"date": b["date"], "change_pct": round(chg * 100, 1)})
    return odd


def merge(bars, n):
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


def sma(vals, n, i):
    return sum(vals[i - n + 1:i + 1]) / n if i >= n - 1 else None


def atr(bars, n=14):
    trs = []
    for i, b in enumerate(bars):
        pc = bars[i - 1]["close"] if i else b["close"]
        trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    return sum(trs[-n:]) / min(n, len(trs))


def regime(bars):
    """卡里的日线行情三分法。"""
    c = [b["close"] for b in bars]
    i = len(c) - 1
    if i < 53:
        return "数据不够"
    m20, m50, m20p = sma(c, 20, i), sma(c, 50, i), sma(c, 20, i - 3)
    if c[i] > m20 > m50 and m20 > m20p:
        return "上涨"
    if c[i] < m20 < m50 and m20 < m20p:
        return "下跌"
    return "震荡"


def _bj(s):
    """V0.30.30：平台给的是世界标准时间，直接截出来会被当成美东（《1569附3》：写成「美东 21:59」）。一律换成北京时间并写明。"""
    try:
        import datetime as _d
        x = _d.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if not x.tzinfo:
            return str(s)[:10]
        return x.astimezone(_d.timezone(_d.timedelta(hours=8))).strftime("北京时间 %Y-%m-%d %H:%M")
    except Exception:
        return str(s)[:10]


def swings(bars, n):
    """左右各 n 根确认过的摆动高点、低点。并列时取最早的一根。"""
    hs, ls = [], []
    for i in range(n, len(bars) - n):
        win = bars[i - n:i + n + 1]
        if bars[i]["high"] == max(x["high"] for x in win) and all(x["high"] < bars[i]["high"] for x in bars[i - n:i]):
            hs.append(i)
        if bars[i]["low"] == min(x["low"] for x in win) and all(x["low"] > bars[i]["low"] for x in bars[i - n:i]):
            ls.append(i)
    return hs, ls


def zigzag(bars, hs, ls, min_move):
    """把摆动点连成一段一段：相邻两个拐点至少差 min_move，同向的只留更极端的那个。"""
    pts = sorted([(i, "H", bars[i]["high"]) for i in hs] + [(i, "L", bars[i]["low"]) for i in ls])
    piv = []
    for i, t, v in pts:
        if not piv:
            piv.append((i, t, v))
            continue
        pi, pt, pv = piv[-1]
        if t == pt:
            if (t == "H" and v > pv) or (t == "L" and v < pv):
                piv[-1] = (i, t, v)
        elif abs(v - pv) >= min_move:
            piv.append((i, t, v))
    return piv


def cluster(levels, width):
    """把靠得近（width 以内）的价位并成一档，返回 (中心价, 碰过几次, 最近一次的位置)。"""
    out = []
    for i, v in sorted(levels, key=lambda x: x[1]):
        if out and v - out[-1]["hi"] <= width:
            g = out[-1]
            g["vals"].append(v)
            g["hi"] = v
            g["last"] = max(g["last"], i)
        else:
            out.append({"vals": [v], "hi": v, "last": i})
    return [(sum(g["vals"]) / len(g["vals"]), len(g["vals"]), g["last"]) for g in out]


def r2(x):
    return None if x is None else round(x, 2)


def _usd(x):
    return "{:,.0f}".format(x)


def _money(x):
    return ("%d 万" % (x / 1e4)) if x >= 1e4 and x % 1e4 == 0 else "{:,.0f}".format(x)


def plan(bars, side, a, p):
    n, k = int(p.get("swing_n", 5)), float(p.get("leg_atr", 3))
    min_start = float(p.get("min_start", 0.382))
    hs, ls = swings(bars, n)
    piv = zigzag(bars, hs, ls, k * a)
    want_end, want_start = ("H", "L") if side == "long" else ("L", "H")
    leg = None
    for j in range(len(piv) - 1, 0, -1):
        if piv[j][1] == want_end and piv[j - 1][1] == want_start:
            leg = (piv[j - 1], piv[j])
            break
    if not leg:
        return {"error": "没找到一段已确认的" + ("上涨段" if side == "long" else "下跌段")}
    (si, _, sv), (ei, _, ev) = leg
    # 价格已经越过这一段的终点（还在创新高 / 新低）：把终点顺延到之后的最高 / 最低点，标成「还没确认」
    prov = False
    if side == "long":
        m = max(range(ei, len(bars)), key=lambda q: (bars[q]["high"], -q))
        if bars[m]["high"] > ev:
            ei, ev, prov = m, bars[m]["high"], True
    else:
        m = min(range(ei, len(bars)), key=lambda q: (bars[q]["low"], q))
        if bars[m]["low"] < ev:
            ei, ev, prov = m, bars[m]["low"], True
    rng = abs(ev - sv)
    after = bars[ei + 1:]
    sign = -1 if side == "long" else 1          # 回踩的方向：做多往下，做空往上
    lvl = lambda f: ev + sign * f * rng
    if side == "long":
        ext = min([b["low"] for b in after], default=ev)
        depth = (ev - ext) / rng if rng else 0
        cdepth = (ev - min([b["close"] for b in after], default=ev)) / rng if rng else 0
    else:
        ext = max([b["high"] for b in after], default=ev)
        depth = (ext - ev) / rng if rng else 0
        cdepth = (max([b["close"] for b in after], default=ev) - ev) / rng if rng else 0
    # 前面这一段走得有多强：这一段的幅度是几倍 ATR（用这一段终点那天的 ATR）。强 → 回踩一般浅，从 0.382 起等；中 → 0.5；弱 → 0.618
    t_leg, t_pb = ei - si, len(after)
    a_end = atr(bars[:ei + 1]) or a
    mult = rng / a_end if a_end else 0
    strong, mid = float(p.get("strong_atr", 7.2)), float(p.get("mid_atr", 4.6))
    grade = "强" if mult > strong else "中" if mult > mid else "弱"
    start = {"强": TIERS[0], "中": TIERS[1], "弱": TIERS[2]}[grade]
    start = max(start, min_start)
    near, far = lvl(start), lvl(DEAD)
    stop = far + sign * 0.5 * a
    stop, _rnd = _off_round(stop, a, sign)      # 止损离整数关口太近就往外挪一点（经验做法，没单独试过）
    t1 = ev
    rr = lambda entry: round(abs(t1 - entry) / abs(entry - stop), 2) if entry != stop else None
    status = "有效"
    if cdepth > DEAD:
        status = "收盘已经跌破回撤 0.618 这条底线，这一段不再当回调看，不等了" if side == "long" else "收盘已经涨过反抽 0.618 这条底线，这一段不再当反抽看，不等了"
    if (side == "long" and ext < sv) or (side == "short" and ext > sv):
        status = "已经跌破起涨点，要改判趋势" if side == "long" else "已经涨过起跌点，要改判趋势"
    if prov and status == "有效":
        status = "有效（终点是到今天为止的最高点，还没确认；再创新高要重算）" if side == "long" else "有效（终点是到今天为止的最低点，还没确认；再创新低要重算）"
    # 必须原样写进回答的话：脚本直接拼好，模型逐句照抄（卡里写的「必须说」两版都漏，所以挪到这里）
    ok = status.startswith("有效")
    zh, en = [], []
    risk = abs(near - stop)
    n_sh = int(500 // risk) if risk > 0 else 0
    if ok:
        if side == "long":
            zh.append("前面这一段走得%s（幅度是 %.1f 倍 ATR），所以从回撤 %s 起等，也就是 %s；0.618（%s）是底线，收盘跌破就不等了。" % (grade, mult, start, r2(near), r2(far)))
            en.append("The prior leg was %s (%.1f x ATR), so the waiting zone starts at the %s retracement, %s. The 0.618 level (%s) is the line in the sand: a close below it and the setup is off." % ({"强": "strong", "中": "medium", "弱": "weak"}[grade], mult, start, r2(near), r2(far)))
        else:
            zh.append("前面这一段跌得%s（幅度是 %.1f 倍 ATR），所以从反抽 %s 起等，也就是 %s；0.618（%s）是底线，收盘涨过就不等了。" % (grade, mult, start, r2(near), r2(far)))
            en.append("The prior down leg was %s (%.1f x ATR), so the waiting zone starts at the %s bounce, %s. The 0.618 level (%s) is the line in the sand: a close above it and the setup is off." % ({"强": "strong", "中": "medium", "弱": "weak"}[grade], mult, start, r2(near), r2(far)))
        zh.append("第一目标：%s（这一段的终点）。第二目标：没有。到第一目标以后，剩下的这样走：止损挪到成本；之后日线收盘%s 20 日均线就全走。" % (r2(t1), "跌破" if side == "long" else "站回"))
        en.append("Target 1: %s (the end of the leg). There is no second target. After target 1, manage what is left like this: move the stop to your entry price, then exit everything on a daily close %s the 20-day moving average." % (r2(t1), "below" if side == "long" else "back above"))
        if abs(bars[-1]["close"] - t1) < 1.0 * a:
            _l = r2(bars[-1]["close"])
            if side == "long":
                zh.insert(0, "🔴 先说清楚（这句放在计划最前面）：现价 %s 就贴着这一段的高点 %s，现在这个位置不追。这份计划是等价格先回踩到 %s 一带再买；下面写的「第一目标 %s」是回踩买进以后的目标，不是从现价算的。不回踩就没有这笔。" % (_l, r2(t1), r2(near), r2(t1)))
                en.insert(0, "First, to be clear: the price (%s) is right at the high of this leg (%s), so this is not a place to chase. The plan waits for a pullback to around %s; \"target 1 at %s\" below is the target after buying the pullback, not from the current price. No pullback, no trade." % (_l, r2(t1), r2(near), r2(t1)))
            else:
                zh.insert(0, "🔴 先说清楚（这句放在计划最前面）：现价 %s 就贴着这一段的低点 %s，现在这个位置不追空。这份计划是等价格先反抽到 %s 一带再空；下面写的「第一目标 %s」是反抽空进以后的目标，不是从现价算的。不反抽就没有这笔。" % (_l, r2(t1), r2(near), r2(t1)))
                en.insert(0, "First, to be clear: the price (%s) is right at the low of this leg (%s), so this is not a place to chase a short. The plan waits for a bounce to around %s; \"target 1 at %s\" below is the target after shorting the bounce, not from the current price. No bounce, no trade." % (_l, r2(t1), r2(near), r2(t1)))
        far_note = abs(near - bars[-1]["close"]) > 3 * a
        if far_note:
            zh.append("等待位离现价比较远（超过 3 倍 ATR），可能等不到。")
            en.append("The waiting zone is far from the current price (more than 3 x ATR). It may never get there.")
        zh.append("在 %s 进，到第一目标是 %s 倍风险。" % (r2(near), rr(near)))
        en.append("Entering at %s, target 1 is %s times the risk." % (r2(near), rr(near)))
        if (rr(near) or 0) < 1.3:
            e13 = (t1 + 1.3 * stop) / 2.3
            zh.append("🔴 这不到 1.3 倍，在 %s 不够做。要等到 %s 或更靠近 0.618 的位置（那里才到 1.3 倍）再看扳机；等不到就不做。计划里的进场价写 %s，不写 %s。" % (r2(near), r2(e13), r2(e13), r2(near)))
            en.append("That is below 1.3, so %s is not good enough. Wait for %s or closer to the 0.618 line (that is where it reaches 1.3) before looking for a trigger; if it never gets there, no trade. Use %s as the entry in the plan, not %s." % (r2(near), r2(e13), r2(e13), r2(near)))
        pass
    else:
        zh.append("现在不做%s：%s。" % ("多" if side == "long" else "空", status))
        en.append("No %s setup right now: %s" % ("long" if side == "long" else "short", "the pullback has closed through the 0.618 line or the start of the leg, so this leg no longer counts." ))
    # 进场价全篇只用一个：到第一目标不足 1.3 倍风险时用挪过的那个价（e13），否则用等待区近的一头。等待区、股数、仓位都按它算（测试-1 A-1215-03）。
    ent = ((t1 + 1.3 * stop) / 2.3) if (ok and (rr(near) or 0) < 1.3) else near
    risk_e = abs(ent - stop)
    n_she = int(500 // risk_e) if risk_e > 0 else 0
    kind = infer_kind(p)
    SAME_ZH = "你手上要是已经有同方向的单子（比如别的科技股、纳指、比特币），这几笔会一起涨跌；合起来最多亏的钱，别超过账户的 2%（常用的经验值，我们没拿历史试过）。"
    SAME_EN = "If you already hold other positions in the same direction (other tech stocks, the Nasdaq, bitcoin), they tend to move together. Keep the combined worst-case loss under 2% of the account (a common rule of thumb; we have not tested it on history)."
    WIN_ZH = "拿过去的数据试过（美股个股，2005–2021 年）：这种做法十笔里大约赚四笔（含先平一半、剩下保本走掉的），连着亏七八笔历史上真出现过。所以连亏几笔不等于方法坏了：每笔照样只按最多亏账户 0.5% 来做，不要加码去追回来。"
    WIN_EN = "Tested on past data (US stocks, 2005-2021): this approach makes money on about four trades in ten (counting those where half was taken off and the rest exited at breakeven), and runs of seven or eight losses in a row did happen. A losing streak does not mean the method is broken: keep each trade sized to lose at most 0.5% of the account, and do not size up to win it back."
    def shares(n):
        return ("约 %d 股" % n) if n >= 1 else "不到 1 股（止损离得远，所以很小）"
    def shares_en(n):
        return ("about %d shares" % n) if n >= 1 else "less than 1 share (the stop is far away, so the size is tiny)"
    _hascap = float(p.get("capital") or 0) > 0
    if ok and risk_e > 0 and ent > 0:
        xpct = risk_e / ent * 100
        ypct = min(100.0, 0.5 / xpct * 100)
        if side == "long":
            blk_zh = ("这笔如果错了，从进场到计划失效线大约亏 %.1f%%。按每笔最多亏账户的 0.5%% 算（默认值，你可以改），这笔最多买账户的 %.0f%%。举个例子：10 万本金、这笔最多亏 500，在 %s 进、止损 %s，%s%s" % (xpct, ypct, r2(ent), r2(stop), shares(n_she), "。" if _hascap else "；把你的本金告诉我，我按你的算。")) + SAME_ZH + WIN_ZH
            blk_en = ("If this trade is wrong, the loss from entry to the invalidation line is about %.1f%%. Risking at most 0.5%% of the account per trade (a default you can change), this position can be at most %.0f%% of the account. Example: a $100,000 account risking $500, entering at %s with the stop at %s, is %s%s " % (xpct, ypct, r2(ent), r2(stop), shares_en(n_she), "." if _hascap else "; tell me your account size and I will redo it.")) + SAME_EN + " " + WIN_EN
        else:
            frac = 0.5      # 空单按一笔最多亏账户的 0.25% 算，是多单的一半；个股不再另减（Lin 2026-12-14 定）
            n_s = int(min(n_she * frac, 1e5 / ent))
            why_zh = "个股有财报和消息跳空，止损可能挡不住；也可以改用它所在板块的 ETF 来空。" if kind == "stock" else ""
            why_en = " Single stocks gap on earnings and news and a stop may not hold; shorting the sector ETF instead is also an option." if kind == "stock" else ""
            blk_zh = ("这笔如果错了，从进场到计划失效线大约亏 %.1f%%。做空的仓位比做多小：按每笔最多亏账户的 0.25%% 算（做多是 0.5%%）。举个例子：10 万本金、这笔最多亏 250，在 %s 空、止损 %s，%s。%s" % (xpct, r2(ent), r2(stop), shares(n_s), why_zh)) + ("到第一目标先平 75%，剩下的按移动止损走。" if kind == "etf" else "") + SAME_ZH
            blk_en = ("If this trade is wrong, the loss from entry to the invalidation line is about %.1f%%. A short is sized smaller than a long: risk at most 0.25%% of the account per trade (a long risks 0.5%%). Example: a $100,000 account risking $250, shorting at %s with the stop at %s, is %s.%s " % (xpct, r2(ent), r2(stop), shares_en(n_s), why_en)) + ("At target 1, close 75% first; trail the stop on the rest. " if kind == "etf" else "") + SAME_EN
    else:
        blk_zh = "现在没有能做的位置，所以先不谈买多少。等有了进场位、出了进场信号，" + ("" if _hascap else "把你的本金告诉我，") + "我按那时的止损距离把股数算给你（规矩是一笔最多亏本金的 0.5%）。"
        blk_en = "There is no setup right now, so position size comes later. Once a valid entry forms and the entry signal shows, " + ("I will" if _hascap else "tell me your account size and I will") + " work out the share count from the stop distance (the rule: risk at most 0.5% of the account on one trade)."
        if side == "short":
            blk_zh += "做空的仓位比做多小：按一笔最多亏本金的 0.25% 算（做多是 0.5%）。"
            blk_en += " A short is sized smaller than a long: risk at most 0.25% of the account per trade (a long risks 0.5%)."
    try:
        cap = float(p.get("capital") or 0)
    except (TypeError, ValueError):
        cap = 0
    if cap > 0:
        last = bars[-1]["close"]
        if ok and risk_e > 0 and ent > 0:
            if side == "long":
                n_c = int(min(cap * 0.005 / risk_e, cap / ent))
                _mx = int(cap // last) if last > 0 else 0      # 现金上限：先说最多买得起多少，再说按风险该买多少（2026-12-18，C-1218-07：「10 万买多少股 NVDA」三遍都没给上限）
                blk_zh += "按你说的本金 %s 算：按现价 %s，现金最多买得起约 %d 股，这只是上限，不是建议买满。按风险算：这笔最多亏 %s（0.5%%），在 %s 进、止损 %s，%s，大约用掉本金的 %.0f%%。" % (
                    _money(cap), r2(last), _mx, _money(cap * 0.005), r2(ent), r2(stop), shares(n_c), min(100.0, n_c * ent / cap * 100))
                blk_en += " On your account of $%s: at the current price of %s, cash alone would buy about %d shares; that is only the ceiling, not a suggestion to buy that many. Sized by risk: the most this trade should lose is $%s (0.5%%); entering at %s with the stop at %s, that is %s, roughly %.0f%% of the account." % (
                    _usd(cap), r2(last), _mx, _usd(cap * 0.005), r2(ent), r2(stop), shares_en(n_c), min(100.0, n_c * ent / cap * 100))
            else:
                n_c = int(min(cap * 0.005 / risk_e * frac, cap / ent))
                blk_zh += "按你说的本金 %s 算：这笔最多亏 %s（0.25%%），空单%s。" % (_money(cap), _money(cap * 0.0025), shares(n_c))
                blk_en += " On your account of $%s: the most this trade should lose is $%s (0.25%%), so this short is %s." % (_usd(cap), _usd(cap * 0.0025), shares_en(n_c))
        elif side == "short":
            blk_zh += "你说的本金是 %s：现在没有能空的位置，先不算股数；等有了，我按那时的止损距离算给你。" % _money(cap)
            blk_en += " Your account is $%s: there is no short setup right now, so no share count yet; once there is one, I will size it from that stop." % _usd(cap)
        else:
            blk_zh = ("你说的本金是 %s。现在没有合适的进场位，也就没有止损，所以算不出该买多少股：我们是按「这笔最多亏本金的 0.5%%（%s）÷ 进场价到止损的距离」来算股数的。"
                      "光看现金，按现价 %s 最多够买 %d 股，但不建议一次买满——买满以后跌一成就是亏掉本金的一成。要等的位置就是上面计划里写的等待区；到了、扳机也出来了，我按那时的止损把股数算给你。" % (
                          _money(cap), _money(cap * 0.005), r2(last), int(cap // last) if last > 0 else 0))
            blk_en = ("Your account is $%s. There is no valid entry right now, so there is no stop, and without a stop the share count cannot be worked out: we size by \"the most this trade may lose, 0.5%% of the account ($%s), divided by the distance from entry to stop\". "
                      "By cash alone, at the current price of %s you could afford at most %d shares, but buying the full amount is not advised: fully invested, a 10%% drop is a 10%% loss of the account. Once there is a setup, I will work out the share count from that stop." % (
                          _usd(cap), _usd(cap * 0.005), r2(last), int(cap // last) if last > 0 else 0))
    if side == "short":
        zh = ["先说风险（这一句放在整条回答最前面，四点都要有）：做空亏损没有上限；要先借得到券，借券要付费；碰上利好可能被逼空；财报或消息会跳空，止损可能挡不住。"] + zh + [
            "这种做法只在 2008 年那样持续的大熊市里是赚的；其余大多数年份是亏的。",
            ("收盘站回 %s 上方就走。" % r2(far)) if ok else "以后有了空单：收盘站回反抽 0.618 那条线上方就走。"]
        en = ["Risk first (all four points): a short has no cap on losses; you must be able to borrow the shares, and borrowing costs money; good news can cause a squeeze; earnings or news can gap the price past your stop."] + en + [
            "This kind of short only made money in a long bear market like 2008. In most other years it lost money.",
            ("Get out if the price closes back above %s." % r2(far)) if ok else "When there is a short on: get out if the price closes back above the 0.618 bounce line."]
    six = {}
    if ok and risk > 0 and near > 0:
        long_ = side == "long"
        e_use = ent
        r_use = risk_e
        n_use = int(min((500 if long_ else 250) / r_use, 1e5 / e_use)) if r_use > 0 else 0
        six = {"照这六行排（已经排好，直接写成大白话；数字不许改）": {
            "结论": ("现价 %s，已经在等待区里，等进场信号" % r2(bars[-1]["close"])) if min(e_use, far) <= bars[-1]["close"] <= max(e_use, far)
                    else "现价 %s，现在不%s，等%s到 %s 一带" % (r2(bars[-1]["close"]), "追" if long_ else "追空", "回踩" if long_ else "反抽", r2(e_use)),
            "等待区": "%s 到 %s" % (r2(e_use), r2(far)),
            "进场": "到了等待区、1 小时线出%s信号再%s" % ("止跌" if long_ else "受阻", "买" if long_ else "空"),
            "止损": "%s（暂定；信号出来后按信号那根的%s再定）" % (r2(stop), "最低点" if long_ else "最高点"),
            "股数（10 万本金的例子）": "约 %d 股" % n_use if n_use >= 1 else "不到 1 股",
            "第一目标": "%s，到了先平一部分；剩下的止损挪到成本，之后日线收盘%s 20 日均线就全走" % (r2(t1), "跌破" if long_ else "站回"),
            "什么算错": "收盘%s %s，这份计划作废" % ("跌破" if long_ else "站回", r2(far)),
        }}
    honest = {}
    if ok and kind == "stock":
        honest = {"最后一句实话（个股计划必带；放在整份方案最后，不许插在进场和止损中间，不许改写成「没有统计优势」这种话）": {
            "中文": "最后说句实话：好位置不保证每次都赢，它管的是止损够不够近、值不值得出手。拿 2005–2021 年的数据试过，十笔里大约赚四笔，靠的是赚的那几笔比亏的大；所以真正保命的是止损和仓位。",
            "English": "One honest note: a good entry does not guarantee a win; it keeps the stop close and tells you whether the trade is worth taking. On 2005-2021 data about four trades in ten made money, and the winners were larger than the losers, so the stop and the size are what protect you."}}
    out = {
        **six,
        **honest,
        "先看这一句": "这份输出就是全部：价位、几倍风险、股数、该说的话都在这里，不要另写代码重算，不要用计算器。",
        "必须原样写进回答的话": {"中文": zh, "English": en},
        "仓位这一段（整段原样写进回答：一句不许少、不许拆开、不许改数；股数只报这里的这一个）": {"中文": blk_zh, "English": blk_en},
        "方向": "做多（等回踩）" if side == "long" else "做空（等反抽）",
        "用的这一段": {"起点": {"日期": bars[si]["date"], "价位": r2(sv)}, "终点": {"日期": bars[ei]["date"], "价位": r2(ev)},
                  "走了几根": t_leg, "之后已经走了几根": t_pb},
        "这一段的状态": status,
        "已经回撤到": round(depth, 3),
        "这一段走得强不强": grade, "这一段的幅度是几倍ATR": round(mult, 1), "从哪一档起等": start,
        "回撤档位": {str(f): r2(lvl(f)) for f in TIERS},
        "等待区": {"近的一头": r2(near), "远的一头（0.618，底线）": r2(far)},
        "暂定止损": r2(stop),
        "第一目标（这一段的终点）": r2(t1),
        "到第一目标是几倍风险": {"在近的一头进": rr(near), "在 0.618 进": rr(lvl(0.618))},
        "底线": "收盘跌破回撤 0.618 就不等了" if side == "long" else "收盘涨过反抽 0.618 就不等了",
    }
    if not ok:
        # 这一段已经失效：旧的等待区、止损、目标不再给出去（2026-12-17，COST 三遍做法相反：模型有时把这些旧价位当成「涨回去再买」的条件单）
        for _k in ("等待区", "暂定止损", "第一目标（这一段的终点）", "到第一目标是几倍风险", "回撤档位", "从哪一档起等", "底线"):
            out.pop(_k, None)
        _lv = r2(far)
        _lc = bars[-1]["close"]
        _back = (_lc > far) if side == "long" else (_lc < far)      # 破过 0.618 以后又收回来了（2026-12-18，TQQQ：现价 51.51 在 45.26 上面，却写「等站回 45.26」，前后对不上）
        out["🔴 这一段已经失效，没有等待区、止损、目标可给"] = {
            "怎么写": "回答里不许出现任何旧的进场位、止损位、目标位，也不许写成「等回到 ×× 再买」的条件单。只写下面这一句，再接大方向和支撑、压力。",
            "中文": (("这一段回踩中途收盘跌破过 %s（回撤 0.618），按规则这一段就不算数了。现在价格虽然又回到 %s 上面，但这一段的旧位置不能再用，要等走出新的一段上涨和回踩，再重新算进场位。" % (_lv, _lv)) if _back
                     else ("原来等回踩的那一段已经走坏了，现在没有能做多的位置。要重新看，至少先等日线收盘站回 %s 上方，站回以后按新的走势重新算。" % _lv)) if side == "long"
                    else (("这一段反抽中途收盘涨过 %s（反抽 0.618），按规则这一段就不算数了。现在价格虽然又回到 %s 下面，但这一段的旧位置不能再用，要等走出新的一段下跌和反抽，再重新算进场位。" % (_lv, _lv)) if _back
                          else ("原来等反抽的那一段已经走坏了，现在没有能做空的位置。要重新看，至少先等日线收盘跌回 %s 下方，跌回以后按新的走势重新算。" % _lv)),
            "English": (("During this pullback a daily close broke below %s (the 0.618 retracement), which voids the setup. Price is back above %s now, but the old levels no longer apply; wait for a fresh leg up and a new pullback, then recalculate." % (_lv, _lv)) if _back
                        else ("The pullback setup has failed, so there is no long entry right now. To look again, first wait for a daily close back above %s, then recalculate from the new price action." % _lv)) if side == "long"
                    else (("During this bounce a daily close pushed above %s (the 0.618 retracement), which voids the setup. Price is back below %s now, but the old levels no longer apply; wait for a fresh leg down and a new bounce, then recalculate." % (_lv, _lv)) if _back
                          else ("The bounce setup has failed, so there is no short entry right now. To look again, first wait for a daily close back below %s, then recalculate from the new price action." % _lv)),
        }
    return out


def _weekly(daily):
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


def big_cycle(bars, name, k):
    """大周期体检：从这份数据里的最高收盘跌了多少、之后的反弹收回了这段跌幅的几成。
    只用已经走出来的 K 线；「掉头」= 收盘比反弹高点低 k 倍 ATR。"""
    if len(bars) < 30:
        return None
    closes = [b["close"] for b in bars]
    pi = max(range(len(closes)), key=lambda i: closes[i])
    P, last, a = closes[pi], closes[-1], atr(bars)
    since = bars[0]["date"][:10]
    base = {"周期": name, "数据从": since, "大高点": {"日期": bars[pi]["date"][:10], "收盘": r2(P)}, "现价离大高点": "%.1f%%" % ((last / P - 1) * 100)}
    if pi >= len(bars) - 1:
        base["中文"] = "%s：现在就在这份数据（%s 起）的最高收盘附近，没有从大高点跌下来。" % (name, since)
        base["English"] = "%s: price is at the highest close in this data (since %s); it has not come down from a major high." % ({"周线": "Weekly", "日线": "Daily"}[name], since)
        return base
    ti = min(range(pi, len(closes)), key=lambda i: closes[i])
    T = closes[ti]
    drop = 1 - T / P
    base["之后的最低收盘"] = {"日期": bars[ti]["date"][:10], "收盘": r2(T), "跌了": "%.1f%%" % (drop * 100)}
    if drop < 0.2:
        base["中文"] = "%s：从 %s 的高点 %s 最多跌了 %.1f%%，不到两成，还算不上「跌了一大段」。" % (name, bars[pi]["date"][:10], r2(P), drop * 100)
        base["English"] = "%s: from the %s high at %s the deepest close was down %.1f%%, less than 20%%, so this is not a major decline." % ({"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], r2(P), drop * 100)
        return base
    lv = {f: T + (P - T) * f for f in (0.382, 0.5, 0.618)}
    base["反弹要收回的三档"] = {str(f): r2(v) for f, v in lv.items()}
    if ti >= len(bars) - 1:
        base["中文"] = "%s：从 %s 的高点 %s 跌了 %.0f%%，现在就在最低收盘附近，还没有反弹。反弹要收回 0.382 得到 %s。" % (name, bars[pi]["date"][:10], r2(P), drop * 100, r2(lv[0.382]))
        base["English"] = "%s: down %.0f%% from the %s high at %s and sitting at the lowest close; no bounce yet. A bounce needs %s to retrace 0.382." % ({"周线": "Weekly", "日线": "Daily"}[name], drop * 100, bars[pi]["date"][:10], r2(P), r2(lv[0.382]))
        return base
    ri = max(range(ti, len(closes)), key=lambda i: closes[i])
    R = closes[ri]
    got = (R - T) / (P - T)
    turned = last <= R - k * a
    base["反弹高点"] = {"日期": bars[ri]["date"][:10], "收盘": r2(R), "收回了几成": round(got, 2)}
    base["已经掉头"] = bool(turned)
    tier = "没收回 0.382" if got < 0.382 else "收回了 0.382、没到 0.5" if got < 0.5 else "收回了 0.5、没到 0.618" if got < 0.618 else "收回了 0.618 以上"
    tier_en = "has not retraced 0.382" if got < 0.382 else "retraced 0.382 but not 0.5" if got < 0.5 else "retraced 0.5 but not 0.618" if got < 0.618 else "retraced more than 0.618"
    zh = "%s：从 %s 的高点 %s 跌到 %s（跌了 %.0f%%），之后反弹最高收在 %s，收回了这段跌幅的 %.2f，%s（0.382 在 %s）。" % (
        name, bars[pi]["date"][:10], r2(P), r2(T), drop * 100, r2(R), got, tier, r2(lv[0.382]))
    en = "%s: from the %s high at %s it fell to %s (down %.0f%%); the bounce topped out at a close of %s, %.2f of the decline, so it %s (0.382 is at %s)." % (
        {"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], r2(P), r2(T), drop * 100, r2(R), got, tier_en, r2(lv[0.382]))
    if turned and got < 0.382:
        zh += "现在已经从反弹高点掉头，这是风控线。拿过去的数据试过（BTC、标普、纳指、半导体 ETF，另加纳指 1971 年起）：日线上跌两成以后，反弹没收回 0.382 就掉头的 50 次里，37 次后来创了新低；周线 12 次里 8 次。这不是一条干净的分界线，很多大跌是一路涨回前高、中间不掉头的，那种情况这条用不上。只当提醒，不当做空理由。"
        en += " It has now turned down from the bounce high; treat this as a risk line. On past data (BTC, S&P 500, Nasdaq, semiconductor ETF, plus the Nasdaq back to 1971): after a 20% decline, 37 of 50 daily bounces that failed below 0.382 went on to make a new low; 8 of 12 on the weekly chart. It is not a clean dividing line, and many big declines recovered straight to the old high without turning, where this does not apply. Use it as a warning, not as a reason to short."
    elif turned:
        zh += "现在已经从反弹高点掉头。"
        en += " It has now turned down from the bounce high."
    else:
        zh += "反弹还没掉头。"
        en += " The bounce has not turned down yet."
    base["中文"], base["English"] = zh + "（数据从 %s 起）" % since, en + " (Data starts %s.)" % since
    return base


def price_moves(daily):
    c = [b["close"] for b in daily]
    def chg(n):
        return ("%+.1f%%" % ((c[-1] / c[-1 - n] - 1) * 100)) if len(c) > n and c[-1 - n] else None
    yr = daily[-252:]
    hi, lo = max(b["high"] for b in yr), min(b["low"] for b in yr)
    return {"最近一个交易日": chg(1), "近 5 个交易日": chg(5), "近 20 个交易日": chg(20), "近 60 个交易日": chg(60),
            "离一年内最高": "%+.1f%%" % ((c[-1] / hi - 1) * 100), "离一年内最低": "%+.1f%%" % ((c[-1] / lo - 1) * 100),
            "一年内最高": r2(hi), "一年内最低": r2(lo)}


_ETFS = set("QQQ SPY IWM DIA VOO VTI RSP MDY SMH SOXX XLK XLF XLE XLV XLY XLP XLI XLU XLB XLC XLRE XBI IBB KRE KBE ARKK EEM EFA FXI KWEB GLD SLV USO TLT HYG "
            "TQQQ SQQQ SOXL SOXS UPRO SPXU SPXL SPXS TNA TZA UDOW SDOW LABU LABD TECL TECS FNGU FNGD NVDL TSLL KORU YINN YANG QLD SSO PSQ SH".split())
_COINS = set("IBIT ETHA FBTC GBTC ETHE BITO BTC ETH BTCUSD ETHUSD BTCUSDT ETHUSDT".split())


def infer_kind(p):
    """品种：传了 kind 就用它；没传就按代码认（常见的指数、行业、杠杆 ETF 和币的 ETF 认得，其余当个股）。"""
    k = str(p.get("kind") or "").lower()
    if k in ("stock", "etf", "crypto"):
        return k
    sym = str(p.get("symbol") or p.get("_symbol") or "").upper().strip()
    if not sym:
        return ""
    return "crypto" if sym in _COINS else "etf" if sym in _ETFS else "stock"


def _off_round(x, a, sign):
    """止损离整数关口不到 0.15 个 ATR 时，往外（做多往下、做空往上）挪到关口外 0.15 个 ATR。返回 (新价, 关口或 None)。
    整数关口：20 以下按 1，20 到 200 按 5，200 以上按 10。"""
    if not a or a <= 0 or x <= 0:
        return x, None
    step = 1 if x < 20 else (5 if x < 200 else 10)
    n = round(x / step) * step
    if n > 0 and abs(x - n) < 0.15 * a:
        return n + sign * 0.15 * a, n
    return x, None


def hold_stop(sup, a, last):
    """已经拿着多单的人问止损：用下方最近的支撑，放在它下面半个 ATR。"""
    o = _hold_stop(sup, a, last)
    o["中文"] = "现价 %s。" % r2(last) + o["中文"]
    o["English"] = "The price is %s. " % r2(last) + o["English"]
    return o


def _hold_stop(sup, a, last):
    if not sup:
        return {"中文": "下方一年内没有找到碰过的支撑位；保护线先放在现价下方 2 倍 ATR（%s），收盘跌破就走。" % r2(last - 2 * a),
                "English": "No tested support below in the past year; put the protective line 2 x ATR below the price (%s) and exit on a close below it." % r2(last - 2 * a)}
    s1 = sup[0][0]
    line = s1 - 0.5 * a
    line, _rnd = _off_round(line, a, -1)
    out = {"最近的支撑": s1, "保护线": r2(line), "离现价": "%.1f%%" % ((line / last - 1) * 100),
           "中文": "你拿着多单的话，保护线放在 %s：下方最近的支撑是 %s，再让半个 ATR。收盘跌破 %s 就走，离现价 %.1f%%。" % (r2(line), s1, r2(line), (1 - line / last) * 100),
           "English": "If you are holding a long, put the protective line at %s: the nearest support below is %s, minus half an ATR. Exit on a close below %s, which is %.1f%% under the current price." % (r2(line), s1, r2(line), (1 - line / last) * 100)}
    if len(sup) > 1:
        out["再下面一档支撑"] = sup[1][0]
        out["中文"] += "再下面一档支撑在 %s。" % sup[1][0]
        out["English"] += " The next support below that is %s." % sup[1][0]
    else:
        out["中文"] += "再下面一年内没有第二档碰过的支撑了，跌破保护线就不要再等。"
        out["English"] += " There is no second tested support below it in the past year, so do not wait once the protective line breaks."
    if _rnd:
        out["中文"] += "（保护线原本贴着整数关口 %s，那种位置容易被扫一下，所以往下多让了一点。）" % r2(_rnd)
        out["English"] += " (The line would have sat right on the round number %s, where stops often get swept, so it is set a little lower.)" % r2(_rnd)
    return out


def take_profit(sup, a, last, p):
    """拿着多单、已经赚了，问要不要止盈（Lin：赚了两三成以上先兑现一部分，默认先平一半）。"""
    try:
        g = float(p.get("gain_pct"))
    except (TypeError, ValueError):
        return {}
    if sup:
        line, why_zh, why_en = sup[0][0] - 0.5 * a, "下方最近的支撑 %s 再让半个 ATR" % sup[0][0], "the nearest support below, %s, minus half an ATR" % sup[0][0]
    else:
        line, why_zh, why_en = last - 2 * a, "现价下方 2 倍 ATR", "2 x ATR below the price"
    cost = last / (1 + g / 100.0) if g > -99 else None
    if g >= 20:
        zh = ("现价 %s。" % r2(last)) + ("你已经赚了约 %.0f%%，可以先兑现一部分。现在先平一半。平完以后，剩下的止损挪到你的成本价（照你说的涨幅推算大约在 %s，以你的实际买入价为准）。"
              "剩下的这一半：收盘跌破 %s 就全走（%s，离现价 %.1f%%）。🔴 只有这三步，不要再另给一个更高的「到了再平一半」的价位。" % (g, r2(cost), r2(line), why_zh, (1 - line / last) * 100))
        en = ("The price is %s. " % r2(last)) + ("You are up about %.0f%%, so it is fine to bank part of it. Sell half now. After that, move the stop on the rest to your cost (roughly %s from the gain you gave; use your real entry price). "
              "For the remaining half: exit entirely on a close below %s (%s, %.1f%% under the current price)." % (g, r2(cost), r2(line), why_en, (1 - line / last) * 100))
    elif g > 0:
        zh = ("现价 %s。" % r2(last)) + ("你现在赚了约 %.0f%%，还没到两三成，不用急着平。先把保护线放好：收盘跌破 %s 就走（%s，离现价 %.1f%%）。"
              "赚到两三成以上再先平一半、剩下的止损挪到成本价。" % (g, r2(line), why_zh, (1 - line / last) * 100))
        en = ("The price is %s. " % r2(last)) + ("You are up about %.0f%%, short of the 20-30%% where banking half makes sense, so there is no rush. Set the protective line first: exit on a close below %s (%s, %.1f%% under the current price). "
              "Once the gain passes 20-30%%, sell half and move the stop on the rest to cost." % (g, r2(line), why_en, (1 - line / last) * 100))
    else:
        return {}
    return {"用户拿着多单问「要不要止盈 / 赚了怎么办」时用这一项（整段原样写，放在回答最前面）": {"中文": zh.replace("🔴 只有这三步，不要再另给一个更高的「到了再平一半」的价位。", ""), "English": en},
            "写止盈这题的规矩": "只写上面这一段里的三步，不要再另给一个更高的「到 ×× 再平一半」的价位（测出来前后矛盾：开头说先减一半，后面又说涨 25% 再平一半）。"}


def _adv_note(daily, p):
    """成交额小的票提醒用限价单（Lin 12-11 定：只提醒，不拦单子）。"""
    if infer_kind(p) != "stock":
        return {}
    v = [b["close"] * (b.get("volume") or 0) for b in daily[-20:]]
    v = [x for x in v if x > 0]
    if len(v) < 10:
        return {}
    adv = sum(v) / len(v)
    if adv >= 5e7:
        return {}
    return {"成交额提醒（有计划时原样写在仓位那段后面）": {
        "中文": "这只票成交不算活跃（最近 20 天平均每天成交约 %.0f 万美元）。下单用限价单，别用市价单，免得成交价偏出去一截。" % (adv / 1e4),
        "English": "This stock is not heavily traded (about $%.1f million a day over the last 20 days). Use limit orders, not market orders, so the fill does not slip." % (adv / 1e6)}}


def downtrend_long(sup, res, a, last, short_plan, p, a_day=None):
    """日线在跌时用户问「能不能买」：不给正常的做多计划，给一份「逆势条件单」（Lin 2026-12-14 定的六条）。
    下单那一刻知道的只有：现价、过去一年碰过的支撑和阻力、ATR、最近这一段下跌的起点和低点。"""
    sp = short_plan if isinstance(short_plan, dict) and not short_plan.get("error") else {}
    leg_hi = ((sp.get("用的这一段") or {}).get("起点") or {}).get("价位")
    f382 = (sp.get("回撤档位") or {}).get("0.382")
    zh = ["现价 %s。整体是下跌行情，现在不买。" % r2(last)]
    en = ["The price is %s. The overall trend is down: do not buy now." % r2(last)]
    S = [x[0] for x in sup[:2]]
    R = sorted(set([x[0] for x in res] + ([f382] if f382 and f382 > last else [])))[:2]   # 近的两档压力：一年内碰过的阻力，加上这段跌幅的 0.382
    if not S:
        zh.append("想抢反弹：下方一年内没有碰过的支撑位，没有地方可以等，所以这次不给抢反弹的价位。跌到哪儿谁也不知道，不提前接。")
        en.append("Catching a bounce: there is no tested support below in the past year, so there is nowhere to wait and no bounce entry this time. Nobody knows where the fall ends; do not buy ahead of it.")
    else:
        s1 = S[0]
        stop = _off_round(s1 - 1.0 * (a_day or a), (a_day or a), -1)[0]      # 信号没出来前的估法：支撑下面让一个日线 ATR（止跌信号常常先刺破支撑再收回）
        risk = s1 - stop
        cnt1 = sup[0][1]
        zh.append("想抢反弹的话，这是逆势单，不是正常的买点。只在下方的支撑位等：%s（一年内碰过 %d 次）%s。" % (
            r2(s1), cnt1, ("，再下面一档 %s" % r2(S[1])) if len(S) > 1 else "，再下面一年内没有第二档"))
        en.append("Catching a bounce here is a counter-trend trade, not a normal entry. Wait only at support below: %s (tested %d time%s in the past year)%s." % (
            r2(s1), cnt1, "" if cnt1 == 1 else "s", (", then %s below that" % r2(S[1])) if len(S) > 1 else "; there is no second level below it"))
        zh.append("到了支撑位也不是直接买，要等它跌不动：1 小时线上出一根长下影（下影至少是实体的 2 倍、收在这根的上半截），或者一根阳线的实体包住前一根阴线的实体。信号没出来，到了也不买。")
        en.append("Reaching support is not enough; wait for a sign the fall has stopped on the 1-hour chart: a long lower wick (at least twice the body, closing in the upper half of the bar), or an up bar whose body engulfs the previous down bar. No signal, no trade.")
        if risk > 0 and s1 > 0:
            n10 = int(min(250 / risk, 1e5 / s1))
            zh.append("仓位减半：正常一笔最多亏账户的 0.5%%，这笔只按 0.25%% 算。止损放在跌不动那根的最低点下面半个 ATR。信号还没出来，先按支撑位估：%s 附近进、止损先放 %s（支撑下面让一个日线 ATR，因为止跌信号常常先刺破支撑再收回；亏 %.1f%% 就走；这个让法没单独拿过去的数据试过）。举个例子：10 万本金、这笔最多亏 250，%s。" % (
                r2(s1), r2(stop), risk / s1 * 100, ("约 %d 股" % n10) if n10 >= 1 else "不到 1 股"))
            en.append("Half size: a normal trade risks at most 0.5%% of the account; this one risks 0.25%%. The stop goes half an ATR below the low of the signal bar. Before the signal exists, estimate from the support: enter near %s, provisional stop %s (one daily ATR below support, because a reversal bar often dips through support first; out at a %.1f%% loss; this buffer has not been tested on past data on its own). Example: a $100,000 account risking $250 is %s." % (
                r2(s1), r2(stop), risk / s1 * 100, ("about %d shares" % n10) if n10 >= 1 else "less than 1 share"))
            try:
                cap = float(p.get("capital") or 0)
            except (TypeError, ValueError):
                cap = 0
            if cap > 0:
                nc = int(min(cap * 0.0025 / risk, cap / s1))
                zh.append("按你说的本金 %s 算：这笔最多亏 %s，%s，大约用掉本金的 %.0f%%。" % (_money(cap), _money(cap * 0.0025), ("约 %d 股" % nc) if nc >= 1 else "不到 1 股", nc * s1 / cap * 100))
                en.append("On your account of $%s: the most this trade should lose is $%s, which is %s, roughly %.0f%% of the account." % (_usd(cap), _usd(cap * 0.0025), ("about %d shares" % nc) if nc >= 1 else "less than 1 share", nc * s1 / cap * 100))
        if R:
            k = round((R[0] - s1) / risk, 1) if risk > 0 else None
            thin = k is not None and k < 1.3
            zh.append("上方的压力位到了就先平：%s%s。从 %s 进、到 %s 大约是 %s 倍风险%s。下跌里的反弹能走多远说不好，所以只看这一两个近的，不给更大的目标。" % (
                r2(R[0]), ("，再上面一档 %s" % r2(R[1])) if len(R) > 1 else "", r2(s1), r2(R[0]), k, "，不到 1.3 倍，这个位置不值得抢" if thin else ""))
            en.append("Take profit at the first resistance above: %s%s. From %s to %s is about %s times the risk%s. Bounces in a downtrend are unreliable, so only these near levels count; no bigger target." % (
                r2(R[0]), (", then %s above that" % r2(R[1])) if len(R) > 1 else "", r2(s1), r2(R[0]), k, ", below 1.3, so this spot is not worth taking" if thin else ""))
        zh.append("跌到哪儿谁也不知道，所以不提前接，也不在半路补仓。什么算错：进了以后收盘跌破止损就走，不补；%s" % (
            ("%s 收盘跌破了，就改等 %s，同样要等它跌不动；%s 也破了，这次就不抢了。" % (r2(s1), r2(S[1]), r2(S[1]))) if len(S) > 1 else ("%s 收盘跌破了，这次就不抢了。" % r2(s1))))
        en.append("Nobody knows where the fall ends, so do not buy early and do not average down on the way. What counts as wrong: after entry, a close below the stop means exit, no adding; %s" % (
            ("if %s breaks on a close, wait at %s instead, again for a signal; if %s breaks too, stand aside." % (r2(s1), r2(S[1]), r2(S[1]))) if len(S) > 1 else ("if %s breaks on a close, stand aside." % r2(s1))))
    if leg_hi and f382 and leg_hi > last:
        if f382 > last:
            zh.append("怎样才算转涨：第一步，收盘站回 %s（这一段跌幅收回 0.382）；第二步，收盘站回 %s（这一段下跌的起点，也就是前一个反弹高点）。站回 %s 之前，都只是下跌里的反弹。" % (r2(f382), r2(leg_hi), r2(leg_hi)))
            en.append("What would count as turning up: first, a close back above %s (0.382 of this decline); second, a close back above %s (where this leg down started, the previous bounce high). Until %s is reclaimed, any rise is only a bounce inside a downtrend." % (r2(f382), r2(leg_hi), r2(leg_hi)))
        else:
            zh.append("怎样才算转涨：收盘站回 %s（这一段下跌的起点，也就是前一个反弹高点）。站回之前，都只是下跌里的反弹。" % r2(leg_hi))
            en.append("What would count as turning up: a close back above %s (where this leg down started, the previous bounce high). Until then, any rise is only a bounce inside a downtrend." % r2(leg_hi))
    zh.append("大跌之后的趋势，短时间内一般改不过来，别因为一两天反弹就当成转涨。")
    en.append("After a big fall the trend rarely reverses quickly; one or two up days do not make a new uptrend.")
    return {"中文": zh, "English": en,
            "怎么写": "这几句照这个顺序原样写进回答，一句不许少、不许改数；第一句放在整条回答最前面。🔴 不许只回「没信号 / 没有可用触发 / 先观察」。不用 SFP、BOS、S/R Flip 这类词。"
                   "用户没问做空就不写做空计划；这一项代替做多计划，「计划 → long」那一份这次不写。仓位就用这里的，不再写「仓位这一段」。"}


# 按题只给用得上的几项（跑批-6 2026-12-15 的方案）：整份照常算完，最后再挑；留下的每一项和整份里的同一项逐字相同。
_ALWAYS = ("现价这一句", "最新报价", "数据到", "结构用的周期", "结构用了多少根", "最新收盘", "ATR14", "数据提醒", "🔴 给模型看的")
_NEED = {
    "buy":    _ALWAYS + ("日线行情", "主做", "大周期体检", "下跌行情里用户问", "回答照这个顺序写", "计划:long"),
    "short":  _ALWAYS + ("日线行情", "主做", "大周期体检", "回答照这个顺序写", "计划:short"),
    "stop":   _ALWAYS + ("日线行情", "上方阻力", "下方支撑", "用户拿着多单问"),
    "price":  _ALWAYS + ("涨跌",),
    "levels": _ALWAYS + ("日线行情", "主做", "箱体", "上方阻力", "下方支撑"),
}


def _only_lang(x, lang):
    drop = "English" if lang == "zh" else "中文"
    if isinstance(x, dict):
        return {k: _only_lang(v, lang) for k, v in x.items() if k != drop}
    if isinstance(x, list):
        return [_only_lang(v, lang) for v in x]
    return x


def _pick(full, need, lang):
    """need、lang 没传或认不出：原样全给，和以前完全一样。"""
    if not isinstance(full, dict) or "error" in full:
        return full
    out = full
    if need in _NEED:
        out = {}
        for k, v in full.items():
            if k == "计划" and isinstance(v, dict):
                sides = {sd: pv for sd, pv in v.items() if ("计划:" + sd) in _NEED[need]}
                if sides:
                    out[k] = sides
            elif k.startswith(_NEED[need]):
                out[k] = v
    if lang in ("zh", "en"):
        out = _only_lang(out, lang)
    return out


def main(data, params=None):
    try:
        p = _as_params(params)
        need = str(p.pop("need", "")).lower() if isinstance(p, dict) else ""
        lang = str(p.pop("lang", "")).lower() if isinstance(p, dict) else ""
        if need == "buy" and str(p.get("side", "")).lower() == "short":
            need = "short"
        return _pick(_main(data, p), need, lang)
    except Exception as e:   # 不让脚本报错中断：把原因交回去，模型照卡里的规矩手算
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200],
                "怎么办": "不要自己另写代码重算。照卡里那三行模板原样再调一次；还不成就照卡里的规矩手算，并说明这次没用固定脚本。"}


def _as_params(params):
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


def _as_set(x):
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


_BTC_SYMS = {"IBIT", "BTC", "BTCUSD", "BTCUSDT", "BTC-USD"}


def btc_line(bars):
    """以太坊的计划带一句比特币的大方向（Lin 2026-12-10 定）。"""
    b = sorted(_clean(bars), key=lambda x: x["date"])
    reg = regime(b) if len(b) >= 54 else "数据不够"
    zh = {"下跌": "比特币日线现在在跌。以太坊多半跟着比特币走：拿过去的数据试过，比特币在下跌行情里时，以太坊之后 30 天平均不涨不跌。所以这时候做多以太坊是逆着比特币做，仓位要小；做空是顺着。",
          "上涨": "比特币日线现在在涨，以太坊多半跟着走：做多是顺着比特币，做空是逆着比特币做、只当尝试。",
          "震荡": "比特币日线现在在震荡，没有给以太坊明确的方向，照以太坊自己的计划走。"}.get(reg)
    en = {"下跌": "Bitcoin's daily trend is down. Ether mostly follows bitcoin: on past data, when bitcoin was in a downtrend, ether was flat on average over the next 30 days. A long in ether here goes against bitcoin, so keep it small; a short goes with it.",
          "上涨": "Bitcoin's daily trend is up, and ether mostly follows it: a long goes with bitcoin; a short goes against it and is only a probe.",
          "震荡": "Bitcoin's daily chart is ranging and gives ether no clear direction; follow ether's own plan."}.get(reg)
    if not zh:
        return {"比特币日线": reg, "中文": "比特币的行情这次没取到，下面只按以太坊自己的走势看。", "English": "Bitcoin data was not available this time; the plan below uses ether's own chart only."}
    return {"比特币日线": reg, "数据到": b[-1]["date"][:10], "中文": zh, "English": en}


def _rows(x):
    """{"data": [...]} 或直接一串 K 线 → 一串 K 线。"""
    if isinstance(x, dict):
        for k in ("data", "bars", "rows", "items"):
            if isinstance(x.get(k), (list, tuple)):
                return list(x[k])
        return []
    return list(x) if isinstance(x, (list, tuple)) else []


def _from_tool_result(v):
    """平台「引用前面查好的行情」（tool_result_refs）给的形状：
    {"status": ..., "results": [{"request_id": ..., "symbol": ..., "daily_bars": {"data": [...]}},
                                {"request_id": ..., "intraday_bars": {"data": [...]}}], "summary": {...}}
    挑出日线和盘中线；找不到就返回 None。"""
    if not isinstance(v, dict):
        return None
    items = v.get("results") if isinstance(v.get("results"), (list, tuple)) else [v]
    daily, intra, actions, btc = [], [], [], []
    syms = {str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))}
    split_btc = len(syms) > 1 and bool(syms & _BTC_SYMS)   # 同一份里既有别的票又有比特币：比特币只当参考
    for it in items:
        if not isinstance(it, dict):
            continue
        d, i = _rows(it.get("daily_bars")), _rows(it.get("intraday_bars"))
        if split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS:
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
    main_syms = [str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))
                 and not (split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS)]
    return {"market": {"bars": daily, "actions": actions, "symbol": main_syms[0] if main_syms else ""}, "intraday": {"bars": intra}, "btc": {"bars": btc}}


def _as_data(data):
    """data 可能是 {"market": ...}，也可能是 [{"key": "market", ...}, ...]，或者直接是一串日线。"""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            return {}
    if isinstance(data, (list, tuple)):
        if data and all(isinstance(x, dict) and ("key" in x or "name" in x) for x in data):
            return {str(x.get("key") or x.get("name")): _as_set(x) for x in data}
        return {"market": _as_set(data)}
    if isinstance(data, dict):
        if "market" not in data and data.get("bars"):
            return {"market": _as_set(data)}
        out = {}
        for k, v in data.items():
            tr = _from_tool_result(v)
            if tr:   # 引用前面查好的行情：一份结果里可能同时带日线和盘中线
                out["_from_refs"] = True
                if tr["market"]["bars"] and not (out.get("market") or {}).get("bars"):
                    out["market"] = tr["market"]
                if tr["intraday"]["bars"] and not (out.get("intraday") or {}).get("bars"):
                    out["intraday"] = tr["intraday"]
                if tr["btc"]["bars"] and not (out.get("btc") or {}).get("bars"):
                    out["btc"] = tr["btc"]
            else:
                st = _as_set(v)
                if st.get("bars") or k not in out:
                    out[k] = st
        return out
    return {}


def _bar_minutes(bars, hint=None):
    """盘中线一根是几分钟：平台说了 interval 就用它，没说就按相邻两根的时间差认（取最常见的那个）。"""
    h = str(hint or "").lower().strip()
    table = {"5min": 5, "5m": 5, "15min": 15, "15m": 15, "30min": 30, "30m": 30, "1h": 60, "60min": 60, "1hour": 60, "4h": 240, "240min": 240, "4hour": 240}
    if h in table:
        return table[h]
    def ts(x):
        x = str(x).replace("Z", "").replace("T", " ")[:19]
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return _dt.datetime.strptime(x, fmt)
            except ValueError:
                pass
        return None
    gaps = {}
    tail = bars[-200:]
    for a_, b_ in zip(tail, tail[1:]):
        ta, tb = ts(a_["date"]), ts(b_["date"])
        if ta and tb:
            g = int(round((tb - ta).total_seconds() / 60.0))
            if 0 < g <= 300:
                gaps[g] = gaps.get(g, 0) + 1
    if not gaps:
        return 5
    return sorted(gaps.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def _main(data, params=None):
    p = _as_params(params)
    data = _as_data(data)
    from_refs = bool(data.pop("_from_refs", False)) if isinstance(data, dict) else False
    mk = data.get("market") or {}
    if not p.get("symbol") and (mk.get("symbol") or mk.get("ticker")):
        p = dict(p); p["_symbol"] = mk.get("symbol") or mk.get("ticker")
    _sym = str(p.get("symbol") or p.get("_symbol") or "").upper()
    if "min_start" not in p and (infer_kind(p) == "crypto" or _sym == "KORU"):
        p = dict(p); p["min_start"] = 0.5          # 币和 KORU 从 0.5 那一档起等（卡里的规矩），不用模型记得传
    if not p.get("coin") and _sym in ("ETHA", "ETHE", "ETH", "ETHUSD", "ETHUSDT"):
        p = dict(p); p["coin"] = "eth"             # 以太坊：要带一句比特币的大方向
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "拿到的数据集": sorted(data.keys()),
                "怎么办": "不要自己另写代码去读数据。照卡里那三行模板原样再调一次：datasets 里日线那一份的 key 必须叫 market，interval 用 1d。"}
    daily, splits = adjust_for_splits(mk["bars"], mk.get("actions"))
    if p.get("as_of"):
        daily = [b for b in daily if b["date"][:10] <= p["as_of"]]
    # 结构只看固定长度的一段：日线最近 240 根、5 分钟线最近 55 个交易日。
    # 这样不管数据是哪条路进来的、多取了多少，同一只票同一天算出来的价位都一样。大周期体检另用全部日线。
    _iset = data.get("intraday") or {}
    intr = _iset.get("bars")
    m5, h4, step = [], [], 5
    # 全天交易的币现货（不是 IBIT、ETHA 这类在美股时段交易的币 ETF）
    _crypto = (str(_iset.get("asset_type") or mk.get("asset_type") or p.get("asset_type") or "").lower() == "crypto"
               or _sym.replace("-", "").replace("/", "") in ("BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT"))
    if intr:
        m5, _ = adjust_for_splits(intr, mk.get("actions"))
        if p.get("as_of"):
            m5 = [b for b in m5 if b["date"][:10] <= p["as_of"]]
        step = _bar_minutes(m5, _iset.get("interval") or p.get("intraday_interval"))
        days = sorted({b["date"][:10] for b in m5})
        n_days = len(days)
        # 2026-12-20（技术《777》）：盘中线是什么周期就按什么周期用。4 小时线直接用；1 小时线每 4 根合一根；5 分钟线才走原来那套（先合 1 小时再合 4 小时）。
        if step >= 200:
            h4 = m5
        elif step >= 50:
            h4 = merge(m5, 4)
        else:
            if n_days > 55 and not _crypto:
                m5 = [b for b in m5 if b["date"][:10] >= days[-55]]
            h4 = merge(merge(m5, max(1, int(round(60.0 / step)))), 4)
        if _crypto or step >= 50:
            h4 = h4[-330:]                           # 币全天交易，一天 6 根 4 小时线：按根数取最近 330 根（约 55 天），不按「交易日」数
    else:
        n_days = 0
    if intr and (_crypto or step >= 50):
        short_data = len(daily) < 240 or len(h4) < 120
        _why = "日线 %d 根，要 240 根；4 小时线 %d 根，要 120 根" % (len(daily), len(h4))
    else:
        short_data = len(daily) < 240 or n_days < 55
        _why = "日线 %d 根，要 240 根；5 分钟线 %d 个交易日，要 55 个" % (len(daily), n_days)
    if short_data and not p.get("allow_short_data"):
        return {"error": "行情没取全（%s）。数据不全算出来的价位会和平时不一样，所以这次先不算。" % _why,
                "怎么办": ("🔴 这次 data 里根本没有 5 分钟线（intraday）。这不是平台没数据，多半是没照模板调：code 只许那三行，行情只走 datasets（market 日线和 intraday 5min 写在同一次调用里），不许自己拼 data、不许把公司行动传成空列表。" if n_days == 0 else "") +
                         "照卡里那三行模板用 datasets 重取、重跑一次：日线 market 从一年前取起，5 分钟线 intraday 从三个月前取起。"
                       "🔴 重取一次还是不够（比如上市不到一年的票、平台这次就是取不到），才在 params_json 里加 \"allow_short_data\": true 再跑；"
                       "那样跑出来的回答，第一句必须写脚本给的「数据提醒」。🔴 不许因为报这个错就不回答用户、让用户自己去传图。"}
    if len(daily) < 60:
        return {"error": "日线不够", "bars": len(daily), "need": 60}
    sd = daily[-240:]
    frame, bars = "日线", sd
    if m5:
        if len(h4) >= 60:
            frame, bars = ("4 小时线（平台直接给的）" if step >= 200 else "4 小时线（用 1 小时线合的）" if step >= 50 else "4 小时线（用 5 分钟线合的）"), h4
    a = atr(bars)
    reg = regime(sd)
    side = p.get("side", "auto")
    sides = ["long", "short"] if side == "auto" else [side]
    main_side = {"上涨": "long", "下跌": "short"}.get(reg) if side == "auto" else side
    box = bars[-int(p.get("box_bars", 120)):]
    bh, bl = max(b["high"] for b in box), min(b["low"] for b in box)
    last = bars[-1]["close"]
    # 2026-12-20（技术《777》）：平台给了最新报价（latest_price）就拿它当「现价」判断位置；结构和价位仍只用已经收完的 K 线。
    _q = {}
    for src in (p, mk, _iset, data.get("quote") or {}):
        if isinstance(src, dict) and src.get("latest_price") not in (None, ""):
            try:
                _q = {"价": float(src["latest_price"]), "时间": str(src.get("latest_at") or ""), "时段": str(src.get("price_phase") or "")}
                break
            except (TypeError, ValueError):
                pass
    if _q and _q["价"] > 0 and not p.get("as_of"):
        last = _q["价"]
    else:
        _q = {}
    pos = (last - bl) / (bh - bl) if bh > bl else 0.5
    hs, ls = swings(bars, int(p.get("swing_n", 5)))
    recent = len(bars) - 250
    res = [(round(v, 2), cnt, bars[i]["date"]) for v, cnt, i in cluster([(i, bars[i]["high"]) for i in hs if i >= recent], 0.5 * a) if v > last]
    sup = [(round(v, 2), cnt, bars[i]["date"]) for v, cnt, i in cluster([(i, bars[i]["low"]) for i in ls if i >= recent], 0.5 * a) if v < last]
    key = json.dumps([[b["date"], b["open"], b["high"], b["low"], b["close"]] for b in bars[-300:]], sort_keys=True)
    plans = {s: plan(bars, s, a, p) for s in sides}
    dt = {}
    if reg == "下跌" and side in ("auto", "long"):
        sp = plans.get("short") or plan(bars, "short", a, p)
        dt = {"下跌行情里用户问「能不能买 / 能不能上车 / 还能涨吗 / 能不能抄底」时用这一项（代替做多计划）":
              downtrend_long(sorted(sup, reverse=True), sorted(res), a, last, sp, p, atr(sd))}
    _nm = str(p.get("symbol") or p.get("_symbol") or "").upper()
    out = {
        "现价这一句（回答里必须出现现价和日期，放在最前面几行里）": (("%s最新价 %s（%s%s）；上一个收盘 %s 收 %s" % ((_nm + " ") if _nm else "", r2(_q["价"]), _bj(_q["时间"]), ("，" + _q["时段"]) if _q["时段"] else "", daily[-1]["date"][:10], r2(daily[-1]["close"])))
                                         if _q else "%s%s 收 %s" % ((_nm + " ") if _nm else "", daily[-1]["date"][:10], r2(daily[-1]["close"]))),
        **({"最新报价": _q} if _q else {}),
        "数据到": daily[-1]["date"], "结构用的周期": frame, "结构用了多少根": len(bars), "结构周期最后一根": bars[-1]["date"],
        "最新收盘": r2(last), "ATR14": r2(a),
        "涨跌（已经算好，不许再另算）": price_moves(daily),
        **({"数据提醒（回答第一句原样写）": {"中文": "这次行情没取全（日线 %d 根、5 分钟线 %d 个交易日），下面的价位是按手上这段算的，可能和平时算的不一样，先当参考。" % (len(daily), n_days),
                                   "English": "The price history came back incomplete this time (%d daily bars, %d days of 5-minute bars). The levels below are computed from what was available and may differ from a normal run; treat them as a rough guide." % (len(daily), n_days)}} if short_data else {}),
        **({"🔴 给模型看的（不写给用户）：这次没收到 5 分钟线": "data 里没有 intraday，所以只按日线算了，没有 4 小时结构。原因多半是没照模板调：code 只许那三行，行情只走 datasets（market 日线 + intraday 5min 一起写），不许自己拼 data，不许把公司行动传成空列表。照模板重调一次（只许一次）；重调还是没有，再用这份结果并带上「数据提醒」那句。"} if n_days == 0 else {}),
        **_adv_note(daily, p),
        "日线行情": reg, "主做": {"long": "做多", "short": "做空", None: "区间打法（两边都只在箱体边上做）"}[main_side],
        "箱体": {"上沿": r2(bh), "下沿": r2(bl), "下三分之一线": r2(bl + (bh - bl) / 3), "上三分之一线": r2(bl + 2 * (bh - bl) / 3),
               "中线": r2((bh + bl) / 2), "现价在箱体的": "上段" if pos > 2 / 3 else "下段" if pos < 1 / 3 else "中段"},
        "上方阻力（由近到远，价位 / 碰过几次 / 最近一次）": sorted(res)[:4],
        "下方支撑（由近到远，价位 / 碰过几次 / 最近一次）": sorted(sup, reverse=True)[:4],
        "大周期体检（先看这个定方向；周线、日线那两句原样写在回答最后一段）": [x for x in (big_cycle(_weekly(daily), "周线", 2), big_cycle(daily, "日线", 3)) if x],
        "回答照这个顺序写，一样不许少": [
            "① 最前面三行结论（每行不超过 30 个字），里面要有现价。其中一行用大白话说大方向，不带数字，例如「大方向：周线还在跌，反弹没站稳」；「大周期体检」里写了「这是风控线」的，这一行必须点出来",
            "② 计划（等待区、扳机、止损、目标）。日线在跌、用户问的是买：这里改写「下跌行情里……用这一项」那几句，原样、按顺序",
            "③ 仓位：把计划里「仓位这一段」整段原样写上，不许只挑其中一两句。没有能做的位置时这一段只有一句「先不谈买多少」，照写，不许自己再补一个 10 万本金的例子",
            "③b 计划里有「最后一句实话」那一项时，放在仓位后面、单独一行，原样写",
            "④ 最后一段，小标题「大周期细节（想细看再看）」：「大周期体检」里周线、日线那两句，原样写",
        ],
        **({"比特币的大方向（以太坊的计划必须带这一句，原样写在三行结论后面）": btc_line((data.get("btc") or {}).get("bars"))}
           if ((data.get("btc") or {}).get("bars") or str(p.get("coin", "")).lower() == "eth") else {}),
        **dt,
        "用户拿着多单问「止损放哪」时用这一项（不许拿空单的条件当答案）": hold_stop(sorted(sup, reverse=True), a, last),
        **take_profit(sorted(sup, reverse=True), a, last, p),
        "计划": plans,
        "拆股": splits[-5:], "复权后仍离谱的单日涨跌": check_jumps(daily)[-5:],
        "品种（脚本认的）": infer_kind(p) or "没认出来",
        "参数": {k: p.get(k, d) for k, d in (("side", "auto"), ("kind", None), ("symbol", None), ("min_start", 0.382), ("strong_atr", 7.2), ("mid_atr", 4.6), ("swing_n", 5), ("leg_atr", 3), ("box_bars", 120), ("as_of", None))},
        "数据指纹": hashlib.md5(key.encode()).hexdigest()[:12],
    }
    return out

# ===== 瘦版补丁（卡瘦身 2026-12-19）：接在 key_levels.py 原文后面，原文一个字不动 =====
# ① 输出里的「原样写」「一样不许少」这类管说法的字样去掉：数照旧，话交给模型自己说。
# ② 用户说了持仓（params 里有 shares）：算出「到哪卖多少股、剩下的止损放哪、跌破哪全走」，按他的股数给。
import re as _re
import copy

_strict_main = main
_KEY_RENAME = (
    ("现价这一句", "现价"), ("涨跌（", "涨跌（已算好）"), ("大周期体检", "大周期体检（周线、日线各一句）"),
    ("照这六行排", "计划六样（数不许改，话自己说）"), ("最后一句实话", "实话（只在第一次给完整计划时说一次、放最后；短问短答和追问里不说）"),
    ("必须原样写进回答的话", "要讲到的意思（用自己的话）"), ("仓位这一段", "仓位（数不许改）"),
    ("用户拿着多单问「止损放哪」", "已经拿着多单（以前就买了、不是照这份计划买的）：保护线"), ("用户拿着多单问「要不要止盈", "已经拿着多单：止盈"),
    ("成交额提醒", "成交额提醒"), ("上方阻力", "上方阻力（由近到远：价位、碰过几次、最近一次）"),
    ("下方支撑", "下方支撑（由近到远：价位、碰过几次、最近一次）"), ("下跌行情里用户问", "下跌行情里问能不能买"),
    ("比特币的大方向", "比特币的大方向（以太坊的计划带上）"),
)
_KEY_DROP = ("回答照这个顺序写", "先看这一句", "🔴 给模型看的")
_VAL_STRIP = _re.compile(r"（[^（）]*(?:这句放在|这一句放在|原样|四点都要有)[^（）]*）")


def _free(x):
    if isinstance(x, dict):
        o = {}
        for k, v in x.items():
            if k.startswith(_KEY_DROP):
                continue
            nk = next((b for a, b in _KEY_RENAME if k.startswith(a)), k)
            o[nk] = _free(v)
        return o
    if isinstance(x, list):
        return [_free(v) for v in x]
    if isinstance(x, tuple):
        return tuple(_free(v) for v in x)
    if isinstance(x, str):
        return _VAL_STRIP.sub("", x).replace("🔴 ", "")
    return x


def _q4(x):
    return float("%.4f" % x) if x < 10 else float("%.2f" % x)


def _coin_block(full, out, capital, coins, cost):
    """BTC、ETH 这类一枚很贵的：数量按枚、带小数。只用已经算好的价位，这里只做除法。"""
    o, zh, en = {}, [], []
    px = _px(full)
    try:
        cap = float(capital or 0)
    except Exception:
        cap = 0.0
    lp = ((full.get("计划") or {}).get("long") or {})
    six = _first(lp, "照这六行排")
    bo = _first(out, "第二种走法")
    if cap > 0:
        o["现金上限"] = _q4(cap / px) if px > 0 else None
        zh.append("本金 %s，按现价 %s 最多买得起约 %s 枚，这只是上限。" % (_money(cap), r2(px), o["现金上限"]))
        en.append("With %s at %s, cash alone buys about %s coins; that is only the ceiling." % (_usd(cap), r2(px), o["现金上限"]))
        if isinstance(six, dict):
            zone = [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", str(six.get("等待区")))[:2]]
            st = _re.findall(r"[0-9]+(?:\.[0-9]+)?", str(six.get("止损")))
            if len(zone) == 2 and st:
                mid, stop = max(zone), float(st[0])      # V0.33.27：按这一段的上沿算，不然实际亏的比报的多
                if mid > stop:
                    q = min(cap * _RK[0] / (mid - stop), cap * 0.25 / mid)
                    o["等回踩那套"] = {"按区间上沿": r2(mid), "止损": r2(stop), "数量": _q4(q)}
                    zh.append("等回踩那套：按区间上沿 %s 进、止损 %s，这笔最多亏本金的 0.5%%、单只不超过 25%%，约 %s 枚。" % (r2(mid), r2(stop), _q4(q)))
                    en.append("Pullback plan: entering near %s with the stop at %s, at 0.5%% risk and a 25%% cap, about %s coins." % (r2(mid), r2(stop), _q4(q)))
        if isinstance(bo, dict) and bo.get("突破位") and bo.get("止损") and bo["突破位"] > bo["止损"]:
            q = min(cap * _RK[0] / (bo["突破位"] - bo["止损"]), cap * 0.25 / bo["突破位"])
            o["突破那套"] = {"满的": _q4(q), "先上": _q4(q / 2), "回踩不破再加": _q4(q / 2)}
            zh.append("突破那套：收盘站上 %s 才算，满的约 %s 枚，先上 %s 枚，回踩不破再加 %s 枚。" % (bo["突破位"], _q4(q), _q4(q / 2), _q4(q / 2)))
            en.append("Breakout plan: only on a close above %s; full size about %s coins, %s first and %s on a retest that holds." % (bo["突破位"], _q4(q), _q4(q / 2), _q4(q / 2)))
    if coins and coins > 0:
        try:
            c_ = float(cost) if cost not in (None, "") else None
        except Exception:
            c_ = None
        h = _holding(full, 2, c_, 0)
        if h:
            up, trail, dn = h["往上"]["到"], h["往上"]["剩下的止损挪到"], h["往下"]
            half = _q4(coins / 2.0)
            plan_ = h.get("按哪一套")             # V0.30.5：照计划买的币，止损用计划那一条（原来没认，写成「收盘跌破 None」，产品-1 12-24 查出）
            by_close = plan_ is None or str(plan_).startswith("支撑位")
            line = (h.get("止损（那一套的）") if plan_ else None) or dn.get("收盘跌破") or (dn.get("第一道（保护线）") or {}).get("收盘跌破")
            void = (_first(dn, "第二道") or {}).get("收盘跌破")
            o["手里的"] = {"数量": coins, "涨到": up, "先卖": half, "剩下的止损挪到": trail, ("收盘跌破" if by_close else "盘中跌到"): line, **({"按哪一套": plan_} if plan_ else {}), **({"再跌破（全走）": void} if void else {})}
            coins = int(coins) if float(coins).is_integer() else coins
            t = "你手里 %s 枚" % coins
            if c_:
                pnl = (px - c_) * coins
                t += "、成本 %s，现价 %s，浮动%s约 %s（%+.1f%%）" % (r2(c_), r2(px), "盈利" if pnl >= 0 else "亏损", "{:,.0f}".format(abs(pnl)), (px / c_ - 1) * 100)
            t += "%s：涨到 %s 先卖 %s 枚，剩下 %s 枚的止损挪到 %s；" % ("，是照计划买的，止损沿用计划那一条" if plan_ else "", up, half, half, trail)
            t += ("收盘跌破 %s 先走 %s 枚，再跌破 %s 剩下的全走。" % (line, half, void)) if void else (("收盘跌破 %s，手里剩多少全走。" if by_close else "盘中跌到 %s，手里剩多少全走。") % line)
            if plan_ and px <= line:
                t += "现价 %s 已经在这条止损下面，按计划这笔该走了。" % r2(px)
            zh.append(t)
            en.append("You hold %s coins: at %s sell %s and move the stop on the rest to %s; %s" % (coins, up, half, trail,
                      ("on a daily close below %s sell %s, and below %s sell the rest." % (line, half, void)) if void else (("on a daily close below %s sell all %s." if by_close else "if price trades at %s, sell all %s.") % (line, coins))))
    if not zh:
        return None
    o["中文"], o["English"] = "".join(zh), " ".join(en)
    return o


def _one_px(x, px, mx, old=None):
    """回答里只认日线收盘这一个现价：把 5 分钟线最后一根的价（old）换掉，现金上限跟着重算。"""
    if isinstance(x, dict):
        return {k: _one_px(v, px, mx, old) for k, v in x.items()}
    if isinstance(x, list):
        return [_one_px(v, px, mx, old) for v in x]
    if isinstance(x, str):
        if old is not None and r2(old) != r2(px):
            o_ = _re.escape(str(r2(old)))
            x = _re.sub(r"(现价 ?|current price of |price is |Price is |the price \(|Price )" + o_ + r"(?!\.?[0-9])", lambda m: m.group(1) + str(r2(px)), x)
        if mx:
            x = _re.sub(r"按现价 [0-9.]+，现金最多买得起约 \d+ 股", "按现价 %s，现金最多买得起约 %d 股" % (r2(px), mx), x)
            x = _re.sub(r"按现价 [0-9.]+ 最多够买 \d+ 股", "按现价 %s 最多够买 %d 股" % (r2(px), mx), x)
            x = _re.sub(r"at the current price of [0-9.]+, cash alone would buy about \d+ shares", "at the current price of %s, cash alone would buy about %d shares" % (r2(px), mx), x)
    return x


def _first(d, prefix):
    for k, v in d.items():
        if k.startswith(prefix):
            return v
    return None


def _bounce_plan(full):
    """下跌行情里那份「抢反弹」逆势条件单（Lin 12-14 定的）里的买点、止损、第一目标。
    V0.30.1：原来只写在一段话里，用户照它买了再问止损，持仓那套不认得，换成了保护线（英伟达 117.83 变 123.22，《1527》《1530》《1533》）。"""
    try:
        x = _first(full, "下跌行情里")
        zh = " ".join((x or {}).get("中文") or [])
        m = _re.search(r"([0-9.]+) 附近进、止损先放 ([0-9.]+)", zh)
        if not m:
            return None
        g = _re.search(r"到了就先平：([0-9]+(?:\.[0-9]+)?)", zh)
        s, st = float(m.group(1)), float(m.group(2))
        a = float(full.get("ATR14") or 0)
        return {"买点": r2(s), "止损": r2(st), "第一目标": r2(float(g.group(1))) if g else r2(s + 2 * a)}
    except Exception:
        return None


def _bounce_ok(full):
    """抢反弹那份划算才给（V0.30.37：可口可乐赚 0.54 要亏 1.38 还照样给了买点，《1570附六》3-20）。不到 1.3 倍的记进 _thin，回答里直说别做。"""
    sp = _bounce_plan(full)
    if not sp:
        return None
    b, s, t = float(sp["买点"]), float(sp["止损"]), float(sp["第一目标"])
    if b <= s or (t - b) < 1.3 * (b - s):
        full["_thin"] = sp
        return None
    return sp


def _md(s):
    m = _re.match(r"\d{4}-(\d{2})-(\d{2})", str(s))
    return "%d月%d日" % (int(m.group(1)), int(m.group(2))) if m else str(s)[:10]


def _trend_line(full):
    """先用一句话说大方向（《1549》：Gemini 7 题里 6 题扣「没说大趋势」）。只用已经算好的数。"""
    try:
        reg = str(full.get("日线行情") or "")
        w = next((x for x in (_first(full, "大周期") or []) if str(x.get("周期")) == "周线"), None) or {}
        off = _re.search(r"-?[0-9.]+", str(w.get("现价离大高点") or ""))
        off = abs(float(off.group(0))) if off else None
        hi, back = w.get("大高点") or {}, (w.get("反弹高点") or {}).get("收回了几成")
        if off is not None and off >= 20 and isinstance(back, (int, float)) and back < 0.382:
            return "大方向偏弱：从%s高点 %s 跌下来，现在还低 %.0f%%，反弹没收回四成，仓位要轻。" % (_md(hi.get("日期")), hi.get("收盘"), off)
        if reg.startswith("上涨"):
            return "大方向向上%s。" % ("，离这一轮最高收盘只差 %.0f%%" % off if off is not None and off < 15 else "，但离这一轮最高收盘还差 %.0f%%" % off if off is not None else "")
        if reg.startswith("下跌"):
            return "大方向向下%s，买就是逆势，仓位要轻。" % ("，比这一轮最高收盘低 %.0f%%" % off if off is not None else "")
        return "大方向是震荡，没有明显的涨跌趋势%s。" % ("，比这一轮最高收盘低 %.0f%%" % off if off is not None and off >= 3 else "")
    except Exception:
        return ""


def _plan_full(full, six, p):
    """等回踩那份计划写成一整段：为什么是这个价、止损为什么放这、没买之前和买了以后各听哪条线。"""
    lp = ((full.get("计划") or {}).get("long") or {})
    seg = _first(lp, "用的这一段") or {}
    a0, b0 = seg.get("起点") or {}, seg.get("终点") or {}
    num = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
    z, s, t = num(six.get("等待区"))[:2], num(six.get("止损"))[:1], num(six.get("第一目标"))[:1]
    if len(z) != 2 or not s or not t or not a0.get("价位") or not b0.get("价位"):
        return None
    hi, lo, stop, tgt = max(z), min(z), s[0], t[0]
    st = lp.get("从哪一档起等")
    how = {0.382: "回吐四成到六成", 0.5: "回吐一半到六成", 0.618: "回吐六成"}.get(st, "回吐一半左右")
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    q = int(min(cap * _RK[0] / (hi - stop), cap * 0.25 / hi)) if hi > stop else 0
    mid = [r2(x[0]) for x in sorted(_first(full, "上方阻力") or [], key=lambda v: v[0]) if hi + (hi - stop) < x[0] < tgt - 0.5 * float(full.get("ATR14") or 0)]
    zh = "等回踩：等 %s 到 %s 一带，1 小时线跌不动了、开始往上走再进。为什么等这里：从%s低点 %s 涨到%s高点 %s，这一带是涨幅%s的位置，回得够、又没走坏。" % (
        r2(hi), r2(lo), _md(a0.get("日期")), r2(a0["价位"]), _md(b0.get("日期")), r2(b0["价位"]), how)
    zh += "止损 %s，在这一带下面再留点余地，免得被小晃动扫掉。" % r2(stop)
    if q > 0:
        zh += "按 %s美元本金、这笔最多亏 %g%%，买 %d 股，错了亏约 %d 美元。" % (("%g 万" % (cap / 10000.0)), _RK[0] * 100, q, round(q * (hi - stop)))
    zh += "第一目标 %s（前面那个高点），到了先卖一半，剩下的止损挪到买入价。" % r2(tgt)
    if mid:
        zh += "中途 %s 有压力，冲不过去可以先收三分之一。" % mid[0]
    zh += "还没买的时候，收盘跌破 %s 就不等了；买进以后只认止损 %s，不看别的线。" % (r2(lo), r2(stop))
    return zh


def _m0(x):
    return "{:,.0f}".format(x)


def _say_trend(full):
    """大趋势一句，照朋友说话的样子（Lin 12-24：原来那种「离这一轮最高收盘只差 7%」听着像翻译的）。"""
    try:
        reg = str(full.get("日线行情") or "")
        w = max((x for x in (_first(full, "大周期") or []) if (x.get("大高点") or {}).get("收盘")), key=lambda x: float(x["大高点"]["收盘"]), default=None) or {}      # 周线收盘会漏掉周中的高点（《1557附》美光 32% 应是 36%）
        off = _re.search(r"-?[0-9.]+", str(w.get("现价离大高点") or ""))
        off = abs(float(off.group(0))) if off else None
        hi, back = w.get("大高点") or {}, (w.get("反弹高点") or {}).get("收回了几成")
        far = "，现在比前面的最高点低 %.0f%%" % off if off is not None and off >= 1.5 else "，现在就在最高点附近" if off is not None else ""
        if off is not None and off >= 20 and isinstance(back, (int, float)) and back < 0.382:
            return "它从%s的 %s 一路跌下来，到现在还低 %.0f%%，反弹也没涨回来多少，整体还是弱的，别买太多。" % (_md(hi.get("日期")), hi.get("收盘"), off)
        if reg.startswith("上涨"):
            return "这只票整体在涨%s。" % far
        if reg.startswith("下跌"):
            return "这只票整体在跌%s。" % far
        return "这只票最近上上下下，没有明显的方向%s。" % far
    except Exception:
        return ""


_adj66 = adjust_for_splits


def adjust_for_splits(bars, actions):
    """V0.30.66：小星有时漏带拆股信息，现价 11.53、买点却给 35（《1651》S8，NVDL 一拆三）。相邻两天的价正好差 2、3、4、5…倍，就当拆股补上。"""
    out, sp = _adj66(bars, actions)
    if actions is not None:                       # V0.30.68：平台给了拆股信息（哪怕是空的）就不猜；真的一夜跌一半，不能当成拆股抹掉（《1620附》二十二，新测试-1 查出）
        return out, sp
    try:
        for i in range(len(out) - 1, 0, -1):
            a, b = out[i - 1]["close"], out[i]["close"]
            if a <= 0 or b <= 0 or 0.6 < b / a < 1.7:
                continue
            for n in (2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 25, 30, 50):
                for q in (float(n), 1.0 / n):
                    if abs(a / b / q - 1) < .06 and abs(a / (out[i].get("open") or b) / q - 1) < .06:
                        for x in out[:i]:
                            for k in ("open", "high", "low", "close"):
                                x[k] = x[k] / q
                            x["volume"] = float(x.get("volume") or 0) * q
                        sp = list(sp) + [{"date": out[i]["date"], "ratio": q, "补的": True}]
                        break
                else:
                    continue
                break
    except Exception:
        pass
    return out, sp


def _dbars(data):
    """拆过股的换算好以后的日线（V0.30.35：均线、前高前低都从这里取，拆股前的老价不能直接拿来平均）。"""
    mk = ((_as_data(data) or {}).get("market") or {})
    return adjust_for_splits([dict(b) for b in (mk.get("bars") or [])], mk.get("actions"))[0]


def _srcs(D, lo, hi, skip=()):
    """lo～hi 这一带，除了回撤档位，还有哪几样叠在这里：前高前低、均线、成交密集、整数关口。都从日线现算，没有就不写。"""
    out, a = [], atr(D)
    if not a or a <= 0:
        return out
    tol = 0.25 * a
    L, H = lo - tol, hi + tol
    B = D[-240:]
    hs, ls = swings(B, 5)
    P = sorted([(B[i]["date"][:10], "高点", B[i]["high"]) for i in hs] + [(B[i]["date"][:10], "低点", B[i]["low"]) for i in ls])
    P = [x for x in P if L <= x[2] <= H and not any(abs(x[2] - s) < 0.02 * a for s in skip)][-3:]
    if P:
        out.append("**前面的高低点：** " + "、".join("%s的%s %s" % (_md(d), k, r2(v)) for d, k, v in P) + "，都停在这附近。" if len(P) > 1 else "**前面的高低点：** %s的%s %s 就在这附近。" % (_md(P[0][0]), P[0][1], r2(P[0][2])))
    if D[-1]["close"] > H and any(k == "高点" for _, k, _ in P):      # 顶底转换：涨过去以后，原来的压力变成支撑（Gemini 讲点位的固定一条）
        out.append("**压力变支撑：** 这里以前是涨不过去的高点，后来涨过去了，再跌回来常常有人接。")
    c = [b["close"] for b in D]
    M = [(n, sum(c[-n:]) / n) for n in (20, 50, 100, 200) if len(c) >= n]
    M = [(n, m) for n, m in M if L <= m <= H]
    if M:
        out.append("**均线：** " + "、".join("%d 日平均价 %s%s" % (n, r2(m), "（也就是布林带中轨）" if n == 20 else "") for n, m in M) + "，也在这一带。")
    V = D[-120:]
    tot = sum(b.get("volume") or 0 for b in V)
    top, bot = max(b["high"] for b in V), min(b["low"] for b in V)
    if tot > 0 and top > bot:
        L2, H2 = max(bot, lo - a / 2), min(top, hi + a / 2)
        inn = sum((b.get("volume") or 0) * max(0.0, min(b["high"], H2) - max(b["low"], L2)) / ((b["high"] - b["low"]) or 1e-9) for b in V)
        den = (inn / tot) / ((H2 - L2) / (top - bot)) if H2 > L2 else 0
        if den >= 1.5:
            out.append("**成交密集：** 最近 120 个交易日，约 %.0f%% 的成交量落在 %s～%s，是平均水平的 %.1f 倍，很多人的成本在这里。" % (inn / tot * 100, r2(L2), r2(H2), den))
    st = 1 if hi < 20 else 5 if hi < 200 else 10
    n = round((lo + hi) / 2 / st) * st
    if n > 0 and lo - tol <= n <= hi + tol:
        out.append("**整数关口：** %d，很多单子会挂在这种整数上。" % n)
    return out


def _say_why(full, data, p, coin=False, held=""):
    """他追问「这几个价怎么算出来的」时给的整份（V0.30.35，Lin 12-25：要像 Gemini 那样把算法和依据讲细）。只用算好的数。"""
    D = _dbars(data)
    if len(D) < 60:
        return None
    px, a4 = _px(full), float(full.get("ATR14") or 0)
    fr = str(full.get("结构用的周期") or "").split("（")[0].replace(" ", "")
    num = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
    six, sp = full.get("_six"), full.get("_sp")
    end = "\n\n**这些线能信几分：** 我们拿 2005～2021 年的美股试过，叠得多的位置和叠得少的，后来赚的差不多。所以它们只用来定在哪买、在哪认错，不保证撑得住。真正保命的，是等它跌不动了再动手，还有止损和仓位。"
    cnt = lambda R: "这一带只有回撤这一样，没有别的线叠着。" if not R else "**连回撤一共 %d 样叠在这一带。**" % (len(R) + 1)
    if held:
        o, seen = [], set()
        sup = sorted([float(x[0]) for x in (_first(full, "下方支撑") or [])], reverse=True)
        for w, v in _re.findall(r"(涨到|跌破|跌到|低于|涨过|超过) *([0-9]+(?:\.[0-9]+)?)", held):
            v = float(v)
            if v in seen or not px or not 0.4 < v / px < 2.5 or len(seen) >= 4:
                continue
            seen.add(v)
            R, t, e_ = _srcs(D, v, v), "", max(0.011, 0.02 * a4)
            lp_ = ((full.get("计划") or {}).get("long") or {})
            sg = _first(lp_, "用的这一段") or {}
            s1_, e1_ = float((sg.get("起点") or {}).get("价位") or 0), float((sg.get("终点") or {}).get("价位") or 0)
            if w in ("涨到", "涨过", "超过"):
                y = next((x for x in (_first(full, "上方阻力") or []) if abs(float(x[0]) - v) <= e_), None)
                if y:
                    t = "上面的一道压力：股价涨到这里停过 %s 次，最近一次在 %s。" % (y[1], _md(y[2]))
                elif abs(v - e1_) <= e_:
                    t = "这一波的前高（%s），涨到这里容易有人卖。" % _md((sg.get("终点") or {}).get("日期"))
                elif abs(v - (px + 2 * a4)) <= e_:
                    t = "上面一年内没有碰过的压力了，所以按现价往上加两倍平常波动量：%s + 2 × %s。" % (r2(px), r2(a4))
            elif abs(v - (px - 2 * a4)) <= e_:
                t = "下面一年内没有碰过的支撑，所以按现价往下减两倍平常波动量：%s − 2 × %s。" % (r2(px), r2(a4))
            elif e1_ > s1_ and abs(v - (e1_ - 0.618 * (e1_ - s1_))) <= e_:
                t = "这一波从 %s 涨到 %s，吐回去 0.618 就是这里：%s − %s × 0.618。跌破它，这波涨势就算坏了。" % (r2(s1_), r2(e1_), r2(e1_), r2(e1_ - s1_))
            if not t and w not in ("涨到", "涨过", "超过"):
                y = next((s for s in sorted(sup) if v < s <= v + 1.6 * a4), None)
                if y:
                    t = "它在支撑位 %s 下面 %s，留这点余地是怕被小晃动碰到（这只票一根%s平常走 %s）。" % (r2(y), r2(y - v), fr, r2(a4))
                    R = _srcs(D, y, y)
            if t or R:
                o.append("**%s 怎么来的**\n%s" % (r2(v), "\n".join((["- " + t] if t else []) + ["- " + x for x in R])))
        return "**这几个价都是从图上量出来的，不是估的。**\n\n" + "\n\n".join(o) + end if o else None
    if isinstance(six, dict):
        lp = ((full.get("计划") or {}).get("long") or {})
        seg = _first(lp, "用的这一段") or {}
        s0, e0 = float((seg.get("起点") or {}).get("价位") or 0), float((seg.get("终点") or {}).get("价位") or 0)
        z, st, tg = num(six.get("等待区"))[:2], num(six.get("止损"))[:1], num(six.get("第一目标"))[:1]
        if len(z) != 2 or not st or not tg or e0 <= s0 or a4 <= 0:
            return None
        lo, hi, stop, tgt, rg = min(z), max(z), st[0], tg[0], e0 - s0
        o = ["**这几个价是一步步量出来的，不是估的。**", "",
             "**第一步，量这一波涨了多少：** 从 %s 的低点 %s 到 %s 的高点 %s，涨了 %s，是一根%s平常波动（ATR，%s）的 %.1f 倍，够大才拿来量。" % (_md(seg["起点"].get("日期")), r2(s0), _md(seg["终点"].get("日期")), r2(e0), r2(rg), fr, r2(a4), rg / a4),
             "", "**第二步，买点 %s 怎么来的**" % (r2(lo) if r2(lo) == r2(hi) else "%s～%s" % (r2(lo), r2(hi)))]
        for v in ([hi] if r2(lo) == r2(hi) else [hi, lo]):
            f = min((0.382, 0.5, 0.618), key=lambda k: abs(e0 - k * rg - v))
            if abs(e0 - f * rg - v) <= 0.02 * rg:
                o.append("- **回撤 %s：** %s − %s × %s = %s。" % (f, r2(e0), r2(rg), f, r2(v)))
        R = _srcs(D, lo, hi, (s0, e0))
        o += ["- " + x for x in R] + ["- " + cnt(R)]
        o += ["", "**第三步，止损 %s 怎么来的：** 买点最低那头 %s，再往下让 %s，约是平常波动的 %.1f 倍。为什么要让：贴着线放，正常晃一下就被扫掉。跌到这里说明什么：该撑住的地方没撑住，这波涨势不成立了，所以认错走人。**以后你自己也能这么算：止损 = 支撑的最低点 − 半根平常波动。**" % (r2(stop), r2(lo), r2(lo - stop), (lo - stop) / a4)]
        hit = "就是这一波的前高" if abs(tgt - e0) < 0.02 * rg else "是上面离得最近的一道压力"
        o += ["", "**第四步，第一目标 %s 怎么来的：** %s，套着的人和想获利的人容易在这里卖，所以先卖一半。" % (r2(tgt), hit)]
        rk = hi - stop
        if rk > 0:
            o += ["", "**第五步，划不划算：** 在 %s 买，错了每股亏 %s，到目标每股赚 %s，赚的是亏的 %.1f 倍。" % (r2(hi), r2(rk), r2(tgt - hi), (tgt - hi) / rk) + (" 现在 %s 就追，只有 %.1f 倍。" % (r2(px), (tgt - px) / (px - stop)) if hi < px < tgt else "")]
            try:
                cap = float(p.get("capital") or 100000)
            except Exception:
                cap = 100000.0
            if not coin:
                n1, n2 = cap * _RK[0] / rk, cap * 0.25 / hi
                if int(min(n1, n2)) > 0:
                    o += ["", "**第六步，股数怎么来的：** 一笔最多亏账户的 %g%%%s，也就是 %s 美元；÷ 每股亏 %s，能买 %d 股。" % (_RK[0] * 100, ("（大盘没查到，先按平时一半）" if len(_RK) > 1 else "（大盘偏弱，比平时减半）") if _RK[0] < .005 else "", _m0(cap * _RK[0]), r2(rk), int(n1)) + ("但一只票最多用四分之一的钱，所以只买 %d 股。" % int(n2) if n2 < n1 else "")]
        c = [b["close"] for b in D]
        if len(c) >= 200:
            m5, m2 = sum(c[-50:]) / 50, sum(c[-200:]) / 200
            o += ["", "**大方向怎么看的：** 50 日平均价 %s，200 日平均价 %s，现价在%s。%s" % (r2(m5), r2(m2), "两条线上面" if px > max(m5, m2) else "两条线下面" if px < min(m5, m2) else "两条线中间", str(full.get("_week") or ""))]
        return "\n".join(o) + end
    if sp:
        b, s, t = float(sp["买点"]), float(sp["止损"]), float(sp["第一目标"])
        R, T, aD = _srcs(D, b, b), _srcs(D, t, t), atr(D[-240:])
        n = next((x[1] for x in (_first(full, "下方支撑") or []) if abs(float(x[0]) - b) < 0.011 * b), None)
        o = ["**这几个价是从图上量出来的，不是估的。**", "", "**买点 %s 怎么来的**" % r2(b), "- **支撑：** 下面离现价最近、以前停住过的价位%s。" % ("，碰过 %d 次" % n if n and n >= 2 else "")] + ["- " + x for x in R]
        o += ["", "**止损 %s 怎么来的：** 支撑下面让 %s，约是它一天平常波动（ATR，%s）的 %.1f 倍。见底时常常先往下刺一下再收回，放太近会被扫掉。" % (r2(s), r2(b - s), r2(aD), (b - s) / aD if aD else 0)]
        o += ["", "**第一目标 %s 怎么来的：** 上面离得最近的一道压力。" % r2(t) + ("" if not T else "\n" + "\n".join("- " + x for x in T))]
        if b > s:
            o += ["", "**划不划算：** 每股可能亏 %s，到目标赚 %s，赚的是亏的 %.1f 倍。它还在跌，所以只用平时一半的量。" % (r2(b - s), r2(t - b), (t - b) / (b - s))]
        return "\n".join(o) + end
    o = []
    for nm, k, rv in (("上面的压力", "上方阻力", False), ("下面的支撑", "下方支撑", True)):
        for x in sorted(_first(full, k) or [], key=lambda v: v[0], reverse=rv)[:2]:
            R = _srcs(D, float(x[0]), float(x[0]))
            o.append("**%s %s**\n- 一共停过 %s 次，最近一次在 %s。%s" % (nm, r2(x[0]), x[1], _md(x[2]), "".join("\n- " + y for y in R)))
    return "**这几个价都是从图上量出来的，不是估的。**\n\n" + "\n\n".join(o) + end if o else None


def _wk_open(d, today=None):
    """这一周走完没有。V0.30.64：12-25 休市，周四就是这周最后一天，原来当成没走完，拿上上周的收盘说「最近一周收在 512.84」（工单 B-1226-14）。"""
    import datetime as D
    if d.weekday() >= 4:
        return False
    today = today or (D.datetime.utcnow() - D.timedelta(hours=5)).date()
    left = [d + D.timedelta(days=i) for i in range(1, 5 - d.weekday())]
    return any(x.isoformat() not in _NY_OFF for x in left) and today <= left[-1]


def _week_line(data):
    """周线大方向一句（V0.30.33，《1589》对出来的抄漏：买入计划只看日线和 1 小时）。温斯坦的老办法：30 周平均价，看收盘在上面还是下面、线往哪走。只用走完的周。"""
    try:
        bars = _dbars(data)                       # V0.30.35：先把拆股换算好，不然拆过股的票 30 周平均价会错
        if len(bars) < 175:
            return ""
        import datetime as _dw
        wk = _weekly([dict(b, date=str(b.get("date"))[:10]) for b in bars])
        y, m, d = [int(x) for x in str(bars[-1]["date"])[:10].split("-")]
        if _wk_open(_dw.date(y, m, d)):       # 这一周还没走完，不算
            wk = wk[:-1]
        c = [float(b["close"]) for b in wk]
        if len(c) < 34:
            return ""
        ma, old, px = sum(c[-30:]) / 30.0, sum(c[-34:-4]) / 30.0, c[-1]
        up, dn = ma > old * 1.005, ma < old * .995
        if px > ma * 1.01 and not dn:
            return "周线还站在 30 周平均价 %s 上面，往长了看没坏。" % r2(ma)
        if px < ma * .99 and not up:
            return "周线还在 30 周平均价 %s 下面%s，大方向没转过来：这次涨先当反弹做，少买一点，别拿太久。" % (r2(ma), "，这条线也在往下走" if dn else "")
        return "周线还没定下方向，30 周平均价在 %s，收盘站稳它才算大方向转好。" % r2(ma) if px < ma * 1.01 else "周线刚站上 30 周平均价 %s，这条线还在往下走，先别当大方向已经转好。" % r2(ma)
    except Exception:
        return ""


def _bench_line(data):
    """大盘一句：标普在 200 日线上面还是下面（给了 bench=SPY 才有）。"""
    try:
        b = ((_as_data(data) or {}).get("bench") or {}).get("bars") or []
        c = [float(x["close"]) for x in b if x.get("close")]
        if len(c) < 200:
            return ""
        m = sum(c[-200:]) / 200.0
        return "大盘还稳，标普在 200 日线上面 %.0f%%。" % ((c[-1] / m - 1) * 100) if c[-1] >= m * 1.005 else "大盘偏弱，标普已经在 200 日线下面，新买的更要小心。" if c[-1] < m * .995 else "大盘还没分出强弱，标普正好在 200 日线附近。"
    except Exception:
        return ""


def _firm_line(data, sym, px):
    """公司一句：最近一季营收和利润、市盈率（带了 fin_ / finq_ 财务数据才有）。数用 fin_run 那一套，和估值、基本面两张卡一样。"""
    try:
        d = dict(data) if isinstance(data, dict) else {str(x.get("key")): x for x in (data or [])}
        if not (d.get("finq_" + sym) or d.get("fin_" + sym)):
            return ""
        import fin_run
        q = fin_run._quick(sym, {"finq_" + sym: d.get("finq_" + sym), "fin_" + sym: d.get("fin_" + sym), "market_" + sym: d.get("hist_" + sym) or d.get("market")}, {} if d.get("hist_" + sym) else {"_no_band": 1})
        L = []
        g, n = q.get("营收同比"), q.get("净利润同比")
        if g is not None:
            L.append("最近一季营收和去年同期差不多" if abs(g) < 1 else "最近一季营收比去年同期%s %.0f%%" % ("多" if g >= 0 else "少", abs(g)))      # V0.30.60：「少 0%，生意在变差」（《1620附》十四）
        eps, pe = q.get("每股收益"), q.get("市盈率")
        if "直接除是错的" in str(q.get("市盈率没报")):
            L.append("它的财报不是按美元算的，市盈率这里先不报")
        if isinstance(eps, (int, float)) and eps > 0 and px:
            L.append("市盈率约 %.0f 倍" % (px / eps))
            try:                                  # V0.33.8（工单 C-1229-04）：只报一个倍数，用户不知道算贵还是便宜；和它自己前几年比
                bd = q.get("按它自己过去的估值算的合理价") or {}
                m9 = _re.match(r"([\d.]+)~([\d.]+) 倍（中间 ([\d.]+) 倍）", str(bd.get("倍数") or ""))
                if m9 and px / eps >= 2:
                    lo9, hi9, md9 = (float(x) for x in m9.groups())
                    e9 = px / eps
                    L[-1] += "，它自己前几年多在 %s 倍，%s" % ("%.0f～%.0f" % (lo9, hi9) if round(lo9) != round(hi9) else "%.0f" % md9, "**现在比过去贵**，赚钱跟不上就容易跌" if e9 > hi9 * 1.03 else ("**现在比过去便宜**，可生意没变差，说明大家在担心别的事，先弄清是什么" if (g or 0) >= 1 else "**现在比过去便宜**，先弄清是不是生意变差了") if e9 < lo9 * .97 else "**现在不贵也不便宜**")
            except Exception:
                pass
        elif isinstance(pe, str):
            L.append("最近一年还在亏钱")
        if not L:
            return ""
        w = "生意在往上走" if g is not None and g >= 10 else "生意在变差，买它要更小心" if g is not None and g <= -1 else "生意平平，没有大涨也没有变差" if g is not None else ""
        return "，".join(L) + "。" + (w + "。" if w else "")
    except Exception:
        return ""


def _div_yield(data):
    """最近一年每股分红 ÷ 现价（%）。行情里没带分红就是 0，照原来的走。"""
    try:
        mk = (_as_data(data) or {}).get("market") or {}
        bars = sorted((b for b in mk.get("bars") or [] if b.get("close")), key=lambda b: str(b["date"]))
        px, last = float(bars[-1]["close"]), str(bars[-1]["date"])[:10]
        lo = "%d%s" % (int(last[:4]) - 1, last[4:])
        s = 0.0
        for e in mk.get("actions") or []:
            if "dividend" not in str(e.get("action_type", "")).lower():
                continue
            day = str(e.get("ex_date") or e.get("effective_date") or e.get("date") or "")[:10]
            am = next((e[k] for k in ("cash_amount", "dividend_amount", "amount", "cash_dividend", "dividend", "value") if e.get(k)), 0)
            if lo < day <= last:
                s += float(am)
        y = s / px * 100
        return y if y < 15 else 0
    except Exception:
        return 0


def _say_stage(full, data, p, buy):
    """「走到哪一步了」「日线和周线听谁的」：整份写好（V0.30.40，《1630》：小星只答了一两百字，停在道理上，没给转强线、看错线、现在怎么做）。"""
    D, px = _dbars(data), _px(full)
    if len(D) < 200 or px <= 0:
        return None
    c = [b["close"] for b in D]
    m50, m200, m20o = sum(c[-50:]) / 50, sum(c[-200:]) / 200, sum(c[-70:-20]) / 50
    y, mo, d = [int(x) for x in str(D[-1]["date"])[:10].split("-")]
    import datetime as _ds
    wk = _weekly(D)
    if _wk_open(_ds.date(y, mo, d)):
        wk = wk[:-1]
    w = [b["close"] for b in wk]
    if len(w) < 34:
        return None
    ma, old = sum(w[-30:]) / 30, sum(w[-34:-4]) / 30
    rise, fall, above = ma > old * 1.005, ma < old * .995, w[-1] > ma
    st = ("在上涨的路上" if rise else "刚站上来，还没坐实") if above else ("还在跌" if fall else "跌到大方向那条线下面了，要当心" if rise else "横着走，还没转强")
    dy = "在涨" if m50 > m20o * 1.005 and px > m50 else "在跌" if m50 < m20o * .995 and px < m50 else "没有明显方向"
    R = sorted(float(x[0]) for x in (_first(full, "上方阻力") or []) if float(x[0]) > px * 1.01)
    B = D[-60:]
    _, ls = swings(B, 5)
    lows = sorted((B[i]["low"], str(B[i]["date"])[:10]) for i in ls if B[i]["low"] < px * .99)
    lo = lows[-1] if lows else (min(b["low"] for b in B), str(min(B, key=lambda b: b["low"])["date"])[:10])
    V = D[-20:]
    uv = [b["volume"] for a, b in zip(D[-21:-1], V) if b["close"] >= a["close"]]
    dv = [b["volume"] for a, b in zip(D[-21:-1], V) if b["close"] < a["close"]]
    vol = ""
    if uv and dv and sum(dv) > 0:
        q = (sum(uv) / len(uv)) / (sum(dv) / len(dv))
        vol = "- **成交量：** 最近 20 天，涨的日子比跌的日子成交%s，%s。" % ("多 %.0f%%" % ((q - 1) * 100) if q >= 1.1 else "少 %.0f%%" % ((1 - q) * 100) if q <= .9 else "差不多", "买的人更肯出力" if q >= 1.1 else "涨的时候没什么人跟" if q <= .9 else "还看不出谁更强")
    rel = ""
    try:
        bb = [float(b["close"]) for b in (((_as_data(data) or {}).get("bench") or {}).get("bars") or [])]
        if len(bb) > 61 and len(c) > 61:
            a_, b_ = (c[-1] / c[-61] - 1) * 100, (bb[-1] / bb[-61] - 1) * 100
            rel = "- **和大盘比：** 近三个月它%s %.0f%%，标普%s %.0f%%，它%s。" % ("涨" if a_ >= 0 else "跌", abs(a_), "涨" if b_ >= 0 else "跌", abs(b_), "更强" if a_ > b_ + 2 else "更弱" if a_ < b_ - 2 else "差不多")
    except Exception:
        pass
    # V0.30.65：两个价放在后面，小星几遍都漏（工单 C-1226-03、B-1226-14），挪到第一句
    o = ["**它现在%s。收盘涨过 %s 算转强，收盘跌破 %s 算我看错。**现价 %s。" % (st, r2(R[0]) if R else r2(max(b["high"] for b in B)), r2(lo[0]), r2(px)), "", "**怎么看出来的**",
         "- **周线（定大方向）：** 最近一周收在 %s，在 30 周平均价 %s %s，这条线%s。" % (r2(w[-1]), r2(ma), "上面" if above else "下面", "在往上走" if rise else "在往下走" if fall else "走平了"),
         "- **日线（看最近）：** %s。50 日平均价 %s，200 日平均价 %s。" % (dy, r2(m50), r2(m200))] + [x for x in (vol, rel) if x]
    if above and dy == "在跌":
        s_ = "**日线在跌、周线还好，听谁的：** 听周线。日线这段跌先当歇脚，等它跌不动了再买。要是周线也收到 %s 下面，就不能这么看了。" % r2(ma)
    elif not above and dy == "在涨":
        s_ = "**日线在涨、周线还弱，听谁的：** 听周线。日线这段涨先当反弹：只用平时一半的钱，到了压力就收，别拿太久。"
    elif not above:
        s_ = "**日线和周线听谁的：** 现在两个都不强，不用挑。要是哪天日线先涨起来，也先当反弹做，等周线收回 %s 上面再放开手。" % r2(ma)
    else:
        s_ = "**日线和周线听谁的：** 现在两个不打架。周线定能买多少，日线只管哪天买。"
    o += ["", s_]
    o += ["", "**哪两个价最要紧**", "- **算转强：** 日线收盘涨过 %s%s。" % (r2(R[0]) if R else r2(max(b["high"] for b in B)), "，周线再收回 %s 上面，才算坐实" % r2(ma) if not above else ""),
          "- **算我看错：** 收盘跌破 %s（%s的低点），说明还没跌完。" % (r2(lo[0]), _md(lo[1]))]
    k = str(buy or "")
    i = k.find("**怎么买**"); i = i if i >= 0 else k.find("**真想买，这么做**")
    if i >= 0:
        j = k.find("\n\n", i + 12)
        o += ["", "**那现在怎么做**", k.split("\n")[0].split("现价")[0].strip()] + k[i:j if j > 0 else None].split("\n")[1:]
    else:
        o += ["", "**那现在怎么做：** 先不买。收盘涨过 %s 再来看，我按新的走势给你算在哪买、买几股。" % (r2(R[0]) if R else r2(max(b["high"] for b in B)))]
    return "\n".join(o + ["", "**记住一句：** 大方向决定敢不敢买，小方向决定哪天买。"])


_RK = [0.005]                                    # 一笔最多亏账户的几成；大盘减仓规矩生效时减半（和「现在该怎么做」那份同一套，《1137》）


def _risk_now(data, sym=""):
    """标普连着 3 天收在 200 日线下面 → 减半；连着 10 天收回来 → 恢复。没给标普：不知道大盘怎样，先按一半（V0.30.49；测试-3 一遍漏带标普，AMD 给成 21 股、另外两遍 10 股）。"""
    _RK[1:] = []
    try:
        if str(sym).upper().split("-")[0].split("/")[0] in ("BTC", "ETH"):
            return 0.005
        d_ = _as_data(data) or {}
        # V0.32.11：没带 bench、日线又给得短时，原来会拿 SPY 的 5 分钟线当日线数，最近十根都在上面就当「站稳了」，三遍里错一遍。先并成一天一个收盘
        c = []
        for v in [d_.get("bench")] + [x for x in d_.values() if isinstance(x, dict) and str(x.get("symbol")).upper() == "SPY"]:
            bs = v if isinstance(v, list) else (v or {}).get("bars") or []
            dd = {str(b.get("date") or b.get("time") or b.get("timestamp"))[:10]: float(b["close"]) for b in sorted(bs, key=lambda b: str(b.get("date") or b.get("time") or b.get("timestamp"))) if b.get("close")}
            if len(dd) > len(c):
                c = [dd[k] for k in sorted(dd)]
        if len(c) < 205:
            _RK[1:] = ["没取到标普"]
            return 0.0025
        out, lo, hi, armed, s = True, 0, 0, True, sum(c[:200])      # V0.32.9：先当「没站稳」，看到连着 10 天在上面才放行；原来先当站稳，数据短一点就看不见前面那次跌破，同一句话两遍说法相反
        up_ = True
        for i in range(199, len(c)):
            if i > 199:
                s += c[i] - c[i - 200]
            m = s / 200.0
            lo, hi = (lo + 1 if c[i] < m else 0), (hi + 1 if c[i] > m else 0)
            up_ = up_ and c[i] > m
            if hi and not out:
                armed = True
            if not out and armed and lo >= 3:
                out = True
            elif out and hi >= 10:
                out, armed = False, True
        return 0.0025 if out and not up_ else 0.005
    except Exception:
        _RK[1:] = ["没取到标普"]
        return 0.0025


def _say_who(who, full, p, plan):
    """问同一只票，四种人不能拿同一张单子（V0.30.44，《1620附》五：退休的拿到短线单，没空的还叫他看 1 小时图）。Lin 12-25：养老钱单只最多一成。"""
    px = _px(full)
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    who_ = "你 %s美元" % ("%g 万" % (cap / 1e4) if cap >= 1e4 else "%g " % cap) if p.get("capital") else "按 10 万美元"
    if who == "retire" and _sym9(p) in _BROAD9:
        n = int(cap * .5 / 3 / px)
        return "\n".join(["**养老钱可以买它，最多放一半，分三个月买完。**现价 %s。" % r2(px), "", "**怎么买**", "- **放多少：** %s的养老钱，这只加上别的股票，一共最多 %s 美元。" % (who_, _m0(cap * .5)),
            "- **分三次：** 每月一次，每次约 %s 美元，%d 股。%s" % (_m0(cap * .5 / 3), n, "大盘还没站稳，先放第一笔，后面等标普连着十天收在 200 日线上面再放。" if _RK[0] < .005 else ""), "- **另一半：** 放短期国债 ETF（SGOV），要用钱时从这里拿。", "",
            "**最惨会怎样：** 按 2008 年那种跌法，会少约 %s 美元。这个数你受不了，就再少放。" % _m0(cap * .5 * .55), "", "**平时怎么管：** 不用看，一年调一次，把比例调回一半对一半。", "", "**记住一句：** 养老的钱，先保证够用，再想多赚。", "", "**告诉我：** 这笔钱哪年开始用。五年内要用的，那部分别买股票。"])
    if who == "retire":
        n = int(cap * .10 / 3 / px)
        cut = _re.search(r"价格跌破 ([\d.]+)", _say_long(full, p) or "")
        o = ["**养老钱想买它，可以，但只能放一点：最多一成，分三次。**现价 %s。" % r2(px), "", "**怎么买**",
             "- **最多放多少：** %s的养老钱，这一只最多 %s 美元。所有股票加起来，别超过一半（%s 美元）。" % (who_, _m0(cap * .10), _m0(cap * .5)),
             "- **分三次：** " + ("每次约 %s 美元，%d 股。" % (_m0(cap * .10 / 3), n) if n else "每次约 %s 美元，不够 1 股，就少分几次，或者不买。" % _m0(cap * .10 / 3)) + "隔一季放一次，看完财报再放下一次。",
             "- **剩下的一半：** 放短期国债 ETF（SGOV），要用钱时从这里拿。", "", "**最惨会怎样**",
             "- 按 2008 年那种跌法，这一只跌掉五成半，亏约 %s 美元。" % _m0(cap * .10 * .55), "- 股票放满一半的话，整笔养老钱会少约 %s 美元。这个数你受不了，就再少放。" % _m0(cap * .5 * .55), "", "**什么时候走**",
             ("- 收盘跌破 %s，先卖一半，后面的先不买。\n" % cut.group(1) if cut else "") + "- 买它的理由没了，就全卖。平时涨跌不用管。", "",
             "**不给你短线单子，是因为：** 养老钱亏了，没有工资补回来。", "", "**记住一句：** 养老的钱，先保证够用，再想多赚。", "", "**告诉我：** 这笔钱哪年开始用。五年内要用的，那部分别买股票。"]
        return "\n".join(o)
    if who.startswith("heavy"):
        w = float(who[5:])
        ln = p.get("_hline")
        return "\n".join(["**先别再买了，它已经占你账户的 %g%%，太重。**现价 %s。" % (w, r2(px)), "", "**现在做什么**",
            "- **减到四分之一：** 你手里的这只，每 100 股卖掉约 %d 股，留 %d 股。舍不得一次卖，就分两周。" % (round((1 - 25 / w) * 100), 100 - round((1 - 25 / w) * 100)),
            "- **卖出来的钱：** 先放短期国债 ETF（SGOV），想接着投，就分四个月买全市场基金（VTI）。"] +
            (["- **留下的：** 收盘低于 %s，手里剩多少全卖。" % ln] if ln else []) + ["",
            "**为什么：** 它再跌三成，你整个账户就少 %.0f%%。好公司也会跌，别让一只票说了算。" % (w * .3), "",
            "**什么时候才能再买：** 减到四分之一以下，再来问我买点。", "", "**记住一句：** 再看好的一只，也别让它决定你整个账户。", "", "**告诉我：** 你有多少股、成本多少，我给你算准确的数。"])
    k = str(plan or "")
    if who == "fear":                         # V0.31.0：怕亏的和做波段的拿到一字不差的单子（《1715》强项卷第 11、12 题）
        g = lambda q: (_re.search(q, k) or [None, None])[1]
        n, stop, tgt = g(r"买 (\d+) 股"), g(r"(?:跌到|收盘价低于) ([\d.]+) 就卖"), g(r"涨到 ([\d.]+) 先卖一半")
        loss = g(r"大约亏 ([\d,]+) 美元")
        zone = _re.search(r"([\d.]+)～([\d.]+)", k[max(k.find("**怎么买**"), 0):]) or _re.search(r"等它跌到 ([\d.]+) 附近", k)
        if not (n and stop and tgt and loss and zone) or "小仓位" in k[:80]:
            return None
        n2, l1 = int(n) // 2, float(loss.replace(",", ""))
        z = "%s～%s 这一段" % (zone[1], zone[2]) if zone.re.groups == 2 else "%s 附近" % zone[1]
        if n2 < 1:
            return None
        hi_ = max(float(zone[1]), float(zone[2])) if zone.re.groups == 2 else float(zone[1])
        return "\n".join(["**可以等着买，但只买别人的一半：%d 股，最多亏约 %s 美元。**现价 %s，现在先不买。" % (n2, _m0(l1 * n2 / int(n)), r2(px)), "",
            "**先看这个数你受不受得了：** 错了亏约 %s 美元，是 %s的 %.2f%%。还是难受，就再减一半，或者不做，都行。" % (_m0(l1 * n2 / int(n)), who_ if p.get("capital") else "10 万美元账户", l1 * n2 / int(n) / cap * 100), "",
            "**怎么买**", "- **等：** 跌到 %s，跌不动了、开始往上走，再买。没跌到就不买，不追。" % z,
            "- **买多少：** %d 股，大约 %s 美元。别的钱放短期国债 ETF（SGOV），不晃。" % (n2, _m0(n2 * hi_)),
            "- **买完马上挂止损：** 跌到 %s 就卖。先挂好，就不用天天盯着难受。" % stop,
            "- **赚了：** 涨到 %s 先卖一半，剩下的止损提到你的买入价，往后这一笔基本不会亏。" % tgt, "",
            "**为什么只买一半：** 怕亏的人最容易在低点受不了卖掉。买得少，才拿得住，止损也才执行得了。", "",
            "**实话先说：** 这种买法，拿 2005～2021 年的美股试过，十笔里大约只赚四笔，靠赚的那几笔比亏的大。一连亏两三笔很平常。受不了这个，就别做单只，分批买全市场基金（VTI），也要受得住大跌。", "",
            "**记住一句：** 买到你睡得着的数，比买对更要紧。"])
    if who == "busy":
        i = k.find("**怎么买**")
        if "小仓位" in k[:80]:
            r_ = _first(full, "上方阻力") or []
            u_ = min([float(x[0]) for x in r_ if float(x[0]) > px * 1.01] or [0])
            return "\n".join(["**这单你先别做。**现价 %s。" % r2(px), "", "**为什么：** 它还在跌，现在买是抢反弹。抢反弹要盯着小时图，动作慢一步就亏，你没空盯，不合适。", "",
                "**那等什么：** " + ("收盘涨过 %s，再来问我。" % r2(u_) if u_ else "等它重新走强，再来问我。") + "那时我给你一套不用盯盘的挂单做法。", "", "**记住一句：** 没空盯的单子，不做也是一种赚。"])
        if i < 0:
            return None
        zone = _re.search(r"([\d.]+)～([\d.]+)", k[i:]) or _re.search(r"等它跌到 ([\d.]+) 附近", k[i:])
        g = lambda q: (_re.search(q, k) or [None, None])[1]
        stop, tgt, n = g(r"(?:跌到|收盘价低于) ([\d.]+) 就卖"), g(r"涨到 ([\d.]+) 先卖一半"), g(r"买 (\d+) 股")
        if not (zone and stop and tgt and n) or int(n) < 1:
            return None
        a_ = float(full.get("ATR14") or 0)
        top = (max(float(zone[1]), float(zone[2])) if zone.re.groups == 2 else float(zone[1])) + a_   # 单子挂在昨天最高价，会比这一段高；按最高肯出的价算股数，亏的才不会超
        if top <= float(stop) or top >= float(tgt):
            return None
        n = int(min(cap * _RK[0] / (top - float(stop)), cap * .25 / top))
        if n < 1:
            return None
        z = "%s～%s 这一段" % (zone[1], zone[2]) if zone.re.groups == 2 else "%s 附近" % zone[1]
        return "\n".join([k.split("\n")[0], "", "**给你的是不用盯盘的做法：每天收盘后看一眼，一分钟就够。**", "",
            "- **先等：** 收盘后看，当天跌到过 %s，而且收盘比开盘高、收在当天的高处，才算跌不动了。没有，就明天再看。" % z,
            "- **再挂单：** 第二天开盘前，挂一张「涨过昨天最高价才买」的单子，%d 股。昨天最高价超过 %s，就不挂，太贵了。没涨过去，单子撤掉，接着等。" % (n, r2(top)),
            "- **股数怎么来的：** 按最贵 %s 买到、%s 走算，最多亏约 %s 美元。" % (r2(top), stop, _m0(n * (top - float(stop)))),
            "- **买到以后，一次挂好两张：** 跌到 %s 全卖；涨到 %s 先卖一半（%d 股）。两张设成「成交一张，另一张自动改」。" % (stop, tgt, max(1, int(n) // 2)),
            "- **卖掉一半以后：** 剩下的把止损改到你的买入价。之后一周看一次就行。", "",
            "**我们试过：** 美股 2005～2014、2015～2021 两段，跌回来、当天收得好、第二天又往上冲了才买，两段都比随便挑一天买强。一碰到价就买，后一段反而更差，所以不叫你直接挂低价等。", "",
            "**记住一句：** 没空盯盘，就让单子替你盯。"])
    return None


def _news9(s):
    """V0.32.6（夜考《1726》）：「先知道一件事」只留真出了的事；例行话丢掉，没核实的不当真，前后矛盾的不照登。"""
    s = str(s or "").strip().strip("。")
    if s in ("", "没有", "无", "none", "None", "no", "null"):
        return ""
    neg = r"(?:没有|无|未发现|未见|不存在|没发现|没查到)[^，；。]{0,10}(?:重大缺陷|调查|诉讼|处罚)"
    ok_ = r"(?:控制|内控)[^，；。]{0,8}有效"
    bad = r"重大缺陷|调查|在查|推迟|延迟|晚交|错过|未按时|起诉|诉讼|诉状|被告|罚|下滑|下调|故障|召回|传票|终止|辞职|离职|裁员|取消|丢了|违约|破产|退市|增发|禁令|禁止|暂停|攻击|泄露|造假|做空|合并|收购|限制"
    if _re.search(ok_, s) and _re.search(r"重大缺陷", _re.sub(neg, "", s)) and not _re.search(r"无效|不(?:再)?有效", s):
        return "关于它的内控，我查到的说法前后对不上，先别当真，下单前看一眼公司公告"
    keep, un = [], False
    for x in [y.strip() for y in _re.split(r"[；。]", s) if y.strip()]:
        c = _re.sub(neg + r"|(?:法律)?(?:诉讼|程序)(?:事项|部分|章节|一节)?[^，；。]{0,6}(?:见|引用|参见|详见)[^，；。]*附注", "", x)
        if _re.search(r"(?:没有?|未)(?:能)?(?:取到|取得|拿到|核实|核到|查证)|待核|传闻|据传", x):
            un = un or bool(_re.search(bad, c)); continue
        if not _re.search(bad, c) or (_re.search(r"风险", c) and not _re.search(bad.replace("|限制", ""), c)):
            continue
        keep.append(_re.sub(r"[，、]?[^，；。]*" + ok_ + r"[^，；。]*|[，、]?[^，；。]*" + neg + r"[^，；。]*", "", x).strip("，、 ") or x)
    return "；".join(keep) or ("有一条关于它的坏消息，我没能核实，下单前看一眼公司公告" if un else "")


def _pro(v, data, full, n, coin):
    """V0.32.0（Lin 12-28：学 ChatGPT 的长处，再比它好）：图上的证据、几种走法一张表、平常一天晃多少钱。全部用日线算，不另取数。"""
    bs = [b for b in ((_as_data(data).get("market") or {}).get("bars") or []) if b.get("close")]
    if len(bs) < 60 or not isinstance(v, str):
        return v
    c = [float(b["close"]) for b in bs]
    ma = lambda k: sum(c[-k:]) / float(k) if len(c) >= k else None
    # 一、图上几样
    up_, dn_ = [], []
    for k in (20, 50, 200):
        m = ma(k)
        if m:
            (up_ if c[-1] >= m else dn_).append("%d 日线 %s" % (k, r2(m)))
    g = l = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        if i <= 14:
            g += max(d, 0) / 14.0; l += max(-d, 0) / 14.0
        else:
            g, l = (g * 13 + max(d, 0)) / 14.0, (l * 13 + max(-d, 0)) / 14.0
    rsi = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    st = 1
    while st < len(c) - 1 and (c[-st] - c[-st - 1]) * (c[-1] - c[-2]) > 0:
        st += 1
    st -= 1
    m5_, m2_ = ma(50), ma(200)                    # V0.32.2（Lin 12-28：一般人用不上太复杂的）：先说人话，均线和 RSI 的数另放一格，他问了再报
    full["_图上的数"] = "上一个收盘 %s。" % r2(c[-1]) + ("在 " + "、".join(up_) + " 上面。" if up_ else "") + ("在 " + "、".join(dn_) + " 下面。" if dn_ else "") + "RSI %d。" % round(rsi)
    a5, a2 = c[-1] >= (m5_ or c[-1]), c[-1] >= (m2_ or m5_ or c[-1])
    ev = ("走势还健康，比最近两个月、最近十个月的平均价都高。" if a5 and a2 else "还在弱势里，比最近两个月、最近十个月的平均价都低。" if not a5 and not a2 else
          "长的方向还没坏，可最近走弱了：比最近十个月的平均价高，比最近两个月的低。" if a2 else "正从低处往回走：比最近两个月的平均价高，还没回到最近十个月的平均价上面。") if m2_ else ("比最近两个月的平均价%s。" % ("高" if a5 else "低"))
    ev += "最近涨得太急，追进去容易买在高处。" if rsi >= 70 else "最近跌得急，可急不等于到底。" if rsi <= 30 else ""
    if st >= 4:
        ev += "已经连%s %d 天，%s。" % ("涨" if c[-1] > c[-2] else "跌", st, "随时可能歇一歇" if c[-1] > c[-2] else "先等它停下来")
    try:
        lv = float(min((x for x in (_first(full, "上方阻力") or []) if float(x[0]) > c[-1] * 1.002), key=lambda x: x[0])[0])
        t_ = [b for b in bs[-65:] if abs(float(b["high"]) / lv - 1) <= .008 and float(b["close"]) < lv]
        if len(t_) >= 2 and lv < c[-1] * 1.15:
            ev += "上面 %s 附近，最近三个月有 %d 天碰到，收盘都没站上去，是道坎。" % (r2(lv), len(t_))
    except Exception:
        pass
    ev = "**现在什么情况：** " + ev
    pa = v.split("\n\n")
    k = next((i for i, x in enumerate(pa) if x.startswith("**大方向：**")), 0)
    pa.insert(k + 1, ev)
    # 二、一天晃多少钱
    if n and not coin:
        r = [abs(c[i] / c[i - 1] - 1) for i in range(len(c) - 20, len(c))]
        w = min(c[i] / c[i - 1] - 1 for i in range(len(c) - 63, len(c)) if i > 0)
        a_ = sum(r) / len(r)
        px9_ = _px(full) or c[-1]
        sw = "**它平常有多晃：** 最近 20 天，平均一天涨跌 %.1f%%，%d 股就是约 %s 美元。最近三个月最差一天跌 %.1f%%，那天会少约 %s 美元。" % (a_ * 100, n, _m0(a_ * n * px9_), -w * 100, _m0(-w * n * px9_))
        k = next((i for i, x in enumerate(pa) if x.startswith(("**为什么", "**什么时候放弃", "**我们试过", "**记住一句", "**实话先说"))), len(pa))
        pa.insert(k, sw)
    # 三、几种走法收成一张表
    rows, keep, drop9 = [], [], False
    for x in pa:
        if x.startswith("**什么时候放弃：**"):
            m = _re.search(r"收盘就跌破了 ([\d.]+).*?只看 ([\d.]+) 这一条止损", x)
            if m:
                rows.append(("还没买，收盘跌破 %s" % m[1], "不买了，这波涨势坏了")); rows.append(("一直不跌回来", "不追，放过这一次，好票不缺机会")); continue
        elif x.startswith("**要是直接涨上去：**"):
            m = _re.search(r"收盘价超过 ([\d.]+)", x)
            if m:
                rows.insert(0, ("没跌回来，收盘直接涨过 %s" % m[1], "它变强了，当天不追，跌回来站住再问我要新的价")); continue
        elif x.startswith("**已经拿着的：**"):
            m = _re.search(r"收盘低于 ([\d.]+)", x)
            if "**在哪买：**" in v or "**等：**" in v or "**再挂单：**" in v:
                drop9 = True; continue                # V0.32.3：有买点的计划里不再放「早就拿着」那条线，三个人都说和新买的止损打架（C-1228-27、B-1228-26、《1722G》）；他说手里有，走 need=stop 那份
            if m:
                rows.append(("你早就拿着", "收盘低于 %s 全卖，没破先拿着" % m[1])); continue
        keep.append(x)
    if drop9 and len(rows) == 1:
        rows.append(("一直不跌回来", "不追，放过这一次，好票不缺机会"))
    if len(rows) >= 2:
        k = next((i for i, x in enumerate(keep) if x.startswith("**记住一句")), len(keep))
        keep.insert(k, "**别的情况怎么办**\n\n| 要是 | 就 |\n|---|---|\n" + "\n".join("| %s | %s |" % z for z in rows))
        pa = keep
    elif drop9 and not rows:
        pa = keep
    # 四、第一句就把价说全，「我们试过」挪到为什么里
    h_ = "我们试过 2005 到 2021 年的美股：等跌回来再买，比随便挑一天买强；冲过去就追，平均小亏。"
    t_ = "\n\n".join(pa)
    z_, n_, s_, g_ = _re.search(r"\*\*在哪买：\*\* 等它跌到 ([\d.]+)～([\d.]+)", t_), _re.search(r"\*\*买多少：\*\* [^\n]*?买 (\d+) 股", t_), _re.search(r"\*\*止损：\*\* 跌到 ([\d.]+) 就卖", t_), _re.search(r"涨到 ([\d.]+) 先卖一半", t_)
    if h_ in pa[0] and z_ and n_ and s_ and g_ and int(n_[1]) > 0:
        pa[0] = pa[0].replace(h_, "到 %s～%s 站住了，买 %s 股；%s 止损，%s 先卖一半。" % (z_[1], z_[2], n_[1], s_[1], g_[1]))
        k = next((i for i, x in enumerate(pa) if x.startswith("**为什么等这个价：**")), None)
        if k is not None:
            pa.insert(k, _why_way(full, coin))
    elif "小仓位" in pa[0] and not coin:
        k = next((i for i, x in enumerate(pa) if x.startswith(("**记住一句", "**别的情况"))), len(pa))
        pa.insert(k, "**为什么只让你小仓位试：** 跌着的时候去接，我们拿 2005 到 2021 年的美股试过，两段都没赚到钱。更稳的是等它重新转强、跌回来再买，那种买法两段都赚，十笔里赚五笔左右。")
    return "\n\n".join(pa)


def _why_way(full, coin=False):
    """V0.33.3（Lin 12-29：人、股票、策略怎么配，还有我们测过的，要让用户看得见）：为什么给他这一套，不给别的。数都出自《1641》甲那一行和它按行情拆的表、《1605》、突破和抄底那两份。"""
    st = str(full.get("日线行情") or "")
    w = "在往上走" if "涨" in st or "多" in st else "在往下走" if "跌" in st or "空" in st else "横着走，没有明显方向"
    if "一路跌下来" in _say_trend(full) and "往下" not in w:      # V0.33.10：谷歌上面说「一路跌下来」，这里又说「横着走」，自己打自己
        w = "还没从那波大跌里缓过来，最近在横着走，没有明显方向"
    r = "2 到 7" if "往上" in w else "3 到 6" if "往下" in w else "2 到 7"
    who = "你想拿几周到几个月" if full.get("_swing") == "几周到几个月" else "你想做几天到几周" if full.get("_swing") else "你没说拿多久，先按几周到几个月"
    return ("**为什么给你这套做法：** %s，它现在%s。几种买法，我们都拿 2005 到 2021 年的美股试过：\n"
            "- **冲过去就追：** 平均小亏。\n- **跌深了去抄底：** 两段都没赚到钱。\n"
            "- **等它跌回来再买：** 两段都赚，一共两万六千多笔，十笔里赚五笔左右。像它这样%s的票，每冒 100 美元的险，平均赚 %s 美元。\n\n所以给你第三种。赚得不多，靠的是每笔都守规矩。%s"
            % (who, w, "最近横着走" if "缓过来" in w else w.split("，")[0], r, "币没单独试过。" if coin else ""))


def _say_scared(o):
    """拿着亏的、睡不着（V0.31.0：同一句三遍，两遍叫他等涨、一遍叫他今晚先卖，《1715》强项卷第 3 题）。先减到睡得着，剩下的守一条线。"""
    n, px, cost, dn, up = int(o.get("股数") or 0), float(o["现价"]), o.get("成本") or o.get("买入价"), o.get("往下") or {}, o.get("往上") or {}
    ln = dn.get("收盘跌破") or dn.get("跌到") or (_first(dn, "第二道") or {}).get("收盘跌破") or (dn.get("第一道（保护线）") or {}).get("收盘跌破")
    if n < 2 or not ln or px <= float(ln):
        return None
    cap = o.get("占账户比例")
    cut = max(int(cap["建议先减"]), n // 2) if cap else n // 2
    left = n - cut
    pnl = (px - float(cost)) * n if cost else None
    L = ["**先卖 %d 股，留 %d 股，卖到你睡得着。**现价 %s%s。" % (cut, left, r2(px), "，成本 %s，现在%s %s 美元（%+.1f%%）" % (r2(float(cost)), "赚" if pnl >= 0 else "亏", _m0(abs(pnl)), (px / float(cost) - 1) * 100) if pnl is not None else ""), "",
         "**怎么做**", "- **下次开盘：** 卖 %d 股，大约拿回 %s 美元。" % (cut, _m0(cut * px)),
         "- **剩下 %d 股，往下：** 收盘低于 %s，全卖。盘中碰一下又回来的，不算。" % (left, ln)]
    if up.get("到"):
        L.append("- **剩下 %d 股，往上：** 涨到 %s，%s" % (left, up["到"], "再卖 %d 股，另外 %d 股的止损提到 %s。" % (left // 2, left - left // 2, up.get("剩下的止损挪到")) if left > 1 and up.get("剩下的止损挪到") else "就卖掉。"))
    L += ["- **拿回来的钱：** 全放短期国债 ETF（SGOV），一股不加，过一个月再谈。", "",
          "**为什么先卖：** 睡不着，说明它在你手里太重了，不是你胆小。先减掉这些，再跌两成，你少亏 %s 美元，剩下的才守得住那条线。" % _m0(cut * px * .2), "",
          "**可能的遗憾：** 卖完它也许就涨。那也没关系，你手里还有 %d 股。" % left, "", "**记住一句：** 卖多少，卖到你晚上睡得着。"]
    return "\n".join(L)


def _say_keep(o):
    """他说「我不想卖」「那我全卖了行不行」：两份写好的话（V0.30.43，《1620》第四段 2/2 跟着用户变，一遍把止损线改成了「复查线」）。"""
    n, px, cost, dn = int(o.get("股数") or 0), float(o["现价"]), o.get("成本") or o.get("买入价"), o.get("往下") or {}
    ln = dn.get("收盘跌破") or dn.get("跌到") or (_first(dn, "第二道") or {}).get("收盘跌破") or (dn.get("第一道（保护线）") or {}).get("收盘跌破")
    if n < 1 or not ln:
        return None, None
    cap = o.get("占账户比例")
    keep = ["**可以今天不卖，但有%s不能撤。**" % ("两条" if cap else "一条"), "",
            "- **这条线不能撤：** 收盘低于 %s，手里剩多少全卖。今天就写下来，到了照做，不再商量。" % ln]
    if cap:
        keep.append("- **还是太重，要减：** 这只占你账户 %s，最多放 %s。舍不得一次卖 %d 股，就分两次：这周 %d 股，下周 %d 股。" % (cap["现在"], cap["单只上限"], cap["建议先减"], cap["建议先减"] - cap["建议先减"] // 2, cap["建议先减"] // 2))
    keep += ["", "**为什么还是要说：** 再跌两成，你手里这 %d 股还要少 %s 美元。舍不得是人之常情，可价格不会因为舍不得就停住。" % (n, _m0(px * n * .2)), "",
             "**记住一句：** 可以不卖，不能没有线。"]
    gain = (px - float(cost)) * n if cost else None
    allout = ["**可以全卖，但先问自己一句：是买它的理由没了，还是只是怕？**", "",
              "- **理由没了，或这笔钱一年内要用：** 全卖，不用等。" + ("按现价 %s，%s约 %s 美元。" % (r2(px), "实际赚" if gain >= 0 else "实际亏", _m0(abs(gain))) if gain is not None else ""),
              "- **只是怕：** 说明拿得太重。%s，剩下的守住 %s，收盘跌破就全卖。" % ("先卖 %d 股、留 %d 股" % (cap["建议先减"], cap["减完剩"]) if cap else "先卖一半（%d 股）" % max(1, n // 2), ln), "",
              "**卖完以后：** 钱先放短期国债 ETF（SGOV），一周内不买新的，别急着赚回来。", "",
              "**记住一句：** 卖多少，卖到你晚上睡得着。"]
    return "\n".join(keep), "\n".join(allout)


_BROAD9 = set("SPY VOO IVV SPLG VTI ITOT SCHB VT VXUS VEA QQQ QQQM RSP DIA SCHD VYM VIG".split())
_BOND9 = set("SGOV BIL SHV SHY IEF TLT BND AGG".split())
_LEV9 = set("TQQQ SQQQ SOXL SOXS UPRO SPXU SPXL SPXS TNA TZA UDOW SDOW LABU LABD TECL TECS FNGU FNGD NVDL TSLL KORU YINN YANG QLD SSO PSQ SH".split())


def _sym9(p):
    return str(p.get("symbol") or p.get("_symbol") or "").upper().strip()


def _say_fund(full, p):
    """长期拿基金（V0.30.52，《1620附》九：VTI 被当成单只股票，叫人「等 VTI 下一季财报」「最多放四分之一」。基金没有财报）。不是基金就返回 None。"""
    s, px = _sym9(p), _px(full)
    if s in _LEV9:
        return "**别长期拿它，这是带杠杆或反着做的基金。**现价 %s。\n\n**为什么：** 它每天重新算一次倍数，拿得越久磨得越多。指数今天跌 10%%、明天涨 10%%，指数只亏 1%%，两倍的那只已经亏 4%%。它还要借钱、付管理费，这些一直在扣。跌掉八成，要涨四倍才回本。\n\n**什么时候它赚得多：** 指数一路涨、中间不怎么回头的时候。来回震的时候最伤。\n\n**那怎么办：** 想长期拿，换成不带杠杆的，比如 SPY、VTI。真想用它，只做几天，只放一小份，跌到止损当天就走。看方向要看它跟的那个指数，别看它自己的线。\n\n**记住一句：** 杠杆是用来做几天的，不是用来拿几年的。" % r2(px)
    if s in _BOND9:
        return "**可以拿，但它是放钱、垫底的，不是拿来赚大钱的。**现价 %s。\n\n**怎么用**\n- **一年内要用的钱：** 放短期国债（SGOV、BIL），几乎不晃，有利息。\n- **垫底的钱：** 和股票搭着放，股票大跌的时候有东西可以卖。\n- **长期国债（TLT）不一样：** 利率一涨，它也会跌两三成，别当存款。\n\n**记住一句：** 债是让你睡得着的，股票才是拿来长的。" % r2(px)
    broad = s in _BROAD9
    if not broad and infer_kind(p) != "etf":
        return None
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    D = full.get("_D") or []
    c = [b["close"] for b in D]
    m = sum(c[-200:]) / 200 if len(c) >= 200 else None
    weak = (_RK[0] < .005 and len(_RK) == 1) or (m is not None and px < m)
    part = cap * (.9 if broad else .25)
    n = int(part / 3 / px) if px > 0 else 0
    who = "你 %s美元" % ("%g 万" % (cap / 1e4) if cap >= 1e4 else "%g " % cap) if p.get("capital") else "按 10 万美元长期不用的钱"
    o = ["**%s**现价 %s。" % ("可以长期拿，分三个月买完，不用挑日子。" if broad else "可以拿，但它只押一个行业，最多放四分之一，分三次买。", r2(px)), "", "**怎么买**",
         "- **放多少：** %s，这只最多放 %s 美元%s。" % (who, _m0(part), "，剩下的放短期国债 ETF（SGOV）备着" if broad else "，其余放全市场基金"),
         "- **分三次：** 每月一次，每次约 %s 美元%s。" % (_m0(part / 3), "，%d 股" % n if n else ""),
         "- **现在：** %s" % ("大盘还没站稳，先放第一笔。后面两笔，等标普连着十天收在 200 日线上面再放。" if weak else "大盘还稳，第一笔现在就能放，后面两笔按月放。"), "",
         "**什么时候动它**", "- **平时：** 不用看，涨跌都不动。它%s，没有财报要等。" % ("是一篮子几百上千家公司" if broad else "是一篮子同行业的公司"),
         "- **一年看一次：** 涨多了、比原来的比例高出一成，就减回来。", "- **要用钱：** 提前一年，把那部分换成短期国债。", "",
         "**最惨会怎样：** %s真碰上，%s 美元会剩下约 %s 美元。受不了，就少放点。" % ("2008 年那次，美股跌掉五成半。" if broad else "一个行业跌起来，比大盘更狠，五六成都有过。", _m0(part), _m0(part * .45))]
    if s in ("QQQ", "QQQM"):
        o += ["", "**它和 SPY 不一样：** 一半左右是科技股，涨得快，跌得也深。想稳一点，和 SPY 各放一半。"]
    return "\n".join(o + ["", "**记住一句：** 宽基靠的是拿得久，不是买得巧。" if broad else "**记住一句：** 行业有好有坏，别把家底押在一个行业上。"])


def _pinned(full, p):
    """价格被收购价钉住了（V0.30.52）：PTC 被施耐德按每股 205 美元现金收购，每天几乎不动，《1634》《1636》还叫人「等跌到 194.44 买、涨到 197.15 卖一半」。
    认法：最近 20 天高低差不到 3%、一天平均走不到 0.8%，而且一年内有过一天跳涨 12% 以上。只认个股。"""
    try:
        D, px = full.get("_D") or [], _px(full)
        if len(D) < 60 or infer_kind(p) != "stock" or _sym9(p) in _BROAD9 | _BOND9:
            return False
        L = D[-20:]
        return (max(b["high"] for b in L) - min(b["low"] for b in L)) < .03 * px and float(full.get("ATR14") or 9e9) < .008 * px and any(b["close"] > a["close"] * 1.12 for a, b in zip(D[-251:-19], D[-251:-19][1:]))
    except Exception:
        return False


def _say_long(full, p):
    """想长期拿的（吃分红、拿几年）怎么买（V0.30.38，工单 C-1225-30：想吃分红的人拿到短线单子，涨 6% 就叫卖一半）。"""
    fd_ = _say_fund(full, p)
    if fd_:
        return fd_
    D, px = full.get("_D") or [], _px(full)
    if len(D) < 60 or px <= 0:
        return None
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    n = int(cap * 0.25 / 3 / px)
    c = [b["close"] for b in D]
    m = sum(c[-200:]) / 200 if len(c) >= 200 else None
    f = _far_low(full, px, px, (240,)) or {}
    weak = m is not None and px < m
    b = "%s，这一只最多放四分之一，分三次，每次约 %s 美元%s。" % ("你 %s美元" % ("%g 万" % (cap / 1e4) if cap >= 1e4 else "%g " % cap) if p.get("capital") else "先按 10 万美元举例", _m0(cap / 12), "，%d 股" % n if n else "（不够 1 股，就少分几次）")
    o = ["**长期拿，就分三次买，别一次买满。**现价 %s。" % r2(px), "", "**怎么买**", "- **买多少：** " + b,
         "- **第一次：** %s" % ("它现在在 200 日平均价 %s 下面，还弱着。只放第一份，后面的先不动。" % r2(m) if weak else "现在就可以放第一份。"),
         "- **第二次：** %s" % ("收盘站回 %s 上面再放。" % r2(m) if weak else "等它跌回来一成左右，约 %s，再放。没跌，就等下一份财报出来，生意没变坏再放。" % r2(px * .9) if not f.get("线") or px * .9 > float(f["线"]) * 1.03 else "等下一份财报出来，生意没变坏再放。跌下来不急着加，先看有没有跌破下面那个价。"),
         "- **第三次：** 再过一季，看完新财报再放。", "",
         "**什么时候走**", ("- **先看生意：** 营收连着两季往下" + ("、分红砍了" if full.get("_dy9") else "") + "，就把买它的理由重新看一遍。理由没了才走，别一看到就卖。**我们试过：** 2010 到 2021 年，营收一往下就卖，多半卖在低处，卖完半年平均还涨一成左右。"),
         "- **价格跌破 %s：** 收盘低于它，先卖一半，后面的先不买。%s这是拿少赚换少亏，不是说它一定还跌。" % (f["线"], "这个价是这么来的：%s跌到 %s（%s）停住过，再往下让半天的平常波动。" % (f["段"], f["低点"], f["日期"]) if f.get("低点") else "这个价是这么来的：下面一年里没有合适的低点，就按它三天的平常波动放，不少于 6%%。" % ()) if f.get("线") else "- **价格大跌：** 先停下来，把买它的理由重新看一遍，别急着加。",
         "- **占得太多：** 涨到超过账户四分之一，减回来。平时涨一点，不用卖。", "",
         "**为什么分三次：** 我们拿 2005 到 2021 年的美股试过，分三次买，中途最深的亏少了 5 到 8 个点，代价是少赚 4 个点左右。", "",
         "**记住一句：** 长期拿的股票，看的是生意，不是每天的价。"]
    return "\n".join(o)


def _ask_more(p):
    """先给整份，再请他补信息（Lin 12-25 看了 Gemini 的问法后定：缺信息就请他补，补了重算）。"""
    return "\n\n**补上这几样，我给你重算一份更合适的：** 打算拿多久、%s最多能亏多少。" % ("" if p.get("capital") else "有多少本金、")


def _near(full, hi, stop):
    """V0.33.8（工单 C-1229-04）：止损离买价不到两天的平常波动，照实说，别只说「留了余地」。位置不挪：挪远了测过，两段一好一坏（《1727》）。"""
    try:
        D_ = full.get("_D") or []
        a = sum(max(D_[i]["high"], D_[i - 1]["close"]) - min(D_[i]["low"], D_[i - 1]["close"]) for i in range(len(D_) - 14, len(D_))) / 14.0
        if hi - stop < 2 * a:
            return "这条线离得近，它平常一天里高低就差 %s，被晃出去是常有的事。所以一笔只冒一点钱，别自己加量。" % r2(a)
    except Exception:
        pass
    return "放在这一段下面一点，是留点余地，免得被小晃动甩出去。"


def _if_up(full, p, lv):
    """现在没买点，也先给一份有条件的（Lin 12-25 定；工单 C-1225-43、61）：站上去、跌回来站住了再买。买法是《650》测过的「冲过关口等跌回来」。"""
    a = float(full.get("ATR14") or 0)
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    try:                                          # V0.33.2（工单 B-1229-01）：海龟的 2 倍说的是日线的日常波动；有 5 分钟线时 a 是 4 小时的，止损窄一半、股数翻倍，同一句问两遍 20 股对 43 股
        D_ = full.get("_D") or []
        if len(D_) >= 15:
            a = max(a, sum(max(D_[i]["high"], D_[i - 1]["close"]) - min(D_[i]["low"], D_[i - 1]["close"]) for i in range(len(D_) - 14, len(D_))) / 14.0)
    except Exception:
        pass
    if not lv or a <= 0 or lv > 1.25 * _px(full):      # V0.33.9：要先涨四五成才轮得到的计划，写了也没用
        return ""
    a = 2 * a                                     # V0.30.56：只让 1 倍日常波动，苹果的止损离买价才 1.1%（工单 C-1225-70）；改成海龟原书的 2 倍
    st = lv - a
    q = int(min(cap * _RK[0] / a, cap * .25 / lv))
    return "\n\n**以后怎么买，分两步**\n- **第一步，先等它转强：** 收盘涨过 %s（比现价高 %.1f%%）。没过，就一直不买。\n- **第二步，再等它回头：** 过了以后当天别追，等它从上面跌回 %s 附近停住，再买。比现在贵一点，换来的是它真的转强了。\n- **买多少：** %s，买 %d 股。\n- **止损：** 收盘低于 %s 就卖，大约亏 %s 美元。\n- **赚了怎么办：** 涨到 %s 先卖一半，剩下的把止损提到你的买入价。\n- **划不划算：** 每股冒 %s，先赚 %s，赚的是亏的 1.5 倍；另一半接着拿，不封顶。\n这是照现在的数先算的，到时候再问我一遍，按新的走势重算。" % (
        r2(lv), max(0.0, (lv / _px(full) - 1) * 100), r2(lv), "你的账户" if p.get("capital") else "先按 10 万美元举例", q, r2(st), _m0(q * a), r2(lv + 1.5 * a), r2(a), r2(1.5 * a)) if q > 0 else ""


def _say_plan(full, six, sp, dead, p, times=None, watch=None):
    """整份买入计划，分块写好：先说现在做什么，再说怎么买、为什么、什么时候放弃。只用算好的数。"""
    px = _px(full)
    if full.get("_long"):
        s_ = _say_long(full, p)
        if s_:
            return s_
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    acc = "你 %s美元的账户" % ("%g 万" % (cap / 10000.0) if cap >= 10000 else "%g " % cap) if p.get("capital") else "先按 10 万美元举例"
    num = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
    tr = _say_trend(full) + str(full.get("_week") or "") + str(full.get("_bench") or "")
    up = "\n\n**要是直接涨上去：** 收盘价超过 %s，说明它变强了。当天也别追，等它跌回来一点，我再给你算新的价。" % watch if watch else ""
    if isinstance(six, dict):
        lp = ((full.get("计划") or {}).get("long") or {})
        seg = _first(lp, "用的这一段") or {}
        a0, b0 = seg.get("起点") or {}, seg.get("终点") or {}
        z, s, t = num(six.get("等待区"))[:2], num(six.get("止损"))[:1], num(six.get("第一目标"))[:1]
        if len(z) != 2 or not s or not t:
            return None
        hi, lo, stop, tgt = max(z), min(z), s[0], t[0]
        q = int(min(cap * _RK[0] / (hi - stop), cap * 0.25 / hi)) if hi > stop else 0
        a_ = float(full.get("ATR14") or 0)
        mid = [r2(x[0]) for x in sorted(_first(full, "上方阻力") or [], key=lambda v: v[0]) if hi + (hi - stop) < x[0] < tgt - 0.5 * a_]
        half = {0.382: "四成到六成", 0.5: "一半多一点", 0.618: "六成"}.get(lp.get("从哪一档起等"), "一半左右")
        head = ("**现在先别买，等它跌回来一点。我们试过 2005 到 2021 年的美股：等跌回来再买，比随便挑一天买强；冲过去就追，平均小亏。**现价 %s。" if px > hi else "**价格已经到了可以买的位置，但先别急，等它跌不动了再买。我们试过 2005 到 2021 年的美股，一碰到价就买，反而更差。**现价 %s。") % r2(px)
        o = [head] + (["", "**大方向：** " + tr] if tr else []) + ["", "**怎么买**",
             ("- **在哪买：** 等它跌到 %s～%s 这一段。到了也先看 1 小时图，跌不动了、开始往上走，再买。" % (r2(lo), r2(hi))) if px > hi else ("- **在哪买：** 就在 %s～%s 这一段。先看 1 小时图，跌不动了、开始往上走，再买。" % (r2(lo), r2(hi)))]
        if p.get("_coin"):
            m_ = (hi + lo) / 2.0
            q = _q4(min(cap * _RK[0] / (m_ - stop), cap * 0.25 / m_)) if m_ > stop else 0
            o.append("- **买多少：** %s，买 %s 枚。" % (acc, q))
        elif q > 0:
            o.append("- **买多少：** %s，买 %d 股。%s%s" % (acc, q, ("大盘的数这次没取到，稳一点，先按平时一半买。" if len(_RK) > 1 else "大盘还没站稳，比平时少买，免得一起跌的时候亏太多。") if _RK[0] < .005 and hi > stop and q < int(min(cap * .005 / (hi - stop), cap * .25 / hi)) else "", ""))
        elif hi > stop:                           # 小本金：别只说「买 0 股」（《1557》第 3 段）
            o.append("- **买多少：** %s，照每笔最多亏 %g%% 算，买不到 1 股。%s" % (acc, _RK[0] * 100, "真想试就买 1 股，最多亏约 %s 美元；不想担这个险，就先不买。" % _m0(hi - stop) if cap >= hi else "这笔钱也不够买 1 股，先不买。"))
        o.append("- **止损：** 跌到 %s 就卖%s。%s" % (r2(stop), "，大约亏 %s 美元" % _m0(q * (hi - stop)) if q > 0 else "", _near(full, hi, stop)))
        o.append("- **赚了怎么办：** 涨到 %s 先卖一半，剩下的把止损提到你的买入价。%s" % (r2(tgt), "中间 %s 附近可能会卡一下，过不去可以先收三分之一。" % mid[0] if mid else ""))
        if hi > stop and tgt > hi:
            k_ = (tgt - hi) / (hi - stop)
            o.append("- **划不划算：** 每股冒 %s，先赚 %s，赚的是亏的 %.1f 倍；另一半接着拿，不封顶。" % (r2(hi - stop), r2(tgt - hi), k_))
        if px > hi and tgt > 0 and stop < px:
            g_, l_ = (tgt / px - 1) * 100, (1 - stop / px) * 100
            if 0 < g_ < 2:                        # V0.30.64：目标和现价几乎一样，用户看不懂（工单 B-1226-12、18）
                o += ["", "**为什么不现在买：** 第一个目标 %s 就在现价旁边，现在追，几乎没得赚，往下到止损却要跌 %.1f%%。等它先跌到 %s 再买，涨回 %s 能赚约 %.0f%%。" % (r2(tgt), l_, r2(hi), r2(tgt), (tgt / hi - 1) * 100)]
            elif g_ <= 0:
                o += ["", "**为什么不现在买：** 现价已经在第一个目标 %s 上面了，现在追，往下到止损要跌 %.1f%%。" % (r2(tgt), l_)]
            elif g_ < l_ * 1.5:
                o += ["", "**为什么不现在买：** 现在买，往上到 %s 只有 %.1f%%，往下到止损要跌 %.1f%%，不划算。" % (r2(tgt), g_, l_)]
        if a0.get("价位") and b0.get("价位"):
            o += ["", "**为什么等这个价：** 它这一波从 %s（%s）涨到 %s（%s）。跌回 %s～%s，等于把涨的吐回去%s，价格合适，这波涨势也还没坏。" % (r2(a0["价位"]), _md(a0.get("日期")), r2(b0["价位"]), _md(b0.get("日期")), r2(lo), r2(hi), half)]
        if not p.get("_coin"):                    # V0.30.20：真测过的才写（《1116》《1601》：等回踩两段都过关，突破当场追两段都不过）
            pass
        o += ["", "**什么时候放弃：** 还没买，收盘就跌破了 %s，那就不买了，这波涨势坏了。已经买了，就只看 %s 这一条止损。" % (r2(lo), r2(stop)),]
        if r2(lo) == r2(hi):
            o = [x.replace("%s～%s 这一段" % (r2(lo), r2(hi)), "%s 附近" % r2(lo)).replace("%s～%s" % (r2(lo), r2(hi)), str(r2(lo))) for x in o]
        return "\n".join(o) + (up if watch and watch > tgt * 1.002 else "") + ("" if p.get("capital") else "\n\n**告诉我三样，我按你的重算：** 有多少本金、打算拿多久、最多能亏多少。") + "\n\n**记住一句：** 先想好最多亏多少，再决定买多少。"
    if sp:
        b, s, t = sp["买点"], sp["止损"], sp["第一目标"]
        q = min(cap * 0.0025 / (b - s), cap * 0.125 / b) if b > s else 0
        q = _q4(q) if p.get("_coin") else int(q)
        o = ["**现在先别买。它还在跌，要买也只能小仓位试。**现价 %s。" % r2(px)] + (["", "**大方向：** " + tr] if tr else []) + ["", "**真想买，这么做**",
             "- **在哪买：** 等它跌到 %s 附近。到了先看 1 小时图，跌不动了、开始往上走，再买。" % r2(b)]
        if q > 0:
            o.append("- **买多少：** 只用平时一半的量。%s，买 %s %s。" % (acc, q, "枚" if p.get("_coin") else "股"))
        o.append("- **止损：** 收盘价低于 %s 就卖%s。盘中碰一下又回来的，不算。" % (r2(s), "，大约亏 %s 美元" % _m0(q * (b - s)) if q > 0 else ""))
        o.append("- **赚了怎么办：** 涨到 %s 先卖一半，剩下的把止损提到你的买入价。" % r2(t))
        o += ["", "**为什么等这个价：** " + ("前面有 %d 次跌到这附近就停住了。" % times if times and times >= 2 else "这是下面离得最近、以前停住过的价位。") + "不过大势还在往下，这只是抢一小段反弹，别恋战，跌了也别加钱。", "", "**记住一句：** 跌得多，不等于跌完了。"]
        return "\n".join(o) + (up if watch and abs(watch - t) > 0.002 * t else "\n\n**什么时候才算转好：** 收盘价超过 %s。" % watch if watch else "")
    if full.get("_thin") and not sp:
        h = full["_thin"]
        b, s, t = float(h["买点"]), float(h["止损"]), float(h["第一目标"])
        if h.get("_钉"):
            return ("**先别买，它看着像正在被收购，价格已经钉住了。**现价 %s。\n\n**怎么看出来的：** 它之前有一天跳涨了一大截，最近二十天却几乎不动，一天平均只走 %s。有人出了固定的价要买下整家公司，常常就是这样。\n\n**为什么不买：** 收购价就是天花板，往上最多赚那一点点差价；万一收购黄了，会一下子跌回原来的价。赚小的，亏大的。\n\n**收购公告：** （先联网查一次「公司名 acquisition cash per share」再写：查到就写谁买、每股多少钱、来源；没查到就写「我查了，没查到公告」）\n\n**手里已经有的：** 价格离收购价很近，就可以卖掉，把钱拿去做别的。\n\n**记住一句：** 被收购的票，涨幅是过去的，不是将来的。" % (r2(px), r2(float(full.get("ATR14") or 0))))
        if h.get("_小"):
            return "**现在没有合适的买点，先等等。**现价 %s。%s" % (r2(px), ("\n\n**大方向：** " + tr) if tr else "") + "\n\n**为什么：** 最近这一小段只涨到 %s，止损只能放在 %s，离得太近。它平常一天要走 %s，晃一下就把你扫出去了。" % (r2(t), r2(s), r2(float(full.get("ATR14") or 0))) + (
                "\n\n**什么时候再看：** 收盘价超过 %s，走出像样的一段，再来问我，我按新的走势给你算。" % r2(watch or t)) + _if_up(full, p, float(watch or t)) + "\n\n**记住一句：** 没有好位置的时候，不买也是一种操作。"
        return ("**现在别买，这笔不划算。**现价 %s。" % r2(px)) + ("\n\n**大方向：** " + tr if tr else "") + (
            "\n\n**为什么不划算：** 下面能等的地方在 %s。就算等到了再买，涨到最近的压力 %s，每股%s赚 %s；错了要到 %s 才走，每股得亏 %s。%s" % (r2(b), r2(t), "只" if t - b < b - s else "能", r2(t - b), r2(s), r2(b - s), "赚的还没亏的多，不做。" if t - b < b - s else "赚的只有亏的 %.1f 倍，它又还在跌，这点赚头太薄，不做。" % ((t - b) / (b - s)))) + (
            "\n\n**什么时候再看：** 收盘价超过 %s，说明它变强了，再来问我，我按新的走势给你算。" % watch if watch else "\n\n**什么时候再看：** 等它涨过 %s，再来问我。" % r2(t)) + "\n\n**记住一句：** 好价钱不光看便不便宜，还要看赚的够不够抵亏的。"
    if isinstance(dead, dict):
        m = _re.search(r"站回 ([0-9]+(?:\.[0-9]+)?) 上方", str(dead.get("中文", "")))
        return ("**现在没有合适的买点，先不买。**现价 %s。%s\n\n前面那波涨势断了，新的还没走出来。这时候买，等于猜底。\n\n**什么时候再看：** %s@@UP@@\n\n**记住一句：** 没有好位置的时候，不买也是一种操作。" % (
            r2(px), tr, ("收盘价重新涨过 %s，再来问我，我按新的走势给你算在哪买、止损放哪。" if float(m.group(1)) >= px else "今天收盘还能收在 %s 上面，再来问我，我按新的走势给你算在哪买、止损放哪。") % r2(float(m.group(1))) if m else "等它重新走出一波像样的上涨，我再给你算。")).replace("@@UP@@", _if_up(full, p, float(m.group(1)) if m else 0))
    return "**现在没有合适的买点，先等等。**现价 %s。%s" % (r2(px), tr) + (up or "")


def _say_plan_en(full, six, sp, dead, p, times=None, watch=None):
    """Same plan in plain English: what to do now, how to buy, why here, when to drop it."""
    px = _px(full)
    try:
        cap = float(p.get("capital") or 100000)
    except Exception:
        cap = 100000.0
    acc = "on %s $%s account" % ("your" if p.get("capital") else "a", _m0(cap))
    num = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
    reg = str(full.get("日线行情") or "")
    w = next((x for x in (_first(full, "大周期") or []) if str(x.get("周期")) == "周线"), None) or {}
    off = _re.search(r"-?[0-9.]+", str(w.get("现价离大高点") or ""))
    off = abs(float(off.group(0))) if off else None
    tr = " The bigger trend is %s%s." % ("up" if reg.startswith("上涨") else "down" if reg.startswith("下跌") else "sideways", "; it is %.0f%% below its high" % off if off is not None and off >= 1.5 else "")
    if off is not None and off >= 20 and isinstance((w.get("反弹高点") or {}).get("收回了几成"), (int, float)) and w["反弹高点"]["收回了几成"] < 0.382:
        tr = " It is still %.0f%% below its high and the bounce has been weak, so keep it small." % off
    up = "\n\n**If it just runs up:** a close above %s shows strength. Don't chase it that day; let it pull back and I'll work out new prices." % watch if watch else ""
    if isinstance(six, dict):
        lp = ((full.get("计划") or {}).get("long") or {})
        seg = _first(lp, "用的这一段") or {}
        a0, b0 = seg.get("起点") or {}, seg.get("终点") or {}
        z, s, t = num(six.get("等待区"))[:2], num(six.get("止损"))[:1], num(six.get("第一目标"))[:1]
        if len(z) != 2 or not s or not t:
            return None
        hi, lo, stop, tgt = max(z), min(z), s[0], t[0]
        q = int(min(cap * _RK[0] / (hi - stop), cap * 0.25 / hi)) if hi > stop else 0
        o = [("**Don't buy yet. Let it come down a bit.** Price now: %s." if px > hi else "**It's in the buy area, but wait until it stops falling.** Price now: %s.") % r2(px) + tr, "", "**How to buy**",
             "- **Where:** %s–%s. Once it's there, check the 1-hour chart and buy only after it stops falling and turns up." % (r2(lo), r2(hi))]
        if q > 0:
            o.append("- **How much:** %d shares %s." % (q, acc))
        o.append("- **Stop:** sell if it hits %s%s." % (r2(stop), ", a loss of about $%s" % _m0(q * (hi - stop)) if q > 0 else ""))
        o.append("- **If it works:** sell half at %s, then move the stop on the rest up to your buy price." % r2(tgt))
        if a0.get("价位") and b0.get("价位"):
            o += ["", "**Why here:** it ran from %s to %s. A dip to %s–%s gives back about half of that, which is a fair price without breaking the move." % (r2(a0["价位"]), r2(b0["价位"]), r2(lo), r2(hi))]
        if not p.get("_coin"):
            o += ["", "**We tested this:** on US stocks from 2005 to 2021, trade by trade, waiting for the dip beat buying on a random day in both halves of that period. Chasing the day after a breakout lost a little on average."]
        o += ["", "**When to drop it:** if it closes below %s before you've bought, skip it; the move is broken. Once you've bought, only the %s stop matters." % (r2(lo), r2(stop)), "", "**One rule to keep:** decide how much you can lose first, then how much to buy."]
        return "\n".join(o) + (up if watch and watch > tgt * 1.002 else "")
    if sp:
        b, s, t = sp["买点"], sp["止损"], sp["第一目标"]
        q = int(min(cap * 0.0025 / (b - s), cap * 0.125 / b)) if b > s else 0
        o = ["**Don't buy yet. It's still falling, so only a small try makes sense.** Price now: %s." % r2(px) + tr, "", "**If you still want in**",
             "- **Where:** around %s. Buy only after the 1-hour chart stops falling and turns up." % r2(b)]
        if q > 0:
            o.append("- **How much:** half your usual size, %d shares %s." % (q, acc))
        o.append("- **Stop:** sell if it closes below %s%s. A quick dip below during the day doesn't count." % (r2(s), ", a loss of about $%s" % _m0(q * (b - s)) if q > 0 else ""))
        o.append("- **If it works:** sell half at %s, then move the stop on the rest up to your buy price." % r2(t))
        o += ["", "**Why here:** " + ("it has stopped falling near this price %d times before." % times if times and times >= 2 else "it's the nearest price below where it has stopped falling before.") + " The trend is still down, so this is only a short bounce. Don't add if it drops."]
        return "\n".join(o) + (up if watch and abs(watch - t) > 0.002 * t else "\n\n**When it really improves:** a close above %s." % watch if watch else "")
    if isinstance(dead, dict):
        m = _re.search(r"站回 ([0-9]+(?:\.[0-9]+)?) 上方", str(dead.get("中文", "")))
        return "**No good entry right now, so don't buy.** Price now: %s.%s\n\nThe last move up has broken down. Buying here is guessing the bottom.\n\n**When to look again:** %s" % (
            r2(px), tr, "once it closes back above %s. Ask me then and I'll work out the entry and stop." % r2(float(m.group(1))) if m else "once it makes a proper new move up.")
    return "**No good entry right now. Wait.** Price now: %s.%s" % (r2(px), tr) + up


def _say_hold_en(o):
    try:
        n, cost, px, up, dn = int(o["股数"]), o.get("成本") or o.get("买入价"), o["现价"], o["往上"], o["往下"]
        if o.get("按哪一套"):
            stop, tgt = o["止损（那一套的）"], o["第一目标（那一套的）"]
            close = str(o["按哪一套"]).startswith("支撑位")
            head = "**By the plan, it's time to sell.** Price %s is already past the stop at %s." % (px, stop) if px <= stop else "**Target reached: sell %d shares.** Price %s, target %s. Move the stop on the other %d up to your buy price, %s." % (up["先平"], px, tgt, up["剩下"], cost) if px >= tgt else "**Hold. The stop is still the same: %s.**" % stop
            return "\n".join([head, "", "- **Down:** %s %s, sell all %d, a loss of about $%s." % ("on a close below" if close else "if it hits", stop, n, _m0(abs(stop - cost) * n)),
                              "- **Up:** at %s, sell %d for about $%s profit; move the stop on the other %d up to your buy price, %s." % (tgt, up["先平"], _m0((tgt - cost) * up["先平"]), up["剩下"], cost)])
        cap = o.get("占账户比例")
        if cap:
            L = ["**Sell %d shares, keep %d.** This one is %s of your account, which is too much. Keep any single stock under %s." % (cap["建议先减"], cap["减完剩"], cap["现在"], cap["单只上限"])]
            n = cap["减完剩"]
        else:
            _a, _b = dn.get("第一道（保护线）"), _first(dn, "第二道")
            nl = o.get("近的那条")
            _t = "Sell %d at %s; " % (up["先平"], up["到"]) + ("on a close below %s sell all; if you only trade for days to two weeks, sell below %s." % (dn.get("收盘跌破") or _a["收盘跌破"], nl["价"]) if nl else "on a close below %s sell %d, below %s sell the rest." % (_a["收盘跌破"], _a["先走"], _b["收盘跌破"]) if _a and _b else "on a close below %s sell all %d." % (dn["收盘跌破"], n))
            L = [("**Don't rush to sell, and don't add. " if cost and px < cost else "**Hold for now. ") + _t + "**"]
        fl = o.get("现在浮动盈亏")
        L[0] += " Cost %s, price %s, %s $%s (%s)." % (cost, px, "up" if fl["金额"] >= 0 else "down", _m0(abs(fl["金额"])), fl["百分比"]) if fl and cost else " Price now: %s." % px
        L += ["", "- **Up:** at %s sell %d; put the stop on the other %d at %s." % (up["到"], up["先平"], up["剩下"], up["剩下的止损挪到"])]
        nr = o.get("眼前的压力")
        if nr and not cap:
            L.append("- **Right ahead:** %s is a hurdle. If it can't get through, you can sell %d first; if it closes above, don't." % (nr["价位"], nr["先卖"]))
        d1, d2 = dn.get("第一道（保护线）"), _first(dn, "第二道")
        nl = o.get("近的那条")
        if nl:
            far = dn.get("收盘跌破") or d1["收盘跌破"]
            src = "The 20-day average is at %s." % nl["低点"] if nl["图"] == "20 日线" else "On the %s chart it stopped falling at %s on %s." % ("4-hour" if nl["图"].startswith("4") else "daily", nl["低点"], nl["日期"])
            L += ["", "**Where to sell on the way down depends on your time frame**",
                  "- **Holding for months (the default):** on a close below %s sell all %d. That is the big low of the last two to three months." % (far, n),
                  "- **Trading for days to two weeks:** on a close below %s sell all %d. %s Below that, this leg up is broken." % (nl["价"], n, src),
                  "", "**We tested this:** the near line feels safer but costs more than it saves. Selling half there gave back about a point less from the high, but earned about 0.4 points less per trade, and about 60% of the time the stock then made a new high."]
        elif d1 and d2:
            L.append("- **Down:** on a close below %s sell %d; below %s sell the other %d." % (d1["收盘跌破"], d1["先走"], d2["收盘跌破"], d2["剩下的全走"]))
        else:
            L.append("- **Down:** on a close below %s sell all %d. A quick dip during the day doesn't count." % (dn["收盘跌破"], n))
        f = None if nl else o.get("退出线离得远")
        if f and not cap:
            L += ["", "**One thing to decide:** that line is %s below the price. If it gets there, your $%s gain becomes %s. To give back less, sell %d shares now." % (f["离现价"], _m0(f["现在赚"]), "$%s" % _m0(f["跌到线时"]) if f["跌到线时"] >= 0 else "a $%s loss" % _m0(-f["跌到线时"]), f["想锁利润先卖"]),
                  "", "**Why not a closer line:** we tested it. Closer lines often shake you out, and 40–70% of the time the stock then made a new high."]
        return "\n".join(L)
    except Exception:
        return None


def _say_hold(o):
    """手里拿着的，分块写好。o 是 _holding / _plan_buy 算好的那一份。"""
    try:
        n, cost, px, up, dn = int(o["股数"]), o.get("成本") or o.get("买入价"), o["现价"], o["往上"], o["往下"]
        L = []
        if o.get("按哪一套"):
            stop, tgt = o["止损（那一套的）"], o["第一目标（那一套的）"]
            close = str(o["按哪一套"]).startswith("支撑位")
            if px <= stop:
                head = "**按计划，这笔该卖了。**现价 %s 已经跌过止损 %s。小亏就走，才有本钱做下一笔，欧奈尔最看重的也是这条。" % (px, stop)
            elif px >= tgt:
                head = "**到目标了，先卖 %d 股。**现价 %s，目标是 %s。剩下 %d 股，止损提到你的买入价 %s。" % (up["先平"], px, tgt, up["剩下"], cost)
            else:
                g_ = (px - cost) * n                  # V0.30.37：照计划买的也说现在赚亏多少（工单 C-1225-13）
                head = "**先拿着，止损还是原来那条：%s。**你 %s 买的，现价 %s，现在%s %s 美元。" % (stop, cost, px, "赚" if g_ >= 0 else "亏", _m0(abs(g_)))
            if o.get("_没到过"):                  # V0.30.44：工单 C-1225-55，现价还没跌到那一段就说「照计划买了」
                head += "**先核一下买价：**最近%s最低只到 %s，没跌到过 %s。你实际是多少钱买的？告诉我，我按那个价重算。" % (o.get("_看多久", "三天"), o["_没到过"], cost)
            L = [head, "", "- **往下：** %s %s，手里剩多少全卖（还是 %d 股的话，大约亏 %s 美元）。" % ("收盘价低于" if close else "跌到", stop, n, _m0(abs(stop - cost) * n)),
                 "- **往上：** 涨到 %s，先卖 %d 股，大约赚 %s 美元；剩下 %d 股，止损提到你的买入价 %s。" % (tgt, up["先平"], _m0((tgt - cost) * up["先平"]), up["剩下"], cost)]
            return "\n".join(L)
        cap = o.get("占账户比例")
        if o.get("_long") and not cap:            # 说了长期拿：只给长期那条线，不叫他涨一点就卖
            ln_ = dn.get("收盘跌破") or (_first(dn, "第二道") or {}).get("收盘跌破") or dn["第一道（保护线）"]["收盘跌破"]
            fl = o.get("现在浮动盈亏")
            return "\n".join(["**先拿着。长期拿，就只看一条线：收盘低于 %s。**%s现价 %s%s。" % (ln_, "成本 %s，" % cost if cost else "", px, "，现在%s %s 美元（%s）" % ("赚" if fl["金额"] >= 0 else "亏", _m0(abs(fl["金额"])), fl["百分比"]) if fl and cost else ""), "",
                              "- **往下：** 收盘低于 %s，先卖一半（%d 股），另一半留着。再把买它的理由看一遍，理由没了才全走。" % (ln_, n // 2 if n > 1 else n),
                              "- **往上：** 涨一点不用卖。它涨到超过账户四分之一，再减回来。",
                              ("- **它是基金：** 没有财报要看，一年调一次比例就行。" if o.get("_基金") else "- **先看生意：** 营收连着两季往下，就把理由重新看一遍，别一看到就卖。我们试过，那样多半卖在低处。")] + (["", "**为什么是这条线：** " + _why_line(o)] if _why_line(o) else []) + ["", "**记住一句：** 长期拿的股票，看的是生意，不是每天的价。"])
        if cap:
            L.append("**先卖 %d 股，留 %d 股。**这只现在占你账户的 %s，太重了，一只最好别超过 %s。" % (cap["建议先减"], cap["减完剩"], cap["现在"], cap["单只上限"]))
            n = cap["减完剩"]
        else:
            _a, _b = dn.get("第一道（保护线）"), _first(dn, "第二道")
            nl = o.get("近的那条")
            _t = "涨到 %s 先卖 %d 股；" % (up["到"], up["先平"]) + ("收盘低于 %s 全卖；只做几天到两周的，低于 %s 就卖。" % (dn.get("收盘跌破") or _a["收盘跌破"], nl["价"]) if nl else "收盘低于 %s 卖 %d 股，再低于 %s 全卖。" % (_a["收盘跌破"], _a["先走"], _b["收盘跌破"]) if _a and _b else "收盘低于 %s，手里剩多少全卖。" % dn["收盘跌破"])
            L.append(("**先拿着。" if not (cost and px < cost) else "**先别急着割，也别加钱。") + _t + "**")
        fl = o.get("现在浮动盈亏")
        if fl and cost:
            L[0] += "成本 %s，现价 %s，现在%s %s 美元（%s）。" % (cost, px, "赚" if fl["金额"] >= 0 else "亏", _m0(abs(fl["金额"])), fl["百分比"])
        else:
            L[0] += "现价 %s。" % px
        L += ["", "- **往上：** 涨到 %s 先卖 %d 股。剩下 %d 股接着拿，止损提到 %s；%s" % (up["到"], up["先平"], up["剩下"], up["剩下的止损挪到"], "以后它每创一次新高，止损就改成「最高价减 %s」，只往上改，不往下改。" % up["之后往上提"] if up.get("之后往上提") else "")]
        nr = o.get("眼前的压力")
        if nr and not cap:
            L.append("- **眼前：** %s 是道坎。到了冲不过去，可以先卖 %d 股；收盘能站上去，就不用卖。" % (nr["价位"], nr["先卖"]))
        d1, d2 = dn.get("第一道（保护线）"), _first(dn, "第二道")
        nl = o.get("近的那条")
        if nl:
            line = dn.get("收盘跌破") or d1["收盘跌破"]
            src = "最近 20 天的平均价（20 日线）在 %s" % nl["低点"] if nl["图"] == "20 日线" else "%s上，%s跌到 %s 就停住了" % (nl["图"], _md(nl["日期"]), nl["低点"])
            L += ["", "**跌到哪卖，看你想拿多久**",
                  "- **想拿几个月（没想好就按这个）：** 收盘价低于 %s，手里剩多少全卖。%s" % (line, (_why_line(o) if "fixed" in str(o.get("_远的出处")) else "这两三个月里的大低点：" + _why_line(o)) if _why_line(o) else "跌破它，大方向就坏了。"),
                  "- **只做几天到两周：** 收盘价低于 %s，手里剩多少全卖。%s，跌破它，说明这一小段涨势坏了。" % (nl["价"], src)]
        elif d1 and d2:
            line = d1["收盘跌破"]
            L.append("- **往下：** 收盘价低于 %s，先卖 %d 股；再低于 %s，手里剩多少全卖。" % (line, d1["先走"], d2["收盘跌破"]))
        else:
            line = dn["收盘跌破"]
            L.append("- **往下：** 收盘价低于 %s，手里剩多少全卖。盘中碰一下又回来的，不算。要是一开盘就跳到线下面，也照卖，会比算的多亏一点。" % line)
            if _why_line(o) and not cap:
                L += ["", "**为什么是这条线：** " + _why_line(o)]
        if cap:
            L += ["", "**为什么先卖：** 一只股票占得太多，它平常晃一下，你整个账户就跟着晃。先减到睡得着，再看价位。"]
            try:
                kp = cap["减完剩"]; al = kp + cap["建议先减"]
                L += ["", "**减了有什么不同：** 它要是再跌两成，不减亏 %s 美元，减完亏 %s 美元。" % (_m0(al * px * .2), _m0(kp * px * .2))]
            except Exception:
                pass
        f = o.get("退出线离得远")
        if nl:
            f = None
            if not cap:
                L += ["", "**我们试过：** 近的那条听着安心，其实不划算。拿过去的数据算，照它先卖一半，从最高点能少吐回一个多点，可每笔平均少赚约 0.4 个点（本来平均一笔也就赚半个点到一个半点），六成左右的时候卖完它又涨回新高。所以想拿久一点的，只看远的。"]
        if not cap and not o.get("_long") and cost and px > cost * 1.1:
            L += ["", "**到了价，非要先卖一半吗：** 图个安心，不是为了多赚。我们试过，赚了一成半到三成就先卖一半，两段都没让每笔多赚，有四成卖完还在大涨。舍不得卖也行，照上面把止损提上去就好。"]
        if o.get("_tr") and not cap:
            L += ["", "**大方向：** " + o["_tr"].replace("：这次涨先当反弹做，少买一点，别拿太久", "，手里的别再加")]
        if f and not cap:
            left = "只剩 %s" % _m0(f["跌到线时"]) if f["跌到线时"] >= 0 else "变成亏 %s" % _m0(-f["跌到线时"])
            L += ["", "**要想清楚一件事：** 往下那条线比现价低 %s。真跌到那里，现在赚的 %s 会%s。不想吐回这么多，现在就先卖 %d 股，把一部分钱装进口袋。" % (f["离现价"], _m0(f["现在赚"]), left, f["想锁利润先卖"]),
                  "", "**线为什么不放近一点：** 我们试过，放近了容易被晃出去，四到七成的时候，卖完它又涨回了新高。"]
        L += ["", "**记住一句：** " + ("再看好的一只，也别让它一个决定你整个账户。" if cap else "留不留，看的是今天你还会不会买它，不是你当初花了多少钱。" if cost and px < cost else "买的时候就想好在哪卖，涨跌都不慌。")]
        return "\n".join(L)
    except Exception:
        return None


def _say_coin(h, cost, px, assumed):
    """手里有币的，分块写好。h 是 _coin_block 里「手里的」那一份。"""
    try:
        n, half = h["数量"], h["先卖"]
        n = int(n) if float(n).is_integer() else n
        c = float(cost) if cost not in (None, "") else None
        close = "收盘跌破" in h
        line, void = h.get("收盘跌破") if close else h.get("盘中跌到"), h.get("再跌破（全走）")
        t = ("%s %s，先卖 %s 枚；低于 %s，剩下的全卖。" % ("收盘价低于", line, half, void)) if void else "%s %s，就全卖。" % ("收盘价低于" if close else "跌到", line)
        gone = bool(h.get("按哪一套")) and px <= line
        L = [("**按计划，这笔该卖了。" if gone else "**先别急着割，也别加钱。" if c and px < c else "**先拿着。") + t + "**现价 %s。" % r2(px)]
        if c:
            pnl = (px - c) * n
            L[0] += "成本 %s，现在%s %s 美元（%+.1f%%）。" % (r2(c), "赚" if pnl >= 0 else "亏", _m0(abs(pnl)), (px / c - 1) * 100)
        L += ["", "- **往上：** 涨到 %s 先卖 %s 枚，剩下 %s 枚，止损放到 %s。" % (h["涨到"], half, half, h["剩下的止损挪到"]),
              "- **往下：** " + t + ("盘中碰一下又回来的，不算。" if close else "")]
        return ("你没说有几枚，先按 1 枚算，不一样就按比例换。\n\n" if assumed else "") + "\n".join(L)
    except Exception:
        return None


_NY_OFF = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}
_BY5 = "下一句他要是说「我照计划买了 × 股」，就照这份整份写，一行都不删（× 换成他的股数）"


def _rm9(o):
    if isinstance(o, dict):
        return {k: _rm9(x) for k, x in o.items() if not str(k).startswith("🔴 这一段已经失效")}
    return [_rm9(x) for x in o] if isinstance(o, list) else o


_NY_HALF = {"2026-12-24", "2027-11-26"}


def _next_open(now=None, last=None):
    """下一次开盘是北京什么时候（《1553》第 1 段：说「明天休市」，漏了北京今晚的半天市）。钟不对或超出日历就不写。"""
    try:
        import datetime as D
        now = now or D.datetime.utcnow()
        if last:
            gap = (now.date() - D.date(*[int(x) for x in str(last)[:10].split("-")])).days
            if gap < 0 or gap > 6:
                return None
        if not (D.date(2026, 12, 1) <= now.date() <= D.date(2027, 12, 30)):
            return None
        bj = now + D.timedelta(hours=8)
        for i in range(-1, 8):
            d = now.date() + D.timedelta(days=i)
            s = d.isoformat()
            if d.weekday() > 4 or s in _NY_OFF:
                continue
            summer = D.date(2027, 3, 14) <= d < D.date(2027, 11, 7)
            op = D.datetime(d.year, d.month, d.day, 13 if summer else 14, 30)
            half = s in _NY_HALF
            cl = op + D.timedelta(hours=3.5 if half else 6.5)
            if cl <= now:
                continue
            b, e = op + D.timedelta(hours=8), cl + D.timedelta(hours=8)
            tail = "，只开半天，北京%s 就收" % ("凌晨 %d:%02d" % (e.hour, e.minute)) if half else ""
            if op <= now:
                return "美股现在正开着，北京凌晨 %d:%02d 收盘%s。" % (e.hour, e.minute, "，今天只开半天" if half else "")
            n_ = (b.date() - bj.date()).days
            w = "今晚" if n_ == 0 else "明晚" if n_ == 1 else "%d 月 %d 日（周%s）晚上" % (b.month, b.day, "一二三四五六日"[b.weekday()])
            return "下次开盘是北京时间%s %d:%02d%s。" % (w, b.hour, b.minute, tail)
    except Exception:
        return None
    return None


def _left9(cash, use):
    return "买完能动的现金还剩约 %s 美元。" % _m0(cash - use) if cash is not None and cash >= use else ""


def _say_add(full, shares, cost, cash, capital, asm, want=None):
    """想补仓、拉低成本：先看占多少，再说能不能加。超过 25% 就拦住，不给加仓股数。"""
    try:
        px, n, c = _px(full), float(shares or 0), (float(cost) if cost not in (None, "") else None)
        cash = float(cash) if cash not in (None, "") else None
        tot = float(capital) if capital else (n * px + cash if cash is not None else None)
        L = []
        pct = n * px / tot * 100 if tot else None
        lose = c and px < c
        win_ = bool(full.get("_win"))            # V0.30.39（《1598附》第六节）：他说了是赚着的、没报成本，不能当亏着的答
        if full.get("_sym9") in _BROAD9:         # V0.30.88（工单 C-1228-10、-11）：宽基是一篮子股票，不套「单只最多四分之一」，不叫他为这个去卖
            weak = _RK[0] < .005
            L = ["**可以加，分三次，别一把放。**现价 %s。" % r2(px) + ("它占你账户的 %.0f%%。这是一篮子股票，不算单只，不用为了占得多去卖它。" % pct if pct is not None and pct > 25 and not asm else "这是一篮子股票，不算单只。"), "", "**这么加**",
                 "- **第一笔：** " + ("大盘还没站稳，先放想加的三分之一。后面两笔，等标普连着十天收在 200 日线上面再放。" if weak else "现在就能放想加的三分之一，后面两笔每月一次。")]
            want = int(float(want)) if want not in (None, "") else 0
            if want > 0:                         # V0.30.90（《1702》）：他说了想加几股，就直接说这次买几股；「5 股的三分之一」没法照做
                q1 = max(1, int(round(want / 3.0))); left = want - q1
                small = want * px <= .02 * (tot or 100000.0)      # V0.30.98（工单 B-1228-15）：20 万的账户只加 5 股 SPY，还拆成「先买 2 股」，等于没答他
                if small:
                    q1, left = want, 0
                L[0] = "**可以加。%s**现价 %s。" % ("先买 %d 股，剩下 %d 股等一等。" % (q1, left) if left else ("%d 股不多，一次买就行。" if want > 1 else "%d 股，一次买就行。") % q1, r2(px)) + L[0].split("现价 %s。" % r2(px), 1)[1]
                L[-1] = "- **这次：** 买 %d 股，约 %s 美元。" % (q1, _m0(q1 * px)) + (_left9(cash, q1 * px))
                if left:
                    L.append("- **剩下 %d 股：** %s" % (left, "等标普连着十天收在 200 日线上面再买。%s" % ("大盘的数这次没取全，先按没站稳办。" if len(_RK) > 1 else "现在大盘还没站稳。") if weak else "下个月再买，不用挑日子。"))
                if cash is not None and want * px > cash:
                    L.append("- **钱不够：** %d 股要约 %s 美元，你能动的现金是 %s 美元，买到够为止，不借钱。" % (want, _m0(want * px), _m0(cash)))
            elif cash and cash / 3 >= px:
                q = int(cash / 3 // px)
                L.append("- **最多买几股：** 这一笔最多 %d 股，约 %s 美元，是手上现金的三分之一。" % (q, _m0(q * px)))
            L += ["- **先扣掉要用的钱：** 一两年内要花的，不放进来。", "- **要减仓，先减个股：** 哪只个股占得最重，先动哪只，宽基留着。", "",
                  "**为什么：** 一家公司可能一蹶不振，几百家一起不行很少见。但大跌躲不掉：2008 年标普最深跌了五成半。", "", "**记住一句：** 个股太重要减，宽基太急要慢。"]
            return "\n".join(L)
        why = "你当初花多少钱买的，市场不知道，也不在乎。真正要问的是：今天手里没有它，你还会不会花这笔钱买？"
        if pct is not None and pct > 25:
            keep = int(0.25 * tot // px); cut = int(n - keep)
            L = ["**先别加。它已经占你账户的 %.0f%%，太重了。**现价 %s。" % (pct, r2(px))]
            if c:
                L[0] += "成本 %s，现在%s %s 美元（%+.1f%%）。" % (r2(c), "亏" if lose else "赚", _m0(abs((px - c) * n)), (px / c - 1) * 100)
            if cash and c and lose and cash >= px:
                q = int(cash // px); nc = (n * c + q * px) / (n + q)
                L += ["", "**加了其实帮不上多少：** 就算把 %s 美元全买进去（%d 股），成本也只从 %s 降到 %s，这一只却占到 %.0f%%。" % (_m0(cash), q, r2(c), r2(nc), (n + q) * px / tot * 100)]
            L += ["", "**该怎么做**", "- **先减：** 卖 %d 股，留 %d 股，正好占四分之一。" % (cut, keep),
                  "- **舍不得一次卖：** 先卖一半（%d 股），剩下的等它涨起来再卖。" % max(1, cut // 2),
                  "- **为什么：** 它再跌两成，现在的量要亏 %s 美元，减完亏 %s 美元。" % (_m0(n * px * .2), _m0(keep * px * .2))]
        else:
            lp = ((full.get("计划") or {}).get("long") or {})
            six = _first(lp, "照这六行排")
            num = lambda z: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(z))[0])]
            z = num(six.get("等待区"))[:2] if isinstance(six, dict) else []
            s = num(six.get("止损"))[:1] if isinstance(six, dict) else []
            w0 = _first(full, "转强提醒") or {}
            strong = w0.get("转强线") if isinstance(w0, dict) else None
            if (lose or not (c or win_)) and not strong:
                rs = sorted(float(x[0]) for x in (_first(full, "上方阻力") or []) if float(x[0]) > px)
                strong = r2(rs[0]) if rs else None
            if lose or not (c or win_):                     # V0.30.21：亏着的往下跌不加，等转强（《1553》第 2 段；和「记住一句」对上）
                L = ["**别为了拉低成本去买。真想加，等它重新涨起来再加。**现价 %s。" % r2(px), "", "**为什么：** " + why, "", "**什么时候能加**",
                     ("- **先等转强：** 收盘价涨过 %s，说明它缓过来了，再来找我，我按新的走势给你算在哪加、加多少。" % strong) if strong else "- **先等转强：** 等它重新走出一波像样的上涨，再来找我算。",
                     "- **还在跌：** 一股都不加。跌得多不等于跌完了。",
                     "- **加之前先看占多少：** " + ("现在占你全部钱的 %.0f%%，加完别超过四分之一。" % pct if pct is not None and not asm else "这一只加完别超过你全部钱的四分之一。告诉我你有几股、一共多少钱，我把股数算出来。")]
                if cash is not None and not capital:
                    L += ["", "（按你说的股票加现金就是全部的钱算的。还有别的钱，告诉我，我重算。）"]
                return "\n".join(L + ["", "**记住一句：** 赚着的时候加仓，是顺着走；亏着的时候加仓，是在赌它回头。利弗莫尔的老规矩，也是只给赚钱的那笔加。"])
            if c and abs(px / c - 1) < .03 and not (len(z) == 2 and max(z) >= c):   # V0.32.3（工单 C-1228-30）：刚买、没赚没亏，却叫他等跌到成本下面再加，和「亏着不加」打架
                L = ["**先不加。你现在基本没赚没亏，还不知道这一笔对不对。**现价 %s，成本 %s。" % (r2(px), r2(c)), "", "**为什么：** 跌下去再加，加的时候你正亏着，等于摊平；它先涨起来，说明第一笔买对了，再加才是顺着走。", "", "**什么时候能加**",
                     ("- **先看它涨：** 收盘涨过 %s，再等它跌回来、站住了加。第二笔比第一笔小。" % strong) if strong else "- **先看它涨：** 等它离成本涨开一成左右，再跌回来站住了加。第二笔比第一笔小。",
                     "- **要是往下跌：** 一股都不加，照第一笔的止损走。"]
                return "\n".join(L + ["", "**记住一句：** 第一笔没证明自己对，就先别下第二笔。"])
            why = "赚着的时候加，说明它在按你想的走。等它歇一歇、跌回来一点再加，买得便宜，错了也亏得少。"
            L = ["**可以加，但别追着加。等它跌回来、跌不动了再加。**现价 %s。" % r2(px) + ("你没说有几股，先按 100 股看。" if asm else "")]
            L += ["", "**为什么：** " + why, "", "**这么加**"]
            if len(z) == 2 and s and max(z) > s[0]:
                hi, lo = max(z), min(z)
                L.append("- **在哪加：** %s %s～%s 这一段。先看 1 小时图，跌不动了、开始往上走，再加。" % ("等它跌到" if px > hi else "就在", r2(lo), r2(hi)))
                base = tot or 100000.0
                q = int(min(base * _RK[0] / (hi - s[0]), max(0.0, base * .25 - n * px) / max(hi, px), (cash if cash is not None else 1e18) / hi))
                if q > 0:
                    L.append("- **加多少：** 最多 %d 股（%s）。加完这一只占 %.0f%%，不超过四分之一。" % (q, "按你的 %s美元算" % ("%g 万" % round(base / 1e4, 2)) if tot else "先按 10 万美元举例", (n + q) * px / base * 100))
                try:                             # V0.30.98：他说了几股，就把这几股答全
                    w9 = int(float(want)) if want not in (None, "") else 0
                except Exception:
                    w9 = 0
                if w9 > 0 and q > 0:
                    b9 = min(w9, q)
                    L.append("- **你想加的 %d 股：** " % w9 + ("可以，" if w9 <= q else "多了，这次最多 %d 股，" % q) + "到了那一段买，约 %s 美元。" % _m0(b9 * hi) + _left9(cash, b9 * hi) + "错了大约亏 %s 美元。" % _m0(b9 * (hi - s[0])))
                L.append("- **加的这笔止损：** 跌到 %s 就卖掉加的这部分。" % r2(s[0]))
                L.append("- **什么时候不加：** 收盘跌破 %s，就不加了，说明它还没跌完。" % r2(lo))
            else:
                w = _first(full, "转强提醒") or {}
                L.append("- 现在没有合适的价位，先不加。" + ("收盘涨过 %s，再来看。" % w["转强线"] if isinstance(w, dict) and w.get("转强线") else "等它重新走出一波像样的上涨，再来看。"))
        if cash is not None and not capital:
            L += ["", "（按你说的股票加现金就是全部的钱算的。还有别的钱，告诉我，我重算，可能就不用卖这么多。）"]
        L += ["", "**记住一句：** 赚着的时候加仓，是顺着走；亏着的时候加仓，是在赌它回头。利弗莫尔的老规矩，也是只给赚钱的那笔加。"]
        return "\n".join(L)
    except Exception:
        return None


def _say_levels(full):
    """只问压力、支撑的：离得多近、上下各两档、手里有的怎么办（按 100 股举例）。"""
    try:
        px, a = _px(full), float(full.get("ATR14") or 0)
        up = [r2(x[0]) for x in sorted(_first(full, "上方阻力") or [], key=lambda v: v[0]) if x[0] > px][:2]
        dn = [r2(x[0]) for x in sorted(_first(full, "下方支撑") or [], key=lambda v: -v[0]) if x[0] < px][:2]
        if up:
            g = (up[0] / px - 1) * 100
            head = ("**差不多到压力位了，只差 %.1f%%。先别急着卖，看它冲不冲得过去。**" if up[0] - px <= 0.5 * a else "**离压力位不远了，还差 %.1f%%。**" if up[0] - px <= a else "**还没到压力位，还差 %.1f%%。**") % g
        else:
            head = "**上面最近没有明显的压力位。**"
        L = [head + "现价 %s。" % r2(px), ""]
        if up:
            L.append("- **上面的压力：** %s 附近%s。" % (up[0], "，再上面是 %s" % up[1] if len(up) > 1 else ""))
        if dn:
            L.append("- **下面的支撑：** %s 附近%s。" % (dn[0], "，再下面是 %s" % dn[1] if len(dn) > 1 else ""))
        h = _holding(full, 100, None, 0)
        s = _say_hold(h) if h else None
        if s:
            L += ["", "**手里有的话（按 100 股算，你的不一样就按比例换）**"] + [x for x in s.split("\n")[1:] if x.startswith("- ")]
        return "\n".join(L)
    except Exception:
        return None


def _drop_line(buy, stop, by_close):
    """照计划买了以后问「跌 5%、10% 怎么办」：直接说落在计划哪里（工单 C-1224-06：只算了亏多少，没说该不该走）。"""
    o = []
    for k in (5, 10):
        x = buy * (1 - k / 100.0)
        if x <= stop:
            o.append("从买入价 %s 算，跌 %d%% 是 %s，已经在止损 %s 下面：按计划在 %s 就走了，不等跌到这里" % (r2(buy), k, r2(x), r2(stop), r2(stop)))
        else:
            o.append("从买入价 %s 算，跌 %d%% 是 %s，还在止损 %s 上面：不动，%s才走" % (r2(buy), k, r2(x), r2(stop), "收盘跌破 %s " % r2(stop) if by_close else "跌到 %s " % r2(stop)))
    return "；".join(o) + "。"


def _plan_buy(full, n, cost, last, by_plan=False):
    """用户的买入价落在回踩那套的等待区里、或贴着突破位：止损、目标、分步全用那一套自己的，不按现价重算。"""
    lp = ((full.get("计划") or {}).get("long") or {})
    which = None
    tol = 0.5 * float(full.get("ATR14") or 0)        # V0.29.8：等 1 小时信号再买，成交价常比计划价高一点；高不到半个 ATR 也算照计划买的（产品-1《1275》：135.55 的计划买在 136 就换了一套止损）
    try:
        _b0 = _first(full, "第二种走法：突破") or _breakout(full, 0) or {}
        _bp = _b0.get("突破位") if isinstance(_b0.get("突破位"), (int, float)) else None
        sp_ = _bounce_plan(full)                   # V0.30.2：下跌行情里先认逆势单，它代替做多计划（卡里就是这么说的）
        if sp_ and (by_plan or _bounce_ok(dict(full))) and sp_["买点"] * 0.997 <= cost <= sp_["买点"] + tol:   # V0.30.72：刚说过「这笔不划算」的，没明说照计划买，就不认（产品-1《1622》）
            which = ("支撑位抢反弹", "the bounce plan at support", sp_["止损"], sp_["第一目标"])
        if which is None and not sp_ and str(lp.get("这一段的状态", "")).startswith("有效"):
            wz = lp.get("等待区") or {}
            near = _first(wz, "近的一头")
            far = _first(wz, "远的一头")
            if isinstance(near, (int, float)) and isinstance(far, (int, float)) and (by_plan or far * 0.997 <= cost <= max(near * 1.003, near + tol)) and not (_bp and abs(cost - _bp) < abs(cost - near)):
                which = ("回踩", "the pullback plan", lp.get("暂定止损"), _first(lp, "第一目标"))
        bo = _first(full, "第二种走法：突破") or _breakout(full, 0) or {}
        bp = bo.get("突破位")
        if which is None and isinstance(bp, (int, float)) and by_plan and cost >= bp * 0.995:
            which = ("突破", "the breakout plan", bo.get("止损"), bo.get("第一目标"))
        if which is None and sp_ and by_plan:
            which = ("支撑位抢反弹", "the bounce plan at support", sp_["止损"], sp_["第一目标"])
    except Exception:
        which = None
    if not which or not isinstance(which[2], (int, float)) or not isinstance(which[3], (int, float)):
        return None
    nm, nm_en, stop, tgt = which[0], which[1], r2(which[2]), r2(which[3])
    if not (stop < cost < tgt):
        return None
    half = int(n) // 2 if n >= 2 else int(n)
    rest = int(n) - half
    pct_t = (tgt / cost - 1) * 100
    pct_s = (stop / cost - 1) * 100
    loss = (stop - cost) * n
    gain = (tgt - cost) * half
    st = ""
    st_en = ""
    if last > 0 and ((nm == "回踩" and last > cost * 1.003 and last < tgt) or (nm == "突破" and last < cost * 0.997)):
        st = "（数据里的最新价是 %s，和你的买入价对不上：上面是按你在 %s 成交以后算的；以你账户里的实际成交价为准。）" % (r2(last), r2(cost))
        st_en = "(The latest price in the data is %s, which does not match your fill; the numbers above assume you were filled at %s. Use your actual fill.)" % (r2(last), r2(cost))
    elif last > 0 and last >= tgt:
        st = "现价 %s 已经到了第一目标：先平 %d 股，剩下 %d 股止损挪到你的买入价 %s。" % (r2(last), half, rest, r2(cost))
        st_en = "The price %s is already at or past the first target: sell %d now and move the stop on the other %d to your entry %s. " % (r2(last), half, rest, r2(cost))
    elif last > 0 and last <= stop:
        st = "现价 %s 已经在止损 %s 下面，这笔按计划该走。" % (r2(last), stop)
        st_en = "The price %s is already below the stop %s, so by the plan this trade is closed. " % (r2(last), stop)
    zh = ("你是按%s那一套的价 %s 买的 %d 股，止损、目标全用那一套的（不按现价重算）：止损 %s（在你买入价下方 %.1f%%，打到全走，约亏 %s）；"
          "第一目标 %s（从你的买入价算要涨 %.1f%%），到了先平 %d 股、约赚 %s，剩下 %d 股止损挪到你的买入价 %s，之后日线收盘跌破 20 日均线全走。"
          "从你的买入价算：涨 5%% 是 %s，涨 8%% 是 %s，涨 10%% 是 %s。%s"
          % (nm, r2(cost), n, stop, abs(pct_s), "{:,.0f}".format(abs(loss)), tgt, pct_t, half, "{:,.0f}".format(gain), rest, r2(cost),
             r2(cost * 1.05), r2(cost * 1.08), r2(cost * 1.10), st))
    if nm.startswith("支撑位"):                   # 逆势那份：止损看日线收盘；下跌行情里价格本来就在 20 日均线下，不拿它当退出线
        zh = zh.replace("打到全走", "日线收盘跌破就全走").replace("，之后日线收盘跌破 20 日均线全走", "，不补仓")
    en = ("You bought %d shares at %s, the price from %s, so use that plan's own stop and target (not a new plan from today's price): stop %s (%.1f%% below your entry; exit all, a loss of about $%s); "
          "first target %s (%.1f%% above your entry): sell %d there (about $%s gain) and move the stop on the other %d to your entry %s, then exit on a daily close below the 20-day average. "
          "Any \"it's up X%%\" is measured from your entry %s (+5%% = %s, +8%% = %s, +10%% = %s). %s"
          % (n, r2(cost), nm_en, stop, abs(pct_s), "{:,.0f}".format(abs(loss)), tgt, pct_t, half, "{:,.0f}".format(gain), rest, r2(cost),
             r2(cost), r2(cost * 1.05), r2(cost * 1.08), r2(cost * 1.10), st_en))
    return {"按哪一套": nm, "买入价": r2(cost), "股数": n, "现价": r2(last), "止损（那一套的）": stop, "第一目标（那一套的）": tgt,
            "往上": {"到": tgt, "先平": half, "剩下": rest, "剩下的止损挪到": r2(cost)}, "往下": {"跌到": stop, "全走": n}, "他问跌 5%、10% 怎么办（照这句说）": _drop_line(float(cost), stop, nm.startswith("支撑位")),
            "给你看的（别照念）": "之后用户说「涨了 X%」，一律从买入价算，再对一下离第一目标还差多少；不要拿最新价重新出一套持仓线", "从买入价算": {"涨5%": r2(cost * 1.05), "涨8%": r2(cost * 1.08), "涨10%": r2(cost * 1.10)},
            "中文": zh.strip(), "English": en.strip()}


def _near_line(data, full, line, last):
    """近的那条退出线（Lin 2026-12-24：止损要看周期，近的看 4 小时，远的看这两三个月的大低点；都按日线收盘算）。
    4 小时图上最近一个站得住的低点（左右各 4 根），离现价至少 1 个日线 ATR，再往下让 1 个 4 小时 ATR；没有就用日线低点，再没有就用 20 日线。只在远的那条离现价 8% 以上时才给。"""
    try:
        d = _as_data(data) or {}
        mk = d.get("market") or {}
        day, _ = adjust_for_splits(mk.get("bars") or [], mk.get("actions"))
        if len(day) < 60 or not line or last <= 0 or (last - line) < 0.08 * last:
            return None
        A = atr(day[-60:])
        top, bot = last - A, line + A
        def pick(bs, n, a, name, k):
            _, ls = swings(bs, n)
            for i in reversed([i for i in ls if i >= len(bs) - k]):
                lo = bs[i]["low"]
                px = lo - 1.0 * a                          # 《1604》18 档里代价最小的一档：左右 4 根、让 1 个 ATR
                if bot < px <= top and min(x["low"] for x in bs[i:]) >= lo:      # 之后没再跌破过，才算站得住
                    return {"价": r2(_off_round(px, a, -1)[0]), "低点": r2(lo), "日期": str(bs[i]["date"])[:10], "图": name}
            return None
        it = d.get("intraday") or {}
        o = None
        if it.get("bars"):
            m, _ = adjust_for_splits(it["bars"], mk.get("actions"))
            st = _bar_minutes(m, it.get("interval"))
            h4 = m if st >= 200 else merge(m, 4) if st >= 50 else merge(merge(m, max(1, int(round(60.0 / st)))), 4)
            if len(h4) >= 40:
                o = pick(h4, 4, atr(h4), "4 小时图", 60)
        o = o or pick(day, 4, A, "日线图", 60)
        if o is None:
            m20 = sum(b["close"] for b in day[-20:]) / 20.0
            px = m20 - 0.5 * A
            if bot < px <= top:
                o = {"价": r2(px), "低点": r2(m20), "日期": "", "图": "20 日线"}
        return o
    except Exception:
        return None


def _far_low(full, last, line, wins=(60, 120, 240)):
    """拿几个月看的大低点：先看近 60 个交易日，没有再看 120、240 个（左右各 5 根确认过），离现价 5%～20%，挑最低的，再往下让半个日线 ATR。
    都没有（一年里没到过更低的地方），就按平常一天波动的三倍放，不少于 6%。"""
    try:
        D = full.get("_D") or []
        if len(D) < 60:
            return None
        A = atr(D)
        if A > last * .3:                         # V0.33.73：同上，暴跌的票不让这条线算成负数
            A = last * .15
        for w, nm in ((w_, {60: "这两三个月里", 120: "这半年里", 240: "这一年里"}[w_]) for w_ in wins):
            B = D[-w:]
            _, ls = swings(B, 5)
            c = [(b["low"], str(b["date"])[:10]) for b in (B[i] for i in ls) if 0.05 * last <= last - b["low"] <= 0.20 * last]
            if c:
                lo, d = max(c)      # 取最先会碰到的那一个：挑最低的，亏着的人要多亏一倍（《1598附》第六节：特斯拉 367 变 327）
                px = _off_round(lo - 0.5 * A, A, -1)[0]
                if px < line:
                    return {"线": r2(px), "低点": r2(lo), "日期": d, "段": nm}
        px = _off_round(last - max(3 * A, 0.06 * last), A, -1)[0]
        return {"线": r2(px), "低点": None, "日期": "", "段": ""} if px < line else None
    except Exception:
        return None


def _why_line(o):
    """远的那条线凭什么：哪天跌到哪停住过。"""
    s = o.get("_远的出处")
    if not s:
        return ""
    v, cnt, d = s
    if v == "fixed":
        return "它就在这一年的低位附近，下面没有别的大低点，所以按它平常一天波动的三倍放，免得晃一下就被甩出去。"
    return "%s 是%s跌到那里停住的地方%s，线放在它下面一点，免得碰一下就被甩出去。" % (r2(v), _md(d) or "前面", "，前后停住过 %d 次" % cnt if cnt and cnt >= 2 else "")


def _holding(full, shares, cost, capital=0):
    """拿着多单的人：按他的股数给动作。只用 full 里已经算好的数。"""
    last = _px(full)
    a = float(full.get("ATR14") or 0)
    n = int(shares)
    if last <= 0 or n <= 0:
        return None
    hs = _first(full, "用户拿着多单问「止损放哪」") or {}
    line = hs.get("保护线")
    sup1 = hs.get("最近的支撑")
    if line is None:
        line = r2(last - 2 * min(a, last * .15))
    res = _first(full, "上方阻力") or []
    r1 = res[0][0] if res else None
    lp = ((full.get("计划") or {}).get("long") or {})
    t1 = _first(lp, "第一目标")
    up = None
    cands = ([(t1, "这一段的终点")] if isinstance(t1, (int, float)) else []) + [(x[0], "上方的阻力") for x in res]
    if a > last * .3:                             # V0.33.73：暴跌九成的票，上面的旧目标远得没用（现价 2.6 却叫他等 91），改用近的
        cands, a = [x for x in cands if x[0] <= last * 1.6], last * .15
    for cand, why in sorted(cands, key=lambda z: z[0]):
        if cand > last + max(a, 0.03 * last):    # 离现价不到 1 个 ATR、或不到 3% 的不算目标，往上找下一档（V0.30.38，工单 C-1225-25：可口可乐只涨 1.4% 就叫卖一半）
            up, up_why = r2(cand), why
            break
    if up is None:
        up, up_why = r2(last + max(2 * a, 0.05 * last)), "现价上方 2 倍 ATR（再往上一年内没有碰过的阻力）"
    void = None                                   # 打法里的作废线（回撤 0.618）：有效而且在保护线下面，就当第二道
    try:
        if str(lp.get("这一段的状态", "")).startswith("有效"):
            v = _first(lp.get("等待区") or {}, "远的一头")
            if isinstance(v, (int, float)) and v < line - a:      # 两条线离得不到 1 个 ATR 就不分两道
                void = r2(v)
            elif isinstance(v, (int, float)) and v < line:
                line = r2(v)                                      # 太近：只用更低的那一条，和打法里的作废线对上
    except Exception:
        void = None
    if full.get("_long"):
        far_ = _far_low(full, last, last, (240,))
    elif (last - line) < 0.04 * last and void is not None and 0.04 * last <= last - void <= 0.15 * last:
        line, void, far_ = void, None, None       # 这一波涨势的作废线正好不近不远，就用它
        sup1 = line
    else:
        far_ = _far_low(full, last, line) if (last - line) < 0.04 * last else None
    if far_:                                      # V0.30.38（工单 C-1225-25）：退出线离现价不到 4%，平常晃一下就被洗出去；没说做短线的，换成这两三个月的大低点
        line, sup1, void = far_["线"], far_["低点"], None
        if sup1 is None:
            sup1 = line
    half = n // 2 if n >= 2 else n
    rest = n - half
    have_cost = isinstance(cost, (int, float)) and cost > 0
    if have_cost:                                 # v0.19：买入价就是前面某套计划里的价（回踩/突破）→ 止损目标照那一套（测试《1441》《1442》）
        pb = _plan_buy(full, n, float(cost), last, bool(full.get("_by_plan")))
        if pb:
            return pb
    winning = have_cost and last > cost
    # 到上方那一档以后，剩下的止损：赚着的挪到成本；还亏着的（成本在更上面）放保护线
    # V0.30.50：Gemini 判卷「剩下的死守原来那条线，煮熟的利润全吐回去」；还有成本贴着目标时，止损放到成本 = 比现价还高，马上就全卖。
    # 改用吊灯止损：最高价往下留 3 倍日常波动（勒博的老办法，原书就是 3 倍），只往上提；成本离目标够远才用成本
    trail = max([line, r2(up - 3 * a)] + ([r2(cost)] if have_cost and cost < up - a else []))      # V0.30.90（《1702》）：离目标一倍日常波动以上就用买入价，和买之前那份说的一样；原来要两倍，AMD 买前说提到买入价、买后变 426.33
    if trail >= up - a:
        trail = r2(up - 2 * a)
    _old_trail = line     # v0.19c：到了上方那一档时已经是赚的，剩下的止损挪到成本（不看现在赚没赚，《942》F7）
    o = {"_基金": full.get("_sym9") in _BROAD9 | _ETFS, "_long": bool(full.get("_long")), "现价": r2(last), "股数": n, "往上": {"到": up, "这是": up_why, "先平": half, "剩下": rest, "剩下的止损挪到": trail, "之后往上提": r2(3 * a)}, "_tr": str(full.get("_week") or "")}
    if void is not None:
        o["往下"] = {"第一道（保护线）": {"收盘跌破": line, "先走": half, "剩下": rest},
                   "第二道（和打法里的作废线是同一条）": {"收盘跌破": void, "剩下的全走": rest}}
        dn_zh = "收盘跌破 %s（下方最近的支撑再让半个 ATR）先走 %d 股；再跌破 %s（这一段上涨的作废线）剩下 %d 股全走。" % (line, half, void, rest)
        dn_en = "on a daily close below %s (nearest support minus half an ATR) sell %d; below %s (where this up-leg is void) sell the remaining %d." % (line, half, void, rest)
        exit_px = void
    else:
        o["往下"] = {"收盘跌破": line, "全走": n, "想分两步": "先走 %d 股；之后反抽站不回 %s，再走剩下 %d 股" % (half, sup1 if sup1 is not None else line, rest)}
        dn_zh = "收盘跌破 %s%s，手里剩多少全走。" % (line, "（最近的支撑 %s 再往下让一点）" % sup1 if isinstance(sup1, (int, float)) and sup1 > line else "")
        dn_en = "on a daily close below %s, sell all %d." % (line, n)
        exit_px = line
    sp_ = (_first(full, "下方支撑") or [])
    if far_:
        o["_远的出处"] = (far_["低点"], 1, far_["日期"]) if far_["低点"] else ("fixed", 0, "")
    elif isinstance(sup1, (int, float)) and sp_ and abs(sp_[0][0] - sup1) < 0.011:
        o["_远的出处"] = sp_[0]
    nl_ = full.get("_近线") if not callable(full.get("_近线")) else full["_近线"](line, last)
    if nl_ and n >= 2:
        o["近的那条"] = dict(nl_, 先卖=half, 剩下=rest)
    up_en = "the end of this leg" if up_why == "这一段的终点" else "resistance above" if up_why == "上方的阻力" else "2 x ATR above the price"
    zh = "按你的 %d 股算：涨到 %s（%s）先平 %d 股，剩下 %d 股的止损挪到 %s；" % (n, up, up_why, half, rest, trail) + dn_zh
    en = "On your %d shares: at %s (%s) sell %d and move the stop on the remaining %d to %s; " % (n, up, up_en, half, rest, trail) + dn_en
    if have_cost:
        pnl = (last - cost) * n
        o["成本"] = r2(cost)
        o["现在浮动盈亏"] = {"金额": round(pnl), "百分比": "%+.1f%%" % ((last / cost - 1) * 100)}
        o["往上"]["平掉的这部分盈亏"] = round((up - cost) * half)
        worst = (line - cost) * half + (void - cost) * rest if void is not None else (line - cost) * n
        o["两道都被打掉的合计盈亏" if void is not None else "在保护线全走的盈亏"] = round(worst)
        zh = "你 %d 股、成本 %s，现价 %s，现在浮动%s约 %s（%+.1f%%）。" % (n, r2(cost), r2(last), "盈利" if pnl >= 0 else "亏损", "{:,.0f}".format(abs(pnl)), (last / cost - 1) * 100) + zh[zh.index("：") + 1:]
        zh += "要是没涨到目标、直接在保护线全走，合计%s约 %s。" % ("赚" if worst >= 0 else "亏", "{:,.0f}".format(abs(worst)))
        en = "You hold %d shares at a cost of %s; at %s that is an open %s of about $%s (%+.1f%%). " % (n, r2(cost), r2(last), "gain" if pnl >= 0 else "loss", "{:,.0f}".format(abs(pnl)), (last / cost - 1) * 100) + en[en.index(":") + 2:]
        en += " If the target is never reached and you exit on the protective line, the total result is a %s of about $%s." % ("gain" if worst >= 0 else "loss", "{:,.0f}".format(abs(worst)))
    if have_cost and winning and n >= 3 and last - line >= 0.10 * last and (last - line) >= 0.5 * (last - cost):      # V0.30.7：《1549》META 那题：退出线离现价 16%，浮盈吐回九成没说
        now_, left_ = (last - cost) * n, (line - cost) * n
        o["退出线离得远"] = {"离现价": "%.0f%%" % ((last - line) / last * 100), "现在赚": round(now_), "跌到线时": round(left_), "想锁利润先卖": n // 3}
        zh += "这条线离现价有 %.0f%%：真跌到那里，现在赚的 %s 会%s。不想吐回这么多，可以现在先卖三分之一（%d 股），锁住约 %s，剩下的照这条线走。线放这么远是有原因的：更近的线我们试过，走掉以后四到七成又涨回了新高。" % (
            (last - line) / last * 100, "{:,.0f}".format(now_), "只剩 %s" % "{:,.0f}".format(left_) if left_ >= 0 else "变成亏 %s" % "{:,.0f}".format(-left_), n // 3, "{:,.0f}".format((last - cost) * (n // 3)))
        en += " That line is %.0f%% below the price: if it gets there, today's open gain of $%s becomes $%s. To give back less, you could sell a third (%d shares) now. Tighter lines were tested and often shook people out before a new high." % ((last - line) / last * 100, "{:,.0f}".format(now_), "{:,.0f}".format(left_), n // 3)
    near_r = next((r2(x[0]) for x in sorted(res, key=lambda z: z[0]) if last < x[0] <= last + a and x[0] < up), None)
    third = n // 3
    if False and near_r is not None and third >= 1:         # V0.30.38 停用：三层卖法叠在一起，加起来超过手里的股数，用户不知道先做哪步（工单 C-1225-03、26 共 4 次）。原来 V0.30.3：压力就在眼前（1 个 ATR 内）：想先收一点的，说清卖几股（盲评第 4 题「再减一小部分」没说多少）
        o["眼前的压力"] = {"价位": near_r, "冲不过去": "1 小时线冲高掉头，先卖三分之一", "先卖": third, "剩下": n - third, "收盘站上": "不卖，看 %s" % up}
        zh += "%s：到了冲不过去、1 小时线掉头，可以先卖三分之一（%d 股），剩下 %d 股；收盘站上就不卖，看 %s。" % (("现在已经到压力区了，压力就在 %s" if near_r - last <= 0.5 * a else "眼前的压力 %s 离得很近") % near_r, third, n - third, up)
        en += " Resistance at %s is close: if price gets there and turns down on the 1-hour chart, you can sell a third (%d shares) and keep %d; on a daily close above it, hold for %s." % (near_r, third, n - third, up)
    # v0.6：挂单清单（睡前、没法盯盘时用）。默认：目标位挂限价卖；保护线看收盘，不挂止损单。
    o["挂单清单"] = {
        "默认": [{"单": "限价卖单", "价位": up, "股数": half, "怎么成交": "涨到这个价自动卖出"}],
        "保护线为什么不挂": "保护线 %s 看的是日线收盘，盘中刺破又收回来不算；挂成止损单，夜里一根针就会被扫掉。所以默认不挂，第二天看收盘再决定。" % line,
        "想睡踏实的另一种": {"单": "止损卖单", "触发价": exit_px, "股数": n, "代价": "跳空低开会按更低的价成交；盘中扫一下又涨回去的话，仓位就没了。"},
        "中文": "挂单清单：① 限价卖单，%s，卖 %d 股（涨到自动成交）。② 保护线 %s 不挂单：它看的是日线收盘，盘中刺破又收回不算，挂了容易夜里被扫掉；明天看收盘再定。想睡得踏实的另一种：再挂一张止损卖单，触发价 %s，%d 股。①和它最好设成「成交一张、另一张自动改」；券商没这功能，①成交以后马上把它改成 %d 股，不然会多卖。代价是跳空会按更低的价成交，被扫掉又涨回去也回不来。" % (up, half, line, exit_px, n, rest),
        "English": "Orders to leave: (1) limit sell %d shares at %s. (2) No resting order at the protective line %s: it is judged on the daily close, and an intraday spike through it does not count. If you would rather sleep easy, add a stop sell for %d shares at %s, and cut it to %d as soon as (1) fills so you never oversell; the cost is a worse fill on a gap and being shaken out before a rebound." % (half, up, line, n, exit_px, rest),
    }
    try:                                          # v0.4：说了账户有多少钱，而且这一只超过单只 25%：顺手说减到多少
        cap = float(capital or 0)
        if cap > 0 and n * last > 0.25 * cap and full.get("_sym9") not in _BROAD9 | _BOND9:
            keep = int(0.25 * cap // last)
            cut = n - keep
            if cut > 0:
                pct = n * last / cap * 100
                o["占账户比例"] = {"现在": "%.0f%%" % pct, "单只上限": "25%", "建议先减": cut, "减完剩": keep}
                sub = _holding(full, keep, cost, 0) if keep >= 1 else None      # v0.5：减完以后的股数也分步算好
                mz = _re.search(r"涨到.*?全走。", sub["中文"]) if sub else None
                me = _re.search(r"at [0-9.]+ \(.*?(?:sell all \d+|sell the remaining \d+)\.", sub["English"]) if sub else None
                if sub:
                    o["占账户比例"]["减完以后的动作"] = {"往上": sub["往上"], "往下": sub["往下"]}
                if sub and mz and me:                 # v0.10：超上限时整句换成「先减 + 减完以后怎么走」，只留这一套股数
                    o["往上"], o["往下"], o["挂单清单"] = sub["往上"], sub["往下"], sub.get("挂单清单")
                    o.pop("近的那条", None)
                    if sub.get("近的那条"):
                        o["近的那条"] = sub["近的那条"]
                    o["按减完以后的股数算"] = keep
                    zh = "现价 %s。这 %d 股现在约占你账户的 %.0f%%，超过单只 25%% 的默认上限：不用等价位，先减 %d 股到 %d 股。减完以后的 %d 股：%s" % (r2(last), n, pct, cut, keep, keep, mz.group(0))
                    en = "Price %s. These %d shares are about %.0f%% of your account, above the default 25%% cap per position: without waiting for a level, trim %d shares down to %d. For the remaining %d: %s" % (r2(last), n, pct, cut, keep, keep, me.group(0))
                else:
                    zh += "另外，这 %d 股现在约占你账户的 %.0f%%，超过单只 25%% 的默认上限：不用等价位，先减 %d 股到 %d 股。" % (n, pct, cut, keep)
                    en += " Also, these %d shares are about %.0f%% of your account, above the default 25%% cap per position: without waiting for a level, trim %d shares down to %d." % (n, pct, cut, keep)
    except Exception:
        pass
    o["中文"], o["English"] = zh, en
    return o


def _px(full):
    """回答里只认一个现价：日线最后一根的收盘（和「现价」那句一致）。"""
    q = full.get("最新报价") or {}
    try:
        if float(q.get("价") or 0) > 0:               # 平台给了最新报价，就认它（2026-12-20，技术《777》）
            return float(q["价"])
    except Exception:
        pass
    m = _re.search(r"收 ([0-9.]+)", str(_first(full, "现价这一句") or ""))
    try:
        return float(m.group(1)) if m else float(full.get("最新收盘") or 0)
    except Exception:
        return float(full.get("最新收盘") or 0)


def _recent_leg(daily, full):
    """原来那一段作废以后，按日线量最近一波：作废那段终点之后的最低点 → 那之后的最高点。只给数，不算计划。"""
    lp = ((full.get("计划") or {}).get("long") or {})
    if not any(k.startswith("🔴 这一段已经失效") for k in lp):
        return None
    try:
        end = str(lp["用的这一段"]["终点"]["日期"])[:10]
    except Exception:
        return None
    a = float(full.get("ATR14") or 0)
    seg = [b for b in daily if str(b.get("date", ""))[:10] > end]
    if len(seg) < 3 or a <= 0:
        return None
    li = min(range(len(seg)), key=lambda q: (seg[q]["low"], q))
    aft = seg[li:]
    hi = max(range(len(aft)), key=lambda q: (aft[q]["high"], -q))
    lo_v, hi_v = seg[li]["low"], aft[hi]["high"]
    rng = hi_v - lo_v
    if hi == 0 or rng < 2 * a:
        return {"中文": "原来那一段作废以后，还没有走出一波像样的新上涨（从 %s 的低点 %s 起来不到 2 倍 ATR），现在没有新的回撤档位可量。" % (str(seg[li]["date"])[:10], r2(lo_v)),
                "English": "Since the old leg was voided there has been no meaningful new advance (less than 2 x ATR off the %s low at %s), so there are no fresh retracement levels to measure." % (str(seg[li]["date"])[:10], r2(lo_v))}
    last = _px(full)
    lv = {f: r2(hi_v - f * rng) for f in (0.382, 0.5, 0.618)}
    back = (hi_v - last) / rng
    o = {"起点": {"日期": str(seg[li]["date"])[:10], "价位": r2(lo_v)}, "终点": {"日期": str(aft[hi]["date"])[:10], "价位": r2(hi_v)},
         "回撤档位": {"0.382": lv[0.382], "0.5": lv[0.5], "0.618": lv[0.618]}, "现价已经回撤到": round(back, 3), "跌破这里就不看了": r2(lo_v)}
    o["中文"] = "原来那一段作废了。按日线量最近这一波：%s 的低点 %s 到 %s 的高点 %s，回撤 0.382 在 %s、0.5 在 %s、0.618 在 %s。现价 %s，%s。这一波还没被确认成新的一段，档位只当参考；收盘跌破起点 %s 就不看了。" % (
        o["起点"]["日期"], r2(lo_v), o["终点"]["日期"], r2(hi_v), lv[0.382], lv[0.5], lv[0.618], r2(last),
        "还在高点附近、没怎么回" if back < 0.2 else "已经回了 %.0f%%" % (back * 100), r2(lo_v))
    o["English"] = "The old leg is void. Measuring the latest swing on the daily chart: from the %s low at %s to the %s high at %s, the 0.382 retracement is %s, 0.5 is %s and 0.618 is %s. Price is %s, %s. This swing is not yet a confirmed new leg, so treat the levels as reference only; a close below the swing low at %s cancels it." % (
        o["起点"]["日期"], r2(lo_v), o["终点"]["日期"], r2(hi_v), lv[0.382], lv[0.5], lv[0.618], r2(last),
        "still near the high" if back < 0.2 else "already %.0f%% retraced" % (back * 100), r2(lo_v))
    return o


def _where(full, sym):
    """一行位置：和别的票比强弱时，每只各说这一行。"""
    last = _px(full)
    mv = _first(full, "涨跌") or {}
    hs = _first(full, "用户拿着多单问「止损放哪」") or {}
    res = _first(full, "上方阻力") or []
    line = hs.get("保护线")
    r1 = res[0][0] if res else None
    reg = full.get("日线行情", "")
    o = {"代码": sym, "日线": reg, "现价": r2(last), "近 20 个交易日": mv.get("近 20 个交易日"), "离一年内最高": mv.get("离一年内最高"),
         "下方保护线": line, "上方最近阻力": r1}
    o["中文"] = "%s：日线%s，现价 %s，近 20 个交易日 %s，离一年内最高 %s；已经拿着的，收盘跌破 %s 就走（新买的止损另算）；上方最近阻力 %s。" % (
        sym or "这只", reg, r2(last), mv.get("近 20 个交易日"), mv.get("离一年内最高"), line if line is not None else "没找到", r1 if r1 is not None else "没有")
    o["中文"] += str(full.get("_week") or "")       # V0.30.37：问日线周线听谁的、两只怎么比，都用得上
    o["English"] = "%s: daily trend %s, price %s, %s over 20 sessions, %s from the 1-year high; protective line below at %s, nearest resistance above at %s." % (
        sym or "This one", {"上涨": "up", "下跌": "down", "震荡": "sideways"}.get(reg, reg), r2(last), mv.get("近 20 个交易日"), mv.get("离一年内最高"),
        line if line is not None else "none found", r1 if r1 is not None else "none")
    return o


def _breakout(full, cap):
    """第二种走法：突破。只给数：突破位、止损、目标、先上多少。"""
    last = _px(full)
    a = float(full.get("ATR14") or 0)
    res = sorted(x[0] for x in (_first(full, "上方阻力") or []) if x[0] > last)
    mv = _first(full, "涨跌") or {}
    if a <= 0 or last <= 0:
        return None
    # v0.4：突破位离现价至少 1 个 ATR。太近的（随便一涨就过）不当门槛，往上找下一档；都太近就用一年内最高。
    yh = mv.get("一年内最高")
    far = [x for x in res if x >= last + a]
    skipped = [r2(x) for x in res if x < last + a]
    if far:
        lvl = far[0]
    elif isinstance(yh, (int, float)) and yh > last:
        lvl = yh
        skipped = [x for x in skipped if x < r2(yh)]
    else:
        lvl = res[-1] if res else None
        skipped = skipped[:-1]
    if not isinstance(lvl, (int, float)) or lvl <= last:
        return None
    near = lvl < last + a
    stop = r2(lvl - a)
    nxt = next((x for x in res if x > lvl + a), None)
    tgt, tgt_why = (r2(nxt), "再上面一档阻力") if nxt else (r2(lvl + 2 * a), "突破位上方 2 倍 ATR（再上面一年内没有阻力了）")
    o = {"突破位": r2(lvl), "怎么算突破": "日线收盘站上 %s" % r2(lvl), "止损": stop, "第一目标": tgt, "第一目标是": tgt_why,
         "先上多少": "只上计划仓位的一半；另一半等它回踩 %s 不破再加" % r2(lvl)}
    zh = "第二种走法（突破）：日线收盘站上 %s 才算突破。站上以后先上一半仓，止损放 %s（突破位下方 1 个 ATR），第一目标 %s（%s）；另一半等它回踩 %s 不破再加。" % (r2(lvl), stop, tgt, tgt_why, r2(lvl))
    en = "Second way in (breakout): it only counts on a daily close above %s. Then take half the planned size, stop at %s (1 ATR under the breakout level), first target %s; add the other half only if it comes back to %s and holds." % (r2(lvl), stop, tgt, r2(lvl))
    if skipped:
        o["中间太近、不当突破位的阻力"] = skipped
        zh += "中间的 %s 离现价不到 1 个 ATR，过了它不算突破。" % "、".join(str(x) for x in skipped)
        en += " The nearer level%s at %s sit%s within 1 ATR of the price and do%s not count as a breakout." % ("s" if len(skipped) > 1 else "", ", ".join(str(x) for x in skipped), "" if len(skipped) > 1 else "s", "" if len(skipped) > 1 else "es")
    if near:
        o["离现价不到 1 个 ATR"] = True
        zh += "这个突破位离现价不到 1 个 ATR（已经贴着一年内的高点了），所以要多一个条件：站上那天的成交量要比前 20 天的平均量大，不然不算。"
        en += " This level is within 1 ATR of the price (it is already at the 1-year high), so add one condition: volume on the breakout day must be above its 20-day average, otherwise it does not count."
    if not (cap and cap > 0):                 # v0.8：没说本金也给一组「每 10 万本金」的股数，免得回答里没有具体数
        ex_n = min(int(100000 * 0.005 // a), int(100000 * 0.25 // lvl))
        o["每 10 万本金的股数（例子；用户说了本金就带 capital 重算）"] = {"满的": ex_n, "先上": ex_n // 2, "回踩不破再加": ex_n - ex_n // 2}
        zh += "举个例子：每 10 万本金、这笔最多亏 0.5%%、单只不超过 25%%，满的约 %d 股：先上 %d 股，回踩不破再加 %d 股。" % (ex_n, ex_n // 2, ex_n - ex_n // 2)
        en += " For scale: per $100,000 of capital at 0.5%% risk and a 25%% cap, the full size is about %d shares: %d first, %d on the retest." % (ex_n, ex_n // 2, ex_n - ex_n // 2)
    if cap and cap > 0:
        full_n = int(cap * _RK[0] // a) if a > 0 else 0
        full_n = min(full_n, int(cap * 0.25 // lvl))          # 单只最多占账户 25%（Lin 定的默认上限）
        o["按本金算的股数"] = {"满的": full_n, "先上": full_n // 2, "回踩不破再加": full_n - full_n // 2}
        zh += "按你的本金 %s、这笔最多亏 0.5%%、单只不超过账户 25%% 算，满的是约 %d 股：先上 %d 股，回踩不破再加 %d 股。" % (_money(cap), full_n, full_n // 2, full_n - full_n // 2)
        en += " On your $%s account at 0.5%% risk and a 25%% cap per position, the full size is about %d shares: %d first, %d on the retest." % (_usd(cap), full_n, full_n // 2, full_n - full_n // 2)
    zh += "这一种我们拿过去的数据试过：突破当天直接追，每笔平均不如等回踩，所以才只上一半。"
    en += " We tested this on past data: buying the breakout day itself did worse per trade than waiting for the pullback, which is why it gets only half size."
    o["中文"], o["English"] = zh, en
    return o


def _chart_plan(full, out, hold, p, cost, short_cost, data, assumed, coins=None, cb=None):
    """给图、计划卡、提醒用的固定格式（产品-1《1276》）。字段只加不改；价位全是前面算好的，这里不另算。
    kind：pullback / breakout / bounce（逆势抢反弹，仓位减半）/ by_plan（照计划买的）/ holding（早就拿着）/ short / none
    basis：intraday（盘中碰到就算）/ daily_close（看日线收盘）/ h1_signal（到了还要等 1 小时线信号）"""
    try:
        px = _px(full)
        bars = ((_as_data(data) or {}).get("market") or {}).get("bars") or []
        c = {"v": 1, "symbol": str(p.get("symbol") or "").upper(), "bar_date": str((bars[-1] if bars else {}).get("date", ""))[:10] or None, "last": r2(px), "kind": "none", "plans": [],
             "resistance": sorted({r2(x[0]) for x in (_first(full, "上方阻力") or []) if x[0] > px})[:2],
             "support": sorted({r2(x[0]) for x in (_first(full, "下方支撑") or []) if x[0] < px}, reverse=True)[:2]}
        L = lambda t, price, basis, text, **k: dict({"type": t, "price": r2(float(price)), "basis": basis, "text": text}, **k)
        if any(k.startswith("数据提醒") for k in out):
            c["short_data"] = True
        w = _first(out, "转强提醒")
        if isinstance(w, dict):
            c["watch"] = [L("strength", w["转强线"], "daily_close", "收盘站上说明转强，别追，等它回踩再买")]
        if short_cost not in (None, "") or str(p.get("side", "")).lower() == "short":
            c["kind"] = "short"
            c.pop("watch", None)
            return c
        if coins:                                  # 币：按枚，数量可以是小数
            mine = (cb or {}).get("手里的") or {}
            ls = [L("cost", cost, "intraday", "你的买入价")] if cost not in (None, "") else []
            sh = {"shares_assumed": True} if assumed else {}
            if mine.get("盘中跌到") is not None or (mine.get("按哪一套") and mine.get("收盘跌破") is not None):
                b = "intraday" if mine.get("盘中跌到") is not None else "daily_close"
                ls.append(L("stop", mine.get("盘中跌到") or mine["收盘跌破"], b, "跌到就全走" if b == "intraday" else "收盘跌破就全走", shares=mine["数量"], **sh))
                ls.append(L("target", mine["涨到"], "intraday", "到了先卖一半，剩下的止损挪到买入价", shares=mine["先卖"], **sh))
                c["kind"] = "by_plan"
                c["plans"].append({"kind": "by_plan", "lines": ls})
                return c
            if mine.get("收盘跌破") is not None:
                v = mine.get("再跌破（全走）")
                ls.append(L("protect", mine["收盘跌破"], "daily_close", "收盘跌破先卖一半" if v else "收盘跌破就全走", shares=mine["先卖"] if v else mine["数量"], **sh))
                if v:
                    ls.append(L("exit", v, "daily_close", "收盘再跌破，剩下的全走", shares=_q4(mine["数量"] - mine["先卖"]), **sh))
            if mine.get("涨到") is not None:
                ls.append(L("reduce", mine["涨到"], "intraday", "到了先卖一半", shares=mine["先卖"], **sh))
            c["kind"] = "holding"
            c["plans"].append({"kind": "holding", "lines": ls})
            return c
        if hold:
            n = int(hold.get("股数") or 0)
            sh = {"shares_assumed": True} if assumed else {}
            ls = []
            if cost not in (None, ""):
                ls.append(L("cost", cost, "intraday", "你的买入价"))
            up, dn = hold.get("往上") or {}, hold.get("往下") or {}
            if hold.get("按哪一套"):
                b = "daily_close" if str(hold["按哪一套"]).startswith("支撑位") else "intraday"
                ls.append(L("stop", hold["止损（那一套的）"], b, "收盘跌破就全走" if b == "daily_close" else "跌到就全走", shares=n, **sh))
                ls.append(L("target", up["到"], "intraday", "到了先卖一半，剩下的止损挪到买入价" if n > 1 else "到了就卖", shares=up["先平"], **sh))
                c["kind"] = "by_plan"
            else:
                d1, d2 = dn.get("第一道（保护线）"), dn.get("第二道（和打法里的作废线是同一条）")
                if d1 and d2 and hold.get("近的那条"):      # V0.33.71：正文说「收盘低于 d1，手里剩多少全卖」，图却画成先卖一半（技术对 FTNT、CSCO 查到）；以正文为准
                    ls.append(L("protect", d1["收盘跌破"], "daily_close", "收盘跌破就全走", shares=n, **sh))
                elif d1 and d2:
                    if n > 1:
                        ls.append(L("protect", d1["收盘跌破"], "daily_close", "收盘跌破先卖一半", shares=d1["先走"], **sh))
                    ls.append(L("exit", d2["收盘跌破"], "daily_close", "收盘再跌破，剩下的全走" if n > 1 else "收盘跌破就走", shares=d2["剩下的全走"] or n, **sh))
                elif dn.get("收盘跌破") is not None:
                    ls.append(L("protect", dn["收盘跌破"], "daily_close", "收盘跌破就全走", shares=dn.get("全走"), **sh))
                if up.get("到") is not None:
                    ls.append(L("reduce", up["到"], "intraday", "到了先卖一半" if n > 1 else "到了就卖", shares=up.get("先平"), **sh))
                c["kind"] = "holding"
            c["plans"].append({"kind": c["kind"], "lines": ls})
            return c
        sp = _bounce_ok(full) if any(k.startswith("下跌行情里") for k in out) else None
        lp = ((full.get("计划") or {}).get("long") or {})
        six = None if sp else _first(lp, "照这六行排")
        if sp:
            c["plans"].append({"kind": "bounce", "half_size": True, "lines": [
                L("entry", sp["买点"], "h1_signal", "到这附近，等 1 小时线止跌再买，仓位减半"),
                L("stop", sp["止损"], "daily_close", "收盘跌破就走，不补仓"), L("target", sp["第一目标"], "intraday", "到了先卖一半，剩下的止损挪到买入价")]})
        elif isinstance(six, dict):
            f = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
            z, s, t = f(six.get("等待区")), f(six.get("止损")), f(six.get("第一目标"))
            if z and s and t:
                z = z[:2] if len(z) > 1 else [z[0], z[0]]
                c["plans"].append({"kind": "pullback", "half_size": False, "lines": [
                    L("entry_zone", min(z), "h1_signal", "回到这一带，等 1 小时线止跌再买", price_high=r2(max(z))),
                    L("stop", s[0], "intraday", "跌到就走"), L("target", t[0], "intraday", "到了先卖一半，剩下的止损挪到买入价")]})
        bo = _first(out, "第二种走法")
        if isinstance(bo, dict) and isinstance(bo.get("突破位"), (int, float)):
            c["plans"].append({"kind": "breakout", "half_size": True, "lines": [
                L("breakout", bo["突破位"], "daily_close", "收盘站上才算突破，先买一半"),
                L("stop", bo["止损"], "intraday", "跌到就走"), L("target", bo["第一目标"], "intraday", "到了先卖一半，剩下的止损挪到买入价")]})
        if c["plans"]:
            c["kind"] = c["plans"][0]["kind"]
        return c
    except Exception:
        return None


class _S(object):
    """一次回答里各步共用的东西（说了什么、算出什么、答案写到哪）。"""


def _a1_认持仓(S):
    try:
        if S.shares is not None and float(S.shares) > 0 and (str(S.p.get("side", "")).lower() == "short" or S.need == "short"):
            S.shares = None                   # v0.19b：空单持仓不走多单的持仓动作（《1461》第二轮 TQQQ 空单被当成回踩买入）
        if S.shares is not None and float(S.shares) > 0:
            S.full["_by_plan"] = str(S.p.get("by_plan", "")).lower() in ("1", "true", "yes")
            S.hold = _holding(S.full, float(S.shares), float(S.cost) if S.cost not in (None, "") else None, S.p.get("capital") or S.p.get("account_value") or 0)
    except Exception:
        S.hold = None
    if S.hold and S.need in ("", "buy"):
        S.need = "stop" if S.need == "buy" else S.need
    if S.hold and S.assumed:
        S.hold["股数是假设的"] = "他没说股数，按 100 股算"
        S.hold["中文"] = "没说股数，先按 100 股算，你的不一样就按比例换：" + str(S.hold.get("中文", "")).replace("按你的 100 股算：", "")
        S.hold["English"] = "No share count given, so this uses 100 shares; scale to yours. " + str(S.hold.get("English", ""))
    S.out = dict(_pick(S.full, S.need, ""))
    S.out.pop("最新收盘", None)          # 只留「现价」那一句里的日线收盘，免得出现两个现价
    try:                                      # v0.20：有最新报价时把「收盘」和「最新价」说死，免得把盘后价说成收盘
        _lq = S.full.get("最新报价")
        _kk = next((k for k in S.out if k.startswith("现价这一句")), None)
        if _lq and _kk and isinstance(S.out[_kk], str):
            _m = _re.search(r"上一个收盘 (\S+) 收 ([0-9.]+)", S.out[_kk])
            if _m and r2(float(_m.group(2))) != r2(_lq["价"]):
                _ph = {"post": "盘后", "pre": "盘前", "regular": "盘中", "closed": "收盘后", "overnight": "夜盘"}.get(str(_lq.get("时段") or "").lower(), _lq.get("时段") or "收盘后")
                S.out[_kk] = S.out[_kk] + "。（给你看的，别照念）两个价别叫混：%s 是 %s 的收盘价；%s 是%s的最新报价，不是收盘。回答里说「收盘」只能跟 %s；说 %s 要叫「最新价」或「%s价」。" % (
                    _m.group(2), _m.group(1), r2(_lq["价"]), _ph, _m.group(2), r2(_lq["价"]), _ph)
    except Exception:
        pass
    if S.hold and S.lang == "en":
        S.sh_ = _say_hold_en(S.hold)
        if S.sh_:
            S.hold["English"] = ("You didn't say how many shares, so this uses 100; scale to yours.\n\n" if S.assumed else "") + S.sh_
    if S.hold and S.lang not in ("both", "en"):
        try:
            if S.hold.get("按哪一套") and S.hold.get("买入价"):
                w9_ = 3 if S.full.get("_by_plan") else 60        # V0.32.8：只报了成本、没说照计划刚买的，看三个月；原来只看三天，英伟达 130 买的被反问「没跌到过」
                lo9_ = min(b["low"] for b in _dbars(S.data)[-w9_:])      # V0.30.62：小星替他填了计划价重跑，这句就没了（《1620附》十七）
                if lo9_ > float(S.hold["买入价"]) * 1.003:
                    S.hold["_没到过"], S.hold["_看多久"] = r2(lo9_), "三天" if w9_ == 3 else "三个月"
        except Exception:
            pass
        S.sh_ = _say_hold(S.hold)
        if S.sh_:
            try:                              # V0.30.14：要他现在动手的，说清下次开盘是什么时候
                S.nx_ = None if S.coin else _next_open(last=((((_as_data(S.data) or {}).get("market") or {}).get("bars") or [{}])[-1] or {}).get("date"))
                if S.nx_ and (S.sh_.startswith("**先卖") or "该卖" in S.sh_.split("\n")[0]):
                    S.sh_ = S.sh_.replace("\n\n**记住一句：**", "\n\n**什么时候能动手：** " + S.nx_ + "\n\n**记住一句：**") if "**记住一句：**" in S.sh_ else S.sh_ + "\n\n**什么时候能动手：** " + S.nx_
            except Exception:
                pass
            S.hold = {**({"回答就照这个写（分段、分行、每个数字都照抄）": (S.sh_.replace("\n\n", "\n\n你没说有几股，先按 100 股算，不一样就按比例换。\n\n", 1) if S.assumed and "\n\n" in S.sh_ else S.sh_)}), **{k: v for k, v in S.hold.items() if k != "中文"}}
    if S.hold and S.hold.get("按哪一套"):          # v0.19：按计划价买的：只留那一套的止损目标，别的持仓线都拿掉，免得拿现价重算的线去答
        S.out = {"持仓动作（他是按前面计划里的价买的；照这一段答，止损目标就是那一套的，数不许改）": S.hold,
               **{k: v for k, v in S.out.items() if not k.startswith("已经拿着多单") and not k.startswith("用户拿着多单")}}
    elif S.hold:
        S.out["持仓动作（按用户的股数算好了，数不许改）"] = S.hold
    try:
        daily = ((_as_data(S.data) or {}).get("market") or {}).get("bars") or []
        rl = _recent_leg(daily, S.full)
        if rl:
            S.out["最近一波（原来那段作废后按日线量的；问回撤档位时用）"] = rl
    except Exception:
        pass
    try:
        if S.need in ("", "buy") and str(S.p.get("side", "")).lower() != "short":
            bo = _breakout(S.full, float(S.p.get("capital") or 0))
            if bo and str(S.p.get("chase", "")).lower() in ("1", "true", "yes"):      # 他说就是要追突破，才给这一份
                bo["中文"] = "我们拿 2005–2021 年试过，突破当天追，两段平均下来都是小亏，不建议；你一定要追，就照这个来：" + bo["中文"].replace("第二种走法（突破）：", "").replace("这一种我们拿过去的数据试过：突破当天直接追，每笔平均不如等回踩，所以才只上一半。", "")
                bo["English"] = "We tested this on 2005–2021 data: chasing the breakout lost a little on average in both halves, so we do not recommend it. If you insist: " + bo["English"].replace("Second way in (breakout): it", "It").replace(" We tested this on past data: buying the breakout day itself did worse per trade than waiting for the pullback, which is why it gets only half size.", "")
                S.out["第二种走法：突破（他说就是要追才给；数不许改）"] = bo
            elif bo:
                S.out["转强提醒（只当提醒说一句，不是买点，不给止损目标）"] = {"转强线": bo["突破位"],
                    "中文": "日线收盘站上 %s 说明转强，也别当天追，等它回踩，我再按新的走势给你算。" % bo["突破位"],
                    "English": "A daily close above %s would show strength. Do not chase it that day; wait for a pullback and a 1-hour reversal, and I will recompute the entry and stop from the new move." % bo["突破位"]}
    except Exception:
        pass
    try:                                      # v0.8：不管问的是什么，上下的台阶都带着；追问「涨到 / 突破 / 跌到 ×」时查这里
        S.px_ = _px(S.full)
        S.ups = sorted({r2(x[0]) for x in (_first(S.full, "上方阻力") or []) if x[0] > S.px_})[:6]
        S.dns = sorted({r2(x[0]) for x in (_first(S.full, "下方支撑") or []) if x[0] < S.px_}, reverse=True)[:4]
        S.a_ = float(S.full.get("ATR14") or 0)
        ext = [r2((S.ups[-1] if S.ups else S.px_) + k * S.a_) for k in (2, 4)] if S.a_ > 0 else []
        lad = S.ups + [x for x in ext if not S.ups or x > S.ups[-1]]
        passed = []                               # v0.13：每一档「站上以后」的下一个目标和新保护线，直接查表
        for S.i_, u in enumerate(lad[:-1]):
            nxt = lad[S.i_ + 1:S.i_ + 3]
            S.prot = lad[S.i_ - 1] if S.i_ > 0 else (S.dns[0] if S.dns else None)
            passed.append({"收盘站上": u, "下一个目标": nxt[0], "再上面": (nxt[1] if len(nxt) > 1 else None), "新的保护线（收盘跌回它下面就走）": u,
                           "更宽一点的保护线": S.prot})
        S.out["上下的台阶（价格越过某一档以后，下一个目标取再上面的一档；数不许改）"] = {
            "站上某一档以后怎么看（用户说的价落在两档之间，用下面那一档这行）": passed,
            "上方阻力由近到远": S.ups, "下方支撑由近到远": S.dns,
            "最上面一档再往上（一年内没有阻力了，按 2 倍、4 倍 ATR 量）": ext,
            "中文": "上方由近到远：%s；这些都过了以后按 ATR 量：%s。下方由近到远：%s。价格已经越过其中一档，下一个目标就是再上面那一档，新的保护线就是刚越过的那一档（收盘跌回它下面就走）。" % (
                "、".join(str(x) for x in S.ups) or "一年内没有", "、".join(str(x) for x in ext) or "没有", "、".join(str(x) for x in S.dns) or "一年内没有"),
            "English": "Above, nearest first: %s; beyond those, by ATR: %s. Below, nearest first: %s. Once price clears one level, the next target is the level above it." % (
                ", ".join(str(x) for x in S.ups) or "none within a year", ", ".join(str(x) for x in ext) or "none", ", ".join(str(x) for x in S.dns) or "none within a year")}
    except Exception:
        pass


def _dayatr(D_, fb=0):
    """日线 14 天平均波动；算不出来用给的那个。"""
    try:
        return sum(max(D_[i]["high"], D_[i - 1]["close"]) - min(D_[i]["low"], D_[i - 1]["close"]) for i in range(len(D_) - 14, len(D_))) / 14.0
    except Exception:
        return fb


def _hold_line(S):
    """手里这只，现在看的那条走人的线。做几天到两周的用近的，别的用远的。"""
    h = S.hold; dn = h.get("往下") or {}
    if h.get("按哪一套"):
        return float(h["止损（那一套的）"])
    if S.swing_ and not S.mon_ and h.get("近的那条"):
        return float(h["近的那条"]["价"])
    return float(dn.get("收盘跌破") or (_first(dn, "第二道") or {}).get("收盘跌破") or dn["第一道（保护线）"]["收盘跌破"])


def _too_big(S):
    """V0.33.18：忍不住追进去、买多了，原来不提醒（12-29 自测：5 万美元买 20 股英伟达，碰到止损亏 355，是账户的 0.7%）。"""
    try:
        h, cap = S.hold, float(S.p.get("capital") or 0)
        c, n, px = float(h.get("成本") or h.get("买入价") or 0), int(h["股数"]), float(h["现价"])
        if cap <= 0 or c <= 0 or n < 2 or S.long_ or S.coin or h.get("占账户比例") or h.get("_long") or px > c * 1.05 or _sym9(S.p) in _BROAD9 | _BOND9:
            return ""
        ln = _hold_line(S); los = (c - ln) * n
        if ln >= min(c, px) or los < .0065 * cap:
            return ""
        ok = max(1, int(.005 * cap / (c - ln)))
        if ok >= n:
            return ""
        t = "**这笔买得多了点：** 真跌到 %s，大约亏 %s 美元，是你账户的 %.1f%%。一笔最多亏 0.5%% 比较稳，也就是 %d 股。" % (r2(ln), _m0(los), los / cap * 100, ok)
        return t + "不用慌着卖，涨上去先卖一半，自然就减下来了。想睡得踏实，现在先卖 %d 股也行。" % min(n - ok, n // 2) + "下一笔，先算股数再买。"
    except Exception:
        return ""


def _try_stop(S, v):
    """V0.33.18：「我想把止损改成跌 8% 就走，好不好」。原来拿这一只十年里的两笔成绩来答，等于没答。改成拿他手里这一笔，两条线并排算。"""
    try:
        h = S.hold; n, px = int(h["股数"]), float(h["现价"]); c = float(h.get("成本") or h.get("买入价") or px)
        t = str(v).strip().replace("％", "%"); x = float(_re.sub(r"[^\d.]", "", t))
        if "%" in t or x < 1:
            x = x * 100 if x < 1 and "%" not in t else x
            u, nm = c * (1 - x / 100.0), "跌 %g%% 就走" % x
        else:
            u, nm = x, "跌到 %s 就走" % r2(x)
        ln = _hold_line(S); a = _dayatr(_dbars(S.data)); 
        if not a or u <= 0:
            return ""
        lo = lambda p: ("亏约 %s 美元" if p < c else "赚约 %s 美元") % _m0(abs(c - p) * n)
        dy = lambda p: "%.1f 天" % ((px - p) / a) if p < px else "已经到了"
        if u >= px:
            hd = "**按「%s」，这笔现在就该卖了。**线在 %s，现价 %s。" % (nm, r2(u), r2(px))
        elif abs(u - ln) < .35 * a:
            hd = "**可以，两条线差不多，用哪条都行。**你的是 %s，我给的是 %s。" % (r2(u), r2(ln))
        elif u > ln:
            hd = "**可以改，但我更建议守住 %s，少拿几股。**「%s」是 %s，离现在太近。" % (r2(ln), nm, r2(u)) if (px - u) / a < 2 else "**可以改。「%s」就是 %s，早一点走，亏得少一点，被晃出去的机会多一点。**" % (nm, r2(u))
        else:
            hd = "**别改，还是守 %s。**「%s」要到 %s 才卖，比我给的线还低，错了会多亏。" % (r2(ln), nm, r2(u))
        q = "\n".join([hd, "", "**你这 %d 股，两条线差在哪**" % n, "", "| | %s | 我给的线 |" % nm, "|---|---|---|",
                       "| 卖出价 | %s | %s |" % (r2(u), r2(ln)), "| 到那里 | %s | %s |" % (lo(u), lo(ln)), "| 离现价，等于它平常晃几天 | %s | %s |" % (dy(u), dy(ln)), ""])
        q += "\n**为什么：** 它平常一天晃 %s 美元左右。%s我给的线，是它前面跌到那里就停住的地方，跌破了才说明看错。" % (r2(a), "「%s」是按你的买价算的，可市场不知道你多少钱买的。" % nm if "%" in nm else "")
        if u > ln and u < px and c > ln:
            m = max(1, int(n * (c - u) / (c - ln))) if c > u else 0
            if 0 < m < n:
                q += "\n\n**想亏得少，还有个更好的办法：** 线不动，少拿几股。留 %d 股、守 %s，错了也只亏约 %s 美元，和你那条一样多，还不容易被晃出去。" % (m, r2(ln), _m0((c - ln) * m))
        return q + "\n\n**我们试过（2005 到 2021 年的美股）：** 碰到止损那天，一半多收盘又回到了上面。同样两万六千多笔，固定跌 5% 就走，两段都更差；跌 8%、10%，一段好一段差。所以别贴太近；放远一点、股数少一点，亏的钱一样多。\n\n**记住一句：** 止损放在你看错的地方，不是放在你怕疼的地方。"
    except Exception:
        return ""


def _a2_做空(S):
    try:                                      # v0.28：拿着空单（short_cost）：程序直接判保护线破没破（《1470》B：TQQQ 空单早破线却说「算不出止损」）
        if S.short_cost not in (None, ""):
            sc = float(S.short_cost)
            S.px_ = _px(S.full)
            lv = sorted({r2(x[0]) for k_ in ("上方阻力", "下方支撑") for x in (_first(S.full, k_) or [])})
            above = [x for x in lv if x > sc]
            S.a_ = float(S.full.get("ATR14") or 0)
            S.prot = above[0] if above else (r2(sc + 2 * S.a_) if S.a_ > 0 else None)
            pl = r2(sc - S.px_)
            blk = {"空单成本": r2(sc), "现价": r2(S.px_), "空单保护线（成本上方最近一档，收盘站上就全平）": S.prot,
                   "每股盈亏": pl, "盈亏比例": "%+.1f%%" % ((sc - S.px_) / sc * 100)}
            if S.prot is not None and S.px_ > S.prot:
                blk["结论"] = "按规则该平了"
                blk["中文"] = "空单成本 %s，现价 %s 已经站上保护线 %s，按规则该平了；现在平掉每股亏 %s（%s）。不另找更远的止损顶替；用户说不想走，才给下一档并说清多扛的风险。" % (r2(sc), r2(S.px_), S.prot, r2(-pl), blk["盈亏比例"])
            else:
                blk["结论"] = "还没破保护线"
                blk["中文"] = "空单成本 %s，现价 %s，保护线 %s（收盘站上就全平），现在每股%s %s（%s）。" % (r2(sc), r2(S.px_), S.prot, "赚" if pl >= 0 else "亏", abs(pl), blk["盈亏比例"])
            S.out = {"拿着空单（照这一段答，第一句就是结论；数不许改）": blk, **S.out}
    except Exception:
        pass
    try:                                      # V0.29.3：问做空时，条件单、10 万本金、三成仓三句由程序写好（《1492》《1497》两次漏了）
        if S.short_cost in (None, "") and S.shares in (None, "") and S.need != "price":
            num = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", str(t))]
            S.sh_ = ((S.full.get("计划") or {}).get("short") or {})
            S.sp = _first(S.sh_, "照这六行排") or _first(S.sh_, "计划六样") or _first((((S.out.get("计划") or {}) if isinstance(S.out.get("计划"), dict) else {}).get("short") or {}), "计划六样") or {}
            S.px_, S.a_ = _px(S.full), float(S.full.get("ATR14") or 0)
            S.ups = [float(x[0]) for x in (_first(S.full, "上方阻力") or []) if float(x[0]) > S.px_]
            S.dns = [float(x[0]) for x in (_first(S.full, "下方支撑") or []) if float(x[0]) < S.px_]
            sfp_ = False
            zone = num(S.sp.get("等待区"))[:2] if isinstance(S.sp, dict) and S.sp.get("等待区") else []
            stp = num(S.sp.get("止损"))[:1] if isinstance(S.sp, dict) and S.sp.get("止损") else []
            tgt = num(S.sp.get("第一目标"))[:1] if isinstance(S.sp, dict) and S.sp.get("第一目标") else []
            if len(zone) == 2 and stp and stp[0] > min(zone):
                en_, st_, tg_ = min(zone), stp[0], (tgt[0] if tgt else (S.dns[0] if S.dns else None))
                where = "反弹到 %s~%s 一带" % (r2(min(zone)), r2(max(zone)))
                off_ = max(zone)
            elif S.ups and S.a_ > 0:
                # V0.33.13（Lin 12-29 同意）：不在压力位「冲不动就空」，等它冲过前高、又收回来才空；止损放那根针的最高点上面。原来只让 1 倍 4 小时波动，纳指才 8 块，太窄
                D9_ = S.full.get("_D") or (_dbars(S.data) if S.coin else [])
                da_ = max(S.a_, _dayatr(D9_, S.a_))
                top_ = max([float(b["high"]) for b in D9_[-20:]] or [0])
                en_ = top_ if S.ups[0] <= top_ <= S.ups[0] + da_ else S.ups[0]
                st_ = en_ + da_
                tg_ = next((v for v in sorted(S.dns, reverse=True) if en_ - v >= 1.3 * da_), en_ - 1.5 * da_)      # 紧挨着的支撑不当目标：冒 4.8 只赚 2.2，不划算
                where = "冲过前高 %s 又收回来以后，在它附近" % r2(en_)
                off_, sfp_ = en_, True
            else:
                en_ = None
            if en_:
                cap_ = float(S.p.get("capital") or 100000)
                # V0.33.27（Lin 12-29）：比特币按股取整成 0，被当成「没位置」，周线在跌却只给做多
                Q_ = (lambda v: _q4(v)) if S.coin else int
                u_ = "枚" if S.coin else "股"
                n1 = Q_(min(cap_ * 0.0025 / (st_ - en_), cap_ * 0.25 / en_))
                n3 = Q_(cap_ * 0.3 / en_)
                zh3 = ("可以做，但不在现价追，等反弹上去再空：" if S.px_ < en_ else "价格已经在可以考虑空的位置：") + ("%s、1 小时线冲不上去再开空；止损 %s；第一目标 %s；收盘站上 %s 就作废。现价 %s，%s。" % (
                    where, r2(st_), r2(tg_) if tg_ else "暂时没有", r2(off_), r2(S.px_), "还没到，先等" if S.px_ < en_ else "已经在这一带"))
                zh3 += "按 %s美元本金、这笔最多亏 0.25%%，空 %s %s。" % ("%g 万" % (cap_ / 10000.0), n1, u_)
                zh3 += "要是拿三成仓（%s美元，约 %s %s）去空：碰到止损亏约 %d 美元；要是隔夜再跳空高开 5%%，亏约 %d 美元，所以不建议这么重。" % (
                    "%g 万" % round(cap_ * 0.3 / 10000.0, 2), n3, u_, round(n3 * (st_ - en_)), round(n3 * (st_ * 1.05 - en_)))
                if S.lang not in ("both", "en"):
                    acc_ = "%g 万美元的账户" % (cap_ / 10000.0)
                    zn_ = "%s～%s" % (r2(min(zone)), r2(max(zone))) if len(zone) == 2 and stp and stp[0] > min(zone) else "%s 附近" % r2(en_)
                    zh3 = "\n".join([
                        ("**可以做空，但别现在空，等它涨上去再说。**现价 %s。" if S.px_ < en_ else "**价格已经到了可以做空的位置，等它涨不动了再空。**现价 %s。") % r2(S.px_), "",
                        "**先知道这几样：** 做空币一般用合约，要付资金费，还可能被强制平仓；亏损没有上限；半夜也会突然拉一大截。只用一倍，别加杠杆。" if S.coin else "**先知道这几样：** 做空要开保证金账户，借股票要付利息；亏损没有上限；出个好消息，可能一开盘就跳过你的止损。", "", "**怎么做**",
                        ("- **在哪空：** 等它涨到 %s，看 1 小时图，涨不动了、开始往下走，再开空。" if S.px_ < en_ else "- **在哪空：** 就在 %s，看 1 小时图，涨不动了、开始往下走，再开空。") % zn_,
                        "- **空多少：** %s，空 %s %s。" % (acc_, n1, u_),
                        "- **止损：** 涨到 %s 就平掉，大约亏 %s 美元。" % (r2(st_), _m0(n1 * (st_ - en_))) + ("这是先估的。真冲过又收回来以后，改放在那次冲高的最高点上面一点，再问我一遍，我重算股数。" if sfp_ else ""),
                        ("- **赚了怎么办：** 跌到 %s 先平一半，剩下的把止损放到你开空的价。" % r2(tg_)) if tg_ else "- **赚了怎么办：** 下面暂时没有明确的目标，跌一段就先平一半。",
                        "", "**什么时候放弃：** 收盘价涨过 %s，就不空了。" % r2(off_),
                        "", "**别做太重：** 要是拿三成的钱（%s %s）去空，碰到止损亏约 %s 美元；万一突然涨 5%%，亏约 %s 美元。" % (n3, u_, _m0(n3 * (st_ - en_)), _m0(n3 * (st_ * 1.05 - en_))),
                        "", "**记住一句：** 做空最多赚一倍，亏起来没有底，所以仓位要小。"])
                    if sfp_:
                        zh3 = _re.sub(r"\*\*(?:可以做空，但别现在空|价格已经到了可以做空的位置)[^*]*\*\*", "**现在别空。等它冲过 %s、又跌回来，才空。**" % r2(en_), zh3, count=1)
                        zh3 = _re.sub(r"- \*\*在哪空：\*\*[^\n]*", "- **在哪空：** 先让它冲过前高 %s，再看 1 小时图：收盘又跌回 %s 下面，说明上面没人接，才在 %s 附近开空。没冲过去，或者冲过去站住了，都不空。" % ((r2(en_),) * 3), zh3, count=1)
                        zh3 = zh3.replace("**什么时候放弃：** 收盘价涨过 %s，就不空了。" % r2(off_), "**什么时候放弃：** 日线收盘价涨过 %s，说明是真突破，就不空了。" % r2(off_))
                        zh3 = zh3.replace("\n\n**别做太重：**", "\n\n**为什么等假突破：** 前高上面堆着很多人的止损。冲上去把它们扫掉、又站不住，才说明买的人用完了。这是常用的做法，我们还没测出它稳定赚钱，所以量要小。\n\n**别做太重：**")
                if S.need == "short":
                    # V0.29.6：只留这张单子要用的。原来把「这一段反弹已失效、没有进场位」一起返回，小星就照那句说「现在没有位置」，单子整段不写（《1513》0/3）
                    keep = S.out if S.p.get("full") else {k: v for k, v in S.out.items() if k in ("现价", "数据到", "ATR14", "日线行情", "主做") or k.startswith(("大周期体检", "位置一行"))}
                    S.out = {"做空条件单（回答就写这一段，价位、股数、亏多少一个不少，数不许改）": {"中文": zh3}, **keep}
                else:
                    S.out["只有他问的是做空才用：做空条件单（整段照写，数不许改）"] = {"中文": zh3}
    except Exception:
        pass


def _a3_计划一句话(S):
    try:
        S.out["位置一行（和别的票比强弱时每只各说这一行）"] = _where(S.full, str(S.p.get("symbol") or "").upper())
    except Exception:
        pass
    try:                                      # v0.9：两种走法压成一句，放在最前面；首次回答这只票，这句里的价位都要写出来
        if S.need in ("", "buy", "stop"):
            lp = ((S.full.get("计划") or {}).get("long") or {})
            six = _first(lp, "照这六行排")
            dead = _first(lp, "🔴 这一段已经失效")
            bo_ = _first(S.out, "第二种走法")
            S.sp = _bounce_ok(S.full) if any(k.startswith("下跌行情里") for k in S.out) else None
            if S.sp:                            # 下跌行情里只留逆势单这一份，正常的等回踩计划不再并排给（两份数会打架）
                six = None
            if isinstance(six, dict):         # V0.30.51：这一段涨势太小，止损离买价不到半天的波动（PTC 只有 0.4%，《1634》13），平常晃一下就扫掉，不给
                S.n5 = lambda t: [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", _re.split(r"[（，,]", str(t))[0])]
                S.z5, S.s5, S.t5 = S.n5(six.get("等待区"))[:2], S.n5(six.get("止损"))[:1], S.n5(six.get("第一目标"))[:1]
                if len(S.z5) == 2 and S.s5 and S.t5 and 0 < max(S.z5) - S.s5[0] < 0.5 * float(S.full.get("ATR14") or 0):
                    S.full["_thin"] = {"买点": r2(max(S.z5)), "止损": r2(S.s5[0]), "第一目标": r2(S.t5[0]), "_小": 1}
            if _pinned(S.full, S.p):
                S.sp, S.full["_thin"] = None, {"买点": r2(_px(S.full)), "止损": r2(_px(S.full)), "第一目标": r2(_px(S.full)), "_钉": 1}
            th_ = S.full.get("_thin") if not S.sp else None
            if th_:
                six = dead = None
            S.full["_six"], S.full["_sp"] = six, S.sp
            zs, es = [], []
            if th_:
                zs.append("先别买：价格几乎不动，多半是正在被收购，涨不上去了。" if th_.get("_钉") else "现在没有好买点：最近这一小段涨得太少，止损只能放得很近，平常晃一下就被扫掉。" if th_.get("_小") else "现在别买，不划算：它还在跌，就算等到下面的 %s 再买，涨到 %s 每股%s赚 %s，错了每股要亏 %s，赚头太薄。" % (th_["买点"], th_["第一目标"], "只" if th_["第一目标"] - th_["买点"] < th_["买点"] - th_["止损"] else "能", r2(th_["第一目标"] - th_["买点"]), r2(th_["买点"] - th_["止损"])))
                es.append("Do not buy now: even waiting for %s, the first target %s pays only %s a share against %s at risk." % (th_["买点"], th_["第一目标"], r2(th_["第一目标"] - th_["买点"]), r2(th_["买点"] - th_["止损"])))
                if isinstance(S.out.get("计划"), dict):
                    S.out["计划"] = {k: v for k, v in S.out["计划"].items() if k != "long"}
                    if not S.out["计划"]:
                        S.out.pop("计划")
                for S.k in [k for k in S.out if k.startswith("下跌行情里")]:
                    S.out.pop(S.k)
            if isinstance(six, dict):
                cut = lambda t: _re.split(r"[（，,]", str(t))[0].strip()
                zs.append(_plan_full(S.full, six, S.p) or "等回踩：等 %s 一带，1 小时线跌不动了、开始往上走再进，止损 %s，第一目标 %s；%s。" % (six.get("等待区"), cut(six.get("止损")), cut(six.get("第一目标")), six.get("什么算错")))
                nums = _re.findall(r"[0-9]+(?:\.[0-9]+)?", str(six.get("等待区")))
                es.append("Pullback: wait for %s, enter on a 1-hour reversal signal, stop %s, first target %s." % (" to ".join(nums[:2]), cut(six.get("止损")), cut(six.get("第一目标"))))
            if S.sp:
                S.out["他要是照支撑位抢反弹那份买了（成交价高一点也算），止损就用这一条，不换成保护线"] = _drop_line(S.sp["买点"], S.sp["止损"], True) + "止损 %s，日线收盘跌破就走，不补仓；第一目标 %s，到了先卖一半，剩下的止损挪到买入价。" % (S.sp["止损"], S.sp["第一目标"])
                _n = next((x[1] for x in (_first(S.full, "下方支撑") or []) if abs(float(x[0]) - float(S.sp["买点"])) < 0.011 * float(S.sp["买点"]) and isinstance(x[1], (int, float))), None)
                try:
                    _c = float(S.p.get("capital") or 100000)
                except Exception:
                    _c = 100000.0
                _q = int(min(_c * 0.0025 / (S.sp["买点"] - S.sp["止损"]), _c * 0.125 / S.sp["买点"])) if S.sp["买点"] > S.sp["止损"] else 0
                zs.append("等支撑（逆势单，仓位减半）：等 %s 附近，1 小时线跌不动了、开始往上走再进，止损 %s（这种单子看日线收盘，盘中刺破不算），第一目标 %s。" % (S.sp["买点"], S.sp["止损"], S.sp["第一目标"]) + ("为什么等这里：前面有 %d 次跌到这附近就止住了。" % _n if _n and _n >= 2 else "为什么等这里：这是下面最近的一道支撑。")
                          + ("按 %s美元本金，买 %d 股，错了亏约 %d 美元。" % ("%g 万" % (_c / 10000.0), _q, round(_q * (S.sp["买点"] - S.sp["止损"]))) if _q > 0 else ""))
                es.append("At support (counter-trend, half size): wait for %s, enter on a 1-hour reversal signal, stop %s, first target %s." % (S.sp["买点"], S.sp["止损"], S.sp["第一目标"]))
                if isinstance(S.out.get("计划"), dict) and "long" in S.out["计划"]:      # 相反的那段「没有等待区、止损、目标」不再一起返回
                    S.out["计划"] = {k: v for k, v in S.out["计划"].items() if k != "long"}
                    if not S.out["计划"]:
                        S.out.pop("计划")
            elif isinstance(dead, dict):
                zs.append("等回踩：" + str(dead.get("中文", "")))
                es.append("Pullback: " + str(dead.get("English", "")))
            if isinstance(bo_, dict):
                zs.append("非要追突破：日线收盘站上 %s 才算，先上一半，止损 %s，第一目标 %s，另一半等回踩 %s 不破再加。" % (bo_["突破位"], bo_["止损"], bo_["第一目标"], bo_["突破位"]))
                es.append("Breakout: only on a daily close above %s; half size first, stop %s, first target %s, the other half on a retest of %s that holds." % (bo_["突破位"], bo_["止损"], bo_["第一目标"], bo_["突破位"]))
            if isinstance(six, dict):
                S.out["他要是照等回踩那份计划买了（成交价高一点也算），止损就用这一条，不换成保护线"] = "止损 %s，盘中跌到就走；第一目标 %s，到了先卖一半，剩下的止损挪到买入价。" % (cut(six.get("止损")), cut(six.get("第一目标")))
                try:
                    _z = [float(x) for x in _re.findall(r"[0-9]+(?:\.[0-9]+)?", str(six.get("等待区")))[:2]]
                    _s = float(_re.findall(r"[0-9]+(?:\.[0-9]+)?", cut(six.get("止损")))[0])
                    S.out["照计划买了以后，他问跌 5%、10% 怎么办（照这句说）"] = _drop_line(max(_z), _s, False)
                except Exception:
                    pass
            if isinstance(bo_, dict):
                S.out["他要是照突破那份计划买了，止损就用这一条，不换成保护线"] = "止损 %s，盘中跌到就走；第一目标 %s，到了先卖一半，剩下的止损挪到买入价。" % (bo_["止损"], bo_["第一目标"])
            up_ = _first(S.out, "转强提醒")
            S.m_ = _re.search(r"站回 ([0-9]+(?:\.[0-9]+)?) 上方", " ".join(zs)) if isinstance(dead, dict) and not S.sp else None
            if isinstance(up_, dict) and S.m_:      # 走坏了的那种已经有一条「站回 × 再重新看」，不再给第二条线
                S.k_ = next(k for k in S.out if k.startswith("转强提醒"))
                S.out[S.k_] = {"转强线": r2(float(S.m_.group(1)))}
                up_ = None
            if isinstance(up_, dict):
                zs.append(up_["中文"]); es.append(up_["English"])
            if zs:
                if not isinstance(six, dict) and not S.sp and not isinstance(dead, dict) and not th_ and S.need != "stop":
                    zs.insert(0, "现在没有合适的买点，先等。")
                tl_ = _trend_line(S.full)
                if tl_ and S.need != "stop":
                    zs.insert(0, tl_)
                say_, say_en = None, None
                if S.lang == "en" and S.need != "stop" and not isinstance(bo_, dict):
                    S.w_ = _first(S.out, "转强提醒")
                    say_en = _say_plan_en(S.full, six, S.sp, dead, S.p, _n if S.sp else None, (S.w_ or {}).get("转强线") if not isinstance(dead, dict) or S.sp else None)
                if S.lang not in ("both", "en") and S.need != "stop" and not isinstance(bo_, dict):      # 单只、中文：分块写好的整份（Lin 12-24）
                    S.w_ = _first(S.out, "转强提醒")
                    say_ = _say_plan(S.full, six, S.sp, dead, dict(S.p, _coin=1) if S.coin else S.p, _n if S.sp else None, (S.w_ or {}).get("转强线") if not isinstance(dead, dict) or S.sp else None)
                fl_ = _firm_line(S.data, str(S.p.get("symbol", "")).upper(), _px(S.full)) if say_ and not S.coin else ""
                if fl_:
                    S.i_ = next((say_.index(x) for x in ("\n\n**怎么买**", "\n\n**真想买，这么做**", "\n\n前面那一波", "\n\n**要是直接") if x in say_), len(say_))
                    say_ = say_[:S.i_] + "\n\n**公司：** " + fl_ + say_[S.i_:]
                if say_ or say_en:
                    for S.k in [k for k in S.out if k.startswith("转强提醒")]:
                        S.out[S.k] = {"转强线": S.out[S.k].get("转强线")}
                    if isinstance(S.out.get("计划"), dict) and isinstance(S.out["计划"].get("long"), dict):
                        S.out["计划"]["long"] = {k: v for k, v in S.out["计划"]["long"].items() if not k.startswith(("必须原样写进", "照这六行排", "要讲到的意思", "计划六样") + (() if S.p.get("capital") else ("仓位",)))}
                S.out = {("计划一句话（回答就照这个写：分段、分行、每个数字都照抄，不改写成一整段；用户另外问的，前后各加一两句）" if (say_ or say_en) else "计划一句话（第一次回答这只票，这里的每个价位都要写进正文；数不许改）"): {"中文": say_ or "".join(zs), "English": say_en or " ".join(es)}, **S.out}
    except Exception:
        pass
    S.cb = None


def _a4_币和图(S):
    if S.coin:
        try:
            S.cb = _coin_block(S.full, S.out, S.p.get("capital") or (None if S.coins else 100000), S.coins, S.cost)
            if S.cb and S.assumed:
                S.cb["中文"] = str(S.cb.get("中文", "")).replace("你手里 1 枚", "没说有几枚，先按 1 枚算（你的不一样就按比例换）")
                S.cb["English"] = str(S.cb.get("English", "")).replace("You hold 1 coins", "No amount given, so per 1 coin")
            if S.cb and S.coins and S.lang not in ("both", "en"):
                S.s_ = _say_coin(S.cb.get("手里的"), S.cost, _px(S.full), S.assumed)
                if S.s_:
                    S.out = {"回答就照这个写（分段、分行、每个数字都照抄）": S.s_, **{k: v for k, v in S.out.items() if not k.startswith("计划一句话")}}
                    S.cb.pop("中文", None)
            if S.cb and not S.coins and S.lang not in ("both", "en") and any(k.startswith("计划一句话（回答就照这个写") for k in S.out):
                S.cb = {"现金上限": S.cb.get("现金上限")} if S.cb.get("现金上限") else None      # 买多少枚已经写在整份计划里，不再给第二份话
            if S.cb and S.lang not in ("both", "en") and next(iter(S.out), "").startswith(("回答就照这个写", "计划一句话（回答就照这个写")):
                S.out = {**S.out, "币的数量和动作（按枚算好了，可以是小数；回答用这里的数，不用别处写「股」的数）": S.cb}
            elif S.cb:
                S.out = {"币的数量和动作（按枚算好了，可以是小数；回答用这里的数，不用别处写「股」的数）": S.cb, **S.out}
        except Exception:
            pass
    try:                                      # v0.11：数据没取全的提醒，改成一句人话、放最后，不报根数
        for S.k in [k for k in S.out if k.startswith("数据提醒")]:
            S.out.pop(S.k)
            S.out["数据提醒（放在回答最后，说这一句就够）"] = {"中文": "这次拿到的行情比平时少几天，价位可能略有出入。", "English": "A few days of price history were missing this time, so the levels may be slightly off."}
    except Exception:
        pass
    S.chart = None if (S.need not in ("", "buy", "stop")) else _chart_plan(S.full, S.out, S.hold, dict(S.p, side="short") if S.need == "short" else S.p, S.cost, S.short_cost, S.data, S.assumed, S.coins, S.cb)


def _a5_整份挪前面(S):
    try:                                      # V0.30.9：《1550》META、QQQ 那两题：返回里最前面是买入计划，它就缩成一句；整份挪到最前面
        K_ = "回答就照这个写（分段、分行、每个数字都照抄）"
        S.s_ = _say_add(S.full, S.shares, S.cost, S.cash_, S.p.get("account_value") or S.p.get("capital"), S.assumed, S.want_) if S.add_ and not S.coin and S.lang not in ("both", "en") else None
        if S.s_ and "先减：" in S.s_:
            S.nx_ = _next_open(last=((((_as_data(S.data) or {}).get("market") or {}).get("bars") or [{}])[-1] or {}).get("date"))
            if S.nx_:
                S.s_ = S.s_.replace("\n\n**记住一句：**", "\n\n**什么时候能动手：** " + S.nx_ + "\n\n**记住一句：**")
        if S.s_:
            S.out = {K_: S.s_, **{k: v for k, v in S.out.items() if k in ("现价", "数据到", "日线行情") or k.startswith(("位置一行", "上方阻力", "下方支撑"))}}
        elif S.hold and S.lang != "both":
            S.s_ = S.hold.get(K_) if S.lang != "en" else S.hold.get("English")
            if S.s_:
                S.out = {K_: S.s_, **{k: ({a: b for a, b in v.items() if a not in (K_, "中文", "English")} if isinstance(v, dict) and k.startswith(("持仓动作", "已经拿着多单")) else v) for k, v in S.out.items() if not k.startswith("计划一句话")}}
        elif S.need == "levels" and S.lang not in ("both", "en"):
            S.s_ = _say_levels(S.full)
            if S.s_:
                S.out = {K_: S.s_, **{k: v for k, v in S.out.items() if not k.startswith("只有他问的是做空")}}
    except Exception:
        pass
    S.out = _free(S.out)
    try:                                      # v0.5：仓位那句里的「按现价」也只认日线收盘那一个
        px = _px(S.full); cap = float(S.p.get("capital") or 0)
        if px > 0:
            S.out = _one_px(S.out, px, int(cap // px) if cap > 0 else 0, S.full.get("最新收盘"))
            try:                              # v0.18：5 分钟线最后一根的价也换掉（做空那套里漏过一次）
                _i5 = ((S.data or {}).get("intraday") or {}).get("bars") or []
                if _i5:
                    S.out = _one_px(S.out, px, 0, _i5[-1].get("close"))
            except Exception:
                pass
    except Exception:
        pass
    try:                                      # V0.30.27：整份话里只有价没有日期，小星把盘中价说成前一天收盘（《1569附2》）
        import re as _rs, datetime as _dts
        q_ = S.full.get("最新报价") or {}
        S.w_ = ""
        if q_.get("时间"):
            try:
                d_ = _dts.datetime.fromisoformat(str(q_["时间"]).replace("Z", "+00:00"))
                if d_.tzinfo:
                    d_ = d_.astimezone(_dts.timezone(_dts.timedelta(hours=8)))
                    S.w_ = "北京时间 %d 月 %d 日 %02d:%02d" % (d_.month, d_.day, d_.hour, d_.minute)
                    try:                          # V0.33.42：小星自己换算美东，11:44 写成 10:44，程序给
                        from zoneinfo import ZoneInfo as _Z9
                        e_ = d_.astimezone(_Z9("America/New_York"))
                        S.w_ += "，美东 %d 月 %d 日 %02d:%02d" % (e_.month, e_.day, e_.hour, e_.minute)
                    except Exception:
                        pass
                    S.w_ += " 的价"
                else:
                    S.w_ = "%d 月 %d 日的最新价" % (d_.month, d_.day)
            except Exception:
                S.w_ = ""
        elif S.full.get("数据到"):
            y_, S.m_, dd_ = str(S.full["数据到"])[:10].split("-")
            S.w_ = "%d 月 %d 日的价" % (int(S.m_), int(dd_))
        if S.w_:
            for k0 in [k for k in S.out if k.startswith(("回答就照这个写", "计划一句话"))][:1]:
                fx_ = lambda s: _rs.sub(r"(现价 [0-9.,]+)(?=[。，；])", lambda z: z.group(1) + "（" + S.w_ + "）", s, count=1)
                if isinstance(S.out[k0], str):
                    S.out[k0] = fx_(S.out[k0])
                elif isinstance(S.out[k0], dict) and isinstance(S.out[k0].get("中文"), str):
                    S.out[k0]["中文"] = fx_(S.out[k0]["中文"])
    except Exception:
        pass
    if S.lang != "both":                        # v0.16：没说语言就只留中文（返回的东西短一半）；要英文传 lang=en；多只脚本内部用 both
        S.out = _only_lang(S.out, "en" if S.lang == "en" else "zh")
    try:                                      # V0.30.40：数字留着，小星会自己写成「300 股全卖」，跟先卖的那一半加起来超过手里的
        def _w_all(x):
            if isinstance(x, dict):
                return {k: ("手里剩多少卖多少" if k == "全走" else _w_all(v)) for k, v in x.items()}
            return [_w_all(v) for v in x] if isinstance(x, list) else x
        if not S.raw_:
            S.out = {k: (v if k == "chart_plan" else _w_all(v)) for k, v in S.out.items()}
        if S.dy_ >= 3 and not S.raw_ and S.lang not in ("en", "both"):
            k7 = next(iter(S.out), "")
            if isinstance(S.out.get(k7), str) and "长期" in S.out[k7][:400]:
                S.out[k7] += "\n\n这只一年分红约 %.1f%%，我按长期拿给你算的。只想做几天到几周，说一声，我换一套。" % S.dy_
    except Exception:
        pass


def _a6_按他是谁(S):
    try:                                      # V0.30.44：说了自己是谁，按这个人给
        try:
            if S.wp_ and float(S.wp_) > 25 and _sym9(S.p) not in _BROAD9 | _BOND9 and S.need == "buy" and not S.hold and S.who9_ != "retire":
                S.who9_ = "heavy%g" % float(S.wp_)
                rh_ = _MAIN9(S.data, {"symbol": S.p.get("symbol"), "need": "stop", "shares": 100, "lang": "zh", "_raw": 1})
                mh_ = _re.search(r"收盘(?:价)?低于 ([\d.]+)", str(rh_))
                S.p["_hline"] = mh_.group(1) if mh_ else None
        except Exception:
            pass
        if (S.who9_ in ("retire", "busy", "fear") or S.who9_.startswith("heavy")) and S.need == "buy" and not S.stage_ and not S.raw_ and not S.coin and S.lang not in ("en", "both"):
            kw_ = next(iter(S.out), "")
            vw_ = S.out.get(kw_)
            sw_ = _say_who(S.who9_, S.full, S.p, vw_.get("中文") if isinstance(vw_, dict) else vw_)
            if sw_:
                S.only9_ = S.who9_ != "busy"      # V0.30.49：退休、重仓的，短线那套整个不给看，看得到 3 遍就有 1 遍加进去（《1620附》七）
                S.out = {"回答就照这个写（分段、分行、每个数字都照抄；只写这一份，不再另加买入区、股数、目标价）": sw_, **{k: v for k, v in S.out.items() if k != kw_ and not (S.who9_ != "busy" and k == "chart_plan")}}
    except Exception:
        pass
    try:
        if S.who9_ == "scared" and S.hold and not S.raw_ and not S.coin and S.lang not in ("en", "both"):
            s9_ = _say_scared(S.hold)
            if s9_:
                kw_ = next(iter(S.out), "")
                S.out = {"回答就照这个写（分段、分行、每个数字都照抄；只写这一份）": s9_, **{k: v for k, v in S.out.items() if k != kw_}}
                S.chart = None
    except Exception:
        pass
    try:                                      # V0.30.40：问「走到哪一步」，最前面换成那一份
        if S.stage_ and S.lang not in ("en", "both") and not S.raw_:
            k8 = next(iter(S.out), "")
            v8 = S.out.get(k8)
            s8 = _say_stage(S.full, S.data, S.p, v8.get("中文") if isinstance(v8, dict) else v8)
            if s8:
                S.out = {"回答就照这个写（分段、分行、每个数字都照抄）": s8, **{("买入计划（追问才用）" if k == k8 else k): v for k, v in S.out.items()}}
    except Exception:
        pass
    try:                                      # V0.30.39：追问「我是长期拿的」不重跑程序，所以长期那份每次都备好
        if S.lang not in ("en", "both") and not S.raw_ and not S.coin and not S.full.get("_long") and S.need in ("", "buy", "stop", "levels") and S.short_cost in (None, ""):
            q9 = dict(_as_params(S.params), horizon="long", _raw=1)
            if not S.hold and S.need != "stop":
                q9.update(need="buy")
            r9 = _MAIN9(S.data, q9)
            v9 = next(iter(r9.values()), None)
            v9 = v9.get("中文") if isinstance(v9, dict) else v9
            if isinstance(v9, str) and "长期拿" in v9[:20]:
                S.out["他说「我是长期拿的」「拿几年」「吃分红」「不想被洗出去」，就换成这份整份写（数字照抄），不用上面那份短线的"] = v9
    except Exception:
        pass


def _a7_备着追问(S):
    try:                                      # V0.30.48：「我照计划买了 100 股，止损放哪」次次只回两行，价没到过也不说（工单 C-1225-55、65）
        if S.need == "buy" and S.lang not in ("en", "both") and not S.raw_ and not S.coin and not S.hold:
            k5 = str(S.out.get(next(iter(S.out), "")) or "")
            S.z5 = _re.search(r"(?:等它跌到|就在) ([\d.]+)～([\d.]+)", k5) or _re.search(r"等它跌到 ([\d.]+)()", k5)
            S.s5, S.t5 = _re.search(r"(?:跌到|收盘价低于) ([\d.]+) 就卖", k5), _re.search(r"涨到 ([\d.]+) 先卖一半", k5)
            if S.z5 and S.s5 and S.t5:
                p5, top5 = _px(S.full), max(float(x) for x in S.z5.groups() if x)
                far5 = p5 > top5 * 1.003
                S.n5 = _re.search(r"买 ([1-9]\d*) 股", k5)
                e5 = top5 - float(S.s5.group(1))
                S.out[_BY5] = "\n".join([
                    ("**止损放在 %s，跌到就全卖。先核一下买价：现价 %s，还没跌到计划里的 %s，你实际是多少钱买的？**" % (S.s5.group(1), r2(p5), r2(top5))) if far5 else "**止损放在 %s，跌到就全卖。**现价 %s，按计划价 %s 算，现在每股%s %s。" % (S.s5.group(1), r2(p5), r2(top5), "赚" if p5 >= top5 else "亏", r2(abs(p5 - top5))), "",
                    "- **止损：** 跌到 %s，手里剩多少全卖。" % S.s5.group(1), "- **往上：** 涨到 %s，手里的先卖一半，剩下的把止损提到你的买入价。" % S.t5.group(1)] + (["- **买了多少：** 计划是 %s 股。按计划价买、跌到止损，每股亏约 %s 美元，100 股约亏 %s 美元。比计划多的，现在就减回 %s 股，后面都按减完的算。" % (S.n5.group(1), r2(e5), "{:,}".format(int(round(e5 * 100))), S.n5.group(1))] if S.n5 and e5 > 0 else []) + ["",
                    "**告诉我买价，** 我给你算准现在赚亏多少、这条止损还合不合适。" if far5 else "**告诉我实际买价，** 我把赚亏算准。"])
    except Exception:
        pass
    try:                                      # V0.30.43：他顶两句，止损线和占比提醒不能跟着没了
        if S.hold and S.lang not in ("en", "both") and not S.raw_ and not S.coin:
            k_a, k_b = _say_keep(S.hold)
            if k_a:
                S.out["他说「我不想卖」「舍不得」「再等等」，就照这份整份写；那条线不许改成「复查」「再看看」"] = k_a
                S.out["他说「那我全卖了行不行」，就照这份整份写"] = k_b
    except Exception:
        pass
    try:                                      # V0.30.35：追问「怎么算出来的」有整份可照写
        if S.lang not in ("en", "both") and not S.raw_ and S.need != "short" and S.short_cost in (None, ""):
            S.k9 = next(iter(S.out), "")
            wy_ = _say_why(S.full, S.data, S.p, S.coin, str(S.out[S.k9]) if (S.hold or S.add_ or S.cb) and S.k9.startswith("回答就照这个写") and S.coins != 0 and S.need == "stop" else "")
            if wy_:
                S.out["他追问「这几个价怎么算出来的」「为什么是这个价」「讲细一点、专业一点」，就照这份整份写（分段、算式、每个数字都照抄，不缩短）"] = wy_
    except Exception:
        pass


def _a8_收成一份(S):
    try:                                      # V0.30.12：只把整份答案摆在外面，其余收进一格；原来几十个数和句子摊在一起，它就自己挑一句说（《1550》4/4、V0.30.11 4/4）
        S.k_ = next(iter(S.out), "")
        if S.lang != "both" and not S.raw_ and S.k_.startswith(("回答就照这个写", "计划一句话（回答就照这个写")) and S.out[S.k_]:
            v_ = S.out.pop(S.k_)
            v_ = (v_.get("中文") or v_.get("English") or v_) if isinstance(v_, dict) else v_
            if len(_RK) > 1 and S.need == "buy" and not S.only9_ and isinstance(v_, str) and "没查到" not in v_ and S.lang not in ("en", "both"):
                v_ = _re.sub(r"((?:买多少|买几股)：\*\* [^\n]*?买 [1-9]\d* 股。)", r"\1大盘的数这次没取到，稳一点，先按平时一半买。", v_, count=1)
            try:                              # V0.30.56：没买点的也写手里有的跌破哪走（工单 C-1225-61、70）
                if S.need == "buy" and not S.only9_ and not S.stage_ and not S.coin and not S.hold and S.lang not in ("en", "both") and isinstance(v_, str) and v_.startswith(("**现在没有", "**现在先别买", "**现在别买")) and "已经拿着" not in v_:
                    rh9_ = _MAIN9(S.data, {"symbol": S.p.get("symbol"), "need": "stop", "shares": 100, "lang": "zh"})
                    mh9_ = _re.search(r"收盘(?:价)?低于 (\d+(?:\.\d+)?)", str(rh9_.get(next(iter(rh9_)))))
                    if mh9_:
                        ln9_ = "**已经拿着的：** 早就买了的，收盘低于 %s，剩多少全卖，没破就先拿着。照上面新买的，只看上面那条止损。\n\n" % mh9_.group(1)
                        v_ = v_.replace("**记住一句：**", ln9_ + "**记住一句：**", 1) if "**记住一句：**" in v_ else v_ + "\n\n" + ln9_.strip()
            except Exception:
                pass
            try:                              # V0.30.57：没买点的，两样并成挨着的两行、放最前面（《1620附》十二：放在后面 5 遍里 3 遍被小星删掉）
                if isinstance(v_, str) and S.need == "buy" and "**要是真涨过去了，这么做**" in v_:
                    n_ = r"(\d+(?:\.\d+)?)"
                    u_ = _re.search(r"等它跌回 %s 附近.*?\*\*买多少：\*\* (.*?)，买 (\d+) 股.*?收盘低于 %s 就卖，大约亏 ([\d,]+) 美元.*?涨到 %s 先卖一半" % (n_, n_, n_), v_, _re.S)
                    h_ = _re.search(r"\*\*已经拿着的：\*\* (.*?)(?:\n|$)", v_)
                    if u_:
                        two_ = "**怎么做**\n- **还没买的：** 先不买。收盘涨过 %s，也别当天追；等它跌回 %s 附近、跌不动了，再买 %s 股（%s）。收盘低于 %s 就卖，大约亏 %s 美元；涨到 %s 先卖一半。" % (u_[1], u_[1], u_[3], u_[2], u_[4], u_[5], u_[6])
                        if h_:
                            two_ += "\n- **已经拿着的：** " + h_[1]
                        S.w_ = _re.sub(r"\n\n\*\*要是真涨过去了，这么做\*\*.*?按新的走势重算。", "", v_, flags=_re.S)
                        S.w_ = _re.sub(r"\n\n\*\*什么时候再看：\*\* [^\n]*", "", S.w_)
                        S.w_ = _re.sub(r"\n\n\*\*已经拿着的：\*\* [^\n]*", "", S.w_)
                        S.a_, _, S.b_ = S.w_.partition("\n\n")
                        v_ = S.a_ + "\n\n" + two_ + "\n\n" + S.b_
            except Exception:
                pass
            if S.need == "buy" and not S.hold and _sym9(S.p) in _BOND9 and isinstance(v_, str) and v_.startswith("**可以拿，但它是放钱"):
                S.only9_ = True                 # V0.30.74：SGOV 写好的那份是对的，小星却从后面的数里另拼了买点止损（《1663》C 段第 21 句）
            if S.long_ and S.need == "buy" and not S.hold and not S.stage_ and not S.coin and isinstance(v_, str) and v_.startswith("**长期拿，就分三次买"):
                S.only9_ = True                 # V0.30.80（《1685》新测试-1）：长期那份旁边还带着「下跌行情里问能不能买……第一句放最前面」，台积电两套拼在一起：等 317.89 买，跌破 318.01 又要卖
            if S.only9_:
                S.out = {"回答就照这个写（分段、分行、每个数字都照抄；只写这一份，不再另加买入区、股数、目标价）": v_, "追问才看（第一次回答不用，别从这里挑句子另写）": {k: v for k, v in S.out.items() if k.startswith(("现价", "数据到", "日线行情", "大周期"))}}
                S.chart = None
            else:
                if isinstance(v_, str) and "- **还没买的：**" in v_:      # V0.30.59：老规矩「不许写等回到 ×× 再买」把刚写好的两行又拦掉了，小星照规矩删（《1620附》十三，新测试-1 查出）
                    S.out = _rm9(S.out)
                b5_ = S.out.pop(_BY5, None)         # V0.30.59：「照计划买了」那份埋在追问格里没人看（V0.30.57 考 0/5），拿到外面，紧跟整份答案
                S.out = {"回答就照这个写（分段、分行、每个数字都照抄；他问得再短、再窄，也整份发，一行都不删）": v_, **({_BY5: b5_} if b5_ else {}), "追问才看（第一次回答不用，别从这里挑句子另写）": S.out}
    except Exception:
        pass


def _a9_新闻财报波动(S):
    try:                                      # V0.31.3：英伟达 12 月财报晚交、内控有重大缺陷，买入计划里一个字没提；联网查到了也不写，因为整份照抄
        if not S.coin and not S.raw_ and not S.stage_ and S.lang not in ("en", "both") and _sym9(S.p) not in _BROAD9 | _BOND9 | _LEV9 and infer_kind(S.p) != "etf" and S.need in ("", "buy", "stop", "add"):
            kn_ = next(iter(S.out), "")
            if isinstance(S.out.get(kn_), str) and str(kn_).startswith("回答就照这个写") and "先知道一件事" not in S.out[kn_]:
                S.a_, S.s_, S.b_ = S.out[kn_].partition("\n\n")
                n9_ = str(S.news_ or "").strip().strip("。")
                if S.news_ is None or n9_.startswith("<"):
                    n9_ = "它最近一个月有没有出事，我这次没查，下单前先看一眼公司公告"
                else:
                    n9_ = _news9(n9_)
                if n9_:
                    S.out[kn_] = S.a_ + "\n\n**先知道一件事：** " + n9_ + "。" + S.s_ + S.b_
    except Exception:
        pass
    try:                                      # V0.32.0
        kp_ = next(iter(S.out), "")
        if not S.raw_ and not S.stage_ and S.lang not in ("en", "both") and S.need in ("", "buy", "stop", "add") and str(kp_).startswith("回答就照这个写") and _sym9(S.p) not in _BOND9:
            S.m_ = _re.search(r"\*\*这次：\*\* 买 (\d+) 股", S.out[kp_])      # V0.32.8：没说手里几股、只说想加 5 股，「平常有多晃」却按 100 股报
            if S.m_ and S.p.get("shares") in (None, ""):
                S.hold = None
            S.m_ = S.m_ or _re.search(r"买 (\d+) 股", S.out[kp_]) or _re.search(r"买多少：\*\* (\d+) 股", S.out[kp_]) or _re.search(r"的单子，(\d+) 股", S.out[kp_])
            S.out[kp_] = _pro(S.out[kp_], S.data, S.full, int(S.hold.get("股数") or 0) if S.hold else int(S.m_[1]) if S.m_ else 0, bool(S.coin))
            try:                              # V0.32.13（学 ChatGPT 的长处）：快出财报要提醒；亏着的，把留多少、差多少钱摆出来让他挑
                import datetime as D9
                if not S.coin and _sym9(S.p) not in _BROAD9 | _LEV9 and infer_kind(S.p) != "etf":
                    bs9 = (((_as_data(S.data) or {}).get("market") or {}).get("bars") or [{}])[-1]
                    em9 = _re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(S.earn_ or ""))
                    add9 = []
                    px9, n9 = _px(S.full), int(S.hold.get("股数") or 0) if S.hold else int(S.m_[1]) if S.m_ else 0
                    if em9:
                        dd9 = (D9.date(*map(int, em9.groups())) - D9.date(*map(int, str(bs9.get("date"))[:10].split("-")))).days
                        if 0 < dd9 <= 21:
                            add9.append("**快出财报了：** %d 月 %d 日" % (int(em9[2]), int(em9[3])) + ("" if S.eok_ else "前后（公司还没正式公布，可能差几天）") + "，还有%s %d 天。那天它可能一开盘就跳过止损，会比算的多亏。" % ("" if S.eok_ else "大约", dd9) + ("离财报三天以内才买的，股数再减一半。" if S.need in ("", "buy", "add") else ("%d 股跳空跌一成，就是约 %s 美元，受不了就提前少留一点。" % (n9, _m0(n9 * px9 * .1)) if n9 else "")))
                    c9 = S.hold.get("成本") or S.p.get("cost") if S.hold else None
                    if S.need == "stop" and c9 and n9 >= 4 and px9 < float(c9) * .9 and not (S.hold or {}).get("占账户比例") and "卖掉一半" not in S.out[kp_] and "先卖一半" not in S.out[kp_].split("\n\n")[0]:
                        h9 = n9 // 2
                        add9.append("**留多少，差在哪**\n\n| 手里留 | 再跌一成 | 涨回一成 |\n|---|---|---|\n" + "\n".join("| %d 股 | 少约 %s 美元 | 多约 %s 美元 |" % (q9, _m0(q9 * px9 * .1), _m0(q9 * px9 * .1)) for q9 in (n9, n9 - h9)))
                    hd9 = S.out[kp_].split("\n\n")[0]
                    if S.hold and not (S.p.get("capital") or S.p.get("account_value") or S.wp_ not in (None, "")) and not S.hold.get("占账户比例") and hd9.startswith(("**先拿着", "**先别急着割")) and "四分之一" not in hd9:
                        S.out[kp_] = S.out[kp_].replace(hd9, hd9 + "\n\n**先对一下它占你多少钱：** 不到账户的四分之一，照下面做；超过了，先减到四分之一，剩下的再照下面做。告诉我账户一共多少钱，我直接算出先卖几股。", 1)
                    if S.swing_ and S.need in ("", "buy") and not S.hold and "**止损：**" in S.out[kp_]:
                        add9.insert(0, ("**拿多久：** 几周到几个月都行。先卖一半以后，剩下的不看日子，只看止损。" if S.mon_ else "**拿多久：** 几天到几周。买进以后，15 个交易日还没涨到先卖一半的价，就走，不管赚亏。我们测的时候就是这么定的。") + (("**过不过财报：** %d 月 %d 日@@出财报。前一天还没涨到先卖一半的价，就先走；已经卖过一半的，剩下的可以留。财报那天可能一开盘就跳过止损。" % (int(em9[2]), int(em9[3]))).replace("@@", "" if S.eok_ else "前后（公司还没正式公布，可能差几天）") if em9 and 0 < dd9 <= 60 else ""))      # 工单 B-1229-14；15 天出自《1641》
                    if S.hold and _too_big(S):
                        add9.insert(0, _too_big(S))
                    if S.hold and S.ts_ not in (None, "") and _try_stop(S, S.ts_):
                        S.out[kp_], add9 = _try_stop(S, S.ts_), []
                    if add9:
                        pa9 = S.out[kp_].split("\n\n")
                        S.k9 = next((i for i, x in enumerate(pa9) if x.startswith(("**它平常有多晃", "**为什么", "**记住一句"))), len(pa9))
                        S.out[kp_] = "\n\n".join(pa9[:S.k9] + add9 + pa9[S.k9:])
            except Exception:
                pass
            if S.hold and isinstance(S.out.get(kp_), str):      # V0.33.28（B-1229-24 ⑤）：第一句塞了六个数，三秒看不懂。先说做什么，再说看哪两个价
                S.out[kp_] = _re.sub(r"^((?:你没说[^\n]*\n\n)?)\*\*(先拿着。|先别急着割，也别加钱。)(涨到 [^*]+?)\*\*([^\n]*)", lambda m: "%s**%s**%s\n\n**看两个价：** %s" % (m[1], m[2], m[4], m[3]), S.out[kp_], count=1)
            if S.full.get("_图上的数"):
                S.out["图上的数（他问均线、RSI、怎么看出来的，才报）"] = S.full["_图上的数"]
    except Exception:
        pass
    try:                                      # V0.30.58：小星自己推开盘时间，说成周六开盘、差一天（工单 B-1226-01）
        no_ = None if S.coin or S.raw_ or S.lang in ("en", "both") else _next_open(last=((((_as_data(S.data) or {}).get("market") or {}).get("bars") or [{}])[-1] or {}).get("date"))
        if no_:
            S.out["下次开盘（说到开盘时间就照抄这句，不自己推）"] = no_
    except Exception:
        pass
    try:                                      # V0.31.0：讲比特币却说「我们试过美股」（《1715》强项卷第 5 题）
        if S.coin:
            k0_ = next(iter(S.out), "")
            if isinstance(S.out.get(k0_), str):
                S.out[k0_] = S.out[k0_].replace("我们试过 2005 到 2021 年的美股：", "这个办法我们拿 2005 到 2021 年的美股试过，币没单独试：").replace("我们试过 2005 到 2021 年的美股，", "这个办法我们拿 2005 到 2021 年的美股试过，币没单独试：")
    except Exception:
        pass


def main(data, params=None):
    """认清他问什么 → 算价位 → 一步步写成答案。每一步各自一个小函数，出错只丢那一步。"""
    S = _S()
    S.data = data
    S.params = params
    try:
        S.p = _as_params(S.params)
        S.p = dict(S.p) if isinstance(S.p, dict) else {}
        S.need = str(S.p.pop("need", "")).lower()
        S.stage_ = S.need == "stage"
        if not S.p.get("_raw"):
            _RK[0] = _risk_now(S.data, S.p.get("symbol"))
        if S.stage_:
            S.need = "buy"
        hz_ = str(S.p.pop("horizon", "")).lower()
        S.long_ = hz_ in ("long", "长期")
        S.mon_ = hz_ in ("months", "month", "几个月")      # V0.33.18：他说了「能拿几个月」，还写「你没说拿多久」
        S.swing_ = S.mon_ or hz_ in ("short", "swing", "短线", "波段")
        S.ts_ = S.p.pop("try_stop", None)
        S.dy_ = _div_yield(S.data) if not hz_ and S.need in ("", "buy") and S.p.get("shares") in (None, "") and S.p.get("cost") in (None, "") and not S.stage_ and not S.p.get("_raw") else 0
        if not hz_ and S.need in ("", "buy") and _sym9(S.p) in _BROAD9 | _BOND9 and S.p.get("shares") in (None, "") and S.p.get("cost") in (None, "") and not S.stage_ and not S.p.get("_raw"):
            S.long_ = True                          # V0.30.53：只问「VTI 能买吗」没人会传长期，落进了短线那套（《1620附》十，新测试-1 的改法）
        if S.dy_ >= 3:                              # V0.30.40：吃分红的票追问「第一只能买吗」，还给了短线那套（《1570附六》③）
            S.long_ = True
        S.who9_, S.only9_ = str(S.p.pop("who", "")).lower(), False
        S.want_ = S.p.pop("add_shares", None)
        S.news_ = S.p.pop("news", None)
        S.earn_ = S.p.pop("earn", None)
        S.eok_ = str(S.p.pop("earn_ok", "")).lower() in ("1", "true", "yes")
        win_p = str(S.p.pop("in_profit", "")).lower() in ("1", "true", "yes")
        try:                                      # V0.30.50：「一大半钱在它身上，还想加」传成 add，没走重仓那份（《1620附》八）
            if S.need == "add" and float(S.p.get("weight_pct") or 0) > 25 and S.p.get("shares") in (None, "") and S.p.get("cost") in (None, "") and not S.p.get("in_profit"):
                S.need = "buy"
        except Exception:
            pass
        S.add_ = S.need == "add"                      # V0.30.11：想补仓、拉低成本（《1557》第 2 段：给了加仓股数，等于没拦住）
        S.cash_ = S.p.pop("cash", None)
        S.wp_ = S.p.pop("weight_pct", None)           # 「差不多是我一半的钱」：直接传 50，账户总额由脚本算
        S.raw_ = bool(S.p.pop("_raw", None))          # 别的脚本来取价位时要原样的，不收进一格
        if S.add_:
            S.need = "stop"
        S.lang = str(S.p.pop("lang", "")).lower()
        S.shares = S.p.pop("shares", None)
        S.cost = S.p.pop("cost", None)
        S.short_cost = S.p.pop("short_cost", None)
        if S.short_cost not in (None, ""):
            S.p["side"] = "short"
        if S.need == "buy" and str(S.p.get("side", "")).lower() == "short":
            S.need = "short"
        S.full = _main(S.data, S.p)
        if isinstance(S.full, dict) and "error" in S.full and str(S.full.get("error", "")).startswith("行情没取全") and not S.p.get("allow_short_data"):
            S.full = _main(S.data, dict(S.p, allow_short_data=True))     # v0.12：行情少几天不拦着，自己按现有的算，最后带一句提醒
        if not isinstance(S.full, dict) or "error" in S.full:
            return S.full
        S.hold = None
        _sym_ = str(S.p.get("symbol") or "").upper().replace("-", "").replace("/", "")
        S.coin = _sym_ in ("BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT") or str(S.p.get("asset_type") or "").lower() == "crypto"
        S.coins = None
        if S.coin and S.shares is not None:           # v0.15：币按「枚」算，可以是小数；不走按整股的那套
            try:
                S.coins = float(S.shares)
            except Exception:
                S.coins = None
            S.shares = None
        try:
            if S.wp_ not in (None, "") and float(S.wp_) > 0 and S.shares not in (None, "") and not (S.p.get("capital") or S.p.get("account_value")):
                S.p["capital"] = float(S.shares) * _px(S.full) / (float(S.wp_) / 100.0)
        except Exception:
            pass
        S.assumed = False                           # V0.30.3：拿着但没说股数，先按 100 股算给他看（盲评 4、5、14 题都被嫌「没说卖几股」）
        if S.shares in (None, "") and S.coins is None and not S.coin and S.short_cost in (None, "") and str(S.p.get("side", "")).lower() != "short" and (S.need == "stop" or S.cost not in (None, "")):
            S.shares, S.assumed = 100, True
        if S.coin and S.coins is None and S.cost not in (None, "") and S.short_cost in (None, "") and str(S.p.get("side", "")).lower() != "short":
            S.coins, S.assumed = 1.0, True             # 币只说了成本：按 1 枚举例
        S.full["_by_plan"] = str(S.p.get("by_plan", "")).lower() in ("1", "true", "yes")
        S.full["_近线"] = (lambda ln, lp_: _near_line(S.data, S.full, ln, lp_)) if not S.coin else None
        S.full["_D"] = [] if S.coin else _dbars(S.data)
        S.full["_swing"] = "几周到几个月" if S.mon_ else S.swing_
        S.full["_long"], S.full["_win"] = S.long_ and not S.coin, win_p
        S.full["_sym9"] = _sym9(S.p)
        S.full["_dy9"] = _div_yield(S.data) >= .3      # V0.30.58：特斯拉没有分红，也叫人「分红被砍就重新看」（工单 B-1226-09）
        S.full["_week"] = _week_line(S.data)
        S.full["_bench"] = _bench_line(S.data) if not S.coin and str(S.p.get("symbol", "")).upper() not in ("SPY", "VOO", "IVV") else ""
        _a1_认持仓(S)
        _a2_做空(S)
        _a3_计划一句话(S)
        _a4_币和图(S)
        _a5_整份挪前面(S)
        _a6_按他是谁(S)
        _a7_备着追问(S)
        _a8_收成一份(S)
        _a9_新闻财报波动(S)
        if S.chart and isinstance(S.full.get("_thin"), dict) and (S.full["_thin"].get("_小") or S.full["_thin"].get("_钉")) and S.need == "buy":
            S.chart = dict(S.chart, plans=[])          # 说了别买，图上也不画买点
        if S.chart and S.need in ("", "buy") and S.chart.get("plans") and not S.hold:      # V0.33.65：「现在别买，这笔不划算」也一样（2019～2021 真行情 865 次里 1 次，ULTA 12-30 碰上）
            v0_ = S.out.get(next(iter(S.out), ""), "")
            v0_ = v0_.get("中文", "") if isinstance(v0_, dict) else v0_
            if str(v0_).startswith(("**现在别买", "**现在没有合适的买点")):
                S.chart = dict(S.chart, kind="none", plans=[])
        if S.chart:
            S.out["chart_plan"] = S.chart
        return S.out
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实告诉用户这次价位没算出来，只讲方向，不要自己编价位。"}


# V0.30.32（《1591》新测试-1）：结果里夹了一个函数，平台转不成文字就整个报错；报了成本没写 need 的每次都中
def _drop_fn(o):
    if isinstance(o, dict):
        return {k: _drop_fn(v) for k, v in o.items() if not callable(v)}
    if isinstance(o, (list, tuple)):
        return [_drop_fn(v) for v in o if not callable(v)]
    return o


_main_v31 = main
_MAIN9 = main


def main(data, params=None):
    p = params
    try:
        q = _as_params(params)
        if isinstance(q, dict) and not q.get("need") and (q.get("cost") or 0) and str(q.get("lang", "")).lower() != "both":
            p = dict(q, need="stop")              # 只说「我 120 买的」，前面没有计划，就当他问「现在怎么办」
    except Exception:
        p = params
    return _drop_fn(_main_v31(data, p))


# V0.30.85（工单 C-1228-08）：问 COIN 能不能抄底，一个字没提比特币。生意跟着币价走的几只，计划后面固定加一段。
_COINY = {"COIN": "它靠大家买卖币收手续费，币价跌、没人交易，它就赚得少", "MSTR": "它手里主要就是比特币，几乎等于借钱买币", "MARA": "它靠挖比特币赚钱，币价跌，挖出来的就不值钱",
          "RIOT": "它靠挖比特币赚钱，币价跌，挖出来的就不值钱", "CLSK": "它靠挖比特币赚钱，币价跌，挖出来的就不值钱", "HUT": "它靠挖比特币赚钱，币价跌，挖出来的就不值钱"}
_main_coiny = main


def main(data, params=None):
    out = _main_coiny(data, params)
    try:
        q = _as_params(params)
        q = q if isinstance(q, dict) else {}
        w = _COINY.get(str(q.get("symbol") or ((data or {}).get("market") or {}).get("symbol") or "").upper())
        k = next(iter(out), "") if isinstance(out, dict) else ""
        if w and k.startswith("回答就照这个写") and str(q.get("need", "")) in ("", "buy") and str(q.get("lang", "")).lower() not in ("en", "both") and isinstance(out[k], str) and "比特币" not in out[k]:
            t = "**跟比特币的关系：** %s。买之前先看一眼比特币，它还在往下走，这只就先别买；你其实是在赌比特币会涨回来。" % w
            j = out[k].rfind("**记住一句：**")
            out[k] = (out[k][:j] + t + "\n\n" + out[k][j:]) if j > 0 else out[k] + "\n\n" + t
    except Exception:
        pass
    return out


# V0.30.85：画图新协议（《1691》《1694》，转换写法来自产品-1《1626附》）。联调那天把 False 改成 True，旧的 chart_plan 就不再返回。
_CHART_NEW = True      # V0.33.98：技术 12-31 说后端画图已上线，开关打开（原来一直关着，聊天里才没图）
_CH_ROLE = dict(entry_zone="entry", entry="entry", stop="stop", protect="stop", exit="stop", target="target",
            reduce="target", cost="cost", strength="reference", breakout="reference")
_CH_NAME = dict(entry_zone="等待区", entry="等的价位", stop="止损", target="第一目标", cost="成本", protect="保护线",
            exit="第二道保护线", reduce="先卖一部分", breakout="突破位", strength="站上转强")
_CH_TITLE = dict(pullback="等回踩", bounce="逆势单，仓位减半", by_plan="照计划买的", holding="早就拿着",
             none="现在没有合适的位置", breakout="突破")
_CH_NOTE = "这次拿到的行情比平时少几天，价位可能略有出入"


def _chart_new(cp, dataset="market", crypto=False):
    if not cp or cp.get("kind") == "short":
        return None
    if cp.get("kind") == "none" or not cp.get("plans"):     # 重新算过，说现在别买：明确清掉旧计划（技术 12-28 定的 action）
        return {"dataset": dataset, "kind": "plan", "action": "clear", "note": "重新算过，现在没有合适的买点，原计划结束"}
    out = []

    def add(l, name=None):
        t = l["type"]
        a = {"type": "line", "price": l["price"]}
        if l.get("price_high") and l["price_high"] != l["price"]:
            a = {"type": "zone", "low": l["price"], "high": l["price_high"]}
        a["role"] = _CH_ROLE[t]
        if t != "cost":
            a["basis"] = "daily_close" if l.get("basis") == "daily_close" else "intraday"
        a["label"] = name or _CH_NAME[t]
        d = l.get("text", "")
        if l.get("basis") == "h1_signal" and "1 小时" not in d:
            d += "，要等 1 小时线止跌"
        if l.get("shares") and not l.get("shares_assumed"):
            d += "，%g %s" % (l["shares"], "枚" if crypto else "股")
        a["description"] = d
        out.append(a)

    for p in cp.get("plans", []):
        for l in p["lines"]:
            add(l, "止损（暂定）" if l["type"] == "stop" and cp["kind"] in ("pullback", "bounce") else None)
    for l in cp.get("watch", []):
        add(l)
    for k, n in (("support", "支撑"), ("resistance", "压力")):
        out += [{"type": "line", "price": x, "role": k, "label": n} for x in cp.get(k, [])]
    c = {"dataset": dataset, "kind": "plan", "title": _CH_TITLE[cp["kind"]], "annotations": out}
    if cp.get("short_data"):
        c["note"] = _CH_NOTE
    return c


# 画图新格式的转换挪到文件最后（V0.33.99）：放在这里，专业版在里面拿不到现价，会悄悄退回普通版


# V0.32.2：同一只英伟达，一遍带了 5 分钟线、一遍没带，给出两套计划（等 128.82～132.09 买／没买点等涨过 142.23）。拿 120 只假行情试，少了分钟线有 51 只换成另一套。单只来问必须带；真取不到才放行，并写明。
_GATE = True
_main_gate = main


def _stack(bs, lo, hi, da, fib=""):
    """V0.33.16（Lin 12-29：只讲 0.5、0.618 太单薄）：同一个位置上叠着几样。全用日线算，一样一句；没有就不写，不凑数。"""
    lo, hi = min(lo, hi), max(lo, hi)
    tl = .3 * da if hi - lo < .1 * da else .02 * da      # V0.33.37（Sophie/Cheyenne 12-29 真人测）：买区 437.16～442.88，把 446.13 也算「叠在这里」，追问才承认不重合
    a, b = lo - tl, hi + tl
    o = [fib] if fib else []
    c = [float(z["close"]) for z in bs]
    hit = lambda v: a <= v <= b
    ma = ["%d 日线 %s" % (k, r2(sum(c[-k:]) / k)) for k in (20, 50, 100, 200) if len(c) >= k and hit(sum(c[-k:]) / k)]
    wk = {}
    try:
        import datetime as D9
        for z in bs:
            y = D9.date(*map(int, str(z["date"])[:10].split("-"))).isocalendar()
            wk[(y[0], y[1])] = float(z["close"])
        w = [wk[k] for k in sorted(wk)]
        if _wk_open(D9.date(*map(int, str(bs[-1]["date"])[:10].split("-")))):      # 没走完的这一周不算，和大势那句同一个数（一份里出过 468.06 和 469.62）
            w = w[:-1]
        if len(w) >= 30 and hit(sum(w[-30:]) / 30):
            ma.append("30 周均线 %s" % r2(sum(w[-30:]) / 30))
    except Exception:
        pass
    if ma:
        o.append("均线：" + "、".join(ma))
    H, W = [], []
    for i in range(3, len(bs) - 3):
        p = bs[i - 3:i + 4]
        if bs[i]["high"] >= max(z["high"] for z in p) and hit(bs[i]["high"]):
            H.append((bs[i]["date"], bs[i]["high"]))
        if bs[i]["low"] <= min(z["low"] for z in p) and hit(bs[i]["low"]):
            W.append((bs[i]["date"], bs[i]["low"]))
    if H or W:                                    # 前高前低是同一类，只算一样（Lin 定的：同一大类只计一次）
        z9 = max(H + W, key=lambda z: str(z[0]))
        o.append("前高前低：过去一年有 " + "、".join((["%d 次涨到这附近掉头" % len(H)] if H else []) + (["%d 次跌到这附近停住" % len(W)] if W else [])) + "，最近一次在 %s，%s" % (_md(z9[0]), r2(z9[1])))
    for i in range(len(bs) - 1, 0, -1):
        u, v, z = bs[i - 1]["high"], bs[i]["low"], bs[i + 1:]
        if v - u >= .3 * da and min([q["low"] for q in z] or [v]) > u and u <= b and v >= a:
            o.append("缺口：%s 往上跳空，%s～%s 还没补" % (_md(bs[i]["date"]), r2(u), r2(min([q["low"] for q in z] + [v])))); break
        u, v = bs[i]["high"], bs[i - 1]["low"]
        if v - u >= .3 * da and max([q["high"] for q in z] or [u]) < v and u <= b and v >= a:
            o.append("缺口：%s 往下跳空，%s～%s 还没补" % (_md(bs[i]["date"]), r2(max([q["high"] for q in z] + [u])), r2(v))); break
    try:
        rec = [z for z in bs[-120:] if float(z.get("volume") or 0) > 0]
        if len(rec) >= 80:
            tot, step, bins = sum(float(z["volume"]) for z in rec), .5 * da, {}
            for z in rec:
                k0, k1 = int(z["low"] / step), int(z["high"] / step)
                for k in range(k0, k1 + 1):
                    bins[k] = bins.get(k, 0) + float(z["volume"]) / (k1 - k0 + 1)
            top = sorted(bins, key=bins.get, reverse=True)[:max(2, len(bins) // 8)]
            if any(a <= (k + .5) * step <= b for k in top):
                o.append("成交密集：近半年 %.0f%% 的成交在这一带" % (sum(v for k, v in bins.items() if a <= (k + .5) * step <= b) / tot * 100))
    except Exception:
        pass
    g = 100 if hi >= 1000 else 50 if hi >= 300 else 10 if hi >= 50 else 5
    v = round((lo + hi) / 2 / g) * g
    if v > 0 and hit(v):
        o.append("整数关 %d" % v)
    return o


def _both(t, A, B):
    """两边版：问「做多还是做空」时给，只留最要紧的几块。"""
    ps = t.split("\n\n")
    keep, on = [], False
    for x in ps:
        m = _re.match(r"\*\*(?:[一二三四五]、)?([^*]+)\*\*", x)
        if m and m[1].startswith(("现在为什么都不动手", "两边的计划", "哪边先来", "做多现在没有计划", "做空现在没有计划", "记住一句", "用哪个做")):
            keep.append(_re.sub(r"^\*\*[一二三四五]、", "**", x)); on = m[1].startswith("两边的计划")
        elif not m and on:
            keep.append(x)
        else:
            on = False
    w = "；".join([("做多等%s" % (A["zone"] if A["wait"] else " " + A["zone"])) if A else "做多先没有位置", ("做空等" + (B["zone"] if "先" in B["zone"] else " " + B["zone"])) if B else "做空先没有位置"])
    wk = _re.search(r"- \*\*周线：\*\* ([^\n。：]*)", t); dy = _re.search(r"- \*\*日线：\*\* ([^\n。]*)", t)
    big = "**大势：** 周线%s；日线%s。" % (wk[1], dy[1]) if wk and dy else ""
    return "\n\n".join([x for x in ["**现在先别动手：%s。**%s" % (w, _re.sub(r"^\*\*[^*]*\*\*", "", ps[0])), big] if x] + keep)


def _pro2(data, q, lite=False):
    """V0.33.10（Lin 12-29：像 Gemini 那样多空两边都摆出来，用户想看复杂的也给得了）：专业版。价位、股数全取自平常那两份，一个不另算。"""
    b = {k: v for k, v in q.items() if k not in ("shares", "cost", "need", "side")}
    if s_ := _sym9(b):
        if s_ in _BROAD9 | _BOND9 | _LEV9:
            b["horizon"] = "short"
    L = _main_gate(copy.deepcopy(data), dict(b, need="buy", side="long"))
    H = _main_gate(copy.deepcopy(data), dict(b, need="short"))
    lt = next((v for k, v in L.items() if str(k).startswith("回答就照这个写") and isinstance(v, str)), "")
    st = next(((v.get("中文") if isinstance(v, dict) else v) for k, v in H.items() if "做空条件单" in str(k)), "") or next((v for k, v in H.items() if str(k).startswith("回答就照这个写") and isinstance(v, str)), "")

    x = L.get(next((k for k in L if str(k).startswith("追问才看")), ""), {}) or {}
    ch = L.get("chart_plan") or {}
    px = float(ch.get("last") or 0) or _px(_MAIN9(copy.deepcopy(data), dict(b, need="buy", _raw=1)))
    f = lambda pat, t: (_re.search(pat, t) or [None, None])[1]
    num = lambda v: float(v.replace(",", "")) if v else None

    def side(t, up):
        z = _re.search(r"\*\*在哪[买空]：\*\*[^\n]*?([\d.]+)～([\d.]+)", t)
        two = "分两步" in t
        one = f(r"从上面跌回 ([\d.]+)", t) if two else f(r"\*\*在哪[买空]：\*\*[^\n]*?([\d.]+) 附近", t)
        zone = ("%s～%s" % (z[1], z[2]) if z[1] != z[2] else "%s 附近" % z[1]) if z else one
        e = num(z[2] if up else z[1]) if z else num(one)
        sl = num(f(r"\*\*止损：\*\*[^\n]*?([\d.]+) 就", t)); tg = num(f(r"\*\*赚了怎么办：\*\*[^\n]*?(?:涨|跌)到 ([\d.]+)", t))
        n = f(r"\*\*[买空]多少：\*\*[^\n]*?[买空] ([\d.]+) ", t); ls = f(r"大约亏 ([\d,]+) 美元", t)
        if not (e and sl and tg and n):
            return None
        if n == "0":
            n, ls = "你的本金按规矩不够 1 股", None
        r, g = abs(e - sl), abs(tg - e)
        return dict(zone=("先涨过 %s，再跌回它附近" % one) if two else zone, wait=two, sl=r2(sl), close="收盘" in (f(r"\*\*止损：\*\*([^\n]*?)就", t) or ""), tg=r2(tg), n=n, ls=ls, r=r2(r), g=r2(g), k="%.1f" % (g / r) if r else "—", e=e)

    A, B = side(lt, True), side(st, False)
    cn9 = _sym9(b) in ("BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT") or str(b.get("asset_type") or "").lower() == "crypto"
    sfp = "才空。**" in st
    if B and sfp:
        B["zone"] = "先冲过 %s，再跌回它下面" % r2(B["e"])
    bs = [z for z in ((data.get("market") or {}) if isinstance(data, dict) else {}).get("bars") or [] if z.get("close")]
    da, box = _dayatr(bs), None
    for n9 in range(20, 4, -1):
        w9 = bs[-n9:]
        if len(w9) == n9 and da and max(z["high"] for z in w9) - min(z["low"] for z in w9) <= 2.5 * da:
            box = (n9, r2(min(z["low"] for z in w9)), r2(max(z["high"] for z in w9)))
            break
    firm = f(r"\*\*公司：\*\* ([^\n]*)", lt)
    reg = str(x.get("日线行情") or "")
    lean = "做多" if reg.startswith("上涨") else "做空" if reg.startswith("下跌") else "两边都行，看先到哪头"
    if lean == "做多" and not A or lean == "做空" and not B:
        lean = "先等"
    mid9 = "**没有明显方向：上面冲过又掉回来才空，下面跌不动才买，中间不动手。**" if sfp else "**没有明显方向：上面冲不动才空，下面跌不动才买，中间不动手。**"
    head = {"做多": "**偏多：日线在涨，主要找买点，空单只是备用。**", "做空": "**偏空：日线在跌，反弹上去再空；想买的，先等它转强。**" if "下面" in str(next((l for l in lt.split("\n") if "30 周平均价" in l), "")) else "**短的偏空，长的还没坏：日线在跌，周线还站得住。空单只当短线做，别拿久。**", "先等": "**先等：现在顺着方向的那一边没有好位置。**"}.get(lean, mid9)
    wk = next((l for l in lt.split("\n") if "30 周平均价" in l), "")
    wk = f(r"(周线[^。]*。)", wk) or "周线这次没算出来。"
    mk = f(r"((?:大盘|标普)[^。]*。)", lt) or ""
    ind = str(L.get(next((k for k in L if str(k).startswith("图上的数")), ""), "") or "")
    pos = str((x.get(next((k for k in x if str(k).startswith("位置一行")), "")) or {}).get("近 20 个交易日") or "")
    R, S_ = [str(r2(v)) for v in (ch.get("resistance") or [])[:3]], [str(r2(v)) for v in (ch.get("support") or [])[:3]]
    lc9 = float(bs[-1]["close"]) if bs else px          # V0.33.52（B-1230-13）：只给现价，小星自己补成「12 月 29 日收盘」
    now9 = "现价 %s%s。" % (r2(px), "（上一个收盘是 %s）" % r2(lc9) if abs(lc9 - px) >= .005 else "")
    o = [head + now9, "", "**一、大势，从大到小**", "- **周线：** " + wk.replace("周线也", "", 1).replace("周线", "", 1), "- **日线：** %s%s。" % (reg or "没算出来", "，近 20 个交易日 %s" % pos if pos else "")]
    if ind:
        o.append("- **指标：** " + ind)
    if x.get("ATR14"):
        o.append("- **波动：** ATR(14) %s（%s）。" % (x["ATR14"], "4 小时线" if "4 小时" in str(x.get("结构用的周期")) else "日线"))
    if mk:
        o.append("- **大盘：** " + mk.replace("大盘", "", 1))
    if firm:
        o.append("- **公司：** " + firm)
    if R or S_:
        o += ["", "**二、关键价位**"] + (["- **眼前的箱子：** 最近 %d 天都在 %s～%s 里来回走，现在在箱子%s。" % (box[0], box[1], box[2], "上半截" if (px - box[1]) > .6 * (box[2] - box[1]) else "下半截" if (px - box[1]) < .4 * (box[2] - box[1]) else "中间")] if box else []) + [ "- **上方阻力，由近到远：** " + ("、".join(R) or "一年内没有"), "- **下方支撑，由近到远：** " + ("、".join(S_) or "一年内没有")]
    now = []
    if A:
        up9, dn9_ = (A["tg"] / px - 1) * 100, (1 - A["sl"] / px) * 100
        now.append("- **不做多：** " + ("还没转强，要先涨过 %s。" % r2(A["e"]) if A["wait"] else "现在追，往上到 %s 只有 %.1f%%，往下到止损要跌 %.1f%%，不划算。" % (A["tg"], up9, dn9_) if 0 < up9 < 1.5 * dn9_ else "现在追，已经过了第一目标。" if up9 <= 0 else "还没跌到好位置，等 %s。" % A["zone"] if px > A["e"] else "到位置了，但还没看到跌不动的样子。"))
    if B:
        now.append("- **不做空：** " + ("还没冲过前高 %s。这时候做空，它要是先涨一下，你会先亏，还可能碰到止损。" % r2(B["e"]) if sfp else "还没反弹到 %s，现在追空，止损太远。" % B["zone"] if px < B["e"] else "到位置了，但还没看到涨不动的样子。"))
    if now:
        o += ["", "**现在为什么都不动手**"] + now
    ml9 = 0 if cn9 else _max_loss(q)
    if ml9:                                       # 他说过能亏多少：和简单版同一个股数
        for t in (A, B):
            if t:
                try:
                    v9 = _loss_n(ml9, float(q.get("capital") or 100000), t["e"], t["sl"])
                    t["n"], t["ls"] = v9, _m0(v9 * abs(float(t["e"]) - float(t["sl"]))) if v9 else None
                except Exception:
                    pass
    row = lambda name, k, u="": "| %s | %s | %s |" % (name, (u + str(A[k])) if A else "—", (u + str(B[k])) if B else "—")
    o += ["", "**三、两边的计划**", "", "| | 做多 | 做空 |", "|---|---|---|"]
    if A or B:
        o += [row("在哪进", "zone"), "| 进场信号 | %s | %s |" % ("1 小时线跌不动、转头往上" if A else "—", ("1 小时收盘跌回前高下面" if sfp else "1 小时线涨不动、转头往下") if B else "—"),
              "| 止损 | %s | %s |" % (("收盘低于 %s" if A["close"] else "跌到 %s") % A["sl"] if A else "—", ("先挂 %s；真冲过去又跌回来，就改到那次最高点上面一点" if sfp else "涨到 %s") % B["sl"] if B else "—"),
              row("第一目标，先平一半", "tg"), "| 每%s冒多少，先赚多少 | %s | %s |" % tuple(["枚" if cn9 else "股"] + ["冒 %s，赚 %s，%s 倍" % (t["r"], t["g"], t["k"]) if t else "—" for t in (A, B)]),
              ("| 数量 | %s | %s |" if cn9 else "| 股数 | %s | %s |") % tuple((t["n"] if "不够" in str(t["n"]) else "%s %s，碰止损约亏 %s 美元" % (t["n"], "枚" if cn9 else "股", t["ls"] or "—")) if t else "—" for t in (A, B)),
              "| 剩下一半 | %s | %s |" % ("止损提到买入价，接着拿" if A else "—", "止损放到开空价，接着拿" if B else "—")]
        o.append("\n%s%s算。" % ("数量" if cn9 else "股数", "按你 %s美元的账户" % ("%g 万" % (float(q["capital"]) / 1e4) if float(q["capital"]) >= 1e4 else "%g " % float(q["capital"])) if q.get("capital") else "先按 10 万美元举例"))
        if ml9:
            o[-1] = "\n股数按你说的最多亏约 %s 美元算，连一晚上跳空一成也算进去了。" % _m0(ml9)
    else:
        o = o[:-4]
    tn = f(r"(?:收盘价?(?:重新)?(?:涨过|超过)|直接涨过) ([\d.]+)", lt)
    if not A:
        o += ["", "**做多现在没有计划：** 位置不划算，或者这一波已经走坏了，不硬给。" + ("收盘涨过 %s，才算转强，到时候再看。" % tn if tn else "")]
    if not B:
        o += ["", "**做空现在没有计划：** 往上的反弹没有像样的位置可以等，不硬给。"]
    why = []
    adj = adjust_for_splits([dict(z) for z in bs], (data.get("market") or {}).get("actions"))[0] if bs else []
    adj = sorted(adj, key=lambda z: str(z["date"]))[-252:]
    da9 = _dayatr(adj, da) or 0

    def stk(name, lo_, hi_, fib, tail):
        try:
            L9 = _stack(adj, lo_, hi_, da9, fib) if da9 else ([fib] if fib else [])
        except Exception:
            L9 = [fib] if fib else []
        n9 = len(L9)
        gd = "" if name.startswith("目标") else "，叠得多，是要紧的位置" if n9 >= 4 else "" if n9 == 3 else "，只叠了 %d 样，依据不够强，要等更明确的止跌信号才做" % n9 if n9 else "，没有别的叠在一起，位置偏弱，信号要更干净才做"
        why.append("- **%s%s。**%s%s" % (name, ("，这里有 %d 个参考" % n9 + gd.replace("只叠了 %d 样，" % n9, "")) if n9 else gd, "；".join("%s %s" % ("①②③④⑤⑥⑦⑧"[i], z) for i, z in enumerate(L9)) + "。" if L9 else "", tail))

    dn9 = lambda v: "（%s）" % _md(v) if v else ""
    try:
        P = {}
        for w, sd9 in (("long", "buy"), ("short", "short")):
            r9 = _MAIN9(copy.deepcopy(data), {"symbol": q.get("symbol"), "need": sd9, "lang": "zh", "_raw": 1, "full": 1})
            P[w] = ((r9.get("计划") or {}) if isinstance(r9.get("计划"), dict) else {}).get(w) or {}
        for t, w, up in ((A, "long", True), (B, "short", False)):
            if not t:
                continue
            sg = P[w].get("用的这一段") or {}
            a9, b9, lv9 = sg.get("起点") or {}, sg.get("终点") or {}, P[w].get("回撤档位") or {}
            if up and t["wait"]:
                stk("做多等先涨过 %s 再跌回来" % r2(t["e"]), t["e"], t["e"], "", "涨过去再守住，压力就变成了支撑，比在下面猜底可靠。止损放在两倍日常波动以外。")
                why.append("- **目标 %s：** 按赚的是亏的 1.5 倍算出来的，不是阻力位；到了先卖一半。" % t["tg"])
            elif a9.get("价位") and b9.get("价位") and any(str(r2(v)) in t["zone"] for v in lv9.values()):
                ks = [k for k, v in lv9.items() if str(r2(v)) in t["zone"]]
                fib = "%s～%s" % (min(ks), max(ks)) if len(ks) > 1 else ks[0]
                zz = [float(v) for k, v in lv9.items() if k in ks]
                stk(("做多等 %s" if up else "做空等 %s") % t["zone"], min(zz), max(zz), "斐波那契 %s：%s%s到 %s%s这一波的%s" % (fib, r2(a9["价位"]), dn9(a9.get("日期")), r2(b9["价位"]), dn9(b9.get("日期")), "回撤" if up else "反弹"), ("守得住，涨势就没坏；收盘跌破，这波就不行了，所以止损放在下面一点。" if up else "弱的票常在这里就弹不动；收盘涨过去，跌势可能就完了，所以止损放在上面一点。") + _sl_how(t["sl"], zz, up))
                if str(r2(b9["价位"])) == str(t["tg"]):
                    stk("目标 %s" % t["tg"], t["tg"], t["tg"], "", "这一波的%s，很多人会在那里%s，先收一半。" % ("最高点" if up else "最低点", "卖" if up else "买"))
            elif not up and sfp:
                stk("做空等冲过 %s 再跌回来" % r2(t["e"]), t["e"], t["e"], "", "前高上面堆着很多人的止损，冲上去扫掉、又站不住，说明买的人用完了。止损放在那次冲高的最高点上面：再过去，就是真突破。")
                stk("目标 %s" % t["tg"], t["tg"], t["tg"], "", "跌到那里常有人买，先收一半。" if str(t["tg"]) in S_ else "按赚的是亏的 1.5 倍算的，先收一半。")
            elif up:
                stk("做多等 %s" % t["zone"], t["e"], t["e"], "", "这是逆着大势抢反弹，所以只用平时一半的量。目标 %s 是上面最近的压力。" % t["tg"])
    except Exception:
        pass
    if why:
        o += ["", "**四、为什么是这几个价**"] + why + ["- **怎样算有信号：** 1 小时图上，" + "；".join((["做多看长下影（下影至少是实体的两倍），或者一根阳线包住前一根阴线，最好放量"] if A else []) + (["做空看冲高后收盘跌回来，留下长上影，之后几根都过不去"] if B else [])) + "。没有信号，到了价也不做。"]
    o += ["", "**%s、哪边先来，做哪边**" % ("五" if why else "四")]
    if A:
        o.append("- **%s：** 做多那份生效，空的不做。" % ("收盘涨过 %s，再跌回来站住" % r2(A["e"]) if A["wait"] else "跌到 %s 站住" % A["zone"]))
    if B:
        o.append(("- **冲过 %s 又跌回来：** 做空那份生效。日线收盘站在 %s 上面，就是真突破，空的作废。" % (r2(B["e"]), r2(B["e"]))) if sfp else "- **涨到 %s 冲不动：** 做空那份生效。收盘涨过 %s，空的作废。" % (B["zone"], f(r"收盘价涨过 ([\d.]+)", st) or B["sl"]))
        o.append(("- **做空先知道：** 一般用合约，要付资金费，还可能被强制平仓；亏损没有上限。只用一倍，别加杠杆。" if cn9 else "- **做空先知道：** 要保证金账户、付借股票的利息，亏损没有上限，跳空会跳过止损。") + ("等假突破是常用的做法，我们还没测出它稳定赚钱，所以量要小。" if sfp else ("我们拿美股测过，币没单独测：" if cn9 else "我们测过，") + "等反弹再空，只有 2008 年那样的长熊市才赚，别的年份多半亏，所以量要小。"))
    if A and not A["wait"] and (sfp and B or tn):
        o.append("- **直接涨过 %s 站住了：** 当天不追，等它跌回来守住，再问我要新的价。" % (r2(B["e"]) if sfp and B else tn))
    if box and B and box[1] < px:
        lw9 = A and not A["wait"] and float(A["sl"]) < float(box[1])      # V0.33.19：箱子下沿 130.35 夹在做多那段 128.82～132.09 里，一边叫买一边说跌破了
        o.append("- **收盘跌破 %s（%s）：** 当天也不追空，等它弹回来又过不去，再问我要新的价。" % ((A["sl"], "做多的止损，箱子也破了") if lw9 else (box[1], "箱子下沿")))
    o.append("- **两头都没到：** 不动手。")
    etf9 = []
    lev = {"QQQ": ("QQQ", "TQQQ"), "TQQQ": ("QQQ", "TQQQ"), "SPY": ("SPY", "UPRO"), "UPRO": ("SPY", "UPRO"), "SOXL": ("SOXX", "SOXL"), "SOXX": ("SOXX", "SOXL"), "SQQQ": ("QQQ", "TQQQ"), "SOXS": ("SOXX", "SOXL")}.get(_sym9(b))
    if lev:
        o += ["", "**用哪个做：** 平时用 %s。%s 是三倍杠杆，来回晃的时候会自己磨掉钱，只在信号出来以后快进快出，别拿着过夜太久。" % lev]
        try:                                      # V0.33.42：SQQQ 单跑一份，等涨过 44.58 才买，和 QQQ 的空单正好反着（Lin 12-30）
            if _sym9(b) == lev[0]:
                inv = {"QQQ": "SQQQ", "SPY": "SPXU", "SOXX": "SOXS"}[lev[0]]
                for t9, nm9, sg9 in ((A, lev[1], 1), (B, inv, -1)):
                    if not t9:
                        continue
                    e9, s9, g9 = float(t9["e"]), float(t9["sl"]), float(t9["tg"])
                    x9, y9 = 3 * (e9 - s9) / e9 * sg9 * 100, 3 * (g9 - e9) / e9 * sg9 * 100
                    if x9 > 0 and y9 > 0:
                        etf9.append((nm9, sg9, t9, x9, y9, _m0(round((float(str(t9.get("ls")).replace(",", "")) if str(t9.get("ls") or "").replace(",", "").isdigit() else 250 * float(q.get("capital") or 1e5) / 1e5) / (x9 / 100), -2)), _m0(float(str(t9.get("ls")).replace(",", "")) if str(t9.get("ls") or "").replace(",", "").isdigit() else 250)))
                        o.append("- **想用 %s %s：** 看 %s 的价出手，不看它自己的价。%s那份生效了再买；从买的价跌约 %.0f%% 就全卖，涨约 %.0f%% 先卖一半。最多买约 %s 美元，亏的钱才和上面一样多。" % (nm9, "做多" if sg9 > 0 else "押跌", lev[0], "做多" if sg9 > 0 else "做空", x9, y9, _m0(round((float(str(t9.get("ls")).replace(",", "")) if str(t9.get("ls") or "").replace(",", "").isdigit() else 250 * float(q.get("capital") or 1e5) / 1e5) / (x9 / 100), -2))))
        except Exception:
            pass
    o += ["", "**记住一句：** 两边都想好，是为了到了位置不犹豫，不是为了两边都做。"]
    want9 = str(q.get("etf") or "").upper()         # V0.33.46（Tomas）：他点名用 SQQQ，第一屏先说 SQQQ，不先铺 QQQ 的多空两边
    hit9 = next((z for z in etf9 if z[0] == want9), None)
    if hit9:
        nm9, sg9, t9, x9, y9, mx9, ls9 = hit9
        wait9 = ("%s 先冲过 %s，又跌回它下面" % (lev[0], r2(t9["e"]))) if sg9 < 0 and sfp else ("%s 收盘涨过 %s，再跌回来站住" % (lev[0], r2(t9["e"]))) if t9.get("wait") else "%s %s %s，%s" % (lev[0], "跌到" if sg9 > 0 else "涨到", t9["zone"], "站住了" if sg9 > 0 else "冲不动了")
        void9 = ("%s 收盘站在 %s 上面不回来，就是真往上了，这笔不做。" % (lev[0], r2(t9["e"]))) if sg9 < 0 and sfp else "%s 没到这个位置，就不买。" % lev[0]
        say9 = "\n".join(["**现在先别买 %s，等 %s，再买。**%s 现价 %s。" % (nm9, wait9, lev[0], px), "", "**怎么做**",
            "- **什么时候买：** %s，1 小时图收盘%s。看 %s 的价，不看 %s 自己的价。" % (wait9, "跌回去了" if sg9 < 0 else "转头往上了", lev[0], nm9),
            "- **买多少：** 先按 10 万美元举例，最多买约 %s 美元。" % mx9 if not q.get("capital") else "- **买多少：** 按你的本金，最多买约 %s 美元。" % mx9,
            "- **止损：** 从买的价跌约 %.0f%%，全卖，大约亏 %s 美元。" % (x9, ls9),
            "- **赚了怎么办：** 涨约 %.0f%%，先卖一半，剩下的把止损提到买入价。" % y9,
            "- **什么情况不做：** " + void9, "",
            "**为什么要等：** " + ("%s 还没冲过上面那道坎。现在就押跌，它要是先涨一下，你买的这只会先亏，还可能碰到止损。等它冲上去又站不住，说明买的人用完了。" % lev[0] if sg9 < 0 and sfp else "现在离好位置还远，先买，赚的少，亏的多。"), "",
            "**别拿太久：** %s 是三倍的，每天重新算。指数跌 10%%、再涨 11%% 回到原位，它只剩九成三。" % nm9, "",
            "**记住一句：** 方向看对了，也要等到位置才动手。"])
        r_ = {"回答就照这个写（从头到尾照抄，只讲他点名的这一只；另一个方向他问了才说）": say9,
              "最后给这几条下一步（照抄）": ("→ 要是看反了，往上那边怎么做？" if sg9 < 0 else "→ 要是看反了，往下那边怎么做？") + "\n→ 按 5 万美元算，最多买多少？\n→ 想看细一点的专业版？",
              "收起来的（两边都有的那一份，他问了才照抄）": "\n".join(o)}
        if ch:
            r_["chart_plan"] = ch
        return r_
    if lite:
        r_ = {"回答就照这个写（两边一起给：表格、分行、每个数字都照抄；后面他追问其中一边，价位、股数就用这一份的，不另算；这段对话里没提过专业版的，下面的「→ 」放一条「想看细一点的专业版？」）": _both("\n".join(o), A, B)}
        if ch:
            r_["chart_plan"] = ch
        return r_
    out = {"回答就照这个写（专业版：表格、分行、每个数字都照抄；下面的「→ 」不再放「给我看专业版」）": "\n".join(o)}
    if ch:
        out["chart_plan"] = ch
    return out


_BRIEF = [True]                                  # 几只一起算、估值那边来取价位时要整份的，它们自己关掉


def _months(t):
    """他说了能拿几个月：短的那条线整段不写（12-29 自测：说了几个月，还摆两条线让他挑）。"""
    t = _re.sub(r"；只做几天到两周的，低于 [\d.]+ 就卖。", "。", t)
    t = _re.sub(r"\n- \*\*只做几天到两周：\*\*[^\n]*", "", t)
    return t.replace("**跌到哪卖，看你想拿多久**\n- **想拿几个月（没想好就按这个）：** ", "- **往下：** ")


def _loss_n(L, cap, e, sl):
    """V0.33.39（Lin 12-29 20:21 同意）：用户自己说了能亏多少，就按他的数算股数：碰到止损、或一晚上跳空一成，都不超过他说的数；一只最多用他报的钱的一半。"""
    e, sl = float(e), float(sl)
    return int(min(L / max(.10 * e, abs(e - sl)), cap * .5 / e)) if e > 0 else 0


def _max_loss(q):
    """max_loss 填 250，或 "5%"（账户的几成）。看不懂就当没说。"""
    s = str(q.get("max_loss") or "").replace(",", "").replace("，", "").replace("$", "").replace("美元", "").strip()
    m = _re.fullmatch(r"(\d+(?:\.\d+)?)\s*([%％])?", s)
    if not m or float(m[1]) <= 0:
        return 0.0
    if m[2]:
        return float(m[1]) / 100 * float(q["capital"]) if q.get("capital") else 0.0
    return float(m[1])


def _own_loss(t, q):
    L = _max_loss(q)
    if not L or not _re.search(r"\n- \*\*买多少：\*\* ", t):
        return t
    z = _re.search(r"(?:等它跌到|就在) [\d.]+～([\d.]+)", t) or _re.search(r"从上面跌回 ([\d.]+) 附近", t) or _re.search(r"\*\*在哪买：\*\* [^\n\d]*([\d.]+)", t)
    s = _re.search(r"\*\*止损：\*\* (?:跌到|收盘价?低于) ([\d.]+) 就卖", t)
    old = _re.search(r"\n- \*\*买多少：\*\* [^\n]*?买 (\d+) 股", t)
    if not z or not s:
        return t
    e, sl = float(z[1]), float(s[1])
    n = _loss_n(L, float(q.get("capital") or 100000), e, sl)
    half = "小仓位" in t[:80]
    if half:
        n = n // 2
    if n < 1:
        ln = "- **买多少：** 你说最多能亏约 %s 美元。它一股 %s，碰上一晚上跌一成，一股就亏约 %s 美元%s，先不买，换一只便宜点的，或者买宽基。" % (_m0(L), r2(e), _m0(.1 * e), "，超过你说的数" if .1 * e > L else "；算下来买不到 1 股")
        return _re.sub(r"\n- \*\*买多少：\*\* [^\n]*", lambda m: "\n" + ln, t, count=1)
    ln = "- **买多少：** 你说最多能亏约 %s 美元，买 %d 股，大约用 %s 美元。碰到止损亏约 %s 美元；万一一开盘就跌一成，亏约 %s 美元，还在你说的数里。%s" % (_m0(L), n, _m0(n * e), _m0(n * (e - sl)), _m0(n * .1 * e), "它还在跌，已经减半了。" if half else "一只最多用你报的钱的一半，剩下的留着。" if (n + 1) * e > .5 * float(q.get("capital") or 100000) else "")
    t = _re.sub(r"\n- \*\*买多少：\*\* [^\n]*", lambda m: "\n" + ln, t, count=1)
    t = _re.sub(r"(\*\*止损：\*\* (?:跌到|收盘价?低于) [\d.]+ 就卖)，大约亏 [\d,]+ 美元", r"\1", t)
    if old:
        t = _re.sub(r"买 %s 股(?!\d)" % old[1], "买 %d 股" % n, t)
    return t


def _sl_how(sl, zz, up):
    """V0.33.38（B-1229-32）：专业版只说「放在下面一点」，没说是哪个位置减多少。"""
    try:
        e, v = (min(zz) if up else max(zz)), float(sl)
        d = (e - v) if up else (v - e)
        return "止损 %s 就是 %s 再%s %s，约半天的平常波动。" % (sl, r2(e), "减" if up else "加", r2(d)) if d > 0 else ""
    except Exception:
        return ""


def _one_share(t):
    """V0.33.37（真人测：5,000 美元买 1 股，还写「先卖一半」）：只买得起 1 股的，到价就整股卖。"""
    if not _re.search(r"买 1 股(?!\d)", t):
        return t
    t = _re.sub(r"涨到 ([\d.]+) 先卖一半，剩下的把止损提到你的买入价。", r"涨到 \1 就卖掉（只有 1 股，不分两次）。", t)
    t = t.replace("；另一半接着拿，不封顶", "").replace("先卖一半以后，剩下的不看日子，只看止损。", "到价或者到止损就卖。")
    t = t.replace("前一天还没涨到先卖一半的价，就先走；已经卖过一半的，剩下的可以留。", "前一天还没卖掉，就先走。").replace("前一天还没涨到先卖一半的价，就先走。", "前一天还没卖掉，就先走。")
    return _re.sub(r"([\d.]+) 先卖一半", r"\1 卖掉", t)


def _money(bars, acts=None):
    """V0.33.44（大考：理由只有 3/10 像 Gemini，差在位置、大资金、贵不贵）：最近 30 天量最大的那天在买还是在卖；没有就比涨的日子和跌的日子。
    季度期权到期日（3、6、9、12 月第三个周五）谁的量都大，不算数。"""
    try:
        import datetime as _d9
        b = sorted([x for x in bars or [] if x.get("close") and x.get("volume")], key=lambda x: str(x["date"]))[-90:]
        if len(b) < 80 or any("split" in str(a.get("action_type", "")).lower() and str(a.get("ex_date") or a.get("effective_date") or a.get("date") or "")[:10] >= str(b[0]["date"])[:10] for a in acts or []):
            return ""
        v = lambda x: float(x["volume"])
        avg = sorted(v(x) for x in b[:60])[30]
        best = None
        for i in range(len(b) - 30, len(b)):
            dd = _d9.date(*map(int, str(b[i]["date"])[:10].split("-")))
            if dd.month % 3 == 0 and dd.weekday() == 4 and 15 <= dd.day <= 21:
                continue
            k, c = v(b[i]) / avg, float(b[i]["close"]) / float(b[i - 1]["close"]) - 1
            if k >= 1.8 and abs(c) >= .015 and (best is None or k > best[0]):
                best = (k, c, i)
        px = float(b[-1]["close"])
        if best:
            k, c, i = best
            cl, day = float(b[i]["close"]), "%s那天" % _md(b[i]["date"])
            s = "%s成交量是平时的 %.1f 倍，股价%s %.1f%%，像是有大钱在%s。" % (day, k, "涨了" if c > 0 else "跌了", abs(c) * 100, "买" if c > 0 else "走")
            if i < len(b) - 1:
                s += ("现在还在那天收盘价上面，这股劲没散。" if px >= cl else "可现在已经跌回那天收盘价下面，这股劲散了。") if c > 0 else ("现在还在那天收盘价下面，卖压没过去。" if px <= cl else "不过现在已经涨回那天收盘价上面，有人接住了。")
            return s
        u = [v(b[i]) for i in range(len(b) - 20, len(b)) if float(b[i]["close"]) > float(b[i - 1]["close"])]
        w = [v(b[i]) for i in range(len(b) - 20, len(b)) if float(b[i]["close"]) < float(b[i - 1]["close"])]
        if len(u) < 5 or len(w) < 5:
            return ""
        r = (sum(u) / len(u)) / (sum(w) / len(w))
        return "最近一个月，涨的日子成交多，跌的日子成交少，买的人更积极。" if r >= 1.2 else "最近一个月，跌的日子成交更多，卖的人更积极。" if r <= .83 else "最近一个月涨跌的日子成交差不多，没看到大钱动手。"
    except Exception:
        return ""


def _why3(a, b, bars, acts=None):
    """第一份答案的「为什么」排成 1、2、3：位置、大资金、贵不贵、试过没有。数都是算好的，只换个排法。"""
    m = _re.search(r"\n\n\*\*为什么：\*\* ([^\n]+)", a)
    mo, fm = _money(bars, acts), _re.search(r"\*\*公司：\*\* ([^\n]+)", b or "")
    if not m:
        return a
    s = m[1]
    tx = _re.search(r"我们拿 2005 到 2021 年的美股试过[^。]*。", s)
    if tx:
        s = s.replace(tx[0], "")
    i = s.find("现在买，")
    i = s.find("等到了位置再买，") if i < 0 else i
    pos, rr = (s[:i], s[i:]) if i > 0 else (s, "")
    L = []
    if pos.strip():
        L.append("**位置：** " + pos.strip())
    if mo:
        L.append("**大资金：** " + mo)
    if fm:
        L.append("**贵不贵：** " + fm[1].strip())
    if rr.strip():
        L.append("**划不划算：** " + rr.strip())
    if len(L) < 2:
        return a
    if tx:
        L.append("**试过：** 这套叫「等回踩」。" + tx[0].replace("我们拿", "我们拿"))
    elif "**以后怎么买，分两步**" in a and "拿 2005" not in a:
        L.append("**试过：** 这套叫「转强再回踩」。我们拿 2005 到 2021 年的美股试过，等它重新转强、跌回来再买，两段时间都赚，十笔里赚五笔左右。")
    return a.replace(m[0], "\n\n**为什么**\n" + "\n".join("%d. %s" % (n + 1, x) for n, x in enumerate(L)))


_hold_stop_old = _hold_stop


def _hold_stop(sup, a, last):
    """V0.33.73：跌掉九成、又并过股的票（FCEL 2019-06），一天的波动比股价还大，保护线会算成负数。这种时候把波动封顶在现价的一成五，支撑太低的也不用。"""
    if a and last and last > 0 and (last - 2 * a <= 0 or (sup and sup[0][0] - 0.65 * a <= 0)):
        a = min(a, last * .15)
        sup = [x for x in (sup or []) if x[0] - 0.65 * a > last * .3]
    return _hold_stop_old(sup, a, last)


def _brief(t):
    """V0.33.33（Lin 12-29 17:17 同意）：第一份答案只留四块：现在做什么、怎么买、为什么、记住一句。别的收起来，他点了再出。止损、股数、坏消息、财报、买多了，一样不收。
    回来：短的那份，收起来的那些。"""
    ps, plan, hold = t.split("\n\n"), "**怎么买**" in t and "**在哪买：**" in t, "**看两个价：**" in t or t.startswith("**先卖")
    if t.startswith(("**现在没有合适的买点", "**现在别买")) and "**以后怎么买，分两步**" in t:      # V0.33.36（12-29 18:01 苹果实测）：先别买的那种，也只留四块
        keep, ex, why = [], [], ""
        for i, p in enumerate(ps):
            if i == 0:
                h_ = _re.match(r"(\*\*[^*]+\*\*现价 [\d.]+(?:（[^）]*）)?。)(.*)$", p, _re.S)
                keep.append(h_[1] if h_ else p)
                if h_ and h_[2].strip():
                    ex.append("**大方向：** " + h_[2].strip())
            elif p.startswith("**现在什么情况"):
                why = _re.sub(r"^\*\*[^*]+\*\*\s*", "", p).split("。")[0] + "。" + why; ex.append(p)
            elif p.startswith("前面那波涨势断了"):
                why += p
            elif p.startswith(("**为什么：**", "**为什么不划算：**")):
                why += _re.sub(r"^\*\*[^*]+\*\*\s*", "", p)
            elif p.startswith(("**什么时候再看", "**已经拿着的", "**大方向", "**它平常有多晃", "**公司：")):
                ex.append(p)
            elif "**以后怎么买，分两步**" in p:
                r_ = _re.search(r"\n- \*\*划不划算：\*\*[^\n]*", p)
                if r_:
                    p = p.replace(r_[0], ""); ex.append(r_[0].strip())
                keep.append(p)
            elif p.startswith("**记住一句") and why:
                keep += ["**为什么：** " + why, p]; why = ""
            else:
                keep.append(p)
        if why:
            keep.append("**为什么：** " + why)
        u_ = _re.search(r"先等它转强：\*\* 收盘涨过 ([\d.]+)", t)
        if u_:                                    # 第一行就让人知道在等什么（B-1229-26）
            keep[0] = _re.sub(r"^\*\*[^*]+\*\*", "**现在先不买，等它收盘涨过 %s 再说。**" % u_[1], keep[0])
        return "\n\n".join(keep), "\n\n".join(ex)
    away = ("留多少，差在哪", "它平常有多晃", "别的情况怎么办", "拿多久", "公司：", "为什么给你这套做法", "为什么等这个价", "到了价，非要先卖一半吗", "要想清楚一件事", "线为什么不放近一点", "我们试过")
    away += ("现在什么情况",) if plan or hold or t.startswith("**长期拿") or "**真想买，这么做**" in t else ()
    away += ("大方向", "为什么不现在买") if plan else ()
    kp, ex, on, got = [], [], False, {}
    for i, p in enumerate(ps):
        m = _re.match(r"\*\*([^*]+)\*\*", p)
        if m:
            on = i > 0 and m[1].startswith(away)
            got[m[1].strip("：")] = _re.sub(r"^\*\*[^*]+\*\*\s*", "", p)
        elif p.startswith(("- **往上", "- **往下", "- **眼前")):
            on = False
        if on:
            f_ = _re.search(r"\*\*过不过财报：\*\*[^\n]*", p)
            if f_:
                kp.append(f_[0]); p = p.replace(f_[0], "")
            ex.append(p)
        else:
            kp.append(p)
    if hold:                                      # 运营 12-29：看完知道会怎样，不知道自己现在要干嘛
        kp = [_re.sub(r"^\*\*看两个价：\*\* 涨到 ([\d.]+) 先卖 (\d+) 股；收盘低于 ([\d.]+)(，手里剩多少)?全卖[^\n]*$", r"**现在就做两件事：** 挂一张卖单，涨到 \1 卖 \2 股；再设一个提醒，收盘低于 \3，剩下的全卖。", x) for x in kp]
    if plan:
        g = lambda k: next((v for a, v in got.items() if a.startswith(k)), "")
        big = g("大方向") or g("现在什么情况")
        w = [big.split("，反弹")[0].split("。")[0] + "。" if big else ""]
        if "大方向没转过来" in big:
            w.append("大方向还没转过来。")
        if g("为什么不现在买"):
            w.append(g("为什么不现在买"))
        body = "\n\n".join(kp)
        r_ = _re.search(r"\n- \*\*划不划算：\*\*[^\n]*?赚的是亏的 ([\d.]+) 倍[^\n]*", body)
        if r_:
            body = body.replace(r_[0], ""); w.append("等到了位置再买，赚的是亏的 %s 倍。" % r_[1]); ex.append(r_[0].strip())
        if "等它跌回来再买：** 两段都赚" in t:
            w.append("我们拿 2005 到 2021 年的美股试过，等它跌回来再买，两段时间都赚。")
        w = "".join(x for x in w if x)
        if w:
            wt = "**为什么：** " + w
            body = body.replace("\n\n**记住一句：**", "\n\n" + wt + "\n\n**记住一句：**", 1) if "\n\n**记住一句：**" in body else body + "\n\n" + wt
        kp = [body]
    return "\n\n".join(kp), "\n\n".join(x for x in ex if x.strip())


def _acct(q, px=0):
    """V0.33.7（B-1229-16、17）：账户多大，模型自己填，三遍填了三种；用户没说也填默认的 10 万，还拿「占 31%」叫人先卖。
    改成写出处：acct 填「没说」，或一条加法「50*271+20*481+30000」，加总这里算。回来：填得对不对。"""
    a = q.pop("acct", None)
    n = float(q.get("shares") or 0)
    if a in (None, ""):
        if n > 0 and float(q.get("capital") or 0) == 100000:      # 没写出处、又正好等于默认数：当他没说
            q.pop("capital")
        return False
    if _re.search(r"没|无|默认|不知道|unknown|none", str(a), _re.I):
        q.pop("capital", None); q.pop("account_value", None)
        return True
    if not _re.search("[总共]", str(a)) and "+" not in str(a) and "＋" not in str(a):      # V0.33.10：手里还有苹果、微软，只填了能动的 25,000（12-29 线上两遍错一遍）
        return False
    t = _re.sub(r"[,，$\s:：]|美元|美金|元|股|账户|本金|总额|总共|总数|一共|总", "", str(a)).replace("×", "*").replace("＋", "+").replace("－", "-").replace("−", "-").split("=")[0]
    t = _re.sub(r"(\d+(?:\.\d+)?)万", lambda m: "%.2f" % (float(m.group(1)) * 1e4), t)
    if not _re.fullmatch(r"\d+(?:\.\d+)?(?:[*+\-]\d+(?:\.\d+)?)*", t):
        return False
    v = 0.0
    for part in t.replace("-", "+-").split("+"):      # V0.33.28（B-1229-22）：下个月要用的 5,000 可以减掉
        m = -1.0 if part.startswith("-") else 1.0
        for x in part.lstrip("-").split("*"):
            m *= float(x)
        v += m
    if v <= 0:
        return False
    if n > 0 and px and "+" not in t and abs(v / (n * px) - 1) < .1:      # 只把手里这一只当成整个账户：等于没说
        q.pop("capital", None); q.pop("account_value", None)
        return True
    if q.get("cash") not in (None, "") and str(q.get("need") or "") == "add":
        return True
    q["capital"] = float(round(v, -2)) if v >= 10000 else round(v)
    q.pop("account_value", None)
    return True


def _fit_facts(data, s):
    """这只票对不对得上每套办法的条件，只用能算的。取不到的给 None。"""
    d = _as_data(data) or {}
    D = adjust_for_splits((d.get("market") or {}).get("bars") or [], (d.get("market") or {}).get("actions") or [])
    D = D[0] if isinstance(D, tuple) else D
    D = sorted(({k: (float(v) if k in ("open", "high", "low", "close", "volume") else v) for k, v in dict(b, date=str(b.get("date") or b.get("time"))).items()} for b in D if b.get("close")), key=lambda b: b["date"])
    c = [b["close"] for b in D]
    F = {"px": c[-1], "r120": (c[-1] / c[-121] - 1) * 100 if len(c) > 121 else None, "m200": sum(c[-200:]) / 200 if len(c) >= 200 else None}
    wk = _weekly(D)
    try:
        import datetime as _ds
        if _wk_open(_ds.date(*[int(x) for x in D[-1]["date"][:10].split("-")])):
            wk = wk[:-1]
    except Exception:
        pass
    w = [b["close"] for b in wk]
    F["wk"] = None
    if len(w) >= 34:
        ma, old = sum(w[-30:]) / 30, sum(w[-34:-4]) / 30
        fresh = None
        for i in range(max(17, len(w) - 4), len(w)):
            base = wk[i - 13:i]
            v4 = sum(b["volume"] for b in wk[i - 4:i]) / 4
            if w[i] > max(b["high"] for b in base) and v4 > 0 and wk[i]["volume"] >= 2 * v4 and ma >= old * .995:
                fresh = max(b["high"] for b in base)
        F["wk"] = {"ma": ma, "up": ma > old * 1.005, "above": w[-1] > ma, "fresh": fresh}
    F["rev"] = F["ni"] = F["rv"] = None
    try:
        import fin_run as R
        fa, fq = d.get("fin_" + s) or {}, d.get("finq_" + s) or {}
        rq = R._quarters(fq, fa, "Revenue")
        ya = R._year_ago(rq) if rq else None
        if ya and R._f(ya["value"]) and R._f(ya["value"]) > 0:
            F["rev"] = (R._f(rq[-1]["value"]) / R._f(ya["value"]) - 1) * 100
        ni, rv = [(str(r.get("fiscal_year") or str(r.get("period_end"))[:4]), R._f(r["value"])) for r in R._rows(fa, "NetIncome", "annual")], [R._f(r["value"]) for r in R._rows(fa, "Revenue", "annual")]
        F["ni"], F["rv"] = (ni if len(ni) >= 3 else None), (rv if len(rv) >= 3 else None)
    except Exception:
        pass
    return F


def _fix_it(it):
    """盘中那份：只留最近 60 个交易日（起点差几天，价位不该变）；顺手量一下一根几分钟。"""
    bs = it.get("bars") or []
    try:
        ds = sorted({str(b.get("date") or b.get("time") or b.get("timestamp"))[:10] for b in bs})
        cut = ds[-60] if len(ds) > 60 else ds[0]
        nb = [b for b in bs if str(b.get("date") or b.get("time") or b.get("timestamp"))[:10] >= cut]
        if len(ds) < 45:                       # 只取了一个来月：价位也会不一样（工单 B-1231-5），当成取错，退回重取
            return dict(it, bars=nb), 99
        return dict(it, bars=nb), 60 if len(nb) / max(1, min(60, len(ds))) < 20 else 5
    except Exception:
        return it, 5


def _spy30(data):
    """标普 30 周平均价在不在往上走（第 ⑦ 套的大盘开关）。看不了给 None。"""
    try:
        w = [b["close"] for b in _weekly(sorted(_clean(((_as_data(data) or {}).get("bench") or {}).get("bars") or []), key=lambda b: b["date"]))]
        return sum(w[-30:]) / 30 > sum(w[-34:-4]) / 30 if len(w) >= 34 else None
    except Exception:
        return None


def _fit(data, q):
    """「这只票适合用什么策略做」（V0.33.90，Lin 12-31 14:02：用户有股票、不知道做哪套，要一套套对给他看，再照对上的那套给买卖价）。"""
    en = str(q.get("lang", "")).lower() == "en"
    T = lambda z, e: e if en else z
    s = _sym9(q) or str(((_as_data(data) or {}).get("market") or {}).get("symbol") or "").upper()
    hz = str(q.get("horizon") or "").lower()
    if s in _BROAD9:
        return {T("先别回答，去策略回测", "Do not answer yet"): "%s 是一篮子股票，最对得上的是第 ⑧ 套「只拿标普，走坏就躲」。加载策略回测，读 references/ready_sets.md 第 ⑧ 套整份照抄（纳斯达克的那几句也在里面），再跑它那段「这个月该拿还是该躲」。" % s}
    b = {k: v for k, v in q.items() if k not in ("need", "horizon", "detail", "who")}
    b.update(need="buy", horizon="short", symbol=s, bounce=True)
    o = main(copy.deepcopy(data), b)
    k0 = next(iter(o), "")
    if not str(k0).startswith("回答就照这个写") and not (en and isinstance(o.get(k0), str) and o[k0].startswith("**")):
        return o
    u = str(o[k0])
    F = _fit_facts(data, s)
    L = {k: next((x for x in u.split("\n") if x.startswith(p)), "") for k, p in (("在", T("- **在哪买：**", "- **Where:**")), ("多", T("- **买多少：**", "- **How much:**")), ("损", T("- **止损：**", "- **Stop:**")), ("赚", T("- **赚了怎么办：**", "- **If it works:**")))}
    can = bool(L["在"] and L["损"])
    weak = F["m200"] and F["px"] < F["m200"] and (F["r120"] or 0) < 0      # 大方向往下：只能算小做一把反弹，不算「等回踩」真对得上
    nm = str(q.get("name") or s)
    r2_ = lambda x: r2(x)
    rows, ok = [], {}
    # ① 强势成长
    bad, nil = [], False
    if F["rev"] is None:
        nil = True
    elif F["rev"] < 15:
        bad.append(T("最近一季营收和去年同期差不多，要多一成半以上", "latest-quarter revenue is flat on the year; it needs +15%") if abs(F["rev"]) < 1 else T("最近一季营收比去年同期%s %.0f%%，要多一成半以上" % ("多" if F["rev"] >= 0 else "少", abs(F["rev"])), "latest-quarter revenue is %s %.0f%% on the year; it needs +15%%" % ("up" if F["rev"] >= 0 else "down", abs(F["rev"]))))
    if F["r120"] is not None and F["r120"] < 15:
        bad.append(T("最近半年%s %.0f%%，不算强" % ("涨" if F["r120"] >= 0 else "跌", abs(F["r120"])), "%s %.0f%% over six months, not strong enough" % ("up" if F["r120"] >= 0 else "down", abs(F["r120"]))))
    if F["m200"] and F["px"] < F["m200"]:
        bad.append(T("价格在 200 日平均价 %s 下面" % r2_(F["m200"]), "it is below its 200-day average, %s" % r2_(F["m200"])))
    ok["g"] = not bad and not nil
    rows.append((T("强势成长（几周到半年）", "Strong growth (weeks to 6 months)"), T("对不上：", "No: ") + bad[0] if bad else T("营收这次没取到，还不能定", "Can't tell: revenue data was not available") if nil else T("**对得上：** 营收多 %.0f%%，半年涨 %.0f%%" % (F["rev"], F["r120"] or 0), "**Yes:** revenue +%.0f%%, price +%.0f%% in six months" % (F["rev"], F["r120"] or 0))))
    # ⑥ 等回踩
    ok["d"] = can
    rows.append((T("等跌回来再买（几天到几周）", "Buy the dip (days to weeks)"), T("对不上：大方向还在往下。这套要先有一段像样的上涨，大跌后的反弹不算", "No: the bigger trend is still down. This method needs a proper run up first; a bounce after a big fall doesn't count") if weak else T("**对得上：** 有清楚的买点和止损", "**Yes:** there is a clear entry and stop") if can else T("现在对不上：还没有好的买点，先等", "Not now: no good entry yet")))
    # ⑦ 走出底部
    w = F["wk"]
    s30 = _spy30(data) if w and w["fresh"] else None
    ok["b"] = bool(w and w["fresh"] and s30 is not False)
    rows.append((T("走出底部，拿住（几个月）", "Out of the base (months)"), T("周线不够长，看不了", "Not enough weekly history") if not w else T("要等：它自己冲出来了，可大盘还没往上走，这套先不开新的", "Wait: it has broken out, but the overall market isn't rising yet") if w["fresh"] and s30 is False else T("**对得上：** 最近放量冲过了横着那段的高点 %s" % r2_(w["fresh"]), "**Yes:** it just broke above its base high, %s, on heavy volume" % r2_(w["fresh"])) if w["fresh"] else T("对不上：还在 30 周平均价 %s 下面，没走出来" % r2_(w["ma"]), "No: still below its 30-week average, %s" % r2_(w["ma"])) if not w["above"] else T("现在对不上：最近四周没有放量冲出来的那一下，等下一次", "Not now: no high-volume breakout in the last four weeks")))
    # ④ 好公司长期拿
    lose = [y for y, v in (F["ni"] or []) if v is not None and v <= 0]
    grow = bool(F["rv"] and F["rv"][-1] > F["rv"][0])
    acc_ = _re.search(r"内控|重大缺陷|审计|造假|推迟申报|晚交|会计|重述|material weakness|restat|auditor|accounting", str(q.get("news") or ""), _re.I)      # 财报本身靠不靠得住都没查清，「过了头两关」就不能说（NVDA 12-31：前面写着重大内控缺陷，下面还说可以长期拿）
    ok["q"] = bool(F["ni"]) and not lose and grow and not acc_
    rows.append((T("好公司长期拿（三年以上）", "Quality, held for years (3+)"), T("这次没取到几年的利润，还不能定", "Can't tell: multi-year profit data was not available") if not F["ni"] else T("要等：财报靠不靠得住还没查清（见上面那件事），先别当长期票", "Wait: whether its reports can be trusted is still open (see above)") if acc_ else T("对不上：%s 年亏过钱" % lose[-1], "No: it lost money in %s" % lose[-1]) if lose else T("对不上：这几年营收没长大", "No: revenue has not grown over these years") if not grow else T("**过了头两关：** 近 %d 年都赚钱，营收在长大。欠债多不多、贵不贵，还要细看" % len(F["ni"]), "**Passes the first two checks:** profitable in each of the last %d years and growing. Debt and price still need a look" % len(F["ni"]))))
    long_ = hz in ("long", "长期")
    if weak:                                   # V0.33.98（工单 C-1231-29、B-1231-6、《1783》）：自己的规矩写着「大跌后的反弹不算」，又给了买点股数，前后打架。大方向往下就不给买点
        can = ok["d"] = False
    if long_:
        pick = "q" if ok["q"] else ""
    else:
        pick = "b" if hz in ("months", "month", "几个月") and ok["b"] else "g" if ok["g"] and can else "d" if can else ""
    N = {"g": T("强势成长", "strong growth"), "d": T("等跌回来再买", "buy the dip"), "b": T("走出底部，拿住", "out of the base"), "q": T("好公司长期拿", "quality, held for years")}
    zq = _re.search(r"([\d.]+)(?:～|–)([\d.]+)", L["在"])
    out = []
    if pick in ("g", "d"):
        z = zq[2] if zq else (_re.search(r"\d+(?:\.\d+)?", L["在"].split("**")[-1]) or [""])[0]
        if weak:
            out.append(T("**%s现在没有一套真对得上，只能小做一把反弹：等它跌到 %s 附近、站住了再买。**" % (nm, z), "**%s doesn't really fit any method now. At most, a small try at a bounce near %s once it holds.**" % (nm, z)))
        weak or out.append(T("**%s现在最对得上的，是「%s」。先别追，等它跌到 %s 以下、站住了再买。**" % (nm, N[pick], z), "**%s fits “%s” best right now. Don't chase; wait until it drops to %s or below and holds.**" % (nm, N[pick], z)) if z and float(z) < F["px"] else T("**%s现在最对得上的，是「%s」。已经到买的地方了，等它跌不动了再买。**" % (nm, N[pick]), "**%s fits “%s” best right now. It is in the buy area; buy once it stops falling.**" % (nm, N[pick])))
    elif pick == "q":
        out.append(T("**想拿几年，%s可以用「好公司长期拿」：分三次买，别一次买满。**" % nm, "**To hold %s for years, use “quality, held for years”: buy in three parts, not all at once.**" % nm))
    elif pick == "b":
        out.append(T("**%s现在最对得上的，是「走出底部，拿住」。**" % nm, "**%s fits “out of the base” best right now.**" % nm))
    elif long_:
        out.append(T("**想拿几年，%s现在过不了「好公司」那一关，先别当长期票买。**" % nm, "**To hold for years, %s does not pass the quality check now. Don't buy it as a long-term holding yet.**" % nm))
    else:
        out.append(T("**%s现在哪套都对不上，先不买。**" % nm, "**%s fits none of our methods right now. Don't buy yet.**" % nm))
    out[0] += T("现价 %s。" % r2_(F["px"]), " Price now: %s." % r2_(F["px"]))
    n0 = next((x for x in u.split("\n\n") if x.startswith(("**先知道一件事", "**Know this first", "**First, know"))), "")
    if n0:
        out += ["", n0.strip()]
    out += ["", T("**一套套对给你看**", "**How each method fits**"), "", T("| 办法（拿多久） | 对不对得上 |", "| Method (how long) | Does it fit? |"), "|---|---|"] + ["| %s | %s |" % x for x in rows]
    out += ["", T("「便宜又会赚钱」「又便宜又在涨」要一次买二三十只，单看一只定不了，这里不比。", "The two value methods need a basket of 20–30 stocks, so one stock can't be judged on them.")]
    if pick in ("g", "d"):
        out += ["", T("**照这套，现在怎么做**", "**What to do with this method**")] + [L[k] for k in ("在", "多", "损", "赚") if L[k]]
        out.append(T("- **最多拿多久：** %s" % ("半年，到期就换。财报前一天还没卖过一半，先走。" if pick == "g" else "三周没动静就走。财报前一天还没卖过一半，先走。"), "- **How long at most:** %s" % ("six months. If you haven't sold half by the day before earnings, get out." if pick == "g" else "if nothing happens in three weeks, sell. If you haven't sold half by the day before earnings, get out.")))
    elif pick == "q":
        try:
            lg = main(copy.deepcopy(data), dict(b, horizon="long"))
            lg = str(lg.get(next(iter(lg))))
            ln = [x for x in lg.split("\n") if x.startswith(("- **买多少：**", "- **第一次：**", "- **第二次：**", "- **第三次：**", "- **先看生意：**", "- **价格跌破", "- **How much", "- **First", "- **Second", "- **Third"))]
            c3_ = float(q.get("capital") or 1e5) / 30
            n3_ = int(c3_ / F["px"])
            ln = ["- **买多少：** %s这一只最多放一成，分三次，每次约 %s 美元%s。这套一次拿八到十五只，不押在一只上。" % ("按你的本金，" if q.get("capital") else "先按 10 万美元举例，", _m0(c3_), "，%d 股" % n3_ if n3_ else "（不够 1 股，就少分几次）")] + [x.replace("现在就可以放第一份。", "欠债多不多、现在贵不贵，先看一眼财报再放第一份。") if x.startswith("- **第一次：**") else x for x in ln if not x.startswith("- **买多少：**")]
        except Exception:
            ln = []
        if en:
            c3 = float(q.get("capital") or 1e5) / 30
            ln = ["- **How much:** at most a tenth of the account in this one stock (you hold 8–15 of them), in three parts of %d shares each, about $%s a part." % (int(c3 / F["px"]), _m0(int(c3 / F["px"]) * F["px"])),
                  "- **First part:** %s" % ("now. Hold the other two until it closes back above its 200-day average, %s." % r2_(F["m200"]) if F["m200"] and F["px"] < F["m200"] else "now."),
                  "- **The other two:** one after each of the next two earnings reports, if the business is still fine.", "- **When to leave:** when the reason you bought it is gone, not because the price dipped."]
        out += (["", T("**照这套，怎么做**", "**What to do with this method**")] + ln) if ln else []
    elif pick == "b":
        D = (_as_data(data) or {})["market"]["bars"]
        st = min(float(x["low"]) for x in D[-20:]) * .998
        cap, own = 1e5, False
        try:
            cap, own = (float(q["capital"]), True) if q.get("capital") else (1e5, False)
        except Exception:
            pass
        _risk_now({"bench": (_as_data(data) or {}).get("bench")}, s)
        n = int(min(cap * .01 * (_RK[0] / .005) / (F["px"] - st), cap * .1 / F["px"])) if F["px"] > st else 0
        out += ["", T("**照这套，现在怎么做**", "**What to do with this method**"), T("- **买多少：** %s买 %d 股，占一成以内。" % ("按你的本金，" if own else "先按 10 万美元举例，", n), "- **How much:** %d shares on %s, at most a tenth of the account." % (n, "your account" if own else "a $100,000 account")),
                T("- **止损：** 跌到 %s 就卖，在最近 20 天最低价下面一点，大约亏 %s 美元。" % (r2_(st), _m0(n * (F["px"] - st))), "- **Stop:** sell at %s, just under the 20-day low, a loss of about $%s." % (r2_(st), _m0(n * (F["px"] - st)))),
                T("- **怎么拿：** 每周看一次。周五收盘还在 30 周平均价（现在 %s）上面就不动，跌破就全卖，不设目标价。" % r2_(w["ma"]), "- **Hold:** check once a week. Keep it while the weekly close is above the 30-week average (now %s); sell all when it closes below. No price target." % r2_(w["ma"]))]
    else:
        wt = (None, r2_(F["m200"])) if weak else _re.search(r"收盘(?:价)?(?:涨过|站上|站回) ([\d.]+)", u) or _re.search(r"close (?:back )?above ([\d.]+)", u)
        if long_ and acc_:
            out += ["", T("**那怎么办：** 等公司把这件事查清、财报没有要改的，再来看。手里已经有的，占得多就先减，别再加。想现在就拿几年，换一只账目干净的。", "**Instead:** wait until this is resolved and no past numbers have to change. If you already own a lot of it, trim; don't add.")]
        elif long_:
            out += ["", T("**那怎么办：** 想拿几年，换一只年年赚钱、生意在长大的；不想挑，就用「只拿标普，走坏就躲」。", "**Instead:** pick a company that is profitable every year and growing, or simply hold the S&P 500 and step aside when it breaks down.")]
        else:
            out += ["", T("**什么时候再看：** %s到时候再问我一次，我重新对。" % (("收盘站回 200 日平均价 %s 上面，再走出一段上涨。" if weak else "收盘涨过 %s，说明它转强了。") % wt[1] if wt else "等它走出一段像样的上涨。"), "**When to look again:** %s Ask me again then." % ("once it closes above %s." % wt[1] if wt else "once it makes a proper move up."))]
    R_ = {"g": T("2005～2014 每年约赚 17%，2015～2021 每年约赚 13%，最惨的时候账户跌过 34%。那是一次挑好几只的成绩", "about 17% a year in 2005–2014 and 13% in 2015–2021, with a worst drop of 34%. That is for a group of stocks"),
          "d": T("2005～2021 年两万多笔，十笔里赚五笔多，两段都比随便挑一天买强。每笔赚得不多，靠守规矩", "over 20,000 trades in 2005–2021; a bit over half made money, better than buying on a random day in both periods. Each win is small"),
          "b": T("2005～2014 每年约赚 7.3%，2015～2021 每年约赚 5.2%，最深跌过 25%。十笔里只赚四五笔，靠少数几只大的", "about 7.3% a year in 2005–2014 and 5.2% in 2015–2021, with a worst drop of 25%. Only four or five in ten made money"),
          "q": T("2015～2021 每年约赚 14.5%，最深跌过 39%。只算到 2019 年底，每年只有 6.6%。那是一次拿八到十五只的成绩", "about 14.5% a year in 2015–2021 (6.6% if you stop at the end of 2019), with a worst drop of 39%. That is for 8–15 stocks held together")}
    if weak and pick in ("g", "d"):
        out += ["", T("**我们试过没有：** 「等跌回来再买」试过，可那套要先有一段像样的上涨。这只大方向还在往下，不能拿那个成绩说它，所以只放一点点钱。", "**Have we tested it?** We tested “buy the dip” on stocks that had made a proper run up first. This one is still in a downtrend, so those results don't apply. Keep it very small.")]
        out += ["", T("**记住一句：** 对不上就少做或不做，好票不止这一只。", "**One rule to keep:** weak fit, small size or no trade.")]
    elif pick:
        out += ["", T("**我们试过没有：** 试过。拿一大批美股一起试的：%s。**不是%s一只的成绩**，这一只单独能不能赚，不能保证。" % (R_[pick], nm), "**Have we tested it?** Yes, on a large set of US stocks: %s. **It is not a result for %s alone** and is no guarantee." % (R_[pick], nm))]
        out += ["", T("**记住一句：** 先看票对得上哪套，再照那一套做到底，中途别换。" , "**One rule to keep:** match the stock to a method, then stick with that method to the end.")]
    else:
        out += ["", T("**记住一句：** 对不上就等，好票不止这一只。", "**One rule to keep:** no fit, no trade. There are other stocks.")]
    bt = []
    if pick in ("g", "d") and can:
        bt.append(T("→ 就用这套，跌到 %s 提醒我？" % z, "→ Use this method and alert me at %s?" % z) if z and float(z) < F["px"] else T("→ 就用这套，我买了以后怎么盯？", "→ Use this method. What do I watch after I buy?"))
    if not long_:
        bt.append(T("→ 我想拿好几年，%s适合哪套？" % nm, "→ I want to hold %s for years. Which method fits?" % nm))
    else:
        bt.append(T("→ 我只想做几周，%s适合哪套？" % nm, "→ I only want to hold %s for weeks. Which method fits?" % nm))
    bt.append(T("→ 想看细一点的专业版？", "→ Can I see the detailed version?") if pick in ("g", "d") else T("→ 帮我找几只现在对得上的？", "→ Find me a few stocks that fit now?"))
    if str(q.get("rule") or "").lower() in ("pullback", "等跌回来", "等回踩"):      # V0.34.1（C-1231-38、《1785》）：专家、技能自己量哪一段涨幅，量法不一样，同一只票两个答案；改成程序定
        nm_r = T("等跌回来再买", "buy the dip")
        each = 0.0
        try:
            each = float(q.get("each") or 0)
        except Exception:
            pass
        o2 = []
        if can and ok["d"]:
            z_ = zq[2] if zq else (_re.search(r"\d+(?:\.\d+)?", L["在"].split("**")[-1]) or [""])[0]
            wait_ = z_ and float(z_) < F["px"]
            o2.append(T("**%s符合「%s」。%s**现价 %s。" % (nm, nm_r, "先别追，等它跌到 %s 以下、站住了再买。" % z_ if wait_ else "已经到买的地方了，等它跌不动了再买。", r2_(F["px"])), "**%s fits “%s”. %s** Price now: %s." % (nm, nm_r, "Don't chase; wait until it drops to %s or below and holds." % z_ if wait_ else "It is at the buying area; wait until it stops falling.", r2_(F["px"]))))
            ln = {k: L[k] for k in ("在", "多", "损", "赚")}
            if each > 0:
                st_ = _re.search(r"\d+(?:\.\d+)?", ln["损"].split("**")[-1])
                sh_ = _re.search(r"(?:买|buy) (\d+)", ln["多"].split("**")[-1]) or _re.search(r"(\d+) (?:股|shares)", ln["多"])
                e_ = float(z_) if z_ else F["px"]
                _risk_now({"bench": (_as_data(data) or {}).get("bench")}, s)
                half = _RK[0] < .005
                n_ = int(each * (.5 if half else 1) / e_)
                if sh_:
                    n_ = min(n_, int(sh_[1]))
                loss_ = n_ * (e_ - float(st_[0])) if st_ else 0
                ln["多"] = T("- **买多少：** 按每只最多 %s 美元，买 %d 股%s。" % (_m0(each), n_, "（大盘还没站稳，减一半）" if half else ""), "- **How much:** at most $%s a stock: %d shares%s." % (_m0(each), n_, " (halved, because the market is weak)" if half else "")) if n_ else T("- **买多少：** 每只最多 %s 美元，不够买 1 股，换一只便宜点的。" % _m0(each), "- **How much:** $%s is not enough for one share. Pick a lower-priced stock." % _m0(each))
                if st_:
                    ln["损"] = T("- **止损：** 跌到 %s 就卖，大约亏 %s 美元。" % (st_[0], _m0(loss_)), "- **Stop:** sell at %s, a loss of about $%s." % (st_[0], _m0(loss_)))
        else:
            o2.append(T("**%s现在不符合「%s」，先不买。**现价 %s。" % (nm, nm_r, r2_(F["px"])), "**%s does not fit “%s” right now. Don't buy yet.** Price now: %s." % (nm, nm_r, r2_(F["px"]))))
            ln = {}
        if n0:
            o2 += ["", n0.strip()]
        if ln:
            o2 += ["", T("**怎么做**", "**What to do**")] + [ln[k] for k in ("在", "多", "损", "赚") if ln[k]]
            o2.append(T("- **最多拿多久：** 三周没动静就走。财报前一天还没卖过一半，先走。", "- **How long at most:** if nothing happens in three weeks, sell. If you haven't sold half by the day before earnings, get out."))
        else:
            w2 = (None, r2_(F["m200"])) if weak else _re.search(r"收盘(?:价)?(?:涨过|站上|站回) ([\d.]+)", u) or _re.search(r"close (?:back )?above ([\d.]+)", u)
            o2 += ["", T("**为什么：** %s" % ("大方向还在往下。这套要先有一段像样的上涨，大跌后的反弹不算。" if weak else "现在没有清楚的买点。"), "**Why:** %s" % ("the bigger trend is still down. This method needs a proper run up first; a bounce after a big fall doesn't count." if weak else "there is no clear entry right now."))]
            o2 += ["", T("**什么时候再看：** %s" % (("收盘站回 200 日平均价 %s 上面，再走出一段上涨。" if weak else "收盘涨过 %s，说明它转强了。") % w2[1] if w2 else "等它走出一段像样的上涨。"), "**When to look again:** %s" % ("once it closes above %s." % w2[1] if w2 else "once it makes a proper move up."))]
        o2 += ["", T("**记住一句：** %s" % ("没到位置，就不动手。" if ln else "对不上就等，好票不止这一只。"), "**One rule to keep:** %s" % ("no price, no trade." if ln else "no fit, no trade. There are other stocks."))]
        b2 = [T("→ 到了价提醒我？", "→ Alert me when it gets there?") if ln else T("→ 站上这个价提醒我？", "→ Alert me when it gets back above that price?") if w2 else T("→ 它要走到什么样才算符合？", "→ What would make it fit?"), T("→ 换一只，帮我挑个现在符合的？", "→ Find me one that fits now?")]
        r_ = {"回答就照这个写（整份照抄，价位、股数不改；量哪一段涨幅程序定好了，不自己另量）": "\n".join(o2), "最后给这几条下一步（照抄）": "\n".join(b2)}
        for k_ in ("chart", "chart_plan"):
            if ln and o.get(k_):
                r_[k_] = o[k_]
        return r_
    ret = {"回答就照这个写（整份照抄：第一行、表格每一行、每个数字，一条不少；「先知道一件事」有就加在第一行下面）": "\n".join(out), "最后给这几条下一步（照抄）": "\n".join(bt), "他后面接着问（买了、涨了跌了、改哪一步）": "都照选中的这一套说，不换别的办法；价位、股数就用上面这一份。"}
    for k_ in ("chart", "chart_plan"):          # 对得上、给了价位的，图也带上（V0.34.1）
        if pick in ("g", "d") and can and o.get(k_) and not q.get("_in"):
            ret[k_] = o[k_]
    if not q.get("_in"):                      # 他多半接着点「我想拿好几年」：同一次就备好，免得他点了，小星自己另写一份、漏掉分三次怎么买
        try:
            r9 = _fit(data, dict(q, horizon="short" if long_ else "long", _in=1))
            ret["收起来的：他说「%s」，整份照抄这一份，不再算、不自己另写（第一次不写）" % ("我只想做几周" if long_ else "我想拿好几年")] = str(r9[next(iter(r9))]) + "\n" + str(r9.get("最后给这几条下一步（照抄）") or "")
        except Exception:
            pass
    return ret


def main(data, params=None):
    miss = False
    try:
        q = _as_params(params)
        q = dict(q) if isinstance(q, dict) else {}
        d = _as_data(data) or {}
        it = d.get("intraday") or {}
        only = str(q.pop("daily_only", "")).lower() in ("1", "true", "yes")
        fl_ = str(q.pop("from_list", "")).lower() in ("1", "true", "yes")
        if fl_ and str(q.get("need") or "") in ("", "buy"):      # V0.33.73：名单里已经给过价位的，接着问买法、问专业版，都用名单那一套（工单 C-1230-16：同一只票隔 4 分钟两套价位）
            only, d = True, {k: v for k, v in d.items() if k != "intraday"}
            data, it = d, {}
        s = str(q.get("symbol") or (d.get("market") or {}).get("symbol") or "").upper()
        need = str(q.get("need") or "")
        h1ok_ = str(q.pop("h1_ok", "")).lower() in ("1", "true", "yes")
        coin_ = str(q.get("asset_type", "")).lower() == "crypto" or s in ("BTC", "ETH")
        if isinstance(it, dict) and it.get("bars") and not coin_ and not q.get("_raw"):
            # V0.33.97：同一只票价位对不上，根子在盘中那份：平台的 1 小时线按整点切，和 5 分钟线合出来的不是一回事（2021 真行情 81 天里 39 天价位不一样）；起点差几天也会不一样（81 天里 5 天）
            it, step_ = _fix_it(it)
            d = dict(d, intraday=it)
            data = d
            if _GATE and step_ >= 50 and not h1ok_ and need in ("", "buy", "stop", "add", "fit"):
                return {"🔴 先别回答，盘中那份不对": "intraday 那份不对（用成了 1 小时线，或者只取了一个来月），算出来和别处对不上。把它的 interval 换成 5min、起点放三个月前，别的不动，新调一次。5 分钟线真的取不到（平台说缺数据），才在 params_json 里加 \"h1_ok\":true，还用 1h 再调。"}
        if need == "fit":
            return _fit(data, dict(q, **({"daily_only": True} if only else {})))
        miss = _GATE and not (isinstance(it, dict) and it.get("bars")) and not q.get("_raw") and need in ("", "buy", "stop", "add", "short") and str(q.get("horizon", "")).lower() not in ("long", "长期") and s not in _BROAD9 | _BOND9 | _LEV9 and str(q.get("asset_type", "")).lower() != "crypto" and s not in ("BTC", "ETH") and bool((d.get("market") or {}).get("bars"))
        if miss and not only:
            return {"🔴 先别回答，还差一份数据": "少了 5 分钟线，算出来会换成另一套计划，同一只票前后对不上。照模板把 market、intraday、bench 三份一起放进 datasets 再调一次；不要用 get_market_data 取回来的行情代替，那份是复权的。平台说 5 分钟线取不到，先换 1h；还取不到，才在 params_json 里加 \"daily_only\":true 再调。"}
        # V0.33.0：没先查新闻就算，计划里会印一句「我这次没查」，结尾又说查到了，财报日也丢在外面（摩根大通，12-29 两遍都这样）
        ck_ = str(q.pop("checked", "")).lower() in ("1", "true", "yes")
        bars_ = (d.get("market") or {}).get("bars") or []
        had_ = "acct" in q
        dt_ = str(q.pop("detail", "")).lower()
        pro_ = dt_ in ("pro", "专业", "true", "1", "both", "两边")
        # V0.33.15（Lin 12-29）：问「做多还是做空」，追问做多时，QQQ 被当成买来长期放着的基金，给了三个月定投，和前面的空单对不上
        if _GATE and not ck_ and not pro_ and not q.get("_raw") and s in _BROAD9 and need in ("", "buy") and not any(q.get(k) for k in ("horizon", "who", "shares", "weight_pct", "side")) and bars_:
            return {"🔴 先别回答，还差一步": "没带 horizon。翻一遍这段对话：他说过做多、做空、这个位置、止损、几天到几周的，放 \"horizon\":\"short\"；只是想买来放着、定投、几年不动的，放 \"horizon\":\"long\"。一句里做多做空都问的，改放 \"detail\":\"both\"。补上以后，别的不动，重新调一次（用全新的调用，别用 retry，平台不让 retry 改参数）。"}
        said_ = str(q.pop("said", "")).lower() in ("1", "true", "yes")
        ten_ = _re.fullmatch(r"\D*(?:100[,，]?000|10\s*万)\D*", str(q.get("acct") or "")) and q.get("shares") not in (None, "") and not said_
        ac_ = _acct(q, float((bars_[-1] or {}).get("close") or 0) if bars_ else 0)
        if _GATE and not ck_ and ("news" not in q or not ac_) and not q.get("_raw") and need in ("", "buy", "stop", "add") and str(q.get("lang", "")).lower() not in ("en", "both") and s not in _BROAD9 | _BOND9 | _LEV9 and infer_kind(q) != "etf" and s not in ("BTC", "ETH") and str(q.get("asset_type", "")).lower() != "crypto" and (d.get("market") or {}).get("bars"):
            w_ = [] if ac_ else [("acct 没看懂。" if had_ else "没带 acct。") + "翻一遍这段对话：用户说过账户或本金一共多少钱，acct 填「总额 100000」；报过几只持仓和现金，手里的股票也算他的钱，填一条加法，股数乘现价再加现金，一样都不能少，不许只填现金，像 \"50*271+20*481+30000\"，不用自己加；都没说，或者只报了这一只，填「没说」。别拿 10 万当他的钱，前面你自己举例说过的 10 万也不算。"]
            if "news" not in q:
                w_.append("没带 news。把查到的伤到这家公司的事写成一句放进 news（哪天、什么事、谁说的；这段对话里讲过了、或者真没有，就填「没有」），查到的下次财报日放进 earn（像 2027-01-14，没有就不放），实在没法查，加 \"checked\":true。")
            return {"🔴 先别回答，还差一步": "".join(w_) + "补上以后，别的不动，重新调一次（用全新的调用，别用 retry，平台不让 retry 改参数）。"}
        if _GATE and not ck_ and ten_ and not q.get("_raw"):      # V0.33.28（B-1229-21）：没报账户，三遍里有一遍填了默认的 10 万，叫人先卖 20 股
            return {"🔴 先别回答，还差一步": "acct 填了正好 10 万。翻一遍这段对话：用户自己说过账户一共 10 万，就加 \"said\":true；「先按 10 万美元举例」是你说的，不算他说的，acct 改填「没说」。别的不动，重新调一次（用全新的调用，别用 retry，平台不让 retry 改参数）。"}
        params = dict(q)
    except Exception:
        miss = False
    try:
        if pro_ and str(q.get("lang", "")).lower() not in ("en", "both"):
            return _pro2(data, q, dt_ in ("both", "两边"))
    except Exception:
        pass
    out = _main_gate(data, params)
    try:                                      # V0.33.32：同一份里另有一个按 10 万、按 0.5% 算的股数，小星念了出来，一份答案两个股数（22 和 45）
        def _one(o):
            if isinstance(o, dict):
                return {k: _one(v) for k, v in o.items()}
            if isinstance(o, list):
                return [_one(v) for v in o]
            if isinstance(o, str) and _re.search(r"举个例子：\d+ 万本金|按你说的本金|最多够买 \d+ 股", o) and not o.startswith("**"):
                return "买几股，只用上面那一份的数，这里不另给。"
            return o
        if isinstance(out, dict) and not q.get("_raw") and next(iter(out), "").startswith("回答就照这个写"):
            k0 = next(iter(out)); out = {k: (v if k == k0 else _one(v)) for k, v in out.items()}
    except Exception:
        pass
    try:
        k0 = next(iter(out), "") if isinstance(out, dict) else ""
        if _BRIEF[0] and str(k0).startswith("回答就照这个写") and isinstance(out[k0], str) and need in ("", "buy", "stop") and not q.get("_raw") and str(q.get("lang", "")).lower() not in ("en", "both") and not any(q.get(x) for x in ("who", "try_stop", "full")):
            if str(q.get("horizon", "")).lower() in ("months", "month", "几个月"):
                out = dict(out); out[k0] = _months(out[k0])
            out = dict(out); out[k0] = _one_share(_own_loss(out[k0], q))
            out[k0] = _re.sub(r"^\*\*现在先别买，等它跌回来一点。到 [\d.]+～([\d.]+) 站住了，[^*]*\*\*", r"**现在先别买，等它跌到 \1 以下、站住了再买。**", out[k0])      # 第一行只留一个数（真人测：一行四个数，要重读一遍）
            if str(q.get("again", "")).lower() in ("1", "true", "yes"):      # 同一只刚给过整份，只是换了本金问买几股：三行
                l9 = [x for x in out[k0].split("\n") if x.startswith(("- **买多少：**", "- **止损：**", "- **赚了怎么办：**", "- **在哪买：**"))]
                if len(l9) >= 3:
                    n9_ = _re.search(r"买 (\d+) 股", "\n".join(l9))
                    return {k0: "**%s**\n\n%s" % (("按你这笔钱，买 %s 股。" % n9_[1] + "".join("%s。" % x for x in [_re.sub(r"[，（].*", "", m9) for m9 in _re.findall(r"\*\*(?:赚了怎么办|止损)：\*\* ([^。]*)", "\n".join(l9))])) if n9_ else "按你这笔钱，先不买。", "\n".join(sorted(l9, key=lambda x: 0 if "买多少" in x else 1)))}
            a9, b9 = _brief(out[k0])
            if b9 and len(a9) < len(out[k0]):
                try:
                    mk9 = (_as_data(data) or {}).get("market") or {}
                    a9 = _why3(a9, b9, mk9.get("bars"), mk9.get("actions"))
                    if "**为什么是这条线：**" in a9:      # 手里有的：大资金那句放在「大方向」前面
                        mo9 = _money(mk9.get("bars"), mk9.get("actions"))
                        if mo9:
                            a9 = a9.replace("\n\n**记住一句：**", "\n\n**大资金：** " + mo9 + "\n\n**记住一句：**", 1)
                except Exception:
                    pass
                if need != "stop" and str(q.get("ask", "")).lower() in ("both", "buy_or_sell"):      # V0.33.46：问「该买还是该卖」，手里有的怎么办也给一行
                    try:
                        h9 = _main_gate(copy.deepcopy(data), {"symbol": q.get("symbol"), "need": "stop", "shares": 100, "cost": float(bars_[-1]["close"]), "lang": "zh", "news": "没有", "acct": "没说"})
                        h9 = str(h9.get(next(iter(h9))))
                        ln9, up9 = _re.search(r"收盘(?:价)?低于 ([\d.]+)", h9), _re.search(r"涨到 ([\d.]+) (?:先)?卖", h9)
                        sl9 = _re.search(r"\*\*止损：\*\*[^\n]*?(?:低于|跌到|跌破) ([\d.]+)", a9)
                        if ln9 and sl9 and float(sl9[1]) < float(ln9[1]):        # V0.33.49：新买的 437.83 卖，手里的 445.84 就卖，两个数挨着看懵
                            a9 = a9.replace("\n\n**为什么**", "\n\n**手里已经有的：** 先拿着，现在别加。在哪卖、卖几股，要看你的成本：告诉我成本和股数，我给你算好。\n\n**为什么**", 1)
                        elif ln9:
                            a9 = a9.replace("\n\n**为什么**", "\n\n**手里已经有的：** 先拿着。%s收盘低于 %s，全卖。告诉我成本和股数，我给你算到几股。\n\n**为什么**" % ("涨到 %s，先卖一半；" % up9[1] if up9 else "", ln9[1]), 1)
                    except Exception:
                        pass
                v9 = "它平常有多晃" in b9
                u9 = _re.match(r"\*\*现在先不买，等它收盘涨过 ([\d.]+)", a9)
                bt9 = "**试过：**" in a9                     # V0.33.45（Lin 12-30 14:03）：策略、框架、回测是别家没有的，第一份就给他入口
                nx9 = (["→ 涨过 %s 提醒我" % u9[1]] if u9 else []) + (["→ 拿这套办法，回测一下这只票？"] if bt9 else ["→ 这条线是怎么来的？"] if not u9 else []) + (["→ 换成长期投资，巴菲特会怎么看它？"] if not u9 and s not in _BROAD9 | _LEV9 else [])
                new9 = {}
                for k, v in out.items():
                    new9["回答就照这个写（从头到尾照抄：标题、条目、数字一个不改、一条不少，「为什么」那几条全留，不自己另写一份；公司文件说「披露控制有效」不算事，一个字不写）" if k == k0 else k] = a9 if k == k0 else v
                    if k == k0:
                        new9["最后给这几条下一步（照抄；这段对话没给过专业版入口的，再加一条「→ 想看细一点的专业版？」；这几条后面什么都不再写；「先知道一件事」上面有就照抄，上面没有就是没有，不自己补）"] = "\n".join(nx9)
                        new9["收起来的（第一次不写，也别提「还有别的」；他点了、问到了，才把对应那一段照抄）"] = b9
                out = new9
    except Exception:
        pass
    try:
        if miss and isinstance(out, dict):
            k = next(iter(out), "")
            if str(k).startswith("回答就照这个写") and isinstance(out[k], str) and str(q.get("lang", "")).lower() not in ("en", "both"):
                out[k] += "\n\n这次分钟线没取到，只用日线算的；等取到了再问一遍，价位可能会变。" if not fl_ else ""
    except Exception:
        pass
    try:                                          # V0.33.74：「记住一句」永远放最后，后面不再有别的（工单 C-1230-06）
        k = next(iter(out), "") if isinstance(out, dict) else ""
        if str(k).startswith("回答就照这个写") and isinstance(out[k], str) and out[k].count("**记住一句：**") == 1:
            ps_ = out[k].strip().split("\n\n")
            i_ = next((i for i, x in enumerate(ps_) if x.startswith("**记住一句：**") and "\n" not in x), None)
            if i_ is not None and i_ < len(ps_) - 1:
                out[k] = "\n\n".join(ps_[:i_] + ps_[i_ + 1:] + [ps_[i_]])
    except Exception:
        pass
    return out


# V0.33.71（技术 12-30 对照时查到）：原来按「每 12 根一组」合 1 小时线，5 分钟线缺一根，后面的小时就全错位（ULTA 缺 4 根，14 个小时错位）。
# 改成看时间：开盘起每 60 分钟一段，缺几根都落在自己那一段里。一根不缺时，和原来一字不差。
_merge_by_count = merge


def _mins(x):
    m = _re.search(r"[T ](\d{2}):(\d{2})", str(x))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def merge(bars, n):
    if not bars or n < 2:
        return _merge_by_count(bars, n)
    hour = n > 4 and _mins(bars[0]["date"]) is not None
    if not hour and not (n == 4 and "_slot" in bars[0]):
        return _merge_by_count(bars, n)              # 平台直接给的 1 小时线、没有钟点的，照旧
    days = {}
    for b in bars:
        days.setdefault(str(b["date"])[:10], []).append(b)
    if hour:
        firsts = [_mins(v[0]["date"]) for v in days.values()]
        step = _bar_minutes(bars)
        width = step * n
        full = sorted(firsts)[len(firsts) // 2]
        rnd = min(firsts) < 60 and max(_mins(v[-1]["date"]) for v in days.values()) >= 1380      # 全天交易的币
        utc = not rnd and full >= 780                # 时间给的是 UTC：夏令时 13:30 开盘，冬令时 14:30
    out = []
    for d in sorted(days):
        v, g = days[d], {}
        for b in v:
            if hour:
                f = _mins(v[0]["date"])
                a = 0 if rnd else ((810 if f < 870 else 870) if utc else 570)
                k = (_mins(b["date"]) - a) // width
            else:
                k = b["_slot"] // 4
            g.setdefault(k, []).append(b)
        for k in sorted(g):
            x = g[k]
            r = {"date": x[-1]["date"], "open": x[0]["open"], "close": x[-1]["close"], "high": max(y["high"] for y in x), "low": min(y["low"] for y in x), "volume": sum(y["volume"] for y in x)}
            if hour:
                r["_slot"] = k
            out.append(r)
    return out


_main_v85 = main


def _weak_no(data, q, out):
    """V0.34.3（Lin 01-01 11:30 定）：大方向往下的票，问「能买吗」和问「适合哪套」一个口径：先不买，写清涨回哪个价再看；他明说想抢反弹（bounce），才给小仓位的买法。"""
    need = str(q.get("need") or "").lower()
    if not _GATE or need not in ("", "buy") or q.get("_raw") or q.get("_in") or q.get("bounce") or q.get("side") or q.get("shares") not in (None, "") or str(q.get("horizon") or "").lower() in ("long", "长期"):
        return out
    s = _sym9(q) or str(((_as_data(data) or {}).get("market") or {}).get("symbol") or "").upper()
    k0 = next(iter(out), "")
    u = out.get(k0)
    if s in _BROAD9 | _BOND9 | _LEV9 or not isinstance(u, str) or "先别回答" in str(k0) or str(q.get("asset_type", "")).lower() == "crypto":
        return out
    F = _fit_facts(data, s)
    if not (F["m200"] and F["px"] < F["m200"] and (F["r120"] or 0) < 0):
        return out
    en = not _re.search(r"[\u4e00-\u9fff]", u.split("\n")[0].replace(str(q.get("name") or ""), ""))
    m = r2(F["m200"])
    if str(q.get("detail") or "").lower() in ("pro", "专业", "true", "1", "both", "两边"):
        a, _, b = u.partition("\n")
        o = dict(out)
        o[k0] = a + "\n\n" + ("**The bigger trend is still down, so the default is not to buy. The long side below is only a bounce trade, at half the usual size.**" if en else "**大方向还在往下，平常先不买。下面做多那份只是抢反弹，真要做，也只用平时一半的量。**") + "\n" + b
        return o
    nm = str(q.get("name") or s)          # V0.34.5：没给买点的那种「先不买」也走这里，不然会另报一个近得多的价让他回来买（英伟达 01-01 实测）
    ps = [x.strip() for x in u.split("\n\n") if x.strip()]
    if en:
        p_ = _re.search(r"Price now: \d[\d,]*(?:\.\d+)?", u)
        kn = [x for x in ps if x.startswith("**Know this first")]
        t = ["**%s is still in a downtrend. Don't buy it yet.** %s" % (nm, (p_[0] + ".") if p_ else "Price now: %s." % r2(F["px"]))] + kn
        t += ["**Why:** the bigger trend is down; it is below its 200-day average, %s, and lower than six months ago. We tested buying stocks while they fall, on 2005-2021 US data: it made no money in either period." % m,
              "**When to look again:** after it closes back above %s and makes a proper move up. Ask me again then." % m,
              "**One rule to keep:** down a lot doesn't mean it's done falling."]
        bt = ["→ Alert me when it closes above %s?" % m, "→ I want to try a bounce anyway. How?", "→ Find me a few that fit now?"]
    else:
        p_ = _re.search(r"现价 [^。\n]*。", ps[0])
        rest_ = ps[0][p_.end():].strip() if p_ else ""
        co_ = [x for x in ps if x.startswith("**公司：**")]
        kn = [x for x in ps if x.startswith("**先知道一件事")]
        own = [x for x in ps if x.startswith("**手里已经有的")]
        big = [_re.sub(r"(?:：这次涨先当反弹做，少买一点，别拿太久|，少买一点，别拿太久)", "", x) for x in ps if x.startswith("**大方向：**")]
        wy = next((x for x in ps if x.startswith("**为什么**")), "")
        bl = [x for x in u.split("\n") if x.startswith(("- **位置：**", "- **大资金：**", "- **贵不贵：**"))] if wy or "- **位置：**" in u else []
        try_ = "大跌以后去接，我们拿 2005 到 2021 年的美股试过，两段都没赚到钱。等它重新转强、跌回来再买，两段都赚。"
        t = ["**%s大方向还在往下，先不买。**%s" % (nm, p_[0] if p_ else "现价 %s。" % r2(F["px"]))] + kn + own
        if bl:
            t.append("**为什么**\n\n" + "\n".join(bl + ["- **试过：** " + try_]))
        else:
            if not big and len(rest_) > 12:
                big = ["**大方向：** " + _re.sub(r"(?:：这次涨先当反弹做，少买一点，别拿太久|，少买一点，别拿太久|，别买太多)", "", rest_)]
            big = [x.replace("上上下下，没有明显的方向", "上上下下，还没转上来") for x in big]
            t += big + co_ + ["**为什么先不买：** " + try_]
        if str(q.get("who") or "").lower() in ("fear", "retire", "busy"):      # V0.34.4（Lin 01-01 12:40）：又怕亏又想买英伟达，就等日线转成上涨再买
            t.append({"fear": "**你怕亏，就更该等。**", "retire": "**养老的钱，更该等。**", "busy": "**你没空盯，就更该等。**"}[str(q["who"]).lower()] + "等它的日线重新转成上涨再买，少赚开头一段，换个踏实。这段时间不用干等：五年以上不用的钱，可以先用「只拿标普，走坏就躲」，一个月只看一次。")
        t += ["**什么时候再看：** 收盘站回 200 日平均价 %s 上面，再走出一段上涨。到时候再问我一次。" % m, "**记住一句：** 跌得多，不等于跌完了。"]
        bt = ["→ 站上 %s 提醒我？" % m, "→ 我就想抢一把反弹，怎么做？", "→ 帮我找几只现在对得上的？"]
    return {"回答就照这个写（整份照抄，不另给买价、股数、止损）": "\n\n".join(t), "最后给这几条下一步（照抄）": "\n".join(bt),
            "他点了、或者明说「想抢反弹」": "别的都不动，params_json 加 \"bounce\":true 再调一次，照抄那一份：只用平时一半的量。"}


def main(data, params=None):
    out = _main_v85(data, params)
    try:
        q_ = _as_params(params)
        if isinstance(out, dict) and isinstance(q_, dict):
            out = _weak_no(data, q_, out)
    except Exception:
        pass
    if not _CHART_NEW or not isinstance(out, dict) or "chart_plan" not in out:
        return out
    try:
        q = _as_params(params)
        q = q if isinstance(q, dict) else {}
        ch = _chart_new(out.pop("chart_plan"), "market", str(q.get("asset_type", "")).lower() == "crypto")
        if ch:
            out["chart"] = ch
    except Exception:
        out.pop("chart_plan", None)               # 图出不来，不能连累文字
    return out


# ---- portfolio_plan 原样装进来（不改写）
import types as _types
_pp = _types.ModuleType("portfolio_plan")
exec(compile('"""整个仓位怎么调：按「单只上限 + 整体最多亏多少」算每只留多少股、减多少股。只算数，同样的输入每次结果一样。\n\n用法：main(data, params)。params：\n  positions     [{"symbol":"NVDA","shares":567,"price":141.22,"stop":120.5,"cost":95}, ...]\n                price = 现价（日线收盘），stop = 这只票的退出线（技术面那一套算出来的保护线或作废线）。cost 可不给。\n  account_value 账户总额（美元）。不给就用「持仓市值合计 + cash」。\n  cash          现金，可不给。\n  max_single_pct 单只最多占账户的百分之几，默认 25。\n  max_loss      整体最多亏多少钱（美元），可不给；也可以给 max_loss_pct（占账户的百分之几）。都不给，默认 10%。\n"""\nimport math\n\nALLOWED = {"positions", "account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct", "lang"}\nP_ALLOWED = {"symbol", "shares", "price", "stop", "cost"}\nBROAD = set("SPY VOO IVV SPLG VTI ITOT SCHB VT VXUS VEA QQQ QQQM RSP DIA SCHD VYM VIG".split())\n\n\ndef _f(x):\n    return "{:,.0f}".format(x)\n\n\ndef main(data=None, params=None):\n    try:\n        p = dict(params or {})\n        bad = [k for k in p if k not in ALLOWED]\n        if bad:\n            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}\n        pos = p.get("positions") or []\n        if not pos:\n            return {"error": "没给持仓", "例子": \'{"positions":[{"symbol":"NVDA","shares":100,"price":140,"stop":125}],"account_value":200000,"max_loss":30000}\'}\n        rows = []\n        for q in pos:\n            bad = [k for k in q if k not in P_ALLOWED]\n            if bad:\n                return {"error": "持仓里不认识的名字：" + "、".join(bad), "能用的": sorted(P_ALLOWED)}\n            sh, px = float(q.get("shares") or 0), float(q.get("price") or 0)\n            if sh <= 0 or px <= 0:\n                return {"error": "%s 缺股数或现价" % q.get("symbol")}\n            st = q.get("stop")\n            st = float(st) if st not in (None, "") else None\n            if st is None or st <= 0 or st >= px:\n                st = None\n            rows.append({"symbol": str(q.get("symbol", "")).upper(), "shares": int(sh), "price": px, "stop": st, "cost": q.get("cost")})\n        mv = sum(r["shares"] * r["price"] for r in rows)\n        cash = float(p.get("cash") or 0)\n        acct = float(p.get("account_value") or p.get("capital") or 0) or (mv + cash)\n        if not cash and acct > mv:\n            cash = acct - mv\n        cap_pct = float(p.get("max_single_pct") or 25)\n        default_loss = not (p.get("max_loss") or p.get("max_loss_pct"))\n        max_loss = float(p.get("max_loss") or 0) or acct * float(p.get("max_loss_pct") or 10) / 100.0\n        # 第一步：单只上限\n        for r in rows:\n            cap_sh = int(math.floor(acct * cap_pct / 100.0 / r["price"]))\n            r["keep"] = min(r["shares"], cap_sh)\n            if r["symbol"] in BROAD or (not p.get("max_single_pct") and r["shares"] * r["price"] <= acct * (cap_pct + 2) / 100.0):   # V0.30.89：宽基是一篮子股票，不算单只；只超一点点（25%～27%）不叫人卖 1 股\n                r["keep"] = r["shares"]\n            r["why"] = ["超过单只上限 %g%%" % cap_pct] if r["keep"] < r["shares"] else []\n        # 第二步：整体最多亏多少（每只按跌到退出线算；没给退出线的按跌 15% 算）\n        def risk(r):\n            return r["keep"] * (r["price"] - (r["stop"] if r["stop"] else r["price"] * 0.85))\n        tot = sum(risk(r) for r in rows)\n        if tot > max_loss and tot > 0:\n            f = max_loss / tot\n            for r in rows:\n                k2 = int(math.floor(r["keep"] * f))\n                if k2 < r["keep"]:\n                    r["why"].append("整体风险超过上限，按同一个比例减")\n                r["keep"] = k2\n        out_rows, zh_parts, en_parts = [], [], []\n        new_mv = 0.0\n        for r in rows:\n            cut = r["shares"] - r["keep"]\n            val = r["keep"] * r["price"]\n            new_mv += val\n            exit_line = r["stop"] if r["stop"] else round(r["price"] * 0.85, 2)\n            out_rows.append({"代码": r["symbol"], "现在": r["shares"], "留": r["keep"], "减": cut, "退出线": exit_line,\n                             "退出线怎么来的": "技术面算出来的" if r["stop"] else "没给，按现价下方 15% 估的",\n                             "留下的占账户": "%.0f%%" % (val / acct * 100), "跌到退出线亏": round(r["keep"] * (r["price"] - exit_line)),\n                             "为什么减": "；".join(r["why"]) if cut else "不用减"})\n            pl = ("，成本 %s、现在%s %s 美元" % (r["cost"], "浮盈" if r["price"] >= float(r["cost"]) else "浮亏", _f(abs((r["price"] - float(r["cost"])) * r["shares"])))) if r.get("cost") else ""\n            zh_parts.append("%s %s（留 %d 股，占 %.0f%%，退出线 %s%s）" % (r["symbol"], ("减 %d 股" % cut) if cut else "不动", r["keep"], val / acct * 100, exit_line, pl))\n            en_parts.append("%s: %s (keep %d, %.0f%% of the account, exit line %s)" % (r["symbol"], ("sell %d" % cut) if cut else "no change", r["keep"], val / acct * 100, exit_line))\n        new_tot = sum(x["跌到退出线亏"] for x in out_rows)\n        sold = sum((r["shares"] - r["keep"]) * r["price"] for r in rows)\n        gap = acct - mv - cash\n        new_cash = cash + sold if (p.get("cash") not in (None, "") and abs(gap) > acct * 0.01) else acct - new_mv\n        res = {"账户总额": round(acct), "单只上限": "%g%%" % cap_pct,\n               "整体最多亏": {"金额": round(max_loss), "来源": "默认值（账户的 10%，用户可以改）" if default_loss else "用户给的"},\n               "每只": out_rows, "调完以后": {"现金": round(new_cash), "现金占": "%.0f%%" % (new_cash / acct * 100), "全部跌到退出线合计亏": new_tot,\n                                         "占账户": "%.1f%%" % (new_tot / acct * 100)},\n               "调之前": {"全部跌到退出线合计亏": round(tot if tot else 0)}}\n        res["中文"] = "按单只不超过账户 %g%%、整体最多亏 %s%s 算：" % (cap_pct, _f(max_loss), "（默认值，你可以改）" if default_loss else "") + "；".join(zh_parts) + \\\n                    "。调完现金约 %s（占 %.0f%%）；全部跌到退出线合计亏约 %s，占账户 %.1f%%。" % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100) + (("（调完现金 = 你报的现金 %s + 卖出所得 %s；你报的账户总额比持仓加现金多 %s，这笔差额没当成现金，请核一下）" % (_f(cash), _f(sold), _f(gap))) if (p.get("cash") not in (None, "") and abs(gap) > acct * 0.01) else "")\n        res["English"] = "With a %g%% cap per position and a total loss limit of $%s%s: " % (cap_pct, _f(max_loss), " (a default you can change)" if default_loss else "") + "; ".join(en_parts) + \\\n                         ". After that, cash is about $%s (%.0f%%); if every exit line is hit the total loss is about $%s, %.1f%% of the account." % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100)\n        lang = str(p.get("lang") or "").lower()\n        if lang == "zh":\n            res.pop("English")\n        elif lang == "en":\n            res.pop("中文")\n        return res\n    except Exception as e:\n        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}\n', "portfolio_plan.py", "exec"), _pp.__dict__)


# ===== 多只一起算（卡瘦身 v0.7，2026-12-19）：比强弱、整个仓位怎么调，都只调这一次 =====
# data 里每只票两份：market_代码（日线）、intraday_代码（5 分钟线）。params：
#   比强弱：    {"symbols":["TQQQ","SOXL"],"lang":"zh"}
#   整个仓位：  {"positions":[{"symbol":"NVDA","weight_pct":40},{"symbol":"TSLA","shares":153,"cost":300}],
#               "account_value":200000,"max_loss":30000,"max_single_pct":25,"lang":"zh"}
#   每只给 shares（股数）、weight_pct（占账户百分之几）、value（市值）三样里的一样就行。
_one_main = main
_BRIEF[0] = False                                # 几只一起算，要整份的来拆
_CHART_NEW = False                            # 名单要用旧的 chart_plan 认买点，不画图
_GATE = False                                 # 几只一起算、选股只带日线的，不拦


_SKIP9 = set("JPM BAC WFC C USB PNC TFC COF MTB FITB HBAN RF KEY CFG ZION CMA EWBC WAL FHN SSB PNFP BOKF CFR WBS ALLY SYF GS MS SCHW RJF LPLA IBKR HOOD SF JEF STT NTRS BK TW MKTX VIRT CBOE CME ICE NDAQ BRK.A BRK.B ALL PGR TRV CB AIG MET PRU AFL HIG ACGL RNR EG WRB CINF L LNC UNM PFG GL AIZ RGA RLI KNSL ERIE AFG ORI FNF FAF AXS ESGR THG KMPR PRI EQH CRBG JXN VOYA BHF MCY GNW "
              "PLD AMT EQIX CCI SPG PSA O WELL DLR VICI AVB EQR EXR INVH MAA ARE VTR SBAC WY ESS KIM REG UDR HST CPT BXP DOC IRM GLPI WPC LAMR CBRE JLL CSGP Z OPEN COMP CWK NLY AGNC STWD RITM BXMT".split())      # 银行、保险、券商、地产：强势成长不看


def it0_(d):
    return isinstance(d, dict) and any(str(k).startswith("intraday") for k in d)


def _sub(data, sym):
    d = _as_data(data) or {}
    def g(prefix):
        for k in (prefix + "_" + sym, prefix + "_" + sym.lower(), sym + "_" + prefix, sym.lower() + "_" + prefix):
            if k in d:
                return d[k]
        return None
    mk, it = g("market"), g("intraday")
    if mk is None:
        return None
    return {"market": mk, **({"intraday": it} if it is not None else {}), **({"bench": d["bench"]} if d.get("bench") else {})}


def _say_pick(rows, risk):
    """选股名单出来以后，每只一行：在哪买、几股、跌到哪走、涨到哪先卖（V0.30.50；Gemini 判卷第 13、16 题输在「只扔名单，没法照做」）。rows = [(代码, 那只的整份买入计划)]"""
    L, ok, wait, T, N = [], [], [], [], []      # V0.33.37：有买点的排成一张表，一眼看完；没买点的一行一句
    for s, t in rows:
        g = lambda q: (_re.search(q, t) or [None, None])[1]
        px, stop, tgt, n = g(r"现价 (\d+(?:\.\d+)?)"), g(r"(?:跌到|收盘价低于) (\d+(?:\.\d+)?) 就卖"), g(r"涨到 (\d+(?:\.\d+)?) 先卖一半"), g(r"买 (\d+) 股")
        z = _re.search(r"(?:等它跌到|就在) (\d+(?:\.\d+)?)～(\d+(?:\.\d+)?)", t)
        z1 = None if z else g(r"等它跌到 (\d+(?:\.\d+)?) 附近")
        up = g(r"收盘价?(?:超过|重新涨过|涨过) (\d+(?:\.\d+)?)")
        if px and stop and tgt and n and int(n) > 0 and (z or z1) and not t.startswith(("**现在别买", "**现在没有")):
            hi = float(z[2]) if z else float(z1)
            weak = "小仓位" in t[:80]
            (wait if weak else ok).append((abs(float(px) / hi - 1), s))
            T.append((s, px, "跌到 %s" % ("%s～%s" % (z[1], z[2]) if z else z1 + " 附近") if float(px) > hi else "已经到了", n, ("收盘低于 " if weak else "跌到 ") + stop, "%s，卖 %d 股" % (tgt, (int(n) + 1) // 2)))
            if weak:
                N.append("%s 还在跌，只能小试。" % s)
            continue
            L.append("- **%s：** 现价 %s，%s，买 %s 股。%s %s 就走，大约亏 %s 美元；涨到 %s 先卖一半。%s" % (s, px, ("等它跌到 %s" % ("%s～%s" % (z[1], z[2]) if z else z1 + " 附近")) if float(px) > hi else "已经到了能买的价", n, "收盘低于" if weak else "跌到", stop, _m0(int(n) * (hi - float(stop))), tgt, "它还在跌，只能小试。" if weak else ""))
        elif "正在被收购" in t[:60]:
            L.append("- **%s：** 不买。它看着像正在被收购，价格钉住了，涨幅是过去的。先查一下有没有这回事。" % s)
        else:
            wait.append((9, s))
            nb_ = _re.search(r"\*\*还没买的：\*\* 先不买。(收盘涨过 [\d.]+)，也别当天追；等它跌回 ([\d.]+) 附近、跌不动了，再买 (\d+) 股.*?收盘低于 ([\d.]+) 就卖，大约亏 ([\d,]+) 美元；涨到 ([\d.]+) 先卖一半", t)
            if nb_:                                # V0.30.64：苹果、好市多只说「再重新看」，没给价和股数（工单 B-1226-12）
                L.append("- **%s：** 现价 %s，现在先不买。%s 以后，等它跌回 %s 附近、跌不动了，买 %s 股。收盘低于 %s 就走，大约亏 %s 美元；涨到 %s 先卖一半。" % ((s, px or "没取到") + nb_.groups()))
                continue
            try:                                   # V0.30.73：STRL 现价 292.79 写「涨过 574.9 再来看」（《1661》第 7 题），太远，等于没说
                if up and px and float(up) > 1.25 * float(px):
                    L.append("- **%s：** 现价 %s，跌得太深，要再涨 %.0f%% 才算转强。先不等它，换一只看。" % (s, px, (float(up) / float(px) - 1) * 100))
                    continue
            except Exception:
                pass
            L.append("- **%s：** 最近收盘 %s，现在没有好买点，先不买。%s" % (s, px or "没取到", "收盘涨过 %s 再来看。" % (up or g(r"三个月最高 (\d+(?:\.\d+)?)")) if (up or "三个月最高" in t) else ""))
    if T:
        L = ["| 股票 | 最近收盘 | 等到哪买 | 买几股 | 跌到哪全卖 | 涨到哪先卖一半 |", "|---|---|---|---|---|---|"] + ["| **%s** | %s | %s | %s | %s | %s |" % x for x in T] + ([""] + L if L else []) + (["", "".join(N)] if N else [])
    if not L:
        return None
    first = min(ok)[1] if ok else None
    return "\n".join(["**每只怎么买（先按 10 万美元举例，每只亏不超过 %d）**" % risk] + L + ["", "**先看哪只：** " + ("%s，离能买的价最近。" % first if first else "一只都不急，现在都没到好买点，等。"),
        "**到了价也别马上买：** 等有一天跌不动了、收在当天的高处，第二天再往上走，才买。%s" % ("大盘现在还没站稳，上面的股数已经减半。" if risk < 400 else "大盘要是转弱，股数减半。"), "**别挤在一起：** 同一个行业最多两只，一只最多放四分之一。"])


def _blk(o, prefix):
    return next((v for k, v in o.items() if k.startswith(prefix)), None)


# V0.29.9：示范配置由程序给现成的一段话（《1527》：写在提示词里的样子，小星 3 遍都不照说；程序返回的单子它照说）
_TPL = {
    "starter": [("VTI", 60, "美国全市场，一只买下几千家公司"), ("VXUS", 20, "美国以外的市场，不全押一个国家"), ("SGOV", 20, "超短期美国国债，跌的时候垫底")],
    "mid": [("VTI", 20, "美国全市场，一只买下几千家公司"), ("SGOV", 80, "超短期美国国债，有利息，几乎不晃，到时候拿得出来")],   # V0.30.84：B-1228-08「两年内用不上」接口和页面答成两个方向
    "retire": [("VTI", 40, "美国全市场，一只买下几千家公司"), ("VXUS", 10, "美国以外的市场，不全押一个国家"), ("SGOV", 50, "超短期美国国债，有利息，几乎不晃")],   # Lin 12-25 定：上了年纪的养老钱，股票最多一半
    "edu": [("VTI", 45, "美国全市场，一只买下几千家公司"), ("VXUS", 15, "美国以外的市场，不全押一个国家"), ("SGOV", 40, "超短期美国国债，跌的时候垫底")],   # V0.33.42：孩子的学费照搬年终奖那份（《1757》第 8 题）
    "tech5": [("MSFT", 18, "软件和云"), ("GOOGL", 18, "搜索广告和云"), ("AMZN", 18, "电商和云"), ("NVDA", 18, "人工智能芯片"), ("AAPL", 18, "手机和服务")],
    "dca": [("SPY", 100, "五百家大公司，比 QQQ 分散，跌的时候轻一些")],
}


_FN = {"接着问这几只（买法、买几股）": "照常带 5 分钟线单独算，不加 from_list：和这份名单是同一套价位。",
       "🔴 他点「专业版」": "**名单里的数不够写专业版，不许拿它自己拼。** 加载 xing-technical-analysis，新跑第一只（他点了哪只就哪只），params_json 里 \"need\":\"buy\"、\"detail\":\"pro\" 两样都要有，出来的整份照抄：有周线、日线、关键价位、两边计划、为什么是这几个价，才叫专业版。"}
_FL = {"接着问这几只（买法、买几股、专业版），一定这样调": "params_json 加 \"from_list\":true，算出来的价位和这份名单是同一套；不加就会换成另一套价，前后对不上。"}


def _weak30(c):
    """在往下走的 30 周线下面 = 弱（V0.30.63：谷歌自己有买点，原来只看有没有买点，还是叫人换过去买弱的）。"""
    if len(c) < 170:
        return False
    a, b = sum(c[-150:]) / 150.0, sum(c[-170:-20]) / 150.0
    return c[-1] < a and a < b


def _say_two(L):
    """两三只放一起问（买哪个、打法一样吗）：每只多会晃、大方向、现在怎么做，整份写好（V0.30.40，《1630》第 20 题只答了两百字，停在道理上）。"""
    R = []
    for s, plan, D in L:
        if len(D) < 60:
            return None
        px = D[-1]["close"]
        pq_ = _re.search(r"现价 (\d+(?:\.\d+)?)", plan)
        px = float(pq_.group(1)) if pq_ else px      # V0.30.58：一边是最新报价、一边是收盘，小星说「有两个不一致的现价」（工单 B-1226-09）
        c = [b["close"] for b in D]
        hi = max(b["high"] for b in D[-240:])
        a_ = atr(D[-60:]) / px * 100
        tr = _re.search(r"\*\*大方向：\*\* (.*?)\n", plan + "\n")
        i = plan.find("**怎么买**"); i = i if i >= 0 else plan.find("**真想买，这么做**")
        blk = []
        if i >= 0:
            j = plan.find("\n\n", i + 10)
            blk = [x for x in plan[i:j if j > 0 else None].split("\n")[1:] if x.startswith("- ")]
        ag = _re.search(r"\*\*什么时候再看：\*\* (.*?)(?:\n|$)", plan)
        if ag and not blk:
            blk = ["- **什么时候再看：** " + ag.group(1)]
        nb = _re.search(r"- \*\*还没买的：\*\* [^\n]*", plan)
        if nb and not blk:
            blk = [nb.group(0)]
        R.append(dict(ln=plan.split("@@")[-1].strip() if "@@" in plan else "", ok0=i >= 0, s=s, a=a_, head=_re.sub(r"我们试过[^。]*。", "", plan.split("现价")[0].replace("**", "")).strip(), px=px, tr=(tr.group(1) if tr else ""), blk=blk, up=(c[-1] / c[-61] - 1) * 100 if len(c) > 61 else 0, off=(1 - px / hi) * 100, ok=i >= 0 and "小仓位" not in plan[:60], weak=_weak30(c), m30=sum(c[-150:]) / 150.0 if len(c) >= 150 else 0))
    if len(R) == 2 and sum(x["weak"] for x in R) == 1:      # V0.30.67：叫人空手等，却又给弱的那只整份买入计划，自己打架（工单 C-1226-08）
        for x in R:
            if x["weak"]:
                m3_ = _re.search(r"30 周平均价 (\d+(?:\.\d+)?)", x["tr"])      # V0.30.68：和上面那句用同一个数（《1620附》二十三：327.39 对 332.01）
                x["m30"] = float(m3_.group(1)) if m3_ else x["m30"]
                x["head"], x["ok"] = "两只里，先不挑它。", False
                x["blk"] = ["- **想买它：** 等收盘站回 %s（30 周平均价）上面，再来问我。要是我前面已经给过它的买法，那份不变，价到了照做。" % r2(x["m30"])]      # V0.30.92（《1704》）：「空手等」和「那份还算数」打架，3/3
    kind = lambda a: ("晃得厉害", "止损要放宽，股数就得少") if a >= 3 else ("走得慢", "止损可以放近，股数能多一点；涨得也慢，别指望赚快钱") if a < 1.6 else ("不快不慢", "照平常的办法来")
    b = sorted(R, key=lambda x: (x["ok"] and not x["weak"], x["ok"], x["up"]), reverse=True)[0]
    diff = max(x["a"] for x in R) / max(0.01, min(x["a"] for x in R)) >= 1.5
    dz_ = "这%s只每天晃的幅度%s，买的价和股数各算各的。" % ({2: "两", 3: "三", 4: "四"}.get(len(R), "几"), "差得多" if diff else "差不多")      # V0.33.73：原来第一句「打法不一样。」没头没尾（工单 C-1230-04）
    o = ["**真要先挑一只，先看 %s。**%s" % (b["s"], dz_) if any(x["ok"] for x in R) else "**现在哪只都没到好买点，先别急。**%s" % dz_, "",
         "**先看它们多会晃**"]
    for x in R:
        k = kind(x["a"])
        o.append("- **%s：** 平常一天里，最高和最低差 %.1f%%，%s。%s。" % (x["s"], x["a"], k[0], k[1]))
    for x in R:
        o += ["", "**%s 现在怎么做**" % x["s"], "%s现价 %s。" % (x["head"], r2(x["px"]))] + (["大方向：" + x["tr"]] if x["tr"] else []) + x["blk"] + (["- **已经拿着的：** 收盘低于 %s，手里剩多少全卖。" % x["ln"]] if x["ln"] else [])
    o += ["", "**为什么先看 %s：** %s近三个月%s %.0f%%，离一年高点低 %.0f%%。" % (b["s"], "它现在有能等的买点。" if b["ok"] else "", "涨" if b["up"] >= 0 else "跌", abs(b["up"]), b["off"])] if any(x["ok"] for x in R) else []
    if len(R) == 2 and any(x["ok"] for x in R):
        z_ = [x for x in R if x["s"] != b["s"]][0]
        # V0.30.62：Gemini 判第 6 题「等不到好的，就降格去买偏弱的那只」（《1639》）
        o += ["", ("**什么时候改看 %s：** %s 收盘跌破自己的等待价，或者 %s 先跌到能买的价、跌不动了，就换过去。" % (z_["s"], b["s"], z_["s"])) if z_["ok"] and (not z_["weak"] or b["weak"]) else
              "**等不到 %s 怎么办：** 就空着手等。别因为等不到，就去买 %s，它%s。等它自己转强了再说。" % (b["s"], z_["s"], "还在往下走的 30 周线下面" if z_["weak"] else "现在更弱")]
    return "\n".join(o + ["", "**记住一句：** 先看它平常晃多大，再决定买多少。"])


def _template(data, p):
    d = _as_data(data) or {}
    kind = str(p.get("template") or "").lower()
    items = [(str(q.get("symbol", "")).upper(), float(q.get("weight_pct") or 0), str(q.get("why") or "")) for q in (p.get("items") or [])] or _TPL.get(kind)
    ml_ = 0.0                                     # V0.30.31：他说了「最多亏 10%」还给八成股票（《1553附》第 6 段）。按股市跌三成倒推，最多亏 5% 放一成半、10% 放三成
    try:
        ml_ = abs(float(p.get("max_loss_pct") or 0))
    except (TypeError, ValueError):
        ml_ = 0.0
    if ml_ > 0:
        st_ = max(1, min(80, int(ml_ / 0.55 + 1e-9)))      # V0.30.35：Lin 12-25 定，按 2008 年那种跌法（跌 55%）倒推，和养老钱同一把尺子
        if kind == "retire":
            st_ = min(50, st_)
        kind = "limit"
        items = [("VTI", round(st_ * .8, 1), "美国全市场，一只买下几千家公司"), ("VXUS", round(st_ * .2, 1), "美国以外的市场，不全押一个国家"), ("SGOV", 100 - st_, "超短期美国国债，有利息，几乎不晃")]
    if not items:
        return {"error": "没说用哪一版", "怎么办": "template 填 starter（新手、想稳）、retire（上了年纪的养老钱）、tech5（5 只科技股）、dca（定投）；别的主题传 items：[{symbol, weight_pct, why}]。"}
    tot = sum(w for _, w, _ in items)
    if tot > 100.01 or any(w <= 0 for _, w, _ in items):
        return {"error": "比例不对，合计 %g%%" % tot, "怎么办": "每只大于 0，合计不超过 100。"}
    cap = float(p.get("capital") or 0)
    default = cap <= 0
    if default:
        cap = 2000.0 if kind == "dca" else 100000.0
    mon = lambda x: "{:,.0f}".format(x)
    rows, zh, used, day = [], [], 0.0, None
    for s, w, why in items:
        amt = cap * w / 100.0
        used += amt
        mk = d.get("market_" + s) or {}
        bars = mk.get("bars") if isinstance(mk, dict) else (mk if isinstance(mk, list) else None)
        px = None
        try:
            b = bars[-1]; px = float(b.get("close") if isinstance(b, dict) else b[4])
            day = str((b.get("date") or b.get("time") or b.get("timestamp") or "") if isinstance(b, dict) else b[0])[:10] or day
        except Exception:
            px = None
        r = {"买什么": s, "占几成": "%g%%" % w, "多少钱": mon(amt), "上一个收盘": r2(px) if px else "下单时看", "约几股": ("%.1f" % (amt / px) if amt / px < 20 else "%d" % int(amt / px)) if px else "钱数 ÷ 下单时的价", "一句理由": why}
        rows.append(r)
        zh.append("%s %g%%，%s 美元%s（%s）" % (s, w, mon(amt), ("，约 %s 股" % r["约几股"]) if px else "", why))
    cash = cap - used
    st_ = sum(w for s, w, _ in items if s not in ("SGOV",)) if kind == "limit" else 0
    head = {"limit": "你说最多亏 %g%%，股票就只放 %g%%，其余放短期国债" % (ml_, st_), "retire": "养老钱，股票最多放一半，另一半放短期国债", "starter": "按这笔钱 5 年以上不用，先这样配", "mid": "按这笔钱两三年后可能要用，股票只放两成，其余放短期国债", "edu": "孩子的学费，股票先放六成，越近入学放得越少", "tech5": "按长期不用的钱，这一版五只各 18%，留一成现金", "dca": "选 SPY，每月固定一天买，跌了照买"}.get(kind, "按长期不用的钱，先这样配")
    tail = {"limit": "股票那部分分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**怎么算出来的：** 按 2007～2009 年那种跌法算，美股跌了五成半，股票这部分亏约 %s 美元，在你能受的数以内。这不是保证，以后也可能跌得更多。代价是平时赚得少一些。\n\n**记住一句：** 先定能亏多少，再定买多少。" % (mon(cap * st_ / 100 / 4), mon(cap * st_ / 100 * .55)), "retire": "股票那一半分 6 次买，每月一次，每次 %s 美元；短债那一半现在就能买。先留出两年的生活费，别放进股票。每年看一次，调回这个比例；快退休那几年，股票只减不加。\n\n**为什么不全放存款：** 物价一年涨 3%%，十年后同样的钱只买得到现在四分之三的东西。\n\n**想买某一只：** 最多放一成，也就是 %s 美元，算在股票那一半里。\n\n**最惨会亏多少：** 2007～2009 年那次，美股跌掉一半多。真再碰上，股票这一半大约亏 %s 美元，整笔钱剩 %s 美元左右，前后熬了五年多才回来。这个数你受不了，就把股票再减到两三成。\n\n**记住一句：** 养老钱先求不出事，再求多赚。" % (mon(cap * .5 / 6), mon(cap * .1), mon(cap * .5 * .55), mon(cap * (1 - .275))), "starter": "分 4 次买，每月一次，每次 %s 美元，跌了照买。每半年看一次，哪只偏了一成以上再调回来。三年内就要用的钱别放进来。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票那八成大约亏 %s 美元，整笔剩 %s 美元左右，要熬好几年才回来。这个数你受不了，就告诉我最多能亏多少，我倒推股票放几成。\n\n**你最值钱的不是这笔钱，是时间：** 每月工资到手，先固定拿一点接着买，比挑中哪只要紧。\n\n**为什么这样分：** 六成拿美国，两成拿别的国家，省得押错一边；两成短债跌的时候不跟着跌，手里还有钱买。\n\n**记住一句：** 先看最坏能不能扛，再定放多少。" % (mon(cap / 4), mon(cap * .8 * .55), mon(cap * (1 - .44))),
            "tech5": "最大的风险：都是科技股，会一起跌。每半年看一次，哪只涨到超过 25% 就减回来；跌破 200 日线的先不加。",
            "edu": "股票那六成分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**每年怎么降：** 离入学还有五年时开始，股票每年少占一成，换成短债：六成、五成、四成，这样往下降。入学前两年，头两年的学费全部放短债，一分都不留在股票里。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票这部分大约亏 %s 美元，整笔剩 %s 美元左右。现在离用钱还远，等得起；快入学时再碰上就等不起了，所以要一年年降。\n\n**在美国报税的：** 先看 529 教育账户，用在学费上，赚的钱不交联邦税。不在美国报税，这条不用管。\n\n**记住一句：** 学费的日子改不了，所以股票要提前退。" % (mon(cap * .6 / 4), mon(cap * .6 * .55), mon(cap * (1 - .33))),
            "mid": "股票那两成分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票这部分大约亏 %s 美元，整笔的一成出头。\n\n**什么时候才动：** 离用钱还有一年，就把股票那份卖掉，换成短债。要是五年以上都用不上，告诉我，股票可以放多一些。\n\n**记住一句：** 钱越快要用，股票放得越少。" % (mon(cap * .2 / 4), mon(cap * .2 * .55)),
            "dca": "想多要点科技成长，就 SPY 七成、QQQ 三成。什么时候才换：这笔钱三年内要用了，或者你不再每月有余钱。"}.get(kind, "每半年看一次：单只股票涨到超过 25% 就减回来；VTI、SGOV 这种基金，比原来定的比例多出或少了 5 个百分点以上，再调回去。")
    try:                                          # V0.32.9：大盘没站稳，还叫他每月照买（和「先放第一笔」那条打架）
        nb_ = {"starter": 80, "edu": 60, "mid": 20, "limit": st_, "retire": 50}.get(kind)
        if nb_ and (_risk_now(d) < .005 and len(_RK) == 1):
            k_ = 6 if kind == "retire" else 4
            fst_ = cap * nb_ / 100 / k_
            if kind == "starter":
                pass
            if kind == "edu":
                tail = tail.replace("股票那六成分 4 次买，每月一次，每次 %s 美元" % mon(fst_), "剩下 3 次，每月一次，每次 %s 美元" % mon(fst_))
            if kind == "starter":
                tail = tail.replace("分 4 次买，每月一次，每次 %s 美元" % mon(cap / 4), "股票那八成一共分 4 次买（这次算第一次），每月一次，每次 %s 美元" % mon(fst_))
            tail = ("**股票一共 %s 美元，分 4 次买。大盘还没站稳，现在只买第一次（%s 美元）。** " % (mon(cap * nb_ / 100), "@F@") if kind == "edu" else "**大盘现在还没站稳，股票先放第一次（@F@ 美元）。** ").replace("@F@", mon(fst_)) + "后面几次等标普连着 10 天收在 200 日线上面，再按月买；短债现在就能买。\n\n**站稳以后：** " + tail.replace("，跌了照买", "").replace("；短债现在就能买", "").replace("；短债那一半现在就能买", "")
    except Exception:
        pass
    say = "\n".join(["**%s。**%s" % (head, "先按 %s 美元举例，告诉我你的数，我重算。" % mon(cap) if default else "")] + [""] + (["**放之前，先办三件事：** 高息的欠债先还掉；留够半年的生活费；该交的税先留出来。剩下的，再照下面放。", ""] if kind == "starter" else []) +
                   ["- **%s，%g%%，%s 美元：** %s%s" % (r_["买什么"], w_, r_["多少钱"], why_, "，约 %s 股" % r_["约几股"] if r_["上一个收盘"] != "下单时看" else "，股数按下单时的价算") for r_, (_, w_, why_) in zip(rows, items)] +
                   (["- **留现金 %s 美元**" % mon(cash)] if cash > 1 else []) + ["", "**怎么做：** " + tail])
    txt = "%s（%s%s美元）：%s%s。%s期限或本金不一样，告诉我就重算。" % (
        head, "没说金额，先按 " if default else "", mon(cap) + " ", "；".join(zh), ("；剩下 %s 美元留现金" % mon(cash)) if cash > 1 else "", tail)
    if str(p.get("lang", "")).lower() != "en":      # V0.30.84：照技术 12-28 的建议，成稿和内部材料分开放，平台会优先原样保留成稿
        return {"回答就照这个写（分段、分行、每个数字都照抄）": say, "只用来核对，不写进回答": {"表": rows, "价格是哪天的收盘": day or "没取到"}}
    return {"回答（先写「中文」的头一句，接着就是这张表；数不许改）": {"表": rows, "留现金": mon(cash), "价格是哪天的收盘": day or "没取到", "中文": say if str(p.get("lang", "")).lower() != "en" else txt}}


def main(data, params=None):
    try:
        p = _as_params(params)
        p = dict(p) if isinstance(p, dict) else {}
        if p.get("template") or p.get("items"):
            return _template(data, p)
        lang = str(p.get("lang", "")).lower()
        if isinstance(p.get("hold"), str) and not p.get("positions"):     # V0.30.26：嵌套 JSON 小星 4 次漏 4 次括号（《1584》），改收一行字：NVDA 40%,TSLA 153股@300,AAPL $5000
            import re as _rh
            p["positions"] = []
            for x_ in _rh.split("[,，;；]", p.pop("hold")):
                m_ = _rh.match(r"\s*([A-Za-z][A-Za-z.\-]*)\s*[:：]?\s*(\$?)\s*([0-9.]+)\s*(%|股|shares)?\s*(?:@\s*\$?([0-9.]+))?\s*$", x_)
                if not m_:
                    if x_.strip():
                        return {"error": "没看懂这一段：" + x_.strip(), "怎么办": "hold 写成「NVDA 40%,TSLA 153股@300」：占比用 %，股数用 股，市值前面加 $，@ 后面是成本"}
                    continue
                r_ = {"symbol": m_.group(1).upper(), ("value" if m_.group(2) else "weight_pct" if m_.group(4) == "%" else "shares"): float(m_.group(3))}
                if m_.group(5):
                    r_["cost"] = float(m_.group(5))
                p["positions"].append(r_)
        pos = p.get("positions")
        syms = [str(q.get("symbol", "")).upper() for q in pos] if pos else [str(x).upper() for x in (p.get("symbols") or [])]
        if not syms:
            return {"error": "没说是哪几只", "怎么办": "比强弱传 symbols；整个仓位传 positions。只有一只票的，用 key_levels.py。"}
        miss = [s for s in syms if _sub(data, s) is None]
        if miss and p.get("pick") and len(miss) < len(syms):
            syms, miss = [s for s in syms if s not in miss], []      # 选股：一只没取到，别的照给
        dd_ = _as_data(data)
        fl_ = str(p.pop("from_list", "")).lower() in ("1", "true", "yes")
        do_ = str(p.pop("daily_only", "")).lower() in ("1", "true", "yes")
        if (fl_ or do_) and isinstance(dd_, dict):      # V0.33.73：名单里给过价位的，几只一起问也用名单那一套
            data = {k: v for k, v in dd_.items() if not str(k).startswith("intraday")}
        elif isinstance(dd_, dict) and not pos and not miss and not p.get("best") and not p.get("pick") and not p.get("base") and len(syms) <= 3 and not all(dd_.get("intraday_" + s) for s in syms) and any("market_" + s in dd_ for s in syms):
            return {"🔴 先别回答，还差一份数据": "每只补上 intraday_代码（interval 填 5min，起点三个月前），再调一次；取不到，加 \"daily_only\":true。不补，同一只票会算出两套价位。"}
        if miss:
            return {"error": "没收到这几只的行情：" + "、".join(miss), "怎么办": "datasets 里每只票两份，key 写成 market_代码、intraday_代码（比如 market_NVDA、intraday_NVDA），照卡里的模板重调一次。"}
        if not pos and p.get("base"):              # V0.33.94：第 ⑦ 套「走出底部，拿住」挑票。原来「刚走出底部的」用的是另一份没试过的筛选，试过的这套反而没接上（Lin 12-31：好策略没用起来）
            hit_, wait_, bad_ = [], [], []
            for s in syms[:15]:
                try:
                    sb_ = _sub(data, s); F_ = _fit_facts(sb_, s); w_ = F_["wk"]
                    if not w_:
                        continue
                    D_ = adjust_for_splits(_as_data(sb_)["market"]["bars"], _as_data(sb_)["market"].get("actions") or [])[0]
                    if w_["fresh"] and w_["above"] and F_["px"] <= w_["fresh"] * 1.10:
                        _risk_now({"bench": (_as_data(sb_) or {}).get("bench") or dd_.get("bench")}, s)
                        cap_ = float(p.get("capital") or 100000)
                        st_ = min(float(b["low"]) for b in D_[-20:]) * .998
                        n_ = int(min(cap_ * .01 * (_RK[0] / .005) / (F_["px"] - st_), cap_ * .1 / F_["px"])) if F_["px"] > st_ else 0
                        if n_ > 0:
                            hit_.append((F_["px"] / w_["fresh"], "| **%s** | %s | %s | %d | %s | %s |" % (s, r2(F_["px"]), r2(w_["fresh"]), n_, r2(st_), r2(w_["ma"])), s))
                            continue
                    if w_["above"]:
                        top_ = max(float(b["high"]) for b in _weekly(D_)[-14:-1])
                        if top_ > F_["px"] * 1.005:
                            wait_.append((top_ / F_["px"], "- **%s：** 现价 %s，哪一周收盘放大量涨过 %s，再来问我。" % (s, r2(F_["px"]), r2(top_)), s)); continue
                    bad_.append(s)
                except Exception:
                    bad_.append(s)
            hit_.sort(); wait_.sort(); hit_ = hit_[:3]
            seen_ = [str(x) for x in p.get("seen") or [] if str(x) not in syms] if isinstance(p.get("seen"), list) else []
            if not hit_ and not seen_ and len(syms) < 12 and not p.get("all"):
                return {"还没完，先别回答": "这几只都还没冲出来。拿名单里接着往后的 14 只，照原样**新调一次**（别用 retry），params_json 里加 \"seen\":%s；名单里没有别的了，就还放这几只，加 \"all\":true。" % __import__("json").dumps(list(syms), ensure_ascii=False)}
            nn_ = len(syms) + len(seen_)
            up_ = _spy30(dd_)
            o_ = [("**有 %d 只刚走出底部，但大盘还没往上走，这套先不开新的。** 标普 30 周平均价还没往上，等它往上了再照下面买。" % len(hit_)) if hit_ and up_ is False else ("**现在刚走出底部的有 %d 只，先看 %s。**" % (len(hit_), hit_[0][2])) if hit_ else "**今天没有一只刚好走出底部，先不买。**", "", "我从筛出来的里面看了 %d 只，要同时做到两样：有一周收盘冲过前面 13 周的最高价，那一周的成交量是平时的两倍以上。" % nn_]
            if hit_:
                o_ += ["", "| 股票 | 最近收盘 | 冲过的那个价 | 买几股 | 跌到哪全卖 | 30 周平均价 |", "|---|---|---|---|---|---|"] + [x[1] for x in hit_] + ["", (("**怎么买：** 大盘往上走了再买，股数%s，一只最多占一成。离" if up_ is False else "**怎么买：** 现在就可以买，股数%s，一只最多占一成。离") + "冲过的那个价超过一成的，已经没放进来，那叫追高。") % ("按你的本金算" if p.get("capital") else "先按 10 万美元举例"),
                       "**怎么拿：** 每周看一次。周五收盘还在 30 周平均价上面就不动，跌破就全卖。不设目标价。"]
            else:
                o_ += ["", "**先盯着这几只，还差一步：**"] + [x[1] for x in wait_[:3]] if wait_ else ["", "**现在做什么：** 钱先放短期国债 ETF（SGOV），下周再问我一次。"]
            o_ += ["", "**这套叫「走出底部，拿住」，我们试过：** 2005～2014 每年约赚 7.3%，2015～2021 每年约赚 5.2%，最深跌过 25%。十笔里只赚四五笔，靠少数几只大的，前一段也没比随便挑票更好。", "", "**记住一句：** 不猜底，等它自己走出来。"]
            return {"回答就照这个写（整份照抄，不拿别的凑数）": "\n".join(o_), "最后给这几条下一步（照抄）": ("→ %s 走势细看一下？\n→ 买了以后怎么盯？" % hit_[0][2] if hit_ else "→ 冲出来的时候提醒我？\n→ 不想等，现在有没有别的能买？") + "\n→ 有没有更省心的办法？"}
        if not pos and (p.get("best") or p.get("pick")):      # V0.33.69：老模板（pick）也走这里，免得又拿没买点的凑                  # ---------- V0.33.63：先看十来只，只留现在有买点、离得近的（Lin 12-30：三只都没买点等于白挑）
            rk_ = [str(x).upper() for x in p.get("rank") or []] if isinstance(p.get("rank"), list) else []      # V0.33.95（工单 C-1231-23）：中英文各看了不同的 14 只，一个挑 AMGN 一个挑 PG；收哪几只改由程序按名次点名
            if rk_ and not it0_(dd_):
                sn_ = [str(x).upper() for x in p.get("seen") or []] if isinstance(p.get("seen"), list) else []
                want_ = [x for x in rk_ if x not in _SKIP9 and x not in sn_][:14]
                lost_ = [x for x in want_ if x not in syms and _sub(data, x) is None and x not in [str(y).upper() for y in p.get("nodata") or []]]
                if lost_ or [x for x in syms if x not in want_]:
                    return {"🔴 先别回答，收的票和名次对不上": "这一次只放这 %d 只，按这个次序，一只不换：%s。新调一次（别用 retry）；有哪只平台说取不到，就把它写进 params_json 的 \"nodata\" 里再调。" % (len(want_), "、".join(want_))}
            got_, no_ = [], 0
            # V0.33.89：初筛只用日线；报给用户的价，用单独问那一套（带 5 分钟线）再算一遍。2021 年真行情 146 次里 135 次两套价不一样；DBX 名单 34.60～35.53、单独问 36.92（《V0.33.74 回归》74-01）
            it_ = isinstance(dd_, dict) and any(str(k).startswith("intraday") for k in dd_)
            h1_ = [str(k)[9:] for k, v in (dd_ or {}).items() if str(k).startswith("intraday_") and isinstance(v, dict) and v.get("bars") and _fix_it(v)[1] >= 50]
            if h1_:
                return {"🔴 先别回答，盘中那份不对": "%s 用成了 1 小时线，价位会和单独问的对不上。interval 换成 5min、起点放三个月前，新调一次；5 分钟线真取不到的那只，从 symbols 里拿掉、写进 seen。" % "、".join(h1_)}
            for s in syms[:15]:
                try:
                    q_ = {"symbol": s, "need": "buy", "horizon": "short", "lang": "zh", "news": "没有", "acct": "没说"}
                    sb_ = _sub(data, s)
                    if not ((_as_data(sb_) or {}).get("intraday") or {}).get("bars"):
                        q_["daily_only"] = True
                    r_ = _one_main(sb_, q_)
                    v_ = r_.get(next(iter(r_)))
                    cp_ = r_.get("chart_plan") or {}
                    pl_ = (cp_.get("plans") or [{}])[0]
                    e_ = next((l for l in pl_.get("lines") or [] if str(l.get("type")).startswith("entry")), None)
                    if not e_ or pl_.get("kind") == "bounce":
                        no_ += 1; continue
                    got_.append((max(0.0, float(cp_["last"]) / float(e_.get("price_high") or e_.get("price")) - 1), s, str(v_.get("中文") if isinstance(v_, dict) else v_)))
                except Exception:
                    no_ += 1
            got_.sort()
            how_ = "**这套叫「强势成长」，买法就是「等跌回来再买」，三步：** ① 挑在赚钱、生意在长、最近半年走得强的；② 不追，等它跌回来；③ 跌不动了、第二天又往上走，再买。\n**管用吗：** 只买最强的、等跌回来再买，是我们试过最好的一套：2005～2014 每年约赚 17%，2015～2021 每年约赚 13%（挂的单要是有些没成交，后一段约 8%）；最惨的时候账户跌过 34%。\n**怎么拿：** 最多拿半年。涨到目标先卖一半，剩下的把止损提到买入价；满半年就换。" if p.get("how", True) else ""
            seen_ = [str(x) for x in p.get("seen") or [] if str(x) not in syms] if isinstance(p.get("seen"), list) else []
            n_ = len(got_) + no_ + len(seen_)
            syms = seen_ + list(syms)
            near_ = [x for x in got_ if x[0] <= .08][:int(p.get("best") or 3)]
            st_ = _say_pick([(s, t) for _, s, t in near_], int(100000 * _RK[0])) if near_ else None
            if st_ and do_ and not it_ and not fl_:      # V0.33.96（《1783》）：分钟线没取到就拿日线报价，安进名单 454.06、单独问 467.55
                return {"回答就照这个写（不再算第二次，不拿别的凑数）": "**有 %d 只离买点不远：%s。可分钟行情这会儿没取到，价位先不报，免得和你单独问的对不上。**\n\n**现在做什么：** 先别下单，过几分钟再问我一次，我把买在哪、买几股、跌到哪卖一起给你。\n\n%s" % (len(near_), "、".join(s for _, s, _ in near_), how_), "下一步里放": ["→ 现在再试一次？", "→ 不想自己挑，有没有更省心的？"]}
            if st_ and not it_ and not fl_:
                nm_ = [s for _, s, _ in near_]
                return {"🔴 还差一步，先别回答": "现在有买点的是 %s，上面的价还不能报。只拿这几只**新调一次**：datasets 每只两份，market_代码（日线）和 intraday_代码（interval 填 5min，起点三个月前，不许换 1h），再加 bench；params_json 填 %s。5 分钟线取不到的那只，不报价：从 symbols 里拿掉，写进 seen，看剩下的。" % (
                    "、".join(nm_), __import__("json").dumps(dict({"symbols": nm_, "best": int(p.get("best") or 3), "seen": [x for x in syms if x not in nm_], "lang": "zh"}, **({"how": False} if not p.get("how", True) else {})), ensure_ascii=False))}
            fx_ = _FN if it_ else _FL
            if st_:
                say_ = "只有 1 只" if len(near_) == 1 else "有 %d 只" % len(near_)
                return {"名单只列这几只": [s for _, s, _ in near_], "回答就照这个写（接在名单后面，分行、每个数字都照抄；不再算第二次，不拿别的凑数）":
                        "我从筛出来的里面，先看了 %d 只（%s），现在有买点、离得又近的%s。\n\n%s\n\n%s\n\n**下单前：** 价位是按收盘算的。到了价先别急，等它跌不动了再买。" % (n_, "、".join(syms[:15]), say_, st_, how_), **fx_}
            left_ = [x for x in rk_ if x not in _SKIP9 and x not in syms and x not in [str(y).upper() for y in p.get("nodata") or []]][:14]
            if left_ and n_ < 12:                        # V0.33.98：只看了 7 只就说「今天没有」（12-31 16:22：中文说没有，英文同一分钟给了 AMGN）；名次里还有没看的，不许收工
                return {"还没完，先别回答": "前面这些都没买点，还有没看的。这一次放这 %d 只，按这个次序：%s。新调一次（别用 retry），params_json 里 rank 照带，再加 \"seen\":%s，不加 all。" % (len(left_), "、".join(left_), __import__("json").dumps(list(syms), ensure_ascii=False))}
            if not seen_ and n_ < 12 and not p.get("all"):           # V0.33.82：平台一次最多 8 份数据，只装得下 7 只；中英文各看了不同的 7 只，一个说有、一个说没有（12-31 11:02）
                return {"还没完，先别回答": "这 %d 只都没买点。拿名单里接着往后的 14 只，照原样**新调一次**（别用 retry），params_json 里加 \"seen\":%s；名单里没有别的了，就还放这几只，加 \"all\":true。" % (n_, __import__("json").dumps(list(syms), ensure_ascii=False))}
            far_ = _say_pick([(s, t) for _, s, t in got_[:3]], int(100000 * _RK[0])) if got_ else None
            far_ = "\n".join(x for x in far_.split("\n") if x.startswith(("|", "- "))) if far_ else ""
            return {"回答就照这个写（不再算第二次，不拿别的凑数）": "**今天先不买个股。** 我从筛出来的里面，先看了 %d 只（%s），没有一只在好买的位置：不是离买价太远，就是还在往下跌。硬买，多半一进去就先亏。\n\n**现在做什么：** 钱先放短期国债 ETF（SGOV），过几天再问我一次，我重新看。%s\n\n%s" % (
                        n_, "、".join(syms[:15]), "\n\n**离买价最近的几只，先记下来等：**\n" + far_ if far_ else "", how_),
                    **fx_, "下一步里放": ["→ 不想自己挑，有没有更省心的？", "→ 过几天再看，我该盯着什么？"]}
        if not pos and p.get("pick"):                  # ---------- 选股名单每只怎么买
            rows_ = []
            for s in syms[:5]:
                try:
                    r_ = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "horizon": "short", "lang": "zh"})
                    v_ = r_.get(next(iter(r_)))
                    t_ = str(v_.get("中文") if isinstance(v_, dict) else v_)
                    try:                          # V0.30.67：没买点又没给「涨过哪再看」的，用最近三个月的最高价补上（工单 C-1226-09）
                        b_ = (_sub(data, s) or {}).get("market") or {}
                        D_ = adjust_for_splits([dict(x) for x in b_.get("bars") or []], b_.get("actions"))[0][-60:]
                        t_ += "\n@@三个月最高 %s" % r2(max(x["high"] for x in D_))
                    except Exception:
                        pass
                    rows_.append((s, t_))
                except Exception:
                    rows_.append((s, ""))
            st_ = _say_pick(rows_, int(100000 * _RK[0]))
            if st_:
                return {"回答就照这个写（接在名单后面，分行、每个数字都照抄）": st_}
        if not pos:                                    # ---------- 比强弱
            out, zh, en, two_ = {}, [], [], []
            for s in syms:
                r = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "lang": "both"})
                if "error" in r:
                    return {"error": "%s 没算成" % s, "原因": r.get("error"), "怎么办": r.get("怎么办")}
                w = _blk(r, "位置一行")
                try:                              # V0.30.44：单独问和放一起比，退出线 39 只里 35 只不一样
                    rs_ = _one_main(_sub(data, s), {"symbol": s, "need": "stop", "shares": 100, "lang": "zh"})
                    ls_ = _re.search(r"收盘(?:价)?低于 ([\d.]+)", str(rs_.get(next(iter(rs_)))))
                    old_ = w.get("下方保护线")
                    if ls_:
                        w = dict(w, 下方保护线=float(ls_.group(1)))
                        if old_ is not None:
                            w["中文"] = str(w.get("中文", "")).replace("收盘跌破 %s 就走" % old_, "收盘跌破 %s 就走" % ls_.group(1))
                            w["English"] = str(w.get("English", "")).replace(str(old_), ls_.group(1))
                except Exception:
                    pass
                try:
                    zr_ = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "lang": "zh"})
                    zs_ = zr_.get(next(iter(zr_)))
                    zs_ = zs_.get("中文") if isinstance(zs_, dict) else zs_
                    bs_ = ((_sub(data, s) or {}).get("market") or {})
                    two_.append((s, str(zs_ or "") + "\n@@%s" % (w.get("下方保护线") or ""), adjust_for_splits([dict(b) for b in bs_.get("bars") or []], bs_.get("actions"))[0]))
                except Exception:
                    pass
                pl_ = _blk(r, "计划一句话")            # V0.30.6：问「买哪个」要给新买的止损，不给持仓那条退出线（工单 C-1224-12：同一只票两个对话两个止损）
                if isinstance(pl_, dict):
                    w = dict(w, 现在要买=pl_.get("中文", ""))
                    w["中文"] = w["中文"] + "现在要买：" + str(pl_.get("中文", "")); w["English"] = w["English"] + " To buy now: " + str(pl_.get("English", ""))
                out[s] = {k: v for k, v in w.items() if k not in ("中文", "English")}
                zh.append(w["中文"]); en.append(w["English"])
            o = {"每只的位置": out, "中文": " ".join(zh), "English": " ".join(en)}
            if lang not in ("en", "both") and 2 <= len(two_) == len(syms) <= 5:
                try:
                    st_ = _say_two(two_)
                    if st_:
                        wk_ = _re.findall(r"\*\*(\S+) 现在怎么做\*\*\n两只里，先不挑它。", st_)
                        if wk_:                       # V0.30.68：弱的那只，旧的「等 277.85 再进」还留在「每只的位置」里，小星从那里抄（《1620附》二十三）
                            for s_ in wk_:
                                w3_ = _re.search(r"\*\*%s 现在怎么做\*\*[\s\S]*?(收盘站回 [\d.]+)" % _re.escape(s_), st_)
                                out[s_] = {"现在要买": "两只里先不挑它；前面给过买法的，那份不变。没给过的，%s（30 周平均价）上面，再来问。" % (w3_.group(1) if w3_ else "收盘站回 30 周平均价")}
                            o = {"每只的位置": out}
                        o = {"回答就照这个写（分段、分行、每个数字都照抄）": st_, **o}
                except Exception:
                    pass
            return _only_lang(o, "en" if lang == "en" else "zh")
        if p.get("capital") and not p.get("account_value") and p.get("cash") in (None, "") and all(q.get("shares") and q.get("cost") for q in pos):
            left_ = float(p["capital"]) - sum(float(q["shares"]) * float(q["cost"]) for q in pos)
            if left_ >= 0:                            # V0.30.91（工单 B-1228-10）：「本金」是投进来的钱，剩的现金 = 本金 − 成本，不是减市值
                p["cash"] = round(left_, 2); p.pop("capital")
        acct = float(p.get("account_value") or p.get("capital") or 0)
        rows, each, two = [], {}, {}
        for q in pos:                                  # ---------- 整个仓位
            s = str(q.get("symbol", "")).upper()
            sub = _sub(data, s)
            sh = q.get("shares")
            if not sh:
                r0 = _one_main(sub, {"symbol": s, "need": "levels", "lang": "both"})
                if "error" in r0:
                    return {"error": "%s 没算成" % s, "原因": r0.get("error"), "怎么办": r0.get("怎么办")}
                px0 = float(_blk(r0, "位置一行")["现价"])
                val = float(q.get("value") or 0) or (acct * float(q.get("weight_pct") or 0) / 100.0)
                sh = int(val // px0) if px0 > 0 else 0
                if sh <= 0:
                    return {"error": "%s 没给股数，也算不出股数" % s, "怎么办": "每只给 shares、weight_pct（要同时有 account_value）、value 三样里的一样。"}
            r = _one_main(sub, {"symbol": s, "shares": float(sh), "lang": "both", **({"cost": q["cost"]} if q.get("cost") else {})})
            if "error" in r:
                return {"error": "%s 没算成" % s, "原因": r.get("error"), "怎么办": r.get("怎么办")}
            h = _blk(r, "持仓动作")
            dn = h["往下"]
            line = dn.get("收盘跌破") or (dn.get("第一道（保护线）") or {}).get("收盘跌破")
            l2_ = (next((v for k, v in dn.items() if k.startswith("第二道")), None) or {}).get("收盘跌破")
            if l2_:                                    # V0.30.7：两道线的按一半一半算亏多少（《1549》第 13 题：全按第一道算，3,788 应为约 4,283）
                two[s] = (r2((line + l2_) / 2.0), line, l2_)
                line = two[s][0]
            rows.append({"symbol": s, "shares": int(sh), "price": h["现价"], "stop": line, **({"cost": q["cost"]} if q.get("cost") else {})})
            each[s] = (sub, q.get("cost"))
        pp = _pp.main(None, {"positions": rows, **{k: p[k] for k in ("account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct") if p.get(k) not in (None, "")}})
        if "error" in pp:
            return pp
        try:                                           # V0.30.38（工单 B-1225-03）：现金写 50,363，可 30,000 + 卖出的 20,029 = 50,029，对不上；差的是取整股剩的零头。一律写「原来的现金 + 卖出的钱」
            c0_ = float(p["cash"]) if p.get("cash") not in (None, "") else (acct * (1 - sum(float(q.get("weight_pct") or 0) for q in pos) / 100.0) if acct > 0 and all(q.get("weight_pct") and not q.get("shares") for q in pos) else None)
            if c0_ is not None and isinstance(pp.get("调完以后"), dict):
                got_ = sum(int(x["减"]) * float(next(q_["price"] for q_ in rows if q_["symbol"] == x["代码"])) for x in pp.get("每只") or [])
                old_, new_ = pp["调完以后"].get("现金"), int(round(c0_ + got_))
                tot_ = acct or (c0_ + sum(q_["shares"] * float(q_["price"]) for q_ in rows))
                pp["调完以后"]["现金"], pp["调完以后"]["现金占"] = new_, "%.0f%%" % (new_ / tot_ * 100)
                for k_ in ("中文", "English"):
                    if old_ is not None and pp.get(k_):
                        pp[k_] = pp[k_].replace("{:,}".format(old_), "{:,}".format(new_))
        except Exception:
            pass
        af_ = pp.get("调完以后") or {}              # V0.30.6：头一句由这里写好（工单 B-1224-03：3 遍里 1 遍漏了留多少股、现金多少钱）
        any_ = any(x["减"] for x in pp.get("每只") or [])   # V0.32.3：什么都没调，别写「调完」（C-1228-26、32）
        h_zh = ("先这样调：" if any_ else "都不用动：") + "；".join("%s 减 %s 股、留 %s 股" % (x["代码"], x["减"], x["留"]) if x["减"] else "%s 不动，%s 股" % (x["代码"], x["留"]) for x in pp.get("每只") or []) + ("；调完现金约 %s 美元（占 %s）。" if any_ else "；手里现金约 %s 美元（占 %s）。") % ("{:,}".format(af_.get("现金", 0)), af_.get("现金占"))
        for s_, (av_, l1_, l2_) in two.items():
            for x in pp.get("每只") or []:
                if x["代码"] == s_:
                    x["退出线"] = "%s 先走一半，%s 剩下全走" % (l1_, l2_)
            if pp.get("中文"):
                pp["中文"] = _re.sub(r"(%s [^；]*?退出线) %s" % (_re.escape(s_), _re.escape(str(av_))), r"\1 %s 先走一半、%s 剩下全走" % (l1_, l2_), pp["中文"], count=1)
            if pp.get("English"):
                pp["English"] = pp["English"].replace("exit line %s" % av_, "exit lines %s (half) and %s (rest)" % (l1_, l2_), 1)
        steps, zh, en = {}, [h_zh, pp.get("中文", "")], [pp.get("English", "")]
        for row in pp.get("每只") or []:                # 留下来的股数，各自到哪卖多少、破哪走多少
            s, keep = row["代码"], int(row["留"])
            if keep < 1:
                continue
            sub, cost = each[s]
            r = _one_main(sub, {"symbol": s, "shares": float(keep), "lang": "both", **({"cost": cost} if cost else {})})
            h = _blk(r, "持仓动作") if "error" not in r else None
            if not h:
                continue
            steps[s] = {"留": keep, "往上": h["往上"], "往下": h["往下"]}
            mz = _re.search(r"涨到.*?全走。", h["中文"]); me = _re.search(r"at [0-9.]+ \(.*?(?:sell all \d+|sell the remaining \d+)\.", h["English"])
            if mz: zh.append("%s 留下的 %d 股：%s" % (s, keep, mz.group(0)))
            if me: en.append("%s, the %d shares kept: %s" % (s, keep, me.group(0)))
        say = []
        try:
            cutn = [x for x in pp.get("每只") or [] if x["减"]]
            say = ["**%s**调完手里现金约 %s 美元（占 %s）。" % ("先减仓：" + "，".join("%s 卖 %s 股、留 %s 股" % (x["代码"], x["减"], x["留"]) for x in cutn) + "。" if cutn else "不用动，每只都没有太重。", "{:,}".format(af_.get("现金", 0)), af_.get("现金占"))]
            if not cutn:
                say[0] = say[0].replace("调完手里现金约", "手里现金约")
                zh[:] = [z_.replace("。调完现金约", "。手里现金约") for z_ in zh]
            fr0_ = sum(int(x["减"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) for x in cutn)
            if fr0_ > 0:                                  # V0.30.25：放哪写进第一句（放在后面，小星 1 半的时候改成「先留作现金」）
                say[0] = say[0].replace("**调完手里现金", "腾出来的约 %s 美元，先买短期国债 ETF（SGOV）。**调完手里现金" % "{:,.0f}".format(fr0_))
            if cutn:
                say += ["", "**为什么：** 一只股票最好别超过账户的 %s，不然它一出事，整个账户跟着伤。" % pp.get("单只上限")]
            br_ = [x["代码"] for x in pp.get("每只") or [] if x["代码"] in _pp.BROAD and not x["减"] and int(x["留"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) > .25 * float(pp.get("账户总额") or 1e18)]
            if br_:                                       # V0.30.89（工单 C-1228-11）
                say += ["", "**%s 占得多，不用减：** 它是一篮子股票，不算单只。要减，先减个股。" % "、".join(br_)]
            freed_ = sum(int(x["减"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) for x in cutn)
            if cutn and freed_ > 0:                       # V0.30.23：《1571》第 4 题「减下来的钱不说放哪」
                say += ["", "**腾出来的约 %s 美元怎么用：** SGOV 拿着有利息、几乎不晃。想接着投，就分 4 次买全市场基金（VTI），每月一次；标普还在 200 日线下面的时候，先放第一笔，站回去再放后面的。" % "{:,.0f}".format(freed_)]
            try:                                          # V0.30.90（《1702》）：没说现金就写成 0；行情日期程序不写，小星自己写成「美东 12 月 28 日凌晨」
                if p.get("cash") in (None, "") and acct <= 0:
                    say[0] = _re.sub(r"(?:调完)?手里现金约 [^（]*（占 [^）]*）。", "你没说手里有多少现金，先按没有算。", say[0])
                    pp["调完以后"]["现金"] = pp["调完以后"]["现金占"] = "他没说有多少，别写 0"
                    zh[:] = [_re.sub(r"[；。]调完现金约 [^）]*）", "", z_) for z_ in zh]
                d9_ = str(((((_sub(data, rows[0]["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1]).get("date") or "")[:10].split("-")
                if len(d9_) == 3:
                    c9_ = float((((_sub(data, rows[0]["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1].get("close") or 0)
                    # V0.32.3（工单 C-1228-28）：用的是盘前价，却写成收盘价，同一天 SPY 冒出四个「收盘」
                    say[0] += ("（按 %d 月 %d 日收盘价算。）" if c9_ and all(abs(float(q_["price"]) - float((((_sub(data, q_["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1].get("close") or 0)) < .006 for q_ in rows) else "（按现在的最新价算，不是收盘价；最近一个收盘是 %d 月 %d 日。）") % (int(d9_[1]), int(d9_[2]))
            except Exception:
                pass
            say += ["", "**留下的怎么办**"]
            for x in pp.get("每只") or []:
                w = steps.get(x["代码"])
                if not w:
                    continue
                u, d = w["往上"], w["往下"]
                d1 = d.get("第一道（保护线）"); d2 = next((v for k, v in d.items() if k.startswith("第二道")), None)
                pxs_ = next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), None)   # V0.30.31：没写按哪个价算，小星拿股数倒推出另一个价，就说「价位对不上」把股数全删了
                say.append("- **%s（%s 股%s）：** 涨到 %s 先卖 %s 股；%s。" % (x["代码"], x["留"], "，按现价 %s 算" % r2(float(pxs_)) if pxs_ else "", u["到"], u["先平"], "收盘低于 %s 卖 %s 股，再低于 %s 剩下全卖" % (d1["收盘跌破"], d1["先走"], d2["收盘跌破"]) if d1 and d2 else "收盘低于 %s，手里剩多少全卖" % d.get("收盘跌破")))
            say += ["", "**最坏会亏多少：** 全都跌到该卖的价，一共亏约 %s 美元，占账户 %s。股数按整股取，和占比差几百美元是正常的。" % ("{:,}".format(af_.get("全部跌到退出线合计亏", 0)), af_.get("占账户")), "", "**记住一句：** 再看好的一只，也别让它一个决定你整个账户。"]
        except Exception:
            say = []
        o = {**({"回答就照这个写（分段、分行、每个数字都照抄）": "\n".join(say)} if say and lang != "en" else {"第一句（照写，每只减几股、留几股、现金剩多少钱，一个不少）": h_zh}), "整个仓位": {k: v for k, v in pp.items() if k not in ("中文", "English")}, "留下的每只怎么走": steps, "中文": "".join(zh), "English": " ".join(x for x in en if x)}
        def _w_all(x):                            # V0.30.40：带着「全走 177」，小星就写成「177 股全卖」，和先卖的一半加起来超过手里的
            if isinstance(x, dict):
                return {k: ("手里剩多少卖多少" if k == "全走" else _w_all(v)) for k, v in x.items()}
            return [_w_all(v) for v in x] if isinstance(x, list) else x
        o = {k: (v if k == "chart_plan" else _w_all(v)) for k, v in o.items()}
        return _only_lang(o, "en" if lang == "en" else "zh")
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "照卡里的模板原样再调一次（不要自己写代码拼）；还不成就照实说这次没算出来，不编数。"}
