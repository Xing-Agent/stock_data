#!/usr/bin/env python3
"""期权回测架子 · 一键跑。
  假数据跑通：  python3 跑.py --数据 假数据
  真数据到了：  python3 跑.py --数据 /home/claude/stock_data/market_ext_期权_1212 --标的 SPY,QQQ,AAPL,MSFT,...
可选：--资金（起始资金，默认 10 万美元）、--次日成交（更保守）、--随机 N（随机对照次数，默认 20）、--delta法 隐含波动率、--不要放量（信号去掉放量那一条，多些样本）。
出：<出>/逐笔_<档>.csv、成绩.csv、没做的原因.csv、耗时.json。"""
import os, sys, json, time, argparse
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 工具 as U, 信号 as G, 回测 as B
# ---- 真数据没有买卖价、未平仓量（《939》）：收盘价当中间价，按「价差档」造买卖价；成交量 ≥ 100 张代替未平仓量 ≥ 500 ----
价差档 = dict(低=(0.02, 0.02), 中=(0.05, 0.05), 高=(0.10, 0.10))   # (占价格的比例, 最少几美元) —— 买卖价差 = max(比例 × 收盘, 最少)
_读 = U.读链; _档 = ["中"]; _rp = pd.read_parquet
def _rp2(f, *a, **k):
    x = _rp(f, *a, **k)
    if "shares_per_contract" in x.columns: x = x[x["shares_per_contract"] == 100]   # 拆股调整过的非标准合约不要
    if "contract" in x.columns: x = x.sort_values("volume", ascending=False).drop_duplicates(["date", "expiration", "cp", "strike"]).drop(columns=["contract"])
    return x
pd.read_parquet = _rp2
def 读链_补报价(目录, 标的, 起=None, 止=None):
    df = _读(目录, 标的, 起, 止); r, m = 价差档[_档[0]]
    half = np.maximum(df["收"].astype(float) * r, m) / 2
    df["买一价"] = np.maximum(df["收"] - half, 0.0).astype("float32"); df["卖一价"] = (df["收"] + half).astype("float32")
    df["未平仓量"] = (df["成交量"] * 5).astype("float32")      # 门槛 500 ⇔ 当天成交 ≥ 100 张
    return df
U.读链 = 读链_补报价; B.价差门槛 = 9.9   # 价差是造的，不再拿它当门槛

段们 = [("2014", "2014-01-01", "2014-12-31"), ("2015–2021", "2015-01-01", "2021-12-31"), ("全部", "2014-01-01", "2021-12-31")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--数据", default=os.path.join(HERE, "假数据")); ap.add_argument("--标的", default="SPY,QQQ,AAPL")
    ap.add_argument("--出", default=os.path.join(HERE, "out_假数据")); ap.add_argument("--次日成交", action="store_true"); ap.add_argument("--随机", type=int, default=20)
    ap.add_argument("--delta法", default="历史波动率"); ap.add_argument("--不要放量", action="store_true")
    ap.add_argument("--资金", type=float, default=100_000.0); ap.add_argument("--价差档", default="中")
    a = ap.parse_args(); os.makedirs(a.出, exist_ok=True); 耗时 = {}; t0 = time.time()
    G.要放量 = not a.不要放量; B.起始资金 = a.资金; _档[0] = a.价差档
    链们, Ds, 事件们, sigs = {}, {}, {}, []
    for t in a.标的.split(","):
        s = time.time(); D = U.标的日线(t); df = U.读链(a.数据, t, "2014-01-01", "2021-12-31"); 耗时[f"读数_{t}_秒"] = round(time.time() - s, 1)
        s = time.time(); 链们[t] = B.链(df, D, a.delta法); 耗时[f"补Delta建索引_{t}_秒"] = round(time.time() - s, 1); 耗时[f"行数_{t}"] = len(df)
        Ds[t] = D; 事件们[t] = dict(财报=U.财报日(t), 除息=U.除息日(D))
        sg = G.全部(t, D); sigs.append(sg[(sg.日期 >= "2014-01-01") & (sg.日期 <= "2021-12-31")])
    sigs = pd.concat(sigs, ignore_index=True); sigs.to_csv(os.path.join(a.出, "信号.csv"), index=False)
    日历 = pd.DatetimeIndex(sorted(set().union(*[set(D.loc["2014-01-01":"2021-12-31"].index) for D in Ds.values()])))
    行 = []; 没做 = []
    for 类 in ("期-1", "期-2", "期-3", "期-4"):
        S = sigs[sigs.类型 == 类]
        if S.empty: 行.append(dict(类型=类, 档="—", 段="—", 说明="这一类在这批标的上没有信号")); continue
        档们 = [None] + list(B.默认[类]["三档"])
        for 档 in 档们:
            s = time.time(); R, A = B.跑(S, 链们, Ds, 事件们, 档, a.次日成交); 耗时[f"回测_{类}_{档}_秒"] = round(time.time() - s, 1)
            nm = "默认" if 档 is None else f"Delta{档:+.2f}"
            R.to_csv(os.path.join(a.出, f"逐笔_{类}_{nm}.csv"), index=False)
            if len(R) and "原因" in R: 没做 += [dict(类型=类, 档=nm, 原因=x) for x in R.loc[R.结果 == "没做", "原因"]]
            # 随机对照：同样的规矩，信号日换成随机的一天
            rnd = {}
            for k in range(a.随机):
                Sr = B.随机信号(S, Ds, np.random.default_rng(1000 + k), "2014-01-01", "2021-12-31")
                Rr, Ar = B.跑(Sr, 链们, Ds, 事件们, 档, a.次日成交)
                for 段, 起, 止 in 段们: rnd.setdefault(段, []).append(B.成绩(Rr, Ar, 日历, 起, 止).get("合计盈亏", 0) or 0)
            for 段, 起, 止 in 段们:
                st = B.成绩(R, A, 日历, 起, 止); rv = np.array(rnd.get(段, [0]))
                行.append(dict(类型=类, 档=nm, 段=段, **st, 随机合计盈亏_中位=round(float(np.median(rv)), 0) if len(rv) else None,
                              比随机好过几成pct=round(float((rv < (st.get("合计盈亏") or 0)).mean() * 100), 0) if len(rv) else None))
    T = pd.DataFrame(行); T.to_csv(os.path.join(a.出, "成绩.csv"), index=False)
    pd.DataFrame(没做).value_counts().rename("笔数").reset_index().to_csv(os.path.join(a.出, "没做的原因.csv"), index=False) if 没做 else None
    import resource; 耗时["最大内存MB"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 0)
    耗时["总秒"] = round(time.time() - t0, 1); json.dump(耗时, open(os.path.join(a.出, "耗时.json"), "w"), ensure_ascii=False, indent=1)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); print(T.to_string()); print(耗时)
