# -*- coding: utf-8 -*-
"""《1012》第二版（跑批-5 · 2026-12-08）：价格先回到默认做法的回踩区（挂单价 + z 倍日线 ATR 以下），到了以后在 1 小时线上等小挂件再进；
对照 = 默认做法原样（《682》的对照 B）。到区以后最多等 21 根小时线（3 个交易日，Gemini「超过 20 根没启动就算动能没了」）。

用法：python3 跑第二版_1208.py [随机次数=200]      先跑 取数_1208.py 一 / 二（要带成交量的新缓存）
输出：out2/汇总.csv、out2/逐笔.parquet
"""
import os, sys, time, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
sys.path.insert(0, HERE)
P1 = importlib.import_module("跑一和三_1208"); X = importlib.import_module("核心_1208"); Y = importlib.import_module("核心二_1208")
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out2"); os.makedirs(OUT, exist_ok=True)
NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 200
等根 = 21


@njit(cache=True)
def 随机二(O, H, L, C, hD, en, s, a, b1, rp, seed):
    np.random.seed(seed); n = s.shape[0]
    r = np.full(n, np.nan); ed = np.full(n, -1, np.int64); ep = np.zeros(n); sp = np.zeros(n); hd = np.full(n, -1, np.int64); hp = np.zeros(n); fd = np.full(n, -1, np.int64); fp = np.zeros(n)
    for i in range(n):
        if b1[i] - a[i] < 2: continue
        b = a[i] + np.random.randint(0, b1[i] - a[i] - 1)
        E = C[b]; S = E * (1 - rp[i])
        rr, x1, x2, x3, x4, _, _ = X.出场(O, H, L, C, hD, b + 1, en[s[i]], E, S, b + 1, hD[b] + 120)
        r[i] = rr; ed[i] = hD[b]; ep[i] = E; sp[i] = S; hd[i] = x1; hp[i] = x2; fd[i] = x3; fp[i] = x4
    return r, ed, ep, sp, hd, hp, fd, fp


def 跑段(段, rows, 逐笔):
    P = P1.准备(段); t00 = time.time(); 段名 = "2005-2014" if 段 == "一" else "2015-2021"
    O, H, L, C, V = (P[k].astype(np.float64) for k in ("hO", "hH", "hL", "hC", "hV")); hD = P["hD"]; hT = P["hT"]; sid = P["sid"]
    ns = len(P["syms"]); st = np.searchsorted(sid, np.arange(ns)); en = np.searchsorted(sid, np.arange(ns), side="right")
    pl3, ph3 = X.摆动点(L, H, st, en); pl2, ph2 = Y.摆动点k(L, H, st, en, 2); A = X.小ATR(O, H, L, C, st, en)
    EMA = Y.均线(C, st, en, 50); V10 = Y.均量(V, st, en, 10); V20 = Y.均量(V, st, en, 20)
    s = P["sg_s"].astype(np.int64); t = P["sg_t"].astype(np.int64); adv = P["sg_adv"]; nS = len(s); dATR, dH, dC = P["dATR"], P["dH"], P["dC"]
    # 默认做法的挂单价，折到小时线的价上
    Craw = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True)["C"]; j = P["sg_j"]
    有合 = np.isfinite(P["sg_合占比"]) & (P["sg_合占比"] >= 1 / 3) & np.isfinite(P["sg_合深度"])
    挂raw = np.where(有合, P["sg_线"] - P["sg_合深度"] * P["sg_A"], Craw[t, j])
    挂 = 挂raw * dC[t, s] / Craw[t, j]; 日A = dATR[t, s].astype(float)
    print(段名, "信号", nS, round(time.time() - t00), "秒", flush=True)

    def 批(进场):
        n = nS; out = [np.full(n, np.nan), np.full(n, -1, np.int64), np.zeros(n), np.zeros(n), np.full(n, -1, np.int64), np.zeros(n), np.full(n, -1, np.int64), np.zeros(n), np.zeros(n, bool), np.zeros(n, bool)]
        for i, (e, E, S, 起) in enumerate(进场):
            if e < 0 or not (E > S): continue
            rr, x1, x2, x3, x4, f, g = X.出场(O, H, L, C, hD, 起, en[s[i]], E, S, 起, hD[e] + 120)
            if not np.isfinite(rr): continue
            for k, v in enumerate((rr, hD[e], E, S, x1, x2, x3, x4, f, g)): out[k][i] = v
        return out

    # ---- 对照：默认做法原样（丁的成交日、成交价；止损 = 成交那天最低 - 0.5 倍日线 ATR，第二天起生效；出场在小时线上走）----
    进场B = []
    for i in range(nS):
        d = P["B_天"][i]
        if d < 0 or not np.isfinite(P["B_价"][i]): 进场B.append((-1, 0, 0, 0)); continue
        b = st[s[i]]
        while b < en[s[i]] and hD[b] < d: b += 1
        if b >= en[s[i]] or hD[b] != d: 进场B.append((-1, 0, 0, 0)); continue
        e1 = b
        while e1 < en[s[i]] and hD[e1] == d: e1 += 1
        进场B.append((b, P["B_价"][i], P["dL"][d, s[i]] - 0.5 * dATR[d, s[i]], e1))
    resB = 批(进场B); 进B = np.isfinite(resB[0]); wyB = P1.冤枉(dH, s, resB[6], resB[2], resB[8], resB[9])
    a0B = dATR[np.maximum(resB[1] - 1, 0), s].astype(float)

    def 记(名, 档, z, 到, res, 进了, a, b1, 盘中):
        r, ed, ep, sp, hd, hp, fd, fp, sw, hf = res; wy = P1.冤枉(dH, s, fd, ep, sw, hf)
        nz = int((到 >= 0).sum())
        row = dict(段=段名, 样=名, 档=档, 回踩区z=z, 信号=nS, 到了回踩区=nz, 进成=int(进了.sum()), 到区没等到pct=round(float((1 - 进了.sum() / max(nz, 1)) * 100), 1))
        row.update(P1.量笔(r[进了], ep[进了], sp[进了], wy[进了]))
        a0 = (ep - sp) / 0.8 if 名 != "对照·默认做法原样" else a0B
        row.update(P1.账户(P, np.where(进了, ed, -1), ep, sp, hd, hp, fd, fp, a0, s, adv))
        both = 进了 & 进B
        x_ = P1.量笔(resB[0][both], resB[2][both], resB[3][both], wyB[both]); y_ = P1.量笔(r[both], ep[both], sp[both], wy[both])
        row["和默认都进了的笔数"] = int(both.sum())
        for k in ("风险占进场价中位pct", "胜率pct", "盈亏比", "每笔平均赚pct", "冤枉单占止损pct"):
            row["同批_挂件_" + k] = y_.get(k, np.nan); row["同批_默认_" + k] = x_.get(k, np.nan)
        mm = (到 >= 0) & ~进了 & 进B; z_ = P1.量笔(resB[0][mm], resB[2][mm], resB[3][mm], wyB[mm])
        row["到区没等到的_默认笔数"] = z_.get("笔数", 0); row["到区没等到的_默认每笔赚pct"] = z_.get("每笔平均赚pct", np.nan); row["到区没等到的_默认胜率pct"] = z_.get("胜率pct", np.nan)
        if 名 != "对照·默认做法原样" and 进了.sum() >= 5:
            rpg = ((ep - sp) / np.where(ep > 0, ep, 1))[进了]; nin = int(进了.sum()); pool = np.flatnonzero(到 >= 0); g_ = np.random.default_rng(1012); xs = []; ys = []
            for k in range(NREP):
                ii = np.sort(g_.choice(pool, nin, replace=False)); rp_ = g_.choice(rpg, nin)
                rr, e1, e2, e3, e4, e5, e6, e7 = 随机二(O, H, L, C, hD, en, s[ii], a[ii], b1[ii], rp_, 2000 + k)
                xs.append(np.nanmean(rr)); ys.append(P1.账户(P, e1, e2, e3, e4, e5, e6, e7, (e2 - e3) / 0.8, s[ii], adv[ii])["年化pct"])
            xs = np.array(xs); ys = np.array(ys)
            row["随机年化中位"] = round(float(np.median(ys)), 2); row["年化排在随机第几分位"] = round(float((ys < row["年化pct"]).mean() * 100), 1)
            row["随机每笔R中位"] = round(float(np.nanmedian(xs)), 3); row["每笔R排在随机第几分位"] = round(float((xs < row.get("每笔平均R", np.nan)).mean() * 100), 1)
        rows.append(row)
        逐笔.append(pd.DataFrame(dict(段=段名, 样=名, 档=档, z=z, 票=P["syms"][s], 信号日=P["idx"][t], 到区=到 >= 0, 进成=进了, 进场日=np.where(ed >= 0, P["idx"][np.maximum(ed, 0)], np.datetime64("NaT")),
                                    进场价=ep, 止损=sp, R倍数=r, 止损走=sw, 平过半=hf, 冤枉=wy, 默认也进了=进B, 默认R倍数=resB[0])))
        print(段名, 名, 档, z, {k: row.get(k) for k in ("到了回踩区", "进成", "风险占进场价中位pct", "同批_默认_风险占进场价中位pct", "每笔平均赚pct", "同批_默认_每笔平均赚pct", "年化pct", "最深亏损pct", "年化排在随机第几分位")}, round(time.time() - t00), flush=True)

    零 = np.full(nS, -1, np.int64)
    记("对照·默认做法原样", "", np.nan, 零, resB, 进B, 零, 零, False)
    for z in (0.25, 0.5, 1.0):
        到 = np.array([Y.到区(L, hD, st[s[i]], en[s[i]], t[i], 挂[i] + z * 日A[i]) if np.isfinite(挂[i] + z * 日A[i]) else -1 for i in range(nS)], np.int64)
        b1 = np.where(到 >= 0, np.minimum(到 + 等根, en[s]), -1)
        def 跑(名, 档, 找, 盘中=False):
            进场 = []
            for i in range(nS):
                if 到[i] < 0: 进场.append((-1, 0, 0, 0)); continue
                e, E, S = 找(i)
                进场.append((e, E, S, e if 盘中 else e + 1))
            res = 批(进场); 记(名, 档, z, 到, res, np.isfinite(res[0]), 到, b1, 盘中)
        跑("1·假跌破收回二次确认", "收回限6根", lambda i: X.挂件一(O, H, L, C, A, pl3, st[s[i]], 到[i], b1[i], 6)[:3])
        for k in (1, 2):
            buf = np.zeros(4)
            def f3(i, k=k):
                e, E, S = X.挂件三(O, H, L, C, pl3, ph3, st[s[i]], 到[i], b1[i], k, buf, b1[i]); return e, E, S
            def f3b(i, k=k):
                e, E, S = X.挂件三(O, H, L, C, pl3, ph3, st[s[i]], 到[i], b1[i], k, buf, b1[i])
                return (e, E, L[e - 3] - 0.25 * A[e]) if e >= 0 else (e, E, S)
            跑("3·盘涨数次数", f"第{k}次回踩·止损在起涨点", f3)
            跑("3·盘涨数次数", f"第{k}次回踩·止损在本次回踩低点", f3b)
        跑("6·窄幅孕线突破", "只看形状", lambda i: Y.孕线(O, H, L, C, V, A, V10, hT, 到[i], b1[i], False, False), 盘中=True)
        跑("6·窄幅孕线突破", "Gemini原样（缩量、避开午间）", lambda i: Y.孕线(O, H, L, C, V, A, V10, hT, 到[i], b1[i], True, True), 盘中=True)
        跑("7·小双底破中间高点", "只看形状", lambda i: Y.双底(O, H, L, C, V, A, V20, pl2, ph2, 到[i], b1[i], False))
        跑("7·小双底破中间高点", "Gemini原样（第二底缩量、突破放量）", lambda i: Y.双底(O, H, L, C, V, A, V20, pl2, ph2, 到[i], b1[i], True))
        跑("8·小时50均线首次回踩", "只看形状", lambda i: Y.均线回踩(O, H, L, C, V, A, EMA, V20, 到[i], b1[i], False))
        跑("8·小时50均线首次回踩", "Gemini原样（吞没、回踩缩量）", lambda i: Y.均线回踩(O, H, L, C, V, A, EMA, V20, 到[i], b1[i], True))


if __name__ == "__main__":
    rows, 逐笔 = [], []
    for 段 in ("二", "一"):
        跑段(段, rows, 逐笔)
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "汇总.csv"), index=False, encoding="utf-8-sig")
        pd.concat(逐笔).to_parquet(os.path.join(OUT, "逐笔.parquet"))
    print("DONE")
