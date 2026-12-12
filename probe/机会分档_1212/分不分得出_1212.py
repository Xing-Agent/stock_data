# -*- coding: utf-8 -*-
"""《1129》第 1 步：每个标签、每一档的成绩，以及「好档比差档每笔多赚的」能不能排进随机分档 500 次的前 10%（预备-组合 · 2026-12-12）

好坏方向事先定（不看结果再挑）：a 共振 = 好；b 区间越长越好；c 越强越好；d 前一段越强越好；e 量越大越好；f 碰顶越多越好（Lin 12-11 的经验）。
检验：好档每笔平均 R − 差档每笔平均 R。把这个标签在同一段的单子里随机打乱（各档笔数不变）500 次，看真实的差排第几分位。
「分得出来」= 两段方向都对（差 > 0），并且两段都排进前 10%（≥ 90 分位）。
用法：python3 分不分得出_1212.py     输出 out/分档成绩.csv、out/分档检验.csv
"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
X = pd.read_parquet(os.path.join(OUT, "标签.parquet"))
X["共振_只看票"] = X.票共振.map({True: "是", False: "否"})
X["共振_加标普"] = np.where(X.票共振.isna(), None, np.where((X.票共振 == True) & (X.标普上200 == True), "是", "否"))
X["共振_标普也向上"] = np.where(X.票共振.isna(), None, np.where((X.票共振 == True) & (X.标普上200 == True) & (X.标普200向上 == True), "是", "否"))
def cut(s, edges, names):
    return pd.cut(s, [-np.inf] + edges + [np.inf], right=False, labels=names).astype(object).where(s.notna())
标签 = {   # 名字: (列, 好档, 差档, 档的顺序)
 "a 共振（只看这只票）": ("共振_只看票", "是", "否", ["是", "否"]),
 "a 共振（加标普在200日线上）·主": ("共振_加标普", "是", "否", ["是", "否"]),
 "a 共振（标普200日线也向上）": ("共振_标普也向上", "是", "否", ["是", "否"]),
}
for nm, e in (("主", [40, 120]), ("30/90", [30, 90]), ("50/150", [50, 150])):
    X[f"b_{nm}"] = cut(X.区间天数, e, ["短", "中", "长"]); 标签[f"b 区间长度 {nm}"] = (f"b_{nm}", "长", "短", ["长", "中", "短"])
for nm, e in (("主 5/10/20", [0.05, 0.10]), ("4/8/20", [0.04, 0.08]), ("6/12/20", [0.06, 0.12])):
    X[f"c_{nm}"] = cut(X.强, e, ["最强", "中", "较弱"]); 标签[f"c 强弱 {nm}"] = (f"c_{nm}", "最强", "较弱", ["最强", "中", "较弱"])
for nm, e in (("主 4.6/7.2", [4.6, 7.2]), ("4.0/6.5", [4.0, 6.5]), ("5.2/8.0", [5.2, 8.0])):
    X[f"d_{nm}"] = cut(X.段幅ATR, e, ["弱", "中", "强"]); 标签[f"d 前一段 {nm}"] = (f"d_{nm}", "强", "弱", ["强", "中", "弱"])
for nm, e in (("主 1.5/3", [1.5, 3.0]), ("1.4/2.5", [1.4, 2.5]), ("1.7/3.5", [1.7, 3.5])):
    X[f"e_{nm}"] = cut(X.量比, e, ["小", "中", "大"]); 标签[f"e 突破量 {nm}"] = (f"e_{nm}", "大", "小", ["大", "中", "小"])
for nm, e in (("主 ≤2/3/≥4", [3, 4]), ("≤1/2/≥3", [2, 3]), ("≤3/4/≥5", [4, 5])):
    X[f"f_{nm}"] = cut(X.碰顶次数, e, ["少", "中", "多"]); 标签[f"f 碰顶 {nm}"] = (f"f_{nm}", "多", "少", ["多", "中", "少"])

def 成(R):
    R = np.asarray(R, float)
    if len(R) == 0: return dict(笔数=0)
    w = R[R > 0].sum(); lo = -R[R < 0].sum()
    return dict(笔数=len(R), 胜率=(R > 0).mean(), 每笔R=R.mean(), 中位R=np.median(R), 利润因子=w / lo if lo > 0 else np.nan)

rng = np.random.default_rng(1212); rows, tests = [], []
for nm, (col, 好, 差, 序) in 标签.items():
    for 段, g in X.groupby("段"):
        g = g[g[col].notna()]; R = g.R.to_numpy(); lab = g[col].to_numpy()
        for t in 序: rows.append(dict(标签=nm, 段=段, 档=t, **成(R[lab == t])))
        rows.append(dict(标签=nm, 段=段, 档="（这一段全部有标签的）", **成(R)))
        if (lab == 好).sum() == 0 or (lab == 差).sum() == 0: continue
        真 = R[lab == 好].mean() - R[lab == 差].mean()
        sim = np.empty(500)
        for i in range(500):
            p = rng.permutation(lab); sim[i] = R[p == 好].mean() - R[p == 差].mean()
        # 也看中位数（R 有几笔几十倍的大单，平均数容易被一两笔拉动）
        真中 = np.median(R[lab == 好]) - np.median(R[lab == 差])
        tests.append(dict(标签=nm, 段=段, 好档=好, 差档=差, 好档笔数=int((lab == 好).sum()), 差档笔数=int((lab == 差).sum()),
                          好档每笔R=R[lab == 好].mean(), 差档每笔R=R[lab == 差].mean(), 差=真, 在随机里的分位=(sim < 真).mean() * 100,
                          中位数之差=真中, 去掉最大3笔后的差=np.sort(R[lab == 好])[:-3].mean() - np.sort(R[lab == 差])[:-3].mean()))
A = pd.DataFrame(rows); B = pd.DataFrame(tests)
P = B.pivot_table(index="标签", columns="段", values=["差", "在随机里的分位"])
P["两段方向都对"] = (P[("差", "2005-2014")] > 0) & (P[("差", "2015-2021")] > 0)
P["分得出来"] = P["两段方向都对"] & (P[("在随机里的分位", "2005-2014")] >= 90) & (P[("在随机里的分位", "2015-2021")] >= 90)
A.to_csv(os.path.join(OUT, "分档成绩.csv"), index=False, encoding="utf-8-sig"); B.to_csv(os.path.join(OUT, "分档检验.csv"), index=False, encoding="utf-8-sig")
P.to_csv(os.path.join(OUT, "分档判定.csv"), encoding="utf-8-sig")
pd.set_option("display.width", 250); print(P.round(3).to_string())
print(B.round(3).to_string())
