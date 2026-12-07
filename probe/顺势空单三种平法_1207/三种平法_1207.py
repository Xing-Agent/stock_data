# -*- coding: utf-8 -*-
"""顺势空单：跌破颈线后砸到下一个区间下沿，三种平法 × 补空加不加，六格并排（跑批-3 · 2026-12-07 · 任务板 12-07 07:55，出处《279》待拍板第 1 条）

找什么样的（每根 K 线收盘时往回看，只用已经走完的 K 线）：
  · 区间 = 前 N 根 K 线（4 小时 N=120，卡里「箱体 = 过去 120 根 4 小时线」；日线卡里没给，跑 40/60/90，主用 60）。
  · 颈线 = 区间最低价；要求区间下沿被碰过至少 2 次：区间里至少 2 个确认的摆动低点（左右各 5 根，右边 5 根走完才算）
    落在颈线往上 0.5×ATR 以内，两次隔 ≥10 根（0.5 是我们定的，跑 0.3/0.5/0.8）。
  · 跌破 = 收盘 < 颈线 − 0.25×ATR，且前一根收盘还没跌破（卡里三重顶的扳机「收盘跌破颈线 0.25×ATR」）。
  · 下一根开盘空。止损 = 颈线 + 1×ATR（卡里「回踩空：颈线上方 1×ATR」）；另加卡里的「收盘站回颈线上方就走」。
  · 第一目标 =「下一个区间下沿」：进场价往下至少 1×ATR 的、最近的一个确认摆动低点（往回看 500 根）；找不到就用颈线 − 区间高度。
    （卡里第一目标位的规矩：最近的平台 / 摆动点，离入场不到 1×ATR 取下一个。）
平法（到第一目标时）：① 平 75%；② 卡里分票默认值（SPY、QQQ、SOXX 属「其余」= 50%，BTC = 65%）；③ 平一半。
  平完剩下的：止损挪到成本；收盘站上 20 根均线（卡里「剩下的等反弹到阻力再出」里离得最近的那条线）就走；最多拿 120 根。
补空（「反抽颈线不过」）：到过第一目标以后 60 根以内，有一根 K 线最高到了颈线下方 0.5×ATR 以内、收盘仍在颈线下、且收在这根 K 线的下半段（受阻）
  → 下一根开盘再空 1 份（风险和第一笔一样）。止损 = 到第一目标以后的反抽最高价 + 0.5×ATR（卡里反抽空的止损）；目标、平法、剩下的出法同上。
  期间收盘站回颈线就不补。一次大跌只补一次。0.5×ATR 那个区是我们定的，跑 0.25/0.5/1.0。
同一根 K 线既碰止损又碰目标，算先碰止损（保守）。成本：ETF 每边 2 个基点，BTC 每边 10 个基点。
账户：每一份风险 = 账户的 1%，一次大跌（第一笔 + 补的那笔）全部平完时一起记账，复利。
随机对照：进场 K 线随机挑（同一只、同一周期、同一段），颈线、区间高度按真实那批的「离进场几倍 ATR」抽，其余规则一模一样，跑 300 次。
数据：美股只读到 2021-12-31；BTC 用到 2026-11。分段：美股 2005–2014、2015–2021；BTC 2017–2021、2022–2026。
用法：python3 三种平法_1207.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); K = os.path.join(HERE, "K线"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1207)
默认平 = {"SPY": 0.5, "QQQ": 0.5, "SOXX": 0.5, "BTC": 0.65}
段们 = {"US": (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31")),
       "BTC": (("2017-2021", "2017-01-01", "2021-12-31"), ("2022-2026", "2022-01-01", "2026-12-31"))}


def 读(t, 周期):
    d = pd.read_parquet(os.path.join(K, f"{t}_{周期}.parquet")).sort_index()
    O, H, L, C = (d[c].values.astype(float) for c in "ohlc")
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
    ATR = pd.Series(TR).rolling(14, min_periods=14).mean().values; MA20 = pd.Series(C).rolling(20, min_periods=20).mean().values
    n = len(C); sw = np.zeros(n, bool)
    for i in range(5, n - 5):
        w = L[i - 5:i + 6]
        sw[i] = L[i] == w.min() and (L[i - 5:i] > L[i]).all()
    # 日线行情（卡里：收盘 < 20 日线 < 50 日线，且 20 日线比 3 天前低 = 下跌）——给 4 小时线用前一个走完的交易日
    dd = pd.read_parquet(os.path.join(K, f"{t}_1d.parquet")).sort_index(); c = dd.c
    m20 = c.rolling(20).mean(); m50 = c.rolling(50).mean(); 跌 = (c < m20) & (m20 < m50) & (m20 < m20.shift(3))
    if 周期 == "1d": reg = 跌.reindex(d.index).fillna(False).values
    else:
        dk = pd.Series(跌.values, index=dd.index.normalize()); day = d.index.normalize()
        reg = dk.shift(1).reindex(day, method="ffill").fillna(False).values
    return dict(t=t, 周期=周期, idx=d.index, O=O, H=H, L=L, C=C, ATR=ATR, MA20=MA20, sw=sw, reg=np.asarray(reg, bool), n=n)


def 目标(S, t, entry, a, neck, boxh, look=500):
    L, sw = S["L"], S["sw"]; lo = max(0, t - look)
    i = np.flatnonzero(sw[lo:t - 4]) + lo        # 到 t 为止已确认（右边 5 根走完）
    c = L[i][L[i] < entry - a] if len(i) else np.array([])
    return (float(c.max()), "摆动低点") if len(c) else (neck - boxh, "区间高度往下量")


def 管一笔(S, e, entry, stop, T1, neck, f, cost, 最多=120):
    """从第 e 根开盘进场的空单。返回 (R, 出场根, 到没到T1, 到T1那根, 明细)"""
    O, H, L, C, MA = S["O"], S["H"], S["L"], S["C"], S["MA20"]; n = S["n"]; R0 = stop - entry
    if R0 <= 0: return None
    pos = 1.0; pnl = 0.0; hit = False; hit_j = None; st = stop; how = ""
    for j in range(e, min(n, e + 最多)):
        if not hit:
            if H[j] >= st: px = max(O[j], st) if j > e else st; pnl += pos * (entry - px); pos = 0; how = "止损"; break
            if L[j] <= T1:
                px = min(O[j], T1) if j > e else T1; pnl += f * (entry - px); pos -= f; hit = True; hit_j = j; st = entry
                if pos <= 1e-9: how = "到目标全平"; break
                continue
            if C[j] > neck: pnl += pos * (entry - C[j]); pos = 0; how = "站回颈线"; break
        else:
            if H[j] >= st: px = max(O[j], st); pnl += pos * (entry - px); pos = 0; how = "剩下的保本出"; break
            if C[j] > MA[j]: pnl += pos * (entry - C[j]); pos = 0; how = "剩下的站上20线出"; break
    if pos > 0: j = min(n - 1, e + 最多 - 1); pnl += pos * (entry - C[j]); how = (how or "") + "到期"
    R = pnl / R0 - 2 * cost * entry / R0
    return R, j, hit, hit_j, how


def 补空(S, hit_j, e0, neck, f, cost, z, 窗=60):
    O, H, L, C, A = S["O"], S["H"], S["L"], S["C"], S["ATR"]; n = S["n"]
    rh = -np.inf
    for j in range(hit_j + 1, min(n - 1, hit_j + 1 + 窗)):
        rh = max(rh, H[j])
        if C[j] > neck: return None
        if H[j] >= neck - z * A[j] and C[j] <= neck and C[j] < (H[j] + L[j]) / 2:
            ea = O[j + 1]; sa = rh + 0.5 * A[j]
            if ea >= sa: return None
            Ta, _ = 目标(S, j, ea, A[j], neck, 0)
            if Ta >= ea - 1e-9: return None
            r = 管一笔(S, j + 1, ea, sa, Ta, neck, f, cost)
            return None if r is None else (r[0], r[1], j + 1, ea, sa, Ta, r[4])
    return None


def 找事件(S, N, tol):
    """区间下沿被碰过：照《965》v1 的箱子认法——区间里最低价落在「箱底往上 tol×箱高」以内的 K 线，第一根和最后一根隔 ≥10 根。"""
    H, L, C, A = S["H"], S["L"], S["C"], S["ATR"]; n = S["n"]; ev = []
    for t in range(N + 30, n - 1):
        a = A[t]
        if not np.isfinite(a) or not np.isfinite(A[t - 1]): continue
        s = t - N; neck = L[s:t].min()
        if not (C[t] < neck - 0.25 * a and C[t - 1] >= neck - 0.25 * A[t - 1]): continue
        hi = H[s:t].max(); near = np.flatnonzero(L[s:t] <= neck + tol * (hi - neck))
        if len(near) < 2 or near[-1] - near[0] < 10: continue
        ev.append((t, neck, hi - neck))
    return ev


def 跑(S, N, tol, z, cost, 平们, 只要=None):
    """按时间走，一次大跌（含补空）平完以后才找下一个。返回每格的逐笔。"""
    evs = 找事件(S, N, tol); O, A = S["O"], S["ATR"]; out = {k: [] for k in 平们}
    for 格, (f, 补) in 平们.items():
        busy = -1
        for (t, neck, boxh) in evs:
            if t <= busy: continue
            e = t + 1; entry = O[e]; stop = neck + 1.0 * A[t]
            T1, 来源 = 目标(S, t, entry, A[t], neck, boxh)
            if T1 >= entry: continue
            r = 管一笔(S, e, entry, stop, T1, neck, f, cost)
            if r is None: continue
            R, j_end, hit, hit_j, how = r; add = None
            if 补 and hit: add = 补空(S, hit_j, e, neck, f, cost, z)
            end = max(j_end, add[1] if add else -1); busy = end
            out[格].append(dict(信号=S["idx"][t], 进场=S["idx"][e], 进场价=round(entry, 4), 颈线=round(neck, 4), 止损=round(stop, 4), 第一目标=round(T1, 4), 目标从哪来=来源,
                               一份风险占价pct=round((stop - entry) / entry * 100, 2), 到没到目标="到了" if hit else "没到", 第一笔R=round(R, 3), 第一笔怎么出=how,
                               补没补="补了" if add else "", 补的R=round(add[0], 3) if add else 0.0, 补的进场=S["idx"][add[2]] if add else None, 补的怎么出=add[6] if add else "",
                               合计R=round(R + (add[0] if add else 0.0), 3), 平完=S["idx"][min(end, S["n"] - 1)], 日线下跌=bool(S["reg"][t]),
                               颈线离进场ATR=(neck - entry) / A[t], 区间高ATR=boxh / A[t], 年=S["idx"][e].year))
    return out


def 统计(x, 年数):
    if len(x) == 0: return dict(笔数=0)
    R = x.合计R.values; w = R[R > 0]; l = R[R <= 0]
    eq = np.cumprod(1 + 0.01 * R); dd = (eq / np.maximum.accumulate(np.r_[1.0, eq])[1:] - 1).min()
    return dict(笔数=len(R), 到第一目标=int((x.到没到目标 == "到了").sum()), 补空次数=int((x.补没补 == "补了").sum()), 胜率pct=round(len(w) / len(R) * 100, 1),
                盈亏比=round(w.mean() / -l.mean(), 2) if len(w) and len(l) and l.mean() < 0 else np.nan, 每笔平均R=round(R.mean(), 3),
                利润因子=round(w.sum() / -l.sum(), 2) if len(l) and l.sum() < 0 else np.nan, 最好R=round(R.max(), 2), 最差R=round(R.min(), 2),
                账户每年赚pct=round((eq[-1] ** (1 / 年数) - 1) * 100, 2), 账户最深亏pct=round(min(dd, 0) * 100, 1))


def 随机(S, real, N, f, 补, z, cost, a0, b0, reps=int(os.environ.get("REPS", "300"))):
    """真实那批的几何形状（颈线、区间高离进场几倍 ATR）原样抽，进场时间随机。返回 reps 个平均 R。"""
    if len(real) == 0: return np.array([])
    idx = S["idx"]; cand = np.flatnonzero((idx >= a0) & (idx <= b0) & np.isfinite(S["ATR"]))[:-2]
    cand = cand[cand > N + 30]; geo = real[["颈线离进场ATR", "区间高ATR"]].values; m = len(real); res = []
    for _ in range(reps):
        Rs = []
        for g in geo[rng.integers(0, len(geo), m)]:
            t = int(rng.choice(cand)); e = t + 1; entry = S["O"][e]; a = S["ATR"][t]; neck = entry + g[0] * a; stop = neck + a
            T1, _ = 目标(S, t, entry, a, neck, g[1] * a)
            r = 管一笔(S, e, entry, stop, T1, neck, f, cost)
            if r is None: continue
            R = r[0]
            if 补 and r[2]:
                ad = 补空(S, r[3], e, neck, f, cost, z)
                if ad: R += ad[0]
            Rs.append(R)
        res.append(np.mean(Rs) if Rs else np.nan)
    return np.array(res)


if __name__ == "__main__":
    行, 逐笔, 档行 = [], [], []
    for t in ("QQQ", "SPY", "SOXX", "BTC"):
        for 周期 in ("4h", "1d"):
            S = 读(t, 周期); cost = 0.001 if t == "BTC" else 0.0002
            N0 = 120 if 周期 == "4h" else 60
            平们 = {"①平75%": (0.75, False), f"②卡里默认{int(默认平[t]*100)}%": (默认平[t], False), "③平一半": (0.5, False),
                   "①平75%+补空": (0.75, True), f"②卡里默认{int(默认平[t]*100)}%+补空": (默认平[t], True), "③平一半+补空": (0.5, True)}
            res = 跑(S, N0, 0.15, 0.5, cost, 平们)
            for 段, a0, b0 in 段们["BTC" if t == "BTC" else "US"]:
                yrs = (min(pd.Timestamp(b0), S["idx"][-1]) - pd.Timestamp(a0)).days / 365.25
                for 格, L_ in res.items():
                    x = pd.DataFrame(L_)
                    if len(x): x = x[(x.进场 >= a0) & (x.进场 <= b0 + " 23:59")]
                    st = 统计(x, yrs)
                    f, 补 = 平们[格]
                    rr = 随机(S, x, N0, f, 补, 0.5, cost, pd.Timestamp(a0), pd.Timestamp(b0 + " 23:59")) if len(x) else np.array([])
                    st["随机平均R中位"] = round(float(np.nanmedian(rr)), 3) if len(rr) else np.nan
                    st["随机分位"] = round(float((rr < st.get("每笔平均R", np.nan)).mean() * 100), 1) if len(rr) else np.nan
                    xd = x[x.日线下跌] if len(x) else x; sd = 统计(xd, yrs)
                    行.append(dict(票=t, 周期=周期, 段=段, 格=格, **st, 日线下跌时_笔数=sd.get("笔数", 0), 日线下跌时_胜率pct=sd.get("胜率pct"), 日线下跌时_每笔平均R=sd.get("每笔平均R")))
                    for r in x.to_dict("records") if len(x) else []: 逐笔.append(dict(票=t, 周期=周期, 段=段, 格=格, **r))
                print(t, 周期, 段, flush=True)
            # 相邻三档：一次只动一个数，看六格平均 R（全段合起来）
            档们 = ([("区间长度", (n_, 0.15, 0.5)) for n_ in ((60, 120, 180) if 周期 == "4h" else (40, 60, 90))] +
                   [("碰下沿容差占箱高", (N0, v, 0.5)) for v in (0.10, 0.15, 0.25)] + [("补空区离颈线ATR", (N0, 0.15, v)) for v in (0.25, 0.5, 1.0)])
            for 名, (N, tol, z) in 档们:
                r2 = 跑(S, N, tol, z, cost, 平们)
                for 段, a0, b0 in 段们["BTC" if t == "BTC" else "US"]:
                    row = dict(票=t, 周期=周期, 段=段, 动的是=名, 档=(N, tol, z))
                    for 格, L_ in r2.items():
                        x = pd.DataFrame(L_)
                        x = x[(x.进场 >= a0) & (x.进场 <= b0 + " 23:59")] if len(x) else x
                        row[格] = f"{len(x)}笔 {x.合计R.mean():.2f}R" if len(x) else "0笔"
                    档行.append(row)
            print(t, 周期, "三档完", flush=True)
    pd.DataFrame(行).to_csv(os.path.join(OUT, "六格汇总.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(逐笔).to_csv(os.path.join(OUT, "逐笔.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(档行).to_csv(os.path.join(OUT, "相邻三档.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
