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
def r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _vavg(b, n, end):
    """end 那根之前 n 根的均量（不含 end）。"""
    seg = b[max(0, end - n):end]
    return sum(x["volume"] for x in seg) / len(seg) if seg else 0.0


def _size(ctx, entry, stop, frac=1.0):
    """按「一笔最多亏本金的 x%」从进场价和止损算股数。frac：这一笔只买计划的几成（先进一半时传 0.5）。"""
    cap, rp = ctx["capital"], ctx["risk_pct"]; d = abs(entry - stop)
    if not cap:
        return {}, "把本金告诉我，我按这个止损距离把股数算给你（规矩：一笔最多亏本金的 %s%%）。" % rp
    if d <= 0:
        return {}, ""
    n = int(float(cap) * rp / 100.0 / d); afford = int(cap // entry) if entry > 0 else 0; n2 = min(n, afford)
    first = int(n2 * frac)
    num = {"本金": cap, "一笔最多亏": r2(cap * rp / 100.0), "每股风险": r2(d), "整笔股数": n2, "这一笔先买": first, "整笔占本金": "%s%%" % r2(n2 * entry / cap * 100)}
    zh = "按你的本金 %s、一笔最多亏 %s%%（%s）：每股风险 %s，整笔 %s 股（约占本金 %s%%）" % (_usd(cap), rp, _usd(cap * rp / 100.0), _usd(d), n2, r2(n2 * entry / cap * 100))
    zh += "，这一笔先买 %s 股。" % first if frac < 1 else "。"
    if n > afford:
        zh += "（按风险能买 %s 股，但现金只够 %s 股，以现金为准。）" % (n, afford)
    return num, zh


def _swings(b, n):
    """左右各 n 根确认过的摆动高低点（最后 n 根还没确认的不算——那几根以后的数下单时还不知道）。"""
    hs, ls = [], []
    for i in range(n, len(b) - n):
        win = b[i - n:i + n + 1]
        if b[i]["high"] == max(x["high"] for x in win) and all(x["high"] < b[i]["high"] for x in b[i - n:i]):
            hs.append(i)
        if b[i]["low"] == min(x["low"] for x in win) and all(x["low"] > b[i]["low"] for x in b[i - n:i]):
            ls.append(i)
    return hs, ls


def _line(i1, v1, i2, v2, i):
    return v1 + (v2 - v1) * (i - i1) / float(i2 - i1) if i2 != i1 else v1


def _fit(pts):
    """最小二乘直线：pts = [(i, v)]，返回 (斜率, 截距)。"""
    n = float(len(pts)); sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts); sxy = sum(p[0] * p[1] for p in pts); den = n * sxx - sx * sx
    if den == 0:
        return 0.0, sy / n
    k = (n * sxy - sx * sy) / den
    return k, (sy - k * sx) / n


def _date(b, i):
    return b[i]["date"][:10]


def _out(num, zh, en):
    return {"算出来的": num, "中文": zh, "English": en}


# ---------------------------------------------------------------- 1. 箱体 / 平台突破
def _find_box(b, a, n_list):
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


def pat_box(ctx):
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
        bx = _find_box(sub, ctx["K"].atr(sub[:-1], 14), nl)
        if not bx:
            continue
        t = sub[-1]; n, top, bot, nt, nb = bx; aa = ctx["K"].atr(sub[:-1], 14); v50 = _vavg(sub, 50, len(sub) - 1)
        if t["close"] > top + 0.3 * aa and v50 > 0 and t["volume"] >= 1.4 * v50:
            hit = (back, bx, t, t["volume"] / v50, aa)
            break
    bx = _find_box(b, a, nl)
    if hit:
        back, (n, top, bot, nt, nb), t, vx, aa = hit
        after = b[len(b) - back:] if back else []
        fail = any(x["close"] < top for x in after[:3])
        h = top - bot; st1, st15 = top - 1.0 * a, top - 1.5 * a; tgt = top + h; e1 = t["close"]
        num, szh = _size(ctx, e1, st1, 0.5)
        state = "今天" if back == 0 else "%d 个交易日前（%s）" % (back, t["date"][:10])
        nums = {"认出来了": "箱体向上突破", "突破那天": t["date"][:10], "箱子看了几天": n, "箱顶": r2(top), "箱底": r2(bot), "箱高是几个 ATR": r2(h / a),
                "上沿碰了几次": nt, "下沿碰了几次": nb, "突破那天量是 50 日均量的几倍": r2(vx), "突破那天收盘": r2(e1),
                "回踩补仓的位置（上沿）": r2(top), "止损（上沿下方 1 / 1.5 个 ATR）": {"1 倍": r2(st1), "1.5 倍": r2(st15)}, "箱高量出来的目标": r2(tgt),
                "突破后 3 天内跌回上沿（算失败）": fail}
        nums.update(num)
        if fail:
            zh = "箱体突破：%s放量突破了 %d 天的箱子（箱顶 %s、箱底 %s），但之后 3 天里有收盘跌回箱顶下方，照形态库算突破失败。现价 %s。失败的突破不追；收盘再跌回箱子里 0.5 个 ATR（%s）以下，原来进了的就该走。" % (
                state, n, _usd(top), _usd(bot), _usd(last), _usd(top - 0.5 * a))
        else:
            zh = "箱体突破：%s放量（%s 倍 50 日均量）收盘突破了最近 %d 天的箱子，箱顶 %s、箱底 %s（高 %s 个 ATR）。照形态库的做法：突破那天收盘 %s 先进一半；等价格回踩箱顶 %s 附近、收阳再补另一半（我们的默认做法就是只等这个回踩）。止损放在箱顶下方 1 个 ATR %s（松一点 1.5 个 ATR %s）。箱高往上量的目标是 %s（这是最弱的一种目标，只当参考）。突破后 3 天内收盘跌回箱顶下方就算失败。%s" % (
                state, r2(vx), n, _usd(top), _usd(bot), r2(h / a), _usd(e1), _usd(top), _usd(st1), _usd(st15), _usd(tgt), szh)
        en = "Box breakout %s: %d-day box %s-%s; buy half on the breakout close %s, add on a pullback to %s that closes up; stop %s (1 ATR below the top); measured target %s.%s" % (
            "today" if back == 0 else "%d days ago" % back, n, _usd(bot), _usd(top), _usd(e1), _usd(top), _usd(st1), _usd(tgt), " The breakout has failed." if fail else "")
        return _out(nums, zh, en)
    if not bx:
        return _out({"认出来了": "没有"}, "箱体 / 平台：最近 20~60 天里认不出像样的箱子（要上沿、下沿各碰过至少 2 次，箱高在 2~6 个 ATR 之间；这只票一个 ATR 约 %s）。现在用不上这样工具；可以过几天再看。" % _usd(a),
                    "No valid box (needs at least two touches of both edges and a height of 2-6 ATR) in the last 20-60 days.")
    n, top, bot, nt, nb = bx; h = top - bot; trig = top + 0.3 * a; pos = (last - bot) / h
    where = "箱底附近" if pos <= 0.25 else ("箱子中间" if pos < 0.75 else ("箱顶附近" if pos <= 1 else "箱顶上方（还没放量收盘确认）"))
    if last < bot:
        where = "已经跌到箱底下方"
    st1 = top - 1.0 * a; num, szh = _size(ctx, trig, st1, 0.5)
    nums = {"认出来了": "箱体（还没突破）", "箱子看了几天": n, "箱顶": r2(top), "箱底": r2(bot), "箱高是几个 ATR": r2(h / a), "上沿碰了几次": nt, "下沿碰了几次": nb,
            "现价在": where, "算突破要收盘高过": r2(trig), "而且量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * _vavg(b, 50, len(b))),
            "突破后回踩补仓的位置": r2(top), "止损（箱顶下方 1 个 ATR）": r2(st1), "箱底（认错：收盘跌破就不是平台了）": r2(bot), "箱高量出来的目标": r2(top + h)}
    nums.update(num)
    zh = "箱体 / 平台：最近 %d 天在 %s 到 %s 之间来回（上沿碰了 %d 次、下沿 %d 次，箱高 %s 个 ATR），现价 %s 在%s，还没突破。三个关键位置：① 突破——要放量（50 日均量 1.4 倍以上）收盘高过 %s 才算；② 买点——突破后回踩箱顶 %s 收阳（我们默认就等这个回踩）；③ 认错——突破后止损放在箱顶下方 1 个 ATR %s；没突破之前收盘跌破箱底 %s，就不是平台了。现在条件还不满足，要等突破。%s" % (
        n, _usd(bot), _usd(top), nt, nb, r2(h / a), _usd(last), where, _usd(trig), _usd(top), _usd(st1), _usd(bot), szh)
    en = "Box (no breakout yet): %d-day box %s-%s. Breakout needs a close above %s on 1.4x average volume; buy the pullback to %s; stop %s; below %s it is no longer a base." % (n, _usd(bot), _usd(top), _usd(trig), _usd(top), _usd(st1), _usd(bot))
    return _out(nums, zh, en)


# ---------------------------------------------------------------- 2. 杯柄
def pat_cup(ctx):
    """杯柄，照形态库第 6 行：先涨 30% 以上；圆弧形回调 12%~33%（不是 V 形：杯底在杯身中间那一半，而且杯身至少三成的日子收在下半截）；
    右边回到左杯沿附近（差 10% 以内）；柄在杯身上半部、5~20 个交易日、缩量。成立 = 放量（50 日均量 1.4 倍）收盘突破柄的高点；
    失败 = 柄跌到杯身中线下方，或突破后收盘跌回柄的低点下方。计划照第 6 行：追价不超过 5%，止损在柄的低点下方 0.2 ATR、且不超过进场价 8%，目标 = 杯身高度从突破点往上量。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; nb_ = len(b)
    hs, ls = _swings(b, 5); cand = []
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
        return _out({"认出来了": "没有"}, "杯柄：最近一年里认不出杯子——要先涨 30%% 以上，再回调 12%%~33%%，然后右边涨回到左杯沿附近。这只票现在不像（现价 %s）。用不上这样工具。" % _usd(last),
                    "No cup: needs a 30%+ advance, a 12-33% rounded pullback and a recovery to near the left rim within the last year.")
    iL, ib, iR, L, bottom, R, depth, round_ok, pre = cand[-1]
    mid = (L + bottom) / 2.0; hlen = nb_ - 1 - iR
    base = {"左杯沿": r2(L), "左杯沿日期": _date(b, iL), "杯底": r2(bottom), "杯底日期": _date(b, ib), "杯深": "%s%%" % r2(depth * 100), "右杯沿（柄的高点）": r2(R),
            "右杯沿日期": _date(b, iR), "杯身中线": r2(mid), "杯子之前涨了": "%s%%" % r2((L / pre - 1) * 100), "像圆弧（不是 V 形）": round_ok}
    if not round_ok:
        base["认出来了"] = "有杯子的样子，但更像 V 形"
        return _out(base, "杯柄：%s 到 %s 有一个杯子的样子（左杯沿 %s、杯底 %s、深 %s%%），但杯底来得太急、杯身在下半截停留太少，更像 V 形急跌急涨——形态库说这种不算杯。用不上这样工具。" % (
            _date(b, iL), _date(b, iR), _usd(L), _usd(bottom), r2(depth * 100)), "Looks V-shaped rather than a rounded cup; does not qualify.")
    if hlen < 5:
        base.update({"认出来了": "杯身（柄还没出来）", "柄已经走了几天": hlen})
        return _out(base, "杯柄：杯身已经走出来了——左杯沿 %s（%s）、杯底 %s（深 %s%%）、右边涨回到 %s。柄还没出来：要等在 %s 下方小幅缩量回落 5~20 天、低点守在杯身中线 %s 之上，柄才算成形。现在还不能买，过一两周再看。" % (
            _usd(L), _date(b, iL), _usd(bottom), r2(depth * 100), _usd(R), _usd(R), _usd(mid)), "Cup formed; handle not yet (needs 5-20 days of light-volume drift above the cup midpoint %s)." % _usd(mid))
    h = b[iR + 1:]; hlow = min(x["low"] for x in h); hhigh = max([R] + [x["high"] for x in h[:-1]]) if len(h) > 1 else R
    t = b[-1]; v50 = _vavg(b, 50, nb_ - 1); hv = sum(x["volume"] for x in h) / len(h); vbase = _vavg(b, 50, iR + 1)
    base.update({"柄已经走了几天": hlen, "柄的低点": r2(hlow), "柄的高点（买点）": r2(hhigh), "柄里的均量是之前 50 日均量的几倍": r2(hv / vbase) if vbase else None})
    if hlow < mid or hlen > 20:
        base["认出来了"] = "柄坏了"
        why = "柄跌到了杯身中线 %s 下方" % _usd(mid) if hlow < mid else "柄已经走了 %d 天，超过 4 周" % hlen
        return _out(base, "杯柄：杯子是有的（左杯沿 %s、杯底 %s），但%s，形态库算失败。用不上这样工具。" % (_usd(L), _usd(bottom), why), "Cup with a failed handle (%s)." % ("below the midpoint" if hlow < mid else "too long"))
    st = max(hlow - 0.2 * a, hhigh * 0.92); cap5 = hhigh * 1.05; tgt = hhigh + (L - bottom)
    broke = t["close"] > hhigh and v50 > 0 and t["volume"] >= 1.4 * v50
    e = t["close"] if broke else hhigh; num, szh = _size(ctx, e, st)
    base.update({"认出来了": "杯柄" + ("（今天放量突破）" if broke else "（柄已成形，等突破）"), "算突破要收盘高过": r2(hhigh), "量要到": "50 日均量的 1.4 倍（约 %s 股）" % int(1.4 * v50),
                 "追价不超过": r2(cap5), "止损（柄低下方 0.2 ATR，最多 8%）": r2(st), "杯身高度往上量的目标": r2(tgt), "失败：收盘跌回柄的低点下方": r2(hlow)})
    base.update(num)
    if broke:
        zh = "杯柄：今天放量（%s 倍 50 日均量）收盘 %s，突破了柄的高点 %s，照形态库算成立。买：追价不超过 %s（高 5%%）；止损 %s（柄的低点 %s 下方 0.2 个 ATR，最多离进场 8%%）；目标是杯身高度往上量 %s（最弱的一种目标，只当参考）。之后收盘跌回 %s 下方就算失败。%s" % (
            r2(t["volume"] / v50), _usd(t["close"]), _usd(hhigh), _usd(cap5), _usd(st), _usd(hlow), _usd(tgt), _usd(hlow), szh)
    else:
        zh = "杯柄：认出来了，柄已经成形——左杯沿 %s（%s）、杯底 %s（深 %s%%）、柄在 %s 到 %s 之间走了 %d 天%s。现价 %s，还没突破。买点：放量（50 日均量 1.4 倍，约 %s 股）收盘高过柄的高点 %s；追价不超过 %s。止损 %s；目标 %s（最弱的一种目标）。柄跌破杯身中线 %s 就作废。%s" % (
            _usd(L), _date(b, iL), _usd(bottom), r2(depth * 100), _usd(hlow), _usd(hhigh), hlen, "、量是缩的" if vbase and hv < vbase else "（但柄里的量没缩，弱一点）", _usd(last), int(1.4 * v50), _usd(hhigh), _usd(cap5), _usd(st), _usd(tgt), _usd(mid), szh)
    en = "Cup with handle: rim %s, bottom %s, handle %s-%s. Buy a close above %s on 1.4x volume (chase no more than %s); stop %s; target %s.%s" % (
        _usd(L), _usd(bottom), _usd(hlow), _usd(hhigh), _usd(hhigh), _usd(cap5), _usd(st), _usd(tgt), " Breakout today." if broke else "")
    return _out(base, zh, en)


# ---------------------------------------------------------------- 3. 双底 / 头肩底
def pat_bottom(ctx):
    """双底 / 头肩底。形态库没有这一行，照工具箱第九节「关键位置」那格：颈线（突破才算）、右底或右肩低点（认错）；适合跌了很久、恐慌之后的筑底。
    补的写法（行内惯例，写明）：摆动点左右各 5 根；之前从 120 天高点跌了 20% 以上；最低的那个底就是这段时间的最低处、右边的底在最近 60 根内；突破颈线超过 15 根的算已经走完；
    双底 = 两个低点相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两底之间的最高点；
    头肩底 = 三个低点，中间（头）比两边低至少 1 个 ATR，两肩相差不超过 1.5 个 ATR，颈线 = 两个反弹高点连成的线。
    成立 = 收盘高过颈线 0.25 ATR（放量更好）；止损 = 右底 / 右肩低点下方 0.25 ATR；目标 = 形态高度从颈线往上量（最弱的一种目标）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = _swings(b, 5); ls = [i for i in ls if i >= n - look]; found = None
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
        return _out({"认出来了": "没有"}, "双底 / 头肩底：最近 %d 天里认不出——要先从高点跌两成以上，再出现两个差不多高的低点（双底），或者中间更低、两边差不多的三个低点（头肩底）。这只票现在不像。用不上这样工具。" % look,
                    "No double bottom / inverse head-and-shoulders in the last %d days (needs a 20%%+ decline first)." % look)
    kind, lows, (pa, va), (pb, vb), ilast, top120 = found
    neck_now = _line(pa, va, pb, vb, n - 1) if pa != pb else va
    right_low = lows[-1][1]; st = right_low - 0.25 * a; trig = neck_now + 0.25 * a; head = min(v for _, v in lows)
    height = (va + vb) / 2.0 - head; tgt = neck_now + height
    after = b[ilast + 1:]; broke_i = None
    for k, x in enumerate(after):
        nk = _line(pa, va, pb, vb, ilast + 1 + k) if pa != pb else va
        if x["close"] > nk + 0.25 * a:
            broke_i = ilast + 1 + k; break
    failed = last < right_low
    if broke_i is not None and n - 1 - broke_i > 15:
        return _out({"认出来了": "没有（上一个%s %s 就突破走完了）" % (kind, _date(b, broke_i))}, "双底 / 头肩底：最近没有正在形成的。上一个%s在 %s 已经突破颈线走完了，现在离那时 %d 个交易日，不算新的买点。用不上这样工具。" % (kind, _date(b, broke_i), n - 1 - broke_i),
                    "No active pattern; the last %s completed on %s." % (kind, _date(b, broke_i)))
    nums = {"认出来了": kind, "之前的高点（120 天内）": r2(top120), "跌了": "%s%%" % r2((1 - head / top120) * 100),
            "几个低点": [{"日期": _date(b, i), "价": r2(v)} for i, v in lows], "颈线现在在": r2(neck_now), "颈线是水平的": pa == pb or abs(va - vb) < 0.25 * a,
            "算成立要收盘高过": r2(trig), "止损（右%s低点下方 0.25 ATR）" % ("底" if kind == "双底" else "肩"): r2(st), "形态高度往上量的目标": r2(tgt)}
    if failed:
        nums["状态"] = "失败（跌破了右边的低点）"
        zh = "%s：最近有过（低点 %s），但现价 %s 已经跌破右%s的低点 %s，形态失败。用不上这样工具。" % (kind, "、".join("%s %s" % (_date(b, i), _usd(v)) for i, v in lows), _usd(last), "底" if kind == "双底" else "肩", _usd(right_low))
        return _out(nums, zh, "%s failed: price is below the right low %s." % (kind, _usd(right_low)))
    if broke_i is not None:
        e = max(last, trig) if broke_i < n - 1 else b[broke_i]["close"]; num, szh = _size(ctx, last, st); nums.update(num)
        nums["状态"] = "已经突破颈线（%s）" % _date(b, broke_i)
        zh = "%s：认出来了，%s收盘站上了颈线（颈线现在约 %s），照工具箱算成立。现价 %s。买点在颈线附近（回踩不破更稳）；认错的位置是右%s低点下方 0.25 个 ATR %s；形态高度往上量的目标 %s（最弱的一种目标）。%s" % (
            kind, "今天" if broke_i == n - 1 else _date(b, broke_i) + " ", _usd(neck_now), _usd(last), "底" if kind == "双底" else "肩", _usd(st), _usd(tgt), szh)
        if last > neck_now + 2 * a:
            zh += "注意：现价已经离颈线 %s 个 ATR，追进去止损太远，等回踩颈线再说。" % r2((last - neck_now) / a)
    else:
        num, szh = _size(ctx, trig, st); nums.update(num); nums["状态"] = "还没突破颈线"
        zh = "%s：认出来了，还没成立。几个低点：%s；颈线现在约 %s。要收盘高过 %s（颈线上方 0.25 个 ATR，放量更好）才算成立，那时买；认错的位置是右%s低点下方 0.25 个 ATR %s；目标 %s（形态高度往上量，最弱的一种目标）。现价 %s，还要再涨 %s%% 才到颈线。%s" % (
            kind, "、".join("%s %s" % (_date(b, i), _usd(v)) for i, v in lows), _usd(neck_now), _usd(trig), "底" if kind == "双底" else "肩", _usd(st), _usd(tgt), _usd(last), r2((trig / last - 1) * 100), szh)
    en = "%s: neckline about %s; confirmed on a close above %s; stop %s; measured target %s." % ("Double bottom" if kind == "双底" else "Inverse head and shoulders", _usd(neck_now), _usd(trig), _usd(st), _usd(tgt))
    return _out(nums, zh, en)


# ---------------------------------------------------------------- 4. 顶部假突破（上冲回落）
def pat_upthrust(ctx):
    """顶部假突破，照形态库第 1 行：冲过前高（前 20~60 根里的摆动高点），收盘又跌回前高下方；长上影（占当天振幅一半以上）；当天放量（这里取 50 日均量 1.2 倍以上）。
    成立 = 当天收盘收回；失败 = 之后任一天收盘站到前高上方 0.25 ATR。看最近 5 根。
    对多单：这是减仓、别追的提醒。想空的价位照形态库第 1 行：收回当天收盘或次日反抽到上影一半；止损 = 假突破最高点上方 0.25 ATR；第一目标 = 最近的摆动低点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); hit = None
    for back in range(0, 5):
        i = n - 1 - back
        if i < 70:
            break
        hs, ls = _swings(b[:i], 5); prior = [j for j in hs if i - 60 <= j <= i - 3]
        if not prior:
            continue
        j = max(prior, key=lambda k: b[k]["high"]); ph = b[j]["high"]; x = b[i]; rng = x["high"] - x["low"]
        v50 = _vavg(b, 50, i)
        if x["high"] > ph and x["close"] < ph and rng > 0 and (x["high"] - max(x["open"], x["close"])) >= 0.5 * rng and v50 > 0 and x["volume"] >= 1.2 * v50:
            hit = (i, j, ph, x, x["volume"] / v50); break
    if not hit:
        return _out({"认出来了": "没有"}, "顶部假突破：最近 5 个交易日没有出现「冲过前高、收盘又跌回来、留长上影、放量」的那根 K 线。现在没有这个提醒。",
                    "No upthrust (push above a prior high that closes back below it with a long upper wick on volume) in the last 5 sessions.")
    i, j, ph, x, vx = hit; back = n - 1 - i
    after = b[i + 1:]; failed = any(y["close"] > ph + 0.25 * a for y in after)
    ls_ = [k for k in _swings(b[:i + 1], 5)[1] if k < i]; low = b[ls_[-1]]["low"] if ls_ else min(y["low"] for y in b[max(0, i - 20):i])
    st = x["high"] + 0.25 * a; half = (x["high"] + max(x["open"], x["close"])) / 2.0
    nums = {"认出来了": "顶部假突破" + ("（已经失败）" if failed else ""), "那根 K 线": x["date"][:10], "冲过的前高": r2(ph), "前高日期": _date(b, j), "那天最高": r2(x["high"]),
            "那天收盘": r2(x["close"]), "上影占当天振幅": "%s%%" % r2((x["high"] - max(x["open"], x["close"])) / (x["high"] - x["low"]) * 100), "量是 50 日均量的几倍": r2(vx),
            "失败线（收盘站上它就作废）": r2(ph + 0.25 * a), "最近的摆动低点": r2(low), "想空的参考：止损": r2(st), "想空的参考：反抽到上影一半": r2(half)}
    if failed:
        zh = "顶部假突破：%s 那天冲过前高 %s 又收回，但之后已经有收盘站上 %s（前高上方 0.25 个 ATR），照形态库算作废——往上突破反而成立了。这个提醒取消。" % (x["date"][:10], _usd(ph), _usd(ph + 0.25 * a))
        return _out(nums, zh, "The upthrust on %s has failed (a later close above %s)." % (x["date"][:10], _usd(ph + 0.25 * a)))
    zh = "顶部假突破：%s冲过前高 %s（%s 的高点），最高到 %s，收盘又跌回 %s，上影占当天振幅 %s，量是 50 日均量的 %s 倍。拿着多单的：这是减仓、别追的提醒，不是让你全卖；收盘站上 %s（前高上方 0.25 个 ATR）这个提醒就作废。想空的参考价位：反抽到上影一半 %s 附近，止损 %s（那天最高上方 0.25 个 ATR），第一目标是最近的摆动低点 %s。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
        "今天" if back == 0 else "%d 个交易日前（%s）那天" % (back, x["date"][:10]), _usd(ph), _date(b, j), _usd(x["high"]), _usd(x["close"]), nums["上影占当天振幅"], r2(vx), _usd(ph + 0.25 * a), _usd(half), _usd(st), _usd(low))
    en = "Upthrust on %s: pushed above the prior high %s to %s and closed back at %s on %sx volume. For longs: trim / do not chase; cancelled on a close above %s. Short reference: entry near %s, stop %s, first target %s." % (
        x["date"][:10], _usd(ph), _usd(x["high"]), _usd(x["close"]), r2(vx), _usd(ph + 0.25 * a), _usd(half), _usd(st), _usd(low))
    return _out(nums, zh, en)


# ---------------------------------------------------------------- 5. 三重顶 / 头肩顶 / 双顶（颈线）
def pat_top(ctx):
    """三重顶 / 头肩顶 / 双顶，照形态库第 3、4 行（双顶照第 3 行的两个顶）：
    前提 = 涨了很久（最高顶比之前一年的最低点高三成以上）；摆动点左右各 5 根，往回看 120 天；几个顶要在这段时间的最高处、最后一个顶在最近 60 根内；
    跌破颈线超过 15 根、或作废超过 10 根的算已经走完，不再提醒。
    头肩顶 = 头比两肩高 1 个 ATR 以上、两肩相差不超过 1.5 个 ATR，颈线 = 两个回落低点连线；三重顶 = 三个顶相差不超过 1 个 ATR；双顶 = 两个顶相差不超过 1 个 ATR、相隔 10 根以上，颈线 = 两顶之间的最低点。
    成立 = 收盘跌破颈线 0.25 ATR（头肩顶 0.3 ATR）；作废 = 收盘站上最高顶 0.5 ATR（头肩顶：跌破后 3 天内收回颈线也算）。
    对多单：减仓提醒（个股上我们只当这个用）。想空的参考照形态库：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR，目标 = 形态高度的一半（头肩顶 0.6 倍）。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); look = int(ctx["p"].get("look_days", 120))
    hs, ls = _swings(b, 5); hs = [i for i in hs if i >= n - look]; found = None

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
        return _out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 %d 天里认不出——要两三个差不多高的顶（或者中间那个明显更高的头肩顶），中间有回落。这只票现在不像。现在没有这个提醒。" % look,
                    "No double / triple top or head-and-shoulders in the last %d days." % look)
    kind, tops, (ta, va), (tb, vb) = found
    if tops[-1][0] < n - 60 or max(v for _, v in tops) < max(x["high"] for x in b[n - look:]) - 0.5 * a:
        return _out({"认出来了": "没有"}, "三重顶 / 头肩顶 / 双顶：最近 60 天没有正在形成的顶——几个差不多高的顶要出在这段时间的最高处。现在没有这个提醒。",
                    "No top formation at the recent highs in the last 60 days.")
    hi = max(v for _, v in tops); i_first = tops[0][0]; yr_low = min(x["low"] for x in b[max(0, i_first - 250):i_first + 1])
    if hi < 1.3 * yr_low:
        return _out({"认出来了": "形状像%s，但前面没涨多少" % kind, "最高顶": r2(hi), "之前一年最低": r2(yr_low)},
                    "%s：形状有点像（顶在 %s），但之前一年只涨了 %s%%，不算「涨了很久」——形态库说这时更像上涨途中的普通箱体，最容易认混。现在不当顶部提醒用。" % (kind, "、".join(_usd(v) for _, v in tops), r2((hi / yr_low - 1) * 100)),
                    "Shape resembles a %s but there was no long advance before it; treat as an ordinary range." % kind)
    neck_now = _line(ta, va, tb, vb, n - 1) if ta != tb else va
    brk = 0.3 if kind == "头肩顶" else 0.25; trig = neck_now - brk * a; inval = hi + 0.5 * a
    height = hi - (va + vb) / 2.0; tgt = neck_now - (0.6 if kind == "头肩顶" else 0.5) * height
    ilast = tops[-1][0]; broke_i = None
    for k in range(ilast + 1, n):
        nk = _line(ta, va, tb, vb, k) if ta != tb else va
        if b[k]["close"] < nk - brk * a:
            broke_i = k; break
    dead_i = next((k for k in range(ilast + 1, n) if b[k]["close"] > inval), None); dead = dead_i is not None
    if kind == "头肩顶" and broke_i is not None and not dead:
        dead_i = next((k for k in range(broke_i + 1, min(n, broke_i + 4)) if b[k]["close"] > (_line(ta, va, tb, vb, k) if ta != tb else va)), None); dead = dead_i is not None
    if (dead and n - 1 - dead_i > 10) or (not dead and broke_i is not None and n - 1 - broke_i > 15):
        return _out({"认出来了": "没有（上一个已经%s）" % ("作废" if dead else "跌破走完")}, "三重顶 / 头肩顶 / 双顶：最近没有正在形成的。上一个%s在 %s 就已经%s了，现在不算新的提醒。" % (kind, _date(b, dead_i if dead else broke_i), "作废" if dead else "跌破颈线走完"),
                    "No active top; the last %s already %s." % (kind, "failed" if dead else "completed"))
    nums = {"认出来了": kind, "几个顶": [{"日期": _date(b, i), "价": r2(v)} for i, v in tops], "颈线现在在": r2(neck_now), "算成立要收盘跌破": r2(trig),
            "作废线（收盘站上）": r2(inval), "之前一年涨了": "%s%%" % r2((hi / yr_low - 1) * 100),
            "想空的参考：回踩颈线受阻的止损（颈线上方 1 个 ATR）": r2(neck_now + a), "想空的参考：目标": r2(tgt)}
    tops_s = "、".join("%s %s" % (_date(b, i), _usd(v)) for i, v in tops)
    if dead:
        nums["状态"] = "作废"
        zh = "%s：顶在 %s，但之后已经收盘站上 %s（最高顶上方 0.5 个 ATR）%s，照形态库算作废，变成看涨的平台突破了。这个提醒取消。" % (kind, tops_s, _usd(inval), "，或者跌破后 3 天内又收回颈线" if kind == "头肩顶" else "")
        return _out(nums, zh, "%s invalidated." % kind)
    if broke_i is not None:
        nums["状态"] = "已经跌破颈线（%s）" % _date(b, broke_i)
        zh = "%s：顶在 %s，%s收盘跌破了颈线（现在约 %s），照形态库算成立。拿着多单的：这是该减仓的提醒（个股上我们只当这个用）。想空的参考：不追颈线破位，等反抽到颈线 %s 附近受阻再说，止损颈线上方 1 个 ATR %s，目标 %s（形态高度的 %s）；收盘站上 %s 作废。做空在个股上只在长熊里赚过，具体做空计划去问做空那一类。" % (
            kind, tops_s, "今天" if broke_i == n - 1 else _date(b, broke_i) + " ", _usd(neck_now), _usd(neck_now), _usd(neck_now + a), _usd(tgt), "0.6 倍" if kind == "头肩顶" else "一半", _usd(inval))
    else:
        nums["状态"] = "还没跌破颈线"
        zh = "%s：认出来了，还没成立。顶在 %s；颈线现在约 %s，现价 %s。收盘跌破 %s（颈线下方 %s 个 ATR）才算成立；收盘站上 %s 就作废。拿着多单的：现在是该警惕、不该再加仓的位置；跌破颈线时减仓。想空的参考：不追颈线破位，等回踩颈线受阻，止损颈线上方 1 个 ATR %s，目标 %s。" % (
            kind, tops_s, _usd(neck_now), _usd(last), _usd(trig), brk, _usd(inval), _usd(neck_now + a), _usd(tgt))
    en = "%s: tops at %s; neckline about %s; confirmed on a close below %s; invalidated above %s. For longs: a trim signal." % (
        {"头肩顶": "Head and shoulders top", "三重顶": "Triple top", "双顶": "Double top"}[kind], ", ".join(_usd(v) for _, v in tops), _usd(neck_now), _usd(trig), _usd(inval))
    return _out(nums, zh, en)


# ---------------------------------------------------------------- 6. 上升楔形
def pat_wedge(ctx):
    """上升楔形，照形态库第 2 行：高点、低点都在抬高，下面的线更陡，两条线越走越近；量越来越小；至少碰线 5 次。
    写法：最近 30~80 根里，用摆动点（左右各 3 根）拟合上下两条线；上下各碰至少 2 次、合计至少 5 次，每个摆动点离线不超过 0.5 ATR；两条都往上（上轨这段至少涨 2 个 ATR），
    下线斜率 > 上线斜率；现在的宽度比起点窄三成以上；后一半均量 < 前一半；现价还在两条线附近（下轨下方 2 ATR 到上轨上方 0.5 ATR 之间）。
    成立 = 收盘跌破下轨 0.3 ATR（放量）；作废 = 连续两天收盘站上上轨 0.5 ATR。
    对多单：涨势末段的提醒，跌破下轨时走。想空的参考：止损在最后一个高点上方 0.3 ATR，第一目标 = 楔形里第一个明显低点，第二目标 = 楔形起点。"""
    b = ctx["bars"]; a = ctx["atr"]; last = ctx["last"]; n = len(b); best = None
    for L in (80, 60, 40, 30):
        if n < L + 5:
            continue
        s0 = n - L; seg = b[s0:]; hs, ls = _swings(seg, 3)
        if len(hs) < 2 or len(ls) < 2 or len(hs) + len(ls) < 5:
            continue
        ku, cu = _fit([(i, seg[i]["high"]) for i in hs]); kl, cl = _fit([(i, seg[i]["low"]) for i in ls])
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
        return _out({"认出来了": "没有"}, "上升楔形：最近 30~80 天里认不出——要高点低点都在抬高、下面那条线比上面那条陡、两条线越走越近，而且至少碰线 5 次。这只票现在不像。现在没有这个提醒。",
                    "No rising wedge in the last 30-80 days.")
    L, s0, ku, cu, kl, cl, hs, ls, vdown, vr, w0, w1 = best
    up_now = ku * (L - 1) + cu; lo_now = kl * (L - 1) + cl; trig = lo_now - 0.3 * a; inval = up_now + 0.5 * a
    seg = b[s0:]; lastH = max(seg[i]["high"] for i in hs[-1:]); st = lastH + 0.3 * a
    first_low = seg[ls[0]]["low"]; start = seg[0]["low"]
    t = b[-1]; v50 = _vavg(b, 50, n - 1); broke = t["close"] < trig; volok = v50 > 0 and t["volume"] >= 1.2 * v50
    two_up = n >= 2 and all(b[k]["close"] > (ku * (k - s0) + cu) + 0.5 * a for k in (n - 2, n - 1))
    nums = {"认出来了": "上升楔形", "看了几天": L, "从哪天起": _date(b, s0), "上轨现在在": r2(up_now), "下轨现在在": r2(lo_now), "碰线几次": len(hs) + len(ls),
            "宽度从起点收窄到": "%s%%" % r2(w1 / w0 * 100), "后一半的量比前一半少": vdown, "算成立要收盘跌破": r2(trig), "作废（连续两天收盘站上）": r2(inval),
            "想空的参考：止损（最后一个高点上方 0.3 ATR）": r2(st), "想空的参考：第一目标（楔形里第一个明显低点）": r2(first_low), "第二目标（楔形起点）": r2(start)}
    if two_up:
        nums["状态"] = "作废"
        return _out(nums, "上升楔形：最近两天收盘都站上了上轨 0.5 个 ATR（%s），照形态库算作废。这个提醒取消。" % _usd(inval), "Rising wedge invalidated (two closes above %s)." % _usd(inval))
    if broke:
        nums["状态"] = "今天跌破下轨" + ("（放量）" if volok else "（量没放出来，弱一点）")
        zh = "上升楔形：最近 %d 天高点低点都在抬高、两条线越走越近（宽度收窄到起点的 %s%%%s）。今天收盘 %s 跌破了下轨（%s）0.3 个 ATR%s，算成立。拿着多单的：这是涨势末段的提醒，照这个办法该走。想空的参考：止损 %s，第一目标 %s，第二目标 %s。这样形态我们没试过，是经验。" % (
            L, r2(w1 / w0 * 100), "，量也越来越小" if vdown else "", _usd(t["close"]), _usd(lo_now), "、放量" if volok else "（形态库要放量，这次量没放出来，弱一点）", _usd(st), _usd(first_low), _usd(start))
    else:
        nums["状态"] = "还没跌破下轨"
        zh = "上升楔形：认出来了，还没成立。最近 %d 天（从 %s 起）高点低点都在抬高，但下面那条线更陡，两条线越走越近（宽度收窄到起点的 %s%%%s）。上轨现在约 %s，下轨约 %s，现价 %s。收盘跌破 %s（下轨下方 0.3 个 ATR，最好放量）才算成立；连续两天收盘站上 %s 就作废。拿着多单的：现在别加仓，跌破下轨时走。这样形态我们没试过，是经验。" % (
            L, _date(b, s0), r2(w1 / w0 * 100), "，量也越来越小" if vdown else "，不过量没有缩", _usd(up_now), _usd(lo_now), _usd(last), _usd(trig), _usd(inval))
    en = "Rising wedge over %d days: upper line %s, lower line %s; confirmed on a close below %s; invalidated by two closes above %s. For longs: exit on the break." % (L, _usd(up_now), _usd(lo_now), _usd(trig), _usd(inval))
    return _out(nums, zh, en)


# ---------------------------------------------------------------- 7. 旗形
def pat_flag(ctx):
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
                t = b[-1]; v50 = _vavg(b, 50, n - 1); broke = t["close"] > fhi; st = flo - 0.25 * a; tgt = fhi + (hi - lo)
                e = t["close"] if broke else fhi; num, szh = _size(ctx, e, st)
                nums = {"认出来了": "上涨旗形" + ("（今天突破）" if broke else "（等突破）"), "旗杆": {"从": _date(b, p0), "到": _date(b, pole_end), "低": r2(lo), "高": r2(hi), "涨了": "%s%%" % r2(up * 100)},
                        "旗面": {"走了几天": fl, "上沿（买点）": r2(fhi), "下沿": r2(flo), "回撤了旗杆的": "%s%%" % r2((hi - flo) / (hi - lo) * 100)},
                        "旗面均量是旗杆的几倍": r2(fv / pv), "止损（旗面最低下方 0.25 ATR）": r2(st), "旗杆高度往上量的目标": r2(tgt)}
                nums.update(num)
                if broke:
                    zh = "上涨旗形：%s 到 %s 急涨了 %s%%（旗杆 %s → %s），之后横了 %d 天、回撤了旗杆的 %s%%、量缩了。今天收盘 %s 突破了旗面上沿 %s%s。买：止损 %s（旗面最低下方 0.25 个 ATR），目标 %s（旗杆高度往上量，最弱的一种目标）。上涨旗形我们没试过，是经验。%s" % (
                        _date(b, p0), _date(b, pole_end), r2(up * 100), _usd(lo), _usd(hi), fl - 1, r2((hi - flo) / (hi - lo) * 100), _usd(t["close"]), _usd(fhi), "，放量" if v50 and t["volume"] >= 1.4 * v50 else "（量没放出来，弱一点）", _usd(st), _usd(tgt), szh)
                else:
                    zh = "上涨旗形：认出来了，还没突破。%s 到 %s 急涨了 %s%%（%s → %s），之后横了 %d 天，旗面在 %s 到 %s 之间，回撤了旗杆的 %s%%，量是旗杆时的 %s 倍。买点：收盘突破旗面上沿 %s（放量更好）；止损 %s；目标 %s（最弱的一种目标）。再横超过 4 周就不算旗了；收盘跌破 %s 也作废。上涨旗形我们没试过，是经验。%s" % (
                        _date(b, p0), _date(b, pole_end), r2(up * 100), _usd(lo), _usd(hi), fl, _usd(flo), _usd(fhi), r2((hi - flo) / (hi - lo) * 100), r2(fv / pv), _usd(fhi), _usd(st), _usd(tgt), _usd(flo), szh)
                en = "Bull flag: pole %s to %s (+%s%%), flag %s-%s for %d days. Buy a close above %s; stop %s; target %s.%s" % (_usd(lo), _usd(hi), r2(up * 100), _usd(flo), _usd(fhi), fl, _usd(fhi), _usd(st), _usd(tgt), " Breakout today." if broke else "")
                return _out(nums, zh, en)
            if dn >= 0.15 and phi - plo >= 4 * a and plo == min(x["low"] for x in b[p0:pole_end + 1]) and flo >= plo * 0.99 and (fhi - plo) <= 0.5 * (phi - plo) and fv < pv:
                t = b[-1]; broke = t["close"] < flo
                nums = {"认出来了": "熊市旗形" + ("（今天跌破下沿）" if broke else "（还在旗面里）"), "旗杆": {"从": _date(b, p0), "到": _date(b, pole_end), "高": r2(phi), "低": r2(plo), "跌了": "%s%%" % r2(dn * 100)},
                        "旗面": {"走了几天": fl, "上沿": r2(fhi), "下沿（跌破才算）": r2(flo)}}
                zh = "熊市旗形：%s 到 %s 急跌了 %s%%（%s → %s），之后反弹横了 %d 天，旗面在 %s 到 %s 之间。%s拿着多单的：这是急跌后的弱反弹，别在这里抄底加仓。熊市旗形下破我们试过·没试出；要做空的计划去问做空那一类。" % (
                    _date(b, p0), _date(b, pole_end), r2(dn * 100), _usd(phi), _usd(plo), fl, _usd(flo), _usd(fhi), "今天收盘 %s 跌破了下沿 %s。" % (_usd(t["close"]), _usd(flo)) if broke else "收盘跌破下沿 %s 才算下破。" % _usd(flo))
                return _out(nums, zh, "Bear flag: pole %s to %s (-%s%%), flag %s-%s. A close below %s is the break; short plans are in the short-selling tools." % (_usd(phi), _usd(plo), r2(dn * 100), _usd(flo), _usd(fhi), _usd(flo)))
    return _out({"认出来了": "没有"}, "旗形：最近认不出——要先在 15 天内急涨（或急跌）至少 15%%、而且至少 4 个 ATR（这只票一个 ATR 约 %s），之后横 5~20 天、回撤不超过一半、量缩。这只票现在不像。用不上这样工具。" % _usd(a),
                "No flag: needs a 15%+ (and 4+ ATR) move within 15 days followed by a 5-20 day tight, low-volume pause.")


# ---------------------------------------------------------------- 清单（我们试的结果照 toolbox.md 第九节「我们」那一栏）
TOOLS_EXT = {
    "pat_box":        (pat_box, "箱体 / 平台突破", ["箱体突破", "平台突破", "箱体", "平台", "达瓦斯箱体", "darvas"], "形态", "试过·站住：突破后等回踩，两段时间每笔平均都是正的"),
    "pat_cup":        (pat_cup, "杯柄", ["杯柄形态", "杯子", "cup and handle", "带柄杯"], "形态", "没试过"),
    "pat_bottom":     (pat_bottom, "双底 / 头肩底", ["双底", "头肩底", "W底", "W 底", "倒头肩"], "形态", "没试过"),
    "pat_upthrust":   (pat_upthrust, "顶部假突破（上冲回落）", ["顶部假突破", "上冲回落", "假突破", "upthrust", "冲高回落"], "形态", "试过：四种顶部形态里只有它两段时间都比随便挑日子做空好；做空本身仍然只在长熊里赚过"),
    "pat_top":        (pat_top, "三重顶 / 头肩顶 / 双顶", ["三重顶", "头肩顶", "双顶", "M头", "M 头", "颈线"], "形态", "试过·没试出：照着做空和随便挑日子做空分不开；个股上只当多单减仓的提醒"),
    "pat_wedge":      (pat_wedge, "上升楔形", ["楔形", "上升楔形", "rising wedge"], "形态", "没试过"),
    "pat_flag":       (pat_flag, "旗形", ["旗形", "上涨旗形", "熊市旗形", "旗形整理", "flag"], "形态", "熊市旗形下破：试过·没试出；上涨旗形：没试过"),
}
