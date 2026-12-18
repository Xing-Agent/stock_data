# -*- coding: utf-8 -*-
"""回测成品（平铺版）= 回测底座 backtest_core + 进场规则 backtest_rules + key_levels。

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（key_levels → kl_、backtest_rules → rules_、backtest_core → core_），免得互相盖掉。
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py 673250369a90；probe/算法脚本_1214/backtest_rules.py d24a7167f006；probe/算法脚本_1214/backtest_core.py 87e665fba82b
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
# backtest_rules（跑批-5）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1073》跑批-5：进场规则的现成样式 + 策略库里几条的进场。

只管「哪些天是信号」，不管怎么买卖算账（那是 backtest_core.py 的事）。
每条规则只吃日线 bars（[{date, open, high, low, close, volume}, ...]，旧的在前）和几个数，
吐出和 bars 一样长的 True / False：True = 这一天收盘后信号成立（第二天开盘买由底座处理）。

三种用法：
  1. 给底座：signals(bars, "down_streak", n=3) → [False, ..., True, ...]
     （backtest_core._get_signals 会按这个名字来找）
  2. 给卡：main(data, {"rule": "down_streak", "rule_args": {"n": 3}}) → 列出信号日期和一段「中文」。
     接口照 tool_calc.py：data 里是平台取到的日线，用 key_levels.py 的 K._as_data / K._as_params / K.adjust_for_splits。
  3. 策略库那几条还带「原著怎么卖」：strategy_exit(name) → 能交给底座的出场参数 + 底座做不了、要照实说的那部分。

写死的口径（每次都在「中文」里交代）：
  · 只用当天收盘及以前的数，不偷看。信号是「事件」：条件从不成立变成成立的那一天才算一次，
    连着成立的后几天不再算（和我们回测引擎 engine/matrices.py 的 _event_only 一样）。
    例外写在各条里（比如「连跌 N 天」只在第 N 天算一次，连跌第 N+1 天不算）。
  · 均线 = 简单平均，含当天。RSI = 威尔德的算法（和 engine/signals.py 的 rsi 一样）。
  · 「今天」= 数据里最后一根 K 线。不用随机数、不用电脑时间，同样的输入永远同样的输出。
  · 策略库那几条的参数照 engine/configs/ 里那一版的 yaml，一个数都不另编；各条注明出自哪个文件。
"""
import os, sys, datetime as _dt

rules_HERE = os.path.dirname(os.path.abspath(__file__))
rules_ROOT = os.path.abspath(os.path.join(rules_HERE, "..", ".."))
rules__K = None


def rules__k():
    return K   # 平铺版：用同一个文件里的 K 盒子


# ================================================================ 小工具（全部纯 Python，结果和机器、版本无关）
def rules__f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def rules__col(bars, k):
    return [rules__f(b.get(k)) for b in bars]


def rules__sma(xs, n):
    out = [None] * len(xs); s = 0.0; bad = 0
    for i, x in enumerate(xs):
        if x is None: bad += 1
        else: s += x
        if i >= n:
            y = xs[i - n]
            if y is None: bad -= 1
            else: s -= y
        if i >= n - 1 and bad == 0:
            out[i] = s / n
    return out


def rules__rsi(c, n):
    """威尔德 RSI：涨跌幅用 1/n 的指数平均（adjust=False），前 n 根不出数。和 engine/signals.py 同一个写法。"""
    out = [None] * len(c); au = ad = None; k = 0
    for i in range(1, len(c)):
        if c[i] is None or c[i - 1] is None:
            au = ad = None; k = 0; continue
        d = c[i] - c[i - 1]; up = max(d, 0.0); dn = max(-d, 0.0); a = 1.0 / n
        if au is None:
            au, ad = up, dn
        else:
            au = au + a * (up - au); ad = ad + a * (dn - ad)
        k += 1
        if k >= n:
            out[i] = 100.0 if ad == 0 and au > 0 else (None if ad == 0 else 100.0 - 100.0 / (1.0 + au / ad))
    return out


def rules__event(state):
    out = []; prev = False
    for s in state:
        s = bool(s); out.append(s and not prev); prev = s
    return out


def rules__roll_max(xs, n, i):
    w = xs[i - n:i]
    return None if len(w) < n or any(x is None for x in w) else max(w)


def rules__roll_min(xs, n, i):
    w = xs[i - n:i]
    return None if len(w) < n or any(x is None for x in w) else min(w)


def rules__date(b):
    return str(b.get("date") or "")[:10]


# ================================================================ 一、通用样式（用户嘴里的说法）
def rules_down_streak(bars, n=3):
    """连跌 N 天：收盘比前一天低，连着第 N 天那天算一次（连跌第 N+1 天不再算，要先断了再重新数）。"""
    n = int(n); c = rules__col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(1, len(c)):
        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] < c[i - 1]) else 0
        out[i] = run == n
    return out


def rules_up_streak(bars, n=3):
    """连涨 N 天：收盘比前一天高，连着第 N 天那天算一次。"""
    n = int(n); c = rules__col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(1, len(c)):
        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] > c[i - 1]) else 0
        out[i] = run == n
    return out


def rules_big_drop(bars, pct=5):
    """单日跌超 X%：收盘比前一天收盘跌 X% 或更多，每次都算。"""
    p = float(pct) / 100; c = rules__col(bars, "close")
    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 <= -p for i in range(1, len(c))]


def rules_big_rise(bars, pct=5):
    """单日涨超 X%：收盘比前一天收盘涨 X% 或更多，每次都算。"""
    p = float(pct) / 100; c = rules__col(bars, "close")
    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 >= p for i in range(1, len(c))]


def rules_new_high(bars, n=20):
    """创 N 日新高：收盘高过之前 N 天（不含当天）的最高收盘。连着几天都新高只算第一天。"""
    n = int(n); c = rules__col(bars, "close"); st = [False] * len(c)
    for i in range(n, len(c)):
        m = rules__roll_max(c, n, i); st[i] = m is not None and c[i] is not None and c[i] > m
    return rules__event(st)


def rules_new_low(bars, n=20):
    """创 N 日新低：收盘低过之前 N 天（不含当天）的最低收盘。连着几天都新低只算第一天。"""
    n = int(n); c = rules__col(bars, "close"); st = [False] * len(c)
    for i in range(n, len(c)):
        m = rules__roll_min(c, n, i); st[i] = m is not None and c[i] is not None and c[i] < m
    return rules__event(st)


def rules_above_ma(bars, n=50):
    """站上 N 日均线：前一天收盘在均线下面（或贴着），今天收盘在均线上面。"""
    n = int(n); c = rules__col(bars, "close"); m = rules__sma(c, n)
    return rules__event([m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))])


def rules_below_ma(bars, n=50):
    """跌破 N 日均线：前一天收盘在均线上面（或贴着），今天收盘在均线下面。"""
    n = int(n); c = rules__col(bars, "close"); m = rules__sma(c, n)
    return rules__event([m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(len(c))])


def rules_ma_cross_up(bars, fast=50, slow=200):
    """短均线上穿长均线（金叉）：短的从不高于长的变成高于长的那一天。"""
    c = rules__col(bars, "close"); a = rules__sma(c, int(fast)); b = rules__sma(c, int(slow))
    return rules__event([a[i] is not None and b[i] is not None and a[i] > b[i] for i in range(len(c))])


def rules_ma_cross_down(bars, fast=50, slow=200):
    """短均线下穿长均线（死叉）：短的从不低于长的变成低于长的那一天。"""
    c = rules__col(bars, "close"); a = rules__sma(c, int(fast)); b = rules__sma(c, int(slow))
    return rules__event([a[i] is not None and b[i] is not None and a[i] < b[i] for i in range(len(c))])


def rules_pullback_ma(bars, n=20, tol_pct=1, above_days=5):
    """回踩 N 日均线收在线上：之前 above_days 天收盘都在均线上方；今天最低价碰到均线（或离均线不到 tol_pct%），收盘仍在均线上方。"""
    n = int(n); tol = float(tol_pct) / 100; k = int(above_days)
    c = rules__col(bars, "close"); lo = rules__col(bars, "low"); m = rules__sma(c, n); out = [False] * len(c)
    for i in range(max(n + k, 1), len(c)):
        if m[i] is None or c[i] is None or lo[i] is None: continue
        prior = all(m[j] is not None and c[j] is not None and c[j] > m[j] for j in range(i - k, i))
        out[i] = prior and lo[i] <= m[i] * (1 + tol) and c[i] > m[i]
    return out


def rules_rsi_below(bars, period=14, level=30):
    """RSI 低于某个数：RSI 从不低于变成低于的那一天。"""
    r = rules__rsi(rules__col(bars, "close"), int(period)); lv = float(level)
    return rules__event([x is not None and x < lv for x in r])


def rules_rsi_above(bars, period=14, level=70):
    """RSI 高于某个数：RSI 从不高于变成高于的那一天。"""
    r = rules__rsi(rules__col(bars, "close"), int(period)); lv = float(level)
    return rules__event([x is not None and x > lv for x in r])


def rules_far_below_ma(bars, n=20, pct=10):
    """收盘在 N 日均线下方 X% 以上：从不到变成到的那一天。"""
    n = int(n); p = float(pct) / 100; c = rules__col(bars, "close"); m = rules__sma(c, n)
    return rules__event([m[i] is not None and c[i] is not None and c[i] <= m[i] * (1 - p) for i in range(len(c))])


def rules_far_above_ma(bars, n=20, pct=10):
    """收盘在 N 日均线上方 X% 以上：从不到变成到的那一天。"""
    n = int(n); p = float(pct) / 100; c = rules__col(bars, "close"); m = rules__sma(c, n)
    return rules__event([m[i] is not None and c[i] is not None and c[i] >= m[i] * (1 + p) for i in range(len(c))])


def rules_volume_surge(bars, n=20, ratio=2):
    """放量：当天成交量是之前 N 天（不含当天）平均量的 ratio 倍或以上，每次都算。"""
    n = int(n); r = float(ratio); v = rules__col(bars, "volume"); out = [False] * len(v)
    for i in range(n, len(v)):
        w = v[i - n:i]
        if v[i] is None or any(x is None for x in w): continue
        a = sum(w) / n; out[i] = a > 0 and v[i] >= r * a
    return out


def rules_volume_dry(bars, n=20, ratio=0.5):
    """缩量：当天成交量只有之前 N 天平均量的 ratio 倍或更少，每次都算。"""
    n = int(n); r = float(ratio); v = rules__col(bars, "volume"); out = [False] * len(v)
    for i in range(n, len(v)):
        w = v[i - n:i]
        if v[i] is None or any(x is None for x in w): continue
        a = sum(w) / n; out[i] = a > 0 and v[i] <= r * a
    return out


def rules_gap_up(bars, pct=3):
    """跳空高开：开盘比前一天收盘高 X% 或以上，每次都算。"""
    p = float(pct) / 100; o = rules__col(bars, "open"); c = rules__col(bars, "close")
    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 >= p for i in range(1, len(o))]


def rules_gap_down(bars, pct=3):
    """跳空低开：开盘比前一天收盘低 X% 或以上，每次都算。"""
    p = float(pct) / 100; o = rules__col(bars, "open"); c = rules__col(bars, "close")
    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 <= -p for i in range(1, len(o))]


# ================================================================ 二、策略库里的几条（参数照 engine/configs/）
def rules_turtle_20(bars, lookback=20):
    """技-1 海龟系统一（engine/configs/技-1.yaml）：收盘高过之前 20 天（不含当天）的最高收盘，第一天算。"""
    return rules_new_high(bars, int(lookback))


def rules_turtle_55(bars, lookback=55):
    """技-1 海龟系统二（技-1.yaml 注明 runner 另跑 55 日）：收盘高过之前 55 天的最高收盘，第一天算。"""
    return rules_new_high(bars, int(lookback))


def rules__month_ends(bars):
    """日历月里最后一个交易日。数据最后一根不当月末（那个月可能还没走完）。"""
    d = [rules__date(b) for b in bars]
    return [i < len(d) - 1 and d[i][:7] != d[i + 1][:7] for i in range(len(d))]


def rules_faber_10m(bars, months=10):
    """技-2 法伯月线（engine/configs/技-2.yaml）：月末收盘高过最近 10 个月末收盘的平均（含本月），
    从「在线下」变成「在线上」的那个月末算一次。月中不判断。"""
    n = int(months); c = rules__col(bars, "close"); me = rules__month_ends(bars); out = [False] * len(c)
    mc = []; prev = None
    for i in range(len(c)):
        if not me[i] or c[i] is None: continue
        mc.append(c[i])
        if len(mc) >= n:
            st = c[i] > sum(mc[-n:]) / n
            out[i] = st and prev is False
            prev = st
        else:
            prev = None if prev is None else prev
    return out


def rules__weeks(bars):
    """按 ISO 周把日线并成周线：每周最后一个交易日代表这一周。数据最后一周如果最后一根不是周五，当作还没走完，不出信号。"""
    keys = []
    for b in bars:
        y, m, dd = map(int, rules__date(b).split("-")); iso = _dt.date(y, m, dd).isocalendar(); keys.append((iso[0], iso[1]))
    groups = []; cur = None
    for i, k in enumerate(keys):
        if k != cur:
            groups.append([i, i]); cur = k
        else:
            groups[-1][1] = i
    last_ok = True
    if groups:
        y, m, dd = map(int, rules__date(bars[-1]).split("-"))
        last_ok = _dt.date(y, m, dd).weekday() == 4
    return groups, last_ok


def rules_weinstein_stage2(bars, base_weeks=13, volume_multiple=2.0, volume_avg_weeks=4):
    """技-3 温斯坦第二阶段突破·原著周线版（engine/configs/技-3-原著.yaml）：
    这一周的周收盘高过之前 13 周的最高价，并且这一周的成交量是之前 4 周周均量的 2 倍以上；信号挂在这一周最后一个交易日。"""
    bw = int(base_weeks); vm = float(volume_multiple); va = int(volume_avg_weeks)
    groups, last_ok = rules__weeks(bars); out = [False] * len(bars)
    H = []; C = []; V = []
    for a, b in groups:
        hs = [rules__f(x["high"]) for x in bars[a:b + 1]]; vs = [rules__f(x.get("volume")) for x in bars[a:b + 1]]
        H.append(max(hs) if all(x is not None for x in hs) else None); C.append(rules__f(bars[b]["close"]))
        V.append(sum(vs) if all(x is not None for x in vs) else None)
    for w in range(max(bw, va), len(groups)):
        if w == len(groups) - 1 and not last_ok: continue
        ph = H[w - bw:w]; pv = V[w - va:w]
        if C[w] is None or V[w] is None or any(x is None for x in ph + pv): continue
        if C[w] > max(ph) and V[w] >= vm * (sum(pv) / va):
            out[groups[w][1]] = True
    return out


def rules_weinstein_xing(bars, bars_n=25, max_range_pct=0.20, ma_period=150, slope_lookback=20):
    """技-3 温斯坦·XING 版（engine/configs/技-3-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过这 25 天平均收盘的 20%），
    今天收盘突破那 25 天的最高价，而且 150 日均线比 20 天前不低。第一天算。"""
    n = int(bars_n); r = float(max_range_pct); c = rules__col(bars, "close"); h = rules__col(bars, "high"); l = rules__col(bars, "low")
    m = rules__sma(c, int(ma_period)); lb = int(slope_lookback); st = [False] * len(c)
    for i in range(n, len(c)):
        hi = rules__roll_max(h, n, i); lo = rules__roll_min(l, n, i); w = c[i - n:i]
        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue
        narrow = (hi - lo) / (sum(w) / n) <= r
        slope = i - lb >= 0 and m[i] is not None and m[i - lb] is not None and m[i] >= m[i - lb]
        st[i] = narrow and c[i] > hi and slope
    return rules__event(st)


def rules_oneil_cup(bars, cup_depth_min=0.15, cup_depth_max=0.33, handle_max_depth=0.12, cup_min_bars=35, cup_max_bars=325,
              handle_min_bars=5, handle_max_bars=25, pivot_offset_abs=0.1, vol_period=50, vol_multiple=1.5):
    """技-4 欧奈尔杯柄突破·原著版（engine/configs/技-4-原著.yaml，算法照 engine/pat6_ops.py 的 _cup_one）：
    在之前最多 325 天里找杯子：杯底 = 最低点；杯左沿 = 杯底之前的最高价；柄高 = 杯底之后的最高价。
    要求：杯深 15%~33%；从左沿到柄高至少 35 天；柄 5~25 天、柄里回撤不超过 12%；柄高在整个底部的上半截。
    今天收盘高过「柄高 + 0.1 美元」，并且当天成交量是前一天为止 50 天均量的 1.5 倍以上。第一天算。"""
    hi = rules__col(bars, "high"); lo = rules__col(bars, "low"); c = rules__col(bars, "close"); v = rules__col(bars, "volume"); n = len(c)
    cmin, cmax, hbmin, hbmax = int(cup_min_bars), int(cup_max_bars), int(handle_min_bars), int(handle_max_bars)
    vs = rules__sma(v, int(vol_period)); st = [False] * n
    for t in range(min(cmax + 2, n), n):
        w0 = t - cmax
        if c[t] is None or any(x is None for x in lo[w0:t]) or any(x is None for x in hi[w0:t]): continue
        seg = lo[w0:t]; ilo = w0 + seg.index(min(seg))
        if ilo - w0 < 2 or t - ilo < hbmin + 2: continue
        lh = hi[w0:ilo]; ilp = w0 + lh.index(max(lh)); lp = hi[ilp]
        rh = hi[ilo + 1:t]; iph = ilo + 1 + rh.index(max(rh)); ph = hi[iph]
        hl = (t - 1) - iph
        if not (hbmin <= hl <= hbmax) or iph - ilp < cmin: continue
        hlow = min(lo[iph:t])
        if ph <= 0 or (ph - hlow) / ph > float(handle_max_depth) or lp <= 0: continue
        depth = (lp - lo[ilo]) / lp
        if not (float(cup_depth_min) <= depth <= float(cup_depth_max)): continue
        if ph < 0.5 * (lp + lo[ilo]): continue
        vok = t >= 1 and vs[t - 1] is not None and v[t] is not None and v[t] >= float(vol_multiple) * vs[t - 1]
        st[t] = c[t] > ph + float(pivot_offset_abs) and vok
    return rules__event(st)


def rules_darvas_box(bars, confirm_days=3):
    """技-6 达瓦斯箱体·原著版（engine/configs/技-6-原著.yaml，算法照 engine/pat6_ops.py 的 _darvas_one）：
    箱顶 = 创出后连着 3 天没被突破的最高价；箱底 = 箱顶定了以后、连着 3 天没被跌破的最低价；
    箱子定了以后，收盘高过箱顶那天算一次（收盘跌破箱底就作废，重新找）。"""
    cd = int(confirm_days); h = rules__col(bars, "high"); l = rules__col(bars, "low"); c = rules__col(bars, "close"); n = len(c)
    out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = bot = None
    for i in range(n):
        if h[i] is None or l[i] is None or c[i] is None: continue
        if phase == "seek_top":
            if cand is None or h[i] > cand: cand, cnt = h[i], 0
            else:
                cnt += 1
                if cnt >= cd: top = cand; phase, cand, cnt = "seek_bottom", None, 0
        elif phase == "seek_bottom":
            if h[i] > top:
                phase, cand, cnt, top = "seek_top", h[i], 0, None; continue
            if cand is None or l[i] < cand: cand, cnt = l[i], 0
            else:
                cnt += 1
                if cnt >= cd: bot = cand; phase, cand, cnt = "in_box", None, 0
        if phase == "in_box":
            if c[i] > top: out[i] = True
            if c[i] > top or c[i] < bot:
                phase, cand, cnt, top, bot = "seek_top", h[i], 0, None, None
    return out


def rules_darvas_xing(bars, bars_n=25, max_range_pct=0.20):
    """技-6 达瓦斯·XING 版（engine/configs/技-6-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过平均收盘的 20%），今天收盘突破那 25 天的最高价。第一天算。"""
    n = int(bars_n); r = float(max_range_pct); c = rules__col(bars, "close"); h = rules__col(bars, "high"); l = rules__col(bars, "low"); st = [False] * len(c)
    for i in range(n, len(c)):
        hi = rules__roll_max(h, n, i); lo = rules__roll_min(l, n, i); w = c[i - n:i]
        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue
        st[i] = (hi - lo) / (sum(w) / n) <= r and c[i] > hi
    return rules__event(st)


def rules_turtle_soup(bars, lookback=20, min_bars_before=4):
    """技-10 海龟汤（engine/configs/技-10.yaml，算法照 engine/ops_a0.py turtle_soup_entry，要求收盘确认那一版）：
    第一天：最低价跌破之前 20 天的最低价（那个低点至少是 4 天前创的，取最近一次创出的那天），收盘又收回到那个低点上面；
    第二天：收盘高过第一天的最高价 → 第二天算信号（第三天开盘买）。"""
    lb = int(lookback); mb = int(min_bars_before); l = rules__col(bars, "low"); h = rules__col(bars, "high"); c = rules__col(bars, "close"); n = len(c)
    setup = [False] * n
    for t in range(lb, n):
        w = l[t - lb:t]
        if any(x is None for x in w) or l[t] is None or c[t] is None: continue
        sl = min(w); age = None
        for k in range(1, lb + 1):
            if l[t - k] == sl: age = k; break
        setup[t] = age >= mb and l[t] < sl and c[t] > sl
    return [False] + [setup[i - 1] and c[i] is not None and h[i - 1] is not None and c[i] > h[i - 1] for i in range(1, n)]


def rules_connors_rsi2(bars, period=2, threshold=5.0, ma=200):
    """技-12 康纳斯（engine/configs/技-12.yaml）：两日 RSI 跌到 5 以下（从不在下面变成在下面的那天），而且当天收盘在 200 日均线上方。"""
    c = rules__col(bars, "close"); r = rules__rsi(c, int(period)); m = rules__sma(c, int(ma))
    ev = rules__event([x is not None and x < float(threshold) for x in r])
    return [ev[i] and m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))]


def rules_td_setup9(bars, count=9, ref_lag=4):
    """技-13 TD 买入准备 9（engine/configs/技-13.yaml）：连着 9 天收盘都低于 4 天前的收盘，第 9 天那天算（第 10 天还在数也不再算）。"""
    k = int(count); lag = int(ref_lag); c = rules__col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(len(c)):
        ok = i >= lag and c[i] is not None and c[i - lag] is not None and c[i] < c[i - lag]
        run = run + 1 if ok else 0; out[i] = run == k
    return out


# ================================================================ 登记表：名字、中文名、别名、默认参数、策略原著怎么卖
rules_RULES = {
    # 代号: (函数, 中文名, 其他叫法, 默认参数, 一句话怎么算)
    "down_streak":   (rules_down_streak, "连跌 N 天", ["连跌", "连续下跌", "连阴"], {"n": 3}, "收盘比前一天低，连着第 {n} 天那天算一次"),
    "up_streak":     (rules_up_streak, "连涨 N 天", ["连涨", "连续上涨", "连阳"], {"n": 3}, "收盘比前一天高，连着第 {n} 天那天算一次"),
    "big_drop":      (rules_big_drop, "单日跌超 X%", ["大跌", "暴跌", "单日跌"], {"pct": 5}, "收盘比前一天跌 {pct}% 或更多，每次都算"),
    "big_rise":      (rules_big_rise, "单日涨超 X%", ["大涨", "暴涨", "单日涨"], {"pct": 5}, "收盘比前一天涨 {pct}% 或更多，每次都算"),
    "new_high":      (rules_new_high, "创 N 日新高", ["新高", "突破新高"], {"n": 20}, "收盘高过之前 {n} 天的最高收盘，连着新高只算第一天"),
    "new_low":       (rules_new_low, "创 N 日新低", ["新低"], {"n": 20}, "收盘低过之前 {n} 天的最低收盘，连着新低只算第一天"),
    "above_ma":      (rules_above_ma, "站上 N 日均线", ["站上均线", "上穿均线", "突破均线"], {"n": 50}, "前一天收盘不在 {n} 日均线上方，今天收盘在上方"),
    "below_ma":      (rules_below_ma, "跌破 N 日均线", ["跌破均线", "下穿均线"], {"n": 50}, "前一天收盘不在 {n} 日均线下方，今天收盘在下方"),
    "ma_cross_up":   (rules_ma_cross_up, "短均线上穿长均线", ["金叉", "均线金叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不高于变成高于 {slow} 日均线那天"),
    "ma_cross_down": (rules_ma_cross_down, "短均线下穿长均线", ["死叉", "均线死叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不低于变成低于 {slow} 日均线那天"),
    "pullback_ma":   (rules_pullback_ma, "回踩 N 日均线收在线上", ["回踩均线", "回调到均线", "回踩"], {"n": 20, "tol_pct": 1, "above_days": 5},
                      "之前 {above_days} 天收盘都在 {n} 日均线上方，今天最低价碰到均线（或离均线不到 {tol_pct}%），收盘仍在线上"),
    "rsi_below":     (rules_rsi_below, "RSI 低于某个数", ["RSI超卖", "超卖"], {"period": 14, "level": 30}, "{period} 日 RSI 从不低于 {level} 变成低于 {level} 那天"),
    "rsi_above":     (rules_rsi_above, "RSI 高于某个数", ["RSI超买", "超买"], {"period": 14, "level": 70}, "{period} 日 RSI 从不高于 {level} 变成高于 {level} 那天"),
    "far_below_ma":  (rules_far_below_ma, "离均线下方超过 X%", ["偏离均线", "乖离", "跌离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线下方 {pct}% 以上，从不到变成到那天"),
    "far_above_ma":  (rules_far_above_ma, "离均线上方超过 X%", ["涨离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线上方 {pct}% 以上，从不到变成到那天"),
    "volume_surge":  (rules_volume_surge, "放量到均量的几倍", ["放量", "爆量"], {"n": 20, "ratio": 2}, "成交量是之前 {n} 天均量的 {ratio} 倍或以上，每次都算"),
    "volume_dry":    (rules_volume_dry, "缩量到均量的几成", ["缩量", "地量"], {"n": 20, "ratio": 0.5}, "成交量只有之前 {n} 天均量的 {ratio} 倍或更少，每次都算"),
    "gap_up":        (rules_gap_up, "跳空高开超 X%", ["高开", "跳空高开"], {"pct": 3}, "开盘比前一天收盘高 {pct}% 或以上，每次都算"),
    "gap_down":      (rules_gap_down, "跳空低开超 X%", ["低开", "跳空低开"], {"pct": 3}, "开盘比前一天收盘低 {pct}% 或以上，每次都算"),
    # 策略库
    "turtle_20":        (rules_turtle_20, "技-1 海龟（20 日突破）", ["海龟", "海龟交易法", "唐奇安突破"], {"lookback": 20}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),
    "turtle_55":        (rules_turtle_55, "技-1 海龟系统二（55 日突破）", ["海龟55", "海龟系统二"], {"lookback": 55}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),
    "faber_10m":        (rules_faber_10m, "技-2 法伯月线", ["法伯", "十个月线", "月线择时"], {"months": 10}, "月末收盘从不在 {months} 个月均线上方变成在上方的那个月末"),
    "weinstein_stage2": (rules_weinstein_stage2, "技-3 温斯坦第二阶段突破（原著周线版）", ["温斯坦", "第二阶段", "阶段二"], {"base_weeks": 13, "volume_multiple": 2.0, "volume_avg_weeks": 4},
                         "周收盘高过之前 {base_weeks} 周的最高价，这周成交量是之前 {volume_avg_weeks} 周周均量的 {volume_multiple} 倍以上，挂在这周最后一个交易日"),
    "weinstein_xing":   (rules_weinstein_xing, "技-3 温斯坦（XING 版）", ["温斯坦XING版"], {"bars_n": 25, "max_range_pct": 0.20, "ma_period": 150, "slope_lookback": 20},
                         "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶，150 日均线比 20 天前不低"),
    "oneil_cup":        (rules_oneil_cup, "技-4 欧奈尔杯柄突破（原著版）", ["欧奈尔", "杯柄", "CANSLIM", "欧奈尔突破"], {}, "杯深 15%~33%、柄 5~25 天回撤不超过 12%，收盘过柄高加 0.1 美元，放量到 50 天均量 1.5 倍"),
    "darvas_box":       (rules_darvas_box, "技-6 达瓦斯箱体（原著版）", ["达瓦斯", "箱体", "箱体突破"], {"confirm_days": 3}, "箱顶、箱底各要连着 {confirm_days} 天没破才算定了，收盘过箱顶那天算"),
    "darvas_xing":      (rules_darvas_xing, "技-6 达瓦斯（XING 版）", ["达瓦斯XING版", "窄箱突破"], {"bars_n": 25, "max_range_pct": 0.20}, "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶"),
    "turtle_soup":      (rules_turtle_soup, "技-10 海龟汤", ["海龟汤", "假跌破"], {"lookback": 20, "min_bars_before": 4},
                         "第一天跌破 {lookback} 日低点又收回（低点至少 {min_bars_before} 天前），第二天收盘过第一天最高价"),
    "connors_rsi2":     (rules_connors_rsi2, "技-12 康纳斯两日 RSI", ["康纳斯", "RSI2", "两日RSI"], {"period": 2, "threshold": 5.0, "ma": 200}, "{period} 日 RSI 跌到 {threshold} 以下那天，收盘在 {ma} 日均线上方"),
    "td_setup9":        (rules_td_setup9, "技-13 TD 买入准备 9", ["TD", "TD序列", "神奇九转", "狄马克"], {"count": 9, "ref_lag": 4}, "连着 {count} 天收盘低于 {ref_lag} 天前的收盘，第 {count} 天算"),
}

#: 策略库那几条原著怎么卖：能交给 backtest_core 的部分（exit_rule） + 底座做不了、要照实说的部分。照 engine/configs/ 那一版。
rules_STRATEGY_EXIT = {
    "turtle_20":        ({"stop_atr": 2.0}, "原著：止损 2N（N = 20 日 ATR；底座用的是 14 日 ATR，略有出入），收盘跌破 10 日最低价离场。底座没有「跌破 N 日最低价」这一样，这一条没照做。", "技-1.yaml"),
    "turtle_55":        ({"stop_atr": 2.0}, "原著系统二：止损 2N，收盘跌破 20 日最低价离场（底座没有这一样，没照做）。", "技-1.yaml"),
    "faber_10m":        ({}, "原著：月末收盘跌破 10 个月均线，第二天卖；没有止损。底座没有「月末」判断，这一条没照做。", "技-2.yaml"),
    "weinstein_stage2": ({"exit_below_ma": 145}, "原著：收盘跌破 30 周线（我们折成 145 个交易日）卖；初始止损 = 进场前 20 天最低价（底座没有这一样，没照做）。", "技-3-原著.yaml"),
    "weinstein_xing":   ({"exit_below_ma": 145}, "同原著：跌破 145 日均线卖；初始止损 = 20 天最低价（底座没有这一样，没照做）。", "技-3-XING.yaml"),
    "oneil_cup":        ({"stop_pct": 8, "exit_below_ma": 50}, "原著：跌 8% 止损，收盘跌破 50 日均线卖。两样底座都有，照做了。", "技-4-原著.yaml"),
    "darvas_box":       ({}, "原著：收盘跌破当时的箱底卖；初始止损 = 20 天最低价。底座没有这两样，没照做。", "技-6-原著.yaml"),
    "darvas_xing":      ({}, "同原著：跌破箱底卖、20 天最低价止损，底座没有，没照做。", "技-6-XING.yaml"),
    "turtle_soup":      ({}, "原著：止损放在假跌破那几天（3 天）的最低价，跌破就卖；没有止盈。底座没有「几天最低价」止损，没照做。", "技-10.yaml"),
    "connors_rsi2":     ({}, "原著：收盘站上 5 日均线第二天开盘卖；没有止损。底座只有「跌破均线卖」，没有「站上均线卖」，没照做。", "技-12.yaml"),
    "td_setup9":        ({}, "原著：止损放在这 9 天的最低价，跌破就卖。底座没有这一样，没照做。", "技-13.yaml"),
}

#: 策略库里没写进来的几条，以及为什么
rules_NOT_DONE = {
    "技-5 米奈尔维尼 VCP": "进场要先认出 2~4 次收缩、每次幅度递减、量缩到一半——形态识别分好几层，今天来不及照引擎一一搬过来，先不放；",
    "技-8 高紧旗形": "要 4~8 周翻倍，个股上一年也碰不到几次，单只票几年的数据基本出不了信号；",
    "技-11 威科夫弹簧": "要先分 1/2/3 号弹簧，分法有好几版，今天先不放；",
    "技-14 布林带 W 底背离": "要找分形低点再配 MFI 背离，今天先不放；",
    "技-7、技-9、状-x、基-x": "要财报、上市日或全市场排名，单只票的日线算不了。",
}


# ================================================================ 三、策略原著的卖出信号（底座现在只有「跌破均线」等几样；原著要的卖法在这里按天算好）
def rules_exit_signals(bars, rule):
    """返回和 bars 一样长的 True / False：True = 这天收盘看到卖出条件（第二天开盘卖）。
    只给原著离场能按天算的几条；底座要加一个「exit_signal」入口才能接（已在任务板请跑批-6）。没有的返回 None。"""
    k = rules__find(rule); c = rules__col(bars, "close"); l = rules__col(bars, "low"); n = len(c)
    if k in ("turtle_20", "turtle_55"):
        lb = 10 if k == "turtle_20" else 20                      # 技-1.yaml：系统一 10 日、系统二 20 日反向通道
        return [i >= lb and c[i] is not None and rules__roll_min(l, lb, i) is not None and c[i] < rules__roll_min(l, lb, i) for i in range(n)]
    if k == "faber_10m":
        me = rules__month_ends(bars); out = [False] * n; mc = []
        for i in range(n):
            if me[i] and c[i] is not None:
                mc.append(c[i])
                out[i] = len(mc) >= 10 and c[i] < sum(mc[-10:]) / 10
        return out
    if k in ("weinstein_stage2", "weinstein_xing"):
        m = rules__sma(c, 145); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]
    if k == "oneil_cup":
        m = rules__sma(c, 50); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]
    if k == "connors_rsi2":
        m = rules__sma(c, 5); return [m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(n)]
    if k in ("darvas_box", "darvas_xing"):
        # 收盘跌破「最近一次确认的箱底」（照 3 日规则逐日找箱子；箱子被向上突破后，箱底一直用到下一个箱子确认为止）
        h = rules__col(bars, "high"); out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = None; last_bot = None
        for i in range(n):
            if h[i] is None or l[i] is None or c[i] is None: continue
            if phase == "seek_top":
                if cand is None or h[i] > cand: cand, cnt = h[i], 0
                else:
                    cnt += 1
                    if cnt >= 3: top = cand; phase, cand, cnt = "seek_bottom", None, 0
            elif phase == "seek_bottom":
                if h[i] > top: phase, cand, cnt, top = "seek_top", h[i], 0, None
                elif cand is None or l[i] < cand: cand, cnt = l[i], 0
                else:
                    cnt += 1
                    if cnt >= 3: last_bot = cand; phase, cand, cnt = "in_box", None, 0
            elif phase == "in_box" and (c[i] > top or c[i] < last_bot):
                phase, cand, cnt, top = "seek_top", h[i], 0, None
            out[i] = last_bot is not None and c[i] < last_bot
        return out
    return None


# ================================================================ 入口
def rules__find(name):
    s = str(name or "").strip()
    if s in rules_RULES: return s
    low = s.lower().replace(" ", "")
    for k, v in rules_RULES.items():
        if low == v[1].lower().replace(" ", "") or any(low == a.lower() for a in v[2]): return k
    best = None; bl = 0                      # 说法里包含别名的，取最长的那个别名（「海龟汤」不会被「海龟」抢走）
    for k, v in rules_RULES.items():
        for a in v[2]:
            if a.lower() in low and len(a) > bl: best, bl = k, len(a)
    return best


def rules_describe(name, **args):
    k = rules__find(name)
    fn, zh, _, dflt, how = rules_RULES[k]; p = dict(dflt, **{a: b for a, b in args.items() if b is not None})
    return "%s：%s" % (zh, how.format(**{a: (("%g" % b) if isinstance(b, float) else b) for a, b in p.items()}))


def rules_signals(bars, rule, **args):
    """给 backtest_core 用：按规则名算信号，返回和 bars 一样长的 True / False。"""
    k = rules__find(rule)
    if k is None:
        raise KeyError("不认识的规则：%s" % rule)
    fn, zh, _, dflt, _ = rules_RULES[k]
    bad = [a for a in args if a not in dflt]
    if bad:
        raise ValueError("规则「%s」不认识参数 %s。它认的参数是：%s。正确的写法例如：%s" % (
            zh, "、".join(bad), "、".join(dflt) if dflt else "（这条不收参数）", rules__example(k)))
    p = dict(dflt, **{a: b for a, b in args.items() if b is not None})
    return fn(bars, **p)


def rules__example(k):
    import json
    return json.dumps({"rule": k, "rule_args": rules_RULES[k][3]}, ensure_ascii=False)


def rules_strategy_exit(rule):
    k = rules__find(rule)
    if k in rules_STRATEGY_EXIT:
        ex, note, src = rules_STRATEGY_EXIT[k]
        return {"exit_rule": dict(ex), "原著怎么卖": note, "参数出处": "engine/configs/" + src}
    return None


#: main 顶层认的参数名（规则自己的参数也可以直接放在顶层）。别的名字一律报错。
rules_TOP_KEYS = {"rule", "rule_args", "as_of", "list_rules", "symbol", "ticker", "tool"}
rules_FIXED_LINE = "以上由固定脚本计算，同样的问题每次结果相同。"


def rules__main(data, params):
    K = rules__k(); p = K._as_params(params); d = K._as_data(data)
    mk = d.get("market") or {}
    if not mk.get("bars"):
        return {"error": "没有日线", "怎么办": "先取这只票的日线（至少 30 根；用均线、新高这类要多取一些），放在 data 的 market 里。"}
    bars, _sp = K.adjust_for_splits(mk["bars"], mk.get("actions"))
    bars = [b for b in bars if b.get("close") not in (None, "") and float(b["close"]) > 0]
    if p.get("as_of"):
        bars = [b for b in bars if rules__date(b) <= str(p["as_of"])[:10]]
    seen = {}
    for b in bars: seen[rules__date(b)] = b                    # 同一天重复的只留最后一根（和底座一样）
    bars = [seen[k] for k in sorted(seen)]
    if p.get("list_rules"):
        return {"算出来的": {"规则": {k: v[1] for k, v in rules_RULES.items()}, "没写的": rules_NOT_DONE},
                "中文": "能用的进场规则 %d 条：%s。%s" % (len(rules_RULES), "、".join(v[1] for v in rules_RULES.values()), rules_FIXED_LINE), "English": "%d entry rules available." % len(rules_RULES)}
    k = rules__find(p.get("rule"))
    if k is None:
        return {"error": "不认识的进场规则：%s" % p.get("rule"), "怎么办": "传 rule = 规则代号或中文名（list_rules=true 可以列出全部）；用户的说法怎么对，见《backtest_rules 对照表》。"}
    if len(bars) < 30:
        return {"error": "日线不够（只有 %d 根）" % len(bars), "怎么办": "至少取 30 根日线；均线、新高这类要再多取一些（比如 200 日均线要 200 根以上）。"}
    args = p.get("rule_args") or {}
    if isinstance(args, str):
        import json
        try: args = json.loads(args)
        except Exception:
            return {"error": "rule_args 不是合法的 JSON：%s" % args, "怎么办": "照这个样子写：%s" % rules__example(k)}
    dflt = rules_RULES[k][3]
    top = {a: b for a, b in p.items() if a in dflt}                 # 规则的参数直接放在顶层也认
    args = dict(top, **args)
    unknown = [a for a in p if a not in rules_TOP_KEYS and a not in dflt and not str(a).startswith("_")]
    unknown += [a for a in args if a not in dflt and a not in unknown]
    if unknown:
        return {"error": "不认识的参数名：%s（不会悄悄用默认值，免得同一个问题算出不同结果）" % "、".join(map(str, unknown)),
                "怎么办": "顶层认的是：%s；规则「%s」自己的参数是：%s。正确的写法例如：%s" % (
                    "、".join(sorted(rules_TOP_KEYS)), rules_RULES[k][1], "、".join(dflt) if dflt else "（这条不收参数）", rules__example(k))}
    sig = rules_signals(bars, k, **args)
    idx = [i for i, s in enumerate(sig) if s]
    fn, zh, _, dflt, how = rules_RULES[k]; pp = dict(dflt, **args)
    g = lambda x: ("%g" % x) if isinstance(x, float) else str(x)
    if "n" in pp: zh = zh.replace("N ", g(pp["n"]) + " ")
    if "pct" in pp: zh = zh.replace("X%", g(pp["pct"]) + "%")
    if "level" in pp: zh = zh.replace("某个数", g(pp["level"]))
    if k == "volume_surge": zh = "放量到均量的 %s 倍" % g(pp["ratio"])
    if k == "volume_dry": zh = "缩量到均量的 %s 倍以下" % g(pp["ratio"])
    if k in ("ma_cross_up", "ma_cross_down"): zh = "%s 日均线%s %s 日均线" % (g(pp["fast"]), "上穿" if k == "ma_cross_up" else "下穿", g(pp["slow"]))
    last = [rules__date(bars[i]) for i in idx[-30:]]
    num = {"规则": zh, "参数": pp, "怎么算": rules_describe(k, **args), "从": rules__date(bars[0]), "到": rules__date(bars[-1]), "信号几次": len(idx),
           "最近的信号日（最多 30 个）": last, "最后一根 K 线今天有没有信号": bool(sig[-1]) if sig else False}
    ex = rules_strategy_exit(k)
    if ex: num["原著怎么卖"] = ex
    zh_txt = "进场规则「%s」（%s 到 %s）：%s。这段时间一共出了 %d 次信号%s。" % (
        zh, num["从"], num["到"], rules_describe(k, **args).split("：", 1)[1], len(idx),
        "，最近几次在 " + "、".join(last[-5:]) if last else "")
    zh_txt += "最后一根 K 线（%s）%s。" % (num["到"], "正好有信号" if num["最后一根 K 线今天有没有信号"] else "没有信号")
    zh_txt += "（口径：只用当天收盘及以前的数；条件连着几天成立只算第一天，个别规则另有说明；信号当天收盘定，买卖由回测底座按第二天开盘算。）"
    if ex: zh_txt += " " + ex["原著怎么卖"]
    if 0 < len(idx) < 20: zh_txt += " 信号只有 %d 次，拿来回测的话次数太少，只能当参考。" % len(idx)
    if not idx: zh_txt += " 这段时间一次都没有，换长一点的数据或放宽一点参数试试。"
    zh_txt += " " + rules_FIXED_LINE
    return {"算出来的": num, "中文": zh_txt, "English": "Entry rule %s (%s to %s): %d signals. Computed by a fixed script; the same question always gives the same result." % (zh, num["从"], num["到"], len(idx))}


def rules_main(data, params=None):
    try:
        return rules__main(data, params or {})
    except Exception as e:  # 不让异常冒出去
        return {"error": "%s: %s" % (type(e).__name__, e), "怎么办": "检查 rule 和 rule_args 的写法；日线要有 date、open、high、low、close、volume。"}



backtest_rules = _盒子()
backtest_rules.HERE = rules_HERE
backtest_rules.ROOT = rules_ROOT
backtest_rules._K = rules__K
backtest_rules._k = rules__k
backtest_rules._f = rules__f
backtest_rules._col = rules__col
backtest_rules._sma = rules__sma
backtest_rules._rsi = rules__rsi
backtest_rules._event = rules__event
backtest_rules._roll_max = rules__roll_max
backtest_rules._roll_min = rules__roll_min
backtest_rules._date = rules__date
backtest_rules.down_streak = rules_down_streak
backtest_rules.up_streak = rules_up_streak
backtest_rules.big_drop = rules_big_drop
backtest_rules.big_rise = rules_big_rise
backtest_rules.new_high = rules_new_high
backtest_rules.new_low = rules_new_low
backtest_rules.above_ma = rules_above_ma
backtest_rules.below_ma = rules_below_ma
backtest_rules.ma_cross_up = rules_ma_cross_up
backtest_rules.ma_cross_down = rules_ma_cross_down
backtest_rules.pullback_ma = rules_pullback_ma
backtest_rules.rsi_below = rules_rsi_below
backtest_rules.rsi_above = rules_rsi_above
backtest_rules.far_below_ma = rules_far_below_ma
backtest_rules.far_above_ma = rules_far_above_ma
backtest_rules.volume_surge = rules_volume_surge
backtest_rules.volume_dry = rules_volume_dry
backtest_rules.gap_up = rules_gap_up
backtest_rules.gap_down = rules_gap_down
backtest_rules.turtle_20 = rules_turtle_20
backtest_rules.turtle_55 = rules_turtle_55
backtest_rules._month_ends = rules__month_ends
backtest_rules.faber_10m = rules_faber_10m
backtest_rules._weeks = rules__weeks
backtest_rules.weinstein_stage2 = rules_weinstein_stage2
backtest_rules.weinstein_xing = rules_weinstein_xing
backtest_rules.oneil_cup = rules_oneil_cup
backtest_rules.darvas_box = rules_darvas_box
backtest_rules.darvas_xing = rules_darvas_xing
backtest_rules.turtle_soup = rules_turtle_soup
backtest_rules.connors_rsi2 = rules_connors_rsi2
backtest_rules.td_setup9 = rules_td_setup9
backtest_rules.RULES = rules_RULES
backtest_rules.STRATEGY_EXIT = rules_STRATEGY_EXIT
backtest_rules.NOT_DONE = rules_NOT_DONE
backtest_rules.exit_signals = rules_exit_signals
backtest_rules._find = rules__find
backtest_rules.describe = rules_describe
backtest_rules.signals = rules_signals
backtest_rules._example = rules__example
backtest_rules.strategy_exit = rules_strategy_exit
backtest_rules.TOP_KEYS = rules_TOP_KEYS
backtest_rules.FIXED_LINE = rules_FIXED_LINE
backtest_rules._main = rules__main
backtest_rules.main = rules_main


# ======================================================================
# backtest_core（跑批-6）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1073》跑批-6：回测底座。口径写死，同样的输入跑多少遍都是同一个结果。

大白话：用户说「某只票按某个规矩买、某个规矩卖，过去几年赚多少」，模型不许自己写代码算，只能调这个脚本。
进场信号（哪些天该买）由别的文件给（跑批-5 的 backtest_rules.py），或者直接传日期；这里只管「怎么成交、怎么卖、怎么算账」。

口径（写死，每次都在「中文」里交代一句）：
  · 信号在当天收盘定，第二天开盘买。最后一根 K 线上的信号没有第二天，不成交。
  · 默认一次只拿一笔：手上的还没卖，新信号不算（allow_overlap=true 时允许同时拿几笔，最多 max_positions 笔，默认 5，每笔用当时账户的 1/5）。
  · 每次买、每次卖各扣 0.05%（手续费加滑点）。
  · 收益连着乘：账户每天按收盘价记一次账，总收益、年化、最深回撤都从这条账户线算；一次只拿一笔时，等于每笔收益连乘。
  · 价格按拆股复权（平台给了拆股记录才折）；分红没算进去（日线里没有分红）。
  · 出场可以叠着用，谁先到用谁：
      止损（百分比或几倍 ATR，ATR 用信号那天为止的 14 天）——盘中碰到就按止损价卖，开盘就跳到止损下面按开盘价卖；
      到目标（百分比或几倍 ATR）——盘中碰到按目标价卖，开盘就跳过去按开盘价卖；同一天止损和目标都碰到，按先碰止损算（保守）；
      拿 N 天 / 最多拿 N 天——进场那天算第 1 天，第 N 天收盘卖；
      收盘跌破某条均线——那天收盘看到，第二天开盘卖。
    什么出场都没给时，默认「拿 20 个交易日」，并在「中文」里说明。
  · 数据最后一天还没卖的，按最后一根收盘价算，标「还没卖」。
  · 「今天」= 数据里最后一根 K 线的日期；不用电脑时间，不用随机数（对照组用写死种子的自带随机数，每次一样）。
对照：随机挑同样多的日子当信号，其余规则一模一样，重抽 100 次，看本策略排在第几。

入口：
  run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None)  —— 给别的脚本用
  main(data, params)  —— 给卡用，接口同 tool_calc.py
params：
  signals / entry_dates   进场信号的日期列表（YYYY-MM-DD）
  rule, rule_args         或者用 backtest_rules.py 里的规则名和参数（那个文件在的时候）
  exit                    {"hold_days": 5, "max_days": 20, "stop_pct": 8, "stop_atr": 2, "target_pct": 20, "target_atr": 3, "exit_below_ma": 50}（也可以直接放在 params 顶层）
  start, end              只看这段时间里的信号（账户也从 start 算起）
  as_of                   只用这一天及以前的数
  allow_overlap, max_positions
"""
import json, os, sys

# 平铺版：K 由同一个文件里的盒子提供

core_COST = 0.0005          # 每次买、每次卖各扣 0.05%
core_ATR_N = 14
core_RANDOM_REPS = 100
core_RANDOM_SEED = 20211231
core_TRADE_LIST_MAX = 30
core_MIN_FOR_RANDOM = 20     # 少于这么多笔不做随机对照（不作数）
core_DEFAULT_YEARS = 10      # 没给 start 时按最近 10 年
core_固定标识 = "以上由固定脚本计算，同样的问题每次结果相同。"
core_DEFAULT_HOLD = 20
core_口径 = ("每笔算法：信号当天收盘定、第二天开盘买；%s；每次买卖各扣 0.05%%；收益连着乘（账户每天按收盘记账）；价格按拆股复权，分红没算；"
      "同一天止损和目标都碰到按先碰止损算。")


def core_r2(x):
    return None if x is None else round(float(x), 2)


def core__pct(x):
    return "%+.2f%%" % (x * 100)


# ---------------------------------------------------------------- 写死的随机数（对照组用）
class core__Rng:
    """64 位线性同余，自己写的，跟 Python 版本无关，同一个种子永远同一串数。"""
    def __init__(self, seed):
        self.x = (int(seed) * 6364136223846793005 + 1442695040888963407) % (1 << 64)

    def below(self, n):
        self.x = (self.x * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        return (self.x >> 33) % n

    def sample(self, pool, k):
        pool = list(pool); k = min(k, len(pool))
        for i in range(k):
            j = i + self.below(len(pool) - i)
            pool[i], pool[j] = pool[j], pool[i]
        return sorted(pool[:k])


# ---------------------------------------------------------------- 小零件
def core__d(b):
    return b["date"][:10]


def core__atr_at(bars, i, n=core_ATR_N):
    lo = max(0, i - n + 1); trs = []
    for j in range(lo, i + 1):
        pc = bars[j - 1]["close"] if j else bars[j]["close"]
        b = bars[j]; trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    return sum(trs) / len(trs)


def core__ma_series(closes, n):
    out = [None] * len(closes); s = 0.0
    for i, c in enumerate(closes):
        s += c
        if i >= n:
            s -= closes[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def core__norm_exit(ex):
    ex = dict(ex or {}); out = {}
    for k in ("hold_days", "max_days", "exit_below_ma"):
        if ex.get(k) not in (None, "", 0, "0"):
            out[k] = int(float(ex[k]))
    for k in ("stop_pct", "stop_atr", "target_pct", "target_atr"):
        if ex.get(k) not in (None, "", 0, "0"):
            out[k] = abs(float(ex[k]))
    return out


def core__exit_words(ex):
    w = []
    if "stop_pct" in ex: w.append("跌 %s%% 止损" % core_r2(ex["stop_pct"]))
    if "stop_atr" in ex: w.append("跌 %s 个 ATR 止损" % core_r2(ex["stop_atr"]))
    if "target_pct" in ex: w.append("涨 %s%% 止盈" % core_r2(ex["target_pct"]))
    if "target_atr" in ex: w.append("涨 %s 个 ATR 止盈" % core_r2(ex["target_atr"]))
    if "exit_below_ma" in ex: w.append("收盘跌破 %d 日均线第二天开盘卖" % ex["exit_below_ma"])
    if "hold_days" in ex: w.append("拿 %d 天（进场那天算第 1 天）收盘卖" % ex["hold_days"])
    if "max_days" in ex: w.append("最多拿 %d 天" % ex["max_days"])
    return "、".join(w) + ("，谁先到用谁" if len(w) > 1 else "")


def core__signal_index(bars, sig):
    """信号可以是：和 bars 一样长的真假列表；下标列表；日期列表；或者一个吃 bars 吐这些的函数。返回下标集合。"""
    if callable(sig):
        sig = sig(bars)
    if sig is None:
        return set()
    sig = list(sig)
    if sig and all(isinstance(x, bool) for x in sig):
        return {i for i, x in enumerate(sig[:len(bars)]) if x}
    pos = {core__d(b): i for i, b in enumerate(bars)}
    out = set()
    for x in sig:
        if isinstance(x, bool):
            continue
        if isinstance(x, int):
            if 0 <= x < len(bars): out.add(x)
        elif isinstance(x, dict) and (x.get("date") or x.get("日期")):
            i = pos.get(str(x.get("date") or x.get("日期"))[:10]); out.add(i) if i is not None else None
        else:
            i = pos.get(str(x)[:10]); out.add(i) if i is not None else None
    return out


# ---------------------------------------------------------------- 核心：模拟
def core__simulate(bars, sig_idx, ex, allow_overlap, max_positions, i0, i1, exit_idx=None, exit_name=None):
    """在 bars[i0..i1] 这段里跑。返回 (逐笔, 每天账户值, 没成交的信号数)。"""
    slots = max(1, int(max_positions)) if allow_overlap else 1
    closes = [b["close"] for b in bars]
    ma = core__ma_series(closes, ex["exit_below_ma"]) if "exit_below_ma" in ex else None
    cash = 1.0; pos = []; trades = []; eq = []; 跳过 = 0
    sig = sorted(i for i in sig_idx if i0 <= i <= i1)
    sig_set = set(sig)
    for t in range(i0, i1 + 1):
        b = bars[t]
        # 1) 开盘：先处理昨天定下的「第二天开盘卖」，再处理开盘跳空碰止损 / 目标，再开新仓
        still = []
        for p in pos:
            if p.get("sell_open") == t:
                px = b["open"]; cash += p["sh"] * px * (1 - core_COST); p.update(out_i=t, out_px=px, how=p.get("sell_how")); trades.append(p)
            else:
                still.append(p)
        pos = still
        if t - 1 in sig_set and t - 1 >= i0:
            if (not allow_overlap and pos) or len(pos) >= slots or b["open"] <= 0:
                跳过 += 1
            else:
                eq_now = cash + sum(p["sh"] * bars[t - 1]["close"] for p in pos)
                alloc = min(cash, eq_now / slots)
                px = b["open"]; sh = alloc / (px * (1 + core_COST)); cash -= alloc
                a = core__atr_at(bars, t - 1)
                stop = None; tgt = None
                if "stop_pct" in ex: stop = px * (1 - ex["stop_pct"] / 100.0)
                if "stop_atr" in ex:
                    s2 = px - ex["stop_atr"] * a; stop = s2 if stop is None else max(stop, s2)
                if "target_pct" in ex: tgt = px * (1 + ex["target_pct"] / 100.0)
                if "target_atr" in ex:
                    t2 = px + ex["target_atr"] * a; tgt = t2 if tgt is None else min(tgt, t2)
                days = [ex[k] for k in ("hold_days", "max_days") if k in ex]
                pos.append({"sig_i": t - 1, "in_i": t, "in_px": px, "sh": sh, "stop": stop, "tgt": tgt, "last_day": t + min(days) - 1 if days else None,
                            "alloc": alloc})
        # 2) 盘中和收盘
        still = []
        for p in pos:
            px = how = None
            o, h, l, c = b["open"], b["high"], b["low"], b["close"]
            if p["stop"] is not None and t > p["in_i"] and o <= p["stop"]:
                px, how = o, "止损（开盘跳空）"
            elif p["tgt"] is not None and t > p["in_i"] and o >= p["tgt"]:
                px, how = o, "到目标（开盘跳空）"
            elif p["stop"] is not None and l <= p["stop"]:
                px, how = p["stop"], "止损"
            elif p["tgt"] is not None and h >= p["tgt"]:
                px, how = p["tgt"], "到目标"
            elif p["last_day"] is not None and t >= p["last_day"]:
                px, how = c, "拿满天数"
            if px is not None:
                cash += p["sh"] * px * (1 - core_COST); p.update(out_i=t, out_px=px, how=how); trades.append(p); continue
            if "sell_open" not in p and t + 1 <= i1:
                if ma is not None and ma[t] is not None and c < ma[t]:
                    p["sell_open"] = t + 1; p["sell_how"] = "收盘跌破%d日均线，第二天开盘卖" % ex["exit_below_ma"]
                elif exit_idx and t in exit_idx:
                    p["sell_open"] = t + 1; p["sell_how"] = "%s，第二天开盘卖" % (exit_name or "卖出信号")
            still.append(p)
        pos = still
        eq.append(cash + sum(p["sh"] * b["close"] for p in pos))
    for p in pos:   # 数据到头还没卖
        p.update(out_i=i1, out_px=bars[i1]["close"], how="还没卖（按最后收盘价算）"); trades.append(p)
    for p in trades:
        p["ret"] = p["out_px"] * (1 - core_COST) / (p["in_px"] * (1 + core_COST)) - 1
    trades.sort(key=lambda p: (p["in_i"], p["sig_i"]))
    return trades, eq, 跳过


def core__stats(bars, trades, eq, i0, i1):
    n = len(trades); rets = [p["ret"] for p in trades]
    win = [r for r in rets if r > 0]; loss = [r for r in rets if r < 0]
    yrs = max((core__date(bars[i1]) - core__date(bars[i0])).days / 365.25, 1e-9)
    tot = eq[-1] - 1
    cagr = eq[-1] ** (1 / yrs) - 1 if eq[-1] > 0 and yrs >= 0.5 else None
    peak = eq[0]; pk_i = i0; mdd = 0.0; mdd_a = mdd_b = i0
    for k, v in enumerate(eq):
        if v > peak: peak, pk_i = v, i0 + k
        dd = v / peak - 1
        if dd < mdd: mdd, mdd_a, mdd_b = dd, pk_i, i0 + k
    yearly = {}; prev = 1.0; cur_y = None
    for k, v in enumerate(eq):
        y = core__d(bars[i0 + k])[:4]
        if cur_y is None: cur_y = y
        if y != cur_y:
            yearly[cur_y] = eq[k - 1] / prev - 1; prev = eq[k - 1]; cur_y = y
    yearly[cur_y] = eq[-1] / prev - 1
    return {"笔数": n, "胜率": (len(win) / n) if n else None, "每笔平均": (sum(rets) / n) if n else None,
            "总收益": tot, "年化": cagr, "最深回撤": mdd, "最深回撤从": core__d(bars[mdd_a]), "最深回撤到": core__d(bars[mdd_b]),
            "利润因子": (sum(win) / -sum(loss)) if len(loss) >= 3 else None, "亏钱笔数": len(loss),
            "最好一笔": max(rets) if rets else None, "最差一笔": min(rets) if rets else None, "逐年": yearly,
            "平均拿几天": (sum(p["out_i"] - p["in_i"] + 1 for p in trades) / n) if n else None}


def core__date(b):
    import datetime as _dt
    return _dt.date.fromisoformat(core__d(b))


def core_run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None, with_random=True,
        exit_signal=None, exit_name=None):
    """回测底座的干净入口。bars 要已经复权、按日期排好（main 会帮你做）。返回 dict（数字），中文由 main 拼。"""
    ex = core__norm_exit(exit_rule); 默认 = False
    xi = core__signal_index(bars, exit_signal) if exit_signal is not None else set()
    if not ex and not xi:
        ex = {"hold_days": core_DEFAULT_HOLD}; 默认 = True
    i0 = 0; i1 = len(bars) - 1
    if start:
        i0 = next((i for i, b in enumerate(bars) if core__d(b) >= str(start)[:10]), len(bars))
    if end:
        i1 = max((i for i, b in enumerate(bars) if core__d(b) <= str(end)[:10]), default=-1)
    if i1 - i0 < 1:
        return {"error": "这段时间里没有 K 线"}
    sig = core__signal_index(bars, entry_signal)
    in_win = sorted(i for i in sig if i0 <= i <= i1)
    尾 = [i for i in in_win if i == i1]
    trades, eq, 跳过 = core__simulate(bars, set(in_win), ex, allow_overlap, max_positions, i0, i1, xi, exit_name)
    st = core__stats(bars, trades, eq, i0, i1)
    out = {"出场": ex, "另有卖出信号": exit_name if xi else None, "出场是默认": 默认, "一次只拿一笔": not allow_overlap, "最多同时几笔": (max_positions if allow_overlap else 1),
           "起": core__d(bars[i0]), "止": core__d(bars[i1]), "信号天数": len(in_win), "拿着时来的信号（没算）": 跳过,
           "最后一天的信号（没有第二天，没成交）": len(尾), "成绩": st,
           "逐笔": [{"信号日": core__d(bars[p["sig_i"]]), "买入日": core__d(bars[p["in_i"]]), "买入价": core_r2(p["in_px"]), "卖出日": core__d(bars[p["out_i"]]),
                    "卖出价": core_r2(p["out_px"]), "怎么卖的": p["how"], "这笔赚亏": "%.2f%%" % (p["ret"] * 100), "拿了几天": p["out_i"] - p["in_i"] + 1}
                   for p in trades]}
    if with_random and st["笔数"] >= core_MIN_FOR_RANDOM:
        pool = [i for i in range(i0, i1)]          # 有第二天的日子
        rng = core__Rng(core_RANDOM_SEED); tots = []; avgs = []; wins = []; ns = []
        for _ in range(core_RANDOM_REPS):
            pick = rng.sample(pool, st["笔数"])
            tr, e2, _ = core__simulate(bars, set(pick), ex, allow_overlap, max_positions, i0, i1, xi, exit_name)
            s2 = core__stats(bars, tr, e2, i0, i1)
            tots.append(s2["总收益"]); ns.append(s2["笔数"])
            if s2["笔数"]:
                avgs.append(s2["每笔平均"]); wins.append(s2["胜率"])
        def med(x):
            x = sorted(x); return x[len(x) // 2] if x else None
        out["随机对照"] = {"重抽次数": core_RANDOM_REPS, "种子": core_RANDOM_SEED, "每次挑几天": st["笔数"], "随机实际成交笔数_中位": med(ns),
                       "总收益_中位": med(tots), "每笔平均_中位": med(avgs), "胜率_中位": med(wins),
                       "本策略总收益比几成随机高": sum(1 for x in tots if x < st["总收益"]) / len(tots),
                       "本策略每笔平均比几成随机高": (sum(1 for x in avgs if x < st["每笔平均"]) / len(avgs)) if avgs else None}
    return out


# ---------------------------------------------------------------- 给卡用的入口
core_EXIT_KEYS = ("hold_days", "max_days", "stop_pct", "stop_atr", "target_pct", "target_atr", "exit_below_ma")
core_OTHER_KEYS = ("signals", "entry_dates", "signal_dates", "rule", "rule_args", "exit", "start", "end", "years", "as_of",
              "allow_overlap", "max_positions", "original_exit", "tool", "symbol")   # symbol 只是让模型顺手带上不报错，算的时候不用
core_例子 = '{"rule": "连跌 N 天", "rule_args": {"n": 3}, "hold_days": 5}'
#: 原著卖法（backtest_rules.exit_signals 按天算好的那几条）用中文怎么说
core_原著卖法名 = {"turtle_20": "收盘跌破 10 日最低价", "turtle_55": "收盘跌破 20 日最低价", "faber_10m": "月末收盘跌破 10 个月均线",
           "weinstein_stage2": "收盘跌破 30 周线（145 日均线）", "weinstein_xing": "收盘跌破 145 日均线", "oneil_cup": "收盘跌破 50 日均线",
           "connors_rsi2": "收盘站上 5 日均线", "darvas_box": "收盘跌破箱底", "darvas_xing": "收盘跌破箱底"}


def core__R():
    return backtest_rules   # 平铺版：用同一个文件里的盒子


def core__check_names(p, R):
    """不认识的参数名直接报错（不许悄悄用默认值）。规则自己的参数名放在顶层也认（挪进 rule_args）。"""
    rule_keys = set()
    if p.get("rule") and R is not None:
        k = R._find(p["rule"])
        if k is None:
            names = "、".join(v[1] for v in R.RULES.values())
            return None, "不认识的规则名「%s」。认得的规则：%s。正确的例子：%s" % (p["rule"], names, core_例子)
        rule_keys = set(R.RULES[k][3])
    bad = [x for x in p if x not in core_EXIT_KEYS + core_OTHER_KEYS and x not in rule_keys]
    ex = p.get("exit") if isinstance(p.get("exit"), dict) else {}
    bad += ["exit." + x for x in ex if x not in core_EXIT_KEYS]
    ra = p.get("rule_args") if isinstance(p.get("rule_args"), dict) else {}
    bad += ["rule_args." + x for x in ra if rule_keys and x not in rule_keys]
    if bad:
        msg = "不认识的参数名：%s。认得的：出场 %s；其他 %s" % ("、".join(bad), "、".join(core_EXIT_KEYS), "、".join(x for x in core_OTHER_KEYS if x != "tool"))
        if rule_keys: msg += "；这条规则自己的参数 %s" % "、".join(sorted(rule_keys))
        return None, msg + "。正确的例子：%s" % core_例子
    q = dict(p)
    if rule_keys:
        ra = dict(ra)
        for x in rule_keys:
            if x in q: ra[x] = q.pop(x)
        q["rule_args"] = ra
    return q, None


def core__get_signals(bars, p, R):
    """返回 (信号, 中文说法, 原著卖法信号, 原著卖法名, 原著的出场参数, 原著说明, 错误)"""
    for k in ("signals", "entry_dates", "signal_dates"):
        if p.get(k):
            v = p[k]
            if isinstance(v, str):
                v = [x.strip() for x in v.replace("，", ",").split(",") if x.strip()]
            return v, "你给的 %d 个日期" % len(v), None, None, None, None, None
    if p.get("rule"):
        if R is None:
            return (None,) * 6 + ("进场规则的文件（backtest_rules.py）还没装上，没法按规则找信号。先把信号日期列出来传 signals。",)
        args = p.get("rule_args") or {}
        k = R._find(p["rule"])
        sig = R.signals(bars, k, **args)
        name = R.describe(k, **args)
        xs = xn = xr = note = None
        if hasattr(R, "strategy_exit") and R.strategy_exit(k):
            se = R.strategy_exit(k); xr = se.get("exit_rule") or {}
            xs = R.exit_signals(bars, k) if hasattr(R, "exit_signals") else None
            xn = core_原著卖法名.get(k) if xs is not None else None
            if xs is None: note = se.get("原著怎么卖")
        return sig, name, xs, xn, xr, note, None
    return (None,) * 6 + ("没给进场信号：传 signals（日期列表），或者传 rule（规则名）和 rule_args。正确的例子：%s" % core_例子,)


def core__zh(res, src, sym_note):
    st = res["成绩"]; n = st["笔数"]; ex = res["出场"]
    xw = core__exit_words(ex)
    if res.get("另有卖出信号"):
        xw = (xw + "、" if xw else "") + res["另有卖出信号"] + "（收盘看到，第二天开盘卖）" + ("，谁先到用谁" if xw else "")
    head = "回测（%s 到 %s，%s进场：%s；出场：%s%s）：" % (res["起"], res["止"], res.get("期间说明", ""), src, xw,
                                                   ("——原著卖法这里算不了，改按默认拿 20 个交易日" if res.get("原著卖法算不了") else "——你没说怎么卖，这里默认拿 20 个交易日") if res["出场是默认"] else "")
    if not n:
        return head + "这段时间里一笔都没成交（信号 %d 个）。" % res["信号天数"] + core_口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿几笔") + (sym_note or "")
    s = head + "一共 %d 笔，赚钱的 %d 笔（胜率 %.0f%%），每笔平均 %s，最好一笔 %s，最差一笔 %s，平均拿 %.1f 天。" % (
        n, round(st["胜率"] * n), st["胜率"] * 100, core__pct(st["每笔平均"]), core__pct(st["最好一笔"]), core__pct(st["最差一笔"]), st["平均拿几天"])
    pf = st["利润因子"]
    s += "账户连着算：总收益 %s%s，最深回撤 %s（%s 到 %s），利润因子 %s。" % (
        core__pct(st["总收益"]), "，年化 %s" % core__pct(st["年化"]) if st["年化"] is not None else "（不到半年，不算年化）", core__pct(st["最深回撤"]),
        st["最深回撤从"], st["最深回撤到"], ("%.2f" % pf) if pf is not None else ("不报（亏钱的单子只有 %d 笔，这个数没有意义）" % st.get("亏钱笔数", 0)))
    s += "逐年：" + "，".join("%s 年 %s" % (y, core__pct(v)) for y, v in st["逐年"].items()) + "。"
    if n < core_MIN_FOR_RANDOM:
        s += "只有 %d 笔，次数太少，只能当参考；随机对照也不作数，没做。" % n
    if res["拿着时来的信号（没算）"]:
        s += "另有 %d 个信号来的时候手上还拿着，没算。" % res["拿着时来的信号（没算）"]
    if res["最后一天的信号（没有第二天，没成交）"]:
        s += "最后一天的信号还没有第二天开盘，没成交。"
    rd = res.get("随机对照")
    if rd and rd["每笔平均_中位"] is not None:
        s += "对照：随机挑 %d 个日子进、卖法一样，重抽 %d 次，每笔平均的中位是 %s、总收益中位 %s；本策略每笔平均比 %.0f%% 的随机高，总收益比 %.0f%% 的随机高。" % (
            rd["每次挑几天"], rd["重抽次数"], core__pct(rd["每笔平均_中位"]), core__pct(rd["总收益_中位"]), rd["本策略每笔平均比几成随机高"] * 100, rd["本策略总收益比几成随机高"] * 100)
    s += core_口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿最多 %d 笔、每笔用账户的 1/%d" % (res["最多同时几笔"], res["最多同时几笔"]))
    if sym_note:
        s += sym_note
    return s


def core__en(res):
    st = res["成绩"]; n = st["笔数"]
    if not n:
        return "Backtest %s to %s: no trades." % (res["起"], res["止"])
    return ("Backtest %s to %s: %d trades, win rate %.0f%%, average %s per trade, total %s, max drawdown %s. Signal at close, buy next open, "
            "one position at a time, 0.05%% cost each side, returns compounded, split-adjusted prices (no dividends).") % (
        res["起"], res["止"], n, st["胜率"] * 100, core__pct(st["每笔平均"]), core__pct(st["总收益"]), core__pct(st["最深回撤"]))


def core__jsonable(x):
    if isinstance(x, float):
        if x != x: return None
        if x == float("inf"): return "没有亏的单子"
        return round(x, 6)
    if isinstance(x, dict): return {k: core__jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [core__jsonable(v) for v in x]
    return x


def core__main(data, params=None):
    p = K._as_params(params)
    d = K._as_data(data)
    if isinstance(d, dict): d.pop("_from_refs", None)
    mk = (d or {}).get("market") or {}
    if not mk.get("bars"):
        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板重取一次日线，key 叫 market，interval 用 1d，取够回测要的那几年。"}
    bars, splits = K.adjust_for_splits(mk["bars"], mk.get("actions"))
    bars = [b for b in bars if b["open"] > 0 and b["close"] > 0]
    if p.get("as_of"):
        bars = [b for b in bars if core__d(b) <= str(p["as_of"])[:10]]
    # 同一天重复的只留最后一根
    seen = {}
    for b in bars: seen[core__d(b)] = b
    bars = [seen[k] for k in sorted(seen)]
    # 美股当天还没收盘的那一根不算（2026-12-18，C-1218-01：同一题三遍，有一遍多带了当天盘前那根，起点和笔数都变了）
    if not p.get("as_of") and bars:
        try:
            import datetime as _dt
            try:
                from zoneinfo import ZoneInfo
                _now = _dt.datetime.now(ZoneInfo("America/New_York"))
            except Exception:
                _now = _dt.datetime.utcnow() - _dt.timedelta(hours=5)
            _today = _now.strftime("%Y-%m-%d")
            if core__d(bars[-1]) > _today or (core__d(bars[-1]) == _today and (_now.hour, _now.minute) < (16, 15)):
                bars = [b for b in bars if core__d(b) < _today]
        except Exception:
            pass
    if len(bars) < 30:
        return {"error": "日线不够（%d 根）" % len(bars), "怎么办": "取够回测要的那几年的日线再调。"}
    R = core__R()
    p, err = core__check_names(p, R)
    if err:
        return {"error": err, "怎么办": "照认得的参数名重传，不要猜名字。"}
    sig, src, xs, xn, xr, xnote, err = core__get_signals(bars, p, R)
    if err:
        return {"error": err, "怎么办": "先把进场信号定下来（用进场规则，或者把日期列出来），再调回测。"}
    ex = dict(p["exit"]) if isinstance(p.get("exit"), dict) else {}
    ex.update({k: p[k] for k in core_EXIT_KEYS if k in p})
    原著 = None
    原著算不了 = False
    if not ex and xr is not None and not xr and xs is None:
        原著算不了 = True                 # 策略库里的，但原著卖法这里一样都算不了 → 默认拿 20 天，开头直接说清
    elif not ex and xr is not None and str(p.get("original_exit", "true")).lower() not in ("0", "false", "no", "否"):
        ex = dict(xr); 原著 = True        # 没说怎么卖、规则是策略库里的 → 照原著卖
        if "exit_below_ma" in ex and xn and "均线" in xn and str(ex["exit_below_ma"]) in xn:
            xs = xn = None                 # 原著卖法就是「跌破那条均线」，出场参数里已经有了，不重复
    else:
        if xr is not None and ex:
            xnote = "你给了卖法，按你给的算，没用原著的卖法"
        xs = xn = None
    # 时间段：没给 start 就按最近 10 年（years 可改）
    start = p.get("start"); 期间 = ""
    if not start:
        yrs = int(float(p.get("years") or core_DEFAULT_YEARS)); last = core__date(bars[-1])
        try: st0 = last.replace(year=last.year - yrs)
        except ValueError: st0 = last.replace(year=last.year - yrs, day=28)
        start = str(st0)
        if core__d(bars[0]) > start:
            期间 = "要看最近 %d 年，但数据只从 %s 开始；" % (yrs, core__d(bars[0]))
        else:
            期间 = "按最近 %d 年；" % yrs
    ov = str(p.get("allow_overlap", "")).lower() in ("1", "true", "yes", "是")
    res = core_run(bars, sig, ex, allow_overlap=ov, max_positions=int(p.get("max_positions") or 5), start=start, end=p.get("end"),
              exit_signal=xs, exit_name=xn)
    if res.get("error"):
        return {"error": res["error"], "怎么办": "检查 start、end 是不是在数据范围里。"}
    res["期间说明"] = 期间
    res["原著卖法算不了"] = 原著算不了
    if 原著:
        res["卖法"] = "照原著"
        src += "（卖法照原著）"
    if xnote:
        res["原著卖法没照做的部分"] = xnote
    note = ""
    if not splits and mk.get("actions") is None:
        note = "（平台没给拆股记录：如果这段时间里拆过股，价格会断开，结果不准。）"
    big = [i for i in range(1, len(bars)) if bars[i - 1]["close"] > 0 and (bars[i]["close"] / bars[i - 1]["close"] >= 1.8 or bars[i]["close"] / bars[i - 1]["close"] <= 1 / 1.8)]
    if big:
        note += "（数据里有 %d 天单日涨跌超过八成，比如 %s，多半是拆股没折，结果可能不准。）" % (len(big), core__d(bars[big[0]]))
    if xnote:
        note += ("（%s。）" % xnote) if xnote.startswith("你给了") else "（原著的卖法这里有一部分算不了：%s）" % xnote
    zh = core__zh(res, src, note)
    trades = res.pop("逐笔")
    res["逐笔_最近%d笔" % core_TRADE_LIST_MAX] = trades[-core_TRADE_LIST_MAX:]
    if len(trades) > core_TRADE_LIST_MAX:
        zh += "下面的逐笔只列最近 %d 笔（一共 %d 笔）。" % (core_TRADE_LIST_MAX, len(trades))
    zh += core_固定标识
    return {"算出来的": core__jsonable(res), "中文": zh, "English": core__en(res) + " Computed by a fixed script: the same question always gives the same result."}


def core_main(data, params=None):
    try:
        return core__main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就明说这次没算出来，不要自己写代码算。"}




main = core_main
run = core_run
rules_main = rules_main   # 只列信号、不回测时用


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
