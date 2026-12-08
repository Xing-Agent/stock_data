# -*- coding: utf-8 -*-
"""v4 每一步出手的时候离高点跌了多少、这一轮跌幅走掉了几成（和 v3 的 40%~72% 比）；左侧减错几次、代价；C 每次接的之后 20/60 天走势。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); sys.path.insert(0, UP); 案 = importlib.import_module("案卷_1206")
sys.path.insert(0, os.path.join(UP, "往前到1987_1207")); 往 = importlib.import_module("往前到1987_1207")
a = pd.read_csv(os.path.join(HERE, "out/v4每一步_默认档.csv"))
价 = {t: 案.读(t).C for t in ("SPY", "QQQ")}; D, _ = 往.读数("1993-01-01", "2004-12-31"); 价["纳指"] = D.C
rows = []
for _, r in a.iterrows():
    k = "纳指" if r.指数.startswith("纳指") else r.指数; C = 价[k]; d = pd.Timestamp(r.日期)
    eps = 案.回撤们(C, 起=str(C.index[0].date()))
    e = [x for x in eps if x["高点日"] <= d <= x["低点日"]]
    if e:
        e = e[0]; frac = (e["高点"] - C[d]) / (e["高点"] - e["低点"]) * 100
        rows.append({**r.to_dict(), "在哪次回撤里": f"{e['高点日'].date()}→{e['低点日'].date()}（{e['跌幅pct']}%）", "这一轮走掉了几成pct": round(frac, 0)})
    else: rows.append({**r.to_dict(), "在哪次回撤里": "不在 10% 以上的回撤里", "这一轮走掉了几成pct": np.nan})
o = pd.DataFrame(rows); o.to_csv(os.path.join(HERE, "out/v4每一步_出手位置.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.unicode.east_asian_width", True); pd.set_option("display.max_rows", 400)
for 档 in o.档.unique():
    for (ix, 组), g in o[o.档 == 档].groupby(["指数", "组"], sort=False):
        if 组 != "A+B": continue
        print("\n==", 档, ix[:6], 组)
        for 动作 in ("A 左侧减", "A 右侧减", "A 清零", "A 站回又收阴破前低：剩下的也减"):
            x = g[g.动作 == 动作]; xi = x[x.在哪次回撤里 != "不在 10% 以上的回撤里"]
            print(f"  {动作}: 共 {len(x)} 次，落在 10% 以上回撤里的 {len(xi)} 次；离一年高点中位 {x.离一年高点pct.median()}%；落在回撤里的那些走掉几成：中位 {xi['这一轮走掉了几成pct'].median()}%，" +
                  "，".join(f"{r.日期}({r['这一轮走掉了几成pct']:.0f}%)" for _, r in xi.iterrows()))
