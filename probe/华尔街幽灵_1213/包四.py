"""《1062》包四：走到哪止盈。底子 = 包三默认档的单子（L=40；4:4:2 · 算不过不加 的三笔加仓版，和只做第一笔 40% 的版本）。
目标位（进场那一刻往左看 250 天，只用已经确认的摆动高点，左右各 5 根）：
  ① 箱顶上方最近的一个「摆动高点聚在一起的区域」（两个以上摆动高点相距不到 1ATR）的下沿；② 找不到就用 250 天内最高价（周线前高的日线近似），要高过箱顶 0.25ATR；
  ③ 再找不到用等距量度：箱顶 + 箱高。
四种出场（都还有原止损和加仓后挪的止损；最多拿 120 天），另加一个对照「0 没有任何止盈」——2、3 都不用 1.5R 平一半，要和它比才看得出 2、3 自己值多少：
  1 现在的：1.5R 平一半、止损挪到平均成本。
  2 放量大阳线：收盘离目标 ≤0.8ATR（收盘 ≥ 目标 − 0.8ATR）、当天涨幅 ≥1.8ATR、量 ≥ X 倍前 20 天均量 → 收盘平 70%，剩下的止损挪到这根阳线实体中点。X = 1.8/2.2/2.6。
  3 第二个顶：最高碰到过目标以后，记下第一个顶（之后的最高价，再创新高超过 0.5ATR 就换成新的）；回调至少 1ATR；离第一个顶 3~W 天内最高价回到第一个顶 ±0.5ATR、
    量 ≤ 第一个顶那天的 0.8 倍、当天收阴或上影 ≥ 实体 2 倍 → 下一天开盘全走。W = 8/12/20。（日线近似：Gemini 说的小时线看跌吞没，这里用日线收阴或长上影代替。）
  4 合起来：没加满（不到三笔）时 1.5R 平一半照用；途中出现放量大阳线按 2；温和走到目标的等 3。
成本每次成交 5 个基点；盈亏占计划总资金 %。下单那一刻：目标位只用进场前已经确认的摆动点和价格。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"; sys.path.insert(0, HERE)
import 包三 as P3
FEE = 0.0005

@njit(cache=True)
def 目标(H, A, j, t, hi, lo, a):
    K = 5; xs = np.empty(80); n = 0
    for c in range(max(K, t - 250), t - K):
        ok = True
        for u in range(c - K, c + K + 1):
            if u != c and not (H[u, j] < H[c, j]): ok = False; break
        if ok and H[c, j] > hi and n < 80: xs[n] = H[c, j]; n += 1
    best = 1e18
    for i in range(n):
        cnt = 0; mn = xs[i]
        for k in range(n):
            if abs(xs[k] - xs[i]) < a: cnt += 1; mn = min(mn, xs[k])
        if cnt >= 2 and mn < best: best = mn
    if best < 1e17: return best, 0
    m = -1e18
    for u in range(max(0, t - 250), t):
        if H[u, j] > m: m = H[u, j]
    if m > hi + 0.25 * a: return m, 1
    return hi + (hi - lo), 2

@njit(cache=True)
def 走(O, H, L, C, V, VA, A, j, t, hi, lo, a, T, w1, w2, w3, 加, em, X, W):
    n = C.shape[0]; k = t + 1; E1 = O[k, j]
    if not (E1 == E1): return np.nan, 0, -1
    st = lo - 0.3 * a; R1 = E1 - st
    if not (R1 > 0): return np.nan, 0, -1
    mid = (hi + lo) / 2; h = hi - lo
    qty = w1; cost = w1 * E1; cash = -w1 * E1 * (1 + FEE); fills = 1; half = False; 大阳 = False
    tg = E1 + 1.5 * R1; 上 = 0; 加二 = False; 加三 = False; brk = -1; pend2 = False; pend3 = False; 回踩低 = 0.0
    到目标 = False; P1 = 0.0; d1 = -1; V1 = 0.0; 回调 = False; 走开 = False; last = k
    for d in range(k, min(n, k + 121)):
        o = O[d, j]; hh = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        last = d
        if d > k and 走开:
            px = o if o == o else c
            return (cash + qty * px * (1 - FEE)) * 100 / E1, fills, 3
        if d > k and (pend2 or pend3) and o == o and not half and not 大阳:
            w = w2 if pend2 else w3
            navg = (cost + w * o) / (qty + w)
            if o - A[d - 1, j] >= navg + 0.1 * A[d - 1, j]:
                qty += w; cost += w * o; cash -= w * o * (1 + FEE); fills += 1
                if pend2:
                    m5 = 1e18
                    for u in range(max(k, d - 5), d):
                        if L[u, j] < m5: m5 = L[u, j]
                    st = max(st, max(m5 - 0.2 * A[d - 1, j], E1))
                else: st = max(st, 回踩低 - 0.3 * A[d - 1, j])
            if pend2: 加二 = True
            else: 加三 = True
            pend2 = False; pend3 = False
        if d > k and l <= st:
            px = min(o, st) if o == o else st
            return (cash + qty * px * (1 - FEE)) * 100 / E1, fills, 0
        用1 = (em == 1) or (em == 4 and fills < 3)
        if 用1 and (not half) and hh >= tg and d > k:
            px = max(o, tg) if o == o else tg
            cash += qty / 2 * px * (1 - FEE); cost = cost / 2; qty = qty / 2; half = True; st = max(st, cost / qty)
        aa = A[d - 1, j]
        # 2 放量大阳线（收盘做）
        if (em == 2 or em == 4) and (not 大阳) and d > k and c >= T - 0.8 * aa and c - C[d - 1, j] >= 1.8 * aa and VA[d, j] > 0 and V[d, j] >= X * VA[d, j]:
            cash += qty * 0.7 * c * (1 - FEE); cost *= 0.3; qty *= 0.3; 大阳 = True; st = max(st, (o + c) / 2)
        # 3 第二个顶
        if em == 3 or em == 4:
            if not 到目标 and hh >= T: 到目标 = True; P1 = hh; d1 = d; V1 = V[d, j]; 回调 = False
            elif 到目标:
                if hh > P1 + 0.5 * aa: P1 = hh; d1 = d; V1 = V[d, j]; 回调 = False
                elif hh > P1 and not 回调: P1 = hh; d1 = d; V1 = V[d, j]
                if (not 回调) and l <= P1 - aa: 回调 = True
                if 回调 and d - d1 >= 3 and d - d1 <= W and hh >= P1 - 0.5 * aa and hh <= P1 + 0.5 * aa and V[d, j] <= 0.8 * V1:
                    body = abs(c - o); up = hh - max(c, o)
                    if c < o or up >= 2 * body: 走开 = True
        if 加 == 1 and not half and not 大阳:
            if (not 加二) and not pend2 and brk < 0:
                if c > mid: 上 += 1
                else: 上 = 0
                if 上 >= 2 and d >= k + 1:
                    rng_ = max(H[d, j], H[d - 1, j]) - min(L[d, j], L[d - 1, j])
                    if rng_ <= 0.35 * h and VA[d, j] > 0 and V[d, j] <= 0.85 * VA[d, j] and V[d - 1, j] <= 0.85 * VA[d - 1, j]: pend2 = True
            if brk < 0 and c >= hi + 0.25 * aa and hh > l and (c - l) / (hh - l) >= 0.7 and VA[d, j] > 0 and V[d, j] >= 1.6 * VA[d, j]: brk = d
            elif brk >= 0 and (not 加三) and not pend3 and d <= brk + 6 and d > brk:
                if l <= hi + 0.25 * aa and l >= hi - 0.25 * aa and c >= hi - 0.15 * aa and c > o: pend3 = True; 回踩低 = l
    return (cash + qty * C[last, j] * (1 - FEE)) * 100 / E1, fills, 1

if __name__ == "__main__":
    rows = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); rnd = np.random.default_rng(1062).random(C.shape)
        for 来源, 随 in (("真单", False), ("随机", True)):
            d = pd.DataFrame(P3.找(H, L, C, A, Mk, 40, 随, rnd), columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
            d = d[idx[d.t.values] >= a0].reset_index(drop=True)
            if 随: d = d.sample(min(len(d), 20000), random_state=1).reset_index(drop=True)
            tt = np.array([目标(H, A, int(j), int(t), hi, lo, a) for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)]); d["T"] = tt[:, 0]; d["来源T"] = tt[:, 1].astype(int)
            版本 = [("0 对照：没有任何止盈（只靠止损和120天）", 0, 0.0, 0), ("1 现在的（1.5R平一半）", 1, 0.0, 0)] + [(f"2 放量大阳线 量{x}倍", 2, x, 0) for x in (1.8, 2.2, 2.6)] + [(f"3 第二个顶 窗口3–{w}天", 3, 0.0, w) for w in (8, 12, 20)] + [("4 合起来", 4, 2.2, 12)]
            for 加, 加名 in ((1, "三笔加仓"), (0, "只做第一笔40%")):
                for 名, em, X, W in 版本:
                    w1, w2, w3 = (.4, .4, .2)
                    r = np.array([走(O, H, L, C, V, VA, A, int(j), int(t), hi, lo, a, T, w1, w2, w3, 加, em, X, W) for j, t, hi, lo, a, T in zip(d.j, d.t, d.hi, d.lo, d.a, d["T"])])
                    x = d[["j", "t", "来源T"]].copy(); x["pct"] = r[:, 0]; x["笔"] = r[:, 1]; x["出因"] = r[:, 2]; x["版本"] = 名; x["加"] = 加名; x["来源"] = 来源; x["段"] = 段; x["年"] = idx[x.t.values].year
                    x["目标离进场ATR"] = (d["T"] - O[d.t.values + 1, d.j.values]) / d.a; rows.append(x)
            print(段, 来源, len(d), d.来源T.value_counts(normalize=True).round(3).to_dict(), flush=True)
    U = pd.concat(rows, ignore_index=True); U = U[np.isfinite(U.pct)]; U.to_parquet(os.path.join(HERE, "包四_单笔.parquet"), index=False); print("done", len(U))
