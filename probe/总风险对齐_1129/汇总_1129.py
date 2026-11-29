# -*- coding: utf-8 -*-
"""把每种读法的 272 格，按《540》二节那张表的算法汇总（3R 对 不设），并和《540》csv 逐格比。"""
import os, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
基 = pd.read_csv(os.path.join(HERE, "../总风险和三个数_1128/out/总风险和三个数_合并.csv"))


def 表(d, cap="3R"):
    x = d[d.总风险上限 == "不设"].set_index(["策略", "段"]); y = d[d.总风险上限 == cap].set_index(["策略", "段"]).loc[x.index]
    dy = y.每年赚 - x.每年赚; dd = y.最深亏损 - x.最深亏损          # 最深亏损是负数，变大 = 变浅
    return dict(组数=len(x), 每年赚变好=int((dy > 0).sum()), 每年赚变化中位=round(dy.median(), 2), 最深变浅=int((dd > 0).sum()),
                最深变浅中位=round(dd.median(), 2), 在场中位_上限=round(y.平均在场资金pct.median(), 1), 在场中位_不设=round(x.平均在场资金pct.median(), 1))


def 逐格(d):
    m = 基.merge(d, on=["策略", "段", "总风险上限"], suffixes=("_540", "_新"))
    same = np.ones(len(m), bool); out = {}
    for c in ("每年赚", "最深亏损", "笔数", "平均在场资金pct"):
        diff = (m[c + "_540"] - m[c + "_新"]).abs(); same &= diff < 1e-9; out[c + "_差中位"] = round(diff.median(), 2)
    out["完全相同格"] = f"{int(same.sum())}/{len(m)}"
    return out


rows = [dict(读法="《540》csv", **表(基), 完全相同格="—")]
for f in sorted(glob.glob(os.path.join(HERE, "out/重写_*.csv"))):
    d = pd.read_csv(f)
    if len(d) < 272: continue
    rows.append(dict(读法=os.path.basename(f)[3:-4], **表(d), **逐格(d)))
rows.append(dict(读法="《585》报的", 组数=68, 每年赚变好=39, 每年赚变化中位=0.31, 最深变浅=59, 最深变浅中位=7.8, 在场中位_上限=43.6, 在场中位_不设=68.1))
R = pd.DataFrame(rows); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(R.to_string(index=False)); R.to_csv(os.path.join(HERE, "out/汇总_各读法.csv"), index=False)
