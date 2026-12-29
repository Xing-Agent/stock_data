"""《1748》补：止损放宽各档拆开看 —— 涨跌横盘、逐年、代价（拿几天、每笔占账户多少、同时开着几笔、最长连亏）、两种公平随机。
不改 跑.py / 跑_放宽.py，只借 卖()。随机函数和 随机对照.py 一样（复制过来，避免 import 时把那边整个跑一遍）。只读到 2021 年底。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = "/home/claude/stock_data"
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import importlib; P = importlib.import_module("跑"); 卖 = P.卖; import 行情标签 as G

@njit(cache=True)
def 随机(O, H, L, C, MA, A, Mk, J, ED, g, gm, ds, dt, seed, K, kind):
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
                    M[kk, i] = 卖(O[:, j], H[:, j], L[:, j], C[:, j], MA[:, j], A[:, j], d, e, e * (1 - ds[i]), e * (1 + dt[i]), .5, 0.0, 0)[0]; break
    return M

def 最长连亏(r, order):
    x = r[order] < 0; best = cur = 0
    for v in x:
        cur = cur + 1 if v else 0; best = max(best, cur)
    return best

S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); 总 = []; 行情表 = []; 年表 = []
for 段, 名 in (("一", "2005–2014"), ("二", "2015–2021")):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in "OHLC"); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
    RG = G.周线30(C, z["idx"])
    s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
    s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
    x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
    J, T, E, S0, T1, a = x.j.values.astype(np.int64), x["T"].values.astype(np.int64), x.E.values, x.止损价.values, x.第一目标价.values, x.a.values
    ED = T + 1; pcv = C[T, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * a / pcv; dt = (T1 - E) / E
    MA = pd.DataFrame(C).rolling(20).mean().to_numpy()
    pc = np.vstack([C[:1], C[:-1]]); A = pd.DataFrame(np.fmax(np.fmax(H - L, abs(H - pc)), abs(L - pc))).rolling(14).mean().to_numpy()
    rg = np.array([{1: "涨", -1: "跌", 0: "横盘"}.get(int(v), "不够") if np.isfinite(v) else "不够" for v in RG[T, J]]); yr = idx[ED].year.values
    案 = [("现在的", S0)] + [(f"买价下 {k} 倍 ATR", E - k * a) for k in (2.5, 3, 3.5, 4, 5)]
    基 = None
    for 叫, S in 案:
        out = [卖(O[:, j], H[:, j], L[:, j], C[:, j], MA[:, j], A[:, j], ED[i], E[i], S[i], T1[i], .5, 0.0, 0) for i, j in enumerate(J)]
        r = np.array([o[0] for o in out]); sd = np.array([o[2] for o in out]); ds = (E - S) / E
        if 基 is None: 基 = r.copy()
        # 每笔占账户：每笔最多亏账户 0.5%，仓位 = 0.5% ÷ 止损距离
        仓 = np.minimum(0.005 / ds, 1.0)
        开 = np.zeros(C.shape[0]); 资 = np.zeros(C.shape[0])
        for i in range(len(J)): 开[ED[i]:sd[i] + 1] += 1; 资[ED[i]:sd[i] + 1] += 仓[i]
        段内 = 开 > 0
        d = dict(段=名, 止损=叫, 笔数=len(r), 每笔R=round(np.nanmean(r), 3), 拿几天_中位=int(np.median(sd - ED)), 拿几天_平均=round(np.mean(sd - ED), 1),
                 每笔占账户_中位pct=round(100 * np.median(仓), 1), 账户装得下几笔=round(1 / np.median(仓), 1),
                 所有信号都做_平均同时开着几笔=round(开[段内].mean(), 0), 所有信号都做_平均要的仓位倍数=round(资[段内].mean(), 1),
                 最长连亏_按卖出先后=最长连亏(r, np.argsort(sd, kind="stable")), 最长连亏_单票九成=int(np.percentile([最长连亏(r[J == j], np.argsort(sd[J == j], kind="stable")) for j in np.unique(J)], 90)))
        for kind, kn in ((0, "随机①同一天换票"), (1, "随机②同票晚1到20天")):
            M = 随机(O, H, L, C, MA, A, Mk, J, ED, g, gm, ds, dt, 1748 + kind, 100, kind); mm = np.nanmean(M, axis=1)
            d[kn + "_每笔R"] = round(float(mm.mean()), 3); d[kn + "_分位"] = round(float((mm < np.nanmean(r)).mean() * 100), 0)
        总.append(d); print(d, flush=True)
        for h in ("涨", "跌", "横盘"):
            m = rg == h; 行情表.append(dict(段=名, 止损=叫, 行情=h, 笔数=int(m.sum()), 每笔R=round(np.nanmean(r[m]), 3), 比现在=round(np.nanmean(r[m]) - np.nanmean(基[m]), 3)))
        for y in np.unique(yr):
            m = yr == y; 年表.append(dict(段=名, 止损=叫, 年=int(y), 笔数=int(m.sum()), 每笔R=round(np.nanmean(r[m]), 3), 比现在=round(np.nanmean(r[m]) - np.nanmean(基[m]), 3), 差总和=np.nansum(r[m] - 基[m])))
pd.DataFrame(总).to_csv(os.path.join(HERE, "表_放宽_代价和随机.csv"), index=False); pd.DataFrame(行情表).to_csv(os.path.join(HERE, "表_放宽_涨跌横盘.csv"), index=False)
Y = pd.DataFrame(年表); Y.to_csv(os.path.join(HERE, "表_放宽_逐年.csv"), index=False)
# 逐年汇总：几年好、几年差；去掉最好两年（按这一档比现在多赚的总 R）以后，每笔还多不多
汇 = []
for (段, 叫), g_ in Y[Y.止损 != "现在的"].groupby(["段", "止损"], sort=False):
    top2 = g_.nlargest(2, "差总和"); rest = g_.drop(top2.index)
    汇.append(dict(段=段, 止损=叫, 年数=len(g_), 好的年数=int((g_.比现在 > 0).sum()), 差的年数=int((g_.比现在 < 0).sum()), 最好两年=",".join(map(str, sorted(top2.年))),
                  全部每笔多=round(g_.差总和.sum() / g_.笔数.sum(), 3), 去掉最好两年每笔多=round(rest.差总和.sum() / rest.笔数.sum(), 3)))
pd.DataFrame(汇).to_csv(os.path.join(HERE, "表_放宽_逐年汇总.csv"), index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30)
print(pd.DataFrame(行情表).to_string()); print(pd.DataFrame(汇).to_string())
