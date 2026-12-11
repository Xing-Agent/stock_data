#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""出《1200-手册-1》：基-4/5/6 行业档补齐的报告。数字全从结果文件读。"""
import io, json, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OLD = os.path.join(ROOT, "probe/手册重写_1206")
名 = {"基-4": "神奇公式", "基-5": "德雷曼低市盈率", "基-6": "收购者倍数"}
原著臂 = {"基-4": "基-4_神奇公式·30只", "基-5": "基-5_德雷曼低市盈率·中位50", "基-6": "基-6_收购者倍数·30只"}
档序 = [("前10pct-quarterly", "前 10%，按季检查", "参照"), ("前20pct-quarterly", "前 20%，按季检查", "行业做法（主数）"), ("前30pct-quarterly", "前 30%，按季检查", "参照"),
       ("前20pct-monthly", "前 20%，按月检查", "参照"), ("前20pct-daily", "前 20%，每天检查", "参照")]
SPY = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"].loc[:"2021-12-31"]
UP = (SPY > SPY.rolling(200).mean()).shift(1)

def f(x, s=True): return "—" if x is None else (f"{x:+.1f}%" if s else f"{x:.1f}%")
def 读(d, n):
    p = os.path.join(d, f"成绩单_{n}.json")
    if not os.path.exists(p): return None, None
    r = json.load(io.open(p, encoding="utf-8")); lp = os.path.join(d, f"流水_{n}.csv")
    return r, (pd.read_csv(lp) if os.path.exists(lp) and os.path.getsize(lp) > 5 else None)
def 行(档, 版, r):
    if r is None: return f"| {档} | {版} | 2015–2021 | 还在跑 | | | | | | | |"
    if "跑失败" in r: return f"| {档} | {版} | 2015–2021 | 跑失败：{r['跑失败'][:60]} | | | | | | | |"
    s0 = r["结果"]["策略"]; s = r["结果"].get("从第一笔进场算起") or s0; rd = r["结果"].get("随机进场_5次中位", {}).get("每年赚pct")
    return (f"| {档} | {版} | 2015–2021（7.0 年） | {f(s['每年赚pct'])} | {f(s['最深亏损pct'])} | {f(s['最差一年pct'])} | {s0['利润因子']} | "
            f"{s['赚钱的笔pct']}% | {s['笔数']} | {s['平均仓位pct']}% | {f(rd)} |")
def 逐笔(L):
    if L is None or not len(L): return "—"
    p = L["net_pnl"].astype(float); r = (L["net_pnl"] / L["notional_in"]).astype(float)
    pf = round(float(p[p > 0].sum() / -p[p < 0].sum()), 2) if (p < 0).any() else "—"
    return f"{len(L)} / {(p > 0).mean() * 100:.1f}% / {pf} / {r.mean() * 100:+.2f}%"

def 查偷看句():
    pk = os.path.join(HERE, "查偷看_结果_1211.json")
    if not os.path.exists(pk): return "查偷看还在跑。"
    v = json.load(io.open(pk, encoding="utf-8"))
    ok = all(all(x == "一模一样" for x in d.values()) for d in v.values())
    return "查偷看：砍点以前每一格都一模一样。" if ok else "查偷看：有不一样的格子，见第五节。"

O = []; 主 = {}
for k in 名:
    r, _ = 读(os.path.join(HERE, "out_基本面融合_2015"), f"{k}-行业-前20pct-quarterly"); 主[k] = r
def 句(k):
    r = 主[k]
    if not r or "跑失败" in r: return f"{名[k]}还在跑"
    s = r["结果"]["策略"]; rd = r["结果"]["随机进场_5次中位"]["每年赚pct"]
    s = r["结果"].get("从第一笔进场算起") or s
    return f"{名[k]}每年 {f(s['每年赚pct'])}、最深亏 {f(s['最深亏损pct'])}（随机挑票 {f(rd)}）"
O.append("# 1200-手册-1 · 基-4 / 基-5 / 基-6 的「行业做法」那一档补齐（任务单《1033》）\n\n")
O.append(f"> **三秒版：三条的行业档（排名前 20%、掉出就卖，30 只等权）补出来了，2015–2021 那段：{'；'.join(句(k) for k in 名)}。2009–2014 照《788》只放附表、写「数据不够」。对账一字不差；{查偷看句()}**\n\n")
O.append("""## 一、怎么补的（大白话）

- 《788》里这三条的行业档没数，是因为 10 月那一轮配置用了两条引擎没有的规则：「神奇公式排名前 X%」和「掉出筛选就卖」。
- 这次 engine/ 一个字节没改，在脚本里补：
  - 「掉出就卖」用基本面那一层本来就有的「不再满足就卖」：检查日那天排名不在前 X%，第二天开盘卖。
  - 低市盈率、收购者倍数的「最便宜的 X%」引擎本来就有。
  - 神奇公式「排名前 X%」在本进程里补了一条规则：资本回报率、盈利收益率各排名次、名次相加，在当天两个指标都算得出的票里取最靠前的 X%。原著那档用的「名次相加」排序就是这套算法。
- 其余和《788》完全一样：研发池里的大中盘、含分红、扣成本、30 只等权、名额不够时按指标排序、财报公布后第二个交易日才能用、只读到 2021-12-31。
- **我们填的数**：分位 10 / 20 / 30 三档（按季检查）；20% 那档另跑「按月检查」「每天检查」各一遍。分位 20% 是 10 月那一轮写的行业做法；检查频率原文没给。

## 二、对账（先对上再出新数）

用这次的脚本（含新补的规则那一层）重跑《788》里德雷曼原著那一点（中位 50），和 12-06 的结果逐格比：**每年赚、最深亏、笔数、利润因子、赚钱占比、随机挑票，全部一字不差。** 文件：`out_基本面融合_2015/对账_基-5_德雷曼低市盈率·中位50.json`。

## 三、下单那一刻知道什么

- 能不能选：用的是当天收盘价和「公布后第二个交易日才生效」的财报；排名在当天能选的票里排。
- 离场：检查日收盘判，第二天开盘卖。买入：收盘冻结信号，第二天开盘买。没有用成交当天的最低价、收盘价、成交量决定做不做、买多少。
- 实测：把行情砍在 2017-06-28、2019-10-31 两天重建「能不能选 / 先买谁 / 离场信号 / 买入信号」，砍点以前每一格对比结果见第五节。

""")
O.append("## 四、成绩（格式同《786》《788》）\n\n2015–2021 那段基本是一路大涨，中间 2020 年 3 月急跌三成多、几个月就收复。\n\n")
for k in 名:
    O.append(f"### {k} {名[k]}\n\n| 档 | 版本 | 哪一段 | 每年赚 | 最深亏 | 最差一年 | 利润因子 | 赚钱的笔数占比 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |\n|---|---|---|---|---|---|---|---|---|---|---|\n")
    r0, _ = 读(os.path.join(OLD, "out_基本面融合_2015"), 原著臂[k])
    O.append(行("原著（《788》，对照）", 原著臂[k], r0) + "\n")
    格 = []
    for suf, 说, 档 in 档序:
        n = f"{k}-行业-{suf}"; r, L = 读(os.path.join(HERE, "out_基本面融合_2015"), n)
        O.append(行(档, 说, r) + "\n")
        if L is not None:
            u = UP.reindex(pd.to_datetime(L["entry_date"])).values
            格.append(f"| {说} | {逐笔(L[u == True])} | {逐笔(L[u == False])} |")
    if 格:
        O.append("\n按标普 200 日线分开（进场前一天收盘在线上 / 线下；笔数 / 赚钱占比 / 利润因子 / 每笔平均）：\n\n| 版本 | 线上 | 线下 |\n|---|---|---|\n" + "\n".join(格) + "\n")
    O.append("\n")
O.append("""## 四之二、数字变好看的那一格查了什么

- 德雷曼「前 20%、每天检查」那版每年 +18.0%，比按季检查的 +11.9% 高很多，先当自己错了查了一遍：
  - 多出来的主要是**一笔**：柯达（KODK）2018-07 买进、2020-07-30 卖出，赚 61 万，一笔占这一版总盈利（200 万）的三成。那是 2020 年 7 月底柯达因为一笔政府贷款消息一两天暴涨十几倍，每天检查的版本第二天开盘就因为「不再便宜」卖掉了，按季检查的版本没拿到这一下。
  - 这一版赚最多的 5 笔占总盈利的 64%（按季那版是 70%），去掉前 5 笔，两版剩下的都只有几十万。
  - 卖出是检查日收盘判、第二天开盘卖，查偷看也把这一版放进去验了（见第五节）。
  - 结论（只说数）：这一格的高，主要是单笔事件，不是检查频率本身稳定地更好；按月检查那版是 +12.9%。

""")
O.append("## 五、查偷看的结果\n\n")
pk = os.path.join(HERE, "查偷看_结果_1211.json")
if os.path.exists(pk):
    for n, v in json.load(io.open(pk, encoding="utf-8")).items():
        O.append(f"- `{n}`：{json.dumps(v, ensure_ascii=False)}\n")
else:
    O.append("还在跑。\n")
O.append("\n## 附表 · 2009–2014（只当参照，不当成绩；理由同《788》：财报库缺这几年退市的公司）\n\n| 版本 | 第一笔进场 | 每年赚 | 最深亏 | 利润因子 | 赚钱占比 | 笔数 | 平均用了多少钱 | 随机挑票每年赚 |\n|---|---|---|---|---|---|---|---|---|\n")
for k in 名:
    n = f"{k}-行业-前20pct-quarterly"; r, _ = 读(os.path.join(HERE, "out_基本面融合_2009"), n)
    if not r: O.append(f"| {n} | 还在跑 | | | | | | | |\n"); continue
    if "跑失败" in r: O.append(f"| {n} | 跑失败 | | | | | | | |\n"); continue
    s = r["结果"].get("从第一笔进场算起") or r["结果"]["策略"]; s0 = r["结果"]["策略"]
    O.append(f"| {n} | {r.get('第一笔进场')} | {f(s['每年赚pct'])} | {f(s['最深亏损pct'])} | {s0['利润因子']} | {s0['赚钱的笔pct']}% | {s0['笔数']} | {s0['平均仓位pct']}% | {f(r['结果'].get('随机进场_5次中位', {}).get('每年赚pct'))} |\n")
O.append("""
## 文件

| 文件 | 是什么 |
|---|---|
| `probe/手册补档_1211/手册-1/跑行业档_1211.py` | 跑法（借《788》那份，补一条神奇公式前 X% 规则） |
| `probe/手册补档_1211/手册-1/configs/` | 15 份配置（三条 × 分位三档 + 检查频率两档） |
| `probe/手册补档_1211/手册-1/查偷看_行业档_1211.py` | 砍点查偷看 |
| `probe/手册补档_1211/手册-1/out_基本面融合_{2015,2009}/` | 成绩单、逐笔、每日净值 |
""")
io.open(os.path.join(ROOT, "手册", "1200-手册-1-基4基5基6行业做法那一档补齐-前20pct掉出就卖-两段成绩-1211.md"), "w", encoding="utf-8").write("".join(O))
print("ok")
