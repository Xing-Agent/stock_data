"""《1544》第一件：突破打法整套测（跑批-3，报告 1600）。规则照 probe/解耦_1221/shared/key_levels.py 的 _breakout（1362~1411 行），只用日线：
  某天收盘后给计划（只看当天及以前）：a = 14 天 ATR（240 根窗口，和卡一样）；上方阻力 = 近 240 根里左右各 5 根的摆动高点按 0.5ATR 并档、高于现价的，取最近 4 档（卡里只给 4 档）；
  突破位 = 离现价 ≥ k·ATR 的第一档（k = 0.5 / 1 / 1.5，卡里是 1）；没有就用一年内最高（高于现价才算）；再没有用最远那档。
  突破位离现价不到 k·ATR 时，突破那天的量要大于前 20 天均量。
  第一目标 = 再上面一档、高出突破位 1ATR 以上的阻力；没有就用突破位 + 2ATR。止损在第二步按 s·ATR 算。
  计划给出后冻住，20 个交易日内哪天收盘站上突破位 = 突破日 b，第二天开盘买（第一半 / 一次上满）。
  「回踩不破」：进场后 10 个交易日内，某天最低 ≤ 突破位且收盘 ≥ 突破位，第二天开盘加（另一半）；在这之前收盘跌回突破位下面算「破了」，不加。
  同一只票一次只挂一个计划：计划 20 天没突破作废，或突破后 20 个交易日，才给下一个。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); import 回放 as R
NWIN, SW = 240, 5

_缓 = {}
def _数(段):
    if 段 not in _缓:
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        _缓[段] = dict(O=z["O"], H=z["H"], L=z["L"], C=z["C"], M=z["M"], idx=pd.to_datetime(z["idx"]), V=np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"])
    return _缓[段]

def 一只(args):
    段, j = args; out = []
    for k in (0.5, 1.0, 1.5): out += 一只k(段, j, k)
    return out

def 一只k(段, j, k):
    z = _数(段)
    O, H, L, C = (z[x][:, j].astype(float) for x in ("O", "H", "L", "C")); Mk = z["M"][:, j]; idx = z["idx"]
    V = z["V"][:, j].astype(float)
    a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); 段内 = np.asarray(idx >= a0)
    fin = np.isfinite(C) & np.isfinite(H) & np.isfinite(L) & np.isfinite(O)
    if fin.sum() < 300: return []
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    VA = pd.Series(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
    hs, _ = R.摆动(np.where(fin, H, -np.inf), np.where(fin, L, np.inf)); hidx = np.flatnonzero(hs)
    out = []; T = len(C); nxt_ok = 0
    for t in np.flatnonzero(段内):
        if t < nxt_ok or not Mk[t] or not fin[t]: continue
        ws = t - NWIN + 1
        if ws < 0 or not fin[ws:t + 1].all() or t + 2 >= T: continue
        a = TR[t - 13:t + 1].mean(); last = C[t]
        if not (a > 0): continue
        hsi = hidx[(hidx >= ws + SW) & (hidx <= t - SW)]
        res = sorted(v for v, c, i in R.并档([(i, H[i]) for i in hsi], .5 * a) if v > last)[:4]
        yh = H[max(0, t - 251):t + 1].max()
        far = [x for x in res if x >= last + k * a]
        if far: lvl = far[0]
        elif yh > last: lvl = yh
        elif res: lvl = res[-1]
        else: continue
        if lvl <= last: continue
        near = lvl < last + k * a
        nx = next((x for x in res if x > lvl + a), None); tgt = nx if nx is not None else lvl + 2 * a
        b = -1
        for d in range(t + 1, min(T - 1, t + 21)):
            if not fin[d]: continue
            if C[d] > lvl and (not near or (np.isfinite(VA[d]) and V[d] > VA[d])): b = d; break
        if b < 0:
            nxt_ok = t + 21; out.append((段, j, k, t, lvl, a, tgt, int(near), -1, -1, 0)); continue
        e = b + 1; r = -1; 破 = 0
        for d in range(e, min(T - 1, e + 10)):
            if not fin[d]: continue
            if L[d] <= lvl and C[d] >= lvl: r = d; break
            if C[d] < lvl: 破 = 1; break
        out.append((段, j, k, t, lvl, a, tgt, int(near), b, r, 破)); nxt_ok = b + 21
    return out

if __name__ == "__main__":
    jobs = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        js = [j for j in range(z["C"].shape[1]) if z["M"][:, j].any()]
        jobs += [(段, j) for j in js]
    A = []
    with Pool(2) as pl:
        for i, o in enumerate(pl.imap_unordered(一只, jobs, chunksize=50)):
            A += o
            if i % 500 == 0: print(i, len(jobs), len(A), flush=True)
    pd.DataFrame(A, columns=["段", "j", "k", "t", "突破位", "a", "第一目标", "离得近要放量", "突破日", "回踩日", "回踩前破了"]).to_parquet(os.path.join(HERE, "突破计划.parquet"), index=False)
    print("done", len(A))
