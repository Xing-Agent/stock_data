# -*- coding: utf-8 -*-
"""主-策略 12-15 10:15 第 3 件（跑批-4）：Gemini《1228》第 2 题「方案 C：按日线做」那一套，进场用《1116》第 1 层，和《1116》同口径出表。
只读到 2021-12-31；engine/、skills_v2/ 没动；只给数字。

进场（照《1116》第 1 层，直接用它存好的信号表 第1层_信号日.parquet）：信号日 T 用 T−1 收盘那份计划；T+1 突破 T 日最高 + 0.05ATR 进，高开超过 0.3ATR 不追；同一段只进一次。
方案 C 加的东西（★ = 我们填的数，跑相邻三档）：
  · 大方向：月线 + 周线。周线 = 上一根走完的周线收盘在 30 周线上方、30 周线向上（和《1116》表三「涨」同一个标签）；
           月线 = 上一根走完的月线收盘在 10 个月均线上方。两样都满足才进。另报不加方向、只加周线。
  · 止损：0.618 线下 0.5 × ATR(日)（和《1116》一样）。
  · 第一止盈：日线前高（这一段的高点 = 《1116》的第一目标）；前提是这里离进场价 ≥ ★1.5R（1.3 / 2.0），不够就不进这一个信号日（同一段后面的信号日还能进）。
    到了平一半，止损挪到成本。
  · 第二止盈：剩下一半，收盘跌破日线 20 EMA，第二天开盘全走（另报 20 日简单均线）。平一半以前不看均线。
  · 时间止损：进场后 ★25 个交易日（20 / 30）还没到第一止盈，当天收盘全走。到了第一止盈以后不设时间上限（最多 250 天，防死循环）。
  · 进出各 5 个基点。R = 进场价 − 止损价。
对照：同一批进场单用《1116》的出场甲（+1.5R 平一半挪成本、剩下到第一目标、时间止损 15 天）。
随机对照：同《1116》随机2（同一只票、实际进场日前后 20 个交易日里随便挑一天，前一天收盘往上同样百分比挂突破价，高开超过同样比例不追；
         止损、第一止盈离成交价的百分比和真单一样，出场一样）×200。分位 = 200 次里有百分之几的平均 R 比真单低。
用法：python3 跑批4_日线那一套_1215.py
"""
import os, sys, importlib.util, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
spec = importlib.util.spec_from_file_location("算账", os.path.join(HERE, "二_算账.py")); A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
FEE = 0.0005; 行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}


@njit(cache=True)
def 丙(O, H, L, C, EM, j, ed, E, S, T1, tstop):
    """方案 C 出场。返回 (R, 拿了几天, 出场方式)：1 止损 2 时间止损 3 第一止盈后均线 4 第一止盈后挪成本被扫 5 到头。"""
    n = C.shape[0]; R0 = E - S
    if not (R0 > 0): return np.nan, 0, 0
    cost = FEE * E
    if L[ed, j] <= S: return (S - E - cost - FEE * S) / R0, 0, 1
    pos = 1.0; stop = S; half = False; pnl = 0.0; last = ed; out_at_open = False
    for d in range(ed + 1, n):
        if not np.isfinite(C[d, j]): continue
        last = d; o = O[d, j] if np.isfinite(O[d, j]) else C[d, j]
        if out_at_open:                                   # 昨天收盘跌破均线，今天开盘走
            pnl += pos * (o - E); cost += FEE * pos * o; pos = 0.0
            return (pnl - cost) / R0, d - ed, 3
        if L[d, j] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0
            return (pnl - cost) / R0, d - ed, 4 if half else 1
        if not half and H[d, j] >= T1:
            px = max(o, T1); pnl += 0.5 * (px - E); cost += FEE * 0.5 * px; pos = 0.5; half = True; stop = E
        if half:
            if np.isfinite(EM[d, j]) and C[d, j] < EM[d, j]: out_at_open = True
        elif tstop > 0 and d - ed >= tstop:
            pnl += pos * (C[d, j] - E); cost += FEE * pos * C[d, j]; pos = 0.0
            return (pnl - cost) / R0, d - ed, 2
        if d - ed >= 250:
            break
    if pos > 0: pnl += pos * (C[last, j] - E); cost += FEE * pos * C[last, j]
    return (pnl - cost) / R0, last - ed, 5


@njit(cache=True)
def 批丙(O, H, L, C, EM, J, ED, E, S, T1, tstop):
    n = len(J); R = np.empty(n); D = np.empty(n); W = np.empty(n)
    for i in range(n):
        r, dd, w = 丙(O, H, L, C, EM, J[i], ED[i], E[i], S[i], T1[i], tstop); R[i] = r; D[i] = dd; W[i] = w
    return R, D, W


@njit(cache=True)
def 随机丙(O, H, L, C, EM, J, ED, g, gmax, ds, dt, tstop, lo, hi, seed, K):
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
                        e = O[d, j]; M[k, i] = 丙(O, H, L, C, EM, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
                elif H[d, j] >= tr:
                    e = tr; M[k, i] = 丙(O, H, L, C, EM, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
    return M


def 月线方向(C, idx):
    """上一根走完的月线收盘在 10 个月均线上方 → True。"""
    df = pd.DataFrame(C, index=pd.to_datetime(idx)); mo = df.index.to_period("M")
    Mo = df.groupby(mo).last(); ma = Mo.rolling(10, min_periods=10).mean()
    pos = Mo.index.get_indexer(mo) - 1; ok = pos >= 0; p = np.where(ok, pos, 0)
    c = Mo.to_numpy()[p]; m = ma.to_numpy()[p]
    return ok[:, None] & np.isfinite(m) & (c > m)


if __name__ == "__main__":
    S1 = pd.read_parquet(os.path.join(HERE, "第1层_信号日.parquet"))
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; rows = []; 逐笔 = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[k].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
        assert idx[-1] <= pd.Timestamp("2021-12-31")
        RG = G.周线30(C, z["idx"]); MO = 月线方向(C, z["idx"])
        EMA = pd.DataFrame(C).ewm(span=20, adjust=False, ignore_na=True).mean().to_numpy().copy(); EMA[~np.isfinite(C)] = np.nan
        SMA = pd.DataFrame(C).rolling(20, min_periods=20).mean().to_numpy()
        r126 = C / np.vstack([np.full((126, C.shape[1]), np.nan), C[:-126]]) - 1; r126[~Mk] = np.nan
        rank = pd.DataFrame(r126).rank(axis=1, pct=True).to_numpy()
        lo = int(np.argmax(np.asarray(idx >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")))); hi = len(idx)
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True)
        T = s["T"].values; J = s.j.values
        s["行情"] = RG[T, J]; s["强度"] = rank[T, J]; s["周上"] = RG[T, J] == 1; s["月上"] = MO[T, J]
        s["trig"] = s.H_T + 0.05 * s.a
        E_all = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= 0.3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))

        def 选(方向="月周", tp1=1.5):
            m = (s.振幅倍ATR >= 0.6) & np.isfinite(E_all)
            if 方向 == "月周": m &= s.周上 & s.月上
            elif 方向 == "周": m &= s.周上
            if tp1:
                m &= (s.第一目标价 - E_all) / (E_all - s.止损价) >= tp1
            x = s[m].assign(E=E_all[m], 突破价=s.trig[m], 高开上限=0.3 * s.a[m]); x = x.groupby(["j", "si"], sort=False).head(1)
            return x.assign(ed=x["T"] + 1, S=x.止损价, T1=x.第一目标价)

        cfgs = [("《1116》第1层 + 出场甲（对照，原样）", 选(方向=None, tp1=None), "甲", 15, EMA),
                ("方案C 原样：月周方向 + 前高≥1.5R + 20EMA + 时间止损25", 选(), "丙", 25, EMA),
                ("　同一批进场换出场甲（看出场的作用）", 选(), "甲", 15, EMA),
                ("　不加方向", 选(方向=None), "丙", 25, EMA),
                ("　只加周线方向", 选(方向="周"), "丙", 25, EMA),
                ("　★前高≥1.3R", 选(tp1=1.3), "丙", 25, EMA),
                ("　★前高≥2.0R", 选(tp1=2.0), "丙", 25, EMA),
                ("　★时间止损20", 选(), "丙", 20, EMA),
                ("　★时间止损30", 选(), "丙", 30, EMA),
                ("　不加时间止损", 选(), "丙", 0, EMA),
                ("　第二止盈换 20 日简单均线", 选(), "丙", 25, SMA)]
        for 名, x, 出, ts, EM in cfgs:
            for 池, q in (("全部", None), ("近 6 个月最强 15%", 0.15)):
                if q is not None and not (名.startswith("方案C") or 名.startswith("《1116》")): continue
                y = x if q is None else x[x.强度 >= 1 - q]
                if len(y) == 0: continue
                Jy = y.j.values.astype(np.int64); ED = y.ed.values.astype(np.int64); Ey = y.E.values.astype(float); Sy = y.S.values.astype(float); Ty = y.T1.values.astype(float)
                ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; pcv = C[ED - 1, Jy]; gg = (y.突破价.values - pcv) / pcv; gm = y.高开上限.values / pcv
                if 出 == "甲":
                    Rr = A.批(O, H, L, C, Jy, ED, Ey, Sy, Ty, ts); Dd = np.full(len(Rr), np.nan); Ww = np.zeros(len(Rr))
                    M = A.随机2(O, H, L, C, Jy, ED, gg, 1, gm, ds, dt, ts, lo, hi - 1, 1215, 200)
                else:
                    Rr, Dd, Ww = 批丙(O, H, L, C, EM, Jy, ED, Ey, Sy, Ty, ts)
                    M = 随机丙(O, H, L, C, EM, Jy, ED, gg, gm, ds, dt, ts, lo, hi - 1, 1215, 200)
                if 名.startswith("方案C") and q is None:
                    逐笔.append(pd.DataFrame(dict(段=段, 票=[str(z["syms"][k]) for k in Jy], j=Jy, 信号日=[str(idx[k].date()) for k in ED - 1], 进场价=Ey, 止损价=Sy, 第一止盈价=Ty, R=Rr, 拿了几天=Dd, 出场方式=Ww)))
                for 行 in ("合计", 1, -1, 0):
                    mk = np.ones(len(y), bool) if 行 == "合计" else (y.行情.values == 行)
                    if mk.sum() == 0: continue
                    rr = Rr[mk]; dm = np.nanmean(M[:, mk], axis=1)
                    d = dict(段=段名[段], 哪一格=名.strip("　"), 池子=池, 行情=行 if 行 == "合计" else 行名[行], **A.指标(rr, Jy[mk], ED[mk], 年数[段]))
                    rp = A.指标(M[:20, mk].ravel())
                    d.update(随机_每笔平均R=round(float(np.nanmean(dm)), 3), 真单减随机=round(float(np.nanmean(rr) - np.nanmean(dm)), 3),
                             真单在随机200次里的分位=round(float((dm < np.nanmean(rr)).mean() * 100), 1), 随机_整笔赚钱占比=rp.get("整笔赚钱占比"))
                    if 出 == "丙" and 行 == "合计":
                        w = Ww[mk]; dd_ = Dd[mk]
                        d.update(拿的天数中位=float(np.nanmedian(dd_)), 出场_止损pct=round((w == 1).mean() * 100, 1), 出场_时间止损pct=round((w == 2).mean() * 100, 1),
                                 出场_到前高后均线pct=round((w == 3).mean() * 100, 1), 出场_到前高后成本被扫pct=round((w == 4).mean() * 100, 1), 到了第一止盈pct=round(((w == 3) | (w == 4) | (w == 5)).mean() * 100, 1))
                    rows.append(d)
                print(段, 名, 池, len(y), round(float(np.nanmean(Rr)), 3), flush=True)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "表_跑批4_日线那一套.csv"), index=False, encoding="utf-8-sig")
    pd.concat(逐笔).to_parquet(os.path.join(HERE, "跑批4_方案C原样_单笔.parquet"), index=False)
    print("done")
