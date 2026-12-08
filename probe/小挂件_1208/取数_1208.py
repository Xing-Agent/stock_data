# -*- coding: utf-8 -*-
"""《1012》取数（跑批-5 · 2026-12-08）：日线信号 + 这些票的 1 小时线（折过拆股的价），存本地缓存，不入库。

用法：python3 取数_1208.py 一|二
  信号 = 丁的突破表（probe/大盘强弱换尺子_1201/突破_{段}.parquet）里强弱老定义前 20% 的那些，规则和《642》《961》默认做法一样，一个字不改。
  1 小时线：2005–2014 用 market_ext_1105/小时线_2005_2014_*（池子 + 退市补的），2015–2021 用《581》取好的缓存（/tmp/w/小时_个股_2015_2021.parquet，
  没有就从 market_ext_1105/小时线_1119/全量_2015_2025 重取，只开 2021 及以前的文件）。都只要常规时段，2022 年起一行不读。
  日线用这只票自己的小时线拼（研究库日线有没折算的拆股，例如 HANS 2006-07-10），ATR 也用拼出来的日线算。
输出：$XING_CACHE/小挂件_{段}.npz
"""
import os, sys, glob, time
import numpy as np, pandas as pd
段 = sys.argv[1]; t0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); os.makedirs(CACHE, exist_ok=True)
z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); idx = z["idx"].astype("datetime64[D]"); syms0 = z["syms"]
ev = pd.read_parquet(os.path.join(DING, f"突破_{段}.parquet")).reset_index(drop=True)
sg = ev[ev.强_老 <= 0.20].copy(); sg["sym"] = syms0[sg.j.to_numpy()]; sg["日期"] = idx[sg.t.to_numpy()]
need = sorted(sg.sym.unique()); print(段, "信号", len(sg), "只票", len(need), flush=True)

if 段 == "一":
    L = []
    for d in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*"))):
        for f in sorted(glob.glob(d + "/20*.parquet")):
            x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"], filters=[("symbol", "in", need)])
            x = x[x.session == "regular"]
            L.append(pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None).to_numpy(),
                                   "open": x.open_adj.to_numpy(np.float32), "high": x.high_adj.to_numpy(np.float32), "low": x.low_adj.to_numpy(np.float32), "close": x.close_adj.to_numpy(np.float32), "volume": x.volume_adj.to_numpy(np.float32)}))
    H = pd.concat(L, ignore_index=True); del L
    H = H[H.t <= "2014-12-31 23:59"]
else:
    f = os.path.join(CACHE, "小时_个股_2015_2021.parquet")
    assert os.path.exists(f), "先跑 probe/做多组合乙_1128/小时线版/取小时线_1129.py"
    H = pd.read_parquet(f, columns=["symbol", "t", "open", "high", "low", "close", "volume"], filters=[("symbol", "in", need)])
    H = H[H.t <= "2021-12-31 23:59"]
H = H.drop_duplicates(["symbol", "t"]).sort_values(["symbol", "t"]).reset_index(drop=True)
H = H[np.isfinite(H.close) & (H.close > 0)]
print("小时线行数", len(H), "票", H.symbol.nunique(), round(time.time() - t0), "秒", flush=True)

# 每根小时线落到全局交易日（丁的 idx）上
day = H.t.dt.normalize().to_numpy().astype("datetime64[D]")
di = np.searchsorted(idx, day); ok = (di < len(idx)) & (idx[np.minimum(di, len(idx) - 1)] == day)
H = H[ok].reset_index(drop=True); di = di[ok]
hsy = sorted(H.symbol.unique()); sid = pd.Categorical(H.symbol, categories=hsy).codes.astype(np.int32)
# 拼日线（这只票自己的小时线）
g = pd.DataFrame({"s": sid, "d": di, "o": H.open, "h": H.high, "l": H.low, "c": H.close}).groupby(["s", "d"], sort=True)
D_ = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last()}).reset_index()
nd, ns = len(idx), len(hsy)
dO = np.full((nd, ns), np.nan, np.float32); dH = dO.copy(); dL = dO.copy(); dC = dO.copy()
dO[D_.d, D_.s] = D_.o; dH[D_.d, D_.s] = D_.h; dL[D_.d, D_.s] = D_.l; dC[D_.d, D_.s] = D_.c
pc = pd.DataFrame(dC).ffill().shift(1).to_numpy()
tr = np.fmax(dH - dL, np.fmax(np.abs(dH - pc), np.abs(dL - pc)))
dATR = pd.DataFrame(tr).rolling(14, min_periods=14).mean().to_numpy().astype(np.float32)   # 只用拼出来的日线，那天收盘才知道
# 每只票的小时线起止
st = np.searchsorted(sid, np.arange(ns)); en = np.searchsorted(sid, np.arange(ns), side="right")
sg = sg[sg.sym.isin(hsy)].copy(); sg["s"] = pd.Categorical(sg.sym, categories=hsy).codes
print("有小时线的信号", len(sg), round(time.time() - t0), "秒", flush=True)
np.savez(os.path.join(CACHE, f"小挂件_{段}.npz"), idx=idx.astype("datetime64[D]").astype(np.int64), syms=np.array(hsy), hO=H.open.to_numpy(np.float32), hH=H.high.to_numpy(np.float32),
         hL=H.low.to_numpy(np.float32), hC=H.close.to_numpy(np.float32), hV=H.volume.to_numpy(np.float32), hD=di.astype(np.int32), hT=(H.t.dt.hour * 100 + H.t.dt.minute).to_numpy(np.int16), sid=sid, st=st, en=en,
         dO=dO, dH=dH, dL=dL, dC=dC, dATR=dATR, sg_s=sg.s.to_numpy(np.int32), sg_t=sg.t.to_numpy(np.int32), sg_q=sg.index.to_numpy(np.int64),
         sg_adv=sg.adv60.fillna(0).to_numpy(), sg_线=sg.线.to_numpy(), sg_强=sg.强_老.to_numpy(), sg_j=sg.j.to_numpy(np.int64), sg_合占比=sg.合占比.to_numpy(), sg_合深度=sg.合深度.to_numpy(), sg_A=sg.A.to_numpy())
print("存好", round(time.time() - t0), "秒", flush=True)
