# -*- coding: utf-8 -*-
"""《869》20 只票的脾性样表。美股到 2021-12-31（2022 年以后不读），BTC、ETH 到最新。算法 = 脾性_算法_1129.py；「一般的票」= out/基准表.csv（2005–2021）。
怎么写一行：
  · 一年几十次的习惯：取最近 24 个月（到截止日）的事件；这只票的数 =（次数 × 它自己的平均 + 50 × 一般的票）÷（次数 + 50）（《653》的掺法，k = 50）。
  · 少见的习惯（突破、大波段、顶、财报）：用全部历史，给它自己的原始数和次数，不掺（掺了以后基本只剩一般的票的数）。
  · 波动：最近 24 个月每个月底「ATR ÷ 收盘」的中位数，不掺；另给它在 2021 年 12 月所有在池个股里排第几（百分位，越大越动）。
  · 不到 10 次：写「次数太少，不列」。
分档：个股按 2021 年 12 月的 60 天日均成交额，落在当月在池个股的哪个三分之一；ETF 和 ETF 比；BTC、ETH 没有「一般的币」，拿美股大票当参照。"""
import os, glob, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("算", os.path.join(HERE, "脾性_算法_1129.py")); 算 = importlib.util.module_from_spec(sp); sp.loader.exec_module(算)
sp = importlib.util.spec_from_file_location("基", os.path.join(HERE, "基准表_1129.py")); 基 = importlib.util.module_from_spec(sp); sp.loader.exec_module(基)
票们 = ["SPY", "QQQ", "SMH", "SOXL", "TQQQ", "NVDA", "TSLA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AMD", "COST", "JPM", "XOM", "COIN", "PLTR", "BTC", "ETH"]
代码 = {"GOOGL": "GOOG"}; ETF = {"SPY", "QQQ", "SMH", "SOXL", "TQQQ"}; 杠杆 = {"SOXL", "TQQQ"}; 币 = {"BTC", "ETH"}; K = 50


def 读(s):
    if s in ETF:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]; k = d.adjusted_close / d.close
        return d.index, (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float)
    if s in 币:
        d = pd.read_csv(os.path.join(ROOT, f"market_tech_exam_1118/{s}_日线_Coinbase.csv")); d.index = pd.to_datetime(d.time).dt.tz_localize(None); d = d.sort_index()
        return (d.index, *(d[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume")))
    W = 基.读批(os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"), [代码.get(s, s)], ("open", "high", "low", "close", "volume"), "2003-06-01", "2021-12-31")
    c0 = 代码.get(s, s); x = W.xs(c0, axis=1, level=1).dropna(how="all")
    return (x.index, *(x[f].to_numpy(float) for f in ("open", "high", "low", "close", "volume")))


def 小时(s):
    c0 = 代码.get(s, s); fs = sorted(f for f in glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet")) if os.path.basename(f)[:4] <= "2021"); parts = []
    for f in fs:
        t = pq.read_table(f, columns=["symbol", "time_utc", "session", "open_adj", "close_adj"], filters=[("symbol", "=", c0)]).to_pandas()
        parts.append(t[t.session == "regular"])
    H = pd.concat(parts);
    if H.empty: return None
    H["日"] = H.time_utc.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize(); return H.sort_values("time_utc")


def 句子(hb, v, b, 档名):
    """一句大白话：和一般的票比。"""
    if not isinstance(v, (int, float)) or not np.isfinite(v): return ""
    u = 算.单位[hb]; 比 = lambda d, 阈: "高" if d > 阈 else ("低" if d < -阈 else "差不多")
    if u == "比例":
        d = (v - b) * 100; r = 比(d, 5)
        m = {"跳空以后当天补上的比例": ("跳空后当天就回补的比一般的票多，高开别急着追", "跳空后当天回补的比一般的票少", "跳空后当天回补的比例和一般的票差不多"),
             "跳空以后 3 天内补上的比例": ("跳空后三天内回补的比一般的票多", "跳空后三天内回补的比一般的票少", "三天内回补的比例和一般的票差不多"),
             "碰到前 20 天高点那天收盘站上去的比例": ("碰到前高、收盘站上去的比一般的票多", "碰到前高、收盘站上去的比一般的票少", "碰到前高站不站得住，和一般的票差不多"),
             "冲过前 20 天高点又收回来的比例": ("冲过前高又收回来的比一般的票多，突破要多看一天", "冲过前高又收回来的比一般的票少", "冲过前高又收回的比例和一般的票差不多"),
             "跌破前 20 天低点那天收盘收回来的比例": ("跌破前低、当天收回来的比一般的票多", "跌破前低、当天收回来的比一般的票少", "跌破前低收不收回，和一般的票差不多"),
             "上涨途中回调踩穿 20 日线的比例": ("上涨途中回调踩穿 20 日线的比一般的票多", "上涨途中回调踩穿 20 日线的比一般的票少", "回调踩不踩穿 20 日线，和一般的票差不多"),
             "突破后回踩的比例": ("箱体突破以后回踩的比一般的票多", "箱体突破以后回踩的比一般的票少", "突破后回不回踩，和一般的票差不多"),
             "财报第二天的方向和之后 5 天一样的比例": ("财报第二天的方向，之后五天接着走的比一般的票多", "财报第二天的方向，之后五天被走回去的比一般的票多", "财报后第二天和之后五天方向一不一样，跟一般的票差不多"),
             "开盘头一小时的方向和全天一样的比例": ("开盘头一小时和全天方向一致的比一般的票多", "开盘头一小时的方向被全天扭转的比一般的票多", "头一小时和全天方向一不一样，和一般的票差不多")}.get(hb)
        return m[{"高": 0, "低": 1, "差不多": 2}[r]] if m else ""
    if u == "倍ATR":
        d = v - b; r = 比(d, 0.15)
        if hb.startswith("上涨途中回调离"): return {"高": "上涨途中回调踩得比一般的票深", "低": "上涨途中回调踩得比一般的票浅", "差不多": "回调踩到 20 日线附近的位置，和一般的票差不多"}[r]
        if hb.startswith("突破后回踩多深"): return {"高": "突破后回踩踩得比一般的票深", "低": "突破后回踩踩得比一般的票浅", "差不多": "突破后回踩的深度和一般的票差不多"}[r]
        if hb.startswith("长下影线"): return {"高": "长下影线之后几天往上走得比一般的票多", "低": "长下影线之后几天往下走得比一般的票多", "差不多": "长下影线之后几天的走法和一般的票差不多"}[r]
    if u == "百分比":
        if hb.startswith("平时一天的波动"): return {"高": "平时波动比一般的票大，止损要放宽一些", "低": "平时波动比一般的票小", "差不多": "平时波动和一般的票差不多"}[比(v / b - 1, 0.2)]
        if hb.startswith("一波大涨一般涨多少"): return f"过去几轮大涨，中位每轮涨 {v:.0f}%"
        if hb.startswith("大涨见顶后"): return f"大涨见顶以后，中位回撤 {abs(v):.0f}%"
        if hb.startswith("财报第二天一般动多少"): return {"高": "财报第二天动得比一般的票大", "低": "财报第二天动得比一般的票小", "差不多": "财报第二天的动静和一般的票差不多"}[比(v / b - 1, 0.2)]
    if u == "周": return f"过去几轮大涨，中位走了 {v:.0f} 周"
    if u == "天": return f"突破后中位 {v:.0f} 天踩到最低"
    return ""


def 格式(hb, v):
    if not isinstance(v, (int, float)) or not np.isfinite(v): return str(v)
    u = 算.单位[hb]
    return {"比例": f"{v*100:.0f}%", "倍ATR": f"{v:+.2f} 倍 ATR", "百分比": f"{v:.1f}%", "周": f"{v:.0f} 周", "天": f"{v:.0f} 天"}.get(u, str(v))


if __name__ == "__main__":
    def _f(x):
        try: return float(x)
        except (TypeError, ValueError): return x
    B = pd.read_csv(os.path.join(OUT, "基准表.csv")); B = B[B.段 == "2005-2021"]
    base = {(r.习惯, r.组): _f(r.基准) for r in B.itertuples()}; 形态说明 = {(r.习惯, r.组): r.基准_说明 for r in B.itertuples()}
    DV = pd.read_parquet(os.path.join(OUT, "每月成交额.parquet")); dec = DV[(DV.月 == pd.Period("2021-12", "M")) & DV.在池 & DV.成交额.notna()].成交额
    q1, q2 = dec.quantile([1 / 3, 2 / 3])
    EA = pd.read_parquet(os.path.join(OUT, "事件_个股.parquet"), columns=["票", "知道日", "习惯", "值"]); vol21 = EA[(EA.习惯 == 算.清单[10][0]) & (EA.知道日.dt.to_period("M") == pd.Period("2021-12", "M"))].值
    财报 = 基.财报表(); out_md = []; rows = []
    for s in 票们:
        idx, o, h, l, c, v = 读(s); 截止 = idx[-1]
        X = 0.20 if (s in ETF and s not in 杠杆) else 0.40
        E = 算.日线习惯(s, idx, o, h, l, c, v, X, 财报.get(代码.get(s, s)) if s not in ETF | 币 else None, None)
        if s not in 币:
            Hh = 小时(s)
            if Hh is not None: E = pd.concat([E, 算.小时习惯(s, Hh)], ignore_index=True)
        if s in ETF: 组 = "ETF"; 组名 = "ETF"
        elif s in 币: 组 = "大票"; 组名 = "美股大票（币没有可比的一般的票，拿它当参照）"
        else:
            dv = pd.Series(c * v, index=idx).rolling(60, min_periods=20).mean().iloc[-1]; 组 = "大票" if dv > q2 else ("中票" if dv > q1 else "小票"); 组名 = {"大票": "成交额大的三分之一", "中票": "成交额居中", "小票": "成交额小的三分之一"}[组]
        首日 = idx[np.isfinite(c)][0]
        md = [f"### {s}{'（用 GOOG 的数据）' if s in 代码 else ''}", "", f"数据：{首日:%Y-%m} 到 {截止:%Y-%m-%d}；和「{组名}」比。", "",
              "> 这是这只票过去的习惯，是参考，不是保证；和别的信号合在一起看。", "",
              "| 用在哪 | 习惯 | 这只票 | 一般的票 | 看了多少次、多长时间 | 靠不靠得住 | 一句大白话 |", "|---|---|---|---|---|---|---|"]
        for (hb, u, 频, 可信, 用处) in 算.清单:
            b = base.get((hb, 组), np.nan); x = E[E.习惯 == hb]
            if hb != 算.清单[15][0] and not isinstance(b, float): b = np.nan
            if 频 == "多": x = x[x.知道日 > 截止 - pd.DateOffset(months=24)]; 时段 = "过去两年"
            else: 时段 = f"{x.知道日.min():%Y} 年以来" if len(x) else "一次都没有"
            n = len(x)
            if hb in (算.清单[16][0], 算.清单[17][0]) and (s in ETF or s in 币): md.append(f"| {用处} | {hb} | 不适用 | — | — | — | {'ETF' if s in ETF else '币'}没有财报 |"); continue
            if hb in (算.清单[7][0], 算.清单[8][0]) and s in 币: md.append(f"| {用处} | {hb} | 不适用 | — | — | — | 币 24 小时交易，几乎没有跳空 |"); continue
            if hb == 算.清单[18][0] and s not in 币 and n == 0: md.append(f"| {用处} | {hb} | 没有小时线 | {格式(hb, b) if np.isfinite(b) else '—'} | — | {可信} | 这只票这次没有小时线数据 |"); continue
            if hb == 算.清单[18][0] and s in 币: md.append(f"| {用处} | {hb} | 币没有开盘 | — | — | — | 币 24 小时交易，没有开盘头一小时 |"); continue
            if n < 10: md.append(f"| {用处} | {hb} | 次数太少，不列 | — | {时段} {n} 次 | {可信} | |"); rows.append(dict(票=s, 习惯=hb, 次数=n)); continue
            if hb == 算.清单[15][0]:
                vc = x.形态.value_counts(); 主 = vc.idxmax(); 占 = vc.max() / n
                md.append(f"| {用处} | {hb} | {主}（{占*100:.0f}%） | {形态说明.get((hb, 组), '—').split('；')[0]} | {时段} {n} 个顶 | {可信} | 过去的顶里「{主}」最多，{n} 个里占 {vc.max()} 个 |")
                rows.append(dict(票=s, 习惯=hb, 这只票=主, 次数=n)); continue
            own = x.值.astype(float)
            if hb == 算.清单[10][0]:
                val = float(own.median()); 排 = (vol21 < val).mean() * 100
                md.append(f"| {用处} | {hb} | {val:.1f}%（2021 年 12 月在所有在池个股里排第 {排:.0f} 百分位） | {b:.1f}%（中位） | {时段}，每月一个 | {可信} | {句子(hb, val, b, 组)} |")
                rows.append(dict(票=s, 习惯=hb, 这只票=val, 一般的票=b, 次数=n, 排第几百分位=排)); continue
            if 频 == "多": val = (n * own.mean() + K * b) / (n + K) if np.isfinite(b) else own.mean()
            else: val = own.median() if 算.单位[hb] in ("百分比", "周", "天") else own.mean()
            md.append(f"| {用处} | {hb} | {格式(hb, val)} | {格式(hb, b) if np.isfinite(b) else '—'} | {时段} {n} 次 | {可信} | {句子(hb, val, b, 组)} |")
            rows.append(dict(票=s, 习惯=hb, 这只票=val, 自己原始=own.mean() if 频 == '多' else val, 一般的票=b, 次数=n))
        out_md += md + [""]; print(s, "ok", flush=True)
    open(os.path.join(OUT, "样表_20只.md"), "w", encoding="utf-8").write("\n".join(out_md)); pd.DataFrame(rows).to_csv(os.path.join(OUT, "样表_20只.csv"), index=False); print("DONE")
