#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 out/成绩单_*.json 出成《786》格式的表（markdown 片段 + 一张 csv），给报告用。"""
import glob, io, json, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
段名 = {"一": "2015–2021（7.0 年）", "二": "2005–2014（10.0 年）"}


def 读():
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, "out", "成绩单_*.json"))):
        r = json.load(io.open(f, encoding="utf-8"))
        if "跑失败" in r:
            rows.append(dict(名=r["名"], 段=r["段"], 跑失败=r["跑失败"])); continue
        s = r["结果"]["策略"]; rd = r["结果"].get("随机进场_5次中位", {})
        rows.append(dict(名=r["名"], 段=r["段"], 每年赚=s.get("每年赚pct"), 最深亏=s.get("最深亏损pct"), 最差一年=s.get("最差一年pct"),
                         利润因子=s.get("利润因子"), 赚钱占比=s.get("赚钱的笔pct"), 笔数=s.get("笔数", 0), 平均仓位=s.get("平均仓位pct"),
                         随机每年赚=rd.get("每年赚pct"), 改装记录=json.dumps(r.get("改装记录", {}), ensure_ascii=False)))
    return pd.DataFrame(rows)


def 格(v, pct=True, sign=True):
    if v is None or (isinstance(v, float) and pd.isna(v)): return "—"
    if pct: return (f"{v:+.1f}%" if sign else f"{v:.1f}%")
    return f"{v}"


def 表(df, 名单):
    out = ["| 版本 | 段 | 每年赚 | 最深亏 | 最差一年 | 利润因子 | 赚钱的笔 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for n in 名单:
        for p in ("二", "一"):
            r = df[(df.名 == n) & (df.段 == p)]
            if r.empty: out.append(f"| {n} | {段名[p]} | 还没跑完 |||||||| "); continue
            r = r.iloc[0]
            if "跑失败" in r and isinstance(r.get("跑失败"), str): out.append(f"| {n} | {段名[p]} | 跑失败：{r.跑失败} |||||||| "); continue
            f2 = lambda v, fmt: "—" if v is None or pd.isna(v) else format(v, fmt)
            out.append(f"| {n} | {段名[p]} | {格(r.每年赚)} | {格(r.最深亏)} | {格(r.最差一年)} | {f2(r.利润因子, '.2f')} | {f2(r.赚钱占比, '.1f')}% | {int(r.笔数) if pd.notna(r.笔数) else 0} | {f2(r.平均仓位, '.1f')}% | {格(r.随机每年赚)} |")
    return "\n".join(out)


if __name__ == "__main__":
    df = 读(); df.to_csv(os.path.join(HERE, "out", "总表_1211.csv"), index=False, encoding="utf-8-sig")
    import importlib.util
    sp = importlib.util.spec_from_file_location("R", os.path.join(HERE, "跑_1211.py")); R = importlib.util.module_from_spec(sp); sp.loader.exec_module(R)
    for 前缀 in ("技-5", "技-4", "技-11-行业", "技-11-两日结构", "技-11-XING"):
        print(f"\n### {前缀}\n"); print(表(df, [n for n in R.版本表 if n.startswith(前缀)]))
