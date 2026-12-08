# -*- coding: utf-8 -*-
"""《1012》小挂件的核心（跑批-5 · 2026-12-08）：小周期 K 线上的摆动点、两样小挂件（假跌破收回二次确认、盘涨数次数）、按小周期 K 线走的出场。

所有判断都在一根 K 线收盘时做，只用这根和之前的 K 线；摆动点左右各 3 根，要等右边 3 根走完（第 i 根的摆动点到第 i+3 根收盘才算知道）。
出场（和默认做法一样，只是在小周期 K 线上走）：碰止损按 min(开盘, 止损) 全走；到进场价 + 1.5 倍风险按 max(开盘, 价位) 平一半，止损挪到进场价；
拿满 120 个交易日那天最后一根收盘走；数据断了按最后一根收盘走。同一根 K 线上止损和目标都碰到，先算止损（偏保守）。
"""
import numpy as np
from numba import njit

K_ = 3


@njit(cache=True)
def 摆动点(Lo, Hi, st, en):
    n = Lo.shape[0]; pl = np.zeros(n, np.bool_); ph = np.zeros(n, np.bool_)
    for s in range(st.shape[0]):
        for i in range(st[s] + K_, en[s] - K_):
            a = True; b = True
            for k in range(1, K_ + 1):
                if not (Lo[i] < Lo[i - k]): a = False
                if not (Lo[i] <= Lo[i + k]): a = False
                if not (Hi[i] > Hi[i - k]): b = False
                if not (Hi[i] >= Hi[i + k]): b = False
            pl[i] = a; ph[i] = b
    return pl, ph


@njit(cache=True)
def 小ATR(O, H, L, C, st, en, n=14):
    out = np.full(C.shape[0], np.nan)
    for s in range(st.shape[0]):
        acc = 0.0; cnt = 0; buf = np.zeros(n); p = 0
        for i in range(st[s], en[s]):
            tr = H[i] - L[i]
            if i > st[s]:
                tr = max(tr, abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
            if cnt < n: buf[cnt] = tr; acc += tr; cnt += 1
            else: acc += tr - buf[p]; buf[p] = tr; p = (p + 1) % n
            if cnt == n: out[i] = acc / n
    return out


@njit(cache=True)
def 窗口(hD, st_s, en_s, t, N):
    """信号那天 t 收盘以后：b0 = t 之后第一根；b1 = 第 t+N 个交易日的最后一根（不含）。"""
    b0 = st_s
    while b0 < en_s and hD[b0] <= t: b0 += 1
    b1 = b0
    while b1 < en_s and hD[b1] <= t + N: b1 += 1
    return b0, b1


@njit(cache=True)
def 挂件一(O, H, L, C, A, pl, st_s, b0, b1, M):
    """假跌破收回、二次确认。返回 (进场那根, 进场价, 止损, 假跌破那根) 或 (-1, …)。
    最近摆动低点 SL（第 b 根时只用到 b-1 根收盘前已经确认的）；收盘跌破 SL = 假跌破开始，之后 M 根内收盘站回 SL = 收回；
    收回以后记最高 P、P 之后的最低 T；回踩够深（P - T ≥ 0.5 倍小周期 ATR）而且没收盘跌破假跌破的最低点，某根收盘站上 P 就进（那根收盘价）。
    收盘跌破假跌破最低点，或 M 根内没收回 → 作废，重新找。止损 = 假跌破最低点 - 0.25 倍小周期 ATR（进场那根的 ATR）。"""
    SL = np.nan; 状 = 0; brk = -1; fb = 0.0; ref = 0.0; P = -1.0; T = 1e18
    s0 = max(st_s + K_ + 1, b0 - 200)
    for b in range(s0, b1):
        i = b - 1 - K_
        if i >= st_s and pl[i]: SL = L[i]
        if 状 == 0:
            if b >= b0 and not np.isnan(SL) and C[b] < SL:
                状 = 1; brk = b; fb = L[b]; ref = SL
        elif 状 == 1:
            fb = min(fb, L[b])
            if C[b] > ref and b - brk <= M:
                状 = 2; P = H[b]; T = 1e18
            elif b - brk >= M:
                状 = 0
        else:
            if C[b] < fb:
                状 = 0; continue
            if P - T >= 0.5 * A[b] and C[b] > P and not np.isnan(A[b]):
                S = fb - 0.25 * A[b]
                if S < C[b]: return b, C[b], S, brk
                状 = 0; continue
            if H[b] > P: P = H[b]; T = 1e18
            else: T = min(T, L[b])
    return -1, 0.0, 0.0, -1


@njit(cache=True)
def 挂件三(O, H, L, C, pl, ph, st_s, b0, b1, 第几次, out_push, 推到):
    """盘涨数次数。从窗口开头起按确认的先后读摆动点：第一个摆动低点 = 起涨点 L0；之后每「一个摆动高点 + 一个更高的摆动低点」算一次回踩；
    摆动低点不比上一个高 → 从它重新数。第 k 次回踩的低点确认的那根（右边 3 根走完）收盘进。止损 = L0 的最低价。
    同时记前 4 次上推的涨幅（高点 - 前一个低点），一直数到 推到（不受进场窗口限制），给「第 4 次是不是更大」用。"""
    L0 = np.nan; 上低 = np.nan; 有高 = False; 高 = -1.0; n = 0; 进 = -1; E = 0.0; S = 0.0
    np_ = 0
    for b in range(b0 + K_, 推到):
        i = b - K_
        if i < b0: continue
        if ph[i]:
            if not np.isnan(L0):
                if (not 有高) or H[i] > 高: 高 = H[i]
                有高 = True
        if pl[i]:
            if np.isnan(L0):
                L0 = L[i]; 上低 = L[i]; 有高 = False; n = 0; np_ = 0
            elif 有高:
                if L[i] > 上低:
                    if np_ < 4: out_push[np_] = 高 - 上低; np_ += 1
                    n += 1; 上低 = L[i]; 有高 = False
                    if n == 第几次 and 进 < 0 and b < b1 and C[b] > L0:
                        进 = b; E = C[b]; S = L0
                else:
                    if 进 >= 0: break
                    L0 = L[i]; 上低 = L[i]; 有高 = False; n = 0; np_ = 0
            else:
                if L[i] < 上低:
                    if 进 >= 0: break
                    if n == 0: L0 = L[i]; 上低 = L[i]
                    else: L0 = L[i]; 上低 = L[i]; n = 0; np_ = 0
        if 进 >= 0 and np_ >= 4: break
    if np_ < 4:
        for k in range(np_, 4): out_push[k] = np.nan
    return 进, E, S


@njit(cache=True)
def 出场(O, H, L, C, hD, e_next, en_s, E, S, 止损起, 最后天):
    """从第 e_next 根起走；止损从第 止损起 根起才生效；最后天 = 进场那天 + 120 个交易日。
    返回 (R 倍数, 半天, 半价, 终天, 终价, 是否止损走, 是否平过半)。"""
    R = E - S; 半 = False; 半天 = -1; 半价 = 0.0; st = S
    if R <= 0: return np.nan, -1, 0.0, -1, 0.0, False, False
    tgt = E + 1.5 * R; last = e_next - 1
    for b in range(e_next, en_s):
        if hD[b] > 最后天:
            break
        last = b
        if b >= 止损起 and L[b] <= st:
            px = min(O[b], st)
            r = (0.5 * (半价 - E) + 0.5 * (px - E)) / R if 半 else (px - E) / R
            return r, 半天, 半价, hD[b], px, True, 半
        if (not 半) and H[b] >= tgt:
            半 = True; 半天 = hD[b]; 半价 = max(O[b], tgt); st = E
    if last < e_next:
        return np.nan, -1, 0.0, -1, 0.0, False, False
    px = C[last]
    r = (0.5 * (半价 - E) + 0.5 * (px - E)) / R if 半 else (px - E) / R
    return r, 半天, 半价, hD[last], px, False, 半
