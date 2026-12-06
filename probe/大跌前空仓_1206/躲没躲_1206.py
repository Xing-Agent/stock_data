# -*- coding: utf-8 -*-
"""《965》：案卷里每一次回撤，几种规则在低点那天在不在空仓、躲掉了这次回撤的几成（跑批-3）"""
import os, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
案 = pd.read_csv(os.path.join(HERE, "out_案卷/案卷.csv")); 趟 = pd.read_csv(os.path.join(HERE, "out_指数/每一趟.csv"))
import importlib, sys; sys.path.insert(0, HERE); A = importlib.import_module("案卷_1206")
规则们 = [("两条轨道（v2 默认+VIX+宽度、熔断 默认）", "A或B"), ("急跌熔断（默认）", "A或B"), ("v2 派发顶（默认，形态+VIX+宽度）", "A或B"), ("v1 派发顶（默认）", "v1③站回200日线3天")]
rows = []
for t in ("SPY", "QQQ"):
    C = A.读(t).C
    for r in 案[案.指数 == t].itertuples():
        row = dict(指数=t, 第几次=r.第几次, 高点日=r.高点日, 低点日=r.低点日, 跌幅pct=r.跌幅pct)
        for 名, 买 in 规则们:
            x = 趟[(趟.指数 == t) & (趟.规则 == 名) & (趟.买回 == 买) & (趟.加对冲 == False)]
            pk, tr = C.loc[r.高点日], C.loc[r.低点日]; best = 0.0; 在 = "在场"
            for y in x.itertuples():
                s = pd.Timestamp(y.卖出日); e = pd.Timestamp(y.买回日) if y.买回日 != "到2021年底没买回" else C.index[-1]
                if s <= pd.Timestamp(r.低点日) < e:
                    在 = f"空仓（{y.卖出日} 卖）"
                    best = (C[C.index < s].iloc[-1] - tr) / (pk - tr)   # 卖之前那天收盘到低点这段占整次回撤的几成
            row[名.split("（")[0] + "·" + 买] = 在 + (f"，躲掉后 {best*100:.0f}%" if 在 != "在场" else "")
        rows.append(row)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "out_指数/每次回撤躲没躲.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40); print(pd.DataFrame(rows).to_string())
