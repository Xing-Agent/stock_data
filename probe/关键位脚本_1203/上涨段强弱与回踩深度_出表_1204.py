# -*- coding: utf-8 -*-
"""《962》出表：读 out_962/每个回踩过程.parquet，出四张表。用法：python3 上涨段强弱与回踩深度_出表_1204.py"""
import os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_962")
df = pd.read_parquet(os.path.join(OUT, "每个回踩过程.parquet"))
尺 = {"尺1_途中最大回撤占比": ("上涨途中最大一次回撤 ÷ 当时涨幅", False), "尺2_涨幅几倍ATR": ("涨幅是几倍 ATR", True), "尺3_20日线上方占比": ("收盘在 20 日线上方的天数占比", True)}
边 = [0, 0.382, 0.5, 0.618, 0.786, 1.0]
def 分布(x):
    d = x.回踩最深.to_numpy(); r = x.结果.to_numpy(); n = len(d)
    if n == 0: return {}
    o = dict(过程数=n, 回踩中位=round(float(np.median(np.minimum(d, 9))), 3))
    o["没到0.382"] = round(float((d < 0.382).mean() * 100), 1)
    for a, b in ((0.382, 0.5), (0.5, 0.618), (0.618, 0.786), (0.786, 1.0)): o[f"{a}~{b}"] = round(float(((d >= a) & (d < b) & (r == 1)).mean() * 100), 1)
    o["跌破起点"] = round(float((r == -1).mean() * 100), 1)
    o["到过0.382"] = round(float((d >= 0.382).mean() * 100), 1); o["到过0.5"] = round(float((d >= 0.5).mean() * 100), 1); o["到过0.618"] = round(float((d >= 0.618).mean() * 100), 1)
    o["0.618~0.786之后创新高"] = round(float(((d >= 0.618) & (d < 0.786) & (r == 1)).mean() * 100), 1)
    return o

res = df[df.结果 != 0].copy(); res["深c"] = np.minimum(res.回踩最深, 1.2)
表1 = [dict(段=s, **分布(res[res.段 == s])) for s in ("2005-2014", "2015-2021")]
# 2. 三把尺子：先用 2005–2014 的三分位当分界，再网格找最能分开的两个分界（2005–2014 找，2015–2021 照用）
def eta(x, v, a, b):
    g = np.where(v <= a, 0, np.where(v <= b, 1, 2)); m = x.mean(); ss = ((x - m) ** 2).sum()
    if min((g == k).sum() for k in range(3)) < 0.15 * len(x): return -1
    return sum(((x[g == k].mean() - m) ** 2) * (g == k).sum() for k in range(3)) / ss
表2 = []; 最佳 = {}
s1 = res[res.段 == "2005-2014"]; s2 = res[res.段 == "2015-2021"]
for k, (名, 大强) in 尺.items():
    v1 = s1[k].to_numpy(); x1 = s1.深c.to_numpy(); ok = np.isfinite(v1); v1, x1 = v1[ok], x1[ok]
    q = np.quantile(v1, np.arange(0.05, 0.96, 0.05)); best = (-1, None, None)
    for i, a in enumerate(q):
        for b in q[i + 1:]:
            e = eta(x1, v1, a, b)
            if e > best[0]: best = (e, a, b)
    最佳[k] = best
    for 方, (a, b) in (("三分位", tuple(np.quantile(v1, [1 / 3, 2 / 3]))), ("最能分开", best[1:]), ("最能分开×0.8", (best[1] * 0.8, best[2] * 0.8)), ("最能分开×1.2", (best[1] * 1.2, best[2] * 1.2))):
        for s, x in (("2005-2014", s1), ("2015-2021", s2)):
            v = x[k].to_numpy(); xs = x.深c.to_numpy(); okk = np.isfinite(v)
            rho = pd.Series(v[okk]).corr(pd.Series(xs[okk]), method="spearman")
            e = eta(xs[okk], v[okk], a, b)
            for nm, m in (("低", v <= a), ("中", (v > a) & (v <= b)), ("高", v > b)):
                强弱 = {"低": "弱", "高": "强", "中": "中"}[nm] if 大强 else {"低": "强", "高": "弱", "中": "中"}[nm]
                表2.append(dict(尺子=名, 分界方法=方, 分界=f"{a:.3g} / {b:.3g}", 段=s, 档=f"{nm}（{强弱}）", 能分开几成=round(e * 100, 1), 秩相关=round(rho, 3), **分布(x[m])))
# 3. 卡里三样
表3 = []
res["卡_分"] = res.卡_用时 + res.卡_缩量 + res.卡_守20
for s in ("2005-2014", "2015-2021"):
    x = res[res.段 == s]
    for g in (3, 2, 1, 0): 表3.append(dict(段=s, 分组=f"三样过{g}样", **分布(x[x.卡_分 == g])))
    for it in ("卡_用时", "卡_缩量", "卡_守20"):
        for v in (1, 0): 表3.append(dict(段=s, 分组=f"{it[2:]}={'过' if v else '没过'}", **分布(x[x[it] == v])))
# 4. 等回踩模拟：各种「从哪一档起等」的规矩
def 模拟(x, 选):
    st = np.full(len(x), np.nan); R = np.full(len(x), np.nan); TR = np.full(len(x), np.nan)
    for g, f in enumerate(("0.382", "0.5", "0.618")):
        m = 选 == g; st[m] = x[f"{f}_状态"].to_numpy()[m]; R[m] = x[f"{f}_R"].to_numpy()[m]; TR[m] = x[f"{f}_到目标几R"].to_numpy()[m]
    keep = st != 6; st, R, TR = st[keep], R[keep], TR[keep]; n = len(st); 成 = np.isin(st, (1, -1, 2)); nf = 成.sum()
    return dict(挂单数=n, 成交率pct=round(nf / n * 100, 1), 撤单_破底线pct=round(float((st == 3).mean() * 100), 1), 错过_先创新高pct=round(float((st == 4).mean() * 100), 1),
                过期pct=round(float((st == 5).mean() * 100), 1), 成交后止损pct=round(float((st[成] == -1).mean() * 100), 1), 成交后到第一目标pct=round(float((st[成] == 1).mean() * 100), 1),
                成交后到时pct=round(float((st[成] == 2).mean() * 100), 1), 成交的每笔R=round(float(np.nanmean(R[成])), 3), 每张挂单R=round(float(np.nansum(R[成]) / n), 3),
                到目标是几R中位=round(float(np.nanmedian(TR[成])), 2), 起等档分布=json.dumps({k: int((选 == g).sum()) for g, k in enumerate(("0.382", "0.5", "0.618"))}))
表4 = []
all_ = df.copy(); all_["卡_分"] = all_.卡_用时 + all_.卡_缩量 + all_.卡_守20
for s in ("2005-2014", "2015-2021"):
    x = all_[all_.段 == s]
    for nm, g in (("全部从0.382等", 0), ("全部从0.5等", 1), ("全部从0.618等", 2)): 表4.append(dict(段=s, 规矩=nm, **模拟(x, np.full(len(x), g))))
    卡 = np.where(x.卡_分 == 3, 0, np.where(x.卡_分 == 2, 1, 2)); 表4.append(dict(段=s, 规矩="现在的规矩（卡里三样：全过0.382、过两样0.5、其余0.618）", **模拟(x, 卡)))
    for k, (名, 大强) in 尺.items():
        e, a, b = 最佳[k]
        for 名2, (aa, bb) in (("最能分开", (a, b)), ("×0.8", (a * 0.8, b * 0.8)), ("×1.2", (a * 1.2, b * 1.2))):
            v = x[k].to_numpy()
            强 = v > bb if 大强 else v <= aa; 弱 = v <= aa if 大强 else v > bb
            选 = np.where(强, 0, np.where(弱, 2, 1)); 选[~np.isfinite(v)] = 2
            表4.append(dict(段=s, 规矩=f"按上涨段强弱：{名}（{名2}：{aa:.3g} / {bb:.3g}）", **模拟(x, 选)))
with pd.ExcelWriter(os.path.join(OUT, "表.xlsx")) as w:
    for nm, t in (("1回踩深度", 表1), ("2三把尺子", 表2), ("3卡里三样", 表3), ("4等回踩模拟", 表4)): pd.DataFrame(t).to_excel(w, sheet_name=nm, index=False)
for nm, t in (("1回踩深度", 表1), ("2三把尺子", 表2), ("3卡里三样", 表3), ("4等回踩模拟", 表4)):
    pd.DataFrame(t).to_csv(os.path.join(OUT, f"{nm}.csv"), index=False, encoding="utf-8-sig")
print({k: (round(v[0] * 100, 1), round(v[1], 3), round(v[2], 3)) for k, v in 最佳.items()})
