# -*- coding: utf-8 -*-
"""《1129》第 4 步 4c / 4d：重仓一只的真实分布（预备-组合 · 2026-12-12）

大白话：在每个季度第一个交易日，从当时的「强势股池子」里，把**每一只都当一次**那只被重仓的票，看账户一年后、三年后怎么样。
不报平均数，报分布：最好的一成、中间那个、最差的一成，亏掉一半以上的占几成。

  · 池子：前一天收盘价（当时的真实价格，没折后来的拆股）≥ 5 美元、前 20 天日均成交额 ≥ 1,000 万美元的票里，半年涨幅（126 天、剔最近 5 天，同默认做法的「强_老」）排前 20% 的。
  · 四种账户（都是买了就拿着，不调仓）：
      等权全池：池子里每只一样多（对照）；
      重仓 40%：这一只 40%，其余 60% 等权放在同一天整个池子里；
      全仓一只：100% 这一只；
      4d 重仓 40% + 止损：这一只每周五收盘跌破 30 周线就在下一个交易日收盘卖掉，那 40% 拿现金到期（不再买回）；
      4d 全仓一只 + 止损：同上，100%。
  · 一年 = 252 个交易日，三年 = 756 个；三年那一档只用到期还在这一段里的起点（段一起点到 2011 年底，段二到 2018 年底）。
  · 中途退市（数据断了）：按最后一个收盘价结算，之后拿现金。破产清零在我们的小时线里没有 0 价那一根，所以退市亏到底的会被少算（偏乐观），报告里写明。
  · 只用 2021-12-31 以前的数（日线由 取日线_1212.py 从 1 小时线拼成）。
用法：python3 重仓一只_1212.py     输出 out/重仓一只_分布.csv、out/重仓一只_明细.parquet、out/重仓一只_案例.csv
"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); CACHE = os.environ.get("XING_CACHE2", "/tmp/w2")
段 = {"一": ("2005-2014", "2005-01-01", "2014-12-31"), "二": ("2015-2021", "2015-01-01", "2021-12-31")}
案例票 = ["NVDA", "TSLA", "AAPL", "NFLX"]
rows, det, cases = [], [], []
for k, (名, a, z) in 段.items():
    D = pd.read_parquet(os.path.join(CACHE, f"日线_{k}.parquet"), columns=["symbol", "date", "close", "volume", "close_raw"])
    C = D.pivot(index="date", columns="symbol", values="close").sort_index(); V = D.pivot(index="date", columns="symbol", values="volume").reindex_like(C)
    CR = D.pivot(index="date", columns="symbol", values="close_raw").reindex_like(C).ffill()
    del D
    days = C.index; Cf = C.ffill(); 活 = C.notna()
    adv20 = (C * V).rolling(20, min_periods=15).mean(); r126 = Cf.shift(5) / Cf.shift(131) - 1
    # 30 周线：每周五收盘（当周最后一个交易日）
    wk = Cf.resample("W-FRI").last(); w30 = wk.rolling(30, min_periods=30).mean(); 破 = (wk < w30)
    破日 = 破.reindex(days, method="ffill")                                     # 当周五收盘后才知道 → 下面用 shift(1) 在下一个交易日卖
    starts = pd.Series(days[(days >= a)], index=days[(days >= a)]).groupby(pd.Series(days[(days >= a)]).dt.to_period("Q").to_numpy()).first().to_numpy()
    lastC = C.apply(lambda s: s.last_valid_index())                             # 每只票最后一天
    for s0 in starts:
        i0 = days.get_loc(s0); pv = i0 - 1
        if pv < 131: continue
        elig = (CR.iloc[pv] >= 5) & (adv20.iloc[pv] >= 1e7) & r126.iloc[pv].notna() & 活.iloc[i0]
        rr = r126.iloc[pv][elig]
        if len(rr) < 20: continue
        pool = rr[rr.rank(ascending=False, pct=True) <= 0.20].index
        for H, hn in ((252, "一年"), (756, "三年")):
            i1 = i0 + H
            if i1 >= len(days): continue
            P0 = C.iloc[i0][pool]                                            # 起点那天收盘买
            path = Cf.iloc[i0:i1 + 1][pool]
            # 退市：最后一天以后按最后收盘拿现金 = ffill 就是这个意思
            ret = path.iloc[-1] / P0 - 1
            # 4d：从起点下一周起，周线破 30 周线的下一个交易日收盘卖
            br = 破日.iloc[i0:i1 + 1][pool].shift(1).fillna(False).astype(bool)
            br.iloc[0] = False
            first = br.to_numpy().argmax(axis=0); has = br.to_numpy().any(axis=0)
            exitp = np.where(has, path.to_numpy()[first, np.arange(len(pool))], path.iloc[-1].to_numpy())
            ret_stop = pd.Series(exitp / P0.to_numpy() - 1, index=pool)
            basket = ret.mean()
            d = pd.DataFrame({"段": 名, "起点": s0, "期限": hn, "票": pool, "这一只": ret.to_numpy(), "这一只_带止损": ret_stop.to_numpy(),
                              "等权全池": basket, "重仓40": 0.4 * ret.to_numpy() + 0.6 * basket,
                              "重仓40_带止损": 0.4 * ret_stop.to_numpy() + 0.6 * basket, "池子只数": len(pool),
                              "池内强弱名次": rr[pool].rank(ascending=False, pct=True).to_numpy()})   # 0~1，越小越强（池内）
            det.append(d)
        print(名, str(s0)[:10], len(pool), flush=True)
    del C, V, Cf, CR
X = pd.concat(det, ignore_index=True)
X.to_parquet(os.path.join(OUT, "重仓一只_明细.parquet"))
def 分布(x):
    x = np.asarray(x, float)
    return dict(样本=len(x), 最好一成=np.quantile(x, 0.9), 中间=np.median(x), 最差一成=np.quantile(x, 0.1), 平均=x.mean(),
                翻倍以上占=(x >= 1).mean(), 亏两成以上占=(x <= -0.2).mean(), 亏一半以上占=(x <= -0.5).mean())
for (名, hn), g in X.groupby(["段", "期限"]):
    基 = g.drop_duplicates("起点").等权全池
    rows.append(dict(段=名, 期限=hn, 账户="等权全池（对照，每个起点一个）", **分布(基)))
    for col, lab in (("重仓40", "重仓 40% + 其余等权"), ("重仓40_带止损", "4d 重仓 40% + 跌破 30 周线就卖"), ("这一只", "全仓一只"), ("这一只_带止损", "4d 全仓一只 + 跌破 30 周线就卖")):
        rows.append(dict(段=名, 期限=hn, 账户=lab, **分布(g[col])))
R = pd.DataFrame(rows); R.to_csv(os.path.join(OUT, "重仓一只_分布.csv"), index=False, encoding="utf-8-sig")
# 挑得出来吗：池子里按半年强弱分五档，每档「全仓一只」的分布（挑最强的那只，是不是比随便挑一只好）
X["池内五档"] = pd.cut(X.池内强弱名次, [0, 0.2, 0.4, 0.6, 0.8, 1.0], labels=["最强两成", "二", "三", "四", "最弱两成"])
Q = []
for (名, hn, q), g in X.groupby(["段", "期限", "池内五档"], observed=True):
    Q.append(dict(段=名, 期限=hn, 池内五档=q, **分布(g.这一只)))
pd.DataFrame(Q).to_csv(os.path.join(OUT, "重仓一只_池内五档.csv"), index=False, encoding="utf-8-sig")
print(pd.DataFrame(Q).round(3).to_string())
# 案例：四只大牛股在池子里的那些起点；同一批起点上池子里后来腰斩的票
for t in 案例票:
    g = X[(X.票 == t)]
    for r in g.itertuples():
        cases.append(dict(类="后来的大牛股", 段=r.段, 起点=str(r.起点)[:10], 期限=r.期限, 票=t, 这一只=r.这一只, 这一只_带止损=r.这一只_带止损, 重仓40=r.重仓40, 等权全池=r.等权全池))
    for (s0, hn), gg in X[X.起点.isin(g.起点)].groupby(["起点", "期限"]):
        w = gg[gg.这一只 <= -0.5].nsmallest(3, "这一只")
        for r in w.itertuples():
            cases.append(dict(类=f"同一天和 {t} 一起在池子里、后来腰斩的", 段=r.段, 起点=str(s0)[:10], 期限=hn, 票=r.票, 这一只=r.这一只, 这一只_带止损=r.这一只_带止损, 重仓40=r.重仓40, 等权全池=r.等权全池))
pd.DataFrame(cases).drop_duplicates().to_csv(os.path.join(OUT, "重仓一只_案例.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(R.round(3).to_string())
