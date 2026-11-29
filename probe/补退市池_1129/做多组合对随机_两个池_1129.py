# -*- coding: utf-8 -*-
"""《858》第二步第 3 项：乙《560》做多组合（顺势回踩、V 形反转）的研发池个股 2005–2014，旧池 / 新池并排（丁 · 2026-11-29）

大白话：原封不动用 probe/做多组合乙_1128/做多组合_1128.py 的 跑一只()、报一组()（四步逐个加 + 两种随机对照各 1,000 次），
默认那一档参数（缓冲 0.5、最多拿 60 天、斜率 5 天、不照字面）。只换「哪些票、哪些天能进」：
  旧 = 照《560》取数_1128.py 段二那样，从旧环境取（原面板、原掩膜）；新 = 补了退市股的面板和新掩膜。
两边都同样：并股按表折算、套 11-23 坏点修正之前的那一版（和 取数_1128.py 一样，不套 1123 修正），行情截到 2014-12-31。
用法：python3 做多组合对随机_两个池_1129.py 旧|新
"""
import io, json, os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "probe/做多组合乙_1128"))
池 = sys.argv[1]
import 环境2004补退市_1129 as ENV
env = ENV.install(池)
from engine import cache
import 按表折算_1118 as FIX
drop = set(FIX.要拿掉的票()); dev = env["dev"]
mk = ENV.掩膜(池, "中")
P_ = cache._PANEL
cols = [s for s in dev if s in P_["close"].columns and s not in drop and s in mk.columns]
W = {f: P_[f][cols].astype("float32") for f in ("open", "high", "low", "close", "volume")}
MK = mk[cols].reindex(W["close"].index).fillna(False).astype(bool)
cache._PANEL = None
import gc; gc.collect()
import 做多组合_1128 as K
t0 = time.time(); spy = K.M4.美股日线("SPY").close.loc[:K.封]
P = dict(缓冲=0.5, 拿=60, 斜率天=5, 照字面=False); 套名 = {0: "顺势回踩", 1: "V形反转"}; 结果 = []; 都 = lambda x: np.ones(len(x), bool)
a, b = "2005-01-03", "2014-12-31"
for 套 in (0, 1):
    L = []
    for s in cols:
        if not MK[s].loc[a:b].any(): continue
        D = pd.DataFrame({f: W[f][s] for f in ("open", "high", "low", "close", "volume")}).astype(float)
        if (D[["open", "high", "low", "close"]] == 0).any().any():     # 破产清零那根 0 价：原脚本会除以 0，改成 0.0001 美元（等于亏光），只影响新池的破产股
            D[["open", "high", "low", "close"]] = D[["open", "high", "low", "close"]].mask(D[["open", "high", "low", "close"]] == 0, 1e-4)
        X = K.跑一只(D, 套, MK[s], a, b, 缓冲=P["缓冲"], 拿=P["拿"], 斜率天=P["斜率天"], 照字面=P["照字面"])
        if X is not None:
            X["品种"] = s; X["段"] = "2005–2014"; L.append(X)
    S = K.加大盘(pd.concat(L, ignore_index=True), spy); del L
    结果 += K.报一组(S, f"{套名[套]}·研发池个股", [("2005–2014", 都)])
    print(池, 套名[套], "完", round(time.time() - t0), "秒", flush=True)
    del S; gc.collect()
fo = os.path.join(HERE, "out_做多组合", f"做多组合_{池}.json"); os.makedirs(os.path.dirname(fo), exist_ok=True)
json.dump(dict(池=池, 票数=len(cols), 参数=P, 秒=round(time.time() - t0), 结果=结果), io.open(fo, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE", fo)
