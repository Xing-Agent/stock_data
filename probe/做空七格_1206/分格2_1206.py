import os, sys, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for 段 in ("一", "二"):
    src = open(os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
    g = {"__file__": os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), "__name__": "x"}; sys.argv = ["x", 段]
    exec(compile(src, "x", "exec"), g); ATR, C = g["ATR"], g["C"]
    T = pd.read_parquet(f"out/两样_{段}.parquet"); T = T[T.样 == "向下突破（等反抽）"].copy()
    def 股(j, t):
        a = ATR[max(t - 251, 0):t + 1, j] / C[max(t - 251, 0):t + 1, j]; a = a[np.isfinite(a)]
        if len(a) < 150: return "没数据"
        m = np.median(a); return "稳" if m < 0.028 else ("妖" if m > 0.05 else "标准")
    T["股性"] = [股(j, t) for j, t in zip(T.j, T.t)]; T["年"] = pd.to_datetime(T.日).dt.year
    print(段, " | ".join(f"{c}={v}:{len(h)}{'⚠' if len(h)<100 else ''}/{h.Rr.mean():+.2f}R/{h.P.mean():+.2f}%" for c in ("带", "股性") for v, h in T.groupby(c)))
    print("  年:", " ".join(f"{y}:{len(h)}/{h.Rr.mean():+.2f}R" for y, h in T.groupby("年")))
