# -*- coding: utf-8 -*-
"""tools_intraday.py 自测（预备-盯盘，2026-12-13）。
一、假数据：随机 30 组（日线 300 根 + 5 分钟线 60 天，涨 / 跌 / 横各一批），10 样 × 4 种传参（不给本金 / 给本金 / 已拿着 / 没有 5 分钟线）全跑，不许报错、不许出现 None、nan。
二、真票：QQQ、SPY、CLF（只读到 2021-12-31），日线 + 5 分钟线（盘中线_2016_2021_1209），截在 2021-06-30 和 2021-12-31 各打印一遍「中文」。
用法：python3 自测_tools_intraday_1213.py 假|真
"""
import os, sys, json, random, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import tool_calc as T

MINE = [k for k in T.TOOLS if k.startswith("ix_")]


def fake(seed, drift):
    rnd = random.Random(seed); px = 50 + rnd.random() * 200
    daily, m5 = [], []
    import datetime as dt
    d0 = dt.date(2020, 1, 1); days = []
    d = d0
    while len(days) < 300:
        if d.weekday() < 5: days.append(d)
        d += dt.timedelta(days=1)
    for k, day in enumerate(days):
        o = px; intr = k >= 240
        hi = lo = o; vol = 0
        for i in range(78):
            r = rnd.gauss(drift / 78, 0.012 / 8.8)
            op = px; px = max(1, px * (1 + r)); h = max(op, px) * (1 + abs(rnd.gauss(0, 0.0008))); l = min(op, px) * (1 - abs(rnd.gauss(0, 0.0008)))
            hi = max(hi, h); lo = min(lo, l); v = rnd.randint(1000, 9000); vol += v
            if intr:
                t = dt.datetime(day.year, day.month, day.day, 9, 30) + dt.timedelta(minutes=5 * i)
                m5.append({"date": t.strftime("%Y-%m-%d %H:%M:%S"), "open": op, "high": h, "low": l, "close": px, "volume": v})
        daily.append({"date": day.isoformat(), "open": o, "high": hi, "low": lo, "close": px, "volume": vol})
    return daily, m5


def bad(s):
    return any(x in s for x in ("None", "nan", "NaN", "inf", "ix_", "Traceback"))


def run_fake():
    n = 0; errs = []
    for seed in range(30):
        drift = [0.002, -0.002, 0.0][seed % 3]
        daily, m5 = fake(seed, drift)
        for k in MINE:
            for pr in ({}, {"capital": 100000}, {"capital": 50000, "entry": daily[-5]["close"], "entry_date": daily[-5]["date"]}, {"nointra": 1}):
                pr = dict(pr); noi = pr.pop("nointra", None); pr["tool"] = k
                data = {"market": {"bars": daily}} if noi else {"market": {"bars": daily}, "intraday": {"bars": m5}}
                r = T.main(data, pr); n += 1
                zh = r.get("中文", "");
                if "error" in r or not zh or bad(zh):
                    errs.append((seed, k, pr, r.get("error"), r.get("原因"), zh[:200]))
    print("假数据跑了", n, "次，出问题", len(errs))
    for e in errs[:20]: print(e)


def real_data(sym, end):
    import pandas as pd
    fs = sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/盘中线_2016_2021_1209/五分钟_*.parquet")))
    x = pd.concat([pd.read_parquet(f, filters=[("ticker", "==", sym)]) for f in fs if f[-15:-11] >= "2020"])
    x = x[(x.date <= end)]
    x["dt"] = x.date + " " + x.time_et
    x = x.sort_values("dt")
    # 日线：ETF 用日线文件（原始价）；个股用 5 分钟线拼（常规时段）
    p = os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/%s_日线.csv" % sym)
    if os.path.exists(p):
        d = pd.read_csv(p, usecols=["date", "open", "high", "low", "close", "volume"]); d["date"] = d.date.astype(str).str[:10]
        d = d[(d.date <= end) & (d.date >= "2020-01-01")]
        daily = d.to_dict("records")
        # 5 分钟线按日线口径折一下（SMH 那类 REST 段被拆股折过；QQQ、SPY 没有）
        f = dict(zip(d.date, d.close))
        last = x.groupby("date").close.transform("last")
        k = x.date.map(f) / last
        for c in ["open", "high", "low", "close"]: x[c] = x[c] * k
    else:
        rg = x[(x.time_et >= "09:30") & (x.time_et < "16:00")]
        d = rg.groupby("date").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum")).reset_index()
        daily = d.to_dict("records")
    days = sorted(x.date.unique())[-60:]
    m5 = x[x.date.isin(days)][["dt", "open", "high", "low", "close", "volume"]].rename(columns={"dt": "date"}).to_dict("records")
    return daily, m5


def run_real():
    out = []
    for sym in ["QQQ", "SPY", "CLF"]:
        for end in ["2021-06-30", "2021-12-31"]:
            daily, m5 = real_data(sym, end)
            out.append("\n## %s（数据到 %s；日线 %d 根，5 分钟线 %d 根）\n" % (sym, end, len(daily), len(m5)))
            for k in MINE:
                r = T.main({"market": {"bars": daily}, "intraday": {"bars": m5}}, {"tool": k, "capital": 100000})
                out.append("**%s**（%s）\n\n%s\n" % (r.get("工具", k), r.get("我们试的结果（回答里必须带这一句）", ""), r.get("中文", r)))
    txt = "\n".join(out)
    open(os.path.join(HERE, "自测_tools_intraday_真票打印_1213.md"), "w").write("# tools_intraday 真票打印（QQQ、SPY、CLF；本金 10 万）\n" + txt)
    print(txt[:6000])


if __name__ == "__main__":
    run_fake() if sys.argv[1] == "假" else run_real()
