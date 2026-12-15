"""《1230》头一条：进场位是不是找得太远。在《1116》框架上并排四种等待区（只在 plan() 判这一段涨势「有效」时才挂，同一段只进一次）：
  现行   这一段回踩 0.5～0.618，止损 0.618 下 0.5ATR，第一目标 = 这一段高点；
  ①近5天 只用最近 5 个交易日里那一小段涨势（5 天里的最低点 → 它之后的最高点，至少 1 个 ATR）画 0.5～0.618，止损 0.618 下 0.5ATR，第一目标 = 那 5 天的高点；
  ②突破位 这一段里最近一次被收盘站上的摆动高点（突破位）上下 0.5ATR，止损 = 突破位下 1ATR，第一目标 = 这一段高点；现价要在突破位 + 0.5ATR 上面才挂；
  ③收窄   这一段回踩 0.382～0.5，止损 0.5 下 0.5ATR，第一目标 = 这一段高点。
每天收盘按当天的 K 线重算各自的等待区，第二天用前一天的区。记：第 0 层（第一次碰到近的一头）、第 1 层信号日（和《1116》同一套形态、振幅 ≥ 0.5ATR 先放宽）、
每段第一天「收盘到近的一头隔几个 ATR」和这一段有没有碰到。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); import 回放 as R
NWIN, SW = 240, 5; 种 = ("现行", "①近5天", "②突破位", "③收窄")

def 区(v, p, t, H, L, C, hsi, a):
    sv, ev, si, ei = p["sv"], p["ev"], p["si"], p["ei"]; rng = ev - sv; lv = lambda f: ev - f * rng
    if v == "现行": return lv(.5), lv(.618), lv(.618) - .5 * a, ev
    if v == "③收窄": return lv(.382), lv(.5), lv(.5) - .5 * a, ev
    if v == "①近5天":
        i0 = t - 4 + int(np.argmin(L[t - 4:t + 1])); hi = H[i0:t + 1].max(); r5 = hi - L[i0]
        if r5 < a or H[i0:t + 1].argmax() == 0: return None
        far = hi - .618 * r5; return hi - .5 * r5, far, far - .5 * a, hi
    if v == "②突破位":
        best = None
        for k in hsi:
            if si <= k < ei and C[k + 1:t + 1].max() > H[k]: best = k
        if best is None: return None
        lvl = H[best]
        if C[t] <= lvl + .5 * a: return None
        return lvl + .5 * a, lvl - .5 * a, lvl - a, ev

def 一只(args):
    段, j = args
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
    O, H, L, C = (z[k][:, j].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"][:, j]; idx = pd.to_datetime(z["idx"])
    V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"][:, j].astype(float)
    a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); 段内 = np.asarray(idx >= a0)
    fin = np.isfinite(C) & np.isfinite(H) & np.isfinite(L) & np.isfinite(O)
    if fin.sum() < 300: return [], [], []
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    ATR = pd.Series(TR).rolling(14).mean().to_numpy(); VA = pd.Series(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
    hs, ls = R.摆动(np.where(fin, H, -np.inf), np.where(fin, L, np.inf)); hidx = np.flatnonzero(hs); lidx = np.flatnonzero(ls)
    leg = None; done = set(); L0 = []; S1 = []; 段表 = []
    def 结束():
        nonlocal leg
        for v in 种: 段表.append((段, j, leg["si"], leg["t0"], v, leg["距"][v], int(leg["碰"][v])))
        done.add(leg["si"]); leg = None
    for t in np.flatnonzero(段内):
        if leg is not None and fin[t]:
            for v in 种:
                zz = leg["区"].get(v)
                if zz is None: continue
                near, far, S, T1 = zz; a = leg["a"]
                if not leg["碰"][v] and L[t] <= near:
                    leg["碰"][v] = True; L0.append((段, j, leg["si"], v, leg["t0"], t, min(O[t], near), S, T1, a))
                rg = H[t] - L[t]
                if L[t] <= near and L[t] >= far - .25 * a and C[t] >= far and rg >= .5 * a and t + 1 < len(C) and fin[t + 1]:
                    p1 = (min(O[t], C[t]) - L[t]) >= .45 * rg and (C[t] - L[t]) >= .45 * rg
                    p2 = C[t] > O[t] and (H[t] - C[t]) <= .25 * rg and C[t] > C[t - 1]
                    p3 = C[t] > O[t] and H[t] <= H[t - 1] and L[t] >= L[t - 1] and V[t] < V[t - 1]
                    if p1 or p2 or p3:
                        ei = leg["ei"]; si = leg["si"]
                        dd = [(C[d - 1] - C[d]) / ATR[d - 1] for d in range(ei + 1, t + 1) if ATR[d - 1] > 0]
                        vd = [(C[d] < C[d - 1]) and np.isfinite(VA[d]) and V[d] > 1.5 * VA[d] for d in range(ei + 1, t + 1)]
                        S1.append((段, j, si, v, leg["t0"], t, a, H[t], O[t + 1], H[t + 1], L[t + 1], S, T1, rg / a, max(dd) if dd else 0.0,
                                   int(any(vd[k] and vd[k + 1] for k in range(len(vd) - 1))), (t - ei) / max(ei - si, 1)))
        ws = t - NWIN + 1; p = None
        if ws >= 0 and fin[ws:t + 1].all():
            a = TR[t - 13:t + 1].mean()
            if a > 0:
                hsi = hidx[(hidx >= ws + SW) & (hidx <= t - SW)]; lsi = lidx[(lidx >= ws + SW) & (lidx <= t - SW)]
                p = R.计划("long", t, ws, H, L, C, TR, hsi, lsi, a)
        good = p is not None and p["ok"]
        if leg is not None:
            if good and p["si"] == leg["si"]:
                leg["天"] += 1
                if leg["天"] > 60: 结束()
            else: 结束()
        new = False
        if leg is None and good and Mk[t] and np.isfinite(C[t]) and p["si"] not in done:
            leg = dict(si=p["si"], t0=t, 天=0, 碰={v: False for v in 种}, 距={v: np.nan for v in 种}); new = True
        if leg is not None and good and p["si"] == leg["si"]:
            leg["a"] = a; leg["ei"] = p["ei"]; leg["区"] = {}
            for v in 种:
                zz = 区(v, p, t, H, L, C, hsi, a); leg["区"][v] = zz
                if zz is not None and np.isnan(leg["距"][v]): leg["距"][v] = max(0.0, (C[t] - zz[0]) / a) if new or True else np.nan
    if leg is not None: 结束()
    return L0, S1, 段表

if __name__ == "__main__":
    jobs = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        jobs += [(段, j) for j in range(z["C"].shape[1]) if z["M"][:, j].any()]
    A, B, Cc = [], [], []
    with Pool(2) as pl:
        for i, (o, s, d) in enumerate(pl.imap_unordered(一只, jobs, chunksize=8)):
            A += o; B += s; Cc += d
            if i % 500 == 0: print(i, len(jobs), len(A), len(B), flush=True)
    pd.DataFrame(A, columns=["段", "j", "si", "种", "t0", "碰到日", "进场价", "止损价", "第一目标价", "a"]).to_parquet(os.path.join(HERE, "第0层_碰到.parquet"), index=False)
    pd.DataFrame(B, columns=["段", "j", "si", "种", "t0", "T", "a", "H_T", "O_次日", "H_次日", "L_次日", "止损价", "第一目标价", "振幅倍ATR",
                             "回踩最大单日跌幅倍ATR", "连两天放量跌", "回踩天数比"]).to_parquet(os.path.join(HERE, "第1层_信号日.parquet"), index=False)
    pd.DataFrame(Cc, columns=["段", "j", "si", "t0", "种", "第一次挂时收盘到近的一头几个ATR", "碰到过"]).to_parquet(os.path.join(HERE, "每段.parquet"), index=False)
    print("done", len(A), len(B), len(Cc))
