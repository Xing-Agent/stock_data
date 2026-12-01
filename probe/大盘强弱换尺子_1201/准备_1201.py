# -*- coding: utf-8 -*-
"""《894》丁那一件 · 第一步：备数（丁 · 2026-12-01）

大白话：把两段（2005–2014 补全的池子、2015–2021 那张本来就全的面板）各自整理成一份「每天 × 每只票」的价量表，
找出全部箱体突破（照《543》的 找突破()），给每次突破算好：强弱（老定义、新定义）、站没站在向上的 200 日线上、
这只票的正常洗盘幅度；再把每天的大盘状态（老的灯、新的「站上 50 日线的股票占比」）算好。存成 npz，后面账户模拟直接读。
只在突破那天这只票在流动性池（中档）里才算数；2021-12-31 以后不读；留出池不碰；2005–2014 剔掉《875》那 5 只票的那几段。
用法：python3 准备_1201.py 一|二      （一 = 2005–2014，二 = 2015–2021）
"""
import os, sys, io, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129"))
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲543", os.path.join(ROOT, "probe/每只票的脾气_1129/习惯甲_突破后回踩_1129.py"))
import 环境2004补退市_1129 as E
段 = sys.argv[1]
hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); hs = set(hold["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
if 段 == "一":
    P = E.读面板(E.路["新"]["面板"]); MK = E.掩膜("新", "中"); 起, 止 = "2005-01-03", "2014-12-31"
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); 起, 止 = "2015-01-02", "2021-12-31"
    MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet"))
P = {f: d.loc[:止] for f, d in P.items()}
syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hs and s in P["close"].columns]
idx = P["close"].index
O, H, L, C, V = (P[f][syms].to_numpy(float, copy=True) for f in ("open", "high", "low", "close", "volume"))
for A_ in (O, H, L, C): A_[A_ == 0] = 1e-4                      # 破产清零那根 0 价 → 0.0001 美元（等于亏光）
del P
M = MK.reindex(index=idx, columns=syms).fillna(False).to_numpy(bool)
nd, ns = C.shape; print(段, "票", ns, "天", nd, flush=True)

# 每天的横截面：强弱、200 日线、站上 50 日线的占比（只在池子里的票里算）
Cs = pd.DataFrame(C)
def 排(x):                       # 池子里有数的票里排名，0~1，越小越强
    x = x.where(M); return x.rank(axis=1, pct=True, ascending=False).to_numpy()
强_老 = 排(Cs.shift(5) / Cs.shift(131) - 1)                                     # 126 天剔最近 5 天（《650》）
r6 = Cs.shift(21) / Cs.shift(147) - 1; r12 = Cs.shift(21) / Cs.shift(273) - 1   # 6 个月、12 个月，剔最近 21 天
强_新 = pd.DataFrame((排(r6) + 排(r12)) / 2).where(M).rank(axis=1, pct=True).to_numpy()   # 两个排名取平均再排一次
ma200 = Cs.rolling(200, min_periods=200).mean(); 上200 = ((Cs > ma200) & (ma200 > ma200.shift(20))).to_numpy()
ma50 = Cs.rolling(50, min_periods=50).mean(); 上50 = (Cs > ma50).where(M)
宽度 = (上50.sum(axis=1).to_numpy() / np.maximum(M.sum(axis=1), 1))            # 池子里站上 50 日线的占比
ma20 = Cs.rolling(20, min_periods=20).mean().to_numpy(); ma50a = ma50.to_numpy()
# 《810》第 2 条：宽度另算一版「当天 60 日成交额最大的 500 只」里站上 50 日线的占比（没有标普成分股名单，用成交额前 500 代替）
adv60_ = (Cs * pd.DataFrame(V)).rolling(60, min_periods=40).mean()
top500 = adv60_.rank(axis=1, ascending=False) <= 500
宽度500 = ((Cs > ma50) & top500).sum(axis=1).to_numpy() / np.maximum(top500.sum(axis=1).to_numpy(), 1)
adv20 = (Cs * pd.DataFrame(V)).rolling(20, min_periods=20).mean().to_numpy()
adv60 = (Cs * pd.DataFrame(V)).rolling(60, min_periods=20).mean().to_numpy()
pc = np.vstack([np.full(ns, np.nan), C[:-1]])
tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); ATR = pd.DataFrame(tr).rolling(14, min_periods=14).mean().to_numpy()

# 老的大盘：大周期的灯（《561》灯()，标普指数，收盘后已知、下一天起生效）
Q = mod("DZQ", os.path.join(ROOT, "probe/财报大周期_1128/大周期两级_1128.py"))
D = Q.G.L.读("标普500指数").loc[:"2021-12-31"]; 灯 = Q.灯(D).reindex(idx).ffill().fillna(0).to_numpy(int)
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
spyC = spy.adjusted_close.reindex(idx).ffill().to_numpy(); spyV = spy.volume.reindex(idx).to_numpy(float)
qqq = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/QQQ_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
qqqC = qqq.adjusted_close.reindex(idx).ffill().to_numpy()
tb = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/DGS3MO.csv")); tb.columns = ["date", "v"]; tb["date"] = pd.to_datetime(tb.date)
tb3 = pd.to_numeric(tb.set_index("date").v, errors="coerce").reindex(idx).ffill().fillna(0).to_numpy() / 100      # 3 个月国债年利率

# 全部箱体突破（照《543》）+ 每只票的正常洗盘幅度（之前走完的突破：20 根里最低价比起涨线低多少个 ATR，没踩回来记负数）
ev = []
for j, s in enumerate(syms):
    es, _ = 甲.找突破(O[:, j], H[:, j], L[:, j], C[:, j], V[:, j])
    for e in es:
        t = e["i"]; seg = L[t + 1:t + 21, j]
        深全 = (e["L"] - np.nanmin(seg)) / e["A"] if np.isfinite(seg).any() else np.nan
        ev.append((j, t, e["L"], e["A"], 深全, t + 20))
ev = pd.DataFrame(ev, columns=["j", "t", "线", "A", "深", "走完t"]).sort_values("t").reset_index(drop=True)
# 正常洗盘：自己的中位数和同类中位数按 k = 50 摊（n 次自己的 + 50 次同类的），只用到这一天已经走完的老突破
done = ev.sort_values("走完t"); dt_ = done.走完t.to_numpy(); dj = done.j.to_numpy(); dd = done.深.to_numpy(); ptr = 0
自 = {}; 全 = []; 踩深 = []; 洗 = np.full(len(ev), np.nan); 次 = np.zeros(len(ev), int); 合深 = np.full(len(ev), np.nan); 合占 = np.full(len(ev), np.nan)
import bisect
for k, r in enumerate(ev.itertuples()):
    while ptr < len(done) and dt_[ptr] < r.t:
        if np.isfinite(dd[ptr]):
            自.setdefault(dj[ptr], []).append(dd[ptr]); 全.append(dd[ptr])
            if dd[ptr] >= -0.25: bisect.insort(踩深, dd[ptr])          # 照《543》：最低价回到起涨线上方 0.25 倍 ATR 以内算踩回来了
        ptr += 1
    if 全: 合占[k] = len(踩深) / len(全); 合深[k] = 踩深[len(踩深) // 2] if 踩深 else np.nan
    a = 自.get(r.j, []); 次[k] = len(a)
    if 全: 洗[k] = (len(a) * (np.median(a) if a else 0) + 50 * np.median(全)) / (len(a) + 50)
ev["之前次数"] = 次; ev["正常洗盘"] = 洗; ev["合占比"] = 合占; ev["合深度"] = 合深
tt = ev.t.to_numpy(); jj = ev.j.to_numpy()
ev["在池"] = M[tt, jj]; ev["收盘"] = C[tt, jj]; ev["adv20"] = adv20[tt, jj]; ev["强_老"] = 强_老[tt, jj]; ev["强_新"] = 强_新[tt, jj]; ev["上200"] = 上200[tt, jj]; ev["adv60"] = adv60[tt, jj]
ev["日"] = idx[tt]; ev["票"] = [syms[j] for j in jj]
ev = ev[ev.在池 & (ev.日 >= 起) & (ev.日 <= 止)]          # ★ 不再要求「这只票之前至少 5 次」（那是《543》看自己习惯才要的），之前次数留着可以再筛
ev = ev[[not (r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]) and 段 == "一") for r in ev.itertuples()]]
print("够格的突破", len(ev), flush=True)
np.savez_compressed(os.path.join(HERE, f"数_{段}.npz"), O=O, H=H, L=L, C=C, ATR=ATR, ma20=ma20, ma50=ma50a, M=M, 宽度=宽度, 宽度500=宽度500, 灯=灯, spyC=spyC, spyV=spyV, qqqC=qqqC, tb3=tb3,
                    强_新=强_新.astype("float32"), 上200=上200, idx=idx.values.astype("datetime64[D]").astype(str), syms=np.array(syms))
ev.to_parquet(os.path.join(HERE, f"突破_{段}.parquet")); print("DONE")
