"""四种等待区并排：第 0 / 1 / 2 层 × 出场甲（时间止损 15 天，另报不加）× 全部池子，随机 ×200（下单办法一样）。算法和《1116》的 二_算账.py 同一份。"""
import os, sys, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/整套重测_1215"); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import importlib; Z = importlib.import_module("二_算账"); import 行情标签 as G
行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}; 段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; 种们 = ("现行", "①近5天", "②突破位", "③收窄")
L0 = pd.read_parquet(os.path.join(HERE, "第0层_碰到.parquet")); S1 = pd.read_parquet(os.path.join(HERE, "第1层_信号日.parquet")); 段表 = pd.read_parquet(os.path.join(HERE, "每段.parquet"))
rows = []
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[k].astype(float) for k in ("O", "H", "L", "C")); idx = pd.to_datetime(z["idx"])
    RG = G.周线30(C, z["idx"]); spy = z["spyC"].astype(float); spy20 = pd.Series(spy).rolling(20).mean().to_numpy(); spyr = spy / np.r_[np.nan, spy[:-1]] - 1
    lo = int(np.argmax(np.asarray(idx >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")))); hi = len(idx)
    for v in 种们:
        q = 段表[(段表.段 == 段) & (段表.种 == v)]; 有区 = q.第一次挂时收盘到近的一头几个ATR.notna()
        段信息 = dict(这一段涨势次数=len(q), 挂出过等待区的段=int(有区.sum()), 价格走到等待区的占比=round(q.碰到过[有区].mean() * 100, 1),
                    第一次挂时收盘到近的一头_平均几个ATR=round(q.第一次挂时收盘到近的一头几个ATR[有区].mean(), 2), 中位几个ATR=round(q.第一次挂时收盘到近的一头几个ATR[有区].median(), 2))
        a = L0[(L0.段 == 段) & (L0.种 == v)].reset_index(drop=True)
        cfg = [("第0层 碰到就进", a.assign(ed=a.碰到日, E=a.进场价, S=a.止损价, T1=a.第一目标价, 行情=RG[a.碰到日 - 1, a.j]), 0)]
        s = S1[(S1.段 == 段) & (S1.种 == v)].sort_values(["j", "si", "T"]).reset_index(drop=True); T = s["T"].values; J = s.j.values
        s["行情"] = RG[T, J]; s["spy弱"] = spy[T] < spy20[T]; s["spy跌"] = spyr[T]; s["trig"] = s.H_T + .05 * s.a
        E = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        def 选(f):
            m = (s.振幅倍ATR >= .6) & np.isfinite(E) & (s.trig > s.止损价)
            if f: m &= ~(s.spy弱 | (s.spy跌 < -.012)) & ~((s.回踩最大单日跌幅倍ATR > 2.5) | (s.连两天放量跌 == 1)) & ~((s.第一目标价 - s.trig) / (s.trig - s.止损价) < 1.3) & ~(s.回踩天数比 > 1.5)
            x = s[m].assign(E=E[m], 突破价=s.trig[m], 高开上限=.3 * s.a[m]).groupby(["j", "si"], sort=False).head(1)
            return x.assign(ed=x["T"] + 1, S=x.止损价, T1=x.第一目标价)
        cfg += [("第1层 信号日+次日突破", 选(False), 1), ("第2层 四条全加", 选(True), 1)]
        for 名, y, mode in cfg:
            y = y[(y.E > y.S)]
            if len(y) == 0: continue
            Jy = y.j.values.astype(np.int64); ED = y.ed.values.astype(np.int64); Ey = y.E.values.astype(float); Sy = y.S.values.astype(float); Ty = y.T1.values.astype(float)
            ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; pcv = C[ED - 1, Jy]
            if mode == 0: gg = (pcv - Ey) / pcv; gm = np.zeros(len(Ey))
            else: gg = (y.突破价.values - pcv) / pcv; gm = y.高开上限.values / pcv
            for ts, ts名 in ((15, "时间止损 15 天"), (0, "不加时间止损")):
                Rr = Z.批(O, H, L, C, Jy, ED, Ey, Sy, Ty, ts); M = Z.随机2(O, H, L, C, Jy, ED, gg, mode, gm, ds, dt, ts, lo, hi - 1, 1215, 200)
                for 行 in ("合计", 1, -1, 0):
                    mk = np.ones(len(y), bool) if 行 == "合计" else (y.行情.values == 行)
                    if mk.sum() == 0: continue
                    rr = Rr[mk]; dm = np.nanmean(M[:, mk], axis=1); rp = Z.指标(M[:20, mk].ravel())
                    d = dict(段=段名[段], 等待区=v, 层=名, 时间止损=ts名, 行情=行 if 行 == "合计" else 行名[行], **(段信息 if 行 == "合计" else {}), **Z.指标(rr, Jy[mk], ED[mk], 年数[段]),
                             止损离进场中位pct=round(float(np.median(ds[mk])) * 100, 2), 目标离进场中位pct=round(float(np.median(dt[mk])) * 100, 2),
                             随机_每笔平均R=round(float(np.nanmean(dm)), 3), 真单减随机=round(float(np.nanmean(rr) - np.nanmean(dm)), 3),
                             真单在随机200次里的分位=round(float((dm < np.nanmean(rr)).mean() * 100), 1), 随机_整笔赚钱占比=rp.get("整笔赚钱占比"))
                    rows.append(d)
            print(段, v, 名, len(y), flush=True)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "表_四种等待区并排.csv"), index=False); print("done")
