"""把 out/ 里的成绩单和流水整理成《786》那张表的格式 + 离场原因、拿几天、大盘分格。"""
import io, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/home/claude/stock_data/probe/手册重写_1206")
import 出总表_1206 as T
up = T.spy200(); O = os.path.join(HERE, "out"); 段对 = {"05-14": ("二", "2005–2014"), "15-21": ("一", "2015–2021")}
名单 = ["技-10", "技-10-原著-拿2天走", "技-10-原著-拿3天走", "技-10-原著-拿4天走", "技-10-原著-拿5天走",
      "技-13", "技-13-原著-四重离场", "技-13-原著-三重离场-去掉价格翻转", "技-8", "技-8-原著-3天不启动就走", "技-8-原著-4天不启动就走", "技-8-原著-5天不启动就走", "技-8-横3周", "技-8-横3周-原著-3天不启动就走", "技-8-横3周-原著-4天不启动就走", "技-8-横3周-原著-5天不启动就走"]
行 = []; 细 = {}
for 名 in 名单:
    for 段, (pre, 段名) in 段对.items():
        f = os.path.join(O, f"成绩单_{段}_{名}.json")
        if not os.path.exists(f): 行.append(dict(版本=名, 段=段名, 缺="没跑出来")); continue
        rec = json.load(io.open(f, encoding="utf-8"))
        if "跑失败" in rec: 行.append(dict(版本=名, 段=段名, 缺=rec["跑失败"])); continue
        lf = os.path.join(O, f"流水_{pre}_{名}.csv"); L = pd.read_csv(lf) if os.path.exists(lf) else None
        s = T.一段(rec, L, up)
        hd = L["holding_days"]; rs = L["reason"].value_counts(normalize=True).mul(100).round(1).to_dict()
        行.append(dict(版本=名, 段=段名, 年数=s["年数"], 每年赚=s["每年赚pct"], 最深亏=s["最深亏损pct"], 最差一年=s["最差一年pct"], 利润因子=s["利润因子"],
                      赚钱占比=s["胜率pct"], 笔数=s["笔数"], 平均仓位=s["平均仓位pct"], 随机中位=s["随机进场每年赚_中位pct"], 随机5次=s["随机进场每年赚_5次"],
                      拿几天中位=float(hd.median()), 拿几天平均=round(float(hd.mean()), 1)))
        细[f"{名}|{段名}"] = {"离场原因pct": rs, "大盘分格": s["大盘分格"],
                            "赚得最多的5笔占总净利pct": round(float(L["net_pnl"].nlargest(5).sum() / L["net_pnl"].sum() * 100), 1) if L["net_pnl"].sum() > 0 else None}
D = pd.DataFrame(行); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(D.drop(columns=["随机5次"], errors="ignore").to_string())
for k, v in 细.items(): print(k, json.dumps(v, ensure_ascii=False))
D.to_csv(os.path.join(HERE, "总表_1211.csv"), index=False); json.dump(细, io.open(os.path.join(HERE, "细_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
