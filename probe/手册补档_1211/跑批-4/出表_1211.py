# -*- coding: utf-8 -*-
"""把 技7 / 技9 结果拼成报告里的表（数字全从 out/ 读）。"""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
def 表(f):
    r = json.load(open(os.path.join(O, f), encoding="utf-8")); rows = ["| 档 | 段 | 每年赚 | 最深亏 | 最差一年 | 利润因子 | 赚钱的笔数占比 | 笔数 | 每笔平均 | 平均用了多少钱 | 随机挑票每年赚（十到九十分位） |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for t in r["表"]:
        rows.append(f"| {t['档']} | {t['段']} | {t['每年赚pct']}% | {t['最深亏pct']}% | {t['最差一年pct']}% | {t['利润因子']} | {t['赚钱占比pct']}% | {t['笔数']} | {t['每笔平均pct']}% | {t['平均用钱pct']}% | {t['随机挑票每年赚pct']}%（{t['随机十到九十分位'][0]} ~ {t['随机十到九十分位'][1]}） |")
    return "\n".join(rows), r
for f in ("技7_结果.json", "技9_结果.json"):
    s, r = 表(f); open(os.path.join(O, f.replace(".json", "_表.md")), "w", encoding="utf-8").write(s + "\n"); print(s[:300])
