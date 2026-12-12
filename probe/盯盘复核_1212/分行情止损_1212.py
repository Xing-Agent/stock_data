# -*- coding: utf-8 -*-
"""主-策略 12-12 15:50 补跑 1：止损等收盘确认，按大周期分开（预备-盯盘，2026-12-12，北京时间）。

单子、执行同 复核_1212.py（默认做法，1 小时线一根一根走）。
大周期（某一天用到前一天收完为止）：
  - 标普 200 日线：SPY 收盘在 200 日线上方且 200 日线比 20 天前高 = 涨；下方且比 20 天前低 = 跌；其余 = 震荡。相邻档 150 日线。
  - 个股自己的 30 周线：只用收完的周，收盘在 30 周线上方且 30 周线比 4 周前高 = 涨，反之 = 跌，其余 = 震荡。
一、「现在的做法」里碰到止损走的单子，按碰止损那天的大周期分三组：那天收盘又回到止损上方的比例；同一笔换成「等收盘确认」每笔多赚还是少赚。
二、合起来的规矩：碰止损那天大周期是涨 → 等收盘确认（收盘在止损下方，第二天开盘走）；跌或震荡 → 碰到就走。两段账户并排。
三、随机对照：把每天的「涨 / 不涨」标签在日子之间随机打乱 200 次（涨的天数占比不变），各跑一遍合起来的规矩，看真的那版账户排第几。
用法：python3 分行情止损_1212.py 一|二
"""
import os, sys, json, time, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
段 = sys.argv[1]; N随机 = int(sys.argv[2]) if len(sys.argv) > 2 else 200
sp = importlib.util.spec_from_file_location("复核", os.path.join(HERE, "复核_1212.py")); K = importlib.util.module_from_spec(sp)
sys.argv = [sys.argv[0], 段]; sp.loader.exec_module(K)
D, idx, C, syms, nd, Q, M = K.D, K.idx, K.C, K.syms, K.nd, K.Q, K.M
t0 = time.time(); rng = np.random.default_rng(1551 if 段 == "一" else 1552)
ns = C.shape[1]

# ---- 大周期标签：标普 ----
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date", "adjusted_close"])
spy["date"] = pd.to_datetime(spy.date.astype(str).str[:10]); spy = spy[spy.date <= "2021-12-31"].set_index("date").adjusted_close
s = spy.reindex(pd.DatetimeIndex(idx)).ffill()
def 日线标签(c, n):
    ma = c.rolling(n, min_periods=n).mean()
    v = ((c > ma) & (ma > ma.shift(20))).astype(int) - ((c < ma) & (ma < ma.shift(20))).astype(int)
    return v.shift(1).fillna(0).to_numpy().astype(int)        # 第 d 天用到 d-1
# 标普要从更早算起才有 200 日线：用全长 SPY 算完再对齐
full = spy.loc[:"2021-12-31"]
标普 = {}
for n in (200, 150):
    ma = full.rolling(n, min_periods=n).mean()
    v = ((full > ma) & (ma > ma.shift(20))).astype(int) - ((full < ma) & (ma < ma.shift(20))).astype(int)
    标普[f"标普{n}日线"] = v.shift(1).reindex(pd.DatetimeIndex(idx)).ffill().fillna(0).to_numpy().astype(int)
# ---- 个股 30 周线 ----
Cd = pd.DataFrame(C, index=pd.DatetimeIndex(idx))
wk = Cd.resample("W-FRI").last()
ma = wk.rolling(30, min_periods=30).mean()
sw = ((wk > ma) & (ma > ma.shift(4))).astype(int) - ((wk < ma) & (ma < ma.shift(4))).astype(int)
pos = np.searchsorted(wk.index.values, np.asarray(idx, dtype="datetime64[ns]"), side="left") - 1
个股30周 = np.where((pos >= 0)[:, None], sw.to_numpy()[np.clip(pos, 0, None)], 0).astype(int)
标签们 = {k: np.repeat(v[:, None], ns, axis=1) for k, v in 标普.items()}
标签们["个股30周线"] = 个股30周
名 = {1: "涨", -1: "跌", 0: "震荡"}

# ---- 一、碰止损那天分组 ----
现 = K.跑组("现在的做法", 粒="1h"); 确 = K.跑组("收盘确认", 粒="1h", 止="收盘确认")
现 = 现[现.成交 == True].set_index("q"); 确 = 确[确.成交 == True].set_index("q")
碰 = 现[现.出因 == "止损"].copy()
碰["日"] = 碰.出日.astype(int); 碰["j"] = [int(D["JJ"][q]) for q in 碰.index]
# 收回的口径：碰止损那天日线收盘 ≥ 止损成交价（跳空低开的按开盘价）
碰["收回"] = [bool(np.isfinite(C[d, j]) and C[d, j] >= L_[-1][2]) for d, j, L_ in zip(碰.日, 碰.j, 碰.legs)]
碰["差R"] = 确.R.reindex(碰.index) - 碰.R
rows = []
for k, lab in 标签们.items():
    g = 碰.assign(周期=[名[int(lab[d, j])] for d, j in zip(碰.日, 碰.j)])
    for 周期, h in g.groupby("周期"):
        rows.append(dict(段=段, 大周期=k, 周期=周期, 碰止损笔数=len(h), 当天收回止损上方pct=h.收回.mean() * 100,
                         等收盘比碰到就走_每笔R=h.差R.mean(), 中位=h.差R.median(), 变好笔=int((h.差R > 0.01).sum()), 变差笔=int((h.差R < -0.01).sum()),
                         等收盘那笔R_均=确.R.reindex(h.index).mean(), 碰到就走那笔R_均=h.R.mean()))
    g2 = g.assign(周期="合计")
    h = g2; rows.append(dict(段=段, 大周期=k, 周期="合计", 碰止损笔数=len(h), 当天收回止损上方pct=h.收回.mean() * 100, 等收盘比碰到就走_每笔R=h.差R.mean(), 中位=h.差R.median(),
                             变好笔=int((h.差R > 0.01).sum()), 变差笔=int((h.差R < -0.01).sum()), 等收盘那笔R_均=确.R.reindex(h.index).mean(), 碰到就走那笔R_均=h.R.mean()))
T1 = pd.DataFrame(rows).round(3); T1.to_csv(os.path.join(OUT, f"补跑1_碰止损那天分大周期_段{段}.csv"), index=False, encoding="utf-8-sig"); print(T1.to_string(), flush=True)


# ---- 二、合起来的规矩 + 账户（多报 2008、2020 年 3 月）----
def 账户2(df, 名_):
    m = K.账户(df, 名_)
    # 再跑一遍拿净值（K.账户 内部没回传净值）
    ed = D["ed"].copy(); ef = D["ef"].copy(); ep = D["ep"].copy(); rps = D["rps"].copy(); a0 = D["a0"].copy(); 用 = D["用"].copy(); 用[:] = False
    for x in df.itertuples():
        if not x.成交: continue
        q = x.q; L_ = x.legs; ed[q] = -1; ef[q] = 0; ep[q] = 0
        for i, (d_, f_, p_) in enumerate(L_[:4]): ed[q, i] = d_; ef[q, i] = f_; ep[q, i] = p_
        rps[q] = x.risk; a0[q] = K.ATR[max(L_[0][0] - 1, 0), D["JJ"][q]]; 用[q] = True
    D2 = dict(D); D2.update(ed=ed, ef=ef, ep=ep, rps=rps, a0=a0, d0=K.D2016)
    X = np.full(D["nE"], -1, np.int64)
    for q in np.flatnonzero(用): X[q] = ed[q][ed[q] >= 0].max()
    D2["X"] = X; eq = pd.Series(M.跑(D2, 用=用)[0][K.D2016:], index=pd.DatetimeIndex(idx[K.D2016:]))
    mo = eq.resample("ME").last(); mr = (mo / mo.shift(1) - 1) * 100
    m["2020年3月pct"] = round(float(mr.get(pd.Timestamp("2020-03-31"), np.nan)), 1) if 段 == "二" else None
    m["2008年pct"] = m["分年pct"].get(2008)
    return m


组们 = [("现在的做法", dict(粒="1h")), ("收盘确认才走", dict(粒="1h", 止="收盘确认"))]
账 = []
for 名_, kw in 组们:
    df = K.跑组(名_, **kw); a = 账户2(df, 名_); 账.append(a); print(名_, a["年化pct"], a["最深亏损pct"], a["2008年pct"], a["2020年3月pct"], flush=True)
for k, lab in 标签们.items():
    K.等收 = lab == 1
    df = K.跑组(f"合起来·{k}", 粒="1h", 止="分行情"); a = 账户2(df, f"合起来·{k}（涨时等收盘、其余碰到就走）"); 账.append(a)
    print(a["组"], a["年化pct"], a["最深亏损pct"], a["2008年pct"], a["2020年3月pct"], round(time.time() - t0), flush=True)
json.dump(账, open(os.path.join(OUT, f"补跑1_账户_段{段}.json"), "w"), ensure_ascii=False, default=float, indent=1)

# ---- 三、随机打乱（标普 200 日线那版；每天的涨/不涨在日子之间打乱）----
lab = 标普["标普200日线"] == 1
rr = []
for i in range(N随机):
    p = rng.permutation(lab)
    K.等收 = np.repeat(p[:, None], ns, axis=1)
    df = K.跑组("打乱", 粒="1h", 止="分行情"); m = K.账户(df, "打乱")
    rr.append(dict(次=i, 年化pct=m["年化pct"], 最深亏损pct=m["最深亏损pct"]))
    if i % 20 == 0: print("打乱", i, round(time.time() - t0), flush=True)
R = pd.DataFrame(rr); R.to_csv(os.path.join(OUT, f"补跑1_打乱_段{段}.csv"), index=False)
真 = [a for a in 账 if a["组"].startswith("合起来·标普200日线")][0]
print("真的 每年", 真["年化pct"], "打乱里不低于它的比例", (R.年化pct >= 真["年化pct"]).mean(), "打乱中位", R.年化pct.median(),
      "最深亏损：打乱里不浅于它的比例", (R.最深亏损pct >= 真["最深亏损pct"]).mean(), "打乱中位", R.最深亏损pct.median())
print("DONE", round(time.time() - t0))
