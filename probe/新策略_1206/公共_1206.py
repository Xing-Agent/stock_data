# -*- coding: utf-8 -*-
"""《790》三样共用：读面板、标普 500 历史成分对到面板、标普 200 日线状态、成绩指标。engine/ 不动。

标普成分怎么对到面板（大白话）：
  · 成分表（《338》数据组那批，fja05680/sp500）用的是「当时」的代码，破产股带 Q、改过名的写最后的名字。
  · 先按原代码找；找不到就按下面的改名表找（例如 LEHMQ→LEH、WAMUQ→WM、FB→META 的数据在 META 名下、WELL→HCN）。
  · 一个代码对到面板里好几只（同代码不同公司，如 WM 和 WM__200809）时，每天挑那天有价、前 20 日成交额最大的那只。
  · 对上了但那天没价、或者前 20 日均成交额 < 500 万美元（多半是同代码的别家公司）→ 那天算「对不上」，计数报出来。
  · 留出池里的 53 只标普成分不进（规矩：留出池不碰），也计数报出来。
"""
import io, json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
截止 = pd.Timestamp("2021-12-31")
段 = {"一": ("2005-01-01", "2014-12-31"), "二": ("2015-01-01", "2021-12-31")}

改名 = {'ABKFQ': ['ABK'], 'ANRZQ': ['ANR'], 'APTV': ['DLPH'], 'ATGE': ['DV'], 'BTUUQ': ['BTU'], 'CITGQ': ['CIT'], 'CPNLQ': ['CPN'],
      'CPRI': ['KORS'], 'CTRA': ['XEC', 'COG'], 'DALRQ': ['DAL'], 'DCNAQ': ['DCN'], 'DPHIQ': ['DPH'], 'EKDKQ': ['EK'], 'FB': ['META'],
      'FMCC': ['FRE'], 'FNMA': ['FNM'], 'GL': ['TMK'], 'IAC': ['IACI'], 'IQV': ['Q'], 'J': ['JEC'], 'LB': ['LTD', 'BBWI'], 'LEHMQ': ['LEH'],
      'LHX': ['HRS'], 'LUMN': ['CTL'], 'NWS': ['NWSA'], 'RSHCQ': ['RSH'], 'SPGI': ['MHP', 'MHFI'], 'SUNEQ': ['SUNE', 'WFR'], 'UAA': ['UA'],
      'VSTNQ': ['VSTN'], 'WAMUQ': ['WM'], 'WELL': ['HCN'], 'ARNC': ['AA'],
      'AABA': ['YHOO'], 'BHGE': ['BHI'], 'DXC': ['CSC'], 'M': ['FD'], 'MSI': ['MOT'], 'TPR': ['COH'], 'VIAB': ['VIA.B'], 'WBA': ['WAG'], 'AGN': ['WPI']}
只到 = {'ARNC': '2016-10-31'}    # 成分表把老美铝写成 ARNC；面板里老美铝在 AA 名下，2016-11 分拆后 AA 名下是新美铝，不是这只成分


def 读面板():
    Z = np.load(os.path.join(HERE, "面板_1206.npz"))
    days = pd.DatetimeIndex(Z["days"]); syms = [str(s) for s in Z["syms"]]
    P = {f: Z[f] for f in ("open", "high", "low", "close", "volume", "div")}
    return days, syms, P


def 标普状态(days):
    spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")
    c = spy.close_adj.loc[:截止]; s200 = c.rolling(200).mean()
    tr = spy.adjusted_close.loc[:截止]                       # 含分红
    return (c > s200).reindex(days).ffill().to_numpy(bool), tr.reindex(days).ffill().to_numpy()


def 成分矩阵(days, syms, C, ADV20):
    """返回 (天×票 的 bool：那天是标普成分且对上了, 计数)。"""
    ch = pd.read_csv(os.path.join(ROOT, "market_ext_1105/标普500历史成分_1121/每次变动后的成分_2004_2025.csv"), parse_dates=["日期"])
    ch = ch[ch["日期"] <= 截止].sort_values("日期")
    k = ch["日期"].searchsorted(days, side="right") - 1
    base = {}
    for j, s in enumerate(syms): base.setdefault(s.split("__")[0], []).append(j)
    hold = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
    lists = [str(x).split(",") for x in ch["成分"]]
    tickers = sorted({t for L in lists for t in L})
    mem = np.zeros((len(days), len(syms)), bool)
    n成分 = np.zeros(len(days), int); n对上 = np.zeros(len(days), int); n留出 = np.zeros(len(days), int)
    行 = {t: np.zeros(len(ch), bool) for t in tickers}
    for r, L in enumerate(lists):
        for t in L: 行[t][r] = True
    adv = np.nan_to_num(ADV20, nan=-1.0)
    for t in tickers:
        on = np.zeros(len(days), bool); ok = k >= 0; on[ok] = 行[t][k[ok]]
        if not on.any(): continue
        n成分 += on
        if t in hold or t.split(".")[0] in hold: n留出 += on; continue
        cand = []
        for a in ([t] + 改名.get(t, [])):
            cand += base.get(a, []) + base.get(a.replace(".", "-"), []) + base.get(a.replace(".", ""), [])
        cand = sorted(set(cand))
        if t == "EKDKQ": cand = [j for j in cand if syms[j] == "EK"]
        if not cand: continue
        if t in 只到: on = on & (days <= pd.Timestamp(只到[t]))
        ii = np.flatnonzero(on)
        sub = adv[np.ix_(ii, cand)]; sub[~np.isfinite(C[np.ix_(ii, cand)])] = -1
        best = sub.argmax(axis=1); bv = sub[np.arange(len(ii)), best]
        good = bv >= 5e6
        mem[ii[good], np.array(cand)[best[good]]] = True; n对上[ii[good]] += 1
    计 = pd.DataFrame({"成分": n成分, "对上": n对上, "留出池": n留出}, index=days)
    return mem, 计


def 年化(eq, d):
    eq = np.asarray(eq, float); yrs = (d[-1] - d[0]).days / 365.25
    return eq[-1] ** (1 / yrs) - 1 if yrs > 0 and eq[-1] > 0 else np.nan


def 最深回撤(eq):
    eq = np.asarray(eq, float); return float(np.min(eq / np.maximum.accumulate(eq) - 1))


def 每年(r, d):
    s = pd.Series(r, index=d); return (1 + s).groupby(s.index.year).prod() - 1


def 月度(r, d):
    s = pd.Series(r, index=d); m = (1 + s).groupby([s.index.year, s.index.month]).prod() - 1
    pf = m[m > 0].sum() / -m[m < 0].sum() if (m < 0).any() else np.inf
    return float(pf), float((m > 0).mean()), len(m)


def 分状态(r, up):
    """按标普在 200 日线上 / 下（前一天收盘的状态）分开：年化收益、天数、日胜率。"""
    r = np.asarray(r, float); out = {}
    for nm, m in (("标普200上", up), ("标普200下", ~up)):
        x = r[m]
        out[nm] = {"天数": int(m.sum()), "年化": float(np.prod(1 + x) ** (252 / max(len(x), 1)) - 1) if len(x) else np.nan,
                   "日胜率": float((x > 0).mean()) if len(x) else np.nan}
    return out
