# -*- coding: utf-8 -*-
"""《869》脾性表的算法（一只票、日线 OHLCV + 可选小时线 + 财报日 → 每种习惯的每一次事件）。基准表和 20 只票的样表都调这同一套函数。引擎外。
所有习惯都只用当天及以前的数；「知道日」= 结果第一次能知道的那天。ATR = 前一天的 14 日简单平均真实波幅。
写给卡的算法说明见 手册/656，和这里一一对应。"""
import os, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
def _imp(nm, p):
    sp = importlib.util.spec_from_file_location(nm, os.path.join(ROOT, p)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = _imp("甲", "probe/每只票的脾气_1129/习惯甲_突破后回踩_1129.py"); 乙 = _imp("乙", "probe/每只票的脾气_1129/习惯乙_顶部形态_1129.py")
# 卡里「历史性格」的周线大波段算法（照 probe/历史性格_1126/出历史大涨段表_1126.py 的 大波段() 原样抄过来；那个脚本一导入就会重写卡里的参考表，所以不导入它）
class 史:
    @staticmethod
    def 大波段(w, X):
        pts = []; 方向 = None; ext_i = 0; v = w.values; idx = w.index; lo_i = hi_i = 0
        for i in range(1, len(v)):
            if 方向 is None:
                if v[i] > v[lo_i] * (1 + X): pts.append((idx[lo_i], v[lo_i], "低")); 方向 = "上"; ext_i = i
                elif v[i] < v[hi_i] * (1 - X): pts.append((idx[hi_i], v[hi_i], "高")); 方向 = "下"; ext_i = i
                else:
                    if v[i] < v[lo_i]: lo_i = i
                    if v[i] > v[hi_i]: hi_i = i
                continue
            if 方向 == "上":
                if v[i] > v[ext_i]: ext_i = i
                elif v[i] < v[ext_i] * (1 - X): pts.append((idx[ext_i], v[ext_i], "高")); 方向 = "下"; ext_i = i
            else:
                if v[i] < v[ext_i]: ext_i = i
                elif v[i] > v[ext_i] * (1 + X): pts.append((idx[ext_i], v[ext_i], "低")); 方向 = "上"; ext_i = i
        pts.append((idx[ext_i], v[ext_i], "高?" if 方向 == "上" else "低?"))
        return pts, (idx[-1], v[-1])
    @staticmethod
    def 周数(a, b): return int(round((b - a).days / 7))

# 每种习惯：名字、单位、多还是少（多 = 一年几十次，取最近 24 个月、往基准掺；少 = 用全部历史、不掺）、靠不靠得住（《869》定死）、给用户的写法
清单 = [
    ("突破后回踩的比例", "比例", "少", "次数少，仅供参考", "进场"), ("突破后回踩多深（倍 ATR，正数=踩到突破线下面）", "倍ATR", "少", "次数少，仅供参考", "进场"),
    ("突破后几天回踩到最低", "天", "少", "次数少，仅供参考", "进场"),
    ("上涨途中回调离 20 日线多远（倍 ATR，正数=在线下面）", "倍ATR", "多", "次数少，仅供参考", "进场"), ("上涨途中回调踩穿 20 日线的比例", "比例", "多", "次数少，仅供参考", "进场"),
    ("碰到前 20 天高点那天收盘站上去的比例", "比例", "多", "有一点", "进场"), ("冲过前 20 天高点又收回来的比例", "比例", "多", "有一点", "进场"),
    ("跳空以后当天补上的比例", "比例", "多", "靠得住", "进场"), ("跳空以后 3 天内补上的比例", "比例", "多", "靠得住", "进场"),
    ("长下影线（≥0.5 倍 ATR）之后 3 天涨跌（倍 ATR）", "倍ATR", "多", "次数少，仅供参考", "止损"),
    ("平时一天的波动（ATR 占股价）", "百分比", "多", "靠得住", "止损"),
    ("跌破前 20 天低点那天收盘收回来的比例", "比例", "多", "有一点", "止损"),
    ("一波大涨一般涨多少", "百分比", "少", "次数少，仅供参考", "止盈"), ("一波大涨一般走几周", "周", "少", "次数少，仅供参考", "止盈"),
    ("大涨见顶后一般跌多深", "百分比", "少", "次数少，仅供参考", "止盈"),
    ("历史上的顶最常见的形态", "形态", "少", "次数少，仅供参考", "止盈"),
    ("财报第二天一般动多少（绝对值）", "百分比", "少", "次数少，仅供参考", "止盈"), ("财报第二天的方向和之后 5 天一样的比例", "比例", "少", "次数少，仅供参考", "止盈"),
    ("开盘头一小时的方向和全天一样的比例", "比例", "多", "靠得住", "日内"),
]
信 = {k[0]: k[3] for k in 清单}; 多少 = {k[0]: k[2] for k in 清单}; 单位 = {k[0]: k[1] for k in 清单}; 类别 = {k[0]: k[4] for k in 清单}


def _atr_prev(h, l, c):
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]], tr


def 日线习惯(s, idx, o, h, l, c, v, 大波段X=0.40, 财报日=None, 掩膜=None):
    """返回长表 DataFrame(票, 知道日, 习惯, 值)。掩膜：这只票哪些天在池子里（None = 全都算）。"""
    n = len(c); idx = pd.DatetimeIndex(idx); A, tr = _atr_prev(h, l, c); ok = np.isfinite(A) & (A > 0); 表 = []
    if 掩膜 is not None: ok &= 掩膜
    def add(t, 名, val):
        t = np.asarray(t, int); val = np.asarray(val, float)
        if len(t): 表.append(pd.DataFrame({"票": s, "知道日": idx[np.minimum(t, n - 1)], "习惯": 名, "值": val}))
    # 突破后回踩（《543》口径）
    ev, _ = 甲.找突破(o, h, l, c, v)
    ev = [e for e in ev if e["done"] and ok[min(e["i"], n - 1)]]
    if ev:
        t = [e["走完ix"] for e in ev]; add(t, 清单[0][0], [float(e["踩"]) for e in ev])
        z = [e for e in ev if e["踩"]]; add([e["走完ix"] for e in z], 清单[1][0], [e["深"] for e in z]); add([e["走完ix"] for e in z], 清单[2][0], [e["天"] for e in z])
    # 回调（20 日线向上时的摆动低点，左右各 2 根）
    ma = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); up = ma > np.r_[np.full(5, np.nan), ma[:-5]]
    lo5 = pd.Series(l).rolling(5, center=True).min().to_numpy(); sw = np.where(ok & up & np.isfinite(lo5) & (l == lo5) & np.isfinite(ma))[0]; sw = sw[sw + 2 < n]
    add(sw + 2, 清单[3][0], (ma[sw] - l[sw]) / A[sw]); add(sw + 2, 清单[4][0], (l[sw] < ma[sw]).astype(float))
    # 前高 / 前低
    ph = pd.Series(h).shift(1).rolling(20, min_periods=20).max().to_numpy(); pl = pd.Series(l).shift(1).rolling(20, min_periods=20).min().to_numpy()
    t = np.where(ok & np.isfinite(ph) & (h >= ph))[0]; add(t, 清单[5][0], (c[t] >= ph[t]).astype(float))
    t = np.where(ok & np.isfinite(ph) & (h > ph))[0]; add(t, 清单[6][0], (c[t] < ph[t]).astype(float))
    t = np.where(ok & np.isfinite(pl) & (l <= pl))[0]; add(t, 清单[11][0], (c[t] > pl[t]).astype(float))
    # 跳空
    pc = np.r_[np.nan, c[:-1]]; g = (o - pc) / A; t = np.where(ok & np.isfinite(g) & (np.abs(g) > 0.5))[0]
    add(t, 清单[7][0], np.where(g[t] > 0, l[t] <= pc[t], h[t] >= pc[t]).astype(float))
    t3 = t[t + 2 < n]
    if len(t3):
        lm = np.minimum.reduce([l[t3], l[t3 + 1], l[t3 + 2]]); hm = np.maximum.reduce([h[t3], h[t3 + 1], h[t3 + 2]])
        add(t3 + 2, 清单[8][0], np.where(g[t3] > 0, lm <= pc[t3], hm >= pc[t3]).astype(float))
    # 下影
    sh = (np.minimum(o, c) - l) / A; t = np.where(ok & np.isfinite(sh) & (sh >= 0.5))[0]; t = t[t + 3 < n]
    f3 = (c[t + 3] - c[t]) / A[t]; m = np.isfinite(f3); add(t[m] + 3, 清单[9][0], f3[m])
    # 波动：每个月最后一天的 ATR ÷ 收盘（百分比）
    me = pd.Series(np.arange(n), index=idx).groupby(idx.to_period("M")).last().to_numpy(); me = me[ok[me] & np.isfinite(c[me])]
    add(me, 清单[10][0], A[me] / c[me] * 100)
    # 大波段（周线 zigzag，同卡里「历史性格」）
    w = pd.Series(c, index=idx).dropna().resample("W-FRI").last().dropna()
    if len(w) > 60:
        pts, _ = 史.大波段(w, 大波段X)
        for k, (tt, p, kind) in enumerate(pts):
            if kind != "低" or k + 1 >= len(pts) or pts[k + 1][2] != "高": continue
            t2, p2, _ = pts[k + 1]; kt = idx.searchsorted(t2)
            add([kt], 清单[12][0], [(p2 / p - 1) * 100]); add([kt], 清单[13][0], [史.周数(tt, t2)])
            if k + 2 < len(pts) and pts[k + 2][2] == "低": add([idx.searchsorted(pts[k + 2][0])], 清单[14][0], [(pts[k + 2][1] / p2 - 1) * 100])
    # 顶的形态（《544》口径：从 250 日新高回落 10%，币 20%）
    X = 0.20 if s in ("BTC", "ETH") else 0.10
    swh = list(乙.摆动高(h)); A14 = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    for pk, cd in 乙.找顶(h, l, c, A14, X):
        if ok[pk]: 表.append(pd.DataFrame({"票": [s], "知道日": [idx[cd]], "习惯": [清单[15][0]], "值": [np.nan], "形态": [乙.认形态(pk, cd, h, A14, swh)]}))
    # 财报：反应日（公告后第一个交易日）的涨跌，和之后 5 天方向一不一样
    if 财报日 is not None and len(财报日):
        k = idx.searchsorted(pd.DatetimeIndex(财报日)); k = k[(k >= 1) & (k + 5 < n)]
        k = np.array([x for x in k if ok[x] and np.isfinite(c[x]) and np.isfinite(c[x - 1]) and np.isfinite(c[x + 5])], int)
        if len(k):
            r = (c[k] / c[k - 1] - 1) * 100; f5 = c[k + 5] / c[k] - 1
            add(k, 清单[16][0], np.abs(r)); add(k + 5, 清单[17][0], (np.sign(r) == np.sign(f5)).astype(float))
    return pd.concat(表, ignore_index=True) if 表 else pd.DataFrame(columns=["票", "知道日", "习惯", "值"])


def 小时习惯(s, H, 掩膜日=None):
    """H：这只票的常规时段小时线（列 日, open_adj, close_adj），按时间排好。返回头一小时同向的事件。"""
    G = H.groupby("日").agg(o1=("open_adj", "first"), c1=("close_adj", "first"), cd=("close_adj", "last"), k=("close_adj", "size"))
    G = G[(G.k >= 5) & (G.c1 != G.o1)]
    if 掩膜日 is not None: G = G[G.index.isin(掩膜日)]
    same = ((np.sign(G.c1 - G.o1) == np.sign(G.cd - G.o1))).astype(float)
    return pd.DataFrame({"票": s, "知道日": G.index, "习惯": 清单[18][0], "值": same.to_numpy()})
