# -*- coding: utf-8 -*-
"""《1102》从顶部跌下来以后的反弹，过不过 0.382（Lin 12-09 10:21 提的）（跑批-3 · 2026-12-09）

说法：大周期（日线、周线）上，从顶跌了一大段以后反弹，反弹收不回这段跌幅的 0.382 就掉头，多半还要创新低；这个位置就是风控线。

怎么认（全部按收盘价，只用当时已经走出来的 K 线）：
 · 高点 P：从上一次「收复」以来的最高收盘。收盘再创新高，P 跟着往上挪。
 · 「跌了一大段」：收盘 ≤ P ×（1 − X），X 跑 15% / 20% / 30%。
 · 低点 T：从 P 以来的最低收盘。
 · 反弹开始：收盘比 T 高出 k 倍 ATR（日线 k=3，周线 k=2；ATR = 14 根的真实波幅均值），这时 T 定住。
 · 反弹高点 R：反弹开始以后的最高收盘。
 · **掉头**：收盘比 R 低 k 倍 ATR（同一个 k）。掉头那天，R 和 T 都已经是走出来的数，反弹收回了几成 =（R − T）÷（P − T）当天就知道，不用后面的 K 线回头定。
   相邻档：日线 k = 2 / 3 / 4，周线 k = 1.5 / 2 / 3。
 · 分四组（按 R 收回了几成）：没到 0.382 / 0.382~0.5 / 0.5~0.618 / 过了 0.618（但没收复 P）。
   反弹一路涨过 P（中途没掉头）的另记「直接收复前高」，不算掉头。
 · 掉头以后怎么走：
   - 后来创新低 = 收盘跌破 T，而且是在收复 P 以前；
   - 新低比前低又深了多少 = 跌破 T 以后、到收盘重新站上 R 以前（或数据结束）的最低收盘，比 T 低了几成；
   - 没创新低的 = 先收复了 P，记用了几根 K 线；到数据结束两样都没发生的记「还没走完」。
   同一个低点 T 只算它后面第一次掉头；掉头以后，跌破 T 出了新低，从新低起的下一次反弹再算一次；没破 T、后面的回调都不再算（不然收复途中的每次回调都会被当成一次）。
数据：BTC（Coinbase 日线，2017 起，用到 2026-11）；SPY、QQQ（2003-09 起）、SOXX（2001-07 起），只读到 2021-12-31；
      旁证：纳指综合（FRED，1971 起，只有收盘价，ATR 用收盘变动的绝对值代替）。周线 = 日线按周五收盘合成。
用法：python3 反弹0382_1209.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(UP))
K = os.path.join(ROOT, "probe/顺势空单三种平法_1207/K线"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def 读(t):
    if t == "纳指综合":
        c = pd.read_csv(os.path.join(UP, "主策略_往前到1971_1206/NASDAQCOM.csv"), parse_dates=[0]).set_index("observation_date")["NASDAQCOM"]
        c = pd.to_numeric(c, errors="coerce").dropna().loc[:"2021-12-31"]
        return pd.DataFrame({"o": c, "h": c, "l": c, "c": c})
    d = pd.read_parquet(os.path.join(K, f"{t}_1d.parquet")).sort_index()
    return d if t == "BTC" else d.loc[:"2021-12-31"]


def 周(d):
    return d.resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()


def 事件(d, X, k):
    C, H, L = d.c.values, d.h.values, d.l.values; n = len(C); idx = d.index
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
    if (H == L).all(): TR = np.abs(C - pc)
    A = pd.Series(TR).rolling(14, min_periods=14).mean().values
    ev = []; P = C[0]; pi = 0; 态 = "看"; T = None; ti = None; R = None; ri = None
    for i in range(1, n):
        if not np.isfinite(A[i]): P = max(P, C[i]); pi = i if C[i] >= P else pi; continue
        if C[i] > P:
            if 态 == "弹" and T is not None:
                ev.append(dict(高点日=idx[pi], 高点=P, 低点日=idx[ti], 低点=T, 反弹高点日=idx[ri], 反弹高点=R, 掉头日=None, 收回几成=(R - T) / (P - T), 结果="直接收复前高（没掉头）"))
            P = C[i]; pi = i; 态 = "看"; T = None; continue
        if 态 == "看":
            if C[i] <= P * (1 - X): 态 = "跌"; T = C[i]; ti = i
            continue
        if 态 == "跌":
            if C[i] < T: T = C[i]; ti = i
            elif C[i] >= T + k * A[i]: 态 = "弹"; R = C[i]; ri = i
            continue
        if 态 == "弹":
            if C[i] > R: R = C[i]; ri = i
            if C[i] <= R - k * A[i]:
                ev.append(dict(高点日=idx[pi], 高点=P, 低点日=idx[ti], 低点=T, 反弹高点日=idx[ri], 反弹高点=R, 掉头日=idx[i], 掉头i=i, 收回几成=(R - T) / (P - T), 结果=None))
                态 = "等"   # 这一个低点只算第一次掉头；之后要么破 T（新低，再看下一次反弹），要么收复 P
            continue
        if 态 == "等":
            if C[i] < T: T = C[i]; ti = i; 态 = "跌"
    # 掉头以后怎么走
    for e in ev:
        if e["掉头日"] is None: continue
        i0 = e["掉头i"]; T = e["低点"]; P = e["高点"]; R = e["反弹高点"]; res = "还没走完"; 深 = None; 几根 = None
        for j in range(i0 + 1, n):
            if C[j] > P: res = "没创新低，先收复了前高"; 几根 = j - i0; break
            if C[j] < T:
                res = "创新低"; 几根 = j - i0; m = C[j]
                for q in range(j, n):
                    if C[q] > R: break
                    m = min(m, C[q])
                深 = m / T - 1; break
        if res == "还没走完":
            m = C[i0:].min(); 深 = None
        e.update(结果=res, 掉头后几根K线=几根, 新低比前低又深pct=round(深 * 100, 1) if 深 is not None else None,
                 掉头时离高点pct=round((C[i0] / P - 1) * 100, 1))
    return ev


def 组(r):
    if r < 0.382: return "①没到0.382"
    if r < 0.5: return "②0.382~0.5"
    if r < 0.618: return "③0.5~0.618"
    return "④过了0.618"


if __name__ == "__main__":
    rows = []
    for t in ("BTC", "SPY", "QQQ", "SOXX", "纳指综合"):
        d = 读(t)
        for 周期, dd, ks in (("日线", d, (2, 3, 4)), ("周线", 周(d), (1.5, 2, 3))):
            for X in (0.15, 0.20, 0.30):
                for k in ks:
                    for e in 事件(dd, X, k):
                        e.pop("掉头i", None)
                        rows.append(dict(票=t, 周期=周期, 一大段=f"{int(X*100)}%", k=k, 组=组(e["收回几成"]) if e["掉头日"] is not None else "直接收复前高", **e))
    o = pd.DataFrame(rows)
    for c in ("高点日", "低点日", "反弹高点日", "掉头日"): o[c] = pd.to_datetime(o[c]).dt.date
    o["收回几成"] = o.收回几成.round(3)
    o.to_csv(os.path.join(OUT, "每一次反弹.csv"), index=False, encoding="utf-8-sig")
    主 = o[((o.周期 == "日线") & (o.k == 3)) | ((o.周期 == "周线") & (o.k == 2))]
    def 汇(g):
        x = g[g.组 != "直接收复前高"]
        return pd.Series(dict(次数=len(x), 创新低=int((x.结果 == "创新低").sum()), 先收复前高=int((x.结果 == "没创新低，先收复了前高").sum()),
                              还没走完=int((x.结果 == "还没走完").sum()), 新低又深中位pct=x.新低比前低又深pct.median()))
    pd.set_option("display.width", 250); pd.set_option("display.unicode.east_asian_width", True); pd.set_option("display.max_rows", 300)
    print(主.groupby(["周期", "一大段", "组"]).apply(汇).to_string())
    print(主[主.组 == "直接收复前高"].groupby(["周期", "一大段"]).size())
