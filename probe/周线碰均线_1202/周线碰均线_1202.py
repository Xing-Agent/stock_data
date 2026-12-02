# -*- coding: utf-8 -*-
"""《812》第四节第 4 条（主 chat 12-02 13:20 定照做）：周线均线「第几次碰」正式数一遍。引擎外，engine/ 不动。只读到 2021-12-31。

票：标普 500 指数、纳指综合（指数长历史），QQQ、SPY、DIA（1993 起），IWM、SMH 和 9 只行业 ETF（2003-09 起，复权）。
周线：日线按周五收周（W-FRI），开 = 那周第一天开盘，高 = 那周最高，低 = 那周最低，收 = 那周最后一天收盘。
均线：10 / 40 / 50 / 200 周收盘均线；周 ATR = 14 周真实波幅平均。
数法（照 Gemini，《812》）：
  上弦（准备好）：均线比 4 周前高（向上），且前 8 周收盘都在均线上方。
  第 1 次碰：上弦以后，周最低价 ≤ 均线 + 0.5×周 ATR。
  下一次：碰过以后，要先有满 3 周收盘高于均线 3% 以上（离开），之后再碰才算第 2、3、4… 次；没离开就再碰的，算同一次。
  跌穿：周收盘 < 均线 × 0.97。跌穿了这一轮就结束，次数清零，要重新上弦。
每一次碰报：哪周、第几次、碰那周收盘离均线多远、之后 4 / 13 / 26 周涨跌（从碰那周收盘算）、26 周内最深跌多少、26 周内跌穿没有（第几周）。
大熊市：碰那周落在 2000-03-24 ~ 2002-10-09 或 2007-10-09 ~ 2009-03-09（标普的顶和底）。其余算普通。
"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
票 = {"标普500指数": "market_ext_1105/指数长历史_1123/标普500指数_日线.csv", "纳指综合": "market_ext_1105/指数长历史_1123/纳斯达克综合指数_日线.csv",
      "QQQ": "market_ext_1105/指数ETF_1993起_1122/QQQ_日线_1993起.csv", "SPY": "market_ext_1105/指数ETF_1993起_1122/SPY_日线_1993起.csv",
      "DIA": "market_ext_1105/指数ETF_1993起_1122/DIA_日线_1993起.csv"}
for s in ["IWM", "SMH", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]:
    票[s] = f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"
熊 = [(pd.Timestamp("2000-03-24"), pd.Timestamp("2002-10-09")), (pd.Timestamp("2007-10-09"), pd.Timestamp("2009-03-09"))]


def 周线(f, 名):
    d = pd.read_csv(os.path.join(ROOT, f), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
    if 名 in ("标普500指数", "纳指综合"):
        d = d.loc["1962-01-01":] if 名 == "标普500指数" else d.loc["1984-10-11":]
        o, h, l, c = d.open, d.high, d.low, d.close
    else:
        k = d.adjusted_close / d.close; o, h, l, c = d.open * k, d.high * k, d.low * k, d.adjusted_close
    x = pd.DataFrame(dict(o=o, h=h, l=l, c=c)).dropna(subset=["c"])
    x["h"] = x.h.fillna(x.c); x["l"] = x.l.fillna(x.c)
    w = x.resample("W-FRI").agg(dict(o="first", h="max", l="min", c="last")).dropna(subset=["c"])
    pc = w.c.shift(1); tr = np.maximum(w.h - w.l, np.maximum((w.h - pc).abs(), (w.l - pc).abs()))
    w["atr"] = tr.rolling(14).mean()
    return w


rows = []
for 名, f in 票.items():
    w = 周线(f, 名); c = w.c.to_numpy(); l = w.l.to_numpy(); atr = w.atr.to_numpy(); idx = w.index; n = len(w)
    for N in (10, 40, 50, 200):
        ma = w.c.rolling(N).mean().to_numpy()
        状态 = "没上弦"; 次 = 0; 离开 = 0; 可再碰 = False
        for i in range(N + 8, n):
            if not (np.isfinite(ma[i]) and np.isfinite(atr[i])): continue
            if 状态 != "没上弦" and c[i] < ma[i] * 0.97:          # 跌穿，这一轮结束
                状态 = "没上弦"; 次 = 0; continue
            if 状态 == "没上弦":
                if ma[i] > ma[i - 4] and all(c[i - k] > ma[i - k] for k in range(1, 9)):
                    状态 = "上弦"; 次 = 0; 可再碰 = True; 离开 = 0
                else: continue
            # 离开计数
            if c[i] >= ma[i] * 1.03: 离开 += 1
            if 离开 >= 3: 可再碰 = True
            if l[i] <= ma[i] + 0.5 * atr[i]:
                if 可再碰:
                    次 += 1; 可再碰 = False; 离开 = 0
                    r = {}
                    for k in (4, 13, 26):
                        r[f"后{k}周pct"] = round((c[i + k] / c[i] - 1) * 100, 1) if i + k < n else np.nan
                    j2 = min(n - 1, i + 26)
                    r["26周内最深pct"] = round((l[i + 1:j2 + 1].min() / c[i] - 1) * 100, 1) if j2 > i else np.nan
                    穿 = np.flatnonzero(c[i + 1:j2 + 1] < ma[i + 1:j2 + 1] * 0.97)
                    r["26周内最低离均线pct"] = round(float(np.nanmin(l[i:j2 + 1] / ma[i:j2 + 1]) - 1) * 100, 1)
                    r["26周内跌穿"] = bool(len(穿)) if j2 - i >= 26 else (True if len(穿) else np.nan)
                    r["第几周跌穿"] = int(穿[0] + 1) if len(穿) else np.nan
                    rows.append(dict(票=名, 均线=f"{N}周", 周=idx[i].date(), 第几次=次, 收盘离均线pct=round((c[i] / ma[i] - 1) * 100, 1),
                                     最低离均线pct=round((l[i] / ma[i] - 1) * 100, 1),
                                     段="大熊市" if any(a <= idx[i] <= b for a, b in 熊) else "普通", **r))
                else:
                    离开 = 0 if c[i] < ma[i] * 1.03 else 离开
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "每一次碰.csv"), index=False, encoding="utf-8-sig")
T["次档"] = T.第几次.clip(upper=4).map({1: "第1次", 2: "第2次", 3: "第3次", 4: "第4次及以后"})
def 汇(x):
    return pd.Series(dict(次数=len(x), 后4周中位=x.后4周pct.median(), 后13周中位=x.后13周pct.median(), 后26周中位=x.后26周pct.median(),
                          后13周为正pct=round((x.后13周pct.dropna() > 0).mean() * 100) if x.后13周pct.notna().any() else np.nan,
                          二十六周内跌穿pct=round(x["26周内跌穿"].dropna().astype(float).mean() * 100) if x["26周内跌穿"].notna().any() else np.nan,
                          二十六周内最深中位=x["26周内最深pct"].median()))
S = T.groupby(["均线", "段", "次档"]).apply(汇).reset_index(); S.to_csv(os.path.join(OUT, "汇总_均线x段x第几次.csv"), index=False, encoding="utf-8-sig")
S2 = T[T.票.isin(["纳指综合", "标普500指数", "QQQ", "SPY", "SMH"])].groupby(["均线", "段", "次档"]).apply(汇).reset_index()
S2.to_csv(os.path.join(OUT, "汇总_五只主票.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(S2.to_string(index=False)); print(len(T))
