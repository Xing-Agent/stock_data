# -*- coding: utf-8 -*-
"""《852》做空只留指数和行业 ETF，用 Gemini 给的打分表测 · 引擎外（engine/ 没动）· 美股只读到 2021-12-31。
ETF：SPY QQQ DIA（1993 起）、SOXX（2001 起）、IWM SMH XLB XLE XLF XLI XLK XLP XLU XLV XLY（2003-09 起）。日线，复权价。
打分表（Gemini）：
  必须 ① 标普（SPY）收在 200 日线下且 50 日线在 200 日线下（信号那天收盘判，第二天开盘进，不偷看）。
  必须 ② 收盘跌破前 20 天的最低价，且当天量 > 20 日均量 × 1.3。
  加分 a 过去 6 个月（126 天）涨幅在这批 ETF 里排最后 25%（当天有数的 ETF 一起排）。
  加分 b 跌破后 1~5 天里有反抽（收盘比前一天高），反抽最高没过跌破那天的开盘价，反抽那几天均量 < 20 日均量 × 0.7；
         反抽之后出现「收盘跌破前一天最低」= 反抽结束，下一天开盘空。
  加分 c 跌破前 120 天里最近一次「收盘创 60 日新高」那天，MACD 柱或 RSI(14) 没有同时创 60 日新高。
  加分 d 进场价往下 1.5 倍风险以内，没有 200 日线，也没有过去 120 天的成交密集区。
         ★我定的「成交密集区」：120 天的价格区间分 20 格，按每天收盘落在哪格把量加进去，量 ≥ 平均格的 1.5 倍的格算密集区（另试 1.25、2.0）。
  够 2 分做（另试 1、3 分，和只看两条必须有）。另补：只要 b（一律等反抽完再空）；c 改成 MACD 柱「和」RSI 都没创新高（★「或」太松，九成都满足）。
怎么进：跌破那天先打 a、c、d；分数已够 → 第二天开盘空；差 1 分 → 等 5 天看 b，b 成了就在反抽结束的第二天开盘空（d 按新进场价重算）。
止损 / 出场照《550》：止损 = 跌破前 20 天（含跌破那天）最高 + 0.3 ATR（★「照550」的对应写法；另试：跌破那天 / 反抽最高 + 0.3 ATR）；
  目标 3 倍风险；最多 60 天；收盘站回被跌破的那个「前 20 天最低」就走（= 550 的「站回颈线就走」，另试不加）。单边成本 0.05%；同一只 ETF 同时一笔。"""
import os, sys, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
C = mod("核心", os.path.join(ROOT, "probe/做空组合_甲_1128/组合核心_1128.py"))
封 = pd.Timestamp("2021-12-31")
名单 = ["SPY", "QQQ", "DIA", "SOXX", "IWM", "SMH", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]


def 日线(sym):
    def rd(f):
        y = pd.read_csv(f, parse_dates=["date"]).set_index("date").loc[:封]
        return pd.DataFrame({"open": y.open_adj, "high": y.high_adj, "low": y.low_adj, "close": y.close_adj, "volume": y.volume_adj}).dropna()
    if sym == "SOXX": return rd(os.path.join(ROOT, "market_ext_1105/SOXX_1123/日线/SOXX_日线.csv"))
    b = rd(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv"))
    if sym in ("SPY", "QQQ", "DIA"):
        a = rd(os.path.join(ROOT, f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv")); b = pd.concat([a, b[b.index > a.index[-1]]]).sort_index()
    return b[~b.index.duplicated()]


def rsi(c, n=14):
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def 有支撑(X, t, e, r, k密):
    lo = e - 1.5 * r; s200 = X.s200.iat[t]
    if lo <= s200 < e: return True
    w = X.iloc[max(0, t - 119):t + 1]; a, b = w.low.min(), w.high.max()
    if not b > a: return False
    edges = np.linspace(a, b, 21); bi = np.clip(np.searchsorted(edges, w.close.to_numpy(), side="right") - 1, 0, 19)
    vol = np.bincount(bi, weights=w.volume.to_numpy(), minlength=20); dense = np.where(vol >= k密 * vol.mean())[0]
    return any(edges[q] < e and edges[q + 1] > lo for q in dense)


def 跑(Xs, rank, spyreg, P):
    """P：门槛 K（None = 只看两条必须有）、计入哪些加分项、密集区倍数、止损法、颈线走。"""
    rows = []
    for sym, X in Xs.items():
        o, h, l, c, v, atr = (X[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume", "atr")); n = len(c); idx = X.index
        lo20 = pd.Series(l).rolling(20).min().shift(1).to_numpy(); v20 = pd.Series(v).rolling(20).mean().shift(1).to_numpy()
        hist = X["hist"].to_numpy(); rs = X["rsi"].to_numpy(); hi60c = pd.Series(c).rolling(60).max().to_numpy()
        hh60 = pd.Series(hist).rolling(60).max().to_numpy(); rr60 = pd.Series(rs).rolling(60).max().to_numpy()
        reg = spyreg.reindex(idx).fillna(False).to_numpy(bool); rk = rank[sym].reindex(idx).to_numpy()
        t = 220; 忙 = -1
        while t < n - 2:
            if t <= 忙 or not (reg[t] and c[t] < lo20[t] and v[t] > 1.3 * v20[t] and atr[t] > 0): t += 1; continue
            b = t; 颈 = lo20[b]
            a_ = bool(rk[b] <= 0.25) if not np.isnan(rk[b]) else False
            hs = [j for j in range(max(60, b - 120), b) if c[j] >= hi60c[j]]
            c_ = False
            if hs:
                j = hs[-1]; m1 = hist[j] < hh60[j] - 1e-12; m2 = rs[j] < rr60[j] - 1e-12
                c_ = bool((m1 and m2) if P.get("c且") else (m1 or m2))
            顶 = h[max(0, b - 20):b + 1].max()
            def 止(m, 抽高=None):
                if P["止损法"] == "区间顶": return 顶 + 0.3 * atr[m]
                return (抽高 if 抽高 is not None else h[b]) + 0.3 * atr[m]
            def 分(m, e, st, 加b):
                d_ = not 有支撑(X, m, e, st - e, P["密"]); items = {"a": a_, "b": 加b, "c": c_, "d": d_}
                return sum(items[k] for k in P["项"]), items
            K = P["K"]; 进 = None
            e = o[b + 1]; st = 止(b); s, it = 分(b, e, st, False)
            if (K is None or s >= K) and not P.get("等b"): 进 = (b + 1, e, st, it, "跌破就空")
            elif "b" in P["项"] and s + 1 >= K:
                up = None; 坏 = False
                for j in range(b + 1, min(n - 2, b + 6)):
                    if h[j] > o[b] or c[j] > 颈: 坏 = True; break
                    if up is None and c[j] > c[j - 1]: up = j
                    if up is not None and j > up and c[j] < l[j - 1]:
                        if v[up:j].mean() < 0.7 * v20[b]:
                            e = o[j + 1]; st = 止(j, h[up:j].max()); s2, it2 = 分(j, e, st, True)
                            if s2 >= K: 进 = (j + 1, e, st, it2, "反抽完再空")
                        break
            if 进 is None: t = b + 1; continue
            i0, e, st, it, how0 = 进
            if not (st > e): t = b + 1; continue
            R, jx, px, how = C.出场(o, h, l, c, i0, e, st, 3.0, 60, 颈 if P["颈"] else None)
            rows.append(dict(sym=sym, 跌破日=idx[b], t=idx[i0], 出=idx[jx], 进=e, 止损=st, R=R, pct=(e - px) / e * 100 - 0.1, 怎么走=how, 进法=how0,
                             风险ATR=(st - e) / atr[i0 - 1], 颈ATR=(颈 - e) / atr[i0 - 1] if P["颈"] else np.nan, **{f"加{k}": bool(x) for k, x in it.items()}))
            忙 = jx; t = jx + 1
    return pd.DataFrame(rows)


档位 = {"够2分（主）": dict(K=2), "够1分": dict(K=1), "够3分": dict(K=3), "只看两条必须有": dict(K=None),
        "只看必须有+排最后25%（a）": dict(K=1, 项="a"), "够2分·不算a": dict(K=2, 项="bcd"), "够1分·不算a": dict(K=1, 项="bcd"),
        "够2分·密集区1.25": dict(K=2, 密=1.25), "够2分·密集区2.0": dict(K=2, 密=2.0), "够2分·止损贴近": dict(K=2, 止损法="贴近"), "够2分·不加站回就走": dict(K=2, 颈=False),
        "只看两条必须有·止损贴近": dict(K=None, 止损法="贴近"), "只看两条必须有·不加站回就走": dict(K=None, 颈=False),
        "只看必须有+b（一律等反抽完再空）": dict(K=1, 项="b"), "够2分·c用「且」": dict(K=2, c且=True), "够2分·c用「且」·一律等反抽(b必须有)": dict(K=3, 项="abcd", c且=True, 等b=True),
        "只看必须有+b·止损贴近": dict(K=1, 项="b", 止损法="贴近")}
默认 = dict(K=2, 项="abcd", 密=1.5, 止损法="区间顶", 颈=True)

if __name__ == "__main__":
    Xs = {}
    for s in 名单:
        X = C.指标(日线(s)); X["rsi"] = rsi(X.close); Xs[s] = X
    spy = Xs["SPY"].close; s50, s200 = spy.rolling(50).mean(), spy.rolling(200).mean(); spyreg = (spy < s200) & (s50 < s200)
    r126 = pd.DataFrame({s: X.close / X.close.shift(126) - 1 for s, X in Xs.items()}); rank = r126.rank(axis=1, pct=True)
    rank[r126.notna().sum(axis=1) < 4] = np.nan                     # 当天能排的少于 4 只就不排
    json.dump({"坏点根数": C.坏点["根数"], "起": {s: str(X.index[0].date()) for s, X in Xs.items()}}, open(os.path.join(OUT, "数据.json"), "w"), ensure_ascii=False)
    for nm, P in 档位.items():
        T = 跑(Xs, rank, spyreg, {**默认, **P}); T.to_csv(os.path.join(OUT, f"逐笔_{nm}.csv"), index=False); print(nm, len(T), round(T.R.mean(), 3) if len(T) else None, flush=True)
    池 = {}; 池全 = {}
    for s, X in Xs.items():
        reg = spyreg.reindex(X.index).fillna(False).to_numpy(bool); ok = reg & (X.atr.to_numpy() > 0); ok[:220] = False; ok[-2:] = False
        all_ = (X.atr.to_numpy() > 0); all_[:220] = False; all_[-2:] = False
        arr = (X.open.to_numpy(float), X.high.to_numpy(float), X.low.to_numpy(float), X.close.to_numpy(float), X.atr.to_numpy(float))
        if ok.any(): 池[s] = arr + (np.where(ok)[0],)
        池全[s] = arr + (np.where(all_)[0],)
    pd.to_pickle({"大势向下": 池, "任何日子": 池全, "SPY": spy, "idx": {s: X.index for s, X in Xs.items()}}, os.path.join(OUT, "池.pkl")); print("DONE")
