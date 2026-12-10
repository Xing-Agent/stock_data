# -*- coding: utf-8 -*-
"""《1124》附录表（out/补_表.md）"""
import os, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
S = pd.read_csv(os.path.join(OUT, "补_汇总.csv")); T = pd.read_csv(os.path.join(OUT, "补_大跌前后被拦.csv"))
p = lambda x: "" if pd.isna(x) else f"{x*100:.1f}%"
f2 = lambda x: "" if pd.isna(x) else f"{x:.2f}"
q = lambda x: "" if pd.isna(x) else f"{x:.0f}"
L = []
for 段 in S["段"].unique():
    s = S[S["段"] == 段]
    L.append(f"\n### {段}\n")
    L.append("| 组 | 年化 | 最深亏损 | 年化÷回撤 | 比不设上限提升 | 最差单月 | 比不设上限缩小 | 夏普 | 笔数 | 倒霉排法（第10分位）年化 / 最深 | 平均投入 | 防守触发次 / 防守天占比 | 多拦笔数 / 多拦平均R / 开了平均R | 随机500：夏普 / 年化÷回撤 / 最差单月 排第几分位 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in s.itertuples():
        rnd = "" if pd.isna(getattr(r, "夏普在随机里的分位", float("nan"))) else f"{q(r.夏普在随机里的分位)} / {q(r.年化除回撤在随机里的分位)} / {q(r.最差单月在随机里的分位)}"
        多 = "" if pd.isna(r.多拦笔数) else f"{q(r.多拦笔数)} / {f2(r.多拦_平均R)} / {f2(r.开了_平均R)}"
        L.append(f"| {r.组} | {p(r.年化)} | {p(r.最深亏损)} | {f2(r.年化除回撤)} | {p(r.Calmar提升)} | {p(r.最差单月)} | {p(r.最差单月缩小)} | {f2(r.夏普)} | {q(r.笔数)} | {p(r.年化_第10分位排法)} / {p(r.最深亏损_第10分位排法)} | {p(r.平均投入)} | {q(r.防守触发次)} / {p(r.防守天占比)} | {多} | {rnd} |")
L.append("\n### 大跌前 5 个交易日到大跌结束：被拦的单子后来怎么走\n")
L.append("| 段 | 组 | 窗 | 被拦笔数（其中亏的） | 被拦平均R | 开了笔数 | 开了平均R |"); L.append("|---|---|---|---|---|---|---|")
for r in T[T.组.isin(["总风险≤2%·拒（《1122》那组）", "≤2%·拒·推保本留0.10%", "Gemini全套", "笔数≤6（《1122》参照）"])].itertuples():
    L.append(f"| {r.段} | {r.组} | {r.窗} | {r.被拦笔数}（{r.被拦里亏的}） | {f2(r.被拦平均R)} | {r.开了笔数} | {f2(r.开了平均R)} |")
open(os.path.join(OUT, "补_表.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
