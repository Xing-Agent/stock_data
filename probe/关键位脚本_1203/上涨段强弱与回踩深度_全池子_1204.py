# -*- coding: utf-8 -*-
"""《962》上涨段有多强，和之后回踩有多深（丁 · 2026-12-04）

池子：含退市的补全池子（2005–2014，补退市面板）和 2015–2021 面板，只算当天在流动性池里的票。日线。只读到 2021-12-31。
算法照 key_levels.py：摆动点左右各 5 根确认（左边严格更低 / 更高）；之字转向相邻两个拐点至少差 3 倍 ATR14（ATR 用拐点那天的）。

下单那一刻知道什么（先查）：
  · 「一个回踩过程」从一个摆动高点 H 开始。H 要等右边 5 根走完才确认，所以**决定的那一天 = H 之后第 5 根收盘**（记作 D）。
  · 上涨段 = 到 D 为止、只用已经确认的摆动点连出来的之字转向里，H 前面那个低点 L → H（H 要比 L 高出 3 倍 ATR 以上；H 比之前的高点低就不算新的一段）。
    不用「之后的回踩够不够 3 倍 ATR」来认 H（那要事后才知道，会把浅的回踩全丢掉）。
  · 三把尺子只用 L→H 这一段（D 那天都知道）：① 上涨途中最大的一次回撤 ÷ 当时已有的涨幅（已有涨幅过三成以后才算）；② 涨幅 ÷ H 那天的 ATR14；③ 这一段里收盘在 20 日线上方的天数占比。
  · 卡里的三样只用 H 后 5 根（D 那天都知道）：回踩用时（5 根）不超过上涨用时、回踩 5 根的均量 < 上涨段均量、这 5 根收盘都在 20 日线上。
  · 回踩最深到哪 = 从 H 第二天起，到「再创新高（最高价过 H）」或「跌破起点（最低价破 L）」为止的最低价（这是事后的结果，只拿来当答案，不拿来分组）。到 2021 年底都没分出来的不算。
  · 等回踩的模拟（第 4 项）：D 收盘后挂单在 H − 起等档 × 涨幅，从 D+1 起成交（按 min(开盘, 挂单价)）。
    没成交前：收盘跌破 0.618 底线就撤单；先创新高就算错过；60 天没成交也撤。
    止损 = 0.618 底线 − 0.5 ATR（D 那天的 ATR），第一目标 = H。成交当天碰到止损算止损（偏保守）；同一天先算止损再算目标；最多拿 60 天。
用法：python3 上涨段强弱与回踩深度_全池子_1204.py
"""
import os, sys
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); D2 = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
OUT = os.path.join(HERE, "out_962"); os.makedirs(OUT, exist_ok=True)
档 = np.array([0.382, 0.5, 0.618])
NF = 14 + 3 * 6   # 每条记录的字段数


@njit(cache=True)
def 一只票(O, H, L, C, V, A, S20, M, 底, 截止):
    n = len(C); out = np.full((4000, NF), np.nan); no = 0
    # 摆动点
    isH = np.zeros(n, np.bool_); isL = np.zeros(n, np.bool_)
    for i in range(5, n - 5):
        if np.isnan(H[i]) or np.isnan(L[i]): continue
        okh = True; okl = True
        for u in range(i - 5, i + 6):
            if u == i: continue
            if np.isnan(H[u]) or np.isnan(L[u]): okh = False; okl = False; break
            if u < i:
                if not (H[u] < H[i]): okh = False
                if not (L[u] > L[i]): okl = False
            else:
                if H[u] > H[i]: okh = False
                if L[u] < L[i]: okl = False
        isH[i] = okh; isL[i] = okl
    # 之字转向，按确认顺序（拐点 i 在 i+5 确认）一个个加
    pi = np.full(n, -1, np.int64); pt = np.zeros(n, np.int64); pv = np.zeros(n); np_ = 0
    for i in range(5, n - 5):
        for typ in (1, 0):                       # 同一天既是高点又是低点的极少，先低后高
            if typ == 1 and not isL[i]: continue
            if typ == 0 and not isH[i]: continue
            v = L[i] if typ == 1 else H[i]; a = A[i]
            if np.isnan(a): continue
            newleg = False
            if np_ == 0:
                pi[0] = i; pt[0] = typ; pv[0] = v; np_ = 1; continue
            if pt[np_ - 1] == typ:
                if (typ == 0 and v > pv[np_ - 1]) or (typ == 1 and v < pv[np_ - 1]):
                    pi[np_ - 1] = i; pv[np_ - 1] = v
                    if typ == 0 and np_ >= 2: newleg = True
            elif abs(v - pv[np_ - 1]) >= 3 * a:
                pi[np_] = i; pt[np_] = typ; pv[np_] = v; np_ += 1
                if typ == 0: newleg = True
            if not newleg: continue
            # 一个回踩过程：L → H，决定日 D = H + 5
            si = pi[np_ - 2]; sv = pv[np_ - 2]; ei = i; ev = v; D = ei + 5; rng = ev - sv
            if D >= n or D > 截止 or (not M[ei]) or rng <= 0 or ei - si < 3: continue
            # 尺子
            run = sv; worst = 0.0
            for q in range(si, ei + 1):
                if H[q] > run: run = H[q]
                if run - sv > 0.3 * rng:
                    w = (run - L[q]) / (run - sv)
                    if w > worst: worst = w
            up = 0; cnt = 0
            for q in range(si, ei + 1):
                if not np.isnan(S20[q]):
                    cnt += 1
                    if C[q] > S20[q]: up += 1
            r3 = up / cnt if cnt > 0 else np.nan
            # 卡里三样（只看 H 后 5 根）
            vl = 0.0; nl = 0
            for q in range(si, ei + 1):
                if not np.isnan(V[q]): vl += V[q]; nl += 1
            vp = 0.0; npb = 0; hold = 1.0
            for q in range(ei + 1, D + 1):
                if not np.isnan(V[q]): vp += V[q]; npb += 1
                if not np.isnan(S20[q]) and C[q] < S20[q]: hold = 0.0
            shrink = 1.0 if (nl > 0 and npb > 0 and vp / npb < vl / nl) else 0.0
            usetime = 1.0 if 5 <= ei - si else 0.0
            # 结果：回踩最深（新高或破起点为止）
            mn = 1e18; res = 0.0; endd = -1
            for q in range(ei + 1, min(n, 截止 + 1)):
                if np.isnan(L[q]): continue
                if L[q] < mn: mn = L[q]
                if L[q] < sv: res = -1.0; endd = q; break
                if H[q] > ev: res = 1.0; endd = q; break
            depth = (ev - mn) / rng if res != 0 else np.nan
            if no >= 4000: break
            r = out[no]; no += 1
            r[0] = si; r[1] = ei; r[2] = sv; r[3] = ev; r[4] = A[ei]; r[5] = worst; r[6] = rng / A[ei]; r[7] = r3
            r[8] = usetime; r[9] = shrink; r[10] = hold; r[11] = res; r[12] = depth; r[13] = endd
            # 等回踩模拟：三个起等档
            aD = A[D] if not np.isnan(A[D]) else A[ei]
            Pb = ev - 底 * rng; stop = Pb - 0.5 * aD
            for g in range(3):
                f = 档[g]; Pe = ev - f * rng; st = 0.0; R = np.nan; dd = 0.0   # st: 0 没成交 1 目标 -1 止损 2 到时 3 撤单(破底线) 4 错过(先新高) 5 过期 6 数据完
                # D 那天收盘前已经收盘破底线：直接作废
                bad = False
                for q in range(ei + 1, D + 1):
                    if not np.isnan(C[q]) and C[q] < Pb: bad = True
                if bad:
                    st = 3.0
                else:
                    fill = -1; E = 0.0; st = 5.0
                    for q in range(D + 1, min(n, D + 61)):
                        if q > 截止: st = 6.0; break
                        if np.isnan(L[q]): continue
                        if L[q] <= Pe:
                            E = Pe if np.isnan(O[q]) else min(O[q], Pe); fill = q; break
                        if H[q] > ev: st = 4.0; break
                        if C[q] < Pb: st = 3.0; break
                    if fill >= 0:
                        st = 6.0
                        if L[fill] <= stop:
                            st = -1.0; R = (stop - E) / (E - stop); dd = 0.0
                        else:
                            done = False
                            for q in range(fill + 1, min(n, fill + 61)):
                                if q > 截止: done = True; break
                                if np.isnan(L[q]): continue
                                if L[q] <= stop:
                                    px = stop if np.isnan(O[q]) else min(O[q], stop); st = -1.0; R = (px - E) / (E - stop); dd = q - fill; done = True; break
                                if H[q] >= ev:
                                    px = ev if np.isnan(O[q]) else max(O[q], ev); st = 1.0; R = (px - E) / (E - stop); dd = q - fill; done = True; break
                            if not done:
                                q = min(n - 1, fill + 60); st = 2.0; R = (C[q] - E) / (E - stop); dd = 60
                r[14 + g * 6] = st; r[15 + g * 6] = R; r[16 + g * 6] = (ev - E) / (E - stop) if (st == 1.0 or st == -1.0 or st == 2.0 or st == 6.0) and E > stop else np.nan
                r[17 + g * 6] = dd; r[18 + g * 6] = Pe; r[19 + g * 6] = stop
    return out[:no]


if __name__ == "__main__":
    allrec = []
    for 段, a, b in (("一", "2005-01-01", "2014-12-31"), ("二", "2015-01-01", "2021-12-31")):
        z = np.load(os.path.join(D2, f"数_{段}.npz"), allow_pickle=True); O, H, L, C, A, M = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
        V = np.load(os.path.join(D2, f"量_{段}.npz"))["V"].astype(float); idx = pd.to_datetime(z["idx"]); syms = z["syms"]
        S20 = pd.DataFrame(C).rolling(20, min_periods=20).mean().to_numpy()
        截止 = int(np.searchsorted(idx.values, np.datetime64("2021-12-31"), side="right") - 1)
        d0 = int(np.searchsorted(idx.values, np.datetime64(a)))
        for j in range(C.shape[1]):
            rec = 一只票(O[:, j], H[:, j], L[:, j], C[:, j], V[:, j], A[:, j], S20[:, j], M[:, j], 0.618, 截止)
            if len(rec) == 0: continue
            rec = rec[(rec[:, 1] >= d0)]
            if len(rec) == 0: continue
            df = pd.DataFrame(rec); df["票"] = syms[j]; df["段"] = "2005-2014" if 段 == "一" else "2015-2021"; df["H日"] = idx[rec[:, 1].astype(int)].strftime("%Y-%m-%d")
            allrec.append(df)
        print(段, sum(len(x) for x in allrec), flush=True)
    df = pd.concat(allrec, ignore_index=True)
    cols = ["si", "ei", "L价", "H价", "ATR", "尺1_途中最大回撤占比", "尺2_涨幅几倍ATR", "尺3_20日线上方占比", "卡_用时", "卡_缩量", "卡_守20", "结果", "回踩最深", "结果日"]
    for f in ("0.382", "0.5", "0.618"): cols += [f"{f}_状态", f"{f}_R", f"{f}_到目标几R", f"{f}_拿几天", f"{f}_挂单价", f"{f}_止损"]
    df.columns = cols + ["票", "段", "H日"]
    df.to_parquet(os.path.join(OUT, "每个回踩过程.parquet")); print("DONE", len(df))
