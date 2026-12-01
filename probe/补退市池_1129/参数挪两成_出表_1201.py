# -*- coding: utf-8 -*-
"""参数挪两成：原样 / 往下 20% / 往上 20% 三版流水，原样调《540》的 一组()，取 3R 那一行；和成本算重、原来四道检查并排出总表。
2005–2014 的原样用 out_新/（同一环境）；2015–2021 的原样用本次截到 2021 年重跑的那份。"""
import os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
from 跑手册全套_两个池_1129 import 三十四条
抽 = 300; OUT = os.path.join(HERE, "out_成本和参数"); P = os.path.join(OUT, "流水_参数")
sp = importlib.util.spec_from_file_location("T540", os.path.join(ROOT, "probe/总风险和三个数_1128/总风险和三个数_1128.py"))
T = importlib.util.module_from_spec(sp); sp.loader.exec_module(T); S1 = T.S1; T.OUT = OUT
import 环境2004补退市_1129 as E
rows = []
for 段 in ("一", "二"):
    if 段 == "二":
        W = E.读面板(os.path.join(HERE, "面板_补退市_1129.parquet"))
        S1._CL["二"] = W["close"].loc["2004-06-01":"2014-12-31"].astype("float32")
        H, L_, Cf = (W[x].astype("float32") for x in ("high", "low", "close")); pc = Cf.shift(1)
        T._HL["二"] = np.maximum(H - L_, np.maximum((H - pc).abs(), (L_ - pc).abs())).rolling(20, min_periods=10).mean(); del W, H, L_, Cf, pc
    for 版, d in (("原样", os.path.join(HERE, "out_新") if 段 == "二" else os.path.join(P, "原样")), ("下", os.path.join(P, "下")), ("上", os.path.join(P, "上"))):
        S1.A = S1.B = d; rng = np.random.default_rng(5336)
        for nm in 三十四条:
            if not os.path.exists(os.path.join(d, f"流水_{段}_{nm}.csv")): print("缺", 段, 版, nm); continue
            r = [x for x in T.一组(nm, 段, 抽, rng) if x["总风险上限"] == "3R"][0]
            r.update(段="2015-2021" if 段 == "一" else "2005-2014", 版=版); rows.append(r)
        print(段, 版, flush=True)
D = pd.DataFrame(rows); D.to_csv(os.path.join(OUT, "参数挪两成_3R_全部.csv"), index=False, encoding="utf-8-sig")
c25 = f"抽一半{抽}次_每年赚_25"
四 = lambda d: (d.每年赚 > 0) & (d["去掉最好2pct的票_每年赚"] > 0) & (d[c25] > 0) & (d["不含浮盈_每年赚"] > 0) & (d["八折甲_每年赚"] > 0)
D["四道都过"] = 四(D)
W = D.pivot_table(index=["段", "策略"], columns="版", values=["每年赚", "最深亏损", "四道都过"], aggfunc="first")
W.columns = [f"{a}_{b}" for a, b in W.columns]; W = W.reset_index()
W["参数挪两成_没塌"] = (W.每年赚_下 > 0) & (W.每年赚_上 > 0) & (W.每年赚_下 >= 0.5 * W.每年赚_原样) & (W.每年赚_上 >= 0.5 * W.每年赚_原样) & (W.每年赚_原样 > 0)
C = pd.read_csv(os.path.join(OUT, "成本算重_对照.csv"))[["段", "策略", "成本重每年赚", "成本重过", "成本重四道"]]
W = W.merge(C, on=["段", "策略"], how="left")
W["原四道_加成本_加参数_都过"] = W["四道都过_原样"].astype(bool) & W.成本重四道.astype(bool) & W.参数挪两成_没塌
W.to_csv(os.path.join(OUT, "34条_六道检查总表.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(W.to_string(index=False))
for 段 in W.段.unique():
    g = W[W.段 == 段]; print(段, "参数没塌", int(g.参数挪两成_没塌.sum()), "六道都过", list(g[g.原四道_加成本_加参数_都过].策略))
两段 = W.groupby("策略").原四道_加成本_加参数_都过.all(); print("两段六道都过:", list(两段[两段].index))
