#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 补档_成绩总表_1211.csv 排成《786》格式的 markdown 表（每条策略一张，版本 × 两段），存 报告表_1211.md，报告正文从这里贴。"""
import os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T = pd.read_csv(os.path.join(HERE, "补档_成绩总表_1211.csv"))
不可比随机 = lambda n: "加仓" in n           # 随机那边从第一天就按加满后的仓位拿，总仓位会超过 100%，不可比


def f(x, pct=True, sign=True):
    if pd.isna(x): return "—"
    return (f"{x:+.1f}%" if sign else f"{x:.1f}%") if pct else (f"{x:.2f}" if isinstance(x, float) and x % 1 else f"{int(x)}")


def 表(名们, 注=None, 多列=()):
    head = "| 版本 | 哪一段 | 每年赚 | 最深亏 | 最差一年 | 利润因子 | 赚钱的笔数占比 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |" + "".join(f" {c} |" for c in 多列)
    L = [head, "|" + "---|" * (10 + len(多列))]
    for n in 名们:
        for 段 in ("2005-2014", "2015-2021"):
            r = T[(T.版本 == n) & (T.段 == 段)]
            if r.empty or r.iloc[0].状态 != "ok":
                L.append(f"| {n} | {段.replace('-', '–')} | 没跑完 |" + " |" * (7 + len(多列))); continue
            r = r.iloc[0]
            rnd = "不可比*" if 不可比随机(n) else f(r.随机挑票每年赚pct)
            extra = "".join(f" {('—' if (c not in r or pd.isna(r.get(c))) else (f'{r.get(c):.1f}%' if c.endswith('pct') else (f'{r.get(c):.1f}' if c == '平均拿几天' else str(int(r.get(c))))))} |" for c in 多列)
            L.append(f"| {n} | {段.replace('-', '–')} | {f(r.每年赚pct)} | {f(r.最深亏pct)} | {f(r.最差一年pct)} | {r.利润因子:.2f} | "
                     f"{r['赚钱的笔数占比pct']:.1f}% | {int(r.笔数)} | {r['平均用了多少钱pct']:.1f}% | {rnd} |" + extra)
    return "\n".join(L)


import 变体_1211 as V
组 = {
    "技-1": ([n for n in V.V if n == "技-1" or n.startswith("技-1+")], ("加过仓的笔数", "一共加了几次")),
    "技-3·原著逐样装": (["技-3-原著", "技-3-原著+大盘1周", "技-3-原著+大盘4周", "技-3-原著+大盘8周", "技-3-原著+板块4周",
                    "技-3-原著+30周线止损0%", "技-3-原著+30周线止损2%", "技-3-原著+30周线止损4%",
                    "技-3-原著+大盘4周+30周线止损2%", "技-3-原著+大盘4周+板块4周+30周线止损2%"], ("止损被抬过的笔数", "碰止损走的笔数pct")),
    "技-3·其余版本装全套": ([x for b in ("技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-3-XING")
                        for x in (b, f"{b}+大盘4周+30周线止损2%", f"{b}+大盘4周+板块4周+30周线止损2%")], ("止损被抬过的笔数", "碰止损走的笔数pct")),
    "技-6": (["技-6-原著", "技-6-原著+新箱底止损0%", "技-6-原著+新箱底止损1%", "技-6-原著+新箱底止损2%",
              "技-6-行业", "技-6-行业+新箱底止损1%", "技-6-XING", "技-6-XING+新箱底止损1%"], ("止损被抬过的笔数", "碰止损走的笔数pct", "平均拿几天")),
    "技-6·参照（含进场那个箱子的箱底）": (["技-6-原著+箱底止损0%", "技-6-原著+箱底止损1%", "技-6-原著+箱底止损2%",
                                  "技-6-行业+箱底止损1%", "技-6-XING+箱底止损1%"], ("止损被抬过的笔数", "碰止损走的笔数pct", "平均拿几天")),
    "技-14": ([x for b in ("技-14-原著", "技-14-行业", "技-14-行业-RSI2", "技-14-XING") for x in (b, f"{b}+中轨平一半上轨清")], ("平均拿几天", "碰止损走的笔数pct")),
}
out = []
for k, (ns, cols) in 组.items():
    out.append(f"### {k}\n\n" + 表(ns, 多列=cols) + "\n")
open(os.path.join(HERE, "报告表_1211.md"), "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out))
