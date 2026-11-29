# -*- coding: utf-8 -*-
"""任务板 · 跑批老会话第 1 件：「突破后等回踩接」只有四成成交，没成交的那六成怎么补（2026-11-29）。引擎外，engine/ 不动。

大白话：同一批箱体突破，换几种进法，全部按「每一次突破机会」摊（没成交的那次记 0R），和「只等」「只追」并排，再和随机进场 1,000 次比。

底子照丁《880》（= 《543》找突破 + 《650》挂单 / 出场 / 随机日，一行不改，只换票）：
  · 2005–2014：丁补全的池子（《695》，本目录 烤补全面板_省内存_1129.py 现烤），突破当天在流动性池（中档）里才算；剔掉《875》那 5 只票的那几段。
  · 2015–2021：2015 那张面板，流动性池照《880》现算。2021-12-31 以后不读。留出池不碰。只做个股。
  · 突破那只票之前至少 5 次走完的突破才算；挂单深度 = 同一天之前所有票走完的突破合在一起的回踩深度中位数（占比 < 1/3 时就突破当天追）。
  · 止损：进场那根最低价下 0.5 倍 ATR；出场：1.5R 平一半、剩下挪到成本，最多 120 天；成本单边 5 个基点。
进法（t = 突破那天，L = 起涨线，A = 突破那天 ATR，d = 深度中位数，挂单价 = L − d·A，等 20 根）：
  · 只等：挂单价等 20 根。                     · 只追：突破当天收盘进。
  · ① 等 N 天不回踩就追（N = 3 / 5 / 10）：前 N 根里碰到挂单价就照「只等」成交；N 根都没碰到，第 N 根收盘进，止损 = 那根最低价下 0.5 ATR。
       另报一版止损放在突破那根最低价下 0.5 ATR（第 N 根收盘已经在它下面的，不进）。
  · ② 突破当天先进一半、另一半挂单等回踩：这一次的 R = 0.5 × 追的 R + 0.5 × 等的 R（没等到的那一半记 0）。
  · ③ 挂得浅一点：深度改成 d 的 一半 / 四分之一（另报 四分之三，相邻档）。
  · ④ 回踩到了以后，等一根收回来的 K 线再进（还在 20 根里）：碰到挂单价那根起，第一根收盘 > 挂单价（甲）/ > 起涨线（乙）的，收盘进；
       止损 = 从碰到那根到进场那根的最低价下 0.5 ATR（就是那根针尖外）。
「摊到每一次突破」：每笔 R 加起来 ÷ 突破次数（没成交的记 0）。② 算法本身就是每次突破一个数。
「去掉最好 1%」：每一段里所有进法都去掉同样多的最好那几次（= 突破次数的 1%），再 ÷ 突破次数。
「扣标普」：每笔 R − 同持有期 SPY 复权涨幅 × 进场价 ÷ 每股风险（照《650》，按整笔拿到最后扣，偏狠），再摊到每次突破。
随机进场（照《650》《880》）：每一次突破在第 1~20 天随机挑一天收盘进；从同一段的突破里抽 突破次数 那么多次，1,000 次；它每次都成交，所以「每次突破」= 「每笔」。95 分位以上算过。
脏数据（《608》#159）：持仓可能覆盖到的那段（突破那根到之后 140 根）里，相邻两根有效收盘涨 ≥ 1.8 倍的，这次突破整次不算。
   只剔涨的：跌 ≥ 1.8 倍里有真破产（清零那根），剔了会把退市的亏损又剔掉。另报不剔的一版。
用法：python3 补没成交_1129.py 新|2015
"""
import os, sys, io, json, bisect, importlib.util, glob
import numpy as np, pandas as pd, pyarrow.parquet as pq
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
SRC = os.path.join(ROOT, "probe/每只票的脾气_1129")
for f in glob.glob(os.path.join(SRC, "__pycache__", "*.nb*")): os.remove(f)          # 《880》说的 numba 缓存坑
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲543", os.path.join(SRC, "习惯甲_突破后回踩_1129.py")); 筛 = mod("筛650", os.path.join(SRC, "筛子加在突破上_859_1129.py"))
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
出场 = 筛.出场; 挂单 = 筛.挂单; 随机日 = 筛.随机日
池 = sys.argv[1]
hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); hs = set(hold["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
BUF = 0.5


@njit
def 等N追(o, h, l, c, atr, t, lim, N, 止损在突破那根):
    n = len(c)
    if lim < 0: return 挂单(o, h, l, c, atr, t, lim, BUF)
    for j in range(t + 1, min(n, t + 1 + N)):
        if np.isnan(l[j]): continue
        if l[j] <= lim:
            E = min(o[j], lim) if not np.isnan(o[j]) else lim; S = l[j] - BUF * atr[j]
            R, x = 出场(o, h, l, c, j, E, S); return R, j, x, E / (E - S)
    k = t + N
    while k < n and np.isnan(c[k]): k += 1
    if k >= n or k > t + 20: return np.nan, -1, -1, np.nan
    E = c[k]; S = (l[t] - BUF * atr[t]) if 止损在突破那根 else (l[k] - BUF * atr[k])
    if not (E > S): return np.nan, -1, -1, np.nan
    R, x = 出场(o, h, l, c, k, E, S); return R, k, x, E / (E - S)


@njit
def 收回来再进(o, h, l, c, atr, t, lim, ref):
    n = len(c)
    if lim < 0: return 挂单(o, h, l, c, atr, t, lim, BUF)
    j0 = -1
    for j in range(t + 1, min(n, t + 21)):
        if np.isnan(l[j]): continue
        if l[j] <= lim: j0 = j; break
    if j0 < 0: return np.nan, -1, -1, np.nan
    lo = np.inf
    for m in range(j0, min(n, t + 21)):
        if np.isnan(c[m]): continue
        lo = min(lo, l[m])
        if c[m] > ref:
            E = c[m]; S = lo - BUF * atr[m]
            if not (E > S): return np.nan, -1, -1, np.nan
            R, x = 出场(o, h, l, c, m, E, S); return R, m, x, E / (E - S)
    return np.nan, -1, -1, np.nan


def 读新面板():
    P = {}
    for f in ("open", "high", "low", "close", "volume"):
        d = pd.read_parquet(os.path.join(HERE, f"面板_补退市_{f}.parquet")); d.index = pd.to_datetime(d.index); P[f] = d
    return P


# ---------- 1) 票和流动性池（照《880》） ----------
if 池 == "新":
    P = 读新面板(); MK = E.掩膜("新", "中"); 起, 止 = "2005-01-01", "2014-12-31"
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); 起, 止 = "2015-01-01", "2021-12-31"
    P = {f: d.loc[:止] for f, d in P.items()}
    MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet"))
syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hs and s in P["close"].columns]
idx = P["close"].index; print(池, "池子里出现过的票", len(syms), flush=True)
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
spy_i = spy.reindex(idx).to_numpy(float)

ALL = []; ARR = {}; MKr = MK.reindex(idx).fillna(False)
for s in syms:
    a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
    a = [np.where(x == 0, 1e-4, x) if k < 4 else x for k, x in enumerate(a)]
    o, h, l, c, v = a
    ev, atr = 甲.找突破(o, h, l, c, v)
    # 脏数据：相邻两根有效收盘涨 ≥ 1.8 倍
    cv = np.flatnonzero(np.isfinite(c)); jump = np.zeros(len(c), bool)
    if len(cv) > 1: r = c[cv[1:]] / c[cv[:-1]]; jump[cv[1:][r >= 1.8]] = True
    cj = np.r_[0, np.cumsum(jump)]
    ARR[s] = (o, h, l, c, atr); m = MKr[s].to_numpy()
    for e in ev:
        i = e["i"]; j2 = min(len(c), i + 141)
        ALL.append(dict(e, 在池=bool(m[i]), 票=s, 类="个股", 日=idx[i], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01"),
                        跳变=bool(cj[j2] - cj[i + 1] > 0)))
del P
Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True); print("全部突破", len(Ev), flush=True)

# ---------- 2) 往前推、只用走完的老突破（照《880》） ----------
D = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0; 票记 = {}; 类记 = {}
def 加(dic, k, 踩, 深):
    x = dic.setdefault(k, [0, 0, []]); x[0] += 1
    if 踩: x[1] += 1; bisect.insort(x[2], 深)
def 读(x):
    if x is None or x[0] == 0: return 0, np.nan, np.nan
    dl = x[2]; m_ = len(dl)
    return x[0], x[1] / x[0], (np.nan if m_ == 0 else (dl[m_ // 2] if m_ % 2 else 0.5 * (dl[m_ // 2 - 1] + dl[m_ // 2])))

进法表 = [("只等", "挂", 1.0), ("只追", "追", None),
          ("①等3天不回踩就追", "N", 3), ("①等5天不回踩就追", "N", 5), ("①等10天不回踩就追", "N", 10),
          ("①等3天就追_止损在突破那根", "N突", 3), ("①等5天就追_止损在突破那根", "N突", 5), ("①等10天就追_止损在突破那根", "N突", 10),
          ("③挂浅_深度×3/4", "挂", 0.75), ("③挂浅_深度×1/2", "挂", 0.5), ("③挂浅_深度×1/4", "挂", 0.25),
          ("④收回来再进_收过挂单价", "收挂", None), ("④收回来再进_收过起涨线", "收线", None)]
rows = []; RND = []
for r in Ev.itertuples():
    d64 = np.datetime64(r.日)
    while ptr < len(D) and dW[ptr] < d64:
        q_ = D.iloc[ptr]; 加(票记, q_.票, q_.踩, q_.深); 加(类记, q_.类, q_.踩, q_.深); ptr += 1
    n_own, _, _ = 读(票记.get(r.票))
    if n_own < 5 or not r.在池 or not (pd.Timestamp(起) <= r.日 <= pd.Timestamp(止)): continue
    if 池 == "新" and r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]): continue
    _, p_all, d_all = 读(类记.get("个股"))
    无深度 = (not np.isfinite(p_all) or p_all < 1 / 3 or not np.isfinite(d_all))
    o, h, l, c, atr = ARR[r.票]; t = r.i
    rec = dict(票=r.票, 日=r.日, 跳变=r.跳变, 深度中位=d_all, 无深度就追=无深度)
    for nm, kind, p in 进法表:
        if kind == "挂": lim = -1.0 if 无深度 else r.L - d_all * p * r.A; R, k, x, lev = 挂单(o, h, l, c, atr, t, lim, BUF)
        elif kind == "追": R, k, x, lev = 挂单(o, h, l, c, atr, t, -1.0, BUF)
        else:
            lim = -1.0 if 无深度 else r.L - d_all * r.A
            if kind in ("N", "N突"): R, k, x, lev = 等N追(o, h, l, c, atr, t, lim, p, kind == "N突")
            else: R, k, x, lev = 收回来再进(o, h, l, c, atr, t, lim, lim if kind == "收挂" else r.L)
        b = (spy_i[x] / spy_i[k] - 1) * lev if (k >= 0 and x >= 0 and np.isfinite(spy_i[k]) and np.isfinite(spy_i[x])) else np.nan
        rec[nm] = R; rec[nm + "|扣标普"] = (R - b) if np.isfinite(b) else (np.nan if not np.isfinite(R) else R)
    out = np.full(20, np.nan); 随机日(o, h, l, c, atr, t, BUF, out); RND.append(out); rows.append(rec)
X = pd.DataFrame(rows)
X["②先进一半另一半等"] = 0.5 * X["只追"].fillna(0) + 0.5 * X["只等"].fillna(0)
X["②先进一半另一半等|扣标普"] = 0.5 * X["只追|扣标普"].fillna(0) + 0.5 * X["只等|扣标普"].fillna(0)
X.loc[X["只追"].isna(), ["②先进一半另一半等", "②先进一半另一半等|扣标普"]] = np.nan          # 追都进不去的（风险 ≤ 0）这次不算
RD = np.array(RND); X.to_parquet(os.path.join(OUT, f"逐次_{池}.parquet")); np.save(os.path.join(OUT, f"随机日_R_{池}.npy"), RD)
print("够格的突破", len(X), "其中带跳变", int(X.跳变.sum()), flush=True)

# ---------- 3) 出表 ----------
进法名 = ["只等", "只追", "②先进一半另一半等"] + [nm for nm, _, _ in 进法表[2:]]
def 表(m, 版本):
    g = X[m].reset_index(drop=True); rd = RD[m.to_numpy()]; N = len(g); 去 = max(1, int(N * 0.01)); rng = np.random.default_rng(8591)
    rnd = np.array([np.nanmean(rd[rng.integers(0, N, N), rng.integers(0, 20, N)]) for _ in range(1000)])
    T = []
    for nm in 进法名:
        R = g[nm].to_numpy(float); B = g[nm + "|扣标普"].to_numpy(float); 进 = np.isfinite(R); r = R[进]
        z = np.where(进, R, 0.0); zb = np.where(np.isfinite(B), B, 0.0)
        st = 甲.统计(r) if len(r) else {}
        cs = np.cumsum(z[np.argsort(g.日.to_numpy(), kind="stable")])
        T.append(dict(段="2005-2014" if 池 == "新" else "2015-2021", 版本=版本, 进法=nm, 突破次数=N, 成交pct=round(进.mean() * 100, 1),
                      每次突破R=round(z.mean(), 3), 每笔R=st.get("每笔R"), 赚钱笔pct=st.get("赚钱笔pct"), 利润因子=st.get("利润因子"),
                      t_每次突破=round(z.mean() / (z.std(ddof=1) / np.sqrt(N)), 2),
                      去掉最好1pct每次R=round(np.sort(z)[:-去].sum() / N, 3), 扣标普每次R=round(zb.mean(), 3), 总R=round(z.sum(), 1),
                      最深亏损R=round(float((cs - np.maximum.accumulate(np.r_[0, cs])[1:]).min()), 1),
                      随机_中位=round(np.median(rnd), 3), 随机_95分位=round(np.percentile(rnd, 95), 3), 排在随机第几分位=round((rnd < z.mean()).mean() * 100, 1),
                      每年=json.dumps({str(y): round(float(v), 3) for y, v in pd.Series(z).groupby(g.日.dt.year).mean().items()}, ensure_ascii=False)))
    T.append(dict(段="2005-2014" if 池 == "新" else "2015-2021", 版本=版本, 进法="随机哪天进（尺子）", 突破次数=N, 成交pct=100.0, 每次突破R=round(float(np.nanmean(rd)), 3)))
    return T
T = 表(~X.跳变, "剔跳变（主）") + 表(pd.Series(True, index=X.index), "不剔跳变")
T = pd.DataFrame(T); T.to_csv(os.path.join(OUT, f"表_{池}.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30)
print(T.drop(columns=["每年"]).to_string(index=False)); print("DONE")
