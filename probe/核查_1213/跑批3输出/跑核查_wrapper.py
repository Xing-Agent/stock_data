"""只为核查脚本补一个读数口子：它要的 面板_补退市_{open,high,low,close,volume}.parquet 在这台机器上没有，
同一份数在 probe/补退市池_1129/面板_补退市_1129.parquet 里（两层列：字段, 票）。这里在本进程里把读那五个文件改成从合并面板里切，别的不动。"""
import sys, runpy, pandas as pd
_orig = pd.read_parquet; _cache = {}
def rp(path, *a, **k):
    p = str(path)
    if "等回踩补没成交_1129/面板_补退市_" in p:
        f = p.rsplit("_", 1)[-1].replace(".parquet", "")
        if "all" not in _cache: _cache["all"] = _orig("/home/claude/stock_data/probe/补退市池_1129/面板_补退市_1129.parquet")
        return _cache["all"][f].copy()
    return _orig(path, *a, **k)
pd.read_parquet = rp
script = sys.argv[1]; sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
