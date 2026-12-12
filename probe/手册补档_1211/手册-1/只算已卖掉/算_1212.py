#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1036》第 4 件：基本面每条加一栏「只算已经卖掉的单子」（2015–2021）。不重跑，直接从《788》《1200》的逐笔算。
已卖掉 = 在 2021-12-31 之前出场的（含中途退市、被收购结算的）；期末还拿着 = 窗口最后一天按收盘价算的那些（浮盈 / 浮亏）。"""
import glob, io, json, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
DIRS = [os.path.join(ROOT, "probe/手册重写_1206/out_基本面融合_2015"), os.path.join(ROOT, "probe/手册补档_1211/手册-1/out_基本面融合_2015")]
END = pd.Timestamp("2021-12-31")
def 格(L):
    if not len(L): return {"笔数": 0}
    p = L["net_pnl"].astype(float); r = (L["net_pnl"] / L["notional_in"]).astype(float)
    return {"笔数": int(len(L)), "赚钱占比pct": round(float((p > 0).mean() * 100), 1),
            "利润因子": round(float(p[p > 0].sum() / -p[p < 0].sum()), 2) if (p < 0).any() else None,
            "每笔平均pct": round(float(r.mean() * 100), 2), "合计盈亏占期初资金pct": round(float(p.sum()) / 1e6 * 100, 1)}
行 = []
for d in DIRS:
    for f in sorted(glob.glob(os.path.join(d, "流水_基-*.csv"))):
        n = os.path.basename(f)[3:-4]
        js = os.path.join(d, f"成绩单_{n}.json")
        if not os.path.exists(js): continue
        J = json.load(io.open(js, encoding="utf-8"))
        if "跑失败" in J: continue
        L = pd.read_csv(f)
        if not len(L): continue
        ex = pd.to_datetime(L["exit_date"]); 卖 = L[ex < END]; 持 = L[ex >= END]
        tot = float(L["net_pnl"].sum())
        行.append({"版本": n, "全部": 格(L), "已卖掉": 格(卖), "期末还拿着": 格(持),
                  "期末浮盈占全部盈亏pct": round(float(持["net_pnl"].sum()) / tot * 100, 1) if tot else None,
                  "成绩单每年赚pct": J["结果"]["策略"]["每年赚pct"]})
json.dump(行, io.open(os.path.join(HERE, "只算已卖掉_2015到2021_1212.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for x in 行:
    a, b, c = x["全部"], x["已卖掉"], x["期末还拿着"]
    print(f"{x['版本'][:30]:30s} 全部 {a['笔数']:4d}笔 PF{a.get('利润因子')} | 已卖 {b['笔数']:4d}笔 胜{b.get('赚钱占比pct')} PF{b.get('利润因子')} 均{b.get('每笔平均pct')} 合计{b.get('合计盈亏占期初资金pct')} | 持 {c['笔数']}笔 合计{c.get('合计盈亏占期初资金pct')} 浮盈占{x['期末浮盈占全部盈亏pct']}")
