# -*- coding: utf-8 -*-
"""《1012》第二版的小挂件（跑批-5 · 2026-12-08）：只在默认做法的回踩区里找。所有判断都在一根 K 线收盘（或盘中到价）时做，只用这根和之前的。"""
import numpy as np
from numba import njit


@njit(cache=True)
def 到区(L, hD, st_s, en_s, t, 顶):
    """信号后 20 个交易日内（和默认挂单的有效期一样），第一根最低价 ≤ 回踩区上沿的小时线。"""
    for b in range(st_s, en_s):
        if hD[b] <= t: continue
        if hD[b] > t + 20: return -1
        if L[b] <= 顶: return b
    return -1


@njit(cache=True)
def 摆动点k(Lo, Hi, st, en, K):
    n = Lo.shape[0]; pl = np.zeros(n, np.bool_); ph = np.zeros(n, np.bool_)
    for s in range(st.shape[0]):
        for i in range(st[s] + K, en[s] - K):
            a = True; b = True
            for k in range(1, K + 1):
                if not (Lo[i] < Lo[i - k] and Lo[i] <= Lo[i + k]): a = False
                if not (Hi[i] > Hi[i - k] and Hi[i] >= Hi[i + k]): b = False
            pl[i] = a; ph[i] = b
    return pl, ph


@njit(cache=True)
def 均线(C, st, en, n=50):
    out = np.full(C.shape[0], np.nan); k = 2.0 / (n + 1)
    for s in range(st.shape[0]):
        e = np.nan; m = 0
        for i in range(st[s], en[s]):
            e = C[i] if np.isnan(e) else e + k * (C[i] - e); m += 1
            if m >= n: out[i] = e
    return out


@njit(cache=True)
def 均量(V, st, en, n):
    """前 n 根的均量（不含这一根）。"""
    out = np.full(V.shape[0], np.nan)
    for s in range(st.shape[0]):
        acc = 0.0
        for i in range(st[s], en[s]):
            if i - st[s] >= n: out[i] = acc / n; acc -= V[i - n]
            acc += V[i]
    return out


@njit(cache=True)
def 孕线(O, H, L, C, V, A, V10, hT, a, b1, 量过滤, 午间过滤):
    """母线 m、孕线 m+1（高点低于母线高点、低点高于母线低点）；之后 3 根内盘中涨过母线高点 + 0.01 就进（按 max(开盘, 价位)），
    先跌破母线低点就作废。止损 = 母线低点 - 0.25 倍小时 ATR。返回 (进场那根, 价, 止损) ；进场是盘中，同一根算先进后看止损。
    量过滤（Gemini 原样）：孕线的量 < 前 10 根均量的 6 成。午间过滤：孕线在美东 12:00–14:00 的不要。"""
    for m in range(a, b1 - 1):
        c = m + 1
        if not (H[c] < H[m] and L[c] > L[m]): continue
        if 量过滤 and not (V[c] < 0.6 * V10[c]): continue
        if 午间过滤 and hT[c] >= 1200 and hT[c] < 1400: continue
        if np.isnan(A[c]): continue
        lv = H[m] + 0.01
        for b in range(c + 1, min(c + 4, b1)):
            if H[b] >= lv:
                E = max(O[b], lv); S = L[m] - 0.25 * A[c]
                if E > S: return b, E, S
                break
            if L[b] < L[m]: break
    return -1, 0.0, 0.0


@njit(cache=True)
def 双底(O, H, L, C, V, A, V20, pl, ph, a, b1, 量过滤):
    """摆动点左右各 2 根。L1（回踩区里第一个摆动低点）→ 中间小高点 Hm → L2（不低于 L1 - 0.2 倍 ATR，L1 到 L2 不超过 20 根）；
    之后某根收盘站上 Hm 就在那根收盘进。止损 = min(L1, L2) - 0.25 倍 ATR。L2 比 L1 低太多 → L2 当新的 L1。
    量过滤（Gemini 原样）：L2 那根的量 < L1 那根；站上 Hm 那根的量 ≥ 前 20 根均量的 1.2 倍。"""
    K = 2; iL1 = -1; L1 = 0.0; Hm = -1.0; iL2 = -1; L2 = 0.0
    for b in range(a + K, b1):
        i = b - K
        if iL2 >= 0 and C[b] > Hm and not np.isnan(A[b]):
            if (not 量过滤) or (V[b] >= 1.2 * V20[b]):
                S = min(L1, L2) - 0.25 * A[b]
                if C[b] > S: return b, C[b], S
        if iL2 >= 0 and C[b] < min(L1, L2):
            iL1 = -1; Hm = -1.0; iL2 = -1
        if i < a - 3: continue
        if ph[i] and iL1 >= 0 and iL2 < 0:
            if H[i] > Hm: Hm = H[i]
        if pl[i]:
            if iL1 < 0:
                iL1 = i; L1 = L[i]; Hm = -1.0
            elif iL2 < 0 and Hm > 0:
                if L[i] >= L1 - 0.2 * A[i] and i - iL1 <= 20 and ((not 量过滤) or V[i] < V[iL1]):
                    iL2 = i; L2 = L[i]
                else:
                    iL1 = i; L1 = L[i]; Hm = -1.0
            elif iL2 < 0 and L[i] < L1:
                iL1 = i; L1 = L[i]; Hm = -1.0
    return -1, 0.0, 0.0


@njit(cache=True)
def 均线回踩(O, H, L, C, V, A, EMA, V20, a, b1, 严格):
    """小时 50 均线（指数均线）向上（比 5 根前高）；回踩区里第一次碰到（最低 ≤ 均线 + 0.3 倍 ATR）以后 10 根内，
    出现收在高位的阳线（收 > 开，收盘在这根高低的上 3 成里）就在那根收盘进；收盘跌到均线下方 1 倍 ATR 就作废。
    止损 = 碰线以来最低 - 0.3 倍 ATR。严格（Gemini 原样）：这根收盘还要高过前一根的开盘和最高，碰线前 2 根都缩量（< 前 20 根均量）。"""
    tch = -1
    for b in range(max(a, 5), b1):
        if np.isnan(EMA[b]) or np.isnan(A[b]) or np.isnan(EMA[b - 5]): continue
        if tch < 0:
            if EMA[b] > EMA[b - 5] and L[b] <= EMA[b] + 0.3 * A[b]:
                if 严格 and not (V[b - 1] < V20[b - 1] and V[b - 2] < V20[b - 2]): continue
                tch = b
            else:
                continue
        if b - tch > 10: return -1, 0.0, 0.0
        if C[b] < EMA[b] - A[b]: return -1, 0.0, 0.0
        rng = H[b] - L[b]
        if C[b] > O[b] and rng > 0 and (C[b] - L[b]) / rng >= 0.7 and ((not 严格) or (b > 0 and C[b] > max(O[b - 1], H[b - 1]))):
            lo = L[tch]
            for k in range(tch, b + 1): lo = min(lo, L[k])
            S = lo - 0.3 * A[b]
            if C[b] > S: return b, C[b], S
    return -1, 0.0, 0.0
