#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预备-盯盘 · 手册补档 · 查偷看（《1036》每一件第 4 条，照《786》的办法）。

大白话：把行情砍在某一天，重算这次新装的四样东西，砍点以前的每一个值应该一个不变：
  ① 温斯坦大盘开关（k = 1 / 4 / 8 周）  ② 每只票的 30 周均线（止损线）
  ③ 达瓦斯最近确认的箱底（止损线）      ④ 布林中轨「收盘站上中轨」（平一半的信号）、「收盘站上上轨」（清仓的信号）
砍点照《786》：2016-08-31（周三）、2018-12-24（周一）、2020-03-20（周五）。用 2015–2021 那段的环境（研发池 2,000 多只）。
砍点当天本身不比：周线在最后一天会被当成「这周走完了」（数据到头了），这是回测到头的写法，不是偷看；砍点以前的日子全比。
"""
import io, os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
os.environ.setdefault("XING_ROOT", ROOT); sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
import importlib.util
def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
lj = mod("lj", os.path.join(ROOT, "probe/联合_1122/联合回测_1122.py")); B, FIX = lj.装()
from engine import cache, data, pat6_ops
import 变体_1211 as V
END = "2021-12-31"
FULL = {k: v.loc[:END] for k, v in cache._PANEL.items()}
hold = json.load(io.open(B.HOLD, encoding="utf-8")); dev = [s for s in hold["研发池名单"] if s in FULL["close"].columns]
SPY = data.load_benchmark("SPY")["close"].astype(float).loc[:END]


def 算(cut=None):
    cache._PANEL = {k: (v.loc[:cut] if cut else v) for k, v in FULL.items()}
    pat6_ops._CACHE.clear()
    c = cache.field("close", dev).astype(float); idx = c.index
    spy = SPY.loc[:cut] if cut else SPY
    out = {}
    for k in (1, 4, 8):
        out[f"大盘{k}周"] = pd.DataFrame(V.大盘第二阶段(spy, idx, k)[:, None], index=idx)
    ma, *_ = V.周均线(c.to_numpy(), idx, 30); out["30周线"] = pd.DataFrame(ma, index=idx, columns=dev)
    out["箱底"] = V.最近箱底(dev).reindex(index=idx, columns=dev)
    mid, up, *_ = pat6_ops.bollinger(20, 2.0, dev)
    out["站上中轨"] = (c > mid); out["站上上轨"] = (c > up)
    return out


full = 算()
res = {}
for cut in ("2016-08-31", "2018-12-24", "2020-03-20"):
    t = 算(cut); r = {}
    for k in full:
        a = full[k].loc[: pd.Timestamp(cut) - pd.Timedelta(days=1)]; b = t[k].loc[a.index]
        A = a.to_numpy(dtype=float); Bv = b.to_numpy(dtype=float)
        same = (np.isclose(A, Bv, rtol=0, atol=1e-9) | (np.isnan(A) & np.isnan(Bv)))
        r[k] = {"比了几格": int(same.size), "不一样的格": int((~same).sum())}
    res[cut] = r; print(cut, r, flush=True)
json.dump(res, io.open(os.path.join(HERE, "查偷看_结果_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
