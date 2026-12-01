# -*- coding: utf-8 -*-
"""《891》关键位「等确认再做」：跌破箱体下沿以后，反抽没过才空、过了反手多。引擎外，engine/ 不动。

票：和《599》习惯甲同一批（19 只 ETF 复权日线；研发池里 2004 年就有数据的个股；留出池不碰）。美股只读到 2021-12-31。
    注意：这批个股不含后来退市的公司，2005–2014 的个股数偏好看（《857》）。带杠杆的 TQQQ、SOXL 不算进 ETF。
跌破（箱体突破的镜像）：箱子 = 前 LB 根的最高价、最低价；箱高 2~6 倍 ATR(14)；上下沿附近各至少碰 2 天；
    收盘低于下沿 DEP 倍 ATR。同一只票 LB 天内只算第一次。「颈线」L = 被跌破的下沿。
跌破后看 W 根：
  到位   = 最高价回到 L − 0.5 ATR 以上。
  过了   = 收盘站上 L + 0.3 ATR。
五种做法：
  到了就空  ：到位那根收盘空。止损 = 那根最高价 + 0.3 ATR。（对照：之前亏的那种）
  确认①    ：到位以后（还没「过了」），出现一根收阴、收盘低于前一根最低价、且收盘在 L 下方 → 收盘空。止损 = 到位以来最高价 + 0.3 ATR。
  确认②    ：盘中最高价刺过 L、收盘跌回 L 下方 → 收盘空。止损 = 那根最高价 + 0.3 ATR。
  确认③    ：到位以后，20 日线向下（比 5 天前低）、反抽这几根的均量 < 前 50 天均量、第一根收阴且收盘跌破 5 日线 → 收盘空。止损同①。
  过了反手多：第一根收盘站上 L + 0.3 ATR → 收盘多。止损 = 跌破以来最低价 − 0.3 ATR；这样风险超过 2 ATR 的，改用这根最低价 − 0.3 ATR。
出场（都一样）：1.5R 平一半、剩下挪到成本，最多 120 天；另加：空单收盘站回 L 上方就走，多单收盘跌回 L 下方就走。成本单边 5 个基点。
随机对照（1,000 次）：同一批跌破，在跌破后第 1~W 天随机挑一天，同方向收盘进，止损 = 那根最高价 + 0.3 ATR（空）/ 最低价 − 0.3 ATR（多），出场同一套。
    每次抽和实际一样多笔（同类、同一段），看实际的每笔 R 排在第几分位。95 以上算过，75 以上只算有苗头。
"""
import os, sys, json, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "probe/每只票的脾气_1129"))
import importlib; 甲 = importlib.import_module("习惯甲_突破后回踩_1129")
FEE = 0.0005; MAXH = 120
SB = float(os.environ.get("SB", "0.3"))        # 止损缓冲（几倍 ATR）。主口径 0.3；另跑 1.0 看是不是止损太紧造成的


def 找跌破(o, h, l, c, v, LB, DEP):
    n = len(c); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    top = pd.Series(h).shift(1).rolling(LB, min_periods=LB).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(LB, min_periods=LB).min().to_numpy()
    a1 = np.r_[np.nan, atr[:-1]]; ev = []; last = -999
    with np.errstate(invalid="ignore"):
        cand = np.where((c < bot - DEP * a1) & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]
    for i in cand:
        if i - last < LB or i + 2 >= n: continue
        hh = h[i - LB:i]; ll = l[i - LB:i]
        if (hh >= top[i] - 0.25 * a1[i]).sum() < 2 or (ll <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; ev.append((int(i), float(bot[i]), float(atr[i])))
    return ev, atr


@njit(cache=True)
def 跑(o, h, l, c, k, S, d, L, fee_rate, maxh):
    """k 那根收盘进。d = +1 多 / −1 空。S 止损价。L 关键位：空单收盘站回 L 上方走，多单收盘跌回 L 下方走。返回 (R, 平仓下标)。"""
    n = len(c); E = c[k]; risk = (E - S) * d
    if not (risk > 0): return np.nan, -1
    tgt = E + d * 1.5 * risk; rem = 1.0; got = 0.0; fee = E * fee_rate / risk; st = S; half = False; last = k
    for j in range(k + 1, min(n, k + 1 + maxh)):
        if np.isnan(c[j]): continue
        last = j
        hit = (l[j] <= st) if d > 0 else (h[j] >= st)
        if hit:
            if d > 0: fp = min(o[j], st) if not np.isnan(o[j]) else st
            else: fp = max(o[j], st) if not np.isnan(o[j]) else st
            got += rem * (fp - E) * d / risk; fee += rem * fp * fee_rate / risk; return got - fee, j
        ht = (h[j] >= tgt) if d > 0 else (l[j] <= tgt)
        if (not half) and ht:
            if d > 0: fp = max(o[j], tgt) if not np.isnan(o[j]) else tgt
            else: fp = min(o[j], tgt) if not np.isnan(o[j]) else tgt
            got += 0.5 * (fp - E) * d / risk; fee += 0.5 * fp * fee_rate / risk; rem = 0.5; half = True; st = E
        back = (c[j] < L) if d > 0 else (c[j] > L)
        if back:
            got += rem * (c[j] - E) * d / risk; fee += rem * c[j] * fee_rate / risk; return got - fee, j
    got += rem * (c[last] - E) * d / risk; fee += rem * c[last] * fee_rate / risk
    return got - fee, last


def 一组(S, LB, DEP, W, 随机次数, 标签, rng):
    rows = []; RND = []                                        # RND：每个跌破事件 → 窗口里每一天随机空 / 随机多的 R
    for s, (cls, idx, o, h, l, c, v) in S.items():
        if cls == "币" or s in ("TQQQ", "SOXL"): continue
        ev, atr = 找跌破(o, h, l, c, v, LB, DEP); n = len(c)
        ma20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); ma5 = pd.Series(c).rolling(5, min_periods=5).mean().to_numpy()
        va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy()
        for (t, L, A) in ev:
            if not (A > 0): continue
            j1 = min(n, t + 1 + W); 到位 = -1; 过了 = -1; 做 = {}
            lo_since = l[t]; hi_touch = -np.inf
            for j in range(t + 1, j1):
                if np.isnan(c[j]): continue
                lo_since = min(lo_since, l[j])
                if 到位 < 0 and h[j] >= L - 0.5 * A:
                    到位 = j
                    if "到了就空" not in 做: 做["到了就空"] = (j, h[j] + SB * A, -1)
                if 到位 >= 0: hi_touch = max(hi_touch, h[j])
                if 到位 >= 0 and 过了 < 0:
                    if "确认②" not in 做 and h[j] > L and c[j] < L: 做["确认②"] = (j, h[j] + SB * A, -1)
                    if "确认①" not in 做 and j > 到位 and c[j] < o[j] and c[j] < l[j - 1] and c[j] < L: 做["确认①"] = (j, hi_touch + SB * A, -1)
                    if "确认③" not in 做 and j > 到位 and c[j] < o[j] and c[j] < ma5[j] and ma20[j] < ma20[j - 5] and np.nanmean(v[到位:j + 1]) < va[j] and c[j] < L:
                        做["确认③"] = (j, hi_touch + SB * A, -1)
                if 过了 < 0 and c[j] > L + 0.3 * A:
                    过了 = j; st = lo_since - SB * A
                    if c[j] - st > 2 * A: st = l[j] - SB * A
                    做["过了反手多"] = (j, st, 1)
            base = dict(票=s, 类=cls, 跌破日=idx[t], 到位=到位 >= 0, 过了=过了 >= 0,
                        后20=c[min(n - 1, t + 20)] / c[t] - 1, 后60=c[min(n - 1, t + 60)] / c[t] - 1)
            rows.append(dict(base, 做法="（事件）", R=np.nan, 进场日=idx[t], 平仓日=idx[min(n - 1, t + 60)]))
            for 名, (k, st, d) in 做.items():
                R, x = 跑(o, h, l, c, k, st, d, L, FEE, MAXH)
                if x >= 0 and np.isfinite(R): rows.append(dict(base, 做法=名, R=R, 进场日=idx[k], 平仓日=idx[x]))
            if 随机次数:
                rs = []; rl = []; xs = []
                for j in range(t + 1, j1):
                    if np.isnan(c[j]): continue
                    R1, x1 = 跑(o, h, l, c, j, h[j] + SB * A, -1, L, FEE, MAXH); R2, x2 = 跑(o, h, l, c, j, l[j] - SB * A, 1, L, FEE, MAXH)
                    rs.append(R1 if x1 >= 0 else np.nan); rl.append(R2 if x2 >= 0 else np.nan); xs.append(idx[x1] if x1 >= 0 else pd.NaT)
                if rs: RND.append((cls, idx[t], np.array(rs), np.array(rl)))
    D = pd.DataFrame(rows); D["组"] = 标签
    return D, RND


def 段(d): return "2005–2014" if d <= pd.Timestamp("2014-12-31") else "2015–2021"


def 汇总(D, RND, 随机次数, rng):
    out = []; T = D[D.做法 != "（事件）"].copy(); T = T[T.平仓日 >= "2005-01-01"]; T["段"] = T.平仓日.map(段)
    for (cls, sg, 名), g in T.groupby(["类", "段", "做法"]):
        R = g.R.to_numpy(); st = 甲.统计(R); n = len(R); k = max(1, int(round(n * 0.01)))
        st["去掉最好1%后每笔R"] = round(float(np.sort(R)[:-k].mean()), 3) if n > 20 else np.nan
        分位 = np.nan
        if 随机次数 and n >= 5:
            d = -1 if 名 != "过了反手多" else 1
            pool = [(r[2] if d < 0 else r[3]) for r in RND if r[0] == cls and 段(r[1]) == sg]
            pool = [p[np.isfinite(p)] for p in pool]; pool = [p for p in pool if len(p)]
            if len(pool) >= n:
                ms = np.empty(随机次数)
                for q in range(随机次数):
                    pick = rng.choice(len(pool), size=n, replace=False)
                    ms[q] = np.mean([pool[i][rng.integers(len(pool[i]))] for i in pick])
                分位 = round(float((ms < R.mean()).mean() * 100), 1); st["随机每笔R中位"] = round(float(np.median(ms)), 3)
        st.update(类=cls, 段=sg, 做法=名, 比随机分位=分位); out.append(st)
    return pd.DataFrame(out)


if __name__ == "__main__":
    S = 甲.读数据(); rng = np.random.default_rng(8911)
    print("票数", {k: sum(1 for v in S.values() if v[0] == k) for k in ("ETF", "个股")}, flush=True)
    组们 = [("主口径", 20, 0.3, 10, 1000), ("箱子15天", 15, 0.3, 10, 0), ("箱子30天", 30, 0.3, 10, 0), ("跌破0.2", 20, 0.2, 10, 0), ("跌破0.5", 20, 0.5, 10, 0), ("看5天", 20, 0.3, 5, 0), ("看15天", 20, 0.3, 15, 0)]
    if os.environ.get("ONLY_MAIN"): 组们 = 组们[:1]
    TAG = os.environ.get("TAG", "")
    allsum = []
    for 标签, LB, DEP, W, NR in 组们:
        D, RND = 一组(S, LB, DEP, W, NR, 标签, rng); Sm = 汇总(D, RND, NR, rng); Sm["组"] = 标签; allsum.append(Sm)
        if 标签 == "主口径": D.to_parquet(os.path.join(OUT, f"主口径_逐笔{TAG}.parquet"))
        print(标签, "事件数", int((D.做法 == "（事件）").sum()), "成交单数", int((D.做法 != "（事件）").sum()), flush=True)
    A = pd.concat(allsum, ignore_index=True); A.to_csv(os.path.join(OUT, f"表_汇总{TAG}.csv"), index=False, encoding="utf-8-sig")
    print("完成", flush=True)
