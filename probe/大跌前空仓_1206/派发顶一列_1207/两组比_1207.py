# -*- coding: utf-8 -*-
"""Lin 认完以后跑：读 out/派发顶一列_64次.csv 的「Lin认」一栏（填「有」/「没有」，其余不算），两组比跌了多久、多深、见底后多久收复、有没有 V 回。
V 回 = 低点后 20 天反弹 ≥ 10% 且之后 50 天没再回头探底（回头再探底 = 低点后 10~60 天里收盘到过低点 3% 以内，和《915》同一个口径）。
用法：python3 两组比_1207.py"""
import os, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); FR = os.path.join(os.path.dirname(HERE), "主策略_往前到1971_1206")
o = pd.read_csv(os.path.join(HERE, "out/派发顶一列_64次.csv")); z = pd.read_csv(os.path.join(FR, "逐次_1971起.csv"))
o = o.join(z[["低点后20天反弹", "回头再探底"]]); o["V回"] = (o.低点后20天反弹 >= 10) & (~o.回头再探底.astype(bool))
o["Lin认"] = o.Lin认.astype(str).str.strip()
for 组, g in o[o.Lin认.isin(["有", "没有"])].groupby("Lin认"):
    print(f"\n== Lin 认「{组}」 {len(g)} 次 ==")
    print(g[["第几次", "高点", "低点", "跌幅pct", "跌了几天", "收复几天", "低点后20天反弹", "回头再探底", "V回"]].to_string(index=False))
    print("跌幅中位", g.跌幅pct.median(), "最深", g.跌幅pct.min(), "| 跌了几天中位", g.跌了几天.median(), "| 收复几天中位", g.收复几天.median(),
          "| V 回", int(g.V回.sum()), "/", len(g))
