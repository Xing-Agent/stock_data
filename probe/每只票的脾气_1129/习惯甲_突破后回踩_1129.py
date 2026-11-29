# -*- coding: utf-8 -*-
"""《599》习惯甲：每只票自己「突破后回踩多深」的习惯，能不能改进进场。引擎外，engine/ 不动。

票：19 只 ETF（references/history_big_moves.md 那批，日线 market_ext_1105/ETF和币_1120/日线，用复权价）、
    研发池里 2004 年就有数据的个股（probe/并池2004_1107 面板，2004 年起，留出池不碰）、BTC、ETH（Coinbase 日线）。
    美股（ETF、个股）只读到 2021-12-31。币用到数据最后一天（2026-11），单独报。

突破（卡里现成的：形态库第 7 行「箱体 / 平台突破」）：
  · 箱子 = 突破前 20 根的最高价（上沿）和最低价（下沿）；箱高 2~6 倍 ATR(14)；上沿附近（0.25 倍 ATR 内）至少碰 2 天、下沿附近至少碰 2 天。
  · 放量收盘越过上沿 0.3 倍 ATR；放量 = 成交量 > 前 50 天均量的 1.4 倍（卡里第 5、6 行的写法）。同一只票 20 天内只算第一次。
  · 「起涨线」= 被突破的上沿。
一次突破的「回踩」怎么量（只在之后 20 根里看）：最低价回到起涨线上方 0.25 倍 ATR 以内，算回踩了；
  回踩深度 = (起涨线 − 这 20 根的最低价) ÷ 突破那天的 ATR（正数 = 踩到线下面），用时 = 最低那天离突破几天。
  这个量要等 20 根走完才知道 → 给后面的突破当「历史」时，只用 20 根已经走完的老突破（不偷看）。
四种进场（同一批突破，只换进法；之前「走完的突破」不到 5 次的这一次不算，四种都不算）：
  · 照它自己的：它自己之前的突破，回踩占比 ≥ 1/3 → 在「起涨线 − 它自己回踩深度的中位数 × ATR」挂买单，等 20 根；占比 < 1/3 → 突破当天收盘就进。
  · 照合在一起的：同一天之前所有票走完的突破合起来，算占比和深度中位数，同样的规则。
  · 换别的票的：随机挑一只（同一天已经有 ≥ 5 次走完突破的）别的票，用它的占比和深度，抽 200 次。
  · 突破就追：突破当天收盘进。
  止损：进场那根 K 线的最低价（回踩那根针尖）再往下 0.5 倍 ATR，收盘后挂，第二天起生效。突破当天就进的，用突破那根的最低价。
  出场：1.5R 平一半、剩下止损挪到成本，最多拿 120 天（同《541》的出场 A）。同一根里先算止损。成本单边 5 个基点。
相邻三档：之前突破次数 3 / 5 / 8，止损缓冲 0.25 / 0.5 / 0.75 倍 ATR（主口径 5 次、0.5）。
"""
import os, sys, json, glob, numpy as np, pandas as pd, pyarrow.parquet as pq
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_甲"); os.makedirs(OUT, exist_ok=True)
END_US = "2021-12-31"; WIN = 20; FEE = 0.0005; MAXH = 120
ETF19 = ["SPY", "QQQ", "IWM", "DIA", "XLK", "SMH", "XLF", "KRE", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC", "TQQQ", "SOXL"]


def 读数据():
    S = {}
    for s in ETF19:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:END_US]
        k = d.adjusted_close / d.close
        S[s] = ("ETF", d.index, (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float))
    for s, f in (("BTC", "market_tech_exam_1118/BTC_日线_Coinbase.csv"), ("ETH", "market_tech_exam_1118/ETH_日线_Coinbase.csv")):
        d = pd.read_csv(os.path.join(ROOT, f)); d.index = pd.to_datetime(d.time).dt.tz_localize(None); d = d.sort_index()
        S[s] = ("币", d.index, *(d[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume")))
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); dev = set(hold["研发池名单"])
    f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); names = pq.read_schema(f).names
    syms = sorted({n.split("'")[3] for n in names if n.startswith("('close'")} & dev)
    C = pq.read_table(f, columns=[f"('close', '{s}')" for s in syms] + ["date"]).to_pandas()
    C = C.set_index("date") if "date" in C.columns else C; C.index = pd.to_datetime(C.index); C = C.loc[:END_US]
    first = {s: C.iloc[:, i].first_valid_index() for i, s in enumerate(syms)}
    keep = [s for s in syms if first[s] is not None and first[s] <= pd.Timestamp("2004-12-31")]
    W = pq.read_table(f, columns=[f"('{x}', '{s}')" for s in keep for x in ("open", "high", "low", "close", "volume")] + ["date"]).to_pandas()
    W = W.set_index("date") if "date" in W.columns else W; W.index = pd.to_datetime(W.index); W = W.loc[:END_US]
    if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([tuple(x.strip("()' ").replace("'", "").split(", ")) for x in W.columns])
    for s in keep:
        a = [W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume")]
        S[s] = ("个股", W.index, *a)
    return S


def 找突破(o, h, l, c, v):
    n = len(c); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    top = pd.Series(h).shift(1).rolling(WIN, min_periods=WIN).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy()
    va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy(); a1 = np.r_[np.nan, atr[:-1]]
    ev = []; last = -99
    cand = np.where((c > top + 0.3 * a1) & (v > 1.4 * va) & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]
    for i in cand:
        if i - last < WIN or i + 1 >= n: continue
        hh = h[i - WIN:i]; ll = l[i - WIN:i]
        if (hh >= top[i] - 0.25 * a1[i]).sum() < 2 or (ll <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; L = top[i]; A = atr[i]; j1 = min(n, i + 1 + WIN); seg = l[i + 1:j1]
        done = (i + WIN) < n                                   # 20 根走完了才有「历史」结果
        if len(seg) and np.isfinite(seg).any():
            k = int(np.nanargmin(seg)); mn = seg[k]; 踩 = bool(mn <= L + 0.25 * A); 深 = (L - mn) / A; 天 = k + 1
        else: 踩, 深, 天 = False, np.nan, np.nan
        ev.append(dict(i=int(i), L=L, A=A, c=c[i], lo=l[i], 踩=踩, 深=深 if 踩 else np.nan, 天=天 if 踩 else np.nan, 走完ix=int(i + WIN), done=done))
    return ev, atr


@njit(cache=True)
def 跑(o, h, l, c, atr, t, lim, buf):
    """t = 突破那天。lim < 0：突破当天收盘进；否则 t+1..t+20 挂 lim 买单。返回 (成交?, R, 平仓下标)。"""
    n = len(c)
    if lim < 0:
        k = t; E = c[t]; S = l[t] - buf * atr[t]
    else:
        k = -1
        for j in range(t + 1, min(n, t + 1 + WIN)):
            if np.isnan(l[j]): continue
            if l[j] <= lim:
                k = j; E = min(o[j], lim) if not np.isnan(o[j]) else lim; break
        if k < 0: return 0, 0.0, -1
        S = l[k] - buf * atr[k]
    risk = E - S
    if not (risk > 0): return 0, 0.0, -1
    tgt = E + 1.5 * risk; rem = 1.0; got = 0.0; fee = E * FEE / risk; st = S; half = False; last = k
    for j in range(k + 1, min(n, k + 1 + MAXH)):
        if np.isnan(c[j]): continue
        last = j
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st
            got += rem * (fp - E) / risk; fee += rem * fp * FEE / risk; return 1, got - fee, j
        if not half and h[j] >= tgt:
            fp = max(o[j], tgt) if not np.isnan(o[j]) else tgt
            got += 0.5 * (fp - E) / risk; fee += 0.5 * fp * FEE / risk; rem = 0.5; half = True; st = E
    got += rem * (c[last] - E) / risk; fee += rem * c[last] * FEE / risk
    return 1, got - fee, last


def 统计(R):
    R = np.asarray(R, float)
    if len(R) == 0: return dict(笔数=0)
    w = R[R > 0].sum(); lo = -R[R < 0].sum(); cs = np.cumsum(R)
    return dict(笔数=len(R), 每笔R=round(R.mean(), 3), 中位R=round(float(np.median(R)), 3), 赚钱笔pct=round((R > 0).mean() * 100, 1), 利润因子=round(w / lo, 2) if lo > 0 else np.nan,
                t=round(R.mean() / (R.std(ddof=1) / np.sqrt(len(R))), 2) if len(R) > 2 else np.nan, 最深亏损R=round(float((cs - np.maximum.accumulate(np.r_[0, cs])[1:]).min()), 1))


if __name__ == "__main__":
    S = 读数据(); print("票数", {k: sum(1 for v in S.values() if v[0] == k) for k in ("ETF", "个股", "币")}, flush=True)
    ALL = []; ARR = {}
    for s, (cls, idx, o, h, l, c, v) in S.items():
        ev, atr = 找突破(o, h, l, c, v); ARR[s] = (o, h, l, c, atr)
        for e in ev: ALL.append(dict(e, 票=s, 类=cls, 日=idx[e["i"]], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01")))
    E = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True); E.to_parquet(os.path.join(OUT, "全部突破.parquet"))
    print("突破总数", len(E), E.groupby("类").size().to_dict(), flush=True)
    # 按日期往前推：每到一次突破，先把「走完日 < 这一天」的老突破加进各票、各类的记录（只用已经知道结果的）
    import bisect
    D = E[E.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0
    票记 = {}; 类记 = {}; 够5 = {}                                 # 记录 = [次数, 踩次数, 排好序的深度]
    def 加(dic, k, 踩, 深):
        x = dic.setdefault(k, [0, 0, []]); x[0] += 1
        if 踩: x[1] += 1; bisect.insort(x[2], 深)
        return x
    def 读(x):
        if x is None or x[0] == 0: return 0, np.nan, np.nan
        dl = x[2]; m = len(dl)
        return x[0], x[1] / x[0], (np.nan if m == 0 else (dl[m // 2] if m % 2 else 0.5 * (dl[m // 2 - 1] + dl[m // 2])))
    rng = np.random.default_rng(5991); 最少们 = (3, 5, 8); 缓冲们 = (0.25, 0.5, 0.75)
    rows = []; 随 = {}
    for r in E.itertuples():
        d64 = np.datetime64(r.日)
        while ptr < len(D) and dW[ptr] < d64:
            q = D.iloc[ptr]; x = 加(票记, q.票, q.踩, q.深); 加(类记, q.类, q.踩, q.深)
            if x[0] == 5: 够5.setdefault(q.类, []).append(q.票)
            ptr += 1
        n_own, p_own, d_own = 读(票记.get(r.票))
        if n_own < min(最少们): continue
        n_all, p_all, d_all = 读(类记.get(r.类))
        o, h, l, c, atr = ARR[r.票]; t = r.i
        lim = lambda p, d: -1.0 if (not np.isfinite(p) or p < 1 / 3 or not np.isfinite(d)) else r.L - d * r.A
        for buf in 缓冲们:
            rec = dict(票=r.票, 类=r.类, 日=r.日, 之前次数=n_own, 缓冲=buf, 自己占比=p_own, 自己深度=d_own, 合占比=p_all, 合深度=d_all)
            for nm, lm in (("照自己", lim(p_own, d_own)), ("照合在一起", lim(p_all, d_all)), ("突破就追", -1.0)):
                f, R, x = 跑(o, h, l, c, atr, t, lm, buf); rec[nm + "_成交"] = f; rec[nm + "_R"] = R if f else np.nan; rec[nm + "_挂单"] = lm
            rows.append(rec)
        if n_own >= 5:                                              # 换别的票（同一类、同一天已有 ≥5 次走完突破），抽 200 次，只在缓冲 0.5
            pool = [s2 for s2 in 够5.get(r.类, []) if s2 != r.票]
            if pool:
                pick = rng.integers(0, len(pool), 200); out = np.full(200, np.nan); fl = np.zeros(200); cache = {}
                for q, ix in enumerate(pick):
                    s2 = pool[ix]
                    if s2 not in cache: _, p2, d2 = 读(票记[s2]); cache[s2] = lim(p2, d2)
                    f, R, x = 跑(o, h, l, c, atr, t, cache[s2], 0.5); fl[q] = f; out[q] = R if f else np.nan
                随[(r.票, r.日)] = (fl, out)
    T = pd.DataFrame(rows); T.to_parquet(os.path.join(OUT, "逐次.parquet"))
    keys = list(随.keys()); FL = np.array([随[k][0] for k in keys]); RR = np.array([随[k][1] for k in keys])
    np.save(os.path.join(OUT, "换票_成交.npy"), FL); np.save(os.path.join(OUT, "换票_R.npy"), RR)
    pd.DataFrame(keys, columns=["票", "日"]).to_parquet(os.path.join(OUT, "换票_键.parquet"))
    print("DONE", len(T), len(keys), flush=True)
