# -*- coding: utf-8 -*-
"""Lin 12-01 16:28 讲的做法，照着写一版（引擎外；14 只不带杠杆的 ETF，复权日线，到 2021-12-31；单边 5 个基点）。

大顶派发以后（「在大顶后」）：
  做顶区 = 过去 252 天最高收盘 H 所在的那一带：往回数，收盘在 0.9H 以上的日子连起来（中间允许断 10 天以内）≥ TOPW 周。
  颈线 = 做顶区里的最低收盘。收盘跌破颈线 → 开始算「大顶之后」。收盘重新站上 H×0.97，或 50 日线重新站上 200 日线且收盘在 200 日线上 → 结束。
  （第一版漏了后一条，2008 年以后那几年一直被算成「大顶之后」，把牛市里的回调都空了，结果作废。）
对照（「所有下跌趋势」）：收盘在 200 日线下、50 日线在 200 日线下。
摆动：用 ZZ 倍 ATR 的之字线认「这一段跌」A（高点）→ B（低点）。
进场：从 B 反弹，最高价收回 A→B 的 RET 以上，且最高价碰到 50 日线下方 1 倍 ATR 以内（或颈线下方 1 倍 ATR 以内）；
      出一根收阴、收盘低于前一天最低价 → 收盘空。反弹已经越过 A 的不做。
止损：这次反弹的最高点 + 0.5 ATR。
止盈：到 B（前低）平一半；剩下的移动止盈 = 最近 10 天最高价（只往下挪），再不行最多拿 120 天。
晚期：进场时离 H 已经跌了 35% 以上 → 到 B 全平。
"""
import os, sys, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
E = ["QQQ","SPY","IWM","DIA","SMH","XLK","XLF","XLE","XLV","XLI","XLY","XLP","XLU","XLB"]; FEE = 0.0005


def 跑(TOPW=20, RET=0.382, ZZ=3.0, 要压力=True):
    rows = []
    for s in E:
        d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线", f"{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]
        k = (d.adjusted_close / d.close).to_numpy(float); o, h, l, c = d.open.to_numpy(float) * k, d.high.to_numpy(float) * k, d.low.to_numpy(float) * k, d.adjusted_close.to_numpy(float); idx = d.index; n = len(c)
        pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, abs(h - pc), abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14).mean().to_numpy()
        ma50 = pd.Series(c).rolling(50).mean().to_numpy(); ma200 = pd.Series(c).rolling(200).mean().to_numpy()
        # 大顶之后的状态
        大顶后 = np.zeros(n, bool); 颈 = np.full(n, np.nan); 顶价 = np.full(n, np.nan); on = False; H = nk = np.nan
        for i in range(260, n):
            if not on:
                w = c[i - 252:i]; Hh = w.max(); j = i - 1; gap = 0; cnt = 0; lo = np.inf
                while j >= max(0, i - 400) and gap <= 10:
                    if c[j] >= 0.9 * Hh: cnt += 1; gap = 0; lo = min(lo, c[j])
                    else: gap += 1
                    j -= 1
                if cnt >= TOPW * 5 and c[i] < lo and c[i - 1] >= lo * 0.97: on = True; H = Hh; nk = lo
            else:
                if c[i] > H * 0.97 or (ma50[i] > ma200[i] and c[i] > ma200[i]): on = False      # 回到顶部附近，或 50 日线重新站上 200 日线且收盘在 200 日线上 → 这一轮算走完
            if on: 大顶后[i] = True; 颈[i] = nk; 顶价[i] = H
        下跌 = (c < ma200) & (ma50 < ma200)
        # 之字线 + 进场
        dirn = 0; A = B = np.nan; ext_hi = h[260]; ext_lo = l[260]; bounce_hi = np.nan; busy_until = -1
        for i in range(261, n - 1):
            a = atr[i]
            if not a > 0: continue
            if dirn >= 0:
                if h[i] > ext_hi: ext_hi = h[i]
                if l[i] < ext_hi - ZZ * a: dirn = -1; A = ext_hi; ext_lo = l[i]
            if dirn < 0:
                if l[i] < ext_lo: ext_lo = l[i]; B = ext_lo; bounce_hi = np.nan
                if h[i] > ext_lo + 1.0 * a and not np.isnan(B): bounce_hi = h[i] if np.isnan(bounce_hi) else max(bounce_hi, h[i])
                if h[i] > A: dirn = 1; ext_hi = h[i]; continue
                if np.isnan(B) or np.isnan(bounce_hi) or i <= busy_until: continue
                leg = A - B
                if leg <= 0 or (bounce_hi - B) < RET * leg: continue
                近压力 = (bounce_hi >= ma50[i] - a) or (大顶后[i] and bounce_hi >= 颈[i] - a)
                if 要压力 and not 近压力: continue
                if not (c[i] < o[i] and c[i] < l[i - 1] and c[i] > B): continue
                En = c[i]; S = bounce_hi + 0.5 * a; risk = S - En
                if not risk > 0: continue
                Hh = 顶价[i] if 大顶后[i] else np.nanmax(c[max(0, i - 252):i]); 晚 = En < 0.65 * Hh
                rem = 1.0; got = 0.0; st = S; half = False; x = min(n - 1, i + 120)
                for j in range(i + 1, x + 1):
                    if h[j] >= st: got += rem * (En - max(o[j], st)) / risk; rem = 0; x = j; break
                    if not half and l[j] <= B:
                        px = min(o[j], B); f = 1.0 if 晚 else 0.5; got += f * (En - px) / risk; rem -= f; half = True
                        if rem <= 0: x = j; break
                    if half: st = min(st, np.max(h[max(i, j - 9):j + 1]))
                if rem > 0: got += rem * (En - c[x]) / risk
                busy_until = x
                rows.append(dict(票=s, 进场日=idx[i], 年=idx[i].year, 大顶后=bool(大顶后[i]), 下跌趋势=bool(下跌[i]), 晚期=bool(晚), 年线向下=bool(ma200[i] < ma200[i - 20]), 离顶跌了pct=round((1 - En / Hh) * 100, 1), R=got - 2 * FEE * En / risk,
                                 赚pct=(got * risk / En) * 100, 风险pct=risk / En * 100, 拿了几天=x - i))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
    def 报(D, 名):
        g = lambda x: pd.Series(dict(笔数=len(x), 每笔R=x.R.mean(), 赚钱占比=(x.R > 0).mean(), 利润因子=x.R[x.R > 0].sum() / max(1e-9, -x.R[x.R < 0].sum()), 每笔赚pct=x.赚pct.mean(), 合计R=x.R.sum()))
        print("=====", 名); print(D.groupby("大顶后").apply(g).round(2).to_string())
        print(D[~D.大顶后].groupby("下跌趋势").apply(g).round(2).to_string())
    D = 跑(); D.to_csv(os.path.join(OUT, "Lin做法_大顶后反弹空_主口径.csv"), index=False, encoding="utf-8-sig"); 报(D, "主口径：做顶≥20周、反弹收回≥0.382、之字线3ATR")
    T = D[D.大顶后]; print(T.groupby("年").R.agg(["size", "mean", "sum"]).round(2).T.to_string())
    print(T.groupby("晚期").R.agg(["size", "mean"]).round(2).to_string())
    print(T.groupby("票").R.agg(["size", "mean"]).round(2).T.to_string())
    for 名, kw in [("做顶≥15周", dict(TOPW=15)), ("做顶≥30周", dict(TOPW=30)), ("收回≥0.3", dict(RET=0.3)), ("收回≥0.5", dict(RET=0.5)), ("之字线2ATR", dict(ZZ=2.0)), ("之字线4ATR", dict(ZZ=4.0)), ("不要求到压力位", dict(要压力=False))]:
        报(跑(**kw), 名)
