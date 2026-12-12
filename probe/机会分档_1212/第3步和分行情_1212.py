# -*- coding: utf-8 -*-
"""《1133》两件事（预备-组合 · 2026-12-12）

一、《1045》第 3 步：同一批标签，在另外两种打法上分不分得出好坏。
    · 温斯坦（技-3 原著逐笔，预备-盯盘借的；R = 扣成本的 R）；
    · 融-1 回调类（跑批-5 借的「加 2 倍 ATR 止损、每笔亏 1%、最多 10 只」那一档，只有这一档有真止损和 R）；
    · 默认做法（《1129》那批）一起放进来对照。
    标签只用三样能通用的（b 区间长度、f 碰顶次数是箱体突破才有的，另两种打法没有箱顶，不做）：
      a 大周期共振（同《1129》：50 日线、30 周线都在下方且向上，SPY 在 200 日线上）；
      c 这只票有多强：信号日前一天、126 天涨幅（剔最近 5 天）在流动性池（真实收盘价 ≥ 5 美元、20 天日均成交额 ≥ 1,000 万美元）里的排名，
        前 20% / 20~50% / 50% 以后（相邻 10/40、30/60）；默认做法照《1129》用「强_老」前 5/10/20%；
      d 前一段走得强不强（同《1129》，key_levels.py 的写法）：>7.2 / 4.6~7.2 / <4.6 倍 ATR（相邻 6.5/4.0、8.0/5.2）；
      e 信号日的量 ÷ 前 50 天均量：<1.5 / 1.5~3 / ≥3（相邻 1.4/2.5、1.7/3.5）。
    好坏方向事先定：a 共振好、c 越强越好、d 越强越好；e 温斯坦和默认做法量越大越好，**融-1 是回调买，量越小越好**（安静的回调）。
二、Lin 12-12 的新规矩：按「这只票当时自己的行情」分三组再报一遍（信号日前一天的周收盘：在 30 周线上且 30 周线比 4 周前高 = 涨；
    在下方且向下 = 跌；其余 = 横盘）。分组以后在每一组里照样和「标签随机打乱 500 次」比。
    《1130》（默认做法上的加减仓）也按这三组拆开：每一笔「这一版比不加不减多赚多少 R」，各组平均，和「行情标签随机打乱 500 次」比。
只用 2021-12-31 以前的数。
用法：python3 第3步和分行情_1212.py     输出 out/第3步_标签.parquet、out/第3步_检验.csv、out/加减仓_按行情.csv
"""
import os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
CACHE2 = os.environ.get("XING_CACHE2", "/tmp/w2"); sys.path.insert(0, HERE)
from 打标签_1212 import SPY线, 段幅
sp = importlib.util.spec_from_file_location("jj", os.path.join(HERE, "加减仓_1212.py")); JJ = importlib.util.module_from_spec(sp); sp.loader.exec_module(JJ)
止 = pd.Timestamp("2021-12-31")


def 读单子():
    借 = os.path.join(ROOT, "probe/手册补档_1211/预备-盯盘/借给预备-组合_1212")
    L = []
    for 段 in ("2005-2014", "2015-2021"):
        x = pd.read_csv(os.path.join(借, f"逐笔_技-3-原著_{段}.csv"))
        L.append(pd.DataFrame(dict(打法="温斯坦", 段=段, 票=x.票, 信号日=pd.to_datetime(x.信号日), R=x.R_扣成本)))
    y = pd.read_csv(os.path.join(ROOT, "probe/融合派_1211/out/融1_逐笔.csv"))
    y = y[y.档.str.startswith("加 2 倍 ATR 止损")]
    L.append(pd.DataFrame(dict(打法="融-1 回调", 段=y.段, 票=y.票, 信号日=pd.to_datetime(y.信号日), R=y.R)))
    T = pd.concat(L, ignore_index=True)
    return T[(T.信号日 <= 止) & T.R.notna()].reset_index(drop=True)


def 打标签(T):
    spy = SPY线(); rows = []
    for k, 段 in (("一", "2005-2014"), ("二", "2015-2021")):
        D = pd.read_parquet(os.path.join(CACHE2, f"日线_{k}.parquet"))
        C = D.pivot(index="date", columns="symbol", values="close").sort_index(); V = D.pivot(index="date", columns="symbol", values="volume").reindex_like(C)
        CR = D.pivot(index="date", columns="symbol", values="close_raw").reindex_like(C).ffill(); Cf = C.ffill()
        adv = (C * V).rolling(20, min_periods=15).mean(); r126 = Cf.shift(5) / Cf.shift(131) - 1
        ok = (CR >= 5) & (adv >= 1e7) & r126.notna()
        rk = r126.where(ok).rank(axis=1, ascending=False, pct=True)             # 越小越强
        G = {s: g.set_index("date").sort_index() for s, g in D[D.symbol.isin(set(T.票))].groupby("symbol")}
        del D
        TT = T[T.段 == 段]
        for r in TT.itertuples():
            out = dict(idx=r.Index); g = G.get(r.票)
            if g is None or r.信号日 not in g.index: rows.append(out); continue
            prev = C.index[C.index < r.信号日]
            out["强排名"] = rk.at[prev[-1], r.票] if len(prev) and r.票 in rk.columns else np.nan
            g = g.loc[:r.信号日]; h, l, c, v = (g[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
            ma50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
            wk = g.close.resample("W-FRI").last().dropna(); w30 = wk.rolling(30, min_periods=30).mean().to_numpy()
            if len(c) > 60 and np.isfinite(ma50[-11]) and len(w30) > 35 and np.isfinite(w30[-5]):
                out["票共振"] = bool(c[-1] > ma50[-1] and ma50[-1] > ma50[-11] and wk.iloc[-1] > w30[-1] and w30[-1] > w30[-5])
            sp_ = spy.reindex([r.信号日]).iloc[0]; out["标普上200"] = bool(sp_.上200) if pd.notna(sp_.上200) else np.nan
            out["段幅ATR"] = 段幅(h[-300:], l[-300:], c[-300:])
            va = np.nanmean(v[-51:-1]) if len(v) >= 51 else np.nan; out["量比"] = v[-1] / va if va and np.isfinite(va) and va > 0 else np.nan
            wk2 = wk.iloc[:-1] if len(wk) and wk.index[-1] >= r.信号日 else wk      # 信号日前一天为止的周线
            w = wk2.rolling(30, min_periods=30).mean()
            if len(w.dropna()) >= 5:
                up = wk2.iloc[-1] > w.iloc[-1]; rise = w.iloc[-1] > w.iloc[-5]
                out["行情"] = "涨" if up and rise else ("跌" if (not up) and (not rise) else "横盘")
            rows.append(out)
        print(段, "标签完", flush=True); del C, V, CR, Cf, adv, r126, rk
    X = pd.DataFrame(rows).set_index("idx"); return T.join(X)


def 默认做法行情(L):
    """给《1129》默认做法那批单子补「行情」。"""
    out = []
    for k, 段 in (("一", "2005-2014"), ("二", "2015-2021")):
        D = pd.read_parquet(os.path.join(CACHE2, f"日线_{k}.parquet"), columns=["symbol", "date", "close"])
        G = {s: g.set_index("date").close.sort_index() for s, g in D[D.symbol.isin(set(L.票))].groupby("symbol")}
        for i, r in L[L.段 == 段].iterrows():
            c = G.get(r.票)
            if c is None: out.append((i, None)); continue
            wk = c.loc[:pd.Timestamp(r.信号日) - pd.Timedelta(days=1)].resample("W-FRI").last().dropna(); w = wk.rolling(30, min_periods=30).mean()
            if len(w.dropna()) < 5: out.append((i, None)); continue
            up = wk.iloc[-1] > w.iloc[-1]; rise = w.iloc[-1] > w.iloc[-5]
            out.append((i, "涨" if up and rise else ("跌" if (not up) and (not rise) else "横盘")))
    return pd.Series(dict(out))


def cut(s, edges, names):
    return pd.cut(s, [-np.inf] + edges + [np.inf], right=False, labels=names).astype(object).where(s.notna())


def 检验(X, 打法, rng):
    X = X.copy(); tests = []
    X["a"] = np.where(X.票共振.isna(), None, np.where((X.票共振 == True) & (X.标普上200 == True), "是", "否"))
    标 = {"a 共振": ("a", "是", "否")}
    if 打法 == "默认做法":
        for nm, e in (("主 5/10/20", [0.05, 0.10]), ("4/8/20", [0.04, 0.08]), ("6/12/20", [0.06, 0.12])):
            X[f"c{nm}"] = cut(X.强, e, ["强", "中", "弱"]); 标[f"c 强弱 {nm}"] = (f"c{nm}", "强", "弱")
    else:
        for nm, e in (("主 20/50", [0.20, 0.50]), ("10/40", [0.10, 0.40]), ("30/60", [0.30, 0.60])):
            X[f"c{nm}"] = cut(X.强排名, e, ["强", "中", "弱"]); 标[f"c 强弱 {nm}"] = (f"c{nm}", "强", "弱")
    for nm, e in (("主 4.6/7.2", [4.6, 7.2]), ("4.0/6.5", [4.0, 6.5]), ("5.2/8.0", [5.2, 8.0])):
        X[f"d{nm}"] = cut(X.段幅ATR, e, ["弱", "中", "强"]); 标[f"d 前一段 {nm}"] = (f"d{nm}", "强", "弱")
    for nm, e in (("主 1.5/3", [1.5, 3.0]), ("1.4/2.5", [1.4, 2.5]), ("1.7/3.5", [1.7, 3.5])):
        X[f"e{nm}"] = cut(X.量比, e, ["小", "中", "大"])
        标[f"e 信号日的量 {nm}"] = (f"e{nm}", "小", "大") if 打法.startswith("融-1") else (f"e{nm}", "大", "小")
    for nm, (col, 好, 差) in 标.items():
        for 段, g0 in X.groupby("段"):
            for 组 in ("全部", "涨", "横盘", "跌"):
                g = g0 if 组 == "全部" else g0[g0.行情 == 组]
                g = g[g[col].notna()]; R = g.R.to_numpy(float); lab = g[col].to_numpy()
                nh, nl = int((lab == 好).sum()), int((lab == 差).sum())
                row = dict(打法=打法, 标签=nm, 段=段, 行情=组, 好档=好, 差档=差, 好档笔数=nh, 差档笔数=nl)
                if nh >= 5 and nl >= 5:
                    真 = R[lab == 好].mean() - R[lab == 差].mean()
                    sim = np.array([(lambda p: R[p == 好].mean() - R[p == 差].mean())(rng.permutation(lab)) for _ in range(500)])
                    row.update(好档每笔R=R[lab == 好].mean(), 差档每笔R=R[lab == 差].mean(), 差=真, 分位=(sim < 真).mean() * 100)
                tests.append(row)
    return pd.DataFrame(tests)


def 加减仓按行情(L, rng):
    """《1130》几版，每一笔比「不加不减」多赚多少 R，按行情分组。"""
    行情 = L.set_index(["票", "信号日"]).行情
    rows = []
    for 段 in "一二":
        P = JJ.V2.备(段); tr = P["tr"]; T = P["T"]; G = JJ.日线(段); di = {d: i for i, d in enumerate(P["days"])}; syms = T["票"].to_numpy()
        lab = np.array([行情.get((s, d), None) for s, d in zip(T.票, T.信号日)], dtype=object)
        base = np.array([JJ.腿R(JJ.基本腿(tr, k), tr["ep"][k] - tr["sp"][k]) for k in range(P["n"])])
        版 = {"5a 到 1.5 倍后再加·递减": lambda k, g: JJ.加仓(tr, k, g, di, 1.5, [0.5, 0.25])[0],
             "5a 到 1.5 倍后再加·一样多": lambda k, g: JJ.加仓(tr, k, g, di, 1.5, [1.0, 1.0])[0],
             "5a 到 1 倍后再加·递减": lambda k, g: JJ.加仓(tr, k, g, di, 1.0, [0.5, 0.25])[0],
             "5b 10 天没到 0.5 倍减一半": lambda k, g: JJ.减仓_N天(tr, k, g, di, 10),
             "5b 黄灯减一半红灯清": lambda k, g: JJ.灯(tr, k, g, di)}
        for nm, fn in 版.items():
            rr = np.array([JJ.腿R(fn(k, G[syms[k]]) if syms[k] in G else JJ.基本腿(tr, k), tr["ep"][k] - tr["sp"][k]) for k in range(P["n"])])
            d = rr - base
            for 组 in ("全部", "涨", "横盘", "跌"):
                m = np.ones(len(d), bool) if 组 == "全部" else (lab == 组)
                row = dict(段=JJ.V2.段名[段], 版本=nm, 行情=组, 笔数=int(m.sum()), 每笔多赚R=d[m].mean() if m.any() else np.nan,
                           变好的笔数=int((d[m] > 1e-9).sum()), 变差的笔数=int((d[m] < -1e-9).sum()))
                if 组 != "全部" and m.sum() >= 5:
                    sim = np.array([d[rng.permutation(lab) == 组].mean() for _ in range(500)]); row["分位"] = (sim < d[m].mean()).mean() * 100
                rows.append(row)
        # Gemini A 档（共振）每笔 R 和 B 档比，按行情
        Lb = pd.read_parquet(os.path.join(OUT, "标签.parquet"))
        A = T.merge(Lb[["票", "信号日", "票共振"]], on=["票", "信号日"], how="left")["票共振"].to_numpy()
        isA = np.array([x is True or x == True for x in A]); 有 = np.array([x is not None and x == x for x in A])
        for 组 in ("全部", "涨", "横盘", "跌"):
            m = 有 & (np.ones(len(lab), bool) if 组 == "全部" else (lab == 组))
            a, b = tr["R"][m & isA], tr["R"][m & ~isA]
            row = dict(段=JJ.V2.段名[段], 版本="Gemini A 档（共振）每笔 R − B 档", 行情=组, 笔数=int(m.sum()), A笔数=len(a), B笔数=len(b))
            if len(a) >= 5 and len(b) >= 5:
                row["每笔多赚R"] = a.mean() - b.mean()
                lab2 = np.where(isA, "A", "B")[m]; RR = tr["R"][m]
                sim = np.array([(lambda p: RR[p == "A"].mean() - RR[p == "B"].mean())(rng.permutation(lab2)) for _ in range(500)])
                row["分位"] = (sim < row["每笔多赚R"]).mean() * 100
            rows.append(row)
        print("加减仓按行情", 段, "完", flush=True)
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(1213)
    T = 读单子(); X = 打标签(T); X.to_parquet(os.path.join(OUT, "第3步_标签.parquet"))
    L = pd.read_parquet(os.path.join(OUT, "标签.parquet")); L["行情"] = 默认做法行情(L)
    L["强"] = L["强"]; L["票共振"] = L["票共振"]
    tests = [检验(L.rename(columns={}), "默认做法", rng)]
    for 法, g in X.groupby("打法"): tests.append(检验(g, 法, rng))
    B = pd.concat(tests, ignore_index=True); B.to_csv(os.path.join(OUT, "第3步_检验.csv"), index=False, encoding="utf-8-sig")
    J = 加减仓按行情(L, rng); J.to_csv(os.path.join(OUT, "加减仓_按行情.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    W = B[B.行情 == "全部"].pivot_table(index=["打法", "标签"], columns="段", values=["差", "分位"])
    print(W.round(2).to_string()); print(J.round(3).to_string())


if __name__ == "__main__":
    main()
