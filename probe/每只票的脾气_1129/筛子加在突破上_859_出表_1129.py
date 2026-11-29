# -*- coding: utf-8 -*-
"""《859》出表：八种组合 × 三段 + 相邻三档；随机进场 1,000 次（甲：不过筛子；乙：过同样的筛子）。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out_859"); pd.set_option("display.width", 280); pd.set_option("display.max_rows", 300)
X = pd.read_parquet(os.path.join(D, "逐次.parquet")); RD = np.load(os.path.join(D, "随机日_R.npy")); rng = np.random.default_rng(8591); NREP = 1000


def 筛(x, 强=None, 窄=None, 放=None):
    m = np.ones(len(x), bool)
    if 强 is not None: m &= (x.强排名 <= 强).to_numpy()
    if 窄 is not None: m &= (x.收窄 < 窄).to_numpy()
    if 放 is not None: m &= ((x.箱内量 < 0.8) & (x.突破量 > 放)).to_numpy()
    return m


组合 = {"原样": {}, "强": dict(强=0.2), "收窄": dict(窄=0.7), "量": dict(放=1.5), "强+收窄": dict(强=0.2, 窄=0.7), "强+量": dict(强=0.2, 放=1.5), "收窄+量": dict(窄=0.7, 放=1.5),
      "三道一起": dict(强=0.2, 窄=0.7, 放=1.5), "强 前10%": dict(强=0.1), "强 前30%": dict(强=0.3), "收窄 <0.60": dict(窄=0.6), "收窄 <0.80": dict(窄=0.8), "量 放量>1.3": dict(放=1.3), "量 放量>2.0": dict(放=2.0)}


def 随机(base_ix, pool_ix, N):
    """pool_ix 里抽 N 个突破、每个随机挑一天；返回 1000 次的每笔 R 平均。"""
    if N == 0 or len(pool_ix) == 0: return np.full(NREP, np.nan)
    res = np.empty(NREP)
    for q in range(NREP):
        ev = rng.choice(pool_ix, N, replace=len(pool_ix) < N); d = rng.integers(0, 20, N); r = RD[ev, d]; res[q] = np.nanmean(r)
    return res


rows = []
for 段 in ("2005-2014", "2015-2021", "ETF"):
    seg = np.where((X.段 == 段).to_numpy())[0]; xs = X.iloc[seg]
    for nm, kw in 组合.items():
        m = 筛(xs, **kw); g = xs[m]; ix = seg[m]
        for 进法 in ("等回踩", "突破就追"):
            r = g[进法 + "_R"].dropna().to_numpy(); b = g[进法 + "_扣标普"].dropna().to_numpy(); s = np.sort(r); n = len(r)
            rec = dict(段=段, 筛子=nm, 进法=进法, 突破次数=len(g), 成交pct=round(n / len(g) * 100, 1) if len(g) else np.nan, 笔数=n,
                       每笔R=round(r.mean(), 3) if n else np.nan, 中位R=round(np.median(r), 3) if n else np.nan, 赚钱笔pct=round((r > 0).mean() * 100, 1) if n else np.nan,
                       去掉最好1pct每笔R=round(s[: max(1, int(n * 0.99))].mean(), 3) if n else np.nan, 扣标普每笔R=round(b.mean(), 3) if len(b) else np.nan, 总R=round(r.sum(), 1) if n else np.nan,
                       样本="样本不够" if n < 30 else "")
            if n and nm in list(组合)[:8]:
                甲 = 随机(seg, seg, n); 乙 = 随机(seg, ix, n); mu = r.mean()
                rec.update(随机甲_不过筛_中位=round(np.nanmedian(甲), 3), 随机甲_95pct=round(np.nanpercentile(甲, 95), 3), 排在随机甲第几分位=round((甲 < mu).mean() * 100, 1),
                           随机乙_过同样筛_中位=round(np.nanmedian(乙), 3), 随机乙_95pct=round(np.nanpercentile(乙, 95), 3), 排在随机乙第几分位=round((乙 < mu).mean() * 100, 1))
                p = rec["排在随机乙第几分位"]; rec["判定"] = "过（95 分位以上）" if p >= 95 else ("有苗头（75 分位以上）" if p >= 75 else "")
            rows.append(rec)
A = pd.DataFrame(rows); A.to_csv(os.path.join(D, "表_组合.csv"), index=False)
ov = X.assign(量过=(X.箱内量 < 0.8) & (X.突破量 > 1.5))
O = pd.DataFrame([dict(说明="突破当天量 > 前 20 天均量 1.5 倍的占比（全部突破都已满足原定义「> 前 50 天均量 1.4 倍」）", 值=round((X.突破量 > 1.5).mean() * 100, 1)),
                  dict(说明="箱内缩量 < 0.8 的占比", 值=round((X.箱内量 < 0.8).mean() * 100, 1)), dict(说明="第三道整道（缩量且放量 > 1.5）过的占比", 值=round(ov.量过.mean() * 100, 1)),
                  dict(说明="收窄 < 0.70 的占比", 值=round((X.收窄 < 0.7).mean() * 100, 1)), dict(说明="强 前 20% 的占比", 值=round((X.强排名 <= 0.2).mean() * 100, 1))])
O.to_csv(os.path.join(D, "表_重叠.csv"), index=False)
print(O.to_string(index=False)); print(A.to_string(index=False))
