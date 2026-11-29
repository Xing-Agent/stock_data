# -*- coding: utf-8 -*-
"""《854》Gemini 的「强位置」（支撑）对比《542》的位置和挪开的对照。引擎外，engine/ 不动。
数据、票池、两段（2005–2014、2015–2021）、成本、出场同《542》，直接 import probe/位置打分_1128 的 读() / 位置() / 事件() 和 probe/止损进场出场_1128 的 指标() / 跑一笔()。

Gemini 的强位置（支撑）：
  ① 波段低点：前后各 K=5 天里最低；② 那天的量 ≥ 前 20 天均量的 2 倍；③ 之后 N=3 天内，有一天收盘 ≥ 那个低点 + 2 倍 ATR(20)。
  不偷看：①要看后 5 天、③要看后 3 天，所以这个位置在第 max(K, N) 天收盘后才算认出来，从第 max(K, N)+1 天起才能用（代码里位置的「起」= t + max(K, N) + 1）。
  每个位置最多管 250 天（同《542》）。
进场（三组一样，两种进法分开报）：
  进法一「冲下去又收回」：价格从上面回来，最低价跌破位置 ≥ 0.1 倍 ATR、收盘收回位置上面（同《542》的假跌破）。
  进法二「碰到不破」：最低价到了位置上方 0.25 倍 ATR 以内、没跌破 0.1 倍 ATR 以上，收盘在位置上面、收在当天上半截。
  都是第二天开盘做多，同一只票同一种进法 5 天内只算一次；同一天几个位置都触发时取最高的那个。
  止损 = min(位置, 当天最低价) − 0.5 倍 ATR(14)：进法二就是「位置外 0.5 倍 ATR」；进法一当天已经跌破了位置，止损落在当天针尖下面。出场：1.5R 平一半、剩下挪到成本，最多 120 天。单边 5 个基点。
三组：Gemini 强位置；《542》的位置（前高前低 / 成交密集区 / 没补的缺口，摆动点左右各 5 根）；把位置整体挪开 ±2.5 倍 ATR 的对照（两种位置都挪）。
另跑：三个条件各去掉一个；参数相邻三档（K 3/5/8、量 1.5/2/3 倍、N 2/3/5 天、反弹 1.5/2/3 倍 ATR），一次只改一个。"""
import os, sys, glob, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
def _imp(nm, p):
    sp = importlib.util.spec_from_file_location(nm, os.path.join(ROOT, p)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
P6 = _imp("P6", "probe/位置打分_1128/位置打分_1128.py"); Q7 = P6.Q7
LIFE = 250
版本 = {"Gemini主口径": dict()} | {f"去掉①波段低点": dict(用摆动=False), "去掉②放量": dict(用量=False), "去掉③快速反弹": dict(用反弹=False)} \
    | {f"K={k}": dict(K=k) for k in (3, 8)} | {f"量{m}倍": dict(vm=m) for m in (1.5, 3.0)} | {f"N={n}天": dict(N=n) for n in (2, 5)} | {f"反弹{a}ATR": dict(am=a) for a in (1.5, 3.0)}


def 强位置(h, l, c, v, K=5, vm=2.0, N=3, am=2.0, 用摆动=True, 用量=True, 用反弹=True):
    n = len(c); pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    atr20 = pd.Series(tr).rolling(20, min_periods=20).mean().to_numpy(); va = pd.Series(v).shift(1).rolling(20, min_periods=20).mean().to_numpy()
    ok = np.isfinite(l) & np.isfinite(atr20)
    if 用摆动: ll = pd.Series(l).rolling(2 * K + 1, center=True).min().to_numpy(); ok &= np.isfinite(ll) & (l == ll)
    if 用量: ok &= np.isfinite(va) & (v >= vm * va)
    if 用反弹:
        fut = pd.Series(c).shift(-N).rolling(N, min_periods=1).max().to_numpy()   # t+1..t+N 的最高收盘
        ok &= np.isfinite(fut) & (fut >= l + am * atr20)
    lag = max(K if 用摆动 else 0, N if 用反弹 else 0)
    return [(l[t], 9, t + lag + 1, min(n, t + lag + 1 + LIFE)) for t in np.where(ok)[0] if t + lag + 1 < n]


def 碰到不破(L, o, h, l, c, atr, shift):
    """进法二：从上面回来，最低价到了位置上方 0.25 倍 ATR 以内、但没跌破位置 0.1 倍 ATR 以上，收盘在位置上面且收在当天上半截。"""
    ev = []; n = len(c)
    for (p0, typ, st, e) in L:
        if st < 1 or st >= n or not np.isfinite(atr[st - 1]): continue
        P = p0 + shift * atr[st - 1]; j = np.arange(st, e); A = atr[j]
        m = (c[j - 1] > P) & (l[j] <= P + 0.25 * A) & (l[j] >= P - 0.1 * A) & (c[j] > P) & (c[j] >= (h[j] + l[j]) / 2)
        ev += [("碰到不破", 1, int(x), P, typ, 1) for x in j[m]]
    return ev


def 做单(名, L, o, h, l, c, atr, shift, ok, 段, s, rows):
    ev, _ = P6.事件(L, o, h, l, c, atr, shift); ev = [e for e in ev if e[0] == "假突破反手" and e[1] == 1] + 碰到不破(L, o, h, l, c, atr, shift)
    for 进法 in ("假突破反手", "碰到不破"):
        做单_一种(名, 进法, [e for e in ev if e[0] == 进法], o, h, l, c, atr, ok, 段, s, rows)


def 做单_一种(名, 进法, ev, o, h, l, c, atr, ok, 段, s, rows):
    last = -99
    best = {}
    for e in ev:                                                         # 同一天几个位置：取最高的那个（离价格最近）
        if e[2] not in best or e[3] > best[e[2]][3]: best[e[2]] = e
    for (et, sd, ix, P, typ, 次) in sorted(best.values(), key=lambda x: x[2]):
        if not ok[ix] or not np.isfinite(atr[ix]) or ix - last < 5: continue
        last = ix; stop = min(P, l[ix]) - 0.5 * atr[ix]
        r = Q7.跑一笔(1, ix, o, h, l, c, atr, stop, (1.0, 0.0), "A")
        if r: E = o[ix + 1]; rows.append((s, 名, 进法, 段[ix], int(ix), float(r[0]), (E - stop) / E, int(r[1]), bool(r[2]), 次))


if __name__ == "__main__":
    到 = int(sys.argv[1]) if len(sys.argv) > 1 else 99
    W, yrs, 熊 = P6.读(); dates = W.index; yr = dates.year.to_numpy(); 段 = np.where(yr <= 2014, "2005-2014", "2015-2021")
    syms = sorted(set(W.columns.get_level_values(1))); 已有 = {int(os.path.basename(f)[1:3]) for f in glob.glob(os.path.join(OUT, "块*.parquet"))}
    COLS = ["票", "组", "进法", "段", "ix", "R", "止损距离占价", "天", "末", "第几次"]
    rows = []
    for si, s in enumerate(syms):
        b = si // 200
        if b in 已有 or b > 到: continue
        try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
        except KeyError: continue
        I = Q7.指标(o, h, l, c); atr = I["atr"]; ok = np.isin(yr, list(yrs[s])) & (yr >= 2005)
        L542 = [x for x in P6.位置(h, l, c, v, atr)]
        做单("542的位置", L542, o, h, l, c, atr, 0.0, ok, 段, s, rows)
        做单("542的位置_挪开+2.5ATR", L542, o, h, l, c, atr, 2.5, ok, 段, s, rows); 做单("542的位置_挪开-2.5ATR", L542, o, h, l, c, atr, -2.5, ok, 段, s, rows)
        for nm, kw in 版本.items():
            Lg = 强位置(h, l, c, v, **kw); 做单(nm, Lg, o, h, l, c, atr, 0.0, ok, 段, s, rows)
            if nm == "Gemini主口径": 做单("Gemini_挪开+2.5ATR", Lg, o, h, l, c, atr, 2.5, ok, 段, s, rows); 做单("Gemini_挪开-2.5ATR", Lg, o, h, l, c, atr, -2.5, ok, 段, s, rows)
        if (si + 1) % 200 == 0 or si == len(syms) - 1:
            pd.DataFrame(rows, columns=COLS).to_parquet(os.path.join(OUT, f"块{b:02d}.parquet")); print(si, len(rows), flush=True); rows = []
    if 到 >= 99:
        pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(OUT, "块*.parquet")))]).to_parquet(os.path.join(OUT, "逐笔.parquet")); print("DONE")
