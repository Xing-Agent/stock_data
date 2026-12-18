# -*- coding: utf-8 -*-
"""估值算术成品（平铺版）= calc_valuation + key_levels。

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（key_levels → kl_、calc_valuation → cv_），免得互相盖掉。
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py 673250369a90；probe/算法脚本_1214/calc_valuation.py 027d5d47b93a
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
# calc_valuation
# ======================================================================
# -*- coding: utf-8 -*-
"""《1073》估值的算术（跑批-1 · 2026-12-14）。写死的计算器：模型只传参数，不自己现写代码算。

为什么有这个文件：Honeywell 分拆那道题连着几轮估值区间给不稳——模型每次自己现算，假设和算法每次不一样。
同样的输入，跑多少遍都是同一个结果：不用随机数，不用当前时间；「今天」取数据里最后一根 K 线的日期（没给 K 线就用 as_of，都没有就不写日期）。

用法：main(data, params)
  data：可以不给。给了日线（{"market": {"bars": [...]}}，或引用前面查好的行情）就用最后一根收盘价当现价。
  params：
    tool        必填，四样之一（中文名也行）：
                  ratios     估值指标：市盈率、市销率、市净率、企业价值倍数、PEG、自由现金流收益率、股息率——由价格和财务数算出来
                  multiples  倍数法：某个财务数 × 同行倍数的低、中、高三档 → 每股值多少
                  sotp       分拆 / 分部估值：每一块各自按倍数算，再加总，减掉债务 → 每股值多少
                  dcf        简化的现金流折现：三档增长率 × 三档折现率的表，给基准值和区间，再反算「现价押了多少增长」
    —— 财务数全部由调用方传进来，脚本不取数。缺哪个照实说缺、用什么代替。
    price       现价（每股，美元）。不传就用日线最后一根收盘价。
    shares      总股数（用摊薄后的）。shares_unit：股（默认）/ 千股 / 百万股 / 亿股。
    unit        下面金额的单位：美元（默认）/ 千美元 / 百万美元 / 亿美元。每股的数（eps、dps）永远是美元。
    revenue、net_income、ebitda、ebit、book_value（股东权益）、fcf（自由现金流 = 经营现金流 − 资本开支）、
    operating_cf、capex、debt（有息负债合计）、cash（现金和短期投资）、net_debt（直接给净债务也行）、eps、dps（每股股息）
    growth_pct  增长率，单位是 %（10 = 10%）。PEG 用它；现金流折现用它当前 5 年的增长。
    as_of       只用这一天及以前的日线。

  倍数法（multiples）另外要：
    metric      用哪个数：revenue / net_income / eps / ebitda / ebit / fcf / book_value
    low、mid、high  同行倍数三档；或者 peers = [数, 数, ...] 或 [{"name": "XX", "multiple": 数}, ...]
                → 同行 ≥ 4 家：低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位；不到 4 家：低 = 最小、中 = 中位数、高 = 最大。
  分拆（sotp）另外要：
    segments = [{"name": "航空", "metric": "ebitda", "value": 数, "low": 倍, "mid": 倍, "high": 倍（或 peers）, "net_debt": 这一块带走的净债务（可不给）}, ...]
    corporate_cost（总部每年的成本，可不给）、corporate_multiple（总部成本按几倍扣，默认用各块中档倍数的平均）
    parent_net_debt（留在总部、没分到各块的净债务；不给就用 net_debt 或 debt − cash，减去各块已经带走的）
  现金流折现（dcf）另外可传：
    fcf 或者 revenue + fcf_margin_pct；fcf_type：FCFF（默认，企业自由现金流，要减净债务）/ FCFE（股东自由现金流，不减）
    growth_pct（前 5 年）；不传就看 revenue_hist / fcf_hist（从早到晚的年度数），用最近 3 年的年均增长，并夹在 0%~15% 之间；再没有就用 5%（写明）
    discount_pct（默认 9：美股大公司常用 8%~10%，没按这家公司单独算资本成本）、terminal_pct（永续增长，默认 2.5）

口径（写死，每次输出里交代）：
  · 倍数法：EV 类倍数（营收、EBITDA、EBIT 这几样）算出来的是企业价值，要减净债务才是股东的；市盈率、市净率、市现率类算出来的直接是股东的。
  · 现金流折现：10 年两段——前 5 年按增长率涨，第 6~10 年每年线性降到永续增长率，第 10 年以后按永续增长算终值；年末折现。
    区间的两头各只挪一档：偏保守 = 增长率 −2 个点、折现率 +1 个点；偏乐观 = 增长率 +2 个点、折现率 −1 个点；永续增长率不动。
    高的一头超过低的一头两倍，就收窄成增长率 ±1、折现率 ±0.5 再报，并写明。
  · 每股 = 股东价值 ÷ 总股数。不编数，不补零。
"""
import json, os, sys

# 平铺版：K 由同一个文件里的盒子提供

cv_UNITS = {"美元": 1.0, "usd": 1.0, "千美元": 1e3, "百万美元": 1e6, "million": 1e6, "m": 1e6, "亿美元": 1e8, "十亿美元": 1e9, "billion": 1e9, "b": 1e9}
cv_SH_UNITS = {"股": 1.0, "千股": 1e3, "百万股": 1e6, "million": 1e6, "m": 1e6, "亿股": 1e8, "十亿股": 1e9, "billion": 1e9, "b": 1e9}
cv_EV_METRICS = {"revenue", "ebitda", "ebit"}
cv_NAMES = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA（还没扣利息、税和折旧时赚的钱）", "ebit": "EBIT（息税前利润）",
         "fcf": "自由现金流", "book_value": "股东权益（账面净资产）"}
cv_SHORT = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA", "ebit": "EBIT", "fcf": "自由现金流", "book_value": "账面净资产"}
cv_MULT_NAME = {"revenue": "企业价值 ÷ 营收", "ebitda": "企业价值 ÷ EBITDA", "ebit": "企业价值 ÷ EBIT", "net_income": "市盈率", "eps": "市盈率", "fcf": "市值 ÷ 自由现金流", "book_value": "市净率"}
cv_TOOLS = {"ratios": ["估值指标", "指标", "市盈率", "pe", "ps", "peg", "ratio"], "multiples": ["倍数法", "倍数", "同行倍数", "可比公司", "multiple", "comps"],
         "sotp": ["分拆", "分部", "分部估值", "分拆估值", "sum of the parts", "sum-of-the-parts"], "dcf": ["现金流折现", "折现", "内在价值", "dcf"]}


# ---------------------------------------------------------------- 小工具
def cv_r2(x):
    return None if x is None else round(float(x), 2)


def cv__num(p, k):
    v = p.get(k)
    if v is None or v == "":
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def cv__money(x):
    """金额（美元）→ 大白话：亿美元 / 万美元 / 美元。"""
    if x is None:
        return "—"
    s = "-" if x < 0 else ""; a = abs(x)
    if a >= 1e8:
        return "%s%s 亿美元" % (s, "{:,.1f}".format(a / 1e8))
    if a >= 1e4:
        return "%s%s 万美元" % (s, "{:,.1f}".format(a / 1e4))
    return "%s%s 美元" % (s, "{:,.2f}".format(a))


def cv__ps(x):
    return "—" if x is None else ("-$%s" % "{:,.2f}".format(-x) if x < 0 else "${:,.2f}".format(x))


def cv__pct(x):
    return "—" if x is None else "%s%%" % cv_r2(x)


def cv__med(v):
    v = sorted(v); n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def cv__q(v, q):
    """线性插值分位数（固定算法，和 numpy 默认一样）。"""
    v = sorted(v); pos = (len(v) - 1) * q; lo = int(pos); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def cv__three(d):
    """从 low/mid/high 或 peers 取三档倍数。返回 (低, 中, 高, 说明) 或 (None, None, None, 缺什么)。"""
    if d.get("peers"):
        vals = []; names = []
        for x in d["peers"]:
            if isinstance(x, dict):
                m = cv__num(x, "multiple")
                if m is not None and m > 0:
                    vals.append(m); names.append("%s %s 倍" % (x.get("name", "?"), cv_r2(m)))
            else:
                try:
                    m = float(x)
                    if m > 0:
                        vals.append(m); names.append("%s 倍" % cv_r2(m))
                except (TypeError, ValueError):
                    pass
        if not vals:
            return None, None, None, "同行倍数（peers）里没有能用的正数"
        if len(vals) >= 4:
            return cv__q(vals, 0.25), cv__med(vals), cv__q(vals, 0.75), "同行 %d 家（%s），低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位" % (len(vals), "、".join(names))
        return min(vals), cv__med(vals), max(vals), "同行 %d 家（%s），低 = 最小、中 = 中位数、高 = 最大（不到 4 家，只能这样取）" % (len(vals), "、".join(names))
    lo, mi, hi = cv__num(d, "low"), cv__num(d, "mid"), cv__num(d, "high")
    if lo is None and mi is None and hi is None:
        return None, None, None, "同行倍数（low / mid / high 或 peers）"
    have = [x for x in (lo, mi, hi) if x is not None]
    if mi is None:
        mi = cv__med(have)
    lo = lo if lo is not None else min(have); hi = hi if hi is not None else max(have)
    lo, mi, hi = sorted([lo, mi, hi])
    return lo, mi, hi, "你给的三档倍数"


class cv_Fin:
    """把传进来的财务数统一成美元、股。"""
    def __init__(self, p, price, date):
        u = str(p.get("unit") or "美元").strip().lower(); su = str(p.get("shares_unit") or "股").strip().lower()
        self.mul = cv_UNITS.get(u) or cv_UNITS.get(str(p.get("unit") or "美元").strip()); self.smul = cv_SH_UNITS.get(su) or cv_SH_UNITS.get(str(p.get("shares_unit") or "股").strip())
        self.bad_unit = []
        if self.mul is None:
            self.bad_unit.append("unit「%s」认不出（只认 美元 / 千美元 / 百万美元 / 亿美元）" % p.get("unit")); self.mul = 1.0
        if self.smul is None:
            self.bad_unit.append("shares_unit「%s」认不出（只认 股 / 千股 / 百万股 / 亿股）" % p.get("shares_unit")); self.smul = 1.0
        self.p = p; self.price = price; self.date = date
        g = lambda k: (cv__num(p, k) * self.mul) if cv__num(p, k) is not None else None
        self.revenue, self.net_income, self.ebitda, self.ebit, self.book, self.fcf = g("revenue"), g("net_income"), g("ebitda"), g("ebit"), g("book_value"), g("fcf")
        self.ocf, self.capex, self.debt, self.cash, self.net_debt_in = g("operating_cf"), g("capex"), g("debt"), g("cash"), g("net_debt")
        self.shares = cv__num(p, "shares") * self.smul if cv__num(p, "shares") is not None else None
        self.eps, self.dps, self.growth = cv__num(p, "eps"), cv__num(p, "dps"), cv__num(p, "growth_pct")
        self.notes = {}; self.fcf_src = "你给的自由现金流"
        if self.fcf is None and self.ocf is not None and self.capex is not None:
            self.fcf = self.ocf - abs(self.capex); self.fcf_src = "经营现金流 %s − 资本开支 %s" % (cv__money(self.ocf), cv__money(abs(self.capex))); self.notes["fcf"] = "自由现金流用「经营现金流 − 资本开支」算的"
        if self.eps is None and self.net_income is not None and self.shares:
            self.eps = self.net_income / self.shares; self.notes["eps"] = "每股收益用「净利润 ÷ 总股数」算的"
        if self.net_income is None and self.eps is not None and self.shares:
            self.net_income = self.eps * self.shares; self.notes["net_income"] = "净利润用「每股收益 × 总股数」算的"

    def net_debt(self):
        if self.net_debt_in is not None:
            return self.net_debt_in, "你给的净债务"
        if self.debt is not None and self.cash is not None:
            return self.debt - self.cash, "有息负债 − 现金"
        if self.debt is not None:
            return self.debt, "只给了负债、没给现金，按现金为 0 算（偏保守）"
        if self.cash is not None:
            return -self.cash, "只给了现金、没给负债，按负债为 0 算（偏乐观）"
        return None, None

    def mcap(self):
        return self.price * self.shares if (self.price and self.shares) else None

    def metric(self, m):
        return {"revenue": self.revenue, "net_income": self.net_income, "eps": self.eps, "ebitda": self.ebitda, "ebit": self.ebit, "fcf": self.fcf, "book_value": self.book}.get(m)


def cv__nd_say(nd, how=None):
    """净债务的大白话：正的说「减净债务」，负的说「公司有净现金，加回来」。"""
    if nd is None:
        return ""
    if nd < 0:
        return "公司有净现金 %s，加回来%s" % (cv__money(-nd), "（%s）" % how if how else "")
    if nd == 0:
        return "净债务按 0 算%s" % ("（%s）" % how if how else "")
    return "再减净债务 %s%s" % (cv__money(nd), "（%s）" % how if how else "")


def cv__too_far(price, mid):
    """现价离中档超过 3 倍（高或低）：这个数用来乘倍数不合适。"""
    if not price or not mid or mid <= 0:
        return ""
    if price / mid > 3 or mid / price > 3:
        return "现价和这个中档差了 %s 倍，说明用的这个数对这家公司太%s，拿它乘同行倍数不适合，换营收（市销率）试试。" % (cv_r2(max(price / mid, mid / price)), "小" if price > mid else "大")
    return ""


def cv__intro(f):
    s = ""
    if f.date:
        s += "（按 %s 的数）" % f.date
    return s


# ---------------------------------------------------------------- 1. 估值指标
def cv_v_ratios(f):
    mc = f.mcap(); nd, ndw = f.net_debt(); ev = mc + nd if (mc is not None and nd is not None) else None
    out = {}; zh = []; miss = []
    def put(k, v, z):
        if v is not None:
            out[k] = cv_r2(v); zh.append(z)
    if f.price is None:
        miss.append("现价（price，或者给日线）")
    if f.shares is None:
        miss.append("总股数（shares）")
    pe = f.price / f.eps if (f.price and f.eps and f.eps > 0) else None
    if f.price and f.eps is not None and f.eps <= 0:
        zh.append("每股收益是 %s，亏损时市盈率没有意义，不算" % cv__ps(f.eps))
    put("市盈率", pe, "市盈率 %s 倍（现价 %s ÷ 每股收益 %s）" % (cv_r2(pe), cv__ps(f.price), cv__ps(f.eps)) if pe else "")
    ps = mc / f.revenue if (mc and f.revenue and f.revenue > 0) else None
    put("市销率", ps, "市销率 %s 倍（市值 %s ÷ 营收 %s）" % (cv_r2(ps), cv__money(mc), cv__money(f.revenue)) if ps else "")
    pb = mc / f.book if (mc and f.book and f.book > 0) else None
    if mc and f.book is not None and f.book <= 0:
        zh.append("股东权益是负的（%s），市净率没有意义，不算" % cv__money(f.book))
    put("市净率", pb, "市净率 %s 倍（市值 ÷ 股东权益 %s）" % (cv_r2(pb), cv__money(f.book)) if pb else "")
    eve = ev / f.ebitda if (ev and f.ebitda and f.ebitda > 0) else None
    put("企业价值倍数（企业价值 ÷ EBITDA）", eve, "企业价值 ÷ EBITDA %s 倍（企业价值 %s = 市值%s）" % (cv_r2(eve), cv__money(ev), (" + 净债务 %s" % cv__money(nd)) if nd >= 0 else (" − 净现金 %s" % cv__money(-nd))) if eve else "")
    evs = ev / f.revenue if (ev and f.revenue and f.revenue > 0) else None
    put("企业价值 ÷ 营收", evs, "企业价值 ÷ 营收 %s 倍" % cv_r2(evs) if evs else "")
    fy = f.fcf / mc * 100 if (mc and f.fcf is not None) else None
    put("自由现金流收益率（%）", fy, "自由现金流收益率 %s%%（自由现金流 %s ÷ 市值）" % (cv_r2(fy), cv__money(f.fcf)) if fy is not None else "")
    dy = f.dps / f.price * 100 if (f.price and f.dps is not None) else None
    put("股息率（%）", dy, "股息率 %s%%" % cv_r2(dy) if dy is not None else "")
    peg = pe / f.growth if (pe and f.growth and f.growth > 0) else None
    if pe and (f.growth is None):
        miss.append("增长率（growth_pct，算 PEG 用）")
    elif pe and f.growth is not None and f.growth <= 0:
        zh.append("增长率是 %s%%，不增长时 PEG 没有意义，不算" % cv_r2(f.growth))
    put("PEG", peg, "PEG %s（市盈率 ÷ 增长率 %s%%，越低越便宜；基本面卡的 GARP 打法要 0.5~1.5）" % (cv_r2(peg), cv_r2(f.growth)) if peg else "")
    if mc:
        out["市值"] = cv_r2(mc)
    if ev:
        out["企业价值"] = cv_r2(ev); out["净债务怎么算的"] = ndw
    for k, nm in (("eps", "每股收益或净利润"), ("revenue", "营收"), ("book_value", "股东权益"), ("ebitda", "EBITDA"), ("fcf", "自由现金流")):
        if f.metric(k) is None and nm not in miss:
            miss.append(nm)
    if nd is None and f.ebitda is not None:
        miss.append("负债和现金（debt、cash，或 net_debt），算企业价值用")
    zh = [z for z in zh if z]
    if not zh:
        return None, "估值指标一样都算不出来：缺 %s。" % "、".join(miss), miss
    text = "估值指标%s：%s。" % (cv__intro(f), "；".join(zh))
    if miss:
        text += "没算的：缺 %s。" % "、".join(dict.fromkeys(miss))
    out["缺的数"] = list(dict.fromkeys(miss))
    return out, text, miss


# ---------------------------------------------------------------- 2. 倍数法
def cv__from_multiple(f, metric, val, lo, mi, hi, nd):
    """返回三档的（股东价值, 每股）以及是不是 EV 类。"""
    ev_kind = metric in cv_EV_METRICS
    if metric == "eps":
        vals = [val * m for m in (lo, mi, hi)]
        return [(v * f.shares if f.shares else None, v) for v in vals], False
    eq = []
    for m in (lo, mi, hi):
        v = val * m
        if ev_kind:
            v = v - nd
        eq.append((v, v / f.shares if f.shares else None))
    return eq, ev_kind


def cv_v_multiples(f):
    p = f.p; metric = str(p.get("metric") or "").strip().lower()
    alias = {"营收": "revenue", "收入": "revenue", "sales": "revenue", "净利润": "net_income", "利润": "net_income", "每股收益": "eps", "ebitda": "ebitda", "ebit": "ebit",
             "自由现金流": "fcf", "净资产": "book_value", "股东权益": "book_value", "pe": "net_income", "市盈率": "net_income", "ps": "revenue", "市销率": "revenue", "pb": "book_value", "市净率": "book_value"}
    metric = alias.get(metric, metric)
    if metric not in cv_NAMES:
        return None, "倍数法要说清用哪个数乘倍数（metric）：营收、净利润、每股收益、EBITDA、EBIT、自由现金流、股东权益 选一个。", ["metric"]
    val = cv__num(p, "metric_value")
    val = val * (1 if metric == "eps" else f.mul) if val is not None else f.metric(metric)
    if val is None:
        return None, "倍数法要用%s，但没传这个数（%s）。" % (cv_NAMES[metric], metric), [metric]
    if val <= 0:
        return None, "%s是 %s，不是正数，乘倍数没有意义。换一个数（比如亏损的公司用营收 × 市销率）。" % (cv_SHORT[metric], cv__money(val) if metric != "eps" else cv__ps(val)), [metric]
    lo, mi, hi, how = cv__three(p)
    if lo is None:
        return None, "倍数法缺%s。" % how, ["low/mid/high 或 peers"]
    nd, ndw = f.net_debt(); miss = []
    if metric in cv_EV_METRICS and nd is None:
        nd = 0.0; ndw = "没给负债和现金，按净债务为 0 算（写明：这样算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")
    if not f.shares and metric != "eps":
        miss.append("总股数（算每股用）")
    eq, ev_kind = cv__from_multiple(f, metric, val, lo, mi, hi, nd or 0.0)
    rows = [{"档": t, "倍数": cv_r2(m), "股东价值": cv_r2(e), "每股": cv_r2(s)} for t, m, (e, s) in zip(("低", "中", "高"), (lo, mi, hi), eq)]
    out = {"用的数": cv_SHORT[metric], "这个数是": cv_r2(val), "倍数是": cv_MULT_NAME[metric], "倍数怎么取的": how, "三档": rows}
    if ev_kind:
        out["净债务"] = cv_r2(nd); out["净债务怎么算的"] = ndw
    per = [s for _, s in eq]
    text = "倍数法%s：%s %s × %s（%s）三档 %s / %s / %s 倍" % (cv__intro(f), cv_SHORT[metric], cv__money(val) if metric != "eps" else cv__ps(val), cv_MULT_NAME[metric], how, cv_r2(lo), cv_r2(mi), cv_r2(hi))
    if ev_kind:
        text += "，算出来是企业价值，%s，才是股东的" % cv__nd_say(nd, ndw)
    if per[1] is not None:
        text += "。每股大约 %s（中档），区间 %s 到 %s" % (cv__ps(per[1]), cv__ps(per[0]), cv__ps(per[2]))
        if f.price:
            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % cv_r2(d)
            text += "；现价 %s，比中档%s %s%%。%s" % (cv__ps(f.price), "高" if d > 0 else "低", cv_r2(abs(d)), cv__too_far(f.price, per[1]))
    else:
        text += "。股东价值大约 %s（中档），区间 %s 到 %s" % (cv__money(eq[1][0]), cv__money(eq[0][0]), cv__money(eq[2][0]))
    text = text.rstrip("。") + "。这是「按这组同行倍数」算出来的区间，倍数换了区间就跟着变，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(miss)
    out["缺的数"] = miss
    return out, text, miss


# ---------------------------------------------------------------- 3. 分拆 / 分部
def cv_v_sotp(f):
    p = f.p; segs = p.get("segments") or []
    if not isinstance(segs, list) or not segs:
        return None, "分拆估值要传 segments：每一块的名字、用哪个数（营收 / EBITDA / 净利润……）、这个数是多少、同行倍数三档。", ["segments"]
    rows = []; tot = [0.0, 0.0, 0.0]; miss = []; seg_nd = 0.0; texts = []; mids = []
    for s in segs:
        nm = str(s.get("name") or "第 %d 块" % (len(rows) + 1)); m = str(s.get("metric") or "").strip().lower()
        m = {"营收": "revenue", "收入": "revenue", "净利润": "net_income", "利润": "net_income", "自由现金流": "fcf"}.get(m, m)
        val = cv__num(s, "value")
        if m not in cv_NAMES or m == "eps" or val is None:
            miss.append("「%s」的 metric 或 value" % nm); continue
        val *= f.mul; lo, mi, hi, how = cv__three(s)
        if lo is None:
            miss.append("「%s」的同行倍数" % nm); continue
        if val <= 0:
            miss.append("「%s」的%s是负的，不能乘倍数（换营收试）" % (nm, cv_SHORT[m])); continue
        ev_kind = m in cv_EV_METRICS; snd = cv__num(s, "net_debt")
        snd = snd * f.mul if snd is not None else 0.0; seg_nd += snd
        vals = [val * x - (snd if ev_kind else 0.0) for x in (lo, mi, hi)]
        for k in range(3):
            tot[k] += vals[k]
        mids.append(mi)
        rows.append({"哪一块": nm, "用的数": cv_SHORT[m], "这个数是": cv_r2(val), "倍数": "%s / %s / %s（%s）" % (cv_r2(lo), cv_r2(mi), cv_r2(hi), cv_MULT_NAME[m]), "倍数怎么取的": how,
                     "这一块带走的净债务": cv_r2(snd) if snd else 0, "值（低 / 中 / 高）": [cv_r2(v) for v in vals], "算的是": "企业价值减掉自己带走的债" if ev_kind else "股东价值"})
        texts.append("%s：%s %s × %s~%s 倍 = %s 到 %s（中档 %s）" % (nm, cv_SHORT[m], cv__money(val), cv_r2(lo), cv_r2(hi), cv__money(vals[0]), cv__money(vals[2]), cv__money(vals[1])))
    if not rows:
        return None, "分拆估值一块都算不了：缺 %s。" % "、".join(miss), miss
    # 总部成本
    cc = cv__num(p, "corporate_cost"); cm = cv__num(p, "corporate_multiple")
    if cc is not None:
        cc *= f.mul; cm = cm if cm is not None else sum(mids) / len(mids); ded = abs(cc) * cm
        tot = [t - ded for t in tot]; cc_txt = "总部每年成本 %s × %s 倍 = 扣 %s" % (cv__money(abs(cc)), cv_r2(cm), cv__money(ded))
    else:
        cc_txt = "没给总部成本，没扣（真分拆以后各家要自己养总部，这一块会让价值偏高一点）"
    # 总部留下的净债务
    pnd = cv__num(p, "parent_net_debt")
    if pnd is not None:
        pnd *= f.mul; pnd_w = "你给的留在总部的净债务"
    else:
        nd, ndw = f.net_debt()
        if nd is None:
            pnd = 0.0; pnd_w = "没给负债和现金，按 0 算（写明：结果偏高）"; miss.append("负债和现金（或 parent_net_debt）")
        else:
            pnd = nd - seg_nd; pnd_w = ("公司净债务（%s）减掉各块已经带走的 %s" % (ndw, cv__money(seg_nd))) if seg_nd else "各块没单独带走债务，公司净债务（%s）全算在总部" % ndw
    disc = cv__num(p, "holding_discount_pct") or 0.0
    eq = [(t - pnd) * (1 - disc / 100.0) for t in tot]
    per = [e / f.shares if f.shares else None for e in eq]
    out = {"每一块": rows, "总部成本": cc_txt, "留在总部的净债务": cv_r2(pnd), "净债务怎么算的": pnd_w, "打的折扣": "%s%%" % cv_r2(disc),
           "加总后的股东价值（低 / 中 / 高）": [cv_r2(e) for e in eq], "每股（低 / 中 / 高）": [cv_r2(x) for x in per]}
    text = "分拆估值%s：每一块各自按同行倍数算再加总。%s。%s；留在总部的那部分：%s%s。合起来股东价值 %s（中档），区间 %s 到 %s" % (
        cv__intro(f), "；".join(texts), cc_txt, cv__nd_say(pnd, pnd_w), "，再打 %s%% 的折扣" % cv_r2(disc) if disc else "", cv__money(eq[1]), cv__money(eq[0]), cv__money(eq[2]))
    if per[1] is not None:
        text += "，每股 %s（%s 到 %s）" % (cv__ps(per[1]), cv__ps(per[0]), cv__ps(per[2]))
        if f.price:
            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % cv_r2(d)
            text += "；现价 %s，比中档%s %s%%。%s" % (cv__ps(f.price), "高" if d > 0 else "低", cv_r2(abs(d)), cv__too_far(f.price, per[1]))
    else:
        miss.append("总股数（算每股用）")
    text = text.rstrip("。") + "。每一块的倍数换了，区间就跟着变；这是「按这组同行倍数」算出来的，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(dict.fromkeys(miss))
    out["缺的数"] = list(dict.fromkeys(miss))
    return out, text, miss


# ---------------------------------------------------------------- 4. 简化现金流折现
def cv__dcf_value(fcf0, g, r, gt, years=10, hi_years=5):
    """10 年两段：前 hi_years 年按 g，之后线性降到 gt；年末折现；第 10 年后按 gt 算终值。g、r、gt 都是小数。"""
    pv = 0.0; cf = fcf0
    for t in range(1, years + 1):
        gr = g if t <= hi_years else g + (gt - g) * (t - hi_years) / float(years - hi_years)
        cf = cf * (1 + gr); pv += cf / (1 + r) ** t
    tv = cf * (1 + gt) / (r - gt)
    return pv + tv / (1 + r) ** years, tv / (1 + r) ** years


def cv_v_dcf(f):
    p = f.p; miss = []; notes = []
    fcf = f.fcf; src = f.fcf_src
    if fcf is None and f.revenue is not None and cv__num(p, "fcf_margin_pct") is not None:
        fcf = f.revenue * cv__num(p, "fcf_margin_pct") / 100.0; src = "营收 %s × 自由现金流率 %s%%" % (cv__money(f.revenue), cv_r2(cv__num(p, "fcf_margin_pct")))
    if fcf is None:
        return None, "现金流折现缺起点：要传最近一年的自由现金流（fcf，或者经营现金流 operating_cf 和资本开支 capex），或者营收加自由现金流率（fcf_margin_pct）。", ["fcf"]
    if fcf <= 0:
        return None, "最近一年自由现金流是 %s，不是正的，拿它往后滚没有意义。这种公司改用倍数法（比如营收 × 同行市销率），或者先估几年后正常的现金流再折现。" % cv__money(fcf), ["正的自由现金流"]
    # 增长率
    g = f.growth; gsrc = "你给的"
    if g is None:
        hist = p.get("revenue_hist") or p.get("fcf_hist"); hname = "营收" if p.get("revenue_hist") else "自由现金流"
        try:
            hist = [float(x) for x in (hist or [])]
        except (TypeError, ValueError):
            hist = []
        if len(hist) >= 2 and hist[-1] > 0 and hist[max(0, len(hist) - 4)] > 0:
            a = hist[max(0, len(hist) - 4)]; n = len(hist) - 1 - max(0, len(hist) - 4); raw = ((hist[-1] / a) ** (1.0 / n) - 1) * 100
            g = min(15.0, max(0.0, raw)); gsrc = "过去 %d 年%s每年平均%s %s%%%s" % (n, hname, "涨" if raw >= 0 else "跌", cv_r2(abs(raw)), "，按规矩夹到 0%%~15%% 之间，取 %s%%" % cv_r2(g) if g != raw else "，直接用")
        else:
            g = 5.0; gsrc = "没给增长率，也没给过去几年的数，先按 5% 算（这是占位，不是这家公司的数，你有自己的判断就传 growth_pct）"; miss.append("增长率（growth_pct）")
    r = cv__num(p, "discount_pct"); rsrc = "你给的"
    if r is None:
        r = 9.0; rsrc = "默认值：美股大公司常用 8%~10%，取中间；没按这家公司单独算资本成本，你有自己的数可以换"
    gt = cv__num(p, "terminal_pct"); gtsrc = "你给的"
    if gt is None:
        gt = 2.5; gtsrc = "默认值，大致是长期经济增速"
    if r - 1 <= gt + 0.5:
        return None, "折现率 %s%% 太接近永续增长率 %s%%（要至少高出 1.5 个点），终值会算爆。把折现率调高或永续增长率调低再算。" % (cv_r2(r), cv_r2(gt)), ["discount_pct / terminal_pct"]
    ftype = str(p.get("fcf_type") or "FCFF").upper()
    nd, ndw = f.net_debt()
    if ftype == "FCFF":
        if nd is None:
            nd = 0.0; ndw = "没给负债和现金，按 0 算（写明：算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")
    else:
        nd = 0.0; ndw = "用的是股东自由现金流，不用再减债"
    if not f.shares:
        miss.append("总股数（算每股用）")

    def per(gg, rr):
        v, tvpv = cv__dcf_value(fcf, gg / 100.0, rr / 100.0, gt / 100.0); eq = v - nd
        return eq, (eq / f.shares if f.shares else None), tvpv / v if v else None
    gs = [g - 2, g, g + 2]; rs = [r + 1, r, r - 1]
    table = []
    for gg in gs:
        row = {"前 5 年增长": "%s%%" % cv_r2(gg)}
        for rr in rs:
            eq, ps_, _ = per(gg, rr); row["折现率 %s%%" % cv_r2(rr)] = cv_r2(ps_) if ps_ is not None else cv_r2(eq)
        table.append(row)
    base_eq, base_ps, tvshare = per(g, r)
    lo_eq, lo_ps, _ = per(g - 2, r + 1); hi_eq, hi_ps, _ = per(g + 2, r - 1); narrowed = False
    if lo_eq > 0 and hi_eq > 2 * lo_eq:
        lo_eq, lo_ps, _ = per(g - 1, r + 0.5); hi_eq, hi_ps, _ = per(g + 1, r - 0.5); narrowed = True
    unit = "每股" if f.shares else "股东价值"
    show = (lambda x: cv__ps(x)) if f.shares else (lambda x: cv__money(x))
    b, lo_, hi_ = (base_ps, lo_ps, hi_ps) if f.shares else (base_eq, lo_eq, hi_eq)
    out = {"起点自由现金流": cv_r2(fcf), "起点怎么来的": src, "前 5 年增长率（%）": cv_r2(g), "增长率怎么取的": gsrc, "折现率（%）": cv_r2(r), "折现率怎么取的": rsrc,
           "永续增长率（%）": cv_r2(gt), "永续增长率怎么取的": gtsrc, "自由现金流口径": ftype, "净债务": cv_r2(nd), "净债务怎么算的": ndw,
           "基准值（%s）" % unit: cv_r2(b), "区间（%s）" % unit: [cv_r2(lo_), cv_r2(hi_)], "区间收窄过": narrowed, "终值占基准的比例（%）": cv_r2(tvshare * 100) if tvshare else None,
           "三档增长 × 三档折现（%s）" % unit: table}
    text = "现金流折现%s：基准值%s %s（前 5 年每年增长 %s%%、折现率 %s%%、永续增长 %s%%）。" % (cv__intro(f), unit, show(b), cv_r2(g), cv_r2(r), cv_r2(gt))
    if narrowed:
        text += "区间 %s 到 %s（两头原本按增长 ±2 个点、折现率 ±1 个点算，高的一头超过低的两倍，收窄成增长 ±1、折现率 ±0.5：偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%）。" % (
            show(lo_), show(hi_), cv_r2(g - 1), cv_r2(r + 0.5), cv_r2(g + 1), cv_r2(r - 0.5))
    else:
        text += "区间 %s 到 %s（偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%；永续增长不动）。" % (show(lo_), show(hi_), cv_r2(g - 2), cv_r2(r + 1), cv_r2(g + 2), cv_r2(r - 1))
    text += "最要紧的三个假设：① 起点自由现金流 %s（%s）；② 前 5 年增长 %s%%（%s）；③ 折现率 %s%%（%s）。" % (cv__money(fcf), src, cv_r2(g), gsrc, cv_r2(r), rsrc)
    if ftype == "FCFF" and nd:
        text += "折出来的是企业价值，%s，才是股东的。" % cv__nd_say(nd)
    if tvshare:
        text += "终值占了基准值的 %s%%，所以永续那一段的假设很要紧。" % cv_r2(tvshare * 100)
    # 反算现价押了多少增长
    if f.price and f.shares:
        target = f.price * f.shares + nd
        lo_g, hi_g = -20.0, 60.0
        if cv__dcf_value(fcf, lo_g / 100, r / 100, gt / 100)[0] <= target <= cv__dcf_value(fcf, hi_g / 100, r / 100, gt / 100)[0]:
            for _ in range(60):
                mid = (lo_g + hi_g) / 2.0
                if cv__dcf_value(fcf, mid / 100, r / 100, gt / 100)[0] < target:
                    lo_g = mid
                else:
                    hi_g = mid
            ig = (lo_g + hi_g) / 2.0; out["现价隐含的前 5 年增长（%）"] = cv_r2(ig)
        else:
            ig = None
        d = (f.price / base_ps - 1) * 100; out["现价比基准"] = "%s%%" % cv_r2(d)
        text += "现价 %s，比这个基准%s %s%%。" % (cv__ps(f.price), "高" if d > 0 else "低", cv_r2(abs(d)))
        if abs(d) > 30:
            text += "这不等于它%s：说明市场押的增长比我这组假设%s，" % ("贵了" if d > 0 else "便宜了", "高" if d > 0 else "低")
            text += ("在同样的折现率下，大约要前 5 年每年增长 %s%% 才撑得住现价。" % cv_r2(ig)) if ig is not None else "差得太远，前 5 年增长在 −20%~60% 之间都撑不住现价。"
        elif ig is not None:
            text += "同样的折现率下，现价大约对应前 5 年每年增长 %s%%。" % cv_r2(ig)
    text += "这是「按这三个假设算出来的区间」，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(miss)
    out["缺的数"] = miss
    return out, text, miss


# ---------------------------------------------------------------- 入口
cv_KOUJING = {
    "ratios": "口径：市值 = 现价 × 总股数；企业价值 = 市值 + 净债务（有息负债 − 现金）；亏损、净资产为负、不增长时对应的倍数不算。",
    "multiples": "口径：营收、EBITDA、EBIT 乘出来的是企业价值，要减净债务才是股东的；净利润、每股收益、自由现金流、净资产乘出来的直接是股东的；同行 ≥ 4 家取第 25 百分位 / 中位数 / 第 75 百分位。",
    "sotp": "口径：每一块按自己的数 × 同行倍数算；EV 类倍数要减掉这一块带走的债；加总后扣总部成本、减留在总部的净债务，再除以总股数。",
    "dcf": "口径：10 年两段（前 5 年按增长率，第 6~10 年线性降到永续增长率），年末折现，第 10 年后按永续增长算终值；企业自由现金流要减净债务；区间两头各只挪一档。",
}
cv_FN = {"ratios": cv_v_ratios, "multiples": cv_v_multiples, "sotp": cv_v_sotp, "dcf": cv_v_dcf}
cv_ZH = {"ratios": "估值指标", "multiples": "倍数法", "sotp": "分拆 / 分部估值", "dcf": "现金流折现"}


def cv__find(t):
    t = str(t or "").strip().lower()
    if t in cv_FN:
        return t
    for k, al in cv_TOOLS.items():
        if t in [a.lower() for a in al]:
            return k
    for k, al in cv_TOOLS.items():
        if any(a.lower() in t or (t and t in a.lower()) for a in al):
            return k
    return None


cv_KNOWN = {"tool", "method", "price", "shares", "shares_unit", "unit", "revenue", "net_income", "ebitda", "ebit", "book_value", "fcf", "operating_cf", "capex", "debt", "cash",
         "net_debt", "eps", "dps", "growth_pct", "as_of", "metric", "metric_value", "low", "mid", "high", "peers", "segments", "corporate_cost", "corporate_multiple",
         "parent_net_debt", "holding_discount_pct", "fcf_margin_pct", "fcf_type", "revenue_hist", "fcf_hist", "discount_pct", "terminal_pct"}
cv_SEG_KNOWN = {"name", "metric", "value", "low", "mid", "high", "peers", "net_debt"}
cv_EXAMPLE = {"tool": "multiples", "metric": "net_income", "net_income": 7.7, "unit": "十亿美元", "shares": 4.32, "shares_unit": "十亿股", "peers": [22, 24, 26, 28], "debt": 42.8, "cash": 8.1}
cv_TAG = "以上由固定脚本计算，同样的问题每次结果相同。"
cv_TAG_EN = "Calculated by a fixed script; the same question always gives the same result."


def cv__check_names(p):
    bad = sorted(k for k in p if k not in cv_KNOWN)
    for s in p.get("segments") or []:
        if isinstance(s, dict):
            bad += ["segments 里的 %s" % k for k in sorted(s) if k not in cv_SEG_KNOWN]
    for x in p.get("peers") or []:
        if isinstance(x, dict):
            bad += ["peers 里的 %s" % k for k in sorted(x) if k not in ("name", "multiple")]
    return bad


def cv__main(data, params=None):
    p = K._as_params(params)
    bad = cv__check_names(p)
    if bad:
        return {"error": "有认不出的参数名：%s" % "、".join(bad), "认得的参数名": sorted(cv_KNOWN), "segments 每一块认得的": sorted(cv_SEG_KNOWN),
                "一个正确的例子": cv_EXAMPLE, "怎么办": "把参数名改对重调（比如增长率是 growth_pct，单位是 %；折现率是 discount_pct）。不要换个名字猜，也不要自己现算。"}
    key = cv__find(p.get("tool") or p.get("method"))
    if not key:
        return {"error": "估值脚本里没有「%s」" % (p.get("tool") or ""), "能算的": [{"代号": k, "名字": cv_ZH[k]} for k in cv_FN],
                "怎么办": "tool 传 ratios（估值指标）、multiples（倍数法）、sotp（分拆 / 分部）、dcf（现金流折现）之一重调。"}
    price = cv__num(p, "price"); date = None; psrc = None
    if data:
        try:
            d = K._as_data(data)
            mk = (d or {}).get("market") or {}
            if mk.get("bars"):
                daily, _ = K.adjust_for_splits(mk["bars"], mk.get("actions"))
                if p.get("as_of"):
                    daily = [b for b in daily if b["date"][:10] <= str(p["as_of"])[:10]]
                if daily:
                    date = daily[-1]["date"][:10]
                    if price is None:
                        price = daily[-1]["close"]; psrc = "日线最后一根（%s）的收盘价" % date
        except Exception:
            pass
    if date is None and p.get("as_of"):
        date = str(p["as_of"])[:10]
    if price is not None and psrc is None:
        psrc = "你给的现价"
    f = cv_Fin(p, price, date)
    out, text, miss = cv_FN[key](f)
    if f.bad_unit:
        text += "注意：" + "；".join(f.bad_unit) + "，这里按美元、股算的，单位不对的话结果差几个数量级。"
    use = {"ratios": ("fcf", "eps", "net_income"), "dcf": (), "multiples": (str(p.get("metric") or "").lower(),), "sotp": ()}[key]
    nts = [v for k, v in f.notes.items() if k in use]
    if nts:
        text += "（" + "；".join(nts) + "。）"
    if out is None:
        return {"error": "%s算不了" % cv_ZH[key], "工具": cv_ZH[key], "原因": text, "缺的数": miss, "怎么办": "把缺的数补上重调；拿不到就照实告诉用户缺什么，不要自己编一个数。"}
    if price is not None:
        out["现价"] = cv_r2(price); out["现价从哪来"] = psrc
    if date:
        out["日期"] = date
    text += cv_KOUJING[key] + cv_TAG
    en = cv__english(key, out, f) + " " + cv_TAG_EN
    return {"工具": cv_ZH[key], "算出来的": out, "中文": text, "English": en}


def cv__english(key, out, f):
    if key == "ratios":
        parts = ["%s %s" % (k, v) for k, v in out.items() if k in ("市盈率", "市销率", "市净率", "PEG")]
        m = {"市盈率": "P/E", "市销率": "P/S", "市净率": "P/B", "PEG": "PEG"}
        return "Valuation ratios: " + ", ".join("%s %s" % (m[k], out[k]) for k in ("市盈率", "市销率", "市净率", "PEG") if k in out) + "."
    if key == "multiples":
        rows = out["三档"]
        return "Multiples: %s x %s / %s / %s gives %s per share (low / mid / high: %s / %s / %s)." % (out["用的数"], rows[0]["倍数"], rows[1]["倍数"], rows[2]["倍数"], rows[1]["每股"], rows[0]["每股"], rows[1]["每股"], rows[2]["每股"])
    if key == "sotp":
        return "Sum of the parts: equity value %s (low %s, high %s); per share %s." % tuple([out["加总后的股东价值（低 / 中 / 高）"][1], out["加总后的股东价值（低 / 中 / 高）"][0], out["加总后的股东价值（低 / 中 / 高）"][2], out["每股（低 / 中 / 高）"][1]])
    k = [x for x in out if x.startswith("基准值")][0]; k2 = [x for x in out if x.startswith("区间（")][0]
    return "DCF: base value %s (range %s to %s) at %s%% growth for 5 years, %s%% discount rate, %s%% terminal growth. A range from these assumptions, not a price target." % (
        out[k], out[k2][0], out[k2][1], out["前 5 年增长率（%）"], out["折现率（%）"], out["永续增长率（%）"])


def cv_main(data=None, params=None):
    try:
        return cv__main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实告诉用户这次没算出来，不要自己现算。"}




main = cv_main


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
