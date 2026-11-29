# -*- coding: utf-8 -*-
"""《858》第二步第 4 项：甲《550》美股个股做空（六条逐个加 + 随机做空 1,000 次），2005–2014，旧池 / 新池并排（丁 · 2026-11-29）

大白话：原封不动用 probe/做空组合_甲_1128/ 的 跑组合_1128.py（扫形态、随机池）和 汇总组合_1128.py 的 一档()（逐步加条件、随机对照），
默认那一档参数。只换面板：
  旧 = 原面板（probe/并池2004_1107/ohlcv_panel_newpool.parquet，就是《550》用的那张修接缝面板）
  新 = 补了退市股的面板（probe/补退市池_1129/面板_补退市_1129.parquet）
票的挑法照旧：每年按 universe_1107 里上一年成交额排序的普通股，取「面板里有的」前 300 只 —— 旧面板缺的退市股原来就被跳过、由后面的票顶上，
新面板里有了，就按排名进来。只跑 2005–2014（新面板只到 2014 年底；旧池也一样截到 2014，两边同一个窗口）。
⚠ 没算借券费、没算逼空（《858》要求照实写）。
用法：python3 个股做空_两个池_1129.py 旧|新
"""
import os, sys, json, importlib.util
import numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); SRC = os.path.join(ROOT, "probe/做空组合_甲_1128")
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
池名 = sys.argv[1]
R = mod("跑组合", os.path.join(SRC, "跑组合_1128.py")); S = mod("汇总组合", os.path.join(SRC, "汇总组合_1128.py")); C = R.C
OUT = os.path.join(HERE, "out_做空个股", 池名); os.makedirs(OUT, exist_ok=True); R.OUT = OUT; S.OUT = OUT
封 = pd.Timestamp("2014-12-31")
PAN = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet") if 池名 == "旧" else os.path.join(HERE, "面板_补退市_1129.parquet")
名单 = {}
for y in range(2005, 2015):
    u = pd.read_csv(os.path.join(ROOT, f"universe_1107/universe_{y}.csv.gz")); u = u[u.type == "CS"].sort_values("avg_dollar_volume_60d_close", ascending=False); 名单[y] = list(u.ticker)
cols = [c for c in pq.ParquetFile(PAN).schema_arrow.names if c.startswith("('")]; 有 = {eval(c)[1] for c in cols}
名单 = {y: [s for s in v if s in 有][:300] for y, v in 名单.items()}; 全 = sorted(set(sum(名单.values(), [])))
print("个股名单合计", len(全), flush=True)
want = [c for c in cols if eval(c)[0] in ("open", "high", "low", "close", "volume") and eval(c)[1] in set(全)]
ix = (pq.ParquetFile(PAN).schema_arrow.pandas_metadata or {}).get("index_columns", [])
W = pd.read_parquet(PAN, columns=want + [c for c in ix if isinstance(c, str)])
if not isinstance(W.index, pd.DatetimeIndex):
    W = W.set_index([c for c in ix if isinstance(c, str)][0])
W.index = pd.to_datetime(W.index); W = W.loc[:封]
if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([eval(c) for c in W.columns])
PANEL = {f: W[f].copy() for f in ("open", "high", "low", "close", "volume")}; del W
sys.path.insert(0, ROOT); from engine import cache; cache._PANEL = PANEL
FIX = mod("FIX", os.path.join(ROOT, "probe/含分红重出_1116/按表折算_1118.py")); FIX.窗口起 = "2003-01-01"; rep = FIX.install(); 拿 = set(FIX.要拿掉的票())
spy = R.美股日线("SPY").loc[:封]; 势 = R.大势(spy); L = []; 额外 = {}
for s in 全:
    if s in 拿: continue
    D = pd.DataFrame({f: PANEL[f][s] for f in ("open", "high", "low", "close", "volume")}).dropna()
    if len(D) < 260: continue
    X = C.指标(D); 自 = (X.close < X.s200).shift(1).fillna(False).astype(bool)
    yrs = [y for y, v in 名单.items() if s in v]; 在 = X.index.year.isin(yrs)
    reg = (势.reindex(X.index).fillna(False).astype(bool) & 自); L.append((s, X, reg, spy.close)); 额外[s] = np.asarray(在)
print("能跑的", len(L), flush=True)
df = R.跑一组(L, "默认", {}, "个股日线_全")
yrs = {s: set(y for y, v in 名单.items() if s in v) for s in 全}
df = df[[pd.Timestamp(a).year in yrs[s] for s, a in zip(df.sym, df.确认)]] if len(df) else df
df.to_csv(os.path.join(OUT, "个股日线_默认_形态.csv"), index=False)
池 = R.池(L, 额外); mk = spy.close
分段 = {"2008年": lambda T: (T.t >= "2008-01-01") & (T.t < "2009-01-01"), "去掉2008年": lambda T: (T.t < "2008-01-01") | (T.t >= "2009-01-01")}
out = {"池": 池名, "名单合计": len(全), "能跑的": len(L), "每年名单里_原面板没有的票数": None,
       "默认": S.一档("个股日线", "默认", 池, mk, 分段=分段), "量法乙": S.一档("个股日线", "默认", 池, mk, 分段=分段, 量法="乙")}
json.dump(名单, open(os.path.join(OUT, "个股_每年名单.json"), "w"), ensure_ascii=False)
json.dump(out, open(os.path.join(OUT, "个股日线_汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(out["默认"], ensure_ascii=False, default=str)[:2500])
print("DONE")
