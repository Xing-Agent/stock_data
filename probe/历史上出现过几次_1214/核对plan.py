"""抽 400 个（票, 日）把 回放.py 的计划() 和 skills_v2 里真的 plan() 逐项比。"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/stock_data/skills_v2/xing-ta-master/scripts"); import key_levels as K
import 回放 as R
z = np.load("/home/claude/stock_data/probe/大盘强弱换尺子_1201/数_二.npz", allow_pickle=True); idx = pd.to_datetime(z["idx"])
rng = np.random.default_rng(0); bad = 0; n = 0
for _ in range(400):
    j = int(rng.integers(z["C"].shape[1])); O, H, L, C = (z[k][:, j].astype(float) for k in ("O", "H", "L", "C"))
    t = int(rng.integers(300, len(C) - 1)); ws = t - 239
    if not np.isfinite(C[ws:t + 1]).all() or not np.isfinite(H[ws:t+1]).all() or not np.isfinite(L[ws:t+1]).all(): continue
    bars = [dict(date=str(idx[i].date()), open=O[i], high=H[i], low=L[i], close=C[i]) for i in range(ws, t + 1)]
    a = K.atr(bars); pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    hs, ls = R.摆动(H, L); hi = np.flatnonzero(hs); li = np.flatnonzero(ls)
    hsi = hi[(hi >= ws + 5) & (hi <= t - 5)]; lsi = li[(li >= ws + 5) & (li <= t - 5)]
    for side in ("long", "short"):
        P = K.plan(bars, side, a, {}); p = R.计划(side, t, ws, H, L, C, TR, hsi, lsi, a); n += 1
        if "error" in P:
            if p is not None: bad += 1; print("err mismatch", j, t, side)
            continue
        okP = P["这一段的状态"].startswith("有效")
        diff = [p is None, okP != p["ok"], abs(P["等待区"]["近的一头"] - p["near"]) > .011, abs(P["暂定止损"] - p["stop"]) > .011, abs(P["第一目标（这一段的终点）"] - p["t1"]) > .011, P["这一段走得强不强"] != p["grade"]] if p else [True]
        if any(diff): bad += 1; print("mismatch", j, t, side, diff, P["这一段走得强不强"], p and p["grade"], P["这一段的幅度是几倍ATR"], p and round(p["mult"], 1))
print("比了", n, "对不上", bad)
