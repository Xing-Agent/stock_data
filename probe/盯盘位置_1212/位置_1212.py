# -*- coding: utf-8 -*-
"""盯-10 好位置 × 小周期信号（预备-盯盘，2026-12-12，北京时间）。读 备数_1212.py 存的 /tmp/w/位置_备数.pkl。

【核心位置】（日线，下单那一刻只用到前一天收完的日线）
  - 摆动高点：左右各 5 根日线（同 key_levels.py swings，n=5），第 i+5 天收完才算确认。
  - 这个高点 P 当「区间顶」：从 i 往左数收盘都不高于 P 的连续日线（最多 250 根），往右一直到昨天；
    区间底 = 这一段的最低价；区间长度 ≥ 20 根日线；区间高度 ≥ k 个日线 ATR(14，昨天的)，k = 3（相邻档 2 / 4）。
  - 日线收盘站上 P 以后，这个顶就不再算（转入「真突破」那一套）。超过 500 根的老高点不再用。
  - 区间底同理反过来。中轴 = (顶 + 底) / 2。
【半山腰对照】前一天（美股 = 前一个常规时段；币 = 前一个 UTC 日）的最高、最低价，离任何核心位置都在 0.5 个日线 ATR 以外的才用。
  区间 = 前一天的高低，中轴、另一头同样算。
【小周期信号】（15 分钟线；1 小时线是 4 根 15 分钟拼的，美股从 09:30 起每 4 根一拼，最后一根 15:30 只有半小时）
  ① 假突破收回：上一根收盘还在 P 下面；这一根最高刺过 P、收盘回到 P 下面 → 这一根收盘做空；
     或者这一根收在 P 上面、下一根收回 P 下面 → 下一根收盘做空。止损 = 刺出去那一针（这一两根的最高价）。
     目标：中轴平一半，剩下止损挪到进场价，到另一头清。底部反过来做多。
  ② 真突破回踩：连续 m 根收在 P 外面算站稳（m = 4，相邻档 2 / 8）；之后 5 个交易日内，有一根最低回到 P + 0.1 ATR 以内、收盘仍在 P 外面 → 收盘顺着做。
     中间只要有一根收回 P 里面就作废。止损 = min(这一根最低, P)。目标：P + 区间高度的一半平一半，P + 一个区间高度清。
  同一品种、同一组（核心 / 半山腰）、同一种信号，手里有单就不再开新的。同一根上几条线同时出信号，取最外面那条。
【出场】在 15 分钟线上一根一根走。止损、目标被跳空越过按开盘价成交；同一根里止损和目标都碰到，按先碰止损算（偏保守）。
  最长拿 20 个交易日，到期收盘走。
  止损外面再加多少缓冲：任务单没给数，跑 0 / 0.1 / 0.25 个日线 ATR 三档（0 = 就放在针尖上）。
  出场 A = 上面写的区间目标；出场 B = 统一按倍数（1.5 倍风险平一半、挪成本、3 倍清），两组用一样的尺子比。
【成本】进、出各 5 个基点（《1164》口径），折成 R 扣掉。
"""
import os, sys, pickle, itertools
import numpy as np, pandas as pd

成本 = 0.0005
N_SW = 5
最长左 = 250
最老 = 500
最短区间 = 20
持有天 = 20
回踩窗 = 5


def atr14(d):
    h, l, c = d.H.values, d.L.values, d.C.values
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr).rolling(14).mean().values


def 摆动(h, l, n=N_SW):
    hs, ls = [], []
    for i in range(n, len(h) - n):
        if h[i] == h[i - n:i + n + 1].max() and (h[i - n:i] < h[i]).all():
            hs.append(i)
        if l[i] == l[i - n:i + n + 1].min() and (l[i - n:i] > l[i]).all():
            ls.append(i)
    return hs, ls


def 核心位置表(d):
    """返回 每天可用的核心位置：dict 日序 D -> list of (id, 边, P, 另一头, 高度)。边 = +1 顶 / -1 底。只用到 D-1。"""
    h, l, c = d.H.values, d.L.values, d.C.values
    A = atr14(d)
    hs, ls = 摆动(h, l)
    cand = []
    for i in hs:
        P = h[i]
        a = i
        while a - 1 >= 0 and i - (a - 1) <= 最长左 and c[a - 1] <= P:
            a -= 1
        b = i + 1
        while b < len(c) and c[b] <= P:
            b += 1
        cand.append((("顶", i), +1, P, a, i, b))   # b = 第一次收盘站上 P 的那天（没有就 len）
    for i in ls:
        P = l[i]
        a = i
        while a - 1 >= 0 and i - (a - 1) <= 最长左 and c[a - 1] >= P:
            a -= 1
        b = i + 1
        while b < len(c) and c[b] >= P:
            b += 1
        cand.append((("底", i), -1, P, a, i, b))
    out = {}
    for D in range(1, len(c)):
        y = D - 1
        lst = []
        for cid, s, P, a, i, b in cand:
            if i + N_SW > y or b <= y or y - i > 最老:
                continue
            if y - a + 1 < 最短区间:
                continue
            if s > 0:
                other = l[a:y + 1].min()
                ht = P - other
            else:
                other = h[a:y + 1].max()
                ht = other - P
            if not np.isfinite(A[y]) or A[y] <= 0:
                continue
            lst.append((cid, s, P, other, ht, ht / A[y]))
        out[D] = lst
    return out, A


def 拼一小时(盘, 类):
    t = 盘.t
    if 类 == "美股":
        et = t.dt.tz_convert("America/New_York")
        mins = et.dt.hour * 60 + et.dt.minute - (9 * 60 + 30)
        g = 盘.日序.values * 100 + (mins.values // 60)
    else:
        g = t.dt.floor("h").astype("int64").values
    gg = pd.Series(g)
    first = gg.ne(gg.shift()).cumsum().values - 1
    df = pd.DataFrame({"g": first, "O": 盘.O.values, "H": 盘.H.values, "L": 盘.L.values, "C": 盘.C.values, "日序": 盘.日序.values, "i": np.arange(len(盘))})
    a = df.groupby("g").agg(O=("O", "first"), H=("H", "max"), L=("L", "min"), C=("C", "last"), 日序=("日序", "first"), i0=("i", "first"), i=("i", "last"))
    return a.reset_index(drop=True)


def 走(盘arr, j, D0, 方向, E, S, T1, T2):
    """从 15 分钟第 j+1 根起走。返回 (R, 赚%, 出场根, 平半有没有到, 赚的半仓被打回成本没有)。"""
    O, H, L, C, Dn = 盘arr
    R = abs(E - S)
    end = np.searchsorted(Dn, D0 + 持有天, side="right")
    o, hh, ll = O[j + 1:end], H[j + 1:end], L[j + 1:end]
    if len(o) == 0:
        return None
    if 方向 > 0:
        hitS = ll <= S
        hit1 = hh >= T1
    else:
        hitS = hh >= S
        hit1 = ll <= T1
    iS = np.argmax(hitS) if hitS.any() else 10**9
    i1 = np.argmax(hit1) if hit1.any() else 10**9
    if iS <= i1:   # 先碰止损（同一根算先碰止损）
        if iS < 10**9:
            x = min(o[iS], S) if 方向 > 0 else max(o[iS], S)
            legs = [(1.0, x)]
            k = j + 1 + iS
        else:
            legs = [(1.0, C[end - 1])]
            k = end - 1
        half, 吐 = False, False
    else:
        x1 = max(o[i1], T1) if 方向 > 0 else min(o[i1], T1)
        rest_o, rest_h, rest_l = o[i1 + 1:], hh[i1 + 1:], ll[i1 + 1:]
        if 方向 > 0:
            hs2 = rest_l <= E
            h2 = rest_h >= T2
        else:
            hs2 = rest_h >= E
            h2 = rest_l <= T2
        # 平半那一根本身有没有已经到 T2
        same2 = (hh[i1] >= T2) if 方向 > 0 else (ll[i1] <= T2)
        if same2:
            legs = [(0.5, x1), (0.5, max(o[i1], T2) if 方向 > 0 else min(o[i1], T2))]
            k = j + 1 + i1
            吐 = False
        else:
            a = np.argmax(hs2) if hs2.any() else 10**9
            b = np.argmax(h2) if h2.any() else 10**9
            if a <= b and a < 10**9:
                x2 = min(rest_o[a], E) if 方向 > 0 else max(rest_o[a], E)
                k = j + 1 + i1 + 1 + a
                吐 = True
            elif b < 10**9:
                x2 = max(rest_o[b], T2) if 方向 > 0 else min(rest_o[b], T2)
                k = j + 1 + i1 + 1 + b
                吐 = False
            else:
                x2 = C[end - 1]
                k = end - 1
                吐 = False
            legs = [(0.5, x1), (0.5, x2)]
        half = True
    gross = sum(w * 方向 * (x - E) for w, x in legs)
    pnl = gross - 成本 * E - sum(w * 成本 * x for w, x in legs)
    return pnl / R, pnl / E * 100, k, half, 吐, gross / R


def 跑一个(名, data, 粒, k, m, 核心, A, 缓=0.0):
    d, 盘 = data["日"], data["盘"]
    盘arr = (盘.O.values, 盘.H.values, 盘.L.values, 盘.C.values, 盘.日序.values)
    if 粒 == "15m":
        b = 盘.assign(i=np.arange(len(盘)))[["O", "H", "L", "C", "日序", "i"]].reset_index(drop=True)
    else:
        b = 拼一小时(盘, data["类"])
    O, H, L, C, Dn, I15 = (b[c].values for c in ["O", "H", "L", "C", "日序", "i"])
    dH, dL = d.H.values, d.L.values
    rows = []
    锁 = {}          # (组, 种) -> 出场的 15 分钟根序
    cnt = {}         # 站稳计数：(组, id) -> 连续收在外面的根数
    brk = {}         # 已站稳、等回踩：(组, id) -> dict
    curD = -1
    lv = {}
    for j in range(2, len(b)):
        D = Dn[j]
        if D != curD:
            curD = D
            y = D - 1
            core = [(cid, s, P, o, ht) for cid, s, P, o, ht, hA in 核心.get(D, []) if hA >= k]
            ctl = []
            if y >= 0 and np.isfinite(A[y]):
                for s, P, o in ((+1, dH[y], dL[y]), (-1, dL[y], dH[y])):
                    if all(abs(P - cp) > 0.5 * A[y] for _, _, cp, _, _ in core):
                        ctl.append((("昨", y, s), s, P, o, abs(P - o)))
            lv = {"核心": core, "半山腰": ctl}
            Ay = A[y] if y >= 0 else np.nan
        for 组, lst in lv.items():
            # ---- ① 假突破收回 ----
            if 锁.get((组, "假突破"), -1) < I15[j]:
                best = None
                for cid, s, P, o, ht in lst:
                    if s > 0:
                        a1 = C[j - 1] <= P and H[j] > P and C[j] < P
                        a2 = C[j - 2] <= P and C[j - 1] > P and C[j] < P
                        if a1 or a2:
                            S = H[j] if a1 else max(H[j - 1], H[j])
                            if best is None or (best[1] > 0 and P > best[2]):
                                best = (cid, -1, P, o, ht, S, 1 if a1 else 2)
                    else:
                        a1 = C[j - 1] >= P and L[j] < P and C[j] > P
                        a2 = C[j - 2] >= P and C[j - 1] < P and C[j] > P
                        if a1 or a2:
                            S = L[j] if a1 else min(L[j - 1], L[j])
                            if best is None or (best[1] < 0 and P < best[2]):
                                best = (cid, +1, P, o, ht, S, 1 if a1 else 2)
                if best is not None:
                    cid, dirn, P, o, ht, S, 根 = best
                    S = S - dirn * 缓 * Ay
                    E = C[j]
                    mid = (P + o) / 2
                    if abs(E - S) > 0 and dirn * (mid - E) > 0:
                        rA = 走(盘arr, I15[j], D, dirn, E, S, mid, o)
                        R = abs(E - S)
                        rB = 走(盘arr, I15[j], D, dirn, E, S, E + dirn * 1.5 * R, E + dirn * 3 * R)
                        if rA is not None and rB is not None:
                            rows.append(dict(名=名, 粒=粒, k=k, m=m, 组=组, 种="假突破", 方向=dirn, i15=I15[j], 日序=D, E=E, S=S, P=P, T1=mid, T2=o,
                                             风险占价=R / E, 区间ATR=ht / Ay if Ay > 0 else np.nan, 收回根=根,
                                             缓=缓, 毛A=rA[5], 毛B=rB[5], RA=rA[0], 赚A=rA[1], 平半A=rA[3], 吐A=rA[4], RB=rB[0], 赚B=rB[1], 平半B=rB[3], 吐B=rB[4], 出A=rA[2]))
                            锁[(组, "假突破")] = rA[2]
            # ---- ② 真突破回踩 ----
            live = set()
            for cid, s, P, o, ht in lst:
                key = (组, cid)
                live.add(key)
                out_ = (C[j] > P) if s > 0 else (C[j] < P)
                cnt[key] = cnt.get(key, 0) + 1 if out_ else 0
                if cnt[key] == m and key not in brk:
                    brk[key] = dict(s=s, P=P, ht=ht, 到=j, 期=D + 回踩窗, A=Ay)
            for key in list(brk):
                if key[0] != 组:
                    continue
                z = brk[key]
                s, P = z["s"], z["P"]
                if D > z["期"]:
                    del brk[key]; continue
                if j == z["到"]:
                    continue
                back = (C[j] <= P) if s > 0 else (C[j] >= P)
                if back:
                    del brk[key]; continue
                tol = 0.1 * z["A"]
                touch = (L[j] <= P + tol) if s > 0 else (H[j] >= P - tol)
                if touch and 锁.get((组, "真突破回踩"), -1) < I15[j]:
                    E = C[j]
                    S = (min(L[j], P) if s > 0 else max(H[j], P)) - s * 缓 * z["A"]
                    T1, T2 = P + s * z["ht"] / 2, P + s * z["ht"]
                    del brk[key]
                    if abs(E - S) > 0 and s * (T1 - E) > 0:
                        rA = 走(盘arr, I15[j], D, s, E, S, T1, T2)
                        R = abs(E - S)
                        rB = 走(盘arr, I15[j], D, s, E, S, E + s * 1.5 * R, E + s * 3 * R)
                        if rA is not None and rB is not None:
                            rows.append(dict(名=名, 粒=粒, k=k, m=m, 组=组, 种="真突破回踩", 方向=s, i15=I15[j], 日序=D, E=E, S=S, P=P, T1=T1, T2=T2,
                                             风险占价=R / E, 区间ATR=z["ht"] / z["A"] if z["A"] > 0 else np.nan, 收回根=0,
                                             缓=缓, 毛A=rA[5], 毛B=rB[5], RA=rA[0], 赚A=rA[1], 平半A=rA[3], 吐A=rA[4], RB=rB[0], 赚B=rB[1], 平半B=rB[3], 吐B=rB[4], 出A=rA[2]))
                            锁[(组, "真突破回踩")] = rA[2]
    df = pd.DataFrame(rows)
    if len(df):
        df["t"] = 盘.t.values[df.i15.values]
    return df


if __name__ == "__main__":
    data = pickle.load(open("/tmp/w/位置_备数.pkl", "rb"))
    names = sys.argv[1:] or list(data)
    here = os.path.dirname(os.path.abspath(__file__))
    for 名 in names:
        核心, A = 核心位置表(data[名]["日"])
        out = []
        for 粒, k, m, 缓 in itertools.product(["15m", "1h"], [2, 3, 4], [2, 4, 8], [0.0, 0.1, 0.25]):
            df = 跑一个(名, data[名], 粒, k, m, 核心, A, 缓)
            out.append(df)
        print(名, sum(len(x) for x in out), flush=True)
        pd.concat(out).to_parquet(os.path.join(here, "out", "逐笔_%s_1212.parquet" % 名))
