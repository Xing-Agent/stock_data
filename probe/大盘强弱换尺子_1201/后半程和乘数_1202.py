# -*- coding: utf-8 -*-
"""《957》=《814》第 1、4 条（丁 · 2026-12-02）

① 出场后半程：前半程照老规矩（1.5 倍风险平一半、剩下止损挪到进场价、最多 120 天）不动；
   剩下那一半：收盘浮盈到 X 倍风险以后才开始看，收盘跌破 n 日 EMA 就第二天开盘全走。三档 2.0R/EMA15、2.5R/EMA20、3.0R/EMA30。
   和老规矩并排，都加止损上限（3 ATR / 11%、2 ATR / 7% 各一版；老规矩另给不设上限的对照）。
② 强弱和大盘当调节（照《813》问 6）：强弱（老的 126 天剔 5 天排名）前 5% 不做、5~30% 风险 ×1.2、30~50% ×0.8、后 50% 不做；
   大盘 B50（成交额前 500 只里站上 50 日线的占比，代替标普成分股，前一天收盘算、当天用）≥50% 顺风、<50% 逆风：
   三档 保守 顺 1.0 / 逆 0.5 倍、第一目标 1.5R / 1.0R；默认 1.2 / 0.6、1.8R / 1.2R；激进 1.3 / 0.8、2.0R / 1.5R；逆风时最多拿 12 只。
   和「不调」「原来的开关」（强弱老前 20%、大盘池子宽度 50/30 开关，《950》那几版）并排。出场老规矩，不加上限。
两套账户（《953》的 950 套、952 套）、两段。进场同《953》那批等回踩单。
用法：python3 后半程和乘数_1202.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out7"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); B = G.B
FEE = 0.0005; 起始 = 1_000_000.0


@njit(cache=True)
def X出场(O, H, L, C, EMA, j, k, E, S, rr, actR, ed, ef, ep):
    """前半程 = 老规矩（第一目标 rr 倍风险平一半、止损挪到进场价、最多 120 天）；actR > 0 时：收盘浮盈到 actR 倍风险以后，收盘跌破 EMA → 第二天开盘全走。"""
    n = C.shape[0]; risk = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1
    tgt = E + rr * risk; st = S; half = False; last = k; act = False; 走 = False
    for d in range(k + 1, min(n, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        if 走 and not np.isnan(O[d, j]):
            ed[m] = d; ef[m] = -9.0; ep[m] = O[d, j]; return m + 1
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not half) and H[d, j] >= tgt:
            px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -0.5; ep[m] = px; m += 1; half = True; st = E
        if actR > 0:
            if C[d, j] >= E + actR * risk: act = True
            if act and not np.isnan(EMA[d, j]) and C[d, j] < EMA[d, j]: 走 = True
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


@njit(cache=True)
def 账户调(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, M, maxp, tb, d0, d1, 套):
    """和 出场进账户_1201.账户 一样，多两样：每单风险乘数 M[q]、每天最多拿几只 maxp[d]。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        if 套 == 1 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - FEE); sh[q] -= s_
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 起始
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= maxp[d]: break
            q = buck[b]; px = EP[q, 0]; r1 = 0.01 * M[q]
            if 套 == 0:
                if not (RPS[q] > 0): continue
                full = eqprev * r1 / RPS[q]
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            else:
                if not (A0[q] > 0): continue
                full = min(0.10 * eqprev / px, r1 * eqprev / (1.5 * A0[q]))
            cost = full * px * (1 + FEE)
            if cost > cash: full = cash / (px * (1 + FEE)); cost = cash
            if full * px < 0.002 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - FEE); sh[q] = 0.0; open_[q] = False
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, ntr


def 造单(数, ev, rrs, actR, n_ema):
    """rrs：每个突破事件的第一目标倍数（数组）。返回和 G.造单 一样的东西（老止损、不再进）。"""
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; EMA = 数.get(f"ema{n_ema}", 数["C"]); nd = C.shape[0]; rows = []
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
        a = ATR[k, j]; S = L[k, j] - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        X出场(O, H, L, C, EMA, j, k, E, S, float(rrs[q]), float(actR), ed, ef, ep); rows.append((q, ed, ef, ep, E - S, a, j))
    N = len(rows)
    return (np.array([x[0] for x in rows], np.int64), np.array([x[1] for x in rows]).reshape(N, 4), np.array([x[2] for x in rows]).reshape(N, 4),
            np.array([x[3] for x in rows]).reshape(N, 4), np.array([x[4] for x in rows]), np.array([x[5] for x in rows]), np.array([x[6] for x in rows], np.int64))


if __name__ == "__main__":
    acc = []; one = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True)
        数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "tb3", "idx", "宽度", "宽度500", "灯", "spyC", "spyV")}
        Cs = pd.DataFrame(数["C"])
        for n in (15, 20, 30): 数[f"ema{n}"] = Cs.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
        del Cs
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        nE = len(ev); flt_e = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950_e = -ev.adv60.fillna(0).to_numpy(); K952_e = ev.强_新.fillna(1.0).to_numpy(); 强 = ev.强_老.to_numpy()
        B50 = np.r_[np.nan, 数["宽度500"][:-1]]                   # 前一天收盘算、当天用
        nd = len(idx); 十 = np.full(nd, 10, np.int64)

        def 跑(名, 部分, 单, 用_e, M_e, maxp):
            Q, ED, EF, EP, RPS, A0, JJ = 单
            R, P, D = B.单笔(ED, EF, EP, RPS, 用_e[Q])
            g = P[np.isfinite(P)]
            one.append(dict(段=段名, 部分=部分, 组=名, 笔数=int(np.isfinite(P).sum()), 每笔pct=round(float(np.nanmean(P)), 2), 每笔R=round(float(np.nanmean(R)), 3),
                            赚钱占比pct=round(float((g > 0).mean() * 100), 1), 利润因子=round(float(g[g > 0].sum() / -g[g < 0].sum()), 2), 拿几天=round(float(np.nanmean(D)), 1)))
            for 套, base, KEY in (("950套", np.ones(nE, bool), K950_e), ("952套", flt_e, K952_e)):
                用 = (base & 用_e)[Q]
                eq, npos, inv, ntr = 账户调(数["C"], ED, EF, EP, RPS, A0, JJ, KEY[Q], 用, M_e[Q], maxp, 数["tb3"], d0, d1, 0 if 套 == "950套" else 1)
                m = A1.量(eq, idx, None, d0, d1)
                acc.append(dict(段=段名, 部分=部分, 账户=套, 组=名, 候选笔数=int(用.sum()), **m, 年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                                平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1)))

        一 = np.ones(nE)
        # ① 后半程
        for 出场, actR, n in (("老规矩", 0.0, 20), ("2.0R后跟EMA15", 2.0, 15), ("2.5R后跟EMA20", 2.5, 20), ("3.0R后跟EMA30", 3.0, 30)):
            单 = 造单(数, ev, np.full(nE, 1.5), actR, n); Q, ED, EF, EP, RPS, A0, JJ = 单
            宽ATR = np.full(nE, np.inf); 宽pct = np.full(nE, np.inf); 宽ATR[Q] = RPS / A0; 宽pct[Q] = RPS / EP[:, 0]
            for 上限, xa, xp in (("不设上限", np.inf, np.inf), ("3ATR或11%", 3.0, 0.11), ("2ATR或7%", 2.0, 0.07)):
                if 上限 == "不设上限" and 出场 != "老规矩": continue
                跑(f"{出场}|{上限}", "①后半程", 单, (宽ATR <= xa) & (宽pct <= xp), 一, 十)
            print(段, 出场, flush=True)
        # ② 调节
        单老 = 造单(数, ev, np.full(nE, 1.5), 0.0, 20)
        倍 = A1.大盘(数, "宽度50/30")
        Q0 = 单老[0]; k_e = np.full(nE, -1); k_e[Q0] = 单老[1][:, 0]
        倍_e = np.where(k_e >= 0, 倍[np.maximum(k_e, 0)], 1.0)
        跑("不调", "②调节", 单老, np.ones(nE, bool), 一, 十)
        跑("开关：强弱老前20%", "②调节", 单老, 强 <= 0.2, 一, 十)
        跑("开关：大盘宽度50/30", "②调节", 单老, 倍_e > 0, 倍_e, 十)
        跑("开关：两样都加", "②调节", 单老, (强 <= 0.2) & (倍_e > 0), 倍_e, 十)
        顺_e = np.where(k_e >= 0, B50[np.maximum(k_e, 0)] >= 0.5, True)
        maxp = np.where(B50 >= 0.5, 10, 12).astype(np.int64)
        Ms = np.where((强 >= 0.05) & (强 < 0.30), 1.2, np.where((强 >= 0.30) & (强 <= 0.50), 0.8, 0.0)); Ms[~np.isfinite(强)] = 0.0
        for 档, (m顺, m逆, r顺, r逆) in (("保守", (1.0, 0.5, 1.5, 1.0)), ("默认", (1.2, 0.6, 1.8, 1.2)), ("激进", (1.3, 0.8, 2.0, 1.5))):
            rrs = np.where(顺_e, r顺, r逆); 单 = 造单(数, ev, rrs, 0.0, 20)
            Mm = np.where(顺_e, m顺, m逆)
            跑(f"乘数{档}：强弱×大盘", "②调节", 单, Ms > 0, Ms * Mm, maxp)
            跑(f"乘数{档}：只调大盘", "②调节", 单, np.ones(nE, bool), Mm, maxp)
        跑("乘数：只调强弱（大盘不动）", "②调节", 单老, Ms > 0, Ms, 十)
        print(段, "② done", flush=True)
        pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
