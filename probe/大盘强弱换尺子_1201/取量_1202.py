# -*- coding: utf-8 -*-
"""《812》备数：补一份成交量（和 数_{段}.npz 同一批票、同一批日子），给「晚期放天量」用。用法：python3 取量_1202.py 一|二"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
段 = sys.argv[1]; z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); syms = list(z["syms"]); idx = z["idx"]
P = E.读面板(E.路["新"]["面板"] if 段 == "一" else os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet"))
v = P["volume"]; v.index = v.index.values.astype("datetime64[D]").astype(str); v = v.reindex(index=idx, columns=syms)
np.savez_compressed(os.path.join(HERE, f"量_{段}.npz"), V=v.to_numpy(np.float32)); print(段, v.shape, float(np.isfinite(v.to_numpy()).mean()))
