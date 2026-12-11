#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预备-盯盘 · 手册补档 · 出表：读 out_*/成绩单_*.json 和流水，出《786》格式的并排表（每年赚、最深亏、最差一年、利润因子、赚钱的笔数占比、
笔数、平均用了多少钱、随机挑票每年赚），外加几样零件自己的计数（加了几次仓、平一半多少笔、止损被抬过的笔数、大盘开着的日子占比）。"""
import io, os, sys, json, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 变体_1211 as V
段们 = ["2005-2014", "2015-2021"]
rows = []
for 名, (底, z) in V.V.items():
    for 段 in 段们:
        p = os.path.join(HERE, f"out_{段}", f"成绩单_{名}.json")
        if not os.path.exists(p): rows.append(dict(版本=名, 段=段, 状态="没跑完")); continue
        r = json.load(io.open(p, encoding="utf-8"))
        if "跑失败" in r: rows.append(dict(版本=名, 段=段, 状态="失败：" + r["跑失败"][:80])); continue
        s = r["结果"]["策略"]; rnd = r["结果"].get("随机进场_5次中位", {})
        d = dict(版本=名, 底版=底, 段=段, 每年赚pct=s["每年赚pct"], 最深亏pct=s["最深亏损pct"], 最差一年pct=s["最差一年pct"],
                 利润因子=s["利润因子"], 赚钱的笔数占比pct=s["赚钱的笔pct"], 笔数=s["笔数"], 平均用了多少钱pct=s["平均仓位pct"],
                 随机挑票每年赚pct=rnd.get("每年赚pct"), 状态="ok")
        fl = glob.glob(os.path.join(HERE, f"out_{段}", f"流水_*_{名}.csv"))
        if fl:
            L = pd.read_csv(fl[0])
            if "n_adds" in L:
                d["加过仓的笔数"] = int((L.n_adds > 0).sum()); d["一共加了几次"] = int(L.n_adds.sum())
            if any(k in z for k in ("三十周", "箱底")):
                d["止损被抬过的笔数"] = int((L.stop_at_exit > L.initial_stop + 1e-9).sum())
            d["碰止损走的笔数pct"] = round(float((L.reason == "止损").mean() * 100), 1)
            d["平均拿几天"] = round(float(L.holding_days.mean()), 1)
        rows.append(d)
T = pd.DataFrame(rows)
T.to_csv(os.path.join(HERE, "补档_成绩总表_1211.csv"), index=False, encoding="utf-8-sig")
print(T[[c for c in ("版本", "段", "每年赚pct", "最深亏pct", "最差一年pct", "利润因子", "赚钱的笔数占比pct", "笔数", "平均用了多少钱pct", "随机挑票每年赚pct",
                     "加过仓的笔数", "一共加了几次", "止损被抬过的笔数", "碰止损走的笔数pct", "平均拿几天", "状态") if c in T]].to_string())
