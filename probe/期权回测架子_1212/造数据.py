"""造一份假期权数据（《1038》第 2 步的格式），只为把回测脚本跑通。数字是用 Black-Scholes 编的，不能拿来下任何结论。
- 标的：用真实未复权日线（SPY、QQQ、AAPL），2014–2021。
- 到期日：每月第三个周五；只留 7~120 天内的。行权价：当天收盘上下 30%，步长约 1%（取整到 0.5/1/2.5/5）。
- 波动率：20 日历史波动率 × (1.15 + 认沽偏斜 + 噪声)。买卖价差：按价格和离平值远近编，故意让一部分超过 8%、未平仓量一部分低于 500，好让过滤条件有活干。
- 隐含波动率、Delta 两列故意留空（逼回测去走「自己反推」那条路）；--带delta 时填上。
- 拆股：全用当天实际（未复权）价格，和真实期权链一致；拆股前一天回测会把仓位全平掉（见 回测.py），不去模拟合约调整。"""
import os, sys, argparse
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 工具 as U


def 第三个周五(y, m):
    d = pd.Timestamp(y, m, 1); return d + pd.Timedelta(days=(4 - d.weekday()) % 7 + 14)


def 步长(S):
    return 0.5 if S < 25 else 1.0 if S < 150 else 2.5 if S < 400 else 5.0


def 造(标的, 起, 止, rng, 带delta=False):
    D = U.标的日线(标的).loc[起:止]; rf = U.无风险().reindex(D.index).ffill().fillna(0.0)
    exps = [第三个周五(y, m) for y in range(D.index[0].year, D.index[-1].year + 2) for m in range(1, 13)]
    exps = pd.DatetimeIndex([e if e in D.index or e > D.index[-1] else D.index[D.index <= e][-1] if (D.index <= e).any() else e for e in exps])
    rows = []; 拆 = D["拆股"]
    for t, (S, hv, r) in zip(D.index, zip(D["收"], D["HV20"], rf)):
        if not np.isfinite(hv): continue
        es = exps[((exps - t).days >= 7) & ((exps - t).days <= 120)]
        stp = 步长(S); Ks = np.arange(np.floor(S * 0.7 / stp) * stp, S * 1.3 + stp, stp)
        for e in es:
            T = (e - t).days / 365.0
            for typ in ("C", "P"):
                m = np.log(Ks / S)
                skew = np.where(typ == "P", np.clip(-m, 0, None) * 1.2, np.clip(m, 0, None) * 0.3)
                iv = hv * (1.15 + skew + rng.normal(0, 0.05, len(Ks))); iv = np.clip(iv, 0.05, 3.0)
                mid, dl = U.bs(S, Ks, T, iv, r, 0.0, np.full(len(Ks), typ))
                mid = np.maximum(mid, 0.01)
                sp = np.maximum(0.01, mid * (0.02 + 0.10 * np.abs(m) / 0.3) * rng.uniform(0.5, 2.0, len(Ks)))
                bid = np.maximum(0.0, np.round(mid - sp / 2, 2)); ask = np.round(mid + sp / 2, 2)
                oi = np.round(np.exp(rng.normal(np.log(3000) - 8 * np.abs(m), 1.0))).astype(int)
                vol = np.round(oi * rng.uniform(0, 0.4, len(Ks))).astype(int)
                c = np.round(mid * (1 + rng.normal(0, 0.02, len(Ks))), 2)
                hi = np.round(np.maximum(c, mid) * (1 + rng.uniform(0, 0.08, len(Ks))), 2); lo = np.round(np.minimum(c, mid) * (1 - rng.uniform(0, 0.08, len(Ks))), 2)
                op = np.round(lo + (hi - lo) * rng.uniform(0, 1, len(Ks)), 2)
                rows.append(pd.DataFrame({"date": t, "underlying": 标的, "expiration_date": e, "strike_price": Ks, "contract_type": "call" if typ == "C" else "put",
                                          "open": op, "high": hi, "low": lo, "close": c, "volume": vol, "bid": bid, "ask": ask, "open_interest": oi,
                                          "implied_volatility": iv if 带delta else np.nan, "delta": dl if 带delta else np.nan}))
    df = pd.concat(rows, ignore_index=True)
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--出", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "假数据")); ap.add_argument("--标的", default="SPY,QQQ,AAPL")
    ap.add_argument("--起", default="2014-01-01"); ap.add_argument("--止", default="2021-12-31"); ap.add_argument("--带delta", action="store_true")
    a = ap.parse_args(); rng = np.random.default_rng(1212)
    for t in a.标的.split(","):
        df = 造(t, a.起, a.止, rng, a.带delta); os.makedirs(os.path.join(a.出, t), exist_ok=True)
        for y, g in df.groupby(df["date"].dt.year): g.to_parquet(os.path.join(a.出, t, f"{y}.parquet"), index=False)
        print(t, len(df), "行", df.date.min().date(), df.date.max().date())
