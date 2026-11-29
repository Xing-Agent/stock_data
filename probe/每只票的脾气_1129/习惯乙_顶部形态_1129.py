# -*- coding: utf-8 -*-
"""《599》习惯乙：每只票历史上的顶多数是哪种形态；它再走出这种形态时，算不算预警。引擎外，engine/ 不动。票和时间同习惯甲（直接 import 它的 读数据()）。

顶（卡里现成的说法：「从新高回落一成以上」，卡里数标普的顶就是这么数的）：
  · 一段上涨里创出 250 日新高的那个最高价，之后在再创新高之前，收盘比它低 10%（币用 20%）→ 这个最高点是一个顶。
  · 确认日 = 收盘第一次跌够的那天；顶的形态到确认日才知道，给后面当「历史」时只用确认日在前的顶。
顶之前是哪种形态（照形态库第 3、4 行的写法；摆动高点 = 左右各 5 根的最高点，第 6 根才确认）：
  · 头肩：顶前 5~60 根里最高的摆动高点是左肩，顶后到确认日之间最高的摆动高点是右肩；两肩都比头低 1~4 倍 ATR，两肩相差不超过 1 倍 ATR。
  · 三个顶：顶前 120 根到确认日之间，和顶相差不超过 1 倍 ATR 的摆动高点（含顶自己）有 ≥ 3 个。
  · 两个顶：同上，正好 2 个。
  · 一个尖顶：以上都不是，而且顶之后 15 根以内就跌够了（急跌）。
  · 没有形态：剩下的。先认头肩，再三个顶、两个顶、尖顶。
预警（只用当天以前的数据，一边走一边认）：
  · 两个顶 / 三个顶：一个新的摆动高点被确认的那天，它离近 120 根的最高价不到 1 倍 ATR，而且那个最高价离 250 日最高不到 1 倍 ATR；
    这一片里和最高价相差 1 倍 ATR 以内的摆动高点正好凑够 2 个 / 3 个 → 发一次预警。
  · 头肩：新确认的摆动高点比近 60 根的最高点（头，250 日新高附近）低 1~4 倍 ATR、离头至少 5 根；头前 5~60 根有一个左肩和它相差 1 倍 ATR 以内 → 发一次。
  · 一个尖顶：创 250 日新高后 5 根以内，收盘已经比那个最高价低 3 倍 ATR → 发一次。
  · 同一种预警 20 根以内只算一次。
预警之后（主口径 60 根，另试 40、90）：最多跌多少（之后最低价比预警那天收盘）；
  真成了顶 = 先收盘跌到形态最高价的九折（币八折），之前没有收盘站上最高价 + 0.5 倍 ATR（卡里第 3 行的失败条件）；
  虚惊 = 先收盘站上形态最高价 + 0.5 倍 ATR；都没发生的算「没走完」。
三组对照：它自己之前的顶里最常见的形态（至少 3 个顶，另试 2、5；一样多取最近出现的那种）；同一天之前同类所有票的顶里最常见的；随机换一只同类（当时也有 ≥ 3 个顶）的票的，抽 200 次。
  另报「不挑形态、所有预警」作为底子。最常见的是「没有形态」的票，那一组就不发预警（单独数有多少只）。"""
import os, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_乙"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("甲", os.path.join(HERE, "习惯甲_突破后回踩_1129.py")); 甲 = importlib.util.module_from_spec(sp); sp.loader.exec_module(甲)
形态们 = ["头肩", "三个顶", "两个顶", "一个尖顶"]


def 摆动高(h, K=5):
    hh = pd.Series(h).rolling(2 * K + 1, center=True).max().to_numpy()
    return np.where(np.isfinite(hh) & (h == hh))[0]


def 找顶(h, l, c, atr, X):
    n = len(c); m250 = pd.Series(h).rolling(250, min_periods=120).max().to_numpy(); tops = []; pk = -1
    for i in range(n):
        if not np.isfinite(c[i]): continue
        if np.isfinite(m250[i]) and h[i] >= m250[i] and (pk < 0 or h[i] >= h[pk]): pk = i
        if pk >= 0 and c[i] <= (1 - X) * h[pk]: tops.append((pk, i)); pk = -1
    return tops


def 认形态(pk, cd, h, atr, sw):
    A = atr[pk]; H = h[pk]
    if not np.isfinite(A): return "没有形态"
    ls = [k for k in sw if pk - 60 <= k <= pk - 5]; rs = [k for k in sw if pk + 5 <= k and k + 5 <= cd]
    if ls and rs:
        L = max(h[k] for k in ls); R = max(h[k] for k in rs)
        if H - 4 * A <= L <= H - A and H - 4 * A <= R <= H - A and abs(L - R) <= A: return "头肩"
    near = [k for k in sw if pk - 120 <= k and k + 5 <= cd and h[k] >= H - A]
    if pk not in near: near.append(pk)
    if len(near) >= 3: return "三个顶"
    if len(near) == 2: return "两个顶"
    if cd - pk <= 15: return "一个尖顶"
    return "没有形态"


def 预警(h, l, c, atr, sw):
    n = len(c); m250 = pd.Series(h).rolling(250, min_periods=120).max().to_numpy(); out = []; last = {}
    sws = np.array(sw)
    for k in sw:
        d = k + 5
        if d >= n or not np.isfinite(atr[k]): continue
        A = atr[k]; lo = max(0, k - 120); M = np.nanmax(h[lo:k + 1]); mk = lo + int(np.nanargmax(h[lo:k + 1]))
        if not (np.isfinite(m250[k]) and M >= m250[k] - A): continue
        prior = sws[(sws >= lo) & (sws <= k)]
        if h[k] >= M - A:
            cnt = int((h[prior] >= M - A).sum())
            if cnt in (2, 3): out.append(("两个顶" if cnt == 2 else "三个顶", d, M))
        hd_lo = max(0, k - 60); Hh = np.nanmax(h[hd_lo:k]); hd = hd_lo + int(np.nanargmax(h[hd_lo:k]))
        if k - hd >= 5 and np.isfinite(m250[hd]) and Hh >= m250[hd] - A and Hh - 4 * A <= h[k] <= Hh - A:
            lsw = sws[(sws >= hd - 60) & (sws <= hd - 5)]
            if len(lsw) and np.any((np.abs(h[lsw] - h[k]) <= A) & (h[lsw] <= Hh - A)): out.append(("头肩", d, Hh))
    for i in range(250, n):                                         # 一个尖顶
        if not np.isfinite(c[i]) or not np.isfinite(atr[i]): continue
        q0 = max(0, i - 5); seg = h[q0:i + 1]; q = q0 + int(np.nanargmax(seg)); H = h[q]
        if np.isfinite(m250[q]) and H >= m250[q] and c[i] <= H - 3 * atr[i]: out.append(("一个尖顶", i, H))
    out.sort(key=lambda x: x[1]); res = []
    for t, d, M in out:
        if d - last.get(t, -99) < 20: continue
        last[t] = d; res.append((t, d, M))
    return res


def 结果(d, M, h, l, c, atr, W, X):
    n = len(c); e = min(n, d + 1 + W)
    if d + 1 >= n: return np.nan, "没走完"
    mn = np.nanmin(l[d + 1:e]) if e > d + 1 else np.nan; dd = mn / c[d] - 1; A = atr[d]
    for j in range(d + 1, e):
        if not np.isfinite(c[j]): continue
        if c[j] > M + 0.5 * A: return dd, "虚惊"
        if c[j] <= (1 - X) * M: return dd, "成了顶"
    return dd, "没走完"


if __name__ == "__main__":
    S = 甲.读数据(); TOPS = []; WARN = []
    for s, (cls, idx, o, h, l, c, v) in S.items():
        X = 0.20 if cls == "币" else 0.10
        pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
        sw = list(摆动高(h)); tops = 找顶(h, l, c, atr, X)
        for pk, cd in tops: TOPS.append(dict(票=s, 类=cls, 顶日=idx[pk], 确认日=idx[cd], 形态=认形态(pk, cd, h, atr, sw), 顶后跌够用了几天=cd - pk))
        for t, d, M in 预警(h, l, c, atr, sw):
            r = dict(票=s, 类=cls, 预警日=idx[d], 形态=t, 波动=atr[d] / c[d] if c[d] > 0 else np.nan)
            for W in (40, 60, 90): dd, z = 结果(d, M, h, l, c, atr, W, X); r[f"{W}天最多跌"] = dd; r[f"{W}天结果"] = z
            WARN.append(r)
    T = pd.DataFrame(TOPS); Wn = pd.DataFrame(WARN); T.to_parquet(os.path.join(OUT, "全部顶.parquet")); Wn.to_parquet(os.path.join(OUT, "全部预警.parquet"))
    print("顶", len(T), T.groupby(["类", "形态"]).size().unstack(fill_value=0).to_string(), "\n预警", len(Wn), Wn.groupby(["类", "形态"]).size().unstack(fill_value=0).to_string(), flush=True)
    # 每只票、每一天：「确认日在这天之前」的顶有几个、最常见的是哪种（一样多取最近出现的）。查表，不偷看。
    码 = {k: i for i, k in enumerate(形态们 + ["没有形态"])}; 名 = {i: k for k, i in 码.items()}
    cal = pd.DatetimeIndex(sorted(set().union(*[set(v[1]) for v in S.values()])))
    def 步(g):
        """g: 按确认日排好的顶。返回 (确认日数组, 每个顶之后的最常见形态码, 个数)。"""
        cnt = np.zeros(5); last = np.full(5, -1); md = []
        for j, f in enumerate(g.形态):
            cnt[码[f]] += 1; last[码[f]] = j; mx = cnt.max(); cand = np.where(cnt == mx)[0]; md.append(cand[np.argmax(last[cand])])
        return g.确认日.to_numpy(), np.array(md), np.arange(1, len(g) + 1)
    T = T.sort_values("确认日"); 票步 = {s2: 步(g) for s2, g in T.groupby("票")}; 类步 = {k: 步(g) for k, g in T.groupby("类")}
    def 查(st, d):
        dd, md, nn = st; k = dd.searchsorted(np.datetime64(d), side="left")
        return (0, -1) if k == 0 else (int(nn[k - 1]), int(md[k - 1]))
    票列 = {k: sorted(s2 for s2 in 票步 if S[s2][0] == k) for k in 类步}
    MODE = {}; CNT = {}
    for k, ss in 票列.items():
        Mm = np.full((len(cal), len(ss)), -1, np.int8); Cc = np.zeros((len(cal), len(ss)), np.int16)
        for j, s2 in enumerate(ss):
            dd, md, nn = 票步[s2]; pos = cal.searchsorted(dd, side="right")       # 确认日的第二天起才算知道
            for q in range(len(pos)): Mm[pos[q]:, j] = md[q]; Cc[pos[q]:, j] = nn[q]
        MODE[k] = Mm; CNT[k] = Cc
    rng = np.random.default_rng(5992); rows = []
    for r in Wn.itertuples():
        di = cal.searchsorted(r.预警日); ss = 票列.get(r.类, []); rec = {}
        n_own, m_own = 查(票步[r.票], r.预警日) if r.票 in 票步 else (0, -1)
        rec["自己之前顶数"] = n_own; rec["自己最常见"] = 名.get(m_own); n_all, m_all = 查(类步[r.类], r.预警日); rec["合在一起最常见"] = 名.get(m_all)
        if ss:
            mrow = MODE[r.类][di]; crow = CNT[r.类][di]; me = ss.index(r.票) if r.票 in ss else -1
            ok = crow >= 3
            if me >= 0: ok[me] = False
            cand = mrow[ok]
            rec["换票池"] = len(cand); rec["换票_中的次数_共200"] = int((rng.choice(cand, 200) == 码[r.形态]).sum()) if len(cand) else 0
        rows.append(rec)
    P = pd.concat([Wn.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    P.to_parquet(os.path.join(OUT, "预警_带三组.parquet")); print("DONE", len(P), flush=True)
