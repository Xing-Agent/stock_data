# -*- coding: utf-8 -*-
"""出场怎么选位：进场固定用「箱体突破后等回踩接」（《599》《543》的写法：挂单深度 = 这一类之前走完的突破回踩深度的中位数，等 20 根），只换出场，并排比。
引擎外，engine/ 不动。票：19 只 ETF 里不带杠杆的 + 研发池 2004 年就有数据的个股（不含后来退市的，做多的数偏好看）。日线，到 2021-12-31。单边 5 个基点。
因为每种出场的止损远近不一样，「几倍风险」不能直接比，所以同时报「每笔赚百分之几」和「每拿一天赚百分之几」。同一批进场、只换出场，所以不用另做随机对照。

出场（T1/T2 = 目标位；f = 到了平多少；跟 = 移动止盈跟什么）：
  0 老规矩      ：止损 = 成交那根最低价 − 0.5 ATR；1.5R 平一半、挪到成本；最多 120 天。
  1 前高平一半  ：T1 = 突破后到成交前的最高价（前高）；平一半、挪到成本；剩下跟「最近 10 天最低价」。最多 250 天。
  2 量度平一半  ：T1 = 箱顶 + 箱高；其余同 1。
  3 全程跟20日线：不设目标，收盘跌破 20 日线就走（先等它收盘站上去过一次才开始算）。
  4 全程跟50日线：不设目标，收盘跌破 50 日线就走。
  5 分三批      ：前高平 1/3、量度平 1/3、剩下跟 50 日线；第一批平掉后挪到成本。
  6 吊灯        ：不设目标，止损 = 进场以来最高价 − 3 ATR（只往上挪）。
  7 前高平一半 + 剩下跟 50 日线。
  每种再配两种初始止损：近 = 成交那根最低价 − 0.5 ATR；远 = 成交那根最低价 − 1.5 ATR。
"""
import os, sys, bisect, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, os.path.join(ROOT, "probe/每只票的脾气_1129")); import importlib; 甲 = importlib.import_module("习惯甲_突破后回踩_1129")
FEE = 0.0005; WIN = 甲.WIN


@njit(cache=True)
def 出(o, h, l, c, atr, ma20, ma50, k, E, S, T1, f1, T2, f2, 跟, 挪成本, maxh):
    """跟：0 不跟；1 最近 10 天最低价；2 收盘破 20 日线；3 收盘破 50 日线；4 吊灯 3 ATR。跟=1 只在第一批平掉以后才开始；2/3/4 从头就跟。返回 (赚的比例, 平仓下标)。"""
    n = len(c); rem = 1.0; got = 0.0; st = S; d1 = False; d2 = False; last = k; hh = h[k]; 上线了 = False
    for j in range(k + 1, min(n, k + 1 + maxh)):
        if np.isnan(c[j]): continue
        last = j
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st
            got += rem * (fp / E - 1 - 2 * FEE); return got, j
        if (not d1) and (not np.isnan(T1)) and h[j] >= T1:
            fp = max(o[j], T1) if not np.isnan(o[j]) else T1
            got += f1 * (fp / E - 1 - 2 * FEE); rem -= f1; d1 = True
            if 挪成本 and st < E: st = E
        if d1 and (not d2) and (not np.isnan(T2)) and h[j] >= T2:
            fp = max(o[j], T2) if not np.isnan(o[j]) else T2
            got += f2 * (fp / E - 1 - 2 * FEE); rem -= f2; d2 = True
        if rem <= 1e-9: return got, j
        hh = max(hh, h[j])
        if 跟 == 1 and d1:
            lo = l[j]
            for q in range(max(k + 1, j - 9), j): lo = min(lo, l[q])
            if lo > st: st = lo
        elif 跟 == 4:
            x = hh - 3.0 * atr[j]
            if x > st: st = x
        elif 跟 == 2 or 跟 == 3:
            m = ma20[j] if 跟 == 2 else ma50[j]
            if c[j] >= m: 上线了 = True                 # 回踩进场时收盘常常本来就在均线下面：先等它站上去一次，之后再跌破才算
            if not (上线了 and c[j] < m): continue
            got += rem * (c[j] / E - 1 - 2 * FEE); return got, j
    got += rem * (c[last] / E - 1 - 2 * FEE)
    return got, last


出场们 = [("0 老规矩", None), ("1 前高平一半+跟10日低", (1, 0.5, 0, 0.0, 1, True)), ("2 量度平一半+跟10日低", (2, 0.5, 0, 0.0, 1, True)), ("3 全程跟20日线", (0, 0, 0, 0, 2, False)),
        ("4 全程跟50日线", (0, 0, 0, 0, 3, False)), ("5 分三批(前高、量度、跟50日线)", (1, 1 / 3, 2, 1 / 3, 3, True)), ("6 吊灯3ATR", (0, 0, 0, 0, 4, False)), ("7 前高平一半+跟50日线", (1, 0.5, 0, 0.0, 3, True))]

if __name__ == "__main__":
    S = 甲.读数据(); ALL = []; ARR = {}
    for s, (cls, idx, o, h, l, c, v) in S.items():
        if cls == "币" or s in ("TQQQ", "SOXL"): continue
        ev, atr = 甲.找突破(o, h, l, c, v)
        bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy(); ma20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); ma50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
        ARR[s] = (idx, o, h, l, c, atr, ma20, ma50, bot)
        for e in ev: ALL.append(dict(e, 票=s, 类=cls, 日=idx[e["i"]], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01")))
    Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True)
    D = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0; 类记 = {}; rows = []
    for r in Ev.itertuples():
        d64 = np.datetime64(r.日)
        while ptr < len(D) and dW[ptr] < d64:
            q = D.iloc[ptr]; x = 类记.setdefault(q.类, [0, 0, []]); x[0] += 1
            if q.踩: x[1] += 1; bisect.insort(x[2], q.深)
            ptr += 1
        x = 类记.get(r.类)
        if x is None or x[0] < 30 or x[1] / x[0] < 1 / 3: continue
        dl = x[2]; m = len(dl); dep = dl[m // 2] if m % 2 else 0.5 * (dl[m // 2 - 1] + dl[m // 2])
        idx, o, h, l, c, atr, ma20, ma50, bot = ARR[r.票]; t = r.i; n = len(c); lim = r.L - dep * r.A; k = -1
        for j in range(t + 1, min(n, t + 1 + WIN)):
            if not np.isnan(l[j]) and l[j] <= lim: k = j; break
        if k < 0: continue
        E = min(o[k], lim) if not np.isnan(o[k]) else lim; A = atr[k]
        if not (A > 0): continue
        前高 = float(np.nanmax(h[t:k + 1])); 量度 = r.L + (r.L - bot[t])
        近 = l[k] - 0.5 * A; 远 = l[k] - 1.5 * A
        for 止名, S0 in (("近", 近), ("远", 远)):
            if not (E - S0 > 0): continue
            for 名, p in 出场们:
                if p is None: g, x = 出(o, h, l, c, atr, ma20, ma50, k, E, S0, E + 1.5 * (E - S0), 0.5, np.nan, 0.0, 0, True, 120)
                else:
                    T = {0: np.nan, 1: 前高, 2: 量度}; T1 = T[p[0]]; T2 = T[p[2]]
                    if not np.isnan(T1) and T1 <= E * 1.002: T1 = E + 1.0 * (E - S0)          # 前高就在成交价上（刚回踩就成交、还没走出高点）→ 用 1R 顶替
                    if not np.isnan(T2) and (np.isnan(T1) or T2 <= T1): T2 = T1 + (r.L - bot[t]) if not np.isnan(T1) else np.nan
                    g, x = 出(o, h, l, c, atr, ma20, ma50, k, E, S0, T1, p[1], T2, p[3], p[4], p[5], 250)
                rows.append(dict(票=r.票, 类=r.类, 进场日=idx[k], 平仓日=idx[x], 出场=名, 止损=止名, 赚pct=g * 100, 风险pct=(E - S0) / E * 100, 天=x - k))
    T = pd.DataFrame(rows); T = T[T.平仓日 >= "2005-01-01"]; T["段"] = T.平仓日.map(lambda d: "2005–2014" if d <= pd.Timestamp("2014-12-31") else "2015–2021"); T["R"] = T.赚pct / T.风险pct
    T.to_parquet(os.path.join(OUT, "逐笔.parquet"))
    def f(x):
        w = x.赚pct[x.赚pct > 0].sum(); ls = -x.赚pct[x.赚pct < 0].sum(); k = max(1, int(round(len(x) * 0.01)))
        return pd.Series(dict(笔数=len(x), 每笔赚pct=x.赚pct.mean(), 中位pct=x.赚pct.median(), 赚钱占比=(x.赚pct > 0).mean() * 100, 利润因子=w / max(ls, 1e-9), 每笔R=x.R.mean(), 拿几天=x.天.mean(),
                              每拿一天赚pct=x.赚pct.sum() / max(1, x.天.sum()), 最惨一笔pct=x.赚pct.min(), 去掉最赚1pct后=np.sort(x.赚pct.to_numpy())[:-k].mean()))
    G = T.groupby(["类", "段", "止损", "出场"]).apply(f).round(3).reset_index(); G.to_csv(os.path.join(OUT, "表_出场并排.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
    print(G[G.类 == "个股"].drop(columns="类").to_string(index=False)); print(G[G.类 == "ETF"].drop(columns="类").to_string(index=False))
