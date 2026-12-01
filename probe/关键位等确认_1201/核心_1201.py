# -*- coding: utf-8 -*-
"""《891》《894》关键位「跌破后反抽，确认没过才空；过了就反手做多」的核心算法（引擎外，engine/ 不动）。

一个「事件」= 一次跌破：
  颈线 N = 跌破那天之前 K 天的最低收盘；跌破 = 收盘 < N − b×ATR14（ATR 用跌破那天的）。同一只票上一次事件的反抽窗口没走完前，不再起新事件。
  反抽 = 跌破后 W 天内，第一根最高价 ≥ N − 0.5×ATR 的那天（记 j）。没反抽的事件不出单，只进随机对照的池子。
岔路（从 j 那天起看 10 根，谁先到算谁）：
  过了：收盘 ≥ N + r×ATR → 反手做多；
  确认没过（四种写法，各跑一遍）：
    1 一根拒绝（《891》中档）：收盘 < 前一天最低价，且收盘 < N
    2 两根拒绝（《891》另一版 / 《807》写法一）：前一天和这一天收盘都在 N 下方，且这一天收得更低（前一天不早于 j）
    3 假突破收回（《807》写法二）：从 j 起有一根最高价越过 N，之后（含当天）第一根收盘回到 N 下方
    4 均线压制（《807》写法三）：20 日线比 5 天前低、反抽那几天（跌破次日到 j）平均量 < 跌破前 20 天平均量、收盘 < 5 日线、收盘 < N
  到了就空（对照）：j 那天收盘直接空，不等确认、不反手。
止损：空 = 跌破次日到进场那天的最高价 + 0.3×ATR；多（《891》）= 跌破那天到进场那天的最低价 − 0.3×ATR；
      多（《807》版）= 进场那根最低价，但离进场价不超过 2×ATR，另加「收盘跌回 N 下方就走」。
出场（两边一样）：先看止损（同一根里止损和目标都碰到，算先止损）；到 1.5 倍风险平一半、止损挪到成本；之后收盘穿过 20 日线就走剩下的；
      空单另外「收盘站回 N 上方就走」；最多拿 250 根；到数据最后一天（2021-12-31 或面板最后一天）收盘强平，标记出来。
成本：每笔进出各扣一次，单边 c1（主表 5 个基点）、c2（算重 15 个基点），换算成 R 扣掉。
"""
import numpy as np
from numba import njit


@njit(cache=False)
def 指标(h, l, c, v):
    n = len(c); atr = np.full(n, np.nan); ma5 = np.full(n, np.nan); ma20 = np.full(n, np.nan); vma = np.full(n, np.nan)
    tr = np.full(n, np.nan)
    for i in range(1, n):
        if np.isfinite(h[i]) and np.isfinite(l[i]) and np.isfinite(c[i - 1]):
            tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    for i in range(n):
        if i >= 14:
            s = 0.0; k = 0
            for q in range(i - 13, i + 1):
                if np.isfinite(tr[q]): s += tr[q]; k += 1
            if k >= 10: atr[i] = s / k
        if i >= 4:
            ok = True; s = 0.0
            for q in range(i - 4, i + 1):
                if not np.isfinite(c[q]): ok = False; break
                s += c[q]
            if ok: ma5[i] = s / 5
        if i >= 19:
            ok = True; s = 0.0; sv = 0.0
            for q in range(i - 19, i + 1):
                if not np.isfinite(c[q]): ok = False; break
                s += c[q]; sv += v[q] if np.isfinite(v[q]) else 0.0
            if ok: ma20[i] = s / 20; vma[i] = sv / 20
    return atr, ma5, ma20, vma


@njit(cache=False)
def 出场(o, h, l, c, ma20, m, E, S, side, N, 颈线走, 末):
    risk = (E - S) * side
    if not (risk > 0): return np.nan, -1, 0
    T = E + side * 1.5 * risk; w = 1.0; pnl = 0.0; taken = False; St = S
    k = m
    while True:
        k += 1
        if k > 末: return np.nan, -1, 0
        if not np.isfinite(c[k]): continue
        oo = o[k] if np.isfinite(o[k]) else c[k]
        if side > 0:
            if l[k] <= St:
                px = min(oo, St); pnl += w * (px - E); return pnl / risk, k, 0
            if (not taken) and h[k] >= T:
                px = max(oo, T); pnl += 0.5 * (px - E); w = 0.5; taken = True; St = E
            if taken and np.isfinite(ma20[k]) and c[k] < ma20[k]:
                pnl += w * (c[k] - E); return pnl / risk, k, 0
            if 颈线走 and c[k] < N:
                pnl += w * (c[k] - E); return pnl / risk, k, 0
        else:
            if h[k] >= St:
                px = max(oo, St); pnl += w * (E - px); return pnl / risk, k, 0
            if (not taken) and l[k] <= T:
                px = min(oo, T); pnl += 0.5 * (E - px); w = 0.5; taken = True; St = E
            if taken and np.isfinite(ma20[k]) and c[k] > ma20[k]:
                pnl += w * (E - c[k]); return pnl / risk, k, 0
            if 颈线走 and c[k] > N:
                pnl += w * (E - c[k]); return pnl / risk, k, 0
        if k - m >= 250 or k == 末:
            pnl += w * side * (c[k] - E); return pnl / risk, k, (1 if k == 末 else 0)


@njit(cache=False)
def 确认(h, l, c, v, ma5, ma20, vma, t, j, m, N, 法, poked):
    if c[m] >= N: return False
    if 法 == 1:
        return m >= 1 and np.isfinite(l[m - 1]) and c[m] < l[m - 1]
    if 法 == 2:
        return m - 1 >= j and np.isfinite(c[m - 1]) and c[m - 1] < N and c[m] < c[m - 1]
    if 法 == 3:
        return poked
    if 法 == 4:
        if m < 5 or not (np.isfinite(ma20[m]) and np.isfinite(ma20[m - 5]) and np.isfinite(ma5[m])): return False
        if not (ma20[m] < ma20[m - 5] and c[m] < ma5[m]): return False
        s = 0.0; k = 0
        for q in range(t + 1, j + 1):
            if np.isfinite(v[q]): s += v[q]; k += 1
        pv = vma[t - 1] if t >= 1 else np.nan
        return k > 0 and np.isfinite(pv) and (s / k) < pv
    return False


@njit(cache=False)
def 写(out, q, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10):
    out[q, 0] = a0; out[q, 1] = a1; out[q, 2] = a2; out[q, 3] = a3; out[q, 4] = a4; out[q, 5] = a5
    out[q, 6] = a6; out[q, 7] = a7; out[q, 8] = a8; out[q, 9] = a9; out[q, 10] = a10


# 一行单子：类别, 跌破日 t, 进场日 m, 出场日 x, 方向, R(c1), R(c2), 进场价, 止损, 颈线, 是否到末日强平
# 类别：0 到了就空；1..4 确认没过就空（写法 1..4）；11..14 先过了就反手多（相对写法 1..4，《891》止损）；21..24 同上但《807》止损；30 只看过没过、不管确认（纯反手多，《891》止损）
@njit(cache=False)
def 跑一只(o, h, l, c, v, atr, ma5, ma20, vma, K, b, W, r, c1, c2, 始, 末, 只多):
    n = len(c); out = np.full((n // 2 + 10, 11), np.nan); q = 0
    ev = np.full((n // 2 + 10, 4), -1.0); ne = 0           # 事件：t, N, j, 0
    skip = -1; t = max(K, 20)
    while t <= 末:
        if t <= skip or not np.isfinite(c[t]) or not np.isfinite(atr[t]): t += 1; continue
        N = np.inf; ok = True
        for p in range(t - K, t):
            if not np.isfinite(c[p]): ok = False; break
            if c[p] < N: N = c[p]
        if (not ok) or not (c[t] < N - b * atr[t]): t += 1; continue
        j = -1
        for p in range(t + 1, min(t + W, 末) + 1):
            if np.isfinite(h[p]) and h[p] >= N - 0.5 * atr[t]: j = p; break
        if t >= 始:
            ev[ne, 0] = t; ev[ne, 1] = N; ev[ne, 2] = j; ne += 1
        skip = t + W
        if j < 0 or t < 始: t += 1; continue
        # 到了就空
        if not 只多:
            hi = -np.inf
            for p in range(t + 1, j + 1):
                if np.isfinite(h[p]) and h[p] > hi: hi = h[p]
            E = c[j]; S = hi + 0.3 * atr[j]
            R, x, f = 出场(o, h, l, c, ma20, j, E, S, -1, N, True, 末)
            if x >= 0:
                cr = (E / (S - E)) * 2
                写(out, q, 0, t, j, x, -1, R - cr * c1, R - cr * c2, E, S, N, f); q += 1
        # 四种确认写法各自的岔路
        for 法 in range(1, 5):
            poked = False; side = 0; mm = -1
            for m in range(j, min(j + 10, 末) + 1):
                if not np.isfinite(c[m]) or not np.isfinite(atr[m]): continue
                if h[m] > N: poked = True
                if c[m] >= N + r * atr[m]: side = 1; mm = m; break
                if 确认(h, l, c, v, ma5, ma20, vma, t, j, m, N, 法, poked): side = -1; mm = m; break
            if side == -1 and not 只多:
                hi = -np.inf
                for p in range(t + 1, mm + 1):
                    if np.isfinite(h[p]) and h[p] > hi: hi = h[p]
                E = c[mm]; S = hi + 0.3 * atr[mm]
                R, x, f = 出场(o, h, l, c, ma20, mm, E, S, -1, N, True, 末)
                if x >= 0:
                    cr = (E / (S - E)) * 2
                    写(out, q, 法, t, mm, x, -1, R - cr * c1, R - cr * c2, E, S, N, f); q += 1
            if side == 1:
                lo = np.inf
                for p in range(t, mm + 1):
                    if np.isfinite(l[p]) and l[p] < lo: lo = l[p]
                E = c[mm]
                for 版 in (0, 1):
                    S = (lo - 0.3 * atr[mm]) if 版 == 0 else max(l[mm], E - 2 * atr[mm])
                    R, x, f = 出场(o, h, l, c, ma20, mm, E, S, 1, N, 版 == 1, 末)
                    if x >= 0:
                        cr = (E / (E - S)) * 2
                        写(out, q, 10 + 法 + 10 * 版, t, mm, x, 1, R - cr * c1, R - cr * c2, E, S, N, f); q += 1
        # 纯反手多
        mm = -1
        for m in range(j, min(j + 10, 末) + 1):
            if np.isfinite(c[m]) and np.isfinite(atr[m]) and c[m] >= N + r * atr[m]: mm = m; break
        if mm >= 0:
            lo = np.inf
            for p in range(t, mm + 1):
                if np.isfinite(l[p]) and l[p] < lo: lo = l[p]
            E = c[mm]; S = lo - 0.3 * atr[mm]
            R, x, f = 出场(o, h, l, c, ma20, mm, E, S, 1, N, False, 末)
            if x >= 0:
                cr = (E / (E - S)) * 2
                写(out, q, 30, t, mm, x, 1, R - cr * c1, R - cr * c2, E, S, N, f); q += 1
        t += 1
    return out[:q], ev[:ne]


@njit(cache=False)
def 随机池(o, h, l, c, atr, ma20, ev, 末, c1):
    """每个事件（不管有没有反抽）：跌破后第 1~20 天每天收盘进，空和多各算一遍，止损和出场照上面（空：跌破次日起最高价 + 0.3ATR、收盘站回 N 就走；多：跌破那天起最低价 − 0.3ATR）。"""
    ne = ev.shape[0]; RS = np.full((ne, 20), np.nan); RL = np.full((ne, 20), np.nan); XS = np.full((ne, 20), -1.0); XL = np.full((ne, 20), -1.0)
    for e in range(ne):
        t = int(ev[e, 0]); N = ev[e, 1]; hi = -np.inf; lo = l[t] if np.isfinite(l[t]) else np.inf
        for d in range(1, 21):
            m = t + d
            if m > 末: break
            if np.isfinite(h[m]) and h[m] > hi: hi = h[m]
            if np.isfinite(l[m]) and l[m] < lo: lo = l[m]
            if not (np.isfinite(c[m]) and np.isfinite(atr[m])): continue
            E = c[m]; S = hi + 0.3 * atr[m]
            R, x, f = 出场(o, h, l, c, ma20, m, E, S, -1, N, True, 末)
            if x >= 0: RS[e, d - 1] = R - (E / (S - E)) * 2 * c1; XS[e, d - 1] = x
            S = lo - 0.3 * atr[m]
            R, x, f = 出场(o, h, l, c, ma20, m, E, S, 1, N, False, 末)
            if x >= 0: RL[e, d - 1] = R - (E / (E - S)) * 2 * c1; XL[e, d - 1] = x
    return RS, RL, XS, XL
