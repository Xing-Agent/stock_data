# -*- coding: utf-8 -*-
"""1987–2004 每次回撤超 10%，低点那天几条规则（买回用不缺数的那几种）在不在空仓。"""
import os, sys, importlib, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
M = importlib.import_module("往前到1987_1207"); 案 = importlib.import_module("案卷_1206")
D, ex = M.读数("1984-01-01", "2004-12-31"); C = D.C
T = pd.read_csv(os.path.join(HERE, "out/每一趟_纳指综合_1987起.csv"))
eps = [e for e in 案.回撤们(C, 起="1986-06-01") if pd.Timestamp("1986-10-01") <= e["高点日"] <= pd.Timestamp("2004-12-31")]
看 = [("急跌熔断（默认）", "v1①站回颈线"), ("急跌熔断（默认）", "v1③站回200日线3天"), ("v2 派发顶（默认，形态+VIX+宽度）", "v1①站回颈线"), ("v1 派发顶（默认）", "v1③站回200日线3天")]
rows = []
for k, e in enumerate(eps, 1):
    row = dict(第几次=k, 高点日=str(e["高点日"].date()), 低点日=str(e["低点日"].date()), 跌幅pct=e["跌幅pct"], 跌了几天=e["跌了几天"], 收复用了几天=e["收复用了几天"])
    for 名, 买 in 看:
        x = T[(T.规则 == 名) & (T.买回 == 买)]; 在 = "在场"
        for y in x.itertuples():
            s = pd.Timestamp(y.卖出日); ee = pd.Timestamp(y.买回日) if y.买回日 != "到2021年底没买回" else C.index[-1]
            if s <= e["低点日"] < ee:
                best = (C[C.index < s].iloc[-1] - e["低点"]) / (e["高点"] - e["低点"]); 在 = f"空仓（{y.卖出日}卖，躲掉后{best*100:.0f}%）"
        row[名.split("（")[0] + "·" + 买] = 在
    rows.append(row)
o = pd.DataFrame(rows); o.to_csv(os.path.join(HERE, "out/每次回撤躲没躲_1987-2004.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.unicode.east_asian_width", True); print(o.to_string(index=False))
