# -*- coding: utf-8 -*-
"""接《派发顶二版_1208.py》的输出：Lin 三类怎么归、机器和 Lin / Gemini 对一遍、各类跌多久跌多深多久收复有没有 V 回、跌破后站回颈线拆开数。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); FR = os.path.join(os.path.dirname(HERE), "主策略_往前到1971_1206")
o = pd.read_csv(os.path.join(OUT, "派发顶二版_64次_1208.csv")); z = pd.read_csv(os.path.join(FR, "逐次_1971起.csv"))
o = o.join(z[["低点后20天反弹", "回头再探底", "组"]])
o["V回"] = (o.低点后20天反弹 >= 10) & (~o.回头再探底.astype(bool))
中继_Lin说的 = {2, 9, 17, 25, 30, 31, 38, 39, 46}; 小周期 = {20, 21, 23, 25, 30}
def lin三类(r):
    k = r.第几次
    if k in 中继_Lin说的: return "下跌中继", "Lin 写的"
    if r.Lin认 == "算": return "派发顶", "Lin 点了算"
    if r.Lin认 == "不算":
        if r.组 == "熊市途中的反弹高点" or r["机器四类_5%"] == "下跌中继": return "下跌中继", "Lin 点了不算、没写哪类；高点前一年是跌的 / 在向下的 200 日线下，按位置归"
        return "没有顶的急跌", "Lin 点了不算" + ("（他写「上涨中继」）" if k == 12 else "")
    return "说不准", "Lin 点了说不准 / 没点"
o[["Lin三类", "Lin三类怎么归的"]] = o.apply(lambda r: pd.Series(lin三类(r)), axis=1)
o["小周期标记"] = o.第几次.map(lambda k: "日线看不出、Lin 说小周期有" if k in 小周期 else "")
gm = {"大型派发顶": "派发顶", "小派发顶": "派发顶", "下跌中继": "下跌中继", "急跌": "没有顶的急跌", "说不准": "说不准"}
o["Gemini三类"] = o.Gemini认.map(gm)
for t in (3, 4, 5):
    o[f"机器三类_{t}%"] = o[f"机器四类_{t}%"].map(lambda s: "派发顶" if "派发顶" in s and "3~8" not in s else ("下跌中继" if s == "下跌中继" else ("没有顶的急跌" if s == "没有顶的急跌" else "离一年高点3~8%")))
o.to_csv(os.path.join(OUT, "派发顶二版_64次_带三类_1208.csv"), index=False, encoding="utf-8-sig")

def 对(a, b, 名a, 名b, 去=("说不准",)):
    m = o[~o[a].isin(去) & ~o[b].isin(去) & o[a].notna() & o[b].notna()]
    ok = (m[a] == m[b]); bad = m[~ok]
    print(f"{名a} 对 {名b}：能比的 {len(m)} 次，一致 {ok.sum()} 次（{ok.mean()*100:.0f}%）；对不上：" + "，".join(f"#{r.第几次}({r[a]}/{r[b]})" for _, r in bad.iterrows()))
for t in (3, 4, 5):
    对(f"机器三类_{t}%", "Lin三类", f"机器{t}%", "Lin")
    对(f"机器四类_{t}%", "Gemini认", f"机器{t}%（四类）", "Gemini（四类）")
    对(f"机器三类_{t}%", "Gemini三类", f"机器{t}%（三类）", "Gemini（三类）")
对("Lin三类", "Gemini三类", "Lin", "Gemini")
o["Gemini认四类"] = o.Gemini认.replace({"急跌": "没有顶的急跌"})
for t in (3, 4, 5):
    m = o[o.Gemini认 != "说不准"]; ok = m[f"机器四类_{t}%"] == m.Gemini认四类
    print(f"机器{t}% 对 Gemini 四类（急跌同名）：{len(m)} 次一致 {ok.sum()}（{ok.mean()*100:.0f}%）；对不上：" + "，".join(f"#{r.第几次}({r[f'机器四类_{t}%']}/{r.Gemini认四类})" for _, r in m[~ok].iterrows()))

def 组表(col, 名):
    print(f"\n== 按{名}分 ==")
    for k, g in o.groupby(col, sort=False):
        print(f"{k:<14} {len(g):>3} 次 | 跌了几天中位 {g.跌了几天.median():.0f} | 跌幅中位 {g.跌幅pct.median():.1f}% 最深 {g.跌幅pct.min():.1f}% | 收复几天中位 {g.收复几天.median():.0f} | 收回一半中位 {g.收回一半几天.median():.0f} | V回 {int(g.V回.sum())}/{len(g)} | #" + ",".join(str(i) for i in g.第几次))
组表("Lin三类", "Lin 三类"); 组表("Gemini认", "Gemini"); 组表("机器四类_5%", "机器（5%）"); 组表("机器四类_3%", "机器（3%）")
print("\n== 跌破后（3% 档） ==")
print(o.跌破后.value_counts().to_string())
print("一版初判「有」13 次：", o[o.一版初判 == "有"].跌破后.value_counts().to_dict())
print(pd.crosstab(o.Lin三类, o.跌破后).to_string())
print(pd.crosstab(o.Gemini认, o.跌破后).to_string())
