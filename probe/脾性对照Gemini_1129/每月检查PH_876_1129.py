# -*- coding: utf-8 -*-
"""《876》第 4 条：《801》的「历史还管不管用」每月检查（Page-Hinkley 累计偏差），先改错再定门槛，再和《653》的判法比谁猜得准。引擎外。
改的错（《803》第 4 条）：
  ① 原代码把窗口限成最近 35 次以后，又拿「窗口起点 > 上次变点」判「刚变」→ 窗口一往前滑就判刚变。改成：这个月真的检出变点、或者触发了波动率截断、或者上次变点以后还没攒够 15 次，才判「刚变」。
  ② 「≥ 20 次」和「15~19 次」两个分支一样，合并。
第一部分（模拟，知道真相）：门槛 × 原比例 → 没变的时候 35 次以内误报的比例、变了以后平均几次报警。基准比例用前 15 次估（和伪代码一样是估出来的，不是真值）。
第二部分（真数据）：6 种习惯，每只票每个月跑一遍改好的检查（变点位置一个月一个月接着传），猜「m 月起 3 个月」的平均，和《653》写法（BP：12 个月、k=50、成交额三档）、Gemini 第一版（BG）在同一批票月上比猜错多少。
  波动率截断用的 ATR% 拿「事件那个月上个月底的 ATR÷股价」代替（事件表里没存当天的）。同类均值 = 同一波动十分位所有票过去 12 个月事件合起来的平均。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out", "PH"); os.makedirs(OUT, exist_ok=True)


@njit(cache=True)
def 检查(v, ap, peer, is_bin, last_cp, lam, dl, 截=True):
    """改好的《801》run_monthly_habit_check。返回 (状态 0管用/1刚变（检出变点或变点后不满 15 次）/3刚变（只因波动率截断）/2不稳, 用的值, 新的变点位置, 这次检出没有)。截=False 关掉波动率截断。"""
    n = len(v)
    if n < 12: return 2, peer, last_cp, False
    cur = (ap[n - 1] + ap[n - 2] + ap[n - 3]) / 3.0; vs = last_cp; cut = False
    for i in range(n - 1, last_cp - 1, -1):
        if not 截: break
        r = ap[i] / (cur + 1e-8)
        if r > 1.5 or r < 1 / 1.5:
            vs = i + 1; cut = True; break
    vs = max(vs, n - 35); m = n - vs; det = False
    if m >= 12:
        sp = max(6, m // 2); u = 0.0; lo = 0.0; cp = -1
        if is_bin:
            p0 = v[vs:vs + sp].mean()
            for j in range(vs + sp, n):
                u = max(0.0, u + (v[j] - p0 - dl)); lo = max(0.0, lo + (p0 - v[j] - dl))
                if max(u, lo) > lam: cp = j; break
        else:
            b = v[vs:vs + sp]; md = np.median(b); mad = np.median(np.abs(b - md)) * 1.4826 + 1e-6
            for j in range(vs + sp, n):
                z = min(3.0, max(-3.0, (v[j] - md) / mad)); u = max(0.0, u + (z - dl)); lo = max(0.0, lo + (-z - dl))
                if max(u, lo) > lam: cp = j; break
        if cp >= 0: vs = cp; last_cp = cp; det = True; m = n - vs
    if m == 0: return 1, peer, last_cp, det
    w = np.exp(-np.log(2.0) * np.arange(m - 1, -1, -1) / 15.0); w /= w.sum(); own = (v[vs:] * w).sum()
    if (not is_bin) and m >= 8:
        x = v[vs:]
        if x.std() / (abs(x.mean()) + 1e-6) > 1.8: return 2, peer, last_cp, det
    act = (m * own + 12.0 * peer) / (m + 12.0)
    if det or (last_cp > 0 and n - last_cp < 15): return 1, act, last_cp, det
    if cut: return 3, act, last_cp, det          # 3 = 只是波动率截断判成的刚变
    return 0, act, last_cp, det


@njit(cache=True)
def 模拟(p0, d, lam, dl, is_bin, reps, seed):
    """前 15 次估基准，之后的事件从「变了以后」的分布出（d=0 就是没变）。返回每次第几次报警（200 次内没报 = 999）。"""
    np.random.seed(seed); out = np.empty(reps)
    for r in range(reps):
        if is_bin:
            b = (np.random.random(15) < p0).astype(np.float64); q = b.mean(); u = 0.0; lo = 0.0; out[r] = 999
            for j in range(200):
                x = 1.0 if np.random.random() < p0 + d else 0.0
                u = max(0.0, u + (x - q - dl)); lo = max(0.0, lo + (q - x - dl))
                if max(u, lo) > lam: out[r] = j + 1; break
        else:
            b = np.random.standard_t(4, 15); md = np.median(b); mad = np.median(np.abs(b - md)) * 1.4826 + 1e-6; u = 0.0; lo = 0.0; out[r] = 999
            for j in range(200):
                x = np.random.standard_t(4) + d * 1.4142          # t(4) 的标准差是 √2：d 以标准差计
                z = min(3.0, max(-3.0, (x - md) / mad)); u = max(0.0, u + (z - dl)); lo = max(0.0, lo + (-z - dl))
                if max(u, lo) > lam: out[r] = j + 1; break
    return out


def 第一部分():
    rows = []
    for p0 in (0.2, 0.3, 0.5, 0.7, 0.8):
        for lam in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0):
            a0 = 模拟(p0, 0.0, lam, 0.08, True, 20000, 1); r = dict(类="0/1", 原比例=p0, 门槛=lam, 没变时35次内误报=(a0 <= 35).mean(), 没变时平均几次误报一次=np.where(a0 < 999, a0, 200).mean())
            for d in (-0.3, -0.2, +0.2, +0.3):
                if not (0 <= p0 + d <= 1): continue
                a = 模拟(p0, d, lam, 0.08, True, 20000, 2); r[f"变{d:+.1f}_平均几次报警"] = np.median(np.where(a < 999, a, 200)); r[f"变{d:+.1f}_35次内报出"] = (a <= 35).mean()
            rows.append(r)
    for lam in (3.0, 4.5, 6.0, 8.0, 10.0):
        a0 = 模拟(0, 0.0, lam, 0.25, False, 20000, 1); r = dict(类="连续", 原比例=np.nan, 门槛=lam, 没变时35次内误报=(a0 <= 35).mean(), 没变时平均几次误报一次=np.where(a0 < 999, a0, 200).mean())
        for d in (-1.0, -0.5, 0.5, 1.0):
            a = 模拟(0, d, lam, 0.25, False, 20000, 2); r[f"变{d:+.1f}_平均几次报警"] = np.median(np.where(a < 999, a, 200)); r[f"变{d:+.1f}_35次内报出"] = (a <= 35).mean()
        rows.append(r)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "表_门槛模拟.csv"), index=False, encoding="utf-8-sig"); return T


def 第二部分(门槛们):
    E = pd.read_parquet(os.path.join(HERE, "out", "事件.parquet")); E = E[E.知道日 < "2022-01-01"]
    M = pd.read_parquet(os.path.join(HERE, "out", "每月.parquet")); M["月"] = M.月.astype(str)
    P = pd.read_parquet(os.path.join(HERE, "out", "参数表.parquet"))
    E["月"] = E.知道日.dt.to_period("M").astype(str); E["上月"] = (E.知道日.dt.to_period("M") - 1).astype(str)
    E = E.merge(M[["票", "月", "波动"]].rename(columns={"月": "上月"}), on=["票", "上月"], how="left"); E["波动"] = E.波动.fillna(E.groupby("票").波动.transform("median"))
    allm = pd.period_range("2005-01", "2021-12", freq="M").astype(str); pos = {p: i for i, p in enumerate(allm)}; T = len(allm)
    月初 = pd.to_datetime(list(allm) + ["2022-01"]).to_numpy(); res = []
    for hb, X in E.groupby("习惯"):
        is_bin = hb.startswith("跳空") or hb.startswith("假突破"); X = X.sort_values(["票", "知道日"])
        Ph = P[P.习惯 == hb][["票", "月", "BG", "BP", "A", "波动十分位"]]
        syms = sorted(X.票.unique()); si = {s: i for i, s in enumerate(syms)}; N = len(syms)
        # 同类：波动十分位 × 过去 12 个月
        S = np.zeros((T + 1, N)); C = np.zeros((T + 1, N)); g = X[X.月.isin(pos)].groupby(["月", "票"]).值.agg(["sum", "count"]).reset_index()
        S[g.月.map(pos) + 1, g.票.map(si)] = g["sum"]; C[g.月.map(pos) + 1, g.票.map(si)] = g["count"]; cS = S.cumsum(0); cC = C.cumsum(0)
        D = np.full((T, N), -1); q = Ph[Ph.票.isin(si) & Ph.月.isin(pos)]; D[q.月.map(pos), q.票.map(si)] = q.波动十分位
        peer = np.full((T, N), np.nan)
        for m in range(12, T):
            a = cS[m] - cS[m - 12]; b = cC[m] - cC[m - 12]
            for k in np.unique(D[m][D[m] >= 0]):
                z = D[m] == k
                if b[z].sum() > 0: peer[m, z] = a[z].sum() / b[z].sum()
        for s, Y in X.groupby("票"):
            j = si[s]; v = Y.值.to_numpy(np.float64); ap = Y.波动.to_numpy(np.float64); kd = Y.知道日.to_numpy()
            if is_bin is False: v = np.clip(v, -10, 10)
            cuts = np.searchsorted(kd, 月初)
            lc = {lam: 0 for lam in 门槛们[is_bin]}; lc0 = 0
            for m in range(24, T - 2):
                c = cuts[m]; 后 = cuts[m + 3] - c
                if 后 < 5 or not np.isfinite(peer[m, j]): continue
                n9 = c - cuts[m - 9]
                if n9 < 12: continue
                目 = v[c:cuts[m + 3]].mean(); row = [hb, s, allm[m], 目]
                for lam in 门槛们[is_bin]:
                    st, act, lc[lam], det = 检查(v[:c], ap[:c], peer[m, j], is_bin, lc[lam], lam, 0.08 if is_bin else 0.25)
                    row += [st, act, det]
                st, act, lc0, det = 检查(v[:c], ap[:c], peer[m, j], is_bin, lc0, 门槛们[is_bin][0], 0.08 if is_bin else 0.25, False); row += [st, act, det]
                res.append(row)
        print(hb, len(res), flush=True)
    cols = ["习惯", "票", "月", "目标"]
    for lam_b, lam_c in zip(门槛们[True], 门槛们[False]): cols += [f"状态{lam_b}/{lam_c}", f"猜{lam_b}/{lam_c}", f"检出{lam_b}/{lam_c}"]
    cols += ["状态原门槛不截断", "猜原门槛不截断", "检出原门槛不截断"]
    R = pd.DataFrame(res, columns=cols).merge(P[["票", "月", "习惯", "BG", "BP", "A"]], on=["票", "月", "习惯"], how="inner")
    R.to_parquet(os.path.join(OUT, "每月检查.parquet")); return R


if __name__ == "__main__":
    if "1" in sys.argv[1:]: print(第一部分().round(3).to_string())
    if "2" in sys.argv[1:]:
        门槛们 = {True: [2.5, 4.0, 1e9], False: [4.5, 8.0, 1e9]}   # 原来的 / 第一部分挑的 / 不检变点（只剩截断、半衰期和掺）
        第二部分(门槛们)
