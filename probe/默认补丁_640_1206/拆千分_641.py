# -*- coding: utf-8 -*-
"""《641》③ 跌穿 0.1% 那档为什么在 2015–2021 少了 5 个点：老算法成交、0.1% 那档没成交或推后成交的单子，原来每笔多少；按跌穿深度分档的每笔 R。"""
import os, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("门", os.path.join(HERE, "成交门槛_641_1206.py")); 门 = importlib.util.module_from_spec(sp); sp.loader.exec_module(门)
补 = 门.补; rows = []; 深 = []
for 段 in ("一", "二"):
    z = np.load(os.path.join(补.D, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}; idx = 数["idx"].astype("datetime64[D]"); 数["idxD"] = idx
    H, L, C = 数["H"], 数["L"], 数["C"]; pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]]); tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); 数["ATR20"] = pd.DataFrame(tr).rolling(20, min_periods=20).mean().to_numpy()
    数["F"] = np.ones(C.shape)
    ev = pd.read_parquet(os.path.join(补.D, f"突破_{段}.parquet")).reset_index(drop=True); 强 = ev.强_老.to_numpy() <= 0.2; JJ = ev.j.to_numpy(np.int64)
    a, ka, la = 门.造单门槛(数, ev, "老"); b, kb, lb = 门.造单门槛(数, ev, "千")
    Ra, _, _ = 补.B.单笔(*a[:4], a[5] & 强); Rb, _, _ = 补.B.单笔(*b[:4], b[5] & 强)
    ok = a[5] & 强 & np.isfinite(la); 同 = ok & b[5] & (ka == kb); 变 = ok & ~同
    段名 = "2005-2014" if 段 == "一" else "2015-2021"
    rows.append(dict(段=段名, 老算法挂单成交=int(ok.sum()), 同一天成交=int(同.sum()), 没成交或推后=int(变.sum()), 这些原来每笔R=round(float(np.nanmean(Ra[变])), 3), 这些在千分档每笔R=round(float(np.nanmean(Rb[变 & b[5]])), 3), 其中赚3R以上的=int((Ra[变] >= 3).sum())))
    for q in np.flatnonzero(ok):
        k = ka[q]; j = JJ[q]; p = (la[q] - min(L[k, j], 数["O"][k, j] if np.isfinite(数["O"][k, j]) else L[k, j])) / la[q]; 深.append(dict(段=段名, 跌穿=p, R=Ra[q]))
D_ = pd.DataFrame(深); D_["档"] = pd.cut(D_.跌穿, [-1, 0.0005, 0.001, 0.003, 0.01, 0.03, 1], labels=["< 0.05%", "0.05~0.1%", "0.1~0.3%", "0.3~1%", "1~3%", "> 3%"])
g = D_.groupby(["段", "档"], observed=True).R.agg(笔数="size", 每笔R="mean", 赚3R以上=lambda x: int((x >= 3).sum())).round(3).reset_index()
pd.DataFrame(rows).to_csv(os.path.join(HERE, "out", "表_641_千分拆开.csv"), index=False, encoding="utf-8-sig"); g.to_csv(os.path.join(HERE, "out", "表_641_跌穿深度.csv"), index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).to_string()); print(g.to_string())
