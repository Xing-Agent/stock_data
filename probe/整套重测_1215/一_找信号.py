"""《1080》跑批-3 进场这一头 · 第一步：逐只票逐日回放 plan()（和《1115》同一套，0 处对不上），把每一段涨势里
  ① 第 0 层：第一次碰到 0.5 那条线（等待区收窄到 0.5～0.618）的那天；
  ② 第 1 层候选：每一个「信号日 T」（《1228》第 8 题）——用前一天收盘算的计划：
     当天最低 ≤ 0.5 线、最低 ≥ 0.618 线 − 0.25ATR、收盘 ≥ 0.618 线、振幅 ≥ 0.5ATR（最松那档，0.6 / 0.7 到第二步再筛），
     三选一形态：长下影 / 收阳收在高位 25% 且高于昨收 / 收阳缩量孕线；
  都记下来。同一段可以有好几个信号日（触发日没突破、或被「不进的四条」挡掉，就接着等下一个）。
  「不进的四条」要用的个股特征也在这一步算好：回踩里最大单日跌幅（几倍 ATR）、有没有连着两天放量下跌、回踩天数 ÷ 上涨天数。
下单那一刻只用当时已有的 K 线：计划用 T−1 收盘的 240 根日线算；T 日这根 K 线只用来判信号；触发看 T+1。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); import 回放 as R
NWIN, SW = 240, 5

def 一只(args):
    段, j = args
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
    O, H, L, C = (z[k][:, j].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"][:, j]; idx = pd.to_datetime(z["idx"])
    V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"][:, j].astype(float)
    a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); 段内 = np.asarray(idx >= a0)
    fin = np.isfinite(C) & np.isfinite(H) & np.isfinite(L) & np.isfinite(O)
    if fin.sum() < 300: return [], []
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    ATR = pd.Series(TR).rolling(14).mean().to_numpy()
    VA = pd.Series(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
    hs, ls = R.摆动(np.where(fin, H, -np.inf), np.where(fin, L, np.inf)); hidx = np.flatnonzero(hs); lidx = np.flatnonzero(ls)
    st = None; done = set(); L0 = []; S1 = []
    def 结束():
        nonlocal st
        done.add(st["si"]); st = None
    for t in np.flatnonzero(段内):
        # 1) 用昨天收盘的计划看今天这根
        if st is not None and fin[t]:
            near, far, S, T1, a = st["near"], st["far"], st["S"], st["T1"], st["a"]
            if not st["碰过"] and L[t] <= near:
                st["碰过"] = True
                L0.append((段, j, st["si"], st["t0"], t, min(O[t], near), S, T1, a))
            rg = H[t] - L[t]
            if L[t] <= near and L[t] >= far - 0.25 * a and C[t] >= far and rg >= 0.5 * a and t + 1 < len(C) and fin[t + 1]:
                p1 = (min(O[t], C[t]) - L[t]) >= 0.45 * rg and (C[t] - L[t]) >= 0.45 * rg
                p2 = C[t] > O[t] and (H[t] - C[t]) <= 0.25 * rg and C[t] > C[t - 1]
                p3 = C[t] > O[t] and H[t] <= H[t - 1] and L[t] >= L[t - 1] and V[t] < V[t - 1]
                if p1 or p2 or p3:
                    ei = st["ei"]; si = st["si"]
                    dd = [(C[d - 1] - C[d]) / ATR[d - 1] for d in range(ei + 1, t + 1) if ATR[d - 1] > 0]
                    mx = max(dd) if dd else 0.0
                    vd = [(C[d] < C[d - 1]) and np.isfinite(VA[d]) and V[d] > 1.5 * VA[d] for d in range(ei + 1, t + 1)]
                    v2 = any(vd[k] and vd[k + 1] for k in range(len(vd) - 1))
                    S1.append((段, j, si, st["t0"], t, a, H[t], O[t + 1], H[t + 1], L[t + 1], S, T1, rg / a, int(p1), int(p2), int(p3), mx, int(v2), (t - ei) / max(ei - si, 1)))
        # 2) 今天收盘重算计划
        ws = t - NWIN + 1; p = None
        if ws >= 0 and fin[ws:t + 1].all():
            a = TR[t - 13:t + 1].mean()
            if a > 0:
                hsi = hidx[(hidx >= ws + SW) & (hidx <= t - SW)]; lsi = lidx[(lidx >= ws + SW) & (lidx <= t - SW)]
                p = R.计划("long", t, ws, H, L, C, TR, hsi, lsi, a)
        good = p is not None and p["ok"]
        if st is not None:
            if good and p["si"] == st["si"]:
                rng = p["ev"] - p["sv"]
                st.update(near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a, ei=p["ei"]); st["天"] += 1
                if st["天"] > 60: 结束()
            else: 结束()
        if st is None and good and Mk[t] and np.isfinite(C[t]) and p["si"] not in done:
            rng = p["ev"] - p["sv"]
            st = dict(si=p["si"], t0=t, near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a, ei=p["ei"], 天=0, 碰过=False)
    return L0, S1

if __name__ == "__main__":
    jobs = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        jobs += [(段, j) for j in range(z["C"].shape[1]) if z["M"][:, j].any()]
    A, B = [], []
    with Pool(2) as pl:
        for i, (o, s) in enumerate(pl.imap_unordered(一只, jobs, chunksize=8)):
            A += o; B += s
            if i % 500 == 0: print(i, len(jobs), len(A), len(B), flush=True)
    pd.DataFrame(A, columns=["段", "j", "si", "t0", "碰到日", "进场价", "止损价", "第一目标价", "a"]).to_parquet(os.path.join(HERE, "第0层_碰到.parquet"), index=False)
    pd.DataFrame(B, columns=["段", "j", "si", "t0", "T", "a", "H_T", "O_次日", "H_次日", "L_次日", "止损价", "第一目标价", "振幅倍ATR", "长下影", "收阳高位", "缩量孕线",
                             "回踩最大单日跌幅倍ATR", "连两天放量跌", "回踩天数比"]).to_parquet(os.path.join(HERE, "第1层_信号日.parquet"), index=False)
    print("done", len(A), len(B))
