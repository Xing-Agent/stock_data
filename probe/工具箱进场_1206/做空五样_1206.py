# -*- coding: utf-8 -*-
"""《994》第二包 · 做空专用里没试过的五样（toolbox.md 第八节）。跑批老会话 · 2026-12-06。引擎外，engine/ 不动。只读到 2021-12-31。
数据和池子直接借《993》做空三样_1206.py 的前半段（含退市的流动性池、留出池不碰、《875》剔掉、拆股嫌疑剔掉、ATR20 等）。
用法：python3 做空五样_1206.py 一|二|ETF

出场（五样一样，照底子做多那套镜像过来，不换）：t+1 开盘空；进场那天收盘后挂止损 = 进场那天最高 + 0.5 ATR20（第二天起作用）；
  赚到 1.5R 平一半、止损挪到进场价；最多拿 120 天（另报一版最多 20 天）。成本进出各 5 个基点 + 借券费年 1%。

下单那一刻知道什么：信号全部用 t 日收盘以后已知的数；进场 t+1 开盘；止损用进场那天最高，进场那天收盘后才挂，不用来决定做不做、空多少。

五样（相邻三档）：
  S1 第四阶段才空：收盘今天才跌破 150 日线（30 周线），且 150 日线比 10 / 20 / 40 天前低（掉头向下）。
  S2 熊市旗形下破：旗杆 = 旗面开始前 10 天里从最高收到旗面起点跌了 ≥ 10 / 15 / 20%；旗面 = 10~20 天横着，最高到最低不超过起点价的 12%，
      旗面均量 < 旗面开始前 50 天均量，旗面最高没超过旗杆起点；t 日收盘跌破旗面最低、量 ≥ 1.5 × 前 50 天均量。
  S3 假突破诱多后空：t 日最高刺穿前 42 / 63 / 84 天（两、三、四个月）的最高，收盘又回到那条线下面，收在全天低位（(收−低)÷(高−低) ≤ 0.25）。
      书上说的是板块 / 指数 ETF，ETF 一套、个股一套都跑。
  S4 挑最弱的板块空（只 ETF）：11 个行业 ETF 里，63 天比 SPY 弱得最多的那一只（相邻：最弱 1 只 / 最弱 2 只 / 42 天里最弱 1 只），当天收盘跌破前 20 天最低 → 空。
  S5 最后一个平台失败：箱体突破（同《543》找突破）以后 10 天内，某天收盘跌回箱顶线下面、量 ≥ 1.5 / 1.3 / 2.0 × 前 50 天均量 → 空。
      平台数照《990》：站在 200 日线上方连着第几个突破（中间收盘跌破过 200 日线就从 1 重数）。
适用条件（大条件只用三样里的「标普在 200 日线上 / 下」；小条件用工具自己的「前提」）：
  S1：适用 = 标普在 200 日线下（大盘也在走弱）；不适用 = 标普在上。
  S2：适用 = 标普在 200 日线下；不适用 = 在上。
  S3：适用 = 标普在 200 日线下（熊市）；不适用 = 在上。
  S4：适用 = 标普在 200 日线下；不适用 = 在上。
  S5：适用 = 标普在 200 日线下 且 第 4 个平台以后；不适用 = 标普在上 且 第 1~2 个平台。
随机对照：同一天、同一批票（个股 = 池子；ETF = 那 23 只）里随机挑一只，t+1 开盘空，同样的出场，抽 300 次。
"""
import os, sys, io, json, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
段 = sys.argv[1]; FEE = 0.0005; 借 = 0.01; rng = np.random.default_rng(9945)


@njit(cache=False)
def 空(o, h, l, c, atr, e, maxd):
    """镜像底子：e 那根开盘空；e 收盘后止损 = h[e] + 0.5 atr[e]；1.5R 平一半挪成本；最多 maxd 根。返回 (每股赚, R, 出场根, 拿几根)。"""
    n = len(c); ent = o[e]
    if not np.isfinite(ent) or not np.isfinite(h[e]) or not np.isfinite(atr[e]): return np.nan, np.nan, -1, 0
    st = h[e] + 0.5 * atr[e]; R = st - ent
    if not (R > 0): return np.nan, np.nan, -1, 0
    got = 0.0; pos = 1.0; half = False; last = e
    for i in range(e + 1, min(n, e + maxd)):
        if not np.isfinite(c[i]): break
        last = i
        if h[i] >= st:
            px = max(o[i], st) if np.isfinite(o[i]) else st
            return got + pos * (ent - px), R, i, i - e + 1
        if not half:
            tg = ent - 1.5 * R
            if l[i] <= tg:
                px = min(o[i], tg) if np.isfinite(o[i]) else tg
                got += 0.5 * (ent - px); pos = 0.5; half = True; st = ent
    return got + pos * (ent - c[last]), R, last, last - e + 1


def 收(p): return pd.read_csv(os.path.join(ROOT, p), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]

if 段 == "ETF":
    ETFS = ["SPY", "QQQ", "DIA", "IWM", "SMH", "KRE", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]
    SECT = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]
    D = {s: pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"] for s in ETFS}
    idx = D["SPY"].index; syms = ETFS
    O, Hh, Lw, C, V = (pd.DataFrame({s: D[s][f] for s in ETFS}).reindex(idx).to_numpy(float) for f in ("open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"))
    MKa = np.isfinite(C); 跳 = np.zeros(C.shape, np.int32)
    spyC = C[:, 0]; s200a = pd.Series(spyC).rolling(200).mean().to_numpy(); 标200上 = spyC > s200a
    qqq = 收("market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv"); rsp = 收("market_ext_1105/指数ETF长历史_1120/RSP_日线.csv"); iwm = 收("market_ext_1105/指数ETF长历史_1120/IWM_日线.csv"); spy = 收("market_ext_1105/ETF和币_1120/日线/SPY_日线.csv")
    rq = (qqq / rsp).pct_change(63).reindex(idx).ffill(); ri = (iwm / spy).pct_change(63).reindex(idx).ffill()
    带 = np.where((ri > 0) & (ri >= rq), "小票带", np.where((rq > 0) & (rq > ri), "大科技带", "都不带")); 带[(rq.isna() | ri.isna()).to_numpy()] = "没数据"
    nd, ns = C.shape; pc = np.vstack([np.full((1, ns), np.nan), C[:-1]])
    ATR = pd.DataFrame(np.nanmax(np.stack([Hh - Lw, np.abs(Hh - pc), np.abs(Lw - pc)]), axis=0)).rolling(20, min_periods=20).mean().to_numpy()
    VMA50p = pd.DataFrame(V).rolling(50, min_periods=40).mean().shift(1).to_numpy()
    rng_t = range(260, nd - 1)
else:
    src = open(os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
    g = {"__file__": os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), "__name__": "x"}; sys.argv = ["x", 段]
    exec(compile(src, "做空三样前半", "exec"), g)
    for k in ("O", "Hh", "Lw", "C", "V", "MKa", "ATR", "MA50", "VMA50p", "跳", "idx", "syms", "nd", "ns", "标200上", "带", "i0"): globals()[k] = g[k]
    rng_t = range(max(i0, 260), nd - 1)
    sys.argv = ["x", 段]

股性缓存 = {}
def 股性(j, t):
    if (j, t) not in 股性缓存:
        a = ATR[max(t - 251, 0):t + 1, j] / C[max(t - 251, 0):t + 1, j]; a = a[np.isfinite(a)]
        m = np.median(a) if len(a) >= 150 else np.nan
        股性缓存[(j, t)] = "没数据" if not np.isfinite(m) else ("稳" if m < 0.028 else ("妖" if m > 0.05 else "标准"))
    return 股性缓存[(j, t)]

单 = []
def 记(样, 档, j, t, 适, 不适, **ex):
    e = t + 1
    if e >= nd or t < rng_t.start or t > rng_t.stop - 1: return
    for md in (120, 20):
        gg, R, x, dd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], e, md)
        if not np.isfinite(gg) or x < 0: return
        if 跳[x, j] - 跳[t, j] > 0: return
        cost = 2 * FEE + 借 * dd / 252
        单.append(dict(样=样, 档=档, 最长=md, 票=syms[j], j=j, t=t, 信号日=idx[t], P=(gg / O[e, j] - cost) * 100, R=gg / R - cost * O[e, j] / R, 天=dd,
                       适用=bool(适), 不适用=bool(不适), 标普200上=bool(标200上[t]), 带=带[t], 股性=股性(j, t), **ex))

t0_ = time.time()
Cdf = pd.DataFrame(C)
with np.errstate(invalid="ignore"):
    # ---- S1 第四阶段 ----
    MA150 = Cdf.rolling(150, min_periods=150).mean().to_numpy()
    跨 = np.zeros((nd, ns), bool); 跨[1:] = (C[1:] < MA150[1:]) & (C[:-1] >= MA150[:-1])
    for lb in (10, 20, 40):
        m = MKa & 跨 & (MA150 < np.vstack([np.full((lb, ns), np.nan), MA150[:-lb]]))
        for t, j in zip(*np.nonzero(m)): 记("S1 第四阶段才空", f"150日线比{lb}天前低", j, t, ~标200上[t], 标200上[t])
    print("S1", len(单), time.time() - t0_, flush=True)
    # ---- S2 熊市旗形 ----
    LOWmin = {f: pd.DataFrame(Lw).rolling(f, min_periods=f).min().shift(1).to_numpy() for f in range(10, 21)}
    HImax = {f: pd.DataFrame(Hh).rolling(f, min_periods=f).max().shift(1).to_numpy() for f in range(10, 21)}
    Vmean = {f: pd.DataFrame(V).rolling(f, min_periods=f).mean().shift(1).to_numpy() for f in range(10, 21)}
    H10 = pd.DataFrame(Hh).rolling(10, min_periods=10).max().to_numpy()
    基 = MKa & (V >= 1.5 * VMA50p)
    for drop in (0.10, 0.15, 0.20):
        上次 = {}
        for t, j in zip(*np.nonzero(基)):
            if t < 40: continue
            for f in range(10, 21):
                s0 = t - f - 1                                     # 旗面开始前一天（旗杆终点）
                if s0 - 10 < 0: break
                if not (C[t, j] < LOWmin[f][t, j]): continue
                起 = C[s0, j]; 杆高 = H10[s0, j]
                if not (起 <= (1 - drop) * 杆高): continue
                if not ((HImax[f][t, j] - LOWmin[f][t, j]) <= 0.12 * 起 and HImax[f][t, j] < 杆高): continue
                if not (Vmean[f][t, j] < VMA50p[s0 + 1, j]): continue
                if j in 上次 and t - 上次[j] < 20: break
                上次[j] = t; 记("S2 熊市旗形下破", f"旗杆跌≥{int(drop*100)}%", j, t, ~标200上[t], 标200上[t]); break
    del LOWmin, HImax, Vmean
    print("S2", len(单), time.time() - t0_, flush=True)
    # ---- S3 假突破诱多 ----
    位 = (C - Lw) / (Hh - Lw)
    for lb in (42, 63, 84):
        top = pd.DataFrame(Hh).rolling(lb, min_periods=lb).max().shift(1).to_numpy()
        m = MKa & (Hh > top) & (C < top) & (位 <= 0.25)
        for t, j in zip(*np.nonzero(m)): 记("S3 假突破诱多后空", f"箱顶看{lb}天", j, t, ~标200上[t], 标200上[t])
    print("S3", len(单), time.time() - t0_, flush=True)
    # ---- S4 最弱板块（只 ETF）----
    if 段 == "ETF":
        sj = [syms.index(s) for s in SECT]; LOW20 = pd.DataFrame(Lw).rolling(20, min_periods=20).min().shift(1).to_numpy()
        for 档, lb, nweak in (("63天最弱1只", 63, 1), ("63天最弱2只", 63, 2), ("42天最弱1只", 42, 1)):
            rel = (Cdf / Cdf.shift(lb)).to_numpy(); rel = rel / rel[:, [0]]
            for t in range(lb + 1, nd - 1):
                x = np.array([rel[t, k] for k in sj]); ok = np.isfinite(x)
                if ok.sum() < 5: continue
                order = np.argsort(np.where(ok, x, np.inf))[:nweak]
                for q in order:
                    j = sj[q]
                    if C[t, j] < LOW20[t, j] and not (C[t - 1, j] < LOW20[t - 1, j]): 记("S4 挑最弱的板块空", 档, j, t, ~标200上[t], 标200上[t])
        print("S4", len(单), time.time() - t0_, flush=True)
    # ---- S5 最后一个平台失败（个股）----
    if 段 != "ETF":
        import importlib.util
        sp = importlib.util.spec_from_file_location("甲543", os.path.join(ROOT, "probe/每只票的脾气_1129/习惯甲_突破后回踩_1129.py")); 甲 = importlib.util.module_from_spec(sp); sp.loader.exec_module(甲)
        MA200 = Cdf.rolling(200, min_periods=200).mean().to_numpy()
        for j in range(ns):
            c = C[:, j]
            if not np.isfinite(c).any(): continue
            ev, _ = 甲.找突破(O[:, j], Hh[:, j], Lw[:, j], c, V[:, j])
            下 = np.r_[0, np.cumsum(np.nan_to_num(c < MA200[:, j]))]; 上次 = None; 台 = 0
            for e_ in ev:
                i = e_["i"]
                if np.isfinite(MA200[i, j]) and c[i] > MA200[i, j]:
                    台 = 1 if (上次 is None or 下[i] - 下[上次 + 1] > 0) else 台 + 1; pt = 台
                else: pt = 0; 台 = 0
                上次 = i
                if not MKa[i, j]: continue
                for mult in (1.3, 1.5, 2.0):
                    for d in range(i + 1, min(nd - 1, i + 11)):
                        if np.isfinite(c[d]) and c[d] < e_["L"] and V[d, j] >= mult * VMA50p[d, j]:
                            记("S5 最后一个平台失败", f"放量{mult}倍", j, d, (not 标200上[d]) and pt >= 4, 标200上[d] and 1 <= pt <= 2, 平台=pt); break
        print("S5", len(单), time.time() - t0_, flush=True)

D = pd.DataFrame(单); D.to_parquet(os.path.join(OUT, f"空单_{段}.parquet"))
# ---- 随机对照：同一天同一批票里随机挑一只，同样出场 ----
池大 = MKa.sum(1); 偏 = np.r_[0, np.cumsum(池大)]; 池平 = np.concatenate([np.flatnonzero(MKa[t]) for t in range(nd)]).astype(np.int64)
随 = []
for (样, 档), g_ in D[D.最长 == 120].groupby(["样", "档"]):
    for 条, gg in (("全部", g_), ("适用", g_[g_.适用]), ("不适用", g_[g_.不适用])):
        if len(gg) == 0: continue
        h = gg.sample(min(len(gg), 800), random_state=1); ms = []
        for _ in range(300):
            ps = []
            for t in h.t.to_numpy():
                if 池大[t] == 0: continue
                j = int(池平[偏[t] + rng.integers(池大[t])]); gg2, R, x, dd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], t + 1, 120)
                if np.isfinite(gg2) and x >= 0 and 跳[x, j] - 跳[t, j] == 0: ps.append((gg2 / O[t + 1, j] - 2 * FEE - 借 * dd / 252) * 100)
            ms.append(np.mean(ps) if ps else np.nan)
        ms = np.array(ms); 真 = gg.P.mean()
        随.append(dict(段=段, 样=样, 档=档, 条件=条, 笔数=len(gg), 真每笔pct=真, 随机中位=np.nanmedian(ms), 分位=(ms < 真).mean() * 100))
pd.DataFrame(随).to_csv(os.path.join(OUT, f"空随机_{段}.csv"), index=False, encoding="utf-8-sig")
print("DONE", len(D), time.time() - t0_, flush=True)
