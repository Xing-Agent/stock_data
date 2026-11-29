# -*- coding: utf-8 -*-
"""《581》跑批入口。用法：python3 跑小时线版_1129.py <版本>
版本：默认 / 趋势加收盘 / 趋势只看均线 / 摆动2 / 摆动3 / 拿40 / 拿120。每个版本一个 json（out/小时线版_<版本>.json），已有就跳过（断点续跑）。
个股的中间结果按 200 只一包存在 /tmp（不入库），断了重跑会从没做完的那一包接着做。"""
import os, sys, json, time, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 小时版_1129 as K
K0 = K.K0; ROOT = K.ROOT; CACHE = os.environ.get("XING_CACHE", "/tmp/w")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
版本 = sys.argv[1] if len(sys.argv) > 1 else "默认"
P = dict(S=5, 趋势式=0, 拿天=60)
if 版本 == "趋势加收盘": P["趋势式"] = 1
elif 版本 == "趋势只看均线": P["趋势式"] = 2
elif 版本.startswith("摆动"): P["S"] = int(版本[2:])
elif 版本.startswith("拿"): P["拿天"] = int(版本[1:])
fo = os.path.join(OUT, f"小时线版_{版本}.json")
if os.path.exists(fo): print("已有", fo); sys.exit(0)
套们 = (0, 1) if 版本 in ("默认", "摆动2", "摆动3", "拿40", "拿120") else (0,)      # 趋势那两档只影响回踩那套
套名 = {0: "顺势回踩", 1: "V形反转"}; t0 = time.time()
TMP = os.path.join(CACHE, f"小时线版_{版本}"); os.makedirs(TMP, exist_ok=True)

# 标普：小时线（同一时刻）和日线
fs = [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/小时线_2015起/*.parquet"))) if int(os.path.basename(f)[:4]) <= 2021]
sp = pd.concat([pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close_adj"], filters=[("symbol", "=", "SPY"), ("session", "=", "regular")]) for f in fs])
sp.index = pd.to_datetime(sp.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None); SPYh = sp.close_adj.sort_index(); SPYh = SPYh[SPYh.index <= "2021-12-31 23:59"]
SPYd = K0.M4.美股日线("SPY").close.loc[:"2021-12-31"]


def 加大盘(X, 日线版):
    s = SPYd if 日线版 else SPYh
    a = s.reindex(pd.DatetimeIndex(X["进时"]), method="ffill").to_numpy(); b = s.reindex(pd.DatetimeIndex(X["出时"]), method="ffill").to_numpy()
    X = X.copy(); X["扣标普pct"] = X["pct"] - (b / a - 1); return X


def 概(X, 日线版):
    if not len(X): return dict(笔数=0)
    Y = X.rename(columns={"进时": "进日", "出时": "出日"})
    d = dict(笔数=int(len(Y)), 每笔pct=round(float(Y.pct.mean()) * 100, 3), 每笔R=round(float(Y.R.mean()), 3), 赚钱笔占比pct=round(float((Y.R > 0).mean()) * 100, 1),
             最深一笔R=round(float(Y.R.min()), 2), 最深一笔pct=round(float(Y.pct.min()) * 100, 1), 累计最深亏R=round(K0.最深(Y), 1),
             扣标普每笔pct=round(float(Y["扣标普pct"].mean()) * 100, 3) if "扣标普pct" in Y and Y["扣标普pct"].notna().any() else None,
             拿的天数中位=round(float(((pd.to_datetime(Y.出日) - pd.to_datetime(Y.进日)).dt.total_seconds() / 86400).median()), 1))
    y = Y.groupby(pd.to_datetime(Y.进日).dt.year)["R"].agg(["mean", "size"]); y = y[y["size"] >= 5]
    if len(y): d["每笔R为正的年份"] = f"{int((y['mean'] > 0).sum())}/{len(y)}"; d["最差一年每笔R"] = round(float(y["mean"].min()), 3)
    if len(Y) < 30: d["备注"] = "样本不够，下不了结论"
    return d


def 报(X, 名, 日线版, 段们):
    res = []
    for 段, m in 段们:
        Z = X[m(X)]
        if not len(Z): continue
        rows = {}
        for 步 in (1, 2, 3, 4):
            Y = pd.concat([K.挑(g, 步) for _, g in Z.groupby("品种")]) if len(Z) else Z
            没走完 = int(Y["期末没走完"].sum()); Y = Y[~Y["期末没走完"]]
            rows[步] = Y; res.append(dict(组=名, 版=("日线版" if 日线版 else "小时线版"), 段=段, 步=步, 到2021年底还没平的笔数=没走完, **概(Y, 日线版)))
        Y4 = rows[4]; 池 = Z[~Z["期末没走完"]]
        res[-1]["随机A_方向加位置"] = K0.随机(池[池["向"] & 池["区"]], len(Y4), Y4)
        res[-1]["随机B_再加盈亏比"] = K0.随机(池[池["向"] & 池["区"] & 池["比"]], len(Y4), Y4)
    return res


结果 = []
W = pd.read_parquet(os.path.join(CACHE, "股票日线_一.parquet")); MK = pd.read_parquet(os.path.join(CACHE, "股票掩膜_一.parquet"))
syms = [s for s in pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), columns=["symbol"]).symbol.unique() if s in W["close"].columns and MK[s].loc["2015":].any()]
syms = sorted(syms)
if os.environ.get("XING_N"): syms = syms[:int(os.environ["XING_N"])]; fo = fo.replace(".json", "_试.json"); TMP += "_试"; os.makedirs(TMP, exist_ok=True)
包 = [syms[i:i + 200] for i in range(0, len(syms), 200)]
for bi, ss in enumerate(包):
    fb = os.path.join(TMP, f"包{bi:02d}.parquet")
    if os.path.exists(fb): continue
    H = pd.read_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"), filters=[("symbol", "in", ss)])
    L = []
    for s in ss:
        Dd = pd.DataFrame({f: W[f][s] for f in ("open", "high", "low", "close", "volume")}).astype(float); days = MK.index[MK[s]]
        h = H[H.symbol == s].sort_values("t")
        for 套 in 套们:
            for dv in (False, True):
                X = K.跑一只(h, Dd, days, 套, 日线版=dv, S=P["S"], 趋势式=P["趋势式"], 拿天=P["拿天"])
                if X is not None: X["品种"] = s; X["套"] = 套; X["日线版"] = dv; L.append(X)
    pd.concat(L, ignore_index=True).to_parquet(fb); del H, L
    print("包", bi, "/", len(包), round(time.time() - t0), "秒", flush=True)
S_ = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(TMP, "包*.parquet")))], ignore_index=True)
段股 = [("2015–2021", lambda x: np.ones(len(x), bool)), ("2015–2018", lambda x: pd.to_datetime(x["进时"]).dt.year <= 2018), ("2019–2021", lambda x: pd.to_datetime(x["进时"]).dt.year >= 2019)]
for 套 in 套们:
    for dv in (False, True):
        X = 加大盘(S_[(S_.套 == 套) & (S_.日线版 == dv)], dv)
        结果 += 报(X, f"{套名[套]}·研发池个股", dv, 段股)
print("个股完", round(time.time() - t0), flush=True)
del S_

# 币：BTC、ETH 2017–2021（Coinbase 小时线；按 UTC 整 4 小时拼；日线 UTC）
cf = [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/币_小时线_Coinbase/*.parquet"))) if int(os.path.basename(f)[:4]) <= 2021]
CH = pd.concat([pd.read_parquet(f, columns=["symbol", "time_utc", "open", "high", "low", "close", "volume"]) for f in cf])
CH["t"] = pd.to_datetime(CH.time_utc).dt.tz_convert("UTC").dt.tz_localize(None); CH = CH[CH.t <= "2021-12-31 23:59"]
L = []
for s in ("BTC", "ETH"):
    Dd = K0.M4.币日线(s).loc[:"2021-12-31"]; h = CH[CH.symbol == s].sort_values("t")[["t", "open", "high", "low", "close", "volume"]]
    for 套 in 套们:
        for dv in (False, True):
            X = K.跑一只(h, Dd, None, 套, 币=True, 日线版=dv, S=P["S"], 趋势式=P["趋势式"], 起等下限=0.5, 平=0.65 if s == "BTC" else 0.5, 拿天=P["拿天"], 起="2017-01-01")
            if X is not None: X["品种"] = s; X["套"] = 套; X["日线版"] = dv; L.append(X)
C = pd.concat(L, ignore_index=True)
for 套 in 套们:
    for dv in (False, True):
        X = C[(C.套 == 套) & (C.日线版 == dv)]
        for s in ("BTC", "ETH"): 结果 += 报(X[X.品种 == s], f"{套名[套]}·{s}", dv, [("2017–2021", lambda x: np.ones(len(x), bool))])
        结果 += 报(X, f"{套名[套]}·BTC加ETH", dv, [("2017–2021", lambda x: np.ones(len(x), bool))])
json.dump(dict(版本=版本, 参数=P, 秒=round(time.time() - t0), 结果=结果), open(fo, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE", fo, round(time.time() - t0), flush=True)
