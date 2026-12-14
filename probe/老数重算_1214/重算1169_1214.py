# -*- coding: utf-8 -*-
"""《老数重算》1169 那一格：美股 ETF、核心位置、做多（刺破区间底又收回），按标普大周期分「涨里做 / 跌里做」。跑批-1 · 2026-12-14。
《1167》存的逐笔文件（逐笔_*_1212.parquet）不在仓库里，所以这里照《1167》位置_1212.py 开头写的规则文字、《1169》写的大周期定义，
从 15 分钟线起自己重写、重跑一遍（不 import 原脚本的任何函数）。只跑这一格用到的那一档：区间高度 k = 3、15 分钟线、止损外加 0.1 个日线 ATR、出场 B。
做空也一起跑——因为规则写了「同一品种同一组同一种信号手里有单就不开新的」，做空的单会挡住做多的单。

规则（照文字）：
  摆动低点：左右各 5 根日线，第 i+5 天收完才算确认；它当「区间底」P：从 i 往左连续收盘都 ≥ P 的日线（最多 250 根），往右到昨天；
  区间顶 = 这一段最高价；区间长度 ≥ 20 根；区间高度 ≥ 3 × 日线 ATR(14，昨天)。日线收盘跌破 P 以后不再算；超过 500 根的老点不用。顶反过来。
  15 分钟：上一根收盘还在 P 上面，这一根最低刺破 P、收盘回到 P 上面 → 这一根收盘做多；或这一根收在 P 下面、下一根收回 P 上面 → 下一根收盘做多。
  止损 = 刺出去那一针（这一两根的最低价）再往外 0.1 个日线 ATR。出场 B：1.5 倍风险平一半、止损挪进场价、3 倍风险清；最长 20 个交易日到期收盘走。
  跳空越过按开盘价；同一根止损和目标都碰到按先止损。进出各 5 个基点，折成 R 扣掉。
  同一根上几条线同时出信号取最外面那条。
大周期（标普 SPY 日线，下单那天用到前一天）：200 / 150 日线：收盘在线上且线比 20 天前高 = 涨，线下且比 20 天前低 = 跌，其余震荡；
  30 周线：只用收完的周，收盘在线上且线比 4 周前高 = 涨，反之 = 跌。
随机对照：同一只 ETF 里把做多那些单子的大周期标签打乱 200 次，看「涨里 − 跌里」排第几。
"""
import os, glob
import numpy as np, pandas as pd
R = "/home/claude/stock_data/"; EXT = R + "market_ext_1105/"; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
import sys
变体 = int(sys.argv[1]) if len(sys.argv) > 1 else 0   # 0 = 照文字；1 = 加「进场没过中轴」；2 = 再加「锁按出场 A」
封存 = "2021-12-31"; K = 3; BUF = 0.1; COST = 0.0005
fs = sorted(glob.glob(EXT + "盘中线_2016_2021_1209/十五分钟_*.parquet"))
TK = ["QQQ", "SPY", "SMH", "IWM"]
X15 = pd.concat([pd.read_parquet(f, filters=[("ticker", "in", TK)], columns=["date", "ticker", "time_et", "open", "high", "low", "close"]) for f in fs])
X15 = X15[X15.date <= 封存]


def 日线(t):
    d = pd.read_csv(EXT + f"ETF和币_1120/日线/{t}_日线.csv", usecols=["date", "open", "high", "low", "close"])
    d["date"] = d.date.astype(str).str[:10]; d = d[(d.date >= "2006-01-01") & (d.date <= 封存)].reset_index(drop=True)
    return d


def 摆动点(h, l):
    hi, lo = [], []
    for i in range(5, len(h) - 5):
        if h[i] >= h[i - 5:i + 6].max() and (h[i - 5:i] < h[i]).all(): hi.append(i)
        if l[i] <= l[i - 5:i + 6].min() and (l[i - 5:i] > l[i]).all(): lo.append(i)
    return hi, lo


def 当天的线(d):
    """返回 list：第 i 天能用的 [(P, 方向)]；方向 +1 = 底（做多用），−1 = 顶（做空用）。"""
    h, l, c = d.high.values, d.low.values, d.close.values; n = len(c)
    pc = np.r_[c[0], c[:-1]]; tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc))); atr = pd.Series(tr).rolling(14).mean().values
    hi, lo = 摆动点(h, l); out = [[] for _ in range(n)]
    for typ, piv in ((-1, hi), (1, lo)):
        for j in piv:
            P = h[j] if typ < 0 else l[j]
            s = j                                         # 往左连续收盘不越过 P
            while s - 1 >= 0 and j - (s - 1) < 250 and ((c[s - 1] <= P) if typ < 0 else (c[s - 1] >= P)): s -= 1
            for i in range(j + 6, min(n, j + 501)):        # 第 j+5 天收完确认 → 第 j+6 天起能用；超过 500 根不用
                y = i - 1
                if (c[y] > P) if typ < 0 else (c[y] < P): break      # 日线收盘越过 → 这条线作废（往后都不再算）
                if y - s + 1 < 20 or not np.isfinite(atr[y]): continue
                other = l[s:y + 1].min() if typ < 0 else h[s:y + 1].max()
                if abs(P - other) >= K * atr[y]: out[i].append((P, typ, atr[y], other))
    return out, atr


def 走(O, H, L, C, day, j, s, E, S, lastday, T1=None, T2=None):
    """从第 j+1 根起走；s = +1 做多。默认出场 B（1.5 倍平半、3 倍清）；给了 T1/T2 就按给的（出场 A：中轴平半、另一头清）。返回 (R, 毛R, 出场根)。"""
    rk = (E - S) * s
    if T1 is None: T1 = E + s * 1.5 * rk; T2 = E + s * 3 * rk
    st = S; half = False; legs = []
    k = j + 1
    while k < len(C):
        o, hh, ll = O[k], H[k], L[k]
        hit_stop = (ll <= st) if s > 0 else (hh >= st)
        if hit_stop:
            px = min(o, st) if s > 0 else max(o, st); legs.append((0.5 if half else 1.0, px)); break
        if not half and ((hh >= T1) if s > 0 else (ll <= T1)):
            px = max(o, T1) if s > 0 else min(o, T1); legs.append((0.5, px)); half = True; st = E
        if half and ((hh >= T2) if s > 0 else (ll <= T2)):
            px = max(o, T2) if s > 0 else min(o, T2); legs.append((0.5, px)); break
        if day[k] >= lastday and (k + 1 >= len(C) or day[k + 1] > lastday):
            legs.append((0.5 if half else 1.0, C[k])); break
        k += 1
    else:
        legs.append((0.5 if half else 1.0, C[-1])); k = len(C) - 1
    gross = sum(w * (x - E) * s for w, x in legs); cost = COST * E + sum(w * COST * x for w, x in legs)
    return (gross - cost) / rk, gross / rk, k


rows = []
for t in TK:
    d = 日线(t); lines, atr = 当天的线(d); di = {x: i for i, x in enumerate(d.date)}
    b = X15[X15.ticker == t].copy().sort_values(["date", "time_et"])
    f = b.date.map(dict(zip(d.date, d.close))) / b.groupby("date").close.transform("last")      # 折回日线口径
    for col in ("open", "high", "low", "close"): b[col] = b[col] * f
    b["日序"] = b.date.map(di); b = b.dropna(subset=["日序"]); b["日序"] = b.日序.astype(int)
    O, H, L, C = (b[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    day = b.日序.to_numpy(); tm = (b.date + " " + b.time_et).to_numpy()
    busy_until = -1; pend = None
    for j in range(1, len(C)):
        if j <= busy_until: pend = None; continue
        lv = lines[day[j]]
        cand = []
        # 情况 2：上一根刺出去收在外面，这一根收回
        if pend is not None:
            P, s, a, wick, ot = pend
            if (C[j] > P) if s > 0 else (C[j] < P):
                w = min(wick, L[j]) if s > 0 else max(wick, H[j]); cand.append((P, s, a, w, ot))
        pend = None
        for (P, s, a, ot) in lv:
            if s > 0 and C[j - 1] >= P and L[j] < P:
                if C[j] > P: cand.append((P, s, a, L[j], ot))
                elif pend is None or P < pend[0]: pend = (P, s, a, L[j], ot)
            if s < 0 and C[j - 1] <= P and H[j] > P:
                if C[j] < P: cand.append((P, s, a, H[j], ot))
                elif pend is None or P > pend[0]: pend = (P, s, a, H[j], ot)
        if not cand: continue
        if len({c_[1] for c_ in cand}) > 1: continue                     # 同一根上下两头同时出：不做（规则没写，极少）
        s = cand[0][1]; P, s, a, w, ot = (min if s > 0 else max)(cand, key=lambda z: z[0])   # 取最外面那条
        E = C[j]; S = w - s * BUF * a; mid = (P + ot) / 2
        if (E - S) * s <= 0: continue
        if 变体 >= 1 and s * (mid - E) <= 0: continue          # 变体 1：进场价已经过了中轴的不做（原脚本有这一条，文字里没写）
        r, g, k = 走(O, H, L, C, day, j, s, E, S, day[j] + 20)
        rA, gA, kA = 走(O, H, L, C, day, j, s, E, S, day[j] + 20, mid, ot)
        rows.append(dict(名=t, 进场=tm[j], 日序=day[j], 方向=s, P=P, E=E, S=S, RB=r, 毛B=g, RA=rA, 出场=tm[k], 出场A=tm[kA]))
        busy_until = kA if 变体 >= 2 else k; pend = None          # 变体 2：「手里有单」按出场 A 那张单算（原脚本这样锁），文字版按出场 B
T = pd.DataFrame(rows)


def 标签(c):
    c = pd.Series(c.values, index=pd.DatetimeIndex(c.index)); out = {}
    for n in (200, 150):
        ma = c.rolling(n, min_periods=n).mean(); out[f"{n}日线"] = (((c > ma) & (ma > ma.shift(20))).astype(int) - ((c < ma) & (ma < ma.shift(20))).astype(int)).shift(1).fillna(0)
    wk = c.resample("W-FRI").last().dropna(); ma = wk.rolling(30, min_periods=30).mean()
    s = ((wk > ma) & (ma > ma.shift(4))).astype(int) - ((wk < ma) & (ma < ma.shift(4))).astype(int)
    pos = np.searchsorted(wk.index.values, c.index.values, side="left") - 1      # 这一天之前已经收完的最后一周
    out["30周线"] = pd.Series(np.where(pos >= 0, s.to_numpy()[np.clip(pos, 0, None)], 0), index=c.index)
    return out


spy = 日线("SPY").set_index("date").close; LB = 标签(spy)
T["日期"] = T.进场.str[:10]
rng = np.random.default_rng(20261214); res = []
for 档, lab in LB.items():
    T[档] = T.日期.map(lambda x: lab.get(pd.Timestamp(x), 0)).astype(int)
    for s, 名 in ((1, "做多(刺破底收回)"), (-1, "做空(刺破顶收回)")):
        g = T[T.方向 == s]; 顺 = g[g[档] == s].RB; 逆 = g[g[档] == -s].RB; 震 = g[g[档] == 0].RB; 真 = 顺.mean() - 逆.mean()
        lab_ = g[档].to_numpy(); nm = g.名.to_numpy(); r = g.RB.to_numpy(); ds = []
        for _ in range(200):
            q = lab_.copy()
            for n in np.unique(nm):
                ix = np.flatnonzero(nm == n); q[ix] = rng.permutation(q[ix])
            ds.append(r[q == s].mean() - r[q == -s].mean())
        res.append(dict(大周期档="标普" + 档, 方向=名, 顺_笔=len(顺), 顺_R=round(顺.mean(), 2), 顺_胜率=round((顺 > 0).mean() * 100, 1), 逆_笔=len(逆), 逆_R=round(逆.mean(), 2),
                        逆_胜率=round((逆 > 0).mean() * 100, 1), 震荡_笔=len(震), 震荡_R=round(震.mean(), 2), 顺减逆=round(真, 2), 打乱后不小于真值的比例=round((np.array(ds) >= 真).mean() * 100)))
Rz = pd.DataFrame(res); print(Rz.to_string())
T.to_csv(os.path.join(OUT, f"1169_我重跑的逐笔_ETF核心假突破_k3_15分_缓冲0.1_变体{变体}.csv"), index=False, encoding="utf-8-sig")
Rz.to_csv(os.path.join(OUT, f"1169_我重跑_分大周期_变体{变体}.csv"), index=False, encoding="utf-8-sig")
print("合计笔", len(T), "做多", (T.方向 > 0).sum(), "做空", (T.方向 < 0).sum(), "做多每笔R", round(T[T.方向 > 0].RB.mean(), 3), "做空每笔R", round(T[T.方向 < 0].RB.mean(), 3))
print(T.groupby("名").size().to_dict())
