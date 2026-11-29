# -*- coding: utf-8 -*-
"""《861》第三条：「黄灯 + BAA10Y」热力图 —— 看 BAA 门槛 1.0、黄灯 13 周是不是一个孤零零的好点。
格子：BAA10Y 比一年内最低高出 Y（0.4~1.4，每 0.1）× 黄灯「跌破前 N 周最低周收盘」N（10~16 周）。时段 1987-01~2021-12（BAA10Y 1986 起，留一年算「一年内最低」）。
组合 = 黄灯亮着 且 BAA 亮着（BAA：条件满足即亮，连续 20 个交易日不满足才解除；BAA 用前一天的数）；组合本身也是连续 20 天不满足才解除。
每格报：认出几个顶（共 4 个：1987、2000、2007、2020）、一共亮几次、对应几个不同的顶、虚惊拆两类（一年内再跌 6%~10% / 不到 6%）、认出时离顶中间值。
美股只读到 2021-12-31。"""
import os, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("一", os.path.join(HERE, "领先信号对比_1129.py")); A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)


def 拆(D, ev, 起):
    S, T, F = A.评(D, ev, 起)
    if len(F):
        x = F["一年内最多再跌%"]; S["虚惊·跌不到6%"] = int((x > -6).sum()); S["虚惊·跌6%到10%"] = int(((x <= -6) & (x > -10)).sum())
    else: S["虚惊·跌不到6%"] = S["虚惊·跌6%到10%"] = 0
    S["对应几个不同的顶"] = int((T["第一次亮"] != "没亮").sum()) if len(T) else 0
    S["逐顶"] = {r["顶"]: (r["第一次亮"], r.get("亮时离顶%"), r["这一轮里亮了几次"]) for r in T.to_dict("records")}
    S["顶前6个月内亮过"] = {r["顶"]: r.get("顶前6个月内亮过", []) for r in T.to_dict("records")}
    return S


if __name__ == "__main__":
    D, br, hy, baa, v3, vix = A.读数(); idx = D.index; 起 = pd.Timestamp("1987-01-02")
    baar = baa.reindex(idx).ffill(limit=5).shift(1); up = baar - baar.rolling(252, min_periods=120).min()
    res = {"黄灯单独": {}, "格子": {}}
    for N in range(10, 17):
        Y = A.T13.十三周(D, N); Y = [e for e in Y if e["确认"] <= A.封]
        for e in Y: e["确认"] = idx[idx <= e["确认"]][-1]
        res["黄灯单独"][N] = 拆(D, Y, 起); 黄状 = A.灯状态(Y, idx)
        for y10 in range(4, 15):
            yv = y10 / 10; _, b状 = A.事件((up >= yv) & up.notna(), "BAA")
            ev, _ = A.事件(黄状 & b状, "组合")
            res["格子"][f"{N}周|{yv:.1f}"] = 拆(D, ev, 起)
        print(N, flush=True)
    json.dump(res, open(os.path.join(OUT, "热力图_黄灯加BAA.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    # 打印三张表：认出几个顶、虚惊（两类合计）、认出时离顶中间值
    for 名, f in (("认出几个顶（共4）", lambda S: f"{S['认出']}"), ("虚惊（跌不到6% + 跌6~10%）", lambda S: f"{S['虚惊·跌不到6%']}+{S['虚惊·跌6%到10%']}"),
                  ("一共亮几次", lambda S: f"{S['一共亮了几次']}"), ("认出时离顶中间值%", lambda S: "—" if S['亮时离顶%中位'] is None else f"{S['亮时离顶%中位']:.1f}")):
        print("\n" + 名); print("N周\\Y | " + " | ".join(f"{y/10:.1f}" for y in range(4, 15)) + " | 黄灯单独")
        for N in range(10, 17): print(f"{N} | " + " | ".join(f(res["格子"][f"{N}周|{y/10:.1f}"]) for y in range(4, 15)) + " | " + f(res["黄灯单独"][N]))
    print("DONE")
