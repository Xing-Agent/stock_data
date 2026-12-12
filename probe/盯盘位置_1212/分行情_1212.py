# -*- coding: utf-8 -*-
"""主-策略 12-12 15:50 补跑 2：盯-10 假突破收回，按大周期方向分开（预备-盯盘，2026-12-12，北京时间）。

大周期（下单那天用到前一天收完为止）：
  - 200 日线：收盘在 200 日线上方且 200 日线比 20 天前高 = 涨；下方且比 20 天前低 = 跌；其余 = 震荡。
  - 相邻档：150 日线（同上）；30 周线（只用收完的周，收盘在 30 周线上方且比 4 周前高 = 涨，反之 = 跌）。
  - 美股 ETF 看标普（SPY，只读到 2021-12-31），另跑一版看 ETF 自己；BTC、ETH 看自己。
分组：「刺破区间底又收回 → 做多」在涨里 = 顺；「刺破区间顶又收回 → 做空」在跌里 = 顺；反过来 = 逆；震荡单列。
核心位置 / 半山腰各一组。单子就是《1167》存的逐笔（k=3，15 分钟 / 1 小时，三档缓冲），一笔不改，只是贴标签分组。
随机对照：同一品种里把每笔的大周期标签随机打乱 200 次，看「顺 − 逆」每笔 R 的差排第几（打乱后 ≥ 真值的次数 / 200）。
"""
import os, glob, pickle
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
rng = np.random.default_rng(1550)
data = pickle.load(open("/tmp/w/位置_备数.pkl", "rb"))


def 标签(dates, close):
    """返回 dict 档 -> 数组（和 dates 同长），值 +1 涨 / -1 跌 / 0 震荡；第 i 个用到第 i-1 天为止。"""
    c = pd.Series(close, index=pd.DatetimeIndex(dates))
    out = {}
    for n in (200, 150):
        ma = c.rolling(n, min_periods=n).mean()
        up = (c > ma) & (ma > ma.shift(20)); dn = (c < ma) & (ma < ma.shift(20))
        out[f"{n}日线"] = (up.astype(int) - dn.astype(int)).shift(1).fillna(0).to_numpy()
    wk = c.resample("W-FRI").last().dropna()
    ma = wk.rolling(30, min_periods=30).mean()
    s = ((wk > ma) & (ma > ma.shift(4))).astype(int) - ((wk < ma) & (ma < ma.shift(4))).astype(int)
    # 某天能用的 = 这一天之前已经收完的最后一周
    pos = np.searchsorted(wk.index.values, c.index.values, side="left") - 1
    v = np.where(pos >= 0, s.to_numpy()[np.clip(pos, 0, None)], 0)
    out["30周线"] = v
    return out


spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date", "close"])
spy["date"] = spy.date.astype(str).str[:10]; spy = spy[(spy.date >= "2006-01-01") & (spy.date <= "2021-12-31")]
TAG = {}
for 名, v in data.items():
    d = v["日"]
    own = 标签(d.日期, d.C.values)
    if 名 in ("BTC", "ETH"):
        TAG[名] = {("自己", k): a for k, a in own.items()}
    else:
        s = spy.set_index("date").close.reindex(d.日期).ffill().values
        sp = 标签(d.日期, s)
        TAG[名] = {**{("标普", k): a for k, a in sp.items()}, **{("自己", k): a for k, a in own.items()}}

A = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(OUT, "逐笔_*_1212.parquet"))])
A = A[(A.种 == "假突破") & (A.k == 3) & (A.m == 4)].reset_index(drop=True)
A["市"] = np.where(A.名.isin(["BTC", "ETH"]), A.名, "ETF")
A["年"] = pd.to_datetime(A.t, utc=True).dt.year
rows = []; 打乱 = []
for (看谁, 档) in [("标普", "200日线"), ("标普", "150日线"), ("标普", "30周线"), ("自己", "200日线"), ("自己", "150日线"), ("自己", "30周线")]:
    X = A[A.名.map(lambda n: (看谁, 档) in TAG[n])].copy()
    X["周期"] = [TAG[n][(看谁, 档)][d] for n, d in zip(X.名, X.日序)]
    X["分组"] = np.select([X.周期 == 0, X.方向 * X.周期 > 0], ["震荡", "顺"], "逆")
    for (市, 粒, 缓, 组), g in X.groupby(["市", "粒", "缓", "组"]):
        res = {}
        for 分, h in g.groupby("分组"):
            for 列 in ("RA", "RB"):
                res[(分, 列)] = h[列].mean()
                rows.append(dict(大周期看=看谁, 档=档, 市=市, 粒=粒, 缓=缓, 组=组, 分组=分, 出场=列, 笔数=len(h), 胜率=(h[列] > 0).mean() * 100, 每笔R=h[列].mean(),
                                 不扣成本R=h["毛" + 列[-1]].mean(), 随机进场R=np.nan, 做多笔=int((h.方向 > 0).sum()), 做空笔=int((h.方向 < 0).sum()),
                                 每年R=str({int(y): round(v, 2) for y, v in h.groupby("年")[列].mean().items()})))
        # 打乱：同一品种内打乱周期标签
        if 粒 == "15m":
            for 列 in ("RA", "RB"):
                if ("顺", 列) not in res or ("逆", 列) not in res: continue
                真 = res[("顺", 列)] - res[("逆", 列)]
                cnt = 0; diffs = []
                lab = g.周期.to_numpy(); nm = g.名.to_numpy(); dirn = g.方向.to_numpy(); r = g[列].to_numpy()
                for _ in range(200):
                    p = lab.copy()
                    for n in np.unique(nm):
                        ix = np.flatnonzero(nm == n); p[ix] = rng.permutation(p[ix])
                    s_ = dirn * p
                    a, b = r[s_ > 0], r[s_ < 0]
                    if len(a) and len(b): diffs.append(a.mean() - b.mean())
                diffs = np.array(diffs)
                打乱.append(dict(大周期看=看谁, 档=档, 市=市, 缓=缓, 组=组, 出场=列, 顺减逆=真, 打乱后不小于真值的比例=(diffs >= 真).mean(), 打乱的中位=np.median(diffs)))
T = pd.DataFrame(rows).round(3); T.to_csv(os.path.join(OUT, "补跑2_假突破分大周期_1212.csv"), index=False, encoding="utf-8-sig")
P = pd.DataFrame(打乱).round(3); P.to_csv(os.path.join(OUT, "补跑2_打乱200次_1212.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
m = T[(T.粒 == "15m") & (T.缓 == 0.1) & (T.出场 == "RB") & (T.档 == "200日线")]
print(m[["大周期看", "市", "组", "分组", "笔数", "胜率", "每笔R", "不扣成本R", "做多笔", "做空笔"]].to_string())
print(P[(P.缓 == 0.1)].to_string())
