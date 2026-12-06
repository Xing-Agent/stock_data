# -*- coding: utf-8 -*-
"""《640》① 穿透成交为什么掉这么多：把默认做法的成交按「穿透以后怎么样」分三类，看每类每笔 R。"""
import sys, os, numpy as np, pandas as pd
sys.argv = ["x"]; import importlib.util
sp = importlib.util.spec_from_file_location("补", os.path.join(os.path.dirname(os.path.abspath(__file__)), "默认补丁_640_1206.py")); 补 = importlib.util.module_from_spec(sp); sp.loader.exec_module(补)
rows = []
for 段 in ("一", "二"):
    z = np.load(os.path.join(补.D, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}; idx = 数["idx"].astype("datetime64[D]"); 数["idxD"] = idx; 数["V"] = np.load(os.path.join(补.D, f"量_{段}.npz"))["V"].astype(float)
    H, L, C = 数["H"], 数["L"], 数["C"]; pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]]); tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); 数["ATR20"] = pd.DataFrame(tr).rolling(20, min_periods=20).mean().to_numpy()
    fin = np.isfinite(C); 数["末"] = np.where(fin.any(0), C.shape[0] - 1 - np.argmax(fin[::-1], axis=0), -1)
    ev = pd.read_parquet(os.path.join(补.D, f"突破_{段}.parquet")).reset_index(drop=True); 强 = ev.强_老.to_numpy() <= 0.2
    for x in (0.10, 0.15, 0.25):
        b, _ = 补.造单补(数, ev, 0.0, 0, {}, False); p, _ = 补.造单补(数, ev, x, 0, {}, False)
        Rb, _, _ = 补.B.单笔(b[0], b[1], b[2], b[3], b[5] & 强); Rp, _, _ = 补.B.单笔(p[0], p[1], p[2], p[3], p[5] & 强)
        同 = (b[0][:, 0] == p[0][:, 0]) & b[5] & p[5] & 强; 没 = b[5] & ~p[5] & 强; 后 = b[5] & p[5] & 强 & (p[0][:, 0] > b[0][:, 0])
        rows.append(dict(段="2005-2014" if 段 == "一" else "2015-2021", 档=x, 同一天成交=int(同.sum()), 同一天_原来每笔R=round(np.nanmean(Rb[同]), 3), 同一天_穿透后每笔R=round(np.nanmean(Rp[同]), 3),
                         穿透下没成交=int(没.sum()), 没成交的那些原来每笔R=round(np.nanmean(Rb[没]), 3), 推到后面才成交=int(后.sum()), 推后的原来每笔R=round(np.nanmean(Rb[后]), 3), 推后的穿透后每笔R=round(np.nanmean(Rp[后]), 3)))
d = pd.DataFrame(rows); d.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "表_640_穿透拆开.csv"), index=False, encoding="utf-8-sig"); print(d.to_string())
