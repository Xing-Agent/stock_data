# -*- coding: utf-8 -*-
"""《995》补两样（Lin 12-06 点名，任务板 15:00）：向下突破（默认做法的镜像）、震荡区间里的高位空单。跑批-1 · 2026-12-06。
引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 向下突破和箱顶空_1206.py 一|二      （个股日线，借《993》的池子和数据）
      python3 向下突破和箱顶空_1206.py ETF日线|ETF小时   （17 只指数和行业 ETF；小时线只有 ETF 有，个股没有小时线）

一、向下突破（把默认做法整个镜像过来）
  · 箱子、突破照《543》甲.找突破反过来：前 20 根的最高、最低；箱宽 2~6 倍 ATR14；上沿、下沿附近（0.25 ATR 内）各至少碰过 2 次；
    t 根收盘 < 箱底 − 0.3 ATR14 且量 > 前 50 根均量 1.4 倍 → 向下突破。同一只 20 根内只认一次。
  · 只空半年最弱的两成（126 根剔最近 5 根涨幅，在池子里排；ETF 只有 17 只，不排，全做）。
  · 等反抽：照默认（准备_1201）镜像——之前已经走完的向下突破里，20 根内最高价反抽到箱底下方 0.25 ATR 以内的算「抽回来了」；
    抽回来的比例 ≥ 1/3 时，在「箱底 + 抽回来那些的中位深度 × ATR14」挂卖单，20 根内碰到按 max(开盘, 挂单价) 成交；比例不到 1/3 就在突破那根收盘空。
    （比例和中位深度只用这一根以前已经走完的事件，所有票合在一起算，同默认。）
  · 止损 = 成交那根最高 + 0.5 ATR20（成交那根收盘后挂上）；1.5R 平一半、挪到成本；最多 120 根。
二、震荡区间的高位空单（箱顶附近空、看到箱底）
  · 同样的箱子（20 根、宽 2~6 ATR、上下各碰 2 次）还在：t 根最高摸到箱顶 0.25 ATR 以内（可以刺穿），收盘仍在箱顶下、收阴 → 下一根开盘空。
  · 止损 = max(箱顶, t 根最高) + 0.5 ATR14；目标 = 箱底 + 0.25 ATR14（到了全平）；最多 10 / 20 / 40 根。同一个箱子（20 根内）只做一次。
  · 下一根开盘已经跳到箱顶上面、或开盘离止损不到 0.3 ATR14 的不做（开盘那一刻知道）。
  · 不筛强弱（书上是「震荡里高抛」，不是挑弱票）；另报一版「只做最弱两成」。
共同：成本进出各 5 个基点 + 借券费年 1.5%（ETF 小时线按 6.5 根一天折）。
账户（只个股日线，镜像默认的「950 不偷看」）：1% 风险，按成交前一根的 0.8 × ATR20 估每股风险定股数（不看成交那根的最高价），单只 ≤ 20%，最多 10 只，同一根先空最弱的。
随机对照：同一根、同一批票里随机挑一只，下一根开盘空，止损 = 前 5 根最高 + 0.5 ATR20，其余出场一样；抽 300 次。
下单那一刻知道什么：箱子和突破都在 t 根收盘后知道；挂单价用 t 根以前走完的事件；止损在成交那根收盘后才挂，不用来决定做不做；账户定股数用前一根的 ATR。
"""
import os, sys, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
段 = sys.argv[1]; FEE = 0.0005; 借年 = 0.015; rng = np.random.default_rng(9951); WIN = 20

if 段 in ("一", "二"):
    src = open(os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
    g = {"__file__": os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), "__name__": "x"}; sys.argv = ["x", 段]
    exec(compile(src, "做空三样前半", "exec"), g)
    for k in ("O", "Hh", "Lw", "C", "V", "MKa", "ATR", "弱排", "跳", "idx", "syms", "nd", "ns", "i0", "标200上", "带"): globals()[k] = g[k]
    t起 = max(i0, 260); 每天根 = 1.0; 名 = "2005-2014" if 段 == "一" else "2015-2021"
else:
    ETFS = ["SPY", "QQQ", "DIA", "IWM", "SMH", "KRE", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
    if 段 == "ETF日线":
        D = {s: pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"] for s in ETFS}
        idx = D["SPY"].index
        O, Hh, Lw, C, V = (pd.DataFrame({s: D[s][f] for s in ETFS}).reindex(idx).to_numpy(float) for f in ("open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"))
        每天根 = 1.0
    else:
        fs = [os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/小时线_2004_2014/{y}.parquet") for y in range(2004, 2015)] + \
             [os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/小时线_2015起/{y}.parquet") for y in range(2015, 2022)]
        h = pd.concat([pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"]) for f in fs])
        h = h[(h.session == "regular") & h.symbol.isin(ETFS)]
        P = {f: h.pivot_table(index="time_utc", columns="symbol", values=f, aggfunc="last").reindex(columns=ETFS) for f in ("open_adj", "high_adj", "low_adj", "close_adj", "volume_adj")}
        idx = P["close_adj"].index.tz_convert("America/New_York").tz_localize(None); O, Hh, Lw, C, V = (P[f].to_numpy(float) for f in ("open_adj", "high_adj", "low_adj", "close_adj", "volume_adj")); del h, P
        每天根 = 6.5
    syms = ETFS; nd, ns = C.shape; MKa = np.isfinite(C); 跳 = np.zeros((nd, ns), np.int32); 弱排 = np.zeros((nd, ns))
    pc = np.vstack([np.full((1, ns), np.nan), C[:-1]])
    ATR = pd.DataFrame(np.nanmax(np.stack([Hh - Lw, np.abs(Hh - pc), np.abs(Lw - pc)]), axis=0)).rolling(20, min_periods=20).mean().to_numpy()
    spy = C[:, 0]; 标200上 = spy > pd.Series(spy).rolling(int(200 * 每天根)).mean().to_numpy(); 带 = np.array(["—"] * nd)
    t起 = int(300 * 每天根); 名 = 段
print(段, nd, ns, flush=True)


@njit(cache=False)
def 箱(o, h, l, c, v):
    """返回每一根的 (箱顶, 箱底, ATR14 前一根, 是否有效箱, 是否向下突破)。"""
    n = len(c); top = np.full(n, np.nan); bot = np.full(n, np.nan); a1 = np.full(n, np.nan); ok = np.zeros(n, np.bool_); brk = np.zeros(n, np.bool_)
    tr = np.full(n, np.nan)
    for i in range(1, n):
        if np.isfinite(h[i]) and np.isfinite(l[i]) and np.isfinite(c[i - 1]):
            tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(n, np.nan)
    for i in range(14, n):
        s = 0.0; m = 0
        for k in range(i - 13, i + 1):
            if np.isfinite(tr[k]): s += tr[k]; m += 1
        if m == 14: atr[i] = s / 14
    for i in range(WIN + 51, n):
        if not np.isfinite(c[i]): continue
        hi = -1e18; lo = 1e18; bad = False
        for k in range(i - WIN, i):
            if not (np.isfinite(h[k]) and np.isfinite(l[k])): bad = True; break
            if h[k] > hi: hi = h[k]
            if l[k] < lo: lo = l[k]
        if bad or not np.isfinite(atr[i - 1]): continue
        A = atr[i - 1]; top[i] = hi; bot[i] = lo; a1[i] = A
        if not (hi - lo >= 2 * A and hi - lo <= 6 * A): continue
        nt = 0; nb = 0
        for k in range(i - WIN, i):
            if h[k] >= hi - 0.25 * A: nt += 1
            if l[k] <= lo + 0.25 * A: nb += 1
        if nt < 2 or nb < 2: continue
        ok[i] = True
        vs = 0.0; vm = 0
        for k in range(i - 50, i):
            if np.isfinite(v[k]): vs += v[k]; vm += 1
        if vm >= 40 and c[i] < lo - 0.3 * A and v[i] > 1.4 * vs / vm: brk[i] = True
    return top, bot, a1, ok, brk


@njit(cache=False)
def 空(o, h, l, c, atr20, k, E, 止损定法, S0, 目标, pR, maxd):
    """空单。k = 成交那根，E = 成交价。止损定法 0 = 成交那根收盘后挂 h[k] + 0.5 ATR20（镜像默认，成交那根不查）；1 = 用给定的 S0（成交那根起就查）。
    目标 > 0：碰到全平；否则 pR 倍风险平一半挪成本。返回 (每股赚, 每股风险, 出场根, 平半根)。"""
    n = len(c)
    if 止损定法 == 0:
        st = h[k] + 0.5 * atr20[k]; a = k + 1
    else:
        st = S0; a = k
    R = st - E
    if not (R > 0) or not np.isfinite(R): return np.nan, np.nan, -1, -1
    got = 0.0; pos = 1.0; half = -1; last = k
    if 止损定法 == 0 and np.isfinite(c[k]): last = k
    for i in range(a, min(n, k + maxd)):
        if not np.isfinite(c[i]): continue
        last = i
        if h[i] >= st:
            px = st if i == k else (max(o[i], st) if np.isfinite(o[i]) else st)
            return got + pos * (E - px), R, i, half
        if 目标 > 0:
            if l[i] <= 目标:
                px = 目标 if i == k else (min(o[i], 目标) if np.isfinite(o[i]) else 目标)
                return got + pos * (E - px), R, i, half
        elif half < 0:
            tg = E - pR * R
            if l[i] <= tg:
                px = tg if i == k else (min(o[i], tg) if np.isfinite(o[i]) else tg)
                got += 0.5 * (E - px); pos = 0.5; half = i; st = E
    return got + pos * (E - c[last]), R, last, half


# ---------- 找箱子和事件 ----------
t0_ = time.time(); 箱们 = []; 突 = []; 顶 = []
for j in range(ns):
    top, bot, a1, ok, brk = 箱(O[:, j], Hh[:, j], Lw[:, j], C[:, j], V[:, j])
    last = -99
    for i in np.flatnonzero(brk):
        if i - last < WIN or i + 1 >= nd: continue
        last = i; seg = Hh[i + 1:i + 1 + WIN, j]
        深 = (np.nanmax(seg) - bot[i]) / a1[i] if np.isfinite(seg).any() else np.nan      # 反抽到箱底上方多少个 ATR（负 = 没抽回到箱底）
        突.append((j, i, bot[i], a1[i], 深, i + WIN))
    last = -99
    for i in np.flatnonzero(ok):
        if i - last < WIN or i + 1 >= nd: continue
        if Hh[i, j] >= top[i] - 0.25 * a1[i] and C[i, j] < top[i] and C[i, j] < O[i, j]:
            last = i; 顶.append((j, i, top[i], bot[i], a1[i], max(top[i], Hh[i, j])))
print("事件", len(突), len(顶), round(time.time() - t0_, 1), flush=True)
突 = pd.DataFrame(突, columns=["j", "t", "线", "A", "深", "走完t"]).sort_values("t").reset_index(drop=True)
# 照 准备_1201 镜像：只用这一根以前走完的事件
done = 突.sort_values("走完t"); dt_ = done.走完t.to_numpy(); dd = done.深.to_numpy(); ptr = 0; 全 = 0; 踩 = []
import bisect
合深 = np.full(len(突), np.nan); 合占 = np.full(len(突), np.nan)
for k, r in enumerate(突.itertuples()):
    while ptr < len(done) and dt_[ptr] < r.t:
        if np.isfinite(dd[ptr]):
            全 += 1
            if dd[ptr] >= -0.25: bisect.insort(踩, -dd[ptr])          # 存「离箱底差多少」的相反数，中位一样
        ptr += 1
    if 全: 合占[k] = len(踩) / 全; 合深[k] = -踩[len(踩) // 2] if 踩 else np.nan
突["合占"] = 合占; 突["合深"] = 合深

rows = []
def 记(样, 档, j, t, k, E, 止损定法, S0, 目标, pR, maxd, 弱):
    if k >= nd or not np.isfinite(E) or t < t起: return
    gg, R, x, hd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], k, E, 止损定法, S0, 目标, pR, maxd)
    if not np.isfinite(gg) or x < 0 or 跳[x, j] - 跳[t, j] > 0: return
    天 = x - k + 1; cost = 2 * FEE + 借年 * 天 / 252 / 每天根
    rows.append(dict(样=样, 档=档, j=j, t=t, k=k, x=x, hd=hd, 日=idx[t], E=E, 风险=R, 每股赚=gg, 天=天, P=(gg / E - cost) * 100, Rr=gg / R - cost * E / R,
                     弱=弱, 最弱两成=bool(弱 <= 0.2), 标普200上=bool(标200上[t]), 带=带[t]))

for r in 突.itertuples():
    j, t = int(r.j), int(r.t)
    if not MKa[t, j]: continue
    弱 = 弱排[t, j] if 段 in ("一", "二") else 0.0
    if 段 in ("一", "二") and not (弱 <= 0.2): continue
    lim = r.线 + r.合深 * r.A if (np.isfinite(r.合占) and r.合占 >= 1 / 3 and np.isfinite(r.合深)) else np.nan
    if not np.isfinite(lim):
        记("向下突破（等反抽）", "比例不够→突破收盘空", j, t, t, C[t, j], 0, 0.0, 0.0, 1.5, 120, 弱); continue
    for d in range(t + 1, min(nd, t + 1 + WIN)):
        if np.isfinite(Hh[d, j]) and Hh[d, j] >= lim:
            E = max(O[d, j], lim) if np.isfinite(O[d, j]) else lim
            记("向下突破（等反抽）", "挂单成交", j, t, d, E, 0, 0.0, 0.0, 1.5, 120, 弱); break
    # 对照：突破第二根开盘就空（不等反抽）
    记("向下突破（不等，下一根开盘空）", "—", j, t, t + 1, O[t + 1, j] if t + 1 < nd else np.nan, 0, 0.0, 0.0, 1.5, 120, 弱)
for (j, t, top, bot, A, hi) in 顶:
    if not MKa[t, j]: continue
    弱 = 弱排[t, j] if 段 in ("一", "二") else 0.0
    S = hi + 0.5 * A; tgt = bot + 0.25 * A
    if t + 1 >= nd or not (O[t + 1, j] < top) or S - O[t + 1, j] < 0.3 * A: continue      # 第二天开盘已经跳到箱顶上面、或离止损不到 0.3 ATR，不做（开盘那一刻知道）
    for md in (10, 20, 40):
        记("箱顶空（看到箱底）", f"最多{md}根", j, t, t + 1, O[t + 1, j] if t + 1 < nd else np.nan, 1, S, tgt, 0.0, md, 弱)
T = pd.DataFrame(rows); T.to_parquet(os.path.join(OUT, f"两样_{段}.parquet"))
print("单子", len(T), round(time.time() - t0_, 1), flush=True)


def 统(g):
    r = g.Rr; w = r[r > 0].sum(); l = -r[r < 0].sum()
    return dict(笔数=len(g), 每笔pct=round(g.P.mean(), 2), 每笔R=round(r.mean(), 3), 胜率=round((r > 0).mean() * 100, 1), 利润因子=round(w / l, 2) if l > 0 else np.nan,
                拿几根=round(g.天.mean(), 1), 最惨pct=round(g.P.min(), 1))


# ---------- 随机对照 ----------
HI5 = pd.DataFrame(Hh).rolling(5, min_periods=5).max().to_numpy()
大 = MKa.sum(1); 偏 = np.r_[0, np.cumsum(大)]; 平 = np.concatenate([np.flatnonzero(MKa[t]) for t in range(nd)]).astype(np.int64)
def 随机(g, 样):
    ts = g.t.to_numpy(); ks = (g.k - g.t).to_numpy(); ms = []
    for _ in range(300):
        ps = []
        for t, dk in zip(ts, ks):
            if 大[t] == 0: continue
            j = int(平[偏[t] + rng.integers(大[t])]); k = t + max(dk, 1)
            if k >= nd or not np.isfinite(O[k, j]) or not np.isfinite(HI5[t, j]): continue
            E = O[k, j]
            if 样.startswith("箱顶"):
                A = ATR[t, j]; gg, R, x, hd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], k, E, 1, HI5[t, j] + 0.5 * A, E - 1.0 * (HI5[t, j] + 0.5 * A - E), 0.0, 20)
            else:
                gg, R, x, hd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], k, E, 0, 0.0, 0.0, 1.5, 120)
            if np.isfinite(gg) and x >= 0 and 跳[x, j] - 跳[t, j] == 0:
                ps.append((gg / E - 2 * FEE - 借年 * (x - k + 1) / 252 / 每天根) * 100)
        ms.append(np.mean(ps) if ps else np.nan)
    ms = np.array(ms); return dict(随机中位pct=round(float(np.nanmedian(ms)), 2), 分位=round(float((ms < g.P.mean()).mean() * 100), 1))


def 段名(d):
    y = pd.Timestamp(d).year; return "2005-2014" if y <= 2014 else "2015-2021"
T["段"] = [段名(d) for d in T.日] if 段 not in ("一", "二") else 名
T = T[(T.日 >= "2005-01-01")]
out = []
for (段_, 样, 档), g in T.groupby(["段", "样", "档"]):
    for 条, gg in (("全部", g), ("标普200下", g[~g.标普200上]), ("标普200上", g[g.标普200上])) + ((("只做最弱两成", g[g.最弱两成]),) if 样.startswith("箱顶") and 段 in ("一", "二") else ()):
        if len(gg) == 0: continue
        d = dict(段=段_, 样=样, 档=档, 条件=条, **统(gg))
        if 条 in ("全部", "标普200下") and len(gg) >= 5: d.update(随机(gg.sample(min(len(gg), 800), random_state=1), 样))
        out.append(d); print(d, flush=True)
# 向下突破两种进法合在一起（挂单成交 + 比例不够那批）
g0 = T[T.样 == "向下突破（等反抽）"]
for 段_, g in g0.groupby("段"):
    for 条, gg in (("全部", g), ("标普200下", g[~g.标普200上]), ("标普200上", g[g.标普200上])):
        if len(gg): d = dict(段=段_, 样="向下突破（等反抽）", 档="合在一起", 条件=条, **统(gg)); d.update(随机(gg.sample(min(len(gg), 800), random_state=1), "向下")) if len(gg) >= 5 else None; out.append(d); print(d, flush=True)
pd.DataFrame(out).to_csv(os.path.join(OUT, f"两样_{段}.csv"), index=False, encoding="utf-8-sig")
# 按年
T["年"] = pd.to_datetime(T.日).dt.year
T.groupby(["样", "档", "年"]).agg(笔数=("Rr", "size"), 每笔R=("Rr", "mean"), 每笔pct=("P", "mean")).round(3).to_csv(os.path.join(OUT, f"两样按年_{段}.csv"), encoding="utf-8-sig")

# ---------- 账户（个股日线，向下突破合在一起；镜像 950 不偷看） ----------
if 段 in ("一", "二"):
    def 账户(g):
        by = {}
        for r in g.sort_values(["k", "弱"]).itertuples(): by.setdefault(int(r.k), []).append(r)
        eq = np.ones(nd); pos = []; ntr = 0; d0 = t起 + 1
        for d in range(d0, nd):
            prev = eq[d - 1]; pnl = 0.0; keep = []
            for ps in pos:      # ps = [j, sh, E, x, half, sh_half_done]
                j, sh, E, x, hd = ps[:5]; ref = C[d - 1, j] if np.isfinite(C[d - 1, j]) else E
                cd = C[d, j] if np.isfinite(C[d, j]) else ref
                if d == x:
                    px = ps[5]; pnl += sh * (ref - px) - sh * px * FEE; continue
                if hd >= 0 and d == hd and not ps[6]:
                    hp = ps[7]; s2 = sh / 2; pnl += s2 * (ref - hp) - s2 * hp * FEE; sh -= s2; ps[1] = sh; ps[6] = True
                pnl += sh * (ref - cd) - sh * cd * 借年 / 252; keep.append(ps)
            pos = keep
            for r in by.get(d, []):
                if len(pos) >= 10 or any(p[0] == r.j for p in pos): continue
                a0 = ATR[d - 1, r.j]
                if not (a0 > 0): continue
                sh = min(prev * 0.01 / (0.8 * a0), prev * 0.20 / r.E); ntr += 1
                # 出场价：按单子的每股赚倒推（平半那一下另算）
                # 用每股赚和平半信息：重算一遍拿到两条腿
                gg, R, x, hd = 空(O[:, r.j], Hh[:, r.j], Lw[:, r.j], C[:, r.j], ATR[:, r.j], r.k, r.E, 0, 0.0, 0.0, 1.5, 120)
                hp = r.E - 1.5 * R if hd >= 0 else np.nan
                if hd >= 0 and np.isfinite(O[hd, r.j]): hp = min(O[hd, r.j], hp) if hd > r.k else hp
                rest = gg - (0.5 * (r.E - hp) if hd >= 0 else 0.0); xp = r.E - rest / (0.5 if hd >= 0 else 1.0)
                cd = C[d, r.j] if np.isfinite(C[d, r.j]) else r.E
                pnl -= sh * r.E * FEE
                if x == d: pnl += sh * (r.E - xp) - sh * xp * FEE; continue
                pnl += sh * (r.E - cd) - sh * cd * 借年 / 252
                pos.append([r.j, sh, r.E, x, hd, xp, False, hp])
            eq[d] = prev + pnl
        e_ = eq[d0 - 1:]; yrs = len(e_) / 252; s = pd.Series(e_, index=idx[d0 - 1:])
        年 = (s.groupby(s.index.year).last() / s.groupby(s.index.year).first() - 1) * 100
        return dict(年化pct=round((e_[-1] ** (1 / yrs) - 1) * 100, 2), 最深回撤pct=round((e_ / np.maximum.accumulate(e_) - 1).min() * 100, 1), 空了几笔=ntr,
                    每年pct=" ".join(f"{y}:{v:+.1f}" for y, v in 年.items()))
    a = 账户(T[T.样 == "向下突破（等反抽）"]); print("账户 向下突破", a, flush=True)
    pd.DataFrame([dict(段=名, 样="向下突破（等反抽）", **a)]).to_csv(os.path.join(OUT, f"两样账户_{段}.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0_, 1), flush=True)
