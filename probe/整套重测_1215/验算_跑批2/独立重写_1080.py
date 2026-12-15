# -*- coding: utf-8 -*-
"""跑批-2 独立验算《1116》（跑批-3）和跑批-5 的重叠格：只照《1080》的文字自己重写，不看 一_找信号.py / 二_算账.py / 三_出场这一头_跑批5.py。
共用的只有：key_levels.plan()（《1080》指定的定义）、数_一/二.npz 的价格和池子 M（《1115》说的约 1,200 / 720 只，和 M 每天平均只数对得上）、量_一/二.npz。
算两格：第 1 层（信号日 + 次日突破）和第 2 层（再加四条不进），出场甲（+1.5R 平一半、挪成本、剩下到第一目标；时间止损 15 天 / 不加最多 120 天），进出各 5 个基点。
我自己拿不准、《1080》没写死的地方，都用开关列出来，主结果用最直白的读法，另跑几个变体看差多少。"""
import os, sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "skills_v2/xing-ta-master/scripts")); import key_levels as K
D = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
COST = 0.0005
段们 = {"一": ("2005-01-01", "2014-12-31"), "二": ("2015-01-01", "2021-12-31")}
G = {}


def 载(段):
    z = np.load(os.path.join(D, f"数_{段}.npz"), allow_pickle=True); v = np.load(os.path.join(D, f"量_{段}.npz"), allow_pickle=True)
    return dict(O=z["O"], H=z["H"], L=z["L"], C=z["C"], V=v["V"], M=z["M"], spy=z["spyC"], idx=np.array([str(x)[:10] for x in z["idx"]]), syms=z["syms"])


def 出场甲(O, H, L, C, e, entry, stop, tgt, tstop, last):
    """返回 (R, 出场日)。e = 进场日下标。"""
    risk = entry - stop; tp = entry + 1.5 * risk; half = False; p1 = None; st = stop
    cap = e + (tstop if tstop else 120)
    if L[e] <= stop:   # 进场当天碰止损：亏 1R
        return (stop * (1 - COST) - entry * (1 + COST)) / risk, e
    k = e
    while True:
        k += 1
        if k > last: k = last; px = C[k]; break
        o, h, l = O[k], H[k], L[k]
        if o <= st: px = o; break
        if l <= st: px = st; break
        if not half:
            if tgt <= tp:   # 第一目标不到 1.5R：到了就全走
                if o >= tgt: px = o; break
                if h >= tgt: px = tgt; break
            else:
                if o >= tp or h >= tp:
                    p1 = o if o >= tp else tp; half = True; st = entry
                    if o >= tgt: px = o; break
                    if h >= tgt: px = tgt; break
        else:
            if o >= tgt: px = o; break
            if h >= tgt: px = tgt; break
        if k >= cap: px = C[k]; break
    if half:
        g = 0.5 * (p1 * (1 - COST) - entry * (1 + COST)) + 0.5 * (px * (1 - COST) - entry * (1 + COST))
    else:
        g = px * (1 - COST) - entry * (1 + COST)
    return g / risk, k


def 一只(args):
    段, j, opt = args
    d = G[段]; O, H, L, C, V, M = (d[k][:, j] for k in ("O", "H", "L", "C", "V", "M"))
    ok = ~np.isnan(C) & ~np.isnan(H) & ~np.isnan(L) & ~np.isnan(O)
    rows = np.flatnonzero(ok)
    if len(rows) < 260: return []
    o, h, l, c, v = O[rows], H[rows], L[rows], C[rows], np.nan_to_num(V[rows]); m = M[rows]; dates = d["idx"][rows]; spy = d["spy"][rows]
    a0, a1 = 段们[段]; pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    atr_prev = np.full(len(c), np.nan); cs = np.cumsum(tr)
    for t in range(15, len(c)): atr_prev[t] = (cs[t - 1] - cs[t - 15]) / 14   # 截到 T−1 的 14 天 ATR（= plan 用的 a）
    rng = h - l
    pat_shadow = ((np.minimum(o, c) - l) >= 0.45 * rng) & ((c - l) >= 0.45 * rng) & (rng > 0)
    pat_bull = (c > o) & ((h - c) <= 0.25 * rng) & (c > pc)
    pat_inside = (c > o) & (h <= np.r_[np.inf, h[:-1]]) & (l >= np.r_[-np.inf, l[:-1]]) & (v < np.r_[np.inf, v[:-1]])
    spy_ma20 = pd.Series(spy).rolling(20).mean().to_numpy(); spy_ret = spy / np.r_[spy[0], spy[:-1]] - 1
    vavg20 = pd.Series(v).shift(1).rolling(20).mean().to_numpy()
    last = len(c) - 1
    out = []; done_legs = set(); busy_until = -1
    for T in range(240, len(c) - 1):
        if not (a0 <= dates[T] <= a1) or not m[T]: continue
        a = atr_prev[T]
        if not (a > 0) or rng[T] < opt["amp"] * a: continue
        if not (pat_shadow[T] or pat_bull[T] or pat_inside[T]): continue
        if opt["one_at_a_time"] and T <= busy_until: continue
        win = [dict(date=dates[i], open=float(o[i]), high=float(h[i]), low=float(l[i]), close=float(c[i]), volume=float(v[i])) for i in range(T - 240, T)]
        p = K.plan(win, "long", K.atr(win), {})
        if "error" in p or not str(p.get("这一段的状态", "")).startswith("有效"): continue
        leg = p["用的这一段"]; sd, ed = leg["起点"]["日期"], leg["终点"]["日期"]
        si = T - 240 + [w["date"] for w in win].index(sd); ei = T - 240 + [w["date"] for w in win].index(ed)
        sv, ev = l[si], h[ei]; R_ = ev - sv
        if (sd, "long") in done_legs: continue
        L5, L618 = ev - 0.5 * R_, ev - 0.618 * R_; stop = L618 - 0.5 * a; tgt = ev
        if not (l[T] <= L5 and l[T] >= L618 - 0.25 * a and c[T] >= L618): continue
        if opt.get("skip_touch_day") or opt.get("cap60"):
            Lt = ev - float(p["从哪一档起等"]) * R_ if opt.get("touch_by_plan_zone") else L5
            t0 = next((k for k in range(ei + 1, T + 1) if l[k] <= Lt), T)
            if opt.get("skip_touch_day") and t0 == T: continue
            if opt.get("cap60") and T - t0 > 60: continue
        trig = h[T] + 0.05 * a
        f1 = spy[T] < spy_ma20[T] or spy_ret[T] < -0.012
        pb = range(ei + 1, T + 1)
        f2 = any((c[k - 1] - c[k]) > 2.5 * a for k in pb) or any(c[k] < c[k - 1] and c[k - 1] < c[k - 2] and v[k] > 1.5 * vavg20[k] and v[k - 1] > 1.5 * vavg20[k - 1] for k in pb if k - 2 >= 0)
        f3 = (tgt - trig) / (trig - stop) < 1.3
        f4 = (T - ei) > 1.5 * (ei - si)
        e = T + 1
        if o[e] > trig:
            if o[e] - trig > 0.3 * a: continue
            entry = o[e]
        elif h[e] >= trig: entry = trig
        else: continue
        r15, x15 = 出场甲(o, h, l, c, e, entry, stop, tgt, 15, last)
        r0, x0 = 出场甲(o, h, l, c, e, entry, stop, tgt, 0, last)
        out.append(dict(段=段, j=j, 票=str(d["syms"][j]), 段起点=str(sd), 信号日=dates[T], 进场日=dates[e], 进场价=entry, 止损价=stop, 第一目标价=tgt, a=a,
                        f1=f1, f2=f2, f3=f3, f4=f4, R_15=r15, R_0=r0, 出场日15=dates[x15]))
        if opt["leg_once"]: done_legs.add((sd, "long"))
        busy_until = x15
    return out


def init(段):
    G[段] = 载(段)


def 跑(段, opt, jobs=2):
    G[段] = 载(段); n = G[段]["C"].shape[1]
    with Pool(jobs, initializer=init, initargs=(段,)) as P:
        res = P.map(一只, [(段, j, opt) for j in range(n)], chunksize=20)
    return pd.DataFrame([r for x in res for r in x])


if __name__ == "__main__":
    名 = sys.argv[1] if len(sys.argv) > 1 else "主"
    opt = {"主": dict(amp=0.6, leg_once=True, one_at_a_time=False), "不限同段": dict(amp=0.6, leg_once=False, one_at_a_time=False),
           "一次一笔": dict(amp=0.6, leg_once=True, one_at_a_time=True),
           "不许碰到当天": dict(amp=0.6, leg_once=True, one_at_a_time=False, skip_touch_day=True, cap60=True),
           "照计划等待区算碰到": dict(amp=0.6, leg_once=True, one_at_a_time=False, skip_touch_day=True, cap60=True, touch_by_plan_zone=True)}[名]
    段表 = sys.argv[2].split(",") if len(sys.argv) > 2 else ["一", "二"]
    for 段 in 段表:
        df = 跑(段, opt); df.to_parquet(os.path.join(HERE, f"我的单_{名}_{段}.parquet"))
        print(段, 名, len(df), flush=True)
