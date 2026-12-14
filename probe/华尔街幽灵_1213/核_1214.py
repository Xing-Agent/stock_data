"""主-策略 12-14 08:30 要的三张补表（核《1111》「碰箱底不如随机进」和《1112》3′「加回那一半两段都赚」）。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"; sys.path.insert(0, HERE); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import 包三 as P3, 包四 as P4, 包四_3撇 as P3p, 行情标签 as G
段名 = {"一": "2005–2014", "二": "2015–2021"}; T1 = []; T3 = []
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M")); syms = z["syms"]
    V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
    idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); rnd = np.random.default_rng(1062).random(C.shape)
    for Lb in (20, 40, 60):
        for 来源, 随 in (("真单（碰箱底）", False), ("随机（止损 = 箱底 − 0.3ATR，原来那组）", True), ("一样紧的随机（止损 = 当天最低 − 0.3ATR）", True)):
            d = pd.DataFrame(P3.找(H, L, C, A, Mk, Lb, 随, rnd), columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
            d = d[idx[d.t.values] >= a0].reset_index(drop=True)
            if 随: d = d.sample(min(len(d), 20000), random_state=1).reset_index(drop=True)
            if 来源.startswith("一样紧"): d["lo"] = L[d.t.values, d.j.values]
            for 平半, 出场 in ((True, "照底子（1.5R 平一半）"), (False, "不在 1.5R 平一半")):
                r = np.array([P3.走(O, H, L, C, V, VA, A, int(j), int(t), hi, lo, a, 1.0, 0, 0, 0, 0, False, 平半) for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)])
                ok = np.isfinite(r[:, 0]); pct = r[ok, 0]; rk = r[ok, 5]; R = pct / rk; days = r[ok, 6]
                T1.append(dict(L=Lb, 段=段名[段], 出场=出场, 组=来源, 笔数=int(ok.sum()), 第一笔风险pct_平均=round(rk.mean(), 2), 第一笔风险pct_中位=round(np.median(rk), 2),
                               每笔R=round(R.mean(), 3), 每笔R_中位=round(np.median(R), 3), 每笔pct=round(pct.mean(), 3), 胜率pct=round((pct > 0).mean() * 100, 1), 平均拿几天=round(days.mean(), 1)))
            print(段, Lb, 来源, len(d), flush=True)
    # 表三：3′ 加回那一半（原主档写法：回踩 1ATR、4/5 盘涨、平 50%、3 天收回）
    RG = G.周线30(C, z["idx"])
    d = pd.DataFrame(P3.找(H, L, C, A, Mk, 40, False, rnd), columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int); d = d[idx[d.t.values] >= a0].reset_index(drop=True)
    d["T"] = [P4.目标(H, A, int(j), int(t), hi, lo, a)[0] for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)]
    for 加, 加名 in ((1, "三笔加仓"), (0, "只做第一笔40%")):
        r = np.array([P3p.走(O, H, L, C, V, VA, A, RG, int(j), int(t), hi, lo, a, T, .4, .4, .2, 加, 1.0, 4, 5, 0.5, 3, 0) for j, t, hi, lo, a, T in zip(d.j, d.t, d.hi, d.lo, d.a, d["T"])])
        x = d[["j", "t"]].copy(); x["加回"] = r[:, 4]; x["R"] = r[:, 5]; x["风险"] = r[:, 7]; x = x[(x.加回 == 1) & np.isfinite(x.R)]
        x["票"] = syms[x.j.values]; x["年"] = idx[x.t.values].year; x["加"] = 加名; x["段"] = 段名[段]; T3.append(x)
T1 = pd.DataFrame(T1); T1.to_csv(os.path.join(HERE, "核1214_表一表二.csv"), index=False)
X = pd.concat(T3, ignore_index=True); X["R15"] = X.R - 0.0020 / X.风险           # 进出各多 10 个基点（5 → 15）
X.to_csv(os.path.join(HERE, "核1214_表三_加回单笔.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); print(T1.to_string())
for (加, 段), g in X.groupby(["加", "段"]):
    lo_ = g[g.风险 < 0.03]; hi_ = g[g.风险 >= 0.03]; tot = g.R.sum(); top5 = g.groupby("票").R.sum().nlargest(5)
    print(加, 段, "笔", len(g), "每笔R", round(g.R.mean(), 3), "| 止损<3%:", len(lo_), round(lo_.R.mean(), 3), "| ≥3%:", len(hi_), round(hi_.R.mean(), 3),
          "| 成本15bp每笔R", round(g.R15.mean(), 3), "| 最赚5只占总R", round(top5.sum() / tot * 100, 1) if tot > 0 else None, list(top5.index))
    print("  逐年", g.groupby("年").R.agg(["size", "mean"]).round(2).T.to_dict())
