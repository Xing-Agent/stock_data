# -*- coding: utf-8 -*-
"""(数据-1 改的省内存版：每半年拼完就写盘、清掉，不把六年都攒在内存里;其余口径一字不改。原版见 拼盘中线_在Lin那台机器上跑_1209.py)
在 Lin 那台存着全量 1 分钟线的机器上跑：把 2016-01-04 ~ 2021-12-31 的 1 分钟线拼成 5 分钟、15 分钟线，只要名单上的票、只要常规时段。

★ 只读到 2021-12-31：文件名日期晚于 2021-12-31 的一个都不打开（2022 年起封存）。
用法（在仓库根目录 stock_data 下）：
    python3 probe/盯盘_1209/拼盘中线_在Lin那台机器上跑_1209.py  <1分钟线目录>
    <1分钟线目录> = 里面有 2016、2017……这些年份子文件夹、每天一个 YYYY-MM-DD.csv(.gz) 的那个（《160》说的 $HOME/美股历史数据/minute）。
输出：market_ext_1105/盘中线_2016_2021_1209/
    五分钟_{年}_H{1|2}.parquet   名单 = probe/盯盘_1209/五分钟取数名单_每年成交额前100_2016到2021_1209.txt（217 只，含 SPY/QQQ 等 ETF）
    十五分钟_{年}_H{1|2}.parquet 名单 = probe/盯盘_1209/十五分钟取数名单_每年成交额前300_2016到2021_1209.txt（596 只）
    各一份 说明_每年.csv：每年几天、几只、几行。
口径：价格原样照搬（《160》说 2021-03-26 以前已按拆股折到下载那天、以后是原始价），加一列 段 = "REST" / "flat" 记清是哪一段；折算在云端照《十五分钟线_1120》第二组的办法做，这里不动。
名单用的是当时的代码（改过名的按《取数名单_研究库代码对当时代码_2016到2021_1209.csv》都列进去了）。
"""
import os, sys, re, gzip, glob, io
import pandas as pd, numpy as np

MIN_DIR = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "market_ext_1105/盘中线_2016_2021_1209"); os.makedirs(OUT, exist_ok=True)
对照 = pd.read_csv(os.path.join(HERE, "取数名单_研究库代码对当时代码_2016到2021_1209.csv"))
def 名单(f):
    s = set(l.strip() for l in open(os.path.join(HERE, f), encoding="utf-8") if l.strip())
    return s | set(对照[对照.symbol.isin(s)].source_ticker)
N5 = 名单("五分钟取数名单_每年成交额前100_2016到2021_1209.txt"); N15 = 名单("十五分钟取数名单_每年成交额前300_2016到2021_1209.txt")
files = []
for dp, dn, fn in os.walk(MIN_DIR):
    for f in fn:
        m = re.match(r"(\d{4}-\d{2}-\d{2})\.csv(\.gz)?$", f)
        if m and "2016-01-01" <= m.group(1) <= "2021-12-31": files.append((m.group(1), os.path.join(dp, f)))
# 同一天有两份的(2021-03-26 在 minute/2021 和 minute/all 都有):用 all/ 那份(flat files),和「2021-03-26 起是 flat」的口径一致
_by = {}
for d, p in files:
    if d not in _by or "/all/" in p: _by[d] = p
files = sorted(_by.items()); print("要读的天数", len(files), files[0][0] if files else "-", "~", files[-1][0] if files else "-", flush=True)


def 读一天(p):
    with (gzip.open(p, "rt") if p.endswith(".gz") else open(p)) as fh:
        x = pd.read_csv(fh)
    x = x[x.ticker.isin(N5 | N15)]          # 先按名单筛，省时间省内存
    if "window_start" in x.columns:            # flat files：2021-03-26 以后
        x = x.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v", "transactions": "n"}); t = pd.to_datetime(x.window_start, unit="ns", utc=True); 段 = "flat"
    else:                                      # REST：2021-03-26 以前
        t = pd.to_datetime(x.t, unit="ms", utc=True); 段 = "REST"
    x = x[["ticker", "o", "h", "l", "c", "v", "n"]].copy(); x["t"] = t.dt.tz_convert("America/New_York"); x["段"] = 段
    return x


buf5, buf15, 记 = {}, {}, []


def 写(名, B, key):
    L = B.pop(key, None)
    if not L: return
    y, h = key
    z = pd.concat(L, ignore_index=True)
    for c in ("open", "high", "low", "close"): z[c] = z[c].astype("float32")
    z.to_parquet(os.path.join(OUT, f"{名}_{y}_{h}.parquet"), index=False)
    记.append(dict(周期=名, 年=y, 半年=h, 天数=z.date.nunique(), 只数=z.ticker.nunique(), 行数=len(z), 文件MB=round(os.path.getsize(os.path.join(OUT, f"{名}_{y}_{h}.parquet")) / 1e6, 1)))
    print(记[-1], flush=True)
    pd.DataFrame(记).to_csv(os.path.join(OUT, "说明_每年.csv"), index=False, encoding="utf-8-sig")


cur = None
for i, (d, p) in enumerate(files):
    key = (d[:4], "H1" if d[5:7] <= "06" else "H2")
    if os.path.exists(os.path.join(OUT, f"十五分钟_{key[0]}_{key[1]}.parquet")) and os.path.exists(os.path.join(OUT, f"五分钟_{key[0]}_{key[1]}.parquet")):
        continue   # 这半年已经写好(断了重跑时跳过)
    if cur is not None and key != cur:
        写("五分钟", buf5, cur); 写("十五分钟", buf15, cur)
    cur = key
    x = 读一天(p)
    mm = x.t.dt.hour * 60 + x.t.dt.minute
    x = x[(mm >= 570) & (mm < 960) & x.ticker.isin(N5 | N15)].copy()          # 常规时段 09:30–16:00
    x["mm"] = (x.t.dt.hour * 60 + x.t.dt.minute)
    for 档, N, B in ((5, N5, buf5), (15, N15, buf15)):
        y = x[x.ticker.isin(N)].copy(); y["桶"] = 570 + (y.mm - 570) // 档 * 档
        g = y.sort_values("t").groupby(["ticker", "桶"])
        z = pd.DataFrame({"open": g.o.first(), "high": g.h.max(), "low": g.l.min(), "close": g.c.last(), "volume": g.v.sum(), "trades": g.n.sum(), "minutes": g.o.size(), "段": g.段.first()}).reset_index()
        z.insert(0, "date", d); z["time_et"] = z.桶.map(lambda m: f"{m // 60:02d}:{m % 60:02d}"); z = z.drop(columns="桶")
        key = (d[:4], "H1" if d[5:7] <= "06" else "H2"); B.setdefault(key, []).append(z)
    if (i + 1) % 100 == 0: print(d, i + 1, "/", len(files), flush=True)
if cur is not None:
    写("五分钟", buf5, cur); 写("十五分钟", buf15, cur)
print("完成。请 git add market_ext_1105/盘中线_2016_2021_1209 && git commit && git push（单个文件超过 95MB 的告诉我，我再拆细）")
