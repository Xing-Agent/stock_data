"""包一包二汇总。「差」都是同一笔单子换规则前后比（规则 − 底子）。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/home/claude/stock_data/probe/工具箱按个股行情_1212"); import 分组算 as F
U = pd.read_parquet(os.path.join(HERE, "包一包二_单笔.parquet"))
段名 = {"一": "2005–2014", "二": "2015–2021"}
key = ["批", "段", "来源", "j", "k"]
B = U[U.版本 == "底子"][key + ["R", "pct"]].rename(columns={"R": "R底", "pct": "pct底"})
U = U.merge(B, on=key, how="left"); U["差R"] = U.R - U.R底; U["差pct"] = U.pct - U.pct底
def 回撤(df):
    """最深回撤：同一个月进场的单子把钱平分，一个月一轮、一轮接一轮复利（粗略的账户曲线，只用来比版本之间谁深谁浅）。"""
    m = df.groupby(df.年.astype(str) + "-" + (df.k // 21).astype(str)).pct.mean().sort_index()
    c = (1 + m / 100).cumprod(); return round(float((c / c.cummax() - 1).min() * 100), 1)
def 统计(g):
    w = g.pct[g.pct > 0].sum(); l = -g.pct[g.pct <= 0].sum(); q = g.R.quantile(0.95)
    return dict(笔数=len(g), 胜率pct=round((g.R > 0).mean() * 100, 1), 每笔R=round(g.R.mean(), 3), 每笔pct=round(g.pct.mean(), 3), 利润因子=round(w / l, 2) if l > 0 else None,
                最深回撤pct=回撤(g), 剔最赚5pct后每笔R=round(g.R[g.R <= q].mean(), 3), 止损不到3pct的笔数=int((g.风险pct < 3).sum()),
                止损不到3pct每笔R=round(g.R[g.风险pct < 3].mean(), 3) if (g.风险pct < 3).any() else None, 止损3pct以上每笔R=round(g.R[g.风险pct >= 3].mean(), 3) if (g.风险pct >= 3).any() else None)
rows = []
for (批, 版本, 段, 来源), g in U.groupby(["批", "版本", "段", "来源"]):
    r = dict(批=批, 版本=版本, 段=段名[段], 来源=来源, **统计(g), 差R=round(g.差R.mean(), 3), 差pct=round(g.差pct.mean(), 3),
             被规则动过的笔数=int(g.动过.sum()))
    if 版本.startswith("时间止损") and g.动过.sum() > 0: r["踢错pct（被踢后10天内到过2R）"] = round(g.loc[g.动过 == 1, "踢错"].mean() * 100, 1)
    rows.append(r)
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "包一包二_总表.csv"), index=False)
# 逐年（真单，差R）
Y = U[(U.来源 == "真单") & (U.版本 != "底子")].groupby(["批", "版本", "年"]).差R.mean().round(3).unstack(); Y.to_csv(os.path.join(HERE, "包一包二_逐年差R.csv"))
# 按个股行情分组（真单，差R，主定义 + 打乱 200 次）—— 只做默认档和相邻两档
主 = ["时间止损 N=2 门槛0.5ATR", "时间止损 N=3 门槛0.5ATR", "时间止损 N=4 门槛0.5ATR", "时间止损 N=5 门槛0.5ATR", "时间止损 N=3 门槛0.25ATR", "时间止损 N=3 门槛0.75ATR",
      "放量减仓 2.0倍", "放量减仓 2.5倍", "放量减仓 3.0倍", "放量减仓 2.5倍·财报后3天不用"]
G = []
for 批 in U.批.unique():
    for 版本 in 主:
        段们 = {}
        for 段 in ("一", "二"):
            g = U[(U.批 == 批) & (U.版本 == 版本) & (U.段 == 段) & (U.来源 == "真单")].copy(); g = F.贴(g, 段); g["R"] = g["差R"]; 段们[段] = (g, None)
        G += F.报(版本, 批, 段们, "周线30", base=None, 带分位=True)
GT = pd.DataFrame(G); GT.to_csv(os.path.join(HERE, "包一包二_按行情.csv"), index=False)
J = F.判(GT, "周线30"); J.to_csv(os.path.join(HERE, "包一包二_按行情_判.csv"), index=False)
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 400)
print(T[(T.来源 == "真单")][["批", "版本", "段", "笔数", "胜率pct", "每笔R", "每笔pct", "利润因子", "最深回撤pct", "差R", "差pct", "被规则动过的笔数", "踢错pct（被踢后10天内到过2R）"]].to_string())
print(J.to_string())
