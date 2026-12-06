#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""出《788》（基本面 23 条 + 融合 3 条 · 对内）《789》（对外）。文字来自 正文内容_基本面_1206.py，数字全从结果文件读。"""
import glob, io, json, os, re, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); BOOK = os.path.join(ROOT, "手册")
sys.path.insert(0, HERE)
import 正文内容_基本面_1206 as C
import 写手册_1206 as T          # 复用工具表、标签、去内部、七步名

段 = {"2009": "2009–2014", "2015": "2015–2021"}
背景 = {"2009": "2009–2014 那段是 2008 年大跌之后的修复和慢涨（2011 年夏有一次两成左右的回调）；基本面这一段从 2009 年才有财报，融合 3 条是纯技术，从 2005 年起跑满十年、含 2008 年",
        "2015": "2015–2021 那段基本是一路大涨，中间 2020 年 3 月急跌三成多、几个月就收复"}
附表 = []
可跑 = json.load(io.open(os.path.join(ROOT, "probe/基本面跑批_1106/可跑率_2009.json"), encoding="utf-8"))

def spy200():
    s = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"].loc[:"2021-12-31"]
    return (s > s.rolling(200).mean()).shift(1)
UP = spy200()

def 读(seg, 臂):
    d = os.path.join(HERE, f"out_基本面融合_{seg}")
    f = os.path.join(d, f"成绩单_{臂}.json")
    if not os.path.exists(f): return None, None
    r = json.load(io.open(f, encoding="utf-8"))
    lf = os.path.join(d, f"流水_{臂}.csv")
    L = pd.read_csv(lf) if os.path.exists(lf) and os.path.getsize(lf) > 5 else None
    return r, L

def 逐笔(L):
    if L is None or not len(L): return None
    p = L["net_pnl"].astype(float); r = (L["net_pnl"] / L["notional_in"]).astype(float)
    return {"笔数": len(L), "胜率": round(float((p > 0).mean() * 100), 1), "PF": round(float(p[p > 0].sum() / -p[p < 0].sum()), 2) if (p < 0).any() else None, "均": round(float(r.mean() * 100), 2)}

不跑 = {("2009", "基-1_格雷厄姆防御七条·回看10年"): "**这一段数据不够**（要回看 10 年财报，财报从 2009 年起，最早 2019 年才能选出第一只）",
       ("2015", "基-1_格雷厄姆防御七条·回看10年"): "**这一段数据不够**（同上，最早 2019 年才能选出第一只，这一段只剩不到 3 年）",
       ("2009", "基-1_格雷厄姆防御七条·回看7年"): "**这一段数据不够**（回看 7 年，最早 2016 年才能选）",
       ("2009", "基-1_格雷厄姆防御七条·回看5年"): "**这一段数据不够**（回看 5 年，最早 2014 年才能选，这一段只剩 1 年）"}

def 一行(seg, 臂, 档, 对外=False):
    名 = "" if 对外 else 臂
    if (seg, 臂) in 不跑: return f"| {档} | {名} | {段[seg]} | {不跑[(seg, 臂)]} | | | | | | | |", None
    r, L = 读(seg, 臂)
    if r is None: return f"| {档} | {名} | {段[seg]} | 还在跑 | | | | | | | |", None
    if "跑失败" in r:
        why = "没跑出来：这种写法我们的测试程序还没实现" if "引擎没实现" in r["跑失败"] else ("**这一段数据不够**" if r["跑失败"].startswith("没跑：2009") else "跑失败")
        return f"| {档} | {名} | {段[seg]} | {why} | | | | | | | |", None
    s = r["结果"]["策略"]; rnd = (r["结果"].get("随机进场_5次中位") or {}).get("每年赚pct")
    first = r.get("第一笔进场")
    if not s.get("笔数"):
        return f"| {档} | {名} | {段[seg]} | 一笔都没有 | | | | | | | |", None
    s2 = (r["结果"].get("从第一笔进场算起") or s)
    f = T.f
    if seg == "2009" and not 臂.startswith("融-"):
        附表.append(f"| {臂} | {first} | {f(s2['每年赚pct'])} | {f(s2['最深亏损pct'])} | {s['利润因子']} | {s['赚钱的笔pct']}% | {s['笔数']} | {s['平均仓位pct']}% | {f(rnd)} |")
        return f"| {档} | {名} | {段[seg]} | **这一段数据不够**（财报库缺这几年退市的公司，见{'附表' if not 对外 else '开头「怎么读」'}） | | | | | | | |", None
    年 = round((pd.Timestamp(r["窗口"].split(" → ")[1]) - pd.Timestamp(first)).days / 365.25, 1)
    if 年 < 4 or s["笔数"] < 30:
        return f"| {档} | {名} | {段[seg]}（第一笔 {first[:4]} 年） | **这一段数据不够**（只有 {年} 年、{s['笔数']} 笔） | | | | | | | |", L
    s2 = (r["结果"].get("从第一笔进场算起") or s)
    f = T.f
    w0, w1 = r["窗口"].split(" → ")
    return (f"| {档} | {名} | {w0[:4]}–{w1[:4]}（第一笔 {first[:4]} 年，算 {年} 年） | {f(s2['每年赚pct'])} | {f(s2['最深亏损pct'])} | {f(s2['最差一年pct'])} | "
            f"{s['利润因子']} | {s['赚钱的笔pct']}% | {s['笔数']} | {s['平均仓位pct']}% | {f(rnd)} |"), L

def 成绩表(条, 对外=False):
    h = ("| 档 | 版本 | 哪一段 | 每年赚 | 最深亏 | 最差一年 | 利润因子 | 赚钱的笔数占比 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |" if not 对外 else
         "| 做法 | | 哪一段 | 每年赚 | 最深亏 | 最差一年 | 赚的钱 ÷ 亏的钱 | 赚钱的笔数占比 | 笔数 | 平均用了多少钱 | 同样时间随机挑票 |")
    rows = [h, "|---" * 11 + "|"]; 格 = []
    for 档, 臂, _ in 条["版本"]:
        for seg in ("2009", "2015"):
            line, L = 一行(seg, 臂, C.档名[档], 对外); rows.append(line)
            if L is not None and not 对外:
                f = UP.reindex(pd.to_datetime(L["entry_date"])).values
                a, b = 逐笔(L[f == True]), 逐笔(L[f == False])
                def c(x): return "—" if not x else f"{x['笔数']} / {x['胜率']}% / {x['PF'] if x['PF'] is not None else '—'} / {x['均']:+.2f}%"
                格.append(f"| {臂} | {'2005–2014' if (seg == '2009' and 臂.startswith('融-')) else 段[seg]} | {c(a)} | {c(b)} |")
    out = "\n".join(rows)
    if 格:
        out += "\n\n按标普 200 日线分开（进场前一天收盘在线上 / 线下；笔数 / 赚钱占比 / 利润因子 / 每笔平均）：\n\n| 版本 | 哪一段 | 线上 | 线下 |\n|---|---|---|---|\n" + "\n".join(格)
    return out

def 覆盖(条):
    for 档, 臂, _ in 条["版本"]:
        k = 臂.split("·")[0]
        if k in 可跑:
            return f"这一条要用到的科目（{'、'.join(可跑[k]['零件'])}），2009–2025 那段平均有 {可跑[k]['★可跑率pct']}% 的「票 × 天」算得出（其余是财报缺科目）。"
    return ""

def 七步(条, 对外=False):
    L = ["| 哪一步 | 原著怎么写 | 行业常见做法 | 我们调过的 |", "|---|---|---|---|"]
    for k, (a, b, c) in zip(T.七步名, 条["七步"]):
        if 对外: b = b.replace("（推演）", "（行业常见做法，书上没写死）")
        L.append(f"| {k} | {a} | {b} | {c} |")
    return "\n".join(L)

def 一节(条, 对外, 好用别用):
    O = [f"### {条['名'] if 对外 else 条['号'] + ' · ' + 条['名']}\n\n出处：{条['人']}\n\n**一句话**　{条['一句话']}\n\n"]
    O.append(("**试了哪几种做法**\n\n" if 对外 else "**跑了哪几个版本**\n\n") + "\n".join(
        (f"- {C.档名[a]}：{T.去内部(c)}" if 对外 else f"- {C.档名[a]}：`{b}` —— {c}") for a, b, c in 条["版本"]) + "\n\n")
    O.append("**七步怎么做**\n\n" + (T.去内部(七步(条, True)) if 对外 else 七步(条)) + f"\n\n{T.去内部(条['差在哪']) if 对外 else '差在哪：' + 条['差在哪']}\n\n")
    O.append(f"**{'拿过去的数据试过的成绩' if 对外 else '成绩'}**（{背景['2009']}；{背景['2015']}）\n\n" + 成绩表(条, 对外) + "\n\n")
    if not 对外 and 覆盖(条): O.append(f"数据覆盖：{覆盖(条)}\n\n")
    O.append(f"**什么时候好用，什么时候别用**　{T.去内部(好用别用) if 对外 else 好用别用}\n\n")
    if 条.get("工具"):
        O.append(("**可以搭配的小工具**\n\n" if 对外 else "**配哪些小工具**\n\n") + T.去内部(T.工具段(条, 对外)) + "\n\n")
    O.append(("**要知道的**\n\n" if 对外 else "**老实话**\n\n") + "\n".join(f"- {T.去内部(x) if 对外 else x}" for x in 条["老实话"]) + "\n\n---\n\n")
    return "".join(O)

def 写(对外, 好用别用表, 头):
    O = [头]
    O.append("## 基本面 · 能拿过去的数据试的 11 条\n\n" if 对外 else "## 一、基本面能跑的 11 条\n\n")
    for 条 in C.基本面: O.append(一节(条, 对外, 好用别用表.get(条["号"], "经验：见老实话。")))
    O.append("## 基本面 · 还不能拿数据试的 12 条\n\n" if 对外 else "## 二、基本面跑不了的 12 条\n\n")
    O.append("这些方法要么靠人判断（调研、读附注、判断管理层），要么要我们没有的数据。它们在产品里当**检查清单**用：逐条打勾，不算收益。\n\n| 方法 | 出处 | 一句话 | 怎么离场 | 为什么没拿数据试 |\n|---|---|---|---|---|\n")
    for 号, 名, 人, 一, 为何, 离 in C.不能跑:
        O.append(f"| {名 if 对外 else 号 + ' ' + 名} | {人} | {一} | {离} | {T.去内部(为何) if 对外 else 为何} |\n")
    O.append("\n## 融合 · 3 条（纯技术，没有基本面）\n\n" if 对外 else "\n## 三、融合 3 条\n\n")
    for 条 in C.融合: O.append(一节(条, 对外, 好用别用表.get(条["号"], "")))
    if not 对外:
        seen = []; [seen.append(x) for x in 附表 if x not in seen]
        O.append("## 附表 · 基本面 2009–2014 的数（只当参照，不当成绩）\n\n这一段财报库只覆盖了当时可交易池子的七到八成（2010 年 71%、2012 年 77%、2014 年 84%），缺的大多是 2015 年以前就退市的公司（数据组补进来的 5,052 家退市股里只有 8 家有财报）。便宜股类策略在「只剩活下来的公司」里挑，会被说好，所以正文一律写「这一段数据不够」。2015–2021 那段池子里每一只都有财报。\n\n| 版本 | 第一笔进场 | 每年赚 | 最深亏 | 利润因子 | 赚钱的笔数占比 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |\n|---|---|---|---|---|---|---|---|---|\n" + "\n".join(seen) + "\n")
    return "".join(O)

if __name__ == "__main__":
    好 = json.load(io.open(os.path.join(HERE, "好用别用_基本面_1206.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "好用别用_基本面_1206.json")) else {}
    头内 = io.open(os.path.join(HERE, "头_788.md"), encoding="utf-8").read() if os.path.exists(os.path.join(HERE, "头_788.md")) else "# 788-手册-1 · 草稿\n\n"
    头外 = io.open(os.path.join(HERE, "头_789.md"), encoding="utf-8").read() if os.path.exists(os.path.join(HERE, "头_789.md")) else "# 789-手册-1 · 草稿\n\n"
    io.open(os.path.join(BOOK, "788-手册-1-大师策略手册-基本面23条和融合3条-对内版-每条七步三档两段成绩-1206.md"), "w", encoding="utf-8").write(写(False, 好, 头内))
    io.open(os.path.join(BOOK, "789-手册-1-大师策略手册-基本面23条和融合3条-对外版-可直接给用户看-1206.md"), "w", encoding="utf-8").write(写(True, 好, 头外))
    print("ok")
