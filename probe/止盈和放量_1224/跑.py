"""《1603》两件（规矩照《1546》）。
① 赚到一定比例先卖一部分：等回踩第 1 层真单（《1116》）进场后只按保护线管（卡里 _hold_stop，每天收盘重算、只往上挪，收盘跌破全走，最多 250 天）= 现行；
   加一条：最高价碰到 进场价 ×(1+15% / 20% / 30%) 就在那个价卖 1/3 或 1/2（跳空高开按开盘），剩下照保护线。比每笔多赚还是少赚（% of 进场价）。
   随机：同一笔单里，从第一次赚到这么多那天起、到现行出场前，随便一天按收盘卖同样比例（×200）。
② 等回踩加成交量：信号日成交量 > 前 20 天均量的 1 / 1.2 / 1.5 倍才买（不够就接着等这一段下一个信号日），其余和《1116》第 1 层一样；出场甲、时间止损 15 天；
   随机用《1601》两种公平的（同一天换票 / 同票往后 1~20 天）。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd, importlib
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
for p in ("probe/近的退出线_1224", "probe/突破打法_1224", "probe/整套重测_1215", "probe/历史上出现过几次_1214", "probe/工具箱按个股行情_1212"): sys.path.insert(0, f"{ROOT}/{p}")
X = importlib.import_module("退出线"); F = importlib.import_module("三_公平随机"); Z = importlib.import_module("二_算账"); import 回放 as R, 行情标签 as G
FEE = 0.0005; 段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}

def 保护线持有(e, E, H, L, C, TR, lidx, T):
    """从进场日起按保护线管，返回出场日（收盘走）。"""
    line = -np.inf; last = e
    for d in range(e, min(T, e + 250)):
        if not np.isfinite(C[d]): continue
        last = d
        if d > e and C[d] < line: return d
        ln, _, _ = X.保护线和支撑(d, H, L, C, TR, lidx); line = max(line, ln)
    return last

if __name__ == "__main__":
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); A = []; B = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        RG = G.周线30(C, z["idx"]); T = len(idx); MA = pd.DataFrame(C).rolling(20).mean().to_numpy()
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        Ev = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        s["E"] = Ev; s["量比"] = V[s["T"].values, s.j.values] / VA[s["T"].values, s.j.values]
        # ---------- ② 成交量条件 ----------
        for 名, mv in (("不加（《1116》第 1 层）", None), ("量 > 1 倍 20 日均量", 1.0), ("量 > 1.2 倍", 1.2), ("量 > 1.5 倍", 1.5)):
            m = (s.振幅倍ATR >= .6) & np.isfinite(s.E)
            if mv is not None: m &= s.量比 > mv
            x = s[m].groupby(["j", "si"], sort=False).head(1)
            J = x.j.values.astype(np.int64); ED = (x["T"].values + 1).astype(np.int64); Ey = x.E.values; Sy = x.止损价.values; Ty = x.第一目标价.values
            pcv = C[ED - 1, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * x.a.values / pcv; ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; rg = RG[ED - 1, J]
            rr = F.批(O, H, L, C, MA, J, ED, Ey, Sy, Ty, 15, 0)
            Ms = {"随机①同一天换票": F.随机3(O, H, L, C, MA, Mk, J, ED, g, 1, gm, ds, dt, 15, 0, T - 1, 1603, 200, 0),
                  "随机②同一只票往后1到20天": F.随机3(O, H, L, C, MA, Mk, J, ED, g, 1, gm, ds, dt, 15, 0, T - 1, 1604, 200, 1)}
            F.报(B, 段名[段], "等回踩第 1 层", 名, "这一段高点", "0.618 下 0.5ATR", "时间止损 15 天", rr, Ms, J, ED, rg, 年数[段])
            print(段, 名, len(J), flush=True)
        # ---------- ① 先卖一部分 ----------
        x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
        rng = np.random.default_rng(1603)
        for j, gg in x.groupby("j"):
            Hj, Lj, Cj, Oj = H[:, j], L[:, j], C[:, j], O[:, j]; fin = np.isfinite(Cj) & np.isfinite(Hj) & np.isfinite(Lj)
            pc = np.r_[Cj[0], Cj[:-1]]; TR = np.maximum.reduce([Hj - Lj, np.abs(Hj - pc), np.abs(Lj - pc)])
            _, ls = R.摆动(np.where(fin, Hj, -np.inf), np.where(fin, Lj, np.inf)); lidx = np.flatnonzero(ls)
            for e, E in zip((gg["T"].values + 1).astype(int), gg.E.values):
                out = 保护线持有(e, E, Hj, Lj, Cj, TR, lidx, T); po = Cj[out]; base = (po * (1 - FEE) - E * (1 + FEE)) / E * 100
                pk = np.nanmax(Cj[e:out + 1]); d = dict(段=段名[段], j=j, 进场日=e, 进场价=E, 出场=out, 行情=int(RG[e - 1, j]), 现行赚pct=base, 现行最高浮盈pct=(pk / E - 1) * 100, 现行吐回pct=(pk - po) / pk * 100)
                for gpct in (15, 20, 30):
                    tg = E * (1 + gpct / 100); hit = -1
                    for dd in range(e, out + 1):
                        if np.isfinite(Hj[dd]) and Hj[dd] >= tg: hit = dd; break
                    for fr, fn in ((1 / 3, "三分之一"), (0.5, "一半")):
                        k = f"{gpct}% 卖{fn}"
                        if hit < 0 or (hit == out and Cj[out] < tg): d[k + "_触发"] = 0; d[k + "_多赚pct"] = 0.0; d[k + "_随机多赚pct"] = 0.0; continue
                        px = max(Oj[hit] if np.isfinite(Oj[hit]) and hit > e else tg, tg)
                        v = (fr * px * (1 - FEE) + (1 - fr) * po * (1 - FEE) - E * (1 + FEE)) / E * 100
                        d[k + "_触发"] = 1; d[k + "_多赚pct"] = v - base
                        days = np.arange(hit, out); days = days[np.isfinite(Cj[days])] if len(days) else days
                        d[k + "_随机抽"] = rng.choice(days, 200).tolist() if len(days) else []
                        d[k + "_比例"] = fr
                A.append(d)
        print(段, "①", len([q for q in A if q["段"] == 段名[段]]), flush=True)
        # 随机：每次抽样的整体平均（为了分位），就地算完
        for q in A:
            if q["段"] != 段名[段]: continue
            po = C[q["出场"], q["j"]]
            for gpct in (15, 20, 30):
                for fn in ("三分之一", "一半"):
                    k = f"{gpct}% 卖{fn}"; dd = q.pop(k + "_随机抽", None); fr = q.pop(k + "_比例", None)
                    if dd:
                        ph = C[np.array(dd), q["j"]]; Eq = None
                        q[k + "_随机200"] = list(fr * (ph - po) * (1 - FEE) / q["进场价"] * 100)   # 只差在卖的那部分：fr ×(卖价 − 现行出场价)，% of 进场价
                    elif k + "_随机200" not in q: q[k + "_随机200"] = None
    pd.DataFrame(B).to_csv(os.path.join(HERE, "表_等回踩加放量.csv"), index=False)
    pd.to_pickle(A, os.path.join(HERE, "逐笔_先卖一部分.pkl")); print("done")
