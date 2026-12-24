# -*- coding: utf-8 -*-
"""黄灯、红灯（照 shared/tool_calc.py 的规则原样复刻成「历史上每次亮、每次灭」）和「连续 3 天收在 200 日线下方 → 减；站回 10 天 → 买回」比先后。SPY 1993–2021。"""
import sys, pandas as pd, numpy as np
sys.path.insert(0, "../解耦_1221/shared"); import tool_calc as T
P = pd.read_parquet("../大顶换现金_1216/out/行情_1993_2021.parquet"); s = P.SPY.dropna(); D = s.index; c = list(s.values); n = len(c)
# 红灯：照 t4__red_light 的循环，记下每一次 (亮, 灭)
ma = pd.Series(c).rolling(200).mean().tolist(); sw = set(T.t4__swing_lows(c))
def bottom(t):
    lows = sorted(c[j] for j in range(max(0, t - 65), t - 3) if j in sw)
    if not lows: return None
    m = len(lows); return lows[m // 2] if m % 2 else (lows[m // 2 - 1] + lows[m // 2]) / 2
red = []; t = 230
while t < n:
    bb = bottom(t)
    if bb is None: t += 1; continue
    pre = ma[t] - ma[t - 20] <= 0 and all(c[t - k] < ma[t - k] for k in range(10))
    cf = None
    if c[t] < bb and c[t] < ma[t] and c[t] / c[t - 10] - 1 < -0.1: cf = t
    elif pre and c[t] < bb * 0.985:
        mn = c[t]; bounce = False
        for j in range(t + 1, min(t + 16, n)):
            if c[j] >= bb: break
            if c[j] > c[j - 1]: bounce = True
            if bounce and c[j] < mn: cf = j; break
            mn = min(mn, c[j])
            if c[j] < bb and c[j] < ma[j] and c[j] / c[j - 10] - 1 < -0.1: cf = j; break
    if cf is None: t += 1; continue
    r = None
    for j in range(cf + 10, n):
        if all(c[j - k] > ma[j - k] for k in range(10)) and ma[j] > ma[j - 20]: r = j; break
    red.append((cf, r)); 
    if r is None: break
    t = r + 1
# 黄灯：周线（周五收盘），照 t4__yellow_light
wk = s.resample("W-FRI").last().dropna(); wc = wk.values; wm = pd.Series(wc).rolling(40).mean().values; yel = []; on = False
for w in range(92, len(wc)):
    if on:
        if wc[w] > wm[w] and wc[w - 1] > wm[w - 1] and wm[w] > wm[w - 1]: yel.append((st, w)); on = False
        continue
    if wc[w] < wc[w - 13:w].min() and wm[w] < wm[w - 51:w + 1].max(): on = True; st = w
if on: yel.append((st, None))
# 200 日线：连续 3 天收在下方 → 减（第一天亮）；之后连续 10 天收在上方 → 买回
m200 = ma; cut = []; i = 200; state = False; below = above = 0
for t in range(200, n):
    below = below + 1 if c[t] < m200[t] else 0; above = above + 1 if c[t] > m200[t] else 0
    if not state and below >= 3: state = True; st = t
    elif state and above >= 10: cut.append((st, t)); state = False
if state: cut.append((st, None))
fmt = lambda t: "—（到 2021 年底没灭）" if t is None else str(D[t].date())
wfmt = lambda w: "—（到 2021 年底没灭）" if w is None else str(wk.index[w].date())
rows = []
for a, b in cut:
    da, db = D[a], (D[b] if b is not None else D[-1])
    # 这一段期间黄灯、红灯有没有亮过、哪天
    ys = [(wk.index[x], wk.index[y] if y is not None else None) for x, y in yel if wk.index[x] <= db and (y is None or wk.index[y] >= da - pd.Timedelta(days=30))]
    rs = [(D[x], D[y] if y is not None else None) for x, y in red if D[x] <= db and (y is None or D[y] >= da - pd.Timedelta(days=30))]
    hi = max(c[max(0, a - 252):a + 1]); depth = min(c[a:(b or n - 1) + 1]) / hi - 1
    rows.append(dict(跌破200日线3天=str(da.date()), 站回10天=fmt(b), 这段最低比之前一年最高=round(depth * 100, 1),
                     黄灯=("；".join("%s 亮 → %s 灭" % (x.date(), "没灭" if y is None else y.date()) for x, y in ys) or "没亮"),
                     红灯=("；".join("%s 亮 → %s 灭" % (x.date(), "没灭" if y is None else y.date()) for x, y in rs) or "没亮"),
                     黄灯比它晚几天=(min(((x - da).days for x, y in ys), key=abs) if ys else None),
                     红灯比它晚几天=(min(((x - da).days for x, y in rs), key=abs) if rs else None)))
d = pd.DataFrame(rows); d.to_csv("out/灯和200日线_逐次.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_colwidth", 80); print(d.to_string())
print("红灯次数", len(red), "黄灯次数", len(yel), "200 日线跌破次数", len(cut))
# 亮着的天数里，三者重合情况
def mask(iv, idx, dates):
    m = pd.Series(False, index=D)
    for x, y in iv:
        a = dates[x]; b = dates[y] if y is not None else D[-1]; m.loc[a:b] = True
    return m
M200 = mask(cut, None, D); MR = mask(red, None, D); MY = mask(yel, None, wk.index)
print("200 日线状态天数", M200.sum(), "红灯天数", MR.sum(), "黄灯天数", MY.sum())
print("红灯亮着但 200 日线已买回的天数", (MR & ~M200).sum(), "；黄灯亮着但 200 日线已买回", (MY & ~M200).sum())
print("200 日线减着、两灯都没亮的天数", (M200 & ~MR & ~MY).sum())
