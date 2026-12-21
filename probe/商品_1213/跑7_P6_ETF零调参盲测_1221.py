"""《1267》跑 7 = Gemini P6：EWMAC 默认档（(16,64)(32,128)(64,256)、阈值 0.5、缓冲 0.2）原封不动，跑 21 只商品 ETF 2006–2018，只做多。
另报：执行晚 1 天、晚 2 天；对照 = 同池等权一直拿多（同样缩到一年 10% 波动）。成本每边 0.05%。"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib import import_module
P4 = import_module('跑4_时间序列动量组合_1221'); P6 = import_module('跑6_P2_EWMAC趋势信号_带不带贵金属_1221')
R, PX, tick, sec = P4.returns_futures('ETF')
pairs, thr, buf = P6.TIERS['默认档']
S = P6.ewmac_S(R, pairs); pos = P6.positions(S, thr, buf, False)
vol = R.rolling(60, min_periods=40).std() * np.sqrt(252)
# 2006 年池子里只有 6 只、其中 GLD/IAU 是同一样东西，缩波动后等于加杠杆押黄金，从 2007 年（≥11 只）起算
segs = [('2007–2018 全段', '2007-01-01', '2018-12-31'), ('2007–2012', '2007-01-01', '2012-12-31'), ('2013–2018', '2013-01-01', '2018-12-31')]
rows = []
for lag in (1, 2, 3):
    w = (pos * 0.40 / vol).replace([np.inf, -np.inf], np.nan).fillna(0)
    w = w.div(R.notna().sum(axis=1).replace(0, np.nan), axis=0).fillna(0).shift(lag).fillna(0)
    raw = (w * R.fillna(0)).sum(axis=1)
    lev = (0.10 / (raw.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
    W = w.mul(lev, axis=0)
    pr = (W * R.fillna(0)).sum(axis=1) - (W.diff().abs() * 0.0005).sum(axis=1).fillna(0)
    rows += [dict(执行=f'晚 {lag - 1} 天' if lag > 1 else '第二天', **r) for r in P4.report(pr, segs, 'EWMAC 默认档 只做多')]
bh = R.fillna(0).mean(axis=1)
bh = bh * (0.10 / (bh.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
rows += [dict(执行='—', **r) for r in P4.report(bh, segs, '对照：等权一直拿多')]
T = pd.DataFrame(rows); T.to_csv('probe/商品_1213/out/跑7_P6_ETF盲测.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 200); print(T.to_string())
