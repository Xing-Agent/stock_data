"""《1745》补：每种改法和两种公平随机比（《1601》那两种）。不改 跑.py，只借它的 卖()。
① 同一天、换一只池子里的票；② 同一只票、晚 1～20 个交易日。挂单价 = 前一天收盘往上同样百分比；止损、第一目标离成交价的百分比照这笔原来的。各 100 次。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = "/home/claude/stock_data"
import importlib; P = importlib.import_module("跑"); 卖 = P.卖

@njit(cache=True)
def 随机(O, H, L, C, MA, A, Mk, J, ED, g, gm, ds, dt, 份, k, 早, seed, K, kind):
    np.random.seed(seed); n = len(J); N = C.shape[1]; T = C.shape[0]; M = np.full((K, n), np.nan)
    for kk in range(K):
        for i in range(n):
            for _ in range(40):
                if kind == 0:
                    d = ED[i]; j = np.random.randint(0, N)
                    if j == J[i] or not Mk[d - 1, j]: continue
                else:
                    j = J[i]; d = ED[i] + np.random.randint(1, 21)
                    if d >= T - 1: continue
                if not (np.isfinite(O[d, j]) and np.isfinite(C[d - 1, j]) and O[d, j] > 0): continue
                tr = C[d - 1, j] * (1 + g[i]); e = np.nan
                if O[d, j] > tr:
                    if O[d, j] - tr <= gm[i] * C[d - 1, j]: e = O[d, j]
                elif H[d, j] >= tr: e = tr
                if np.isfinite(e):
                    M[kk, i] = 卖(O[:, j], H[:, j], L[:, j], C[:, j], MA[:, j], A[:, j], d, e, e * (1 - ds[i]), e * (1 + dt[i]), 份, k, 早)[0]; break
    return M

S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); rows = []
for 段, 名 in (("一", "2005–2014"), ("二", "2015–2021")):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in "OHLC"); Mk = z["M"]
    s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
    s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
    x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
    J, T, E, S0, T1, a = x.j.values.astype(np.int64), x["T"].values.astype(np.int64), x.E.values, x.止损价.values, x.第一目标价.values, x.a.values
    ED = T + 1; pcv = C[T, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * a / pcv; dt = (T1 - E) / E
    ma = {n: pd.DataFrame(C).rolling(n).mean().to_numpy() for n in (10, 20, 50, 100)}
    pc = np.vstack([C[:1], C[:-1]]); A = pd.DataFrame(np.fmax(np.fmax(H - L, abs(H - pc)), abs(L - pc))).rolling(14).mean().to_numpy()
    案 = [("现在的", S0, 20, .5, 0, 0)] + [(f"止损：买价跌 {p}%", E * (1 - p / 100), 20, .5, 0, 0) for p in (5, 8, 10)] + [(f"止损：买价下 {k} 倍 ATR", E - k * a, 20, .5, 0, 0) for k in (1, 2, 3)]
    案 += [("卖法：到第一目标全卖", S0, 20, 1., 0, 0)] + [(f"卖法：不提前卖，最高收盘下 {k} 倍 ATR 跟着走", S0, 20, 0., k, 0) for k in (2, 3, 4)]
    案 += [(f"卖法：先卖一半，剩下看 {n} 日线", S0, n, .5, 0, 0) for n in (10, 50)] + [(f"卖法：不提前卖，跌破 {n} 日线走", S0, n, 0., 0, 1) for n in (20, 50, 100)]
    for 叫, S, n, 份, k, 早 in 案:
        r = np.array([卖(O[:, j], H[:, j], L[:, j], C[:, j], ma[n][:, j], A[:, j], ED[i], E[i], S[i], T1[i], 份, k, 早)[0] for i, j in enumerate(J)]); real = np.nanmean(r)
        ds = (E - S) / E; out = dict(段=名, 改法=叫, 每笔R=round(real, 3))
        for kind, kn in ((0, "随机①同一天换票"), (1, "随机②同票晚1到20天")):
            M = 随机(O, H, L, C, ma[n], A, Mk, J, ED, g, gm, ds, dt, 份, float(k), 早, 1745 + kind, 100, kind); mm = np.nanmean(M, axis=1)
            out[kn + "_每笔R"] = round(float(mm.mean()), 3); out[kn + "_分位"] = round(float((mm < real).mean() * 100), 0); out[kn + "_多出"] = round(real - float(mm.mean()), 3)
        rows.append(out); print(out, flush=True)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "表_和随机比.csv"), index=False)
