# -*- coding: utf-8 -*-
"""跑批-2 独立验《1134》大顶换现金。不看 probe/大顶换现金_1216 的脚本，只照《1134》第一、二节的文字自己写。
只验默认档（减 25%＝两批各 12.5%；高出 200 日线 10%；宽度从 60 天高点回落 10 点；跌破连续 3 天），SPY、QQQ，2000–2010、2011–2021，三种做法。数据只读到 2021-12-31。

我的读法（《1134》没写死的地方，都是我定的，报告里逐条列）：
 a 价：Yahoo 复权收盘到 2003-09-09，之后按 Polygon 复权收盘逐日涨跌接上（接缝那天 = Polygon 收盘 ÷ Yahoo 前一天收盘）。信号、收益都用这条线。
 b 宽度：数_一.npz（到 2014-12-31）、数_二.npz（2015 起）里池子 M 的票，收盘 > 自己 50 日均线的占比；60 天高点含当天；2005 年以前不看宽度。
 c 跌破 = 连续 3 天收盘在 200 日线下；第 3 天定、第二天收盘成交。站回 = 跌破以后连续 10 天收在线上，全部买回。
 d 跌了买回：减仓均价按减下来的钱加权；−10/−15/−20% 各买回「减下来的钱合计」的三分之一，同一天跨几档一起买，每档算一次买回。
 e 两批·甲：第一批的钱在跌破之前不动（两条路都不走）；乙：跌破之前，收盘不低于第一批减仓那天以前的最高价、而且已连续 10 天在 200 日线上方，就全部买回。
 f 每个顶只减一次：第一批亮过以后，要等（亮过以后出现过收盘在 200 日线下方）而且减下来的钱全部买回，才能再亮；跌破减仓要等收盘重新站上 200 日线（任意一天），再跌破才算新的一次。
 g 两批各减当时账户总值的 12.5%；只看跌破一次减 25%（不够就减到 0）。
 h 现金：DGS3MO ÷ 100 ÷ 252 每个交易日计息，缺的日子用前一个。
 i 每段从满仓、没有挂着的事开始；200 日线、宽度用之前的数热好。年化 = (终值/起值)^(365.25/日历天数) − 1。
"""
import os, sys, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def 复权线(sym):
    y = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv"), parse_dates=["date"]).set_index("date")
    p = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv"), parse_dates=["date"]).set_index("date")
    p = p[p.index > y.index[-1]]
    r = p.adjusted_close.pct_change(); r.iloc[0] = p.close.iloc[0] / y.close.iloc[-1] - 1
    s = pd.concat([y.adjusted_close, y.adjusted_close.iloc[-1] * (1 + r).cumprod()])
    return s.loc[:"2021-12-31"], float(r.iloc[0])


def 宽度():
    out = []
    for 段, lo, hi in (("一", None, "2014-12-31"), ("二", "2015-01-01", None)):
        z = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{段}.npz"), allow_pickle=True)
        C = pd.DataFrame(z["C"], index=pd.to_datetime([str(x)[:10] for x in z["idx"]])); M = pd.DataFrame(z["M"], index=C.index).astype(bool)
        ma = C.rolling(50, min_periods=50).mean(); ok = (C >= 5) & ma.notna() & C.notna()   # 《1134》第六节：收盘价 ≥ $5 的票
        out.append((((C > ma) & ok).sum(1) / ok.sum(1) * 100).loc[lo:hi])
    b = pd.concat(out); return b[b.index >= "2005-01-01"]


def 跑(spy, hold_px, rate, breadth, start, end, 做法, 重亮="文字", 甲跌了也买=False):
    days = spy.loc[start:end].index
    ma = spy.rolling(200).mean().reindex(days); s_ = spy.reindex(days)
    br = breadth.reindex(days); bmax = breadth.rolling(60, min_periods=1).max().reindex(days)
    ret = hold_px.pct_change().reindex(days); rt = rate.reindex(days, method="ffill")
    hold, cash = 1.0, 0.0
    lots = []; tiers = set(); broke = False
    b1_armed, b1_below_seen, b2_armed = True, False, True
    run_b = run_a = 0; above_seen = True; b2_was_bought = False
    pend = []; ev = []; eq = []; ncut = nbuy = 0; cash_days = 0
    for i, d in enumerate(days):
        if i:
            hold *= 1 + ret.iloc[i]; cash *= 1 + rt.iloc[i] / 100 / 252
        for kind, info in pend:      # 昨天定的单，今天收盘成交
            tot = hold + cash
            if kind == "cut":
                amt = min(info["frac"] * tot, hold); hold -= amt; cash += amt
                lots.append(dict(amt=amt, px=s_.iloc[i], batch=info["batch"], date=d)); ncut += 1; ev.append([str(d.date()), "减", info["batch"], round(amt / tot, 4)])
            else:
                amt = cash if info["amt"] is None else min(cash, info["amt"])
                cash -= amt; hold += amt; nbuy += info.get("n", 1); ev.append([str(d.date()), "买回", info["why"], round(amt / (hold + cash), 4)])
                if cash < 1e-12: cash = 0.0; b2_was_bought = True
        pend = []
        if lots and cash == 0.0: lots = []; tiers = set(); broke = False
        eq.append(hold + cash); cash_days += cash / (hold + cash)
        s, m = s_.iloc[i], ma.iloc[i]
        run_b = run_b + 1 if s < m else 0; run_a = run_a + 1 if s > m else 0
        if s < m: b1_below_seen = True
        if s > m: above_seen = True
        blots = [l for l in lots if l["batch"] != "第一批"]
        if 重亮 == "文字": b2_armed = above_seen and not blots and not any(k == "cut" for k, _ in pend)
        else: b2_armed = (not blots) and not any(k == "cut" for k, _ in pend) and (above_seen or b2_was_bought)
        if i == len(days) - 1: break
        # 跌破
        if run_b == 3: broke = True
        if (run_b == 3 if 重亮 == "文字" else run_b >= 3) and b2_armed:
            b2_armed = False; broke = True; above_seen = False; b2_was_bought = False
            pend.append(("cut", dict(frac=0.25 if 做法 == "只看跌破" else 0.125, batch="跌破" if 做法 == "只看跌破" else "第二批")))
        # 第一批
        if 做法 != "只看跌破":
            if not b1_armed and b1_below_seen and not lots and not any(k == "cut" for k, _ in pend): b1_armed = True
            if b1_armed and s > 1.10 * m and (np.isnan(br.iloc[i]) or bmax.iloc[i] - br.iloc[i] >= 10):
                pend.append(("cut", dict(frac=0.125, batch="第一批"))); b1_armed = False; b1_below_seen = False
        # 买回（只管今天以前已经成交的减仓）
        if lots and cash > 0:
            only_b1 = not broke
            if only_b1 and 甲跌了也买 and 做法 == "两批等跌破":
                avg = sum(l["amt"] * l["px"] for l in lots) / sum(l["amt"] for l in lots); total = sum(l["amt"] for l in lots)
                new = [t for t in (0.10, 0.15, 0.20) if s <= avg * (1 - t) and t not in tiers]
                if new:
                    tiers |= set(new); pend.append(("buy", dict(amt=None if len(tiers) == 3 else total / 3 * len(new), why="跌" + "/".join(f"{int(t*100)}%" for t in new), n=len(new))))
                continue
            if only_b1:
                if 做法 == "两批创新高买回":
                    peak = spy.loc[:lots[0]["date"]].iloc[:-1].max()
                    if s >= peak and run_a >= 10: pend.append(("buy", dict(amt=None, why="创新高")))
                continue
            if run_a >= 10:
                pend.append(("buy", dict(amt=None, why="站回"))); continue
            avg = sum(l["amt"] * l["px"] for l in lots) / sum(l["amt"] for l in lots); total = sum(l["amt"] for l in lots)
            new = [t for t in (0.10, 0.15, 0.20) if s <= avg * (1 - t) and t not in tiers]
            if new:
                tiers |= set(new)
                pend.append(("buy", dict(amt=None if len(tiers) == 3 else total / 3 * len(new), why="跌" + "/".join(f"{int(t*100)}%" for t in new), n=len(new))))
    e = pd.Series(eq, index=days)
    yrs = (days[-1] - days[0]).days / 365.25
    return dict(年化=(e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1, 最深亏损=(e / e.cummax() - 1).min(), 减=ncut, 买回=nbuy, 平均放现金=cash_days / len(days)), ev


if __name__ == "__main__":
    spy, seam_s = 复权线("SPY"); qqq, seam_q = 复权线("QQQ")
    rate = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/DGS3MO.csv"), parse_dates=["observation_date"]).set_index("observation_date").DGS3MO
    rate = pd.to_numeric(rate, errors="coerce").reindex(spy.index.union(rate.index)).ffill().reindex(spy.index)
    B = 宽度()
    print("接缝那天涨跌 SPY %.2f%% QQQ %.2f%%；宽度 %s 起，平均 %.1f%%" % (seam_s * 100, seam_q * 100, B.index[0].date(), B.mean()))
    rows = []; allev = {}
    for 名, px in (("SPY", spy), ("QQQ", qqq)):
        for a, b in (("2000-01-01", "2010-12-31"), ("2011-01-01", "2021-12-31")):
            base = 跑(spy, px, rate * 0, B, a, b, "原样")[0] if False else None
            days = px.loc[a:b]; yrs = (days.index[-1] - days.index[0]).days / 365.25
            rows.append(dict(持仓=名, 时间段=f"{a[:4]}–{b[:4]}", 做法="原样拿着", 年化=(days.iloc[-1] / days.iloc[0]) ** (1 / yrs) - 1, 最深亏损=(days / days.cummax() - 1).min(), 减=0, 买回=0, 平均放现金=0))
            for 读法, 重亮, 甲 in (("照字面", "文字", False), ("照他的两处读法", "买回就重新算", True)):
                for 做法 in ("两批等跌破", "两批创新高买回", "只看跌破"):
                    r, ev = 跑(spy, px, rate, B, a, b, 做法, 重亮, 甲); rows.append(dict(持仓=名, 时间段=f"{a[:4]}–{b[:4]}", 做法=做法, 读法=读法, **r)); allev[f"{名}_{a[:4]}_{做法}_{读法}"] = ev
    T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "我的数.csv"), index=False, encoding="utf-8-sig")
    json.dump(allev, open(os.path.join(HERE, "我的事件.json"), "w"), ensure_ascii=False, indent=0)
    pd.set_option("display.width", 200); print(T.round(4).to_string())
