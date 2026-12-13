"""F 包：三重顶 / 头肩顶 / 双顶，跌破颈线做空（补《1108》没做的那一样）。
摆动点：左右各 5 根（要等右边 5 根走完才确认，所以不偷看）。前提：「涨了很久」= 最高那个顶比 120 天前的收盘高 ≥25%。
  双顶：最近两个摆动高点相差 ≤3%，相隔 ≥10 天；颈线 = 两顶之间的摆动低点。
  头肩顶：最近三个摆动高点，中间那个比两边都高 ≥3%，两边相差 ≤5%；颈线 = 两个低点里较低的那个。
  三重顶：最近三个摆动高点两两相差 ≤3%；颈线 = 两个低点里较低的那个。
  信号：形态确认以后，收盘第一次跌破颈线 → 第二天开盘空。同一个形态只空一次；一只票 10 天内只算一笔。
  止损 = 跌破那天最高 + 0.5ATR；1.5R 平一半挪成本；最多 20 天；跳空按开盘价。R 没扣成本和借券费。「不用」= 不空 = 0。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F

@njit(cache=True)
def 跑(O, H, L, C, A, Mk, 型):
    T, N = C.shape; out = []; K = 5
    for j in range(N):
        hs = np.full(3, np.nan); hi_ = np.full(3, -1); ls = np.full(2, np.nan); 用过 = -1; last = -99; 颈 = np.nan; 形 = -1
        for t in range(2 * K + 130, T - 1):
            c = t - K                                          # 第 t 天能确认的是 c 那根
            isH = True; isL = True
            for u in range(c - K, c + K + 1):
                if u == c: continue
                if not (H[u, j] < H[c, j]): isH = False
                if not (L[u, j] > L[c, j]): isL = False
            if isH and H[c, j] == H[c, j]:
                hs[0] = hs[1]; hs[1] = hs[2]; hs[2] = H[c, j]; hi_[0] = hi_[1]; hi_[1] = hi_[2]; hi_[2] = c
                # 新顶出现：重新判形态
                形 = -1; 颈 = np.nan
                if 型 == 0 and hs[1] == hs[1] and abs(hs[2] / hs[1] - 1) <= 0.03 and hi_[2] - hi_[1] >= 10 and ls[1] == ls[1]:
                    top = max(hs[1], hs[2]); 形 = hi_[2]; 颈 = ls[1]
                if 型 == 1 and hs[0] == hs[0] and hs[1] >= 1.03 * max(hs[0], hs[2]) and abs(hs[2] / hs[0] - 1) <= 0.05 and ls[0] == ls[0]:
                    top = hs[1]; 形 = hi_[2]; 颈 = min(ls[0], ls[1])
                if 型 == 2 and hs[0] == hs[0] and max(hs[0], hs[1], hs[2]) <= 1.03 * min(hs[0], hs[1], hs[2]) and ls[0] == ls[0]:
                    top = max(hs[0], hs[1], hs[2]); 形 = hi_[2]; 颈 = min(ls[0], ls[1])
                if 形 >= 0:
                    i120 = max(0, hi_[2] - 120)
                    if not (C[i120, j] == C[i120, j]) or top < 1.25 * C[i120, j]: 形 = -1
            if isL and L[c, j] == L[c, j]:
                ls[0] = ls[1]; ls[1] = L[c, j]
            if 形 >= 0 and 形 != 用过 and Mk[t, j] and t - last >= 10 and C[t, j] < 颈 and C[t - 1, j] >= 颈 and A[t, j] > 0:
                用过 = 形; last = t
                e = t + 1; ent = O[e, j]; st = H[t, j] + 0.5 * A[t, j]; R = st - ent
                if not (ent == ent) or R <= 0: continue
                got = 0.0; pos = 1.0; half = False; res = np.nan; ld = e
                for i in range(e, min(T, e + 20)):
                    if not (C[i, j] == C[i, j]): continue
                    ld = i
                    if H[i, j] >= st: res = got + pos * (ent - (max(O[i, j], st) if i > e else st)) / R; break
                    if (not half) and L[i, j] <= ent - 1.5 * R:
                        got += 0.5 * (ent - min(O[i, j], ent - 1.5 * R)) / R; pos = 0.5; half = True; st = ent
                if res != res: res = got + pos * (ent - C[ld, j]) / R
                out.append((j, t, res))
    return out

rows = []
for 型, 名 in ((0, "双顶跌破颈线（做空）"), (1, "头肩顶跌破颈线（做空）"), (2, "三重顶跌破颈线（做空）")):
    段们 = {}
    for 段 in ("一", "二"):
        z = np.load(f"{F.ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        d = pd.DataFrame(跑(z["O"], z["H"], z["L"], z["C"], z["ATR"], z["M"], 型), columns=["j", "t", "R"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
        idx = pd.to_datetime(z["idx"]); d = d[idx[d.t.values] >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")]
        段们[段] = (F.贴(d, 段), None); print(名, 段, len(d), round(d.R.mean(), 3), flush=True)
    for 定义 in ("周线30", "日线150", "摆动", "大盘"): rows += F.报(名, "个股", 段们, 定义, base=None, 带分位=True)
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "F_顶部形态空.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "F_顶部形态空_判.csv"), index=False)
pd.set_option("display.width", 250); print(T[T.定义 == "周线30"][["工具", "段", "行情", "笔数", "胜率pct", "每笔R", "打乱分位"]].to_string()); print(J[J.定义 == "周线30"].to_string())
