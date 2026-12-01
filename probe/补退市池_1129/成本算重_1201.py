# -*- coding: utf-8 -*-
"""任务板 · 丁第 2 件之一：34 条「成本算重」（《850》第 6 条，Lin 11-29 定）（丁 · 2026-12-01）

大白话：每次买卖的成本从原来的「大票 0.05%、中票 0.15%、小票 0.30%」改成「大中票 0.15%、小票 0.30%」，看《540》口径（每笔 1R、最多 8 只、没保本的风险合计 ≤ 3R）下还赚不赚。
做法：不重跑引擎，直接在流水上把每一笔多扣的钱减掉（进、出两边的成交额 × 多出来的费率），再原样调《540》的 一组()。
  这样算漏掉一件小事：成本高了账户钱少一点、后面每笔下单略小；《540》本来就按每笔 1R 算，不受影响。
两段：2015–2021 用 probe/成绩单_1122/out_手册/流水_一_*（截到 2021 年底，同《540》）；2005–2014 用补全池子的 out_新/。
过没过：3R 口径下每年赚 > 0 算过；四道检查也一起重算、并排列出来。
用法：python3 成本算重_1201.py [抽样次数，默认 300]
"""
import os, sys, glob, shutil, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
from 跑手册全套_两个池_1129 import 三十四条
抽 = int(sys.argv[1]) if len(sys.argv) > 1 else 300
OUT = os.path.join(HERE, "out_成本和参数"); os.makedirs(OUT, exist_ok=True)
源 = {"一": os.path.join(ROOT, "probe/成绩单_1122/out_手册"), "二": os.path.join(HERE, "out_新")}
新费率 = {5.0: 15.0, 15.0: 15.0, 30.0: 30.0}
加 = {}
for 段, d in 源.items():
    dst = os.path.join(OUT, f"流水_成本重"); os.makedirs(dst, exist_ok=True)
    for nm in 三十四条:
        t = pd.read_csv(os.path.join(d, f"流水_{段}_{nm}.csv"))
        old = t.friction_bps.astype(float); new = old.map(lambda x: 新费率.get(round(x, 1), max(x, 15.0)))
        多 = (t.notional_in + t.notional_out.fillna(0)) * (new - old) / 1e4
        t["net_pnl"] = t.net_pnl - 多; t["friction_cost"] = t.friction_cost + 多; t["friction_bps"] = new
        if "risk_per_share" in t and "shares" in t:
            rk = (t.risk_per_share * t.shares).replace(0, np.nan); t["r_multiple_net"] = t.net_pnl / rk
        t.to_csv(os.path.join(dst, f"流水_{段}_{nm}.csv"), index=False)
        shutil.copy(os.path.join(d, f"日线_{段}_{nm}.parquet"), os.path.join(dst, f"日线_{段}_{nm}.parquet"))
        加[(段, nm)] = (float(多.sum()), int((new > old).sum()), len(t))
sp = importlib.util.spec_from_file_location("T540", os.path.join(ROOT, "probe/总风险和三个数_1128/总风险和三个数_1128.py"))
T = importlib.util.module_from_spec(sp); sp.loader.exec_module(T); S1 = T.S1
S1.A = S1.B = os.path.join(OUT, "流水_成本重"); T.OUT = OUT
rows = []
for 段 in ("一", "二"):
    if 段 == "二":      # 2005–2014 要用补全的面板收盘价和 ATR（同 总风险和四道检查_两个池_1129.py）
        import 环境2004补退市_1129 as E
        P = E.读面板(os.path.join(HERE, "面板_补退市_1129.parquet"))
        S1._CL["二"] = P["close"].loc["2004-06-01":"2014-12-31"].astype("float32")
        H, L_, Cf = (P[x].astype("float32") for x in ("high", "low", "close")); pc = Cf.shift(1)
        T._HL["二"] = np.maximum(H - L_, np.maximum((H - pc).abs(), (L_ - pc).abs())).rolling(20, min_periods=10).mean(); del P, H, L_, Cf, pc
    rng = np.random.default_rng(5336)
    for nm in 三十四条:
        for r in T.一组(nm, 段, 抽, rng):
            if r["总风险上限"] == "3R":
                r["段"] = "2015-2021" if 段 == "一" else "2005-2014"; r["多扣的钱合计"] = round(加[(段, nm)][0]); r["加价的笔数"] = 加[(段, nm)][1]; r["笔数_流水"] = 加[(段, nm)][2]
                rows.append(r)
        print(段, nm, flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, f"成本算重_3R_抽{抽}.csv"), index=False, encoding="utf-8-sig")
print("DONE")
