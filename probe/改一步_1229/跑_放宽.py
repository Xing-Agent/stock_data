"""用户想把止损、卖法改一步，成绩会怎样。《1744》
进场和《1727》同一批：等回踩第 1 层（美股，2005–2014 / 2015–2021），进场不动，只换一步，其余照卡上走法。
止损换：按买价固定跌 5/8/10%；按买价下 1/2/3 倍 ATR。
卖法换（止损用现在的）：到第一目标全卖；不提前卖、最高收盘下 2/3/4 倍 ATR 跟着走；先卖一半后剩下的看 10/20/50 日线；不提前卖、只看 20/50/100 日线。
每笔冒的钱一样，成绩按 R。单边 5bp。最多 120 天。2022 年以后不读，engine/ 不碰。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); FEE = 0.0005

@njit(cache=True)
def 卖(O, H, L, C, MA, A, ed, E, S, T1, 份, k吊, 看线早):
    """份=到第一目标卖掉的比例（0 不卖）；k吊>0 用吊灯；看线早=1 从头就看均线（收盘高过线以后）。"""
    n = len(C); R0 = E - S
    if not (R0 > 0): return np.nan, 0, -1
    cost = FEE * E
    if L[ed] <= S: return (S - E - cost - FEE * S) / R0, 1, ed
    pos = 1.0; stop = S; half = False; pnl = 0.0; last = ed; mx = C[ed]; 上过 = C[ed] > MA[ed] if np.isfinite(MA[ed]) else False
    for d in range(ed + 1, n):
        if not np.isfinite(C[d]): continue
        last = d; o = O[d] if np.isfinite(O[d]) else C[d]
        if L[d] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px
            return (pnl - cost) / R0, (1 if not half else 0), d
        if 份 > 0 and not half and H[d] >= T1:
            px = max(o, T1); pnl += 份 * (px - E); cost += FEE * 份 * px; pos -= 份; half = True; stop = max(stop, E)
            if pos <= 1e-9: return (pnl - cost) / R0, 0, d
        if np.isfinite(MA[d]):
            if (half or (看线早 == 1 and 上过)) and k吊 == 0 and C[d] < MA[d]: break
            if C[d] > MA[d]: 上过 = True
        mx = max(mx, C[d])
        if k吊 > 0 and np.isfinite(A[d]): stop = max(stop, mx - k吊 * A[d])
        if d - ed >= 120: break
    pnl += pos * (C[last] - E); cost += FEE * pos * C[last]
    return (pnl - cost) / R0, 0, last

if __name__ == "__main__":
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); rows = []
    for 段, 名, 年 in (("一", "2005–2014", 10), ("二", "2015–2021", 7)):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in "OHLC")
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
        J, T, E, S0, T1, a = x.j.values.astype(int), x["T"].values.astype(int), x.E.values, x.止损价.values, x.第一目标价.values, x.a.values
        ma = {n: pd.DataFrame(C).rolling(n).mean().to_numpy() for n in (10, 20, 50, 100)}
        pc = np.vstack([C[:1], C[:-1]]); A = pd.DataFrame(np.fmax(np.fmax(H - L, abs(H - pc)), abs(L - pc))).rolling(14).mean().to_numpy()
        案 = [("现在的", S0, 20, .5, 0, 0)]
        案 += [(f"止损：买价跌 {p}%", E * (1 - p / 100), 20, .5, 0, 0) for p in (5, 8, 10)]
        案 += [(f"止损：买价下 {k} 倍 ATR", E - k * a, 20, .5, 0, 0) for k in (2.5, 3, 3.5, 4, 5)]
        案 += [("卖法：到第一目标全卖", S0, 20, 1., 0, 0)]
        案 += [(f"卖法：不提前卖，最高收盘下 {k} 倍 ATR 跟着走", S0, 20, 0., k, 0) for k in (2, 3, 4)]
        案 += [(f"卖法：先卖一半，剩下看 {n} 日线", S0, n, .5, 0, 0) for n in (10, 50)]
        案 += [(f"卖法：不提前卖，跌破 {n} 日线走", S0, n, 0., 0, 1) for n in (20, 50, 100)]
        for 叫, S, n, 份, k, 早 in 案:
            r = np.empty(len(J)); f = np.zeros(len(J)); sd = np.zeros(len(J), int)
            for i, j in enumerate(J): r[i], f[i], sd[i] = 卖(O[:, j], H[:, j], L[:, j], C[:, j], ma[n][:, j], A[:, j], T[i] + 1, E[i], S[i], T1[i], 份, k, 早)
            ok = np.isfinite(r); q = r[ok]; lo, hi = np.quantile(q, [.001, .999]); cum = pd.Series(q).groupby(sd[ok]).sum().sort_index().cumsum()
            rows.append(dict(段=名, 改法=叫, 笔数=len(q), 止损距离=round(100 * np.median((E - S)[ok] / E[ok]), 1), 赚钱占比=round(100 * (q > 0).mean(), 1), 每笔R=round(q.mean(), 3),
                             掐两头=round(q[(q >= lo) & (q <= hi)].mean(), 3), 利润因子=round(q[q > 0].sum() / -q[q < 0].sum(), 2), 整笔打止损=round(100 * f[ok].mean(), 1),
                             拿几天=int(np.median((sd - T - 1)[ok])), 最深回撤R=round(float((cum - cum.cummax()).min()), 0)))
    t = pd.DataFrame(rows); t.to_csv(f"{HERE}/表_放宽.csv", index=False); pd.set_option("display.width", 250); print(t.to_string())
