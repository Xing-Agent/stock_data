# -*- coding: utf-8 -*-
"""《599》习惯乙出表。读 out_乙/，写 out_乙/表_*.csv。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out_乙"); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
P = pd.read_parquet(os.path.join(D, "预警_带三组.parquet")); T = pd.read_parquet(os.path.join(D, "全部顶.parquet"))


def 段(cls, d): return cls + "（全段）" if cls != "个股" else ("个股 2005–2014" if d.year <= 2014 else "个股 2015–2021")


P["段"] = [段(a, b) for a, b in zip(P.类, P.预警日)]; P = P[P.预警日.dt.year >= 2005]


def st(g, W):
    n = len(g); z = g[f"{W}天结果"]; dd = g[f"{W}天最多跌"] * 100
    return dict(预警次数=n, 之后最多跌_平均pct=round(dd.mean(), 1), 之后最多跌_中位pct=round(dd.median(), 1), 跌超15pct的占比=round((dd <= -15).mean() * 100, 1),
                成了顶pct=round((z == "成了顶").mean() * 100, 1), 虚惊pct=round((z == "虚惊").mean() * 100, 1), 没走完pct=round((z == "没走完").mean() * 100, 1), 样本="样本不够" if n < 30 else "")


rows = []
for W in (40, 60, 90):
    for 最少 in (2, 3, 5):
        E = P[P.自己之前顶数 >= 最少]
        for sg, g in E.groupby("段"):
            rows.append(dict(窗口天=W, 之前至少几个顶=最少, 段=sg, 组="底子：所有预警（不挑形态）", **st(g, W)))
            rows.append(dict(窗口天=W, 之前至少几个顶=最少, 段=sg, 组="照它自己最常见的形态", **st(g[g.自己最常见 == g.形态], W)))
            rows.append(dict(窗口天=W, 之前至少几个顶=最少, 段=sg, 组="照合在一起最常见的形态", **st(g[g.合在一起最常见 == g.形态], W)))
            if 最少 == 3:                                              # 换票 200 次：每次抽样里，这次预警被选中的概率 = 抽中同一形态的比例
                rng = np.random.default_rng(7); p = g.换票_中的次数_共200.to_numpy() / 200; per = []
                for q in range(200):
                    m = rng.random(len(g)) < p; x = g[m]
                    if len(x): per.append((len(x), (x[f"{W}天结果"] == "成了顶").mean() * 100, (x[f"{W}天结果"] == "虚惊").mean() * 100, x[f"{W}天最多跌"].mean() * 100))
                R = np.array(per)
                rows.append(dict(窗口天=W, 之前至少几个顶=最少, 段=sg, 组="换别的票的（200 次：中位 [5%~95%]）", 预警次数=int(np.median(R[:, 0])),
                                 之后最多跌_平均pct=f"{np.median(R[:, 3]):.1f} [{np.percentile(R[:, 3], 5):.1f}~{np.percentile(R[:, 3], 95):.1f}]",
                                 成了顶pct=f"{np.median(R[:, 1]):.1f} [{np.percentile(R[:, 1], 5):.1f}~{np.percentile(R[:, 1], 95):.1f}]",
                                 虚惊pct=f"{np.median(R[:, 2]):.1f} [{np.percentile(R[:, 2], 5):.1f}~{np.percentile(R[:, 2], 95):.1f}]"))
A = pd.DataFrame(rows); A.to_csv(os.path.join(D, "表_一_三组对照.csv"), index=False)

# 同一种形态：在「这是它自己最常见形态」的票上 vs 不是
rows = []
E = P[P.自己之前顶数 >= 3]
for (sg, f), g in E.groupby(["段", "形态"]):
    for nm, x in (("是它自己最常见的", g[g.自己最常见 == f]), ("不是它自己最常见的", g[g.自己最常见 != f])):
        rows.append(dict(段=sg, 形态=f, 这只票=nm, **st(x, 60)))
B = pd.DataFrame(rows); B.to_csv(os.path.join(D, "表_二_同一形态_是不是自己最常见.csv"), index=False)

# 历史上的顶都是什么形态；各票最常见的是什么
T["段"] = [段(a, b) for a, b in zip(T.类, T.顶日)]
C = T.groupby(["段", "形态"]).size().unstack(fill_value=0); C["合计"] = C.sum(axis=1); C.to_csv(os.path.join(D, "表_零_历史上的顶.csv"))
md = T.groupby("票").apply(lambda g: g.形态.value_counts().idxmax() if len(g) >= 3 else None, include_groups=False).dropna()
M = md.value_counts().rename("最常见是这种的票数").to_frame(); M.to_csv(os.path.join(D, "表_零b_各票最常见.csv"))

# 前后两半：最常见的形态会不会变
rows = []
for s, g in T.groupby("票"):
    g = g.sort_values("顶日")
    if len(g) < 6: continue
    mid = g.顶日.min() + (g.顶日.max() - g.顶日.min()) / 2; a = g[g.顶日 <= mid]; b = g[g.顶日 > mid]
    if len(a) >= 3 and len(b) >= 3: rows.append(dict(票=s, 前半最常见=a.形态.value_counts().idxmax(), 后半最常见=b.形态.value_counts().idxmax(), 前半个数=len(a), 后半个数=len(b),
                                                    **{f"前半_{k}": (a.形态 == k).mean() for k in ("一个尖顶", "两个顶", "三个顶", "头肩", "没有形态")},
                                                    **{f"后半_{k}": (b.形态 == k).mean() for k in ("一个尖顶", "两个顶", "三个顶", "头肩", "没有形态")}))
H = pd.DataFrame(rows); H.to_csv(os.path.join(D, "表_三_前后两半_每只票.csv"), index=False)
rng = np.random.default_rng(3); same = (H.前半最常见 == H.后半最常见).mean()
shuf = [(H.前半最常见.to_numpy() == rng.permutation(H.后半最常见.to_numpy())).mean() for _ in range(1000)]
rows = [dict(看什么="前后两半最常见的形态一样", 票数=len(H), 实际pct=round(same * 100, 1), 随便配对pct_中位=round(np.median(shuf) * 100, 1), 随便配对pct_95=round(np.percentile(shuf, 95) * 100, 1))]
for k in ("一个尖顶", "两个顶", "三个顶", "头肩", "没有形态"):
    x, y = H[f"前半_{k}"], H[f"后半_{k}"]; sh = [np.corrcoef(x, rng.permutation(y.to_numpy()))[0, 1] for _ in range(1000)]
    rows.append(dict(看什么=f"「{k}」占比，前后两半的相关系数", 票数=len(H), 实际pct=round(x.corr(y), 3), 随便配对pct_中位=round(np.median(sh), 3), 随便配对pct_95=round(np.percentile(np.abs(sh), 95), 3)))
Hs = pd.DataFrame(rows); Hs.to_csv(os.path.join(D, "表_三b_前后两半_汇总.csv"), index=False)
for nm, t in (("零 历史上的顶", C), ("零b 各票最常见", M), ("一 三组对照（60 天、≥3 个顶）", A[(A.窗口天 == 60) & (A.之前至少几个顶 == 3)]), ("二 同一形态", B), ("三b 前后两半", Hs)):
    print(f"\n=== {nm}"); print(t.to_string())
