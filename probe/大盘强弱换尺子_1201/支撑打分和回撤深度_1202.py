# -*- coding: utf-8 -*-
"""《956》=《814》第 2、3 条：支撑位打分（6 样、满分 10）+ 回撤深度，在真实「等回踩」成交单里分桶（丁 · 2026-12-02）

大白话：拿《953》那批等回踩成交单（补全池子含退市，老规矩止损和出场），每一单在成交价那个位置打分，再按分数、按回撤深度分桶，
  比单笔每笔赚多少、赚钱占比、「先到 +1.5 倍风险还是先到止损」。写法照《813》第二次回复：
  · 打分站在成交前一天（k−1）收盘看，只用那天以前的数；ATR 用 20 日（简单平均真实波幅），误差带 ±0.35 ATR。
  · 因素一 结构（3 / 1.5 / 0）：k−6 以前左右各 5 根确认的摆动低点、摆动高点（前高回踩变支撑也算），往回 180 天；
      低点：此后收盘没跌破它 −0.25 ATR，且是它前 120 天最低 → 3 分；是它前 30 天最低 → 1.5 分。
      高点：是它前 120 天最高 → 3 分；前 30 天最高 → 1.5 分。
      大箱体：突破前 60 / 120 / 180 天里，高低差 ≤6 ATR，上下沿 ±0.35 ATR 内各有 ≥2 个确认摆动点，位置在上沿或下沿带里 → 3 分。
  · 因素二 筹码 / 缺口（1.5 / 2）：过去 180 天，按 k−1 收盘价的 0.5% 分档，每天成交量平摊到当天高低之间，取量最多的前 15% 档，位置落在档里或离档中心 ≤0.35 ATR → 1.5；
      往回 120 天里向上跳空 >0.2 ATR、之后最低一直没回到缺口下沿，位置在缺口带 ±0.35 ATR 里 → 1.5；两样都有 2。
  · 因素三 均线（2 / 1.5）：位置离 200 日线 ±0.4 ATR、且 200 日线不比 10 天前低 0.5% 以上 → 2；50 日线同样 → 1.5；都有 → 2。
  · 因素四 斐波那契（1）：之字转向那一段的 0.382 / 0.5 / 0.618 回撤位在 ±0.35 ATR 里 → 1。
  · 因素五 碰的次数（1 / 0.5 / 0）：往回 120 天，从最近一次收盘跌破带下沿以后算起（前高变支撑以前那段不算），
      「碰」= 最低进带且收盘没破带；一次碰完要收盘离开带 1 ATR 以上且隔 ≥5 天才算下一次；这次是第 1、2 次 → 1，第 3 次 → 0.5，更多 → 0。
  · 因素六 到位 K 线（1）：成交那天缩量（< 前 20 天均量）、收阳、收盘位置 ≥0.65 → 1。⚠ 这一样要看成交那天收盘，挂单成交时还不知道，算偷看；所以另报一份不含因素六的（满分 9）。
  回撤深度：之字转向 Δ = max(10%, 3×ATR20/价)，从低点涨过 Δ 确认低点，从高点回落过 0.5Δ 确认高点。
      取 k−1 那天所在的那一段上涨（还在涨就用目前最高），回撤比 = (高 − min(这段以后的最低, 成交价)) / (高 − 起点低)。
用法：python3 支撑打分和回撤深度_1202.py
"""
import os, sys, importlib, itertools
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out6"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); G = importlib.import_module("出场Gemini_1202"); B = G.B


@njit(cache=True)
def 之字(H, L, C, A20, j, lo0, hi0):
    """每天收盘时「当前那一段上涨」的起点低 lo0[d] 和高 hi0[d]。"""
    n = C.shape[0]; mode = 0; ext = np.nan; leglow = np.nan; lastlow = np.nan
    for d in range(n):
        h = H[d, j]; l = L[d, j]; c = C[d, j]
        if np.isnan(c) or np.isnan(h) or np.isnan(l):
            if d > 0: lo0[d] = lo0[d - 1]; hi0[d] = hi0[d - 1]
            continue
        dl = 0.10
        if not np.isnan(A20[d, j]) and c > 0: dl = max(0.10, 3.0 * A20[d, j] / c)
        if mode == 0:                      # 找低点
            if np.isnan(ext) or l < ext: ext = l
            if h >= ext * (1 + dl): lastlow = ext; mode = 1; ext = h
        else:                              # 找高点
            if h > ext: ext = h
            if l <= ext * (1 - 0.5 * dl): leglow = lastlow; hi_conf = ext; mode = 0; ext = l; lo0[d] = leglow; hi0[d] = hi_conf; continue
        if mode == 1: lo0[d] = lastlow; hi0[d] = ext
        elif d > 0: lo0[d] = lo0[d - 1]; hi0[d] = hi0[d - 1]


@njit(cache=True)
def 打分(O, H, L, C, V, A20, S50, S200, lo0, hi0, j, t, k, P, out):
    n = C.shape[0]; e = k - 1; a = A20[e, j]; band = 0.35 * a
    # 因素一
    f1 = 0.0
    for i in range(max(5, k - 180), e - 5 + 1):
        x = L[i, j]; isl = not np.isnan(x); ish = not np.isnan(H[i, j]); y = H[i, j]
        for u in range(i - 5, i + 6):
            if u == i: continue
            if isl and not (L[u, j] > x or (L[u, j] == x and u > i)): isl = False
            if ish and not (H[u, j] < y or (H[u, j] == y and u > i)): ish = False
        if isl and abs(x - P) <= band:
            ok = True
            for u in range(i, e + 1):
                if C[u, j] < x - 0.25 * a: ok = False; break
            if ok:
                m120 = True; m30 = True
                for u in range(max(0, i - 120), i):
                    if L[u, j] < x:
                        m120 = False
                        if u >= i - 30: m30 = False
                if m120: f1 = max(f1, 3.0)
                elif m30: f1 = max(f1, 1.5)
        if ish and abs(y - P) <= band:
            m120 = True; m30 = True
            for u in range(max(0, i - 120), i):
                if H[u, j] > y:
                    m120 = False
                    if u >= i - 30: m30 = False
            if m120: f1 = max(f1, 3.0)
            elif m30: f1 = max(f1, 1.5)
    for W in (60, 120, 180):                # 大箱体（突破前）
        s = t - W
        if s < 5: continue
        hi = -1e18; lo = 1e18
        for u in range(s, t):
            if H[u, j] > hi: hi = H[u, j]
            if L[u, j] < lo: lo = L[u, j]
        if hi - lo > 6 * a: continue
        nh = 0; nl = 0
        for i in range(s + 5, t - 5):
            x = L[i, j]; y = H[i, j]; isl = True; ish = True
            for u in range(i - 5, i + 6):
                if u == i: continue
                if L[u, j] < x: isl = False
                if H[u, j] > y: ish = False
            if isl and abs(x - lo) <= band: nl += 1
            if ish and abs(y - hi) <= band: nh += 1
        if nh >= 2 and nl >= 2 and (abs(P - hi) <= band or abs(P - lo) <= band): f1 = 3.0
    # 因素二
    hv = False; gp = False; s = max(0, k - 180); hi = -1e18; lo = 1e18
    for u in range(s, e + 1):
        if not np.isnan(H[u, j]) and H[u, j] > hi: hi = H[u, j]
        if not np.isnan(L[u, j]) and L[u, j] < lo: lo = L[u, j]
    w = 0.005 * C[e, j]
    if w > 0 and hi > lo:
        nb = int((hi - lo) / w) + 1; vol = np.zeros(nb)
        for u in range(s, e + 1):
            if np.isnan(V[u, j]) or np.isnan(H[u, j]) or np.isnan(L[u, j]): continue
            b0 = int((L[u, j] - lo) / w); b1 = int((H[u, j] - lo) / w)
            if b1 >= nb: b1 = nb - 1
            if b0 > b1: b0 = b1
            vv = V[u, j] / (b1 - b0 + 1)
            for b in range(b0, b1 + 1): vol[b] += vv
        ntop = max(1, int(np.ceil(0.15 * nb))); thr = np.sort(vol)[nb - ntop]
        for b in range(nb):
            if vol[b] >= thr and vol[b] > 0:
                c0 = lo + (b + 0.5) * w
                if (P >= lo + b * w and P < lo + (b + 1) * w) or abs(P - c0) <= band: hv = True; break
    for i in range(max(1, k - 120), e + 1):
        if L[i, j] > H[i - 1, j] + 0.2 * A20[i, j]:
            ok = True
            for u in range(i + 1, e + 1):
                if L[u, j] <= H[i - 1, j]: ok = False; break
            if ok and P >= H[i - 1, j] - band and P <= L[i, j] + band: gp = True; break
    f2 = 2.0 if (hv and gp) else (1.5 if (hv or gp) else 0.0)
    # 因素三
    f3 = 0.0
    if e >= 10:
        m2 = (not np.isnan(S200[e, j])) and abs(P - S200[e, j]) <= 0.4 * a and S200[e, j] >= S200[e - 10, j] * 0.995
        m5 = (not np.isnan(S50[e, j])) and abs(P - S50[e, j]) <= 0.4 * a and S50[e, j] >= S50[e - 10, j] * 0.995
        f3 = 2.0 if m2 else (1.5 if m5 else 0.0)
    # 因素四
    f4 = 0.0; l0 = lo0[e]; h1 = hi0[e]
    if not np.isnan(l0) and not np.isnan(h1) and h1 > l0:
        for r in (0.382, 0.5, 0.618):
            if abs(h1 - r * (h1 - l0) - P) <= band: f4 = 1.0
    # 因素五
    st = max(0, k - 120)
    for u in range(e, st - 1, -1):
        if C[u, j] < P - band: st = u + 1; break
    cnt = 0; inep = False; t0 = -100
    for u in range(st, e + 1):
        if np.isnan(L[u, j]): continue
        if not inep:
            if L[u, j] <= P + band: inep = True; cnt += 1; t0 = u
        else:
            if C[u, j] > P + band + a and u - t0 >= 5: inep = False
    n_ = cnt + (0 if inep else 1)
    f5 = 1.0 if n_ <= 2 else (0.5 if n_ == 3 else 0.0)
    # 因素六（偷看成交当天收盘）
    f6 = 0.0; mv = 0.0; cn = 0
    for u in range(k - 20, k):
        if not np.isnan(V[u, j]): mv += V[u, j]; cn += 1
    if cn > 0 and H[k, j] > L[k, j]:
        clv = (C[k, j] - L[k, j]) / (H[k, j] - L[k, j])
        if V[k, j] < mv / cn and C[k, j] > O[k, j] and clv >= 0.65: f6 = 1.0
    out[0] = f1; out[1] = f2; out[2] = f3; out[3] = f4; out[4] = f5; out[5] = f6
    # 回撤比
    rr = np.nan
    if not np.isnan(l0) and not np.isnan(h1) and h1 > l0:
        hm = h1; lowafter = P
        rr = (hm - min(lowafter, P)) / (hm - l0)
    out[6] = rr


@njit(cache=True)
def 先到(H, L, j, k, E, S, 天):
    T = E + 1.5 * (E - S)
    for d in range(k + 1, min(H.shape[0], k + 天 + 1)):
        if np.isnan(L[d, j]): continue
        if L[d, j] <= S: return -1
        if H[d, j] >= T: return 1
    return 0


def 桶表(df, col, 切, 名):
    rows = []
    for nm, m in 切:
        x = df[m]
        if len(x) == 0: rows.append(dict(分法=名, 桶=nm, 笔数=0)); continue
        g = x.pct[x.pct > 0].sum(); l = -x.pct[x.pct < 0].sum()
        rows.append(dict(分法=名, 桶=nm, 笔数=len(x), 占比pct=round(len(x) / len(df) * 100, 1), 每笔pct=round(x.pct.mean(), 2), 每笔R=round(x.R.mean(), 3),
                         赚钱占比pct=round((x.pct > 0).mean() * 100, 1), 利润因子=round(g / l, 2) if l > 0 else np.nan,
                         先到1点5R占比pct=round((x.先到 == 1).mean() * 100, 1), 先到止损占比pct=round((x.先到 == -1).mean() * 100, 1),
                         先到1点5R对止损=round((x.先到 == 1).sum() / max(1, (x.先到 == -1).sum()), 2), 拿几天=round(x.D.mean(), 1)))
    return rows


if __name__ == "__main__":
    全 = []; 单 = []
    for 段 in ("一", "二"):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "idx")}
        V = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float); O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]
        pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]]); TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
        A20 = pd.DataFrame(TR).rolling(20, min_periods=20).mean().to_numpy(); Cs = pd.DataFrame(C)
        S50 = Cs.rolling(50, min_periods=50).mean().to_numpy(); S200 = Cs.rolling(200, min_periods=200).mean().to_numpy(); del Cs
        ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Q, 再, ED, EF, EP, RPS, A0, JJ, _ = G.造单(数, ev, "老规矩", "老", 0)
        R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(len(Q), bool))
        Z = {};
        for j in np.unique(JJ):
            lo0 = np.full(C.shape[0], np.nan); hi0 = np.full(C.shape[0], np.nan); 之字(H, L, C, A20, int(j), lo0, hi0); Z[int(j)] = (lo0, hi0)
        out = np.zeros(7); rec = []
        for i in range(len(Q)):
            j = int(JJ[i]); k = int(ED[i, 0]); t = int(ev.t[Q[i]]); E = EP[i, 0]; S = E - RPS[i]
            if k - 1 < 200 or np.isnan(A20[k - 1, j]): rec.append([np.nan] * 8); continue
            lo0, hi0 = Z[j]
            # 回撤比用「k−1 那段」+ 成交价：高 = 那段最高（含到 k−1），低 = min(那段以后到 k−1 的最低, 成交价)
            打分(O, H, L, C, V, A20, S50, S200, lo0, hi0, j, t, k, E, out)
            l0 = lo0[k - 1]; h1 = hi0[k - 1]; rr = np.nan
            if np.isfinite(l0) and np.isfinite(h1) and h1 > l0:
                # 这段最高以后到 k−1 的最低
                pk = k - 1
                while pk > 0 and H[pk, j] != h1 and pk > k - 400: pk -= 1
                lowaft = np.nanmin(L[pk:k, j]) if pk < k else E
                rr = (h1 - min(lowaft, E)) / (h1 - l0)
            rec.append(list(out[:6]) + [rr, 先到(H, L, j, k, E, S, 120)])
        rec = np.array(rec, float)
        df = pd.DataFrame(rec, columns=["结构", "筹码缺口", "均线", "斐波那契", "碰的次数", "到位K线", "回撤比", "先到"])
        df["R"] = R; df["pct"] = P; df["D"] = D; df["段"] = 段名; df["票"] = ev.票.to_numpy()[Q]; df["成交日"] = 数["idx"][ED[:, 0]]
        df = df[np.isfinite(df.结构)].reset_index(drop=True)
        df["总分"] = df[["结构", "筹码缺口", "均线", "斐波那契", "碰的次数", "到位K线"]].sum(axis=1); df["不含到位K线"] = df.总分 - df.到位K线
        单.append(df)
        t_ = []
        for col in ("总分", "不含到位K线"):
            s_ = df[col]
            t_ += 桶表(df, col, [("<4.5", s_ < 4.5), ("4.5~6.5", (s_ >= 4.5) & (s_ < 6.5)), (">=6.5", s_ >= 6.5)], f"{col}·三桶")
            for th in (5.5, 6.5, 7.5): t_ += 桶表(df, col, [(f"<{th}", s_ < th), (f">={th}", s_ >= th)], f"{col}·门槛{th}")
        for f in ("结构", "筹码缺口", "均线", "斐波那契", "碰的次数", "到位K线"):
            t_ += 桶表(df, f, [("没有", df[f] == 0), ("有", df[f] > 0)], f"单样·{f}")
        fs = ["结构", "筹码缺口", "均线", "斐波那契", "碰的次数", "到位K线"]
        for a_, b_ in itertools.combinations(fs, 2):
            m = (df[a_] > 0) & (df[b_] > 0); t_ += 桶表(df, "", [("两样都有", m), ("其余", ~m)], f"两样叠·{a_}+{b_}")
        nf = (df[fs] > 0).sum(axis=1)
        t_ += 桶表(df, "", [(f"有{i}样", nf == i) for i in range(0, 7)], "有几样")
        for lo_, hi_ in ((0.30, 0.50), (0.382, 0.618), (0.45, 0.70)):
            r_ = df.回撤比
            t_ += 桶表(df, "", [(f"<={lo_}", r_ <= lo_), (f"{lo_}~{hi_}", (r_ > lo_) & (r_ <= hi_)), (f">{hi_}", r_ > hi_), ("算不出", r_.isna())], f"回撤深度·{lo_}/{hi_}")
        for x in t_: x["段"] = 段名
        全 += t_
        print(段, len(df), flush=True)
    T = pd.DataFrame(全); T = T[["段"] + [c for c in T.columns if c != "段"]]
    T.to_csv(os.path.join(OUT, "分桶.csv"), index=False, encoding="utf-8-sig")
    pd.concat(单).to_csv(os.path.join(OUT, "每一单的分.csv"), index=False, encoding="utf-8-sig"); print("DONE")
