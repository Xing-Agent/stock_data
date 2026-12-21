# -*- coding: utf-8 -*-
"""温斯坦四阶段：只算看得见的东西，不定门槛（「横盘」「上翘」多少算数原著没给）。平台 execute_python 用。

数据由平台按 datasets 注入：
  data["market"]  这只票的日线（bars: date, open, high, low, close, volume），至少 3 年
  data["index"]   SPY 日线（可以没有；有就算相对强度）
日线合成周线；本周没走完的那一根不算（周线按上一个周五为止）。同一份数据算出来永远一样。
返回 {"算出来的": {...}, "中文": "...", "English": "..."}；「中文」那段原样写进回答，数一个不改。
"""
from datetime import date, timedelta


def _r2(x):
    return None if x is None else round(float(x), 2)


def _bars(d):
    b = (d or {}).get("bars") if isinstance(d, dict) else d
    out = []
    for x in b or []:
        try:
            out.append((str(x["date"])[:10], float(x["high"]), float(x["low"]), float(x["close"]), float(x.get("volume") or 0)))
        except Exception:
            pass
    return sorted(out)


def _weekly(daily):
    """按周（周一开始）合成；最后一周没走完（最后一根日线不是周五，且离今天不到一周）就丢掉。"""
    wk = {}
    for d, h, l, c, v in daily:
        y, m, dd = map(int, d.split("-"))
        dt = date(y, m, dd); key = dt - timedelta(days=dt.weekday())
        w = wk.setdefault(key, [d, h, l, c, 0.0])
        w[0] = d; w[1] = max(w[1], h); w[2] = min(w[2], l); w[3] = c; w[4] += v
    ws = [wk[k] for k in sorted(wk)]
    if ws:
        y, m, dd = map(int, ws[-1][0].split("-"))
        if date(y, m, dd).weekday() < 4:
            ws = ws[:-1]
    return ws


def _ma(xs, n):
    return sum(xs[-n:]) / n if len(xs) >= n else None


def _pivots(ws, k=2, kind="high"):
    """左右各 k 周都比它低（高点）/ 高（低点）的那一周，取最近三个。k=2 是 XING 定的。"""
    idx = 1 if kind == "high" else 2; out = []
    for i in range(k, len(ws) - k):
        v = ws[i][idx]; nb = [ws[j][idx] for j in range(i - k, i + k + 1) if j != i]
        if (kind == "high" and all(v > x for x in nb)) or (kind == "low" and all(v < x for x in nb)):
            out.append((ws[i][0], v))
    return out[-3:]


def _seq(p):
    if len(p) < 3:
        return "不到三个，看不出"
    a, b, c = [x[1] for x in p]
    if a < b < c: return "一个比一个高"
    if a > b > c: return "一个比一个低"
    return "有高有低，没有方向"


def main(data, params=None):
    p = params or {}
    daily = _bars((data or {}).get("market"))
    ws = _weekly(daily)
    if len(ws) < 35:
        return {"算出来的": {"周线有几根": len(ws)}, "中文": "这只票能用的周线只有 %d 根，算 30 周均线至少要 35 根，阶段判断做不了。" % len(ws),
                "English": "Only %d completed weekly bars; at least 35 are needed for the 30-week average." % len(ws)}
    c = [w[3] for w in ws]; v = [w[4] for w in ws]
    m = _ma(c, 30); m4 = sum(c[-34:-4]) / 30
    slope = (m / m4 - 1) * 100
    dirw = "往上走" if slope > 0 else "往下走" if slope < 0 else "没动"
    dist = (c[-1] / m - 1) * 100
    hs, ls = _pivots(ws, kind="high"), _pivots(ws, kind="low")
    # 最近 10 周有没有收盘越过此前 26 周的高点 / 跌破低点（只报事实）
    rng_hi = max(w[1] for w in ws[-36:-10]); rng_lo = min(w[2] for w in ws[-36:-10])
    up_br = [w for w in ws[-10:] if w[3] > rng_hi]; dn_br = [w for w in ws[-10:] if w[3] < rng_lo]
    vavg = sum(v[-11:-1]) / 10 if len(v) > 11 else None
    vr = (v[-1] / vavg) if vavg else None
    num = {"周线到": ws[-1][0], "周收盘": _r2(c[-1]), "30 周均线": _r2(m), "30 周均线 4 周前": _r2(m4), "4 周里均线变了": "%+.2f%%" % slope,
           "收盘离 30 周均线": "%+.1f%%" % dist, "最近三个周高点": [(d, _r2(x)) for d, x in hs], "最近三个周低点": [(d, _r2(x)) for d, x in ls],
           "最近 10 周收盘越过前半年高点": [(w[0], _r2(w[3])) for w in up_br], "最近 10 周收盘跌破前半年低点": [(w[0], _r2(w[3])) for w in dn_br],
           "本周量是前 10 周均量的": None if vr is None else "%.1f 倍" % vr}
    zh = ("截至 %s 这一周（周线只算走完的周）：收盘 %s，30 周均线 %s，过去 4 周均线%s（%+.2f%%）；收盘在均线%s %.1f%%。"
          "最近三个周高点%s（%s），三个周低点%s（%s）。") % (
        ws[-1][0], _r2(c[-1]), _r2(m), dirw, slope, "上方" if dist >= 0 else "下方", abs(dist),
        _seq(hs), "、".join("%s %s" % (d, _r2(x)) for d, x in hs) or "无", _seq(ls), "、".join("%s %s" % (d, _r2(x)) for d, x in ls) or "无")
    if up_br:
        zh += "最近 10 周有 %d 周收盘越过了前半年的高点 %s。" % (len(up_br), _r2(rng_hi))
    if dn_br:
        zh += "最近 10 周有 %d 周收盘跌破了前半年的低点 %s。" % (len(dn_br), _r2(rng_lo))
    if vr is not None:
        zh += "这一周的成交量是前 10 周平均的 %.1f 倍。" % vr
    # 阶段号：同样的数据永远出同一句（分法是 XING 定的：只看收盘在 30 周均线上还是下、均线过去 4 周往上还是往下）
    up, above = slope > 0, dist >= 0
    if above and up:
        stage = "第二阶段（上涨）"
    elif (not above) and (not up):
        stage = "第四阶段（下跌）"
    elif (not above) and up:
        stage = "从第二阶段往第三阶段走（跌到了 30 周均线下面，但均线还在往上，顶部还没坐实）"
    elif up_br:
        stage = "从第一阶段往第二阶段走（收盘站上了 30 周均线并越过前半年高点，但均线还没拐头向上）"
    else:
        stage = "从第四阶段往第一阶段走（收盘站回了 30 周均线上面，但均线还在往下，只算跌后修复）"
    num["阶段（回答第一句照这句说，不换别的说法）"] = stage
    zh = "阶段：" + stage + "。" + zh
    idx = _bars((data or {}).get("index"))
    if idx:
        iw = _weekly(idx); dmap = {w[0]: w[3] for w in iw}
        rs = [w[3] / dmap[w[0]] for w in ws if w[0] in dmap]
        if len(rs) >= 52:
            rsm = sum(rs[-52:]) / 52; rsv = (rs[-1] / rsm - 1) * 100
            num["相对大盘强弱（和自己 52 周平均比）"] = "%+.1f%%" % rsv
            zh += "和大盘（SPY）比，现在的相对强弱比它自己过去一年的平均%s %.1f%%。" % ("强" if rsv >= 0 else "弱", abs(rsv))
    zh += "放量的标准（原书，周线口径）：突破那一周的量至少是前几周平均的 2 倍，或者前 3~4 周逐渐放量到 2 倍以上、突破那周再放一点；跌破不要求放量。「横盘」「均线上翘」算多少原书没给数，这里只报方向和距离。"
    en = ("Week ending %s: close %s, 30-week MA %s (%+.2f%% over 4 weeks), price %+.1f%% from the MA. Last three weekly highs: %s; lows: %s. "
          "Weinstein gave no numeric thresholds for 'flat' or 'rising', so only directions and distances are reported.") % (
        ws[-1][0], _r2(c[-1]), _r2(m), slope, dist, _seq(hs), _seq(ls))
    return {"算出来的": num, "中文": zh, "English": en}
