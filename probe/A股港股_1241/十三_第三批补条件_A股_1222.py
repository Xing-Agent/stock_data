# -*- coding: utf-8 -*-
"""《1250》数据-1 第三批（《938》）到了以后，把 Gemini 说的、先前缺数据没做的几条补进「超卖抄底」再测（预备-A股港股，2026-12-22）

补的四条（Gemini《1246》答复 + 追问）：
  ① 剔高换手：20 日平均换手率在池子里排前 10% 的不要（turnover_rate，按天滚 20 日）。
  ② 盈利排雷：信号那天能看到的最新一期财报，归母净利润 > 0 且扣非净利润 > 0（按实际公告日 f_ann_date，不偷看；同一期取最早公告的那行）。
  ③ 剔小票：流通市值在池子里最小的 30% 不要。
  ④ 行业分散：同一申万一级行业最多 2 只（申万 2021 口径，2021 年前是往回套的，写明）。
其余和《1247》R4 一样：沪深 300 RSI14 < 35 才开；20 日跌幅最大的 10% + 收盘 > 120 日线 + 缩量；拿 10 天两份交错；波动倒数配仓；3 ATR 收盘止损；A 股规矩和成本同前。
另测：「天天开着」（不加开关）补齐四条以后能不能站住。对照：随机挑（同样的池子和条件，不按跌幅排），20 次。
"""
import os, sys, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); __file__ = os.path.join(HERE, '七_Gemini追问_A股_1221.py')
src = open(__file__, encoding='utf-8').read().split('段们 = [', 1)[0].replace('cache=True', 'cache=False'); sys.argv = ['x']; exec(compile(src, __file__, 'exec'))
D3 = "/home/claude/stock_data/market_cn_第三批_1222"; OUT = os.path.join(HERE, "out_1250"); os.makedirs(OUT, exist_ok=True)
syms = z["syms"]; si = {s: j for j, s in enumerate(syms)}; di = {d_: i for i, d_ in enumerate(idx.strftime("%Y%m%d"))}

# ---- 每日指标：换手率、流通市值 ----
TO = np.full((nd, ns), np.nan, np.float32); MV = np.full((nd, ns), np.nan, np.float32)
for f in sorted(glob.glob(f"{D3}/daily_basic/*.csv.gz")):
    x = pd.read_csv(f, usecols=["ts_code", "trade_date", "turnover_rate", "circ_mv"], dtype={"ts_code": str, "trade_date": str})
    r = x.trade_date.map(di); c = x.ts_code.map(si); ok = (r.notna() & c.notna()).to_numpy()
    TO[r[ok].astype(int), c[ok].astype(int)] = x.turnover_rate.to_numpy(np.float32)[ok]; MV[r[ok].astype(int), c[ok].astype(int)] = x.circ_mv.to_numpy(np.float32)[ok]
to20 = pd.DataFrame(TO).rolling(20, min_periods=15).mean().to_numpy(np.float32)
高换手线 = np.nanpercentile(np.where(M, to20, np.nan), 90, axis=1)
非高换手 = ~(to20 > 高换手线[:, None])
小票线 = np.nanpercentile(np.where(M, MV, np.nan), 30, axis=1)
非小市值 = MV >= 小票线[:, None]
print("每日指标好了", flush=True)

# ---- 财报：信号那天能看到的最新一期，归母 > 0 且扣非 > 0 ----
inc = pd.read_csv(f"{D3}/fin/income_归母净利润.csv.gz", dtype={"ts_code": str, "f_ann_date": str, "ann_date": str, "end_date": str})
inc["看到"] = inc.f_ann_date.fillna(inc.ann_date); inc = inc.dropna(subset=["看到"]).sort_values("看到").drop_duplicates(["ts_code", "end_date"], keep="first")
dd = pd.read_csv(f"{D3}/fin/fina_indicator_扣非净利润.csv.gz", dtype={"ts_code": str, "ann_date": str, "end_date": str})
dd = dd.dropna(subset=["ann_date"]).sort_values("ann_date").drop_duplicates(["ts_code", "end_date"], keep="first")
def 铺(df, 日, 值):
    A = np.full((nd, ns), np.nan, np.float32)
    df = df[df.ts_code.isin(si)].copy(); df["j"] = df.ts_code.map(si)
    df["d"] = np.searchsorted(idx.strftime("%Y%m%d").to_numpy(), df[日].to_numpy(), side="right")   # 公告可能在收盘后，从公告日的下一个交易日起才算看到
    df = df.sort_values(["j", "d", "end_date"])
    for j, g in df.groupby("j"):
        best_end = "";
        for d_, e_, v_ in zip(g.d.to_numpy(), g.end_date.to_numpy(), g[值].to_numpy()):
            if d_ >= nd: continue
            if e_ >= best_end: best_end = e_; A[d_, j] = v_
    return pd.DataFrame(A).ffill().to_numpy(np.float32)
归母 = 铺(inc, "看到", "n_income_attr_p"); 扣非 = 铺(dd, "ann_date", "profit_dedt")
盈利 = (归母 > 0) & (扣非 > 0)
print("财报好了", flush=True)

# ---- 申万一级（2021 口径；按 in_date/out_date 取当天所属，2021 前往回套）----
sw = pd.read_csv(f"{D3}/sw2021_成分及历史变更.csv.gz", dtype=str)
sw = sw[sw.ts_code.isin(si)]
最新 = sw.sort_values("in_date").drop_duplicates("ts_code", keep="last").set_index("ts_code").l1_name
行业 = np.array([最新.get(s, "未知") for s in syms])

基 = M & np.isfinite(ret20) & ~一字跌 & ~收跌停 & (C > ma120)
D = dict(缩量=True, 权="波动", m=3.0, K=5, H=10, N=10)
超 = 超卖[:, None]
档们 = [
    dict(名="R4 超卖才开（《1247》基准）", 可=基 & 超, **D),
    dict(名="R4 + ① 剔高换手", 可=基 & 超 & 非高换手, **D),
    dict(名="R4 + ② 盈利排雷", 可=基 & 超 & 盈利, **D),
    dict(名="R4 + ③ 剔流通市值最小 30%", 可=基 & 超 & 非小市值, **D),
    dict(名="R4 + ④ 每个申万一级行业最多 2 只", 可=基 & 超, 行业上限=2, **D),
    dict(名="R4 + ①②③④ 全加", 可=基 & 超 & 非高换手 & 盈利 & 非小市值, 行业上限=2, **D),
    dict(名="R4 + ②③ （盈利 + 剔小票）", 可=基 & 超 & 盈利 & 非小市值, **D),
    dict(名="天天开着 + ①②③④ 全加", 可=基 & 非高换手 & 盈利 & 非小市值, 行业上限=2, **D),
    dict(名="天天开着（不加，对照）", 可=基, **D),
]
段们 = [("2005–2014", "2005-01-04", "2014-12-31"), ("2015–2024", "2015-01-05", "2024-12-31"), ("2025–今天", "2025-01-02", "2026-12-16")]
res = []
for 档 in 档们:
    PICK, W = 选(档["可"], 档["N"], ret20, 缩量=档["缩量"], 权=档["权"], 行业上限=档.get("行业上限", 0))
    nsel = (PICK >= 0).sum(axis=1); cache = {}
    for 段, a, b in 段们:
        d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
        eq, ntr, nst = 跑(O, C, ATR, 一字涨, 一字跌, PICK, W, d0, d1, 档["K"], 档["H"], 档["m"], FEE, 税买, 税卖)
        r = dict(档=档["名"], 段=段, **量(eq, d0, d1), 买入笔数=int(ntr), 有新单的日子pct=round(float((nsel[d0:d1 + 1] > 0).mean() * 100), 1))
        ys = []
        for sd in range(20):
            if sd not in cache: cache[sd] = 选(档["可"], 档["N"], ret20, rng=np.random.default_rng(sd), 权="等")
            PR, WR = cache[sd]; ys.append(量(跑(O, C, ATR, 一字涨, 一字跌, PR, WR, d0, d1, 档["K"], 档["H"], 档["m"], FEE, 税买, 税卖)[0], d0, d1)["年化pct"])
        ys = np.array(ys); r["随机年化中位pct"] = round(float(np.median(ys)), 1); r["随机里排第几"] = f"{int((ys > r['年化pct']).sum()) + 1}/21"
        res.append(r); print({k: r.get(k) for k in ("档", "段", "年化pct", "最深回撤pct", "赚钱年数", "买入笔数", "随机里排第几")}, flush=True)
pd.DataFrame(res).to_csv(os.path.join(OUT, "表_第三批补条件.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", flush=True)
