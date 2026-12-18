# -*- coding: utf-8 -*-
"""技术面工具成品（平铺版）= tool_calc + 6 份 tools_*.py + key_levels。

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（key_levels → kl_、tool_calc → tc_、tools_account → t1_、tools_entry_add → t2_、tools_intraday → t3_、tools_market → t4_、tools_patterns → t5_、tools_short → t6_），免得互相盖掉。
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py 673250369a90；probe/工具算_1213/tool_calc.py 670c2fb1e5c7；probe/工具算_1213/tools_account.py a89f0623898f；probe/工具算_1213/tools_entry_add.py 875b12a030b4；probe/工具算_1213/tools_intraday.py 8c2533e5ab4b；probe/工具算_1213/tools_market.py d30858d89b0b；probe/工具算_1213/tools_patterns.py e87d4d9ce8a9；probe/工具算_1213/tools_short.py 5a3d29d9ac0b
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
# tool_calc（主-策略）
# ======================================================================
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

# 平铺版：K 由同一个文件里的盒子提供


def tc_r2(x):
    return None if x is None else round(float(x), 2)


def tc__usd(x):
    return "${:,.2f}".format(x)


def tc__sma(c, n):
    return sum(c[-n:]) / n if len(c) >= n else None


def tc__atr(bars, n=14):
    return K.atr(bars, n)


def tc__since(bars, entry_date):
    """进场以来的那几根（含进场那天）。没给日期就只有最后一根。"""
    if not entry_date:
        return bars[-1:]
    seg = [b for b in bars if b["date"][:10] >= str(entry_date)[:10]]
    return seg or bars[-1:]


def tc__default_stop(bars, a, side):
    if side == "short":
        return max(b["high"] for b in bars[-10:]) + 0.5 * a
    return min(b["low"] for b in bars[-10:]) - 0.5 * a


def tc__shares(capital, risk_pct, per_share_risk):
    if not capital or not per_share_risk or per_share_risk <= 0:
        return None
    return int(float(capital) * float(risk_pct) / 100.0 / per_share_risk)


def tc__size_note(ctx, stop):
    """按「一笔最多亏本金的 x%」反推股数的那一句。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    d = abs(e - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it from this stop distance (rule: risk at most %s%% of the account per trade)." % rp
    n = tc__shares(cap, rp, d)
    afford = int(cap // e) if e > 0 else 0
    n2 = min(n, afford) if n is not None else None
    num = {"本金": cap, "一笔最多亏": tc_r2(cap * rp / 100.0), "每股风险": tc_r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": tc_r2(n2 * e / cap * 100) if n2 is not None and cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (
        tc__usd(cap), rp, tc__usd(cap * rp / 100.0), tc__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk per trade (%s): risk per share %s, buy %s shares, about %s%% of the account." % (
        tc__usd(cap), rp, tc__usd(cap * rp / 100.0), tc__usd(d), n2, num["占本金"])
    if n is not None and n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
        en += " (Risk allows %s shares but cash covers only %s.)" % (n, afford)
    return num, zh, en


# ---------------------------------------------------------------- 一、止损
def tc_stop_pct(ctx):
    e = ctx["entry"]; tiers = {"7%": tc_r2(e * 0.93), "8%": tc_r2(e * 0.92), "5%（相邻档）": tc_r2(e * 0.95), "10%（相邻档）": tc_r2(e * 0.90)}
    st = e * 0.93; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"进场价": tc_r2(e), "止损价": tiers, "止损距离是几个 ATR": tc_r2(e * 0.07 / ctx["atr"])}, **num),
            "中文": "按固定百分比：进场价 %s，止损放在下方 7%% 也就是 %s（用 8%% 就是 %s），收盘或盘中到了就走。这只票一天正常波动约 %s，7%% 相当于 %s 天的正常波动。%s" % (
                tc__usd(e), tc__usd(st), tc__usd(e * 0.92), tc__usd(ctx["atr"]), tc_r2(e * 0.07 / ctx["atr"]), szh),
            "English": "Fixed-percent stop: entry %s, stop 7%% below at %s (8%% would be %s). %s" % (tc__usd(e), tc__usd(st), tc__usd(e * 0.92), sen)}


def tc_stop_atr(ctx):
    e, a = ctx["entry"], ctx["atr"]; tiers = {"1.5 倍": tc_r2(e - 1.5 * a), "2 倍（默认）": tc_r2(e - 2 * a), "3 倍": tc_r2(e - 3 * a)}
    st = e - 2 * a; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"进场价": tc_r2(e), "ATR（14 天）": tc_r2(a), "止损价": tiers, "止损距离": "%s%%" % tc_r2(2 * a / e * 100)}, **num),
            "中文": "按 ATR 倍数：这只票一天正常波动（ATR）约 %s。进场价 %s，止损放在下方 2 倍 ATR 也就是 %s（离进场 %s%%）；想紧一点用 1.5 倍 %s，想松一点用 3 倍 %s。%s" % (
                tc__usd(a), tc__usd(e), tc__usd(st), tc_r2(2 * a / e * 100), tc__usd(e - 1.5 * a), tc__usd(e - 3 * a), szh),
            "English": "ATR stop: ATR is about %s. Entry %s, stop 2 ATR below at %s (%s%% away); 1.5 ATR = %s, 3 ATR = %s. %s" % (
                tc__usd(a), tc__usd(e), tc__usd(st), tc_r2(2 * a / e * 100), tc__usd(e - 1.5 * a), tc__usd(e - 3 * a), sen)}


def tc_stop_ma(ctx):
    c = ctx["closes"]; last = c[-1]; m = {n: tc__sma(c, n) for n in (10, 20, 50)}
    rows = {}
    for n, v in m.items():
        if v is not None:
            rows["%d 日线" % n] = {"现在在": tc_r2(v), "收盘在它上方": last > v, "离现价": "%s%%" % tc_r2((last - v) / last * 100)}
    use = 50 if m[50] and last > m[50] else (20 if m[20] and last > m[20] else None)
    if use is None:
        zh = "按收盘跌破均线走：现在收盘 %s 已经在 20 日线（%s）和 50 日线（%s）下面，照这个办法现在就该不在场。要等收盘重新站回均线上方才谈进场。" % (tc__usd(last), tc__usd(m[20] or 0), tc__usd(m[50] or 0))
        en = "MA-close stop: the close %s is already below the 20-day (%s) and 50-day (%s) averages, so by this rule you would be out now." % (tc__usd(last), tc__usd(m[20] or 0), tc__usd(m[50] or 0))
        return {"算出来的": rows, "中文": zh, "English": en}
    st = m[use]; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"各条均线": rows, "用哪条": "%d 日线" % use}, **num),
            "中文": "按收盘跌破均线走：50 日线现在在 %s，20 日线在 %s。波段用 50 日线、短线用 20 日线：哪天收盘收在线下面，第二天开盘走；盘中刺破不算。均线每天会动，每天收盘后看一眼新的位置。以今天的线位算，离现价 %s%%。%s" % (
                tc__usd(m[50] or 0), tc__usd(m[20] or 0), tc_r2((last - st) / last * 100), szh),
            "English": "MA-close stop: 50-day at %s, 20-day at %s. Exit next open after a close below the line; intraday dips do not count. The line moves every day. %s" % (tc__usd(m[50] or 0), tc__usd(m[20] or 0), sen)}


def tc_stop_time(ctx):
    e = ctx["entry"]; st = ctx["stop"]; R = e - st; seg = ctx["since"]; days = len(seg)
    best = max(b["high"] for b in seg) - e; now = ctx["last"] - e
    num = {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "0.5 倍风险对应的价": tc_r2(e + 0.5 * R), "拿了几个交易日": days if ctx["held"] else 0,
           "最高浮盈是几倍风险": tc_r2(best / R) if R > 0 and ctx["held"] else None, "现在浮盈是几倍风险": tc_r2(now / R) if R > 0 and ctx["held"] else None}
    if not ctx["held"]:
        zh = "按时间止损：进场价 %s、止损 %s，一倍风险是 %s。规矩是进场满 15 个交易日，最高浮盈从没到过 %s（0.5 倍风险），而且那时还浮亏，就走。把进场日期告诉我，我帮你数到第几天了。另一种更紧的写法（来自《华尔街幽灵》，我们试过也没看出好处）：进场 3 天收盘还没高出成本半个 ATR（也就是 %s）就走。" % (
            tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 0.5 * R), tc__usd(e + 0.5 * ctx["atr"]))
        en = "Time stop: entry %s, stop %s, 1R = %s. Rule: after 15 trading days, if the best open profit never reached %s (0.5R) and the trade is under water, exit. Tell me your entry date and I will count the days." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 0.5 * R))
    else:
        hit = days >= 15 and best < 0.5 * R and now < 0
        zh = "按时间止损：你进场 %s 个交易日了，最高浮盈到过 %s 倍风险，现在是 %s 倍。规矩是满 15 天、最高没到过 0.5 倍、而且还浮亏就走。%s" % (
            days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "三条都中了，照这个办法该走了。" if hit else "现在还没到该走的条件。")
        en = "Time stop: %s trading days in, best open profit %sR, now %sR. %s" % (days, num["最高浮盈是几倍风险"], num["现在浮盈是几倍风险"], "All three conditions are met: exit." if hit else "Exit conditions are not met yet.")
        num["照这个办法现在该走"] = hit
    return {"算出来的": num, "中文": zh, "English": en}


def tc_stop_chandelier(ctx):
    a = ctx["atr"]; seg = ctx["since"]; hh = max(b["high"] for b in seg); e = ctx["entry"]
    tiers = {"2.5 倍": tc_r2(hh - 2.5 * a), "3 倍（默认）": tc_r2(hh - 3 * a), "3.5 倍": tc_r2(hh - 3.5 * a)}; st = hh - 3 * a
    num, szh, sen = tc__size_note(ctx, st)
    broke = ctx["held"] and ctx["last"] < st
    if broke:
        return {"算出来的": {"进场以来最高": tc_r2(hh), "ATR": tc_r2(a), "止损价": tiers, "现价": tc_r2(ctx["last"]), "已经跌破": True},
                "中文": "吊灯止损：进场以来最高价 %s，减 3 倍 ATR（%s）得 %s。现价 %s 已经在这条线下面，照这个办法早就该走了，现在不该还拿着。" % (tc__usd(hh), tc__usd(3 * a), tc__usd(st), tc__usd(ctx["last"])),
                "English": "Chandelier stop: highest high %s minus 3 ATR = %s. Price %s is already below it; by this rule you should be out." % (tc__usd(hh), tc__usd(st), tc__usd(ctx["last"]))}
    return {"算出来的": dict({"进场以来最高": tc_r2(hh), "ATR": tc_r2(a), "止损价": tiers, "在成本上方": st > e}, **num),
            "中文": "吊灯止损：%s最高价 %s，减 3 倍 ATR（%s）得 %s。这条线只上移不下移：以后每创一次新高，就用新的最高价重算一次；收盘跌破就走。%s%s" % (
                "进场以来" if ctx["held"] else "今天的", tc__usd(hh), tc__usd(3 * a), tc__usd(st), "现在这条线已经在你成本上方，等于锁住了利润。" if st > e and ctx["held"] else "", szh),
            "English": "Chandelier stop: highest high %s minus 3 ATR (%s) = %s. It only moves up; recompute on each new high and exit on a close below. %s" % (tc__usd(hh), tc__usd(3 * a), tc__usd(st), sen)}


def tc_stop_sar(ctx):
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
        num, szh, sen = tc__size_note(ctx, nxt)
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格下方，是看涨状态，明天的止损点位在 %s（离现价 %s%%）。它每天往上贴近一点，哪天最低价碰到它就走。%s" % (tc__usd(nxt), tc_r2((last - nxt) / last * 100), szh)
        en = "Parabolic SAR (0.02 / 0.2): the indicator is below price (bullish); tomorrow's stop is %s. It tightens daily; exit when the low touches it. %s" % (tc__usd(nxt), sen)
    else:
        num = {}
        zh = "抛物线（SAR，参数 0.02 / 0.2）：现在指标在价格上方（%s），是看跌状态。照这个办法现在不该拿着多单；要等价格涨过 %s、指标翻到下面才算重新看涨。" % (tc__usd(nxt), tc__usd(nxt))
        en = "Parabolic SAR: the indicator is above price at %s (bearish). By this rule you would not hold a long; it flips bullish above %s." % (tc__usd(nxt), tc__usd(nxt))
    return {"算出来的": dict({"明天的 SAR": tc_r2(nxt), "状态": "看涨" if up else "看跌"}, **num), "中文": zh, "English": en}


def tc__passed(ctx, level):
    """已经拿着时：进场以来最高有没有到过这个价。"""
    return ctx["held"] and max(b["high"] for b in ctx["since"]) >= level


def tc_stop_breakeven(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; t = e + 1.5 * R
    if tc__passed(ctx, t):
        hh = max(b["high"] for b in ctx["since"])
        if ctx.get("last") is not None and ctx["last"] < e:      # 到过平一半的价位，但现在已经跌回成本下面（跑批-2《647》）
            return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "平一半的价": tc_r2(t), "进场以来最高": tc_r2(hh), "已经到过": True, "现价": tc_r2(ctx["last"]), "现价在成本下面": True},
                    "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半、止损挪到成本，跌回成本 %s 时剩下的就该保本出场了。现在价格 %s 已经在成本下面：没照做的话，现在按原来的止损 %s 管，不要往下挪。" % (
                        tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(hh), tc__usd(e), tc__usd(ctx["last"]), tc__usd(st)),
                    "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Under this method half came off there and the rest was stopped out at cost %s. The price is now %s, below cost: if that was not done, manage it with the original stop at %s and do not move it lower." % (tc__usd(t), tc__usd(hh), tc__usd(e), tc__usd(ctx["last"]), tc__usd(st))}
        return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "平一半的价": tc_r2(t), "进场以来最高": tc_r2(hh), "已经到过": True, "现在的止损该在": tc_r2(e)},
                "中文": "挪到成本（我们的默认做法）：你进场 %s、当时的止损 %s，一倍风险 %s，平一半的价位是 %s。进场以来最高到过 %s，这个价位已经到过了。照这个办法，那时就该平掉一半，剩下的止损现在应该在成本价 %s；还没做的话现在补上。" % (
                    tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(hh), tc__usd(e)),
                "English": "Move to breakeven: the 1.5R level %s was already reached (high since entry %s). Half should be off and the stop on the rest should now sit at %s." % (tc__usd(t), tc__usd(hh), tc__usd(e))}
    return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "涨到这个价平一半并把止损挪到成本": tc_r2(t), "挪完以后的止损": tc_r2(e)},
            "中文": "挪到成本（我们的默认做法）：进场 %s、止损 %s，一倍风险 %s。涨到 %s（1.5 倍风险）先平一半，同时把剩下那一半的止损从 %s 挪到成本价 %s。挪完以后这笔最坏也不亏。" % (
                tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(st), tc__usd(e)),
            "English": "Move to breakeven (our default): entry %s, stop %s, 1R = %s. At %s (1.5R) sell half and move the stop on the rest to %s." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(t), tc__usd(e))}


# ---------------------------------------------------------------- 二、止盈
def tc_tp_rr(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st
    lv = {"1.5 倍（默认：平一半）": tc_r2(e + 1.5 * R), "2 倍": tc_r2(e + 2 * R), "3 倍": tc_r2(e + 3 * R)}
    if tc__passed(ctx, e + 2 * R):
        hh = max(b["high"] for b in ctx["since"]); got3 = hh >= e + 3 * R
        return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "目标价": lv, "进场以来最高": tc_r2(hh), "2 倍已经到过": True, "3 倍已经到过": got3},
                "中文": "按固定盈亏比：你进场 %s、当时的止损 %s，一倍风险 %s，2 倍目标 %s、3 倍目标 %s。进场以来最高到过 %s，%s。照这个办法到了就该全平；现在还拿着，就等于已经换成别的办法在拿了，可以改用「跟着均线走」或「吊灯止损」来管剩下的。" % (
                    tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(hh), "两个目标都到过了" if got3 else "2 倍目标已经到过了，3 倍还没到"),
                "English": "Fixed reward-to-risk: targets %s (2R) and %s (3R); the high since entry is %s, so %s." % (tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(hh), "both were reached" if got3 else "2R was reached")}
    return {"算出来的": {"进场价": tc_r2(e), "止损": tc_r2(st), "一倍风险": tc_r2(R), "目标价": lv, "2 倍离现价": "%s%%" % tc_r2(2 * R / e * 100)},
            "中文": "按固定盈亏比：进场 %s、止损 %s，一倍风险是 %s。涨到 %s（2 倍风险）或 %s（3 倍风险）全平。我们默认的做法是 %s（1.5 倍）先平一半、剩下的止损挪到成本。" % (
                tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(e + 1.5 * R)),
            "English": "Fixed reward-to-risk: entry %s, stop %s, 1R = %s. Take all off at %s (2R) or %s (3R). Our default is half off at %s (1.5R)." % (tc__usd(e), tc__usd(st), tc__usd(R), tc__usd(e + 2 * R), tc__usd(e + 3 * R), tc__usd(e + 1.5 * R))}


def tc_tp_pct(ctx):
    e = ctx["entry"]; a = ctx["atr"]
    return {"算出来的": {"进场价": tc_r2(e), "涨 20%": tc_r2(e * 1.2), "涨 25%": tc_r2(e * 1.25), "20% 相当于几天的正常波动": tc_r2(e * 0.2 / a)},
            "中文": "涨两成到两成半就卖（欧奈尔）：从买点 %s 算，%s 到 %s 之间全部卖出。这只票一天正常波动约 %s，涨 20%% 相当于 %s 天的正常波动。" % (
                tc__usd(e), tc__usd(e * 1.2), tc__usd(e * 1.25), tc__usd(a), tc_r2(e * 0.2 / a)),
            "English": "Sell at +20%% to +25%% (O'Neil): from %s that is %s to %s." % (tc__usd(e), tc__usd(e * 1.2), tc__usd(e * 1.25))}


def tc_tp_ma_trail(ctx):
    c = ctx["closes"]; last = c[-1]; e = ctx["entry"]; volp = ctx["atr"] / last * 100
    use = 10 if volp >= 5 else (20 if volp >= 2.8 else 50)
    m = {n: tc__sma(c, n) for n in (10, 20, 50)}
    return {"算出来的": {"10 日线": tc_r2(m[10]), "20 日线": tc_r2(m[20]), "50 日线": tc_r2(m[50]), "这只票一天波动": "%s%%" % tc_r2(volp), "建议用": "%d 日线" % use,
                      "这条线在成本上方": (m[use] or 0) > e},
            "中文": "跟着均线走：这只票一天波动约 %s%%，%s，用 %d 日线，现在在 %s。浮盈大了以后，哪天收盘跌破这条线，第二天开盘走；盘中刺破不算。（10 日线 %s、20 日线 %s、50 日线 %s，每天收盘后会变。）" % (
                tc_r2(volp), "算波动大的" if use == 10 else ("算中等的" if use == 20 else "算稳的"), use, tc__usd(m[use] or 0), tc__usd(m[10] or 0), tc__usd(m[20] or 0), tc__usd(m[50] or 0)),
            "English": "Trail with a moving average: daily range is about %s%%, so use the %d-day, now at %s. Exit the open after a close below it." % (tc_r2(volp), use, tc__usd(m[use] or 0))}


def tc_tp_prev_low(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    lows = [(i, b[i]["low"]) for i in ls if b[i]["low"] < last][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "跟着前低走：最近没有确认过的回踩低点（要等低点右边走完 5 根才算确认），现在没法用这样工具。", "English": "Trail under swing lows: no confirmed swing low yet."}
    i, lv = lows[-1]; st = lv - 0.5 * a; rising = len(lows) >= 2 and lows[-1][1] > lows[-2][1]
    return {"算出来的": {"最近几个确认的回踩低点": [{"日期": b[j]["date"][:10], "价": tc_r2(v)} for j, v in lows], "止损放在": tc_r2(st), "低点在抬高": rising, "离现价": "%s%%" % tc_r2((last - st) / last * 100)},
            "中文": "跟着前低走：最近一个确认的回踩低点是 %s 的 %s，止损放在它下面半个 ATR，也就是 %s。%s以后每出一个更高的回踩低点（要等右边走完 5 根才算），就把止损挪到新低点下面。" % (
                b[i]["date"][:10], tc__usd(lv), tc__usd(st), "低点在一个比一个高，趋势还在。" if rising else "注意：最近这个低点没有比前一个高，趋势已经不算在抬高。"),
            "English": "Trail under swing lows: latest confirmed swing low %s on %s; stop at %s (half an ATR below). Move it up on each higher swing low." % (tc__usd(lv), b[i]["date"][:10], tc__usd(st))}


def tc__resist(ctx):
    b = ctx["bars"][-250:]; hs, ls = K.swings(b, 5); a = ctx["atr"]; last = ctx["last"]
    cl = K.cluster([(i, b[i]["high"]) for i in hs], 0.5 * a)
    return sorted([(v, cnt, b[i]["date"][:10]) for v, cnt, i in cl if v > last])


def tc_tp_resistance(ctx):
    res = tc__resist(ctx); e, st, last = ctx["entry"], ctx["stop"], ctx["last"]; R = e - st
    if not res:
        return {"算出来的": {}, "中文": "到压力位先平：现价上方一年内没有前高，这只票在一年新高附近，没有现成的压力位可用。可以改用「形态量出来的目标」或者「跟着均线走」。",
                "English": "Take profit at resistance: no prior high above price within a year; use a measured target or a trailing average instead."}
    rows = [{"价": tc_r2(v), "碰过几次": c, "最近一次": d, "离现价": "%s%%" % tc_r2((v - last) / last * 100), "是几倍风险": tc_r2((v - e) / R) if R > 0 else None} for v, c, d in res[:3]]
    v0 = res[0][0]
    if ctx["held"] and v0 <= e:
        return {"算出来的": {"上方的压力位": rows, "成本": tc_r2(e)},
                "中文": "到压力位先平：现价上方最近的压力在 %s（一年内碰过 %s 次），但它在你的成本 %s 下面，涨到那里你也还是亏的。所以这样工具现在帮不上「止盈」，这个位置只能当成反弹可能受阻的地方。" % (tc__usd(v0), res[0][1], tc__usd(e)),
                "English": "Take profit at resistance: the nearest resistance %s is below your cost %s, so reaching it would still be a loss." % (tc__usd(v0), tc__usd(e))}
    return {"算出来的": {"上方的压力位": rows},
            "中文": "到压力位先平：上方最近的压力在 %s（一年内碰过 %s 次，最近一次 %s），离现价 %s%%，相当于 %s 倍风险。第一目标放在这里，到了先平一半。%s" % (
                tc__usd(v0), res[0][1], res[0][2], tc_r2((v0 - last) / last * 100), rows[0]["是几倍风险"],
                "注意：这个位置还不到 1.3 倍风险，空间太小，不划算。" if rows[0]["是几倍风险"] is not None and rows[0]["是几倍风险"] < 1.3 else ""),
            "English": "Take profit at resistance: nearest resistance %s (touched %s times in a year), %s%% above price, %sR." % (tc__usd(v0), res[0][1], tc_r2((v0 - last) / last * 100), rows[0]["是几倍风险"])}


def tc__box(ctx, n):
    b = ctx["bars"][-n - 1:-1]          # 今天以前的 n 天（不含今天），和「突破当天买」一个口径
    return max(x["high"] for x in b), min(x["low"] for x in b)


def tc_tp_measured(ctx):
    out = {}
    for n in (20, 40, 60):
        top, bot = tc__box(ctx, n); out["看 %d 天" % n] = {"箱顶": tc_r2(top), "箱底": tc_r2(bot), "箱高": tc_r2(top - bot), "量出来的目标": tc_r2(top + (top - bot))}
    top, bot = tc__box(ctx, 40)
    return {"算出来的": out,
            "中文": "形态量出来的目标：今天以前 40 天的箱体是 %s 到 %s，高 %s。从箱顶往上量一倍，目标是 %s。%s（看 20 天的箱体，目标是 %s；看 60 天是 %s。）" % (
                tc__usd(bot), tc__usd(top), tc__usd(top - bot), tc__usd(2 * top - bot),
                "今天收盘 %s 已经站上箱顶，这个目标现在作数。" % tc__usd(ctx["last"]) if ctx["last"] > top else "这个目标要等真的收盘突破 %s 以后才作数；现在还在箱子里，只是预估。" % tc__usd(top),
                tc__usd(out["看 20 天"]["量出来的目标"]), tc__usd(out["看 60 天"]["量出来的目标"])),
            "English": "Measured move: the 40-day box is %s to %s (height %s); projected target %s, valid only after a close above %s." % (tc__usd(bot), tc__usd(top), tc__usd(top - bot), tc__usd(2 * top - bot), tc__usd(top))}


def tc_tp_fib(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b, 5)
    if not hs or not ls:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    hi = hs[-1]; lo_c = [i for i in ls if i < hi]
    if not lo_c:
        return {"算出来的": {}, "中文": "斐波那契扩展：最近没有确认过的一段完整上涨，现在量不了。", "English": "Fibonacci extension: no confirmed upswing to measure."}
    lo = lo_c[-1]; A, B = b[lo]["low"], b[hi]["high"]; pull = min(x["low"] for x in b[hi:]); d = B - A
    t1, t2 = pull + 1.272 * d, pull + 1.618 * d
    return {"算出来的": {"前一段涨": {"从": tc_r2(A), "到": tc_r2(B), "日期": [b[lo]["date"][:10], b[hi]["date"][:10]], "涨了": tc_r2(d)}, "回调最低": tc_r2(pull), "1.272 倍": tc_r2(t1), "1.618 倍": tc_r2(t2)},
            "中文": "斐波那契扩展：前一段从 %s（%s）涨到 %s（%s），涨了 %s；之后回调最低到 %s。从回调低点往上量，1.272 倍在 %s，1.618 倍在 %s，在这两个位置分批平。" % (
                tc__usd(A), b[lo]["date"][:10], tc__usd(B), b[hi]["date"][:10], tc__usd(d), tc__usd(pull), tc__usd(t1), tc__usd(t2)),
            "English": "Fibonacci extension: prior swing %s to %s; pullback low %s; 1.272x at %s, 1.618x at %s." % (tc__usd(A), tc__usd(B), tc__usd(pull), tc__usd(t1), tc__usd(t2))}


def tc_tp_climax(ctx):
    b = ctx["bars"]; a = ctx["atr"]; v20 = sum(x["volume"] for x in b[-21:-1]) / 20.0 if len(b) > 21 else 0; t = b[-1]
    rng = t["high"] - t["low"]; up = t["close"] > t["open"]; ratio = t["volume"] / v20 if v20 else None
    hit = bool(up and ratio and ratio >= 2.5 and rng >= 1.8 * a)
    res = tc__resist(ctx); near = res and (res[0][0] - t["close"]) <= 0.8 * a
    return {"算出来的": {"今天的量是 20 日均量的几倍": tc_r2(ratio), "今天振幅是几个 ATR": tc_r2(rng / a), "今天收涨": up, "算不算放量大阳线（量 ≥2.5 倍、振幅 ≥1.8 个 ATR、收涨）": hit,
                      "离上方压力不到 0.8 个 ATR": bool(near), "对应的门槛": {"量要到": tc_r2(2.5 * v20), "振幅要到": tc_r2(1.8 * a)}},
            "中文": "放量就先走一部分（《华尔街幽灵》规则三）：今天的量是 20 日均量的 %s 倍，振幅是 %s 个 ATR，%s。门槛是量 2.5 倍以上、振幅 1.8 个 ATR 以上、而且是涨的。%s个股财报后 3 天不用这条，那时放量常常是起点。" % (
                tc_r2(ratio), tc_r2(rng / a), "收涨" if up else "收跌", "今天算，照这个办法收盘前平一半；明天不创新高、又收破今天实体一半就清掉。" if hit else "今天不算，不用动。"),
            "English": "Sell into a volume climax (Phantom of the Pits rule 3): today's volume is %sx the 20-day average and the range is %s ATR. Threshold: 2.5x volume, 1.8 ATR range, up day. %s" % (
                tc_r2(ratio), tc_r2(rng / a), "Today qualifies: sell half before the close." if hit else "Today does not qualify.")}


# ---------------------------------------------------------------- 三、进场
def tc_entry_pullback_ma(ctx):
    c = ctx["closes"]; last = c[-1]; b = ctx["bars"]; v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0 if len(b) > 51 else 0
    rows = {}
    for n in (10, 20, 50):
        v = tc__sma(c, n)
        if v:
            rows["%d 日线" % n] = {"价": tc_r2(v), "离现价": "%s%%" % tc_r2((last - v) / last * 100), "现价在它上方": last > v}
    volok = v50 and b[-1]["volume"] < 0.7 * v50
    m20 = tc__sma(c, 20); a = ctx["atr"]; st = (m20 or last) - a
    num, szh, sen = tc__size_note(dict(ctx, entry=m20 or last), st)
    return {"算出来的": dict({"均线": rows, "今天的量是 50 日均量的": "%s%%" % tc_r2(b[-1]["volume"] / v50 * 100) if v50 else None, "算缩量（不到七成）": bool(volok), "按 20 日线进的止损（线下一个 ATR）": tc_r2(st)}, **num),
            "中文": "回踩均线买：10 日线在 %s、20 日线在 %s、50 日线在 %s。等价格回到线附近、而且量缩到平时的七成以下、当天收在线上方，再进。以 20 日线为例：在 %s 附近进，止损放线下一个 ATR 也就是 %s。今天的量是平时的 %s%%，%s。%s" % (
                tc__usd(rows.get("10 日线", {}).get("价") or 0), tc__usd(rows.get("20 日线", {}).get("价") or 0), tc__usd(rows.get("50 日线", {}).get("价") or 0), tc__usd(m20 or 0), tc__usd(st),
                tc_r2(b[-1]["volume"] / v50 * 100) if v50 else "—", "算缩量" if volok else "不算缩量", szh),
            "English": "Buy the pullback to a moving average: 10-day %s, 20-day %s, 50-day %s. Wait for price to return on light volume (under 70%% of average) and close above the line. Using the 20-day: enter near %s, stop %s. %s" % (
                tc__usd(rows.get("10 日线", {}).get("价") or 0), tc__usd(rows.get("20 日线", {}).get("价") or 0), tc__usd(rows.get("50 日线", {}).get("价") or 0), tc__usd(m20 or 0), tc__usd(st), sen)}


def tc_entry_breakout_day(ctx):
    b = ctx["bars"]; top = max(x["high"] for x in b[-41:-1]); v50 = sum(x["volume"] for x in b[-51:-1]) / 50.0; t = b[-1]
    broke = t["close"] > top; volx = t["volume"] / v50 if v50 else None; lim = top * 1.05; a = ctx["atr"]; st = top - a
    num, szh, sen = tc__size_note(dict(ctx, entry=top), st)
    return {"算出来的": dict({"箱顶（前 40 天最高）": tc_r2(top), "最高追到（突破价上方 5%）": tc_r2(lim), "今天收盘站上了箱顶": broke, "量够不够（1.5 倍以上）": bool(broke and (volx or 0) >= 1.5), "今天算不算放量突破": bool(broke and (volx or 0) >= 1.5), "今天的量是 50 日均量的几倍": tc_r2(volx), "量要到（1.5 倍）": tc_r2(1.5 * v50), "止损（箱顶下一个 ATR）": tc_r2(st)}, **num),
            "中文": "突破当天买：箱顶在 %s（前 40 天最高）。哪天放量（量到 50 日均量的 1.5 倍以上，也就是 %s 股以上）收盘站上去，当天买；但价格超过 %s（突破价上方 5%%）就不追了。止损放箱顶下面一个 ATR，%s。今天%s。%s" % (
                tc__usd(top), "{:,.0f}".format(1.5 * v50), tc__usd(lim), tc__usd(st),
                ("收盘已经放量突破，量是平时的 %s 倍，条件满足" % tc_r2(volx) if (volx or 0) >= 1.5 else "收盘站上去了，但量只有平时的 %s 倍、不到 1.5 倍，按规矩不算，不买" % tc_r2(volx)) if broke else "还没突破", szh),
            "English": "Buy the breakout day: box top %s. Buy on a close above it with volume at least 1.5x average, but do not chase above %s. Stop %s. %s" % (tc__usd(top), tc__usd(lim), tc__usd(st), sen)}


def tc_entry_false_break(ctx):
    b = ctx["bars"]; hs, ls = K.swings(b[:-1], 5); a = ctx["atr"]; t = b[-1]
    lows = [b[i]["low"] for i in ls][-3:]
    if not lows:
        return {"算出来的": {}, "中文": "假跌破收回：最近没有确认过的前低，现在没法用。", "English": "False-break reclaim: no confirmed prior low."}
    lv = lows[-1]; hit = t["low"] < lv and t["close"] > lv; st = min(t["low"], lv) - 0.3 * a
    return {"算出来的": {"前低": tc_r2(lv), "今天最低": tc_r2(t["low"]), "今天收盘": tc_r2(t["close"]), "今天算不算（刺破前低又收回上方）": hit, "止损（假跌破最低点下 0.3 个 ATR）": tc_r2(st) if hit else None},
            "中文": "假跌破收回：前低在 %s。要等价格跌破它、又在当天或几天内收盘收回到它上方，收回那天买，止损放在刺破的最低点下面一点。今天%s。提醒：这样工具要挑这只票自己大周期在涨的时候用，在跌的票上抄假跌破是亏的。" % (
                tc__usd(lv), "最低到 %s、收盘 %s，算收回了，止损放 %s" % (tc__usd(t["low"]), tc__usd(t["close"]), tc__usd(st)) if hit else "还没出现"),
            "English": "False-break reclaim: prior low %s. Wait for a break below it and a close back above; buy that day with a stop just under the spike low. %s" % (tc__usd(lv), "Today qualifies; stop %s." % tc__usd(st) if hit else "Not triggered today.")}


# ---------------------------------------------------------------- 五、加仓
def tc__alloc(ctx, weights, risk_stop_first):
    """按第一笔的风险定总量：第一笔 = 总量 × w1，第一笔打到止损亏的钱 = 本金 × risk_pct。"""
    cap, rp, e = ctx["capital"], ctx["risk_pct"], ctx["entry"]
    if not cap:
        return None
    d = abs(e - risk_stop_first)
    n1 = tc__shares(cap, rp, d) or 0
    total = int(n1 / weights[0]) if weights[0] else 0
    return [n1] + [int(total * w) for w in weights[1:]]


def tc_add_pyramid(ctx):
    e, st = ctx["entry"], ctx["stop"]; R = e - st; lv = [e, e + 1.5 * R, e + 3 * R]; w = [0.5, 0.3, 0.2]; sh = tc__alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": tc_r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    avg = sum(lv[i] * w[i] for i in range(3))
    if tc__passed(ctx, lv[1]):
        hh = max(b["high"] for b in ctx["since"]); n_passed = 2 if hh >= lv[2] else 1
        return {"算出来的": {"三笔": rows, "进场以来最高": tc_r2(hh), "已经过去的加仓位": n_passed},
                "中文": "金字塔加仓（5 成、3 成、2 成）：照你 %s 的进场价，第二笔该在 %s、第三笔该在 %s 加。进场以来最高到过 %s，%s。过去的价位不要追着补：现价 %s 离它们已经远了，现在补等于把成本抬高。要加，等它横出一个新平台、再突破时再说。" % (
                    tc__usd(lv[0]), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(hh), "两个加仓位都已经过去了" if n_passed == 2 else "第二笔的位置已经过去了", tc__usd(ctx["last"])),
                "English": "Pyramid adds were due at %s and %s; the high since entry is %s, so %s. Do not chase them now." % (tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(hh), "both have passed" if n_passed == 2 else "the first has passed")}
    return {"算出来的": {"三笔": rows, "三笔买满后的平均成本": tc_r2(avg), "买满后止损至少挪到": tc_r2(lv[1])},
            "中文": "金字塔加仓（5 成、3 成、2 成）：第一笔 %s 进%s；涨到 %s（赚 1.5 倍风险、第一笔止损已经挪到成本）加第二笔%s；再涨到 %s 加第三笔%s。三笔买满后平均成本是 %s，止损至少挪到第二笔的价 %s，这样回调下来整笔不亏。亏着的时候不加。" % (
                tc__usd(lv[0]), "，%s 股" % sh[0] if sh else "", tc__usd(lv[1]), "，%s 股" % sh[1] if sh else "", tc__usd(lv[2]), "，%s 股" % sh[2] if sh else "", tc__usd(avg), tc__usd(lv[1])),
            "English": "Pyramid 50/30/20: first buy %s; add at %s (+1.5R, first stop at breakeven); add again at %s. Average cost %s; stop at least at %s once full." % (tc__usd(lv[0]), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(avg), tc__usd(lv[1]))}


def tc_add_oneil(ctx):
    e = ctx["entry"]; st = e * 0.93; lv = [e, e * 1.0225, e * 1.045]; w = [0.5, 0.3, 0.2]; sh = tc__alloc(ctx, w, st)
    rows = [{"第几笔": i + 1, "价": tc_r2(lv[i]), "占计划总量": "%d 成" % int(w[i] * 10), "股数": sh[i] if sh else None} for i in range(3)]
    return {"算出来的": {"三笔": rows, "不再加的线（突破价上方 5%）": tc_r2(e * 1.05), "止损（买点下 7%）": tc_r2(st)},
            "中文": "欧奈尔的加法：突破价 %s 买一半%s；涨到 %s（+2%% 到 +2.5%%）加三成%s；再涨到 %s 加两成%s。价格超过 %s（突破价上方 5%%）就不再加。止损统一放买点下方 7%%，%s。前提是大盘顺风、突破当天放量。" % (
                tc__usd(e), "，%s 股" % sh[0] if sh else "", tc__usd(lv[1]), "，%s 股" % sh[1] if sh else "", tc__usd(lv[2]), "，%s 股" % sh[2] if sh else "", tc__usd(e * 1.05), tc__usd(st)),
            "English": "O'Neil adds: half at the pivot %s, 30%% at %s, 20%% at %s; no adds above %s. Stop 7%% below at %s." % (tc__usd(e), tc__usd(lv[1]), tc__usd(lv[2]), tc__usd(e * 1.05), tc__usd(st))}


def tc_add_turtle(ctx):
    e, a = ctx["entry"], ctx["atr"]; cap = ctx["capital"]; unit = int(cap * 0.01 / a) if cap else None
    rows = [{"第几份": i + 1, "价": tc_r2(e + 0.5 * a * i), "加完后所有份的止损": tc_r2(e + 0.5 * a * i - 2 * a), "股数": unit} for i in range(4)]
    if unit and unit * e * 4 > cap:
        can = int(cap // (unit * e)) if unit * e > 0 else 0
        return {"算出来的": {"ATR": tc_r2(a), "四份": rows, "每份的大小": "%s 股，约占本金 %s%%" % (unit, tc_r2(unit * e / cap * 100)), "现金够买几份": can},
                "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR = %s 股，一份就要占本金的 %s%%。四份加满要 %s%% 的本金，你的现金%s。这只票波动太小，照搬海龟的四份加法不合适；海龟原本是用在带杠杆的期货上的。价位照旧给你：第一份 %s，之后每涨 %s 加一份，在 %s、%s、%s。" % (
                    unit, tc_r2(unit * e / cap * 100), tc_r2(unit * e * 4 / cap * 100), "只够 %s 份" % can if can else "连一份都不够", tc__usd(e), tc__usd(0.5 * a), tc__usd(rows[1]["价"]), tc__usd(rows[2]["价"]), tc__usd(rows[3]["价"])),
                "English": "Turtle adds: one unit is %s shares (%s%% of the account); four units would need %s%% of the account, more than your cash. The method was built for leveraged futures." % (unit, tc_r2(unit * e / cap * 100), tc_r2(unit * e * 4 / cap * 100))}
    return {"算出来的": {"ATR": tc_r2(a), "四份": rows, "每份的大小": "账户的 1% ÷ ATR" + ("= %s 股" % unit if unit else "")},
            "中文": "海龟的加法：每份 = 账户的 1%% ÷ ATR%s。第一份 %s 进；每涨半个 ATR（%s）加一份，依次在 %s、%s、%s，最多四份。每加一份，所有份的止损一起上移到最新那份下方 2 个 ATR（四份买满时止损在 %s）。提醒：四份全打到止损大约亏账户的 5%%，比我们默认的一笔 0.5%% 大得多，震荡行情里加完就回吐。" % (
                "，你的账户是每份 %s 股" % unit if unit else "", tc__usd(e), tc__usd(0.5 * a), tc__usd(rows[1]["价"]), tc__usd(rows[2]["价"]), tc__usd(rows[3]["价"]), tc__usd(rows[3]["加完后所有份的止损"])),
            "English": "Turtle adds: unit = 1%% of the account / ATR. Enter at %s, add a unit every half ATR (%s) up to four; all stops move to 2 ATR below the newest unit." % (tc__usd(e), tc__usd(0.5 * a))}


def tc_add_box3(ctx):
    """Lin 实盘的做法（2026-12-13）：箱底进、中轴走稳加、放量突破后回踩不破再加；4 : 4 : 2。还在试。"""
    a = ctx["atr"]; n = int(ctx["p"].get("box_days", 40)); top, bot = tc__box(ctx, n); mid = (top + bot) / 2.0; h = top - bot; last = ctx["last"]
    ok = h >= 2.5 * a
    e1, e2, e3 = bot + 0.25 * a, mid, top; s1 = bot - 0.3 * a; w = [0.4, 0.4, 0.2]
    sh = tc__alloc(dict(ctx, entry=e1), w, s1)
    avg2 = (e1 * w[0] + e2 * w[1]) / (w[0] + w[1]); avg3 = e1 * w[0] + e2 * w[1] + e3 * w[2]
    hard2 = (e2 - a) >= avg2 + 0.1 * a; hard3 = (e3 - a) >= avg3 + 0.1 * a
    pos = (last - bot) / h if h > 0 else 0.5
    where = "箱底附近" if pos <= 0.25 else ("箱底到中轴之间" if pos < 0.5 else ("中轴到箱顶之间" if pos <= 1 else "已经在箱顶上方"))
    rows = [{"第几笔": 1, "在哪": "箱底附近", "价": tc_r2(e1), "占比": "4 成", "股数": sh[0] if sh else None, "止损": tc_r2(s1)},
            {"第几笔": 2, "在哪": "中轴（连着 2 天收在上方、缩量）", "价": tc_r2(e2), "占比": "4 成", "股数": sh[1] if sh else None, "加完回调一个 ATR 还不亏": hard2},
            {"第几笔": 3, "在哪": "放量突破后回踩箱顶不破", "价": tc_r2(e3), "占比": "2 成", "股数": sh[2] if sh else None, "加完回调一个 ATR 还不亏": hard3}]
    zh = "按箱体分三笔加（4 : 4 : 2）：今天以前 %d 天的箱体是 %s 到 %s，中轴 %s，现价 %s 在%s。" % (n, tc__usd(bot), tc__usd(top), tc__usd(mid), tc__usd(last), where)
    if not ok:
        zh += "这个箱体只有 %s 个 ATR 高，太窄（要 2.5 个以上），不适合用这套加法。" % tc_r2(h / a)
    else:
        zh += "第一笔在箱底附近 %s 进%s，止损 %s。第二笔等价格连着 2 天收在中轴 %s 上方、而且是缩量的，再加%s。第三笔等放量突破箱顶 %s 以后不追，回踩箱顶不破、收阳再加%s；6 天不回踩就不加这一笔。" % (
            tc__usd(e1), "，%s 股" % sh[0] if sh else "", tc__usd(s1), tc__usd(e2), "，%s 股" % sh[1] if sh else "", tc__usd(e3), "，%s 股" % sh[2] if sh else "")
        zh += "前两笔的平均成本是 %s：就算后来没突破、掉回来，在中轴附近走也基本不亏。三笔买满平均成本 %s。" % (tc__usd(avg2), tc__usd(avg3))
        if not hard3:
            zh += "注意：第三笔加完以后，回调一个 ATR 整笔会回到成本附近，这一笔要少加或不加。"
    return {"算出来的": {"箱体": {"看几天": n, "箱顶": tc_r2(top), "箱底": tc_r2(bot), "中轴": tc_r2(mid), "箱高是几个 ATR": tc_r2(h / a), "够不够宽": ok, "现价在": where},
                      "三笔": rows, "前两笔平均成本": tc_r2(avg2), "三笔平均成本": tc_r2(avg3)},
            "中文": zh,
            "English": "Three-step box adds (40/40/20): %d-day box %s to %s, midline %s. First buy near the bottom at %s (stop %s); add at the midline %s after two closes above it on light volume; add last on a pullback that holds the box top %s after a high-volume breakout. Average cost after two buys: %s." % (
                n, tc__usd(bot), tc__usd(top), tc__usd(mid), tc__usd(e1), tc__usd(s1), tc__usd(e2), tc__usd(e3), tc__usd(avg2))}


# ---------------------------------------------------------------- 六、仓位
def tc_size_fixed_risk(ctx):
    e, st = ctx["entry"], ctx["stop"]; num, szh, sen = tc__size_note(ctx, st)
    return {"算出来的": dict({"进场价": tc_r2(e), "止损": tc_r2(st)}, **num),
            "中文": "每笔亏固定比例（我们的默认做法）：进场 %s、止损 %s。%s止损越远，买得越少；不是拿本金除以股价买满。" % (tc__usd(e), tc__usd(st), szh),
            "English": "Fixed-fraction risk (our default): entry %s, stop %s. %s" % (tc__usd(e), tc__usd(st), sen)}


def tc_size_vol(ctx):
    a, e, cap = ctx["atr"], ctx["entry"], ctx["capital"]
    if not cap:
        return {"算出来的": {"ATR": tc_r2(a)}, "中文": "按波动定份数：每份 = 账户的 1%% ÷ 这只票的 ATR（现在约 %s）。把本金告诉我，我算出一份是多少股。" % tc__usd(a),
                "English": "Volatility sizing: one unit = 1%% of the account / ATR (about %s). Tell me your account size." % tc__usd(a)}
    n = int(cap * 0.01 / a); afford = int(cap // e)
    if n > afford:
        return {"算出来的": {"ATR": tc_r2(a), "按公式一份的股数": n, "按公式一份占本金": "%s%%" % tc_r2(n * e / cap * 100), "现金最多够买": afford},
                "中文": "按波动定份数：这只票一天正常波动约 %s，很小。照公式每份 = 本金 %s 的 1%% ÷ ATR = %s 股，要占本金的 %s%%，一份就超过你的全部本金了。所以这只票用这样工具不合适：最多只能买 %s 股（把现金用完），而且不建议一只票买满。波动这么小的票，改用「每笔亏固定比例」来算更合适。" % (
                    tc__usd(a), tc__usd(cap), n, tc_r2(n * e / cap * 100), afford),
                "English": "Volatility sizing: ATR is only %s, so one unit (%s shares) would exceed the whole account. Cash covers at most %s shares; use fixed-fraction risk sizing for a stock this quiet." % (tc__usd(a), n, afford)}
    return {"算出来的": {"ATR": tc_r2(a), "一份的股数": n, "一份占本金": "%s%%" % tc_r2(n * e / cap * 100), "现金最多够买": afford},
            "中文": "按波动定份数：这只票一天正常波动约 %s。每份 = 本金 %s 的 1%% ÷ ATR = %s 股，约占本金 %s%%。意思是这只票正常波动一天，你的账户大约动 1%%。波动大的票自然买得少。" % (
                tc__usd(a), tc__usd(cap), n, tc_r2(n * e / cap * 100)),
            "English": "Volatility sizing: ATR about %s; one unit = 1%% of %s / ATR = %s shares (about %s%% of the account)." % (tc__usd(a), tc__usd(cap), n, tc_r2(n * e / cap * 100))}


def tc_size_equal(ctx):
    e, cap = ctx["entry"], ctx["capital"]; n = int(ctx["p"].get("n_positions", 10))
    if not cap:
        return {"算出来的": {}, "中文": "每只一样多的钱：把本金和打算同时拿几只告诉我，我算每只买多少股。", "English": "Equal-dollar sizing: tell me your account size and how many positions you plan to hold."}
    each = cap / n; sh = int(each // e); st = ctx["stop"]; loss = sh * (e - st)
    return {"算出来的": {"打算拿几只": n, "每只的钱": tc_r2(each), "这只买几股": sh, "按默认止损打到会亏": tc_r2(loss), "相当于本金的": "%s%%" % tc_r2(loss / cap * 100)},
            "中文": "每只一样多的钱：本金 %s 分 %d 只，每只 %s，这只票买 %s 股。提醒：这种分法不看止损远近，这一笔要是打到止损（%s）会亏 %s，占本金 %s%%；波动大的票亏得多。" % (
                tc__usd(cap), n, tc__usd(each), sh, tc__usd(st), tc__usd(loss), tc_r2(loss / cap * 100)),
            "English": "Equal-dollar sizing: %s across %d positions = %s each, %s shares here. If stopped at %s the loss is %s (%s%% of the account)." % (tc__usd(cap), n, tc__usd(each), sh, tc__usd(st), tc__usd(loss), tc_r2(loss / cap * 100))}


def tc_size_half_kelly(ctx):
    p = ctx["p"]; w = p.get("win_rate"); pay = p.get("payoff")
    if w is None or pay is None:
        return {"算出来的": {}, "中文": "半凯利：要先知道你这套做法的胜率和盈亏比（平均赚的 ÷ 平均亏的）。把这两个数告诉我（至少要 30 笔以上的记录才靠谱），我算给你。没有记录就别用这样工具。",
                "English": "Half Kelly needs your win rate and payoff ratio (average win / average loss) from at least 30 trades."}
    w = float(w); w = w / 100.0 if w > 1 else w; pay = float(pay); k = w - (1 - w) / pay; hk = k / 2.0
    return {"算出来的": {"胜率": w, "盈亏比": pay, "凯利": "%s%%" % tc_r2(k * 100), "半凯利": "%s%%" % tc_r2(hk * 100)},
            "中文": "半凯利：胜率 %s%%、盈亏比 %s，凯利算出来是 %s%%，用一半是 %s%%。%s提醒：这个数对胜率和盈亏比非常敏感，记录少的时候会算得偏大；它比我们默认的一笔 0.5%% 大很多，新手别用。" % (
                tc_r2(w * 100), pay, tc_r2(k * 100), tc_r2(hk * 100), "算出来是负的，说明这套做法长期是亏的，不该下注。" if k <= 0 else "意思是一笔最多拿本金的这么多去冒险。"),
            "English": "Half Kelly: win rate %s%%, payoff %s, Kelly %s%%, half Kelly %s%%." % (tc_r2(w * 100), pay, tc_r2(k * 100), tc_r2(hk * 100))}


# ---------------------------------------------------------------- 四、选股（单只票能算的）
def tc_sel_52w(ctx):
    b = ctx["bars"][-252:]; hh = max(x["high"] for x in b); last = ctx["last"]; off = (hh - last) / hh * 100
    return {"算出来的": {"一年最高": tc_r2(hh), "现价": tc_r2(last), "离一年新高": "%s%%" % tc_r2(off), "算不算（离新高不到 5%）": off <= 5},
            "中文": "创一年新高：一年最高 %s，现价 %s，离新高 %s%%。%s" % (tc__usd(hh), tc__usd(last), tc_r2(off), "在 5% 以内，符合这一条。" if off <= 5 else "超过 5%，不符合这一条。"),
            "English": "52-week high: high %s, price %s, %s%% below. %s" % (tc__usd(hh), tc__usd(last), tc_r2(off), "Within 5%: qualifies." if off <= 5 else "More than 5% below: does not qualify.")}


def tc_sel_template(ctx):
    c = ctx["closes"]; b = ctx["bars"][-252:]; last = c[-1]
    if len(c) < 222:
        return {"算出来的": {}, "中文": "走势模板：要一年以上的日线才算得了，这只票的数据不够。", "English": "Trend template needs more than a year of daily data."}
    m50, m150, m200 = tc__sma(c, 50), tc__sma(c, 150), tc__sma(c, 200); m200p = sum(c[-222:-22]) / 200.0
    lo, hi = min(x["low"] for x in b), max(x["high"] for x in b)
    chk = [("股价在 50 日线上方", last > m50), ("股价在 150 日线上方", last > m150), ("股价在 200 日线上方", last > m200), ("50 日线在 150 日线上方", m50 > m150),
           ("150 日线在 200 日线上方", m150 > m200), ("200 日线比一个月前高", m200 > m200p), ("比一年低点高出三成以上", last >= lo * 1.3), ("离一年高点不到 25%", last >= hi * 0.75)]
    n = sum(1 for _, v in chk if v); miss = [k for k, v in chk if not v]
    return {"算出来的": {"逐条": [{"条件": k, "过了": bool(v)} for k, v in chk], "过了几条": "%d / 8" % n, "50 日线": tc_r2(m50), "150 日线": tc_r2(m150), "200 日线": tc_r2(m200), "一年低点": tc_r2(lo), "一年高点": tc_r2(hi)},
            "中文": "走势模板（米奈尔维尼）：8 条里过了 %d 条。%s（第 9 条「相对强度排名 70 以上」要和全市场比，这里没算。）" % (n, "全过了，走势符合模板。" if not miss else "没过的：" + "、".join(miss) + "。"),
            "English": "Trend template (Minervini): %d of 8 checks pass. %s" % (n, "All pass." if not miss else "Failing: %d checks." % len(miss))}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
tc_TOOLS = {
    "stop_pct":        (tc_stop_pct, "固定百分比止损", ["固定百分比", "7%止损", "8%止损"], "止损", "试过·没试出：两段时间都没看出比默认做法好"),
    "stop_atr":        (tc_stop_atr, "ATR 倍数止损", ["ATR倍数", "ATR止损", "两倍ATR"], "止损", "试过·没试出"),
    "stop_ma":         (tc_stop_ma, "收盘跌破均线", ["均线止损", "跌破50日线", "跌破20日线"], "止损", "试过·没试出"),
    "stop_time":       (tc_stop_time, "时间止损", ["时间止损"], "止损", "试过·没试出：15 天、3 天两种写法都是，早早赶走的单子里有一两成后来涨起来了"),
    "stop_chandelier": (tc_stop_chandelier, "吊灯止损", ["吊灯", "chandelier"], "止损", "试过·没试出"),
    "stop_sar":        (tc_stop_sar, "抛物线（SAR）", ["SAR", "抛物线"], "止损", "试过·没试出"),
    "stop_breakeven":  (tc_stop_breakeven, "挪到成本", ["保本", "挪成本", "保本止损"], "止损", "默认做法（试过·站住）"),
    "tp_rr":           (tc_tp_rr, "固定盈亏比", ["盈亏比", "2R", "3R"], "止盈", "试过·没试出"),
    "tp_pct":          (tc_tp_pct, "涨两成到两成半就卖", ["涨20%卖", "两成"], "止盈", "试过·没试出"),
    "tp_ma_trail":     (tc_tp_ma_trail, "跟着均线走", ["均线跟踪", "均线止盈"], "止盈", "试过·没试出（2008 那段更好，另一段更差）"),
    "tp_prev_low":     (tc_tp_prev_low, "跟着前低走", ["前低", "抬高的低点"], "止盈", "试过·没试出"),
    "tp_resistance":   (tc_tp_resistance, "到压力位先平", ["压力位", "前高止盈"], "止盈", "试过·没试出"),
    "tp_measured":     (tc_tp_measured, "形态量出来的目标", ["量度目标", "等距"], "止盈", "试过·没试出：只在 2015–2021 好"),
    "tp_fib":          (tc_tp_fib, "斐波那契扩展", ["斐波那契", "1.618"], "止盈", "试过·没试出"),
    "tp_climax":       (tc_tp_climax, "放量就先走一部分", ["放量减仓", "高潮式上涨", "放量大阳线"], "止盈", "试过·没试出：影响很小，两段有正有负"),
    "entry_pullback_ma": (tc_entry_pullback_ma, "回踩均线买", ["回踩均线", "回踩20日线", "回踩50日线"], "进场", "试过·没试出"),
    "entry_breakout_day": (tc_entry_breakout_day, "突破当天买", ["突破买", "追突破"], "进场", "试过·没试出：两段时间每笔都不如等回踩"),
    "entry_false_break": (tc_entry_false_break, "假跌破收回", ["假跌破", "弹簧", "spring"], "进场", "试过·没试出；要挑这只票自己在涨的时候用"),
    "add_pyramid":     (tc_add_pyramid, "金字塔加仓", ["金字塔"], "加仓", "试过·没试出"),
    "add_oneil":       (tc_add_oneil, "欧奈尔的加法", ["欧奈尔加仓"], "加仓", "试过·没试出"),
    "add_turtle":      (tc_add_turtle, "海龟的加法", ["海龟加仓"], "加仓", "试过·没试出：赚得更多，最深亏也更深"),
    "add_box3":        (tc_add_box3, "按箱体分三笔加", ["箱体加仓", "箱底中轴突破", "4:4:2"], "加仓", "试过：不会多赚，好处是回撤小（比一次下满最深亏损约一半）；箱底那一笔要挑这只票自己大周期在涨的时候"),
    "size_fixed_risk": (tc_size_fixed_risk, "每笔亏固定比例", ["固定风险", "按止损算股数"], "仓位", "默认做法"),
    "size_vol":        (tc_size_vol, "按波动定份数", ["按ATR定仓位", "波动仓位"], "仓位", "试过·没试出"),
    "size_equal":      (tc_size_equal, "每只一样多的钱", ["等金额", "平均分"], "仓位", "试过·没试出"),
    "size_half_kelly": (tc_size_half_kelly, "半凯利", ["凯利", "kelly"], "仓位", "没试过"),
    "sel_52w":         (tc_sel_52w, "创一年新高", ["52周新高", "一年新高"], "选股", "试过·没试出"),
    "sel_template":    (tc_sel_template, "走势模板", ["趋势模板", "米奈尔维尼模板"], "选股", "试过·没试出"),
}


def tc__load_ext():
    pass   # 平铺版：各 tools_*.py 已经在同一个文件里，见文件末尾那几行


# 平铺版：_load_ext() 挪到文件末尾（各 tools_*.py 都摆好以后再并）


def tc__find(name):
    s = str(name or "").strip()
    if s in tc_TOOLS:
        return s
    low = s.lower().replace(" ", "")
    for k, (_, zh, alias, _, _) in tc_TOOLS.items():
        if low == zh.replace(" ", "").lower() or low in [x.lower().replace(" ", "") for x in alias]:
            return k
    for k, (_, zh, alias, _, _) in tc_TOOLS.items():
        if low and (low in zh.replace(" ", "").lower() or any(low in x.lower() or x.lower() in low for x in alias)):
            return k
    return None


def tc__main(data, params=None):
    p = K._as_params(params)
    if str(p.get("tool", "")).lower() in ("list", "清单", ""):
        return {"能算的工具": [{"代号": k, "名字": v[1], "哪一类": v[3], "我们试的结果": v[4]} for k, v in tc_TOOLS.items()],
                "怎么用": "params 里传 tool（代号或名字）；要算股数再传 capital；已经拿着的传 entry、entry_date。"}
    key = tc__find(p.get("tool"))
    if not key:
        return {"error": "工具箱里没有叫「%s」的能算的工具" % p.get("tool"), "能算的工具": [v[1] for v in tc_TOOLS.values()],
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
    bars = daily[-260:]; a = tc__atr(bars); last = bars[-1]["close"]
    fn, zh, _, cat, status = tc_TOOLS[key]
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
            stop = tc__default_stop(be, tc__atr(be), side)
        else:
            stop = tc__default_stop(bars, a, side)
    else:
        stop = tc__default_stop(bars, a, side)
    stop_note = None
    if side == "long" and stop >= entry:
        stop_note = "%s的止损 %s 在进场价 %s 上方，没法用，这里改按「进场价下方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法（前 10 天最低 − 半个 ATR）得出", tc_r2(stop), tc_r2(entry), tc_r2(entry - a))
        stop = entry - a
    if side == "short" and stop <= entry:
        stop_note = "%s的止损 %s 在进场价 %s 下方，没法用，这里改按「进场价上方一个 ATR」也就是 %s 来算。" % ("你给" if p.get("stop") else "默认算法得出", tc_r2(stop), tc_r2(entry), tc_r2(entry + a))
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
           "since": tc__since(bars, p.get("entry_date")), "held": bool(p.get("entry_date")),
           "daily_all": daily, "m5": m5, "h1": K.merge(m5, 12) if m5 else [], "index": idx, "K": K}
    out = fn(ctx)
    res = {"工具": zh, "哪一类": cat, "数据到": bars[-1]["date"][:10], "现价": tc_r2(last), "ATR（14 天）": tc_r2(a),
           "用的进场价": tc_r2(entry), "用的止损": tc_r2(stop) if (not p.get("stop") or stop_note) else "%s（用户给的）" % tc_r2(stop),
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


def tc_main(data, params=None):
    try:
        return tc__main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照工具箱的文字说明回答，并说明这次没算出具体价位。"}




# ======================================================================
# tools_account（probe/工具算_1213/tools_account.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱「按工具算」·要看整个账户的仓位工具（预备-组合 · 《1064》· 2026-12-13）

tool_calc.py 会自动把这里的 TOOLS_EXT 并进去。每样工具要用户的持仓，从 p["positions"] 取：
  positions：一串 {symbol, shares, entry, stop, sector, side, kind, price}
    symbol  代码（必填）        shares  股数 / 个数（必填）        entry  成本价（必填）
    stop    现在的止损（没给就没法算这一笔的风险，会请用户补；这只票自己没给止损时，按「现价 − 2 倍 14 天 ATR」估，同《1128》）
    sector  板块（同板块上限要用）    side  long / short（默认 long）
    kind    个股 / ETF / 杠杆ETF / 币（不给就按代码猜：常见的 2 倍、3 倍 ETF 算杠杆ETF；BTC、ETH 这类算币；其余算个股）
    price   现价（不给就用成本价；只用来算现在的市值）
其他参数：capital 本金；risk_pct 新这一笔亏几成（默认 0.5）；symbol / sector / kind 是「这一笔新单」的；
  grade 好 / 一般 / 差（按机会大小分档用）；recent_results 最近平掉的几笔赚亏（按时间先后，正数赚、负数亏，金额或 R 都行）；
  equity_peak 账户历史最高净值（连亏就减仓用，不给就只看连亏笔数）。
下单那一刻知道什么：只用用户现在告诉我们的持仓，和这只票最后一根已经走完的日线。
"""

t1_LEV = {"TQQQ", "SQQQ", "QLD", "QID", "SOXL", "SOXS", "UPRO", "SPXU", "SPXL", "SPXS", "SSO", "SDS", "TNA", "TZA", "UWM", "TWM", "LABU", "LABD",
       "FAS", "FAZ", "TECL", "TECS", "FNGU", "FNGD", "NUGT", "DUST", "JNUG", "JDST", "UDOW", "SDOW", "DDM", "DXD", "UVXY", "SVXY", "UCO", "SCO",
       "BOIL", "KOLD", "YINN", "YANG", "TMF", "TMV", "NVDL", "TSLL", "CONL", "MSTU", "MSTX", "BITX", "ETHU", "USD", "ROM", "CURE", "DPST", "WEBL"}
t1_COIN = {"BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT", "BTC-USD", "ETH-USD", "SOL", "SOLUSD", "SOLUSDT", "SOL-USD", "XRP", "DOGE"}


def t1__r2(x):
    return None if x is None else round(float(x), 2)


def t1__usd(x):
    return "${:,.2f}".format(x)


def t1__kind(sym, given=None):
    if given:
        g = str(given)
        if "币" in g or g.lower() in ("crypto", "coin"):
            return "币"
        if "杠杆" in g or g.lower() in ("leveraged", "leveraged etf"):
            return "杠杆ETF"
        if g.upper() == "ETF":
            return "ETF"
        return "个股"
    s = str(sym or "").upper().replace(" ", "")
    if s in t1_COIN or s.endswith("USDT") or s.startswith("BTC") or s.startswith("ETH"):
        return "币"
    if s in t1_LEV:
        return "杠杆ETF"
    return "个股"


def t1__slots(kind):
    return 2 if kind in ("杠杆ETF", "币") else 1


def t1__持仓(ctx):
    """把 p["positions"] 理成干净的一串；返回 (持仓, 缺了什么的提醒)。"""
    raw = ctx["p"].get("positions")
    if raw is None:
        return None, []
    if isinstance(raw, str):
        import json
        try:
            raw = json.loads(raw)
        except Exception:
            return None, ["持仓的格式我读不懂"]
    out, miss = [], []
    me = str(ctx["p"].get("symbol") or "").upper()
    for x in raw or []:
        try:
            sym = str(x.get("symbol") or x.get("代码") or "").upper()
            sh = float(x.get("shares") or x.get("股数") or 0)
            en = float(x.get("entry") or x.get("成本") or 0)
        except Exception:
            miss.append("有一笔的格式读不懂"); continue
        if not sym or sh <= 0 or en <= 0:
            miss.append("%s 缺股数或成本价" % (sym or "有一笔")); continue
        side = str(x.get("side") or "long").lower(); side = "short" if side in ("short", "空", "做空") else "long"
        st = x.get("stop", x.get("止损"))
        st = float(st) if st not in (None, "", "None") else None
        估 = False
        if st is None and sym == me:                      # 就是现在看的这只：按现价 − 2 倍 ATR 估
            st = ctx["last"] - 2 * ctx["atr"] if side == "long" else ctx["last"] + 2 * ctx["atr"]; 估 = True
        if st is None:
            miss.append("%s 没给止损" % sym)
        pr = x.get("price") or x.get("现价")
        pr = float(pr) if pr not in (None, "") else (ctx["last"] if sym == me else en)
        k = t1__kind(sym, x.get("kind"))
        if side == "long":
            risk = None if st is None else max(0.0, sh * (en - st))
            保本 = st is not None and st >= en
        else:
            risk = None if st is None else max(0.0, sh * (st - en))
            保本 = st is not None and st <= en
        out.append(dict(symbol=sym, shares=sh, entry=en, stop=st, 止损是估的=估, side=side, kind=k, 名额=t1__slots(k), risk=risk, 已推保本=保本,
                        sector=str(x.get("sector") or x.get("板块") or "").strip() or None, 市值=sh * pr))
    return out, miss


def t1__要持仓(name):
    zh = ("%s：要看你手上已经拿着的单子才算得了。请把持仓告诉我，每一笔要：代码、股数、成本价、现在的止损"
          "（算板块上限还要板块）。比如：AAPL 100 股、成本 150、止损 140、科技。没有持仓就说「空仓」。" % name)
    return {"算出来的": {"缺": "持仓"}, "中文": zh,
            "English": "%s needs your current holdings: symbol, shares, cost and current stop for each (plus sector for the sector cap)." % name}


def t1__新单(ctx):
    """这一笔新单：按默认规矩算的风险金额（本金没给就只能给百分比）。"""
    cap, rp, e, st = ctx["capital"], ctx["risk_pct"], ctx["entry"], ctx["stop"]
    d = abs(e - st)
    if not cap:
        return dict(风险=None, 股数=None, 每股风险=d)
    n = int(cap * rp / 100.0 / d) if d > 0 else 0
    n = min(n, int(cap // e)) if e > 0 else n
    return dict(风险=n * d, 股数=n, 每股风险=d)


# ---------------------------------------------------------------- 同时最多 6 笔（《1128》，我们的规矩）
def t1_acct_slots(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("同时最多几笔")
    side = ctx["side"]; me = str(ctx["p"].get("symbol") or "").upper()
    k_new = t1__kind(me, ctx["p"].get("kind")); need = t1__slots(k_new)
    same = [x for x in pos if x["side"] == side]
    used = sum(x["名额"] for x in same); left = 6 - used
    已有 = [x for x in same if x["symbol"] == me]
    lines = ["%s %s（占 %d 个%s）" % (x["symbol"], x["kind"], x["名额"], "，已推保本也照算" if x["已推保本"] else "") for x in same]
    num = {"同方向已用名额": used, "上限": 6, "还剩": max(left, 0), "这一笔要占": need, "这一笔的品种": k_new,
           "放得下": left >= need, "逐笔": [{"代码": x["symbol"], "品种": x["kind"], "占几个": x["名额"], "已推保本": x["已推保本"]} for x in same]}
    方向 = "多单" if side == "long" else "空单"
    if 已有:
        head = "你手上已经拿着 %s 了，这一笔是在原来那笔上加，不另占名额（加仓要不要做，看加仓那几样工具）。" % me
        ok = True
    elif left >= need:
        head = "放得下：同方向（%s）已经用了 %d 个名额（上限 6），还剩 %d 个；这一笔是%s，要占 %d 个。" % (方向, used, left, k_new, need)
        ok = True
    else:
        head = ("满了：同方向（%s）已经用了 %d 个名额（上限 6），只剩 %d 个；这一笔是%s，要占 %d 个，放不下。"
                "方向、等待区、扳机、止损、目标位照常看，但先别下单：要做这一笔，先平掉手上一笔，或者等一笔走完。"
                "超了以后一次大跌可能一起亏，亏的会比单笔 0.5%% 多得多。挑哪一笔平，你自己定。" % (方向, used, max(left, 0), k_new, need))
        ok = False
    zh = head + ("现在手上：" + "；".join(lines) + "。" if lines else "现在同方向没有持仓。") + \
        "规矩：多单、空单分开数；个股和普通 ETF 一笔占 1 个，杠杆 ETF 和币一笔占 2 个（这一条是经验，没拿历史试过）；推了保本的照样占名额，直到全部平掉。"
    if miss:
        zh += "另外：" + "；".join(miss) + "（不影响数名额）。"
    return {"算出来的": num, "中文": zh,
            "English": "Position slots: %d of 6 used on the %s side; this %s needs %d. %s" % (used, side, k_new, need, "Fits." if ok else "Full: close one first or wait.")}


# ---------------------------------------------------------------- 总风险上限（埃尔德 6%）
def t1_acct_total_risk(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("总风险上限")
    cap = ctx["capital"]; lim = float(ctx["p"].get("total_risk_limit", 6)); lim = int(lim) if lim == int(lim) else lim
    known = [x for x in pos if x["risk"] is not None]; unk = [x["symbol"] for x in pos if x["risk"] is None]
    now = sum(x["risk"] for x in known); new = t1__新单(ctx)
    num = {"手上全部打到止损会亏": t1__r2(now), "这一笔按默认规矩会再亏": t1__r2(new["风险"]), "上限（占本金）": "%s%%" % lim,
           "没给止损、没算进去的": unk, "逐笔": [{"代码": x["symbol"], "打到止损会亏": t1__r2(x["risk"]), "止损是估的": x["止损是估的"]} for x in pos]}
    if not cap:
        zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损，一共会亏 %s。把本金告诉我，我就能算出这占本金几成、离 %s%% 的线还差多少、这一笔还能不能下。" % (t1__usd(now), lim))
        if unk: zh += "这几笔没给止损，没算进去：%s。" % "、".join(unk)
        return {"算出来的": num, "中文": zh + "我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。",
                "English": "Total open risk if every stop is hit: %s. Give me your account size to compare with the %s%% cap." % (t1__usd(now), lim)}
    pct_now = now / cap * 100; pct_new = (now + (new["风险"] or 0)) / cap * 100; room = cap * lim / 100 - now
    num.update({"现在占本金": "%s%%" % t1__r2(pct_now), "加上这一笔占本金": "%s%%" % t1__r2(pct_new), "离上限还能亏": t1__r2(max(room, 0))})
    if pct_new <= lim:
        verdict = "加上这一笔是 %s%%，没到 %s%% 的线，可以下。" % (t1__r2(pct_new), lim)
    elif pct_now < lim:
        sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0
        verdict = "加上这一笔是 %s%%，超了 %s%% 的线；要守这条线，这一笔最多买 %d 股（能亏 %s）。" % (t1__r2(pct_new), lim, sh, t1__usd(room)); num["守线最多买"] = sh
    else:
        verdict = "现在已经 %s%%，到线了，这一笔先别下。" % t1__r2(pct_now)
    zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损一共会亏 %s，占本金（%s）的 %s%%。%s推了保本的（止损在成本或以上）算 0。" % (t1__usd(now), t1__usd(cap), t1__r2(pct_now), verdict))
    if unk: zh += "这几笔没给止损，没算进去，实际只会更多：%s。" % "、".join(unk)
    if any(x["止损是估的"] for x in pos): zh += "这只票你没给止损，按现价减 2 倍日均波动估的。"
    zh += "提醒：我们现在的规矩用的是「同时最多 6 笔」，不是这条；我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。"
    return {"算出来的": num, "中文": zh, "English": "Total open risk %s (%s%% of %s); with this trade %s%% vs a %s%% cap." % (t1__usd(now), t1__r2(pct_now), t1__usd(cap), t1__r2(pct_new), lim)}


# ---------------------------------------------------------------- 按机会大小分档
def t1_acct_grade(ctx):
    g = str(ctx["p"].get("grade") or "").strip(); cap = ctx["capital"]; e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    档 = {"好": 1.5, "一般": 1.0, "差": 0.5}
    if g not in 档:
        return {"算出来的": {"分档": "好 1.5% / 一般 1% / 差 0.5%"},
                "中文": "按机会大小分档：好机会一笔亏 1.5%%，一般的 1%%，差的 0.5%%。你觉得这一笔算好、一般还是差？告诉我，再加上本金，我按止损 %s 算股数。"
                        "提醒：我们拿历史试过，按进场前的几样特征（大周期共振、区间长短、强弱、前一段、量、碰顶次数）事先挑，两段时间都挑不准；多下的那部分主要是下得多，不是挑得准。" % t1__usd(st),
                "English": "Opportunity grading: good 1.5%, normal 1%, weak 0.5% risk. Tell me which this is."}
    rp = 档[g]
    if not cap:
        return {"算出来的": {"这一档亏几成": "%s%%" % rp}, "中文": "按机会大小分档：你定的是「%s」，一笔最多亏本金的 %s%%。把本金告诉我，我按止损 %s 算股数。" % (g, rp, t1__usd(st)),
                "English": "Grade %s: risk %s%% per trade. Tell me your account size." % (g, rp)}
    n = min(int(cap * rp / 100 / d), int(cap // e)) if d > 0 else 0; n0 = min(int(cap * 0.5 / 100 / d), int(cap // e)) if d > 0 else 0
    zh = ("按机会大小分档：你定的是「%s」，一笔最多亏 %s%%（%s）。进场 %s、止损 %s，每股风险 %s，买 %d 股，约占本金 %s%%。"
          "按我们默认的 0.5%% 是 %d 股。提醒：这只票要是打到止损，会亏 %s；连着亏几笔时，好档那几笔亏得是平常的三倍。"
          "我们试的：按进场前的特征事先分好坏，两段时间都分不准。这一档是你自己定的，判断的依据（比如你对这家公司的了解）只有你知道。" % (
              g, rp, t1__usd(cap * rp / 100), t1__usd(e), t1__usd(st), t1__usd(d), n, t1__r2(n * e / cap * 100), n0, t1__usd(n * d)))
    return {"算出来的": {"这一档亏几成": "%s%%" % rp, "股数": n, "按默认 0.5% 的股数": n0, "打到止损会亏": t1__r2(n * d), "占本金": "%s%%" % t1__r2(n * e / cap * 100)},
            "中文": zh, "English": "Grade %s: %s%% risk, %d shares (default 0.5%% would be %d)." % (g, rp, n, n0)}


# ---------------------------------------------------------------- 连亏就减仓
def t1_acct_losing_streak(ctx):
    p = ctx["p"]; res = p.get("recent_results"); cap = ctx["capital"]; peak = p.get("equity_peak")
    if res is None and peak is None:
        return {"算出来的": {"缺": "最近几笔的赚亏、账户最高净值"},
                "中文": "连亏就减仓：连亏 4 笔，或者账户从最高点回撤 8%，每笔的风险减半，赚回来再恢复。请告诉我最近平掉的几笔各是赚是亏（按时间先后），"
                        "以及账户最高的时候有多少钱，我算现在该不该减。",
                "English": "Losing-streak cut: tell me your last closed trades (win/loss in order) and your peak equity."}
    if isinstance(res, str):
        res = [x for x in res.replace("，", ",").split(",") if x.strip()]
    vals = []
    for x in res or []:
        try: vals.append(float(x))
        except Exception:
            s = str(x)
            vals.append(-1.0 if ("亏" in s or "损" in s) else (1.0 if "赚" in s else 0.0))
    streak = 0
    for v in reversed(vals):
        if v < 0: streak += 1
        else: break
    dd = None
    if peak and cap:
        dd = max(0.0, (float(peak) - cap) / float(peak) * 100)
    cut = streak >= 4 or (dd is not None and dd >= 8)
    rp = ctx["risk_pct"] / 2 if cut else ctx["risk_pct"]
    why = []
    if streak >= 4: why.append("已经连亏 %d 笔" % streak)
    if dd is not None and dd >= 8: why.append("账户从最高点回撤了 %s%%" % t1__r2(dd))
    e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    n = min(int(cap * rp / 100 / d), int(cap // e)) if (cap and d > 0) else None
    zh = "连亏就减仓：最近连着亏了 %d 笔%s。" % (streak, "，账户离最高点回撤 %s%%" % t1__r2(dd) if dd is not None else "（账户最高净值没给，只看连亏笔数）")
    if cut:
        zh += "%s，到线了：这一笔的风险减半，从 %s%% 降到 %s%%。" % ("、".join(why), ctx["risk_pct"], rp)
        zh += ("按止损 %s 算，买 %d 股。" % (t1__usd(st), n)) if n is not None else "把本金告诉我，我算减半以后买几股。"
        zh += "赚回来（账户回到最高点附近）再恢复。"
    else:
        zh += "还没到线（连亏 4 笔或回撤 8%%），照常按 %s%% 下。" % ctx["risk_pct"]
        if n is not None: zh += "按止损 %s 算，买 %d 股。" % (t1__usd(st), n)
    zh += "我们试的：放在它适用的情况里，两段时间也没看出稳定的好处；我们这套做法正常就会回撤一两成，回撤线定得太近会一直在减仓。"
    return {"算出来的": {"连亏几笔": streak, "从最高点回撤": None if dd is None else "%s%%" % t1__r2(dd), "要不要减": cut, "这一笔亏几成": "%s%%" % rp, "股数": n},
            "中文": zh, "English": "Losing streak %d%s: %s; risk %s%% this trade." % (streak, "" if dd is None else ", drawdown %s%%" % t1__r2(dd), "cut in half" if cut else "no cut", rp)}


# ---------------------------------------------------------------- 同板块上限
def t1_acct_sector_cap(ctx):
    pos, miss = t1__持仓(ctx)
    if pos is None:
        return t1__要持仓("同板块上限")
    sec = str(ctx["p"].get("sector") or "").strip()
    if not sec:
        secs = sorted({x["sector"] for x in pos if x["sector"]})
        return {"算出来的": {"缺": "这一笔的板块"}, "中文": "同板块上限：同一个板块最多 3 笔，而且这几笔加起来最多亏账户的 3%%。这一笔是哪个板块？告诉我%s。" % (
                    "（你手上已有：" + "、".join(secs) + "）" if secs else ""), "English": "Sector cap: tell me this trade's sector."}
    cap = ctx["capital"]; side = ctx["side"]; maxn = int(ctx["p"].get("sector_max_trades", 3)); maxr = float(ctx["p"].get("sector_max_risk", 3)); maxr = int(maxr) if maxr == int(maxr) else maxr
    same = [x for x in pos if x["sector"] == sec and x["side"] == side]
    nos = [x["symbol"] for x in pos if not x["sector"]]
    r_now = sum(x["risk"] for x in same if x["risk"] is not None); unk = [x["symbol"] for x in same if x["risk"] is None]
    new = t1__新单(ctx)
    num = {"板块": sec, "同板块已有几笔": len(same), "笔数上限": maxn, "同板块打到止损会亏": t1__r2(r_now), "风险上限（占本金）": "%s%%" % maxr,
           "同板块的": [x["symbol"] for x in same]}
    parts = ["同板块上限：「%s」这个板块你手上已经有 %d 笔%s，上限 %d 笔。" % (sec, len(same), "（" + "、".join(num["同板块的"]) + "）" if same else "", maxn)]
    ok = len(same) < maxn
    if not ok:
        parts.append("笔数已经满了，这一笔先别下。")
    if cap:
        pct_now = r_now / cap * 100; pct_new = (r_now + (new["风险"] or 0)) / cap * 100
        num.update({"现在占本金": "%s%%" % t1__r2(pct_now), "加上这一笔占本金": "%s%%" % t1__r2(pct_new)})
        parts.append("这几笔全部打到止损会亏 %s，占本金 %s%%；加上这一笔是 %s%%（上限 %s%%）。" % (t1__usd(r_now), t1__r2(pct_now), t1__r2(pct_new), maxr))
        if ok and pct_new > maxr:
            room = cap * maxr / 100 - r_now
            if room <= 0: parts.append("风险已经到线，这一笔先别下。"); ok = False
            else:
                sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0; num["守线最多买"] = sh
                parts.append("要守这条线，这一笔最多买 %d 股。" % sh)
        elif ok:
            parts.append("两条线都没到，可以下。")
    else:
        parts.append("这几笔全部打到止损会亏 %s。把本金告诉我，我算这占本金几成、还能不能下。" % t1__usd(r_now))
    if unk: parts.append("这几笔没给止损，风险没算进去：%s。" % "、".join(unk))
    if nos: parts.append("这几笔没写板块，没算进来：%s。" % "、".join(nos))
    parts.append("我们试的：放在它适用的情况里，两段时间也没看出稳定的好处。")
    num["能下"] = ok
    return {"算出来的": num, "中文": "".join(parts), "English": "Sector cap for %s: %d of %d trades; %s." % (sec, len(same), maxn, "ok" if ok else "full")}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
t1_TOOLS_EXT = {
    "acct_slots":         (t1_acct_slots, "同时最多 6 笔", ["同时最多几笔", "6笔", "名额", "持仓笔数上限", "最多拿几只"], "仓位",
                           "我们的规矩：同时最多 6 笔两段时间都站得住；杠杆 ETF 和币一笔算两笔是经验，没拿历史试过"),
    "acct_total_risk":    (t1_acct_total_risk, "总风险上限", ["总风险", "6%规则", "埃尔德6%", "组合风险上限"], "仓位",
                           "试过：十只票左右的账户里几乎碰不到这条线，加不加一个样"),
    "acct_grade":         (t1_acct_grade, "按机会大小分档", ["分档", "好机会多下", "ABC档", "A档B档"], "仓位", "试过·没试出"),
    "acct_losing_streak": (t1_acct_losing_streak, "连亏就减仓", ["连亏减仓", "回撤减仓", "手风不顺减仓"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "acct_sector_cap":    (t1_acct_sector_cap, "同板块上限", ["板块上限", "同一板块最多几笔", "行业上限"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
}


# ======================================================================
# tools_entry_add（probe/工具算_1213/tools_entry_add.py）
# ======================================================================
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

t2_r2 = tc_r2   # 平铺版：原来 from tool_calc import r2
t2__usd = tc__usd   # 平铺版：原来 from tool_calc import _usd
t2__sma = tc__sma   # 平铺版：原来 from tool_calc import _sma
t2__size_note = tc__size_note   # 平铺版：原来 from tool_calc import _size_note
t2__shares = tc__shares   # 平铺版：原来 from tool_calc import _shares


# ---------------------------------------------------------------- 小零件
def t2__d(b):
    return b["date"][:10]


def t2__vavg(bars, n, end=None):
    """bars[end-n:end] 的平均量（end 默认是最后一根之前，不含今天）。"""
    end = len(bars) - 1 if end is None else end
    seg = bars[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def t2__trend_note(ctx):
    """这只票自己的日线趋势：收盘在 50 日线上、50 日线比 10 天前高 → 上涨趋势。"""
    c = ctx["closes"]
    m50 = t2__sma(c, 50); m50p = sum(c[-60:-10]) / 50.0 if len(c) >= 60 else None
    up = bool(m50 and m50p and c[-1] > m50 and m50 > m50p)
    return up, m50


def t2__index_down(ctx):
    """大盘（SPY）收盘在 200 日线下 → 算大盘在跌。没给大盘数据返回 None。"""
    ix = ctx.get("index") or []
    if len(ix) < 200:
        return None
    c = [x["close"] for x in ix]
    return c[-1] < sum(c[-200:]) / 200.0


def t2__first_stop(ctx):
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
    upto = [b for b in bars if ed and t2__d(b) < str(ed)[:10]]
    pre = upto[-10:] or ctx["bars"][-10:]
    a = ctx["K"].atr(upto[-(14 + 1):]) if len(upto) >= 2 else ctx["atr"]   # 进场那时候的 ATR（进场前一天为止的 14 天），不用今天的
    est = min(b["low"] for b in pre) - 0.5 * a
    if est >= e:   # 进场价比那 10 天的最低还低（多半是低吸进的），估出来的止损在进场价上方，没法用
        return e - a, "按进场价下方一个 ATR 估的"
    return est, "按进场前 10 天最低减半个 ATR 估的"


def t2__user_stop(ctx):
    v = ctx["p"].get("stop")
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def t2__held_shares(ctx):
    v = ctx["p"].get("shares")
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def t2__need_entry_date(name):
    zh = "%s：这个工具是给已经拿着的单子用的。把你的进场日期和进场价告诉我（还有现在的止损），我才能按你那一笔算。" % name
    return {"算出来的": {}, "中文": zh, "English": "%s needs an open position: tell me your entry date, entry price and current stop." % name}


# ---------------------------------------------------------------- 三、进场
def t2_entry_vol_dryup(ctx):
    """缩量回调后放量启动（拉希克）：连着回调 3~7 天、量越来越小；第一根放量（50 日均量的 1.3 倍以上）阳线越过前一天高点时买。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; up, m50 = t2__trend_note(ctx); v50 = t2__vavg(b, 50)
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
    num = {"这只票在上涨趋势里（收在 50 日线上、50 日线向上）": up, "50 日线": t2_r2(m50), "连着回调了几天": n,
           "回调里的量越来越小": bool(shrink), "回调最低": t2_r2(plow), "放量要到（50 日均量的 1.3 倍）": t2_r2(1.3 * v50) if v50 else None}
    if not up:
        zh = "缩量回调后放量启动：这只票现在不在上涨趋势里（收盘 %s，50 日线 %s%s），这个工具是给上涨趋势里的短回调用的，下跌趋势里出现多半只是反弹，现在用不上。" % (
            t2__usd(t["close"]), t2__usd(m50 or 0), "" if (m50 and t["close"] > m50) else "，收在线下")
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: the stock is not in an uptrend now, so this setup does not apply."}
    if trig_today and setup:
        ent = max(t["open"], b[-2]["high"])          # 越过前一天高点那一刻的价（开盘就跳过去的按开盘价）
        num, szh, sen = t2__merge_size(num, ctx, ent, st)
        num.update({"今天算触发": True, "进场价（越过昨天高点那一刻）": t2_r2(ent), "今天收盘": t2_r2(t["close"]), "止损（回调最低下半个 ATR）": t2_r2(st)})
        zh = "缩量回调后放量启动：前面连着回调了 %d 天、量一天比一天小，回调最低 %s；今天放量（量是 50 日均量的 %s 倍）收阳、盘中越过了昨天的高点 %s，算触发。规矩是越过那一刻买，按 %s 算（今天收在 %s）；止损放回调最低下面半个 ATR，%s。%s" % (
            n, t2__usd(plow), t2_r2(t["volume"] / v50), t2__usd(b[-2]["high"]), t2__usd(ent), t2__usd(t["close"]), t2__usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: %d-day pullback on shrinking volume, triggered today above %s; entry %s, stop %s. %s" % (n, t2__usd(b[-2]["high"]), t2__usd(ent), t2__usd(st), sen)}
    if setup:
        trig = t["high"]; num, szh, sen = t2__merge_size(num, ctx, trig, st)
        num.update({"今天算触发": False, "等的价（越过今天最高）": t2_r2(trig), "止损（回调最低下半个 ATR）": t2_r2(st)})
        zh = "缩量回调后放量启动：已经连着回调 %d 天、量一天比一天小，回调最低 %s，样子对了。还差最后一步：等哪天放量（量到 %s 股以上，平时的 1.3 倍）收阳、并且越过前一天高点——明天就是越过 %s。越过那天进，止损放 %s（回调最低下面半个 ATR）。回调拉长到 7 天以上还没启动，就不算这个样子了。%s" % (
            n, t2__usd(plow), "{:,.0f}".format(1.3 * v50), t2__usd(trig), t2__usd(st), szh)
        return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: setup in place (%d down days on shrinking volume). Buy on an up day above %s with volume at least %s; stop %s. %s" % (n, t2__usd(trig), "{:,.0f}".format(1.3 * v50), t2__usd(st), sen)}
    why = "现在没有在回调" if n == 0 else ("只回调了 %d 天，要 3~7 天" % n if n < 3 else ("回调了 %d 天，超过 7 天就不算短回调了" % n if n > 7 else "回调了 %d 天，但量没有越缩越小" % n))
    zh = "缩量回调后放量启动：这只票在上涨趋势里，但%s，样子还没出来。要等它连着跌 3~7 天、量一天比一天小，再出一根放量（平时的 1.3 倍以上）越过前一天高点的阳线，那天才进。" % why
    return {"算出来的": num, "中文": zh, "English": "Volume dry-up pullback: uptrend, but no qualifying pullback yet (%s down days)." % n}


def t2__merge_size(num, ctx, entry, stop):
    s, szh, sen = t2__size_note(dict(ctx, entry=entry), stop)
    out = dict(num); out.update(s)
    return out, szh, sen


def t2_entry_pocket_pivot(ctx):
    """口袋支点（莫拉莱斯和卡彻）：还在平台里，某天上涨的量比过去 10 天里任何一天下跌的量都大。"""
    b = ctx["bars"]; a = ctx["atr"]; t = b[-1]; c = ctx["closes"]
    top40 = max(x["high"] for x in b[-41:-1]); bot40 = min(x["low"] for x in b[-41:-1])
    prev10 = b[-11:-1]
    downs = [x["volume"] for j, x in enumerate(prev10) if x["close"] < b[len(b) - 12 + j]["close"]]
    vmax = max(downs) if downs else 0.0
    in_base = t["close"] <= top40 * 1.0 and (top40 - bot40) <= 0.35 * top40
    m10, m50 = t2__sma(c, 10), t2__sma(c, 50)
    above = bool(m50 and t["close"] > m50)
    up_day = t["close"] > b[-2]["close"]
    hit = bool(up_day and vmax and t["volume"] > vmax and in_base and above)
    mk = t2__index_down(ctx)
    st = t["low"] - 0.5 * a
    num = {"平台（前 40 天）": {"顶": t2_r2(top40), "底": t2_r2(bot40), "深": "%s%%" % t2_r2((top40 - bot40) / top40 * 100)}, "还在平台里": bool(in_base),
           "收在 50 日线上方": above, "50 日线": t2_r2(m50), "过去 10 天下跌日的最大量": t2_r2(vmax), "今天收涨": up_day, "今天的量": t2_r2(t["volume"]),
           "今天算口袋支点": hit, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这个工具在大盘跌的时候别用。" if mk else "")
    if not in_base:
        zh = "口袋支点：这个工具要股价还在平台里（还没突破）的时候用。前 40 天的平台是 %s 到 %s，%s，现在用不上。" % (
            t2__usd(bot40), t2__usd(top40), "今天已经收在平台顶上方，算突破了，改看「突破当天买」或「突破后等回踩」" if t["close"] > top40 else "这个区间太宽（深 %s%%，超过三成五），不算平台" % t2_r2((top40 - bot40) / top40 * 100))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: price is not inside a base now, so it does not apply."}
    if not above:
        zh = "口袋支点：还在平台里，但收盘 %s 在 50 日线 %s 下面，这时候放量上涨多半是反弹，不算。等收回 50 日线上方再看。" % (t2__usd(t["close"]), t2__usd(m50 or 0))
        return {"算出来的": num, "中文": zh + mk_zh, "English": "Pocket pivot: inside the base but below the 50-day line; not valid."}
    if hit:
        num, szh, sen = t2__merge_size(num, ctx, t["close"], st)
        num["止损（今天最低下半个 ATR）"] = t2_r2(st)
        zh = "口袋支点：股价还在平台里（%s 到 %s），今天收涨，量 %s 股，比过去 10 天里最大的那根下跌量 %s 股还大，算口袋支点。按今天收盘 %s 进，比突破平台顶 %s 早一步；止损放今天最低下面半个 ATR，%s。%s%s" % (
            t2__usd(bot40), t2__usd(top40), "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), t2__usd(t["close"]), t2__usd(top40), t2__usd(st), szh, mk_zh)
        return {"算出来的": num, "中文": zh, "English": "Pocket pivot today: up-day volume %s beats the largest down-day volume of the last 10 days (%s). Entry %s, stop %s. %s" % (
            "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), t2__usd(t["close"]), t2__usd(st), sen)}
    zh = "口袋支点：股价还在平台里（%s 到 %s），收在 50 日线上方。今天%s。门槛是：哪天收涨、而且量超过 %s 股（过去 10 天里最大的那根下跌量），那天收盘进，止损放当天最低下面半个 ATR。%s" % (
        t2__usd(bot40), t2__usd(top40), "收跌，不算" if not up_day else "收涨但量 %s 股没超过门槛" % "{:,.0f}".format(t["volume"]), "{:,.0f}".format(vmax), mk_zh)
    return {"算出来的": num, "中文": zh, "English": "Pocket pivot: in a base above the 50-day; wait for an up day with volume above %s." % "{:,.0f}".format(vmax)}


def t2_entry_vcp(ctx):
    """波动一次比一次小以后买（米勒维尼）：平台里的回调一次比一次浅，量也缩，突破最后那个小高点买。"""
    b = ctx["bars"][-130:]; a = ctx["atr"]; last = ctx["last"]; up, m50 = t2__trend_note(ctx)
    hs, ls = ctx["K"].swings(b, 3)
    piv = ctx["K"].zigzag(b, hs, ls, 1.0 * a)
    # 一次「收缩」= 一个高点到它后面的低点
    cons = []
    for j in range(len(piv) - 1):
        if piv[j][1] == "H" and piv[j + 1][1] == "L":
            hi, lo = piv[j][2], piv[j + 1][2]
            vol = sum(x["volume"] for x in b[piv[j][0]:piv[j + 1][0] + 1]) / max(1, piv[j + 1][0] - piv[j][0] + 1)
            cons.append({"高点日期": t2__d(b[piv[j][0]]), "高点": hi, "低点日期": t2__d(b[piv[j + 1][0]]), "低点": lo, "回调": (hi - lo) / hi * 100, "量": vol, "_i": piv[j][0]})
    # 从最近往前，取回调一次比一次浅的那一串（至少 2 次）
    seq = []
    for cc in reversed(cons):
        if not seq or cc["回调"] > seq[0]["回调"]:
            seq.insert(0, cc)
        else:
            break
    seq = seq[-4:]
    rows = [{"高点": t2_r2(x["高点"]), "高点日期": x["高点日期"], "低点": t2_r2(x["低点"]), "低点日期": x["低点日期"], "回调": "%s%%" % t2_r2(x["回调"])} for x in seq]
    num = {"这只票在上涨趋势里": up, "最近几次回调（从早到晚）": rows}
    if not up:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：这个工具是给强势股的中继平台用的。这只票现在不在上涨趋势里（收在 50 日线 %s %s，或 50 日线没在往上走），现在用不上。" % (
            t2__usd(m50 or 0), "下面" if (m50 and last < m50) else "附近"), "English": "VCP: the stock is not in an uptrend now, so it does not apply."}
    if len(seq) < 2:
        return {"算出来的": num, "中文": "波动一次比一次小以后买：最近半年里认不出「回调一次比一次浅」的样子（要至少两次回调、后一次比前一次浅）。现在用不上，等平台走出来再看。",
                "English": "VCP: no sequence of shrinking pullbacks found in the last six months."}
    vol_shrink = seq[-1]["量"] < seq[0]["量"]
    last_c = seq[-1]; pivot = last_c["高点"]; st = last_c["低点"] - 0.5 * a
    after = b[[x["_i"] for x in seq][-1]:]
    broke = last > pivot
    loose = seq[-1]["回调"] > 15
    num.update({"量也在缩": bool(vol_shrink), "买点（最后那次回调的高点）": t2_r2(pivot), "止损（最后那次回调的低点下半个 ATR）": t2_r2(st), "已经收盘突破": broke,
                "最后那次回调还超过 15%（不够紧）": loose})
    num2, szh, sen = t2__merge_size(num, ctx, pivot, st)
    shape = "、".join(x["回调"] for x in rows)
    zh = "波动一次比一次小以后买：最近 %d 次回调分别是 %s，一次比一次浅%s。买点在最后那次回调的高点 %s：哪天放量收盘站上去就买，止损放最后那次回调的低点下面半个 ATR，也就是 %s。" % (
        len(rows), shape, "，量也在缩" if vol_shrink else "，但量没有跟着缩（这一条不够好）", t2__usd(pivot), t2__usd(st))
    if broke:
        zh += "现价 %s 已经在买点上方%s。" % (t2__usd(last), "，离买点超过 5%，不追了" if last > pivot * 1.05 else "，还在买点上方 5% 以内")
    else:
        zh += "现价 %s，还差 %s%% 到买点。" % (t2__usd(last), t2_r2((pivot - last) / last * 100))
    if loose:
        zh += "注意：最后那次回调还有 %s%%，不够紧（一般要收到 10%% 以内），松垮的平台别用这个工具。" % t2_r2(seq[-1]["回调"])
    return {"算出来的": num2, "中文": zh + szh, "English": "VCP: pullbacks %s shrinking; pivot %s, stop %s. %s" % (shape, t2__usd(pivot), t2__usd(st), sen)}


# ---------------------------------------------------------------- 五、加仓减仓
def t2__bases(daily, a):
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
                out.append({"从": t2__d(daily[hh_i]), "到": t2__d(daily[i - 1]), "顶": hh, "底": low, "突破日": t2__d(x)})
            hh, hh_i, low = x["high"], i, x["low"]
        else:
            low = min(low, x["low"])
    cur = None
    if len(daily) - 1 - hh_i >= 10 and (hh - low) / hh <= 0.35:
        cur = {"从": t2__d(daily[hh_i]), "顶": hh, "底": low, "天数": len(daily) - 1 - hh_i}
    return out, cur


def t2_c_below200(ctx):
    c = ctx["closes"]
    return len(c) >= 200 and c[-1] < sum(c[-200:]) / 200.0


def t2_add_new_base(ctx):
    """新平台突破再加（达瓦斯、欧奈尔）：涨了一段、横出一个新平台，再突破时加。前提：第一笔止损已经在成本上方；别用：已经是第四五个平台。"""
    if not ctx["held"]:
        return t2__need_entry_date("新平台突破再加")
    e = ctx["entry"]; a = ctx["atr"]; us = t2__user_stop(ctx); last = ctx["last"]
    bases, cur = t2__bases(ctx["daily_all"], a)
    num = {"进场价": t2_r2(e), "你现在的止损": t2_r2(us) if us is not None else "没给", "止损在成本上方": bool(us is not None and us >= e)}
    if bases is None:
        return {"算出来的": num, "中文": "新平台突破再加：要一年以上的日线才数得出平台，这只票的数据不够。", "English": "New-base add: not enough history to count bases."}
    if t2_c_below200(ctx):
        return {"算出来的": num, "中文": "新平台突破再加：现价收在 200 日线下面，不在一轮上涨里，没有新平台可加。", "English": "New-base add: price is below the 200-day line; no advancing base."}
    since = [x for x in bases if x["突破日"] >= str(ctx["p"].get("entry_date"))[:10]]
    nth = len(bases) + (1 if cur else 0)
    num.update({"这一轮上涨里第几个平台（从站上 200 日线算起）": nth, "进场以后突破过的平台": [{"顶": t2_r2(x["顶"]), "底": t2_r2(x["底"]), "突破日": x["突破日"]} for x in since]})
    gate = "" if (us is not None and us >= e) else ("先说前提：你的止损%s，还没挪到成本 %s 以上。这个工具要第一笔已经保本才加，现在不该加。下面的价位先给你备着。" % (
        "没告诉我" if us is None else "在 %s" % t2__usd(us), t2__usd(e)))
    late = "注意：这已经是这一轮上涨里第 %d 个平台，第四五个平台以后突破常常是最后一冲，别再加。" % nth if nth >= 4 else ""
    if cur:
        top, bot = cur["顶"], cur["底"]; st = bot - 0.5 * a
        num.update({"现在的平台": {"从": cur["从"], "横了几天": cur["天数"], "顶": t2_r2(top), "底": t2_r2(bot)}, "加仓价（收盘站上平台顶）": t2_r2(top), "加的那部分止损（平台底下半个 ATR）": t2_r2(st)})
        num2, szh, sen = t2__merge_size(num, ctx, top, st)
        zh = gate + "新平台突破再加：从 %s 起横了 %d 天，新平台是 %s 到 %s。哪天放量收盘站上 %s 就加，加的那部分止损放平台底下面半个 ATR，%s；加完以后整笔的止损至少挪到第一笔的成本 %s。这是这一轮上涨里第 %d 个平台。%s%s" % (
            cur["从"], cur["天数"], t2__usd(bot), t2__usd(top), t2__usd(top), t2__usd(st), t2__usd(e), nth, late, szh)
        return {"算出来的": num2, "中文": zh, "English": "New-base add: current base %s to %s (%d days). Add on a close above %s; stop for the add %s. Base #%d. %s" % (t2__usd(bot), t2__usd(top), cur["天数"], t2__usd(top), t2__usd(st), nth, sen)}
    cnt = "这一轮上涨里已经走完 %d 个平台。" % nth if nth else "这一轮上涨里还没走出过完整的平台。"
    zh = gate + "新平台突破再加：现在没有在横盘（最近一次新高到现在不到 10 天，或者回撤超过三成五），没有新平台可加。等它涨完一段、横出 15 天以上的平台再看。%s%s" % (cnt, late)
    return {"算出来的": num, "中文": zh, "English": "New-base add: no new base forming right now."}


def t2_add_pullback_50(ctx):
    """回踩不破再加（欧奈尔）：第一次回到 50 日线（10 周线）、缩量守住时加。别用：放量跌破的。"""
    if not ctx["held"]:
        return t2__need_entry_date("回踩不破再加")
    b = ctx["bars"]; a = ctx["atr"]; c = ctx["closes"]; e = ctx["entry"]; us = t2__user_stop(ctx); t = b[-1]
    if len(c) < 60:
        return {"算出来的": {}, "中文": "回踩不破再加：要 60 根以上日线才算得出 50 日线，数据不够。", "English": "Needs at least 60 daily bars."}
    ma = [sum(c[i - 49:i + 1]) / 50.0 for i in range(49, len(c))]; off = 49
    m50 = ma[-1]; v50 = t2__vavg(b, 50)
    ed = str(ctx["p"].get("entry_date"))[:10]
    idx = [i for i in range(len(b)) if t2__d(b[i]) >= ed and i >= off]
    touches = [i for i in idx if b[i]["low"] <= ma[i - off] * 1.01]
    broke = [i for i in idx if b[i]["close"] < ma[i - off] and v50 and b[i]["volume"] >= 1.2 * v50]
    today_touch = t["low"] <= m50 * 1.01; hold = t["close"] >= m50; quiet = v50 and t["volume"] < v50
    first = len([i for i in touches if i < len(b) - 1]) == 0
    st = m50 - a
    num = {"进场价": t2_r2(e), "50 日线": t2_r2(m50), "离现价": "%s%%" % t2_r2((ctx["last"] - m50) / ctx["last"] * 100), "进场以后碰过 50 日线几次（含今天）": len(touches),
           "进场以后放量跌破过": bool(broke), "今天碰到 50 日线（1% 以内）": bool(today_touch), "今天收在线上": bool(hold), "今天缩量（不到 50 日均量）": bool(quiet),
           "加的那部分止损（50 日线下一个 ATR）": t2_r2(st)}
    gate = "" if (us is not None and us >= e) else "前提：这个工具要第一笔已经赚钱、止损挪到成本上方才加（你的止损%s）。" % ("没告诉我" if us is None else "在 %s，还在成本 %s 下面" % (t2__usd(us), t2__usd(e)))
    if broke:
        zh = "回踩不破再加：进场以后 %s 那天已经放量收破 50 日线，这个工具不用在放量跌破过的票上，现在不加。" % t2__d(b[broke[-1]])
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: the stock already broke the 50-day line on heavy volume since entry; do not add."}
    if today_touch and hold and quiet and first:
        num2, szh, sen = t2__merge_size(num, ctx, t["close"], st)
        zh = "回踩不破再加：进场以后第一次回到 50 日线（%s），今天最低 %s 碰到了、收盘 %s 守在线上，量只有平时的 %s%%，算缩量守住。照这个办法今天收盘加，加的那部分止损放 50 日线下面一个 ATR，%s。%s" % (
            t2__usd(m50), t2__usd(t["low"]), t2__usd(t["close"]), t2_r2(t["volume"] / v50 * 100), t2__usd(st), szh)
        return {"算出来的": num2, "中文": gate + zh, "English": "Pullback add: first test of the 50-day (%s) held on light volume today; add at %s, stop %s. %s" % (t2__usd(m50), t2__usd(t["close"]), t2__usd(st), sen)}
    if not first:
        zh = "回踩不破再加：进场以后已经回到过 50 日线 %d 次，这个工具只算第一次回踩；第二三次再回来，守住的把握小很多。现在 50 日线在 %s。" % (len([i for i in touches if i < len(b) - 1]), t2__usd(m50))
        return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: only the first test of the 50-day counts; this one is not the first."}
    zh = "回踩不破再加：50 日线现在在 %s，离现价 %s%%，进场以后还没回来碰过。等哪天价格回到线附近（1%% 以内）、收盘守在线上、量比平时小，那天收盘加；加的那部分止损放线下一个 ATR（按今天的线位是 %s）。放量跌破就不加了。50 日线每天会动，每天收盘后看一眼。" % (
        t2__usd(m50), t2_r2((ctx["last"] - m50) / ctx["last"] * 100), t2__usd(st))
    return {"算出来的": num, "中文": gate + zh, "English": "Pullback add: wait for the first light-volume test of the 50-day line (now %s); add on a close that holds it." % t2__usd(m50)}


def t2_add_after_breakeven(ctx):
    """保本以后才许加：第一笔的止损挪到成本之后，才考虑加。"""
    if not ctx["held"]:
        return t2__need_entry_date("保本以后才许加")
    e = ctx["entry"]; us = t2__user_stop(ctx); fs, src = t2__first_stop(ctx); R = e - fs; seg = ctx["since"]
    hh = max(x["high"] for x in seg); tgt = e + 1.5 * R
    num = {"进场价": t2_r2(e), "第一笔止损": t2_r2(fs), "从哪来": src, "一倍风险": t2_r2(R), "进场以来最高": t2_r2(hh), "默认挪成本的价（1.5 倍风险）": t2_r2(tgt),
           "到过挪成本的价": hh >= tgt, "你现在的止损": t2_r2(us) if us is not None else "没给"}
    if us is not None and us >= e and ctx["last"] < us:
        num["现在许加"] = False
        zh = "保本以后才许加：你的止损 %s 在成本上方，但现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (t2__usd(us), t2__usd(ctx["last"]))
    elif us is not None and us >= e:
        num["现在许加"] = True
        zh = "保本以后才许加：你的止损 %s 已经在成本 %s 上方，第一笔最坏也不亏了，许加。加的时候按加的那一笔自己的止损算股数，加完以后整笔的止损不低于成本。具体在哪加，看「新平台突破再加」或「回踩不破再加」。" % (t2__usd(us), t2__usd(e))
    elif ctx["last"] < fs:
        num["现在许加"] = False
        zh = "保本以后才许加：第一笔止损 %s（%s），现在价格 %s 已经在止损下面，照规矩这笔该走了，不加。" % (t2__usd(fs), src, t2__usd(ctx["last"]))
    elif hh >= tgt and ctx["last"] < e:
        num["现在许加"] = False
        zh = "保本以后才许加：进场以来最高到过 %s，过了挪成本的价 %s（1.5 倍风险）；照默认做法，那时止损就该挪到成本 %s，这笔回到成本时就该保本出场了。现在价格 %s，已经在成本下面、亏着，不加。" % (
            t2__usd(hh), t2__usd(tgt), t2__usd(e), t2__usd(ctx["last"]))
    elif hh >= tgt:
        num["现在许加"] = "先挪止损"
        zh = "保本以后才许加：进场以来最高到过 %s，过了我们默认挪成本的价 %s（1.5 倍风险）。照默认做法，止损应该已经挪到成本 %s 了%s。先把止损挪到成本，挪完就许加。" % (
            t2__usd(hh), t2__usd(tgt), t2__usd(e), "，你给的止损是 %s，还没挪" % t2__usd(us) if us is not None else "")
    else:
        num["现在许加"] = False
        zh = "保本以后才许加：进场 %s，第一笔止损 %s（%s），一倍风险 %s。进场以来最高 %s，还没到挪成本的价 %s（1.5 倍风险）。止损还在成本下面，现在不许加；等涨到 %s、平一半并把止损挪到成本以后再说。" % (
            t2__usd(e), t2__usd(fs), src, t2__usd(R), t2__usd(hh), t2__usd(tgt), t2__usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Add only after breakeven: entry %s, 1R %s, breakeven trigger %s; adding is %s." % (
        t2__usd(e), t2__usd(R), t2__usd(tgt), "allowed" if num["现在许加"] is True else "not allowed yet")}


def t2_trim_far_200(ctx):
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
    sh = t2__held_shares(ctx); cut = sh // 3 if sh else None
    num = {"200 日线": t2_r2(m200), "现价比 200 日线高": "%s%%" % t2_r2(ratio * 100), "高出一半的线": t2_r2(1.5 * m200), "过了这条线": far,
           "一年里的天量（最近 5 天以前）": t2_r2(vmax), "最近 5 天有没有天量却涨不动": [t2__d(b[j]) for j in cand], "照这个办法该减": bool(far and cand), "减几股（三分之一）": cut}
    if not far:
        zh = "离 200 日线太远减仓：200 日线在 %s，现价 %s %s，还没到高出一半（%s）。这一条现在不用管。" % (
            t2__usd(m200), t2__usd(last), ("比它高 %s%%" % t2_r2(ratio * 100)) if ratio >= 0 else ("在它下面 %s%%" % t2_r2(-ratio * 100)), t2__usd(1.5 * m200))
    elif cand:
        j = cand[-1]
        chg = b[j]["close"] - b[j - 1]["close"]
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，过了一半；%s 那天出了一年来最大的量（%s 股），收盘却%s，算天量涨不动。照这个办法先减三分之一%s。" % (
            t2__usd(last), t2__usd(m200), t2_r2(ratio * 100), t2__d(b[j]), "{:,.0f}".format(b[j]["volume"]), ("只涨了 %s" % t2__usd(chg)) if chg >= 0 else ("跌了 %s" % t2__usd(-chg)),
            "，你拿着 %s 股，减 %s 股" % (sh, cut) if sh else "（把你拿着几股告诉我，我算减多少股）")
    else:
        zh = "离 200 日线太远减仓：现价 %s 比 200 日线 %s 高了 %s%%，已经过了一半，离得很远了。但最近 5 天没出现天量涨不动（量要超过一年里的最大量 %s 股、价格涨不到 0.3 个 ATR），先不减；出现那天再减三分之一。" % (
            t2__usd(last), t2__usd(m200), t2_r2(ratio * 100), "{:,.0f}".format(vmax))
    return {"算出来的": num, "中文": zh, "English": "Trim when far above the 200-day: price is %s%% above the 200-day (%s). %s" % (
        t2_r2(ratio * 100), t2__usd(m200), "Trim one third." if (far and cand) else "No trim signal now.")}


def t2_trim_pre_earnings(ctx):
    """减仓：财报前（经验）：财报前浮盈不到 1 倍风险的先平；到过第一目标的只留四分之一。"""
    p = ctx["p"]; ed = p.get("earnings_date")
    if not ctx["held"]:
        return t2__need_entry_date("财报前减仓")
    if not ed:
        return {"算出来的": {}, "中文": "财报前减仓：要知道下一次财报是哪天（盘前发还是盘后发）。把财报日期告诉我，我按你这一笔算该平多少。",
                "English": "Pre-earnings trim: tell me the next earnings date (and whether it is before the open or after the close)."}
    try:
        edd = _dt.date.fromisoformat(str(ed)[:10])
    except ValueError:
        return {"算出来的": {}, "中文": "财报前减仓：财报日期「%s」看不懂，请按 2021-07-27 这样的格式给。" % ed, "English": "Unreadable earnings date."}
    before_open = str(p.get("timing", "")).lower() in ("before_open", "bmo", "盘前")
    asof = _dt.date.fromisoformat(t2__d(ctx["bars"][-1]))
    e = ctx["entry"]; fs, src = t2__first_stop(ctx); R = e - fs; last = ctx["last"]; hh = max(x["high"] for x in ctx["since"])
    pr = (last - e) / R if R > 0 else 0; tgt = e + 1.5 * R; hit_t = hh >= tgt
    sh = t2__held_shares(ctx)
    act_day = "财报前一个交易日收盘前" if before_open else "财报当天收盘前"
    num = {"财报日": str(edd), "盘前还是盘后": "盘前发" if before_open else ("盘后发" if str(p.get("timing", "")).lower() in ("after_close", "amc", "盘后") else "盘后发（你没说，按盘后算）"), "离今天几个自然日": (edd - asof).days,
           "进场价": t2_r2(e), "第一笔止损": t2_r2(fs), "一倍风险": t2_r2(R), "现在浮盈是几倍风险": t2_r2(pr), "第一目标（1.5 倍风险）": t2_r2(tgt), "到过第一目标": hit_t,
           "最晚什么时候动": act_day}
    if edd < asof:
        return {"算出来的": num, "中文": "财报前减仓：你给的财报日 %s 已经过了（数据到 %s）。把下一次的财报日告诉我。" % (edd, asof), "English": "That earnings date has passed."}
    if hit_t:
        keep = sh // 4 if sh else None
        num.update({"照这个办法": "只留四分之一", "留几股": keep, "平几股": (sh - keep) if sh else None})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔到过第一目标 %s（1.5 倍风险），照这个办法财报前只留四分之一%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, t2__usd(tgt), "：拿着 %s 股，平 %s 股、留 %s 股" % (sh, sh - keep, keep) if sh else "（把拿着几股告诉我，我算平多少）")
    elif pr < 1:
        num.update({"照这个办法": "全平", "平几股": sh})
        zh = "财报前减仓：财报在 %s（%s），还有 %d 天，%s要动。你这一笔现在浮盈只有 %s 倍风险（现价 %s，进场 %s，一倍风险 %s），不到 1 倍，照这个办法财报前先全平%s。" % (
            edd, num["盘前还是盘后"], (edd - asof).days, act_day, t2_r2(pr), t2__usd(last), t2__usd(e), t2__usd(R), "，%s 股都平掉" % sh if sh else "")
    else:
        num.update({"照这个办法": "这条规矩没说要动"})
        zh = "财报前减仓：财报在 %s（%s）。你这一笔浮盈 %s 倍风险，过了 1 倍，但还没到过第一目标 %s。这条规矩只管两头（不到 1 倍的全平、到过第一目标的留四分之一），这种情况没说要减；照你原来的止损拿着。" % (
            edd, num["盘前还是盘后"], t2_r2(pr), t2__usd(tgt))
    zh += "第一笔止损是%s。" % src if src.startswith("按") else ""
    return {"算出来的": num, "中文": zh, "English": "Pre-earnings trim: earnings %s; open profit %sR; %s." % (edd, t2_r2(pr), num["照这个办法"])}


# ---------------------------------------------------------------- 二、止盈
def t2_hold_8w(ctx):
    """三周涨两成就多拿（欧奈尔）：突破后 3 周内就涨了 20%，至少拿满 8 周再看。别用：大盘转弱时。"""
    if not ctx["held"]:
        e = ctx["entry"]
        return {"算出来的": {"进场价": t2_r2(e), "涨两成的价": t2_r2(e * 1.2)},
                "中文": "三周涨两成就多拿：从突破买进那天算，3 周（15 个交易日）以内就涨到买价的 1.2 倍（按 %s 买就是 %s），就至少拿满 8 周再看，中间不因为涨了两成就卖。把你的买进日期和价格告诉我，我帮你看中没中、要拿到哪天。" % (t2__usd(e), t2__usd(e * 1.2)),
                "English": "Hold 8 weeks after a fast 20%% gain: if price reaches %s within 15 trading days of entry, hold at least 8 weeks." % t2__usd(e * 1.2)}
    e = ctx["entry"]; seg = ctx["since"]; last = ctx["last"]
    first15 = seg[:15]; tgt = e * 1.2
    hit = [x for x in first15 if x["high"] >= tgt]
    ed = _dt.date.fromisoformat(t2__d(seg[0])); until = ed + _dt.timedelta(weeks=8)
    asof = _dt.date.fromisoformat(t2__d(ctx["bars"][-1]))
    mk = t2__index_down(ctx)
    num = {"进场价": t2_r2(e), "涨两成的价": t2_r2(tgt), "进场以来第几个交易日": len(seg), "前 15 个交易日里到过两成": bool(hit),
           "第一次到的日期": t2__d(hit[0]) if hit else None, "至少拿到": str(until) if hit else None, "大盘在 200 日线下": mk}
    mk_zh = "" if mk is None else ("提醒：大盘现在在 200 日线下，这条在大盘转弱时不用，照平常的止损走。" if mk else "")
    if hit:
        left = (until - asof).days
        zh = "三周涨两成就多拿：你 %s 进场，%s 就涨到了 %s（买价的 1.2 倍），是第 %d 个交易日，算中了。照这个办法至少拿到 %s（8 周）再看，%s。这期间不因为涨了两成就卖；但原来的止损照样管着，跌破了还是要走。%s" % (
            seg[0]["date"][:10], t2__d(hit[0]), t2__usd(tgt), seg.index(hit[0]) + 1, until, "还有 %d 天" % left if left > 0 else "已经拿满了，按平常的止盈走", mk_zh)
    elif len(seg) <= 15:
        zh = "三周涨两成就多拿：你进场第 %d 个交易日，进场以来最高 %s，还没到 %s（两成）。还剩 %d 个交易日，这期间到了就至少拿满 8 周（到 %s）。%s" % (
            len(seg), t2__usd(max(x["high"] for x in seg)), t2__usd(tgt), 15 - len(seg), until, mk_zh)
    else:
        zh = "三周涨两成就多拿：进场头 15 个交易日里最高只到 %s，没到两成（%s），这一条不适用，照平常的止盈走。" % (t2__usd(max(x["high"] for x in first15)), t2__usd(tgt))
    return {"算出来的": num, "中文": zh, "English": "Fast-gain hold: %s." % ("hit, hold until %s" % until if hit else "not triggered")}


# ---------------------------------------------------------------- 清单
# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md「我们」一栏)
t2_TOOLS_EXT = {
    "entry_vol_dryup":   (t2_entry_vol_dryup, "缩量回调后放量启动", ["缩量回调", "放量启动", "缩量回调放量"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_pocket_pivot": (t2_entry_pocket_pivot, "口袋支点", ["pocket pivot", "口袋"], "进场", "试过·没试出：两段时间一好一坏，对不上"),
    "entry_vcp":         (t2_entry_vcp, "波动一次比一次小以后买", ["VCP", "波动收缩", "收缩形态"], "进场", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_new_base":      (t2_add_new_base, "新平台突破再加", ["新平台加仓", "平台突破加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "add_pullback_50":   (t2_add_pullback_50, "回踩不破再加", ["回踩加仓", "回踩50日线加仓", "10周线加仓"], "加仓", "试过，次数太少，下不了结论"),
    "add_after_breakeven": (t2_add_after_breakeven, "保本以后才许加", ["保本再加", "保本后加仓"], "加仓", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "trim_far_200":      (t2_trim_far_200, "离 200 日线太远减仓", ["离200日线太远", "乖离减仓", "减仓：离 200 日线太远"], "减仓", "试过，次数太少，下不了结论"),
    "trim_pre_earnings": (t2_trim_pre_earnings, "财报前减仓", ["财报前", "减仓：财报前"], "减仓", "试过：大亏的单子变少，平均每笔几乎没变"),
    "hold_8w":           (t2_hold_8w, "三周涨两成就多拿", ["8周规则", "八周", "三周两成"], "止盈", "试过：在我们的出场里几乎碰不到（多数单子涨到两成之前已经先平了一半）"),
}


# ======================================================================
# tools_intraday（probe/工具算_1213/tools_intraday.py）
# ======================================================================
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
t3_NEED_H1 = ("这样要看 1 小时线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日），我合成 1 小时线再算。现在只有日线，算不了。",
           "This tool needs hourly bars: add 5-minute data (intraday, last 60 trading days) and I will build the hourly chart. Daily data alone is not enough.")
t3_NEED_M5 = ("这样要看 5 分钟线：取数时再加一份 5 分钟线（intraday，最近 60 个交易日）。现在只有日线，算不了。",
           "This tool needs 5-minute bars (intraday, last 60 trading days). Daily data alone is not enough.")
t3_H1_NOTE = "（1 小时线的时刻写的是那根收完的时间。）"
t3_ALL_9_2 = "我们试过的这几样小挂件（拿过去的数据试了两轮），没有一样比「到了回踩区直接成交」好：止损能放近一点，但被扫掉的次数更多，总账没有变好。"
t3_ALL_9_2_EN = "In our tests none of these hourly entry tweaks beat simply filling in the pullback zone: tighter stops, but more stop-outs, and no better overall."


def t3_r2(x):
    return None if x is None else round(float(x), 2)


def t3__usd(x):
    return "${:,.2f}".format(x)


def t3__no(name_zh, why_zh, why_en, num=None):
    return {"算出来的": num or {}, "中文": "%s：%s" % (name_zh, why_zh), "English": why_en}


def t3__size(ctx, entry, stop):
    cap, rp = ctx["capital"], ctx["risk_pct"]
    d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size it (risk at most %s%% per trade)." % rp
    if d <= 0:
        return {}, "", ""
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": t3_r2(cap * rp / 100.0), "每股风险": t3_r2(d), "按风险算的股数": n, "现金最多够买": afford, "建议股数": n2,
           "占本金": t3_r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，买 %s 股，约占本金 %s%%。" % (t3__usd(cap), rp, t3__usd(cap * rp / 100.0), t3__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, buy %s shares (%s%% of the account)." % (t3__usd(cap), rp, t3__usd(cap * rp / 100.0), t3__usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh, en


def t3__t1(b):
    """1 小时线的时刻：tool_calc 合出来的 1 小时线用最后一根 5 分钟线的时间（比如 10:25），这里加 5 分钟写成「收完的时刻」（10:30）。说明那句见 H1_NOTE。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        hh, mm = int(s[11:13]), int(s[14:16]) + 5
        if mm >= 60: hh, mm = hh + 1, mm - 60
        return "%s %02d:%02d" % (s[:10], hh, mm)
    return s[:10]


def t3__tm(b):
    """K 线的时刻 HH:MM（认不出就 None）。"""
    s = str(b["date"])
    if len(s) >= 16 and s[13] == ":":
        return s[11:16]
    return None


def t3__sessions(m5):
    """按天分 5 分钟线。认得出 09:30 的，只留 09:30–15:59 的常规时段。返回 [(日期, [bars])]，以及是不是美股常规时段。"""
    days = {}
    for b in m5:
        days.setdefault(str(b["date"])[:10], []).append(b)
    has_open = any(t3__tm(b) == "09:30" for b in m5[-400:])
    out = []
    for d in sorted(days):
        bs = days[d]
        if has_open:
            bs = [b for b in bs if t3__tm(b) and "09:30" <= t3__tm(b) <= "15:59"]
        if bs:
            out.append((d, bs))
    return out, has_open


def t3__sma_list(c, n):
    out, s = [], 0.0
    for i, v in enumerate(c):
        s += v
        if i >= n:
            s -= c[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def t3__h1(ctx):
    h = ctx.get("h1") or []
    return h if len(h) >= 30 else None


# ---------------------------------------------------------------- 1 假跌破收回、二次确认
def t3_ix_false_break2(ctx):
    nm = "假跌破收回、二次确认"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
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
        return t3__no(nm, "最近 10 个交易日（70 根 1 小时线）里没有「收盘跌破前低、3 根以内又收回」的情况，现在用不上。等出现了再算。",
                   "No close below an hourly swing low followed by a reclaim within 3 bars in the last 70 hourly bars.")
    ri, f, r, L = ev
    FL = min(b["low"] for b in h[f:r + 1])
    after = h[r + 1:]
    if any(b["close"] < FL for b in after):
        return t3__no(nm, "%s 那次跌破前低 %s 后收回过，但后来收盘又跌破了假跌破的最低点 %s，说明是真跌破，这次用不上。" % (t3__t1(h[f]), t3__usd(L), t3__usd(FL)),
                   "The reclaim failed: price later closed below the false-break low %s." % t3__usd(FL),
                   {"前低": t3_r2(L), "假跌破最低点": t3_r2(FL), "跌破那根": t3__t1(h[f])})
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
    num = {"前低": t3_r2(L), "跌破那根": t3__t1(h[f]), "收回那根": t3__t1(h[r]), "假跌破最低点": t3_r2(FL), "中间高点（进场触发价）": t3_r2(mh),
           "回踩低点": t3_r2(pl), "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((mh - st) / mh * 100), "1 小时 ATR": t3_r2(a1)}
    num2, szh, sen = t3__size(ctx, mh, st); num.update(num2)
    if trig is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点 %s。" % (t3__t1(h[ti]), t3__usd(trig), t3__usd(mh))
        if ti < n - 1:
            state += "（是 %d 根以前的事，现价 %s，追进去止损就远了，按触发价算的风险会偏小。）" % (n - 1 - ti, t3__usd(h[-1]["close"]))
    elif pl is None:
        state = "收回以后还没出现回踩。规矩是等它回踩、不再破 %s，再收盘站上中间高点 %s 才进。" % (t3__usd(FL), t3__usd(mh))
    else:
        state = "已经回踩到 %s，没破假跌破的最低点 %s。等哪根 1 小时线收盘站上中间高点 %s 就进。" % (t3__usd(pl), t3__usd(FL), t3__usd(mh))
    zh = "%s：%s 那根 1 小时线收盘跌破前低 %s，%s 那根收回，假跌破的最低点是 %s。%s止损放在假跌破最低点下面一点，%s（离触发价 %s）。%s %s" % (
        nm + t3_H1_NOTE, t3__t1(h[f]), t3__usd(L), t3__t1(h[r]), t3__usd(FL), state, t3__usd(st), num["止损离触发价"], szh, t3_ALL_9_2)
    en = "False break with confirmation: broke %s, reclaimed; false-break low %s; trigger is an hourly close above %s; stop %s. %s %s" % (t3__usd(L), t3__usd(FL), t3__usd(mh), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 2 盘涨时数第几次回踩
def t3_ix_count_pullback(ctx):
    nm = "盘涨时数第几次回踩"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; h = h[-200:]; a1 = K.atr(h); buf = 0.1 * a1
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return t3__no(nm, "最近的 1 小时线里摆动低点太少，数不出回踩。", "Too few hourly swing lows to count pullbacks.")
    # 从最后一次「低点比前一个低」之后算起：起涨点 = 那个更低的低点
    start = 0
    for k in range(1, len(ls)):
        if h[ls[k]]["low"] <= h[ls[k - 1]]["low"]:
            start = k
    lows = ls[start:]
    s0 = lows[0]
    if any(b["close"] < h[s0]["low"] for b in h[s0 + 1:]):
        return t3__no(nm, "1 小时线上刚跌破了起涨点，现在不是「一推一回慢慢涨」的样子，用不上。", "Price closed below the start of the hourly up-leg: not a stair-step uptrend now.")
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
    num = {"起涨点": t3_r2(h[s0]["low"]), "起涨那根": t3__t1(h[s0]), "已经走完的回踩次数": cnt, "现在在不在回踩里": in_pull,
           "这次算第几次": nxt if in_pull else None, "本次回踩低点（到现在为止）": t3_r2(cur_low) if in_pull else None,
           "止损·放本次回踩低点下": t3_r2(st_tight) if in_pull else None, "止损·放起涨点下": t3_r2(st_wide), "日线行情": reg, "1 小时 ATR": t3_r2(a1)}
    if in_pull:
        e = h[-1]["close"]
        num["按现价进·止损放本次低点下的距离"] = "%s%%" % t3_r2((e - st_tight) / e * 100)
        num["按现价进·止损放起涨点下的距离"] = "%s%%" % t3_r2((e - st_wide) / e * 100)
        num2, szh, sen = t3__size(ctx, e, st_tight); num.update(num2)
        if nxt <= 3:
            state = "现在是第 %d 次回踩，在规矩说的前三次以内。等这次回踩止跌（1 小时线收盘重新往上）再进；止损放本次回踩低点下面 %s（近，但最容易被扫），或者放起涨点下面 %s（远，安全一些）。上一个高点在 %s。" % (
                nxt, t3__usd(st_tight), t3__usd(st_wide), t3__usd(trig))
        else:
            state = "现在已经是第 %d 次回踩，超过了规矩说的前三次，照这个办法不再进。（「第四次上推往往最大」我们试的时候没看到：四次里第四次最大的占两成多，随便挑一次也有 25%%。）" % nxt
    else:
        szh = ""
        state = "现在不在回踩里（价格在最近的高点附近往上走）。到现在走完了 %d 次回踩；等下一次回踩出现，那就是第 %d 次%s。" % (cnt, cnt + 1, "" if cnt + 1 <= 3 else "，已经超过前三次，照规矩不再进")
    if reg != "上涨":
        state += "另外，日线现在是「%s」，不是规矩要的慢涨，这样工具用得要小心。" % reg
    zh = "%s：1 小时线上这一段从 %s（%s 那根）起涨。%s%s %s" % (nm + t3_H1_NOTE, t3__usd(h[s0]["low"]), t3__t1(h[s0]), state, szh, t3_ALL_9_2)
    en = "Counting pullbacks: the hourly leg started at %s; %d pullbacks completed; %s %s" % (t3__usd(h[s0]["low"]), cnt, "currently in pullback #%d." % nxt if in_pull else "not in a pullback now.", t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 3 窄幅孕线突破
def t3__support_near(ctx):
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


def t3_ix_inside_bar(ctx):
    nm = "窄幅孕线突破"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    m = None
    for mi in (len(h) - 3, len(h) - 2):
        kids = h[mi + 1:]
        if all(b["high"] <= h[mi]["high"] and b["low"] >= h[mi]["low"] for b in kids):
            m = mi; break
    sup = t3__support_near(ctx)
    supzh = ("在日线支撑附近（%s %s）" % (sup[0], t3__usd(sup[1]))) if sup else "不在日线支撑附近（现价下方 1 个日线 ATR 以内没有前低或 20、50 日线）"
    if m is None:
        return t3__no(nm, "最近一两根 1 小时线没有缩在前一根里面，现在没有孕线，用不上。另外价格现在%s。" % supzh,
                   "No inside bar on the last one or two hourly bars.", {"日线支撑": {"哪条": sup[0], "价": t3_r2(sup[1])} if sup else None})
    mb = h[m]; rng = mb["high"] - mb["low"]
    st = mb["low"] - buf; trig = mb["high"]
    num = {"母线": t3__t1(mb), "母线高点（进场触发价）": t3_r2(trig), "母线低点": t3_r2(mb["low"]), "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((trig - st) / trig * 100),
           "母线幅度是几个 1 小时 ATR": t3_r2(rng / a1) if a1 else None, "缩在里面的根数": len(h) - 1 - m,
           "日线支撑": {"哪条": sup[0], "价": t3_r2(sup[1])} if sup else None}
    num2, szh, sen = t3__size(ctx, trig, st); num.update(num2)
    narrow = rng <= 1.2 * a1
    zh = "%s：%s 收完的那根 1 小时线（高 %s、低 %s）后面 %d 根都缩在它里面。规矩是突破它的高点 %s 进，止损放它的低点下面 %s（离触发价 %s）。%s母线幅度是 %s 个 1 小时 ATR，%s。价格现在%s%s。%s %s" % (
        nm, t3__t1(mb), t3__usd(mb["high"]), t3__usd(mb["low"]), len(h) - 1 - m, t3__usd(trig), t3__usd(st), num["止损离触发价"],
        "", t3_r2(rng / a1) if a1 else "-", "算窄" if narrow else "偏宽，不算典型的窄幅孕线", supzh,
        "" if sup else "，工具箱说要先回踩到支撑再用，现在不满足", szh, "我们试过：止损约 2%，胜率三到四成，被止损的七八成后来又涨回去了。" + t3_ALL_9_2)
    en = "Inside bar: mother bar %s high %s low %s; buy above %s, stop %s. %s %s" % (t3__t1(mb), t3__usd(mb["high"]), t3__usd(mb["low"]), t3__usd(trig), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 4 小双底破中间高点
def t3_ix_double_bottom(ctx):
    nm = "小双底破中间高点"
    h = t3__h1(ctx)
    if not h:
        return t3__no(nm, *t3_NEED_H1)
    K = ctx["K"]; h = h[-120:]; a1 = K.atr(h); buf = 0.1 * a1
    tol = float(ctx["p"].get("tol_atr", 0.5))
    hs, ls = K.swings(h, 3)
    if len(ls) < 2:
        return t3__no(nm, "最近 120 根 1 小时线里摆动低点不到两个，认不出双底。", "Fewer than two hourly swing lows.")
    i1, i2 = ls[-2], ls[-1]
    l1, l2 = h[i1]["low"], h[i2]["low"]
    lo = min(l1, l2)
    if abs(l1 - l2) > tol * a1:
        return t3__no(nm, "最近两个 1 小时低点 %s 和 %s 差了 %s 个 1 小时 ATR，超过「差不多」的 %s 个，不算双底，用不上。" % (t3__usd(l1), t3__usd(l2), t3_r2(abs(l1 - l2) / a1), tol),
                   "The last two hourly lows differ by more than %s hourly ATR: not a double bottom." % tol, {"低点一": t3_r2(l1), "低点二": t3_r2(l2)})
    mid = max(b["high"] for b in h[i1:i2 + 1])
    after = h[i2 + 1:]
    if any(b["close"] < lo for b in after):
        return t3__no(nm, "两个低点后来被收盘跌破了，双底失败，用不上。", "The double bottom failed: price closed below both lows.")
    hit = next((k for k, b in enumerate(after) if b["close"] > mid), None)
    st = lo - buf
    num = {"低点一": t3_r2(l1), "低点一那根": t3__t1(h[i1]), "低点二": t3_r2(l2), "低点二那根": t3__t1(h[i2]), "中间高点（进场触发价）": t3_r2(mid),
           "止损": t3_r2(st), "止损离触发价": "%s%%" % t3_r2((mid - st) / mid * 100), "算差不多的宽度": "%s 个 1 小时 ATR" % tol}
    num2, szh, sen = t3__size(ctx, mid, st); num.update(num2)
    sup = t3__support_near(ctx)
    if hit is not None:
        state = "已经触发：%s 收完的那根 1 小时线收盘 %s 站上了中间高点。" % (t3__t1(after[hit]), t3__usd(after[hit]["close"]))
    else:
        state = "还没触发：等哪根 1 小时线收盘站上中间高点 %s 再进（现价 %s）。" % (t3__usd(mid), t3__usd(h[-1]["close"]))
    zh = "%s：1 小时线上两个低点 %s（%s 那根）和 %s（%s 那根）差不多，中间的高点是 %s。%s止损放两个低点下面 %s（离触发价 %s）。%s%s %s" % (
        nm, t3__usd(l1), t3__t1(h[i1]), t3__usd(l2), t3__t1(h[i2]), t3__usd(mid), state, t3__usd(st), num["止损离触发价"],
        "" if sup else "注意：价格现在不在日线支撑附近，工具箱说这类挂件要在回踩区里用。", szh, "我们试过：止损反而更远（5%~8%），总账没变好。" + t3_ALL_9_2)
    en = "Small double bottom: lows %s and %s, trigger close above %s, stop %s. %s %s" % (t3__usd(l1), t3__usd(l2), t3__usd(mid), t3__usd(st), sen, t3_ALL_9_2_EN)
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 5 1 小时 50 均线首次回踩
def t3_ix_ma50_first(ctx):
    nm = "1 小时 50 均线首次回踩"
    h = t3__h1(ctx)
    if not h or len(h) < 70:
        return t3__no(nm, *t3_NEED_H1) if not h else t3__no(nm, "1 小时线不到 70 根，算不了 50 均线。", "Need at least 70 hourly bars.")
    K = ctx["K"]; a1 = K.atr(h[-100:]); buf = 0.1 * a1
    c = [b["close"] for b in h]; ma = t3__sma_list(c, 50); n = len(h)
    up = ma[-1] > ma[-11]
    # 最后一次收盘在均线下面的那根之后，第一次碰到均线
    below = [i for i in range(50, n) if c[i] < ma[i]]
    s = below[-1] + 1 if below else 50
    touch = next((i for i in range(s + 1, n) if h[i]["low"] <= ma[i]), None)
    num = {"1 小时 50 均线（现在）": t3_r2(ma[-1]), "均线向上": up, "收盘站上均线以来的根数": n - s, "现价": t3_r2(c[-1])}
    if below and below[-1] == n - 1:
        return t3__no(nm, "最后一根 1 小时线收在 50 均线（%s）下面，不是「在均线上方第一次回踩」，用不上。" % t3__usd(ma[-1]), "Last hourly close is below the 50-hour average.", num)
    if not up:
        return t3__no(nm, "1 小时 50 均线（%s）现在不是向上的（比 10 根以前低），规矩要均线向上，用不上。" % t3__usd(ma[-1]), "The 50-hour average is not rising.", num)
    if touch is None:
        zh = "%s：1 小时 50 均线现在在 %s、向上，价格站上它 %d 根了，还没回踩碰过。等第一次回踩碰到均线、再出一根收在高位的阳线就进；止损放那次回踩的低点下面。现价离均线 %s%%。%s" % (
            nm, t3__usd(ma[-1]), n - s, t3_r2((c[-1] - ma[-1]) / c[-1] * 100), t3_ALL_9_2)
        return {"算出来的": num, "中文": zh, "English": "50-hour average at %s and rising; waiting for the first touch. %s" % (t3__usd(ma[-1]), t3_ALL_9_2_EN)}
    sig = None
    for i in range(touch, n):
        b = h[i]; rg = b["high"] - b["low"]
        if b["close"] > b["open"] and rg > 0 and (b["close"] - b["low"]) / rg >= 2 / 3.0 and b["close"] >= ma[i]:
            sig = i; break
    low = min(b["low"] for b in h[touch:(sig if sig is not None else n - 1) + 1]); st = low - buf
    num.update({"第一次碰均线那根": t3__t1(h[touch]), "碰的时候均线在": t3_r2(ma[touch]), "回踩低点": t3_r2(low), "止损": t3_r2(st)})
    if sig is not None:
        e = h[sig]["close"]; num.update({"信号那根": t3__t1(h[sig]), "进场价（信号那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        state = "%s 那根第一次碰到均线（当时 %s），%s 那根是收在高位的阳线，收盘 %s，按规矩那时进；止损放回踩低点下面 %s（离进场 %s）。%s" % (
            t3__t1(h[touch]), t3__usd(ma[touch]), t3__t1(h[sig]), t3__usd(e), t3__usd(st), num["止损距离"],
            "" if sig == n - 1 else "这是 %d 根以前的信号，现价 %s。" % (n - 1 - sig, t3__usd(c[-1])))
    else:
        szh = ""
        state = "%s 那根第一次碰到均线（当时 %s），还没出现收在高位的阳线（收盘在这根的上面三分之一、而且收红）。等它出来就按那根收盘进，止损放回踩低点下面 %s。" % (
            t3__t1(h[touch]), t3__usd(ma[touch]), t3__usd(st))
    zh = "%s：1 小时 50 均线现在在 %s、向上。%s%s 我们试过：止损 1.9%%~2.9%%，胜率两成半到四成，被止损的七到八成半后来又涨回去了。%s" % (nm, t3__usd(ma[-1]), state, szh, t3_ALL_9_2)
    return {"算出来的": num, "中文": zh, "English": "First pullback to the rising 50-hour average (now %s). %s" % (t3__usd(ma[-1]), t3_ALL_9_2_EN)}


# ---------------------------------------------------------------- 6 回踩深浅 0.382
def t3__fib_on(bars, look=60):
    if len(bars) < look + 20:
        return None
    seg = bars[-look:]
    hi_i = max(range(len(seg)), key=lambda i: seg[i]["high"]); H = seg[hi_i]["high"]
    base = len(bars) - look + hi_i
    pre = bars[max(0, base - 120):base + 1]
    lo_i = min(range(len(pre)), key=lambda i: pre[i]["low"]); Lw = pre[lo_i]["low"]
    after = bars[base + 1:]
    pl = min((b["low"] for b in after), default=None)
    return dict(H=H, L=Lw, H日=t3__t1(bars[base]), L日=t3__t1(pre[lo_i]), PL=pl, after=len(after))


def t3_ix_fib382(ctx):
    nm = "用回踩深浅决定拿不拿（0.382）"
    f = t3__fib_on(ctx["bars"])
    if not f or f["H"] <= f["L"]:
        return t3__no(nm, "日线不够，或者最近找不到一段上涨，算不了。", "Not enough data or no up-leg found.")
    H, L = f["H"], f["L"]; up = H - L
    lv = {"0.382": H - 0.382 * up, "0.5（相邻档）": H - 0.5 * up, "0.618（相邻档）": H - 0.618 * up}
    num = {"这段起点（低）": t3_r2(L), "起点那天": f["L日"], "这段高点": t3_r2(H), "高点那天": f["H日"], "涨了": "%s%%" % t3_r2(up / L * 100),
           "回踩到这些价位": {k: t3_r2(v) for k, v in lv.items()}}
    if f["after"] == 0 or f["PL"] is None:
        state = "最高点就是最后一根日线，还没回踩。回踩时看这三个价：0.382 是 %s，0.5 是 %s，0.618 是 %s。" % (t3__usd(lv["0.382"]), t3__usd(lv["0.5（相邻档）"]), t3__usd(lv["0.618（相邻档）"]))
    else:
        d = (H - f["PL"]) / up
        num.update({"这次回踩最低到": t3_r2(f["PL"]), "回踩了这段涨幅的": "%s%%" % t3_r2(d * 100)})
        if d <= 0.382:
            state = "高点之后最低回到 %s，回踩了这段涨幅的 %s%%，没破 0.382（%s），照这个办法算强势回踩，拿着。哪天收盘跌破 %s 再说。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.382"]), t3__usd(lv["0.382"]))
        elif d <= 0.5:
            state = "高点之后最低回到 %s，回踩了 %s%%，破了 0.382（%s）但没到 0.5（%s）。照这个办法已经不算强势回踩，要不要拿着看你的止损。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.382"]), t3__usd(lv["0.5（相邻档）"]))
        else:
            state = "高点之后最低回到 %s，回踩了 %s%%，超过一半（0.5 在 %s，0.618 在 %s）。照这个办法这段强势已经不成立了。" % (t3__usd(f["PL"]), t3_r2(d * 100), t3__usd(lv["0.5（相邻档）"]), t3__usd(lv["0.618（相邻档）"]))
    extra = ""
    h = t3__h1(ctx)
    if h:
        g = t3__fib_on(h, 60)
        if g and g["H"] > g["L"] and g["PL"] is not None:
            dd = (g["H"] - g["PL"]) / (g["H"] - g["L"])
            num["1 小时线上这一段"] = {"低": t3_r2(g["L"]), "高": t3_r2(g["H"]), "回踩了": "%s%%" % t3_r2(dd * 100), "0.382 在": t3_r2(g["H"] - 0.382 * (g["H"] - g["L"]))}
            extra = "1 小时线上最近一小段（%s → %s）回踩了 %s%%。" % (t3__usd(g["L"]), t3__usd(g["H"]), t3_r2(dd * 100))
    zh = "%s：日线上这一段从 %s（%s）涨到 %s（%s），涨了 %s%%。%s%s这样工具我们没试过，是行业里的经验说法（强势行情回踩一般只到 0.382）。" % (
        nm, t3__usd(L), f["L日"], t3__usd(H), f["H日"], t3_r2(up / L * 100), state, extra)
    return {"算出来的": num, "中文": zh, "English": "Pullback depth: leg %s -> %s; 0.382 level %s. Not tested by us." % (t3__usd(L), t3__usd(H), t3__usd(lv["0.382"]))}


# ---------------------------------------------------------------- 7 先踩一下中轴再走
def t3_ix_box_mid(ctx):
    nm = "先踩一下中轴再走"
    bars = ctx["bars"]; a = ctx["atr"]; W = int(ctx["p"].get("box_days", 40)); n = len(bars)
    b0 = None
    for t in range(n - 1, max(W, n - 41), -1):
        top = max(x["high"] for x in bars[t - W:t])
        if bars[t]["close"] > top and bars[t - 1]["close"] <= top:
            b0 = t; break
    if b0 is None:
        return t3__no(nm, "最近 40 个交易日里没有收盘突破前 %d 天箱体的情况，找不到「前一个箱体」，用不上。" % W, "No breakout from a %d-day box in the last 40 days." % W)
    box = bars[b0 - W:b0]; T = max(x["high"] for x in box); B = min(x["low"] for x in box); M = (T + B) / 2
    after = bars[b0 + 1:]
    num = {"突破那天": bars[b0]["date"][:10], "箱顶": t3_r2(T), "箱底": t3_r2(B), "中轴": t3_r2(M), "箱子高度是几个日线 ATR": t3_r2((T - B) / a), "现价": t3_r2(ctx["last"]), "箱体看了几天": W}
    if any(x["close"] < B for x in after):
        return t3__no(nm, "%s 突破了箱顶 %s，后来收盘又跌回箱底 %s 下面，突破失败，用不上。" % (bars[b0]["date"][:10], t3__usd(T), t3__usd(B)), "Breakout failed back below the box low.", num)
    ti = next((k for k, x in enumerate(after) if x["low"] <= M), None)
    if ti is None:
        zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。到现在还没回踩到中轴（现价 %s，离中轴 %s%%）。规矩是等回踩到中轴、再站回去才进，止损放中轴下面。这样工具我们没试过。" % (
            nm, bars[b0]["date"][:10], W, t3__usd(T), t3__usd(B), t3__usd(M), t3__usd(ctx["last"]), t3_r2((ctx["last"] - M) / ctx["last"] * 100))
        return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; waiting for a pullback to the mid. Not tested by us." % (bars[b0]["date"][:10], t3__usd(M))}
    tday = after[ti]; low = min(x["low"] for x in after[ti:]); st = min(low, M) - 0.5 * a
    num.update({"碰到中轴那天": tday["date"][:10], "回踩最低": t3_r2(low), "止损（中轴或回踩低点下 0.5 个日线 ATR）": t3_r2(st)})
    # 站回去：日线收盘在中轴上方（有 1 小时线就看 1 小时线收盘）
    back = None; how = "日线收盘"
    h = t3__h1(ctx)
    if h:
        hh = [x for x in h if x["date"][:10] >= tday["date"][:10]]
        k = next((i for i, x in enumerate(hh) if x["low"] <= M), None)
        if k is not None:
            j = next((i for i in range(k, len(hh)) if hh[i]["close"] > M and hh[i]["low"] > M - 0.5 * a), None)
            if j is not None:
                back = (t3__t1(hh[j]), hh[j]["close"]); how = "1 小时线收盘"
    if back is None and not h:
        j = next((i for i in range(ti, len(after)) if after[i]["close"] > M), None)
        if j is not None:
            back = (after[j]["date"][:10], after[j]["close"])
    if back:
        e = back[1]; num.update({"站回去那根": back[0], "怎么认的": how, "进场价（那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        state = "%s 回踩碰到了中轴，%s %s 收在中轴上方（%s），按规矩那时进；止损放 %s（离进场 %s）。%s" % (tday["date"][:10], back[0], how, t3__usd(e), t3__usd(st), num["止损距离"], szh)
    else:
        state = "%s 回踩碰到了中轴，还没有站回去。等%s收在中轴 %s 上方再进，止损放 %s。" % (tday["date"][:10], "1 小时线" if h else "日线", t3__usd(M), t3__usd(st))
    zh = "%s：%s 收盘突破了前 %d 天的箱体（箱顶 %s、箱底 %s），中轴在 %s。%s这样工具我们没试过。" % (nm, bars[b0]["date"][:10], W, t3__usd(T), t3__usd(B), t3__usd(M), state)
    return {"算出来的": num, "中文": zh, "English": "Box breakout %s; mid %s; stop %s. Not tested by us." % (bars[b0]["date"][:10], t3__usd(M), t3__usd(st))}


# ---------------------------------------------------------------- 8 开盘 30 分钟洗盘反转 / 锚定均价收回
def t3__last_session(ctx, nm):
    m5 = ctx.get("m5") or []
    if not m5:
        return None, t3__no(nm, *t3_NEED_M5)
    ss, us = t3__sessions(m5)
    if not us:
        return None, t3__no(nm, "这只票 24 小时交易（或者认不出美股 09:30 开盘），没有「开盘 30 分钟」，用不上。", "No regular-session open (24h market): not applicable.")
    if not ss or len(ss[-1][1]) < 12:
        return None, t3__no(nm, "最近一个交易日的 5 分钟线不够一小时，算不了。", "Not enough 5-minute bars in the last session.")
    return ss[-1], None


def t3_ix_open_shakeout(ctx):
    nm = "开盘 30 分钟洗盘反转、锚定均价收回"
    s, err = t3__last_session(ctx, nm)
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
    num = {"日期": d, "开盘 30 分钟高点": t3_r2(oh), "开盘 30 分钟低点": t3_r2(ol), "收盘时的当天均价": t3_r2(vw[-1]), "当天收盘": t3_r2(bs[-1]["close"])}
    parts = []
    if rev is not None:
        sl = min(b["low"] for b in rest[brk:rev + 1]); e = rest[rev]["close"]; st = sl - 0.1 * a1
        num.update({"洗盘·跌破区间低点那根": rest[brk]["date"][:16], "洗盘·收回那根": rest[rev]["date"][:16], "洗盘·进场价": t3_r2(e), "洗盘·止损": t3_r2(st)})
        parts.append("开盘区间之后先跌破低点 %s（%s），%s 那根 5 分钟收盘收回到 %s，洗盘反转的进场价就是 %s，止损放洗下去的最低点下面 %s。" % (
            t3__usd(ol), rest[brk]["date"][11:16] or rest[brk]["date"], rest[rev]["date"][11:16] or rest[rev]["date"], t3__usd(e), t3__usd(e), t3__usd(st)))
    elif brk is not None:
        parts.append("开盘区间之后跌破了低点 %s，但一直没收回来，没有出现洗盘反转。" % t3__usd(ol))
    else:
        parts.append("开盘区间之后没跌破低点 %s，没有洗盘。" % t3__usd(ol))
    if reclaim is not None:
        num.update({"均价收回那根": bs[reclaim]["date"][:16], "收回时均价": t3_r2(vw[reclaim])})
        parts.append("跌到当天均价下面以后，%s 那根收盘重新站上均价（当时 %s）。" % (bs[reclaim]["date"][11:16] or bs[reclaim]["date"], t3__usd(vw[reclaim])))
    else:
        parts.append("没有出现「跌到当天均价下面再收回」。")
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s。%s这是行业里的日内说法，我们没试过；我们试过的几样日内打法扣掉成本都是亏的，盯盘也照样用日线和 4 小时定方向、1 小时找进场。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, t3__usd(oh), t3__usd(ol), "".join(parts))
    return {"算出来的": num, "中文": zh, "English": "Opening 30-minute shakeout / VWAP reclaim for %s: range %s-%s. Not tested by us; our tested intraday methods lost money after costs." % (d, t3__usd(ol), t3__usd(oh))}


# ---------------------------------------------------------------- 9 小周期确认
def t3_ix_ltf_confirm(ctx):
    nm = "小周期确认"
    h = t3__h1(ctx)
    p = ctx["p"]; K = ctx["K"]; bars = ctx["bars"]; a = ctx["atr"]
    if p.get("zone_low") and p.get("zone_high"):
        zl, zh_ = float(p["zone_low"]), float(p["zone_high"]); src = "你给的等待区"
    else:
        hs, ls = K.swings(bars[-120:], 3)
        lows = [bars[-120:][i]["low"] for i in ls if bars[-120:][i]["low"] < ctx["last"]]
        if not lows:
            return t3__no(nm, "日线上现价下方找不到前低当等待区。把你的等待区（上沿、下沿）告诉我再算。", "No daily support below price; give me your waiting zone.")
        zl = max(lows); zh_ = zl + a; src = "日线最近的前低 %s 到它上方 1 个日线 ATR" % t3__usd(zl)
    num = {"等待区下沿": t3_r2(zl), "等待区上沿": t3_r2(zh_), "等待区怎么来的": src, "现价": t3_r2(ctx["last"])}
    if not h:
        z, e = t3_NEED_H1
        st = "现价 %s %s等待区（%s ~ %s）。" % (t3__usd(ctx["last"]), "在" if zl <= ctx["last"] <= zh_ else "不在", t3__usd(zl), t3__usd(zh_))
        return {"算出来的": num, "中文": "%s：%s%s" % (nm, st, z), "English": e}
    a1 = K.atr(h[-100:]); buf = 0.1 * a1
    recent = h[-35:]                              # 大约最近 5 个交易日
    inz = [i for i, b in enumerate(recent) if b["low"] <= zh_ and b["high"] >= zl - a]
    if not inz:
        zh2 = "%s：等待区是 %s ~ %s（%s）。最近 5 个交易日 1 小时线都没进到等待区，现价 %s。先等价格回到这一带，再看 1 小时线止跌回升。" % (nm, t3__usd(zl), t3__usd(zh_), src, t3__usd(ctx["last"]))
        return {"算出来的": num, "中文": zh2, "English": "Price has not reached the daily zone %s-%s yet." % (t3__usd(zl), t3__usd(zh_))}
    seg = recent[inz[0]:]
    li = min(range(len(seg)), key=lambda i: seg[i]["low"]); LL = seg[li]["low"]; trig = seg[li]["high"]
    conf = next((k for k in range(li + 1, len(seg)) if seg[k]["close"] > trig), None)
    st = LL - buf
    num.update({"进区以后 1 小时最低": t3_r2(LL), "最低那根": t3__t1(seg[li]), "止跌回升的触发价（最低那根的高点）": t3_r2(trig), "止损": t3_r2(st)})
    if LL < zl - a:
        state = "进区以后最低到 %s，已经跌穿等待区下沿 %s 一个日线 ATR 以上，等待区不成立了，先别进。" % (t3__usd(LL), t3__usd(zl))
        return {"算出来的": num, "中文": "%s：%s" % (nm, state), "English": "Price fell well through the zone: setup invalid."}
    if conf is not None:
        e = seg[conf]["close"]; num.update({"确认那根": t3__t1(seg[conf]), "进场价（确认那根收盘）": t3_r2(e), "止损距离": "%s%%" % t3_r2((e - st) / e * 100)})
        num2, szh, sen = t3__size(ctx, e, st); num.update(num2)
        old = len(seg) - 1 - conf
        state = "%s 收完的那根 1 小时线最低到 %s，%s 收完的那根收盘 %s 站上了它的高点 %s，算止跌回升，确认了；止损放这个低点下面 %s（离进场 %s）。%s%s" % (
            t3__t1(seg[li]), t3__usd(LL), t3__t1(seg[conf]), t3__usd(e), t3__usd(trig), t3__usd(st), num["止损距离"],
            "" if old == 0 else "这是 %d 根以前的确认，现价 %s。" % (old, t3__usd(ctx["last"])), szh)
    else:
        state = "进区以后 1 小时最低到 %s（%s），还没有收盘站上那根的高点 %s。站上了才算止跌回升、才进；止损放 %s。" % (t3__usd(LL), t3__t1(seg[li]), t3__usd(trig), t3__usd(st))
    zh = "%s：日线等待区是 %s ~ %s（%s）。%s这样工具我们没试过（小时线历史不够长）；我们试过的几样小时线挂件，止损能放近但被扫得更多，总账没变好。" % (nm, t3__usd(zl), t3__usd(zh_), src, state)
    return {"算出来的": num, "中文": zh, "English": "Lower-timeframe confirmation in zone %s-%s: trigger %s, stop %s. Not tested by us." % (t3__usd(zl), t3__usd(zh_), t3__usd(trig), t3__usd(st))}


# ---------------------------------------------------------------- 10 开盘区间突破
def t3_ix_orb(ctx):
    nm = "开盘区间突破"
    s, err = t3__last_session(ctx, nm)
    if err:
        return err
    d, bs = s
    orb = bs[:6]; oh, ol = max(b["high"] for b in orb), min(b["low"] for b in orb); mid = (oh + ol) / 2
    rest = bs[6:]
    k = next((i for i, b in enumerate(rest) if b["high"] > oh), None)
    num = {"日期": d, "开盘 30 分钟高点（买点）": t3_r2(oh), "开盘 30 分钟低点（止损）": t3_r2(ol), "区间中间（紧一点的止损）": t3_r2(mid),
           "区间幅度": "%s%%" % t3_r2((oh - ol) / oh * 100), "当天收盘": t3_r2(bs[-1]["close"])}
    num2, szh, sen = t3__size(ctx, oh, ol); num.update(num2)
    reg = ctx["K"].regime(ctx["bars"])
    if k is not None:
        res = bs[-1]["close"] - oh
        num.update({"突破那根": rest[k]["date"][:16], "按收盘平的结果（每股）": t3_r2(res)})
        what = "那天 %s 突破了高点；照「收盘前平」算，每股%s %s。" % (rest[k]["date"][11:16] or rest[k]["date"], "赚" if res >= 0 else "亏", t3__usd(abs(res)))
    else:
        what = "那天没有突破开盘区间高点。"
    zh = "%s：按最近一个交易日 %s 算，开盘 30 分钟高点 %s、低点 %s（幅度 %s）。做法是突破高点买、止损放低点（紧一点放中间 %s）、收盘前平。%s日线现在是「%s」%s。%s我们拿 2016–2021 年的 5 分钟线试过九千多笔：胜率四成出头，扣掉成本每笔亏 0.1%% 左右，六年每年都亏；盯盘也照样用日线和 4 小时定方向。下个交易日开盘 30 分钟走完以后，把新的 5 分钟线给我，我按当天的区间重算。" % (
        nm, d, t3__usd(oh), t3__usd(ol), num["区间幅度"], t3__usd(mid), what, reg, "（行内说法要日线向上才做）" if reg != "上涨" else "", szh)
    return {"算出来的": num, "中文": zh, "English": "Opening range breakout for %s: buy above %s, stop %s, flat by the close. Our test: about 9,000 trades 2016-2021, lost ~0.1%% per trade after costs, every year negative." % (d, t3__usd(oh), t3__usd(ol))}


# ---------------------------------------------------------------- 清单
t3_TOOLS_EXT = {
    "ix_false_break2": (t3_ix_false_break2, "假跌破收回、二次确认", ["假跌破二次确认", "假跌破收回二次确认", "小周期假跌破"], "小周期挂件",
                        "试过·没试出：止损反而更远（3.8%~5.2%），总账没变好"),
    "ix_count_pullback": (t3_ix_count_pullback, "盘涨时数第几次回踩", ["数回踩", "第几次回踩", "第三次回踩"], "小周期挂件",
                          "试过·没试出：止损放本次回踩低点时最近（1.2%~2.2%）但被扫得最多；「第四次上推往往最大」没看到"),
    "ix_inside_bar": (t3_ix_inside_bar, "窄幅孕线突破", ["孕线", "孕线突破", "inside bar"], "小周期挂件",
                      "试过·没试出：止损约 2%，胜率三到四成，被止损的七八成是冤枉单"),
    "ix_double_bottom": (t3_ix_double_bottom, "小双底破中间高点", ["小双底", "小时线双底"], "小周期挂件",
                         "试过·没试出：止损反而更远（5%~8%），总账没变好"),
    "ix_ma50_first": (t3_ix_ma50_first, "1 小时 50 均线首次回踩", ["小时50均线", "1小时50均线", "50均线首次回踩"], "小周期挂件",
                      "试过·没试出：止损 1.9%~2.9%，胜率两成半到四成，冤枉单七到八成半"),
    "ix_fib382": (t3_ix_fib382, "用回踩深浅决定拿不拿（0.382）", ["0.382", "回踩深浅", "斐波那契回撤"], "小周期挂件", "没试过"),
    "ix_box_mid": (t3_ix_box_mid, "先踩一下中轴再走", ["踩中轴", "回踩中轴", "箱体中轴"], "小周期挂件", "没试过"),
    "ix_open_shakeout": (t3_ix_open_shakeout, "开盘 30 分钟洗盘反转、锚定均价收回", ["开盘30分钟洗盘", "洗盘反转", "锚定均价", "VWAP收回"], "小周期挂件",
                         "没试过（我们试过的几样日内打法扣掉成本都是亏的）"),
    "ix_ltf_confirm": (t3_ix_ltf_confirm, "小周期确认", ["三重滤网", "小时线确认"], "进场", "没试过（小时线历史不够长）"),
    "ix_orb": (t3_ix_orb, "开盘区间突破", ["开盘区间", "ORB", "开盘30分钟", "开盘30分钟突破", "开盘30分钟区间突破"], "进场",
               "日内版试过·没试出：2016–2021 九千多笔，每笔亏 0.1% 左右，六年每年都亏"),
}


# ======================================================================
# tools_market（probe/工具算_1213/tools_market.py）
# ======================================================================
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


def t4_r2(x):
    return None if x is None else round(float(x), 2)


def t4__usd(x):
    return "${:,.2f}".format(x)


def t4__pct(x):
    return "%s%%" % t4_r2(x)


def t4__sma_at(c, n, i):
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def t4__idx(ctx):
    return [b for b in (ctx.get("index") or []) if b.get("close")]


def t4__no_index(name):
    return {"算出来的": {"缺": "大盘（SPY）日线"},
            "中文": "%s：这一样要看大盘（标普 SPY）的日线，这次平台没有给大盘的数据，算不了。把 SPY 最近一年半的日线一起取来，我就能算。" % name,
            "English": "%s needs the S&P 500 (SPY) daily bars, which were not provided this time. Fetch about 18 months of SPY daily data and I can compute it." % name}


def t4__short(name, have, need, what):
    return {"算出来的": {"大盘日线有几根": have, "至少要几根": need},
            "中文": "%s：要至少 %d 根大盘日线才算得了（%s），这次只有 %d 根。把 SPY 的日线从更早取起就能算。" % (name, need, what, have),
            "English": "%s needs at least %d SPY daily bars (%s); only %d were provided." % (name, need, what, have)}


# ================================================================ 七、看大环境
def t4_mkt_200ma(ctx):
    ix = t4__idx(ctx); name = "指数在 200 日线上下"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 221:
        return t4__short(name, len(ix), 221, "200 日线再加一个月看方向")
    c = [b["close"] for b in ix]; i = len(c) - 1; m = t4__sma_at(c, 200, i); m_prev = t4__sma_at(c, 200, i - 20); last = c[-1]
    above = last > m; up = m > m_prev
    k = 0
    while k < len(c) - 200 and (c[i - k] > t4__sma_at(c, 200, i - k)) == above:
        k += 1
    num = {"大盘日期": ix[-1]["date"][:10], "SPY 收盘": t4_r2(last), "200 日线": t4_r2(m), "收盘在线上方": above, "离 200 日线": t4__pct((last / m - 1) * 100),
           "200 日线比一个月前": "高" if up else "低", "已经连着几天在这一边": k}
    zh = "指数在 200 日线上下（费伯）：SPY 最近收盘 %s，200 日线在 %s，%s %s，已经连着 %d 个交易日在这一边；200 日线比一个月前%s。照这一条，%s" % (
        t4__usd(last), t4__usd(m), "在线上方" if above else "在线下方", t4__pct(abs(last / m - 1) * 100), k, "高" if up else "低",
        "现在可以做多。" if above else "现在不开新的多单，等 SPY 收盘重新站上 %s 再说。" % t4__usd(m))
    if abs(last / m - 1) < 0.02:
        zh += "现在离线不到 2%，这种贴着线来回的时候最容易反复打脸。"
    en = "Index vs 200-day (Faber): SPY closed at %s, 200-day at %s, %s by %s for %d sessions. %s" % (
        t4__usd(last), t4__usd(m), "above" if above else "below", t4__pct(abs(last / m - 1) * 100), k, "Longs allowed." if above else "No new longs until SPY closes back above %s." % t4__usd(m))
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_ftd(ctx):
    ix = t4__idx(ctx); name = "跟进日"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 80:
        return t4__short(name, len(ix), 80, "要找最近一次调整的低点")
    if not any(b.get("volume") for b in ix[-60:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "跟进日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Follow-through day needs SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c)
    w0 = max(0, n - 60); lo_i = min(range(w0, n), key=lambda j: c[j]); lo = c[lo_i]
    pk = max(c[max(0, lo_i - 120):lo_i + 1]); drop = 1 - lo / pk
    num = {"最近 60 天最低收盘": {"日期": ix[lo_i]["date"][:10], "收盘": t4_r2(lo)}, "从之前高点跌了": t4__pct(drop * 100)}
    if drop < 0.07:
        num["算不算一次调整"] = False
        return {"算出来的": num, "中文": "跟进日：最近 60 天 SPY 最低收盘 %s（%s），离之前的高点只跌了 %s，不到 7%%，算不上一次调整，跟进日现在用不上（它是用来判断大跌以后能不能重新开始买的）。" % (
            t4__usd(lo), ix[lo_i]["date"][:10], t4__pct(drop * 100)),
            "English": "Follow-through day: SPY's deepest close in 60 days was only %s below the prior high, under 7%%, so there is no correction to confirm; the tool does not apply now." % t4__pct(drop * 100)}
    num["算不算一次调整"] = True
    day = n - lo_i                                 # 低点那天算第 1 天
    ftd = None
    for j in range(lo_i + 3, min(n, lo_i + 15)):   # 第 4 到第 15 天
        if c[j] / c[j - 1] - 1 >= 0.0125 and v[j] > v[j - 1]:
            ftd = j; break
    broke = ftd is not None and min(c[ftd + 1:] or [c[ftd]]) < lo
    num.update({"今天是反弹第几天": day, "跟进日": ({"日期": ix[ftd]["date"][:10], "那天涨了": t4__pct((c[ftd] / c[ftd - 1] - 1) * 100), "第几天": ftd - lo_i + 1} if ftd is not None else None),
                "跟进日之后又跌破低点": broke})
    if lo_i == n - 1:
        zh = "跟进日：SPY 从之前高点跌了 %s，今天收在这一轮的最低（%s），反弹还没开始。等出现第一天收涨，从那天往后数第 4 到第 15 天，有一天涨 1.25%% 以上、量比前一天大，才叫跟进日。" % (t4__pct(drop * 100), t4__usd(lo))
    elif ftd is not None and not broke:
        zh = "跟进日：这一轮 SPY 从高点跌了 %s，%s 收在最低 %s；反弹第 %d 天（%s）涨了 %s、量比前一天大，出了跟进日，之后也没再跌破 %s。照这一条，可以重新开始试着买。失败的跟进日不少，跌破 %s 就算这次失败。" % (
            t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), ftd - lo_i + 1, ix[ftd]["date"][:10], num["跟进日"]["那天涨了"], t4__usd(lo), t4__usd(lo))
    elif ftd is not None and broke:
        zh = "跟进日：这一轮在 %s 出过跟进日，但之后 SPY 又跌破了 %s 的低点，这次跟进日失败了，要等新的低点和新的跟进日。" % (ix[ftd]["date"][:10], t4__usd(lo))
    elif day < 4:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天。从第 4 天到第 15 天，等一天涨 1.25%% 以上、量比前一天大，才叫跟进日；中间跌破 %s 就重新数。" % (t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day, t4__usd(lo))
    elif day <= 15:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，今天是反弹第 %d 天，还没出跟进日（要涨 1.25%% 以上、量比前一天大）。窗口开到第 15 天，还剩 %d 天；中间跌破 %s 就重新数。" % (
            t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day, 15 - day, t4__usd(lo))
    else:
        zh = "跟进日：SPY 从高点跌了 %s，%s 收在最低 %s，到今天反弹已经第 %d 天，第 4 到第 15 天里没出跟进日。照这一条，这次反弹没被确认。" % (t4__pct(drop * 100), ix[lo_i]["date"][:10], t4__usd(lo), day)
    en = "Follow-through day: SPY fell %s; low close %s on %s; today is rally day %d. %s" % (
        t4__pct(drop * 100), t4__usd(lo), ix[lo_i]["date"][:10], day, ("FTD on %s." % ix[ftd]["date"][:10] + (" It has since failed (low undercut)." if broke else "")) if ftd is not None else "No FTD yet.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_distribution(ctx):
    ix = t4__idx(ctx); name = "派发日"
    if not ix:
        return t4__no_index(name)
    if len(ix) < 30:
        return t4__short(name, len(ix), 30, "要数最近 25 个交易日")
    if not any(b.get("volume") for b in ix[-26:]):
        return {"算出来的": {"缺": "大盘成交量"}, "中文": "派发日：要看大盘的成交量，这次的 SPY 数据里没有量，算不了。", "English": "Distribution days need SPY volume, which is missing."}
    c = [b["close"] for b in ix]; v = [b.get("volume") or 0 for b in ix]; n = len(c); last = c[-1]
    days = []
    for j in range(n - 25, n):
        if c[j] / c[j - 1] - 1 <= -0.002 and v[j] > v[j - 1]:
            days.append(j)
    live = [j for j in days if max(c[j:]) < c[j] * 1.05]     # IBD：之后涨过那天收盘 5% 就划掉
    num = {"最近 25 个交易日的派发日": [{"日期": ix[j]["date"][:10], "跌了": t4__pct((c[j] / c[j - 1] - 1) * 100)} for j in days],
           "几个": len(days), "去掉之后已经涨回 5% 的还剩几个": len(live), "攒到五六个算走弱": len(live) >= 5}
    lvl = "还算数的攒到 %d 个，照这一条大盘在走弱，先别加新的多单。" % len(live) if len(live) >= 5 else ("还算数的 %d 个，快到五六个了，盯着。" % len(live) if len(live) >= 4 else "还算数的 %d 个，没到五六个。" % len(live))
    zh = "派发日（欧奈尔）：指数跌 0.2%% 以上而且量比前一天大算一个。SPY 最近 25 个交易日（约五周）里有 %d 个%s%s；%s" % (
        len(days), "（" + "、".join(ix[j]["date"][:10] for j in days) + "）" if days else "",
        "，其中 %d 个之后指数已经涨回 5%% 以上，划掉不算" % (len(days) - len(live)) if len(days) > len(live) else "", lvl)
    en = "Distribution days (O'Neil): down 0.2%%+ on higher volume. SPY has %d in the last 25 sessions, %d still counting (those followed by a 5%% rally drop off). %s" % (
        len(days), len(live), "Five or more: the market is under pressure." if len(live) >= 5 else "Fewer than five.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_mkt_vix(ctx):
    p = ctx["p"]; ix = t4__idx(ctx); rv = None
    if len(ix) >= 21:
        import math
        rets = [math.log(ix[j]["close"] / ix[j - 1]["close"]) for j in range(len(ix) - 20, len(ix))]
        mu = sum(rets) / len(rets); rv = (sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)) ** 0.5 * (252 ** 0.5) * 100
    ref = "（另外：SPY 最近 20 天实际的年化波动是 %s，这不是波动率指数，只能参考。）" % t4__pct(rv) if rv is not None else ""
    try:
        vix = float(p["vix"]) if p.get("vix") not in (None, "") else None
    except (TypeError, ValueError):
        vix = None
    if vix is None:
        return {"算出来的": {"缺": "波动率指数（VIX）最近的收盘", "SPY 最近 20 天实际年化波动": t4_r2(rv)},
                "中文": "波动率指数：要 VIX 最近一天的收盘，这次平台没有给，算不了。把 VIX 的数告诉我就行。%s" % ref,
                "English": "VIX: I need the latest VIX close, which was not provided. %s" % ("SPY's realized 20-day volatility is %s (not the VIX)." % t4__pct(rv) if rv is not None else "")}
    tag = "很高，市场在恐慌" if vix >= 30 else ("偏高" if vix >= 20 else ("偏低，市场比较松懈" if vix < 13 else "正常"))
    return {"算出来的": {"VIX": t4_r2(vix), "算哪一档": tag, "SPY 最近 20 天实际年化波动": t4_r2(rv)},
            "中文": "波动率指数：VIX 现在 %s，%s（30 以上算恐慌，很低算松懈）。这个只用来感觉情绪，不当买卖信号。%s" % (t4_r2(vix), tag, ref),
            "English": "VIX is %s: %s (30+ is fear, very low is complacency). Use it to read sentiment, not as a trade signal." % (t4_r2(vix), {"很高，市场在恐慌": "high, fear", "偏高": "elevated", "偏低，市场比较松懈": "low, complacent", "正常": "normal"}[tag])}


def t4__swing_lows(c, k=3):
    """波段低点：收盘比左右各 3 天的收盘都低（第 j 根要到 j+3 根收盘才看得出来）。"""
    return [j for j in range(k, len(c) - k) if c[j] < min(c[j - k:j]) and c[j] < min(c[j + 1:j + k + 1])]


def t4__red_light(c):
    """照我们测红灯时的写法（probe/大周期三步走_1125/改写版_1125.py 的 日线版，解除不要箱底）逐日重放。
    返回 (现在亮不亮, 亮在哪天, 走的哪条路, 明细)。"""
    n = len(c); ma = [None] * n; s = 0.0
    for i in range(n):
        s += c[i]
        if i >= 200: s -= c[i - 200]
        if i >= 199: ma[i] = s / 200
    sw = set(t4__swing_lows(c))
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
    return on, since, how, {"200 日线": t4_r2(ma[t]), "200 日线比 20 天前": "高" if ma[t] > ma[t - 20] else "不高", "箱底": t4_r2(bottom(t)), "10 天涨跌": t4__pct((c[t] / c[t - 10] - 1) * 100)}


def t4__yellow_light(wk):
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
    return on, since, {"周收盘": t4_r2(c[w]), "之前 13 周最低周收盘": t4_r2(min(c[w - 13:w])), "40 周线": t4_r2(ma[w]), "40 周线过去 52 周最高": t4_r2(max(ma[w - 51:w + 1]))}


def t4_mkt_lights(ctx):
    ix = t4__idx(ctx); name = "大周期黄灯、红灯"
    sym = str(ctx["p"].get("symbol") or ctx["p"].get("_symbol") or "").upper()
    src, bars = "SPY", ix
    if not ix or len(ix) < 500:
        if sym in ctx["K"]._ETFS and len(ctx["daily_all"]) >= 500:
            src, bars = sym, ctx["daily_all"]
    if not bars:
        return t4__no_index(name)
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
        yon, ysince, ydet = t4__yellow_light(wk)
        out["黄灯"] = dict({"亮着": yon, "亮在哪周": wk[ysince]["date"][:10] if yon else None, "用到哪一周": wk[-1]["date"][:10] + ("（本周还没走完，用的是上一周）" if partial else "")}, **ydet)
    else:
        out["黄灯"] = {"算不了": "要至少 93 周的周线（约一年十个月的日线），这次只有 %d 周" % len(wk)}
    # 红灯
    c = [b["close"] for b in bars]; ron = None
    if len(c) >= 240:
        ron, rsince, rhow, rdet = t4__red_light(c)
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


def t4__needs(name, what, how):
    return {"算出来的": {"要什么数": what},
            "中文": "%s：这一样要全市场的数（%s），平台现在给不了，单看这只票和大盘算不出来。%s" % (name, what, how),
            "English": "%s needs market-wide data (%s) that the platform does not provide; it cannot be computed from this ticker and SPY alone." % (name, what)}


def t4_mkt_breadth(ctx):
    p = ctx["p"]
    if p.get("pct_above_50ma") not in (None, ""):
        x = float(p["pct_above_50ma"])
        ix = t4__idx(ctx); hi_note = ""
        if len(ix) >= 252 and ix[-1]["close"] >= 0.98 * max(b["close"] for b in ix[-252:]):
            hi_note = "SPY 现在离一年新高不到 2%，" + ("指数在新高附近而多数票没跟上，这正是它要提醒的情况。" if x < 50 else "多数票也跟上了。")
        return {"算出来的": {"站上 50 日线的占比": t4_r2(x)},
                "中文": "宽度：全市场站上 50 日线的股票占 %s%%。%s只当提醒，不单独当开关。" % (t4_r2(x), hi_note),
                "English": "Breadth: %s%% of stocks are above their 50-day average. Use it as a warning, not a switch." % t4_r2(x)}
    return t4__needs("宽度", "全市场每只票是否站上 50 日线，或每天涨的家数、跌的家数", "给我「站上 50 日线的股票占多少」这个数（0~100）就能说。只当提醒，不当开关。")


def t4_mkt_newhl(ctx):
    p = ctx["p"]; rows = p.get("nhnl_days") or ([[p["new_highs"], p["new_lows"]]] if p.get("new_highs") not in (None, "") and p.get("new_lows") not in (None, "") else None)
    if rows:
        rows = [[float(a), float(b)] for a, b in rows]; k = 0
        for a, b in reversed(rows):
            if b > a: k += 1
            else: break
        return {"算出来的": {"最近一天新高": rows[-1][0], "最近一天新低": rows[-1][1], "新低多过新高已经连着几天": k},
                "中文": "新高新低：最近一天创一年新高的 %d 家、新低的 %d 家；新低多过新高已经连着 %d 天。这一条平时也常亮（我们试过：平时 7%%~8%% 的日子都亮着），只当提醒。" % (rows[-1][0], rows[-1][1], k),
                "English": "New highs/lows: latest %d highs vs %d lows; lows have exceeded highs for %d days. It flags often in normal times; use as a warning only." % (rows[-1][0], rows[-1][1], k)}
    return t4__needs("新高新低", "全市场每天创一年新高、新低的家数", "给我最近几天的「新高家数、新低家数」就能数连着几天新低多过新高。平时也常亮，只当提醒。")


def t4_mkt_credit(ctx):
    p = ctx["p"]; s = p.get("credit_spread")
    if isinstance(s, (int, float)):
        s = [s]
    if s:
        s = [float(x) for x in s]
        chg = s[-1] - s[0] if len(s) > 1 else None
        return {"算出来的": {"最近的利差": t4_r2(s[-1]), "这一段变了多少个百分点": t4_r2(chg), "几天": len(s)},
                "中文": "利差：公司债和国债的利差现在 %s 个百分点%s。快速拉大才是提醒（怕大熊市的人拿来减仓）；突发的急跌它来不及反应。" % (
                    t4_r2(s[-1]), "，这 %d 天变了 %+.2f 个百分点" % (len(s), chg) if chg is not None else ""),
                "English": "Credit spread is %s points%s. A rapid widening is the warning; it is too slow for sudden crashes." % (t4_r2(s[-1]), ", %+.2f over %d days" % (chg, len(s)) if chg is not None else "")}
    return t4__needs("利差", "公司债和国债的利差（比如高收益债利差）最近几周每天的数", "把最近几周的利差数给我（一串数，旧的在前），我就能看是不是在快速拉大。")


# ================================================================ 四、选股（单只票能算的）
def t4__align(ctx):
    ix = {b["date"][:10]: b["close"] for b in t4__idx(ctx)}
    rows = [(b["date"][:10], b["close"], ix[b["date"][:10]]) for b in ctx["daily_all"] if b["date"][:10] in ix and ix[b["date"][:10]]]
    return rows


def t4_sel_rs_line(ctx):
    name = "强弱线先创新高"
    if not t4__idx(ctx):
        return t4__no_index(name)
    rows = t4__align(ctx)
    if len(rows) < 140:
        return t4__short(name, len(rows), 140, "要这只票和 SPY 对得上日子的半年以上")
    rs = [c / s for _, c, s in rows]; px = [c for _, c, _ in rows]; n = len(rs)
    def is_hi(arr, j):
        return arr[j] >= max(arr[max(0, j - 125):j + 1]) - 1e-12
    hit = [j for j in range(n - 10, n) if is_hi(rs, j)]
    px_hi = max(px[-126:]); px_new = is_hi(px, n - 1)
    ok = bool(hit) and not px_new
    sp = [s for _, _, s in rows]; spy_off = (1 - sp[-1] / max(sp[-63:])) * 100
    num = {"强弱线最近 10 天里创过半年新高": bool(hit), "创新高的那几天": [rows[j][0] for j in hit], "股价今天创了半年新高": px_new,
           "股价半年最高收盘": t4_r2(px_hi), "离半年最高": t4__pct((px[-1] / px_hi - 1) * 100), "符合": ok, "SPY 离三个月最高收盘跌了": t4__pct(spy_off),
           "大盘在回调（跌了 5% 以上，这一样最适合的时候）": spy_off >= 5}
    if ok:
        zh = "强弱线先创新高（欧奈尔）：这只票对大盘的比值线最近 10 天里创了半年新高（%s），股价还没有（半年最高收盘 %s，现在离它 %s）。符合这一条。股价收盘过 %s，就是强弱线领先的那次突破。" % (
            rows[hit[-1]][0], t4__usd(px_hi), t4__pct((px[-1] / px_hi - 1) * 100), t4__usd(px_hi))
    elif hit and px_new:
        zh = "强弱线先创新高：强弱线和股价今天都创了半年新高，是一起创的，不算「强弱线先」。"
    else:
        zh = "强弱线先创新高：最近 10 天里这只票对大盘的比值线没有创半年新高，不符合这一条。"
    zh += "SPY 现在离三个月最高收盘跌了 %s，%s" % (t4__pct(spy_off), "正是大盘回调、找下一批龙头的时候。" if spy_off >= 5 else "大盘没在回调，这一样最适合用在大盘回调的时候。")
    en = "RS line new high first (O'Neil): RS line new 6-month high in last 10 days: %s; price at a new 6-month high today: %s. %s" % (
        "yes" if hit else "no", "yes" if px_new else "no", "Qualifies." if ok else "Does not qualify.")
    return {"算出来的": num, "中文": zh, "English": en}


def t4__breakouts(b, win=20):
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


def t4_sel_first_two(ctx):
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
        return {"算出来的": {"收盘在 200 日线上方": False, "200 日线": t4_r2(ma[-1])},
                "中文": "只做头两个平台（温斯坦、米奈尔维尼）：现在收盘 %s 在 200 日线（%s）下面，这一条用不上：要先站上 200 日线，之后的第 1、2 个平台突破才做。" % (t4__usd(c[-1]), t4__usd(ma[-1])),
                "English": "First two bases: price is below the 200-day (%s); the rule only applies after the stock is back above it." % t4__usd(ma[-1])}
    st = n - 1
    while st > 199 and c[st - 1] > ma[st - 1]:
        st -= 1
    ev = [i for i in t4__breakouts(b) if i >= st]
    top = max(x["high"] for x in b[-20:]); bot = min(x["low"] for x in b[-20:]); a = ctx["atr"]
    nxt = len(ev) + 1
    num = {"站上 200 日线那天": b[st]["date"][:10], "之后已经突破过几个平台": len(ev), "每次突破": [{"日期": b[i]["date"][:10], "收盘": t4_r2(c[i])} for i in ev],
           "下一个平台算第几个": nxt, "还能做": nxt <= 2, "现在这 20 天的箱顶": t4_r2(top), "箱底": t4_r2(bot), "突破要收在": t4_r2(top + 0.3 * a)}
    if nxt <= 2:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台%s。下一个算第 %d 个，还在可以做的范围里。现在最近 20 天的箱顶 %s、箱底 %s，收盘过 %s 而且放量（比 50 天均量大四成以上），就是这个平台的突破。" % (
            b[st]["date"][:10], len(ev), "（" + "、".join(b[i]["date"][:10] for i in ev) + "）" if ev else "", nxt, t4__usd(top), t4__usd(bot), t4__usd(top + 0.3 * a))
    else:
        zh = "只做头两个平台：这只票 %s 站上 200 日线以后，已经突破过 %d 个平台（%s），下一个算第 %d 个，照这一条不做了，它是用来躲开涨了很久的票的。" % (
            b[st]["date"][:10], len(ev), "、".join(b[i]["date"][:10] for i in ev), nxt)
    zh += "（平台突破照我们默认做法的认法：收盘过前 20 天最高、放量、箱子上下沿各碰过两次。）"
    en = "First two bases: since crossing above the 200-day on %s the stock has broken out of %d base(s); the next would be #%d, %s." % (b[st]["date"][:10], len(ev), nxt, "still allowed" if nxt <= 2 else "skip by this rule")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_sel_earnings_gap(ctx):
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
        rows.append(dict(i=i, 日期=b[i]["date"][:10], 跳空=t4__pct(g * 100), 补缺口的价=t4_r2(fill), 之后最低=t4_r2(lo), 补了没有=lo <= fill, 过了几个交易日=days, g=g))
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
        zh = "财报后跳空不补：%s 开盘跳空 %s，但之后最低到过 %s，已经回到跳空前一天的收盘 %s，缺口补上了，不符合这一条。" % (r["日期"], r["跳空"], t4__usd(r["之后最低"]), t4__usd(r["补缺口的价"]))
    else:
        zh = "财报后跳空不补：%s 开盘跳空 %s，到今天 %d 个交易日，最低只到 %s，一直没跌回跳空前一天的收盘 %s，缺口没补，符合这一条。认错线就是 %s：哪天跌到那里，缺口就补了。" % (
            r["日期"], r["跳空"], r["过了几个交易日"], t4__usd(r["之后最低"]), t4__usd(r["补缺口的价"]), t4__usd(r["补缺口的价"]))
    if not told:
        zh += "（这是按价格找到的跳空，我没有财报日历，要核对一下 %s 是不是财报后的第一个交易日；不是财报引起的跳空，不算这一条。）" % r["日期"]
    ix = t4__idx(ctx)
    if len(ix) >= 200:
        cc = [x["close"] for x in ix]; m = sum(cc[-200:]) / 200
        if cc[-1] < m:
            zh += "另外 SPY 现在在 200 日线下面，大盘转弱时这一条不适合用。"
    en = "Earnings gap not filled: gap of %s on %s; fill level %s; lowest since %s; %s." % (r["跳空"], r["日期"], t4__usd(r["补缺口的价"]), t4__usd(r["之后最低"]), "filled" if r["补了没有"] else "not filled")
    return {"算出来的": num, "中文": zh, "English": en}


def t4_sel_contraction(ctx):
    b = ctx["bars"]; c = ctx["closes"]
    if len(b) < 60:
        return {"算出来的": {}, "中文": "波动收窄：要至少 60 根日线。", "English": "Needs at least 60 daily bars."}
    def rng(k):
        return sum((x["high"] - x["low"]) / x["close"] for x in b[-k:]) / k * 100
    r10, r50 = rng(10), rng(50); ratio = r10 / r50 if r50 > 0 else None
    above = sum(1 for i in range(len(c) - 60, len(c)) if i >= 49 and c[i] > sum(c[i - 49:i + 1]) / 50)
    hi10 = max(x["high"] for x in b[-10:]); lo10 = min(x["low"] for x in b[-10:])
    num = {"最近 10 天日均波幅": t4__pct(r10), "最近 50 天日均波幅": t4__pct(r50), "10 天是 50 天的几成": t4_r2(ratio),
           "算收窄（小于 0.7）": ratio is not None and ratio < 0.7, "相邻档": {"0.6": ratio is not None and ratio < 0.6, "0.8": ratio is not None and ratio < 0.8},
           "过去 60 天收在 50 日线上方的天数": above, "是不是强势股的中继平台（八成以上）": above >= 48, "最近 10 天最高": t4_r2(hi10), "最近 10 天最低": t4_r2(lo10)}
    ok = ratio is not None and ratio < 0.7
    zh = "波动收窄（米奈尔维尼）：最近 10 天平均每天的波幅是 %s，最近 50 天是 %s，10 天是 50 天的 %s 倍。%s" % (
        t4__pct(r10), t4__pct(r50), t4_r2(ratio), "小于 0.7，算收窄。" if ok else "不到收窄的程度（要小于 0.7）。")
    zh += "过去 60 天里有 %d 天收在 50 日线上方，%s" % (above, "是它适合的强势股中继平台。" if above >= 48 else "不到八成，不算强势股的中继平台，这一条在这种票上不太适用。")
    if ok:
        zh += "收窄以后看的是往哪边出：收盘过最近 10 天最高 %s 是向上，跌破最低 %s 就不算。" % (t4__usd(hi10), t4__usd(lo10))
    en = "Volatility contraction: 10-day average range %s vs 50-day %s (ratio %s). %s" % (t4__pct(r10), t4__pct(r50), t4_r2(ratio), "Contracted." if ok else "Not contracted (needs < 0.7).")
    return {"算出来的": num, "中文": zh, "English": en}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——照 toolbox.md 第七节、第四节「我们」那一栏)
t4_TOOLS_EXT = {
    "mkt_200ma":        (t4_mkt_200ma, "指数在 200 日线上下", ["200日线", "大盘200日线", "费伯", "十个月线"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_ftd":          (t4_mkt_ftd, "跟进日", ["跟进日", "FTD", "follow-through"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_distribution": (t4_mkt_distribution, "派发日", ["派发日", "出货日", "distribution"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_vix":          (t4_mkt_vix, "波动率指数", ["VIX", "恐慌指数", "波动率"], "看大环境", "试过·没试出：两段时间都少赚；含 2008 年的那段最深亏浅一些，另一段没浅"),
    "mkt_lights":       (t4_mkt_lights, "大周期黄灯、红灯", ["黄灯", "红灯", "大周期", "见顶了吗"], "看大环境", "试过：13 个大顶都亮了，但虚惊也多"),
    "mkt_breadth":      (t4_mkt_breadth, "宽度", ["市场宽度", "站上50日线的比例", "涨跌家数"], "看大环境", "试过·没试出（当开关或调仓位都没好处）"),
    "mkt_newhl":        (t4_mkt_newhl, "新高新低", ["新高新低家数", "新低多过新高"], "看大环境", "试过：2007 年提前亮了，但平时 7%~8% 的日子都亮着"),
    "mkt_credit":       (t4_mkt_credit, "利差", ["信用利差", "公司债利差"], "看大环境", "试过（在标普上）：2008 那段回撤 −55% → −34%，大涨那几年每年少赚 2 个多点"),
    "sel_rs_line":      (t4_sel_rs_line, "强弱线先创新高", ["强弱线", "RS线", "相对强度线"], "选股", "试过，次数太少，下不了结论"),
    "sel_first_two":    (t4_sel_first_two, "只做头两个平台", ["头两个平台", "第几个平台", "早期平台"], "选股", "试过·没试出"),
    "sel_earnings_gap": (t4_sel_earnings_gap, "财报后跳空不补", ["财报跳空", "跳空不补", "财报后漂移"], "选股", "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "sel_contraction":  (t4_sel_contraction, "波动收窄", ["收窄", "VCP", "波幅收窄"], "选股", "试过，次数太少，下不了结论"),
}


# ======================================================================
# tools_patterns（probe/工具算_1213/tools_patterns.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""《1064》跑批-1：工具箱第九节「形态」的计算器（tools_patterns.py）。2026-12-13。
tool_calc.py 会自动把这里的 TOOLS_EXT 并进去。只放在 probe/，不进 skills_v2/。

每样算出：现在认不认得出这个形态、关键位置的价、买点（或该减仓的位置）、认错的位置；认不出就照实说认不出、为什么。
怎么认、到哪算成立、到哪算失败，照技术面卡「形态库」那张表（skills_v2/xing-ta-master/references/ref_chart.md）；
表里没有的（双底 / 头肩底、旗形）照工具箱第九节的「关键位置」那一格，再用行内惯例补齐，函数说明里写明。
全部是经验，没有统计；不引用任何形态的成功率。

规矩：只用 ctx["bars"]（最后一根已经走完的日线及以前）；条件不满足就说用不上；本金没给就说「把本金告诉我」。
可选参数（从 ctx["p"] 取）：
  box_days      箱体看最近几天（默认自动在 20 / 30 / 40 / 60 里挑最长的那个像样的箱子）
  look_days     找顶 / 底形态往回看几天（默认 120）
"""

# ---------------------------------------------------------------- 小工具（和 tool_calc.py 同样的写法，抄过来免得互相 import）
def t5_r2(x):
    return None if x is None else round(float(x), 2)


def t5__usd(x):
    return "${:,.2f}".format(x)


def t5__vavg(b, n, end):
    """end 那根之前 n 根的均量（不含 end）。"""
    seg = b[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def t5__size(ctx, entry, stop, frac=1.0):
    """按「一笔最多亏本金的 x%」从进场价和止损算股数。frac：这一笔只买计划的几成（先进一半时传 0.5）。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp
    if d <= 0:
        return {}, ""
    n = int(float(cap) * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    first = int(n2 * frac)
    num = {"本金": cap, "一笔最多亏": t5_r2(cap * rp / 100.0), "每股风险": t5_r2(d), "整笔股数": n2, "这一笔先买": first, "整笔占本金": "%s%%" % t5_r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）：每股风险 %s，整笔 %s 股（约占本金 %s%%）" % (t5__usd(cap), rp, t5__usd(cap * rp / 100.0), t5__usd(d), n2, t5_r2(n2 * entry / cap * 100))
    zh += "，这一笔先买 %s 股。" % first if frac < 1 else "。"
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh


def t5__swings(b, n):
    """左右各 n 根确认过的摆动高低点（最后 n 根还没确认的不算——那几根以后的数下单时还不知道）。"""
    hs, ls = [], []
    for i in range(n, len(b) - n):
        win = b[i - n:i + n + 1]
        if b[i]["high"] == max(x["high"] for x in win) and all(x["high"] < b[i]["high"] for x in b[i - n:i]):
            hs.append(i)
        if b[i]["low"] == min(x["low"] for x in win) and all(x["low"] > b[i]["low"] for x in b[i - n:i]):
            ls.append(i)
    return hs, ls


def t5__line(i1, v1, i2, v2, i):
    return v1 + (v2 - v1) * (i - i1) / float(i2 - i1) if i2 != i1 else v1


def t5__fit(pts):
    """最小二乘直线：pts = [(i, v)]，返回 (斜率, 截距)。"""
    n = float(len(pts)); sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts); sxy = sum(p[0] * p[1] for p in pts); den = n * sxx - sx * sx
    if den == 0:
        return 0.0, sy / n
    k = (n * sxy - sx * sy) / den
    return k, (sy - k * sx) / n


def t5__date(b, i):
    return b[i]["date"][:10]


def t5__out(num, zh, en):
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 1. 箱体 / 平台突破
def t5__find_box(b, a, n_list):
    """在最后一根之前（不含今天）找像样的箱子：箱高 2~6 个 ATR，上沿、下沿附近（0.25 ATR 内）各碰过至少 2 次（连着几根碰算一次）。
    返回最长的那个：(看几天, 箱顶, 箱底, 上沿碰几次, 下沿碰几次)；没有返回 None。"""
    best = None
    for n in n_list:
        if len(b) < n + 2:
            continue
        seg = b[-n - 1:-1]; top = max(x["high"] for x in seg); bot = min(x["low"] for x in seg); h = top - bot
        if not (2 * a <= h <= 6 * a):
            continue
        def touches(cond):
            c = 0; prev = False
            for x in seg:
                now = cond(x)
                if now and not prev:
                    c += 1
                prev = now
            return c
        nt = touches(lambda x: x["high"] >= top - 0.25 * a); nb = touches(lambda x: x["low"] <= bot + 0.25 * a)
        if nt >= 2 and nb >= 2:
            best = (n, top, bot, nt, nb)
    return best


def t5_pat_box(ctx):
    """箱体 / 平台突破。认法和成立 / 失败照形态库第 7 行：上下各碰 2 次、箱高 2~6 ATR；放量（50 日均量 1.4 倍）收盘突破上沿 0.3 ATR 才算成立；
    突破后 3 天内收盘跌回上沿下方算失败。计划照形态库「认出来以后怎么做」第 7 行：突破收盘先进一半，回踩上沿收阳补另一半；止损在上沿下方 1~1.5 ATR；目标 = 箱高往上量（最弱的一种目标）。
    也看最近 5 天里有没有已经突破过的箱子（那时候的买点是回踩上沿）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; p = ctx["p"]
    nl = [int(p["box_days"])] if p.get("box_days") else [20, 30, 40, 60]
    # 先看最近 5 天有没有突破（箱子用突破那天之前的数）
    hit = None
    for back in range(0, 5):
        sub = b[:len(b) - back]
        if len(sub) < 70:
            break
        bx = t5__find_box(sub, ctx["K"].atr(sub[:-1], 14), nl)
        if not bx:
            continue
        t = sub[-1]; n, top, bot, nt, nb = bx; aa = ctx["K"].atr(sub[:-1], 14); v50 = t5__vavg(sub, 50, len(sub) - 1)
        if t["close"] > top + 0.3 * aa and v50 > 0 and t["volume"] >= 1.4 * v50:
            hit = (back, bx, t, t["volume"] / v50, aa)
            break
    bx = t5__find_box(b, a, nl)
    if hit:
        back, (n, top, bot, nt, nb), t, vx, aa = hit
        after = b[len(b) - back:] if back else []
        fail = any(x["close"] < top for x in after[:3])
        h = top - bot; st1, st15 = top - 1.0 * a, top - 1.5 * a; tgt = top + h; e1 = t["close"]
        num, szh = t5__size(ctx, e1, st1, 0.5)
        state = "今天" if back == 0 else "%d 个交易日前（%s）" % (back, t["date"][:10])
        nums = {"认出来了": "箱体向上突破", "突破那天": t["date"][:10], "箱子看了几天": n, "箱顶": t5_r2(top), "箱底": t5_r2(bot), "箱高是几个 ATR": t5_r2(h / a),
                "上沿碰了几次": nt, "下沿碰了几次": nb, "突破那天量是 50 日均量的几倍": t5_r2(vx), "突破那天收盘": t5_r2(e1),
                "回踩补仓的位置（上沿）": t5_r2(top), "止损（上沿下方 1 / 1.5 个 ATR）": {"1 倍": t5_r2(st1), "1.5 倍": t5_r2(st15)}, "箱高量出来的目标": t5_r2(tgt),
                "突破后 3 天内跌回上沿（算失败）": fail}
        nums.update(num)
        if fail:
            zh = "箱体突破：%s放量突破了 %d 天的箱子（箱顶 %s、箱底 %s），但之后 3 天里有收盘跌回箱顶下方，照形态库算突破失败。现价 %s。失败的突破不追；收盘再跌回箱子里 0.5 个 ATR（%s）以下，原来进了的就该走。" % (
                state, n, t5__usd(top), t5__usd(bot), t5__usd(last), t5__usd(top - 0.5 * a))
        else:
            zh = "箱体突破：%s放量（%s 倍 50 日均量）收盘突破了最近 %d 天的箱子，箱顶 %s、箱底 %s（高 %s 个 ATR）。照形态库的做法：突破那天收盘 %s 先进一半；等价格回踩箱顶 %s 附近、收阳再补另一半（我们的默认做法就是只等这个回踩）。止损放在箱顶下方 1 个 ATR %s（松一点 1.5 个 ATR %s）。箱高往上量的目标是 %s（这是最弱的一种目标，只当参考）。突破后 3 天内收盘跌回箱顶下方就算失败。%s" % (
                state, t5_r2(vx), n, t5__usd(top), t5__usd(bot), t5_r2(h / a), t5__usd(e1), t5__usd(top), t5__usd(st1), t5__usd(st15), t5__usd(tgt), szh)
        en = "Box breakout %s: %d-day box %s-%s; buy half on the breakout close %s, add on a pullback to %s that closes up; stop %s (1 ATR below the top); measured target %s.%s" % (
            "today" if back == 0 else "%d days ago" % back, n, t5__usd(bot), t5__usd(top), t5__usd(e1), t5__usd(top), t5__usd(st1), t5__usd(tgt), " The breakout has failed." if fail else "")
        return t5__out(nums, zh, en)
    if not bx:
        return t5__out({"认出来了": "没有"}, "箱体 / 平台：最近 20~60 天里认不出像样的箱子（要上沿、下沿各碰过至少 2 次，箱高在 2~6 个 ATR 之间；这只票一个 ATR 约 %s）。现在用不上这样工具；可以过几天再看。" % t5__usd(a),
                    "No valid box (needs at least two touches of both edges and a height of 2-6 ATR) in the last 20-60 days.")
    n, top, bot, nt, nb = bx; h = top - bot; trig = top + 0.3 * a; pos = (last - bot) / h
    where = "箱底附近" if pos <= 0.25 else ("箱子中间" if pos < 0.75 else ("箱顶附近" if pos <= 1 else "箱顶上方（还没放量收盘确认）"))
    if last < bot:
        where = "已经跌到箱底下方"
    st1 = top - 1.0 * a; num, szh = t5__size(ctx, trig, st1, 0.5)
    nums = {"认出来了": "箱体（还没突破）", "箱子看了几天": n, "箱顶": t5_r2(top), "箱底": t5_r2(bot), "箱高是几个 ATR": t5_r2(h / a), "上沿碰了几次": nt, "下沿碰了几次": nb,
            "现价在": where, "算突破要收盘高过": t5_r2(trig), "而且量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * t5__vavg(b, 50, len(b))),
            "突破后回踩补仓的位置": t5_r2(top), "止损（箱顶下方 1 个 ATR）": t5_r2(st1), "箱底（认错：收盘跌破就不是平台了）": t5_r2(bot), "箱高量出来的目标": t5_r2(top + h)}
    nums.update(num)
    zh = "箱体 / 平台：最近 %d 天在 %s 到 %s 之间来回（上沿碰了 %d 次、下沿 %d 次，箱高 %s 个 ATR），现价 %s 在%s，还没突破。三个关键位置：① 突破——要放量（50 日均量 1.4 倍以上）收盘高过 %s 才算；② 买点——突破后回踩箱顶 %s 收阳（我们默认就等这个回踩）；③ 认错——突破后止损放在箱顶下方 1 个 ATR %s；没突破之前收盘跌破箱底 %s，就不是平台了。现在条件还不满足，要等突破。%s" % (
        n, t5__usd(bot), t5__usd(top), nt, nb, t5_r2(h / a), t5__usd(last), where, t5__usd(trig), t5__usd(top), t5__usd(st1), t5__usd(bot), szh)
    en = "Box (no breakout yet): %d-day box %s-%s. Breakout needs a close above %s on 1.4x average volume; buy the pullback to %s; stop %s; below %s it is no longer a base." % (n, t5__usd(bot), t5__usd(top), t5__usd(trig), t5__usd(top), t5__usd(st1), t5__usd(bot))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 2. 杯柄
def t5_pat_cup(ctx):
    """杯柄，照形态库第 6 行：先涨 30% 以上；圆弧形回调 12%~33%（不是 V 形：杯底在杯身中间那一半，而且杯身至少三成的日子收在下半截）；
    右边回到左杯沿附近（差 10% 以内）；柄在杯身上半部、5~20 个交易日、缩量。成立 = 放量（50 日均量 1.4 倍）收盘突破柄的高点；
    失败 = 柄跌到杯身中线下方，或突破后收盘跌回柄的低点下方。计划照第 6 行：追价不超过 5%，止损在柄的低点下方 0.2 ATR、且不超过进场价 8%，目标 = 杯身高度从突破点往上量。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; nb_ = len(b)
    hs, ls = t5__swings(b, 5); cand = []
    for iL in hs:
        if iL < 40 or iL > nb_ - 30:
            continue
        L = b[iL]["high"]; pre = min(x["low"] for x in b[max(0, iL - 130):iL])
        if L < 1.3 * pre:
            continue
        # 杯底：左杯沿之后的最低点；右杯沿：杯底之后、到「柄」开始前的最高点
        rest = b[iL + 1:]
        ib = iL + 1 + min(range(len(rest)), key=lambda k: rest[k]["low"]); bottom = b[ib]["low"]; depth = (L - bottom) / L
        if not (0.12 <= depth <= 0.33) or ib >= nb_ - 6:
            continue
        right = b[ib + 1:]
        iR = ib + 1 + max(range(len(right)), key=lambda k: right[k]["high"]); R = b[iR]["high"]
        if R < L * 0.90 or R > L * 1.05:
            continue
        span = iR - iL
        if span < 25:
            continue
        mid = (L + bottom) / 2.0; frac_low = sum(1 for x in b[iL:iR + 1] if x["close"] < mid) / float(span + 1)
        round_ok = (iL + 0.25 * span <= ib <= iL + 0.75 * span) and frac_low >= 0.3
        cand.append((iL, ib, iR, L, bottom, R, depth, round_ok, pre))
    if not cand:
        return t5__out({"认出来了": "没有"}, "杯柄：最近一年里认不出杯子——要先涨 30%% 以上，再回调 12%%~33%%，然后右边涨回到左杯沿附近。这只票现在不像（现价 %s）。用不上这样工具。" % t5__usd(last),
                    "No cup: needs a 30%+ advance, a 12-33% rounded pullback and a recovery to near the left rim within the last year.")
    iL, ib, iR, L, bottom, R, depth, round_ok, pre = cand[-1]
    mid = (L + bottom) / 2.0; hlen = nb_ - 1 - iR
    base = {"左杯沿": t5_r2(L), "左杯沿日期": t5__date(b, iL), "杯底": t5_r2(bottom), "杯底日期": t5__date(b, ib), "杯深": "%s%%" % t5_r2(depth * 100), "右杯沿（柄的高点）": t5_r2(R),
            "右杯沿日期": t5__date(b, iR), "杯身中线": t5_r2(mid), "杯子之前涨了": "%s%%" % t5_r2((L / pre - 1) * 100), "像圆弧（不是 V 形）": round_ok}
    if not round_ok:
        base["认出来了"] = "有杯子的样子，但更像 V 形"
        return t5__out(base, "杯柄：%s 到 %s 有一个杯子的样子（左杯沿 %s、杯底 %s、深 %s%%），但杯底来得太急、杯身在下半截停留太少，更像 V 形急跌急涨——形态库说这种不算杯。用不上这样工具。" % (
            t5__date(b, iL), t5__date(b, iR), t5__usd(L), t5__usd(bottom), t5_r2(depth * 100)), "Looks V-shaped rather than a rounded cup; does not qualify.")
    if hlen < 5:
        base.update({"认出来了": "杯身（柄还没出来）", "柄已经走了几天": hlen})
        return t5__out(base, "杯柄：杯身已经走出来了——左杯沿 %s（%s）、杯底 %s（深 %s%%）、右边涨回到 %s。柄还没出来：要等在 %s 下方小幅缩量回落 5~20 天、低点守在杯身中线 %s 之上，柄才算成形。现在还不能买，过一两周再看。" % (
            t5__usd(L), t5__date(b, iL), t5__usd(bottom), t5_r2(depth * 100), t5__usd(R), t5__usd(R), t5__usd(mid)), "Cup formed; handle not yet (needs 5-20 days of light-volume drift above the cup midpoint %s)." % t5__usd(mid))
    h = b[iR + 1:]; hlow = min(x["low"] for x in h); hhigh = max([R] + [x["high"] for x in h[:-1]]) if len(h) > 1 else R
    t = b[-1]; v50 = t5__vavg(b, 50, nb_ - 1); hv = sum(x["volume"] for x in h) / len(h); vbase = t5__vavg(b, 50, iR + 1)
    base.update({"柄已经走了几天": hlen, "柄的低点": t5_r2(hlow), "柄的高点（买点）": t5_r2(hhigh), "柄里的均量是之前 50 日均量的几倍": t5_r2(hv / vbase) if vbase else None})
    if hlow < mid or hlen > 20:
        base["认出来了"] = "柄坏了"
        why = "柄跌到了杯身中线 %s 下方" % t5__usd(mid) if hlow < mid else "柄已经走了 %d 天，超过 4 周" % hlen
        return t5__out(base, "杯柄：杯子是有的（左杯沿 %s、杯底 %s），但%s，形态库算失败。用不上这样工具。" % (t5__usd(L), t5__usd(bottom), why), "Cup with a failed handle (%s)." % ("below the midpoint" if hlow < mid else "too long"))
    st = max(hlow - 0.2 * a, hhigh * 0.92); cap5 = hhigh * 1.05; tgt = hhigh + (L - bottom)
    broke = t["close"] > hhigh and v50 > 0 and t["volume"] >= 1.4 * v50
    e = t["close"] if broke else hhigh; num, szh = t5__size(ctx, e, st)
    base.update({"认出来了": "杯柄" + ("（今天放量突破）" if broke else "（柄已成形，等突破）"), "算突破要收盘高过": t5_r2(hhigh), "量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * v50),
                 "追价不超过": t5_r2(cap5), "止损（柄低下方 0.2 ATR，最多 8%）": t5_r2(st), "杯身高度往上量的目标": t5_r2(tgt), "失败：收盘跌回柄的低点下方": t5_r2(hlow)})
    base.update(num)
    if broke:
        zh = "杯柄：今天放量（%s 倍 50 日均量）收盘 %s，突破了柄的高点 %s，照形态库算成立。买：追价不超过 %s（高 5%%）；止损 %s（柄的低点 %s 下方 0.2 个 ATR，最多离进场 8%%）；目标是杯身高度往上量 %s（最弱的一种目标，只当参考）。之后收盘跌回 %s 下方就算失败。%s" % (
            t5_r2(t["volume"] / v50), t5__usd(t["close"]), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(hlow), t5__usd(tgt), t5__usd(hlow), szh)
    else:
        zh = "杯柄：认出来了，柄已经成形——左杯沿 %s（%s）、杯底 %s（深 %s%%）、柄在 %s 到 %s 之间走了 %d 天%s。现价 %s，还没突破。买点：放量（50 日均量 1.4 倍，约 %s 股）收盘高过柄的高点 %s；追价不超过 %s。止损 %s；目标 %s（最弱的一种目标）。柄跌破杯身中线 %s 就作废。%s" % (
            t5__usd(L), t5__date(b, iL), t5__usd(bottom), t5_r2(depth * 100), t5__usd(hlow), t5__usd(hhigh), hlen, "、量是缩的" if vbase and hv < vbase else "（但柄里的量没缩，弱一点）", t5__usd(last), int(1.4 * v50), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(tgt), t5__usd(mid), szh)
    en = "Cup with handle: rim %s, bottom %s, handle %s-%s. Buy a close above %s on 1.4x volume (chase no more than %s); stop %s; target %s.%s" % (
        t5__usd(L), t5__usd(bottom), t5__usd(hlow), t5__usd(hhigh), t5__usd(hhigh), t5__usd(cap5), t5__usd(st), t5__usd(tgt), " Breakout today." if broke else "")
    return t5__out(base, zh, en)


# ---------------------------------------------------------------- 3. 双底 / 头肩底
def t5_pat_bottom(ctx):
    """双底 / 头肩底。形态库没有这一行，照工具箱第九节「关键位置」那格：颈线（突破才算）、右底或右肩低点（认错）；适合跌了很久、恐慌之后的筑底。
    补的写法（行内惯例，写明）：摆动点左右各 5 根；之前从 120 天高点跌了 20% 以上；最低的那个底就是这段时间的最低处、右边的底在最近 60 根内；突破颈线超过 15 根的算已经走完；
    双底 = 两个低点相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两底之间的最高点；
    头肩底 = 三个低点，中间（头）比两边低至少 1 个 ATR，两肩相差不超过 1.5 个 ATR，颈线 = 两个反弹高点连成的线。
    成立 = 收盘高过颈线 0.25 ATR（放量更好）；止损 = 右底 / 右肩低点下方 0.25 ATR；目标 = 形态高度从颈线往上量（最弱的一种目标）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = t5__swings(b, 5); ls = [i for i in ls if i >= n - look]; found = None
    # 头肩底优先（最近的那个）
    for k in range(len(ls) - 3, -1, -1):
        i1, i2, i3 = ls[k], ls[k + 1], ls[k + 2]
        l1, l2, l3 = b[i1]["low"], b[i2]["low"], b[i3]["low"]
        if not (l2 < min(l1, l3) - a and abs(l1 - l3) <= 1.5 * a and i2 - i1 >= 5 and i3 - i2 >= 5):
            continue
        p1 = max(range(i1, i2 + 1), key=lambda i: b[i]["high"]); p2 = max(range(i2, i3 + 1), key=lambda i: b[i]["high"])
        top120 = max(x["high"] for x in b[max(0, i1 - 120):i1 + 1])
        if l1 > top120 * 0.8 or i3 < n - 60 or l2 > min(x["low"] for x in b[n - look:]) + 0.5 * a:
            continue
        found = ("头肩底", [(i1, l1), (i2, l2), (i3, l3)], (p1, b[p1]["high"]), (p2, b[p2]["high"]), i3, top120); break
    if not found:
        for k in range(len(ls) - 2, -1, -1):
            i1, i2 = ls[k], ls[k + 1]; l1, l2 = b[i1]["low"], b[i2]["low"]
            if abs(l1 - l2) > a or i2 - i1 < 10:
                continue
            pk = max(range(i1, i2 + 1), key=lambda i: b[i]["high"])
            if b[pk]["high"] - max(l1, l2) < 2 * a:
                continue
            top120 = max(x["high"] for x in b[max(0, i1 - 120):i1 + 1])
            if min(l1, l2) > top120 * 0.8 or i2 < n - 60 or min(l1, l2) > min(x["low"] for x in b[n - look:]) + 0.5 * a:
                continue
            found = ("双底", [(i1, l1), (i2, l2)], (pk, b[pk]["high"]), (pk, b[pk]["high"]), i2, top120); break
    if not found:
        return t5__out({"认出来了": "没有"}, "双底 / 头肩底：最近 %d 天里认不出——要先从高点跌两成以上，再出现两个差不多高的低点（双底），或者中间更低、两边差不多的三个低点（头肩底）。这只票现在不像。用不上这样工具。" % look,
                    "No double bottom / inverse head-and-shoulders in the last %d days (needs a 20%%+ decline first)." % look)
    kind, lows, (pa, va), (pb, vb), ilast, top120 = found
    neck_now = t5__line(pa, va, pb, vb, n - 1) if pa != pb else va
    right_low = lows[-1][1]; st = right_low - 0.25 * a; trig = neck_now + 0.25 * a; head = min(v for _, v in lows)
    height = (va + vb) / 2.0 - head; tgt = neck_now + height
    after = b[ilast + 1:]; broke_i = None
    for k, x in enumerate(after):
        nk = t5__line(pa, va, pb, vb, ilast + 1 + k) if pa != pb else va
        if x["close"] > nk + 0.25 * a:
            broke_i = ilast + 1 + k; break
    failed = last < right_low
    if broke_i is not None and n - 1 - broke_i > 15:
        return t5__out({"认出来了": "没有（上一个%s %s 就突破走完了）" % (kind, t5__date(b, broke_i))}, "双底 / 头肩底：最近没有正在形成的。上一个%s在 %s 已经突破颈线走完了，现在离那时 %d 个交易日，不算新的买点。用不上这样工具。" % (kind, t5__date(b, broke_i), n - 1 - broke_i),
                    "No active pattern; the last %s completed on %s." % (kind, t5__date(b, broke_i)))
    nums = {"认出来了": kind, "之前的高点（120 天内）": t5_r2(top120), "跌了": "%s%%" % t5_r2((1 - head / top120) * 100),
            "几个低点": [{"日期": t5__date(b, i), "价": t5_r2(v)} for i, v in lows], "颈线现在在": t5_r2(neck_now), "颈线是水平的": pa == pb or abs(va - vb) < 0.25 * a,
            "算成立要收盘高过": t5_r2(trig), "止损（右%s低点下方 0.25 ATR）" % ("底" if kind == "双底" else "肩"): t5_r2(st), "形态高度往上量的目标": t5_r2(tgt)}
    if failed:
        nums["状态"] = "失败（跌破了右边的低点）"
        zh = "%s：最近有过（低点 %s），但现价 %s 已经跌破右%s的低点 %s，形态失败。用不上这样工具。" % (kind, "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in lows), t5__usd(last), "底" if kind == "双底" else "肩", t5__usd(right_low))
        return t5__out(nums, zh, "%s failed: price is below the right low %s." % (kind, t5__usd(right_low)))
    if broke_i is not None:
        e = max(last, trig) if broke_i < n - 1 else b[broke_i]["close"]; num, szh = t5__size(ctx, last, st); nums.update(num)
        nums["状态"] = "已经突破颈线（%s）" % t5__date(b, broke_i)
        zh = "%s：认出来了，%s收盘站上了颈线（颈线现在约 %s），照工具箱算成立。现价 %s。买点在颈线附近（回踩不破更稳）；认错的位置是右%s低点下方 0.25 个 ATR %s；形态高度往上量的目标 %s（最弱的一种目标）。%s" % (
            kind, "今天" if broke_i == n - 1 else t5__date(b, broke_i) + " ", t5__usd(neck_now), t5__usd(last), "底" if kind == "双底" else "肩", t5__usd(st), t5__usd(tgt), szh)
        if last > neck_now + 2 * a:
            zh += "注意：现价已经离颈线 %s 个 ATR，追进去止损太远，等回踩颈线再说。" % t5_r2((last - neck_now) / a)
    else:
        num, szh = t5__size(ctx, trig, st); nums.update(num); nums["状态"] = "还没突破颈线"
        zh = "%s：认出来了，还没成立。几个低点：%s；颈线现在约 %s。要收盘高过 %s（颈线上方 0.25 个 ATR，放量更好）才算成立，那时买；认错的位置是右%s低点下方 0.25 个 ATR %s；目标 %s（形态高度往上量，最弱的一种目标）。现价 %s，还要再涨 %s%% 才到颈线。%s" % (
            kind, "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in lows), t5__usd(neck_now), t5__usd(trig), "底" if kind == "双底" else "肩", t5__usd(st), t5__usd(tgt), t5__usd(last), t5_r2((trig / last - 1) * 100), szh)
    en = "%s: neckline about %s; confirmed on a close above %s; stop %s; measured target %s." % ("Double bottom" if kind == "双底" else "Inverse head and shoulders", t5__usd(neck_now), t5__usd(trig), t5__usd(st), t5__usd(tgt))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 4. 顶部假突破（上冲回落）
def t5_pat_upthrust(ctx):
    """顶部假突破，照形态库第 1 行：冲过前高（前 20~60 根里的摆动高点），收盘又跌回前高下方；长上影（占当天振幅一半以上）；当天放量（这里取 50 日均量 1.2 倍以上）。
    成立 = 当天收盘收回；失败 = 之后任一天收盘站到前高上方 0.25 ATR。看最近 5 根。
    对多单：这是减仓、别追的提醒。想空的价位照形态库第 1 行：收回当天收盘或次日反抽到上影一半；止损 = 假突破最高点上方 0.25 ATR；第一目标 = 最近的摆动低点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); hit = None
    for back in range(0, 5):
        i = n - 1 - back
        if i < 70:
            break
        hs, ls = t5__swings(b[:i], 5); prior = [j for j in hs if i - 60 <= j <= i - 3]
        if not prior:
            continue
        j = max(prior, key=lambda k: b[k]["high"]); ph = b[j]["high"]; x = b[i]; rng = x["high"] - x["low"]
        v50 = t5__vavg(b, 50, i)
        if x["high"] > ph and x["close"] < ph and rng > 0 and (x["high"] - max(x["open"], x["close"])) >= 0.5 * rng and v50 > 0 and x["volume"] >= 1.2 * v50:
            hit = (i, j, ph, x, x["volume"] / v50); break
    if not hit:
        return t5__out({"认出来了": "没有"}, "顶部假突破：最近 5 个交易日没有出现「冲过前高、收盘又跌回来、留长上影、放量」的那根 K 线。现在没有这个提醒。",
                    "No upthrust (push above a prior high that closes back below it with a long upper wick on volume) in the last 5 sessions.")
    i, j, ph, x, vx = hit; back = n - 1 - i
    after = b[i + 1:]; failed = any(y["close"] > ph + 0.25 * a for y in after)
    ls_ = [k for k in t5__swings(b[:i + 1], 5)[1] if k < i]; low = b[ls_[-1]]["low"] if ls_ else min(y["low"] for y in b[max(0, i - 20):i])
    st = x["high"] + 0.25 * a; half = (x["high"] + max(x["open"], x["close"])) / 2.0
    nums = {"认出来了": "顶部假突破" + ("（已经失败）" if failed else ""), "那根 K 线": x["date"][:10], "冲过的前高": t5_r2(ph), "前高日期": t5__date(b, j), "那天最高": t5_r2(x["high"]),
            "那天收盘": t5_r2(x["close"]), "上影占当天振幅": "%s%%" % t5_r2((x["high"] - max(x["open"], x["close"])) / (x["high"] - x["low"]) * 100), "量是 50 日均量的几倍": t5_r2(vx),
            "失败线（收盘站上它就作废）": t5_r2(ph + 0.25 * a), "最近的摆动低点": t5_r2(low), "想空的参考：止损": t5_r2(st), "想空的参考：反抽到上影一半": t5_r2(half)}
    if failed:
        zh = "顶部假突破：%s 那天冲过前高 %s 又收回，但之后已经有收盘站上 %s（前高上方 0.25 个 ATR），照形态库算作废——往上突破反而成立了。这个提醒取消。" % (x["date"][:10], t5__usd(ph), t5__usd(ph + 0.25 * a))
        return t5__out(nums, zh, "The upthrust on %s has failed (a later close above %s)." % (x["date"][:10], t5__usd(ph + 0.25 * a)))
    zh = "顶部假突破：%s冲过前高 %s（%s 的高点），最高到 %s，收盘又跌回 %s，上影占当天振幅 %s，量是 50 日均量的 %s 倍。拿着多单的：这是减仓、别追的提醒，不是让你全卖；收盘站上 %s（前高上方 0.25 个 ATR）这个提醒就作废。想空的参考价位：反抽到上影一半 %s 附近，止损 %s（那天最高上方 0.25 个 ATR），第一目标是最近的摆动低点 %s。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
        "今天" if back == 0 else "%d 个交易日前（%s）那天" % (back, x["date"][:10]), t5__usd(ph), t5__date(b, j), t5__usd(x["high"]), t5__usd(x["close"]), nums["上影占当天振幅"], t5_r2(vx), t5__usd(ph + 0.25 * a), t5__usd(half), t5__usd(st), t5__usd(low))
    en = "Upthrust on %s: pushed above the prior high %s to %s and closed back at %s on %sx volume. For longs: trim / do not chase; cancelled on a close above %s. Short reference: entry near %s, stop %s, first target %s." % (
        x["date"][:10], t5__usd(ph), t5__usd(x["high"]), t5__usd(x["close"]), t5_r2(vx), t5__usd(ph + 0.25 * a), t5__usd(half), t5__usd(st), t5__usd(low))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 5. 三重顶 / 头肩顶 / 双顶（颈线）
def t5_pat_top(ctx):
    """三重顶 / 头肩顶 / 双顶，照形态库第 3、4 行（双顶照第 3 行的两个顶）：
    前提 = 涨了很久（最高顶比之前一年的最低点高三成以上）；摆动点左右各 5 根，往回看 120 天；几个顶要在这段时间的最高处、最后一个顶在最近 60 根内；
    跌破颈线超过 15 根、或作废超过 10 根的算已经走完，不再提醒。
    头肩顶 = 头比两肩高 1 个 ATR 以上、两肩相差不超过 1.5 个 ATR，颈线 = 两个回落低点连线；三重顶 = 三个顶相差不超过 1 个 ATR；双顶 = 两个顶相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两顶之间的最低点。
    成立 = 收盘跌破颈线 0.25 ATR（头肩顶 0.3 ATR）；作废 = 收盘站上最高顶 0.5 ATR（头肩顶：跌破后 3 天内收回颈线也算）。
    对多单：减仓提醒（个股上我们只当这个用）。想空的参考照形态库：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR，目标 = 形态高度的一半（头肩顶 0.6 倍）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = t5__swings(b, 5); hs = [i for i in hs if i >= n - look]; found = None

    def trough(i, j):
        k = min(range(i, j + 1), key=lambda q: b[q]["low"]); return k, b[k]["low"]
    for k in range(len(hs) - 3, -1, -1):
        i1, i2, i3 = hs[k], hs[k + 1], hs[k + 2]; h1, h2, h3 = b[i1]["high"], b[i2]["high"], b[i3]["high"]
        if i2 - i1 < 5 or i3 - i2 < 5:
            continue
        if h2 > max(h1, h3) + a and abs(h1 - h3) <= 1.5 * a:
            found = ("头肩顶", [(i1, h1), (i2, h2), (i3, h3)], trough(i1, i2), trough(i2, i3)); break
        if max(h1, h2, h3) - min(h1, h2, h3) <= a:
            found = ("三重顶", [(i1, h1), (i2, h2), (i3, h3)], trough(i1, i2), trough(i2, i3)); break
    if not found:
        for k in range(len(hs) - 2, -1, -1):
            i1, i2 = hs[k], hs[k + 1]; h1, h2 = b[i1]["high"], b[i2]["high"]
            if abs(h1 - h2) <= a and i2 - i1 >= 10:
                tr = trough(i1, i2)
                if max(h1, h2) - tr[1] >= 2 * a:
                    found = ("双顶", [(i1, h1), (i2, h2)], tr, tr); break
    if not found:
        return t5__out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 %d 天里认不出——要两三个差不多高的顶（或者中间那个明显更高的头肩顶），中间有回落。这只票现在不像。现在没有这个提醒。" % look,
                    "No double / triple top or head-and-shoulders in the last %d days." % look)
    kind, tops, (ta, va), (tb, vb) = found
    if tops[-1][0] < n - 60 or max(v for _, v in tops) < max(x["high"] for x in b[n - look:]) - 0.5 * a:
        return t5__out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 60 天没有正在形成的顶——几个差不多高的顶要出在这段时间的最高处。现在没有这个提醒。",
                    "No top formation at the recent highs in the last 60 days.")
    hi = max(v for _, v in tops); i_first = tops[0][0]; yr_low = min(x["low"] for x in b[max(0, i_first - 250):i_first + 1])
    if hi < 1.3 * yr_low:
        return t5__out({"认出来了": "形状像%s，但前面没涨多少" % kind, "最高顶": t5_r2(hi), "之前一年最低": t5_r2(yr_low)},
                    "%s：形状有点像（顶在 %s），但之前一年只涨了 %s%%，不算「涨了很久」——形态库说这时更像上涨途中的普通箱体，最容易认混。现在不当顶部提醒用。" % (kind, "、".join(t5__usd(v) for _, v in tops), t5_r2((hi / yr_low - 1) * 100)),
                    "Shape resembles a %s but there was no long advance before it; treat as an ordinary range." % kind)
    neck_now = t5__line(ta, va, tb, vb, n - 1) if ta != tb else va
    brk = 0.3 if kind == "头肩顶" else 0.25; trig = neck_now - brk * a; inval = hi + 0.5 * a
    height = hi - (va + vb) / 2.0; tgt = neck_now - (0.6 if kind == "头肩顶" else 0.5) * height
    ilast = tops[-1][0]; broke_i = None
    for k in range(ilast + 1, n):
        nk = t5__line(ta, va, tb, vb, k) if ta != tb else va
        if b[k]["close"] < nk - brk * a:
            broke_i = k; break
    dead_i = next((k for k in range(ilast + 1, n) if b[k]["close"] > inval), None); dead = dead_i is not None
    if kind == "头肩顶" and broke_i is not None and not dead:
        dead_i = next((k for k in range(broke_i + 1, min(n, broke_i + 4)) if b[k]["close"] > (t5__line(ta, va, tb, vb, k) if ta != tb else va)), None); dead = dead_i is not None
    if (dead and n - 1 - dead_i > 10) or (not dead and broke_i is not None and n - 1 - broke_i > 15):
        return t5__out({"认出来了": "没有（上一个已经%s）" % ("作废" if dead else "跌破走完")}, "三重顶 / 头肩顶 / 双顶：最近没有正在形成的。上一个%s在 %s 就已经%s了，现在不算新的提醒。" % (kind, t5__date(b, dead_i if dead else broke_i), "作废" if dead else "跌破颈线走完"),
                    "No active top; the last %s already %s." % (kind, "failed" if dead else "completed"))
    nums = {"认出来了": kind, "几个顶": [{"日期": t5__date(b, i), "价": t5_r2(v)} for i, v in tops], "颈线现在在": t5_r2(neck_now), "算成立要收盘跌破": t5_r2(trig),
            "作废线（收盘站上）": t5_r2(inval), "之前一年涨了": "%s%%" % t5_r2((hi / yr_low - 1) * 100),
            "想空的参考：回踩颈线受阻的止损（颈线上方 1 个 ATR）": t5_r2(neck_now + a), "想空的参考：目标": t5_r2(tgt)}
    tops_s = "、".join("%s %s" % (t5__date(b, i), t5__usd(v)) for i, v in tops)
    if dead:
        nums["状态"] = "作废"
        zh = "%s：顶在 %s，但之后已经收盘站上 %s（最高顶上方 0.5 个 ATR）%s，照形态库算作废，变成看涨的平台突破了。这个提醒取消。" % (kind, tops_s, t5__usd(inval), "，或者跌破后 3 天内又收回颈线" if kind == "头肩顶" else "")
        return t5__out(nums, zh, "%s invalidated." % kind)
    if broke_i is not None:
        nums["状态"] = "已经跌破颈线（%s）" % t5__date(b, broke_i)
        zh = "%s：顶在 %s，%s收盘跌破了颈线（现在约 %s），照形态库算成立。拿着多单的：这是该减仓的提醒（个股上我们只当这个用）。想空的参考：不追颈线破位，等反抽到颈线 %s 附近受阻再说，止损颈线上方 1 个 ATR %s，目标 %s（形态高度的 %s）；收盘站上 %s 作废。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
            kind, tops_s, "今天" if broke_i == n - 1 else t5__date(b, broke_i) + " ", t5__usd(neck_now), t5__usd(neck_now), t5__usd(neck_now + a), t5__usd(tgt), "0.6 倍" if kind == "头肩顶" else "一半", t5__usd(inval))
    else:
        nums["状态"] = "还没跌破颈线"
        zh = "%s：认出来了，还没成立。顶在 %s；颈线现在约 %s，现价 %s。收盘跌破 %s（颈线下方 %s 个 ATR）才算成立；收盘站上 %s 就作废。拿着多单的：现在是该警惕、不该再加仓的位置；跌破颈线时减仓。想空的参考：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR %s，目标 %s。" % (
            kind, tops_s, t5__usd(neck_now), t5__usd(last), t5__usd(trig), brk, t5__usd(inval), t5__usd(neck_now + a), t5__usd(tgt))
    en = "%s: tops at %s; neckline about %s; confirmed on a close below %s; invalidated above %s. For longs: a trim signal." % (
        {"头肩顶": "Head and shoulders top", "三重顶": "Triple top", "双顶": "Double top"}[kind], ", ".join(t5__usd(v) for _, v in tops), t5__usd(neck_now), t5__usd(trig), t5__usd(inval))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 6. 上升楔形
def t5_pat_wedge(ctx):
    """上升楔形，照形态库第 2 行：高点、低点都在抬高，下面的线更陡，两条线越走越近；量越来越小；至少碰线 5 次。
    写法：最近 30~80 根里，用摆动点（左右各 3 根）拟合上下两条线；上下各碰至少 2 次、合计至少 5 次，每个摆动点离线不超过 0.5 ATR；两条都往上（上轨这段至少涨 2 个 ATR），
    下线斜率 > 上线斜率；现在的宽度比起点窄三成以上；后一半均量 < 前一半；现价还在两条线附近（下轨下方 2 ATR 到上轨上方 0.5 ATR 之间）。
    成立 = 收盘跌破下轨 0.3 ATR（放量）；作废 = 连续两天收盘站上上轨 0.5 ATR。
    对多单：涨势末段的提醒，跌破下轨时走。想空的参考：止损在最后一个高点上方 0.3 ATR，第一目标 = 楔形里第一个明显低点，第二目标 = 楔形起点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); best = None
    for L in (80, 60, 40, 30):
        if n < L + 5:
            continue
        s0 = n - L; seg = b[s0:]; hs, ls = t5__swings(seg, 3)
        if len(hs) < 2 or len(ls) < 2 or len(hs) + len(ls) < 5:
            continue
        ku, cu = t5__fit([(i, seg[i]["high"]) for i in hs]); kl, cl = t5__fit([(i, seg[i]["low"]) for i in ls])
        if not (ku > 0 and kl > ku):
            continue
        w0 = (ku * 0 + cu) - (kl * 0 + cl); w1 = (ku * (L - 1) + cu) - (kl * (L - 1) + cl)
        if not (w0 > 0 and 0 < w1 <= 0.7 * w0) or ku * (L - 1) < 2 * a:
            continue
        if max(abs(seg[i]["high"] - (ku * i + cu)) for i in hs) > 0.5 * a or max(abs(seg[i]["low"] - (kl * i + cl)) for i in ls) > 0.5 * a:
            continue
        lo_now_ = kl * (L - 1) + cl; up_now_ = ku * (L - 1) + cu
        if not (lo_now_ - 2 * a <= seg[-1]["close"] <= up_now_ + 0.5 * a):
            continue
        half = L // 2; v1 = sum(x["volume"] for x in seg[:half]) / half; v2 = sum(x["volume"] for x in seg[half:]) / (L - half)
        if v2 >= v1:
            continue
        best = (L, s0, ku, cu, kl, cl, hs, ls, v2 < v1, v2 / v1 if v1 else None, w0, w1); break
    if not best:
        return t5__out({"认出来了": "没有"}, "上升楔形：最近 30~80 天里认不出——要高点低点都在抬高、下面那条线比上面那条陡、两条线越走越近，而且至少碰线 5 次。这只票现在不像。现在没有这个提醒。",
                    "No rising wedge in the last 30-80 days.")
    L, s0, ku, cu, kl, cl, hs, ls, vdown, vr, w0, w1 = best
    up_now = ku * (L - 1) + cu; lo_now = kl * (L - 1) + cl; trig = lo_now - 0.3 * a; inval = up_now + 0.5 * a
    seg = b[s0:]; lastH = max(seg[i]["high"] for i in hs[-1:]); st = lastH + 0.3 * a
    first_low = seg[ls[0]]["low"]; start = seg[0]["low"]
    t = b[-1]; v50 = t5__vavg(b, 50, n - 1); broke = t["close"] < trig; volok = v50 > 0 and t["volume"] >= 1.2 * v50
    two_up = n >= 2 and all(b[k]["close"] > (ku * (k - s0) + cu) + 0.5 * a for k in (n - 2, n - 1))
    nums = {"认出来了": "上升楔形", "看了几天": L, "从哪天起": t5__date(b, s0), "上轨现在在": t5_r2(up_now), "下轨现在在": t5_r2(lo_now), "碰线几次": len(hs) + len(ls),
            "宽度从起点收窄到": "%s%%" % t5_r2(w1 / w0 * 100), "后一半的量比前一半少": vdown, "算成立要收盘跌破": t5_r2(trig), "作废（连续两天收盘站上）": t5_r2(inval),
            "想空的参考：止损（最后一个高点上方 0.3 ATR）": t5_r2(st), "想空的参考：第一目标（楔形里第一个明显低点）": t5_r2(first_low), "第二目标（楔形起点）": t5_r2(start)}
    if two_up:
        nums["状态"] = "作废"
        return t5__out(nums, "上升楔形：最近两天收盘都站上了上轨 0.5 个 ATR（%s），照形态库算作废。这个提醒取消。" % t5__usd(inval), "Rising wedge invalidated (two closes above %s)." % t5__usd(inval))
    if broke:
        nums["状态"] = "今天跌破下轨" + ("（放量）" if volok else "（量没放出来，弱一点）")
        zh = "上升楔形：最近 %d 天高点低点都在抬高、两条线越走越近（宽度收窄到起点的 %s%%%s）。今天收盘 %s 跌破了下轨（%s）0.3 个 ATR%s，算成立。拿着多单的：这是涨势末段的提醒，照这个办法该走。想空的参考：止损 %s，第一目标 %s，第二目标 %s。这样形态我们没试过，是经验。" % (
            L, t5_r2(w1 / w0 * 100), "，量也越来越小" if vdown else "", t5__usd(t["close"]), t5__usd(lo_now), "、放量" if volok else "（形态库要放量，这次量没放出来，弱一点）", t5__usd(st), t5__usd(first_low), t5__usd(start))
    else:
        nums["状态"] = "还没跌破下轨"
        zh = "上升楔形：认出来了，还没成立。最近 %d 天（从 %s 起）高点低点都在抬高，但下面那条线更陡，两条线越走越近（宽度收窄到起点的 %s%%%s）。上轨现在约 %s，下轨约 %s，现价 %s。收盘跌破 %s（下轨下方 0.3 个 ATR，最好放量）才算成立；连续两天收盘站上 %s 就作废。拿着多单的：现在别加仓，跌破下轨时走。这样形态我们没试过，是经验。" % (
            L, t5__date(b, s0), t5_r2(w1 / w0 * 100), "，量也越来越小" if vdown else "，不过量没有缩", t5__usd(up_now), t5__usd(lo_now), t5__usd(last), t5__usd(trig), t5__usd(inval))
    en = "Rising wedge over %d days: upper line %s, lower line %s; confirmed on a close below %s; invalidated by two closes above %s. For longs: exit on the break." % (L, t5__usd(up_now), t5__usd(lo_now), t5__usd(trig), t5__usd(inval))
    return t5__out(nums, zh, en)


# ---------------------------------------------------------------- 7. 旗形
def t5_pat_flag(ctx):
    """旗形（上涨中继为主；熊市旗形只认出来、给关键位置，做空计划去做空那一类）。形态库没有这一行，照工具箱第九节：旗的上沿（做多）或下沿（做空）；急涨或急跌之后的短暂横盘；横太久的不是旗。
    补的写法（行内惯例，写明）：旗杆 = 15 根以内涨了至少 15% 且至少 4 个 ATR；旗面 = 旗杆之后 5~20 根，回撤不超过旗杆的一半，旗面里的均量比旗杆小；
    买点 = 收盘突破旗面的最高价（放量更好）；止损 = 旗面最低价下方 0.25 ATR；目标 = 旗杆高度从突破点往上量（最弱的一种目标）。
    熊市旗形反过来：旗杆跌 15% 以上，旗面反弹不超过旗杆的一半，下沿 = 旗面最低价。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b)
    for fl in range(5, 21):                     # 旗面多长（最后 fl 根，含今天）
        f0 = n - fl; flag = b[f0:]; pole_end = f0 - 1
        if pole_end < 20:
            break
        for pl in range(3, 16):
            p0 = pole_end - pl
            if p0 < 0:
                break
            lo, hi = b[p0]["low"], b[pole_end]["high"]; up = hi / lo - 1 if lo > 0 else 0
            plo, phi = b[pole_end]["low"], b[p0]["high"]; dn = 1 - plo / phi if phi > 0 else 0
            fhi = max(x["high"] for x in flag[:-1]) if fl > 1 else flag[0]["high"]; flo = min(x["low"] for x in flag[:-1]) if fl > 1 else flag[0]["low"]
            pv = sum(x["volume"] for x in b[p0:pole_end + 1]) / (pl + 1); fv = sum(x["volume"] for x in flag) / fl
            if up >= 0.15 and hi - lo >= 4 * a and hi == max(x["high"] for x in b[p0:pole_end + 1]) and fhi <= hi * 1.01 and (hi - flo) <= 0.5 * (hi - lo) and fv < pv:
                t = b[-1]; v50 = t5__vavg(b, 50, n - 1); broke = t["close"] > fhi; st = flo - 0.25 * a; tgt = fhi + (hi - lo)
                e = t["close"] if broke else fhi; num, szh = t5__size(ctx, e, st)
                nums = {"认出来了": "上涨旗形" + ("（今天突破）" if broke else "（等突破）"), "旗杆": {"从": t5__date(b, p0), "到": t5__date(b, pole_end), "低": t5_r2(lo), "高": t5_r2(hi), "涨了": "%s%%" % t5_r2(up * 100)},
                        "旗面": {"走了几天": fl, "上沿（买点）": t5_r2(fhi), "下沿": t5_r2(flo), "回撤了旗杆的": "%s%%" % t5_r2((hi - flo) / (hi - lo) * 100)},
                        "旗面均量是旗杆的几倍": t5_r2(fv / pv), "止损（旗面最低下方 0.25 ATR）": t5_r2(st), "旗杆高度往上量的目标": t5_r2(tgt)}
                nums.update(num)
                if broke:
                    zh = "上涨旗形：%s 到 %s 急涨了 %s%%（旗杆 %s → %s），之后横了 %d 天、回撤了旗杆的 %s%%、量缩了。今天收盘 %s 突破了旗面上沿 %s%s。买：止损 %s（旗面最低下方 0.25 个 ATR），目标 %s（旗杆高度往上量，最弱的一种目标）。上涨旗形我们没试过，是经验。%s" % (
                        t5__date(b, p0), t5__date(b, pole_end), t5_r2(up * 100), t5__usd(lo), t5__usd(hi), fl - 1, t5_r2((hi - flo) / (hi - lo) * 100), t5__usd(t["close"]), t5__usd(fhi), "，放量" if v50 and t["volume"] >= 1.4 * v50 else "（量没放出来，弱一点）", t5__usd(st), t5__usd(tgt), szh)
                else:
                    zh = "上涨旗形：认出来了，还没突破。%s 到 %s 急涨了 %s%%（%s → %s），之后横了 %d 天，旗面在 %s 到 %s 之间，回撤了旗杆的 %s%%，量是旗杆时的 %s 倍。买点：收盘突破旗面上沿 %s（放量更好）；止损 %s；目标 %s（最弱的一种目标）。再横超过 4 周就不算旗了；收盘跌破 %s 也作废。上涨旗形我们没试过，是经验。%s" % (
                        t5__date(b, p0), t5__date(b, pole_end), t5_r2(up * 100), t5__usd(lo), t5__usd(hi), fl, t5__usd(flo), t5__usd(fhi), t5_r2((hi - flo) / (hi - lo) * 100), t5_r2(fv / pv), t5__usd(fhi), t5__usd(st), t5__usd(tgt), t5__usd(flo), szh)
                en = "Bull flag: pole %s to %s (+%s%%), flag %s-%s for %d days. Buy a close above %s; stop %s; target %s.%s" % (t5__usd(lo), t5__usd(hi), t5_r2(up * 100), t5__usd(flo), t5__usd(fhi), fl, t5__usd(fhi), t5__usd(st), t5__usd(tgt), " Breakout today." if broke else "")
                return t5__out(nums, zh, en)
            if dn >= 0.15 and phi - plo >= 4 * a and plo == min(x["low"] for x in b[p0:pole_end + 1]) and flo >= plo * 0.99 and (fhi - plo) <= 0.5 * (phi - plo) and fv < pv:
                t = b[-1]; broke = t["close"] < flo
                nums = {"认出来了": "熊市旗形" + ("（今天跌破下沿）" if broke else "（还在旗面里）"), "旗杆": {"从": t5__date(b, p0), "到": t5__date(b, pole_end), "高": t5_r2(phi), "低": t5_r2(plo), "跌了": "%s%%" % t5_r2(dn * 100)},
                        "旗面": {"走了几天": fl, "上沿": t5_r2(fhi), "下沿（跌破才算）": t5_r2(flo)}}
                zh = "熊市旗形：%s 到 %s 急跌了 %s%%（%s → %s），之后反弹横了 %d 天，旗面在 %s 到 %s 之间。%s拿着多单的：这是急跌后的弱反弹，别在这里抄底加仓。熊市旗形下破我们试过·没试出；要做空的计划去问做空那一类。" % (
                    t5__date(b, p0), t5__date(b, pole_end), t5_r2(dn * 100), t5__usd(phi), t5__usd(plo), fl, t5__usd(flo), t5__usd(fhi), "今天收盘 %s 跌破了下沿 %s。" % (t5__usd(t["close"]), t5__usd(flo)) if broke else "收盘跌破下沿 %s 才算下破。" % t5__usd(flo))
                return t5__out(nums, zh, "Bear flag: pole %s to %s (-%s%%), flag %s-%s. A close below %s is the break; short plans are in the short-selling tools." % (t5__usd(phi), t5__usd(plo), t5_r2(dn * 100), t5__usd(flo), t5__usd(fhi), t5__usd(flo)))
    return t5__out({"认出来了": "没有"}, "旗形：最近认不出——要先在 15 天内急涨（或急跌）至少 15%%、而且至少 4 个 ATR（这只票一个 ATR 约 %s），之后横 5~20 天、回撤不超过一半、量缩。这只票现在不像。用不上这样工具。" % t5__usd(a),
                "No flag: needs a 15%+ (and 4+ ATR) move within 15 days followed by a 5-20 day tight, low-volume pause.")


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第九节「我们」那一栏）
t5_TOOLS_EXT = {
    "pat_box":        (t5_pat_box, "箱体 / 平台突破", ["箱体突破", "平台突破", "箱体", "平台", "达瓦斯箱体", "darvas"], "形态", "试过·站住：突破后等回踩，两段时间每笔平均都是正的"),
    "pat_cup":        (t5_pat_cup, "杯柄", ["杯柄形态", "杯子", "cup and handle", "带柄杯"], "形态", "没试过"),
    "pat_bottom":     (t5_pat_bottom, "双底 / 头肩底", ["双底", "头肩底", "W底", "W 底", "倒头肩"], "形态", "没试过"),
    "pat_upthrust":   (t5_pat_upthrust, "顶部假突破（上冲回落）", ["顶部假突破", "上冲回落", "假突破", "upthrust", "冲高回落"], "形态", "试过：四种顶部形态里只有它两段时间都比随便挑日子做空好；做空本身仍然只在长熊里赚过"),
    "pat_top":        (t5_pat_top, "三重顶 / 头肩顶 / 双顶", ["三重顶", "头肩顶", "双顶", "M头", "M 头", "颈线"], "形态", "试过·没试出：照着做空和随便挑日子做空分不开；个股上只当多单减仓的提醒"),
    "pat_wedge":      (t5_pat_wedge, "上升楔形", ["楔形", "上升楔形", "rising wedge"], "形态", "没试过"),
    "pat_flag":       (t5_pat_flag, "旗形", ["旗形", "上涨旗形", "熊市旗形", "旗形整理", "flag"], "形态", "熊市旗形下破：试过·没试出；上涨旗形：没试过"),
}


# ======================================================================
# tools_short（probe/工具算_1213/tools_short.py）
# ======================================================================
# -*- coding: utf-8 -*-
"""工具箱第八节「做空专用」7 样的计算器（跑批-4 · 2026-12-13 · 《1064》）。

接法：tool_calc.py 会自动把这里的 TOOLS_EXT 并进去；类别都是「做空」，side 自动是 short。
每个函数只用最后一根已经走完的日线及以前的数。价位、股数全部按做空算：止损在上面，目标在下面。
股数 = 本金 × 一笔最多亏的百分比 ÷（止损 − 进场）；本金没给就请用户给。
每段「中文」第一句都是做空的风险（toolbox.md 第八节的规矩），并提一句也可以用板块或指数 ETF。

用到的参数（都从 p 里取，可不传）：
  sector_returns  挑最弱的板块空才用：{"XLE": -12.3, "XLF": -4.1, ...} 各板块 ETF 过去三个月涨跌（%），平台给不了时由用户提供。
"""

t6_RISK = "先说风险：个股破位以后多数会 V 形涨回来，还有财报、消息跳空，空单可能一夜亏过止损；也可以改用板块或指数 ETF 来空。"
t6_RISK_EN = "Risk first: most single-stock breakdowns snap back, and earnings or news gaps can jump past your stop; consider a sector or index ETF instead."


# ---------------------------------------------------------------- 小工具
def t6_r2(x):
    return None if x is None else round(float(x), 2)


def t6__usd(x):
    return "${:,.2f}".format(x)


def t6__sma(c, n, i=None):
    i = len(c) - 1 if i is None else i
    return sum(c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def t6__vol_avg(bars, n, end=None):
    """end（不含）以前 n 根的平均量。"""
    end = len(bars) if end is None else end
    v = [b.get("volume") or 0 for b in bars[max(0, end - n):end]]
    return sum(v) / len(v) if v and sum(v) > 0 else None


def t6__size(ctx, entry, stop):
    """做空的股数。返回 (数字, 中文, 英文)。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = stop - entry
    if d <= 0:
        return {}, "", ""
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把能空多少股算给你（规矩：一笔最多亏本金的 %s%%）。" % rp, \
            "Tell me your account size and I will size the short from this stop distance (risk at most %s%% per trade)." % rp
    n = int(cap * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    num = {"本金": cap, "一笔最多亏": t6_r2(cap * rp / 100.0), "每股风险": t6_r2(d), "按风险算的股数": n, "本金最多够空": afford, "建议空的股数": n2,
           "占本金": t6_r2(n2 * entry / cap * 100) if cap else None}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）算：每股风险 %s，空 %s 股，约占本金 %s%%。" % (t6__usd(cap), rp, t6__usd(cap * rp / 100.0), t6__usd(d), n2, num["占本金"])
    en = "With %s and %s%% risk (%s): risk per share %s, short %s shares (about %s%% of the account)." % (t6__usd(cap), rp, t6__usd(cap * rp / 100.0), t6__usd(d), n2, num["占本金"])
    if n > afford:
        zh += "（按风险能空 %s 股，但按本金只够 %s 股，以本金为准。）" % (n, afford)
    return num, zh, en


def t6__index_state(ctx, n=200):
    """大盘（SPY）收盘在 n 日线上 / 下；没给大盘数据返回 None。"""
    idx = ctx.get("index") or []
    if len(idx) < n:
        return None, None, None
    c = [b["close"] for b in idx]; m = t6__sma(c, n)
    return c[-1] < m, t6_r2(c[-1]), t6_r2(m)


def t6__idx_text(weak, last, m, n, need_weak=True):
    if weak is None:
        return "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘在走弱。"
    if weak:
        return "大盘这一条满足：SPY 收盘 %s 在 %d 日线 %s 下方。" % (t6__usd(last), n, t6__usd(m))
    return "大盘这一条不满足：SPY 收盘 %s 还在 %d 日线 %s 上方，大盘没走弱%s。" % (t6__usd(last), n, t6__usd(m), "，这时候空个股更容易被拉回来" if need_weak else "")


def t6__out(num, zh, en):
    return {"算出来的": num, "中文": t6_RISK + zh, "English": t6_RISK_EN + " " + en}


# ---------------------------------------------------------------- 1. 第四阶段才空
def t6_short_stage4(ctx):
    """温斯坦第四阶段：周收盘在 30 周线下方，而且 30 周线已经掉头向下；大盘也在走弱（SPY 在 30 周线下）。
    进场：条件都满足时按最后收盘空；止损放在 30 周线上方半个 ATR（价格重新站回 30 周线就说明认错）。"""
    K = ctx["K"]; w = K._weekly(ctx["daily_all"])
    if len(w) < 35:
        return t6__out({"周线有几根": len(w)}, "第四阶段才空：要 35 周以上的周线才能算 30 周线，这只票现在只有 %d 周，没法用。" % len(w),
                    "Stage-4 short: needs at least 35 weekly bars; only %d available." % len(w))
    wc = [b["close"] for b in w]; m = t6__sma(wc, 30); m1 = t6__sma(wc, 30, len(wc) - 2); m4 = t6__sma(wc, 30, len(wc) - 5)
    below = wc[-1] < m; down = m < m1 and m < m4
    iw = ctx.get("index") or []; iweak = None; im = None; ic = None
    if iw:
        iww = K._weekly(iw)
        if len(iww) >= 30:
            ic = iww[-1]["close"]; im = t6__sma([b["close"] for b in iww], 30); iweak = ic < im
    a = ctx["atr"]; e = ctx["last"]; st = m + 0.5 * a
    num = {"周收盘": t6_r2(wc[-1]), "30 周线": t6_r2(m), "30 周线 1 周前": t6_r2(m1), "30 周线 4 周前": t6_r2(m4), "周收盘在 30 周线下": below, "30 周线在往下走": down,
           "大盘在 30 周线下": iweak, "SPY 周收盘": t6_r2(ic), "SPY 30 周线": t6_r2(im)}
    if iweak is None:
        itxt = "大盘这一条没法看：平台没有给大盘（SPY）的日线，要自己确认大盘也在走弱。"
    else:
        itxt = ("大盘 SPY 周收盘 %s 在 30 周线 %s 下方，大盘也在走弱。" % (t6__usd(ic), t6__usd(im))) if iweak else ("大盘 SPY 周收盘 %s 还在 30 周线 %s 上方，大盘没走弱，这一条不满足。" % (t6__usd(ic), t6__usd(im)))
    far = below and (m - e) / m > 0.15
    if below and down and far:
        z1 = m * 0.95; sz, szh, sen = t6__size(ctx, z1, st); num.update({"离 30 周线": "%s%%" % t6_r2((m - e) / m * 100), "等反弹空的区间": [t6_r2(z1), t6_r2(m)], "止损（30 周线上方半个 ATR）": t6_r2(st)}); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s但现价已经在 30 周线下方 %s%%，跌得太远了，这时候追空止损要放得很远、很容易碰上反弹。照温斯坦的做法，等它反弹到 30 周线下方一点（%s 到 %s）、过不去再空，止损放在 30 周线上方半个 ATR，也就是 %s。30 周线每周会动，到时按新的位置算；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            t6__usd(wc[-1]), t6__usd(m), t6__usd(m4), itxt, t6_r2((m - e) / m * 100), t6__usd(z1), t6__usd(m), t6__usd(st), szh)
        en = "Stage-4 short: in stage 4 (weekly close %s below a falling 30-week line %s), but price is %s%% below the line. Wait for a rally into %s-%s and short there, stop %s. %s" % (t6__usd(wc[-1]), t6__usd(m), t6_r2((m - e) / m * 100), t6__usd(z1), t6__usd(m), t6__usd(st), sen)
        return t6__out(num, zh, en)
    if below and down:
        num.update({"进场价（最后收盘）": t6_r2(e), "止损（30 周线上方半个 ATR）": t6_r2(st), "止损距离": "%s%%" % t6_r2((st - e) / e * 100)})
        sz, szh, sen = t6__size(ctx, e, st); num.update(sz)
        zh = "第四阶段才空：周收盘 %s 在 30 周线 %s 下方，30 周线已经往下走（4 周前 %s），这只票在第四阶段。%s按最后收盘 %s 空，止损放在 30 周线上方半个 ATR，也就是 %s（离进场 %s%%）；周收盘重新站回 30 周线就认错。30 周线每周会动，每周收盘后看一眼新的位置；周线按到最后一根日线为止算，本周没走完的以周五收盘为准。%s" % (
            t6__usd(wc[-1]), t6__usd(m), t6__usd(m4), itxt, t6__usd(e), t6__usd(st), t6_r2((st - e) / e * 100), szh)
        en = "Stage-4 short: weekly close %s is below a falling 30-week average %s. Short at %s, stop %s (half an ATR above the 30-week line). %s" % (t6__usd(wc[-1]), t6__usd(m), t6__usd(e), t6__usd(st), sen)
    else:
        why = []
        if not below:
            why.append("周收盘 %s 还在 30 周线 %s 上方" % (t6__usd(wc[-1]), t6__usd(m)))
        if not down:
            why.append("30 周线还没掉头向下（现在 %s，1 周前 %s，4 周前 %s）" % (t6__usd(m), t6__usd(m1), t6__usd(m4)))
        zh = "第四阶段才空：现在还不是第四阶段——%s。要等周收盘跌破 30 周线（现在在 %s），而且这条线已经往下走，才谈空。%s" % ("；".join(why), t6__usd(m), itxt)
        en = "Stage-4 short: not in stage 4 yet (weekly close %s vs 30-week %s; line falling: %s). Wait for a weekly close below a falling 30-week line." % (t6__usd(wc[-1]), t6__usd(m), down)
    return t6__out(num, zh, en)


# ---------------------------------------------------------------- 2. 头肩顶跌破后反抽
def t6__hs_top(ctx):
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


def t6_short_hs_retest(ctx):
    """跌破颈线后反弹回颈线附近、过不去再空。进场区：颈线下方 0.25 个 ATR 到颈线；止损：颈线上方 1 个 ATR 和右肩之间取低的那个；
    目标：颈线往下量一个头的高度。前提：头部比一年前高三成以上（前面涨了很久）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; t = len(b) - 1; s = t6__hs_top(ctx)
    if not s:
        return t6__out({}, "头肩顶跌破后反抽：最近半年里认不出头肩顶（要三个高点、中间最高、两肩差不多高，右肩在最近半年里），这只票现在用不上这样工具。",
                    "Head-and-shoulders retest short: no head-and-shoulders top found in the past year.")
    neck = s["neck"]; tgt = neck - s["head"]; d = lambda i: b[i]["date"][:10]
    pre = b[max(0, s["h"] - 250)]["close"]; long_run = s["H"] >= 1.3 * pre
    brk = [i for i in range(s["r"] + 1, t + 1) if b[i]["close"] < neck]
    num = {"左肩": {"日期": d(s["l"]), "价": t6_r2(s["L"])}, "头": {"日期": d(s["h"]), "价": t6_r2(s["H"])}, "右肩": {"日期": d(s["r"]), "价": t6_r2(s["R"])},
           "颈线": t6_r2(neck), "量出来的目标": t6_r2(tgt), "前面涨了很久（头比一年前高三成以上）": long_run}
    head = "头肩顶跌破后反抽：左肩 %s（%s）、头 %s（%s）、右肩 %s（%s），颈线约 %s。" % (t6__usd(s["L"]), d(s["l"]), t6__usd(s["H"]), d(s["h"]), t6__usd(s["R"]), d(s["r"]), t6__usd(neck))
    if not long_run:
        chg = (s["H"] / pre - 1) * 100
        head += "注意：头部%s，前面没有涨很久，这个头肩顶的分量不够。" % ("比一年前只高了 %s%%" % t6_r2(chg) if chg >= 0 else "比一年前还低 %s%%" % t6_r2(-chg))
    if not brk:
        zh = head + "现在收盘 %s 还没跌破颈线，先不空。等收盘跌破 %s，再等它反弹回颈线附近、过不去时空。" % (t6__usd(last), t6__usd(neck))
        return t6__out(num, zh, "H&S retest short: neckline %s not broken yet (close %s). Wait for a break, then a failed rally back to the neckline." % (t6__usd(neck), t6__usd(last)))
    i0 = brk[0]; lo = min(x["low"] for x in b[i0:t + 1]); st = min(neck + a, s["R"]); z1, z2 = neck - 0.25 * a, neck
    num.update({"跌破颈线那天": d(i0), "跌破以后的最低": t6_r2(lo), "反抽空的区间": [t6_r2(z1), t6_r2(z2)], "止损": t6_r2(st)})
    if last > neck + 0.5 * a:
        zh = head + "%s 收盘跌破过颈线，但现在 %s 已经站回颈线上方，跌破失败了，这个形态作废，不空。" % (d(i0), t6__usd(last))
        return t6__out(num, zh, "H&S retest short: the neckline break on %s failed; price %s is back above it. Pattern void." % (d(i0), t6__usd(last)))
    today = b[t]; at_neck = today["high"] >= z1 and today["close"] < neck
    if at_neck:
        sz, szh, sen = t6__size(ctx, last, st); num.update(sz); num["今天算不算反抽到颈线没过去"] = True
        zh = head + "%s 跌破颈线，今天反弹最高到 %s、收在 %s，碰到颈线没站上去，就是要等的反抽。按收盘 %s 空，止损 %s，目标 %s（颈线往下量一个头的高度）。%s" % (
            d(i0), t6__usd(today["high"]), t6__usd(last), t6__usd(last), t6__usd(st), t6__usd(tgt), szh)
        return t6__out(num, zh, "H&S retest short: broke the neckline on %s and today failed at it. Short %s, stop %s, target %s. %s" % (d(i0), t6__usd(last), t6__usd(st), t6__usd(tgt), sen))
    num["今天算不算反抽到颈线没过去"] = False
    if (neck - last) / neck > 0.15:
        zh = head + "%s 收盘跌破颈线，现价 %s 已经在颈线下方 %s%%，跌远了，回抽到颈线的机会不大，这一回不用这样工具了；要空得换别的办法（比如反弹到下行的 50 日线）。" % (d(i0), t6__usd(last), t6_r2((neck - last) / neck * 100))
        return t6__out(num, zh, "H&S retest short: price %s is already %s%% below the neckline %s; a retest is unlikely." % (t6__usd(last), t6_r2((neck - last) / neck * 100), t6__usd(neck)))
    sz, szh, sen = t6__size(ctx, z2 - 0.1 * a, st); num.update(sz)
    zh = head + "%s 收盘跌破颈线，现价 %s 在颈线下方 %s%%。不追着空，等它反弹到 %s 到 %s 这一段、收不上颈线时再空，止损 %s，目标 %s。%s" % (
        d(i0), t6__usd(last), t6_r2((neck - last) / neck * 100), t6__usd(z1), t6__usd(z2), t6__usd(st), t6__usd(tgt), szh)
    return t6__out(num, zh, "H&S retest short: neckline %s broke on %s. Wait for a rally into %s-%s that fails; stop %s, target %s." % (t6__usd(neck), d(i0), t6__usd(z1), t6__usd(z2), t6__usd(st), t6__usd(tgt)))


# ---------------------------------------------------------------- 3. 反弹到下行的 50 日线
def t6_short_ma50_rally(ctx):
    """已经跌破 50 日线、50 日线向下（比 10 天前低），缩量反弹回来碰线（最高到线下方 0.25 个 ATR 以内）、收阴而且收在线下。
    进场：收盘空；止损：50 日线和今天最高价里高的那个，再加 0.5 个 ATR。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1
    m = t6__sma(c, 50); m10 = t6__sma(c, 50, t - 10)
    if m is None or m10 is None:
        return t6__out({}, "反弹到下行的 50 日线：日线不够 60 根，算不了 50 日线。", "50-day rally short: not enough history.")
    down = m < m10; broke = any(c[i] < t6__sma(c, 50, i) for i in range(t - 40, t + 1) if t6__sma(c, 50, i))
    today = b[t]; touch = today["high"] >= m - 0.25 * a; red = today["close"] < today["open"] and today["close"] < m
    v5 = t6__vol_avg(b, 5, t + 1); v50 = t6__vol_avg(b, 50, t - 4); quiet = (v5 is not None and v50 is not None and v5 < v50)
    num = {"50 日线": t6_r2(m), "10 天前的 50 日线": t6_r2(m10), "50 日线向下": down, "最近两个月收盘跌破过 50 日线": broke, "今天最高": t6_r2(today["high"]),
           "今天收盘": t6_r2(today["close"]), "碰到线（最高到线下 0.25 个 ATR 以内）": touch, "收阴而且收在线下": red, "最近 5 天比之前 50 天缩量": quiet}
    if not down or not broke:
        zh = "反弹到下行的 50 日线：前提不满足——%s。这样工具只在已经跌破、而且 50 日线往下走的票上用。" % (
            "50 日线还在往上走（现在 %s，10 天前 %s）" % (t6__usd(m), t6__usd(m10)) if not down else "最近两个月收盘没跌破过 50 日线")
        return t6__out(num, zh, "50-day rally short: preconditions not met (line falling: %s, broke below: %s)." % (down, broke))
    if c[-1] > m:
        zh = "反弹到下行的 50 日线：今天收盘 %s 已经站上 50 日线 %s，反弹过了线，不是要等的样子，不空。" % (t6__usd(c[-1]), t6__usd(m))
        return t6__out(num, zh, "50-day rally short: price closed above the 50-day line; no short.")
    if touch and red:
        st = max(m, today["high"]) + 0.5 * a; sz, szh, sen = t6__size(ctx, c[-1], st); num.update({"进场价": t6_r2(c[-1]), "止损": t6_r2(st)}); num.update(sz)
        zh = "反弹到下行的 50 日线：50 日线 %s 在往下走（10 天前 %s），今天反弹最高 %s 碰到线、收阴收在 %s。%s按收盘 %s 空，止损 %s（线和今天最高里高的那个再加半个 ATR）。%s" % (
            t6__usd(m), t6__usd(m10), t6__usd(today["high"]), t6__usd(c[-1]), "" if quiet else "注意：这次反弹没有缩量（最近 5 天比之前放量），分量差一点。", t6__usd(c[-1]), t6__usd(st), szh)
        return t6__out(num, zh, "50-day rally short: today tagged the falling 50-day line %s and closed red at %s. Short %s, stop %s. %s" % (t6__usd(m), t6__usd(c[-1]), t6__usd(c[-1]), t6__usd(st), sen))
    st = m + 0.5 * a
    zh = "反弹到下行的 50 日线：前提满足（50 日线 %s 往下走，之前跌破过），但今天%s。等它缩量反弹到 %s 附近、当天收阴收在线下再空，止损大约放在 %s（线上方半个 ATR，到时按当天最高价再调）。现价离线 %s%%。" % (
        t6__usd(m), "最高 %s 没碰到线" % t6__usd(today["high"]) if not touch else "碰到了线但没收阴", t6__usd(m), t6__usd(st), t6_r2((m - c[-1]) / c[-1] * 100))
    return t6__out(num, zh, "50-day rally short: set-up valid; wait for a quiet rally into %s that closes red below it. Stop about %s." % (t6__usd(m), t6__usd(st)))


# ---------------------------------------------------------------- 4. 熊市旗形下破
def t6_short_bear_flag(ctx):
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
            pv = t6__vol_avg(b, 10, end - n + 1); fv = t6__vol_avg(b, n, end + 1)
            if pv and fv and fv >= pv:
                continue
            best = dict(n=n, end=end, ftop=ftop, fbot=fbot, drop=drop, ptop=ptop, brk_today=brk_today); break
        if best:
            break
    weak, ic, im = t6__index_state(ctx, 50)
    if not best:
        return t6__out({"大盘在 50 日线下": weak}, "熊市旗形下破：最近认不出旗形（要先 10 天内急跌 3 个 ATR 以上，再缩量横 10~20 天、横盘高度不到跌幅一半），这只票现在用不上。" + t6__idx_text(weak, ic, im, 50),
                    "Bear-flag short: no bear flag found (needs a sharp 3-ATR drop then a quiet 10-20 day drift).")
    f = best; trig = f["fbot"] - 0.1 * a; st = f["ftop"] + 0.25 * a; tgt = f["fbot"] - f["drop"]; today = b[t]
    if tgt <= 0.3 * f["fbot"]:
        tgt = None
    v50 = t6__vol_avg(b, 50, t); loud = v50 and (today.get("volume") or 0) >= 1.5 * v50
    num = {"旗杆跌了": t6_r2(f["drop"]), "旗杆是几个 ATR": t6_r2(f["drop"] / a), "横了几天": f["n"], "横盘上沿": t6_r2(f["ftop"]), "横盘下沿": t6_r2(f["fbot"]),
           "挂单价（下沿下方 0.1 个 ATR）": t6_r2(trig), "止损（上沿上方 0.25 个 ATR）": t6_r2(st), "目标（往下量一个旗杆）": t6_r2(tgt) if tgt else "量出来低于下沿的三成，不用", "大盘在 50 日线下": weak}
    if f["brk_today"] and today["close"] < f["fbot"]:
        sz, szh, sen = t6__size(ctx, today["close"], st); num.update(sz); num["今天放量跌破"] = bool(loud)
        zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），然后横了 %d 天（%s 到 %s）。今天收盘 %s 跌破下沿%s。%s按收盘 %s 空，止损 %s，目标 %s。%s" % (
            t6__usd(f["drop"]), t6_r2(f["drop"] / a), f["n"], t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(today["close"]),
            "，而且放量" if loud else "，但量不够（要 50 日均量 1.5 倍以上），分量差一点", t6__idx_text(weak, ic, im, 50), t6__usd(today["close"]), t6__usd(st), t6__usd(tgt) if tgt else "（量出来太低，不用，改看前低）", szh)
        return t6__out(num, zh, "Bear-flag short: broke the flag low %s today. Short %s, stop %s, target %s. %s" % (t6__usd(f["fbot"]), t6__usd(today["close"]), t6__usd(st), t6__usd(tgt) if tgt else "n/a", sen))
    sz, szh, sen = t6__size(ctx, trig, st); num.update(sz)
    zh = "熊市旗形下破：前面急跌了 %s（%s 个 ATR），现在横了 %d 天，横盘在 %s 到 %s。还没跌破。可以在 %s 挂空单（跌破下沿才成交），最好跌破那天放量；止损 %s，目标 %s。%s%s" % (
        t6__usd(f["drop"]), t6_r2(f["drop"] / a), f["n"], t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(trig), t6__usd(st), t6__usd(tgt) if tgt else "（量出来太低，不用，改看前低）", t6__idx_text(weak, ic, im, 50), szh)
    return t6__out(num, zh, "Bear-flag short: flag %s-%s after a %s drop. Sell-stop at %s, stop %s, target %s. %s" % (t6__usd(f["fbot"]), t6__usd(f["ftop"]), t6__usd(f["drop"]), t6__usd(trig), t6__usd(st), t6__usd(tgt) if tgt else "n/a", sen))


# ---------------------------------------------------------------- 5. 假突破诱多后空
def t6_short_upthrust(ctx):
    """今天最高刺穿过去 40~60 天（两三个月）的箱顶，收盘又收回箱顶下方，而且收在全天低位（下面三成）。
    进场：收盘空；止损：今天最高上方 0.25 个 ATR；目标：箱子中轴、箱底。前提：熊市（这只票自己在跌：收盘在 200 日线下，或卡里的日线行情是「下跌」）。"""
    b = ctx["bars"]; a = ctx["atr"]; t = len(b) - 1; c = ctx["closes"]; K = ctx["K"]; today = b[t]
    warn = "提醒：要挑这只票自己在跌的时候做，在涨的时候做是亏的。"
    m200 = t6__sma(c, 200) if len(c) >= 200 else None; reg = K.regime(b)
    falling = (m200 is not None and c[-1] < m200) or reg == "下跌"
    rows = {}; hit = None
    for n in (40, 60):
        box = b[t - n:t]; top = max(x["high"] for x in box); bot = min(x["low"] for x in box)
        rng = today["high"] - today["low"]; lowpart = rng > 0 and today["close"] <= today["low"] + 0.3 * rng
        ok = today["high"] > top and today["close"] < top and lowpart
        rows["看 %d 天" % n] = {"箱顶": t6_r2(top), "箱底": t6_r2(bot), "今天刺穿又收回、收在低位": ok}
        if ok and hit is None:
            hit = (n, top, bot)
    num = {"箱子": rows, "今天最高": t6_r2(today["high"]), "今天收盘": t6_r2(today["close"]), "200 日线": t6_r2(m200), "卡里的日线行情": reg, "这只票自己在跌": falling}
    if not hit:
        top60 = rows["看 60 天"]["箱顶"]
        zh = "假突破诱多后空：今天没有出现（要最高价刺穿两三个月的箱顶 %s，收盘又收回箱顶下面、收在全天低位）。%s这只票现在%s。%s" % (
            t6__usd(top60), "今天最高 %s、收盘 %s。" % (t6__usd(today["high"]), t6__usd(today["close"])), "在跌（收盘在 200 日线下或日线行情是下跌）" if falling else "不是在跌，就算出现也不该做", warn)
        return t6__out(num, zh, "Upthrust short: not triggered today (needs a poke above the %s box top and a close back below near the day's low)." % t6__usd(top60))
    n, top, bot = hit; st = today["high"] + 0.25 * a; mid = (top + bot) / 2
    num.update({"用的箱子": "%d 天" % n, "进场价": t6_r2(c[-1]), "止损": t6_r2(st), "第一目标（中轴）": t6_r2(mid), "第二目标（箱底）": t6_r2(bot)})
    if not falling:
        zh = "假突破诱多后空：今天形态出现了——最高 %s 刺穿 %d 天箱顶 %s，收盘 %s 收回、收在全天低位。但这只票现在不是在跌（收盘在 200 日线 %s 上方，日线行情「%s」），照我们试的结果这时候不该做。%s" % (
            t6__usd(today["high"]), n, t6__usd(top), t6__usd(c[-1]), t6__usd(m200) if m200 else "（数据不够）", reg, warn)
        return t6__out(num, zh, "Upthrust short: the pattern printed today, but the stock is not in a downtrend, so we would not take it.")
    sz, szh, sen = t6__size(ctx, c[-1], st); num.update(sz)
    zh = "假突破诱多后空：今天最高 %s 刺穿了 %d 天的箱顶 %s，收盘 %s 又收回箱顶下面、收在全天低位。这只票自己在跌（%s）。按收盘 %s 空，止损 %s（今天最高上方 0.25 个 ATR），第一目标箱子中轴 %s，第二目标箱底 %s。%s%s工具箱里说这样工具更适合用在板块或指数 ETF 上。" % (
        t6__usd(today["high"]), n, t6__usd(top), t6__usd(c[-1]), "收盘在 200 日线 %s 下方" % t6__usd(m200) if m200 and c[-1] < m200 else "日线行情是下跌", t6__usd(c[-1]), t6__usd(st), t6__usd(mid), t6__usd(bot), szh, warn)
    return t6__out(num, zh, "Upthrust short: poked above the %d-day box top %s and closed back near the low at %s. Short %s, stop %s, targets %s / %s. Only take it when the stock itself is falling. %s" % (
        n, t6__usd(top), t6__usd(c[-1]), t6__usd(c[-1]), t6__usd(st), t6__usd(mid), t6__usd(bot), sen))


# ---------------------------------------------------------------- 6. 挑最弱的板块空
def t6_short_weakest_sector(ctx):
    """要排出过去三个月最弱的板块 ETF，得有十来只板块 ETF 的数；平台只给这一只和大盘，所以只能算这一只：
    过去 63 天涨跌、比 SPY 弱多少、有没有破位（收盘跌破之前 60 天最低）。用户在 p["sector_returns"] 给了各板块三个月涨跌（%），就顺便排一下。"""
    b = ctx["bars"]; c = ctx["closes"]; a = ctx["atr"]; t = len(b) - 1; p = ctx["p"]
    if len(c) < 64:
        return t6__out({}, "挑最弱的板块空：日线不够三个月，算不了。", "Weakest-sector short: not enough history.")
    r3 = (c[-1] / c[-64] - 1) * 100; idx = ctx.get("index") or []; rel = None
    if len(idx) >= 64:
        ir = (idx[-1]["close"] / idx[-64]["close"] - 1) * 100; rel = r3 - ir
    low60 = min(x["low"] for x in b[t - 60:t]); broke = c[-1] < low60
    weak, ic, im = t6__index_state(ctx, 200)
    num = {"这只过去三个月涨跌": "%s%%" % t6_r2(r3), "比 SPY 强弱（百分点）": t6_r2(rel), "之前 60 天最低": t6_r2(low60), "收盘跌破了（破位）": broke, "大盘在 200 日线下": weak}
    rank_txt = ""
    sr = p.get("sector_returns")
    if isinstance(sr, dict) and sr:
        try:
            sym = str(p.get("symbol") or "这只")
            allr = dict({k: float(v) for k, v in sr.items()}); allr.setdefault(sym, r3)
            order = sorted(allr.items(), key=lambda x: x[1]); pos = [k for k, _ in order].index(sym) + 1
            num["板块排名（从最弱数）"] = "%d / %d" % (pos, len(order)); num["最弱的三只"] = [(k, t6_r2(v)) for k, v in order[:3]]
            rank_txt = "按你给的各板块三个月涨跌，这只排倒数第 %d（共 %d 只），最弱的三只是 %s。" % (pos, len(order), "、".join("%s %s%%" % (k, t6_r2(v)) for k, v in order[:3]))
        except Exception:
            rank_txt = ""
    if not rank_txt:
        rank_txt = "要知道它是不是最弱的那个，得有十来只板块 ETF（比如 XLK、XLF、XLE、XLV、XLY、XLP、XLI、XLB、XLU、XLRE、XLC）过去三个月的涨跌来排，平台现在只给这一只，排不了；你可以把各板块的涨跌告诉我，或者只把这一只当参考。"
    head = "挑最弱的板块空：这只过去三个月 %s%%%s。" % (t6_r2(r3), "，比大盘%s %s 个百分点" % ("弱" if rel < 0 else "强", t6_r2(abs(rel))) if rel is not None else "（没有大盘数据，比不了强弱）")
    tail = "提醒：熊市见底的时候，最弱的板块往往反弹最猛。" + t6__idx_text(weak, ic, im, 200)
    if broke:
        st = max(low60 + 0.5 * a, c[-1] + 0.5 * a); sz, szh, sen = t6__size(ctx, c[-1], st); num.update({"进场价": t6_r2(c[-1]), "止损（跌破的那条线上方半个 ATR）": t6_r2(st)}); num.update(sz)
        zh = head + "收盘 %s 跌破了之前 60 天最低 %s，算破位。%s如果它确实是最弱的那个，按收盘 %s 空，止损 %s（重新站回跌破的那条线上方就认错）。%s%s" % (t6__usd(c[-1]), t6__usd(low60), rank_txt, t6__usd(c[-1]), t6__usd(st), szh, tail)
        return t6__out(num, zh, "Weakest-sector short: 3-month return %s%%; broke below the 60-day low %s. Short %s, stop %s. Ranking needs the other sector ETFs. %s" % (t6_r2(r3), t6__usd(low60), t6__usd(c[-1]), t6__usd(st), sen))
    zh = head + "还没破位（之前 60 天最低在 %s，现价 %s），照规矩破位才空。%s%s" % (t6__usd(low60), t6__usd(c[-1]), rank_txt, tail)
    return t6__out(num, zh, "Weakest-sector short: 3-month return %s%%; no breakdown yet (60-day low %s). Ranking needs the other sector ETFs." % (t6_r2(r3), t6__usd(low60)))


# ---------------------------------------------------------------- 7. 最后一个平台失败
def t6__bases(bars, K):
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


def t6_short_last_base(ctx):
    """涨了很久以后的第四、五个平台，突破失败、放量跌回：最近 15 天里收盘站上过最近一个平台的高点，现在收盘又跌回高点下方，
    跌回那天量 ≥ 50 日均量 1.5 倍。进场：收盘空；止损：失败突破的最高价上方 0.25 个 ATR。前提：大盘转弱（SPY 在 50 日线下）。"""
    K = ctx["K"]; allb = ctx["daily_all"][-500:]; a = ctx["atr"]; t = len(allb) - 1; c = [x["close"] for x in allb]; d = lambda i: allb[i]["date"][:10]
    if len(allb) < 120:
        return t6__out({}, "最后一个平台失败：日线不够半年，数不了平台。", "Late-stage base failure: not enough history.")
    done, cur = t6__bases(allb, K); lo = min(x["low"] for x in allb); gain = c[-1] / lo - 1
    weak, ic, im = t6__index_state(ctx, 50)
    num = {"从这段最低点算涨了": "%s%%" % t6_r2(gain * 100), "走完的平台个数": len(done), "各平台": [{"高点日期": d(h), "高点价": t6_r2(H), "突破日期": d(k)} for h, H, k in done[-5:]]}
    if not done:
        return t6__out(num, "最后一个平台失败：从这两年的最低点往后数，还没有走完的平台（回撤 8% 以上、横 5 周以上再突破），谈不上「涨了很久以后的第四五个平台」，用不上。",
                    "Late-stage base failure: no completed bases since the low.")
    h, H, k = done[-1]; nb = len(done)
    recent = [i for i in range(max(k, t - 15), t + 1)]; fail = c[-1] < H and k >= t - 15
    v50 = t6__vol_avg(allb, 50, t); loud = v50 and (allb[t].get("volume") or 0) >= 1.5 * v50
    num.update({"最近一个平台高点": t6_r2(H), "突破那天": d(k), "现在收盘": t6_r2(c[-1]), "突破后又跌回高点下方": fail, "今天放量": bool(loud), "大盘在 50 日线下": weak})
    late = nb >= 4
    lead = "最后一个平台失败：从这段最低点 %s 算已经涨了 %s%%，数下来走完了 %d 个平台，最近一个高点 %s（%s 突破）。" % (t6__usd(lo), t6_r2(gain * 100), nb, t6__usd(H), d(k))
    if not late:
        lead += "现在才第 %d 个，还不到「第四五个」，就算突破失败，也不是这样工具说的那种顶部。" % nb
    if fail:
        hi = max(x["high"] for x in allb[k:t + 1]); st = hi + 0.25 * a; num["失败突破的最高价"] = t6_r2(hi)
        sz, szh, sen = {}, "", ""
        if late and loud:
            num.update({"进场价": t6_r2(c[-1]), "止损": t6_r2(st)}); sz, szh, sen = t6__size(ctx, c[-1], st); num.update(sz)
        zh = lead + "突破以后最高到 %s，现在收盘 %s 又跌回平台高点下方%s。%s%s" % (
            t6__usd(hi), t6__usd(c[-1]), "，今天放量" if loud else "，但今天没放量（要 50 日均量 1.5 倍以上）", t6__idx_text(weak, ic, im, 50),
            ("按收盘 %s 空，止损 %s（失败突破的最高价上方 0.25 个 ATR）。%s" % (t6__usd(c[-1]), t6__usd(st), szh)) if (late and loud) else
            ("先不空：等哪天放量收在平台高点 %s 下方再空，止损放在 %s（失败突破的最高价上方 0.25 个 ATR）。" % (t6__usd(H), t6__usd(st)) if late else ""))
        return t6__out(num, zh, "Late-stage base failure: base #%d high %s broke out on %s and price is back below at %s. %s" % (nb, t6__usd(H), d(k), t6__usd(c[-1]), ("Short %s, stop %s. %s" % (t6__usd(c[-1]), t6__usd(st), sen)) if (late and loud) else ("Wait for a high-volume close below %s; stop %s." % (t6__usd(H), t6__usd(st)) if late else "Too early in the run to call it a top.")))
    if cur:
        ch, CH, clow = cur
        zh = lead + "现在在做第 %d 个平台（高点 %s，%s，回撤到过 %s）。要等它突破 %s 以后又放量跌回下方才算%s。%s" % (
            nb + 1, t6__usd(CH), d(ch), t6__usd(clow), t6__usd(CH), "，那时已经是第 %d 个平台，够得上「涨了很久以后」" % (nb + 1) if nb + 1 >= 4 else "；不过那时才第 %d 个平台，还偏早" % (nb + 1), t6__idx_text(weak, ic, im, 50))
        return t6__out(num, zh, "Late-stage base failure: building base #%d (high %s). Wait for a breakout above it that fails on volume." % (nb + 1, t6__usd(CH)))
    zh = lead + "现价 %s 还在最近一个平台高点上方，没有失败。%s" % (t6__usd(c[-1]), t6__idx_text(weak, ic, im, 50))
    return t6__out(num, zh, "Late-stage base failure: price %s is holding above the last base high %s; no failure." % (t6__usd(c[-1]), t6__usd(H)))


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第八节「我们」那一栏）
t6_TOOLS_EXT = {
    "short_stage4":         (t6_short_stage4, "第四阶段才空", ["第四阶段", "温斯坦做空", "跌破30周线", "stage 4"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_hs_retest":      (t6_short_hs_retest, "头肩顶跌破后反抽", ["头肩顶反抽", "颈线反抽", "头肩顶做空"], "做空", "试过：只在 2008 那样持续的大熊市里赚，其余大多数年份亏"),
    "short_ma50_rally":     (t6_short_ma50_rally, "反弹到下行的 50 日线", ["反弹到50日线", "50日线做空", "下行50日线"], "做空", "试过·没试出"),
    "short_bear_flag":      (t6_short_bear_flag, "熊市旗形下破", ["熊旗", "熊市旗形", "下降旗形"], "做空", "试过·没试出：放在它适用的情况里，两段时间每笔都是亏的"),
    "short_upthrust":       (t6_short_upthrust, "假突破诱多后空", ["假突破做空", "诱多", "上冲回落", "upthrust"], "做空", "试过，次数太少，下不了结论；要挑这只票自己在跌的时候做，在涨的时候做是亏的"),
    "short_weakest_sector": (t6_short_weakest_sector, "挑最弱的板块空", ["最弱板块", "空最弱的板块", "弱势板块做空"], "做空", "试过，次数太少，下不了结论"),
    "short_last_base":      (t6_short_last_base, "最后一个平台失败", ["最后一个平台", "末期平台失败", "第四个平台失败"], "做空", "试过，次数太少，下不了结论"),
}


# ---- 平铺版的 _load_ext：按文件名顺序，把各 tools_*.py 的 TOOLS_EXT 并进 TOOLS（同代号先到先得，和原来一样）
for _k, _v in t1_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t2_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t3_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t4_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t5_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v
for _k, _v in t6_TOOLS_EXT.items():
    if _k not in tc_TOOLS:
        tc_TOOLS[_k] = _v

main = tc_main
TOOLS = tc_TOOLS


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
