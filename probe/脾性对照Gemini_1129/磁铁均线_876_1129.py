# -*- coding: utf-8 -*-
"""《876》第 1 条补漏：《801》问 1 第 3 个习惯的「磁铁均线」—— 回调低点落在 10 / 21 日指数线、50 日线哪一条的 [−0.3, +0.2] 倍 ATR 带里。《659》只做了 21 日线，这里补上 10 日和 50 日。
票、时间、回调低点的认法（SMA20 > SMA50、前后各 2 天最低、知道日 = 后 2 天）、比法全部照 三处对不上_876_1129.py：事件换成三条 0/1（落没落在带里），再加「磁铁是哪一条」的命中率。"""
import os, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out", "磁铁"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("三", os.path.join(HERE, "三处对不上_876_1129.py")); 三 = importlib.util.module_from_spec(sp); sp.loader.exec_module(三)
线们 = ["落在10日指数线带", "落在21日指数线带", "落在50日线带"]


def 事件(s, idx, o, h, l, c, v, mk, 财报日):
    n = len(c); idx = pd.DatetimeIndex(idx); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]
    ok = mk & np.isfinite(A) & (A > 0)
    s20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
    e10 = pd.Series(c).ewm(span=10, adjust=False, min_periods=10).mean().to_numpy(); e21 = pd.Series(c).ewm(span=21, adjust=False, min_periods=21).mean().to_numpy()
    lo5 = pd.Series(l).rolling(5, center=True).min().to_numpy(); sw = np.where(ok & (s20 > s50) & np.isfinite(lo5) & (l == lo5) & np.isfinite(e21) & np.isfinite(e10))[0]; sw = sw[sw + 3 < n]
    out = []
    for 名, ma in zip(线们, (e10, e21, s50)):
        d = (l[sw] - ma[sw]) / A[sw]; out.append(pd.DataFrame({"票": s, "知道日": idx[sw + 2], "习惯": 名, "值": ((d >= -0.3) & (d <= 0.2)).astype("float32")}))
    dv = pd.Series(c * v, index=idx).rolling(60, min_periods=20).mean(); ap = pd.Series(A / c, index=idx)
    M = pd.DataFrame({"成交额": dv.groupby(idx.to_period("M")).last(), "波动": ap.groupby(idx.to_period("M")).last(), "在池": pd.Series(mk, index=idx).groupby(idx.to_period("M")).any()})
    M["票"] = s; M = M.reset_index(); M.columns = ["月"] + list(M.columns[1:])
    return pd.concat(out, ignore_index=True), M


if __name__ == "__main__":
    三.事件 = 事件; 三.OUT = OUT
    if os.path.exists(os.path.join(OUT, "事件.parquet")): E = pd.read_parquet(os.path.join(OUT, "事件.parquet")); MM = pd.read_parquet(os.path.join(OUT, "每月.parquet"))
    else: E, MM = 三.抽()
    if "比" in sys.argv[1:]: 三.比(E, MM)
    # 磁铁命中：每个票月，用 m 月以前 12 个月猜「哪一条最常落」，和 m 月起 3 个月实际最常落的那条比
    E = E[E.知道日.dt.year >= 2005].assign(月=E.知道日.dt.to_period("M")); g = E.groupby(["票", "月", "习惯"]).值.agg(["sum", "count"]).unstack("习惯").fillna(0)
    allm = pd.period_range("2005-01", "2021-12", freq="M"); rows = []
    S = {h: g["sum"][h].unstack("月").reindex(columns=allm, fill_value=0).fillna(0) for h in 线们}; C = g["count"][线们[0]].unstack("月").reindex(columns=allm, fill_value=0).fillna(0)
    cs = {h: S[h].cumsum(1).to_numpy() for h in 线们}; cc = C.cumsum(1).to_numpy(); 票 = C.index.to_numpy()
    for m in range(24, len(allm) - 3):
        n12 = cc[:, m - 1] - cc[:, m - 13]; f3 = cc[:, m + 2] - cc[:, m - 1]
        own = np.vstack([cs[h][:, m - 1] - cs[h][:, m - 13] for h in 线们]).T; fut = np.vstack([cs[h][:, m + 2] - cs[h][:, m - 1] for h in 线们]).T
        okk = (n12 >= 12) & (f3 >= 5)
        if not okk.any(): continue
        全 = own[okk].sum(0)                                              # 全体（同一批票）过去 12 个月最常落的那条
        rows.append(pd.DataFrame({"票": 票[okk], "月": str(allm[m]), "自己猜": own[okk].argmax(1), "全体猜": np.full(okk.sum(), 全.argmax()), "实际": fut[okk].argmax(1),
                                  "实际最常落_并列": (fut[okk] == fut[okk].max(1, keepdims=True)).sum(1) > 1}))
    R = pd.concat(rows); R = R[~R.实际最常落_并列]; R["段"] = np.where(R.月 < "2015", "2005-2014", "2015-2021")
    T = []
    for 段, x in [("2005-2021", R)] + list(R.groupby("段")):
        T.append(dict(段=段, 票月=len(x), 自己猜中=round((x.自己猜 == x.实际).mean(), 3), 全体猜中=round((x.全体猜 == x.实际).mean(), 3),
                      实际是10日=round((x.实际 == 0).mean(), 3), 实际是21日=round((x.实际 == 1).mean(), 3), 实际是50日=round((x.实际 == 2).mean(), 3),
                      自己猜的和全体不同的票月=round((x.自己猜 != x.全体猜).mean(), 3), 不同的那些里自己猜中=round((x.自己猜 == x.实际)[x.自己猜 != x.全体猜].mean(), 3), 不同的那些里全体猜中=round((x.全体猜 == x.实际)[x.自己猜 != x.全体猜].mean(), 3)))
    T = pd.DataFrame(T); T.to_csv(os.path.join(OUT, "表_磁铁命中.csv"), index=False, encoding="utf-8-sig"); print(T.to_string(index=False))
    print(E.groupby("习惯").值.mean().round(3))
