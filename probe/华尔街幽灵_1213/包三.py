"""《1062》包三：箱体三笔加仓 对 不加仓。引擎外；只读到 2021-12-31；engine/ 不动。
箱体（下单那一刻知道的）：信号日以前 L 天（L=20/40/60）的最高 hi、最低 lo；箱高 ≥2.5 ATR；这 L 天里收盘至少碰过一次上三分之一、一次下三分之一。
第一笔：当天最低在 lo ±0.25ATR、收盘在 lo 上方 → 第二天开盘进。止损 = lo − 0.3ATR。箱体从这天起冻住（hi、lo、中轴 = 两者中间）。同一只票 10 天内只算一次。
第二笔（中轴）：连续 2 天收在中轴上方；这两天的最高到最低回撤 ≤ 箱高 35%；这两天的量都 ≤ 0.85 倍前 20 天均量 → 下一天开盘加。
        加完止损挪到「最近 5 天最低 − 0.2ATR」，不低于第一笔成本（只上移）。
第三笔（突破回踩）：收盘 ≥ hi + 0.25ATR、收在当天振幅上 30%、量 ≥1.6 倍均量 = 放量突破；之后 6 天内某天最低在 hi ±0.25ATR、收盘 ≥ hi − 0.15ATR、收阳 → 下一天开盘加。
        6 天不来就不加。加完止损挪到「回踩那天最低 − 0.3ATR」（只上移）。第三笔不要求第二笔已经加了。
硬条件：每次加之前算：加完以后价格从加仓价回调 1 个 ATR，整笔还在新平均成本上方 0.1ATR 吗？算不过 → 版本「不加」/「减半加」；另有「没有硬条件」版。
比例（按计划总资金）：4:4:2（主档）、5:3:2、3:4:3。
出场（三笔合在一起，照底子）：止损（跳空按开盘价）；价格到 第一笔成本 + 1.5×第一笔风险 → 平一半、止损挪到整笔平均成本；平过一半以后不再加；最多 60 天（从第一笔算）。
另一版出场：放量突破以后 6 天内收盘跌回 hi 下方（突破失败）→ 下一天开盘全走。
不加仓的两种对照：同样的总资金（第一笔就下满 100%）、同样的第一笔（只做 40/50/30%）。出场同上（没有加仓，止损只按底子挪）。
成本：每次成交 5 个基点。盈亏都按「计划总资金」的百分比算。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 分组算 as F
FEE = 0.0005

@njit(cache=True)
def 找(H, L, C, A, Mk, Lb, 随机, rnd):
    T, N = C.shape; out = []
    for j in range(N):
        last = -99
        for t in range(Lb + 1, T - 62):
            if not Mk[t, j] or t - last < 10: continue
            a = A[t - 1, j]
            if not (a > 0): continue
            hi = -1e18; lo = 1e18
            for u in range(t - Lb, t):
                if H[u, j] > hi: hi = H[u, j]
                if L[u, j] < lo: lo = L[u, j]
            h = hi - lo
            if not (h >= 2.5 * a): continue
            up = False; dn = False
            for u in range(t - Lb, t):
                if C[u, j] >= lo + 2 * h / 3: up = True
                if C[u, j] <= lo + h / 3: dn = True
            if not (up and dn): continue
            if 随机:
                if rnd[t, j] > 0.02: continue
            else:
                if not (L[t, j] <= lo + 0.25 * a and L[t, j] >= lo - 0.25 * a and C[t, j] > lo): continue
            out.append((j, t, hi, lo, a)); last = t
    return out

@njit(cache=True)
def 走(O, H, L, C, V, VA, A, j, t, hi, lo, a, w1, w2, w3, 加, 硬, 失败走, 平半):
    """加: 1 = 三笔加仓；0 = 不加（只用 w1 那一笔）。硬: 0 没有硬条件 / 1 算不过就不加 / 2 算不过减半加。
    返回: 盈亏（占计划总资金%）, 成交笔数, 有没有放量突破, 突破后有没有收回箱内, 出场原因(0止损 1到期 2突破失败走), 第一笔风险%"""
    n = C.shape[0]; k = t + 1; E1 = O[k, j]
    if not (E1 == E1): return np.nan, 0, 0, 0, -1, np.nan, -1
    st = lo - 0.3 * a; R1 = E1 - st
    if not (R1 > 0): return np.nan, 0, 0, 0, -1, np.nan, -1
    mid = (hi + lo) / 2; h = hi - lo
    qty = w1; cost = w1 * E1; cash = -w1 * E1 * (1 + FEE); fills = 1; half = False
    回箱日 = -9; last = k
    tg = E1 + 1.5 * R1; 上 = 0; 加二 = False; 加三 = False; brk = -1; 回箱 = 0; 有突破 = 0; pend2 = False; pend3 = False; 回踩低 = 0.0
    for d in range(k, min(n, k + 61)):
        o = O[d, j]; hh = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        # 开盘先做前一天定下的加仓
        if d > k and (pend2 or pend3) and o == o and not half:
            w = w2 if pend2 else w3; ok = True
            if 硬 > 0:
                navg = (cost + w * o) / (qty + w)
                if not (o - A[d - 1, j] >= navg + 0.1 * A[d - 1, j]): ok = False
            if (not ok) and 硬 == 2: w = w * 0.5; ok = True
            if ok:
                qty += w; cost += w * o; cash -= w * o * (1 + FEE); fills += 1
                if pend2:
                    m5 = 1e18
                    for u in range(max(k, d - 5), d):
                        if L[u, j] < m5: m5 = L[u, j]
                    st = max(st, max(m5 - 0.2 * A[d - 1, j], E1))
                else:
                    st = max(st, 回踩低 - 0.3 * A[d - 1, j])
            if pend2: 加二 = True
            else: 加三 = True
            pend2 = False; pend3 = False
        if d > k and 失败走 and brk >= 0 and 回箱 == 1 and d == 回箱日 + 1:
            px = o if o == o else c
            return (cash + qty * px * (1 - FEE)) / 1.0 * 100 / E1, fills, 有突破, 回箱, 2, R1 / E1 * 100, d - k
        if d > k and l <= st:
            px = min(o, st) if o == o else st
            return (cash + qty * px * (1 - FEE)) * 100 / E1, fills, 有突破, 回箱, 0, R1 / E1 * 100, d - k
        if 平半 and (not half) and hh >= tg and d > k:
            px = max(o, tg) if o == o else tg
            cash += qty / 2 * px * (1 - FEE); cost = cost / 2; qty = qty / 2; half = True; st = max(st, cost / qty)
        # 收盘判断
        if 加 == 1 and not half:
            if (not 加二) and not pend2 and brk < 0:
                if c > mid: 上 += 1
                else: 上 = 0
                if 上 >= 2 and d >= k + 1:
                    rng_ = max(H[d, j], H[d - 1, j]) - min(L[d, j], L[d - 1, j])
                    if rng_ <= 0.35 * h and VA[d, j] > 0 and V[d, j] <= 0.85 * VA[d, j] and V[d - 1, j] <= 0.85 * VA[d - 1, j]: pend2 = True
            if brk < 0 and c >= hi + 0.25 * A[d - 1, j] and hh > l and (c - l) / (hh - l) >= 0.7 and VA[d, j] > 0 and V[d, j] >= 1.6 * VA[d, j]:
                brk = d; 有突破 = 1
            elif brk >= 0 and (not 加三) and not pend3 and d <= brk + 6 and d > brk:
                if l <= hi + 0.25 * A[d - 1, j] and l >= hi - 0.25 * A[d - 1, j] and c >= hi - 0.15 * A[d - 1, j] and c > o:
                    pend3 = True; 回踩低 = l
        if 加 == 0 and brk < 0 and c >= hi + 0.25 * A[d - 1, j] and hh > l and (c - l) / (hh - l) >= 0.7 and VA[d, j] > 0 and V[d, j] >= 1.6 * VA[d, j]:
            brk = d; 有突破 = 1
        if brk >= 0 and 回箱 == 0 and d > brk and d <= brk + 6 and c < hi: 回箱 = 1; 回箱日 = d
        last = d
    return (cash + qty * C[last, j] * (1 - FEE)) * 100 / E1, fills, 有突破, 回箱, 1, R1 / E1 * 100, last - k

if __name__ == "__main__":
    rows = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        Cs = pd.DataFrame(C); m50 = Cs.rolling(50, min_periods=50).mean().to_numpy(); m200 = Cs.rolling(200, min_periods=200).mean().to_numpy(); del Cs
        idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")
        rnd = np.random.default_rng(1062).random(C.shape)
        for Lb in (20, 40, 60):
            for 来源, 随 in (("真单", False), ("随机", True)):
                sig = 找(H, L, C, A, Mk, Lb, 随, rnd)
                d = pd.DataFrame(sig, columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
                d = d[idx[d.t.values] >= a0].reset_index(drop=True)
                if 随: d = d.sample(min(len(d), 20000), random_state=1).reset_index(drop=True)
                j_ = d.j.values; t_ = d.t.values
                d["坏位置"] = (m50[t_, j_] < m200[t_, j_]) & (m200[t_, j_] < m200[np.maximum(t_ - 20, 0), j_])
                版本们 = [("4:4:2", .4, .4, .2), ("5:3:2", .5, .3, .2), ("3:4:3", .3, .4, .3)]
                for 平半, 平名 in ((True, ""), (False, " · 不在1.5R平一半")):
                  for 比, w1, w2, w3 in 版本们:
                      for 硬, 硬名 in ((1, "算不过不加"), (2, "算不过减半加"), (0, "没有硬条件")):
                          for 失败走 in (False, True):
                              if (比 != "4:4:2" or 来源 == "随机") and (硬 != 1 or 失败走): continue
                              if (not 平半) and 比 != "4:4:2": continue      # 别的比例、随机只跑主版本
                              r = np.array([走(O, H, L, C, V, VA, A, int(j), int(t), hi, lo, a, w1, w2, w3, 1, 硬, 失败走, 平半) for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)])
                              x = d[["j", "t", "坏位置"]].copy(); x["pct"] = r[:, 0]; x["笔"] = r[:, 1]; x["突破"] = r[:, 2]; x["回箱"] = r[:, 3]; x["出因"] = r[:, 4]; x["风险pct"] = r[:, 5]
                              x["版本"] = f"加仓 {比} · {硬名}" + (" · 突破失败就走" if 失败走 else "") + 平名; x["来源"] = 来源; x["L"] = Lb; x["段"] = 段; x["年"] = idx[x.t.values].year; rows.append(x)
                      if (来源 == "真单" or 比 == "4:4:2") and (平半 or 比 == "4:4:2"):
                          for 名, w in (("不加·同资金（第一笔下满）", 1.0), (f"不加·同第一笔（只做 {int(w1*100)}%）", w1)):
                              if 名.startswith("不加·同资金") and 比 != "4:4:2": continue
                              for 失败走 in (False, True):
                                  if 失败走 and 来源 == "随机": continue
                                  r = np.array([走(O, H, L, C, V, VA, A, int(j), int(t), hi, lo, a, w, 0, 0, 0, 0, 失败走, 平半) for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)])
                                  x = d[["j", "t", "坏位置"]].copy(); x["pct"] = r[:, 0]; x["笔"] = r[:, 1]; x["突破"] = r[:, 2]; x["回箱"] = r[:, 3]; x["出因"] = r[:, 4]; x["风险pct"] = r[:, 5]
                                  x["版本"] = 名 + (" · 突破失败就走" if 失败走 else "") + 平名; x["来源"] = 来源; x["L"] = Lb; x["段"] = 段; x["年"] = idx[x.t.values].year; rows.append(x)
                print(段, Lb, 来源, len(d), flush=True)
    U = pd.concat(rows, ignore_index=True); U = U[np.isfinite(U.pct)]
    U.to_parquet(os.path.join(HERE, "包三_单笔.parquet"), index=False); print("done", len(U))
