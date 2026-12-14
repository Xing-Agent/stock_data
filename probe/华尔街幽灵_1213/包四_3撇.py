"""《1062》包四 3′：第二个顶 · Lin 的做法（主档）。底子同包四（包三默认档单子，L=40；三笔加仓 4:4:2 算不过不加 / 只做第一笔 40%）；目标位同包四。
  第一个顶：最高碰到过目标以后的最高价（再高出 0.5ATR 换新顶）。回踩 ≥ D 个 ATR（D = 1 主档 / 1.5 / 2）以后，再上到第一个顶 ±0.5ATR 以内 = 第二个顶；
     区间顶 = 两个顶里高的，区间底 = 两顶之间的最低。
  怎么上来的：到第二个顶那天及之前共 M 天里至少 U 天收涨、每天振幅都 < 1ATR、没有一天量 > 1.5 倍均量 = 盘涨 → 不平，继续拿。（U/M = 4/5 主档、3/5、5/7）
     不是盘涨 → 当天收盘平 S（50% 主档 / 30% / 70%）。
  加回来：这只票周线 30 定义在涨的时候，最低跌破区间底、又在 K 天内收盘回到区间底上方（K = 3 主档 / 5）→ 下一天开盘把平掉的那部分加回来，止损 = 假跌破最低 − 0.3ATR；
     另一档：回踩到区间下三分之一且收阳就加回（止损 = 当天最低 − 0.3ATR）。大周期不在涨不加回。只加回一次。
  其余仓位照底子的止损走（没有 1.5R 平一半）；最多拿 120 天。成本每次 5 个基点。盈亏占计划总资金 %。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"; sys.path.insert(0, HERE); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import 包三 as P3, 包四 as P4, 行情标签 as G
FEE = 0.0005

@njit(cache=True)
def 走(O, H, L, C, V, VA, A, RG, j, t, hi, lo, a, T, w1, w2, w3, 加, D, U, M, S, K, 加回法):
    """返回 pct, 种类(0没到第二个顶 1盘涨 2平了), 盘涨后突破过区间顶, 平了以后区间维持天数, 加回了没有, 加回那部分R, 加回那部分pct"""
    n = C.shape[0]; k = t + 1; E1 = O[k, j]
    if not (E1 == E1): return np.nan, 0, 0, -1, 0, np.nan, np.nan, np.nan
    st = lo - 0.3 * a; R1 = E1 - st
    if not (R1 > 0): return np.nan, 0, 0, -1, 0, np.nan, np.nan, np.nan
    mid = (hi + lo) / 2; h = hi - lo
    qty = w1; cost = w1 * E1; cash = -w1 * E1 * (1 + FEE); fills = 1
    上 = 0; 加二 = False; 加三 = False; brk = -1; pend2 = False; pend3 = False; 回踩低 = 0.0
    到目标 = False; P1 = 0.0; d1 = -1; 回调 = False; 低点 = 1e18; 种类 = 0; 区顶 = 0.0; 区底 = 0.0; d2 = -1
    卖量 = 0.0; rB = np.nan; 突破过 = 0; 区间天 = -1; 加回 = 0; qB = 0.0; EB = 0.0; stB = 0.0; 破日 = -1; pendB = False; Rb = np.nan; Pb = np.nan; last = k
    for d in range(k, min(n, k + 121)):
        o = O[d, j]; hh = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        last = d; aa = A[d - 1, j]
        if d > k and (pend2 or pend3) and o == o and 种类 == 0:
            w = w2 if pend2 else w3; navg = (cost + w * o) / (qty + w)
            if o - aa >= navg + 0.1 * aa:
                qty += w; cost += w * o; cash -= w * o * (1 + FEE); fills += 1
                if pend2:
                    m5 = 1e18
                    for u in range(max(k, d - 5), d):
                        if L[u, j] < m5: m5 = L[u, j]
                    st = max(st, max(m5 - 0.2 * aa, E1))
                else: st = max(st, 回踩低 - 0.3 * aa)
            if pend2: 加二 = True
            else: 加三 = True
            pend2 = False; pend3 = False
        if pendB and o == o:
            qB = 卖量; EB = o; cash -= qB * o * (1 + FEE); 加回 = 1; pendB = False; rB = (EB - stB) / EB
        # 止损（主仓位、加回那部分分开）
        if qB > 0 and l <= stB:
            px = min(o, stB) if o == o else stB; cash += qB * px * (1 - FEE)
            Rb = (px * (1 - FEE) - EB * (1 + FEE)) / (EB - stB); Pb = qB * (px - EB) * 100 / E1; qB = 0.0
        if d > k and qty > 0 and l <= st:
            px = min(o, st) if o == o else st; cash += qty * px * (1 - FEE); qty = 0.0
        if qty <= 0 and qB <= 0 and d > k: return cash * 100 / E1, 种类, 突破过, 区间天, 加回, Rb, Pb, rB
        # 第二个顶
        if 种类 == 0:
            if not 到目标 and hh >= T: 到目标 = True; P1 = hh; d1 = d; 回调 = False; 低点 = 1e18
            elif 到目标:
                if hh > P1 + 0.5 * aa: P1 = hh; d1 = d; 回调 = False; 低点 = 1e18
                elif hh > P1 and not 回调: P1 = hh; d1 = d
                if d > d1: 低点 = min(低点, l)
                if (not 回调) and l <= P1 - D * aa: 回调 = True
                if 回调 and hh >= P1 - 0.5 * aa and hh <= P1 + 0.5 * aa:
                    d2 = d; 区顶 = max(P1, hh); 区底 = 低点
                    up = 0; ok = True
                    for u in range(d - M + 1, d + 1):
                        if C[u, j] > C[u - 1, j]: up += 1
                        if H[u, j] - L[u, j] >= A[u - 1, j]: ok = False
                        if VA[u, j] > 0 and V[u, j] > 1.5 * VA[u, j]: ok = False
                    if ok and up >= U: 种类 = 1
                    else:
                        种类 = 2; 卖量 = qty * S; cash += 卖量 * c * (1 - FEE); cost *= (1 - S); qty -= 卖量
        elif d > d2:
            if 种类 == 1 and c > 区顶 + 0.25 * aa: 突破过 = 1
            if 种类 == 2 and 区间天 < 0 and (c > 区顶 + 0.25 * aa or c < 区底 - 0.25 * aa): 区间天 = d - d2
            if 种类 == 2 and 加回 == 0 and not pendB and RG[d, j] == 1:
                if 加回法 == 0:
                    if l < 区底 and 破日 < 0: 破日 = d; 破低 = l
                    if 破日 >= 0:
                        if l < 破低: 破低 = l
                        if c > 区底 and d - 破日 <= K: pendB = True; stB = 破低 - 0.3 * aa
                        elif d - 破日 > K: 破日 = -1
                else:
                    if l <= 区底 + (区顶 - 区底) / 3 and c > o and c > 区底: pendB = True; stB = l - 0.3 * aa
        if 加 == 1 and 种类 == 0:
            if (not 加二) and not pend2 and brk < 0:
                if c > mid: 上 += 1
                else: 上 = 0
                if 上 >= 2 and d >= k + 1:
                    rng_ = max(H[d, j], H[d - 1, j]) - min(L[d, j], L[d - 1, j])
                    if rng_ <= 0.35 * h and VA[d, j] > 0 and V[d, j] <= 0.85 * VA[d, j] and V[d - 1, j] <= 0.85 * VA[d - 1, j]: pend2 = True
            if brk < 0 and c >= hi + 0.25 * aa and hh > l and (c - l) / (hh - l) >= 0.7 and VA[d, j] > 0 and V[d, j] >= 1.6 * VA[d, j]: brk = d
            elif brk >= 0 and (not 加三) and not pend3 and d <= brk + 6 and d > brk:
                if l <= hi + 0.25 * aa and l >= hi - 0.25 * aa and c >= hi - 0.15 * aa and c > o: pend3 = True; 回踩低 = l
    if qB > 0:
        Rb = (C[last, j] * (1 - FEE) - EB * (1 + FEE)) / (EB - stB); Pb = qB * (C[last, j] - EB) * 100 / E1
    if 种类 == 2 and 区间天 < 0: 区间天 = last - d2
    return (cash + (qty + qB) * C[last, j] * (1 - FEE)) * 100 / E1, 种类, 突破过, 区间天, 加回, Rb, Pb, rB

if __name__ == "__main__":
    rows = []
    档们 = [("主档 D1 4/5 平50% 3天收回", 1.0, 4, 5, 0.5, 3, 0), ("D1.5", 1.5, 4, 5, 0.5, 3, 0), ("D2", 2.0, 4, 5, 0.5, 3, 0),
           ("盘涨3/5", 1.0, 3, 5, 0.5, 3, 0), ("盘涨5/7", 1.0, 5, 7, 0.5, 3, 0), ("平30%", 1.0, 4, 5, 0.3, 3, 0), ("平70%", 1.0, 4, 5, 0.7, 3, 0),
           ("5天收回", 1.0, 4, 5, 0.5, 5, 0), ("回踩下三分之一收阳就加回", 1.0, 4, 5, 0.5, 3, 1)]
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        RG = G.周线30(C, z["idx"]); idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); rnd = np.random.default_rng(1062).random(C.shape)
        for 来源, 随 in (("真单", False), ("随机", True)):
            d = pd.DataFrame(P3.找(H, L, C, A, Mk, 40, 随, rnd), columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
            d = d[idx[d.t.values] >= a0].reset_index(drop=True)
            if 随: d = d.sample(min(len(d), 20000), random_state=1).reset_index(drop=True)
            d["T"] = [P4.目标(H, A, int(j), int(t), hi, lo, a)[0] for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)]
            for 加, 加名 in ((1, "三笔加仓"), (0, "只做第一笔40%")):
                for 名, D_, U_, M_, S_, K_, 法 in 档们:
                    if 来源 == "随机" and not 名.startswith("主档"): continue
                    r = np.array([走(O, H, L, C, V, VA, A, RG, int(j), int(t), hi, lo, a, T, .4, .4, .2, 加, D_, U_, M_, S_, K_, 法) for j, t, hi, lo, a, T in zip(d.j, d.t, d.hi, d.lo, d.a, d["T"])])
                    x = d[["j", "t"]].copy(); x["pct"] = r[:, 0]; x["种类"] = r[:, 1]; x["突破过"] = r[:, 2]; x["区间天"] = r[:, 3]; x["加回"] = r[:, 4]; x["加回R"] = r[:, 5]; x["加回pct"] = r[:, 6]
                    x["版本"] = "3′ " + 名; x["加"] = 加名; x["来源"] = 来源; x["段"] = 段; x["年"] = idx[x.t.values].year; rows.append(x)
            print(段, 来源, len(d), flush=True)
    U = pd.concat(rows, ignore_index=True); U = U[np.isfinite(U.pct)]; U.to_parquet(os.path.join(HERE, "包四3撇_单笔.parquet"), index=False); print("done", len(U))
