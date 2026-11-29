# -*- coding: utf-8 -*-
"""防偷看：把数据切在某一根 1 小时线（和它所在那天的日线）为止重算一遍，切点之前每一根的四个标记（扳机 / 方向 / 位置 / 盈亏比）和这一段的编号
必须和用全部数据算出来的一模一样；有一根不一样就说明用到了还没收完的 K 线。抽 8 只票 × 每只 6 个切点 × 两套 × 小时线版、日线版。"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 小时版_1129 as K
CACHE = os.environ.get("XING_CACHE", "/tmp/w")
W = pd.read_parquet(os.path.join(CACHE, "股票日线_一.parquet")); MK = pd.read_parquet(os.path.join(CACHE, "股票掩膜_一.parquet"))
syms = [s for s in pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), columns=["symbol"]).symbol.unique() if s in W["close"].columns]
rng = np.random.default_rng(581); pick = list(rng.choice(syms, 8, replace=False))
H = pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), filters=[("symbol", "in", pick)])
bad = 0; checked = 0
for s in pick:
    Dd = pd.DataFrame({f: W[f][s] for f in ("open", "high", "low", "close", "volume")}).astype(float).dropna(subset=["close"])
    h = H[H.symbol == s].sort_values("t").reset_index(drop=True); days = MK.index[MK[s]]
    for 套 in (0, 1):
        for dv in (False, True):
            F = K.跑一只(h, Dd, days, 套, 日线版=dv)
            if F is None: continue
            F = F.set_index("进")
            n = len(Dd) if dv else len(h)
            for cut in rng.integers(n // 3, n - 5, 6):
                if dv:
                    Dc = Dd.iloc[:cut + 1]; C = K.跑一只(None, Dc, days, 套, 日线版=True)
                else:
                    hc = h.iloc[:cut + 1]; dlast = hc.t.iloc[-1].normalize(); C = K.跑一只(hc, Dd.loc[:dlast], days, 套)
                if C is None: continue
                C = C.set_index("进"); common = C.index.intersection(F.index[F.index <= cut])
                miss = len(F.index[F.index <= cut].difference(C.index)) + len(C.index.difference(F.index))
                diff = (C.loc[common, ["扳", "向", "区", "比", "段号"]] != F.loc[common, ["扳", "向", "区", "比", "段号"]]).any(axis=1).sum()
                checked += len(common); bad += int(diff) + miss
                if diff or miss: print("不一致", s, 套, dv, cut, int(diff), miss)
print("核对了", checked, "根，不一致", bad)
