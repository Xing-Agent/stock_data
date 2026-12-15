"""《1080》跑批-3 进场这一头 · 第二步：一层一层加条件，出场固定用甲（+1.5R 平一半、止损挪成本、剩下到第一目标或被止损；时间止损 15 天，另报不加），
每格配随机对照（同一只票、实际进场日前后 20 个交易日里随便挑一天按开盘进，止损、第一目标离进场的百分比一样，出场一样，×200）。
进出各 5 个基点。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
FEE = 0.0005; 行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}

@njit(cache=True)
def 甲(O, H, L, C, j, ed, E, S, T1, tstop):
    n = C.shape[0]; R0 = E - S
    if not (R0 > 0): return np.nan, 0
    cost = FEE * E
    if L[ed, j] <= S: return (S - E - cost - FEE * S) / R0, 0
    pos = 1.0; stop = S; half = False; p15 = E + 1.5 * R0; pnl = 0.0; last = ed
    for d in range(ed + 1, n):
        if not np.isfinite(C[d, j]): continue
        last = d; o = O[d, j] if np.isfinite(O[d, j]) else C[d, j]
        if L[d, j] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
        if not half and H[d, j] >= min(p15, T1):
            if T1 <= p15:
                px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
            px = max(o, p15); pnl += 0.5 * (px - E); cost += FEE * 0.5 * px; pos = 0.5; half = True; stop = E
            if H[d, j] >= T1:
                px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
        elif half and H[d, j] >= T1:
            px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; break
        if (tstop > 0 and d - ed >= tstop) or d - ed >= 120:
            pnl += pos * (C[d, j] - E); cost += FEE * pos * C[d, j]; pos = 0.0; break
    if pos > 0: pnl += pos * (C[last, j] - E); cost += FEE * pos * C[last, j]
    return (pnl - cost) / R0, last - ed

@njit(cache=True)
def 批(O, H, L, C, J, ED, E, S, T1, tstop):
    n = len(J); R = np.empty(n)
    for i in range(n): R[i] = 甲(O, H, L, C, J[i], ED[i], E[i], S[i], T1[i], tstop)[0]
    return R

@njit(cache=True)
def 随机(O, H, L, C, J, ED, ds, dt, tstop, lo, hi, seed, K):
    np.random.seed(seed); n = len(J); M = np.full((K, n), np.nan)
    for k in range(K):
        for i in range(n):
            ok = False; d = 0
            for _ in range(10):
                d = ED[i] + np.random.randint(-20, 21)
                if d >= lo and d < hi and np.isfinite(O[d, J[i]]) and O[d, J[i]] > 0:
                    ok = True; break
            if not ok: continue
            e = O[d, J[i]]
            M[k, i] = 甲(O, H, L, C, J[i], d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]
    return M

@njit(cache=True)
def 随机2(O, H, L, C, J, ED, g, mode, gmax, ds, dt, tstop, lo, hi, seed, K):
    """下单办法和真单一样：第 0 层挂限价买（前一天收盘往下同样的百分比），第 1、2 层挂突破买（前一天收盘往上同样的百分比，高开超过同样比例不追）。
    在实际进场日前后 20 个交易日里随便挑一天，挂不上就换一天（最多 30 次）；成交后止损、第一目标离成交价的百分比和真单一样。"""
    np.random.seed(seed); n = len(J); M = np.full((K, n), np.nan)
    for k in range(K):
        for i in range(n):
            j = J[i]
            for _ in range(30):
                d = ED[i] + np.random.randint(-20, 21)
                if d - 1 < lo or d >= hi or not np.isfinite(O[d, j]) or not np.isfinite(C[d - 1, j]): continue
                px = C[d - 1, j]
                if mode == 0:
                    lim = px * (1 - g[i])
                    if L[d, j] <= lim:
                        e = min(O[d, j], lim); M[k, i] = 甲(O, H, L, C, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
                else:
                    tr = px * (1 + g[i])
                    if O[d, j] > tr:
                        if O[d, j] - tr <= gmax[i] * px:
                            e = O[d, j]; M[k, i] = 甲(O, H, L, C, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
                    elif H[d, j] >= tr:
                        e = tr; M[k, i] = 甲(O, H, L, C, j, d, e, e * (1 - ds[i]), e * (1 + dt[i]), tstop)[0]; break
    return M

def 连亏(j, ed, r):
    out = []
    for _, g in pd.DataFrame(dict(j=j, ed=ed, r=r)).sort_values(["j", "ed"]).groupby("j"):
        m = c = 0
        for x in g.r.values:
            c = c + 1 if x < 0 else 0; m = max(m, c)
        out.append(m)
    return np.array(out)

def 指标(r, j=None, ed=None, 年数=1):
    fm = np.isfinite(r)
    if j is not None: j = j[fm]; ed = ed[fm]
    r = r[fm]; n = len(r)
    if n == 0: return dict(笔数=0)
    pos = r[r > 0]; neg = r[r < 0]; top = np.sort(r)[::-1][:max(1, int(round(n * 0.15)))]
    d = dict(笔数=n, 一年几笔=round(n / 年数, 1), 每笔平均R=round(r.mean(), 3), 盈亏比=round(pos.mean() / -neg.mean(), 2) if len(pos) and len(neg) else None,
             利润因子=round(pos.sum() / -neg.sum(), 2) if len(neg) else None, 胜率_净赚过0点1R=round((r > 0.1).mean() * 100, 1), 整笔赚钱占比=round((r > 0).mean() * 100, 1),
             前15pct大单占总盈利=round(top[top > 0].sum() / pos.sum() * 100, 1) if len(pos) else None)
    if j is not None:
        lk = 连亏(j, ed, r); d.update(最长连亏_单票中位=float(np.median(lk)), 最长连亏_单票九成=float(np.percentile(lk, 90)))
    return d

if __name__ == "__main__":
    L0 = pd.read_parquet(os.path.join(HERE, "第0层_碰到.parquet")); S1 = pd.read_parquet(os.path.join(HERE, "第1层_信号日.parquet"))
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; rows = []; 逐笔 = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[k].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
        RG = G.周线30(C, z["idx"]); spy = z["spyC"].astype(float); spy20 = pd.Series(spy).rolling(20).mean().to_numpy(); spyr = spy / np.r_[np.nan, spy[:-1]] - 1
        r126 = C / np.vstack([np.full((126, C.shape[1]), np.nan), C[:-126]]) - 1; r126[~Mk] = np.nan
        rank = pd.DataFrame(r126).rank(axis=1, pct=True).to_numpy()
        lo = int(np.argmax(np.asarray(idx >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")))); hi = len(idx)
        # ---------- 第 0 层 ----------
        a = L0[L0.段 == 段].reset_index(drop=True)
        cfgs = []
        a["行情"] = RG[a.碰到日 - 1, a.j]; a["强度"] = rank[a.碰到日 - 1, a.j]
        cfgs.append(("第0层 碰到 0.5 线就进", a.assign(ed=a.碰到日, E=a.进场价, S=a.止损价, T1=a.第一目标价)))
        # ---------- 第 1、2 层 ----------
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True)
        T = s["T"].values; J = s.j.values
        s["行情"] = RG[T, J]; s["强度"] = rank[T, J]; s["spy弱"] = spy[T] < spy20[T]; s["spy跌"] = spyr[T]
        s["trig"] = s.H_T + 0.05 * s.a
        def 进(gap):
            E = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= gap * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan)); return E
        def 选(rng=0.6, gap=0.3, f1=None, f2=None, f3=None, f4=False):
            m = s.振幅倍ATR >= rng
            if f1 is not None: m &= ~(s.spy弱 | (s.spy跌 < -f1 / 100))
            if f2 is not None: m &= ~((s.回踩最大单日跌幅倍ATR > f2) | (s.连两天放量跌 == 1))
            if f3 is not None: m &= ~((s.第一目标价 - s.trig) / (s.trig - s.止损价) < f3)
            if f4: m &= ~(s.回踩天数比 > 1.5)
            E = 进(gap); m &= np.isfinite(E)
            x = s[m].assign(E=E[m], 突破价=s.trig[m], 高开上限=gap * s.a[m]); x = x.groupby(["j", "si"], sort=False).head(1)
            return x.assign(ed=x["T"] + 1, S=x.止损价, T1=x.第一目标价)
        cfgs += [("第1层 信号日+次日突破", 选()),
                 ("第1层 ★振幅 0.5", 选(rng=0.5)), ("第1层 ★振幅 0.7", 选(rng=0.7)), ("第1层 ★高开 0.2", 选(gap=0.2)), ("第1层 ★高开 0.4", 选(gap=0.4)),
                 ("+① 大盘不行不进", 选(f1=1.2)), ("+① ★大盘跌 1.0%", 选(f1=1.0)), ("+① ★大盘跌 1.5%", 选(f1=1.5)),
                 ("+② 跌法坏不进", 选(f2=2.5)), ("+② ★大阴线 2.0ATR", 选(f2=2.0)), ("+② ★大阴线 3.0ATR", 选(f2=3.0)),
                 ("+③ 到目标不足 1.3R 不进", 选(f3=1.3)), ("+③ ★1.1R", 选(f3=1.1)), ("+③ ★1.5R", 选(f3=1.5)),
                 ("+④ 回踩太久不进", 选(f4=True)),
                 ("第2层 四条全加", 选(f1=1.2, f2=2.5, f3=1.3, f4=True))]
        for 名, x in cfgs:
            for 池, q in (("全部", None), ("近 6 个月最强 15%", 0.15), ("★最强 10%", 0.10), ("★最强 20%", 0.20)):
                if q is not None and not (名.startswith("第0层") or 名 in ("第1层 信号日+次日突破", "第2层 四条全加")): continue
                y = x if q is None else x[x.强度 >= 1 - q]
                if len(y) == 0: continue
                Jy = y.j.values.astype(np.int64); ED = y.ed.values.astype(np.int64); Ey = y.E.values.astype(float); Sy = y.S.values.astype(float); Ty = y.T1.values.astype(float)
                ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; pcv = C[ED - 1, Jy]
                if 名.startswith("第0层"): gg = (pcv - Ey) / pcv; mode = 0; gm = np.zeros(len(Ey))
                else: gg = (y.突破价.values - pcv) / pcv; mode = 1; gm = y.高开上限.values / pcv
                for ts, ts名 in ((15, "时间止损 15 天"), (0, "不加时间止损"), (10, "★时间止损 10 天"), (20, "★时间止损 20 天")):
                    if ts in (10, 20) and 名 != "第2层 四条全加": continue
                    if ts == 0 and 名 not in ("第0层 碰到 0.5 线就进", "第1层 信号日+次日突破", "第2层 四条全加"): continue
                    Rr = 批(O, H, L, C, Jy, ED, Ey, Sy, Ty, ts)
                    M0 = 随机(O, H, L, C, Jy, ED, ds, dt, ts, lo, hi - 1, 1215, 50)
                    M = 随机2(O, H, L, C, Jy, ED, gg, mode, gm, ds, dt, ts, lo, hi - 1, 1215, 200)
                    if 名 == "第2层 四条全加" and q is None and ts in (15, 0):
                        逐笔.append(pd.DataFrame(dict(段=段, j=Jy, 信号日=ED - 1, 进场日=ED, 进场价=Ey, 止损价=Sy, 第一目标价=Ty, 时间止损=ts, R=Rr)))
                    for 行 in ("合计", 1, -1, 0):
                        mk = np.ones(len(y), bool) if 行 == "合计" else (y.行情.values == 行)
                        if mk.sum() == 0: continue
                        rr = Rr[mk]; mm = M[:, mk]; dm = np.nanmean(mm, axis=1); dm0 = np.nanmean(M0[:, mk], axis=1)
                        d = dict(段=段名[段], 层=名, 池子=池, 时间止损=ts名, 行情=行 if 行 == "合计" else 行名[行], **指标(rr, Jy[mk], ED[mk], 年数[段]))
                        rp = 指标(mm[:20].ravel())
                        d.update(随机_每笔平均R=round(float(np.nanmean(dm)), 3), 真单减随机=round(float(np.nanmean(rr) - np.nanmean(dm)), 3),
                                 真单在随机200次里的分位=round(float((dm < np.nanmean(rr)).mean() * 100), 1),
                                 随机_整笔赚钱占比=rp.get("整笔赚钱占比"), 随机_利润因子=rp.get("利润因子"), 随机_胜率=rp.get("胜率_净赚过0点1R"),
                                 旁证_随机按开盘进_每笔平均R=round(float(np.nanmean(dm0)), 3), 旁证_真单在开盘进随机里的分位=round(float((dm0 < np.nanmean(rr)).mean() * 100), 1))
                        rows.append(d)
                print(段, 名, 池, len(y), flush=True)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "表_进场一层一层加.csv"), index=False)
    pd.concat(逐笔).to_parquet(os.path.join(HERE, "第2层全加_出场甲_全部池子_单笔.parquet"), index=False)
    print("done")
