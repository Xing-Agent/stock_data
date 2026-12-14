# -*- coding: utf-8 -*-
"""跑批-2 验《1073》calc_returns（跑批-4）：5 只票，涨跌 / 年化 / 回撤 / 拿 N 天 / 定投 / 对比 / 一笔，各自另算一遍比。
含分红：我自己按除息日（收盘+分红）÷ 前收 连乘；SPY 再拿数据商给的 adjusted_close 当第三方对一遍。"""
import sys, os, json, numpy as np, pandas as pd, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载, 原始, 复权表, 票, ROOT
CR = 载("calc_returns"); HERE = os.path.dirname(os.path.abspath(__file__))
行 = []; 文 = []


def 含分红(sym, df):
    acts = 原始(sym)["market"]["actions"]; raw = pd.DataFrame(原始(sym)["market"]["bars"]).set_index("date").close.astype(float)
    r = df.close / df.close.shift(1)
    for e in acts:
        if e["action_type"] == "dividend" and float(e.get("cash_amount") or 0) > 0:
            k = raw.index[raw.index >= str(e["effective_date"])[:10]]
            if len(k): d0 = k[0]; r[d0] = r[d0] * (raw[d0] + float(e["cash_amount"])) / raw[d0]
    return r.fillna(1).cumprod()


def 起点(df, day):
    return df.index[df.index >= day][0]


def 年前(last, y=0, m=0):
    yy, mm = last.year - y, last.month - m
    while mm <= 0: mm += 12; yy -= 1
    d = last.day
    while True:
        try: return dt.date(yy, mm, d)
        except ValueError: d -= 1


def 比(s, 项, 他, 我, tol=0.006):
    try: ok = abs(float(str(他).rstrip("%")) - float(我)) <= tol
    except Exception: ok = False
    行.append(dict(票=s, 项=项, 他=他, 我=round(float(我), 4) if 我 is not None else None, 对=ok))


for s in 票:
    data = 原始(s); df = 复权表(s); tr = 含分红(s, df); last = dt.date.fromisoformat(df.index[-1])
    for per, sday in (("5y", 年前(last, 5)), ("1y", 年前(last, 1)), ("6m", 年前(last, 0, 6)), ("max", None)):
        o = CR.main(data, {"calc": "change", "period": per, "symbol": s}); a = o["算出来的"]; 文.append(f"### {s} 涨跌 {per}\n\n{o['中文']}\n")
        i0 = df.index[0] if sday is None else 起点(df, sday.isoformat()); sub = df.close[i0:]; t = tr[i0:]
        days = (last - dt.date.fromisoformat(i0)).days; pr = sub.iloc[-1] / sub.iloc[0] - 1; trr = t.iloc[-1] / t.iloc[0] - 1
        比(s, f"{per} 起点", a["起点"]["日期"], 0) if a["起点"]["日期"] != i0 else None
        比(s, f"{per} 价格涨跌%", a["价格涨跌"], pr * 100); 比(s, f"{per} 含分红涨跌%", a["含分红涨跌"], trr * 100)
        比(s, f"{per} 含分红年化%", a["含分红年化"], ((1 + trr) ** (365.25 / days) - 1) * 100)
        dd = (t / t.cummax() - 1); 比(s, f"{per} 最深回撤%", a["最深回撤"], dd.min() * 100)
        if s == "SPY":
            adj = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv")).set_index("date").adjusted_close
            比(s, f"{per} 含分红涨跌%_对数据商adjusted_close", a["含分红涨跌"], (adj[df.index[-1]] / adj[i0] - 1) * 100, tol=0.3)
    # 今年以来：数据商通常拿去年最后一个收盘当起点
    o = CR.main(data, {"calc": "change", "period": "ytd"}); a = o["算出来的"]
    行.append(dict(票=s, 项="ytd 起点（他）/ 去年最后一天（行规）", 他=a["起点"]["日期"], 我=df.index[df.index < "2021-01-01"][-1], 对=a["起点"]["日期"] == df.index[df.index < "2021-01-01"][-1]))
    ytd_std = df.close.iloc[-1] / df.close[df.index < "2021-01-01"].iloc[-1] - 1
    行.append(dict(票=s, 项="ytd 价格涨跌%（他 / 按去年最后收盘算）", 他=a["价格涨跌"], 我=round(ytd_std * 100, 2), 对=abs(float(a["价格涨跌"].rstrip("%")) - ytd_std * 100) < 0.006))
    # 拿 N 天
    o = CR.main(data, {"calc": "hold", "buy_date": "2020-03-23", "n": 20}); a = o["算出来的"]; 文.append(f"### {s} 拿 20 天\n\n{o['中文']}\n")
    i = df.index.get_loc(起点(df, "2020-03-23")); 比(s, "拿20天 收益%", a["收益"], (df.close.iloc[i + 19] / df.close.iloc[i] - 1) * 100)
    比(s, "拿20天 含分红收益%", a["含分红收益"], (tr.iloc[i + 19] / tr.iloc[i] - 1) * 100)
    # 定投 5 年
    o = CR.main(data, {"calc": "dca", "period": "5y", "amount": 1000}); a = o["算出来的"]; 文.append(f"### {s} 定投\n\n{o['中文']}\n")
    sub = df[df.index >= 起点(df, 年前(last, 5).isoformat())]; firsts = sub.index[sub.index.str[:7] != pd.Series(sub.index).shift(1).str[:7].to_numpy()]
    sh = sum(1000 / tr[d] for d in firsts); val = sh * tr.iloc[-1]
    比(s, "定投 期数", a["期数"], len(firsts), 0); 比(s, "定投 现在值", a["现在值"], val, 0.02)
    flows = [(dt.date.fromisoformat(d), -1000) for d in firsts] + [(last, val)]
    from scipy.optimize import brentq
    irr = brentq(lambda r: sum(v / (1 + r) ** ((d - flows[0][0]).days / 365.25) for d, v in flows), -0.9, 5)
    比(s, "定投 年化（内部收益率）%", a["年化（内部收益率）"], irr * 100, 0.01)
    比(s, "定投 实际买到的股数", a["按当天价格实际买到的股数"], sum(1000 / df.close[d] for d in firsts), 0.01); 比(s, "定投 含分红相当于几股", a["加上分红再买的，相当于几股（按最后收盘算）"], val / df.close.iloc[-1], 0.01)
    # 对比
    o = CR.main({"market": data["market"], "compare": 原始("SPY")["market"]}, {"calc": "compare", "period": "5y", "symbol": s, "symbol2": "SPY"}); 文.append(f"### {s} 对比 SPY\n\n{o.get('中文', o)}\n")
# 一笔
for p, 我 in (({"calc": "trade", "entry": 100, "exit": 112, "shares": 50, "stop": 95, "target": 115}, dict(收益=12, 盈亏比=3, 总=600)),
              ({"calc": "trade", "entry": 100, "exit": 90, "side": "short", "shares": 10, "stop": 105, "fee_pct": 0.1}, dict(收益=10 - 0.2, 总=100 - 10 * 190 * 0.001))):
    o = CR.main({}, p); 文.append(f"### 一笔 {p}\n\n{o.get('中文', o)}\n"); a = o.get("算出来的", {})
    比("—", f"一笔 {p.get('side', 'long')} 收益%", a.get("收益率（扣费后）"), 我["收益"]); 比("—", f"一笔 {p.get('side', 'long')} 总盈亏", a.get("总盈亏"), 我["总"])
    if "盈亏比" in 我: 比("—", "一笔 盈亏比", a.get("盈亏比"), 我["盈亏比"])
# 连跑 3 遍
same = all(len({json.dumps(CR.main(原始(s), q), ensure_ascii=False, sort_keys=True) for _ in range(3)}) == 1 for s in ("KO", "NVDA") for q in ({"calc": "change", "period": "5y"}, {"calc": "dca", "period": "3y"}))
行.append(dict(票="KO、NVDA", 项="连跑 3 遍逐字相同", 他=same, 我=True, 对=same))
T = pd.DataFrame(行); T.to_csv(os.path.join(HERE, "out", "收益_比对.csv"), index=False, encoding="utf-8-sig")
open(os.path.join(HERE, "out", "收益_中文.md"), "w").write("\n".join(文))
print(T[T.对 != True].to_string()); print(T.对.value_counts(dropna=False))
