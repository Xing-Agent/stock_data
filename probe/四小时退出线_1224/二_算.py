"""《1571》近的退出线：4 小时图最近一个低点（左右各 n 根、之后没再跌破）往下让 k 个 4 小时 ATR，离现价至少 1 个日线 ATR；
没有就用日线低点（同样的 n、k，按日线 ATR）；再没有用 20 日线 − 0.5 日线 ATR。收盘跌破先卖一半，剩下照保护线（《1602》现行）。
n = 2 / 3 / 4，k = 0.25 / 0.5 / 1。另跑「日线版」：直接用日线低点（同样的 n、k），没有就用 20 日线 − 0.5ATR。
单子和口径接《1602》：等回踩真单进场后赚到 10% 以上、保护线离收盘超过 10% 的那天起。线每天收盘重算、只往上挪；今天收盘跌破昨天的线就在收盘卖一半。
随机：同一笔单，在起点到现行出场之间随便一天卖一半（×200），只在规则真的卖了的单子上比。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); FEE = 0.0005
NS = (2, 3, 4); KS = (0.25, 0.5, 1.0)

def 摆低(L, n):
    T = len(L); f = np.zeros(T, bool)
    for i in range(n, T - n):
        w = L[i - n:i + n + 1]
        if np.isfinite(L[i]) and L[i] == np.nanmin(w) and (L[i - n:i] > L[i]).all(): f[i] = True
    return f

def 找线(Lx, flag_idx, last, atr_x, k, 上限, 回看):
    """最近一个确认了、之后没再跌破的低点，线 = 低点 − k×atr_x，且线 ≤ 上限。没有返回 nan。"""
    cand = flag_idx[(flag_idx <= last - 0) & (flag_idx >= last - 回看)]
    for i in cand[::-1]:
        if i + 0 > last: continue
        if i < last and np.nanmin(Lx[i + 1:last + 1]) <= Lx[i]: continue
        ln = Lx[i] - k * atr_x
        if ln <= 上限: return ln
    return np.nan

_缓 = {}
def _数(码):
    if 码 not in _缓:
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{码}.npz", allow_pickle=True)
        idx = pd.to_datetime(z["idx"]); C = z["C"].astype(float); H = z["H"].astype(float); L = z["L"].astype(float)
        F = pd.read_parquet(os.path.join(HERE, f"四小时线_{码}.parquet")) if os.path.exists(os.path.join(HERE, f"四小时线_{码}.parquet")) else None
        _缓[码] = dict(idx=idx, C=C, H=H, L=L, syms=z["syms"], MA=pd.DataFrame(C).rolling(20).mean().to_numpy(), F=F.groupby("symbol") if F is not None else None)
    return _缓[码]

def 一只(args):
    码, j, rows = args; z = _数(码); idx, C, H, L, MA = z["idx"], z["C"][:, j], z["H"][:, j], z["L"][:, j], z["MA"][:, j]
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    ATR = pd.Series(TR).rolling(14, min_periods=10).mean().to_numpy()
    dflag = {n: np.flatnonzero(摆低(L, n)) for n in NS}
    sym = z["syms"][j]; f4 = None
    try: f4 = z["F"].get_group(sym) if z["F"] is not None else None
    except KeyError: f4 = None
    if f4 is not None and len(f4) > 30:
        d4 = idx.get_indexer(pd.to_datetime(f4.日.values)); ok = d4 >= 0; f4 = f4[ok]; d4 = d4[ok]
        L4 = f4.低.values.astype(float); H4 = f4.高.values.astype(float); C4 = f4.收.values.astype(float)
        pc4 = np.r_[C4[0], C4[:-1]]; TR4 = np.maximum.reduce([H4 - L4, np.abs(H4 - pc4), np.abs(L4 - pc4)]); A4 = pd.Series(TR4).rolling(14, min_periods=10).mean().to_numpy()
        last4 = np.full(len(idx), -1); np.maximum.at(last4, d4, np.arange(len(d4)))   # 每个交易日收盘时最后一根 4 小时线
        last4 = np.maximum.accumulate(last4)
        f4flag = {n: np.flatnonzero(摆低(L4, n)) for n in NS}
    out = []
    for r in rows:
        ts, ex = int(r["起点"]), int(r["现行出场"]); p0 = C[ts]; po = C[ex]; base = (po * (1 - FEE) - p0) / p0 * 100; pk = np.nanmax(C[ts:ex + 1])
        rec = dict(段=r["段"], j=j, 起点=ts, 现行出场=ex, 行情=r["行情"], 现行赚pct=base, 现行吐回pct=(pk - po) / pk * 100, 有4小时线=int(f4 is not None and len(f4) > 30))
        for 版 in ("4小时", "日线版"):
            for n in NS:
                for k in KS:
                    key = f"{版} n{n} k{k}"; line = -np.inf; h = -1; 来源 = {"4小时": 0, "日线": 0, "20日线": 0}
                    for d in range(ts, ex + 1):
                        if not np.isfinite(C[d]): continue
                        if d > ts and C[d] < line: h = d; break
                        a = ATR[d]; 上限 = C[d] - a; ln = np.nan
                        if 版 == "4小时" and f4 is not None and len(f4) > 30 and last4[d] >= 0:
                            l4 = last4[d]; ln = 找线(L4, f4flag[n][f4flag[n] <= l4 - n], l4, A4[l4], k, 上限, 120)
                            if np.isfinite(ln): 来源["4小时"] += 1
                        if not np.isfinite(ln):
                            ln = 找线(L, dflag[n][dflag[n] <= d - n], d, a, k, 上限, 120)
                            if np.isfinite(ln): 来源["日线"] += 1
                        if not np.isfinite(ln) and np.isfinite(MA[d]): ln = MA[d] - .5 * a; 来源["20日线"] += 1
                        if np.isfinite(ln): line = max(line, ln)
                    if h < 0 or h >= ex:
                        rec[key + "_触发"] = 0; rec[key + "_多赚pct"] = 0.0; rec[key + "_吐回pct"] = rec["现行吐回pct"]; rec[key + "_又创新高"] = np.nan; rec[key + "_卖日"] = -1
                    else:
                        v = (0.5 * C[h] * (1 - FEE) + 0.5 * po * (1 - FEE) - p0) / p0 * 100; pk_h = np.nanmax(C[ts:h + 1]); later = C[h + 1:min(len(C), h + 61)]
                        rec[key + "_触发"] = 1; rec[key + "_多赚pct"] = v - base; rec[key + "_吐回pct"] = 0.5 * (pk_h - C[h]) / pk_h * 100 + 0.5 * (pk - po) / pk * 100
                        rec[key + "_又创新高"] = float(np.nanmax(later) > pk_h) if np.isfinite(later).any() else np.nan; rec[key + "_卖日"] = h
                    rec[key + "_用4小时线的天数占比"] = 来源["4小时"] / max(1, sum(来源.values()))
        days = np.arange(ts + 1, ex); days = days[np.isfinite(C[days])] if len(days) else days
        rng = np.random.default_rng(15710 + j * 7 + ts)
        rec["随机200"] = (((0.5 * C[rng.choice(days, 200)] * (1 - FEE) + 0.5 * po * (1 - FEE) - p0) / p0 * 100) - base).tolist() if len(days) else None
        out.append(rec)
    return out

if __name__ == "__main__":
    D = pd.read_csv(f"{ROOT}/probe/近的退出线_1224/逐笔_退出线.csv")
    jobs = [({"2005–2014": "一", "2015–2021": "二"}[s], int(j), g.to_dict("records")) for (s, j), g in D.groupby(["段", "j"])]
    A = []
    with Pool(2) as pl:
        for i, o in enumerate(pl.imap_unordered(一只, jobs, chunksize=10)):
            A += o
            if i % 300 == 0: print(i, len(jobs), flush=True)
    pd.to_pickle(A, os.path.join(HERE, "逐笔.pkl")); print("done", len(A))
