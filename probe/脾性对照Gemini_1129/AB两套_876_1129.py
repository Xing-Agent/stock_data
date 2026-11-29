# -*- coding: utf-8 -*-
"""《876》第 2、3 条（《803》第 3 条）：A 统一参数 vs B 每只票自己的参数（掺过的），只调挂单价 / 止损垫，不挡单子。对照组：从同一波动十分位里随机抽别的票的参数（20 次）。引擎外。
票、时间、分组同 三处对不上_876_1129.py（2005–2014 丁补全池子并剔掉《875》那几段；2015–2021 并池2004；19 只 ETF）。成本单边 5 个基点（含在 R 里）。出场都是 1.5R 平一半、剩下挪到成本、最多 120 天。
三套打法（参数都取「信号那个月」的参数表，只用那个月以前的事）：
  S1 跳空：开盘比前收高 > 0.5 倍 ATR、非财报日（2014 年起才去得掉）。参数 =「跳空当天补」比例：≥ 0.5 → 在前收挂买单等回补（当天没碰到就不做）；< 0.5 → 开盘买。止损 = min(前低, 前收) − 0.5 倍 ATR。
  S2 回调接 21 日线：SMA20 > SMA50、当天最低价还在 EMA21 上面、收盘离 EMA21 不到 1 倍 ATR → 之后 3 天在 EMA21 挂买单（同一只票 10 天一次）。
     参数 =「跌破 21 日线的穿刺深度」d：止损 = EMA21 − (d + 0.3) × ATR，最远 1.8 倍 ATR（《801》问 4 的用法表）。
  S3 突破 20 天高点：最高价 > 前 20 天最高价（同一只票 10 天一次）。参数 =「假突破当天跌回」比例：≤ 0.65 → 突破价追（max(开盘, 前高)），止损 = 前高 − 1 倍 ATR；
     > 0.65 → 不追，之后 5 天在 前高 − 0.5 倍 ATR 挂买单，止损 = 挂单价 − 1 倍 ATR（《801》问 4：假突破率 > 65% 禁用追单、挂回踩单）。
看什么（《803》第 3 条）：每年的每笔 R 平均和「每笔夏普」（平均 ÷ 标准差）；B 要在 ≥ 65% 的年份两样都比 A 好，而且整段最深亏损（每笔 1R 叠起来）不比 A 深。"""
import os, sys, json, glob, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out", "AB"); os.makedirs(OUT, exist_ok=True)
def _imp(nm, p):
    sp = importlib.util.spec_from_file_location(nm, os.path.join(ROOT, p)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
基 = _imp("基", "probe/脾性表_1129/基准表_1129.py"); F = _imp("F", "probe/每只票的脾气_1129/筛子加在突破上_859_1129.py"); 三 = _imp("三", "probe/脾性对照Gemini_1129/三处对不上_876_1129.py")
垫格 = np.round(np.arange(0.3, 1.81, 0.05), 2)


def 一只(s, idx, o, h, l, c, v, mk, 财报日, 组月):
    n = len(c); idx = pd.DatetimeIndex(idx); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]
    ok = mk & np.isfinite(A) & (A > 0); 月 = idx.to_period("M").astype(str); rows = []
    非财报 = np.ones(n, bool)
    if 财报日 is not None and len(财报日): k = idx.searchsorted(pd.DatetimeIndex(财报日)); 非财报[k[k < n]] = False
    # S1
    for t in np.where(ok & 非财报 & np.isfinite(pc) & ((o - pc) > 0.5 * A))[0]:
        S = min(l[t - 1], pc[t]) - 0.5 * A[t]; R开 = -1.0 if l[t] <= S else F.出场(o, h, l, c, t, o[t], S)[0]; R等 = (-1.0 if l[t] <= S else F.出场(o, h, l, c, t, pc[t], S)[0]) if l[t] <= pc[t] else np.nan   # 进场当天就碰到止损：按 −1R
        rows.append(("S1", s, idx[t], 月[t], R开, R等, np.nan))
    # S2
    s20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy(); e21 = pd.Series(c).ewm(span=21, adjust=False, min_periods=21).mean().to_numpy()
    last = -99
    for t in np.where(ok & (s20 > s50) & (l > e21) & ((c - e21) < A))[0]:
        if t - last < 10 or t + 1 >= n: continue
        last = t; L = e21[t]; k = -1
        for j in range(t + 1, min(n, t + 4)):
            if np.isfinite(l[j]) and l[j] <= L: k = j; break
        if k < 0: continue
        E = min(o[k], L) if np.isfinite(o[k]) else L; Rg = []
        for d in 垫格:
            S = max(L - (d + 0.3) * A[t], E - 1.8 * A[t])
            if l[k] <= S: Rg.append(-1.0 - 2 * 0.0005 * E / (E - S)); continue     # 成交那天就打到止损：按 −1R 记（日线看不出先后，按对我们不利的算）
            Rg.append(F.出场(o, h, l, c, k, E, S)[0])
        rows.append(("S2", s, idx[t], 月[t], np.nan, np.nan, np.array(Rg, "float32")))
    # S3
    ph = pd.Series(h).shift(1).rolling(20, min_periods=20).max().to_numpy(); last = -99
    for t in np.where(ok & np.isfinite(ph) & (h > ph))[0]:
        if t - last < 10: continue
        last = t; E = max(o[t], ph[t]) if np.isfinite(o[t]) else ph[t]; R追 = -1.0 if l[t] <= ph[t] - A[t] else F.出场(o, h, l, c, t, E, ph[t] - A[t])[0]
        Lm = ph[t] - 0.5 * A[t]; R挂 = np.nan
        for j in range(t + 1, min(n, t + 6)):
            if np.isfinite(l[j]) and l[j] <= Lm:
                E2 = min(o[j], Lm) if np.isfinite(o[j]) else Lm; S2_ = Lm - A[t]
                R挂 = -1.0 if l[j] <= S2_ else F.出场(o, h, l, c, j, E2, S2_)[0]; break
        rows.append(("S3", s, idx[t], 月[t], R追, R挂, np.nan))
    return rows


if __name__ == "__main__":
    到 = int(sys.argv[1]) if len(sys.argv) > 1 else 99
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); 留出 = set(hold["留出池名单"]); 财报 = 基.财报表()
    f1 = os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet"); M1 = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/流动性池掩膜2004补退市_中_1129.parquet"))
    for s_, d in 三.剔875.items():
        if s_ in M1.columns: M1.loc[M1.index <= d, s_] = False
    f2 = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet")
    任务 = [("2005-2014", f1, sorted(set(M1.columns[M1.any()]) - 留出), "2005-01-01", "2014-12-31"),
            ("2015-2021", f2, sorted({n.split("'")[3] for n in pq.read_schema(f2).names if n.startswith("('close'")} - 留出 - set(三.ETF19)), "2015-01-01", "2021-12-31")]
    块 = 0
    for 段, f, syms, lo, hi in 任务:
        for b in range(0, len(syms), 300):
            fo = os.path.join(OUT, f"块{块:03d}.pkl"); 块 += 1
            if os.path.exists(fo) or 块 - 1 > 到: continue
            ss = syms[b:b + 300]; W = 基.读批(f, ss, ("open", "high", "low", "close", "volume"), "2003-06-01", hi); rows = []
            for s in ss:
                try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
                except KeyError: continue
                idx = W.index; inwin = (idx >= pd.Timestamp(lo)) & (idx <= pd.Timestamp(hi))
                if 段 == "2005-2014": mk = (M1[s].reindex(idx).fillna(False).to_numpy(bool) if s in M1.columns else np.zeros(len(idx), bool)) & inwin
                else: dv20 = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy(); mk = (c >= 5) & (dv20 >= 1e7) & (np.cumsum(np.isfinite(c)) >= 60) & inwin
                if mk.any(): rows += 一只(s, idx, o, h, l, c, v, mk, 财报.get(s), None)
            pd.to_pickle(rows, fo); print(段, b + len(ss), len(syms), len(rows), flush=True); del W
    if 到 >= 99:
        rows = []
        for s in 三.ETF19:
            d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]; k = d.adjusted_close / d.close
            rows += 一只(s, d.index, (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float), np.asarray(d.index >= "2005-01-01"), None, None)
        pd.to_pickle(rows, os.path.join(OUT, "块ETF.pkl")); print("DONE")
