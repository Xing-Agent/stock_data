# -*- coding: utf-8 -*-
import warnings; warnings.filterwarnings("ignore")
"""《684》策略库去重（跑批-5 · 2026-12-09）：库里已有的回测结果，两两算重合，按《844》第四节 Gemini 给的线分三档合并。不用新数据、不重跑。

用到的结果（都是已入库的、手册重写《786》《788》用的那一套）：
  技术面 2005–2014：probe/补退市池_1129/out_新/（丁 11-29 补全池子，含退市股）；技-5 用 probe/手册重写_1206/out_2005到2014_技5不偷看/
  技术面 2015–2021：probe/手册重写_1206/out_2015到2021/；技-5 用 out_2015到2021_VCP不偷看/
  基本面 / 融合：probe/手册重写_1206/out_基本面融合_2009/（2009–2014）、out_基本面融合_2015/（2015–2021）
每条：日线_*.parquet（eq 净值、expo 仓位）+ 流水_*.csv（每笔的票、进出日期、盈亏）。
三样：① 每天收益两两相关（两条都有数的日子）；② 只看两条里至少一条有仓位（expo>0）的日子的相关；
      ③ 同时拿着同一只票的天数 ÷ 两条里任一条拿着这只票的天数（交集 ÷ 并集），按「票 × 交易日」数。
用法：python3 去重_1209.py     输出 out/
"""
import os, glob, re, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
M = os.path.join(ROOT, "probe/手册重写_1206")
源 = [  # (段, 目录, 文件前缀)
    ("一", os.path.join(ROOT, "probe/补退市池_1129/out_新"), "二"),
    ("一", os.path.join(M, "out_2005到2014_技5不偷看"), "二"),
    ("二", os.path.join(M, "out_2015到2021"), "一"),
    ("二", os.path.join(M, "out_2015到2021_VCP不偷看"), "一"),
    ("一", os.path.join(M, "out_基本面融合_2009"), None),
    ("二", os.path.join(M, "out_基本面融合_2015"), None),
]


def 读全部():
    D = {}   # 版本 -> {段: (日线 df, 流水 df)}
    for 段, d, pre in 源:
        for f in glob.glob(os.path.join(d, "日线_*.parquet")):
            nm = os.path.basename(f)[3:-8]
            if pre is not None:
                if not nm.startswith(pre + "_"): continue
                nm = nm[len(pre) + 1:]
            if nm == "buy_and_hold": continue
            lf = os.path.join(d, "流水_" + os.path.basename(f)[3:-8] + ".csv")
            if not os.path.exists(lf): continue
            D.setdefault(nm, {})[段] = (pd.read_parquet(f), pd.read_csv(lf, parse_dates=["entry_date", "exit_date"]))   # 后读到的（不偷看版）盖掉前面的
    return D


def 策略名(v):
    m = re.match(r"^(技-\d+|基-\d+|融-\d+)", v)
    if m: return m.group(1)
    if v.startswith("trend_following"): return "技-1"
    return v


def 代表(vs):
    """每条策略挑一个版本当代表：有 XING 调过的用它；没有就用「行业」；再没有用原著/唯一版本。基-7 两个版本取「三分之二」。"""
    for k in ("XING", "行业"):
        c = sorted([v for v in vs if k in v and "RSI2" not in v and "时间止损" not in v]) or sorted([v for v in vs if k in v])
        if c: return c[0]
    for v in sorted(vs, key=len):
        if "三分之二" in v or "五毛" not in v: return v
    return sorted(vs, key=len)[0]


def 成绩(eq, L):
    r = eq["eq"]; yrs = (r.index[-1] - r.index[0]).days / 365.25
    ann = (r.iloc[-1] / r.iloc[0]) ** (1 / yrs) - 1 if yrs > 0 else np.nan; dd = (r / r.cummax() - 1).min()
    p = L["net_pnl"]; g = p[p > 0].sum(); l_ = -p[p < 0].sum()
    return dict(年化pct=round(ann * 100, 2), 最深亏损pct=round(dd * 100, 1), 利润因子=round(g / l_, 2) if l_ > 0 else np.nan, 胜率pct=round((p > 0).mean() * 100, 1), 笔数=len(L),
                起=str(r.index[0].date()), 止=str(r.index[-1].date()))


def 持仓集(L, 日):
    """(票, 交易日序号) 的集合；进场那天到出场前一天算拿着（出场那天收盘前已卖）。"""
    pos = np.searchsorted(日, L["entry_date"].to_numpy()); pe = np.searchsorted(日, L["exit_date"].to_numpy())
    S = set()
    for s, a, b in zip(L["symbol"].to_numpy(), pos, pe):
        for k in range(a, max(b, a + 1)): S.add((s, k))
    return S


if __name__ == "__main__":
    D = 读全部(); print("版本", len(D))
    全日 = pd.DatetimeIndex(sorted(set().union(*[set(x[0].index) for v in D.values() for x in v.values()])))
    日 = 全日.to_numpy()
    R, E, 集, 笔, 表 = {}, {}, {}, {}, []
    for v, segs in sorted(D.items()):
        rs, es, ls = [], [], []
        for 段 in ("一", "二"):
            if 段 not in segs: continue
            eq, L = segs[段]; rs.append(eq["eq"].pct_change().iloc[1:]); es.append(eq["expo"].iloc[1:]); ls.append(L)
            表.append(dict(版本=v, 策略=策略名(v), 段=("2005-2014" if 段 == "一" else "2015-2021"), **成绩(eq, L)))
        R[v] = pd.concat(rs); E[v] = pd.concat(es); L = pd.concat(ls); 笔[v] = len(L); 集[v] = 持仓集(L, 日)
    # 标普每天涨跌（丁的两段面板里的 spyC），只用来另外算一列「去掉大盘以后的相关」，不参与合并
    sp = []
    for g in ("一", "二"):
        z = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{g}.npz"), allow_pickle=True)
        sp.append(pd.Series(z["spyC"].astype(float), index=pd.DatetimeIndex(z["idx"].astype("datetime64[D]"))).pct_change().iloc[1:])
    SPY = pd.concat(sp); SPY = SPY[~SPY.index.duplicated()]
    残 = {}
    for v in R:
        x = pd.concat([R[v], SPY], axis=1, keys=["r", "m"]).dropna(); b = np.cov(x.r, x.m)[0, 1] / x.m.var(); 残[v] = x.r - b * x.m
    成绩表 = pd.DataFrame(表); 成绩表.to_csv(os.path.join(OUT, "各版本两段成绩.csv"), index=False, encoding="utf-8-sig")
    策略 = {}
    for v in D: 策略.setdefault(策略名(v), []).append(v)
    代 = {s: 代表(vs) for s, vs in 策略.items()}
    json.dump(代, open(os.path.join(OUT, "每条策略的代表版本.json"), "w"), ensure_ascii=False, indent=1)

    def 两两(名单):
        rows = []
        for i, a in enumerate(名单):
            for b in 名单[i + 1:]:
                x = pd.concat([R[a], R[b], E[a], E[b]], axis=1, keys=["ra", "rb", "ea", "eb"]).dropna()
                c1 = x.ra.corr(x.rb) if len(x) > 60 else np.nan
                y = x[(x.ea > 0) | (x.eb > 0)]; c2 = y.ra.corr(y.rb) if len(y) > 60 else np.nan
                q = pd.concat([残[a], 残[b], E[a], E[b]], axis=1, keys=["ra", "rb", "ea", "eb"]).dropna(); q = q[(q.ea > 0) | (q.eb > 0)]
                c4 = q.ra.corr(q.rb) if len(q) > 60 else np.nan
                A, B = 集[a], 集[b]; inter = len(A & B); uni = len(A | B)
                rows.append({"甲": a, "乙": b, "一起的天数": len(x), "①全部日子相关": round(c1, 3), "②有仓位日子相关": round(c2, 3), "有仓位的天数": len(y), "附·去掉大盘以后有仓位日子相关": round(c4, 3),
                                 "③同时拿同一只票占并集pct": round(inter / uni * 100, 1) if uni else np.nan, "同时拿同一只票占少的那条pct": round(inter / min(len(A), len(B)) * 100, 1) if min(len(A), len(B)) else np.nan})
        return pd.DataFrame(rows)

    def 合并(P, 名单, c2, ov, c1=0.55):
        par = {v: v for v in 名单}
        def f(v):
            while par[v] != v: par[v] = par[par[v]]; v = par[v]
            return v
        for _, r in P.iterrows():
            if (r["②有仓位日子相关"] > c2) or (r["③同时拿同一只票占并集pct"] > ov and r["①全部日子相关"] > c1): par[f(r["甲"])] = f(r["乙"])
        g = {}
        for v in 名单: g.setdefault(f(v), []).append(v)
        return sorted([sorted(x) for x in g.values()], key=lambda x: (-len(x), x[0]))

    def 主成分(名单, 起):
        X = pd.concat([R[v] for v in 名单], axis=1, keys=名单); X = X[X.index >= 起].dropna()
        Z = (X - X.mean()) / X.std(); w = np.linalg.eigvalsh(np.corrcoef(Z.to_numpy().T))[::-1]; c = np.cumsum(w) / w.sum()
        return int(np.searchsorted(c, 0.8) + 1), len(X), [round(float(t), 3) for t in c[:10]]

    结果 = {}
    for 层, 名单 in (("每条策略一个代表", sorted(代.values(), key=lambda v: (策略名(v)[0], int(re.findall(r"\d+", 策略名(v))[0])))), ("全部版本", sorted(D))):
        P = 两两(名单); P.to_csv(os.path.join(OUT, f"两两_{层}.csv"), index=False, encoding="utf-8-sig")
        档 = {}
        for nm, c2, ov in (("紧（②>0.55 或 ③>40%且①>0.55）", 0.55, 40), ("中（②>0.65 或 ③>50%且①>0.55）", 0.65, 50), ("松（②>0.75 或 ③>60%且①>0.55）", 0.75, 60)):
            档[nm] = 合并(P, 名单, c2, ov)
        pc = {"2015-2021 全部": 主成分(名单, "2015-01-01"),
              "2009-2021（2009 年才有数的不算）": 主成分([v for v in 名单 if R[v].index[0] < pd.Timestamp("2010-01-01")], "2009-01-01"),
              "2005-2021（只有技术面，2005 年就有数的）": 主成分([v for v in 名单 if R[v].index[0] < pd.Timestamp("2006-01-01")], "2005-01-01")}
        结果[层] = dict(名单=名单, 笔数={v: 笔[v] for v in 名单}, 合并=档, 主成分=pc)
        print(层, len(名单), {k: len(x) for k, x in 档.items()}, {k: v[0] for k, v in pc.items()})
    json.dump(结果, open(os.path.join(OUT, "结果.json"), "w"), ensure_ascii=False, indent=1)
