# -*- coding: utf-8 -*-
"""把 out/单子_*.parquet 出成表：两段按平仓日分（2005–2014 / 2015–2021），每格和随机进场 1,000 次比。用法：python3 出表_1201.py ETF|股05|股15"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
宇 = sys.argv[1]
单 = pd.read_parquet(os.path.join(OUT, f"单子_{宇}.parquet")); 池 = pd.read_parquet(os.path.join(OUT, f"随机池_{宇}.parquet"))
组 = json.load(open(os.path.join(OUT, f"参数组_{宇}.json")))
段们 = [("2005-2014", 2005, 2014), ("2015-2021", 2015, 2021)]
if 宇 == "股05": 段们 = 段们[:1]
if 宇 == "股15": 段们 = 段们[1:]
单["年"] = 单.出场日.dt.year
名 = {0: "到了就空", 1: "空·一根拒绝", 2: "空·两根拒绝", 3: "空·假突破收回", 4: "空·均线压制",
      11: "多·过了反手(相对一根拒绝)", 12: "多·过了反手(相对两根拒绝)", 13: "多·过了反手(相对假突破)", 14: "多·过了反手(相对均线压制)",
      21: "多807止损(相对一根拒绝)", 22: "多807止损(相对两根拒绝)", 23: "多807止损(相对假突破)", 24: "多807止损(相对均线压制)", 30: "多·纯反手(不看确认)"}
rng = np.random.default_rng(8911)


def 随机(K, b, W, y0, y1, ns, nl):
    p = 池[(池.K == K) & (池.b == b) & (池.W == W)]
    s = p.空R.to_numpy()[(p.空出场年.to_numpy() >= y0) & (p.空出场年.to_numpy() <= y1)] if "空R" in p else np.array([])
    l = p.多R.to_numpy()[(p.多出场年.to_numpy() >= y0) & (p.多出场年.to_numpy() <= y1)]
    s = s[np.isfinite(s)]; l = l[np.isfinite(l)]; n = ns + nl
    if n == 0 or (ns and not len(s)) or (nl and not len(l)): return None
    m = np.zeros(1000)
    for i in range(1000):
        a = s[rng.integers(0, len(s), ns)].sum() if ns else 0.0
        b_ = l[rng.integers(0, len(l), nl)].sum() if nl else 0.0
        m[i] = (a + b_) / n
    return m


def 一格(d, K, b, W, y0, y1):
    R = d.R.to_numpy(float); n = len(R)
    if n == 0: return dict(笔数=0)
    ns = int((d.向 < 0).sum()); nl = n - ns; rnd = 随机(K, b, W, y0, y1, ns, nl)
    win = R[R > 0].sum(); los = -R[R < 0].sum(); cs = np.cumsum(R[np.argsort(d.出场日.to_numpy(), kind="stable")])
    去 = max(1, int(round(n * 0.01))) if n >= 20 else 0
    return dict(笔数=n, 胜率pct=round((R > 0).mean() * 100, 1), 利润因子=round(win / los, 2) if los > 0 else None, 每笔R=round(R.mean(), 3),
                总R=round(R.sum(), 1), 最深亏损R=round(float((cs - np.maximum.accumulate(np.r_[0, cs])[1:]).min()), 1),
                去掉最好1pct每笔R=round(np.sort(R)[:n - 去].mean(), 3) if n > 去 else None, 成本算重每笔R=round(d.R重.mean(), 3),
                随机中位=None if rnd is None else round(np.median(rnd), 3), 随机75=None if rnd is None else round(np.percentile(rnd, 75), 3),
                随机95=None if rnd is None else round(np.percentile(rnd, 95), 3), 排随机第几分位=None if rnd is None else round((rnd < R.mean()).mean() * 100, 1),
                末日强平=int(d.末日强平.sum()))


rows = []
类们 = sorted(单.类.unique())
for gi, g in enumerate(组):
    G = 单[单.组 == gi]
    for 段, y0, y1 in 段们:
        S = G[(G.年 >= y0) & (G.年 <= y1)]
        for k in 类们:
            rows.append(dict(段=段, 组=gi, **g, 写法=名[int(k)], 类=int(k), **一格(S[S.类 == k], g["K"], g["b"], g["W"], y0, y1)))
        if 宇 == "ETF":
            for 法 in (1, 2, 3, 4):
                rows.append(dict(段=段, 组=gi, **g, 写法=f"合起来·{名[法][2:]}(空+反手多)", 类=100 + 法, **一格(S[S.类.isin([法, 10 + 法])], g["K"], g["b"], g["W"], y0, y1)))
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, f"表_{宇}.csv"), index=False, encoding="utf-8-sig")

# 中间档那组的逐年、2008 和 2020-03、不到 30 笔的逐笔
中i = [i for i, g in enumerate(组) if g == dict(K=20, b=0.3, W=10, r=0.3)][0]
G = 单[单.组 == 中i].copy(); G["年"] = G.出场日.dt.year
年 = G.pivot_table(index="类", columns="年", values="R", aggfunc=["count", "sum"]).round(1); 年.to_csv(os.path.join(OUT, f"逐年_中间档_{宇}.csv"), encoding="utf-8-sig")
x = G[(G.出场日 >= "2020-02-15") & (G.出场日 <= "2020-04-30")].groupby("类").R.agg(["count", "sum"]).round(2); x.to_csv(os.path.join(OUT, f"2020年3月_中间档_{宇}.csv"), encoding="utf-8-sig")
小 = T[(T.组 == 中i) & (T.笔数 > 0) & (T.笔数 < 30)]
if len(小):
    lst = []
    for r in 小.itertuples():
        y0, y1 = (2005, 2014) if r.段 == "2005-2014" else (2015, 2021)
        d = G[(G.年 >= y0) & (G.年 <= y1)]
        d = d[d.类.isin([r.类 - 100, r.类 - 90]) if r.类 > 100 else d.类 == r.类]
        lst.append(d.assign(格=f"{r.段}·{r.写法}"))
    pd.concat(lst)[["格", "票", "跌破日", "进场日", "出场日", "向", "进价", "止损", "颈线", "R", "末日强平"]].round(3).to_csv(os.path.join(OUT, f"不到30笔逐笔_{宇}.csv"), index=False, encoding="utf-8-sig")
print(T[T.组 == 中i].drop(columns=["组", "K", "b", "W", "r", "类"]).to_string(index=False))
