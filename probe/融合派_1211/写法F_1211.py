# -*- coding: utf-8 -*-
"""《1031》写法 F · 趋势价值（奥肖内西《What Works on Wall Street》第 4 版的 Trending Value）（跑批-5 · 2026-12-11）

价值综合分（他的 Value Composite Two）：六项各自在池子里排百分位（越便宜分越高），缺的那项按 50 分算，六项平均：
  市净率（市值 ÷ 净资产）、市盈率（市值 ÷ 四季净利）、市销率（市值 ÷ 四季营收）、EBITDA ÷ 企业价值（EBITDA = 四季 EBIT + 四季折旧摊销）、
  市现率（市值 ÷ 四季经营现金流）、股东收益率（（四季分红 + 四季回购）÷ 市值）。净利、净资产、EBITDA、现金流 ≤ 0 的那项算最贵。
先挑综合分最高（最便宜）的一成，再在里面买半年涨幅（126 天）最强的 25 只，等权各 4%；一年换一次（1 月第一个交易日），另跑一季度换一次。
「一成」「25 只」是书里的数，但《22》核过：分位那几个数没核到出处，一律按「Gemini 填的」对待；另跑两成 / 15 只、两成 / 50 只两档。
池子：丁的两段池子（流动性够的那些）在调仓日前一天的那批。财报只用调仓日以前已经申报的；市值用上个月末没折算的价。
随机对照：① 换票不换日子（同样的调仓日、同样拿一年、同样等权，票换成池子里随机 25 只）；② 在最便宜那一成里随机挑 25 只（看「再挑最强」这一步）。各 300 次。
用法：python3 写法F_1211.py [随机次数=300]；输出 out/写法F.csv
"""
import os, sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
sys.path.insert(0, HERE); import 引擎_1211 as Y
from 第一件_融合三条_1211 import 读
from 写法B_1211 import 量 as 量B
OUT = os.path.join(HERE, "out"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; FEE = 0.0005


def 价值分(G):
    mc = G.市值
    项 = {"市净率": np.where(G.净资产 > 0, G.净资产 / mc, -np.inf), "市盈率": np.where(G.净利TTM > 0, G.净利TTM / mc, -np.inf),
          "市销率": np.where(G.营收TTM > 0, G.营收TTM / mc, np.nan), "EBITDA除企业价值": np.where((G.EBIT + G.折旧摊销TTM.fillna(0)) > 0, (G.EBIT + G.折旧摊销TTM.fillna(0)) / G.企业价值, -np.inf),
          "市现率": np.where(G.经营现金流 > 0, G.经营现金流 / mc, -np.inf), "股东收益率": (G.分红TTM.fillna(0).abs() + G.回购TTM.fillna(0).abs()) / mc}
    分 = []
    for k, v in 项.items():
        v = pd.Series(v, index=G.index); v[G[["EBIT", "净资产", "净利TTM", "营收TTM", "经营现金流"]].isna().all(axis=1) | mc.isna()] = np.nan
        if k in ("市净率",): v[G.净资产.isna()] = np.nan
        if k in ("市盈率",): v[G.净利TTM.isna()] = np.nan
        if k == "EBITDA除企业价值": v[G.EBIT.isna() | G.企业价值.isna()] = np.nan
        if k == "市现率": v[G.经营现金流.isna()] = np.nan
        分.append(v.rank(pct=True).fillna(0.5) * 100)
    return pd.concat(分, axis=1).mean(axis=1)


if __name__ == "__main__":
    F = pd.read_parquet(os.path.join(CACHE, "基本面月表_1211.parquet")); F["月"] = pd.PeriodIndex(F.月, freq="M")
    rows = []
    for 段 in ("一", "二"):
        P = 读(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = pd.DatetimeIndex(P["idx"]); C = P["C"]; O = P["O"]; 池 = P["池"]
        start = pd.Timestamp("2009-01-02" if 段 == "一" else "2015-01-02"); sy = {s: i for i, s in enumerate(P["syms"])}
        d0 = int(idx.searchsorted(start))
        for 频, 月份 in (("一年换一次", (1,)), ("一季度换一次", (1, 4, 7, 10))):
            调 = [d for d in range(d0, len(idx)) if idx[d].month in 月份 and (d == d0 or idx[d - 1].month != idx[d].month)]
            for 成, 只 in ((0.10, 25), (0.20, 15), (0.20, 50)):
                if 频 == "一季度换一次" and (成, 只) != (0.10, 25): continue
                T = []; 便宜池 = []
                for k, d in enumerate(调):
                    m = pd.Period(idx[d], "M"); G = F[(F.月 == m) & F.票.isin(sy)].copy()
                    G["j"] = G.票.map(sy); G = G[[池[d - 1, j] for j in G.j]]
                    if len(G) < 50: continue
                    G["值"] = 价值分(G).to_numpy(); G = G[G.市值.notna()]
                    cheap = G[G.值 >= G.值.quantile(1 - 成)]
                    mom = np.array([C[d - 1, j] / C[d - 127, j] - 1 if d >= 127 else np.nan for j in cheap.j])
                    cheap = cheap.assign(mom=mom).dropna(subset=["mom"])
                    pick = cheap.nlargest(只, "mom")
                    b = 调[k + 1] if k + 1 < len(调) else len(idx) - 1
                    for j in pick.j: T.append((j, d, b))
                    便宜池.append((d, b, cheap.j.to_numpy()))
                T = np.array(T, dtype=np.int64); sym, a, b = T[:, 0], T[:, 1], T[:, 2]; w = np.full(len(T), 1.0 / 只); typ = np.zeros(len(T), np.int64)
                eq, 用, pnl, done = Y.定票重放(O, C, sym, a, b, w, typ, 池, d0, P["d1"], FEE, 0, False)
                m = 量B(P, eq, 用, pnl[done], d0)
                xs = np.array([量B(P, *Y.定票重放(O, C, sym, a, b, w, typ, 池, d0, P["d1"], FEE, 12000 + k, True)[:2], np.zeros(1), d0)["每年赚pct"] for k in range(NREP)])
                g_ = np.random.default_rng(1034); ys = []
                for _ in range(NREP):
                    T2 = []
                    for d, bb, cj in 便宜池:
                        for j in g_.choice(cj, min(只, len(cj)), replace=False): T2.append((j, d, bb))
                    T2 = np.array(T2, dtype=np.int64)
                    ys.append(量B(P, *Y.定票重放(O, C, T2[:, 0], T2[:, 1], T2[:, 2], np.full(len(T2), 1.0 / 只), np.zeros(len(T2), np.int64), 池, d0, P["d1"], FEE, 0, False)[:2], np.zeros(1), d0)["每年赚pct"])
                ys = np.array(ys)
                row = dict(段=段名, 换仓=频, 档=f"最便宜 {int(成*100)}% 里挑最强 {只} 只" + ("（书里的数）" if (成, 只) == (0.10, 25) else ""), **m,
                           换票随机_每年赚中位pct=round(float(np.median(xs)), 2), 排在换票随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1),
                           便宜那一成里随机挑_每年赚中位pct=round(float(np.median(ys)), 2), 排在便宜里随机第几分位=round(float((ys < m["每年赚pct"]).mean() * 100), 1))
                rows.append(row); print(段名, 频, 成, 只, row, flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "写法F.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
