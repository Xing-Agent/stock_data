# -*- coding: utf-8 -*-
"""跑批-2 验《1073》：backtest_core（跑批-6）+ backtest_rules（跑批-5）。
做法：信号我用 pandas 另写一遍，买卖我另写一套逐笔模拟（不调他们的函数），三样都比：
  ① 信号日期一样不一样；② 同样的信号，逐笔进出日期、价、每笔赚亏一样不一样；③ 成绩（笔数、胜率、总收益、最深回撤、利润因子）一样不一样。
再加：同一输入连跑 3 遍是不是逐字相同；按规则名调和直接传日期调结果是不是一样。"""
import json, sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载, 原始, 复权表, 票
BC = 载("backtest_core"); BR = 载("backtest_rules")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
COST = 0.0005; START = "2012-01-01"


# ---------------- 我自己写的信号
def 事件(s):
    s = s.fillna(False).astype(bool); return s & ~s.shift(1, fill_value=False)


def 我的RSI(c, n):
    d = c.diff(); up = d.clip(lower=0); dn = (-d).clip(lower=0)
    au = up.iloc[1:].ewm(alpha=1 / n, adjust=False).mean(); ad = dn.iloc[1:].ewm(alpha=1 / n, adjust=False).mean()
    r = 100 - 100 / (1 + au / ad); r[ad == 0] = 100.0; r.iloc[:n - 1] = np.nan
    return r.reindex(c.index)


def 连(cond, n):
    run = cond.astype(int).groupby((~cond).cumsum()).cumsum(); return run == n


def 我的信号(df, rule):
    c, o, l = df.close, df.open, df.low
    if rule == "down_streak": return 连(c < c.shift(1), 3)
    if rule == "turtle_20": return 事件(c > c.shift(1).rolling(20).max())
    if rule == "above_ma": return 事件(c > c.rolling(50).mean())
    if rule == "rsi_below": return 事件(我的RSI(c, 14) < 30)
    if rule == "gap_down": return (o / c.shift(1) - 1) <= -0.03
    if rule == "td_setup9": return 连(c < c.shift(4), 9)
    if rule == "connors_rsi2": return 事件(我的RSI(c, 2) < 5) & (c > c.rolling(200).mean())
    if rule == "ma_cross_up": return 事件(c.rolling(50).mean() > c.rolling(200).mean())
    raise KeyError(rule)


# ---------------- 我自己写的逐笔模拟（一次一笔）
def 我跑(df, sig, ex, start=START):
    d = df.index.to_numpy(); O, H, L, C = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    pc = np.r_[C[0], C[:-1]]; tr = np.maximum(H - L, np.maximum(abs(H - pc), abs(L - pc)))
    atr = pd.Series(tr).rolling(14, min_periods=1).mean().to_numpy()
    ma = pd.Series(C).rolling(ex["exit_below_ma"]).mean().to_numpy() if "exit_below_ma" in ex else None
    i0 = int(np.searchsorted(d, start)); i1 = len(d) - 1
    S = [i for i in np.flatnonzero(sig.to_numpy()) if i0 <= i <= i1]
    trades = []; free = i0; skipped = 0
    for s in S:
        e = s + 1
        if e > i1: continue
        if e < free: skipped += 1; continue
        px = O[e]; a = atr[s]; stop = tgt = None
        if "stop_pct" in ex: stop = px * (1 - ex["stop_pct"] / 100)
        if "stop_atr" in ex: stop = max(stop, px - ex["stop_atr"] * a) if stop is not None else px - ex["stop_atr"] * a
        if "target_pct" in ex: tgt = px * (1 + ex["target_pct"] / 100)
        if "target_atr" in ex: tgt = min(tgt, px + ex["target_atr"] * a) if tgt is not None else px + ex["target_atr"] * a
        nd = [ex[k] for k in ("hold_days", "max_days") if k in ex]; last = e + min(nd) - 1 if nd else None
        out = None
        for k in range(e, i1 + 1):
            if k > e and stop is not None and O[k] <= stop: out = (k, O[k], "gap"); break
            if k > e and tgt is not None and O[k] >= tgt: out = (k, O[k], "gap"); break
            if stop is not None and L[k] <= stop: out = (k, stop, "close"); break
            if tgt is not None and H[k] >= tgt: out = (k, tgt, "close"); break
            if last is not None and k >= last: out = (k, C[k], "close"); break
            if ma is not None and not np.isnan(ma[k]) and C[k] < ma[k] and k + 1 <= i1: out = (k + 1, O[k + 1], "open"); break
        if out is None: out = (i1, C[i1], "end")
        trades.append(dict(信号日=d[s], 买入日=d[e], 买入价=px, 卖出日=d[out[0]], 卖出价=out[1], 赚亏=out[1] * (1 - COST) / (px * (1 + COST)) - 1, e=e, x=out[0], how=out[2]))
        free = out[0] if out[2] == "open" else out[0] + 1
    # 账户线
    eq = np.ones(i1 - i0 + 1); cash = 1.0; ti = 0; sh = 0.0
    tr_by_e = {t["e"]: t for t in trades}; cur = None
    for k in range(i0, i1 + 1):
        if cur is not None and cur["how"] == "open" and cur["x"] == k: cash = sh * cur["卖出价"] * (1 - COST); cur = None
        if cur is None and k in tr_by_e: cur = tr_by_e[k]; sh = cash / (cur["买入价"] * (1 + COST))
        if cur is not None and cur["how"] in ("close", "gap") and cur["x"] == k: cash = sh * cur["卖出价"] * (1 - COST); cur = None
        eq[k - i0] = cash if cur is None else sh * C[k]
    r = np.array([t["赚亏"] for t in trades]); peak = np.maximum.accumulate(eq)
    st = dict(笔数=len(r), 胜率=(r > 0).mean() if len(r) else None, 每笔平均=r.mean() if len(r) else None, 总收益=eq[-1] - 1, 最深回撤=(eq / peak - 1).min(),
              利润因子=r[r > 0].sum() / -r[r < 0].sum() if (r < 0).any() else None, 拿着时没算=skipped)
    return trades, st


设定 = [("down_streak", {}, {"hold_days": 5}), ("turtle_20", {}, {"stop_atr": 2, "max_days": 60}), ("above_ma", {"n": 50}, {"stop_pct": 8, "target_pct": 15, "max_days": 40}),
       ("rsi_below", {"period": 14, "level": 30}, {"exit_below_ma": 20, "stop_atr": 2}), ("gap_down", {"pct": 3}, {"hold_days": 10, "target_atr": 3}),
       ("td_setup9", {}, {}), ("connors_rsi2", {}, {"max_days": 10, "stop_pct": 5}), ("ma_cross_up", {"fast": 50, "slow": 200}, {"exit_below_ma": 50})]
行 = []; 不一样 = []
for s in 票:
    data = 原始(s); df = 复权表(s)
    bars_adj = [dict(date=i, **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}) for i, r in df.iterrows()]
    for rule, ra, ex in 设定:
        mine_sig = 我的信号(df, rule); their_sig = pd.Series(BR.signals(bars_adj, rule, **ra), index=df.index)
        sd = set(df.index[mine_sig.fillna(False).to_numpy(bool)]) ^ set(df.index[their_sig.to_numpy(bool)])
        p = dict(rule=rule, rule_args=ra, start=START, **ex)
        outs = [json.dumps(BC.main(data, p), ensure_ascii=False, sort_keys=True) for _ in range(3)]
        o = json.loads(outs[0]); same3 = len(set(outs)) == 1
        sig_dates = [x for x in df.index[mine_sig.fillna(False).to_numpy(bool)] if x >= START]
        o2 = BC.main(data, dict(signals=sig_dates, start=START, **ex))
        if "error" in o: 行.append(dict(票=s, 规则=rule, 错=o)); continue
        st = o["算出来的"]["成绩"]; my_tr, my = 我跑(df, mine_sig, ex if ex else {"hold_days": 20})
        their_tr = o2["算出来的"]["逐笔_最近30笔"]
        tr_ok = all(abs(a["买入价"] - b["买入价"]) < 0.006 and abs(a["卖出价"] - b["卖出价"]) < 0.006 and a["买入日"] == b["买入日"] and a["卖出日"] == b["卖出日"]
                    for a, b in zip(their_tr, my_tr[-len(their_tr):])) if their_tr else True
        s2 = o2["算出来的"]["成绩"]
        r = dict(票=s, 规则=rule, 出场=json.dumps(ex, ensure_ascii=False), 信号差几天=len(sd), 信号差的例子=sorted(sd)[:3],
                 连跑3遍逐字相同=same3, 规则名调和传日期调一样=json.dumps(st, sort_keys=True) == json.dumps(s2, sort_keys=True),
                 笔数_他=s2["笔数"], 笔数_我=my["笔数"], 胜率_他=s2["胜率"], 胜率_我=my["胜率"], 总收益_他=s2["总收益"], 总收益_我=my["总收益"],
                 回撤_他=s2["最深回撤"], 回撤_我=my["最深回撤"], 利润因子_他=s2["利润因子"], 利润因子_我=my["利润因子"], 逐笔对上=tr_ok,
                 没算_他=o2["算出来的"]["拿着时来的信号（没算）"], 没算_我=my["拿着时没算"])
        def eq(a, b): return (a is None and b is None) or (a is not None and b is not None and not isinstance(a, str) and abs(float(a) - float(b)) < 1e-4)
        r["成绩对上"] = all(eq(r[k + "_他"], r[k + "_我"]) for k in ("笔数", "胜率", "总收益", "回撤")) and (eq(r["利润因子_他"], r["利润因子_我"]) or r["利润因子_他"] == "没有亏的单子") and r["没算_他"] == r["没算_我"]
        行.append(r)
        if not (r["成绩对上"] and tr_ok and same3 and not sd): 不一样.append(r)
T = pd.DataFrame(行); T.to_csv(os.path.join(OUT, "回测_比对.csv"), index=False, encoding="utf-8-sig")
print(T[["票", "规则", "信号差几天", "连跑3遍逐字相同", "规则名调和传日期调一样", "逐笔对上", "成绩对上", "笔数_他", "笔数_我", "总收益_他", "总收益_我"]].to_string())
print("不一样的：", len(不一样))
for r in 不一样: print(r)
