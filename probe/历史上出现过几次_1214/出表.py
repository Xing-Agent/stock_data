import os, sys, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
段名 = {"一": "2005–2014", "二": "2015–2021"}; 行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}
A = pd.read_parquet(os.path.join(HERE, "计划回放_单笔.parquet")); B = pd.read_parquet(os.path.join(HERE, "逆势单回放_单笔.parquet"))
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); RG = G.周线30(z["C"], z["idx"]); idx = pd.to_datetime(z["idx"])
    for X in (A, B):
        m = X.段 == 段; X.loc[m, "行情"] = [行名[int(v)] for v in RG[X.t[m].values, X.j[m].values]]; X.loc[m, "年"] = idx[X.t[m].values].year

def 数(g):
    n = len(g); c = g[g.碰到 == 1]; a = len(c)
    tg = int((c.结果 == 1).sum()); sl = int(c.结果.isin([-1, 9]).sum()); no = int((c.结果 == 0).sum()); both = int((c.结果 == 9).sum())
    return dict(出现次数=n, 碰到等待区=a, 碰到pct=round(a / n * 100, 1) if n else None, 没碰到_计划失效=int(g.没碰到为什么.isin(["计划不再有效", "不再判下跌或没有支撑 / 压力"]).sum()), 没碰到_换了一段=int((g.没碰到为什么 == "换了一段").sum()), 没碰到_挂60天=int((g.没碰到为什么 == "挂了 60 天没碰到").sum()),
                先到第一目标=tg, 先到止损=sl, 其中同一天两头都碰算止损=both, 六十天都没到=no,
                先到目标pct=round(tg / a * 100, 1) if a else None, 先到止损pct=round(sl / a * 100, 1) if a else None,
                分出胜负里先到目标pct=round(tg / (tg + sl) * 100, 1) if tg + sl else None,
                随机同距离先到目标pct=round(c.随机到目标.mean() * 100, 1) if a else None, 随机同距离先到止损pct=round(c.随机到止损.mean() * 100, 1) if a else None,
                抛硬币期望先到目标pct=round((c.止损距 / (c.止损距 + c.目标距)).mean() * 100, 1) if a else None,
                止损距中位pct=round(c.止损距.median() * 100, 2) if a else None, 目标距中位pct=round(c.目标距.median() * 100, 2) if a else None)

rows = []
for 段 in ("一", "二", "合"):
    g0 = A if 段 == "合" else A[A.段 == 段]
    for 方向 in ("long", "short"):
        for 强弱 in ("强", "中", "弱", "合计"):
            for 行 in ("合计", "涨", "跌", "横盘"):
                g = g0[g0.方向 == 方向]
                if 强弱 != "合计": g = g[g.强弱 == 强弱]
                if 行 != "合计": g = g[g.行情 == 行]
                rows.append(dict(段={"一": "2005–2014", "二": "2015–2021", "合": "2005–2021"}[段], 方向="做多（等回踩）" if 方向 == "long" else "做空（等反抽）", 强弱=强弱, 行情=行, **数(g)))
TA = pd.DataFrame(rows); TA.to_csv(os.path.join(HERE, "表_计划回放.csv"), index=False)
rows = []
for 段 in ("一", "二", "合"):
    g0 = B if 段 == "合" else B[B.段 == 段]
    for 档 in ("合计", "到目标够 1.3 倍风险", "不到 1.3 倍（卡里说不值得抢）"):
        for 行 in ("合计", "涨", "跌", "横盘"):
            g = g0
            if 档 != "合计": g = g[g.倍数够1点3 == 档.startswith("到")]
            if 行 != "合计": g = g[g.行情 == 行]
            rows.append(dict(段={"一": "2005–2014", "二": "2015–2021", "合": "2005–2021"}[段], 档=档, 行情=行, **数(g)))
TB = pd.DataFrame(rows); TB.to_csv(os.path.join(HERE, "表_逆势单回放.csv"), index=False)
# 逐年（合计、两个方向）
Y = A.groupby(["方向", "年"]).apply(lambda g: pd.Series(数(g))).reset_index(); Y.to_csv(os.path.join(HERE, "表_计划回放_逐年.csv"), index=False)
YB = B.groupby(["年"]).apply(lambda g: pd.Series(数(g))).reset_index(); YB.to_csv(os.path.join(HERE, "表_逆势单回放_逐年.csv"), index=False)
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
cols = ["段", "方向", "强弱", "行情", "出现次数", "碰到等待区", "碰到pct", "没碰到_计划失效", "没碰到_换了一段", "没碰到_挂60天", "先到第一目标", "先到止损", "六十天都没到", "其中同一天两头都碰算止损", "先到目标pct", "分出胜负里先到目标pct", "随机同距离先到目标pct", "抛硬币期望先到目标pct", "止损距中位pct", "目标距中位pct"]
print(TA[cols].to_string()); print(TB.to_string()); print(Y.to_string()); print(YB.to_string())
