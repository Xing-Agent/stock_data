# -*- coding: utf-8 -*-
"""《858》第二步第 2 项之一：「1.5R 平一半、剩下挪到成本」（《541》出场 A），2005–2014，旧池 / 新池并排（丁 · 2026-11-29）

大白话：原封不动执行 probe/止损进场出场_1128/止损进场出场_1128.py 的主程序（强趋势个股回踩 20 日线进场，出场 A / B / C，
随机进场 20 次对照），只把它的 读() 换掉：
  旧 = 原面板 + 原排名表；新 = 补了退市股的面板 + 新排名表。两边都截到 2014-12-31。
★ 票的范围两边都改成「留出池以外的全部」。《541》原来只用了 2015 年研发池名单里的票 —— 2015 年以前就退市的公司一只都不在里面，
  这本身就是这一单要补的那种缺口，所以旧池这里也放开，好让新旧之差只来自补进来的退市股。《541》原来的数作为第三列附上。
用法：python3 出场ABC_两个池_1129.py 旧|新
"""
import os, sys, io, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
池 = sys.argv[1]
src = io.open(os.path.join(ROOT, "probe/止损进场出场_1128/止损进场出场_1128.py"), encoding="utf-8").read()
head, main = src.split('if __name__ == "__main__":')
g = {"__file__": os.path.join(ROOT, "probe/止损进场出场_1128/止损进场出场_1128.py"), "__name__": "M541"}
exec(compile(head, "M541", "exec"), g)
OUT = os.path.join(HERE, "out_三条规矩", f"出场ABC_{池}"); os.makedirs(OUT, exist_ok=True)
PAN = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet") if 池 == "旧" else os.path.join(HERE, "面板_补退市_1129.parquet")
RANK = os.path.join(ROOT, "probe/并池2004_1107/pool_MERGED2004_ALL_1107.csv") if 池 == "旧" else os.path.join(HERE, "排名表_补退市_1129.csv")


def 读():
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); hs = set(hold["留出池名单"])
    pool = pd.read_csv(RANK, usecols=["year", "symbol"]); pool = pool[(pool.year >= 2005) & (pool.year <= 2014) & ~pool.symbol.isin(hs)]
    yrs = pool.groupby("symbol").year.apply(set).to_dict(); syms = set(yrs)
    sys.path.insert(0, HERE); import 环境2004补退市_1129 as E
    P = E.读面板(PAN)                                   # 省内存的读法，数值不变
    W = pd.concat({f: P[f].loc[:"2014-12-31", [c for c in P[f].columns if c in syms]].astype("float32") for f in ("open", "high", "low", "close")}, axis=1); del P
    spx = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数长历史_1123/标普500指数_日线.csv"))
    dc = [c for c in spx.columns if "date" in c.lower() or "日期" in c][0]; cc = [c for c in spx.columns if c.lower() in ("close", "收盘", "adj_close")][0]
    spx = spx.set_index(pd.to_datetime(spx[dc]))[cc].astype(float).sort_index(); m200 = spx.rolling(200).mean(); m50 = spx.rolling(50).mean()
    熊 = ((spx < m200) & (m50 < m200)).reindex(W.index).ffill().fillna(False).to_numpy()
    return W, yrs, 熊


g["读"] = 读; g["OUT"] = OUT; sys.argv = [sys.argv[0]]
exec(compile("if True:" + main, "M541main", "exec"), g)
