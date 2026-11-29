# -*- coding: utf-8 -*-
"""《876》第 2、3 条用的参数表：每只票、每个月、每种习惯 —— A 统一参数 / B-Gemini / B-跑批 / 同波动十分位的别的票（给对照组抽）。只用 m 月以前的事件。
A    = 同类（个股 / ETF）所有票过去 12 个月的事件合起来的平均（所有票同一个数）。
B-G  = 最近 180 个交易日、半衰期 60 天（按月近似），k = 12 往同波动十分位平均掺。
B-P  = 最近 12 个月、不加权，k = 50 往同成交额三档平均掺。
输出 out/参数表.parquet（票, 月, 习惯, A, BG, BP, 次数180, 次数12, 波动十分位）。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
E = pd.read_parquet(os.path.join(OUT, "事件.parquet")); MM = pd.read_parquet(os.path.join(OUT, "每月.parquet"))
E = E[E.知道日.dt.year >= 2004].assign(月=E.知道日.dt.to_period("M")); g = E.groupby(["习惯", "票", "月"]).值.agg(["sum", "count"]).reset_index()
allm = pd.period_range("2004-01", "2022-01", freq="M"); T = len(allm); pos = {p: i for i, p in enumerate(allm)}
syms = sorted(g.票.unique()); si = {s: i for i, s in enumerate(syms)}; N = len(syms)
MM = MM.copy(); MM["月"] = MM.月.astype("period[M]") + 1; MM = MM[MM.月.isin(allm) & MM.票.isin(si)]
类 = np.array(["个股"] * N, object); 档10 = np.full((T, N), -1); 档3 = np.full((T, N), -1)
for cl, x in MM.groupby("类"):
    for s in x.票.unique(): 类[si[s]] = cl
    for m, y in x.groupby("月"):
        ti = pos[m]; jj = y.票.map(si).to_numpy()
        if cl == "ETF": 档10[ti, jj] = 100; 档3[ti, jj] = 100; continue
        if len(y) >= 10: 档10[ti, jj] = pd.qcut(y.波动.rank(method="first"), 10, labels=False).to_numpy()
        if len(y) >= 3: 档3[ti, jj] = pd.qcut(y.成交额.rank(method="first"), 3, labels=False).to_numpy()
w9 = np.array([0.5 ** ((j - 0.5) * 21 / 60) for j in range(1, 10)]); out = []
for hb, x in g.groupby("习惯"):
    S = np.zeros((T, N)); C = np.zeros((T, N)); S[x.月.map(pos), x.票.map(si)] = x["sum"].to_numpy(); C[x.月.map(pos), x.票.map(si)] = x["count"].to_numpy()
    cS = np.vstack([np.zeros(N), np.cumsum(S, 0)]); cC = np.vstack([np.zeros(N), np.cumsum(C, 0)])
    for m in range(12, T):
        a12 = cS[m] - cS[m - 12]; b12 = cC[m] - cC[m - 12]; wS = sum(w9[j] * S[m - 1 - j] for j in range(9)); wC = sum(w9[j] * C[m - 1 - j] for j in range(9)); n9 = cC[m] - cC[m - 9]
        A = np.full(N, np.nan)
        for cl in ("个股", "ETF"):
            z = 类 == cl
            if b12[z].sum() > 0: A[z] = a12[z].sum() / b12[z].sum()
        def peer(a, b, 档):
            p = np.full(N, np.nan)
            for q in np.unique(档[档 >= 0]):
                mm = 档 == q
                if b[mm].sum() > 0: p[mm] = a[mm].sum() / b[mm].sum()
            return np.where(np.isfinite(p), p, A)
        pG = peer(wS, wC, 档10[m]); pP = peer(a12, b12, 档3[m])
        oG = np.where(wC > 0, wS / np.maximum(wC, 1e-12), pG); oP = np.where(b12 > 0, a12 / np.maximum(b12, 1e-12), pP)
        BG = (n9 * oG + 12 * pG) / (n9 + 12); BP = (b12 * oP + 50 * pP) / (b12 + 50)
        ok = np.isfinite(A) & (档10[m] >= 0)
        out.append(pd.DataFrame({"票": np.array(syms)[ok], "月": allm[m], "习惯": hb, "A": A[ok], "BG": BG[ok], "BP": BP[ok], "次数180": n9[ok], "次数12": b12[ok], "波动十分位": 档10[m][ok]}))
    print(hb, flush=True)
P = pd.concat(out, ignore_index=True); P["月"] = P.月.astype(str); P.to_parquet(os.path.join(OUT, "参数表.parquet")); print("DONE", len(P))
