import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/home/claude/stock_data/probe/工具箱按个股行情_1212"); import 分组算 as F
X = pd.read_parquet(os.path.join(HERE, "包四3撇_单笔.parquet")); B = pd.read_parquet(os.path.join(HERE, "包四_单笔.parquet"))
B = B[B.版本.isin(["0 对照：没有任何止盈（只靠止损和120天）", "1 现在的（1.5R平一半）"])]
段名 = {"一": "2005–2014", "二": "2015–2021"}; key = ["加", "段", "来源", "j", "t"]
P = B.pivot_table(index=key, columns="版本", values="pct").reset_index().rename(columns={"0 对照：没有任何止盈（只靠止损和120天）": "没有止盈", "1 现在的（1.5R平一半）": "现在的"})
X = X.merge(P, on=key, how="left")
def 回撤(df):
    m = df.groupby(df.年.astype(str) + "-" + (df.t // 21).astype(str)).pct.mean().sort_index(); c = (1 + m / 100).cumprod(); return round(float((c / c.cummax() - 1).min() * 100), 1)
rows = []
for (加, 版本, 段, 来源), g in X.groupby(["加", "版本", "段", "来源"]):
    w = g.pct[g.pct > 0].sum(); l = -g.pct[g.pct <= 0].sum(); n2 = g[g.种类 == 2]; n1 = g[g.种类 == 1]; ab = g[g.加回 == 1]
    rows.append(dict(加=加, 版本=版本, 段=段名[段], 来源=来源, 笔数=len(g), 胜率pct=round((g.pct > 0).mean() * 100, 1), 每笔pct=round(g.pct.mean(), 3), 利润因子=round(w / l, 2), 最深回撤pct=回撤(g),
                     比没有止盈多pct=round((g.pct - g.没有止盈).mean(), 3), 比现在的多pct=round((g.pct - g.现在的).mean(), 3),
                     到第二个顶的笔数=int((g.种类 > 0).sum()), 盘涨继续拿=len(n1), 盘涨后真突破的比例pct=round(n1.突破过.mean() * 100, 1) if len(n1) else None,
                     急拉平掉=len(n2), 平掉后区间维持天数中位=float(n2.区间天.median()) if len(n2) else None, 加回笔数=len(ab),
                     加回那部分每笔R=round(ab.加回R.mean(), 3) if len(ab) else None, 加回那部分胜率pct=round((ab.加回R > 0).mean() * 100, 1) if len(ab) else None,
                     加回那部分每笔pct=round(ab.加回pct.mean(), 3) if len(ab) else None))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "包四3撇_总表.csv"), index=False)
G_ = []
for 加 in ("三笔加仓", "只做第一笔40%"):
    段们 = {}
    for 段 in ("一", "二"):
        g = X[(X.加 == 加) & (X.段 == 段) & (X.来源 == "真单") & (X.版本 == "3′ 主档 D1 4/5 平50% 3天收回")].copy(); g = F.贴(g, 段); g["R"] = g.pct - g.没有止盈; 段们[段] = (g, None)
    G_ += F.报("3′ 主档 − 没有止盈", 加, 段们, "周线30", base=None, 带分位=True)
GT = pd.DataFrame(G_); GT.to_csv(os.path.join(HERE, "包四3撇_按行情.csv"), index=False); J = F.判(GT); J.to_csv(os.path.join(HERE, "包四3撇_按行情_判.csv"), index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T.to_string()); print(J.to_string())
