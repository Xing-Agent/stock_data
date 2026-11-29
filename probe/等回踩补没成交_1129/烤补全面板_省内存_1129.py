# -*- coding: utf-8 -*-
"""把丁的《695》补全池子面板在本容器里重烤出来（面板文件不进仓库，要现烤）。
丁的 建补退市池_1129.py 一次把整张宽表读进来再拼再写，峰值超过这个容器 3.2GB 的内存上限，被杀。
这里读它的源码、在内存里改三处，原文件一个字节不动、算法一个字不改：
  ① 读旧面板：一个字段一个字段读成 numpy、先截到 2014-12-31（数值不变，照 环境2004补退市_1129.读面板 的做法）；
  ② 写面板：不拼成一张大表，一个字段写一个文件，放在本目录 面板_补退市_<字段>.parquet（字段 open/high/low/close/volume；dollar_volume 这单用不上，不写）；
  ③ 元数据、排名表、报告都不写（那几份在仓库里，是丁的），只把本次的计数写到本目录 烤面板_计数.json，和丁的报告逐项比。
用法：python3 烤补全面板_省内存_1129.py
"""
import os, io, json, sys
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "probe/补退市池_1129/建补退市池_1129.py")
s = io.open(SRC, encoding="utf-8").read()

新读 = '''def 读旧面板():
    import pyarrow as pa
    pf = pq.ParquetFile(OLD_PANEL); names = pf.schema_arrow.names
    ix = [c for c in (pf.schema_arrow.pandas_metadata or {}).get("index_columns", []) if isinstance(c, str)]
    dates = pd.DatetimeIndex(pf.read(columns=ix).column(0).to_pandas()); keep = np.flatnonzero(dates <= CUT); dates = dates[keep]
    out = {}
    for f in FIELDS:
        cols = [n for n in names if n.startswith(f"('{f}',")]
        syms = [n.split("'")[3] for n in cols]
        arr = np.empty((len(dates), len(cols)), dtype="float64")
        for a in range(0, len(cols), 2000):
            t = pf.read(columns=cols[a:a + 2000])
            for k in range(t.num_columns): arr[:, a + k] = t.column(k).to_numpy(zero_copy_only=False)[keep]
            del t; pa.default_memory_pool().release_unused()
        out[f] = pd.DataFrame(arr, index=dates, columns=pd.Index(syms, name="symbol"))
    wide = pd.concat(out, axis=1); wide.columns.names = ["field", "symbol"]
    return wide
'''
a = s.index("def 读旧面板():"); b = s.index("def 读退市库():")
s = s[:a] + 新读 + "\n\n" + s[b:]

old_write = s[s.index("    newwide = pd.concat({f: piv[f] for f in FIELDS}, axis=1)"): s.index("def 排名表(dv):")]
new_write = '''    for f in ("open", "high", "low", "close", "volume"):
        x = pd.concat([wide[f], piv[f]], axis=1).sort_index(axis=1)
        x.columns = [str(c) for c in x.columns]; x.index.name = "date"
        x.to_parquet(os.path.join(OUTDIR, f"面板_补退市_{f}.parquet")); 合计 = x.shape[1]; del x
    nm = meta_rows
    报["新面板"] = {"原面板_只": len(old_syms), "并进来的退市库_只": len(nm), "合计_只": int(合计),
                 "日历": f"{cal[0].date()} → {cal[-1].date()}"}
    io.open(os.path.join(OUTDIR, "烤面板_计数.json"), "w", encoding="utf-8").write(json.dumps(报, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(报["新面板"], ensure_ascii=False), "写完", flush=True)


'''
s = s.replace(old_write, new_write)
assert "allw.to_parquet" not in s and "meta.to_parquet" not in s and "建补退市池_报告_1129.json" not in s.split("def 排名表")[0]
g = {"__name__": "__main__", "__file__": SRC, "OUTDIR": HERE}
exec(compile(s, SRC, "exec"), g)

# 和丁的报告逐项比（不比 ★口径 和 排名表那项）
mine = json.load(io.open(os.path.join(HERE, "烤面板_计数.json"), encoding="utf-8"))
ding = json.load(io.open(os.path.join(ROOT, "probe/补退市池_1129/建补退市池_报告_1129.json"), encoding="utf-8"))
差 = [k for k in ding if k not in ("★口径", "排名表_每年排进的只数") and json.dumps(ding.get(k), sort_keys=True, default=str) != json.dumps(mine.get(k), sort_keys=True, default=str)]
print("和丁的报告不一样的项：", 差 if 差 else "没有")
