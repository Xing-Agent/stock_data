# -*- coding: utf-8 -*-
"""《1129》附录表（out/表.md）"""
import os, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
p = lambda x: "" if pd.isna(x) else f"{x*100:.1f}%"; f2 = lambda x: "" if pd.isna(x) else f"{x:.2f}"; q = lambda x: "" if pd.isna(x) else f"{x:.0f}"
L = ["\n## 附录一 · 第 1 步：每个标签每一档的成绩（R = 这一笔赚了几倍风险）\n"]
A = pd.read_csv(os.path.join(OUT, "分档成绩.csv")); B = pd.read_csv(os.path.join(OUT, "分档检验.csv"))
L.append("| 标签 | 段 | 档 | 笔数 | 胜率 | 每笔平均 R | 利润因子 |"); L.append("|---|---|---|---|---|---|---|")
for r in A.itertuples(): L.append(f"| {r.标签} | {r.段} | {r.档} | {q(r.笔数)} | {p(r.胜率)} | {f2(r.每笔R)} | {f2(r.利润因子)} |")
L.append("\n### 好档减差档，在随机分档 500 次里排第几分位（≥ 90 且两段方向都对才算分得出来）\n")
L.append("| 标签 | 段 | 好档 / 差档笔数 | 好档每笔 R | 差档每笔 R | 差 | 分位 | 去掉两档各自最大 3 笔后的差 |"); L.append("|---|---|---|---|---|---|---|---|")
for r in B.itertuples(): L.append(f"| {r.标签} | {r.段} | {r.好档笔数} / {r.差档笔数} | {f2(r.好档每笔R)} | {f2(r.差档每笔R)} | {f2(r.差)} | {q(r.在随机里的分位)} | {f2(r.去掉最大3笔后的差)} |")
L.append("\n## 附录二 · 第 2 步（只当示意）：按 c 分档下注\n")
M = pd.read_csv(os.path.join(OUT, "多配仓位.csv"))
L.append("| 段 | 下注法 | 每年赚 | 最深亏 | 最差一年 | 最差单月 | 夏普 | 最长连亏几笔 | 那段连亏账户掉了 | 好档最长连亏 | 2008 秋 | 2011 夏 | 2020 年 3 月 | 三档在随机打乱里：每年赚 / 年化÷回撤 分位 |"); L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in M.itertuples():
    L.append(f"| {r.段} | {r.下注法} | {p(r.年化)} | {p(r.最深亏损)} | {p(r.最差一年)} | {p(r.最差单月)} | {f2(r.夏普)} | {q(r.最长连亏几笔)} | {p(r.那段连亏账户掉了)} | {q(r.好档最长连亏几笔)} | {p(getattr(r,'_19',np.nan)) if False else p(r[19])} | {p(r[20])} | {p(r[21])} | {'' if pd.isna(r[22]) else q(r[22]) + ' / ' + q(r[23])} |")
L.append("\n## 附录三 · 4c / 4d：从强势股池子里重仓一只，账户的分布\n")
D = pd.read_csv(os.path.join(OUT, "重仓一只_分布.csv"))
L.append("| 段 | 期限 | 账户 | 样本 | 最好一成 | 中间 | 最差一成 | 平均 | 翻倍以上 | 亏两成以上 | 亏一半以上 |"); L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for r in D.itertuples(): L.append(f"| {r.段} | {r.期限} | {r.账户} | {r.样本} | {p(r.最好一成)} | {p(r.中间)} | {p(r.最差一成)} | {p(r.平均)} | {p(r.翻倍以上占)} | {p(r.亏两成以上占)} | {p(r.亏一半以上占)} |")
L.append("\n### 池子里按半年强弱再分五档，全仓那一只的分布（挑最强的那只，是不是比随便挑一只好）\n")
Q = pd.read_csv(os.path.join(OUT, "重仓一只_池内五档.csv"))
L.append("| 段 | 期限 | 池内五档 | 样本 | 最好一成 | 中间 | 最差一成 | 平均 | 翻倍以上 | 亏一半以上 |"); L.append("|---|---|---|---|---|---|---|---|---|---|")
for r in Q.itertuples(): L.append(f"| {r.段} | {r.期限} | {r.池内五档} | {r.样本} | {p(r.最好一成)} | {p(r.中间)} | {p(r.最差一成)} | {p(r.平均)} | {p(r.翻倍以上占)} | {p(r.亏一半以上占)} |")
L.append("\n### 案例：后来的大牛股在池子里的那些起点（全仓这一只 / 加 30 周线止损 / 重仓 40% 的账户 / 同期等权全池）\n")
C = pd.read_csv(os.path.join(OUT, "重仓一只_案例.csv"))
L.append("| 票 | 段 | 起点 | 期限 | 这一只 | 带 30 周线止损 | 重仓 40% 账户 | 同期等权全池 |"); L.append("|---|---|---|---|---|---|---|---|")
for r in C[C.类 == "后来的大牛股"].sort_values(["票", "期限", "起点"]).itertuples(): L.append(f"| {r.票} | {r.段} | {r.起点} | {r.期限} | {p(r.这一只)} | {p(r.这一只_带止损)} | {p(r.重仓40)} | {p(r.等权全池)} |")
L.append("\n### 同一批起点上，和这四只一起在池子里、后来腰斩的（每个起点最多列 3 只最差的）\n")
L.append("| 和谁同期 | 票 | 段 | 起点 | 期限 | 这一只 | 带 30 周线止损 | 重仓 40% 账户 |"); L.append("|---|---|---|---|---|---|---|---|")
for r in C[C.类 != "后来的大牛股"].drop_duplicates(["票", "起点", "期限"]).sort_values(["类", "起点", "期限", "这一只"]).itertuples():
    L.append(f"| {r.类.replace('同一天和 ', '').replace(' 一起在池子里、后来腰斩的', '')} | {r.票} | {r.段} | {r.起点} | {r.期限} | {p(r.这一只)} | {p(r.这一只_带止损)} | {p(r.重仓40)} |")
L.append("\n## 附录四 · 4a / 4b 替身版：半年强弱排名，拿 30 / 10 / 5 / 3 只\n")
H = pd.read_csv(os.path.join(OUT, "拿几只.csv"))
L.append("| 段 | 拿法 | 每年赚 | 最深亏 | 最差一年 | 最好一年 | 随机抽：每年赚最好一成 / 最差一成 | 随机抽：最深亏最差一成 |"); L.append("|---|---|---|---|---|---|---|---|")
for r in H.itertuples():
    rr = "" if pd.isna(r.随机_每年赚_最好一成) else f"{p(r.随机_每年赚_最好一成)} / {p(r.随机_每年赚_最差一成)}"
    L.append(f"| {r.段} | {r.拿法} | {p(r.每年赚)} | {p(r.最深亏)} | {p(r.最差一年)} | {p(r.最好一年)} | {rr} | {p(r.随机_最深亏_最差一成)} |")
open(os.path.join(OUT, "表.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
