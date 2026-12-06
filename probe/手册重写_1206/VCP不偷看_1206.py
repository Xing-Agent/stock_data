# -*- coding: utf-8 -*-
"""技-5（米奈尔维尼 VCP）的「不偷看」写法 —— 在本进程里替换 engine.matrices.vcp_matrices，engine/ 文件一个字节不改。

查出来的问题（《786》开头）：引擎里认「收缩」时，先把所有分型高点、低点排成高低交替的一串，
  同类挨着的只留更极端的那个——这一步会被后来出现的高点、低点改写。于是第 k 天的「VCP 门开没开」
  用到了第 k 天以后才出现的高低点。实测把行情砍在某一天，砍点前 1~11 个交易日的买入信号会变。
改法：每一天只用「到这一天为止已经确认了的」分型点（分型点在它之后第 2 根 K 线收盘才算确认），
  算出来的门和「把行情砍在这一天、再用原来的算法算」完全一样。
用法：import VCP不偷看_1206 as V; V.install()   （在 matrices.build 之前）
"""
import numpy as np, pandas as pd

回看 = 260   # 只用最近 260 个交易日里的分型点重算（基底最长 65 天，留足余量）

def install():
    from engine import matrices as M
    M._VCP_CACHE.clear()
    def vcp_matrices(params, symbols):
        p = dict(params or {})
        if p.get("forbid_atr_ratio") and p.get("range_metric", "").startswith("ATR"):
            raise ValueError("配置写了 forbid_atr_ratio 却又用 ATR 比值当振幅 —— 自相矛盾")
        key = ("不偷看", tuple(symbols), tuple(sorted((k, str(v)) for k, v in p.items())))
        if key in M._VCP_CACHE: return M._VCP_CACHE[key]
        hw = int(p.get("fractal_half_width", 2)); p.setdefault("fractal_half_width", hw)
        h = M.cache.field("high", symbols); l = M.cache.field("low", symbols); w = 2 * hw + 1
        is_h = (h == h.rolling(w, center=True, min_periods=w).max()) & h.notna()
        is_l = (l == l.rolling(w, center=True, min_periods=w).min()) & l.notna()
        ha, la = h.to_numpy(float), l.to_numpy(float); hb, lb = is_h.to_numpy(bool), is_l.to_numpy(bool)
        n = len(h); g = np.zeros((n, len(symbols)), dtype=bool); d = np.full((n, len(symbols)), np.nan)
        for j in range(len(symbols)):
            piv = np.flatnonzero(hb[:, j] | lb[:, j])
            if not len(piv): continue
            ev = np.unique(np.minimum(piv + hw, n - 1))          # 每个分型点被确认的那一天
            for a, E in enumerate(ev):
                E2 = ev[a + 1] if a + 1 < len(ev) else n          # 下一次有新分型点确认之前，这一串不变
                s0 = max(0, E - 回看)
                mh = hb[s0:E2, j].copy(); ml = lb[s0:E2, j].copy()
                conf = np.arange(s0, E2) + hw > E                 # 到 E 为止还没确认的分型点拿掉
                mh[conf] = False; ml[conf] = False
                gg, dd = M._vcp_one_symbol(ha[s0:E2, j], la[s0:E2, j], E2 - s0, mh, ml, p)
                g[E:E2, j] = gg[E - s0:]; d[E:E2, j] = dd[E - s0:]
        out = (pd.DataFrame(g, index=h.index, columns=h.columns), pd.DataFrame(d, index=h.index, columns=h.columns))
        M._VCP_CACHE[key] = out
        return out
    M.vcp_matrices = vcp_matrices
    return "VCP 已换成不偷看的写法"
