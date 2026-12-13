import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/home/claude/stock_data/probe/工具箱按个股行情_1212"); import 分组算 as F
U = pd.read_parquet(os.path.join(HERE, "包三_单笔.parquet")); 段名 = {"一": "2005–2014", "二": "2015–2021"}
def 回撤(df):
    m = df.groupby(df.年.astype(str) + "-" + (df.t // 21).astype(str)).pct.mean().sort_index(); c = (1 + m / 100).cumprod(); return round(float((c / c.cummax() - 1).min() * 100), 1)
def 统计(g):
    w = g.pct[g.pct > 0].sum(); l = -g.pct[g.pct <= 0].sum(); q = g.pct.quantile(0.95)
    return dict(笔数=len(g), 胜率pct=round((g.pct > 0).mean() * 100, 1), 每笔pct=round(g.pct.mean(), 3), 利润因子=round(w / l, 2) if l > 0 else None, 最深回撤pct=回撤(g),
                剔最赚5pct后每笔pct=round(g.pct[g.pct <= q].mean(), 3), 止损不到3pct每笔=round(g.pct[g.风险pct < 3].mean(), 3) if (g.风险pct < 3).any() else None,
                止损3pct以上每笔=round(g.pct[g.风险pct >= 3].mean(), 3), 平均成交笔=round(g.笔.mean(), 2))
rows = []
for (L, 版本, 段, 来源), g in U.groupby(["L", "版本", "段", "来源"]):
    rows.append(dict(L=L, 版本=版本, 段=段名[段], 来源=来源, **统计(g)))
    if 来源 == "真单": rows.append(dict(L=L, 版本=版本 + " · 过滤掉坏位置", 段=段名[段], 来源=来源, **统计(g[~g.坏位置])))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "包三_总表.csv"), index=False)
# 同一笔单子：加仓（主版本）减各对照；「不在1.5R平一半」那一组另算
key = ["L", "段", "来源", "j", "t"]
P = U.pivot_table(index=key, columns="版本", values="pct").reset_index()
diff = []; K = []; G = []
for 后 in ("", " · 不在1.5R平一半"):
    主 = "加仓 4:4:2 · 算不过不加" + 后
    for (L, 段, 来源), g in P.groupby(["L", "段", "来源"]):
        for 对 in ("不加·同资金（第一笔下满）", "不加·同第一笔（只做 40%）", "加仓 4:4:2 · 没有硬条件", "加仓 4:4:2 · 算不过减半加"):
            c = 对 + 后
            if c in g and 主 in g and g[c].notna().any():
                dd = g[主] - g[c]; diff.append(dict(出场=("照底子" if not 后 else "不在1.5R平一半"), L=L, 段=段名[段], 来源=来源, 比的是=f"加仓4:4:2算不过不加 − {对}", 差pct=round(dd.mean(), 3), 加仓更好的比例pct=round((dd > 0).mean() * 100, 1), 笔数=int(dd.notna().sum())))
    M = U[(U.来源 == "真单") & (U.版本 == 主)].copy(); MF = U[(U.来源 == "真单") & (U.版本 == "加仓 4:4:2 · 算不过不加 · 突破失败就走" + 后)][key + ["pct"]].rename(columns={"pct": "pct失败走"})
    M = M.merge(MF, on=key, how="left"); N1 = U[(U.来源 == "真单") & (U.版本 == "不加·同第一笔（只做 40%）" + 后)][key + ["pct"]].rename(columns={"pct": "pct只第一笔"}); M = M.merge(N1, on=key, how="left")
    MN = U[(U.来源 == "真单") & (U.版本 == "加仓 4:4:2 · 没有硬条件" + 后)][key + ["笔"]].rename(columns={"笔": "笔无硬"}); M = M.merge(MN, on=key, how="left")
    M["类"] = np.select([M.笔 == 1, (M.笔 == 2) & ((M.突破 == 0) | (M.回箱 == 1)), (M.笔 == 3) & (M.出因 == 0) & (M.pct < 0)],
                        ["只成交了第一笔", "买了前两笔、没突破或突破后掉回箱内", "三笔买满后打到止损（亏）"], "其余")
    for (L, 段, 类), g in M.groupby(["L", "段", "类"]):
        K.append(dict(出场=("照底子" if not 后 else "不在1.5R平一半"), L=L, 段=段名[段], 类=类, 笔数=len(g), 占比pct=round(len(g) / len(M[(M.L == L) & (M.段 == 段)]) * 100, 1), 每笔pct=round(g.pct.mean(), 3),
                      不亏的比例pct=round((g.pct >= 0).mean() * 100, 1), 小赚走的比例pct_0到1=round(((g.pct >= 0) & (g.pct <= 1)).mean() * 100, 1),
                      突破失败就走那一版每笔pct=round(g.pct失败走.mean(), 3), 同一笔只做第一笔每笔pct=round(g.pct只第一笔.mean(), 3)))
    for (L, 段), g in M.groupby(["L", "段"]):
        K.append(dict(出场=("照底子" if not 后 else "不在1.5R平一半"), L=L, 段=段名[段], 类="（有硬条件时）加到第二笔的比例 / 没有硬条件时", 笔数=len(g),
                      占比pct=round((g.笔 >= 2).mean() * 100, 1), 每笔pct=round((g.笔无硬 >= 2).mean() * 100, 1)))
    for L in (20, 40, 60):
        段们 = {}
        for 段 in ("一", "二"):
            g = P[(P.L == L) & (P.段 == 段) & (P.来源 == "真单")].copy(); g = F.贴(g, 段); g["R"] = g[主] - g["不加·同资金（第一笔下满）" + 后]; 段们[段] = (g, None)
        G += F.报("加仓 − 不加·同资金" + 后, f"L={L}", 段们, "周线30", base=None, 带分位=True)
D = pd.DataFrame(diff); D.to_csv(os.path.join(HERE, "包三_同一笔比.csv"), index=False)
KT = pd.DataFrame(K); KT.to_csv(os.path.join(HERE, "包三_几类单子.csv"), index=False)
GT = pd.DataFrame(G); GT.to_csv(os.path.join(HERE, "包三_按行情.csv"), index=False); J = F.判(GT); J.to_csv(os.path.join(HERE, "包三_按行情_判.csv"), index=False)
Y = U[U.来源 == "真单"].groupby(["L", "版本", "年"]).pct.mean().round(3).unstack(); Y.to_csv(os.path.join(HERE, "包三_逐年每笔pct.csv"))
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
print(T[(T.来源 == "真单") & T.版本.str.contains("不在1.5R") & ~T.版本.str.contains("坏位置")][["L", "版本", "段", "笔数", "胜率pct", "每笔pct", "利润因子", "最深回撤pct", "剔最赚5pct后每笔pct", "平均成交笔"]].to_string())
print(D.to_string()); print(KT.to_string()); print(J.to_string())

