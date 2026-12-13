# -*- coding: utf-8 -*-
"""主-策略核《1108》第四节：做空「假突破诱多后空」只挑这只票自己在跌 —— 两段 +0.21R / +0.40R。
查一处：原脚本把「拿着的时候出现收盘对收盘 ≥1.8 倍或 ≤1/1.8」的单子当拆股嫌疑整笔剔掉。
价格是复权过的，这种跳变很多是真事（被收购、逼空、暴雷）。对空单来说剔掉暴涨那几笔等于把最惨的亏损事后拿掉。
这里把它们补回来再算。引擎外；只读到 2021-12-31；engine/ 不动。用法：python3 本文件 一|二
"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; 段 = sys.argv[1]; FEE = 0.0005; 借 = 0.01
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 分组算 as F
src = open(f"{ROOT}/probe/做空三样和对冲_1206/做空三样_1206.py", encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
g = {"__file__": f"{ROOT}/probe/做空三样和对冲_1206/做空三样_1206.py", "__name__": "x"}; sys.argv = ["x", 段]
exec(compile(src, "前半", "exec"), g)
O, Hh, Lw, C, MKa, ATR, 跳, idx, syms, nd, ns, i0 = (g[k] for k in ("O", "Hh", "Lw", "C", "MKa", "ATR", "跳", "idx", "syms", "nd", "ns", "i0"))

@njit(cache=False)
def 空(o, h, l, c, atr, e, maxd):
    n = len(c); ent = o[e]
    if not np.isfinite(ent) or not np.isfinite(h[e]) or not np.isfinite(atr[e]): return np.nan, np.nan, -1, 0
    st = h[e] + 0.5 * atr[e]; R = st - ent
    if not (R > 0): return np.nan, np.nan, -1, 0
    got = 0.0; pos = 1.0; half = False; last = e
    for i in range(e + 1, min(n, e + maxd)):
        if not np.isfinite(c[i]): break
        last = i
        if h[i] >= st:
            px = max(o[i], st) if np.isfinite(o[i]) else st
            return got + pos * (ent - px), R, i, i - e + 1
        if not half:
            tg = ent - 1.5 * R
            if l[i] <= tg:
                px = min(o[i], tg) if np.isfinite(o[i]) else tg
                got += 0.5 * (ent - px); pos = 0.5; half = True; st = ent
    return got + pos * (ent - c[last]), R, last, last - e + 1

位 = (C - Lw) / (Hh - Lw); rows = []
with np.errstate(invalid="ignore"):
    top = pd.DataFrame(Hh).rolling(63, min_periods=63).max().shift(1).to_numpy()
    m = MKa & (Hh > top) & (C < top) & (位 <= 0.25)
for t, j in zip(*np.nonzero(m)):
    e = t + 1
    if e >= nd or t < max(i0, 260) or t > nd - 2: continue
    gg, R, x, dd = 空(O[:, j], Hh[:, j], Lw[:, j], C[:, j], ATR[:, j], e, 20)
    if not np.isfinite(gg) or x < 0: continue
    cost = 2 * FEE + 借 * dd / 252
    rows.append(dict(票=syms[j], j=j, t=t, 信号日=idx[t], 年=pd.Timestamp(idx[t]).year, P=(gg / O[e, j] - cost) * 100, R=gg / R - cost * O[e, j] / R,
                     风险pct=R / O[e, j] * 100, 进场价=O[e, j], 跳变剔=bool(跳[x, j] - 跳[t, j] > 0)))
D = F.贴(pd.DataFrame(rows), 段); D.to_parquet(f"{ROOT}/probe/核查_1213/S3_{段}.parquet")
def 报(名, d):
    if len(d) == 0: print(f"  {名}: 0 笔"); return
    print(f"  {名}: {len(d)} 笔 | 每笔 {d.R.mean():+.3f}R | 每笔 {d.P.mean():+.2f}% | 胜率 {(d.R>0).mean()*100:.0f}% | R 中位 {d.R.median():+.2f} | 最差一笔 {d.R.min():+.1f}R")
print(f"==== 段 {段} {F.段名[段]} · S3 箱顶看 63 天 · 最多拿 20 天 ====")
for lab, nm in ((-1, "跌"), (1, "涨"), (0, "横盘")):
    d = D[D.周线30 == lab]; print(f"[这只票自己在{nm}]")
    报("原来的算法（跳变的剔掉）", d[~d.跳变剔]); 报("被剔掉的那些", d[d.跳变剔]); 报("补回来以后", d)
d = D[(D.周线30 == -1)]
print("[跌组 · 补回来以后 · 其他切法]")
报("去掉 2020、2021", d[~d.年.isin([2020, 2021])]); 报("去掉 2008、2009", d[~d.年.isin([2008, 2009])])
报("进场价 ≥ 10 块", d[d.进场价 >= 10]); 报("风险（止损距离）≥ 3%", d[d.风险pct >= 3])
w = d.R.clip(lower=d.R.quantile(0.01), upper=d.R.quantile(0.99)); print(f"  两头各削 1%: 每笔 {w.mean():+.3f}R")
print("  逐年（笔数, 每笔R）:", {int(y): (len(x), round(float(x.R.mean()), 2)) for y, x in d.groupby("年")})
print("  赚得最多的 5 只票占总 R 的比例: %.0f%%" % (d.groupby("票").R.sum().sort_values(ascending=False).head(5).sum() / d.R.sum() * 100 if d.R.sum() else float("nan")))
