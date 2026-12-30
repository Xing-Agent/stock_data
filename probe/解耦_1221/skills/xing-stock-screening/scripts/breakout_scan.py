"""按用户自己的「突破以后等回落」规矩，一次扫一批票，说清每只走到哪一步。V0.33.61（Lin 12-30 16:48：他建了技能，选股却没照他的规矩）
数据：datasets 里 key 写 market_<代码>（日线，一年），bench = SPY（日线，两年）。只用收完的日线。
params（没说的用默认）：n 横盘天数 20；vol 放量倍数 1.5；wait 突破后等几天 10；tol 收盘最多跌破突破位百分之几 1；stop_atr 0.5；r_half 赚到几倍风险先卖一半 2；
  risk_pct 一笔最多亏本金百分之几 0.5；capital；max_pos 单只上限百分之几 25；spy_rule 标普要在向上的 200 日线上面才做 true；earn {"代码":"2027-01-20"}；earn_days 几天内出财报不开新仓 5；names {"代码":"公司"}"""
import json, sys


def _bars(d):
    rs = (d or {}).get("bars") or (d or {}).get("data") or []
    ac = (d or {}).get("actions") or []
    ac = ac if isinstance(ac, list) else ac.get("events") or []
    out = []
    for b in rs:
        try:
            out.append([str(b.get("date") or b.get("timestamp") or b.get("time"))[:10]] + [float(b[k]) for k in ("open", "high", "low", "close")] + [float(b.get("volume") or 0)])
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    for e in ac:
        try:
            k, day = float(e.get("split_coefficient") or 0), str(e.get("effective_date"))[:10]
        except (TypeError, ValueError, AttributeError):
            continue
        if k and k != 1 and e.get("action_type") == "split":
            i = next((i for i, b in enumerate(out) if b[0] >= day), None)
            if i and out[i - 1][4] / out[i][1] > (1 + k) / 2 > 1 or i and k < 1 and out[i - 1][4] / out[i][1] < (1 + k) / 2:      # 已经复权过的不再折一遍
                for b in out[:i]:
                    for j in (1, 2, 3, 4):
                        b[j] /= k
                    b[5] *= k
    return out


def _r(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def _day(s):
    return "%d 月 %d 日" % (int(s[5:7]), int(s[8:10]))


def one(b, p):
    n, wait = p["n"], p["wait"]
    if len(b) < n + wait + 25:
        return {"步": 9, "话": "日线不够长，没法判断"}
    N = len(b)
    tr = [max(b[i][2] - b[i][3], abs(b[i][2] - b[i - 1][4]), abs(b[i][3] - b[i - 1][4])) for i in range(1, N)]
    atr = sum(tr[-14:]) / 14
    px = b[-1][4]
    top = lambda t: max(x[2] for x in b[t - n:t])
    vr = lambda t: b[t][5] / (sum(x[5] for x in b[t - 20:t]) / 20 or 1)
    hit = [t for t in range(N - 1 - wait, N) if b[t][4] > top(t)]
    big = [t for t in hit if vr(t) >= p["vol"]]
    if not big:
        lv = max(x[2] for x in b[-n:])
        if hit:
            t = hit[0]
            return {"步": 4, "位": top(t), "价": px, "话": "%s 冲过 %s，可成交量只有平时的 %.1f 倍，不够 %s 倍，不算" % (_day(b[t][0]), _r(top(t)), vr(t), _r(p["vol"]))}
        return {"步": 3, "位": lv, "价": px, "话": "还没突破。收盘涨过 %s（还差 %.1f%%）、放量才算" % (_r(lv), (lv / px - 1) * 100), "差": lv / px - 1}
    t = big[0]; lv = top(t); bad = lv * (1 - p["tol"] / 100)
    o = {"位": lv, "价": px, "突破日": b[t][0], "量": vr(t)}
    f = next((u for u in range(t + 1, N) if b[u][4] < bad), None)
    if f:
        return dict(o, 步=5, 话="%s 突破 %s，%s 收盘又跌破了，这次作废" % (_day(b[t][0]), _r(lv), _day(b[f][0])))
    touch = next((u for u in range(t + 1, N) if b[u][3] <= lv * 1.01), None)
    left = wait - (N - 1 - t)
    if touch is None:
        return dict(o, 步=2, 话="%s 放量突破 %s（%.1f 倍），还没跌回来。等它回到 %s 附近，还能等 %d 个交易日" % (_day(b[t][0]), _r(lv), vr(t), _r(lv), max(left, 0))) if left > 0 else dict(o, 步=5, 话="突破以后等了 %d 天没跌回来，放弃" % wait)
    c = next((u for u in range(touch, N) if b[u][4] > b[u - 1][2]), None)
    if c is None:
        return dict(o, 步=1, 话="%s 放量突破 %s，已经跌回来了。等有一天收盘高过前一天的最高价（现在要高过 %s），才算站住" % (_day(b[t][0]), _r(lv), _r(b[-1][2])))
    if c < N - 1:
        return dict(o, 步=1.5, 话="%s 已经站住，买点过去了，不追" % _day(b[c][0]))
    e = b[c][2]; sl = min(x[3] for x in b[t + 1:c + 1]) - p["stop_atr"] * atr; risk = e - sl
    sh = int(min(p["capital"] * p["risk_pct"] / 100 / risk, p["capital"] * p["max_pos"] / 100 / e)) if risk > 0 else 0
    return dict(o, 步=0, 买=e, 止损=sl, 目标=e + p["r_half"] * risk, 股=sh, 亏=sh * risk, 话="都符合了")


def main(data, params):
    p = dict(n=20, vol=1.5, wait=10, tol=1, stop_atr=.5, r_half=2, risk_pct=.5, max_pos=25, spy_rule=True, earn_days=5)
    q = params if isinstance(params, dict) else json.loads(params or "{}")
    for k in p:
        if q.get(k) is not None:
            p[k] = q[k] if k == "spy_rule" else type(p[k])(float(q[k])) if isinstance(p[k], int) else float(q[k])
    said = bool(q.get("capital")); p["capital"] = float(q.get("capital") or 1e5)
    spy = _bars(data.get("bench")); on = None
    if len(spy) >= 221:
        c = [x[4] for x in spy]; m, m0 = sum(c[-200:]) / 200, sum(c[-220:-20]) / 200; on = c[-1] > m and m > m0
    R, days = {}, ""
    for k in data:
        if str(k).startswith("market_"):
            b = _bars(data[k]); s = k[7:]
            R[s] = one(b, p); days = max(days, b[-1][0] if b else "")
            e = (q.get("earn") or {}).get(s)
            if e and R[s]["步"] < 3 and days:
                import datetime as dt
                try:
                    d = (dt.date(*map(int, e[:10].split("-"))) - dt.date(*map(int, days.split("-")))).days
                    if 0 <= d <= p["earn_days"] * 7 / 5 + 1:
                        R[s].update(步=2.5, 话="%s 出财报，照规矩先不开，出完再看" % _day(e))
                except ValueError:
                    pass
    nm = lambda s: "%s（%s）" % (s, q["names"][s]) if (q.get("names") or {}).get(s) else s
    G = lambda *z: [(s, r) for s, r in R.items() if r["步"] in z]
    ok, wait_, back, near = G(0), G(1), G(2), sorted([x for x in G(3) if x[1].get("差", 1) <= .05], key=lambda x: x[1]["差"])
    stop = p["spy_rule"] and on is False
    L = []
    if stop:
        L.append("**按你的规矩，现在不开新仓。**标普收盘 %s，200 日线 %s，没站在向上的 200 日线上面。" % (_r(spy[-1][4]), _r(m)))
    elif ok:
        L.append("**按你的规矩，现在能准备的有 %d 只：%s。**" % (len(ok), "、".join(s for s, _ in ok)))
    else:
        L.append("**按你的规矩，扫了 %d 只，现在一只都没到能买的那一步。**" % len(R))
    if p["spy_rule"] and on is None:
        L.append("标普的数不够，大盘那一关没查成。")
    if ok:
        L += ["", "**条件都齐的%s**" % ("（等标普站回去再动手，到时候要重算）" if stop else "（先按 %s 美元举例）" % format(int(p["capital"]), ",") if not said else ""), "",
              "| 股票 | 突破位 | 涨过多少买 | 跌到多少全卖 | 涨到多少先卖一半 | 买几股 |", "|---|---|---|---|---|---|"]
        L += ["| %s | %s | %s | %s | %s | %s |" % (nm(s), _r(r["位"]), _r(r["买"]), _r(r["止损"]), _r(r["目标"]), "先不买" if stop else "%d 股，最多亏约 %d" % (r["股"], r["亏"])) for s, r in ok]
    for h, z in (("已经跌回来，等站住", wait_), ("刚突破，等它跌回来", back), ("快到突破位，先看着", near[:5]), ("要出财报，先不碰", G(2.5))):
        if z:
            L += ["", "**%s**" % h] + ["- **%s：** 现价 %s。%s。" % (nm(s), _r(r["价"]), r["话"]) for s, r in z]
    out = G(1.5, 4, 5)
    if out:
        L += ["", "**这次不算的**"] + ["- **%s：** %s。" % (s, r["话"]) for s, r in out]
    far = [s for s, r in G(3) if s not in [x for x, _ in near[:5]]] + [s for s, _ in G(9)]
    if far:
        L += ["", "**离得还远的：** %s。" % "、".join(far)]
    L += ["", "只扫了这 %d 只，不是全市场；数据到 %s。%s" % (len(R), _day(days) if days else "没取到", "" if q.get("earn") else "财报日期没查，买之前先看一眼。")]
    return {"回答就照这个写（整份照抄，数字不改；不另给别的买价、止损；不拿我们别的办法的成绩来说这套）": "\n".join(L)}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin), sys.argv[1] if len(sys.argv) > 1 else "{}"), ensure_ascii=False))
