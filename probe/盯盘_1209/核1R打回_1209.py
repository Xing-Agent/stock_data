# -*- coding: utf-8 -*-
"""核 Gemini 一句话：「到过 1 倍风险浮盈、最后又打回全额止损的单子约 25%–35%」（《843》，待核）。
不挪不平（只有原始止损和期限），数：到过 ≥1 倍风险的单子里，后来碰原始止损走的占几成；占全部单子几成。
  波段：《682》对照 B 那批（同《跑挪成本_波段_1209.py》），期限 120 个交易日。
  日内：1 小时线开盘区间突破（日线向上+量≥1.5 倍、止损区间中点，同《跑小时线_1209.py》），期限当天收盘。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209")
z = pd.read_parquet(os.path.join(HERE, "out/小时线_逐笔_一.parquet")), pd.read_parquet(os.path.join(HERE, "out/小时线_逐笔_二.parquet"))
rows = []
for 段, zz in zip(("一", "二"), z):
    D = K.读(段); sm = {s: i for i, s in enumerate(D["syms"])}; dm = {d: i for i, d in enumerate(D["days"])}
    b = zz[zz.样 == "2ORB60"]
    s = np.array([sm[x] for x in b.票]); d = np.array([dm[np.datetime64(x, "D")] for x in b.日]); E = b.进.to_numpy(); S = b.止.to_numpy()
    H = D["H"][s, d]; L = D["L"][s, d]; R = E - S
    mfe = np.zeros(len(s)); stopped = np.zeros(len(s), bool); alive = np.ones(len(s), bool)
    for j in range(2, 7):
        hit = alive & (L[:, j] <= S); stopped |= hit; alive &= ~hit
        mfe = np.where(alive, np.fmax(mfe, (H[:, j] - E) / R), mfe)
    a = mfe >= 1
    rows.append(dict(段="2005-2014" if 段 == "一" else "2015-2021", 单子="日内·开盘区间突破（1小时线）", 笔数=len(s), 到过1倍风险的pct=round(a.mean() * 100, 1),
                     其中后来碰原始止损的pct=round((a & stopped).sum() / max(a.sum(), 1) * 100, 1), 占全部单子pct=round((a & stopped).mean() * 100, 1)))
print(pd.DataFrame(rows).to_string())
pd.DataFrame(rows).to_csv(os.path.join(HERE, "out/核1R打回_日内.csv"), index=False, encoding="utf-8-sig")

# ---- 波段：《682》对照 B，不挪不平，120 天 ----
ROOT = os.path.dirname(os.path.dirname(HERE))
dates = []
with open(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), encoding="utf-8") as f:
    next(f)
    for line in f:
        if line[:10] >= "2022-01-01": break
        dates.append(line[:10])
dates = np.array(dates, dtype="datetime64[D]")
X0 = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out/逐笔.parquet"))
X0 = X0[X0.样.str.contains("对照B") & (X0.周期 == "1小时") & (X0.N天 == 5) & X0.进成]
rows2 = []
for 段, 段名, st in (("二", "2015-2021", "2014-01-02"), ("一", "2005-2014", "2004-01-02")):
    D = K.读(段); sm = {s: i for i, s in enumerate(D["syms"])}; dm = {d: i for i, d in enumerate(D["days"])}; nd = len(D["days"])
    o = int(np.searchsorted(dates, np.datetime64(st)))
    n = a1 = a1s = 0
    for _, t in X0[X0.段 == 段名].iterrows():
        if t.票 not in sm or o + int(t.进场日) >= len(dates): continue
        j = dm.get(dates[o + int(t.进场日)]); s = sm[t.票]
        if j is None or j + 1 >= nd: continue
        H = D["H"][s, j + 1:j + 121].ravel(); L = D["L"][s, j + 1:j + 121].ravel(); m = np.isfinite(H) & np.isfinite(L); H, L = H[m], L[m]
        E, S = float(t.进场价), float(t.止损); R = E - S
        if R <= 0 or len(H) == 0: continue
        n += 1; mfe = 0.0; stopped = False
        for b in range(len(H)):
            if L[b] <= S: stopped = True; break
            mfe = max(mfe, (H[b] - E) / R)
        if mfe >= 1: a1 += 1; a1s += stopped
    rows2.append(dict(段=段名, 单子="波段·默认做法（《682》对照B）·120天", 笔数=n, 到过1倍风险的pct=round(a1 / n * 100, 1),
                      其中后来碰原始止损的pct=round(a1s / max(a1, 1) * 100, 1), 占全部单子pct=round(a1s / n * 100, 1)))
print(pd.DataFrame(rows2).to_string())
pd.DataFrame(rows + rows2).to_csv(os.path.join(HERE, "out/核1R打回.csv"), index=False, encoding="utf-8-sig")
