import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/home/claude/stock_data/probe/工具箱按个股行情_1212"); import 分组算 as F
U = pd.read_parquet(os.path.join(HERE, "包四_单笔.parquet")); 段名 = {"一": "2005–2014", "二": "2015–2021"}
def 回撤(df):
    m = df.groupby(df.年.astype(str) + "-" + (df.t // 21).astype(str)).pct.mean().sort_index(); c = (1 + m / 100).cumprod(); return round(float((c / c.cummax() - 1).min() * 100), 1)
rows = []
for (加, 版本, 段, 来源), g in U.groupby(["加", "版本", "段", "来源"]):
    w = g.pct[g.pct > 0].sum(); l = -g.pct[g.pct <= 0].sum(); q = g.pct.quantile(0.95)
    rows.append(dict(加=加, 版本=版本, 段=段名[段], 来源=来源, 笔数=len(g), 胜率pct=round((g.pct > 0).mean() * 100, 1), 每笔pct=round(g.pct.mean(), 3), 利润因子=round(w / l, 2),
                     最深回撤pct=回撤(g), 剔最赚5pct后每笔pct=round(g.pct[g.pct <= q].mean(), 3), 被出场规则带走的比例pct=round((g.出因 == 3).mean() * 100, 1) if "第二个顶" in 版本 or "合起来" in 版本 else None,
                     平均成交笔=round(g.笔.mean(), 2)))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "包四_总表.csv"), index=False)
key = ["加", "段", "来源", "j", "t"]; P = U.pivot_table(index=key, columns="版本", values="pct").reset_index()
D = []; G = []
for (加, 段, 来源), g in P.groupby(["加", "段", "来源"]):
    for v in [c for c in P.columns if isinstance(c, str) and c[:1] in "0234"]:
        dd = g[v] - g["1 现在的（1.5R平一半）"]; d0 = g[v] - g["0 对照：没有任何止盈（只靠止损和120天）"]
        D.append(dict(加=加, 段=段名[段], 来源=来源, 版本=v, 比现在的多pct=round(dd.mean(), 3), 比没有止盈的多pct=round(d0.mean(), 3), 和没有止盈比更好的比例pct=round((d0 > 0).mean() * 100, 1)))
for 加 in ("三笔加仓", "只做第一笔40%"):
    for v in ("2 放量大阳线 量2.2倍", "3 第二个顶 窗口3–12天", "4 合起来"):
        段们 = {}
        for 段 in ("一", "二"):
            g = P[(P.加 == 加) & (P.段 == 段) & (P.来源 == "真单")].copy(); g = F.贴(g, 段)
            g["R"] = g[v] - (g["1 现在的（1.5R平一半）"] if v.startswith("4") else g["0 对照：没有任何止盈（只靠止损和120天）"]); 段们[段] = (g, None)
        G += F.报(v + (" − 现在的" if v.startswith("4") else " − 没有止盈"), 加, 段们, "周线30", base=None, 带分位=True)
DT = pd.DataFrame(D); DT.to_csv(os.path.join(HERE, "包四_比现在的.csv"), index=False)
GT = pd.DataFrame(G); GT.to_csv(os.path.join(HERE, "包四_按行情.csv"), index=False); J = F.判(GT); J.to_csv(os.path.join(HERE, "包四_按行情_判.csv"), index=False)
src = U[(U.来源 == "真单") & (U.版本 == "1 现在的（1.5R平一半）") & (U.加 == "只做第一笔40%")].groupby(["段", "来源T"]).size().unstack()
src = (src.div(src.sum(axis=1), axis=0) * 100).round(1); src.to_csv(os.path.join(HERE, "包四_目标来源.csv"))
dist = U[(U.来源 == "真单") & (U.版本 == "1 现在的（1.5R平一半）") & (U.加 == "只做第一笔40%")].groupby("段").目标离进场ATR.describe(percentiles=[.25, .5, .75]).round(2)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(T[T.来源 == "真单"].to_string()); print(DT.to_string()); print(J.to_string()); print(src); print(dist)
print(T[T.来源 == "随机"][["加", "版本", "段", "每笔pct"]].to_string())
