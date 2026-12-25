"""主-策略 12-25 10:08：等回踩那套加「第一目标至少要有几倍风险才进场」：(第一目标 − 突破价) ÷ (突破价 − 止损) ≥ 1.3 / 1.5 / 2.0 才进，不够就接着等这一段下一个信号日。
其余和《1116》第 1 层一样（出场甲、时间止损 15 天）；随机用《1601》两种公平的（同一天换票 / 同票往后 1~20 天）。另报「错过的单子」：不设门槛时做了、设了门槛后这一段没做的那些，原来每笔多少。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd, importlib
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
for p in ("probe/突破打法_1224", "probe/整套重测_1215", "probe/工具箱按个股行情_1212"): sys.path.insert(0, f"{ROOT}/{p}")
F = importlib.import_module("三_公平随机"); Z = importlib.import_module("二_算账"); import 行情标签 as G
段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}
S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); B = []; 错过 = []
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); Mk = z["M"]; idx = pd.to_datetime(z["idx"])
    RG = G.周线30(C, z["idx"]); T = len(idx); MA = pd.DataFrame(C).rolling(20).mean().to_numpy()
    s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
    s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
    s["盈亏比"] = (s.第一目标价 - s.trig) / (s.trig - s.止损价)
    base_R = {}
    for 名, mv in (("不设门槛（《1116》第 1 层）", None), ("至少 1.3 倍", 1.3), ("至少 1.5 倍", 1.5), ("至少 2.0 倍", 2.0)):
        m = (s.振幅倍ATR >= .6) & np.isfinite(s.E)
        if mv is not None: m &= s.盈亏比 >= mv
        x = s[m].groupby(["j", "si"], sort=False).head(1)
        J = x.j.values.astype(np.int64); ED = (x["T"].values + 1).astype(np.int64); Ey = x.E.values; Sy = x.止损价.values; Ty = x.第一目标价.values
        pcv = C[ED - 1, J]; g = (x.trig.values - pcv) / pcv; gm = .3 * x.a.values / pcv; ds = (Ey - Sy) / Ey; dt = (Ty - Ey) / Ey; rg = RG[ED - 1, J]
        rr = F.批(O, H, L, C, MA, J, ED, Ey, Sy, Ty, 15, 0)
        Ms = {"随机①同一天换票": F.随机3(O, H, L, C, MA, Mk, J, ED, g, 1, gm, ds, dt, 15, 0, T - 1, 1225, 200, 0),
              "随机②同一只票往后1到20天": F.随机3(O, H, L, C, MA, Mk, J, ED, g, 1, gm, ds, dt, 15, 0, T - 1, 1226, 200, 1)}
        F.报(B, 段名[段], "等回踩第 1 层", 名, "这一段高点", "0.618 下 0.5ATR", "时间止损 15 天", rr, Ms, J, ED, rg, 年数[段])
        keys = set(zip(x.j.values, x.si.values))
        if mv is None:
            base_R = dict(zip(zip(x.j.values, x.si.values), rr)); base_x = x
        else:
            miss = [k for k in base_R if k not in keys]; mr = np.array([base_R[k] for k in miss]); mr = mr[np.isfinite(mr)]
            错过.append(dict(段=段名[段], 门槛=名, 不设门槛的段数=len(base_R), 这一档做了的段数=len(keys), 错过的段数=len(miss), 错过的占比=round(len(miss) / len(base_R) * 100, 1),
                           错过那些原来每笔R=round(mr.mean(), 3), 错过那些原来整笔赚钱占比=round((mr > 0).mean() * 100, 1),
                           错过那些原来利润因子=round(mr[mr > 0].sum() / -mr[mr < 0].sum(), 2)))
        print(段, 名, len(J), flush=True)
pd.DataFrame(B).to_csv(os.path.join(HERE, "表_盈亏比门槛.csv"), index=False); pd.DataFrame(错过).to_csv(os.path.join(HERE, "表_错过的单子.csv"), index=False)
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30)
b = pd.DataFrame(B); print(b[b.行情 == "合计"][["段", "上法", "笔数", "一年几笔", "每笔平均R", "利润因子", "整笔赚钱占比", "胜率_净赚过0点1R", "随机①同一天换票_每笔R", "随机①同一天换票_分位", "随机②同一只票往后1到20天_每笔R", "随机②同一只票往后1到20天_分位"]].to_string())
print(b[b.行情 != "合计"][["段", "上法", "行情", "笔数", "每笔平均R", "随机①同一天换票_分位", "随机②同一只票往后1到20天_分位"]].to_string()); print(pd.DataFrame(错过).to_string())
