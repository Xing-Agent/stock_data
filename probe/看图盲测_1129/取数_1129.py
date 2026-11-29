# -*- coding: utf-8 -*-
"""《855》看图盲测 · 取数：研发池个股日线（修接缝版并池2004面板 + 按表折算），切到 2021-12-31 为止，存本地缓存（不入库）。
取法照 probe/做多组合乙_1128/取数_1128.py 的段二，只把结束日从 2014-12-31 挪到 2021-12-31。
2022 年以后的美股行情在内存里就切掉，后面的脚本读不到。留出池不进。engine/ 不改。"""
import os, sys
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.environ.get("XING_CACHE", "/tmp/w")
封存 = pd.Timestamp("2021-12-31")
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "probe/两段时间_1120"))
import 环境2004_1120 as ENV
ENV.END = "2021-12-31"
env = ENV.install(只留测试期=True)
from engine import cache
P = cache._PANEL
drop = set(env["拿掉"]); dev = [s for s in env["dev"] if s not in drop]
cols = [s for s in dev if s in P["close"].columns]
D = {f: P[f][cols].loc[:封存].astype("float32") for f in ("open", "high", "low", "close", "volume")}
W = pd.concat(D, axis=1)
assert W.index.max() <= 封存
W.to_parquet(os.path.join(OUT, "盲测_日线.parquet"))
print("票", len(cols), "天", W.index[0].date(), W.index[-1].date(), "留出池", len(env["留出池"]), "拿掉", len(drop))
