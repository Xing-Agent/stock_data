# -*- coding: utf-8 -*-
"""《1037》12-12 早上加的一件：融-1 四档、融-3 两档按成本重算（跑批-5 · 2026-12-12）

成本四种：① 按成交额三分位（《786》《996》的口径）：前一天 60 天日均成交额在池子里排前三分之一的单边 5 个基点、中间三分之一 15 个、最后三分之一 30 个；
          ② 全部 5；③ 全部 15；④ 全部 30。随机挑票用同样的成本（随机挑到哪只，按那只的成本算）。
顺带报：每笔平均涨跌（不含成本）、平均拿几天、去掉最好 30 笔以后的每年赚（把逐笔单子原样重放、再去掉最好 30 笔重放）、逐年收益、
        退市 / 停牌没有价按最后一个价了结的有几笔、这几笔改成按 0 算差多少。
规则和《1180》一字不改。用法：python3 成本重算_1212.py [随机次数=300]；输出 out/成本重算.csv、out/成本重算_逐年.csv
"""
import os, sys, time, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 引擎_成本_1212 as Y
from 第一件_融合三条_1211 import 读
OUT = os.path.join(HERE, "out"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300


def 年化(P, eq):
    d0, d1 = P["d0"], P["d1"]; yrs = (P["idx"][d1] - P["idx"][d0]).astype(int) / 365.25
    return ((eq[d1] / Y.起始) ** (1 / yrs) - 1) * 100 if eq[d1] > 0 else -100.0


def 逐年(P, eq):
    d0, d1 = P["d0"], P["d1"]; e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(P["idx"][d0:d1 + 1]))
    y = pd.concat([pd.Series([Y.起始], index=[e.index[0] - pd.Timedelta(days=1)]), e.resample("YE").last()]).pct_change().dropna()
    return {str(k.year): round(v * 100, 1) for k, v in y.items()}


if __name__ == "__main__":
    rows, 年表 = [], []
    for 段 in ("一", "二"):
        P = 读(段); 段名 = "2005-2014" if 段 == "一" else "2015-2021"; C = P["C"]; 池 = P["池"]; nd, ns = C.shape
        adv = pd.DataFrame(C * P["V"]).rolling(60, min_periods=40).mean().shift(1).where(池).rank(axis=1, pct=True).to_numpy()
        三分 = np.where(adv >= 2 / 3, 0.0005, np.where(adv >= 1 / 3, 0.0015, 0.0030)); 三分[np.isnan(adv)] = 0.0030
        成本 = {"按成交额三分位 5/15/30": 三分, "全部 5": np.full((nd, ns), 0.0005), "全部 15": np.full((nd, ns), 0.0015), "全部 30": np.full((nd, ns), 0.0030)}
        s = P["spyC"]; 标200上 = (s > P["s200"])[:, None]; 个200上 = C > P["ma200"]; 强 = P["强"] >= 0.8
        sig1 = 个200上 & 标200上 & (P["rsi2"] < 10) & 池; 走1 = C > P["ma5"]; pr1 = np.nan_to_num(-P["rsi2"], nan=-1e9)
        环3 = (标200上[:, 0] & P["s200升"])[:, None]; 转强 = (P["rel"] > 0) & (np.vstack([np.full((1, ns), np.nan), P["rel"][:-1]]) <= 0); 走3 = C < P["ma100"]
        sig3 = 环3 & 个200上 & 转强 & 池; pr3 = np.nan_to_num(P["强"], nan=-1e9)
        版 = [("融-1 回调类", f"每笔买账户 {int(w*100)}%、最多 {n} 只、不设止损", sig1, pr1, 走1, 0.0, 0, 10, 0, w, n) for w, n in ((0.05, 20), (0.10, 10), (0.15, 6))]
        版 += [("融-1 回调类", "加 2 倍 ATR 止损、每笔亏 1%、最多 10 只", sig1, pr1, 走1, 2.0, 0, 10, 1, 0.0, 10)]
        版 += [("融-3 大波段", "每笔亏 1%、最多 10 只", sig3, pr3, 走3, 3.0, 2, 0, 1, 0.0, 10),
               ("融-3 大波段", "同上 + 只在强弱前 20% 里买、掉出就走", sig3 & 强, pr3, 走3 | (P["强"] < 0.8), 3.0, 2, 0, 1, 0.0, 10)]
        for 条, 档, sig, pr, 走, k, 吊, 天, 份, w, n in 版:
            for cn, FE in 成本.items():
                t0 = time.time()
                eq, 用钱, Ts, Ta, Tb, Tpa, Tpb, Tw, Tpnl, Ttyp = Y.跑(P["O"], P["H"], P["L"], C, P["ATR"], sig, pr, 走, k, 吊, 3.0, 天, 份, w, n, P["d0"], P["d1"], FE)
                e = pd.Series(eq[P["d0"]:P["d1"] + 1]); dd = (e / e.cummax() - 1).min() * 100
                g = Tpnl[Tpnl > 0].sum(); l = -Tpnl[Tpnl < 0].sum(); ann = 年化(P, eq)
                xs = np.array([年化(P, Y.随机重放(P["O"], C, 池, Ta, Tb, Tw, Ttyp, P["d0"], P["d1"], FE, 7000 + q)) for q in range(NREP)])
                gross = (Tpb / Tpa - 1) * 100; 天数 = (Tb - Ta).mean()
                typ2 = (Ttyp == 2) * 1; typR = np.where(Ttyp == 1, 1, 0)       # 重放：盘中止损那天收盘卖，其余那天开盘卖
                z = np.zeros(len(Ta), np.bool_)
                eqR = Y.定票重放(P["O"], C, Ts, Ta, Tb, Tw, typR, 池, P["d0"], P["d1"], FE, 0, False, z)[0]
                best = np.argsort(-Tpnl)[:30]; keep = np.ones(len(Ta), bool); keep[best] = False
                eqX = Y.定票重放(P["O"], C, Ts[keep], Ta[keep], Tb[keep], Tw[keep], typR[keep], 池, P["d0"], P["d1"], FE, 0, False, z[keep])[0]
                后无价 = np.array([not np.isfinite(C[b_:, j_]).any() for j_, b_ in zip(Ts, Tb)])
                零 = (Ttyp == 2) & 后无价; eqZ = Y.定票重放(P["O"], C, Ts, Ta, Tb, Tw, typR, 池, P["d0"], P["d1"], FE, 0, False, 零)[0]
                row = dict(段=段名, 条=条, 档=档, 成本=cn, 每年赚pct=round(ann, 2), 最深亏pct=round(dd, 1), 利润因子=round(g / l, 2) if l > 0 else np.nan,
                           赚钱占比pct=round((Tpnl > 0).mean() * 100, 1), 笔数=len(Tpnl), 平均用钱pct=round(float(np.mean(用钱[P["d0"]:P["d1"] + 1])) * 100, 1),
                           随机挑票每年赚中位pct=round(float(np.median(xs)), 2), 我们排在随机第几分位=round(float((xs < ann).mean() * 100), 1),
                           每笔平均涨跌不含成本pct=round(float(gross.mean()), 3), 平均拿几个交易日=round(float(天数), 1),
                           逐笔原样重放每年赚pct=round(年化(P, eqR), 2), 去掉最好30笔重放每年赚pct=round(年化(P, eqX), 2),
                           没价按最后价了结的笔数=int((Ttyp == 2).sum()), 其中之后再也没有价的=int(零.sum()), 再也没有价的按0算重放每年赚pct=round(年化(P, eqZ), 2))
                rows.append(row); 年表.append(dict(段=段名, 条=条, 档=档, 成本=cn, **逐年(P, eq)))
                print(段名, 条, 档, cn, {k_: row[k_] for k_ in ("每年赚pct", "最深亏pct", "我们排在随机第几分位", "每笔平均涨跌不含成本pct", "去掉最好30笔重放每年赚pct", "没价按最后价了结的笔数")}, f"{time.time()-t0:.0f}s", flush=True)
            pd.DataFrame(rows).to_csv(os.path.join(OUT, "成本重算.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(年表).to_csv(os.path.join(OUT, "成本重算_逐年.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
