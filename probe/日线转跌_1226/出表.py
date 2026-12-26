# -*- coding: utf-8 -*-
"""《1647》「日线转跌之后」那张表重出，只到 2021 年。从 probe/减仓_1121 两个脚本复制改的，原来的不动。
改了三处：① 数据先截到 2021-12-31，2022 年以后不读进计算、不打印；② 转跌事件只取 2005-01-01～2021-09-30（60 天后的价也在 2021 年内）；
③ 个股名单就用老表那 172 只（老表是按 2025 年成交额挑的，这里不再去读 2025 年的数重挑），起点太晚的 21 只整行删掉。
口径（转跌定义、20/60 天、中途跌超 10%/20%）和老表一样。输出新文件，不覆盖卡。"""
import os, io, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
截 = "2021-12-31"; 事件止 = "2021-09-30"
P1 = os.path.join(ROOT, "probe/减仓_1121/减仓五种并排_1121.py")
B = {"__file__": P1}; exec(compile(io.open(P1, encoding="utf-8").read().replace("\nmain()\n", "\n"), "b", "exec"), B)
load, ind, 事件 = B["load"], B["ind"], B["事件"]
def 统计(x):
    ev = [t for t in 事件(x) if "2005-01-01" <= str(x.index[t])[:10] <= 事件止 and t + 60 < len(x)]
    if not ev: return None
    f60 = np.array([x.c.iloc[t + 60] / x.c.iloc[t] - 1 for t in ev]); f20 = np.array([x.c.iloc[t + 20] / x.c.iloc[t] - 1 for t in ev])
    dd = np.array([x.l.iloc[t + 1:t + 61].min() / x.c.iloc[t] - 1 for t in ev]); yrs = np.array([x.index[t].year for t in ev])
    assert str(x.index[max(ev) + 60])[:10] <= 截
    by = pd.Series(f60, index=yrs).groupby(level=0).mean().sort_values().head(3)
    return ev, f20, f60, dd, yrs, "、".join(f"{y}（{100*v:.0f}%）" for y, v in by.items() if v < 0)
# ---------- ETF ----------
名 = {"SPY": "标普 500", "QQQ": "纳指 100", "IWM": "罗素 2000 小盘", "DIA": "道指", "XLK": "科技", "SMH": "半导体", "XLF": "金融", "KRE": "地区银行",
      "XLE": "能源", "XLV": "医疗", "XLI": "工业", "XLY": "可选消费", "XLP": "必需消费", "XLU": "公用事业", "XLB": "材料", "XLRE": "房地产", "XLC": "通信",
      "TQQQ": "三倍做多纳指", "SOXL": "三倍做多半导体"}
E_rows = []; E_all = []
for s, cn in 名.items():
    x = load(s); x = x[x.index <= 截]; x = ind(x); r = 统计(x)
    if r is None: E_rows.append((s, cn, None)); continue
    ev, f20, f60, dd, yrs, worst = r
    E_rows.append((s, cn, (str(x.index[ev[0]])[:4], len(ev), 100 * (f20 > 0).mean(), 100 * (f60 > 0).mean(), 100 * np.median(f60), 100 * (dd < -0.10).mean(), 100 * dd.min(), worst)))
    E_all.append(pd.DataFrame({"票": s, "年": yrs, "f60": f60}))
# ---------- 个股 ----------
sp = importlib.util.spec_from_file_location("env", os.path.join(ROOT, "probe/两段时间_1120/环境2004_1120.py")); Ev = importlib.util.module_from_spec(sp); sp.loader.exec_module(Ev)
info = Ev.install(只留测试期=False)
from engine import cache
P = cache._PANEL
老 = io.open(os.path.join(HERE, "老表_个股代码.txt")).read().split()
太晚 = ["ABNB", "APP", "CEG", "CIFR", "CRDO", "CRWD", "DASH", "DDOG", "HOOD", "JOBY", "MP", "NET", "NU", "OKLO", "PLTR", "RBLX", "RIVN", "SMR", "SNOW", "SOFI", "UBER"]
rows = []; allf = []; 另外没出 = []
for s in 老:
    if s in 太晚: continue
    x = pd.DataFrame({"o": P["open"][s], "h": P["high"][s], "l": P["low"][s], "c": P["close"][s], "v": P["volume"][s]}).dropna().astype(float)
    x = x[x.index <= 截]
    if len(x) < 600: 另外没出.append((s, "2021 年底前不到 600 天")); continue
    top, bot = x[["o", "c"]].max(axis=1), x[["o", "c"]].min(axis=1); bh, bl = x.h > top * 1.5, x.l < bot * 0.5
    x.loc[bh, "h"] = top[bh]; x.loc[bl, "l"] = bot[bl]
    if ((x.c / x.c.shift(1) - 1).abs() > 0.6).loc["2005-01-01":].any(): 另外没出.append((s, "有一天涨跌超 60%")); continue
    x["div"] = 0.0; x = ind(x); r = 统计(x)
    if r is None or len(r[0]) < 8: 另外没出.append((s, "2021-09 前转跌不到 8 次")); continue
    ev, f20, f60, dd, yrs, worst = r
    rows.append((s, str(x.index[ev[0]])[:4], len(ev), 100 * (f20 > 0).mean(), 100 * (f60 > 0).mean(), 100 * np.median(f60), 100 * (dd < -0.20).mean(), 100 * dd.min(), worst))
    allf.append(pd.DataFrame({"票": s, "年": yrs, "f60": f60, "dd": dd}))
A = pd.concat(allf); A.to_csv(os.path.join(HERE, "个股转跌_逐事件_到2021.csv"), index=False)
tot = dict(只数=len(rows), 次数=len(A), 涨回=100 * (A.f60 > 0).mean(), 跌超10=100 * (A.f60 < -0.10).mean(), 中途20=100 * (A.dd < -0.20).mean(), 最差一成=100 * A.f60[A.f60 <= A.f60.quantile(0.1)].mean())
EA = pd.concat(E_all); 年均 = A.groupby("年").f60.mean().sort_values(); 年均E = EA.groupby("年").f60.mean().sort_values()
print(tot); print("个股按年 60 天平均", 年均.round(3).head(5).to_dict()); print("ETF 按年", 年均E.round(3).head(5).to_dict()); print("另外没出", 另外没出)
# ---------- 写表 ----------
L = ["# 日线转跌之后，过去是怎么走的（%d 只 ETF + %d 只成交活跃的个股，每只一行）" % (sum(1 for r in E_rows if r[2]), len(rows)), "", "## 指数、行业和杠杆 ETF", "",
     "> 给技术面大师卡「行情在跌时」那一节用。2026-12-26 重算，**转跌事件取 2005 年到 2021 年 9 月**（60 天后的价也在 2021 年内），2022 年以后的数没有用。",
     "> **转跌** = 前一天还在 20 日线和 50 日线上方，当天收盘放量跌破 20 日线（超过 0.3 倍日均波幅），或收盘跌破前 10 天最低点。同一只票 20 个交易日内只算一次。",
     "> **怎么读**：「60 天后涨回来」= 转跌那天收盘之后 60 个交易日，收盘价高于转跌那天的次数占比。「中途跌超 10%」= 这 60 天里最低曾经比转跌那天收盘低 10% 以上的次数占比。",
     "> 🔴 这是历史上发生过的情况，**不代表这一次**。2005–2021 美股整体是上涨的，所以多数转跌之后是涨回来的；转跌之后没涨回来的，最集中在 %s 年这种跌得久的年份，其次是 %s。" % (年均E.index[0], "、".join(str(y) for y in sorted(年均E.index[1:3]))), "",
     "| 代码 | 是什么 | 从哪年算起 | 转跌过几次 | 20 天后涨回来 | 60 天后涨回来 | 60 天后涨跌（中间那一次） | 中途跌超 10% | 中途最深跌过 | 转跌后最难看的年份（60 天平均） |",
     "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
for s, cn, r in E_rows:
    if r: L.append(f"| {s} | {cn} | {r[0]} | {r[1]} | {r[2]:.0f}% | {r[3]:.0f}% | {r[4]:+.1f}% | {r[5]:.0f}% | {r[6]:.0f}% | {r[7] or '—'} |")
没E = [s for s, cn, r in E_rows if not r]
if 没E: L += ["", "> 这几只 2021 年 9 月前没有转跌记录，没列：" + "、".join(没E) + "。"]
L += ["", "## 个股：成交活跃的 %d 只（2026-12-26 重算，事件 2005 年到 2021 年 9 月）" % len(rows), "",
      "> 「转跌」的定义和上面 ETF 那张表一样。个股波动大，「中途跌超」这一列的门槛换成 20%。",
      "> 🔴 **这张表只有现在还在交易、而且成交很活跃的票**，也就是活下来并且长大了的那批，历史看上去会比真实情况好。退市的、跌没了的不在里面。讲个股历史时这句要说。",
      "> 合起来看：%d 只票一共转跌 %d 次，60 天后涨回来的占 %.0f%%，60 天后比转跌那天低 10%% 以上的占 %.0f%%，中途跌超 20%% 的占 %.0f%%；最差的一成平均是 %.0f%%。" % (
          tot["只数"], tot["次数"], tot["涨回"], tot["跌超10"], tot["中途20"], tot["最差一成"]), "",
      "| 代码 | 从哪年算起 | 转跌过几次 | 20 天后涨回来 | 60 天后涨回来 | 60 天后涨跌（中间那一次） | 中途跌超 20% | 中途最深跌过 | 转跌后最难看的年份（60 天平均） |", "|---|---|---:|---:|---:|---:|---:|---:|---|"]
for r in sorted(rows):
    L.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:.0f}% | {r[4]:.0f}% | {r[5]:+.1f}% | {r[6]:.0f}% | {r[7]:.0f}% | {r[8] or '—'} |")
L += ["", "> 这 %d 只 2021 年以前的历史太短，没列：%s。" % (len(太晚), "、".join(太晚))]
if 另外没出: L += ["> 另外这几只按 2021 年以前的数不够出一行，也没列：" + "；".join(f"{s}（{w}）" for s, w in 另外没出) + "。"]
L += ["", "## 用法", "- 用户问的票在上面两张表里 → 把那一行的数讲给他：转跌过几次、多少次涨回来、最深跌过多少、哪几年最难看。个股还要带上「这张表只有活下来并且长大了的票，历史看上去比真实情况好」那句。",
      "- 在「历史太短，没列」那几只里 → 直说「这只票 2021 年以前的历史太短，我们没有扫过它转跌之后的历史」，可以讲它对应的指数或行业 ETF 那一行，并说明是拿它当参照。",
      "- 不在表里 → 直说「这只票我们没有扫过转跌之后的历史」，可以讲它对应的指数或行业 ETF 那一行，并说明是拿它当参照。🔴 不许编一个数。",
      "- 讲完历史，必须接两句：「过去不代表这一次」「最后还是看这一次盘面走得强还是弱」。", ""]
io.open(os.path.join(HERE, "after_daily_breakdown_history.md"), "w", encoding="utf-8").write("\n".join(L)); print(len(L), "行")
pd.to_pickle(dict(E=E_rows, S=rows), os.path.join(HERE, "新表.pkl"))
