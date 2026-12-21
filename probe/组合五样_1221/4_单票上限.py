# -*- coding: utf-8 -*-
"""《1067》第 4 样：单票上限。流动性池日线（小时线拼的，只到 2021-12-31），随机挑 8 只 / 12 只等权买入，拿 5 年。
挑票那一刻知道什么：起点那天有收盘、收盘原价 ≥ $5、之前至少有 250 天数据的票。中途数据断了（退市、并购）那只按最后收盘变现金（不计息）。
每月第一个交易日看一次：哪只超过上限就减回上限，多出来的按比例分给其他还在的票。和同一组票「不设上限」比（同一组票配对比）。"""
import pandas as pd, numpy as np, sys
rng_seed = 1221
SEGS = {"2006–2014（含 2008 大熊市）": ("一", "2006-01-01", "2009-12-31"), "2014–2021（大涨行情）": ("二", "2014-01-01", "2016-12-31")}
rows = []
for seg_nm, (k, s0, s1) in SEGS.items():
    d = pd.read_parquet("/tmp/w2/日线_%s.parquet" % k, columns=["symbol", "date", "close", "close_raw"]); d = d[d.date <= "2021-12-31"]
    C = d.pivot(index="date", columns="symbol", values="close").sort_index(); CR = d.pivot(index="date", columns="symbol", values="close_raw").reindex(C.index)
    C.index = pd.to_datetime(C.index); CR.index = C.index
    cnt = C.notna().cumsum()
    dates = C.index; starts = dates[(dates >= s0) & (dates <= s1)]
    month_first = pd.Series(dates).groupby([dates.year, dates.month]).first().values
    rng = np.random.default_rng(rng_seed)
    for N in [8, 12]:
        for it in range(1000):
            st = starts[rng.integers(len(starts))]; t0 = dates.get_loc(st)
            end = st + pd.DateOffset(years=5); t1 = int(np.searchsorted(dates, end)) - 1
            elig = C.columns[(C.iloc[t0].notna()) & (CR.iloc[t0] >= 5) & (cnt.iloc[t0] >= 250)]
            pick = rng.choice(elig, N, replace=False)
            M = C[pick].iloc[t0:t1 + 1].values  # 天 × N
            # 断了以后的价按最后一个收盘冻住（变现金）
            M = pd.DataFrame(M).ffill().values
            R = np.vstack([np.zeros(N), M[1:] / M[:-1] - 1]); R = np.nan_to_num(R)
            alive = ~np.isnan(C[pick].iloc[t0:t1 + 1].values)
            mf = set(np.searchsorted(dates[t0:t1 + 1], month_first[(month_first > dates[t0]) & (month_first <= dates[t1])]))
            res = {}
            for cap in [None, .15, .20, .25]:
                h = np.full(N, 1.0 / N); eq = np.empty(len(R)); eq[0] = 1; ntrim = 0
                for t in range(1, len(R)):
                    h = h * (1 + R[t]); v = h.sum(); eq[t] = v
                    if cap and t in mf:
                        w = h / v; live = alive[t]
                        over = (w > cap) & live
                        if over.any():
                            for _ in range(5):
                                over = (w > cap + 1e-12) & live
                                if not over.any(): break
                                ex = (w[over] - cap).sum(); w[over] = cap
                                rec = live & ~over & (w < cap)
                                if not rec.any(): break
                                w[rec] += ex * w[rec] / w[rec].sum()
                            h = w * v; ntrim += 1
                n = len(eq) / 252; pk = np.maximum.accumulate(eq)
                res[cap] = (eq[-1] ** (1 / n) - 1, (eq / pk - 1).min(), ntrim, (h / h.sum()).max())
            base = res[None]
            for cap in [None, .15, .20, .25]:
                a, dd, nt, mx = res[cap]
                rows.append(dict(时间段=seg_nm, 几只=N, 第几组=it, 起点=str(st.date()), 上限="不设" if cap is None else "%d%%" % int(cap * 100), 年化=a * 100, 最深亏损=dd * 100,
                                 减了几次=nt, 期末最大一只占比=mx * 100, 年化比不设多=(a - base[0]) * 100, 最深亏损比不设浅=(dd - base[1]) * 100))
        print(seg_nm, N, "done", flush=True)
D4 = pd.DataFrame(rows); D4.to_csv("out/4_单票上限_逐组.csv", index=False, encoding="utf-8-sig")
S = D4.groupby(["时间段", "几只", "上限"]).agg(组数=("年化", "size"), 年化中位=("年化", "median"), 年化平均=("年化", "mean"), 最深亏损中位=("最深亏损", "median"),
                                          最深亏损最坏那一成=("最深亏损", lambda x: x.quantile(.1)), 平均减了几次=("减了几次", "mean"), 期末最大一只占比中位=("期末最大一只占比", "median"),
                                          年化比不设多_平均=("年化比不设多", "mean"), 年化比不设多_中位=("年化比不设多", "median"), 少赚的组占比=("年化比不设多", lambda x: (x < 0).mean() * 100),
                                          最深亏损比不设浅_平均=("最深亏损比不设浅", "mean")).reset_index()
S.round(2).to_csv("out/4_单票上限_汇总.csv", index=False, encoding="utf-8-sig"); print(S.round(2).to_string())
