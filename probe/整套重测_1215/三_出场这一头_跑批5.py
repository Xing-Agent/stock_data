# -*- coding: utf-8 -*-
"""《1080》跑批-5 出场这一头：进场固定用第 2 层（信号日 + 次日突破 + 不进的四条全加），出场甲、乙并排；时间止损 10 / 15 / 20 天和不加；
池子：全部 / 近 6 个月最强 15%（★10%、20% 只配时间止损 15 天）。
进场单子的挑法逐行照跑批-3 的 二_算账.py（读同一份 第1层_信号日.parquet，同样的四条、同样的「同一段只进一次」），
「第 2 层 + 甲 + 全部池子」那一格先和跑批-3 的逐笔对：笔数、每笔平均 R 都要对上。
出场甲 = 跑批-3 的 甲()（+1.5R 平一半、止损挪成本、剩下到第一目标；第一目标不到 1.5R 到了就全走；跳空按开盘）。
出场乙（Gemini 版，《1228》）：+1.5R 不平，只把止损提到 −0.5R；+2R 平三分之一（跳空按开盘）并把止损挪到成本；剩下三分之二收盘跌破这只票 20 日均线当天收盘走。没有第一目标。
两种都：进场当天最低碰止损按 −1R；之后每天先查止损（跳空按开盘）；时间止损 = 进场后第 N 个交易日收盘还在就走；不加时最多拿 120 天。进出各 5 个基点。
随机对照照跑批-3 的 随机2()：同一只票、实际进场日前后 20 个交易日里随便挑一天，挂同样百分比的突破单（高开超过同样比例不追），
成交后止损、第一目标离成交价的百分比一样，出场办法一样，×200。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
import importlib.util
sp = importlib.util.spec_from_file_location("算账3", os.path.join(HERE, "二_算账.py")); B3 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B3)
甲 = B3.甲; 指标 = B3.指标; FEE = B3.FEE; 行名 = B3.行名


@njit(cache=True)
def 乙(O, H, L, C, MA, j, ed, E, S, T1, tstop):
    n = C.shape[0]; R0 = E - S
    if not (R0 > 0): return np.nan, 0
    cost = FEE * E
    if L[ed, j] <= S: return (S - E - cost - FEE * S) / R0, 0
    pos = 1.0; stop = S; lv1 = False; third = False; p15 = E + 1.5 * R0; p2 = E + 2.0 * R0; pnl = 0.0; last = ed
    for d in range(ed + 1, n):
        if not np.isfinite(C[d, j]): continue
        last = d; o = O[d, j] if np.isfinite(O[d, j]) else C[d, j]
        if L[d, j] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
        if not lv1 and H[d, j] >= p15:
            lv1 = True; stop = max(stop, E - 0.5 * R0)
        if not third and H[d, j] >= p2:
            px = max(o, p2); pnl += (1.0 / 3.0) * (px - E); cost += FEE * (1.0 / 3.0) * px; pos = 2.0 / 3.0; third = True; stop = E
        if third and np.isfinite(MA[d, j]) and C[d, j] < MA[d, j]:
            pnl += pos * (C[d, j] - E); cost += FEE * pos * C[d, j]; pos = 0.0; break
        if (tstop > 0 and d - ed >= tstop) or d - ed >= 120:
            pnl += pos * (C[d, j] - E); cost += FEE * pos * C[d, j]; pos = 0.0; break
    if pos > 0: pnl += pos * (C[last, j] - E); cost += FEE * pos * C[last, j]
    return (pnl - cost) / R0, last - ed


@njit(cache=True)
def 出(mode, O, H, L, C, MA, j, ed, E, S, T1, tstop):
    if mode == 0: return 甲(O, H, L, C, j, ed, E, S, T1, tstop)
    return 乙(O, H, L, C, MA, j, ed, E, S, T1, tstop)


@njit(cache=True)
def 批(mode, O, H, L, C, MA, J, ED, E, S, T1, tstop):
    n = len(J); R = np.empty(n); D = np.empty(n)
    for i in range(n):
        r, dd = 出(mode, O, H, L, C, MA, J[i], ED[i], E[i], S[i], T1[i], tstop); R[i] = r; D[i] = dd
    return R, D


@njit(cache=True)
def 随机(mode, O, H, L, C, MA, J, ED, g, gmax, ds, dt, tstop, lo, hi, seed, K):
    """照跑批-3 随机2() 的 mode=1（挂突破单）那一支，只是出场换成 甲 / 乙。"""
    np.random.seed(seed); n = len(J); M = np.full((K, n), np.nan)
    for k in range(K):
        for i in range(n):
            j = J[i]
            for _ in range(30):
                d = ED[i] + np.random.randint(-20, 21)
                if d - 1 < lo or d >= hi or not np.isfinite(O[d, j]) or not np.isfinite(C[d - 1, j]): continue
                px = C[d - 1, j]; tr = px * (1 + g[i])
                if O[d, j] > tr:
                    if O[d, j] - tr <= gmax[i] * px:
                        e = O[d, j]; M[k, i] = 出(mode, O, H, L, C, MA, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
                elif H[d, j] >= tr:
                    e = tr; M[k, i] = 出(mode, O, H, L, C, MA, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
    return M


def 第2层(段, C, RG, rank, spy, spy20, spyr):
    S1 = pd.read_parquet(os.path.join(HERE, "第1层_信号日.parquet"))
    s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True)
    T = s["T"].values; J = s.j.values
    s["行情"] = RG[T, J]; s["强度"] = rank[T, J]; s["spy弱"] = spy[T] < spy20[T]; s["spy跌"] = spyr[T]
    s["trig"] = s.H_T + 0.05 * s.a
    gap = 0.3
    E = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= gap * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
    m = s.振幅倍ATR >= 0.6
    m &= ~(s.spy弱 | (s.spy跌 < -1.2 / 100))
    m &= ~((s.回踩最大单日跌幅倍ATR > 2.5) | (s.连两天放量跌 == 1))
    m &= ~((s.第一目标价 - s.trig) / (s.trig - s.止损价) < 1.3)
    m &= ~(s.回踩天数比 > 1.5)
    m &= np.isfinite(E)
    x = s[m].assign(E=E[m], 突破价=s.trig[m], 高开上限=gap * s.a[m]); x = x.groupby(["j", "si"], sort=False).head(1)
    return x.assign(ed=x["T"] + 1, S=x.止损价, T1=x.第一目标价)


if __name__ == "__main__":
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; rows = []; 对 = []; 逐笔 = []
    X3 = pd.read_parquet(os.path.join(HERE, "第2层全加_出场甲_全部池子_单笔.parquet"))
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[k].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
        RG = G.周线30(C, z["idx"]); spy = z["spyC"].astype(float); spy20 = pd.Series(spy).rolling(20).mean().to_numpy(); spyr = spy / np.r_[np.nan, spy[:-1]] - 1
        r126 = C / np.vstack([np.full((126, C.shape[1]), np.nan), C[:-126]]) - 1; r126[~Mk] = np.nan
        rank = pd.DataFrame(r126).rank(axis=1, pct=True).to_numpy()
        MA = pd.DataFrame(C).rolling(20, min_periods=20).mean().to_numpy()
        lo = int(np.argmax(np.asarray(idx >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")))); hi = len(idx)
        x = 第2层(段, C, RG, rank, spy, spy20, spyr)
        cells = []
        for 池, q in (("全部", None), ("近 6 个月最强 15%", 0.15)):
            for ts in (15, 0, 10, 20): cells.append((池, q, ts))
        for 池, q in (("★最强 10%", 0.10), ("★最强 20%", 0.20)): cells.append((池, q, 15))
        for 池, q, ts in cells:
            y = x if q is None else x[x.强度 >= 1 - q]
            Jy = y.j.values.astype(np.int64); ED = y.ed.values.astype(np.int64); Ey = y.E.values.astype(float); Sy = y.S.values.astype(float); Ty = y.T1.values.astype(float)
            ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; pcv = C[ED - 1, Jy]; gg = (y.突破价.values - pcv) / pcv; gm = y.高开上限.values / pcv
            ts名 = "不加时间止损（最多 120 天）" if ts == 0 else ("时间止损 %d 天" % ts if ts == 15 else "★时间止损 %d 天" % ts)
            for mode, 出名 in ((0, "甲 现行：1.5R 平一半、挪成本、到第一目标"), (1, "乙 Gemini 版：1.5R 止损提到 −0.5R、2R 平三分之一挪成本、剩下跌破 20 日线走")):
                Rr, Dd = 批(mode, O, H, L, C, MA, Jy, ED, Ey, Sy, Ty, ts)
                M = 随机(mode, O, H, L, C, MA, Jy, ED, gg, gm, ds, dt, ts, lo, hi - 1, 1215, 200)
                if 池 == "全部" and mode == 0 and ts in (15, 0):
                    t3 = X3[(X3.段 == 段) & (X3.时间止损 == ts)]
                    对.append(dict(段=段名[段], 时间止损=ts, 跑批3_笔数=len(t3), 跑批5_笔数=len(Rr), 跑批3_每笔平均R=round(t3.R.mean(), 4), 跑批5_每笔平均R=round(float(np.nanmean(Rr)), 4),
                                  逐笔R一样的笔数=int(np.isclose(np.sort(t3.R.values), np.sort(Rr), atol=1e-9).sum()) if len(t3) == len(Rr) else None))
                if 池 == "全部" and ts == 15:
                    逐笔.append(pd.DataFrame(dict(段=段, 出场="甲" if mode == 0 else "乙", j=Jy, 进场日=ED, 进场价=Ey, 止损价=Sy, 第一目标价=Ty, R=Rr, 拿了几天=Dd)))
                for 行 in ("合计", 1, -1, 0):
                    mk = np.ones(len(y), bool) if 行 == "合计" else (y.行情.values == 行)
                    if mk.sum() == 0: continue
                    rr = Rr[mk]; mm = M[:, mk]; dm = np.nanmean(mm, axis=1); rp = 指标(mm[:20].ravel())
                    d = dict(段=段名[段], 出场=出名[:1], 池子=池, 时间止损=ts名, 行情=行 if 行 == "合计" else 行名[行], **指标(rr, Jy[mk], ED[mk], 年数[段]))
                    d.update(平均拿几天=round(float(np.nanmean(Dd[mk])), 1), 随机_每笔平均R=round(float(np.nanmean(dm)), 3), 真单减随机=round(float(np.nanmean(rr) - np.nanmean(dm)), 3),
                             真单在随机200次里的分位=round(float((dm < np.nanmean(rr)).mean() * 100), 1),
                             随机_整笔赚钱占比=rp.get("整笔赚钱占比"), 随机_利润因子=rp.get("利润因子"), 随机_胜率=rp.get("胜率_净赚过0点1R"),
                             随机_前15pct大单占总盈利=rp.get("前15pct大单占总盈利"), 随机_盈亏比=rp.get("盈亏比"))
                    rows.append(d)
                print(段, 池, ts, 出名[:1], len(y), round(float(np.nanmean(Rr)), 3), flush=True)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "表_出场这一头_跑批5.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(对).to_csv(os.path.join(HERE, "对数_跑批3跑批5重叠那一格.csv"), index=False, encoding="utf-8-sig")
    pd.concat(逐笔).to_parquet(os.path.join(HERE, "第2层全加_出场甲乙_全部池子_时间止损15_单笔_跑批5.parquet"), index=False)
    print(pd.DataFrame(对).to_string()); print("done")
