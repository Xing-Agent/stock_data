# -*- coding: utf-8 -*-
"""《965》第四步前半：案卷每一次回撤，在「高点前 3 个月、高点那天、跌到 −7% 那天、低点那天」的外部读数（跑批-3）"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
案 = importlib.import_module("案卷_1206"); 试 = importlib.import_module("指数上试_1206")
T = pd.read_csv(os.path.join(HERE, "out_案卷/案卷.csv")); rows = []
for t in ("SPY", "QQQ"):
    D = 案.读(t); idx = D.index; ex = 试.外部(idx); C = D.C.values; V = D.V.values.astype(float)
    fin = pd.read_csv(os.path.join(试.M5, "领先信号_1128/金融股相对强弱_1129/金融相对强弱_日度.csv"), parse_dates=["date"]).set_index("date").value.reindex(idx).ffill()
    finok = ((fin < fin.rolling(50).mean()) & (fin.pct_change(63) < 0)).values
    spy = 案.读("SPY").reindex(idx); sc = spy.C.values; sv = spy.V.values.astype(float)
    dist = np.r_[False, (sc[1:] / sc[:-1] - 1 <= -0.002) & (sv[1:] > sv[:-1])]; dist25 = pd.Series(dist.astype(int)).rolling(25).sum().values
    for r in T[T.指数 == t].itertuples():
        p = idx.get_loc(pd.Timestamp(r.高点日)); q = idx.get_loc(pd.Timestamp(r.低点日))
        m7 = next((i for i in range(p, q + 1) if C[i] <= C[p] * 0.93), None)
        for 名, d in (("高点前3个月", max(0, p - 63)), ("高点那天", p), ("跌到−7%那天", m7), ("低点那天", q)):
            if d is None: continue
            rows.append(dict(指数=t, 第几次=r.第几次, 高点日=r.高点日, 跌幅pct=r.跌幅pct, 时点=名, 日期=str(idx[d].date()), VIX=round(ex["vix"][d], 1),
                             VIX除以VIX3M=round(ex["vix"][d] / ex["v3"][d], 2) if np.isfinite(ex["v3"][d]) else np.nan, 利差比一年最低高=round(ex["baa_up"][d], 2),
                             标普站上50日线pct=round(ex["b50"][d], 0), 金融股走弱=bool(finok[d]), 派发日个数=int(dist25[d]) if np.isfinite(dist25[d]) else np.nan))
X = pd.DataFrame(rows); X.to_csv(os.path.join(HERE, "out_案卷/每次回撤的外部读数.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); print(X[X.时点.isin(["高点那天", "跌到−7%那天"])].to_string())
