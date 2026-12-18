# -*- coding: utf-8 -*-
"""收益算术成品（平铺版）= calc_returns + key_levels。

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（key_levels → kl_、calc_returns → cr_），免得互相盖掉。
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py 673250369a90；probe/算法脚本_1214/calc_returns.py 7d91b14650fa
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

kl_TIERS = [0.382, 0.5, 0.618]
kl_DEAD = 0.618   # 底线：收盘跌破回撤 0.618，这一段不再当回调看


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


def kl_check_jumps(bars):
    odd = []
    for a, b in zip(bars, bars[1:]):
        if a["close"] > 0:
            chg = b["close"] / a["close"] - 1
            if chg <= -0.4 or chg >= 1.0:
                odd.append({"date": b["date"], "change_pct": round(chg * 100, 1)})
    return odd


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


def kl_zigzag(bars, hs, ls, min_move):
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


def kl_cluster(levels, width):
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


def kl_r2(x):
    return None if x is None else round(x, 2)


def kl__usd(x):
    return "{:,.0f}".format(x)


def kl__money(x):
    return ("%d 万" % (x / 1e4)) if x >= 1e4 and x % 1e4 == 0 else "{:,.0f}".format(x)


def kl_plan(bars, side, a, p):
    n, k = int(p.get("swing_n", 5)), float(p.get("leg_atr", 3))
    min_start = float(p.get("min_start", 0.382))
    hs, ls = kl_swings(bars, n)
    piv = kl_zigzag(bars, hs, ls, k * a)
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
    a_end = kl_atr(bars[:ei + 1]) or a
    mult = rng / a_end if a_end else 0
    strong, mid = float(p.get("strong_atr", 7.2)), float(p.get("mid_atr", 4.6))
    grade = "强" if mult > strong else "中" if mult > mid else "弱"
    start = {"强": kl_TIERS[0], "中": kl_TIERS[1], "弱": kl_TIERS[2]}[grade]
    start = max(start, min_start)
    near, far = lvl(start), lvl(kl_DEAD)
    stop = far + sign * 0.5 * a
    stop, _rnd = kl__off_round(stop, a, sign)      # 止损离整数关口太近就往外挪一点（经验做法，没单独试过）
    t1 = ev
    rr = lambda entry: round(abs(t1 - entry) / abs(entry - stop), 2) if entry != stop else None
    status = "有效"
    if cdepth > kl_DEAD:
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
            zh.append("前面这一段走得%s（幅度是 %.1f 倍 ATR），所以从回撤 %s 起等，也就是 %s；0.618（%s）是底线，收盘跌破就不等了。" % (grade, mult, start, kl_r2(near), kl_r2(far)))
            en.append("The prior leg was %s (%.1f x ATR), so the waiting zone starts at the %s retracement, %s. The 0.618 level (%s) is the line in the sand: a close below it and the setup is off." % ({"强": "strong", "中": "medium", "弱": "weak"}[grade], mult, start, kl_r2(near), kl_r2(far)))
        else:
            zh.append("前面这一段跌得%s（幅度是 %.1f 倍 ATR），所以从反抽 %s 起等，也就是 %s；0.618（%s）是底线，收盘涨过就不等了。" % (grade, mult, start, kl_r2(near), kl_r2(far)))
            en.append("The prior down leg was %s (%.1f x ATR), so the waiting zone starts at the %s bounce, %s. The 0.618 level (%s) is the line in the sand: a close above it and the setup is off." % ({"强": "strong", "中": "medium", "弱": "weak"}[grade], mult, start, kl_r2(near), kl_r2(far)))
        zh.append("第一目标：%s（这一段的终点）。第二目标：没有。到第一目标以后，剩下的这样走：止损挪到成本；之后日线收盘%s 20 日均线就全走。" % (kl_r2(t1), "跌破" if side == "long" else "站回"))
        en.append("Target 1: %s (the end of the leg). There is no second target. After target 1, manage what is left like this: move the stop to your entry price, then exit everything on a daily close %s the 20-day moving average." % (kl_r2(t1), "below" if side == "long" else "back above"))
        if abs(bars[-1]["close"] - t1) < 1.0 * a:
            _l = kl_r2(bars[-1]["close"])
            if side == "long":
                zh.insert(0, "🔴 先说清楚（这句放在计划最前面）：现价 %s 就贴着这一段的高点 %s，现在这个位置不追。这份计划是等价格先回踩到 %s 一带再买；下面写的「第一目标 %s」是回踩买进以后的目标，不是从现价算的。不回踩就没有这笔。" % (_l, kl_r2(t1), kl_r2(near), kl_r2(t1)))
                en.insert(0, "First, to be clear: the price (%s) is right at the high of this leg (%s), so this is not a place to chase. The plan waits for a pullback to around %s; \"target 1 at %s\" below is the target after buying the pullback, not from the current price. No pullback, no trade." % (_l, kl_r2(t1), kl_r2(near), kl_r2(t1)))
            else:
                zh.insert(0, "🔴 先说清楚（这句放在计划最前面）：现价 %s 就贴着这一段的低点 %s，现在这个位置不追空。这份计划是等价格先反抽到 %s 一带再空；下面写的「第一目标 %s」是反抽空进以后的目标，不是从现价算的。不反抽就没有这笔。" % (_l, kl_r2(t1), kl_r2(near), kl_r2(t1)))
                en.insert(0, "First, to be clear: the price (%s) is right at the low of this leg (%s), so this is not a place to chase a short. The plan waits for a bounce to around %s; \"target 1 at %s\" below is the target after shorting the bounce, not from the current price. No bounce, no trade." % (_l, kl_r2(t1), kl_r2(near), kl_r2(t1)))
        far_note = abs(near - bars[-1]["close"]) > 3 * a
        if far_note:
            zh.append("等待位离现价比较远（超过 3 倍 ATR），可能等不到。")
            en.append("The waiting zone is far from the current price (more than 3 x ATR). It may never get there.")
        zh.append("在 %s 进，到第一目标是 %s 倍风险。" % (kl_r2(near), rr(near)))
        en.append("Entering at %s, target 1 is %s times the risk." % (kl_r2(near), rr(near)))
        if (rr(near) or 0) < 1.3:
            e13 = (t1 + 1.3 * stop) / 2.3
            zh.append("🔴 这不到 1.3 倍，在 %s 不够做。要等到 %s 或更靠近 0.618 的位置（那里才到 1.3 倍）再看扳机；等不到就不做。计划里的进场价写 %s，不写 %s。" % (kl_r2(near), kl_r2(e13), kl_r2(e13), kl_r2(near)))
            en.append("That is below 1.3, so %s is not good enough. Wait for %s or closer to the 0.618 line (that is where it reaches 1.3) before looking for a trigger; if it never gets there, no trade. Use %s as the entry in the plan, not %s." % (kl_r2(near), kl_r2(e13), kl_r2(e13), kl_r2(near)))
        pass
    else:
        zh.append("现在不做%s：%s。" % ("多" if side == "long" else "空", status))
        en.append("No %s setup right now: %s" % ("long" if side == "long" else "short", "the pullback has closed through the 0.618 line or the start of the leg, so this leg no longer counts." ))
    # 进场价全篇只用一个：到第一目标不足 1.3 倍风险时用挪过的那个价（e13），否则用等待区近的一头。等待区、股数、仓位都按它算（测试-1 A-1215-03）。
    ent = ((t1 + 1.3 * stop) / 2.3) if (ok and (rr(near) or 0) < 1.3) else near
    risk_e = abs(ent - stop)
    n_she = int(500 // risk_e) if risk_e > 0 else 0
    kind = kl_infer_kind(p)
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
            blk_zh = ("这笔如果错了，从进场到计划失效线大约亏 %.1f%%。按每笔最多亏账户的 0.5%% 算（默认值，你可以改），这笔最多买账户的 %.0f%%。举个例子：10 万本金、这笔最多亏 500，在 %s 进、止损 %s，%s%s" % (xpct, ypct, kl_r2(ent), kl_r2(stop), shares(n_she), "。" if _hascap else "；把你的本金告诉我，我按你的算。")) + SAME_ZH + WIN_ZH
            blk_en = ("If this trade is wrong, the loss from entry to the invalidation line is about %.1f%%. Risking at most 0.5%% of the account per trade (a default you can change), this position can be at most %.0f%% of the account. Example: a $100,000 account risking $500, entering at %s with the stop at %s, is %s%s " % (xpct, ypct, kl_r2(ent), kl_r2(stop), shares_en(n_she), "." if _hascap else "; tell me your account size and I will redo it.")) + SAME_EN + " " + WIN_EN
        else:
            frac = 0.5      # 空单按一笔最多亏账户的 0.25% 算，是多单的一半；个股不再另减（Lin 2026-12-14 定）
            n_s = int(min(n_she * frac, 1e5 / ent))
            why_zh = "个股有财报和消息跳空，止损可能挡不住；也可以改用它所在板块的 ETF 来空。" if kind == "stock" else ""
            why_en = " Single stocks gap on earnings and news and a stop may not hold; shorting the sector ETF instead is also an option." if kind == "stock" else ""
            blk_zh = ("这笔如果错了，从进场到计划失效线大约亏 %.1f%%。做空的仓位比做多小：按每笔最多亏账户的 0.25%% 算（做多是 0.5%%）。举个例子：10 万本金、这笔最多亏 250，在 %s 空、止损 %s，%s。%s" % (xpct, kl_r2(ent), kl_r2(stop), shares(n_s), why_zh)) + ("到第一目标先平 75%，剩下的按移动止损走。" if kind == "etf" else "") + SAME_ZH
            blk_en = ("If this trade is wrong, the loss from entry to the invalidation line is about %.1f%%. A short is sized smaller than a long: risk at most 0.25%% of the account per trade (a long risks 0.5%%). Example: a $100,000 account risking $250, shorting at %s with the stop at %s, is %s.%s " % (xpct, kl_r2(ent), kl_r2(stop), shares_en(n_s), why_en)) + ("At target 1, close 75% first; trail the stop on the rest. " if kind == "etf" else "") + SAME_EN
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
                    kl__money(cap), kl_r2(last), _mx, kl__money(cap * 0.005), kl_r2(ent), kl_r2(stop), shares(n_c), min(100.0, n_c * ent / cap * 100))
                blk_en += " On your account of $%s: at the current price of %s, cash alone would buy about %d shares; that is only the ceiling, not a suggestion to buy that many. Sized by risk: the most this trade should lose is $%s (0.5%%); entering at %s with the stop at %s, that is %s, roughly %.0f%% of the account." % (
                    kl__usd(cap), kl_r2(last), _mx, kl__usd(cap * 0.005), kl_r2(ent), kl_r2(stop), shares_en(n_c), min(100.0, n_c * ent / cap * 100))
            else:
                n_c = int(min(cap * 0.005 / risk_e * frac, cap / ent))
                blk_zh += "按你说的本金 %s 算：这笔最多亏 %s（0.25%%），空单%s。" % (kl__money(cap), kl__money(cap * 0.0025), shares(n_c))
                blk_en += " On your account of $%s: the most this trade should lose is $%s (0.25%%), so this short is %s." % (kl__usd(cap), kl__usd(cap * 0.0025), shares_en(n_c))
        elif side == "short":
            blk_zh += "你说的本金是 %s：现在没有能空的位置，先不算股数；等有了，我按那时的止损距离算给你。" % kl__money(cap)
            blk_en += " Your account is $%s: there is no short setup right now, so no share count yet; once there is one, I will size it from that stop." % kl__usd(cap)
        else:
            blk_zh = ("你说的本金是 %s。现在没有合适的进场位，也就没有止损，所以算不出该买多少股：我们是按「这笔最多亏本金的 0.5%%（%s）÷ 进场价到止损的距离」来算股数的。"
                      "光看现金，按现价 %s 最多够买 %d 股，但不建议一次买满——买满以后跌一成就是亏掉本金的一成。要等的位置就是上面计划里写的等待区；到了、扳机也出来了，我按那时的止损把股数算给你。" % (
                          kl__money(cap), kl__money(cap * 0.005), kl_r2(last), int(cap // last) if last > 0 else 0))
            blk_en = ("Your account is $%s. There is no valid entry right now, so there is no stop, and without a stop the share count cannot be worked out: we size by \"the most this trade may lose, 0.5%% of the account ($%s), divided by the distance from entry to stop\". "
                      "By cash alone, at the current price of %s you could afford at most %d shares, but buying the full amount is not advised: fully invested, a 10%% drop is a 10%% loss of the account. Once there is a setup, I will work out the share count from that stop." % (
                          kl__usd(cap), kl__usd(cap * 0.005), kl_r2(last), int(cap // last) if last > 0 else 0))
    if side == "short":
        zh = ["先说风险（这一句放在整条回答最前面，四点都要有）：做空亏损没有上限；要先借得到券，借券要付费；碰上利好可能被逼空；财报或消息会跳空，止损可能挡不住。"] + zh + [
            "这种做法只在 2008 年那样持续的大熊市里是赚的；其余大多数年份是亏的。",
            ("收盘站回 %s 上方就走。" % kl_r2(far)) if ok else "以后有了空单：收盘站回反抽 0.618 那条线上方就走。"]
        en = ["Risk first (all four points): a short has no cap on losses; you must be able to borrow the shares, and borrowing costs money; good news can cause a squeeze; earnings or news can gap the price past your stop."] + en + [
            "This kind of short only made money in a long bear market like 2008. In most other years it lost money.",
            ("Get out if the price closes back above %s." % kl_r2(far)) if ok else "When there is a short on: get out if the price closes back above the 0.618 bounce line."]
    six = {}
    if ok and risk > 0 and near > 0:
        long_ = side == "long"
        e_use = ent
        r_use = risk_e
        n_use = int(min((500 if long_ else 250) / r_use, 1e5 / e_use)) if r_use > 0 else 0
        six = {"照这六行排（已经排好，直接写成大白话；数字不许改）": {
            "结论": ("现价 %s，已经在等待区里，等进场信号" % kl_r2(bars[-1]["close"])) if min(e_use, far) <= bars[-1]["close"] <= max(e_use, far)
                    else "现价 %s，现在不%s，等%s到 %s 一带" % (kl_r2(bars[-1]["close"]), "追" if long_ else "追空", "回踩" if long_ else "反抽", kl_r2(e_use)),
            "等待区": "%s 到 %s" % (kl_r2(e_use), kl_r2(far)),
            "进场": "到了等待区、1 小时线出%s信号再%s" % ("止跌" if long_ else "受阻", "买" if long_ else "空"),
            "止损": "%s（暂定；信号出来后按信号那根的%s再定）" % (kl_r2(stop), "最低点" if long_ else "最高点"),
            "股数（10 万本金的例子）": "约 %d 股" % n_use if n_use >= 1 else "不到 1 股",
            "第一目标": "%s，到了先平一部分；剩下的止损挪到成本，之后日线收盘%s 20 日均线就全走" % (kl_r2(t1), "跌破" if long_ else "站回"),
            "什么算错": "收盘%s %s，这份计划作废" % ("跌破" if long_ else "站回", kl_r2(far)),
        }}
    honest = {}
    if ok and kind == "stock":
        honest = {"最后一句实话（个股计划必带；放在整份方案最后，不许插在进场和止损中间，不许改写成「没有统计优势」这种话）": {
            "中文": "最后说句实话：这个进场位是按规矩算出来的参考位，拿过去的数据试过，它没有比随便挑一个位置更准。这份方案真正管用的是止损和仓位：错了亏得小，对了才有得赚。",
            "English": "One honest note: the entry level is a reference worked out by rule. Tested on past data, it was no more accurate than picking a level at random. What this plan really does for you is the stop and the size: small losses when wrong, room to win when right."}}
    out = {
        **six,
        **honest,
        "先看这一句": "这份输出就是全部：价位、几倍风险、股数、该说的话都在这里，不要另写代码重算，不要用计算器。",
        "必须原样写进回答的话": {"中文": zh, "English": en},
        "仓位这一段（整段原样写进回答：一句不许少、不许拆开、不许改数；股数只报这里的这一个）": {"中文": blk_zh, "English": blk_en},
        "方向": "做多（等回踩）" if side == "long" else "做空（等反抽）",
        "用的这一段": {"起点": {"日期": bars[si]["date"], "价位": kl_r2(sv)}, "终点": {"日期": bars[ei]["date"], "价位": kl_r2(ev)},
                  "走了几根": t_leg, "之后已经走了几根": t_pb},
        "这一段的状态": status,
        "已经回撤到": round(depth, 3),
        "这一段走得强不强": grade, "这一段的幅度是几倍ATR": round(mult, 1), "从哪一档起等": start,
        "回撤档位": {str(f): kl_r2(lvl(f)) for f in kl_TIERS},
        "等待区": {"近的一头": kl_r2(near), "远的一头（0.618，底线）": kl_r2(far)},
        "暂定止损": kl_r2(stop),
        "第一目标（这一段的终点）": kl_r2(t1),
        "到第一目标是几倍风险": {"在近的一头进": rr(near), "在 0.618 进": rr(lvl(0.618))},
        "底线": "收盘跌破回撤 0.618 就不等了" if side == "long" else "收盘涨过反抽 0.618 就不等了",
    }
    if not ok:
        # 这一段已经失效：旧的等待区、止损、目标不再给出去（2026-12-17，COST 三遍做法相反：模型有时把这些旧价位当成「涨回去再买」的条件单）
        for _k in ("等待区", "暂定止损", "第一目标（这一段的终点）", "到第一目标是几倍风险", "回撤档位", "从哪一档起等", "底线"):
            out.pop(_k, None)
        _lv = kl_r2(far)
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


def kl__weekly(daily):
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


def kl_big_cycle(bars, name, k):
    """大周期体检：从这份数据里的最高收盘跌了多少、之后的反弹收回了这段跌幅的几成。
    只用已经走出来的 K 线；「掉头」= 收盘比反弹高点低 k 倍 ATR。"""
    if len(bars) < 30:
        return None
    closes = [b["close"] for b in bars]
    pi = max(range(len(closes)), key=lambda i: closes[i])
    P, last, a = closes[pi], closes[-1], kl_atr(bars)
    since = bars[0]["date"][:10]
    base = {"周期": name, "数据从": since, "大高点": {"日期": bars[pi]["date"][:10], "收盘": kl_r2(P)}, "现价离大高点": "%.1f%%" % ((last / P - 1) * 100)}
    if pi >= len(bars) - 1:
        base["中文"] = "%s：现在就在这份数据（%s 起）的最高收盘附近，没有从大高点跌下来。" % (name, since)
        base["English"] = "%s: price is at the highest close in this data (since %s); it has not come down from a major high." % ({"周线": "Weekly", "日线": "Daily"}[name], since)
        return base
    ti = min(range(pi, len(closes)), key=lambda i: closes[i])
    T = closes[ti]
    drop = 1 - T / P
    base["之后的最低收盘"] = {"日期": bars[ti]["date"][:10], "收盘": kl_r2(T), "跌了": "%.1f%%" % (drop * 100)}
    if drop < 0.2:
        base["中文"] = "%s：从 %s 的高点 %s 最多跌了 %.1f%%，不到两成，还算不上「跌了一大段」。" % (name, bars[pi]["date"][:10], kl_r2(P), drop * 100)
        base["English"] = "%s: from the %s high at %s the deepest close was down %.1f%%, less than 20%%, so this is not a major decline." % ({"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], kl_r2(P), drop * 100)
        return base
    lv = {f: T + (P - T) * f for f in (0.382, 0.5, 0.618)}
    base["反弹要收回的三档"] = {str(f): kl_r2(v) for f, v in lv.items()}
    if ti >= len(bars) - 1:
        base["中文"] = "%s：从 %s 的高点 %s 跌了 %.0f%%，现在就在最低收盘附近，还没有反弹。反弹要收回 0.382 得到 %s。" % (name, bars[pi]["date"][:10], kl_r2(P), drop * 100, kl_r2(lv[0.382]))
        base["English"] = "%s: down %.0f%% from the %s high at %s and sitting at the lowest close; no bounce yet. A bounce needs %s to retrace 0.382." % ({"周线": "Weekly", "日线": "Daily"}[name], drop * 100, bars[pi]["date"][:10], kl_r2(P), kl_r2(lv[0.382]))
        return base
    ri = max(range(ti, len(closes)), key=lambda i: closes[i])
    R = closes[ri]
    got = (R - T) / (P - T)
    turned = last <= R - k * a
    base["反弹高点"] = {"日期": bars[ri]["date"][:10], "收盘": kl_r2(R), "收回了几成": round(got, 2)}
    base["已经掉头"] = bool(turned)
    tier = "没收回 0.382" if got < 0.382 else "收回了 0.382、没到 0.5" if got < 0.5 else "收回了 0.5、没到 0.618" if got < 0.618 else "收回了 0.618 以上"
    tier_en = "has not retraced 0.382" if got < 0.382 else "retraced 0.382 but not 0.5" if got < 0.5 else "retraced 0.5 but not 0.618" if got < 0.618 else "retraced more than 0.618"
    zh = "%s：从 %s 的高点 %s 跌到 %s（跌了 %.0f%%），之后反弹最高收在 %s，收回了这段跌幅的 %.2f，%s（0.382 在 %s）。" % (
        name, bars[pi]["date"][:10], kl_r2(P), kl_r2(T), drop * 100, kl_r2(R), got, tier, kl_r2(lv[0.382]))
    en = "%s: from the %s high at %s it fell to %s (down %.0f%%); the bounce topped out at a close of %s, %.2f of the decline, so it %s (0.382 is at %s)." % (
        {"周线": "Weekly", "日线": "Daily"}[name], bars[pi]["date"][:10], kl_r2(P), kl_r2(T), drop * 100, kl_r2(R), got, tier_en, kl_r2(lv[0.382]))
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


def kl_price_moves(daily):
    c = [b["close"] for b in daily]
    def chg(n):
        return ("%+.1f%%" % ((c[-1] / c[-1 - n] - 1) * 100)) if len(c) > n and c[-1 - n] else None
    yr = daily[-252:]
    hi, lo = max(b["high"] for b in yr), min(b["low"] for b in yr)
    return {"最近一个交易日": chg(1), "近 5 个交易日": chg(5), "近 20 个交易日": chg(20), "近 60 个交易日": chg(60),
            "离一年内最高": "%+.1f%%" % ((c[-1] / hi - 1) * 100), "离一年内最低": "%+.1f%%" % ((c[-1] / lo - 1) * 100),
            "一年内最高": kl_r2(hi), "一年内最低": kl_r2(lo)}


kl__ETFS = set("QQQ SPY IWM DIA VOO VTI RSP MDY SMH SOXX XLK XLF XLE XLV XLY XLP XLI XLU XLB XLC XLRE XBI IBB KRE KBE ARKK EEM EFA FXI KWEB GLD SLV USO TLT HYG "
            "TQQQ SQQQ SOXL SOXS UPRO SPXU SPXL SPXS TNA TZA UDOW SDOW LABU LABD TECL TECS FNGU FNGD NVDL TSLL KORU YINN YANG QLD SSO PSQ SH".split())
kl__COINS = set("IBIT ETHA FBTC GBTC ETHE BITO BTC ETH BTCUSD ETHUSD BTCUSDT ETHUSDT".split())


def kl_infer_kind(p):
    """品种：传了 kind 就用它；没传就按代码认（常见的指数、行业、杠杆 ETF 和币的 ETF 认得，其余当个股）。"""
    k = str(p.get("kind") or "").lower()
    if k in ("stock", "etf", "crypto"):
        return k
    sym = str(p.get("symbol") or p.get("_symbol") or "").upper().strip()
    if not sym:
        return ""
    return "crypto" if sym in kl__COINS else "etf" if sym in kl__ETFS else "stock"


def kl__off_round(x, a, sign):
    """止损离整数关口不到 0.15 个 ATR 时，往外（做多往下、做空往上）挪到关口外 0.15 个 ATR。返回 (新价, 关口或 None)。
    整数关口：20 以下按 1，20 到 200 按 5，200 以上按 10。"""
    if not a or a <= 0 or x <= 0:
        return x, None
    step = 1 if x < 20 else (5 if x < 200 else 10)
    n = round(x / step) * step
    if n > 0 and abs(x - n) < 0.15 * a:
        return n + sign * 0.15 * a, n
    return x, None


def kl_hold_stop(sup, a, last):
    """已经拿着多单的人问止损：用下方最近的支撑，放在它下面半个 ATR。"""
    o = kl__hold_stop(sup, a, last)
    o["中文"] = "现价 %s。" % kl_r2(last) + o["中文"]
    o["English"] = "The price is %s. " % kl_r2(last) + o["English"]
    return o


def kl__hold_stop(sup, a, last):
    if not sup:
        return {"中文": "下方一年内没有找到碰过的支撑位；保护线先放在现价下方 2 倍 ATR（%s），收盘跌破就走。" % kl_r2(last - 2 * a),
                "English": "No tested support below in the past year; put the protective line 2 x ATR below the price (%s) and exit on a close below it." % kl_r2(last - 2 * a)}
    s1 = sup[0][0]
    line = s1 - 0.5 * a
    line, _rnd = kl__off_round(line, a, -1)
    out = {"最近的支撑": s1, "保护线": kl_r2(line), "离现价": "%.1f%%" % ((line / last - 1) * 100),
           "中文": "你拿着多单的话，保护线放在 %s：下方最近的支撑是 %s，再让半个 ATR。收盘跌破 %s 就走，离现价 %.1f%%。" % (kl_r2(line), s1, kl_r2(line), (1 - line / last) * 100),
           "English": "If you are holding a long, put the protective line at %s: the nearest support below is %s, minus half an ATR. Exit on a close below %s, which is %.1f%% under the current price." % (kl_r2(line), s1, kl_r2(line), (1 - line / last) * 100)}
    if len(sup) > 1:
        out["再下面一档支撑"] = sup[1][0]
        out["中文"] += "再下面一档支撑在 %s。" % sup[1][0]
        out["English"] += " The next support below that is %s." % sup[1][0]
    else:
        out["中文"] += "再下面一年内没有第二档碰过的支撑了，跌破保护线就不要再等。"
        out["English"] += " There is no second tested support below it in the past year, so do not wait once the protective line breaks."
    if _rnd:
        out["中文"] += "（保护线原本贴着整数关口 %s，那种位置容易被扫一下，所以往下多让了一点。）" % kl_r2(_rnd)
        out["English"] += " (The line would have sat right on the round number %s, where stops often get swept, so it is set a little lower.)" % kl_r2(_rnd)
    return out


def kl_take_profit(sup, a, last, p):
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
        zh = ("现价 %s。" % kl_r2(last)) + ("你已经赚了约 %.0f%%，可以先兑现一部分。现在先平一半。平完以后，剩下的止损挪到你的成本价（照你说的涨幅推算大约在 %s，以你的实际买入价为准）。"
              "剩下的这一半：收盘跌破 %s 就全走（%s，离现价 %.1f%%）。🔴 只有这三步，不要再另给一个更高的「到了再平一半」的价位。" % (g, kl_r2(cost), kl_r2(line), why_zh, (1 - line / last) * 100))
        en = ("The price is %s. " % kl_r2(last)) + ("You are up about %.0f%%, so it is fine to bank part of it. Sell half now. After that, move the stop on the rest to your cost (roughly %s from the gain you gave; use your real entry price). "
              "For the remaining half: exit entirely on a close below %s (%s, %.1f%% under the current price)." % (g, kl_r2(cost), kl_r2(line), why_en, (1 - line / last) * 100))
    elif g > 0:
        zh = ("现价 %s。" % kl_r2(last)) + ("你现在赚了约 %.0f%%，还没到两三成，不用急着平。先把保护线放好：收盘跌破 %s 就走（%s，离现价 %.1f%%）。"
              "赚到两三成以上再先平一半、剩下的止损挪到成本价。" % (g, kl_r2(line), why_zh, (1 - line / last) * 100))
        en = ("The price is %s. " % kl_r2(last)) + ("You are up about %.0f%%, short of the 20-30%% where banking half makes sense, so there is no rush. Set the protective line first: exit on a close below %s (%s, %.1f%% under the current price). "
              "Once the gain passes 20-30%%, sell half and move the stop on the rest to cost." % (g, kl_r2(line), why_en, (1 - line / last) * 100))
    else:
        return {}
    return {"用户拿着多单问「要不要止盈 / 赚了怎么办」时用这一项（整段原样写，放在回答最前面）": {"中文": zh.replace("🔴 只有这三步，不要再另给一个更高的「到了再平一半」的价位。", ""), "English": en},
            "写止盈这题的规矩": "只写上面这一段里的三步，不要再另给一个更高的「到 ×× 再平一半」的价位（测出来前后矛盾：开头说先减一半，后面又说涨 25% 再平一半）。"}


def kl__adv_note(daily, p):
    """成交额小的票提醒用限价单（Lin 12-11 定：只提醒，不拦单子）。"""
    if kl_infer_kind(p) != "stock":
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


def kl_downtrend_long(sup, res, a, last, short_plan, p, a_day=None):
    """日线在跌时用户问「能不能买」：不给正常的做多计划，给一份「逆势条件单」（Lin 2026-12-14 定的六条）。
    下单那一刻知道的只有：现价、过去一年碰过的支撑和阻力、ATR、最近这一段下跌的起点和低点。"""
    sp = short_plan if isinstance(short_plan, dict) and not short_plan.get("error") else {}
    leg_hi = ((sp.get("用的这一段") or {}).get("起点") or {}).get("价位")
    f382 = (sp.get("回撤档位") or {}).get("0.382")
    zh = ["现价 %s。整体是下跌行情，现在不买。" % kl_r2(last)]
    en = ["The price is %s. The overall trend is down: do not buy now." % kl_r2(last)]
    S = [x[0] for x in sup[:2]]
    R = sorted(set([x[0] for x in res] + ([f382] if f382 and f382 > last else [])))[:2]   # 近的两档压力：一年内碰过的阻力，加上这段跌幅的 0.382
    if not S:
        zh.append("想抢反弹：下方一年内没有碰过的支撑位，没有地方可以等，所以这次不给抢反弹的价位。跌到哪儿谁也不知道，不提前接。")
        en.append("Catching a bounce: there is no tested support below in the past year, so there is nowhere to wait and no bounce entry this time. Nobody knows where the fall ends; do not buy ahead of it.")
    else:
        s1 = S[0]
        stop = kl__off_round(s1 - 1.0 * (a_day or a), (a_day or a), -1)[0]      # 信号没出来前的估法：支撑下面让一个日线 ATR（止跌信号常常先刺破支撑再收回）
        risk = s1 - stop
        cnt1 = sup[0][1]
        zh.append("想抢反弹的话，这是逆势单，不是正常的买点。只在下方的支撑位等：%s（一年内碰过 %d 次）%s。" % (
            kl_r2(s1), cnt1, ("，再下面一档 %s" % kl_r2(S[1])) if len(S) > 1 else "，再下面一年内没有第二档"))
        en.append("Catching a bounce here is a counter-trend trade, not a normal entry. Wait only at support below: %s (tested %d time%s in the past year)%s." % (
            kl_r2(s1), cnt1, "" if cnt1 == 1 else "s", (", then %s below that" % kl_r2(S[1])) if len(S) > 1 else "; there is no second level below it"))
        zh.append("到了支撑位也不是直接买，要等止跌信号：1 小时线上出一根长下影（下影至少是实体的 2 倍、收在这根的上半截），或者一根阳线的实体包住前一根阴线的实体。信号没出来，到了也不买。")
        en.append("Reaching support is not enough; wait for a sign the fall has stopped on the 1-hour chart: a long lower wick (at least twice the body, closing in the upper half of the bar), or an up bar whose body engulfs the previous down bar. No signal, no trade.")
        if risk > 0 and s1 > 0:
            n10 = int(min(250 / risk, 1e5 / s1))
            zh.append("仓位减半：正常一笔最多亏账户的 0.5%%，这笔只按 0.25%% 算。止损放在止跌信号那根的最低点下面半个 ATR。信号还没出来，先按支撑位估：%s 附近进、止损先放 %s（支撑下面让一个日线 ATR，因为止跌信号常常先刺破支撑再收回；亏 %.1f%% 就走；这个让法没单独拿过去的数据试过）。举个例子：10 万本金、这笔最多亏 250，%s。" % (
                kl_r2(s1), kl_r2(stop), risk / s1 * 100, ("约 %d 股" % n10) if n10 >= 1 else "不到 1 股"))
            en.append("Half size: a normal trade risks at most 0.5%% of the account; this one risks 0.25%%. The stop goes half an ATR below the low of the signal bar. Before the signal exists, estimate from the support: enter near %s, provisional stop %s (one daily ATR below support, because a reversal bar often dips through support first; out at a %.1f%% loss; this buffer has not been tested on past data on its own). Example: a $100,000 account risking $250 is %s." % (
                kl_r2(s1), kl_r2(stop), risk / s1 * 100, ("about %d shares" % n10) if n10 >= 1 else "less than 1 share"))
            try:
                cap = float(p.get("capital") or 0)
            except (TypeError, ValueError):
                cap = 0
            if cap > 0:
                nc = int(min(cap * 0.0025 / risk, cap / s1))
                zh.append("按你说的本金 %s 算：这笔最多亏 %s，%s，大约用掉本金的 %.0f%%。" % (kl__money(cap), kl__money(cap * 0.0025), ("约 %d 股" % nc) if nc >= 1 else "不到 1 股", nc * s1 / cap * 100))
                en.append("On your account of $%s: the most this trade should lose is $%s, which is %s, roughly %.0f%% of the account." % (kl__usd(cap), kl__usd(cap * 0.0025), ("about %d shares" % nc) if nc >= 1 else "less than 1 share", nc * s1 / cap * 100))
        if R:
            k = round((R[0] - s1) / risk, 1) if risk > 0 else None
            thin = k is not None and k < 1.3
            zh.append("上方的压力位到了就先平：%s%s。从 %s 进、到 %s 大约是 %s 倍风险%s。下跌里的反弹能走多远说不好，所以只看这一两个近的，不给更大的目标。" % (
                kl_r2(R[0]), ("，再上面一档 %s" % kl_r2(R[1])) if len(R) > 1 else "", kl_r2(s1), kl_r2(R[0]), k, "，不到 1.3 倍，这个位置不值得抢" if thin else ""))
            en.append("Take profit at the first resistance above: %s%s. From %s to %s is about %s times the risk%s. Bounces in a downtrend are unreliable, so only these near levels count; no bigger target." % (
                kl_r2(R[0]), (", then %s above that" % kl_r2(R[1])) if len(R) > 1 else "", kl_r2(s1), kl_r2(R[0]), k, ", below 1.3, so this spot is not worth taking" if thin else ""))
        zh.append("跌到哪儿谁也不知道，所以不提前接，也不在半路补仓。什么算错：进了以后收盘跌破止损就走，不补；%s" % (
            ("%s 收盘跌破了，就改等 %s，同样要等止跌信号；%s 也破了，这次就不抢了。" % (kl_r2(s1), kl_r2(S[1]), kl_r2(S[1]))) if len(S) > 1 else ("%s 收盘跌破了，这次就不抢了。" % kl_r2(s1))))
        en.append("Nobody knows where the fall ends, so do not buy early and do not average down on the way. What counts as wrong: after entry, a close below the stop means exit, no adding; %s" % (
            ("if %s breaks on a close, wait at %s instead, again for a signal; if %s breaks too, stand aside." % (kl_r2(s1), kl_r2(S[1]), kl_r2(S[1]))) if len(S) > 1 else ("if %s breaks on a close, stand aside." % kl_r2(s1))))
    if leg_hi and f382 and leg_hi > last:
        if f382 > last:
            zh.append("怎样才算转涨：第一步，收盘站回 %s（这一段跌幅收回 0.382）；第二步，收盘站回 %s（这一段下跌的起点，也就是前一个反弹高点）。站回 %s 之前，都只是下跌里的反弹。" % (kl_r2(f382), kl_r2(leg_hi), kl_r2(leg_hi)))
            en.append("What would count as turning up: first, a close back above %s (0.382 of this decline); second, a close back above %s (where this leg down started, the previous bounce high). Until %s is reclaimed, any rise is only a bounce inside a downtrend." % (kl_r2(f382), kl_r2(leg_hi), kl_r2(leg_hi)))
        else:
            zh.append("怎样才算转涨：收盘站回 %s（这一段下跌的起点，也就是前一个反弹高点）。站回之前，都只是下跌里的反弹。" % kl_r2(leg_hi))
            en.append("What would count as turning up: a close back above %s (where this leg down started, the previous bounce high). Until then, any rise is only a bounce inside a downtrend." % kl_r2(leg_hi))
    zh.append("大跌之后的趋势，短时间内一般改不过来，别因为一两天反弹就当成转涨。")
    en.append("After a big fall the trend rarely reverses quickly; one or two up days do not make a new uptrend.")
    return {"中文": zh, "English": en,
            "怎么写": "这几句照这个顺序原样写进回答，一句不许少、不许改数；第一句放在整条回答最前面。🔴 不许只回「没信号 / 没有可用触发 / 先观察」。不用 SFP、BOS、S/R Flip 这类词。"
                   "用户没问做空就不写做空计划；这一项代替做多计划，「计划 → long」那一份这次不写。仓位就用这里的，不再写「仓位这一段」。"}


# 按题只给用得上的几项（跑批-6 2026-12-15 的方案）：整份照常算完，最后再挑；留下的每一项和整份里的同一项逐字相同。
kl__ALWAYS = ("现价这一句", "数据到", "最新收盘", "ATR14", "数据提醒", "🔴 给模型看的")
kl__NEED = {
    "buy":    kl__ALWAYS + ("日线行情", "主做", "大周期体检", "下跌行情里用户问", "回答照这个顺序写", "计划:long"),
    "short":  kl__ALWAYS + ("日线行情", "主做", "大周期体检", "回答照这个顺序写", "计划:short"),
    "stop":   kl__ALWAYS + ("日线行情", "上方阻力", "下方支撑", "用户拿着多单问"),
    "price":  kl__ALWAYS + ("涨跌",),
    "levels": kl__ALWAYS + ("日线行情", "主做", "箱体", "上方阻力", "下方支撑"),
}


def kl__only_lang(x, lang):
    drop = "English" if lang == "zh" else "中文"
    if isinstance(x, dict):
        return {k: kl__only_lang(v, lang) for k, v in x.items() if k != drop}
    if isinstance(x, list):
        return [kl__only_lang(v, lang) for v in x]
    return x


def kl__pick(full, need, lang):
    """need、lang 没传或认不出：原样全给，和以前完全一样。"""
    if not isinstance(full, dict) or "error" in full:
        return full
    out = full
    if need in kl__NEED:
        out = {}
        for k, v in full.items():
            if k == "计划" and isinstance(v, dict):
                sides = {sd: pv for sd, pv in v.items() if ("计划:" + sd) in kl__NEED[need]}
                if sides:
                    out[k] = sides
            elif k.startswith(kl__NEED[need]):
                out[k] = v
    if lang in ("zh", "en"):
        out = kl__only_lang(out, lang)
    return out


def kl_main(data, params=None):
    try:
        p = kl__as_params(params)
        need = str(p.pop("need", "")).lower() if isinstance(p, dict) else ""
        lang = str(p.pop("lang", "")).lower() if isinstance(p, dict) else ""
        if need == "buy" and str(p.get("side", "")).lower() == "short":
            need = "short"
        return kl__pick(kl__main(data, p), need, lang)
    except Exception as e:   # 不让脚本报错中断：把原因交回去，模型照卡里的规矩手算
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200],
                "怎么办": "不要自己另写代码重算。照卡里那三行模板原样再调一次；还不成就照卡里的规矩手算，并说明这次没用固定脚本。"}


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


def kl_btc_line(bars):
    """以太坊的计划带一句比特币的大方向（Lin 2026-12-10 定）。"""
    b = sorted(kl__clean(bars), key=lambda x: x["date"])
    reg = kl_regime(b) if len(b) >= 54 else "数据不够"
    zh = {"下跌": "比特币日线现在在跌。以太坊多半跟着比特币走：拿过去的数据试过，比特币在下跌行情里时，以太坊之后 30 天平均不涨不跌。所以这时候做多以太坊是逆着比特币做，仓位要小；做空是顺着。",
          "上涨": "比特币日线现在在涨，以太坊多半跟着走：做多是顺着比特币，做空是逆着比特币做、只当尝试。",
          "震荡": "比特币日线现在在震荡，没有给以太坊明确的方向，照以太坊自己的计划走。"}.get(reg)
    en = {"下跌": "Bitcoin's daily trend is down. Ether mostly follows bitcoin: on past data, when bitcoin was in a downtrend, ether was flat on average over the next 30 days. A long in ether here goes against bitcoin, so keep it small; a short goes with it.",
          "上涨": "Bitcoin's daily trend is up, and ether mostly follows it: a long goes with bitcoin; a short goes against it and is only a probe.",
          "震荡": "Bitcoin's daily chart is ranging and gives ether no clear direction; follow ether's own plan."}.get(reg)
    if not zh:
        return {"比特币日线": reg, "中文": "比特币的行情这次没取到，下面只按以太坊自己的走势看。", "English": "Bitcoin data was not available this time; the plan below uses ether's own chart only."}
    return {"比特币日线": reg, "数据到": b[-1]["date"][:10], "中文": zh, "English": en}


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


def kl__main(data, params=None):
    p = kl__as_params(params)
    data = kl__as_data(data)
    from_refs = bool(data.pop("_from_refs", False)) if isinstance(data, dict) else False
    mk = data.get("market") or {}
    if not p.get("symbol") and (mk.get("symbol") or mk.get("ticker")):
        p = dict(p); p["_symbol"] = mk.get("symbol") or mk.get("ticker")
    _sym = str(p.get("symbol") or p.get("_symbol") or "").upper()
    if "min_start" not in p and (kl_infer_kind(p) == "crypto" or _sym == "KORU"):
        p = dict(p); p["min_start"] = 0.5          # 币和 KORU 从 0.5 那一档起等（卡里的规矩），不用模型记得传
    if not p.get("coin") and _sym in ("ETHA", "ETHE", "ETH", "ETHUSD", "ETHUSDT"):
        p = dict(p); p["coin"] = "eth"             # 以太坊：要带一句比特币的大方向
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "拿到的数据集": sorted(data.keys()),
                "怎么办": "不要自己另写代码去读数据。照卡里那三行模板原样再调一次：datasets 里日线那一份的 key 必须叫 market，interval 用 1d。"}
    daily, splits = kl_adjust_for_splits(mk["bars"], mk.get("actions"))
    if p.get("as_of"):
        daily = [b for b in daily if b["date"][:10] <= p["as_of"]]
    # 结构只看固定长度的一段：日线最近 240 根、5 分钟线最近 55 个交易日。
    # 这样不管数据是哪条路进来的、多取了多少，同一只票同一天算出来的价位都一样。大周期体检另用全部日线。
    intr = (data.get("intraday") or {}).get("bars")
    m5 = []
    if intr:
        m5, _ = kl_adjust_for_splits(intr, mk.get("actions"))
        if p.get("as_of"):
            m5 = [b for b in m5 if b["date"][:10] <= p["as_of"]]
        days = sorted({b["date"][:10] for b in m5})
        n_days = len(days)
        if n_days > 55:
            m5 = [b for b in m5 if b["date"][:10] >= days[-55]]
    else:
        n_days = 0
    short_data = len(daily) < 240 or n_days < 55
    if short_data and not p.get("allow_short_data"):
        return {"error": "行情没取全（日线 %d 根，要 240 根；5 分钟线 %d 个交易日，要 55 个）。数据不全算出来的价位会和平时不一样，所以这次先不算。" % (len(daily), n_days),
                "怎么办": ("🔴 这次 data 里根本没有 5 分钟线（intraday）。这不是平台没数据，多半是没照模板调：code 只许那三行，行情只走 datasets（market 日线和 intraday 5min 写在同一次调用里），不许自己拼 data、不许把公司行动传成空列表。" if n_days == 0 else "") +
                         "照卡里那三行模板用 datasets 重取、重跑一次：日线 market 从一年前取起，5 分钟线 intraday 从三个月前取起。"
                       "🔴 重取一次还是不够（比如上市不到一年的票、平台这次就是取不到），才在 params_json 里加 \"allow_short_data\": true 再跑；"
                       "那样跑出来的回答，第一句必须写脚本给的「数据提醒」。🔴 不许因为报这个错就不回答用户、让用户自己去传图。"}
    if len(daily) < 60:
        return {"error": "日线不够", "bars": len(daily), "need": 60}
    sd = daily[-240:]
    frame, bars = "日线", sd
    if m5:
        h4 = kl_merge(kl_merge(m5, 12), 4)
        if len(h4) >= 60:
            frame, bars = "4 小时线（用 5 分钟线合的）", h4
    a = kl_atr(bars)
    reg = kl_regime(sd)
    side = p.get("side", "auto")
    sides = ["long", "short"] if side == "auto" else [side]
    main_side = {"上涨": "long", "下跌": "short"}.get(reg) if side == "auto" else side
    box = bars[-int(p.get("box_bars", 120)):]
    bh, bl = max(b["high"] for b in box), min(b["low"] for b in box)
    last = bars[-1]["close"]
    pos = (last - bl) / (bh - bl) if bh > bl else 0.5
    hs, ls = kl_swings(bars, int(p.get("swing_n", 5)))
    recent = len(bars) - 250
    res = [(round(v, 2), cnt, bars[i]["date"]) for v, cnt, i in kl_cluster([(i, bars[i]["high"]) for i in hs if i >= recent], 0.5 * a) if v > last]
    sup = [(round(v, 2), cnt, bars[i]["date"]) for v, cnt, i in kl_cluster([(i, bars[i]["low"]) for i in ls if i >= recent], 0.5 * a) if v < last]
    key = json.dumps([[b["date"], b["open"], b["high"], b["low"], b["close"]] for b in bars[-300:]], sort_keys=True)
    plans = {s: kl_plan(bars, s, a, p) for s in sides}
    dt = {}
    if reg == "下跌" and side in ("auto", "long"):
        sp = plans.get("short") or kl_plan(bars, "short", a, p)
        dt = {"下跌行情里用户问「能不能买 / 能不能上车 / 还能涨吗 / 能不能抄底」时用这一项（代替做多计划）":
              kl_downtrend_long(sorted(sup, reverse=True), sorted(res), a, last, sp, p, kl_atr(sd))}
    _nm = str(p.get("symbol") or p.get("_symbol") or "").upper()
    out = {
        "现价这一句（回答里必须出现现价和日期，放在最前面几行里）": "%s%s 收 %s" % ((_nm + " ") if _nm else "", daily[-1]["date"][:10], kl_r2(daily[-1]["close"])),
        "数据到": daily[-1]["date"], "结构用的周期": frame, "结构周期最后一根": bars[-1]["date"],
        "最新收盘": kl_r2(last), "ATR14": kl_r2(a),
        "涨跌（已经算好，不许再另算）": kl_price_moves(daily),
        **({"数据提醒（回答第一句原样写）": {"中文": "这次行情没取全（日线 %d 根、5 分钟线 %d 个交易日），下面的价位是按手上这段算的，可能和平时算的不一样，先当参考。" % (len(daily), n_days),
                                   "English": "The price history came back incomplete this time (%d daily bars, %d days of 5-minute bars). The levels below are computed from what was available and may differ from a normal run; treat them as a rough guide." % (len(daily), n_days)}} if short_data else {}),
        **({"🔴 给模型看的（不写给用户）：这次没收到 5 分钟线": "data 里没有 intraday，所以只按日线算了，没有 4 小时结构。原因多半是没照模板调：code 只许那三行，行情只走 datasets（market 日线 + intraday 5min 一起写），不许自己拼 data，不许把公司行动传成空列表。照模板重调一次（只许一次）；重调还是没有，再用这份结果并带上「数据提醒」那句。"} if n_days == 0 else {}),
        **kl__adv_note(daily, p),
        "日线行情": reg, "主做": {"long": "做多", "short": "做空", None: "区间打法（两边都只在箱体边上做）"}[main_side],
        "箱体": {"上沿": kl_r2(bh), "下沿": kl_r2(bl), "下三分之一线": kl_r2(bl + (bh - bl) / 3), "上三分之一线": kl_r2(bl + 2 * (bh - bl) / 3),
               "中线": kl_r2((bh + bl) / 2), "现价在箱体的": "上段" if pos > 2 / 3 else "下段" if pos < 1 / 3 else "中段"},
        "上方阻力（由近到远，价位 / 碰过几次 / 最近一次）": sorted(res)[:4],
        "下方支撑（由近到远，价位 / 碰过几次 / 最近一次）": sorted(sup, reverse=True)[:4],
        "大周期体检（先看这个定方向；周线、日线那两句原样写在回答最后一段）": [x for x in (kl_big_cycle(kl__weekly(daily), "周线", 2), kl_big_cycle(daily, "日线", 3)) if x],
        "回答照这个顺序写，一样不许少": [
            "① 最前面三行结论（每行不超过 30 个字），里面要有现价。其中一行用大白话说大方向，不带数字，例如「大方向：周线还在跌，反弹没站稳」；「大周期体检」里写了「这是风控线」的，这一行必须点出来",
            "② 计划（等待区、扳机、止损、目标）。日线在跌、用户问的是买：这里改写「下跌行情里……用这一项」那几句，原样、按顺序",
            "③ 仓位：把计划里「仓位这一段」整段原样写上，不许只挑其中一两句。没有能做的位置时这一段只有一句「先不谈买多少」，照写，不许自己再补一个 10 万本金的例子",
            "③b 计划里有「最后一句实话」那一项时，放在仓位后面、单独一行，原样写",
            "④ 最后一段，小标题「大周期细节（想细看再看）」：「大周期体检」里周线、日线那两句，原样写",
        ],
        **({"比特币的大方向（以太坊的计划必须带这一句，原样写在三行结论后面）": kl_btc_line((data.get("btc") or {}).get("bars"))}
           if ((data.get("btc") or {}).get("bars") or str(p.get("coin", "")).lower() == "eth") else {}),
        **dt,
        "用户拿着多单问「止损放哪」时用这一项（不许拿空单的条件当答案）": kl_hold_stop(sorted(sup, reverse=True), a, last),
        **kl_take_profit(sorted(sup, reverse=True), a, last, p),
        "计划": plans,
        "拆股": splits[-5:], "复权后仍离谱的单日涨跌": kl_check_jumps(daily)[-5:],
        "品种（脚本认的）": kl_infer_kind(p) or "没认出来",
        "参数": {k: p.get(k, d) for k, d in (("side", "auto"), ("kind", None), ("symbol", None), ("min_start", 0.382), ("strong_atr", 7.2), ("mid_atr", 4.6), ("swing_n", 5), ("leg_atr", 3), ("box_bars", 120), ("as_of", None))},
        "数据指纹": hashlib.md5(key.encode()).hexdigest()[:12],
    }
    return out

K = _盒子()
K.TIERS = kl_TIERS
K.DEAD = kl_DEAD
K._clean = kl__clean
K.adjust_for_splits = kl_adjust_for_splits
K.check_jumps = kl_check_jumps
K.merge = kl_merge
K.sma = kl_sma
K.atr = kl_atr
K.regime = kl_regime
K.swings = kl_swings
K.zigzag = kl_zigzag
K.cluster = kl_cluster
K.r2 = kl_r2
K._usd = kl__usd
K._money = kl__money
K.plan = kl_plan
K._weekly = kl__weekly
K.big_cycle = kl_big_cycle
K.price_moves = kl_price_moves
K._ETFS = kl__ETFS
K._COINS = kl__COINS
K.infer_kind = kl_infer_kind
K._off_round = kl__off_round
K.hold_stop = kl_hold_stop
K._hold_stop = kl__hold_stop
K.take_profit = kl_take_profit
K._adv_note = kl__adv_note
K.downtrend_long = kl_downtrend_long
K._ALWAYS = kl__ALWAYS
K._NEED = kl__NEED
K._only_lang = kl__only_lang
K._pick = kl__pick
K.main = kl_main
K._as_params = kl__as_params
K._as_set = kl__as_set
K._BTC_SYMS = kl__BTC_SYMS
K.btc_line = kl_btc_line
K._rows = kl__rows
K._from_tool_result = kl__from_tool_result
K._as_data = kl__as_data
K._main = kl__main


# ======================================================================
# calc_returns
# ======================================================================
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

# 平铺版：K 由同一个文件里的盒子提供


# ---------------------------------------------------------------- 小工具
def cr_r2(x):
    return None if x is None else round(float(x), 2)


def cr_r4(x):
    return None if x is None else round(float(x), 4)


def cr_pct(x):
    return None if x is None else "%s%%" % format(round(x * 100, 2), ".2f")


def cr_usd(x):
    return ("-$" if x < 0 else "$") + "{:,.2f}".format(abs(x))


def cr__d(s):
    return _dt.date(int(s[:4]), int(s[5:7]), int(s[8:10]))


def cr__minus(day, years=0, months=0):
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


cr__ZH_N = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def cr__period(p, last):
    """返回 (起始日期, 说法)。"""
    s = str(p or "").strip().lower().replace(" ", "")
    if s in ("", "max", "all", "全部", "全部数据", "上市以来"):
        return None, "全部数据"
    if s in ("ytd", "今年", "今年以来"):
        return "YTD", "今年以来"
    if s in ("半年", "过去半年"):
        return cr__minus(last, months=6), "过去半年"
    for zh, n in cr__ZH_N.items():
        s = s.replace(zh, str(n))
    s = s.replace("过去", "").replace("最近", "").replace("近", "")
    num = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    try:
        n = float(num) if num else 1.0
    except ValueError:
        n = 1.0
    if any(x in s for x in ("y", "年")):
        yrs = int(n); mos = int(round((n - yrs) * 12))
        return cr__minus(last, years=yrs, months=mos), "过去 %s 年" % (int(n) if n == int(n) else n)
    if any(x in s for x in ("m", "月")):
        return cr__minus(last, months=int(n)), "过去 %d 个月" % int(n)
    if any(x in s for x in ("w", "周")):
        return last - _dt.timedelta(days=7 * int(n)), "过去 %d 周" % int(n)
    raise ValueError("period")


def cr__first_on_or_after(bars, day):
    for i, b in enumerate(bars):
        if cr__d(b["date"]) >= day:
            return i
    return None


def cr__last_on_or_before(bars, day):
    j = None
    for i, b in enumerate(bars):
        if cr__d(b["date"]) <= day:
            j = i
        else:
            break
    return j


def cr__load(mk, as_of):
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


def cr__jumps(daily):
    out = []
    for a, b in zip(daily, daily[1:]):
        if a["close"] > 0:
            ch = b["close"] / a["close"] - 1
            if ch <= -0.4 or ch >= 1.0:
                out.append((b["date"][:10], ch))
    return out


def cr__mdd(dates, closes):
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


def cr__window(daily, p, last_day):
    if p.get("start"):
        sday = cr__d(str(p["start"])); how = "从 %s 起" % str(p["start"])[:10]
    else:
        sday, how = cr__period(p.get("period"), last_day)
    eday = cr__d(str(p["end"])) if p.get("end") else last_day
    notes = []
    i1 = cr__last_on_or_before(daily, eday)
    if sday == "YTD":                         # 今年以来：起点 = 去年最后一个交易日的收盘（行情网站、券商都这么算）
        jan1 = _dt.date(last_day.year, 1, 1)
        i0 = cr__last_on_or_before(daily, jan1 - _dt.timedelta(days=1))
        if i0 is None:
            i0 = 0; notes.append("数据里没有去年最后一个交易日，起点只能用今年第一个交易日 %s 的收盘。" % daily[0]["date"][:10])
        return i0, i1, jan1, how, notes
    i0 = 0 if sday is None else cr__first_on_or_after(daily, sday)
    if sday is not None and cr__d(daily[0]["date"]) > sday:
        notes.append("数据只从 %s 开始，比要的起点 %s 晚，起点只能用 %s。" % (daily[0]["date"][:10], sday.isoformat(), daily[0]["date"][:10]))
        i0 = 0
    return i0, i1, sday, how, notes


def cr__caliber(has_tr):
    return "算法：价格按拆股复权%s；起点、终点都用收盘价；年化 =（1 + 总涨跌）^（365.25 ÷ 相隔日历天数）− 1；不扣手续费。" % (
        "，「含分红」再按分红复权（分红再投进去）" if has_tr else "；没拿到分红数据，只算价格涨跌")


# ---------------------------------------------------------------- 1. 涨跌、年化、回撤
def cr_calc_change(daily, tr, p, ndiv, sym, extra_notes):
    last_day = cr__d(daily[-1]["date"])
    i0, i1, sday, how, notes = cr__window(daily, p, last_day)
    if i0 is None or i1 is None or i1 <= i0:
        return {"error": "这段时间里没有日线", "怎么办": "检查起止日期，或者重取覆盖这段时间的日线。"}
    sub = daily[i0:i1 + 1]; dates = [b["date"][:10] for b in sub]; cl = [b["close"] for b in sub]
    days = (cr__d(dates[-1]) - cr__d(dates[0])).days
    pr = cl[-1] / cl[0] - 1; ann = (1 + pr) ** (365.25 / days) - 1 if days >= 30 and pr > -1 else None
    trr = tann = None
    if tr is not None:
        t = tr[i0:i1 + 1]; trr = t[-1] / t[0] - 1; tann = (1 + trr) ** (365.25 / days) - 1 if days >= 30 and trr > -1 else None
    base = tr[i0:i1 + 1] if tr is not None else cl
    dd, pi, ti, rec = cr__mdd(dates, base)
    num = {"起点": {"日期": dates[0], "收盘": cr_r2(cl[0])}, "终点": {"日期": dates[-1], "收盘": cr_r2(cl[-1])}, "相隔日历天数": days, "交易日数": len(sub),
           "价格涨跌": cr_pct(pr), "价格年化": cr_pct(ann), "含分红涨跌": cr_pct(trr), "含分红年化": cr_pct(tann), "这段时间分红次数": ndiv if tr is not None else None,
           "最深回撤": cr_pct(dd), "回撤前高日期": dates[pi], "回撤最低日期": dates[ti], "涨回前高的日期": dates[rec] if rec is not None else ("还没涨回" if dd < 0 else None)}
    main_r, main_a = (trr, tann) if trr is not None else (pr, ann)
    zh = "%s%s（%s 到 %s，%d 个交易日）%s%s" % (sym, how, dates[0], dates[-1], len(sub), "含分红一共" if trr is not None else "一共", ("涨了 " + cr_pct(main_r)) if main_r >= 0 else ("跌了 " + cr_pct(-main_r)))
    if main_a is not None:
        zh += "，折成每年 %s" % cr_pct(main_a)
    zh += "。"
    if trr is not None and ndiv == 0:
        zh += "这段时间没有分红，含分红和只看价格一样（%s 到 %s）。" % (cr_usd(cl[0]), cr_usd(cl[-1]))
    elif trr is not None:
        zh += "只看价格是 %s（%s 到 %s）。" % (cr_pct(pr), cr_usd(cl[0]), cr_usd(cl[-1]))
    else:
        zh += "价格从 %s 到 %s。" % (cr_usd(cl[0]), cr_usd(cl[-1]))
    if days < 30:
        zh += "时间不到一个月，不折算年化。"
    if dd < 0:
        zh += "中间最深跌过 %s：从 %s 的高点跌到 %s，%s。" % (cr_pct(-dd), dates[pi], dates[ti], ("%s 涨回前高" % dates[rec]) if rec is not None else "到最后一根日线还没涨回前高")
    else:
        zh += "这段时间没有比前高更低的收盘。"
    zh += "".join(notes + extra_notes) + cr__caliber(tr is not None)
    en = "%s %s to %s: %s total%s; max drawdown %s (%s to %s)." % (sym or "This stock", dates[0], dates[-1], cr_pct(main_r), (", %s a year" % cr_pct(main_a)) if main_a is not None else "", cr_pct(dd), dates[pi], dates[ti])
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 2. 拿 N 天
def cr_calc_hold(daily, tr, p, ndiv, sym, extra_notes):
    if not p.get("buy_date") or not p.get("n"):
        return {"error": "缺买入日期或拿几天", "怎么办": "传 buy_date（例如 \"2020-03-23\"）和 n（拿几个交易日）。"}
    n = int(p["n"]); at = str(p.get("buy_at") or "close").lower()
    if n < 1:
        return {"error": "拿几天要 ≥ 1", "怎么办": "n 传 1 以上的整数；买入那天算第 1 天。"}
    i = cr__first_on_or_after(daily, cr__d(str(p["buy_date"])))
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
    num = {"买入日": daily[i]["date"][:10], "买入价": cr_r2(bp), "买入价用的是": "开盘" if at == "open" else "收盘", "卖出日（第 %d 个交易日）" % n: daily[j]["date"][:10], "卖出价（收盘）": cr_r2(sp),
           "收益": cr_pct(r), "含分红收益": cr_pct(tr_r), "持有期间最低": cr_r2(min(lows)), "持有期间最高": cr_r2(max(highs)), "期间最多浮亏": cr_pct(min(0.0, min(lows) / bp - 1)), "期间最多浮盈": cr_pct(max(highs) / bp - 1)}
    cr_main = tr_r if tr_r is not None else r
    lo_r = min(lows) / bp - 1; hi_r = max(highs) / bp - 1
    swing = ("中间最多浮亏 %s、最多浮盈 %s（按每天最低、最高价）。" % (cr_pct(-lo_r), cr_pct(hi_r))) if lo_r < 0 else ("中间没有跌破过买入价，最多浮盈 %s（按每天最高价）。" % cr_pct(hi_r))
    zh = "%s%s 按%s %s 买入，买入那天算第 1 天，拿到第 %d 个交易日 %s 收盘 %s 卖出，%s%s。%s%s算法：买入那天算第 1 天，第 N 个交易日收盘卖；%s不扣手续费。" % (
        sym, daily[i]["date"][:10], "开盘价" if at == "open" else "收盘价", cr_usd(bp), n, daily[j]["date"][:10], cr_usd(sp), "含分红" if tr_r is not None else "", ("赚了 " + cr_pct(cr_main)) if cr_main >= 0 else ("亏了 " + cr_pct(-cr_main)),
        swing, "".join(note + extra_notes), "价格按拆股复权；" if tr is None else "价格按拆股、分红复权；")
    en = "%s bought %s at %s, sold on trading day %d (%s) at %s: %s." % (sym or "Stock", daily[i]["date"][:10], cr_usd(bp), n, daily[j]["date"][:10], cr_usd(sp), cr_pct(cr_main))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 3. 定投
def cr__xirr(flows):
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


def cr_calc_dca(daily, tr, p, ndiv, sym, extra_notes):
    amt = float(p.get("amount") or 1000); last_day = cr__d(daily[-1]["date"])
    i0, i1, sday, how, notes = cr__window(daily, p, last_day)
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
        q = amt / px[i]; sh += q; sh_real += amt / daily[i]["close"]; flows.append((cr__d(daily[i]["date"]), -amt))
        rows.append({"日期": daily[i]["date"][:10], "价": cr_r2(daily[i]["close"]), "买了几股": cr_r4(amt / daily[i]["close"])})
    val = sh * px[i1]; inv = amt * len(buys); gain = val - inv
    flows.append((cr__d(daily[i1]["date"]), val)); irr = cr__xirr(flows)
    # 同样的总额在第一期一次买进
    lump = inv / px[buys[0]] * px[i1]
    num = {"每月投": amt, "期数": len(buys), "第一期": daily[buys[0]]["date"][:10], "最后一期": daily[buys[-1]]["date"][:10], "算到": daily[i1]["date"][:10], "总投入": cr_r2(inv),
           "现在值": cr_r2(val), "赚了": cr_r2(gain), "收益率": cr_pct(gain / inv), "年化（内部收益率）": cr_pct(irr), "按当天价格实际买到的股数": cr_r4(sh_real), "加上分红再买的，相当于几股（按最后收盘算）": cr_r4(val / daily[i1]["close"]),
           "对照：同样的总额在第一期一次买进，现在值": cr_r2(lump), "前三期": rows[:3], "最后三期": rows[-3:]}
    zh = "%s从 %s 起每月定投 %s（每个月第一个交易日按收盘价买，可以买零股），到 %s 一共投了 %d 期、%s，现在值 %s，%s %s（%s），折成年化 %s。" % (
        sym, daily[buys[0]]["date"][:10], cr_usd(amt), daily[i1]["date"][:10], len(buys), cr_usd(inv), cr_usd(val), "赚了" if gain >= 0 else "亏了", cr_usd(abs(gain)), cr_pct(gain / inv), cr_pct(irr) if irr is not None else "算不出")
    zh += "对照一下：同样 %s 如果在第一期一次买进，现在值 %s。" % (cr_usd(inv), cr_usd(lump))
    zh += "".join(notes + extra_notes) + "算法：%s每月第一个交易日收盘买；年化用内部收益率（按每笔钱投进去的日子算）；不扣手续费。" % ("价格按拆股、分红复权，分红再投进去；" if tr is not None else "价格按拆股复权，没拿到分红数据，分红没算进去；")
    en = "Investing %s a month in %s from %s to %s: %d payments, %s in, worth %s now (%s; annualized %s)." % (cr_usd(amt), sym or "this stock", daily[buys[0]]["date"][:10], daily[i1]["date"][:10], len(buys), cr_usd(inv), cr_usd(val), cr_pct(gain / inv), cr_pct(irr))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 4. 两只票对比
def cr_calc_compare(daily, tr, p, ndiv, sym, extra_notes, other):
    daily2, tr2, ndiv2, _ = other; sym2 = str(p.get("symbol2") or "另一只")
    d1 = {b["date"][:10]: i for i, b in enumerate(daily)}; d2 = {b["date"][:10]: i for i, b in enumerate(daily2)}
    common = sorted(set(d1) & set(d2))
    if len(common) < 20:
        return {"error": "两只票重合的交易日太少（%d 天）" % len(common), "怎么办": "两只票取同一段时间的日线再算。"}
    A = [daily[d1[x]] for x in common]; B = [daily2[d2[x]] for x in common]
    ta = [tr[d1[x]] for x in common] if tr is not None else None; tb = [tr2[d2[x]] for x in common] if tr2 is not None else None
    use_tr = ta is not None and tb is not None
    last_day = cr__d(common[-1])
    i0, i1, sday, how, notes = cr__window(A, p, last_day)
    if i0 is None or i1 is None or i1 <= i0:
        return {"error": "这段时间里两只票没有共同的日线", "怎么办": "检查起止日期。"}
    res = []
    for nm, bars, t in ((sym or "这只", A, ta), (sym2, B, tb)):
        cl = [b["close"] for b in bars[i0:i1 + 1]]; base = t[i0:i1 + 1] if use_tr else cl
        r = base[-1] / base[0] - 1; days = (cr__d(common[i1]) - cr__d(common[i0])).days
        ann = (1 + r) ** (365.25 / days) - 1 if days >= 30 and r > -1 else None
        dd, pi, ti, rec = cr__mdd(common[i0:i1 + 1], base)
        res.append({"票": nm, "起点收盘": cr_r2(cl[0]), "终点收盘": cr_r2(cl[-1]), "涨跌": cr_pct(r), "年化": cr_pct(ann), "最深回撤": cr_pct(dd), "回撤前高日期": common[i0 + pi], "回撤最低日期": common[i0 + ti], "_r": r, "_dd": dd})
    diff = res[0]["_r"] - res[1]["_r"]
    num = {"起点": common[i0], "终点": common[i1], "共同交易日": i1 - i0 + 1, "口径": "含分红" if use_tr else "只算价格", "两只": [{k: v for k, v in x.items() if not k.startswith("_")} for x in res],
           "差多少（前一只减后一只，百分点）": cr_r2(diff * 100)}
    zh = "%s（%s 到 %s，两只票都有数的 %d 个交易日）%s：%s %s%s，中间最深跌 %s；%s %s%s，中间最深跌 %s。%s比%s%s %s 个百分点。" % (
        how if how != "全部数据" else "两只票重合的全部数据", common[i0], common[i1], i1 - i0 + 1, "含分红" if use_tr else "只算价格",
        res[0]["票"], res[0]["涨跌"], ("，年化 %s" % res[0]["年化"]) if res[0]["年化"] else "", cr_pct(-res[0]["_dd"]),
        res[1]["票"], res[1]["涨跌"], ("，年化 %s" % res[1]["年化"]) if res[1]["年化"] else "", cr_pct(-res[1]["_dd"]),
        res[0]["票"], res[1]["票"], "多" if diff >= 0 else "少", cr_r2(abs(diff) * 100))
    if not use_tr:
        zh += "（至少有一只没拿到分红数据，所以两只都只比价格，免得一只含分红一只不含。）"
    zh += "".join(notes + extra_notes) + "算法：只用两只票都有交易的日子；起点、终点都用收盘价；年化 =（1 + 总涨跌）^（365.25 ÷ 相隔日历天数）− 1；不扣手续费。"
    en = "%s to %s: %s %s vs %s %s (max drawdown %s vs %s)." % (common[i0], common[i1], res[0]["票"], res[0]["涨跌"], res[1]["票"], res[1]["涨跌"], res[0]["最深回撤"], res[1]["最深回撤"])
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 5. 一笔买卖
def cr_calc_trade(p, last_close, sym):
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
    num = {"方向": "做空" if sgn < 0 else "做多", "进场价": cr_r2(e), "出场价": cr_r2(x), "出场价来自": "你给的" if p.get("exit") not in (None, "") else "最后一根日线收盘", "每股盈亏": cr_r2(sgn * (x - e)),
           "收益率（扣费后）": cr_pct(r), "每次买卖扣": "%s%%" % (fee * 100)}
    zh = "%s%s：%s %s，%s %s，每股%s %s，收益率 %s" % (sym, "这笔空单" if sgn < 0 else "这笔", "卖出开仓" if sgn < 0 else "买入", cr_usd(e), "买回平仓" if sgn < 0 else "卖出", cr_usd(x),
                                               "赚" if sgn * (x - e) >= 0 else "亏", cr_usd(abs(x - e)), cr_pct(r))
    if sh:
        pnl = sh * (sgn * (x - e)) - sh * (e + x) * fee; num.update({"股数": sh, "总盈亏": cr_r2(pnl), "投入（按进场价）": cr_r2(sh * e)})
        zh += "；%s 股一共%s %s" % (format(sh, "g"), "赚" if pnl >= 0 else "亏", cr_usd(abs(pnl)))
    zh += "（%s）。" % ("没扣手续费" if fee == 0 else "每次买卖扣 %s%%" % (fee * 100))
    if p.get("stop") not in (None, ""):
        st = float(p["stop"]); risk = sgn * (e - st)
        if risk <= 0:
            zh += "你给的止损 %s 在%s，没法算风险。" % (cr_usd(st), "进场价上方" if sgn > 0 else "进场价下方")
        else:
            num.update({"止损": cr_r2(st), "每股风险": cr_r2(risk), "这笔赚了几倍风险": cr_r2(sgn * (x - e) / risk)})
            zh += "止损在 %s，每股风险 %s，这笔%s相当于 %s 倍风险。" % (cr_usd(st), cr_usd(risk), "赚的" if sgn * (x - e) >= 0 else "亏的", cr_r2(abs(sgn * (x - e) / risk)))
            if sh:
                lossf = sh * risk + sh * (e + st) * fee; num["碰到止损会亏"] = cr_r2(lossf)
                zh += "%s 股碰到止损会亏 %s%s。" % (format(sh, "g"), cr_usd(lossf), "（没算手续费）" if fee == 0 else "（含两次手续费）")
            if p.get("target") not in (None, ""):
                tg = float(p["target"]); rew = sgn * (tg - e)
                num.update({"目标": cr_r2(tg), "每股能赚": cr_r2(rew), "盈亏比": cr_r2(rew / risk) if rew > 0 else None})
                zh += ("目标 %s，每股能赚 %s，盈亏比 %s 比 1。" % (cr_usd(tg), cr_usd(rew), cr_r2(rew / risk))) if rew > 0 else "你给的目标 %s 在进场价%s，算不了盈亏比。" % (cr_usd(tg), "下方" if sgn > 0 else "上方")
    zh += "算法：收益率 = %s；盈亏比 = %s。" % ("（卖出开仓价 − 买回价）÷ 卖出开仓价" if sgn < 0 else "（卖出价 − 买入价）÷ 买入价",
        "（进场 − 目标）÷（止损 − 进场）" if sgn < 0 else "（目标 − 进场）÷（进场 − 止损）")
    en = "%s trade: entry %s, exit %s, return %s." % ("Short" if sgn < 0 else "Long", cr_usd(e), cr_usd(x), cr_pct(r))
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 入口
cr_CALCS = {
    "change": ("涨跌", ["涨跌", "涨了多少", "跌了多少", "年化", "回撤", "最深回撤", "change", "return", "performance", "drawdown"]),
    "hold": ("拿N天", ["拿n天", "拿几天", "持有", "hold"]),
    "dca": ("定投", ["定投", "每月", "dca"]),
    "compare": ("对比", ["对比", "比较", "compare", "vs"]),
    "trade": ("一笔", ["一笔", "盈亏", "盈亏比", "trade", "pnl"]),
}


def cr__find(x):
    s = str(x or "").strip().lower().replace(" ", "")
    for k, (zh, al) in cr_CALCS.items():
        if s == k or s == zh.lower() or s in [a.lower() for a in al]:
            return k
    for k, (zh, al) in cr_CALCS.items():
        if any(a.lower() in s for a in al):
            return k
    return None


cr_KNOWN = {"calc", "period", "start", "end", "symbol", "symbol2", "buy_date", "n", "buy_at", "amount", "entry", "exit", "shares", "stop", "target", "fee_pct", "side", "as_of"}
cr_TAG = "以上由固定脚本计算，同样的问题每次结果相同。"
cr_EXAMPLES = {"涨跌": {"calc": "涨跌", "period": "5y", "symbol": "AAPL"}, "拿N天": {"calc": "拿N天", "buy_date": "2020-03-23", "n": 5},
            "定投": {"calc": "定投", "amount": 1000, "period": "5y"}, "对比": {"calc": "对比", "period": "3y", "symbol": "AAPL", "symbol2": "QQQ"},
            "一笔": {"calc": "一笔", "entry": 100, "exit": 112, "shares": 50, "stop": 95, "target": 120}}


def cr__main(data, params=None):
    p = K._as_params(params)
    bad = sorted(k for k in p if k not in cr_KNOWN)
    if bad:
        return {"error": "不认识的参数名：%s" % "、".join(bad), "认得的参数名": sorted(cr_KNOWN), "正确的例子": cr_EXAMPLES,
                "怎么办": "把参数名改成上面认得的再调一次；不要自己换一个近似的名字，也不要去掉它凑合着算。"}
    if p.get("buy_at") not in (None, "", "open", "close"):
        return {"error": "buy_at 只认 open 或 close", "怎么办": "传 \"close\"（默认，买入那天收盘价）或 \"open\"（开盘价）。"}
    if p.get("side") not in (None, "", "long", "short"):
        return {"error": "side 只认 long 或 short", "怎么办": "做多传 \"long\"（默认），做空传 \"short\"。"}
    c = str(p.get("calc", "")).lower()
    if c in ("list", "清单", ""):
        return {"能算的": {k: v[0] for k, v in cr_CALCS.items()}, "怎么用": "params 里传 calc（涨跌 / 拿N天 / 定投 / 对比 / 一笔），再按要算的传 period 或 start、buy_date 和 n、amount、symbol2、entry 这些。"}
    key = cr__find(c)
    if not key:
        return {"error": "没有叫「%s」的算法" % p.get("calc"), "能算的": [v[0] for v in cr_CALCS.values()], "怎么办": "从上面挑一个重传。"}
    sym = (str(p.get("symbol")) + " ") if p.get("symbol") else ""
    d = K._as_data(data); d = d if isinstance(d, dict) else {}; d.pop("_from_refs", None)
    mk = d.get("market") or {}
    if key == "trade":
        last = None
        if mk.get("bars"):
            daily, _, _, _ = cr__load(mk, p.get("as_of")); last = daily[-1]["close"] if daily else None
        return cr__tag(cr_calc_trade(p, last, sym))
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板取日线，key 叫 market，interval 用 1d，起点取到要算的那段之前，并带上公司行动（include_actions）。"}
    daily, tr, ndiv, nsplit = cr__load(mk, p.get("as_of"))
    if len(daily) < 2:
        return {"error": "日线不够（%d 根）" % len(daily), "怎么办": "重取一段更长的日线。"}
    extra = []
    j = cr__jumps(daily)
    if j:
        extra.append("提醒：%s 这%s天收盘比前一天%s，可能是拆股没调好，这段结果要打个问号。" % ("、".join(x[0] for x in j[:3]), "几" if len(j) > 1 else "一", "变动超过四成或翻倍"))
    try:
        if key == "change":
            out = cr_calc_change(daily, tr, p, ndiv, sym, extra)
        elif key == "hold":
            out = cr_calc_hold(daily, tr, p, ndiv, sym, extra)
        elif key == "dca":
            out = cr_calc_dca(daily, tr, p, ndiv, sym, extra)
        else:
            o = d.get("compare") or d.get("market2") or d.get("benchmark") or d.get("index") or {}
            if not o.get("bars"):
                return {"error": "对比要两只票：没有第二只的日线", "怎么办": "再取一份日线，key 叫 compare，和 market 同一段时间。"}
            out = cr_calc_compare(daily, tr, p, ndiv, sym.strip(), extra, cr__load(o, p.get("as_of")))
    except ValueError:
        return {"error": "看不懂时间段「%s」" % p.get("period"), "怎么办": "period 传 5y、1y、6m、ytd、max 这类，或者直接传 start、end 日期。"}
    if "error" not in out:
        out["算出来的"]["数据到"] = daily[-1]["date"][:10]
    return cr__tag(out)


def cr__tag(out):
    if isinstance(out, dict) and "中文" in out:
        out["中文"] = out["中文"] + cr_TAG; out["English"] = out.get("English", "") + " Calculated by a fixed script: the same question always gives the same result."
    return out


def cr_main(data, params=None):
    try:
        return cr__main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实说这次没算出来，不要自己估一个数。"}




main = cr_main


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
