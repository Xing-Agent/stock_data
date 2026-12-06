#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《785》第一步 5：总表——一个版本一行，两段并排；外加「标普在 200 日线上 / 下」分开的逐笔数。

技术面：
  2005–2014 = 丁 11-29 在补全的池子（含退市股，《695》）里跑的引擎原样结果（probe/补退市池_1129/out_新/，含 11-23 坏点修正）；
              另按《875》把那 5 只票那几段的单子挑出来，报「去掉这几笔」后的笔数、胜率、利润因子，和这几笔合计占期初资金多少。
              参照列：11-23 在旧池子里的结果（probe/成绩单_1122/out_手册_修/）——任务单原定用它，旧池子缺退市股，只放附表。
  2015–2021 = 本 chat 12-06 重跑（probe/手册重写_1206/out_2015到2021/）。
基本面 / 融合：probe/手册重写_1206/out_基本面融合_{2009,2015}/。
大盘分格：标普（SPY）前一天收盘在 200 日线上 / 下（进场那天就知道），逐笔数：笔数、胜率、利润因子、每笔平均赚（%）。
只读到 2021-12-31。
"""
import glob, io, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
D1 = os.path.join(ROOT, "probe/补退市池_1129/out_新"); D1旧 = os.path.join(ROOT, "probe/成绩单_1122/out_手册_修")
D2 = os.path.join(HERE, "out_2015到2021")
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
策略 = [("技-1 趋势跟随", ["技-1", "技-1-原著-唐奇安反向通道离场", "trend_following", "trend_following-原著-唐奇安反向通道离场"]),
       ("技-2 法伯月线", ["技-2"]),
       ("技-3 温斯坦阶段", ["技-3-原著", "技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-3-XING"]),
       ("技-4 欧奈尔", ["技-4-原著", "技-4-原著-中值", "技-4-原著-宽松端", "技-4-行业"]),
       ("技-5 米奈尔维尼", ["技-5-原著", "技-5-原著-中值", "技-5-原著-宽松端", "技-5-行业", "技-5-XING"]),
       ("技-6 达瓦斯箱体", ["技-6-原著", "技-6-行业", "技-6-XING"]),
       ("技-8 高紧旗形", ["技-8", "技-8-行业-时间止损20日"]),
       ("技-10 海龟汤", ["技-10"]),
       ("技-11 威科夫", ["技-11-行业", "技-11-两日结构", "技-11-XING"]),
       ("技-12 康纳斯", ["技-12"]),
       ("技-13 TD 序列", ["技-13"]),
       ("技-14 布林带", ["技-14-原著", "技-14-行业", "技-14-行业-RSI2", "技-14-XING"])]

def spy200():
    s = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"]
    s = s.loc[:"2021-12-31"]; ma = s.rolling(200).mean()
    return (s > ma).shift(1)   # 前一天收盘在 200 日线上 → 当天进场的单子算「线上」

def 逐笔(L):
    if L is None or not len(L): return {"笔数": 0}
    r = (L["net_pnl"] / L["notional_in"]).astype(float); p = L["net_pnl"].astype(float)
    pf = float(p[p > 0].sum() / -p[p < 0].sum()) if (p < 0).any() else None
    return {"笔数": int(len(L)), "胜率pct": round(float((p > 0).mean() * 100), 1), "利润因子": round(pf, 2) if pf else None,
            "每笔平均pct": round(float(r.mean() * 100), 2), "持有天数中位": float(pd.to_numeric(L.get("holding_days"), errors="coerce").median()) if "holding_days" in L else None}

def 分格(L, up):
    if L is None or not len(L): return {}
    d = pd.to_datetime(L["entry_date"]); f = up.reindex(d).values
    return {"线上": 逐笔(L[f == True]), "线下": 逐笔(L[f == False])}

def 一段(rec, L, up):
    if rec is None: return None
    if "跑失败" in rec: return {"跑失败": rec["跑失败"]}
    s = rec["结果"]["策略"]; rnd = rec["结果"].get("随机进场_5次中位") or {}
    t0, t1 = s["时间段"].split(" → "); 年 = round((pd.Timestamp(t1) - pd.Timestamp(t0)).days / 365.25, 1)
    out = {"时间段": s["时间段"], "年数": 年, "每年赚pct": s["每年赚pct"], "最深亏损pct": s["最深亏损pct"], "每年赚除以最深亏损": s.get("每年赚除以最深亏损"),
           "最差一年pct": s.get("最差一年pct"), "利润因子": s.get("利润因子"), "胜率pct": s.get("赚钱的笔pct"), "笔数": s.get("笔数"), "平均仓位pct": s.get("平均仓位pct"),
           "随机进场每年赚_中位pct": rnd.get("每年赚pct"), "随机进场每年赚_5次": rec["结果"].get("随机进场_每年赚pct_5次"),
           "大盘分格": 分格(L, up)}
    return out

def 读(d, pre, 名):
    f = os.path.join(d, f"成绩单_{pre}_{名}.json")
    rec = json.load(io.open(f, encoding="utf-8")) if os.path.exists(f) else None
    lf = os.path.join(d, f"流水_{'二' if pre == '二' else '一'}_{名}.csv")
    L = pd.read_csv(lf) if os.path.exists(lf) else None
    return rec, L

def 去875(L):
    if L is None or not len(L): return None
    d = pd.to_datetime(L["entry_date"]); m = pd.Series(False, index=L.index)
    for t, e in 剔875.items(): m |= (L["symbol"].astype(str) == t) & (d <= pd.Timestamp(e))
    if not m.any(): return {"挑出来几笔": 0}
    return {"挑出来几笔": int(m.sum()), "这几笔合计盈亏占期初资金pct": round(float(L.loc[m, "net_pnl"].sum()) / 1e6 * 100, 2), "去掉以后": 逐笔(L[~m])}

def main():
    up = spy200(); 行 = []; 全 = {}
    for 组, vs in 策略:
        for v in vs:
            r1, L1 = 读(D1, "二", v); r1旧, _ = 读(D1旧, "二", v); r2, L2 = 读(D2, "2015到2021", v)
            偷看版 = None
            if v.startswith("技-5"):   # VCP 认收缩那一步偷看了以后的高低点（《786》开头）→ 主数用不偷看的写法重跑的，原来的数放参照
                偷看版 = {"05-14": (r1 or {}).get("结果", {}).get("策略", {}), "15-21": (r2 or {}).get("结果", {}).get("策略", {})}
                r1, L1 = 读(os.path.join(HERE, "out_2005到2014_技5不偷看"), "二", v); r2, L2 = 读(D2 + "_VCP不偷看", "2015到2021", v)
            a = 一段(r1, L1, up); b = 一段(r2, L2, up)
            if a and "每年赚pct" in a: a["875那5只"] = 去875(L1)
            旧 = (r1旧 or {}).get("结果", {}).get("策略", {})
            全[v] = {"策略": 组, "2005-2014": a, "2015-2021": b, "参照_2005-2014旧池子": {k: 旧.get(k) for k in ("每年赚pct", "最深亏损pct", "利润因子", "赚钱的笔pct", "笔数")}, "参照_VCP偷看版": 偷看版}
            def g(x, k): return None if not x else x.get(k)
            行.append({"策略": 组, "版本": v,
                      **{f"05-14 {k}": g(a, kk) for k, kk in [("每年赚%", "每年赚pct"), ("最深亏%", "最深亏损pct"), ("最差一年%", "最差一年pct"), ("利润因子", "利润因子"), ("胜率%", "胜率pct"), ("笔数", "笔数"), ("随机中位%", "随机进场每年赚_中位pct")]},
                      **{f"15-21 {k}": g(b, kk) for k, kk in [("每年赚%", "每年赚pct"), ("最深亏%", "最深亏损pct"), ("最差一年%", "最差一年pct"), ("利润因子", "利润因子"), ("胜率%", "胜率pct"), ("笔数", "笔数"), ("随机中位%", "随机进场每年赚_中位pct")]}})
    df = pd.DataFrame(行); df.to_csv(os.path.join(HERE, "总表_技术面34个版本_两段_1206.csv"), index=False, encoding="utf-8-sig")
    json.dump(全, io.open(os.path.join(HERE, "总表_技术面34个版本_两段_明细_1206.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(df.to_string())

if __name__ == "__main__":
    main()
