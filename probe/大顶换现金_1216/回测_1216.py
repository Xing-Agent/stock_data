# -*- coding: utf-8 -*-
"""《1067》第 1 样：大顶换现金。信号全看 SPY（标普），收盘后算、第二天收盘成交；现金按 3 个月国债利率计息。
下单那一刻知道什么：当天及以前的 SPY 收盘、200 / 50 日线、流动性池宽度（2005 年起有）。"""
import pandas as pd, numpy as np, json, itertools, sys
P = pd.read_parquet("out/行情_1993_2021.parquet")
S = P.SPY.values; DATES = P.index
MA200 = P.SPY.rolling(200).mean().values
BR = P["宽度"].values  # 2005 年前是 nan
BRMAX = P["宽度"].rolling(60, min_periods=40).max().values
RATE = np.nan_to_num(P["利率"].values) / 100 / 252
HI = np.maximum.accumulate(S)

def 资产(name):
    if name == "SPY": return P.SPY.values
    if name == "QQQ": return P.QQQ.values
    r = 0.6 * P.SPY.pct_change().values + 0.4 * P.QQQ.pct_change().values  # 每天调回 60/40
    r[0] = 0; return np.cumprod(1 + np.nan_to_num(r))

def 跑(asset, i0, i1, cut=0.25, ext=0.10, nday=3, brd=10, mode="两批", buy=(0.10, 0.15, 0.20), b_days=10, b1="等跌破"):
    """返回逐日现金占比（相对原持仓的比例）和逐次事件。i0..i1 为下标（含）。"""
    out = np.zeros(i1 - i0 + 1); ev = []
    cash = 0.0; f1 = f2 = False; ref = None; bought = set(); broke = False; below = 0; above = 0; prehi = None; armed1 = True; armed2 = True
    pend = []  # 当天收盘定、第二天收盘做
    for t in range(i0, i1 + 1):
        k = t - i0
        for (kind, amt, why) in pend:  # 执行昨天定的
            if kind == "减":
                ref = S[t] if ref is None or cash == 0 else (ref * cash + S[t] * amt) / (cash + amt); cash += amt
            else:
                amt = min(amt, cash); cash -= amt
            ev.append(dict(日期=str(DATES[t].date()), 动作=kind, 比例=round(amt * 100, 1), 原比例=amt * 100, 原因=why, 当天SPY=round(S[t], 2), 资产价=None))
        pend = []
        if cash <= 1e-9 and (f1 or f2):  # 一轮结束
            cash = 0.0; f1 = f2 = False; ref = None; bought = set(); broke = False; prehi = None
        out[k] = cash
        if np.isnan(MA200[t]): continue
        c, m = S[t], MA200[t]
        below = below + 1 if c < m else 0; above = above + 1 if c > m else 0
        if c < m and not armed1 and cash <= 1e-9: armed1 = True
        if c > m and not armed2: armed2 = True   # 第二批：重新站上 200 日线以后，再跌破才算新的一次   # 第一批每个顶只做一次：跌回 200 日线下方、手上没现金了才重新上膛
        # 买回
        if cash > 0:
            if c < m: broke = True
            done = False
            for j, lv in enumerate(buy):
                if j not in bought and ref is not None and c <= ref * (1 - lv):
                    bought.add(j); pend.append(("买回", (cut / 3) if mode != "只看跌破" else cut / 3, "从减仓均价跌了 %d%%" % int(lv * 100))); done = True
            if not done:
                if broke and above >= b_days:
                    pend.append(("买回", 1.0, "站回 200 日线上方连续 %d 天" % b_days))
                elif b1 == "创新高" and (not broke) and prehi is not None and c > prehi and above >= b_days:
                    pend.append(("买回", 1.0, "没跌破 200 日线、收盘创新高"))
        # 减
        if mode == "两批" and not f1 and armed1:
            okb = True if np.isnan(BR[t]) else (BRMAX[t] - BR[t] >= brd)
            if c > m * (1 + ext) and okb:
                f1 = True; armed1 = False; prehi = HI[t] if prehi is None else prehi
                pend.append(("减", cut / 2, "高出 200 日线 %d%%以上%s" % (int(ext * 100), "" if np.isnan(BR[t]) else "、宽度从高点回落 %d 点" % brd)))
        if not f2 and armed2 and below >= nday:
            f2 = True; armed2 = False; broke = True; prehi = HI[t] if prehi is None else prehi
            amt = cut / 2 if mode == "两批" else cut
            pend.append(("减", amt, "收盘跌破 200 日线连续 %d 天" % nday))
    return out, ev

def 账户(asset_px, cashfrac, i0, i1):
    a = asset_px[i0:i1 + 1]; r = np.zeros(len(a)); r[1:] = a[1:] / a[:-1] - 1
    rc = RATE[i0:i1 + 1]; w = 1 - np.r_[0, cashfrac[:-1]]  # 昨天收盘的仓位吃今天的涨跌
    rr = w * r + (1 - w) * rc
    rr[0] = 0; return np.cumprod(1 + rr)

def 指标(eq, i0):
    d = DATES[i0:i0 + len(eq)]; n = len(eq) / 252
    ann = eq[-1] ** (1 / n) - 1
    pk = np.maximum.accumulate(eq); dd = eq / pk - 1; mdd = dd.min()
    # 最深亏损持续多久：从前高到收复（没收复算到期末），取最长的一段（交易日）
    longest = cur = 0
    for x in dd:
        cur = cur + 1 if x < 0 else 0; longest = max(longest, cur)
    s = pd.Series(eq, index=d); yr = s.resample("YE").last(); yr0 = pd.concat([pd.Series([1.0], index=[d[0]]), yr]); yrr = yr0.pct_change().dropna()
    return dict(年化=ann * 100, 最深亏损=mdd * 100, 最长水下天数=longest, 最差一年=yrr.min() * 100, 最差年份=int(yrr.idxmin().year))

PERIODS = {"1993–2021": ("1993-01-29", "2021-12-31"), "2000–2010": ("2000-01-03", "2010-12-31"), "2011–2021": ("2011-01-03", "2021-12-31")}
def idx(a, b): return int(np.searchsorted(DATES, pd.Timestamp(a))), int(np.searchsorted(DATES, pd.Timestamp(b), side="right") - 1)

def 案例金额(asset_px, ev, i0):
    """每笔减出去的钱，买回时资产涨跌多少：正 = 交了保险费（买回更贵），负 = 躲过的跌。"""
    lots = []; rows = []
    pos = {str(DATES[t].date()): t for t in range(i0, len(DATES))}
    for e in ev:
        t = pos[e["日期"]]; e["资产价"] = round(asset_px[t], 2)
        if e["动作"] == "减": lots.append([e["原比例"], asset_px[t], e["日期"]])
        else:
            amt = e["原比例"]
            while amt > 1e-6 and lots:
                take = min(amt, lots[0][0]); ch = asset_px[t] / lots[0][1] - 1
                rows.append(dict(减的日期=lots[0][2], 买回日期=e["日期"], 比例=round(take, 2), 资产涨跌=round(ch * 100, 1), 对账户=round(take * ch, 2)))
                lots[0][0] -= take; amt -= take
                if lots[0][0] <= 1e-6: lots.pop(0)
    for l in lots:
        if l[0] > 1e-6: rows.append(dict(减的日期=l[2], 买回日期="到期末还没买回", 比例=round(l[0], 2), 资产涨跌=None, 对账户=None))
    return rows

def 随机(asset_px, cashfrac, i0, i1, n=500, seed=0):
    rng = np.random.default_rng(seed); res = []
    for _ in range(n):
        sh = np.roll(cashfrac, rng.integers(1, len(cashfrac)))
        res.append(指标(账户(asset_px, sh, i0, i1), i0))
    return pd.DataFrame(res)

if __name__ == "__main__":
    rows = []; cases = {}
    grid = []
    for asset in ["SPY", "QQQ", "60/40"]:
        for mode in ["两批", "只看跌破"]:
            for cut in [0.20, 0.25, 0.30]:
                for ext in ([0.08, 0.10, 0.12] if mode == "两批" else [None]):
                    for nd in [1, 3, 5]:
                        for brd in ([5, 10, 15] if mode == "两批" else [None]):
                            for b1 in (["等跌破", "创新高"] if mode == "两批" else ["-"]):
                                grid.append((asset, mode, cut, ext, nd, brd, b1))
    for asset, mode, cut, ext, nd, brd, b1 in grid:
        apx = 资产(asset)
        for pn, (a, b) in PERIODS.items():
            if asset != "SPY" and pn == "1993–2021": continue
            i0, i1 = idx(a, b)
            cf, ev = 跑(asset, i0, i1, cut=cut, ext=ext or 0.10, nday=nd, brd=brd or 10, mode=mode, b1=b1 if b1 != "-" else "等跌破")
            eq = 账户(apx, cf, i0, i1); m = 指标(eq, i0); h = 指标(账户(apx, np.zeros_like(cf), i0, i1), i0)
            cs = 案例金额(apx, ev, i0)
            prem = [c for c in cs if c["资产涨跌"] is not None and c["资产涨跌"] > 0]; avo = [c for c in cs if c["资产涨跌"] is not None and c["资产涨跌"] <= 0]
            key = (asset, mode, cut, ext, nd, brd, b1, pn)
            r = dict(资产=asset, 做法=mode, 减几成=int(cut * 100), 高出200日线=None if ext is None else int(ext * 100), 跌破连续几天=nd, 宽度回落=brd, 第一批的钱=b1, 时间段=pn, **m,
                     拿着不动_年化=h["年化"], 拿着不动_最深亏损=h["最深亏损"], 拿着不动_最长水下=h["最长水下天数"], 拿着不动_最差一年=h["最差一年"],
                     减仓次数=sum(1 for e in ev if e["动作"] == "减"), 买回次数=sum(1 for e in ev if e["动作"] == "买回"),
                     平均现金占比=cf.mean() * 100, 交保险费次数=len(prem), 保险费合计=sum(c["对账户"] for c in prem), 躲过合计=-sum(c["对账户"] for c in avo))
            rows.append(r); cases[str(key)] = dict(事件=ev, 逐笔=cs)
    df = pd.DataFrame(rows); df.to_csv("out/全部组合_1216.csv", index=False, encoding="utf-8-sig")
    json.dump(cases, open("out/逐次事件_1216.json", "w"), ensure_ascii=False)
    print(len(df), "行")
