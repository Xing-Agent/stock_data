import os, sys, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for 段 in ("一", "二"):
    src = open(os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), encoding="utf-8").read().split("单 = []; 股性缓存 = {}")[0]
    g = {"__file__": os.path.join(ROOT, "probe/做空三样和对冲_1206/做空三样_1206.py"), "__name__": "x"}; sys.argv = ["x", 段]
    exec(compile(src, "x", "exec"), g); ATR, C = g["ATR"], g["C"]
    def 股(j, t):
        a = ATR[max(t - 251, 0):t + 1, j] / C[max(t - 251, 0):t + 1, j]; a = a[np.isfinite(a)]
        if len(a) < 150: return "没数据"
        m = np.median(a); return "稳" if m < 0.028 else ("妖" if m > 0.05 else "标准")
    for 池 in "AB":
        for 名 in ("默认", "不看开关"):
            p = f"out/逐笔_{段}_{池}_{名}.parquet"
            if not os.path.exists(p): continue
            T = pd.read_parquet(p); T["股性"] = [股(j, t) for j, t in zip(T.j, T.t)]; T["年"] = T.信号日.dt.year
            T.to_parquet(p)
            print(段, 池, 名, "| 年:", " ".join(f"{y}:{len(h)}/{h.R.mean():+.2f}R/{h.P.mean():+.1f}%" for y, h in T.groupby("年")))
            print("    ", " | ".join(f"{c}={v}:{len(h)}{'⚠' if len(h)<100 else ''}/{h.R.mean():+.2f}R" for c in ("标普200上", "带", "股性") for v, h in T.groupby(c)))
