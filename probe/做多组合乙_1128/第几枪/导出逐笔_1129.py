# -*- coding: utf-8 -*-
"""《658》把「小时线 V 形、四样都满足、同时只拿一笔、每段只打第一枪」的逐笔导出来，给跑批测脾性用。
默认档（《675》默认：摆动 5 根、拿 60 天）。两份时间段都导：
  第一枪_逐笔_默认档.parquet          2015–2021（《678》那份；《658》要的）
  第一枪_逐笔_默认档_2005到2014.parquet  2005–2014（《680》那份，补全池子；多给一份，不要可以不用）
随机对照（《678》的 D：不偷看的随机，掷骰子当扳机，其余挑法一样）：前 100 次抽样，每次一组，「第几次」列标是第几次。
  第一枪_随机对照_默认档.parquet / 第一枪_随机对照_默认档_2005到2014.parquet
列：票、进场时间（美东，到小时，这根 1 小时线的开始时间；进场在这根收盘）、进场价、止损价、出场时间（同样是那根 1 小时线的开始时间）、R、每笔pct、
    第一目标价（这一段的高点）、段、第几次回踩（同一轮 V 里第几个不同的高点）、退市、破产清零（2005–2014 才有意义）。
进场价 = 那根 1 小时线的收盘（折算价，和小时线文件里的 close_adj 一样）；止损价 = 进场价 ×（1 − 风险占价）。"""
import os, sys, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CACHE = os.environ.get("XING_CACHE", "/tmp/w")
src = open(os.path.join(HERE, "第几枪_1129.py"), encoding="utf-8").read()
ns = {"__file__": os.path.join(HERE, "第几枪_1129.py")}; exec(src.split("档们 = ")[0].replace("@njit(cache=True)", "@njit"), ns)
挑N, _选 = ns["挑N"], ns["_选"]


def 回踩次(g):
    st = (g.段号 // 1e6).to_numpy(); 次 = {}; seen = {}; out = np.zeros(len(g), int); zz = (g.向 & g.区).to_numpy()
    for j, (s, d) in enumerate(zip(st, g.段号.to_numpy())):
        if zz[j] and (s, d) not in seen: seen[(s, d)] = 次.get(s, 0) + 1; 次[s] = seen[(s, d)]
        out[j] = seen.get((s, d), 0)
    return pd.Series(out, index=g.index)


def 价(H, X):
    """进场价：那根 1 小时线的收盘。"""
    p = H.rename(columns={"symbol": "票", "t": "进场时间", "close": "进场价"})[["票", "进场时间", "进场价"]]
    return X.merge(p, on=["票", "进场时间"], how="left")


def 整理(Y, 段名):
    Z = pd.DataFrame({"票": Y.品种.to_numpy(), "进场时间": pd.to_datetime(Y.进时).to_numpy(), "出场时间": pd.to_datetime(Y.出时).to_numpy(),
                      "R": Y.R.to_numpy(), "每笔pct": Y.pct.to_numpy(), "风险占价": Y.风险占价.to_numpy(), "第几次回踩": Y["第几次回踩"].to_numpy(),
                      "退市": Y.get("退市", pd.Series(False, index=Y.index)).to_numpy(), "破产清零": ((Y.pct == -1.0) & Y.get("破产", pd.Series(False, index=Y.index))).to_numpy()})
    Z["段"] = 段名(Z.进场时间.dt.year)
    return Z


def 做(包目录, 读小时, 段名, 后缀, 起年, 止年):
    S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(CACHE, 包目录, "包*.parquet")))], ignore_index=True)
    S = S[(S.套 == 1) & (~S.日线版)].copy()
    if "退市" in S:   # 照《679》《680》：退市时还拿着的按最后收盘平，破产的清零
        m = S.期末没走完 & S.退市; 清 = m & S.破产
        S.loc[清, "pct"] = -1.0; S.loc[清, "R"] = -1.0 / S.loc[清, "风险占价"]; S.loc[m, "期末没走完"] = False
    X = S[~S.期末没走完].reset_index(drop=True); del S
    yr = pd.to_datetime(X.进时).dt.year; X = X[(yr >= 起年) & (yr <= 止年)].reset_index(drop=True)
    X["第几次回踩"] = pd.concat([回踩次(g) for _, g in X.groupby("品种")])
    Y = pd.concat([挑N(g, 1) for _, g in X.groupby("品种")])
    Z = 整理(Y, 段名)
    H = 读小时(sorted(set(X.品种))); Z = 价(H, Z)
    Z["止损价"] = Z.进场价 * (1 - Z.风险占价)
    Z = Z[["票", "进场时间", "进场价", "止损价", "出场时间", "R", "每笔pct", "段", "第几次回踩", "退市", "破产清零"]].sort_values(["进场时间", "票"]).reset_index(drop=True)
    Z.to_parquet(os.path.join(OUT, f"第一枪_逐笔_默认档{后缀}.parquet"), index=False)
    print(后缀 or "2015–2021", "逐笔", len(Z), "每笔R", round(Z.R.mean(), 3), "缺进场价", int(Z.进场价.isna().sum()), flush=True)
    # 随机对照 D：前 100 次
    Xs = X.sort_values(["品种", "进"]).reset_index(drop=True)
    sym = pd.factorize(Xs.品种)[0].astype(np.int64); 进 = Xs.进.to_numpy(np.int64); 出 = Xs.出.to_numpy().astype(np.int64)
    leg = pd.factorize(Xs.品种.astype(str) + "|" + Xs.段号.astype(str))[0].astype(np.int64)
    base = (Xs.向 & Xs.区 & Xs.比).to_numpy(); p = float((Xs.扳 & Xs.向 & Xs.区 & Xs.比).sum()) / max(base.sum(), 1)
    rng = np.random.default_rng(862); L = []
    for t in range(100):
        sel = _选(sym, 进, 出, leg, base & (rng.random(len(Xs)) < p), 1)
        z = 整理(Xs[sel], 段名); z.insert(0, "第几次", t + 1); L.append(z)
    Rz = pd.concat(L, ignore_index=True); Rz = 价(H, Rz); Rz["止损价"] = Rz.进场价 * (1 - Rz.风险占价)
    Rz = Rz[["第几次", "票", "进场时间", "进场价", "止损价", "出场时间", "R", "每笔pct", "段", "第几次回踩", "退市", "破产清零"]]
    Rz.to_parquet(os.path.join(OUT, f"第一枪_随机对照_默认档{后缀}.parquet"), index=False)
    print("随机对照 100 次", len(Rz), "行，每次平均笔数", round(len(Rz) / 100), "每笔R", round(Rz.R.mean(), 3), "缺进场价", int(Rz.进场价.isna().sum()), flush=True)


def 读1521(ss):
    return pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), columns=["symbol", "t", "close"], filters=[("symbol", "in", ss)])


def 读0514(ss):
    L = []
    for d in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*"))):
        for f in sorted(glob.glob(d + "/20*.parquet")):
            x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close_adj"], filters=[("symbol", "in", ss), ("session", "=", "regular")])
            L.append(pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None).to_numpy(), "close": x.close_adj.to_numpy()}))
    return pd.concat(L, ignore_index=True)


做("小时线版_默认", 读1521, lambda y: np.where(y <= 2018, "2015–2018", "2019–2021"), "", 2015, 2021)
做("小时2005_第二步", 读0514, lambda y: np.where(y <= 2006, "2005–2006", np.where(y <= 2009, "2007–2009", "2010–2014")), "_2005到2014", 2005, 2014)
