# -*- coding: utf-8 -*-
"""《959》=《816》第 5 条：拿着的过程中「变弱早走」「变强只平四分之一」（丁 · 2026-12-03）

在老规矩（1.5 倍风险平一半、剩下止损挪到进场价、最多 120 天）上只加一样：
  变弱早走：进场后第 n 天收盘，如果这期间最高价从没到过 +0.5 倍风险，而且收盘还在进场价下面 → 当天收盘全走。n = 10 / 15 / 20。
  变强只平四分之一：第一次摸到 1.5 倍风险那天，如果离进场不超过 m 天、而且前一天收盘时它的强弱（老的 126 天剔 5 天）排在池子前 p%
                    → 这次只平 1/4（不是一半），剩下照样挪到成本。(m, p) = (7, 10%) / (10, 15%) / (15, 20%)。
  合起来：两样一起，三档对应。
单笔 + 账户（950 套不偷看下单、952 套；见《958》），两段；单笔按 Lin 12-03 的三样条件分开报。
用法：python3 变强变弱_1203.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out9"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); B = G.B
Z = importlib.import_module("中间档和ABC_1203")


@njit(cache=True)
def 出场强弱(O, H, L, C, 强, j, k, E, S, 弱天, 强天, 强顶, ed, ef, ep):
    n = C.shape[0]; risk = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1
    tgt = E + 1.5 * risk; st = S; half = False; last = k; hmax = -1e18
    for d in range(k + 1, min(n, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not half) and H[d, j] >= tgt:
            px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); f = -0.5
            if 强天 > 0 and d - k <= 强天 and not np.isnan(强[d - 1, j]) and 强[d - 1, j] <= 强顶: f = -0.25
            ed[m] = d; ef[m] = f; ep[m] = px; m += 1; half = True; st = E
        if H[d, j] > hmax: hmax = H[d, j]
        if 弱天 > 0 and d - k == 弱天 and hmax < E + 0.5 * risk and C[d, j] < E:
            ed[m] = d; ef[m] = -9.0; ep[m] = C[d, j]; return m + 1
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


def 造单(数, ev, 强, 弱天, 强天, 强顶):
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; nd = C.shape[0]; rows = []
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
        a = ATR[k, j]; S = L[k, j] - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        出场强弱(O, H, L, C, 强, j, k, E, S, 弱天, 强天, 强顶, ed, ef, ep); rows.append((q, ed, ef, ep, E - S, a, j))
    N = len(rows)
    return (np.array([x[0] for x in rows], np.int64), np.array([x[1] for x in rows]).reshape(N, 4), np.array([x[2] for x in rows]).reshape(N, 4),
            np.array([x[3] for x in rows]).reshape(N, 4), np.array([x[4] for x in rows]), np.array([x[5] for x in rows]), np.array([x[6] for x in rows], np.int64))


if __name__ == "__main__":
    acc = []; one = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "tb3", "idx", "M")}
        Cs = pd.DataFrame(数["C"]); r = (Cs.shift(5) / Cs.shift(131) - 1).where(数["M"])
        强 = r.rank(axis=1, ascending=False, pct=True).to_numpy(); del Cs, r
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        cd = pd.read_parquet(os.path.join(HERE, f"条件_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        组们 = [("老规矩", 0, 0, 0.0)]
        for 弱天 in (10, 15, 20): 组们.append((f"变弱早走·{弱天}天", 弱天, 0, 0.0))
        for 强天, 顶 in ((7, 0.10), (10, 0.15), (15, 0.20)): 组们.append((f"变强平1/4·{强天}天内且前{int(顶*100)}%", 0, 强天, 顶))
        for (弱天, 强天, 顶) in ((10, 7, 0.10), (15, 10, 0.15), (20, 15, 0.20)): 组们.append((f"两样合起来·{弱天}天/{强天}天前{int(顶*100)}%", 弱天, 强天, 顶))
        for 名, 弱天, 强天, 顶 in 组们:
            Q, ED, EF, EP, RPS, A0, JJ = 造单(数, ev, 强, 弱天, 强天, 顶); N = len(Q)
            R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(N, bool)); c_ = cd.iloc[Q].reset_index(drop=True); e_ = ev.iloc[Q].reset_index(drop=True)
            早走 = (EF == -9.0) & (ED > 0)
            n早 = int(sum(1 for i in range(N) if 弱天 and (ED[i] >= 0).sum() == 2 and ED[i, 1] - ED[i, 0] == 弱天 and EP[i, 1] < EP[i, 0]))
            n强 = int((EF == -0.25).any(axis=1).sum())
            base = dict(段=段名, 组=名, 早走几笔=n早, 只平四分之一几笔=n强)
            one.append({**base, "条件": "全部", **Z.统计(P, R, D)})
            for col in ("标普200", "带", "类别"):
                for v in sorted(c_[col].unique()):
                    m = (c_[col] == v).to_numpy(); one.append({**base, "条件": f"{col}:{v}", **Z.统计(P[m], R[m], D[m])})
            f952 = (e_.收盘.to_numpy() >= 10) & (e_.adv20.to_numpy() >= 2e7)
            for 套名, 套, f, K in (("950套·不偷看下单", 2, np.ones(N, bool), -e_.adv60.fillna(0).to_numpy()), ("952套", 1, f952, e_.强_新.fillna(1.0).to_numpy())):
                eq, npos, inv, ntr = Z.账户全(数["C"], ED, EF, EP, RPS, A0, JJ, K, f, np.ones(N), 数["tb3"], d0, d1, 套, 0.0005, 1e9)
                m = A1.量(eq, idx, None, d0, d1)
                acc.append(dict(段=段名, 账户=套名, 组=名, **m, 年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                                平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1)))
            print(段, 名, flush=True)
        pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
