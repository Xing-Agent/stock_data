# -*- coding: utf-8 -*-
"""《1129》第 4 步 4a / 4b（替身版）：同一个排名拿 30 / 10 / 5 / 3 只、以及按名次加权（预备-组合 · 2026-12-12）

任务单要的是基本面三条和温斯坦，这两样的排名我们这边没有（已在任务板上请手册-1、预备-盯盘跑）。这里先拿我们自己算得出的一个排名当替身：
半年强弱（126 天涨幅、剔最近 5 天，同默认做法的「强_老」），每个季度第一个交易日按前一天收盘排名，
池子 = 前一天真实收盘价 ≥ 5 美元、前 20 天日均成交额 ≥ 1,000 万美元。买了拿一个季度，中途不调；退市按最后收盘价拿现金。不算成本。
  · 4a：前 30 / 10 / 5 / 3 只等权；
  · 4b：前 10 只，第一名 25%，往后按 25、18、14、11、9、7、6、4、3、3（合计 100%）；
  · 运气有多大：从前 30 只里随机抽 3 / 5 / 10 只等权，200 次，看每年赚的分布（最好一成、中间、最差一成）。
用法：python3 拿几只_1212.py     输出 out/拿几只.csv、out/拿几只_随机抽.csv
"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); CACHE = os.environ.get("XING_CACHE2", "/tmp/w2")
段 = {"一": ("2005-2014", "2005-07-01"), "二": ("2015-2021", "2015-07-01")}
W10 = np.array([25, 18, 14, 11, 9, 7, 6, 4, 3, 3], float) / 100
def 跑(Cf, days, starts, picks, wts):
    """picks[i] = 第 i 个季度要买的票，wts[i] = 权重。返回每天净值。"""
    eq = []; v = 1.0
    for i, s0 in enumerate(starts):
        i0 = days.get_loc(s0); i1 = days.get_loc(starts[i + 1]) if i + 1 < len(starts) else len(days) - 1
        seg = Cf.iloc[i0:i1 + 1][picks[i]].to_numpy(); seg = seg / seg[0]
        path = (seg * wts[i]).sum(axis=1) * v
        eq.append(pd.Series(path[1:] if eq else path, index=days[i0 + (1 if eq else 0):i1 + 1])); v = path[-1]
    return pd.concat(eq)
def 指标(e):
    y = len(e) / 252; dd = (e / e.cummax() - 1).min(); ya = e.resample("YE").last(); yr = ya.pct_change(); yr.iloc[0] = ya.iloc[0] / e.iloc[0] - 1
    return dict(每年赚=e.iloc[-1] ** (1 / y) - 1, 最深亏=dd, 最差一年=yr.min(), 最好一年=yr.max())
rows, rnd = [], []
for k, (名, a) in 段.items():
    D = pd.read_parquet(os.path.join(CACHE, f"日线_{k}.parquet"), columns=["symbol", "date", "close", "volume", "close_raw"])
    C = D.pivot(index="date", columns="symbol", values="close").sort_index(); V = D.pivot(index="date", columns="symbol", values="volume").reindex_like(C)
    CR = D.pivot(index="date", columns="symbol", values="close_raw").reindex_like(C).ffill(); del D
    days = C.index; Cf = C.ffill(); adv20 = (C * V).rolling(20, min_periods=15).mean(); r126 = Cf.shift(5) / Cf.shift(131) - 1
    st = days[days >= a]; starts = list(pd.Series(st, index=st).groupby(pd.Series(st).dt.to_period("Q").to_numpy()).first().to_numpy())
    top30 = []
    for s0 in starts:
        pv = days.get_loc(s0) - 1
        elig = (CR.iloc[pv] >= 5) & (adv20.iloc[pv] >= 1e7) & r126.iloc[pv].notna() & C.iloc[pv + 1].notna()
        top30.append(list(r126.iloc[pv][elig].sort_values(ascending=False).index[:30]))
    ok = [i for i, t in enumerate(top30) if len(t) == 30]; i0 = ok[0]                  # 从第一个凑得够 30 只的季度起（段一要等够半年历史）
    starts = starts[i0:]; top30 = top30[i0:]
    rows.append(dict(段=名, 拿法=f"（起点 {str(starts[0])[:10]}）"))
    for n in (30, 10, 5, 3):
        e = 跑(Cf, days, starts, [t[:n] for t in top30], [np.full(n, 1 / n)] * len(starts)); rows.append(dict(段=名, 拿法=f"前 {n} 只等权", **指标(e)))
    e = 跑(Cf, days, starts, [t[:10] for t in top30], [W10] * len(starts)); rows.append(dict(段=名, 拿法="前 10 只按名次加权（25% 往下递减）", **指标(e)))
    rng = np.random.default_rng(5)
    for n in (10, 5, 3):
        xs = []
        for r in range(200):
            pk = [list(rng.choice(t, n, replace=False)) for t in top30]
            xs.append(指标(跑(Cf, days, starts, pk, [np.full(n, 1 / n)] * len(starts))))
        X = pd.DataFrame(xs); X.insert(0, "拿法", f"前 30 只里随机抽 {n} 只"); X.insert(0, "段", 名); rnd.append(X)
        rows.append(dict(段=名, 拿法=f"前 30 只里随机抽 {n} 只（200 次）：每年赚 最好一成 / 中间 / 最差一成",
                         每年赚=X.每年赚.median(), 最深亏=X.最深亏.median(), 最差一年=X.最差一年.median(), 最好一年=X.最好一年.median(),
                         随机_每年赚_最好一成=X.每年赚.quantile(0.9), 随机_每年赚_最差一成=X.每年赚.quantile(0.1),
                         随机_最深亏_最差一成=X.最深亏.quantile(0.1)))
    print(名, "完", flush=True); del C, V, Cf, CR
R = pd.DataFrame(rows); R.to_csv(os.path.join(OUT, "拿几只.csv"), index=False, encoding="utf-8-sig")
pd.concat(rnd).to_csv(os.path.join(OUT, "拿几只_随机抽.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(R.round(3).to_string())
