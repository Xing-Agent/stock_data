# -*- coding: utf-8 -*-
"""从 out/汇总.json 出报告用的表（不手抄）。主表用窄口径（顶 → 熊底，和黄灯卡同一个标准；到顶那天正亮着也算）。"""
import json, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); o = json.load(open(os.path.join(HERE, "out/汇总.json"), encoding="utf-8"))
def V(nm, g): return o[nm][g] if nm in ("黄灯", "红灯") else o["信号"][nm].get(g)
def 总表(g, names):
    L = ["| 信号 | 认出大顶 | 一共亮几次 | 其中落在大跌里 | 虚惊 | 别的（之后跌了一成多、但不是大顶） | 认出时离顶（中间值） |", "|---|---|---|---|---|---|---|"]
    for nm in names:
        v = V(nm, g)
        if not v: continue
        S = v["窄口径"]; m = S["亮时离顶%中位"]
        L.append(f"| {'**'+nm+'**' if nm in ('黄灯','红灯') else nm} | {S['认出']}/{S['真大顶']} | {S['一共亮了几次']} | {S['落在大跌里的次数']} | {S['其中虚惊']} | {S['别的亮灯']-S['其中虚惊']} | {'—' if m is None else f'{m:+.1f}%'} |")
    return "\n".join(L)
def 逐顶(g, names):
    黄 = {r["顶"]: r for r in o["黄灯"][g]["逐顶窄"]}; tops = list(黄)
    L = ["| 信号 | " + " | ".join(f"{t} 顶（整轮 {黄[t]['整轮跌幅%']:+.0f}%）" for t in tops) + " |", "|---" * (len(tops) + 1) + "|"]
    def cell(r, ref):
        if r["第一次亮"] == "没亮": s = "**没亮**"
        else:
            s = f"{r['第一次亮']}{'（顶前就亮着）' if r.get('到顶时已亮着') else ''}，离顶 {r['亮时离顶%']:+.1f}%"
            if ref is not None and ref["第一次亮"] != "没亮":
                d = (pd.Timestamp(r['第一次亮']) - pd.Timestamp(ref['第一次亮'])).days; s += "，和黄灯同一天" if d == 0 else f"，比黄灯{'早' if d < 0 else '晚'} {abs(d)} 天"
            if r["这一轮里亮了几次"] > 1: s += f"，这一轮亮 {r['这一轮里亮了几次']} 次"
        if r.get("顶前6个月内亮过"): s += "；顶前还亮过 " + "、".join(r["顶前6个月内亮过"])
        return s
    for nm in names:
        v = V(nm, g)
        if not v: continue
        R = {r["顶"]: r for r in v["逐顶窄"]}; L.append(f"| {'**'+nm+'**' if nm in ('黄灯','红灯') else nm} | " + " | ".join(cell(R[t], None if nm == '黄灯' else 黄[t]) for t in tops) + " |")
    return "\n".join(L)
单 = ["黄灯", "红灯"] + [k for k in o["信号"] if not any(x in k for x in ("同时", "都亮", "黄灯+", "两个", "任一"))]
组 = ["黄灯", "红灯"] + [k for k in o["信号"] if any(x in k for x in ("同时", "都亮", "黄灯+", "两个", "任一"))]
if __name__ == "__main__":
    for g in ("2007-07起", "1997起（2000 顶近似）", "1987起"):
        print(f"\n@@单 {g}\n" + 总表(g, 单)); print(f"\n@@组 {g}\n" + 总表(g, 组)); print(f"\n@@逐顶单 {g}\n" + 逐顶(g, 单)); print(f"\n@@逐顶组 {g}\n" + 逐顶(g, 组))
