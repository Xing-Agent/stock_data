"""C 包汇总：差同时按「几倍风险」和「百分点」报。换止损的工具（S1 固定 7%）会把风险放大很多倍，按底子风险折算的 R 会被小风险的单子放大，所以主看百分点。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F
U = pd.read_parquet(os.path.join(HERE, "C_地盘单子.parquet"))
for 段 in ("一", "二"):
    z = np.load(f"{F.ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O = z["O"]; m = U.段 == 段
    E = O[U.loc[m, "t"].values + 1, U.loc[m, "j"].values]; U.loc[m, "风险比"] = (E - U.loc[m, "S"].values) / E
工具 = ["T1 固定盈亏比2R全平", "到压力位先平", "时间止损", "T2 涨25%全平", "S3 吊灯3ATR", "S2 收盘跌破50日线", "跟着均线走", "S1 固定7%止损", "ATR倍数止损2ATR"]
rows = []
for 批, g in U.groupby("批"):
    for nm in 工具:
        for 定义 in ("周线30", "日线150", "摆动", "大盘"):
            gg = g.copy(); gg["R"] = (gg[nm] - gg["底子"]) * gg["风险比"] * 100     # 每笔差几个百分点
            rr = F.报(nm, 批, {s: (gg[gg.段 == s], None) for s in ("一", "二")}, 定义, base=None, 带分位=(定义 == "周线30"))
            for r in rr:
                s = "一" if r["段"] == "2005–2014" else "二"; x = gg[gg.段 == s]
                mm = (x[定义] != -9) if r["行情"] == "合计" else (x[定义] == {"涨": 1, "跌": -1, "横盘": 0}[r["行情"]])
                r["差pct"] = r.pop("每笔R", None); r.pop("胜率pct", None)
                r["差R"] = round(float((x.loc[mm, nm] - x.loc[mm, "底子"]).mean()), 3) if mm.any() else None
                r["用了每笔pct"] = round(float((x.loc[mm, nm] * x.loc[mm, "风险比"]).mean() * 100), 3) if mm.any() else None
                r["不用每笔pct"] = round(float((x.loc[mm, "底子"] * x.loc[mm, "风险比"]).mean() * 100), 3) if mm.any() else None
                r["用了胜率pct"] = round(float((x.loc[mm, nm] > 0).mean() * 100), 1) if mm.any() else None
            rows += rr
    if 批 == "碰区间底":
        for 定义 in ("周线30", "日线150", "摆动", "大盘"):
            gg = g.assign(R=g["底子"] * g["风险比"] * 100)
            rr = F.报("假跌破收回（对碰到没跌破）", 批, {s: (gg[(gg.段 == s) & (gg.假跌破 == 1)], gg[(gg.段 == s) & (gg.假跌破 == 0)]) for s in ("一", "二")}, 定义, 带分位=(定义 == "周线30"))
            for r in rr: r["差pct"] = r.pop("差R", None); r["用了每笔pct"] = r.pop("每笔R", None); r["不用每笔pct"] = r.pop("底子每笔R", None)
            rows += rr
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "C_地盘单子.csv"), index=False)
T2 = T.rename(columns={"差R": "差R_备用"}).rename(columns={"差pct": "差R"})    # 判() 读「差R」列，这里让它按百分点判
J = pd.concat([F.判(T2, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]).rename(columns={"一段差R": "一段差pct", "二段差R": "二段差pct"})
J.to_csv(os.path.join(HERE, "C_地盘单子_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.定义 == "周线30"].to_string())
