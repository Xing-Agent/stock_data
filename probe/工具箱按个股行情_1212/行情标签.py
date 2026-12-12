"""这只票自己在涨、在跌、还是横盘（《1051》）。三种定义，都只用信号那天收盘及以前的数：
  周线30（主）：上一根已经走完的周线，30 周均线向上（比再前一周高）且信号日收盘在它上方 = 涨；向下且在下方 = 跌；其余 = 横盘。
  日线150（相邻档一）：150 日线比 10 天前高且收盘在上方 = 涨；比 10 天前低且在下方 = 跌；其余 = 横盘。
  摆动（相邻档二）：最近两个摆动高点、两个摆动低点（左右各 5 根，确认要等右边 5 根走完）都在抬高 = 涨；都在降低 = 跌；其余 = 横盘。
返回 int8 矩阵：1 涨、-1 跌、0 横盘、-9 数据不够。"""
import numpy as np, pandas as pd
from numba import njit

def 周线30(C, idx):
    df = pd.DataFrame(C, index=pd.to_datetime(idx)); wk = df.index.to_period("W-FRI")
    W = df.groupby(wk).last(); ma = W.rolling(30, min_periods=30).mean(); up = ma > ma.shift(1); dn = ma < ma.shift(1)
    # 每一天对应「上一根已经走完的周」
    pos = W.index.get_indexer(wk) - 1
    ok = pos >= 0; p = np.where(ok, pos, 0)
    M = ma.to_numpy()[p]; U = up.to_numpy()[p]; Dn = dn.to_numpy()[p]
    out = np.full(C.shape, -9, np.int8); val = ok[:, None] & np.isfinite(M) & np.isfinite(C)
    out[val] = 0; out[val & U & (C > M)] = 1; out[val & Dn & (C < M)] = -1
    return out

def 日线150(C):
    df = pd.DataFrame(C); ma = df.rolling(150, min_periods=150).mean().to_numpy(); ma10 = np.vstack([np.full((10, C.shape[1]), np.nan), ma[:-10]])
    out = np.full(C.shape, -9, np.int8); val = np.isfinite(ma) & np.isfinite(ma10) & np.isfinite(C)
    out[val] = 0; out[val & (ma > ma10) & (C > ma)] = 1; out[val & (ma < ma10) & (C < ma)] = -1
    return out

@njit(cache=True)
def _摆动(H, L, k):
    T, N = H.shape; out = np.full((T, N), -9, np.int8)
    for j in range(N):
        h1 = h2 = l1 = l2 = np.nan
        for t in range(T):
            c = t - k                                       # 到第 t 天，能确认的是 t-k 那根是不是摆动点
            if c - k >= 0:
                isH = True; isL = True; hc = H[c, j]; lc = L[c, j]
                if not (hc == hc and lc == lc): isH = False; isL = False
                for u in range(c - k, c + k + 1):
                    if u == c: continue
                    if not (H[u, j] < hc): isH = False
                    if not (L[u, j] > lc): isL = False
                if isH: h2 = h1; h1 = hc
                if isL: l2 = l1; l1 = lc
            if h2 == h2 and l2 == l2:
                if h1 > h2 and l1 > l2: out[t, j] = 1
                elif h1 < h2 and l1 < l2: out[t, j] = -1
                else: out[t, j] = 0
    return out

def 摆动(H, L, k=5): return _摆动(np.ascontiguousarray(H, dtype=np.float64), np.ascontiguousarray(L, dtype=np.float64), k)

def 全部(H, L, C, idx):
    return {"周线30": 周线30(C, idx), "日线150": 日线150(C), "摆动": 摆动(H, L)}

名 = {1: "涨", -1: "跌", 0: "横盘"}
