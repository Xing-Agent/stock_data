"""《1546》第一件（报告 1601）：随机对照换成两种公平的，突破、等回踩两套并排重跑；突破那套再改第一目标。
随机 ① 同一天、池子里随便换一只票（那天在池子里、开盘有价）；② 同一只票，只在实际进场日之后 1～20 个交易日里挑。
下单办法和真单一样：突破 = 开盘买；等回踩第 1 层 = 前一天收盘往上同样百分比挂突破价（高开超过同样比例不追）。止损、第一目标离成交价的百分比照旧，出场照旧，×200。
等回踩用《1116》第 1 层（振幅 0.6、高开 0.3）原样的单子；突破用《1600》卡里那档（离现价 1ATR）的单子。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd, importlib
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/整套重测_1215"); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
Z = importlib.import_module("二_算账"); import 行情标签 as G
甲 = Z.甲

@njit(cache=True)
def 乙20(O, H, L, C, MA, j, ed, E, S):
    """不设目标：止损照旧；+1.5R 平一半、止损挪成本；剩下收盘跌破 20 日线当天收盘走；最多 120 天。"""
    n = C.shape[0]; R0 = E - S
    if not (R0 > 0): return np.nan
    cost = 0.0005 * E
    if L[ed, j] <= S: return (S - E - cost - 0.0005 * S) / R0
    pos = 1.0; stop = S; half = False; p15 = E + 1.5 * R0; pnl = 0.0; last = ed
    for d in range(ed + 1, n):
        if not np.isfinite(C[d, j]): continue
        last = d; o = O[d, j] if np.isfinite(O[d, j]) else C[d, j]
        if L[d, j] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += 0.0005 * pos * px; pos = 0.0; break
        if not half and H[d, j] >= p15:
            px = max(o, p15); pnl += 0.5 * (px - E); cost += 0.0005 * 0.5 * px; pos = 0.5; half = True; stop = E
        if np.isfinite(MA[d, j]) and C[d, j] < MA[d, j]:
            pnl += pos * (C[d, j] - E); cost += 0.0005 * pos * C[d, j]; pos = 0.0; break
        if d - ed >= 120:
            pnl += pos * (C[d, j] - E); cost += 0.0005 * pos * C[d, j]; pos = 0.0; break
    if pos > 0: pnl += pos * (C[last, j] - E); cost += 0.0005 * pos * C[last, j]
    return (pnl - cost) / R0

@njit(cache=True)
def 一笔(O, H, L, C, MA, j, d, e, ds, dt, ts, 出):
    S = e * (1 - ds)
    if 出 == 0: return 甲(O, H, L, C, j, d, e, S, e * (1 + dt), ts)[0]
    return 乙20(O, H, L, C, MA, j, d, e, S)

@njit(cache=True)
def 批(O, H, L, C, MA, J, ED, E, S, T1, ts, 出):
    n = len(J); R = np.empty(n)
    for i in range(n):
        R[i] = 甲(O, H, L, C, J[i], ED[i], E[i], S[i], T1[i], ts)[0] if 出 == 0 else 乙20(O, H, L, C, MA, J[i], ED[i], E[i], S[i])
    return R

@njit(cache=True)
def 随机3(O, H, L, C, MA, Mk, J, ED, g, mode, gmax, ds, dt, ts, 出, hi, seed, K, kind):
    """kind 0：同一天换一只票；kind 1：同一只票、进场日后 1～20 天。mode 1 = 挂突破价（前一天收盘往上 g），mode 2 = 开盘买。挂不上就换（最多 40 次）。"""
    np.random.seed(seed); n = len(J); N = C.shape[1]; M = np.full((K, n), np.nan)
    for k in range(K):
        for i in range(n):
            for _ in range(40):
                if kind == 0:
                    d = ED[i]; j = np.random.randint(0, N)
                    if j == J[i] or not Mk[d - 1, j]: continue
                else:
                    j = J[i]; d = ED[i] + np.random.randint(1, 21)
                    if d >= hi: continue
                if not (np.isfinite(O[d, j]) and np.isfinite(C[d - 1, j]) and O[d, j] > 0): continue
                if mode == 2:
                    M[k, i] = 一笔(O, H, L, C, MA, j, d, O[d, j], ds[i], dt[i], ts, 出); break
                tr = C[d - 1, j] * (1 + g[i])
                if O[d, j] > tr:
                    if O[d, j] - tr <= gmax[i] * C[d - 1, j]:
                        M[k, i] = 一笔(O, H, L, C, MA, j, d, O[d, j], ds[i], dt[i], ts, 出); break
                elif H[d, j] >= tr:
                    M[k, i] = 一笔(O, H, L, C, MA, j, d, tr, ds[i], dt[i], ts, 出); break
    return M

def 报(rows, 段名, 套, 法, 目标, 止损, ts名, rr, Ms, J, ED, rg, 年):
    for 行 in ("合计", 1, -1, 0):
        mk = np.isfinite(rr) & (np.ones(len(rr), bool) if 行 == "合计" else (rg == 行))
        if mk.sum() == 0: continue
        d = dict(段=段名, 哪套=套, 上法=法, 第一目标=目标, 止损ATR=止损, 时间止损=ts名, 行情=行 if 行 == "合计" else {1: "涨", -1: "跌", 0: "横盘"}.get(行, "数据不够"), **Z.指标(rr[mk], J[mk], ED[mk], 年))
        for 名, M in Ms.items():
            dm = np.nanmean(M[:, mk], axis=1); m = float(np.nanmean(rr[mk]))
            d[f"{名}_每笔R"] = round(float(np.nanmean(dm)), 3); d[f"{名}_真单减随机"] = round(m - float(np.nanmean(dm)), 3); d[f"{名}_分位"] = round(float((dm < m).mean() * 100), 1)
        rows.append(d)

if __name__ == "__main__":
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); P = pd.read_parquet(os.path.join(HERE, "突破计划.parquet"))
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; rows = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
        MA = pd.DataFrame(C).rolling(20).mean().to_numpy(); RG = G.周线30(C, z["idx"]); T = len(idx); hi = T - 1
        Ms_名 = {"随机①同一天换票": 0, "随机②同一只票往后1到20天": 1}
        # ---- 等回踩（《1116》第 1 层原样）----
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        E = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        m = (s.振幅倍ATR >= .6) & np.isfinite(E); x = s[m].assign(E=E[m]).groupby(["j", "si"], sort=False).head(1)
        J = x.j.values.astype(np.int64); ED = (x["T"].values + 1).astype(np.int64); Ey = x.E.values; Sy = x.止损价.values; Ty = x.第一目标价.values
        pcv = C[ED - 1, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * x.a.values / pcv; ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; rg = RG[ED - 1, J]
        for ts, tn in ((15, "时间止损 15 天"), (0, "不加时间止损")):
            rr = 批(O, H, L, C, MA, J, ED, Ey, Sy, Ty, ts, 0)
            Ms = {n_: 随机3(O, H, L, C, MA, Mk, J, ED, g, 1, gm, ds, dt, ts, 0, hi, 1601 + k_, 200, k_) for n_, k_ in Ms_名.items()}
            报(rows, 段名[段], "等回踩（《1116》第 1 层）", "信号日 + 次日突破", "这一段高点", "0.618 下 0.5ATR", tn, rr, Ms, J, ED, rg, 年数[段])
        print(段, "等回踩", len(J), flush=True)
        # ---- 突破（《1600》离现价 1ATR）----
        p = P[(P.段 == 段) & (P.k == 1.0) & (P.突破日 >= 0) & (P.突破日 + 2 < T)].reset_index(drop=True)
        for sA in (1.0, 1.5):
            J = p.j.values.astype(np.int64); e1 = (p.突破日.values + 1).astype(np.int64); E1 = O[e1, J]; S = p.突破位.values - sA * p.a.values
            ok = np.isfinite(E1) & (E1 > S); q = p[ok]; J, e1, E1, S = J[ok], e1[ok], E1[ok], S[ok]
            r = q.回踩日.values.astype(np.int64); e2 = np.where(r >= 0, r + 1, 0); E2 = np.where(r >= 0, O[np.minimum(e2, T - 1), J], np.nan)
            加 = (r >= 0) & (e2 < T - 1) & np.isfinite(E2) & (E2 > S)
            for i in np.flatnonzero(加):
                if L[e1[i]:r[i] + 1, J[i]].min() <= S[i]: 加[i] = False
            ii = np.flatnonzero(加); w = np.where(加, (E2 - S) / (E1 - S), 0.0); rg = RG[q.突破日.values, J]
            目标们 = [("卡里的（再上一档阻力）", q.第一目标.values, 0)] + [(f"{m_}R", E1 + m_ * (E1 - S), 0) for m_ in (1.5, 2.0, 3.0)] + [("不设目标，收盘跌破 20 日线走", E1 * 0 + np.nan, 1)]
            for 目, T1, 出 in 目标们:
                if sA == 1.5 and 目 == "卡里的（再上一档阻力）": pass
                T2 = T1 if 出 == 1 else (E2 + (T1 - E1) / (E1 - S) * (E2 - S) if not 目.startswith("卡") else T1)   # nR 目标对第二笔按它自己的风险算
                for ts, tn in (((15, "时间止损 15 天"), (0, "不加时间止损")) if 出 == 0 else ((0, "不设时间止损（最多 120 天）"),)):
                    R1 = 批(O, H, L, C, MA, J, e1, E1, S, np.nan_to_num(T1, nan=1e18), ts, 出)
                    R2 = np.full(len(J), np.nan); R2[ii] = 批(O, H, L, C, MA, J[ii], e2[ii], E2[ii], S[ii], np.nan_to_num(T2[ii], nan=1e18), ts, 出)
                    ds1 = (E1 - S) / E1; dt1 = np.nan_to_num((T1 - E1) / E1, nan=1e9); ds2 = (E2 - S) / E2; dt2 = np.nan_to_num((T2 - E2) / E2, nan=1e9)
                    g0 = np.zeros(len(J))
                    M1 = {n_: 随机3(O, H, L, C, MA, Mk, J, e1, g0, 2, g0, ds1, dt1, ts, 出, hi, 1700 + k_, 200, k_) for n_, k_ in Ms_名.items()}
                    M2 = {}
                    for n_, k_ in Ms_名.items():
                        mm = np.full_like(M1[n_], np.nan); mm[:, ii] = 随机3(O, H, L, C, MA, Mk, J[ii], e2[ii], g0[ii], 2, g0[ii], ds2[ii], dt2[ii], ts, 出, hi, 1800 + k_, 200, k_); M2[n_] = mm
                    报(rows, 段名[段], "突破（《1600》离现价 1ATR）", "先一半，回踩不破再加", 目, sA, tn, 0.5 * R1 + 0.5 * np.nan_to_num(R2) * w,
                       {n_: 0.5 * M1[n_] + 0.5 * np.nan_to_num(M2[n_]) * w for n_ in Ms_名}, J, e1, rg, 年数[段])
                    报(rows, 段名[段], "突破（《1600》离现价 1ATR）", "一次上满", 目, sA, tn, R1, M1, J, e1, rg, 年数[段])
                print(段, "突破", sA, 目, len(J), flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "表_公平随机.csv"), index=False); print("done")
