# -*- coding: utf-8 -*-
"""《1012》第 1 样（假跌破收回二次确认）、第 3 样（盘涨数次数）：同一批日线信号，小挂件进 vs 直接进（跑批-5 · 2026-12-08）

用法：python3 跑一和三_1208.py [随机次数=200]      先跑 取数_1208.py 一 / 二
输出：out/汇总.csv（每段 × 周期 × 样 × 档一行）、out/逐笔_*.parquet、out/第四推.csv、out/随机.csv
对照：A = 信号第二天开盘直接进（止损 = 那天最低 - 0.5 倍日线 ATR，第二天起生效）；B = 默认做法（等回踩挂单，丁的《961》成交日和价）。
"""
import os, sys, time, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
sys.path.insert(0, DING); sys.path.insert(0, os.path.join(ROOT, "probe/仓位环境乙_1206")); sys.path.insert(0, HERE)
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
X = importlib.import_module("核心_1208"); K6 = importlib.import_module("核心_1206"); A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202")
NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 200


@njit(cache=True)
def 拼四小时(O, H, L, C, hD, hT, sid):
    n = O.shape[0]; o = np.empty(n, np.float32); h = np.empty(n, np.float32); l = np.empty(n, np.float32); c = np.empty(n, np.float32)
    d = np.empty(n, np.int32); s = np.empty(n, np.int32); m = -1; pseg = -1
    for i in range(n):
        seg = 0 if hT[i] < 1330 else 1
        if m < 0 or sid[i] != s[m] or hD[i] != d[m] or seg != pseg:
            m += 1; o[m] = O[i]; h[m] = H[i]; l[m] = L[i]; c[m] = C[i]; d[m] = hD[i]; s[m] = sid[i]; pseg = seg
        else:
            h[m] = max(h[m], H[i]); l[m] = min(l[m], L[i]); c[m] = C[i]
    return o[:m + 1], h[:m + 1], l[:m + 1], c[:m + 1], d[:m + 1], s[:m + 1]


@njit(cache=True)
def 冤枉(dH, s, 终天, E, 止损走, 半):
    """被止损（没平过半的真亏单）以后 20 个交易日内，日线最高回到进场价上方。"""
    n = s.shape[0]; out = np.zeros(n, np.int8); nd = dH.shape[0]
    for i in range(n):
        if not 止损走[i] or 半[i] or 终天[i] < 0: out[i] = -1; continue
        for d in range(终天[i] + 1, min(终天[i] + 21, nd)):
            if dH[d, s[i]] > E[i]: out[i] = 1; break
    return out


@njit(cache=True)
def 随机一遍(O, H, L, C, hD, st, en, s, t, N, rp, seed):
    np.random.seed(seed); n = s.shape[0]
    r = np.full(n, np.nan); ed = np.full(n, -1, np.int64); ep = np.zeros(n); sp = np.zeros(n); hd = np.full(n, -1, np.int64); hp = np.zeros(n); fd = np.full(n, -1, np.int64); fp = np.zeros(n)
    for i in range(n):
        b0, b1 = X.窗口(hD, st[s[i]], en[s[i]], t[i], N)
        if b1 - b0 < 2: continue
        b = b0 + np.random.randint(0, b1 - b0 - 1)
        E = C[b]; S = E * (1 - rp[i])
        rr, a, bpx, c, cpx, _, _ = X.出场(O, H, L, C, hD, b + 1, en[s[i]], E, S, b + 1, hD[b] + 120)
        r[i] = rr; ed[i] = hD[b]; ep[i] = E; sp[i] = S; hd[i] = a; hp[i] = bpx; fd[i] = c; fp[i] = cpx
    return r, ed, ep, sp, hd, hp, fd, fp


def 账户(P, ed, ep, sp, hd, hp, fd, fp, a0, s, adv):
    n = len(ed); ok = (ed >= 0) & (fd >= 0) & np.isfinite(ep) & (ep > sp)
    ED = np.full((n, 4), -1, np.int64); EF = np.zeros((n, 4)); EP = np.zeros((n, 4))
    ED[:, 0] = ed; EP[:, 0] = ep
    h = hd >= 0; ED[h, 1] = hd[h]; EF[h, 1] = -0.5; EP[h, 1] = hp[h]
    ED[:, 2] = fd; EF[:, 2] = -9.0; EP[:, 2] = fp
    nE = n; nd = P["dC"].shape[0]
    r = K6.账户(P["dC64"], ED, EF, EP, ep - sp, a0, s.astype(np.int64), -adv, ok, np.ones(nE), np.ones(nd, bool), np.ones(nE),
              np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0), np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0),
              0, 1.0, 0.1, 0, 0.0, np.full(nE, -1, np.int64), 0, 1e9, 0.20, P["d0"], P["d1"], 0.0005)
    m = A1.量(r[0], P["idx"], None, P["d0"], P["d1"])
    p = (r[6] - r[5])[r[4]]; g = p[p > 0].sum(); l_ = -p[p < 0].sum()
    return dict(年化pct=m["年化pct"], 最深亏损pct=m["最深回撤pct"], 账户利润因子=round(g / l_, 2) if l_ > 0 else np.nan, 账户做了几笔=int(r[4].sum()))


def 量笔(r, E, S, wy):
    m = np.isfinite(r); r = r[m]; E = E[m]; S = S[m]; wy = wy[m]
    if len(r) == 0: return dict(笔数=0)
    w = r[r > 0]; lo = r[r <= 0]; st_ = wy >= 0
    return dict(笔数=len(r), 风险占进场价中位pct=round(float(np.median((E - S) / E * 100)), 2), 胜率pct=round(float((r > 0).mean() * 100), 1),
                盈亏比=round(float(w.mean() / -lo.mean()), 2) if len(w) and len(lo) and lo.mean() < 0 else np.nan,
                每笔平均R=round(float(r.mean()), 3), 每笔平均赚pct=round(float((r * (E - S) / E * 100).mean()), 2),
                止损单=int(st_.sum()), 冤枉单占止损pct=round(float((wy[st_] == 1).mean() * 100), 1) if st_.sum() else np.nan,
                不到50笔="⚠" if len(r) < 50 else "")


def 准备(段):
    z = np.load(os.path.join(CACHE, f"小挂件_{段}.npz"), allow_pickle=True); P = {k: z[k] for k in z.files}
    P["idx"] = P["idx"].astype("datetime64[D]"); a = "2005-01-03" if 段 == "一" else "2015-01-02"
    P["d0"] = int(np.searchsorted(P["idx"], np.datetime64(a))); P["d1"] = len(P["idx"]) - 1
    P["dC64"] = P["dC"].astype(np.float64)
    # 对照 B：丁的默认做法成交日 / 价（研究库日线价），按当天拼出来的收盘比折到小时线的价上
    zd = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); 数 = {k: zd[k] for k in zd.files}
    ev = pd.read_parquet(os.path.join(DING, f"突破_{段}.parquet")).reset_index(drop=True)
    Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0)
    fillday = np.full(len(ev), -1); fillpx = np.full(len(ev), np.nan); fillday[Q] = ED[:, 0]; fillpx[Q] = EP[:, 0]
    q = P["sg_q"]; j = ev.j.to_numpy()[q]; fd = fillday[q]; ok = fd >= 0
    比 = np.full(len(q), np.nan); 比[ok] = P["dC"][fd[ok], P["sg_s"][ok]] / 数["C"][fd[ok], j[ok]]
    P["B_天"] = fd; P["B_价"] = fillpx[q] * 比; del 数, zd
    return P


def 跑段周期(段, 周期, rows, 随, 逐笔, 推表):
    P = 准备(段); t00 = time.time(); 段名 = "2005-2014" if 段 == "一" else "2015-2021"
    O, H, L, C, hD, sid = P["hO"], P["hH"], P["hL"], P["hC"], P["hD"], P["sid"]
    if 周期 == "4小时":
        O, H, L, C, hD, sid = 拼四小时(O, H, L, C, hD, P["hT"], sid)
    ns = len(P["syms"]); st = np.searchsorted(sid, np.arange(ns)); en = np.searchsorted(sid, np.arange(ns), side="right")
    O = O.astype(np.float64); H = H.astype(np.float64); L = L.astype(np.float64); C = C.astype(np.float64)
    pl, ph = X.摆动点(L, H, st, en); A = X.小ATR(O, H, L, C, st, en)
    s = P["sg_s"].astype(np.int64); t = P["sg_t"].astype(np.int64); adv = P["sg_adv"]; nS = len(s)
    dL, dATR, dH = P["dL"], P["dATR"], P["dH"]
    print(段名, 周期, "K 线", len(C), "信号", nS, round(time.time() - t00), "秒", flush=True)

    def 记(名, 档, N, res, a0, 进了, 随机=True):
        r, ed, ep, sp, hd, hp, fd, fp, 止损走, 平半 = res
        wy = 冤枉(dH, s, fd, ep, 止损走, 平半)
        row = dict(段=段名, 周期=周期, 样=名, 档=档, N天=N, 信号=nS, 进成=int(进了.sum()), 等不到pct=round(float((~进了).mean() * 100), 1))
        row.update(量笔(r[进了], ep[进了], sp[进了], wy[进了]))
        row.update(账户(P, np.where(进了, ed, -1), ep, sp, hd, hp, fd, fp, a0, s, adv))
        # 同一批信号直接进（对照 A）的成绩：进成的那些、等不到的那些
        rA, epA, spA, wyA = 基A["r"], 基A["ep"], 基A["sp"], 基A["wy"]
        a = 量笔(rA[进了], epA[进了], spA[进了], wyA[进了]); b = 量笔(rA[~进了], epA[~进了], spA[~进了], wyA[~进了])
        for k in ("风险占进场价中位pct", "胜率pct", "盈亏比", "每笔平均R", "每笔平均赚pct", "冤枉单占止损pct"): row["同批直接进_" + k] = a.get(k, np.nan)
        for k in ("笔数", "胜率pct", "每笔平均R", "每笔平均赚pct"): row["等不到的直接进_" + k] = b.get(k, np.nan)
        if 随机 and 进了.sum() >= 5:
            # 随机：从同一批全部日线信号里随便挑同样多个（不只挑小挂件进成了的那些，免得借了「后来真涨了」的光），
            # 在同一个 N 天窗口里随便挑一根 K 线收盘进，止损按小挂件那批单子的风险百分比随便抽一个
            rpg = ((ep - sp) / np.where(ep > 0, ep, 1))[进了]; nin = int(进了.sum()); g_ = np.random.default_rng(1012); xs = []; ys = []
            for k in range(NREP):
                ii = np.sort(g_.choice(nS, nin, replace=False)); rp_ = g_.choice(rpg, nin)
                rr, e1, e2, e3, e4, e5, e6, e7 = 随机一遍(O, H, L, C, hD, st, en, s[ii], t[ii], N, rp_, 1000 + k)
                xs.append(np.nanmean(rr))
                a0r = (e2 - e3) / 0.8
                ys.append(账户(P, e1, e2, e3, e4, e5, e6, e7, a0r, s[ii], adv[ii])["年化pct"])
            xs = np.array(xs); ys = np.array(ys)
            row["随机每笔R中位"] = round(float(np.median(xs)), 3); row["每笔R排在随机第几分位"] = round(float((xs < row.get("每笔平均R", np.nan)).mean() * 100), 1)
            row["随机年化中位"] = round(float(np.median(ys)), 2); row["年化排在随机第几分位"] = round(float((ys < row["年化pct"]).mean() * 100), 1)
        rows.append(row)
        逐笔.append(pd.DataFrame(dict(段=段名, 周期=周期, 样=名, 档=档, N天=N, 票=P["syms"][s], 信号日=P["idx"][t], 进成=进了, 进场日=np.where(ed >= 0, ed, 0), 进场价=ep, 止损=sp,
                                    R倍数=r, 平半日=hd, 终日=fd, 终价=fp, 止损走=止损走, 冤枉=wy)))
        print(段名, 周期, 名, 档, N, {k: row.get(k) for k in ("进成", "风险占进场价中位pct", "每笔平均R", "胜率pct", "冤枉单占止损pct", "年化pct", "最深亏损pct", "每笔R排在随机第几分位")}, round(time.time() - t00), flush=True)

    def 批(进场):
        """进场 = 每个信号 (进场那根 e 或 -1, 进场价, 止损, 止损从哪根起, 出场从哪根起)。"""
        n = nS; r = np.full(n, np.nan); ed = np.full(n, -1, np.int64); ep = np.zeros(n); sp = np.zeros(n); hd = np.full(n, -1, np.int64); hp = np.zeros(n)
        fd = np.full(n, -1, np.int64); fp = np.zeros(n); sw = np.zeros(n, bool); hf = np.zeros(n, bool)
        for i, (e, E, S, 止起, 出起) in enumerate(进场):
            if e < 0 or not (E > S): continue
            rr, a, b, c, d, f, g = X.出场(O, H, L, C, hD, 出起, en[s[i]], E, S, 止起, hD[e] + 120)
            if not np.isfinite(rr): continue
            r[i] = rr; ed[i] = hD[e]; ep[i] = E; sp[i] = S; hd[i] = a; hp[i] = b; fd[i] = c; fp[i] = d; sw[i] = f; hf[i] = g
        return r, ed, ep, sp, hd, hp, fd, fp, sw, hf

    for N in (5, 10, 20):
        # ---- 对照 A：第二天开盘直接进 ----
        进场 = []
        for i in range(nS):
            b0, b1 = X.窗口(hD, st[s[i]], en[s[i]], t[i], N)
            if b0 >= en[s[i]] or hD[b0] != t[i] + 1 and hD[b0] > t[i] + 3: 进场.append((-1, 0, 0, 0, 0)); continue
            d = hD[b0]; S = dL[d, s[i]] - 0.5 * dATR[d, s[i]]; e1 = b0
            while e1 < en[s[i]] and hD[e1] == d: e1 += 1
            进场.append((b0, O[b0], S, e1, b0))
        resA = 批(进场); r, ed, ep, sp, hd, hp, fd, fp, 止损走, 平半 = resA
        进了 = np.isfinite(r)
        基A = dict(r=r, ep=ep, sp=sp, wy=冤枉(dH, s, fd, ep, 止损走, 平半))
        a0A = dATR[np.maximum(ed - 1, 0), s].astype(float)
        if N == 5:
            记("对照A·第二天开盘直接进", "", N, resA, a0A, 进了, 随机=False)
            # ---- 对照 B：默认做法（等回踩挂单）----
            进场B = []
            for i in range(nS):
                d = P["B_天"][i]
                if d < 0 or not np.isfinite(P["B_价"][i]): 进场B.append((-1, 0, 0, 0, 0)); continue
                b = st[s[i]]
                while b < en[s[i]] and hD[b] < d: b += 1
                if b >= en[s[i]] or hD[b] != d: 进场B.append((-1, 0, 0, 0, 0)); continue
                e1 = b
                while e1 < en[s[i]] and hD[e1] == d: e1 += 1
                进场B.append((b, P["B_价"][i], dL[d, s[i]] - 0.5 * dATR[d, s[i]], e1, e1))
            rB = 批(进场B); 进B = np.isfinite(rB[0])
            记("对照B·默认做法等回踩", "", N, rB, dATR[np.maximum(rB[1] - 1, 0), s].astype(float), 进B, 随机=False)
        # ---- 第 1 样：假跌破收回、二次确认 ----
        for M in (3, 6, 12):
            进场 = []
            for i in range(nS):
                b0, b1 = X.窗口(hD, st[s[i]], en[s[i]], t[i], N)
                e, E, S, _ = X.挂件一(O, H, L, C, A, pl, st[s[i]], b0, b1, M)
                进场.append((e, E, S, e + 1, e + 1))
            res = 批(进场); 进了 = np.isfinite(res[0])
            记("1·假跌破收回二次确认", f"收回限{M}根", N, res, (res[2] - res[3]) / 0.8, 进了)
        # ---- 第 3 样：盘涨数次数 ----
        for k in (1, 2, 3):
            进场 = []; push = np.zeros(4)
            for i in range(nS):
                b0, b1 = X.窗口(hD, st[s[i]], en[s[i]], t[i], N)
                _, b60 = X.窗口(hD, st[s[i]], en[s[i]], t[i], 60)
                e, E, S = X.挂件三(O, H, L, C, pl, ph, st[s[i]], b0, b1, k, push, b60)
                进场.append((e, E, S, e + 1, e + 1))
                if k == 1 and N == 5: 推表.append(dict(段=段名, 周期=周期, 票=P["syms"][s[i]], 信号日=str(P["idx"][t[i]]), 推1=push[0], 推2=push[1], 推3=push[2], 推4=push[3]))
            res = 批(进场); 进了 = np.isfinite(res[0])
            记("3·盘涨数次数", f"第{k}次回踩后进", N, res, (res[2] - res[3]) / 0.8, 进了)


if __name__ == "__main__":
    rows, 随, 逐笔, 推表 = [], [], [], []
    for 段 in ("二", "一"):
        for 周期 in ("1小时", "4小时"):
            跑段周期(段, 周期, rows, 随, 逐笔, 推表)
            pd.DataFrame(rows).to_csv(os.path.join(OUT, "汇总.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(推表).to_csv(os.path.join(OUT, "第四推.csv"), index=False, encoding="utf-8-sig")
            pd.concat(逐笔).to_parquet(os.path.join(OUT, "逐笔.parquet"))
    print("DONE")
