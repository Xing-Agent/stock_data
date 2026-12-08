# 给 Gemini 独立认用的图：只画走势、200 日线、要看的那一段。不画机器认的摸高点和颈线，标题里不带初判。
import os, importlib.util, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
H = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("m", os.path.join(H, "派发顶一列_1207.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
c = m.读(); ma200 = c.rolling(200).mean().values
T = pd.read_csv(os.path.join(m.FR, "逐次_1971起.csv"))
out = os.path.join(H, "out", "给Gemini_干净图_64张_不带初判.pdf"); pdf = PdfPages(out)
for k, x in enumerate(T.itertuples(), 1):
    r = m.一次(c, ma200, x.高点, x.低点); s, l, tops, lows, nk_i, nk, br, d10 = r.pop("_图")
    a = max(0, s - 20); b = min(len(c) - 1, l + 63); xs = c.iloc[a:b + 1]
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.plot(xs.index, xs.values, color="#1f3b73", lw=1.2, label="纳指综合（收盘价）"); ax.plot(xs.index, ma200[a:b + 1], color="#aaa", lw=0.9, ls="--", label="200 日线")
    ax.axvspan(c.index[s], c.index[d10], color="#f5b041", alpha=0.10, label="要看的那段（高点前 9 个月 → 跌满 10%）")
    ax.set_title(f"#{k}  纳指综合  高点 {x.高点} → 低点 {x.低点}  跌 {x.跌幅}% / {x.跌了几天} 天", fontsize=10)
    ax.legend(loc="lower left", fontsize=7.5); ax.grid(alpha=0.2); fig.tight_layout(); pdf.savefig(fig); plt.close(fig)
pdf.close(); print(out, os.path.getsize(out))
