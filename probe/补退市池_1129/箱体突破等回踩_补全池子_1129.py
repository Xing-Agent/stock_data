# -*- coding: utf-8 -*-
"""任务板 · 丁第 1 件：「箱体突破后等回踩接」在补全的池子里重跑（丁 · 2026-11-29）

大白话：跑批《543》《650》的「箱体突破 → 挂单等回踩 / 突破就追 / 随机哪天进」三样，原来只用了 632 只 2004 年就有数据的老票，
没有后来退市的公司，也没有 2004 年以后才上市的公司。这里一个算法不改（直接调《543》的 找突破()、《650》的 挂单()、随机日()），只换票：
  · 2005–2014「新」：补了退市股的面板（《695》），只在那只票当天在流动性池（中档）里的突破才算
  · 2005–2014「旧」：原来的面板 + 原来的流动性池（只为分清差别从哪来）
  · 2015–2021：2015 那张面板（2,808 只，972 只后来退市，本来就是全的），流动性池用同一条规则现算（收盘 ≥5、20 日均成交额 ≥1,000 万、满 60 天，季度调）
     ⚠ 这张面板从 2014-01-02 才有数，「之前至少 5 次走完的突破」要从 2014 年起攒，所以 2015–2016 的笔数会比《650》少
共同：突破当天那只票必须在流动性池里才下单；「之前的突破」照《543》算这只票全部的突破（不管当时在不在池子里），
      「同类合在一起」= 池子里出现过的全部票的全部突破。
      2005–2014 先剔掉《875》那 5 只票的那几段（按突破日）。2021-12-31 以后不读。
另出：去掉《696》那 169 只疑似漏记拆股的票以后的一版。
用法：python3 箱体突破等回踩_补全池子_1129.py 新|旧|2015
"""
import os, sys, io, json, bisect, importlib.util
import numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
SRC = os.path.join(ROOT, "probe/每只票的脾气_1129")
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲543", os.path.join(SRC, "习惯甲_突破后回踩_1129.py")); 筛 = mod("筛650", os.path.join(SRC, "筛子加在突破上_859_1129.py"))
import 环境2004补退市_1129 as E
池 = sys.argv[1]; OUT = os.path.join(HERE, "out_箱体突破"); os.makedirs(OUT, exist_ok=True)
hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); hs = set(hold["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}

if 池 in ("新", "旧"):
    P = E.读面板(E.路[池]["面板"]); MK = E.掩膜(池, "中"); 起, 止 = "2005-01-01", "2014-12-31"
    P = {f: d.loc[:止] for f, d in P.items()}
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); 起, 止 = "2015-01-01", "2021-12-31"
    P = {f: d.loc[:止] for f, d in P.items()}                 # 2022 以后不读
    dev = set(hold["研发池名单"]) - hs
    cl = P["close"][[s for s in P["close"].columns if s in dev]]; vo = P["volume"][cl.columns]
    adv = (cl * vo).rolling(20, min_periods=20).mean(); bars = cl.notna().cumsum()
    idx = cl.index; perf = idx[(idx >= 起) & (idx <= 止)]; q = pd.Series(perf.quarter, index=perf)
    调 = [perf[0]] + [d for d, a, b in zip(perf[1:], q.values[1:], q.values[:-1]) if a != b]
    MK = pd.DataFrame(False, index=perf, columns=cl.columns); 在 = np.zeros(cl.shape[1], bool)
    for k, d in enumerate(调):
        i = idx.get_loc(d); c_, a_, n_ = cl.iloc[i - 1].to_numpy(), adv.iloc[i - 1].to_numpy(), bars.iloc[i - 1].to_numpy()
        在 = np.where(在, (c_ >= 4) & (a_ >= 8e6) & (n_ >= 60), (c_ >= 5) & (a_ >= 1e7) & (n_ >= 60)) & np.isfinite(c_)
        end = 调[k + 1] if k + 1 < len(调) else None; seg = perf[(perf >= d) & ((perf < end) if end is not None else True)]; MK.loc[seg] = 在
    MK.to_parquet(os.path.join(OUT, "流动性池掩膜_2015到2021_中_1129.parquet"))
syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hs and s in P["close"].columns]
print(池, "池子里出现过的票", len(syms), flush=True)
idx = P["close"].index
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
flag = set(pd.read_csv(os.path.join(HERE, "疑似漏记拆股并股_新补进来的票_1129.csv")).代码) if 池 == "新" else set()

# 1) 每只票找突破（照《543》），只留突破当天在池子里的
ALL = []; ARR = {}
MKr = MK.reindex(idx).fillna(False)
for s in syms:
    a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
    a = [np.where(x == 0, 1e-4, x) if f != "volume" else x for x, f in zip(a, ("o", "h", "l", "c", "volume"))]   # 破产清零那根 0 价 → 0.0001 美元（等于亏光）
    o, h, l, c, v = a
    ev, atr = 甲.找突破(o, h, l, c, v); ARR[s] = (o, h, l, c, v, atr); m = MKr[s].to_numpy()
    for e in ev:
        ALL.append(dict(e, 在池=bool(m[e["i"]]), 票=s, 类="个股", 日=idx[e["i"]], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01")))
Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True)
print("全部突破", len(Ev), "其中当天在池子里", int(Ev.在池.sum()), flush=True)

# 2) 按日期往前推、只用已经走完的老突破（照《543》主程序，只留 照合在一起 / 突破就追，缓冲 0.5）
D = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0; 票记 = {}; 类记 = {}
def 加(dic, k, 踩, 深):
    x = dic.setdefault(k, [0, 0, []]); x[0] += 1
    if 踩: x[1] += 1; bisect.insort(x[2], 深)
def 读(x):
    if x is None or x[0] == 0: return 0, np.nan, np.nan
    dl = x[2]; m_ = len(dl)
    return x[0], x[1] / x[0], (np.nan if m_ == 0 else (dl[m_ // 2] if m_ % 2 else 0.5 * (dl[m_ // 2 - 1] + dl[m_ // 2])))
rows = []; RND = []
for r in Ev.itertuples():
    d64 = np.datetime64(r.日)
    while ptr < len(D) and dW[ptr] < d64:
        q_ = D.iloc[ptr]; 加(票记, q_.票, q_.踩, q_.深); 加(类记, q_.类, q_.踩, q_.深); ptr += 1
    n_own, _, _ = 读(票记.get(r.票))
    if n_own < 5 or not r.在池 or not (pd.Timestamp(起) <= r.日 <= pd.Timestamp(止)): continue
    if r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]) and 池 != "2015": continue
    _, p_all, d_all = 读(类记.get("个股"))
    lim = -1.0 if (not np.isfinite(p_all) or p_all < 1 / 3 or not np.isfinite(d_all)) else r.L - d_all * r.A
    o, h, l, c, v, atr = ARR[r.票]; t = r.i
    rec = dict(票=r.票, 日=r.日, 之前次数=n_own, 合占比=p_all, 合深度=d_all, 疑似漏记拆股=r.票 in flag)
    for nm, lm in (("等回踩", lim), ("突破就追", -1.0)):
        R, k, x, lev = 筛.挂单(o, h, l, c, atr, t, lm, 0.5); b = np.nan
        if k >= 0 and x >= 0 and idx[k] in spy.index and idx[x] in spy.index: b = (spy[idx[x]] / spy[idx[k]] - 1) * lev
        rec[nm + "_R"] = R; rec[nm + "_扣标普"] = R - b if np.isfinite(b) else np.nan; rec[nm + "_进场日"] = idx[k] if k >= 0 else pd.NaT
    out = np.full(20, np.nan); 筛.随机日(o, h, l, c, atr, t, 0.5, out); RND.append(out); rows.append(rec)
X = pd.DataFrame(rows); X.to_parquet(os.path.join(OUT, f"逐次_{池}.parquet")); RD = np.array(RND); np.save(os.path.join(OUT, f"随机日_R_{池}.npy"), RD)
print("够格的突破", len(X), flush=True)

# 3) 出表（照《650》出表的算法；随机 1,000 次 = 从同一段全部够格突破里抽一样多笔、每笔随机挑第 1~20 天）
rng = np.random.default_rng(8591)
def 随机(pool_ix, N):
    res = np.empty(1000)
    for q_ in range(1000):
        ev = rng.choice(pool_ix, N, replace=len(pool_ix) < N); d = rng.integers(0, 20, N); res[q_] = np.nanmean(RD[ev, d])
    return res
def 一行(g, ix, 进法, 名):
    r = g[进法 + "_R"].dropna().to_numpy(); b = g[进法 + "_扣标普"].dropna().to_numpy(); n = len(r); s = np.sort(r)
    st = 甲.统计(r); 甲_ = 随机(ix, n) if n else np.full(1000, np.nan)
    return dict(池=池, 版本=名, 进法=进法, 突破次数=len(g), 成交pct=round(n / len(g) * 100, 1), 笔数=n, 每笔R=st.get("每笔R"), 中位R=st.get("中位R"), 赚钱笔pct=st.get("赚钱笔pct"),
                利润因子=st.get("利润因子"), t=st.get("t"), 最深亏损R=st.get("最深亏损R"), 去掉最好1pct每笔R=round(s[: max(1, int(n * 0.99))].mean(), 3) if n else np.nan,
                扣标普每笔R=round(b.mean(), 3) if len(b) else np.nan, 总R=round(r.sum(), 1), 亏光的笔数=int((r < -5).sum()),
                随机_中位=round(np.nanmedian(甲_), 3), 随机_95pct=round(np.nanpercentile(甲_, 95), 3), 排在随机第几分位=round((甲_ < r.mean()).mean() * 100, 1) if n else np.nan,
                每年_笔数和每笔R=json.dumps({str(y): [int(gy.notna().sum()), round(float(gy.mean()), 3)] for y, gy in g.assign(y=g.日.dt.year).groupby("y")[进法 + "_R"] if gy.notna().any()}, ensure_ascii=False))
T = []
ix_all = np.arange(len(X))
for 名, m in (("全部", np.ones(len(X), bool)), ("去掉疑似漏记拆股的票", ~X.疑似漏记拆股.to_numpy())):
    if 名 != "全部" and m.all(): continue
    g = X[m]; ix = ix_all[m]
    for 进法 in ("等回踩", "突破就追"): T.append(一行(g, ix, 进法, 名))
    rr = RD[ix]; T.append(dict(池=池, 版本=名, 进法="随机哪天进(每个突破 20 天全算)", 突破次数=len(g), 笔数=int(np.isfinite(rr).sum()), 每笔R=round(float(np.nanmean(rr)), 3)))
T = pd.DataFrame(T); T.to_csv(os.path.join(OUT, f"表_{池}.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); print(T.drop(columns=["每年_笔数和每笔R"], errors="ignore").to_string(index=False)); print("DONE")
