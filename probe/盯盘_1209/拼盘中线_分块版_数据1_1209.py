# -*- coding: utf-8 -*-
"""(数据-1)拼盘中线的分块版：口径和 拼盘中线_在Lin那台机器上跑_1209.py 一字不差，只是改成「一天一个小文件、可以断了接着跑、最后再按半年合并」,
因为跑的那台虚拟机每次最多只给 3 分钟。
  逐天:python3 本脚本 day  <1分钟线目录> <输出目录> <第几个worker> <共几个worker> <最多跑几秒>
  合并:python3 本脚本 merge <输出目录>
只读 2016-01-01 ~ 2021-12-31 的文件;同一天有两份的(2021-03-26)用 minute/all 那份(flat)。"""
import os, sys, re, gzip, time
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
mode = sys.argv[1]


def 名单(f, 对照):
    s = set(l.strip() for l in open(os.path.join(HERE, f), encoding="utf-8") if l.strip())
    return s | set(对照[对照.symbol.isin(s)].source_ticker)


if mode == "day":
    MIN_DIR, OUT, wi, wn, budget = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6])
    T0 = time.time(); D = os.path.join(OUT, "_每天"); os.makedirs(D, exist_ok=True)
    对照 = pd.read_csv(os.path.join(HERE, "取数名单_研究库代码对当时代码_2016到2021_1209.csv"))
    N5 = 名单("五分钟取数名单_每年成交额前100_2016到2021_1209.txt", 对照); N15 = 名单("十五分钟取数名单_每年成交额前300_2016到2021_1209.txt", 对照)
    by = {}
    for dp, dn, fn in os.walk(MIN_DIR):
        for f in fn:
            m = re.match(r"(\d{4}-\d{2}-\d{2})\.csv(\.gz)?$", f)
            if m and "2016-01-01" <= m.group(1) <= "2021-12-31":
                p = os.path.join(dp, f)
                if m.group(1) not in by or "/all/" in p: by[m.group(1)] = p
    days = sorted(by)[wi::wn]; done = 0
    for d in days:
        if os.path.exists(os.path.join(D, f"{d}_15.parquet")): continue
        if time.time() - T0 > budget: break
        p = by[d]
        with (gzip.open(p, "rt") if p.endswith(".gz") else open(p)) as fh:
            x = pd.read_csv(fh)
        x = x[x.ticker.isin(N5 | N15)]
        if "window_start" in x.columns:
            x = x.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v", "transactions": "n"}); t = pd.to_datetime(x.window_start, unit="ns", utc=True); 段 = "flat"
        else:
            t = pd.to_datetime(x.t, unit="ms", utc=True); 段 = "REST"
        x = x[["ticker", "o", "h", "l", "c", "v", "n"]].copy(); x["t"] = t.dt.tz_convert("America/New_York"); x["段"] = 段
        mm = x.t.dt.hour * 60 + x.t.dt.minute
        x = x[(mm >= 570) & (mm < 960)].copy(); x["mm"] = x.t.dt.hour * 60 + x.t.dt.minute
        for 档, N in ((5, N5), (15, N15)):
            y = x[x.ticker.isin(N)].copy(); y["桶"] = 570 + (y.mm - 570) // 档 * 档
            g = y.sort_values("t").groupby(["ticker", "桶"])
            z = pd.DataFrame({"open": g.o.first(), "high": g.h.max(), "low": g.l.min(), "close": g.c.last(), "volume": g.v.sum(), "trades": g.n.sum(), "minutes": g.o.size(), "段": g.段.first()}).reset_index()
            z.insert(0, "date", d); z["time_et"] = z.桶.map(lambda m: f"{m // 60:02d}:{m % 60:02d}"); z = z.drop(columns="桶")
            z.to_parquet(os.path.join(D, f"{d}_{档}.parquet.tmp"), index=False); os.replace(os.path.join(D, f"{d}_{档}.parquet.tmp"), os.path.join(D, f"{d}_{档}.parquet"))
        done += 1
    left = sum(1 for d in days if not os.path.exists(os.path.join(D, f"{d}_15.parquet")))
    print(f"worker {wi}: 这次做了 {done} 天，还剩 {left} 天", flush=True)

elif mode == "merge":
    OUT = sys.argv[2]; D = os.path.join(OUT, "_每天"); 记 = []
    fs = sorted(os.listdir(D))
    for 档, 名 in ((5, "五分钟"), (15, "十五分钟")):
        grp = {}
        for f in fs:
            if f.endswith(f"_{档}.parquet"):
                d = f[:10]; grp.setdefault((d[:4], "H1" if d[5:7] <= "06" else "H2"), []).append(os.path.join(D, f))
        for (y, h), L in sorted(grp.items()):
            z = pd.concat([pd.read_parquet(f) for f in L], ignore_index=True)
            for c in ("open", "high", "low", "close"): z[c] = z[c].astype("float32")
            fp = os.path.join(OUT, f"{名}_{y}_{h}.parquet"); z.to_parquet(fp, index=False)
            记.append(dict(周期=名, 年=y, 半年=h, 天数=z.date.nunique(), 只数=z.ticker.nunique(), 行数=len(z), 文件MB=round(os.path.getsize(fp) / 1e6, 1)))
            print(记[-1], flush=True)
    pd.DataFrame(记).to_csv(os.path.join(OUT, "说明_每年.csv"), index=False, encoding="utf-8-sig")
