# -*- coding: utf-8 -*-
"""《812》第 1~3 条：Gemini 的出场、止损、扫掉后再进一次（丁 · 2026-12-02）

大白话：进场不变（箱体突破后等回踩接，补全的池子、含退市，和《953》同一批单子）。
  出场：老规矩（1.5 倍风险平一半、挪成本、最多 120 天）对 Gemini 三档：
    基准：第一目标 = max(1.5 倍风险, 进场前 60 日最高 − 0.25 ATR)，到了平 50%，剩下止损挪到进场价 +0.1%；
          收盘浮盈到 2.5 倍风险以后开始跟：止损 = max(原止损, 20 日 EMA − 0.3 ATR, 最近 10 天里确认的摆动低点 − 0.2 ATR)，只上不下；
          收盘高过 200 日线 40% 且当天是 60 天最大量 → 以后改跟 5 日 EMA；最长 180 天。
    偏紧：1.2 倍风险 / 40 日高、平 60%、跟 10 日 EMA、乖离 30%。偏宽：2 倍风险 / 120 日高、平 40%、跟 50 日均线 −0.5 ATR + 20 天摆动低点、乖离 55%。
  止损：老 = 成交那天最低 − 0.5 ATR；新 = 回踩那一段（突破日到成交日）最低和箱体上沿取低 − 0.5 ATR，宽过 2.5 ATR 或 9% 不做；
        相邻一档「宽」= 进场价 − 1.5 ATR（照 Gemini 说的总宽 1.2~1.8 ATR 取中间）。
  再进：初始止损被扫掉后 1~5 天内收盘站回进场价，第二天开盘再买一次，止损 = 扫掉那一段最低 − 0.5 ATR（同样 2.5 ATR / 9% 上限），出场同原单；只许一次。
        和「同一只票随机挑 20 天、同样止损出场」比。
  账户：《953》那两套（950 套、952 套），都不加大盘、最多 10 只，进出各 5 个基点。
用法：python3 出场Gemini_1202.py
"""
import os, sys, time, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out4"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201")


@njit(cache=True)
def G出场(O, H, L, C, V, ATR, MAt, E5, MA200, j, k, E, S, T1, frac, off, w, thr, 天, ed, ef, ep):
    n = C.shape[0]; R = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1; st = S; half = False; act = False; late = False; last = k
    for d in range(k + 1, min(n, k + 天 + 1)):
        if np.isnan(C[d, j]): continue
        last = d
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not half) and H[d, j] >= T1:
            px = T1 if np.isnan(O[d, j]) else max(O[d, j], T1); ed[m] = d; ef[m] = -frac; ep[m] = px; m += 1; half = True
            if E * 1.001 > st: st = E * 1.001
        if C[d, j] >= E + 2.5 * R: act = True
        if (not late) and not np.isnan(MA200[d, j]) and C[d, j] > (1 + thr) * MA200[d, j] and d >= 59:
            big = True
            for i in range(d - 59, d):
                if V[i, j] > V[d, j]: big = False; break
            if big: late = True
        if act and not np.isnan(ATR[d, j]):
            ma = E5[d, j] if late else MAt[d, j]
            if not np.isnan(ma):
                c1 = ma - off * ATR[d, j]
                if c1 > st: st = c1
            for i in range(d - 3, d - w, -1):          # 最近一个确认的摆动低点（左右各 3 根更高）
                if i - 3 < 0: break
                x = L[i, j]
                if np.isnan(x): continue
                okk = True
                for u in range(1, 4):
                    if not (L[i - u, j] > x and L[i + u, j] > x): okk = False; break
                if okk:
                    c2 = x - 0.2 * ATR[d, j]
                    if c2 > st: st = c2
                    break
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


档参 = {"基准": (1.5, 60, 0.5, "ema20", 0.3, 10, 0.40), "偏紧": (1.2, 40, 0.6, "ema10", 0.3, 10, 0.30), "偏宽": (2.0, 120, 0.4, "ma50", 0.5, 20, 0.55)}


def 出一单(数, 出场, j, k, E, S):
    O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]; ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
    if 出场 == "老规矩": A1.我们的出场(O, H, L, C, j, k, E, S, ed, ef, ep)
    else:
        rr, nh, frac, ma, off, w, thr = 档参[出场]; hh = np.nanmax(H[max(0, k - nh):k, j]) if k > 0 else np.nan
        T1 = E + rr * (E - S)
        if np.isfinite(hh): T1 = max(T1, hh - 0.25 * 数["ATR"][k, j])
        G出场(O, H, L, C, 数["V"], 数["ATR"], 数[ma], 数["ema5"], 数["ma200"], j, k, E, S, T1, frac, off, w, thr, 180, ed, ef, ep)
    return ed, ef, ep


def 被扫(ed, ef, ep, S):
    n = int((ed >= 0).sum()); return n == 2 and ep[1] <= S + 1e-9


def 造单(数, ev, 出场, 止损, 再进天):
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; nd = C.shape[0]
    rows = []; 筛掉 = 0
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
        a = ATR[k, j]
        if 止损 == "老": S = L[k, j] - 0.5 * a
        elif 止损 == "新":
            S = min(np.nanmin(L[t:k + 1, j]), r.线) - 0.5 * a
            if E - S > 2.5 * a or E - S > 0.09 * E: 筛掉 += 1; continue
        else: S = E - 1.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ed, ef, ep = 出一单(数, 出场, j, k, E, S); rows.append((q, 0, ed, ef, ep, E - S, a, j))
        if 再进天 and 被扫(ed, ef, ep, S):
            s = int(ed[1])
            for d in range(s + 1, min(nd - 1, s + 再进天 + 1)):
                if np.isfinite(C[d, j]) and C[d, j] >= E:
                    E2 = O[d + 1, j]; a2 = ATR[d, j]
                    if not np.isfinite(E2): break
                    S2 = np.nanmin(L[k:d + 1, j]) - 0.5 * a2
                    if not (E2 - S2 > 0) or E2 - S2 > 2.5 * a2 or E2 - S2 > 0.09 * E2: break
                    ed2, ef2, ep2 = 出一单(数, 出场, j, d + 1, E2, S2); rows.append((q, 1, ed2, ef2, ep2, E2 - S2, a2, j)); break
    N = len(rows); Q = np.array([x[0] for x in rows], np.int64); 再 = np.array([x[1] for x in rows], bool)
    ED = np.array([x[2] for x in rows], np.int64).reshape(N, 4); EF = np.array([x[3] for x in rows]).reshape(N, 4); EP = np.array([x[4] for x in rows]).reshape(N, 4)
    RPS = np.array([x[5] for x in rows]); A0 = np.array([x[6] for x in rows]); JJ = np.array([x[7] for x in rows], np.int64)
    return Q, 再, ED, EF, EP, RPS, A0, JJ, 筛掉


def 随机对照(数, 出场, JJ, d0, d1, 次=20, seed=7):
    """再进那几单的对照：同一只票随机挑一天，第二天开盘买，止损 = 前 5 天最低 − 0.5 ATR（2.5 ATR / 9% 上限），出场同。"""
    O, L, C, ATR = 数["O"], 数["L"], 数["C"], 数["ATR"]; rng = np.random.default_rng(seed); R = []; P = []
    for j in JJ:
        ds = np.flatnonzero(np.isfinite(C[d0:d1 - 1, j]) & np.isfinite(O[d0 + 1:d1, j]) & np.isfinite(ATR[d0:d1 - 1, j])) + d0
        ds = ds[ds >= d0 + 5]
        if len(ds) == 0: continue
        for d in rng.choice(ds, 次):
            E = O[d + 1, j]; a = ATR[d, j]; S = np.nanmin(L[d - 4:d + 1, j]) - 0.5 * a
            if not (E - S > 0) or E - S > 2.5 * a or E - S > 0.09 * E: continue
            ed, ef, ep = 出一单(数, 出场, j, d + 1, E, S); r_, p_, _ = B.单笔(ed[None], ef[None], ep[None], np.array([E - S]), np.array([True]))
            R.append(r_[0]); P.append(p_[0])
    return np.array(R), np.array(P)


def 统计(R, P, D):
    P = P[np.isfinite(P)];
    if len(P) == 0: return {}
    s = np.sort(P); cut = s[: max(1, int(len(s) * 0.99))]; g = P[P > 0].sum(); l = -P[P < 0].sum()
    return dict(笔数=len(P), 每笔R=round(float(np.nanmean(R)), 3), 每笔pct=round(float(P.mean()), 2), 赚钱占比pct=round(float((P > 0).mean() * 100), 1),
                利润因子=round(float(g / l), 2) if l > 0 else np.nan, 去掉最赚1pct后每笔pct=round(float(cut.mean()), 2), 最惨一笔pct=round(float(P.min()), 1),
                平均拿几天=round(float(np.nanmean(D)), 1))


组们 = [("老规矩", "老", 0, ""), ("老规矩", "新", 0, ""), ("基准", "老", 0, ""), ("基准", "新", 0, ""),
        ("偏紧", "老", 0, ""), ("偏紧", "新", 0, ""), ("偏宽", "老", 0, ""), ("偏宽", "新", 0, ""),
        ("老规矩", "宽", 0, ""), ("基准", "宽", 0, ""),
        ("老规矩", "新", 5, ""), ("基准", "新", 5, ""), ("基准", "新", 3, ""),
        ("老规矩", "老", 0, "强"), ("基准", "新", 0, "强")]

if __name__ == "__main__":
    t0 = time.time(); acc = []; one = []; 再表 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "ma50", "tb3", "idx")}
        数["V"] = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float); Cs = pd.DataFrame(数["C"])
        for n in (5, 10, 20): 数[f"ema{n}"] = Cs.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
        数["ma200"] = Cs.rolling(200, min_periods=200).mean().to_numpy(); del Cs
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        flt = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy(); 强 = (ev.强_老 <= 0.2).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy()
        for 出场, 止损, 再进天, 加 in 组们:
            名 = f"{'老规矩' if 出场 == '老规矩' else 'Gemini' + 出场}|{止损}止损" + (f"|扫掉{再进天}天内再进" if 再进天 else "") + ("|强弱前20%" if 加 else "")
            Q, 再, ED, EF, EP, RPS, A0, JJ, 筛掉 = 造单(数, ev, 出场, 止损, 再进天)
            base = np.ones(len(Q), bool) if not 加 else 强[Q]
            R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(len(Q), bool))
            one.append(dict(段=段名, 组=名, 因止损太宽不做=筛掉, **统计(R[base], P[base], D[base])))
            if 再进天:
                rr, pp = 随机对照(数, 出场, JJ[再], d0, d1)
                再表.append(dict(段=段名, 组=名, 再进笔数=int(再.sum()), **{f"再进_{k}": v for k, v in 统计(R[再], P[再], D[再]).items()},
                               随机对照笔数=len(pp), 随机对照每笔R=round(float(np.nanmean(rr)), 3), 随机对照每笔pct=round(float(np.nanmean(pp)), 2),
                               原单里被扫掉的笔数=int(sum(被扫(ED[i], EF[i], EP[i], EP[i, 0] - RPS[i]) for i in np.flatnonzero(~再)))))
            for 套, 用, KEY in (("950套", base, K950[Q]), ("952套", base & flt[Q], K952[Q])):
                eq, npos, inv, ntr = B.账户(数["C"], ED, EF, EP, RPS, A0, JJ, KEY, 用, 数["tb3"], d0, d1, 0 if 套 == "950套" else 1)
                m = A1.量(eq, idx, None, d0, d1)
                acc.append(dict(段=段名, 账户=套, 组=名, 候选笔数=int(用.sum()), **m, 平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1),
                                资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1)))
            print(段, 名, round(time.time() - t0), "秒", flush=True)
            pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(再表).to_csv(os.path.join(OUT, "再进.csv"), index=False, encoding="utf-8-sig")
    print("DONE", round(time.time() - t0))
