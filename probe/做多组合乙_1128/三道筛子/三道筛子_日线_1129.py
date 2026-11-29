# -*- coding: utf-8 -*-
"""《851》做多回踩（《560》那套：大方向 + 等待区 + 扳机 + 盈亏比够，日线）进场前加三道筛子 · 引擎外 · 只读
底子：《560》默认档的个股候选根（跑第三批_1128.py 存的 /tmp/w/候选_顺势回踩_个股.parquet：每一根「大方向成立、在流动性池中档」的日线都假设当天收盘进一笔算好了结果）。
三道筛子（Gemini 给的写法），全部只用进场那天收盘及以前的数（进场就在那天收盘）：
  ① 只做强的票：过去 126 天、剔除最近 5 天的涨幅 = 收盘[t-5] ÷ 收盘[t-126] − 1；在当天流动性池中档的票里排名，前 20%（另试 10%、30%）。
  ② 进场前波动收窄：5 日 ATR ÷ 20 日 ATR < 0.70（另试 0.60、0.80）。默认含扳机当天；★ 另做一版只算到扳机前一天（「进场前」也可以这么读，扳机那根常常是一根长 K 线，会把 5 日 ATR 拉高）。
  ③ 回调缩量、扳机放量：扳机前 3 天（t-3..t-1）均量 ÷ 20 日均量 < 0.80，且扳机当天量 ÷ 20 日均量 > 1.5（另试 1.3、2.0）。
     ★ 20 日均量取 t-20..t-1（不含扳机当天），这样「当天放量」是和之前比，不是和包括自己在内的平均比。
组：原样（不加）/ 只加① / 只加② / 只加③ / 三道一起；另试的档位逐个换。
随机对照两种：A = 在「大方向 + 等待区」的根里随机挑（不过筛子）；B = 在「大方向 + 等待区 + 同样的筛子」的根里随机挑。笔数一样，止损目标拿法同一套，1,000 次。
两段：2005–2014（并池2004 面板）、2015–2021（newpool 面板）。美股 2022 起封存。"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import 做多组合_1128 as K0
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def 特征(段):
    W = pd.read_parquet(os.path.join(CACHE, f"股票日线_{段}.parquet")); MK = pd.read_parquet(os.path.join(CACHE, f"股票掩膜_{段}.parquet"))
    C, H, L, V = (W[f].astype("float64") for f in ("close", "high", "low", "volume"))
    pc = C.shift(1); TR = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
    a5 = TR.rolling(5).mean(); a20 = TR.rolling(20).mean()
    mom = C.shift(5) / C.shift(126) - 1
    rk = mom.where(MK).rank(axis=1, pct=True, ascending=False)          # 1 = 最强的那一头；只在当天池子里排
    v20 = V.shift(1).rolling(20).mean(); v3 = V.shift(1).rolling(3).mean()
    F = pd.DataFrame({"动量名次": rk.stack(), "波动比": (a5 / a20).stack(), "波动比前一天": (a5 / a20).shift(1).stack(), "前3天量比": (v3 / v20).stack(), "当天量比": (V / v20).stack()})
    F.index.names = ["进日", "票"]; F = F.reset_index(); F["品种"] = F["票"] + "@" + 段
    return F.drop(columns="票")


X = pd.read_parquet(os.path.join(CACHE, "候选_顺势回踩_个股.parquet"))
F = pd.concat([特征("二"), 特征("一")], ignore_index=True)
X = X.merge(F, on=["品种", "进日"], how="left")
print("候选根", len(X), "缺特征", int(X["动量名次"].isna().sum()), flush=True)


def 筛(X, 动=None, 波=None, 缩=None, 放=None, 波前=None):
    m = np.ones(len(X), bool)
    if 波前 is not None: m &= (X["波动比前一天"] < 波前).to_numpy()
    if 动 is not None: m &= (X["动量名次"] <= 动).to_numpy()
    if 波 is not None: m &= (X["波动比"] < 波).to_numpy()
    if 缩 is not None: m &= (X["前3天量比"] < 缩).to_numpy() & (X["当天量比"] > 放).to_numpy()
    return m


组们 = [("原样", {}), ("只加①强票前20%", dict(动=0.2)), ("只加②波动收窄<0.70", dict(波=0.7)), ("只加③缩量<0.8放量>1.5", dict(缩=0.8, 放=1.5)), ("三道一起", dict(动=0.2, 波=0.7, 缩=0.8, 放=1.5)),
       ("①前10%", dict(动=0.1)), ("①前30%", dict(动=0.3)), ("②<0.60", dict(波=0.6)), ("②<0.80", dict(波=0.8)), ("③放量>1.3", dict(缩=0.8, 放=1.3)), ("③放量>2.0", dict(缩=0.8, 放=2.0)),
       ("②改按扳机前一天算<0.70", dict(波前=0.7)), ("三道一起·②按前一天", dict(动=0.2, 波前=0.7, 缩=0.8, 放=1.5)),
       ("①+②", dict(动=0.2, 波=0.7)), ("①+③", dict(动=0.2, 缩=0.8, 放=1.5)), ("②+③", dict(波=0.7, 缩=0.8, 放=1.5))]
段们 = [("2005–2014", X["段"] == "2005–2014"), ("2015–2021", X["段"] == "2015–2021")]
res = []
for 段名, sm in 段们:
    Z = X[sm.to_numpy()].reset_index(drop=True)
    for 名, kw in 组们:
        f = 筛(Z, **kw)
        Y = Z[f]; Y4 = pd.concat([K0.挑(g, 4) for _, g in Y.groupby("品种")]) if len(Y) else Y
        d = dict(段=段名, 组=名, **K0.概(Y4))
        区 = Z["区"].to_numpy() > 0
        d["随机A_不过筛子"] = K0.随机(Z[区], len(Y4), Y4)
        d["随机B_也过筛子"] = K0.随机(Z[区 & f], len(Y4), Y4)
        res.append(d)
        print(段名, 名, d["笔数"], d.get("每笔R"), d.get("扣标普每笔pct"), "A", d["随机A_不过筛子"].get("我们每笔R排在第几分位"), "B", d["随机B_也过筛子"].get("我们每笔R排在第几分位"), flush=True)
json.dump(res, open(os.path.join(OUT, "三道筛子_日线.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
