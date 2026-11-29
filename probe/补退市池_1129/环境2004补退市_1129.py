# -*- coding: utf-8 -*-
"""2005–2014 跑批环境 · 新旧两个池子同一套代码（丁 · 2026-11-29 · 《858》）

大白话：照 probe/两段时间_1120/环境2004_1120.py 一行一行抄，只多了一个开关 池="旧" / "新"：
  · 旧：面板 probe/并池2004_1107/ohlcv_panel_newpool.parquet、排名表 pool_MERGED2004_ALL_1107.csv、
        掩膜 probe/两段时间_1120/流动性池掩膜2004_*.parquet（原来那套，一个字节没动）
  · 新：本目录 面板_补退市_1129.parquet、排名表_补退市_1129.csv、流动性池掩膜2004补退市_*_1129.parquet
两边都用同一份元数据读法（engine 读 cache.META_PARQUET，这里指到各自的元数据），同一份并股折算、同一个留出池。
engine/ 不改；环境2004_1120.py 不改。
"""
import io, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
IDXDIR = os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120")
START, END = "2005-01-03", "2014-12-31"
门槛 = {"低": 5e6, "中": 1e7, "高": 2e7}
路 = {
    "旧": {"面板": os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"),
           "元数据": os.path.join(ROOT, "probe/并池2004_1107/panel_meta_newpool.parquet"),
           "排名表": os.path.join(ROOT, "probe/并池2004_1107/pool_MERGED2004_ALL_1107.csv"),
           "掩膜": lambda 档: os.path.join(ROOT, f"probe/两段时间_1120/流动性池掩膜2004_{档}.parquet")},
    "新": {"面板": os.path.join(HERE, "面板_补退市_1129.parquet"),
           "元数据": os.path.join(HERE, "面板元数据_补退市_1129.parquet"),
           "排名表": os.path.join(HERE, "排名表_补退市_1129.csv"),
           "掩膜": lambda 档: os.path.join(HERE, f"流动性池掩膜2004补退市_{档}_1129.parquet")},
}


def 读面板(path):
    """一列一列读成 numpy 再拼，省内存（直接 pd.read_parquet 这张 5 万多列的表要 5GB，拼出来只有 1.2GB）。数值一个不变。"""
    import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
    pf = pq.ParquetFile(path); names = pf.schema_arrow.names
    ix = [c for c in (pf.schema_arrow.pandas_metadata or {}).get("index_columns", []) if isinstance(c, str)]
    dates = pd.DatetimeIndex(pf.read(columns=ix).column(0).to_pandas())
    out = {}
    for f in ("close", "dollar_volume", "high", "low", "open", "volume"):
        cols = [n for n in names if n.startswith(f"('{f}',")]
        if not cols: continue
        syms = [n.split("'")[3] for n in cols]; order = np.argsort(syms, kind="stable")
        t = pf.read(columns=cols)
        arr = np.empty((len(dates), len(cols)), dtype="float64")
        for k, j in enumerate(order): arr[:, k] = t.column(int(j)).to_numpy(zero_copy_only=False)
        del t; pa.default_memory_pool().release_unused()
        out[f] = pd.DataFrame(arr, index=dates, columns=pd.Index([syms[j] for j in order], name="symbol"))
    return out


def 装层(B, 面板路径, 排名表):
    """照抄 跑基本面_1106.装层()，只把读面板换成 读面板()。"""
    import pandas as pd
    sys.path.insert(0, ROOT); os.chdir(ROOT)
    for d in ("probe/补齐能力_1106", "probe/基本面跑批_1106", "probe/v2_rerun_1030", "probe/friction_rerun_1104"):
        sys.path.insert(0, os.path.join(ROOT, d))
    from engine import cache, data, pool_scope, pat6_ops
    pat6_ops.install()
    import 接新财报库_1106 as EXT, 瘦身财报库_1106 as SLIM
    import 基本面零件_1106 as PARTS, 策略零件_1106 as MINE, 补股数闸_1106 as SHARE
    import rerun_core_1030 as RC
    EXT.install(); SLIM.install(); SHARE.install(); PARTS.install(); MINE.install()
    cache._PANEL = 读面板(面板路径)
    RC._IDX_CACHE["idx"] = pool_scope.PoolIndex(path=排名表)
    data.PERF_START = B.PERF_START
    return RC


def install(池="新"):
    P = 路[池]
    sys.path.insert(0, ROOT)
    for d in ("probe/基本面跑批_1106", "probe/并池_1107", "probe/含分红重出_1116"):
        sys.path.insert(0, os.path.join(ROOT, d))
    import pandas as pd
    import 跑基本面_1106 as B
    RC = 装层(B, P["面板"], P["排名表"])          # ★ 直接读这一张，不再读 2015 那张
    from engine import cache, data
    cache.META_PARQUET = P["元数据"]
    data.PERF_START, data.PERF_END = START, END
    try:
        import 接新基准_1107 as BM; BM.install()
    except Exception as e:
        print("接新基准没装上：", repr(e)[:120])
    old = data.load_benchmark
    def lb(symbol):
        p = os.path.join(IDXDIR, f"{symbol}_日线.csv")
        if os.path.exists(p):
            d = pd.read_csv(p, parse_dates=["date"]).set_index("date")
            return pd.DataFrame({"open": d.open_adj, "high": d.high_adj, "low": d.low_adj, "close": d.close_adj, "volume": d.volume_adj})
        return old(symbol)
    data.load_benchmark = lb
    import 补分红_1107 as DIV
    try: DIV.install()
    except Exception as e: print("补分红没装上：", repr(e)[:120])
    import 按表折算_1118 as FIX
    FIX.窗口起 = "2003-01-01"
    rep = FIX.install(); drop = set(FIX.要拿掉的票())
    cut = pd.Timestamp(END)
    if cache._PANEL["close"].index[-1] > cut:
        cache._PANEL = {f: df.loc[:cut] for f, df in cache._PANEL.items()}
    _pm = cache.panel_meta
    def pm():
        m_ = _pm().copy(); z = pd.to_datetime(m_["zero_bar"], errors="coerce"); m_["zero_bar"] = z.where(z <= cut, pd.NaT); return m_
    cache.panel_meta = pm
    hold = json.load(io.open(os.path.join(ROOT, B.HOLD), encoding="utf-8")); hs = set(hold["留出池名单"])
    close = cache._PANEL["close"]
    dev = sorted(s for s in close.columns if s not in hs and s not in drop)
    return {"RC": RC, "dev": dev, "留出池": hs, "折算": {k: len(v) for k, v in rep.items()}, "拿掉": sorted(drop), "池": 池, "路": P}


def 掩膜(池="新", 档="中"):
    import pandas as pd
    return pd.read_parquet(路[池]["掩膜"](档))


def 流动性池(dev, 档="中"):
    """照抄 环境2004_1120.流动性池()，一个字不改。"""
    import numpy as np, pandas as pd
    from engine import cache
    close = cache._PANEL["close"][dev].astype(float); vol = cache._PANEL["volume"][dev].astype(float)
    adv = (close * vol).rolling(20, min_periods=20).mean(); bars = close.notna().cumsum()
    idx = close.index; perf = idx[(idx >= pd.Timestamp(START)) & (idx <= pd.Timestamp(END))]
    q = pd.Series(perf.quarter, index=perf)
    调 = [perf[0]] + [d for d, a, b in zip(perf[1:], q.values[1:], q.values[:-1]) if a != b]
    T = 门槛[档]; mask = pd.DataFrame(False, index=perf, columns=dev); 在 = np.zeros(len(dev), bool); ns = []
    for k, d in enumerate(调):
        i = idx.get_loc(d); c, a, n = close.iloc[i - 1].to_numpy(), adv.iloc[i - 1].to_numpy(), bars.iloc[i - 1].to_numpy()
        进 = (c >= 5.0) & (a >= T) & (n >= 60); 留 = (c >= 4.0) & (a >= T * 0.8) & (n >= 60)
        在 = np.where(在, 留, 进) & np.isfinite(c)
        end = 调[k + 1] if k + 1 < len(调) else None
        seg = perf[(perf >= d) & ((perf < end) if end is not None else True)]
        mask.loc[seg] = 在; ns.append(int(在.sum()))
    return mask, {"调仓次数": len(调), "成分只数_最少_中位_最多": [min(ns), int(np.median(ns)), max(ns)]}
