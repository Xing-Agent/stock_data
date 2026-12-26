"""《1640》→《1641》：等回踩第 1 层（和《1605》不设门槛同一批单子）只换卖法。
甲0 = 《1605》代码原样（+1.5R 卖一半挪成本，到前高全卖；前高不到 1.5R 就到前高全卖）—— 用来对上 18,777 / 7,740。
甲 = 照卡写的：到前高卖一半，剩下止损提到买入价。
乙 = 到前高卖一半，剩下止损提到「最高价 − 3ATR」，只提不降。
丙m = 赚到 m 倍风险卖一半（m=1.5/2/2.5），剩下止损提到最近一个回调低点（左右各 3 根）下 0.5ATR，之后跟着新的回调低点只提不降。
丁k = 不提前卖，止损从第一天起 = 最高价 − kATR（k=2.5/3/3.5），只提不降。
所有版本：原止损不变（只会往上提）、时间止损 15 天、最多 120 天、单边 5bp。补一列「不加时间止损」看剩下那一半能不能跑出大肉。
ATR = 14 天真实波幅均值，用前一天的值。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd, importlib
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
for p in ("probe/突破打法_1224", "probe/整套重测_1215", "probe/工具箱按个股行情_1212"): sys.path.insert(0, f"{ROOT}/{p}")
F = importlib.import_module("三_公平随机"); Z = importlib.import_module("二_算账"); import 行情标签 as G
FEE = 0.0005

@njit(cache=True)
def 摆动低(L, j, d, k):
    # 到第 d 天收盘为止能确认的、最近一个回调低点（左右各 k 根）
    for c in range(d - k, k - 1, -1):
        lc = L[c, j]
        if not np.isfinite(lc): continue
        ok = True
        for u in range(c - k, c + k + 1):
            if u != c and not (L[u, j] > lc): ok = False; break
        if ok: return lc
        if d - c > 120: break
    return np.nan

@njit(cache=True)
def 卖(O, H, L, C, A, j, ed, E, S, T1, mode, par, ts):
    """mode 0=甲0  1=甲  2=乙(par=倍数)  3=丙(par=m)  4=丁(par=k)"""
    if mode == 0: return Z.甲(O, H, L, C, j, ed, E, S, T1, ts)[0]
    n = C.shape[0]; R0 = E - S
    if not (R0 > 0): return np.nan
    cost = FEE * E
    if L[ed, j] <= S: return (S - E - cost - FEE * S) / R0
    pos = 1.0; stop = S; half = False; pnl = 0.0; last = ed; hh = H[ed, j]
    tgt = T1 if mode <= 2 else (E + par * R0 if mode == 3 else 1e18)
    for d in range(ed + 1, n):
        if not np.isfinite(C[d, j]): continue
        last = d; o = O[d, j] if np.isfinite(O[d, j]) else C[d, j]
        if L[d, j] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
        if not half and H[d, j] >= tgt:
            px = max(o, tgt); pnl += 0.5 * (px - E); cost += FEE * 0.5 * px; pos = 0.5; half = True
            if mode == 1: stop = max(stop, E)
        hh = max(hh, H[d, j]); a = A[d, j]
        # 收盘后挪止损（明天起生效）
        if mode == 4 and np.isfinite(a): stop = max(stop, hh - par * a)
        elif half and mode == 2 and np.isfinite(a): stop = max(stop, hh - 3.0 * a)
        elif half and mode == 3 and np.isfinite(a):
            sl = 摆动低(L, j, d, 3)
            if np.isfinite(sl) and sl < C[d, j]: stop = max(stop, sl - 0.5 * a)
        if (ts > 0 and d - ed >= ts) or d - ed >= 120:
            pnl += pos * (C[d, j] - E); cost += FEE * pos * C[d, j]; pos = 0.0; break
    if pos > 0: pnl += pos * (C[last, j] - E); cost += FEE * pos * C[last, j]
    return (pnl - cost) / R0

@njit(cache=True)
def 批(O, H, L, C, A, J, ED, E, S, T1, mode, par, ts):
    R = np.empty(len(J))
    for i in range(len(J)): R[i] = 卖(O, H, L, C, A, J[i], ED[i], E[i], S[i], T1[i], mode, par, ts)
    return R

@njit(cache=True)
def 随机(O, H, L, C, A, Mk, J, ED, g, gmax, ds, dt, mode, par, ts, hi, seed, K, kind):
    """《1601》两种公平随机：0 同一天换票；1 同票往后 1～20 天。挂单价 = 前一天收盘往上同样百分比，止损/目标离成交价百分比照旧。"""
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
                tr = C[d - 1, j] * (1 + g[i]); e = np.nan
                if O[d, j] > tr:
                    if O[d, j] - tr <= gmax[i] * C[d - 1, j]: e = O[d, j]
                elif H[d, j] >= tr: e = tr
                if np.isfinite(e):
                    M[k, i] = 卖(O, H, L, C, A, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), mode, par, ts); break
    return M

版本 = [("甲0（《1605》代码原样）", 0, 0.0), ("甲（照卡：前高卖一半，剩下提到买入价）", 1, 0.0), ("乙（前高卖一半，剩下最高价−3ATR）", 2, 3.0),
        ("丙1.5（1.5R 卖一半，剩下回调低点下）", 3, 1.5), ("丙2（2R 卖一半，剩下回调低点下）", 3, 2.0), ("丙2.5（2.5R 卖一半，剩下回调低点下）", 3, 2.5),
        ("丁2.5（不提前卖，最高价−2.5ATR）", 4, 2.5), ("丁3（不提前卖，最高价−3ATR）", 4, 3.0), ("丁3.5（不提前卖，最高价−3.5ATR）", 4, 3.5)]
if __name__ == "__main__":
    只 = sys.argv[1:]  # 可传版本序号，先跑甲乙
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; rows = []; 逐笔 = {}; 线 = []
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet")
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); Mk = z["M"]
        T = C.shape[0]; RG = G.周线30(C, z["idx"])
        TR = np.fmax(H - L, np.fmax(np.abs(H - np.vstack([C[:1] * np.nan, C[:-1]])), np.abs(L - np.vstack([C[:1] * np.nan, C[:-1]]))))
        A = pd.DataFrame(TR).rolling(14).mean().shift(1).to_numpy()   # 第 d 天用前一天的 ATR
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
        J = x.j.values.astype(np.int64); ED = (x["T"].values + 1).astype(np.int64); Ey = x.E.values; Sy = x.止损价.values; Ty = x.第一目标价.values
        pcv = C[ED - 1, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * x.a.values / pcv; ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; rg = RG[ED - 1, J]
        ma50 = pd.DataFrame(C).rolling(50).mean().to_numpy()[ED - 1, J]; ma200 = pd.DataFrame(C).rolling(200).mean().to_numpy()[ED - 1, J]
        print(段, "笔数", len(J), flush=True)
        for vi, (名, mode, par) in enumerate(版本):
            if 只 and str(vi) not in 只: continue
            for ts, tn, K in ((15, "时间止损 15 天", 200), (0, "不加时间止损（最多 120 天）", 100)):
                rr = 批(O, H, L, C, A, J, ED, Ey, Sy, Ty, mode, par, ts)
                Ms = {"随机①同一天换票": 随机(O, H, L, C, A, Mk, J, ED, g, gm, ds, dt, mode, par, ts, T - 1, 1641, K, 0),
                      "随机②同一只票往后1到20天": 随机(O, H, L, C, A, Mk, J, ED, g, gm, ds, dt, mode, par, ts, T - 1, 1642, K, 1)}
                F.报(rows, 段名[段], 名, "等回踩第 1 层", "", "", tn, rr, Ms, J, ED, rg, 年数[段]); 逐笔[(段, 名, ts)] = rr
                if mode in (0, 1) and ts == 15:
                    for 位名, mk in (("50日线上", Ey > ma50), ("50日线下", Ey <= ma50), ("200日线上", Ey > ma200), ("200日线下", Ey <= ma200),
                                    ("两条线都在上", (Ey > ma50) & (Ey > ma200)), ("不是两条都在上", ~((Ey > ma50) & (Ey > ma200)))):
                        sub = {k_: v_[:, mk] for k_, v_ in Ms.items()}; F.报(线, 段名[段], 名, 位名, "", "", tn, rr[mk], sub, J[mk], ED[mk], rg[mk], 年数[段])
                print(段, 名, tn, round(np.nanmean(rr), 3), flush=True)
                pd.DataFrame(rows).to_csv(os.path.join(HERE, "表_四种卖法" + ("_" + "".join(只) if 只 else "") + ".csv"), index=False)
                if 线: pd.DataFrame([{**r, "均线位置": r["哪套"]} for r in 线]).to_csv(os.path.join(HERE, "表_均线上下" + ("_" + "".join(只) if 只 else "") + ".csv"), index=False)
    pd.to_pickle(逐笔, os.path.join(HERE, "逐笔" + ("_" + "".join(只) if 只 else "") + ".pkl")); print("done")
