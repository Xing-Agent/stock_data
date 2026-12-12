# -*- coding: utf-8 -*-
"""给预备-组合（《1045》借数）：融-1 回调类（《1180》）四档的逐笔，两段。每边 5 个基点，和《1180》一样。
列：票、信号日（收盘出信号）、进场日（第二天开盘）、进场价、止损（只有「2 倍 ATR 止损」那档有）、出场日、出场价、出场方式、每笔赚pct、R。
R：有止损那档 = (出场价 − 进场价) ÷ (进场价 − 止损)；不设止损的三档没有真止损，R 一栏按「假如止损放在 2 倍 ATR」折算，只当参考（列名写明）。
到期末还拿着的单子不在表里（引擎只记已平仓的）。
用法：python3 融1逐笔_1212.py；输出 out/融1_逐笔.csv"""
import os, numpy as np, pandas as pd
import 第一件_融合三条_1211 as F1
from 第一件_融合三条_1211 import 读, Y, FEE
HERE = os.path.dirname(os.path.abspath(__file__)); 出 = []
for 段 in ("一", "二"):
    P = 读(段); 段名 = "2005-2014" if 段 == "一" else "2015-2021"; C = P["C"]; idx = pd.DatetimeIndex(P["idx"])
    sig = (C > P["ma200"]) & (P["spyC"] > P["s200"])[:, None] & (P["rsi2"] < 10); 走 = C > P["ma5"]; pr = -P["rsi2"]
    for 档, k, 份, w, nn in [(f"每笔买账户 {int(w*100)}%、最多 {n} 只、不设止损", 0.0, 0, w, n) for w, n in ((0.05, 20), (0.10, 10), (0.15, 6))] + [("加 2 倍 ATR 止损、每笔亏 1%、最多 10 只", 2.0, 1, 0.0, 10)]:
        eq, 用, Ts, Ta, Tb, Tpa, Tpb, Tw, Tpnl, Ttyp = Y.跑(P["O"], P["H"], P["L"], C, P["ATR"], sig & P["池"], np.nan_to_num(pr, nan=-1e9), 走, k, 0, 3.0, 10, 份, w, nn, P["d0"], P["d1"], FEE)
        atr = P["ATR"][Ta - 1, Ts]; 止 = Tpa - 2.0 * atr
        R = (Tpb - Tpa) / np.where(Tpa - 止 > 0, Tpa - 止, np.nan)
        出.append(pd.DataFrame(dict(段=段名, 档=档, 票=P["syms"][Ts], 信号日=idx[Ta - 1].date, 进场日=idx[Ta].date, 进场价=Tpa.round(4),
                                   止损=np.round(止, 4) if k > 0 else np.nan, 出场日=idx[np.minimum(Tb, len(idx) - 1)].date, 出场价=Tpb.round(4),
                                   出场方式=pd.Series(Ttyp).map({0: "收盘站上 5 日线或满 10 天，第二天开盘卖", 1: "盘中碰止损"}).to_numpy(),
                                   每笔占账户pct=(Tw * 100).round(2), 每笔赚pct=((Tpb / Tpa - 1) * 100).round(2),
                                   **({"R": R.round(2)} if k > 0 else {"R_假如止损放2倍ATR_只当参考": R.round(2)}))))
        print(段名, 档, len(Ts), flush=True)
X = pd.concat(出); X.to_csv(os.path.join(HERE, "out", "融1_逐笔.csv"), index=False, encoding="utf-8-sig"); print(len(X))
