# -*- coding: utf-8 -*-
"""《860》第一样：同样的筛子，套在《675》小时线版的 V 形反转上（默认档：每一段第一个扳机）。写法、对照和《677》（回踩）完全一样，只把底子换成 V 形。
原注释：《851》第二步：同样四组筛子，套在《675》小时线版的做多回踩上（日线和 4 小时定方向、1 小时找扳机），2015–2021，研发池个股。
底子：跑小时线版_1129.py 默认档存的候选根（/tmp/w/小时线版_默认/包*.parquet，顺势回踩、小时线版那部分）。
小时线上进场在当天盘中，当天的日线还没收完，所以：
  ① 动量名次、② 5 日 ATR ÷ 20 日 ATR：都用**前一个交易日**收盘算的值；
  ③ 前 3 天均量 ÷ 20 日均量：t-3..t-1 ÷ t-20..t-1（都是前几天的，盘中已知）；
     扳机放量：那根 1 小时线的量 ÷ 过去 20 个交易日**同一时段**那根 1 小时线的平均量（不含今天）> 1.5（另试 1.3、2.0）。
     ★ 同一时段比，是因为开盘第一根的量天天都比午盘大，混在一起比会把「开盘那根」都当成放量。
随机对照 A（不过筛子）/ B（也过同样的筛子），1,000 次，和日线版一样。"""
import os, sys, json, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE); sys.path.insert(0, os.path.join(BASE, "小时线版"))
import 做多组合_1128 as K0
import 小时版_1129 as KH
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out"); ROOT = KH.ROOT

S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(CACHE, "小时线版_默认/包*.parquet")))], ignore_index=True)
X = S[(S.套 == 1) & (~S.日线版)].reset_index(drop=True); del S
X["进日"] = pd.to_datetime(X["进时"]).dt.normalize()
# 日线特征（前一个交易日）
W = pd.read_parquet(os.path.join(CACHE, "股票日线_一.parquet")); MK = pd.read_parquet(os.path.join(CACHE, "股票掩膜_一.parquet"))
C, H, L, V = (W[f].astype("float64") for f in ("close", "high", "low", "volume"))
pc = C.shift(1); TR = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
rk = (C.shift(5) / C.shift(126) - 1).where(MK).rank(axis=1, pct=True, ascending=False)
v20 = V.shift(1).rolling(20).mean(); v3 = V.shift(1).rolling(3).mean()
F = pd.DataFrame({"动量名次": rk.shift(1).stack(), "波动比": (TR.rolling(5).mean() / TR.rolling(20).mean()).shift(1).stack(), "前3天量比": (v3 / v20).stack()})
F.index.names = ["进日", "品种"]; F = F.reset_index()
X = X.merge(F, on=["进日", "品种"], how="left"); del W, C, H, L, V, F
# 扳机那根 1 小时线的量 ÷ 过去 20 个交易日同一时段的均量
Hh = pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), columns=["symbol", "t", "volume"])
Hh = Hh[Hh.symbol.isin(set(X.品种))]
Hh["slot"] = Hh.t.dt.hour * 60 + Hh.t.dt.minute
Hh = Hh.sort_values(["symbol", "slot", "t"])
Hh["均"] = Hh.groupby(["symbol", "slot"]).volume.transform(lambda s: s.shift(1).rolling(20, min_periods=20).mean())
Hh["当根量比"] = Hh.volume / Hh["均"]
X = X.merge(Hh[["symbol", "t", "当根量比"]].rename(columns={"symbol": "品种", "t": "进时"}), on=["品种", "进时"], how="left"); del Hh
print("候选根", len(X), "缺特征", int(X[["动量名次", "波动比", "前3天量比", "当根量比"]].isna().any(axis=1).sum()), flush=True)

# 扣标普（同一时刻的 SPY 小时线）
fs = [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/小时线_2015起/*.parquet"))) if int(os.path.basename(f)[:4]) <= 2021]
sp = pd.concat([pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close_adj"], filters=[("symbol", "=", "SPY"), ("session", "=", "regular")]) for f in fs])
sp.index = pd.to_datetime(sp.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None); SPYh = sp.close_adj.sort_index()
a = SPYh.reindex(pd.DatetimeIndex(X["进时"]), method="ffill").to_numpy(); b = SPYh.reindex(pd.DatetimeIndex(X["出时"]), method="ffill").to_numpy()
X["扣标普pct"] = X["pct"] - (b / a - 1)
X = X[~X["期末没走完"]].reset_index(drop=True)


def 筛(X, 动=None, 波=None, 缩=None, 放=None):
    m = np.ones(len(X), bool)
    if 动 is not None: m &= (X["动量名次"] <= 动).to_numpy()
    if 波 is not None: m &= (X["波动比"] < 波).to_numpy()
    if 缩 is not None: m &= (X["前3天量比"] < 缩).to_numpy() & (X["当根量比"] > 放).to_numpy()
    return m


组们 = [("原样", {}), ("只加①强票前20%", dict(动=0.2)), ("只加②波动收窄<0.70", dict(波=0.7)), ("只加③缩量<0.8放量>1.5", dict(缩=0.8, 放=1.5)), ("三道一起", dict(动=0.2, 波=0.7, 缩=0.8, 放=1.5)),
       ("①前10%", dict(动=0.1)), ("①前30%", dict(动=0.3)), ("②<0.60", dict(波=0.6)), ("②<0.80", dict(波=0.8)), ("③放量>1.3", dict(缩=0.8, 放=1.3)), ("③放量>2.0", dict(缩=0.8, 放=2.0)),
       ("①+②", dict(动=0.2, 波=0.7)), ("①+③", dict(动=0.2, 缩=0.8, 放=1.5)), ("②+③", dict(波=0.7, 缩=0.8, 放=1.5))]
res = []
for 段名, sm in (("2015–2021", np.ones(len(X), bool)), ("2015–2018", (X.进日.dt.year <= 2018).to_numpy()), ("2019–2021", (X.进日.dt.year >= 2019).to_numpy())):
    Z = X[sm].reset_index(drop=True)
    for 名, kw in 组们:
        f = 筛(Z, **kw); Y = Z[f]
        Y4 = pd.concat([KH.挑(g, 4) for _, g in Y.groupby("品种")]) if len(Y) else Y.iloc[:0]
        Yr = Y4.rename(columns={"进时": "进日_", "出时": "出日"}).rename(columns={"进日_": "进日"}) if len(Y4) else Y4
        d = dict(段=段名, 组=名, 笔数=int(len(Y4)))
        if len(Y4):
            d.update(每笔pct=round(float(Y4.pct.mean()) * 100, 3), 每笔R=round(float(Y4.R.mean()), 3), 赚钱笔占比pct=round(float((Y4.R > 0).mean()) * 100, 1),
                     最深一笔R=round(float(Y4.R.min()), 2), 累计最深亏R=round(K0.最深(Yr), 1), 扣标普每笔pct=round(float(Y4["扣标普pct"].mean()) * 100, 3))
            if len(Y4) < 30: d["备注"] = "样本不够，下不了结论"
        池 = Z["向"].to_numpy() & Z["区"].to_numpy()
        d["随机A_不过筛子"] = K0.随机(Z[池], len(Y4), Y4) if len(Y4) else {}
        d["随机B_也过筛子"] = K0.随机(Z[池 & f], len(Y4), Y4) if len(Y4) else {"池子根数": int((池 & f).sum())}
        res.append(d)
        print(段名, 名, d["笔数"], d.get("每笔R"), d.get("扣标普每笔pct"), "A", d["随机A_不过筛子"].get("我们每笔R排在第几分位"), "B", d["随机B_也过筛子"].get("我们每笔R排在第几分位"), d["随机B_也过筛子"].get("池子根数"), flush=True)
json.dump(res, open(os.path.join(OUT, "三道筛子_小时线_V形.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
