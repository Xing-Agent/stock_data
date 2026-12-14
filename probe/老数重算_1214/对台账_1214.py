# -*- coding: utf-8 -*-
"""《老数重算》第 1 步：拿引擎当时存下的流水和每天净值，用我自己的写法重算策略库那张「新口径成绩」表的每一格，和库里写着的数逐项比。
（这一步只查「从流水到表」这一段算得对不对；流水本身对不对是第 2、3 步的事。）跑批-1 · 2026-12-14。"""
import os, re, pandas as pd, numpy as np
R = "/home/claude/stock_data/"; A = R + "probe/成绩单_1122/out_手册/"; B = R + "probe/成绩单_1122/out_手册_修/"
版本 = {"技-8": ["技-8", "技-8-行业-时间止损20日"], "技-5": ["技-5-XING", "技-5-原著", "技-5-原著-中值", "技-5-原著-宽松端", "技-5-行业"]}
rows = []
for 条, names in 版本.items():
    for nm in names:
        for seg, 段 in (("一", "2015-2021"), ("二", "2005-2014")):
            d = B if (seg == "二" and os.path.exists(B + f"流水_二_{nm}.csv")) else A
            t = pd.read_csv(d + f"流水_{seg}_{nm}.csv", parse_dates=["entry_date", "exit_date"]); e = pd.read_parquet(d + f"日线_{seg}_{nm}.parquet")["eq"]
            if seg == "一":
                hold = int(((t.entry_date <= "2021-12-31") & (t.exit_date > "2021-12-31")).sum()); t = t[t.exit_date <= "2021-12-31"]; e = e[:"2021-12-31"]
            else:
                hold = 0
            e = e.dropna(); yrs = (e.index[-1] - e.index[0]).days / 365.25
            win = (t.r_multiple_net > 0).mean() * 100; pf = t.net_pnl[t.net_pnl > 0].sum() / -t.net_pnl[t.net_pnl < 0].sum()
            cagr = ((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100; dd = (e / e.cummax() - 1).min() * 100
            y08 = (e[:"2008-12-31"].iloc[-1] / e[:"2007-12-31"].iloc[-1] - 1) * 100 if seg == "二" else np.nan
            rows.append(dict(条目=条, 版本=nm, 段=段, 用的流水=("修坏点" if d == B else "原"), 笔数=len(t), 还拿着=hold, 胜率=round(win, 1), 利润因子=round(pf, 2), 每年赚=round(cagr, 1), 最深亏=round(dd, 1), 年2008=round(y08, 1) if seg == "二" else None,
                             每笔R=round(t.r_multiple_net.mean(), 2), 平均拿几天=round(t.holding_days.mean(), 1)))
T = pd.DataFrame(rows)
# 库里写着的（条目文件里那张表）
def 库(条):
    s = open(R + f"skills_v2/xing-strategy-catalog/references/entries/{条}.md", encoding="utf-8").read()
    i = s.index("| | 2015–2021（7 年）"); blk = s[i:s.index("**时间段", i)]
    out = {}
    for line in blk.splitlines()[2:]:
        c = [x.strip() for x in line.strip("|").split("|")]
        if len(c) == 3: out[c[0]] = (c[1], c[2])
    return out
def 区间(v, f="{:.1f}", suf=""):
    lo, hi = v.min(), v.max(); return (f.format(lo) + suf) if lo == hi else f"{f.format(lo)} ~ {f.format(hi)}{suf}"
cmp = []
for 条 in 版本:
    k = 库(条)
    for 项, col, f, suf in (("每年赚（复合年化）", "每年赚", "{:.1f}", "%"), ("从最高点往下亏掉的那一段", "最深亏", "{:.1f}", "%"), ("2008 那一年", "年2008", "{:.1f}", "%"),
                             ("赚钱的笔数占比", "胜率", "{:.1f}", "%"), ("利润因子", "利润因子", "{:.2f}", ""), ("一共多少笔", "笔数", "{:.0f}", ""), ("2021 年底还拿着没平的", "还拿着", "{:.0f}", "")):
        for j, 段 in enumerate(("2015-2021", "2005-2014")):
            sub = T[(T.条目 == 条) & (T.段 == 段)][col].dropna()
            mine = 区间(sub, f, suf) if len(sub) else "—"; lib = k.get(项, ("?", "?"))[j]
            cmp.append(dict(条目=条, 项=项, 段=段, 库里写着=lib, 我重算=mine, 一样=(lib.replace(" ", "") == mine.replace(" ", ""))))
C = pd.DataFrame(cmp); T.to_csv("out/第1步_从流水重算每一版.csv", index=False, encoding="utf-8-sig"); C.to_csv("out/第1步_和库里逐项比.csv", index=False, encoding="utf-8-sig")
print(T.to_string()); print(C.to_string())
