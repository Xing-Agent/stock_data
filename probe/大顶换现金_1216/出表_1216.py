# -*- coding: utf-8 -*-
import pandas as pd, numpy as np
d = pd.read_csv("out/全部组合_1216.csv"); rnd = pd.read_csv("out/和随机比_1216.csv")
f = lambda x: "—" if pd.isna(x) else ("%.1f" % x)
def pick(asset, mode, b1, pn, cut=25, ext=10, nd=3, brd=10):
    q = d[(d.资产 == asset) & (d.做法 == mode) & (d.时间段 == pn) & (d.减几成 == cut) & (d.跌破连续几天 == nd)]
    if mode == "两批": q = q[(q.高出200日线 == ext) & (q.宽度回落 == brd) & (q.第一批的钱 == b1)]
    assert len(q) == 1, (asset, mode, b1, pn, len(q)); return q.iloc[0]
NAMES = [("两批", "等跌破", "两批·第一批等跌破"), ("两批", "创新高", "两批·第一批创新高就买回"), ("只看跌破", "-", "只看跌破、一次减完")]
L = []
L.append("| 持仓 | 时间段 | 做法 | 年化 | 最深亏损 | 最长水下（交易日） | 最差一年 | 减 / 买回次数 | 平均放现金 | 少赚（年化，点） | 少亏（最深亏损，点） | 少熬（水下天数） | 年化高过随机几成 | 最深亏损浅过随机几成 |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for asset in ["SPY", "QQQ", "60/40"]:
    for pn in ["2000–2010", "2011–2021"]:
        r0 = pick(asset, "两批", "等跌破", pn)
        L.append("| %s | %s | 原样拿着 | %s%% | %s%% | %d | %s%% | — | 0 | — | — | — | — | — |" % (asset, pn, f(r0.拿着不动_年化), f(r0.拿着不动_最深亏损), r0.拿着不动_最长水下, f(r0.拿着不动_最差一年)))
        for mode, b1, nm in NAMES:
            r = pick(asset, mode, b1, pn); z = rnd[(rnd.资产 == asset) & (rnd.时间段 == pn) & (rnd.做法 == nm)].iloc[0]
            L.append("| %s | %s | %s | %s%% | %s%% | %d | %s%% | %d / %d | %s%% | %s | %s | %d | %d%% | %d%% |" % (asset, pn, nm, f(r.年化), f(r.最深亏损), r.最长水下天数, f(r.最差一年), r.减仓次数, r.买回次数, f(r.平均现金占比),
                     f(r.拿着不动_年化 - r.年化), f(r.最深亏损 - r.拿着不动_最深亏损), r.拿着不动_最长水下 - r.最长水下天数, round(z.年化比随机高的比例), round(z.最深亏损比随机浅的比例)))
open("out/表1_默认档.md", "w").write("\n".join(L) + "\n")
# 表 2：相邻档（SPY，一次只动一个数）
L = ["| 做法 | 动的那个数 | 档 | 2000–2010 年化 | 2000–2010 最深亏损 | 2011–2021 年化 | 2011–2021 最深亏损 | 两段减仓次数 |", "|---|---|---|---|---|---|---|---|"]
for mode, b1, nm in [NAMES[0], NAMES[2]]:
    vars_ = [("减几成", "cut", [20, 25, 30]), ("跌破连续几天", "nd", [1, 3, 5])] + ([("高出 200 日线几成", "ext", [8, 10, 12]), ("宽度从高点回落几点", "brd", [5, 10, 15])] if mode == "两批" else [])
    for lab, k, vals in vars_:
        for v in vals:
            kw = {k: v}; a = pick("SPY", mode, b1, "2000–2010", **kw); b = pick("SPY", mode, b1, "2011–2021", **kw)
            L.append("| %s | %s | %s%s | %s%% | %s%% | %s%% | %s%% | %d |" % (nm, lab, v, "（默认）" if v in (25, 3, 10) else "", f(a.年化), f(a.最深亏损), f(b.年化), f(b.最深亏损), a.减仓次数 + b.减仓次数))
open("out/表2_相邻档_SPY.md", "w").write("\n".join(L) + "\n")
# 表 3：保险费和躲过的跌（SPY 1993–2021 默认档），按「减的日期」归成一次
for nm in ["两批·第一批等跌破", "两批·第一批创新高就买回", "只看跌破、一次减完"]:
    c = pd.read_csv(f"out/案例逐笔_SPY_{nm}.csv")
    g = c.groupby("减的日期").agg(买回日期=("买回日期", lambda x: " / ".join(sorted(set(map(str, x))))), 比例=("比例", "sum"), 对账户=("对账户", "sum"),
                                  资产涨跌=("资产涨跌", lambda x: "、".join("%+.1f%%" % v for v in x if pd.notna(v))))
    g = g.reset_index()
    g["结果"] = np.where(g.对账户 > 0, "交了保险费", "躲过了跌")
    import 回测_1216 as B
    endpx = B.资产("SPY")[-1]
    for ix in g.index:
        if "到期末" in g.at[ix, "买回日期"]:
            t = int(np.searchsorted(B.DATES, pd.Timestamp(g.at[ix, "减的日期"]))); ch = endpx / B.资产("SPY")[t] - 1
            g.at[ix, "资产涨跌"] = "到 2021-12-31 %+.1f%%" % (ch * 100); g.at[ix, "对账户"] = g.at[ix, "比例"] * ch
            g.at[ix, "结果"] = "到 2021 年底还在现金里（算作保险费）"
    open_rows = g[g.结果.str.startswith("到 2021")]
    L = ["| 减的日期 | 减了几成 | 买回日期 | 买回时 SPY 比减时涨跌 | 对整个账户（点） | 结果 |", "|---|---|---|---|---|---|"]
    for r in g.itertuples():
        L.append("| %s | %.1f%% | %s | %s | %+.2f | %s |" % (r.减的日期, r.比例, r.买回日期, r.资产涨跌, r.对账户, r.结果))
    prem = g[g.对账户 > 0]; avo = g[g.对账户 <= 0]
    L.append("\n交保险费 %d 次，合计 %.1f 点（中位每次 %.2f 点）；躲过跌 %d 次，合计 %.1f 点。点数是直接相加，没算复利。" % (len(prem), prem.对账户.sum(), prem.对账户.median(), len(avo), -avo.对账户.sum()))
    open(f"out/表3_逐次_SPY_{nm}.md", "w").write("\n".join(L) + "\n")
    print(nm, L[-1])
print(open("out/表1_默认档.md").read()); print(open("out/表2_相邻档_SPY.md").read())
