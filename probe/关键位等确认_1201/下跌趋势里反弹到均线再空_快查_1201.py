# -*- coding: utf-8 -*-
"""快查（不是正式测试）：Lin 12-01 质疑「2008 年反弹做空怎么会亏」。之前测的关键位是 20 天小箱子的下沿。
这里换成交易员常说的写法：下跌趋势里（收盘在 200 日线下、50 日线在 200 日线下），反弹碰到向下的均线、当天收阴收回均线下方 → 收盘空。
止损 = 当天最高价 + SB 倍 ATR。出场三种并排：甲 收盘站上那条均线就走；乙 到 2R 走、最多 20 天；丙 1.5R 平一半挪成本、最多 120 天（和之前测试同一套）。
只用 14 只不带杠杆的 ETF，日线，到 2021-12-31。单边 5 个基点。"""
import os, sys, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = ["QQQ","SPY","IWM","DIA","SMH","XLK","XLF","XLE","XLV","XLI","XLY","XLP","XLU","XLB"]; FEE = 0.0005
rows = []
for s in E:
    d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线", f"{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]
    k = (d.adjusted_close / d.close).to_numpy(float); o, h, l, c = d.open.to_numpy(float) * k, d.high.to_numpy(float) * k, d.low.to_numpy(float) * k, d.adjusted_close.to_numpy(float); idx = d.index; n = len(c)
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, abs(h - pc), abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14).mean().to_numpy()
    ma = {k: pd.Series(c).rolling(k).mean().to_numpy() for k in (20, 50, 200)}
    for M in (20, 50):
        for SB in (0.5, 1.0):
            last = -99
            for i in range(210, n - 1):
                m = ma[M][i]
                if not (c[i] < ma[200][i] and ma[50][i] < ma[200][i] and m < ma[M][i - 5]): continue          # 下跌趋势、这条均线向下
                if not (h[i] >= m and c[i] < m and c[i] < o[i]): continue                                    # 碰到均线、收阴收回下方
                if i - last < 5: continue
                last = i; En = c[i]; S = h[i] + SB * atr[i]; risk = S - En
                if not risk > 0: continue
                for 出 in ("甲_站上均线走", "乙_2R或20天", "丙_1.5R平半挪成本"):
                    rem = 1.0; got = 0.0; st = S; half = False; x = min(n - 1, i + (20 if 出.startswith("乙") else 120))
                    for j in range(i + 1, x + 1):
                        if h[j] >= st: got += rem * (En - max(o[j], st)) / risk; rem = 0; x = j; break
                        if 出.startswith("乙") and l[j] <= En - 2 * risk: got += rem * 2.0; rem = 0; x = j; break
                        if 出.startswith("丙") and not half and l[j] <= En - 1.5 * risk: got += 0.5 * 1.5; rem = 0.5; half = True; st = En
                        if 出.startswith("甲") and c[j] > ma[M][j]: got += rem * (En - c[j]) / risk; rem = 0; x = j; break
                    if rem > 0: got += rem * (En - c[x]) / risk
                    rows.append(dict(票=s, 均线=M, 止损缓冲=SB, 出场=出, 进场日=idx[i], 年=idx[i].year, R=got - 2 * FEE * En / risk, 涨跌pct=(En - c[x]) / En * 100 if False else np.nan))
D = pd.DataFrame(rows); D.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "快查_反弹到均线再空.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
g = D.groupby(["均线", "止损缓冲", "出场"]).R.agg(笔数="size", 每笔R="mean", 赚钱占比=lambda x: (x > 0).mean(), 合计R="sum").round(2); print(g.to_string())
m = D[(D.均线 == 20) & (D.止损缓冲 == 1.0)]
print(m.pivot_table(index="年", columns="出场", values="R", aggfunc=["size", "mean", "sum"]).round(2).to_string())
m8 = D[D.年.isin([2008])]; print(m8.groupby(["均线", "止损缓冲", "出场"]).R.agg(笔数="size", 每笔R="mean", 合计R="sum").round(2).to_string())
