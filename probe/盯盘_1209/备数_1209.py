# -*- coding: utf-8 -*-
"""预备-盯盘 · 备数（2026-12-09）：把 1 小时线整理成「票 × 交易日 × 一天 7 根」的表，存本地缓存（不入库）。

大白话：每只票每天 7 根小时线（美东 09:30、10:30 … 15:30 起，最后一根半小时），用折过拆股的价和量。
  段一 = 2005–2014：个股用 小时线_2005_2014_池子 + 退市补的；SPY、QQQ 等 ETF 用 ETF和币_1120/小时线_2004_2014。
  段二 = 2015–2021：个股用 小时线_1119/全量_2015_2025（只开 2021 及以前的文件，2022 起一行不读）；ETF 用 ETF和币_1120/小时线_2015起 的 2015–2021。
  半日交易日（SPY 当天常规时段不满 7 根）整天不要。留出池（holdout_newpool_1106.json）的票不碰。
  段一剔掉《875》查出接错公司的 5 只（WEX、MS、T、MGM、RBC），整只不要。
用法：python3 备数_1209.py 一|二        输出：$XING_CACHE/盯盘_{段}.npz
"""
import os, sys, io, json, glob, time
import numpy as np, pandas as pd
段 = sys.argv[1]; t0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); M = os.path.join(ROOT, "market_ext_1105")
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); os.makedirs(CACHE, exist_ok=True)
hold = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
剔 = {"WEX", "MS", "T", "MGM", "RBC"} if 段 == "一" else set()
ETF = ["SPY", "QQQ", "IWM", "DIA", "SMH", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
if 段 == "一":
    stock_files = sorted(glob.glob(f"{M}/小时线_2005_2014_池子_1129/20*.parquet")) + sorted(glob.glob(f"{M}/小时线_2005_2014_退市补的_1129/20*.parquet"))
    etf_files = [f"{M}/ETF和币_1120/小时线_2004_2014/{y}.parquet" for y in range(2005, 2015)]
    起, 止 = "2005-01-01", "2014-12-31"
else:
    stock_files = [f for f in sorted(glob.glob(f"{M}/小时线_1119/全量_2015_2025/20*.parquet")) if int(os.path.basename(f)[:4]) <= 2021]
    etf_files = [f"{M}/ETF和币_1120/小时线_2015起/{y}.parquet" for y in range(2015, 2022)]
    起, 止 = "2015-01-01", "2021-12-31"
COLS = ["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"]


def 读(f, etf):
    x = pd.read_parquet(f, columns=COLS)
    x = x[x.session == "regular"]
    if etf: x = x[x.symbol.isin(ETF)]
    else: x = x[~x.symbol.isin(hold) & ~x.symbol.isin(剔) & ~x.symbol.isin(ETF)]
    t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York")
    d = t.dt.tz_localize(None).dt.normalize()
    k = ((t.dt.hour * 60 + t.dt.minute) - 570) // 60          # 09:30→0 … 15:30→6
    out = pd.DataFrame({"s": x.symbol.to_numpy(), "d": d.to_numpy(), "k": k.to_numpy(np.int16),
                        "o": x.open_adj.to_numpy(np.float32), "h": x.high_adj.to_numpy(np.float32), "l": x.low_adj.to_numpy(np.float32),
                        "c": x.close_adj.to_numpy(np.float32), "v": x.volume_adj.to_numpy(np.float32)})
    out = out[(out.d >= 起) & (out.d <= 止) & (out.k >= 0) & (out.k <= 6)]
    return out


E = pd.concat([读(f, True) for f in etf_files], ignore_index=True)
spy = E[E.s == "SPY"].groupby("d").k.nunique()
days = np.array(sorted(spy[spy == 7].index), dtype="datetime64[D]")
print(段, "SPY 全天 7 根的交易日", len(days), "半日等不要的", int((spy < 7).sum()), round(time.time() - t0), "秒", flush=True)
parts = [E]
for f in stock_files:
    parts.append(读(f, False)); print(os.path.basename(f), len(parts[-1]), round(time.time() - t0), "秒", flush=True)
X = pd.concat(parts, ignore_index=True); del parts
X = X.drop_duplicates(["s", "d", "k"])
di = np.searchsorted(days, X.d.to_numpy().astype("datetime64[D]")); ok = (di < len(days)) & (days[np.minimum(di, len(days) - 1)] == X.d.to_numpy().astype("datetime64[D]"))
X = X[ok]; di = di[ok]
syms = np.array(sorted(X.s.unique())); si = np.searchsorted(syms, X.s.to_numpy())
B = np.full((len(syms), len(days), 7, 5), np.nan, np.float32)
B[si, di, X.k.to_numpy()] = np.stack([X.o, X.h, X.l, X.c, X.v], 1)
print("票", len(syms), "天", len(days), "表", B.shape, round(B.nbytes / 1e9, 2), "GB", round(time.time() - t0), "秒", flush=True)
np.savez(os.path.join(CACHE, f"盯盘_{段}.npz"), B=B, syms=syms, days=days.astype(np.int64))
print("存好", round(time.time() - t0), "秒", flush=True)
