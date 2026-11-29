# -*- coding: utf-8 -*-
"""《599》习惯甲出表：三组对照 + 突破就追、相邻三档、前后两半稳不稳。读 out_甲/，写 out_甲/表_*.csv。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out_甲"); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
T = pd.read_parquet(os.path.join(D, "逐次.parquet")); E = pd.read_parquet(os.path.join(D, "全部突破.parquet"))
K = pd.read_parquet(os.path.join(D, "换票_键.parquet")); FL = np.load(os.path.join(D, "换票_成交.npy")); RR = np.load(os.path.join(D, "换票_R.npy"))


def 段(row):
    if row.类 != "个股": return row.类 + "（全段）"
    return "个股 2005–2014" if row.日.year <= 2014 else "个股 2015–2021"


def st(R):
    R = np.asarray(R, float); R = R[np.isfinite(R)]
    if len(R) == 0: return dict(成交笔数=0)
    w = R[R > 0].sum(); lo = -R[R < 0].sum(); cs = np.cumsum(R)
    return dict(成交笔数=len(R), 每笔R=round(R.mean(), 3), 中位R=round(float(np.median(R)), 3), 赚钱笔pct=round((R > 0).mean() * 100, 1), 利润因子=round(w / lo, 2) if lo > 0 else np.nan,
                t=round(R.mean() / (R.std(ddof=1) / np.sqrt(len(R))), 2) if len(R) > 2 else np.nan, 最深亏损R=round(float((cs - np.maximum.accumulate(np.r_[0, cs])[1:]).min()), 1),
                样本=("样本不够" if len(R) < 30 else ""))


T["段"] = T.apply(段, axis=1); T = T.sort_values("日")
rows = []
for (最少, 缓冲) in ((3, 0.5), (5, 0.5), (8, 0.5), (5, 0.25), (5, 0.75)):
    X = T[(T.之前次数 >= 最少) & (T.缓冲 == 缓冲)]
    for sg, g in X.groupby("段"):
        for nm in ("照自己", "照合在一起", "突破就追"):
            rows.append(dict(之前至少几次=最少, 止损缓冲ATR=缓冲, 段=sg, 进法=nm, 突破次数=len(g), 成交pct=round(g[nm + "_成交"].mean() * 100, 1),
                             突破当天就进pct=round((g[nm + "_挂单"] < 0).mean() * 100, 1), **st(g[nm + "_R"])))
A = pd.DataFrame(rows); A.to_csv(os.path.join(D, "表_一_三组加追_三档.csv"), index=False)

# 换别的票：主口径（≥5 次、缓冲 0.5），每一次抽样单独算一套成绩，报 200 次的 5% / 50% / 95%
K["段"] = K.merge(T[["票", "日", "类"]].drop_duplicates(["票", "日"]), on=["票", "日"], how="left").apply(段, axis=1)
X5 = T[(T.之前次数 >= 5) & (T.缓冲 == 0.5)].set_index(["票", "日"])
rows = []
for sg in sorted(K.段.unique()):
    m = (K.段 == sg).to_numpy(); fl = FL[m]; rr = RR[m]; per = []
    for q in range(fl.shape[1]):
        r = rr[:, q]; r = r[np.isfinite(r)]
        per.append((fl[:, q].mean() * 100, r.mean() if len(r) else np.nan, (r > 0).mean() * 100 if len(r) else np.nan, len(r)))
    P = np.array(per)
    sub = X5.loc[[k for k in zip(K.票[m], K.日[m])]]
    own = sub.照自己_R.to_numpy(); allr = sub.照合在一起_R.to_numpy()
    rows.append(dict(段=sg, 突破次数=int(m.sum()), 照自己_每笔R=round(np.nanmean(own), 3), 照合在一起_每笔R=round(np.nanmean(allr), 3),
                     换票_每笔R_5pct=round(np.nanpercentile(P[:, 1], 5), 3), 换票_每笔R_中位=round(np.nanmedian(P[:, 1]), 3), 换票_每笔R_95pct=round(np.nanpercentile(P[:, 1], 95), 3),
                     照自己比换票高的次数_共200=int((np.nanmean(own) > P[:, 1]).sum()),
                     照自己_成交pct=round(np.isfinite(own).mean() * 100, 1), 换票_成交pct_中位=round(np.median(P[:, 0]), 1), 换票_赚钱笔pct_中位=round(np.nanmedian(P[:, 2]), 1),
                     照自己_赚钱笔pct=round((own[np.isfinite(own)] > 0).mean() * 100, 1)))
B = pd.DataFrame(rows); B.to_csv(os.path.join(D, "表_二_换别的票200次.csv"), index=False)

# 前后两半：每只票自己的历史（它有数据的第一天到最后一天）从中间切开
rows = []
for s, g in E.groupby("票"):
    g = g[g.done]
    if len(g) < 10: continue
    mid = g.日.min() + (g.日.max() - g.日.min()) / 2; a = g[g.日 <= mid]; b = g[g.日 > mid]
    if len(a) >= 5 and len(b) >= 5:
        rows.append(dict(票=s, 类=g.类.iloc[0], 前半次数=len(a), 后半次数=len(b), 前半回踩占比=a.踩.mean(), 后半回踩占比=b.踩.mean(),
                         前半深度中位=a.深.median(), 后半深度中位=b.深.median(), 前半用时中位=a.天.median(), 后半用时中位=b.天.median()))
H = pd.DataFrame(rows); H.to_csv(os.path.join(D, "表_三_前后两半_每只票.csv"), index=False)
rows = []
for nm, x, y in (("回踩占比", "前半回踩占比", "后半回踩占比"), ("回踩深度", "前半深度中位", "后半深度中位"), ("回踩用时", "前半用时中位", "后半用时中位")):
    h = H[[x, y]].dropna(); rng = np.random.default_rng(1)
    shuf = [np.corrcoef(h[x], rng.permutation(h[y].to_numpy()))[0, 1] for _ in range(1000)]
    q = h[x].quantile([1 / 3, 2 / 3])
    rows.append(dict(看什么=nm, 票数=len(h), 相关系数=round(h[x].corr(h[y]), 3), 排名相关=round(h[x].corr(h[y], method="spearman"), 3),
                     随便配对时相关系数_95pct=round(float(np.percentile(np.abs(shuf), 95)), 3),
                     前半最低三分之一_后半均值=round(h[y][h[x] <= q.iloc[0]].mean(), 3), 前半中间三分之一_后半均值=round(h[y][(h[x] > q.iloc[0]) & (h[x] <= q.iloc[1])].mean(), 3),
                     前半最高三分之一_后半均值=round(h[y][h[x] > q.iloc[1]].mean(), 3)))
C = pd.DataFrame(rows); C.to_csv(os.path.join(D, "表_三b_前后两半_相关.csv"), index=False)

# 全体突破的样子（不分票）
Z = E[E.done]; Z = Z.assign(段=Z.apply(段, axis=1))
G = Z.groupby("段").agg(突破次数=("踩", "size"), 回踩占比pct=("踩", lambda x: round(x.mean() * 100, 1)), 深度中位ATR=("深", lambda x: round(x.median(), 2)),
                         深度25pct=("深", lambda x: round(x.quantile(.25), 2)), 深度75pct=("深", lambda x: round(x.quantile(.75), 2)), 用时中位天=("天", "median")).reset_index()
G.to_csv(os.path.join(D, "表_零_全体突破.csv"), index=False)
for nm, t in (("零 全体突破", G), ("一 三组加追（三档）", A), ("二 换别的票", B), ("三b 前后两半", C)): print(f"\n=== {nm}"); print(t.to_string(index=False))
