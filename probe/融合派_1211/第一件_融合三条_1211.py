# -*- coding: utf-8 -*-
"""《1031》第 1 件：融合 3 条按正常仓位重跑（跑批-5 · 2026-12-11）。照《788》第三节「行业做法」一栏，把缺的零件装上。

数：丁的两段面板 probe/大盘强弱换尺子_1201/数_{一,二}.npz（含退市股、池子 M、2021-12-31 截止）+ 量_*.npz（成交量）。
随机挑票：同《786》——同样的进场日、同样拿到哪天、同样占净值多少，只把买哪只换成那天池子里随机一只；300 次，报我们排第几分位。
用法：python3 第一件_融合三条_1211.py [随机次数=300]；输出 out/第一件.csv
"""
import os, sys, time, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
sys.path.insert(0, HERE); import 引擎_1211 as Y
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
FEE = 0.0005


def 读(段):
    z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); P = {k: z[k] for k in z.files}
    P["idx"] = P["idx"].astype("datetime64[D]"); assert P["idx"][-1] <= np.datetime64("2021-12-31")
    P["V"] = np.load(os.path.join(DING, f"量_{段}.npz"))["V"].astype(float)
    a = "2005-01-03" if 段 == "一" else "2015-01-02"; P["d0"] = int(np.searchsorted(P["idx"], np.datetime64(a))); P["d1"] = len(P["idx"]) - 1
    C = pd.DataFrame(P["C"]); 池 = P["M"].astype(bool)
    P["池"] = 池
    P["ma5"] = C.rolling(5).mean().to_numpy(); P["ma100"] = C.rolling(100).mean().to_numpy(); P["ma200"] = C.rolling(200, min_periods=200).mean().to_numpy()
    dlt = C.diff(); up = dlt.clip(lower=0).ewm(alpha=0.5, adjust=False).mean(); dn = (-dlt.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    P["rsi2"] = (100 - 100 / (1 + up / dn)).to_numpy()
    r = (C.shift(5) / C.shift(131) - 1).where(池)            # 半年涨幅（剔掉最近一周），只在池子里排
    P["强"] = r.rank(axis=1, pct=True).to_numpy()
    s = pd.Series(P["spyC"].astype(float)); P["s50"] = s.rolling(50).mean().to_numpy(); P["s200"] = s.rolling(200).mean().to_numpy()
    P["s200升"] = P["s200"] > np.r_[np.full(20, np.nan), P["s200"][:-20]]
    rel = (C / C.shift(63) - 1).to_numpy() - (s / s.shift(63) - 1).to_numpy()[:, None]; P["rel"] = rel
    P["v20"] = pd.DataFrame(P["V"]).rolling(20).mean().shift(1).to_numpy()
    P["hh20"] = C.rolling(20).max().shift(1).to_numpy()
    return P


def 量(P, eq, 用钱, Tpnl):
    d0, d1 = P["d0"], P["d1"]; e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(P["idx"][d0:d1 + 1]))
    yrs = (e.index[-1] - e.index[0]).days / 365.25; ann = (e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1; dd = (e / e.cummax() - 1).min()
    yr = e.resample("YE").last(); yr = pd.concat([pd.Series([e.iloc[0]]), yr]).pct_change().dropna()
    g = Tpnl[Tpnl > 0].sum(); l = -Tpnl[Tpnl < 0].sum()
    return dict(每年赚pct=round(ann * 100, 2), 最深亏pct=round(dd * 100, 1), 最差一年pct=round(yr.min() * 100, 1), 利润因子=round(g / l, 2) if l > 0 else np.nan,
                赚钱占比pct=round((Tpnl > 0).mean() * 100, 1) if len(Tpnl) else np.nan, 笔数=len(Tpnl), 平均用钱pct=round(float(np.mean(用钱[d0:d1 + 1])) * 100, 1))


def 年化(P, eq):
    d0, d1 = P["d0"], P["d1"]; yrs = (P["idx"][d1] - P["idx"][d0]).astype(int) / 365.25
    return ((eq[d1] / Y.起始) ** (1 / yrs) - 1) * 100 if eq[d1] > 0 else -100.0


def 一版(P, 名, 档, 信号, 优先, 收盘走, k止损, 吊灯, 最多天, 份法, w, 最多只, rows):
    t0 = time.time(); 信号 = 信号 & P["池"]
    eq, 用钱, Ts, Ta, Tb, Tpa, Tpb, Tw, Tpnl, Ttyp = Y.跑(P["O"], P["H"], P["L"], P["C"], P["ATR"], 信号, np.nan_to_num(优先, nan=-1e9), 收盘走,
                                                       k止损, 吊灯, 3.0, 最多天, 份法, w, 最多只, P["d0"], P["d1"], FEE)
    m = 量(P, eq, 用钱, Tpnl)
    xs = np.array([年化(P, Y.随机重放(P["O"], P["C"], P["池"], Ta, Tb, Tw, Ttyp, P["d0"], P["d1"], FEE, 7000 + k)) for k in range(NREP)])
    m["随机挑票每年赚中位pct"] = round(float(np.median(xs)), 2); m["我们排在随机第几分位"] = round(float((xs < m["每年赚pct"]).mean() * 100), 1)
    rows.append(dict(段=P["段名"], 条=名, 档=档, **m)); print(P["段名"], 名, 档, m, f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    rows = []
    for 段 in ("一", "二"):
        P = 读(段); P["段名"] = "2005-2014" if 段 == "一" else "2015-2021"; C = P["C"]; nd, ns = C.shape
        s = P["spyC"]; 标200上 = (s > P["s200"])[:, None]; 个200上 = C > P["ma200"]
        # ---- 融-1 回调类 ----
        sig = 个200上 & 标200上 & (P["rsi2"] < 10); 走 = C > P["ma5"]; pr = -P["rsi2"]
        for w, n in ((0.05, 20), (0.10, 10), (0.15, 6)):
            一版(P, "融-1 回调类", f"每笔买账户 {int(w*100)}%、最多 {n} 只、不设止损", sig, pr, 走, 0.0, 0, 10, 0, w, n, rows)
        一版(P, "融-1 回调类", "加 2 倍 ATR 止损、每笔亏 1%、最多 10 只", sig, pr, 走, 2.0, 0, 10, 1, 0.0, 10, rows)
        # ---- 融-2 突破类 ----
        环 = (P["s50"] > P["s200"])[:, None]; 新高 = C > P["hh20"]; 强 = P["强"] >= 0.8; 不走 = np.zeros_like(新高)
        for k in (1.2, 1.5, 1.8):
            sig = 环 & 强 & 新高 & (P["V"] >= k * P["v20"])
            一版(P, "融-2 突破类", f"放量 {k} 倍（50 日线在 200 日线上方）", sig, P["强"], 不走, 2.0, 1, 0, 1, 0.0, 10, rows)
        一版(P, "融-2 突破类", "不要放量（对照：原来那版的进场）", 环 & 强 & 新高, P["强"], 不走, 2.0, 1, 0, 1, 0.0, 10, rows)
        # ---- 融-3 大波段 ----
        环3 = (标200上[:, 0] & P["s200升"])[:, None]; 转强 = (P["rel"] > 0) & (np.vstack([np.full((1, ns), np.nan), P["rel"][:-1]]) <= 0)
        走3 = C < P["ma100"]
        sig = 环3 & 个200上 & 转强
        一版(P, "融-3 大波段", "每笔亏 1%（止损 = 吊灯 3 倍 ATR 起始位）、最多 10 只", sig, P["强"], 走3, 3.0, 2, 0, 1, 0.0, 10, rows)
        一版(P, "融-3 大波段", "同上 + 只在强弱前 20% 里买、掉出前 20% 就走", sig & 强, P["强"], 走3 | (P["强"] < 0.8), 3.0, 2, 0, 1, 0.0, 10, rows)
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "第一件.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
