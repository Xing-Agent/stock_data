# -*- coding: utf-8 -*-
"""《891》《894》第 1 件：关键位等确认 / 反手。跑单子 + 随机进场池，存到 out/。
用法：python3 跑_1201.py ETF | 股05 | 股15
  ETF：14 只指数和行业 ETF（SOXX 没有数，用 SMH），2003-09 起的复权日线，只读到 2021-12-31；全部 81 组参数（K×b×W×r 各三档）。
  股05：丁补全的池子（《695》，本目录上一级 等回踩补没成交_1129 里现烤的分字段面板），只做反手多；跌破那天在流动性池（中档）里才算；
        剔留出池、剔《875》那 5 只的那几段、剔持仓可能覆盖到的那段里收盘一天涨 ≥ 1.8 倍的（《608》#159）。
  股15：2015 那张面板（照《880》），同上。
  个股只跑 9 组：中间档一组 + 四个参数各挪到上下两档（另外三个不动）。
"""
import os, sys, io, json, itertools, glob, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); import 核心_1201 as H
宇 = sys.argv[1]; C1, C2 = 5e-4, 15e-4
中 = dict(K=20, b=0.3, W=10, r=0.3)
档 = dict(K=(15, 20, 30), b=(0.2, 0.3, 0.5), W=(5, 10, 15), r=(0.2, 0.3, 0.5))
if 宇 == "ETF":
    组 = [dict(K=K, b=b, W=W, r=r) for K, b, W, r in itertools.product(*档.values())]
else:
    组 = [dict(中)] + [dict(中, **{k: x}) for k in 档 for x in 档[k] if x != 中[k]]
ETFS = ["QQQ", "SPY", "IWM", "DIA", "SMH", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]


def 票们():
    """逐只给出 (名字, 日期, o, h, l, c, v, 在池掩码 or None, 跳变累计 or None, 截止日序号表)"""
    if 宇 == "ETF":
        for s in ETFS:
            d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
            yield s, d.index, *(d[f + "_adj"].to_numpy(float) for f in ("open", "high", "low", "close")), d.volume_adj.to_numpy(float), None, None
        return
    hold = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
    if 宇 == "股05":
        D = os.path.join(ROOT, "probe/等回踩补没成交_1129")
        P = {f: pd.read_parquet(os.path.join(D, f"面板_补退市_{f}.parquet")) for f in ("open", "high", "low", "close", "volume")}
        for f in P: P[f].index = pd.to_datetime(P[f].index)
        sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
        MK = E.掩膜("新", "中")
    else:
        sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
        P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); P = {f: d.loc[:"2021-12-31"] for f, d in P.items() if f != "dollar_volume"}
        MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet"))
    idx = P["close"].index; MKr = MK.reindex(idx).fillna(False)
    syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hold and s in P["close"].columns]
    for s in syms:
        a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
        a = [np.where(x == 0, 1e-4, x) if k < 4 else x for k, x in enumerate(a)]
        c = a[3]; cv = np.flatnonzero(np.isfinite(c)); jump = np.zeros(len(c), bool)
        if len(cv) > 1: rr = c[cv[1:]] / c[cv[:-1]]; jump[cv[1:][rr >= 1.8]] = True
        yield s, idx, *a, MKr[s].to_numpy(bool), np.r_[0, np.cumsum(jump)]


剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
起 = {"ETF": "2004-01-01", "股05": "2005-01-01", "股15": "2015-01-01"}[宇]
单 = []; 池 = []; t0 = time.time(); k = 0
for s, idx, o, h, l, c, v, mk, cj in 票们():
    k += 1
    if not np.isfinite(c).any(): continue
    atr, ma5, ma20, vma = H.指标(h, l, c, v)
    始 = int(idx.searchsorted(pd.Timestamp(起))); 末 = int(np.flatnonzero(np.isfinite(c)).max())
    做过 = set()
    for gi, g in enumerate(组):
        out, ev = H.跑一只(o, h, l, c, v, atr, ma5, ma20, vma, g["K"], g["b"], g["W"], g["r"], C1, C2, 始, 末, 宇 != "ETF")
        if mk is not None:
            def 留(t):
                t = t.astype(int); ok = mk[t] & ((cj[np.minimum(len(c) - 1, t + 300)] - cj[t + 1]) == 0)   # 跳变：跌破次日起 300 根内
                if s in 剔875: ok &= idx[t] > pd.Timestamp(剔875[s])
                return ok
            out = out[留(out[:, 1])] if len(out) else out; ev = ev[留(ev[:, 0])] if len(ev) else ev
        if len(out):
            df = pd.DataFrame(out, columns=["类", "t", "m", "x", "向", "R", "R重", "进价", "止损", "颈线", "末日强平"])
            df["票"] = s; df["组"] = gi; df["跌破日"] = idx[df.t.astype(int)]; df["进场日"] = idx[df.m.astype(int)]; df["出场日"] = idx[df.x.astype(int)]
            单.append(df.drop(columns=["t", "m", "x"]))
        key = (g["K"], g["b"], g["W"])
        if key in 做过 or not len(ev): continue
        做过.add(key)
        RS, RL, XS, XL = H.随机池(o, h, l, c, atr, ma20, ev, 末, C1)
        xs = np.where(XS >= 0, XS, 0).astype(int); xl = np.where(XL >= 0, XL, 0).astype(int)
        池.append(pd.DataFrame(dict(票=s, K=key[0], b=key[1], W=key[2], 跌破日=np.repeat(idx[ev[:, 0].astype(int)], 20), 第几天=np.tile(np.arange(1, 21), len(ev)),
                                    空R=RS.ravel().astype("float32"), 空出场年=np.where(XS.ravel() >= 0, idx[xs.ravel()].year, -1).astype("int16"),
                                    多R=RL.ravel().astype("float32"), 多出场年=np.where(XL.ravel() >= 0, idx[xl.ravel()].year, -1).astype("int16"))))
    if k % 500 == 0: print(k, round(time.time() - t0), flush=True)
单 = pd.concat(单, ignore_index=True); 池 = pd.concat(池, ignore_index=True)
if 宇 != "ETF": 池 = 池.drop(columns=["空R", "空出场年"])
单.to_parquet(os.path.join(OUT, f"单子_{宇}.parquet")); 池.to_parquet(os.path.join(OUT, f"随机池_{宇}.parquet"))
json.dump(组, open(os.path.join(OUT, f"参数组_{宇}.json"), "w"))
print("票", k, "单子", len(单), "随机池", len(池), "用时", round(time.time() - t0), "DONE", flush=True)
