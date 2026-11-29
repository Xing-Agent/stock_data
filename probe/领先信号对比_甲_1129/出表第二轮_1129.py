# -*- coding: utf-8 -*-
"""第二轮报告用的表，全部从 json 生成。"""
import json, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); o = json.load(open(os.path.join(HERE, "out/第二轮_汇总.json"), encoding="utf-8"))
bf = json.load(open(os.path.join(HERE, "out/补测1953_黄灯加BAA.json"), encoding="utf-8"))
def V(k, g): return o["黄灯"][g] if k == "黄灯" else o["信号"][k].get(g)
def 顶格(S, t, 黄S):
    r = S["逐顶"][t]
    if r[0] == "没亮":
        pre = S.get("顶前6个月内亮过", {}).get(t, [])
        return "没亮" + (f"（顶前亮过 {len(pre)} 次，最近一次 {pre[-1]}）" if pre else "")
    s = f"{r[0]}，离顶 {r[1]:+.1f}%"; y = 黄S["逐顶"][t]
    if y[0] != "没亮" and S is not 黄S:
        d = (pd.Timestamp(r[0]) - pd.Timestamp(y[0])).days; s += "，和黄灯同一天" if d == 0 else f"，比黄灯{'早' if d < 0 else '晚'} {abs(d)} 天"
    return s
def 表(g, keys):
    Y = o["黄灯"][g]; tops = list(Y["逐顶"])
    L = ["| 信号 | 认出 | 一共亮几次 / 落在大跌里 | 虚惊：跌不到 6% / 跌 6%~10% | " + " | ".join(f"{t} 顶" for t in tops) + " |", "|---" * (4 + len(tops)) + "|"]
    for k in keys:
        S = V(k, g)
        if not S: continue
        L.append(f"| {'**黄灯**' if k == '黄灯' else k} | {S['认出']}/{S['真大顶']} | {S['一共亮了几次']} / {S['落在大跌里的次数']} | {S['虚惊·跌不到6%']} / {S['虚惊·跌6%到10%']} | " + " | ".join(顶格(S, t, Y) for t in tops) + " |")
    return "\n".join(L)
def 简表(g, keys):
    L = ["| 信号 | 认出 | 一共亮几次 / 落在大跌里 | 虚惊：跌不到 6% / 跌 6%~10% | 认出时离顶（中间值） |", "|---|---|---|---|---|"]
    for k in keys:
        S = V(k, g)
        if not S: continue
        m = S["亮时离顶%中位"]; L.append(f"| {k} | {S['认出']}/{S['真大顶']} | {S['一共亮了几次']} / {S['落在大跌里的次数']} | {S['虚惊·跌不到6%']} / {S['虚惊·跌6%到10%']} | {'—' if m is None else f'{m:+.1f}%'} |")
    return "\n".join(L)
def vix():
    L = ["| VIX 确认的写法 | 黄灯一亮就减：减几次 / 虚惊（<6% / 6~10%） | 等 VIX 也亮才减：减几次 / 虚惊 | 2007 顶多跌 | 2020 顶多跌 |", "|---|---|---|---|---|"]
    for k, v in o["VIX用法比较（2007-07起）"].items():
        a, b, m = v["黄灯一亮就减"], v["等VIX也亮才减"], v["大顶上多跌了多少"]
        f = lambda x: "—" if x is None else (f"{x['多跌了%']:+.1f}%（晚 {x['晚了几天']} 天）")
        L.append(f"| {k.replace('VIX÷VIX3M·','')} | {a['一共亮了几次']} / {a['虚惊·跌不到6%']}+{a['虚惊·跌6%到10%']} | {b['一共亮了几次']} / {b['虚惊·跌不到6%']}+{b['虚惊·跌6%到10%']} | {f(m.get('2007-10-09'))} | {f(m.get('2020-02-19'))} |")
    return "\n".join(L)
def 补(段, Ys=("0.5", "0.7", "1.0")):
    r = bf[段]; Y = r["黄灯单独"]["13"]; tops = list(Y["逐顶"])
    L = ["| | 认出 | 一共亮几次 | 虚惊（<6% / 6~10%） | " + " | ".join(f"{t[:4]}" for t in tops) + " |", "|---" * (4 + len(tops)) + "|"]
    def row(n, S): return f"| {n} | {S['认出']}/{S['真大顶']} | {S['一共亮了几次']} | {S['虚惊·跌不到6%']} / {S['虚惊·跌6%到10%']} | " + " | ".join("没亮" if S["逐顶"][t][0] == "没亮" else f"{S['逐顶'][t][1]:+.0f}%" for t in tops) + " |"
    L.append(row("**黄灯单独（13 周）**", Y))
    for y in Ys: L.append(row(f"BAA 单独 升 {y}", r["BAA单独"][y]))
    for y in Ys: L.append(row(f"黄灯 + BAA 升 {y}", r["格子"][f"13周|{y}"]))
    return "\n".join(L)
def 热(段):
    r = bf[段]; L = ["| 黄灯周数 \\ BAA 门槛 | " + " | ".join(f"{y/10:.1f}" for y in range(4, 15)) + " |", "|---" * 12 + "|"]
    for N in range(10, 17): L.append(f"| {N} 周 | " + " | ".join(f"{(S:=r['格子'][f'{N}周|{y/10:.1f}'])['认出']}顶·{S['虚惊·跌不到6%']+S['虚惊·跌6%到10%']}惊" for y in range(4, 15)) + " |")
    return "\n".join(L)
if __name__ == "__main__":
    主 = ["黄灯", "552宽度<50%", "宽度A·离高点2%·<40%", "宽度B·背离10点", "HYG÷IEF·回撤3%（预警）", "HYG÷IEF·回撤5%（确认）", "HYG÷IEF·跌破50日线且50日线向下",
          "552·BAA10Y升1.0", "BAA10Y·站上50日线+升0.5", "BAA10Y·Z值>1.5", "黄灯+BAA升0.5（警惕）", "黄灯+BAA升1.0（确认）", "VIX÷VIX3M·≥1.00连3天+破50日线"]
    print("@@主2007\n" + 表("2007-07起", 主))
    print("@@主1997\n" + 表("1997起（2000 顶近似）", [k for k in 主 if "HYG" not in k and "VIX" not in k]))
    print("@@主1987\n" + 表("1987起", [k for k in 主 if "BAA" in k or k == "黄灯"]))
    print("@@VIX\n" + vix())
    print("@@补周\n" + 补("周度·全段")); print("@@补月\n" + 补("月度·全段", ("0.4", "0.7", "1.0")))
    print("@@热日\n" + 热("日度·1987起")); print("@@热周\n" + 热("周度·全段")); print("@@热月\n" + 热("月度·全段"))
    for g in ("2007-07起", "1997起（2000 顶近似）", "1987起"): print(f"@@全{g}\n" + 简表(g, ["黄灯"] + list(o["信号"])))
