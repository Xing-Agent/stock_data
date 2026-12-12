"""E 包：做空「反弹到下行的 50 日线」（欧奈尔）。造单：50 日线比 10 天前低、前 10 天至少 8 天收在 50 日线下；当天最高碰到 50 日线、收盘收在线下且收阴 → 第二天开盘空。
止损 = 当天最高 + 0.5ATR；1.5R 平一半挪成本；最多 20 天；跳空按开盘价。个股（池子）；不挑行情，造完按这只票自己的行情分组。「不用」= 不空 = 0。R 没扣成本和借券费。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F

@njit(cache=True)
def 跑(O, H, L, C, A, M50, Mk):
    T, N = C.shape; out = []
    for j in range(N):
        last = -99
        for t in range(60, T - 1):
            if not Mk[t, j] or t - last < 10: continue
            m = M50[t, j]; a = A[t, j]
            if not (m == m and a > 0 and M50[t - 10, j] == M50[t - 10, j]) or not (m < M50[t - 10, j]): continue
            cnt = 0
            for u in range(t - 10, t):
                if C[u, j] < M50[u, j]: cnt += 1
            if cnt < 8 or not (H[t, j] >= m and C[t, j] < m and C[t, j] < O[t, j]): continue
            e = t + 1; ent = O[e, j]; st = H[t, j] + 0.5 * a; R = st - ent
            if not (ent == ent) or R <= 0: continue
            got = 0.0; pos = 1.0; half = False; res = np.nan; lastd = e
            for i in range(e, min(T, e + 20)):
                if not (C[i, j] == C[i, j]): continue
                lastd = i
                if H[i, j] >= st: res = got + pos * (ent - max(O[i, j], st) if i > e else ent - st) / R; break
                if (not half) and L[i, j] <= ent - 1.5 * R:
                    got += 0.5 * (ent - min(O[i, j], ent - 1.5 * R)) / R; pos = 0.5; half = True; st = ent
            if res != res: res = got + pos * (ent - C[lastd, j]) / R
            out.append((j, t, res)); last = t
    return out

rows = []; 段们 = {}
for 段 in ("一", "二"):
    z = np.load(f"{F.ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
    M50 = pd.DataFrame(z["C"]).rolling(50, min_periods=50).mean().to_numpy()
    d = pd.DataFrame(跑(z["O"], z["H"], z["L"], z["C"], z["ATR"], M50, z["M"]), columns=["j", "t", "R"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
    idx = pd.to_datetime(z["idx"]); d = d[idx[d.t.values] >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")]
    段们[段] = (F.贴(d, 段), None); print(段, len(d), round(d.R.mean(), 3), flush=True)
for 定义 in ("周线30", "日线150", "摆动", "大盘"): rows += F.报("反弹到下行的50日线（做空）", "个股", 段们, 定义, base=None, 带分位=True)
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "E_反弹空.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "E_反弹空_判.csv"), index=False)
pd.set_option("display.width", 250); print(T[T.定义 == "周线30"][["段", "行情", "笔数", "胜率pct", "每笔R", "打乱分位"]].to_string()); print(J.to_string())
