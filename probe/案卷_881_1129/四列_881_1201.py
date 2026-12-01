# -*- coding: utf-8 -*-
"""《894》第 2 件 /《807》第 5 条：案卷的顶加四列（大盘类的票用）。
  ① 小盘和宽度有没有先见顶：IWM（2003-09 起）收盘最高那天比这个顶早几天；宽度 = 池子里站上 50 日线的比例（《363》那份，2004-01 起），顶前一年里宽度最高那天、顶那天的宽度。
  ② 见顶前 25 天的派发日：指数（或 ETF）收盘跌 ≥ 0.2%、量比前一天大的天数，数到顶那天为止（含）。
  ③ 跌破 50 日线的方式：顶以后第一次收盘跌破 50 日线那天，量是前 50 天均量的几倍、有没有跳空（开盘低于前一天最低）、当天跌多少。
  ④ 领涨股先破了几只：顶前 25 天那天，池子里成交额前 500、股价 ≥ 10 美元的票里，过去 126 天涨得最多的 10 只；到顶那天，几只已经收在自己的 50 日线下面。
  2003 年以前没有小盘、宽度、个股的数，写「没有数」。"""
import os, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); 缓 = os.path.join(HERE, "out", "缓存_个股收盘和成交额.parquet")
_iwm = _宽 = _池 = None

def _读():
    global _iwm, _宽, _池
    if _iwm is None:
        d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/IWM_日线.csv"), parse_dates=["date"]).set_index("date").sort_index(); _iwm = d.adjusted_close.loc[:"2021-12-31"]
        w = pd.read_csv(os.path.join(ROOT, "probe/派发顶_1121/宽度和派发日_每日.csv"), parse_dates=["date"]).set_index("date"); _宽 = w.b50.loc[:"2021-12-31"].dropna()
    if _池 is None:
        if os.path.exists(缓): _池 = pd.read_parquet(缓)
        else:
            f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); names = pq.read_schema(f).names
            cols = [n for n in names if n.startswith("('close'") or n.startswith("('dollar_volume'")]
            parts = []
            for b in range(0, len(cols), 2000):
                t = pq.read_table(f, columns=cols[b:b + 2000] + ["date"]).to_pandas(); t = t.set_index("date") if "date" in t.columns else t; t.index = pd.to_datetime(t.index); parts.append(t.loc[:"2021-12-31"].astype("float32"))
            _池 = pd.concat(parts, axis=1); _池.columns = [f"{c[0]}|{c[1]}" if isinstance(c, tuple) else c.replace("('", "").replace("')", "").replace("', '", "|") for c in _池.columns]; _池.to_parquet(缓)
    return _iwm, _宽, _池


def 四列(d, i0, 要个股=True):
    idx = d.index; t0 = idx[i0]; c, o, l, v = d.c.to_numpy(), d.o.to_numpy(), d.l.to_numpy(), d.v.to_numpy(); out = {}
    # ② 派发日
    if np.isfinite(v[max(0, i0 - 25):i0 + 1]).all() and (v[max(0, i0 - 25):i0 + 1] > 0).all() and i0 >= 26:
        n = sum(1 for j in range(i0 - 24, i0 + 1) if c[j] <= c[j - 1] * 0.998 and v[j] > v[j - 1]); out["顶前25天派发日"] = f"{n} 天"
    else: out["顶前25天派发日"] = "没有量"
    # ③ 跌破 50 日线
    s50 = pd.Series(c).rolling(50).mean().to_numpy(); j = next((j for j in range(i0 + 1, len(c)) if c[j] < s50[j]), None)
    if j is not None:
        vr = v[j] / np.nanmean(v[j - 50:j]) if np.isfinite(v[j - 50:j + 1]).all() and np.nanmean(v[j - 50:j]) > 0 else np.nan
        跳 = o[j] < l[j - 1]; 没开 = (not np.isfinite(o[j])) or (d.h.iat[j] == d.l.iat[j])
        out["跌破50日线"] = f"{j - i0} 天后（{idx[j]:%Y-%m-%d}），当天 {c[j] / c[j - 1] - 1:+.1%}，" + (f"量是平时的 {vr:.1f} 倍" if np.isfinite(vr) else "没量") + ("，没有开盘价，看不出跳空" if 没开 else ("，跳空" if 跳 else "，没跳空"))
    if t0 < pd.Timestamp("2004-02-01"):
        out["小盘先见顶"] = "没有数（IWM 2003-09 起）"; out["宽度先见顶"] = "没有数（宽度 2004 起）"; out["领涨股先破"] = "没有数（个股 2004 起）"; return out
    iwm, 宽, 池 = _读()
    w = iwm.loc[t0 - pd.Timedelta(days=365):t0 + pd.Timedelta(days=30)]; tm = w.idxmax()
    out["小盘先见顶"] = f"IWM 最高收盘在 {tm:%Y-%m-%d}（{'早' if tm < t0 else '晚'} {abs((tm - t0).days)} 天）；顶那天离它自己的最高 {iwm.loc[:t0].iloc[-1] / w.max() - 1:+.1%}"
    b = 宽.loc[t0 - pd.Timedelta(days=365):t0]
    if len(b): out["宽度先见顶"] = f"顶前一年宽度最高 {b.max():.0f}%（{b.idxmax():%Y-%m-%d}，早 {(t0 - b.idxmax()).days} 天）；顶那天 {b.iloc[-1]:.0f}%"
    if 要个股:
        cl = 池[[x for x in 池.columns if x.startswith("close|")]]; dv = 池[[x for x in 池.columns if x.startswith("dollar_volume|")]]
        cl.columns = [x.split("|")[1] for x in cl.columns]; dv.columns = [x.split("|")[1] for x in dv.columns]
        k = cl.index.searchsorted(t0); k0 = k - 25
        dv20 = dv.iloc[k0 - 19:k0 + 1].mean(); px = cl.iloc[k0]; r126 = cl.iloc[k0] / cl.iloc[k0 - 126] - 1
        ok = (px >= 10) & dv20.notna() & r126.notna(); 大 = dv20[ok].nlargest(500).index; top = r126[大].nlargest(10).index
        m50 = cl[top].iloc[k - 49:k + 1].mean(); 下 = [s for s in top if cl[s].iloc[k] < m50[s]]
        out["领涨股先破"] = f"10 只里 {len(下)} 只在指数见顶那天已经收在 50 日线下面" + (f"（{', '.join(下)}）" if 下 else "") + f"；10 只是 {', '.join(top)}"
    else: out["领涨股先破"] = "不适用"
    return out
