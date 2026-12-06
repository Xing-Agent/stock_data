# -*- coding: utf-8 -*-
"""《995》做空七格整套（Gemini《824》第二件，主 chat《825》第四节）。跑批-1（原跑批老会话）· 2026-12-06。引擎外，engine/ 不动。只读到 2021-12-31。
数据、池子直接借《993》做空三样_1206.py 的前半段（含退市的流动性池、留出池不碰、《875》剔掉、拆股嫌疑剔掉、ATR20、利差等）。
用法：python3 做空七格_1206.py 一|二

七格（默认 → 相邻档，照《824》原样；没有的数据写明拿什么代替）：
 ① 选股：股价 ≥ 15，20 日均成交额 ≥ 5,000 万美元（市值 ≥ 30 亿：我们没有逐日市值，**用不上，只靠这两条代替**）。两个池子分开报：
     A = 126 天剔最近 5 天涨幅排池子最弱 15%（10 / 20）；B = 252 天里先低后高涨过 100% 的、现在收盘在 50 日线下（前龙头）。
 ② 开关：利差比 252 天最低点高 ≥ 0.60（0.50 / 0.80），且（标普 50 日线 < 200 日线，或收盘低于 200 日线至少 2%）。另报一版「不看开关」。
 ③ 进场：收盘在 50 日线下、50 日线比 10 天前低（向下的 50 日线）；之前 3~8 天缩量反抽（k 天里收盘涨了，这 k 天均量 < 前 50 天均量）；
     反抽那几天（含当天）的最高价落在向下的 20 日 EMA（10 / 30）± 0.3 ATR 里；当天收阴且收盘低于前一天最低 → 次日开盘空。
 ④ 止损：反抽最高 + 0.5 ATR（0.3 / 0.75）。按次日开盘价算，止损幅度 > 7.5%（6.5 / 9.0）或 > 2 ATR 就不做（开盘那一刻知道）。进场当天起作用。
 ⑤ 跟：到第一目标平一半，剩下挪到成本；收盘浮盈到过 2R 以后，收盘站上 10 日 EMA（8 / 15）就次日开盘全平。
 ⑥ 离场：第一目标 = 1.2R（1.0 / 1.5）和「前 60 天最低价」里离进场价近的那个；最长 15 天（10 / 20），到期收盘平。
     财报前 2 个交易日收盘平掉（财报日历只有 2014 年起，2005–2013 做不到，写明）。股息率 > 4% 不空：**没有股息数据，没做**。
 ⑦ 仓位（账户）：单笔风险 0.5%（0.3 / 0.75）；单只市值 ≤ 6%（5 / 8）；还没平半的空单风险合计 ≤ 3%；同一天信号多先空最弱的。
     进出各 5 个基点；借券费年 1.5% / 3%（每天按市值扣）；闲钱不算利息。
下单那一刻知道什么：信号全是 t 日收盘后已知的数；t+1 开盘空；止损用 t 日及以前的最高价，开盘价出来就能算幅度；目标、跟踪都用收盘后已知的数、次日生效。
随机对照：同一天、同样「股价 ≥ 15、成交额 ≥ 5,000 万、在池子里」的票里随机挑一只，次日开盘空，止损 = 前 5 天最高 + 0.5 ATR（同样 7.5% / 2 ATR 上限），
         同样的目标、跟踪、离场；抽 300 次，比每笔 %。
"""
import os, sys, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
段 = sys.argv[1]; FEE = 0.0005; rng = np.random.default_rng(995)
src = open(os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
g = {"__file__": os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), "__name__": "x"}; sys.argv = ["x", 段]
exec(compile(src, "做空三样前半", "exec"), g)
for k in ("O", "Hh", "Lw", "C", "V", "MKa", "ATR", "MA50", "EMA10", "EMA20", "VMA50p", "ADV20", "弱排", "跳", "idx", "syms", "nd", "ns", "i0",
          "spyC", "s50a", "s200a", "利升a", "标200上", "带"): globals()[k] = g[k]
cal = pd.read_csv(os.path.join(ROOT, "probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz"))
cal = cal[cal.is_main_release & cal.effective_trade_date.notna()]
s2j = {s: k for k, s in enumerate(syms)}; 财报 = np.zeros((nd, ns), bool)
for sy, d in zip(cal.symbols.astype(str), pd.to_datetime(cal.effective_trade_date)):
    ii = idx.searchsorted(d)
    if ii >= nd or idx[ii] != d: continue
    for s_ in sy.split(";"):
        if s_ in s2j: 财报[ii, s2j[s_]] = True
段名 = "2005-2014" if 段 == "一" else "2015-2021"; t起 = max(i0, 260)
Cdf = pd.DataFrame(C)
EMA = {n: Cdf.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy() for n in (8, 10, 15, 30)}; EMA[20] = EMA20; EMA[10] = EMA10
LOW60p = pd.DataFrame(Lw).rolling(60, min_periods=60).min().shift(1).to_numpy()
HI5 = pd.DataFrame(Hh).rolling(5, min_periods=5).max().to_numpy()
MA50_10 = np.vstack([np.full((10, ns), np.nan), MA50[:-10]])
del Cdf
# 财报前 2 个交易日：给每只票一个「下一个财报日」序号
下财报 = np.full((nd, ns), -1, np.int64)
for j in np.flatnonzero(财报.any(0)):
    ds = np.flatnonzero(财报[:, j]); pos_ = np.searchsorted(ds, np.arange(nd)); ok_ = pos_ < len(ds)
    下财报[ok_, j] = ds[pos_[ok_]]


@njit(cache=False)
def 理单(o, h, l, c, trail, low60, e, stop, pR, maxd, 强平):
    """空单，进场 e 开盘。返回 (腿们[天, 份, 价] ×2, 腿数, 平半那天)。份 = 占初始股数的比例。"""
    n = len(c); ent = o[e]; R = stop - ent; legs = np.full((2, 3), np.nan); m = 0; halfd = -1
    tg = ent - pR * R
    if np.isfinite(low60) and low60 < ent and low60 > tg: tg = low60
    st = stop; pos = 1.0; act = False; last = e
    for i in range(e, min(n, e + maxd)):
        if not np.isfinite(c[i]):
            break
        last = i
        if h[i] >= st:
            px = st if i == e else max(o[i], st)
            legs[m, 0] = i; legs[m, 1] = pos; legs[m, 2] = px; return legs, m + 1, halfd
        if halfd < 0 and l[i] <= tg:
            px = tg if i == e else min(o[i], tg)
            legs[m, 0] = i; legs[m, 1] = 0.5; legs[m, 2] = px; m += 1; pos = 0.5; halfd = i; st = ent
        if 强平 >= 0 and i >= 强平:
            legs[m, 0] = i; legs[m, 1] = pos; legs[m, 2] = c[i]; return legs, m + 1, halfd
        if c[i] <= ent - 2 * R: act = True
        if act and np.isfinite(trail[i]) and c[i] > trail[i] and i + 1 < n and np.isfinite(o[i + 1]):
            legs[m, 0] = i + 1; legs[m, 1] = pos; legs[m, 2] = o[i + 1]; return legs, m + 1, halfd
    legs[m, 0] = last; legs[m, 1] = pos; legs[m, 2] = c[last]; return legs, m + 1, halfd


默认 = dict(池A=0.15, 开关=0.60, ema进=20, 止损加=0.5, 上限=0.075, 平半R=1.2, ema跟=10, 最长=15, 风险=0.005, 市值=0.06)
变 = [("默认", {})]
for k, vs in (("池A", (0.10, 0.20)), ("开关", (0.50, 0.80)), ("ema进", (10, 30)), ("止损加", (0.3, 0.75)), ("上限", (0.065, 0.09)),
              ("平半R", (1.0, 1.5)), ("ema跟", (8, 15)), ("最长", (10, 20)), ("风险", (0.003, 0.0075)), ("市值", (0.05, 0.08))):
    for v in vs: 变.append((f"{k}={v}", {k: v}))
变.append(("不看开关", {"开关": None}))

with np.errstate(invalid="ignore"):
    够格 = MKa & (C >= 15) & (ADV20 >= 5e7)
    下50 = (C < MA50) & (MA50 < MA50_10)
    收阴破低 = (C < O) & (C < np.vstack([np.full((1, ns), np.nan), Lw[:-1]]))
    Vcs = np.vstack([np.zeros((1, ns)), np.cumsum(np.nan_to_num(V), axis=0)])
    # 反抽 k：C[t−1] > C[t−1−k]，t−k..t−1 均量 < 前 50 天均量（取 t−k 那天的 VMA50p）
    反k = np.zeros((nd, ns), np.int8)
    for k in range(3, 9):
        up = np.zeros((nd, ns), bool); up[k + 1:] = C[k:-1] > C[:-k - 1]
        vm = np.full((nd, ns), np.nan); vm[k:] = (Vcs[k:-1] - Vcs[:-k - 1]) / k
        vb = np.full((nd, ns), np.nan); vb[k:] = VMA50p[:-k]
        ok = up & (vm < vb) & (反k == 0); 反k[ok] = k
    基 = 够格 & 下50 & 收阴破低 & (反k > 0)
# 池 B：252 天先低后高 ≥ 2 倍
@njit(cache=False)
def 翻倍(h, l, t):
    a = max(0, t - 251); hi = -1.0; hd = -1
    for i in range(a, t + 1):
        if np.isfinite(h[i]) and h[i] > hi: hi = h[i]; hd = i
    if hd < 0: return 0.0
    lo = 1e18
    for i in range(a, hd + 1):
        if np.isfinite(l[i]) and l[i] < lo: lo = l[i]
    return hi / lo if lo > 0 else 0.0

tt, jj = np.nonzero(基); keep = (tt >= t起) & (tt < nd - 1); tt, jj = tt[keep], jj[keep]
kk = 反k[tt, jj].astype(int)
反高 = np.array([np.nanmax(Hh[t - k:t + 1, j]) for t, j, k in zip(tt, jj, kk)])
倍 = np.array([翻倍(Hh[:, j], Lw[:, j], t) for t, j in zip(tt, jj)])
print(段, "候选", len(tt), flush=True)


def 开关(th, t):
    if th is None: return np.ones(len(t), bool)
    return (利升a[t] >= th) & ((s50a[t] < s200a[t]) | (spyC[t] <= 0.98 * s200a[t]))


def 造单(p, 池):
    """返回一张单子表（每笔一行），带腿。"""
    en = 20 if p["ema进"] == 20 else p["ema进"]; E = EMA[en]
    with np.errstate(invalid="ignore"):
        e5 = np.vstack([np.full((5, ns), np.nan), E[:-5]])
        m = (反高 >= E[tt, jj] - 0.3 * ATR[tt, jj]) & (反高 <= E[tt, jj] + 0.3 * ATR[tt, jj]) & (E[tt, jj] < e5[tt, jj]) & 开关(p["开关"], tt)
        m &= (弱排[tt, jj] <= p["池A"]) if 池 == "A" else (倍 >= 2.0)
    rows = []
    for q in np.flatnonzero(m):
        t, j = int(tt[q]), int(jj[q]); e = t + 1; ent = O[e, j]
        if not np.isfinite(ent): continue
        stop = 反高[q] + p["止损加"] * ATR[t, j]; R = stop - ent
        if not (R > 0) or R / ent > p["上限"] or R > 2 * ATR[t, j]: continue
        nx = 下财报[e, j]; 强平 = nx - 2 if nx >= 0 else -1
        if 强平 >= 0 and 强平 < e: 强平 = e
        legs, nl, hd = 理单(O[:, j], Hh[:, j], Lw[:, j], C[:, j], EMA[p["ema跟"]][:, j], LOW60p[t, j], e, stop, p["平半R"], p["最长"], 强平)
        x = int(legs[nl - 1, 0])
        if 跳[x, j] - 跳[t, j] > 0: continue
        gain = sum(legs[u, 1] * (ent - legs[u, 2]) for u in range(nl))
        rows.append((t, j, e, x, ent, R, gain, nl, legs[:nl].copy(), hd, 弱排[t, j]))
    return rows


def 单笔表(rows, 借):
    if not rows: return pd.DataFrame()
    t = np.array([r[0] for r in rows]); j = np.array([r[1] for r in rows]); e = np.array([r[2] for r in rows]); x = np.array([r[3] for r in rows])
    ent = np.array([r[4] for r in rows]); R = np.array([r[5] for r in rows]); gn = np.array([r[6] for r in rows]); 天 = x - e + 1
    cost = 2 * FEE + 借 * 天 / 252
    return pd.DataFrame(dict(t=t, j=j, 信号日=idx[t], 票=[syms[u] for u in j], 天=天, P=(gn / ent - cost) * 100, R=gn / R - cost * ent / R,
                             标普200上=标200上[t], 带=带[t]))


def 账户(rows, p, 借):
    """逐日盯市。每笔的腿事先算好；进场按前一天净值定股数。"""
    by = {}
    for r in sorted(rows, key=lambda r: (r[2], r[10])): by.setdefault(r[2], []).append(r)
    eq = np.ones(nd); pos = []   # [j, sh0, sh, ent, R, legs, hd, 已平半]
    d0 = t起 + 1; ntr = 0; 年 = {}
    for d in range(d0, nd):
        prev = eq[d - 1]; pnl = 0.0; keep = []
        for ps in pos:
            j, sh0, sh, ent, R, legs, hd = ps[:7]
            ref = C[d - 1, j] if np.isfinite(C[d - 1, j]) else ent
            gone = 0.0; pnl_leg = 0.0
            for u in range(len(legs)):
                if int(legs[u, 0]) == d:
                    s_ = sh0 * legs[u, 1]; pnl_leg += s_ * (ref - legs[u, 2]) - s_ * legs[u, 2] * FEE; gone += s_
            sh2 = sh - gone; cd = C[d, j] if np.isfinite(C[d, j]) else ref
            pnl += pnl_leg + sh2 * (ref - cd) - sh2 * cd * 借 / 252
            ps[2] = sh2
            if hd >= 0 and d >= hd: ps[7] = True
            if sh2 > 1e-12: keep.append(ps)
        pos = keep
        # 新开
        for r in by.get(d, []):
            t, j, e, x, ent, R, gn, nl, legs, hd, _ = r
            if any(ps[0] == j for ps in pos): continue
            sh = min(prev * p["风险"] / R, prev * p["市值"] / ent)
            风险合 = sum(ps[2] * ps[4] for ps in pos if not ps[7])
            if 风险合 + sh * R > 0.03 * prev: continue
            ntr += 1; cd = C[d, j] if np.isfinite(C[d, j]) else ent
            pnl += -sh * ent * FEE
            gone = 0.0
            for u in range(len(legs)):
                if int(legs[u, 0]) == d:
                    s_ = sh * legs[u, 1]; pnl += s_ * (ent - legs[u, 2]) - s_ * legs[u, 2] * FEE; gone += s_
            sh2 = sh - gone; pnl += sh2 * (ent - cd) - sh2 * cd * 借 / 252
            if sh2 > 1e-12: pos.append([j, sh, sh2, ent, R, legs, hd, hd >= 0 and d >= hd])
        eq[d] = prev + pnl
    e_ = eq[d0 - 1:]; dt = idx[d0 - 1:]; yrs = len(e_) / 252
    cagr = e_[-1] ** (1 / yrs) - 1; dd = (e_ / np.maximum.accumulate(e_) - 1).min()
    s = pd.Series(e_, index=dt); 年 = (s.groupby(s.index.year).last() / s.groupby(s.index.year).first() - 1) * 100
    w = pd.Series(e_, index=dt)
    def 段涨(a, b):
        x = w.loc[a:b]; return round((x.iloc[-1] / x.iloc[0] - 1) * 100, 1) if len(x) > 1 else np.nan
    return dict(年化pct=round(cagr * 100, 2), 最深回撤pct=round(dd * 100, 1), 空了几笔=ntr,
                **{f"{y}年pct": round(v, 1) for y, v in 年.items()},
                熊2008段pct=段涨("2007-10-09", "2009-03-09"), 急跌2020pct=段涨("2020-02-19", "2020-03-23"), 急跌2018底pct=段涨("2018-09-20", "2018-12-24"))


acc = []; one = []; 留 = {}
t0_ = time.time()
for 池 in ("A", "B"):
    for 名, ch in 变:
        if 池 == "B" and 名.startswith("池A"): continue
        p = dict(默认); p.update(ch); rows = 造单(p, 池)
        for 借 in (0.015, 0.03):
            if 借 == 0.03 and 名 not in ("默认", "不看开关"): continue
            T = 单笔表(rows, 借)
            if len(T):
                w = T.R[T.R > 0].sum(); l = -T.R[T.R < 0].sum()
                one.append(dict(段=段名, 池=池, 组=名, 借券=借, 笔数=len(T), 每笔pct=round(T.P.mean(), 2), 每笔R=round(T.R.mean(), 3), 胜率pct=round((T.R > 0).mean() * 100, 1),
                                利润因子=round(w / l, 2) if l > 0 else np.nan, 拿几天=round(T.天.mean(), 1), 最惨一笔pct=round(T.P.min(), 1)))
            else: one.append(dict(段=段名, 池=池, 组=名, 借券=借, 笔数=0))
            a = 账户(rows, p, 借) if rows else {}
            acc.append(dict(段=段名, 池=池, 组=名, 借券=借, **a))
            if 名 in ("默认", "不看开关") and 借 == 0.015: 留[(池, 名)] = (rows, T)
        print(池, 名, len(rows), round(time.time() - t0_, 1), flush=True)
pd.DataFrame(one).to_csv(os.path.join(OUT, f"单笔_{段}.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(acc).to_csv(os.path.join(OUT, f"账户_{段}.csv"), index=False, encoding="utf-8-sig")
for (池, 名), (rows, T) in 留.items(): T.assign(池=池, 组=名).to_parquet(os.path.join(OUT, f"逐笔_{段}_{池}_{名}.parquet"))

# ---- 随机对照（默认档，借券 1.5%） ----
池大 = None
够 = 够格.copy(); 大 = 够.sum(1); 偏 = np.r_[0, np.cumsum(大)]; 平 = np.concatenate([np.flatnonzero(够[t]) for t in range(nd)]).astype(np.int64)
随 = []
for (池, 名), (rows, T) in 留.items():
    if not len(T): continue
    ts = T.t.to_numpy(); ms = []
    for _ in range(300):
        ps = []
        for t in ts:
            if 大[t] == 0: continue
            j = int(平[偏[t] + rng.integers(大[t])]); e = t + 1; ent = O[e, j]
            if not np.isfinite(ent) or not np.isfinite(HI5[t, j]): continue
            stop = HI5[t, j] + 0.5 * ATR[t, j]; R = stop - ent
            if not (R > 0) or R / ent > 0.075 or R > 2 * ATR[t, j]: continue
            nx = 下财报[e, j]; 强平 = max(nx - 2, e) if nx >= 0 else -1
            legs, nl, hd = 理单(O[:, j], Hh[:, j], Lw[:, j], C[:, j], EMA[10][:, j], LOW60p[t, j], e, stop, 1.2, 15, 强平)
            x = int(legs[nl - 1, 0])
            if 跳[x, j] - 跳[t, j] > 0: continue
            gn = sum(legs[u, 1] * (ent - legs[u, 2]) for u in range(nl)); ps.append((gn / ent - 2 * FEE - 0.015 * (x - e + 1) / 252) * 100)
        ms.append(np.mean(ps) if ps else np.nan)
    ms = np.array(ms); 随.append(dict(段=段名, 池=池, 组=名, 笔数=len(T), 真每笔pct=round(T.P.mean(), 2), 随机中位=round(float(np.nanmedian(ms)), 2),
                                    随机95=round(float(np.nanpercentile(ms, 95)), 2), 随机99=round(float(np.nanpercentile(ms, 99)), 2), 分位=round(float((ms < T.P.mean()).mean() * 100), 1)))
    print(随[-1], flush=True)
pd.DataFrame(随).to_csv(os.path.join(OUT, f"随机_{段}.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0_, 1), flush=True)
