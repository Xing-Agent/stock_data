# -*- coding: utf-8 -*-
"""《1064》第二批（跑批-2）：6 份 tools_*.py 共 50 样，通用体检。
每样 × 5 只票（KO、NVDA、CELH、SPY、XLE）× 4 种传参（不给本金 / 本金 10 万 / 拿着 / 带持仓和账户数），数据到 2021-12-31，带 SPY 当大盘、最后 10 天的 5 分钟线。
查：报不报错（报错说没说清缺什么）；连跑 3 遍是不是逐字相同；「中文」里有没有 None、nan、变量名、花括号这类不该有的东西。
再把 2021 年每个交易日当「今天」扫一遍（只给日线和大盘），看会不会崩。"""
import os, sys, json, glob, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_验算"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE)
sp = importlib.util.spec_from_file_location("TC2", os.path.join(HERE, "tool_calc.py")); TC = importlib.util.module_from_spec(sp); sp.loader.exec_module(TC)
src = open(os.path.join(HERE, "验算_1064_跑批2.py"), encoding="utf-8").read().split("CAP = 100000.0")[0]; g = {"__file__": os.path.join(HERE, "验算_1064_跑批2.py")}; exec(compile(src, "v", "exec"), g)
票们 = g["票们"]
EXT = [k for k in TC.TOOLS if k not in list(TC.TOOLS)[:28]]
print(len(TC.TOOLS), len(EXT))


def 转(df):
    return [{"date": d.strftime("%Y-%m-%d"), "open": float(r.open), "high": float(r.high), "low": float(r.low), "close": float(r.close), "volume": float(r.volume)} for d, r in df.iterrows()]


m5f = sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/盘中线_2016_2021_1209/五分钟_2021_H2.parquet")))[0]
M5 = pq.read_table(m5f, filters=[("ticker", "in", list(票们))]).to_pandas()
def 五分(s):
    x = M5[(M5.ticker == s) & (M5.date >= "2021-12-17") & (M5.段 == M5.段)].copy()
    if s == "NVDA" or len(x) == 0: pass
    x = x.sort_values(["date", "time_et"])
    return [{"date": f"{r.date} {r.time_et}", "open": r.open, "high": r.high, "low": r.low, "close": r.close, "volume": r.volume} for r in x.itertuples()]


SPYb = 转(票们["SPY"])
持仓 = [{"symbol": "KO", "shares": 300, "entry": 55, "stop": 52, "sector": "必需消费"}, {"symbol": "XOM", "shares": 200, "entry": 50, "stop": 46, "sector": "能源"},
      {"symbol": "XLE", "shares": 400, "entry": 45, "stop": 41, "sector": "能源", "kind": "ETF"}, {"symbol": "TQQQ", "shares": 100, "entry": 150, "stop": 130},
      {"symbol": "NVDA", "shares": 50, "entry": 280, "sector": "科技", "price": 294}]
传参们 = {"不给本金": {}, "本金10万": {"capital": 100000}, "拿着": {"capital": 100000, "entry_date": "2021-10-01"},
        "带账户": {"capital": 100000, "positions": 持仓, "recent_results": [-1, -1, -1, 2, -1], "equity_peak": 110000, "grade": "好", "sector": "科技",
                 "new_highs": 120, "new_lows": 310, "earnings_date": "2021-10-20"}}
坏词 = ["None", "nan", "NaN", "inf", "ctx", "True", "False", "{", "}", "[", "]", "%%", "_"]
rows = []; 文 = []
for s, df in 票们.items():
    bars = 转(df); m5 = 五分(s)
    for 名, p0 in 传参们.items():
        p_e = dict(p0)
        if 名 == "拿着": p_e["entry"] = float(df.close.loc[:"2021-10-01"].iloc[-1])
        data = {"market": {"bars": bars}, "index": {"bars": SPYb}}
        if m5: data["intraday"] = {"bars": m5}
        for t in EXT:
            p = dict(p_e, tool=t)
            outs = [json.dumps(TC.main(data, p), ensure_ascii=False, sort_keys=True) for _ in range(3)]
            o = json.loads(outs[0]); zh = o.get("中文", "") or ""
            bad = [w for w in 坏词 if w in zh]
            rows.append(dict(票=s, 传参=名, 工具=t, 报错=o.get("error"), 怎么办=o.get("怎么办") or o.get("原因"), 三遍相同=len(set(outs)) == 1, 坏词="、".join(bad), 中文长=len(zh), 有英文=bool(o.get("English"))))
            文.append(f"### {s} · {名} · {o.get('工具', t)}（{t}）\n\n{zh or json.dumps(o, ensure_ascii=False)[:400]}\n" + (f"\n> ⚠ 文字里出现了：{'、'.join(bad)}\n" if bad else ""))
D = pd.DataFrame(rows); D.to_csv(os.path.join(OUT, "第二批_体检.csv"), index=False, encoding="utf-8-sig")
open(os.path.join(OUT, "第二批_中文全文.md"), "w", encoding="utf-8").write("# 第二批 50 样 × 5 只票 × 4 种传参的「中文」全文\n\n" + "\n".join(文))
print("调用", len(D), "报错", D.报错.notna().sum(), "三遍不同", (~D.三遍相同).sum(), "有坏词", (D.坏词 != "").sum(), "没英文", (~D.有英文 & D.报错.isna()).sum())
print(D[D.报错.notna()].groupby(["工具", "报错"]).size().to_string())
print(D[D.坏词 != ""].groupby(["工具", "坏词"]).size().to_string())
# 扫日子：只给日线 + 大盘
崩 = []
for s, df in 票们.items():
    for i in range(len(df) - 250, len(df), 5):
        d = df.iloc[:i + 1]; bars = 转(d.iloc[-300:]); ix = [b for b in SPYb if b["date"] <= bars[-1]["date"]][-300:]
        for t in EXT:
            o = TC.main({"market": {"bars": bars}, "index": {"bars": ix}}, {"tool": t, "capital": 100000})
            if o.get("error") == "脚本没算成" or "原因" in o and "Error" in str(o.get("原因")): 崩.append((s, bars[-1]["date"], t, o.get("原因")))
print("扫日子崩了", len(崩)); [print(x) for x in 崩[:15]]
pd.DataFrame(崩, columns=["票", "日子", "工具", "原因"]).to_csv(os.path.join(OUT, "第二批_扫日子崩.csv"), index=False, encoding="utf-8-sig")
