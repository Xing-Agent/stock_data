# -*- coding: utf-8 -*-
"""《858》第一步：把退市库并进 2005–2014 的池子，照原规则重建（丁 · 2026-11-29）

大白话：原来 2005–2014 的面板几乎没有死掉的公司。这里把数据组的退市股日线（market_ext_1105/退市股日线_1121/）
并进去，再用和原来一模一样的规则重建两样东西：
  ① 每年排名表：每年第一个交易日，按之前 60 个交易日的日均成交额排名（照抄 建排名表2004_1107.py）
  ② 流动性掩膜：季度第一个交易日调，用前一天为止的数据：收盘 ≥5、20 日均成交额 ≥ 门槛、满 60 根；留池 4 美元 / ×0.8
     （照抄 环境2004_1120.py 的 流动性池()，低 / 中 / 高三档）
原来的文件一个字节不动，engine/ 不改。输出全在本目录，名字带 1129。

退市股怎么并（每一条都在报告里计数）：
  · 价格用 *_adj（只折了它自己的拆股）；成交额 = close_adj × volume_adj
  · 只要 2014-12-31 以前的行情（2015 年以后退市、但 2005–2014 在交易的也并进来 —— 它们在这十年里同样缺）
  · 和面板里的票是同一只（换了代码）：用「这只票自己十个最大波动日的涨跌幅」去面板里对，对上 8 个以上算同一只，不并
  · 退市库里同一家公司（同 CIK）：
      前后接着的（旧代码最后一天和新代码第一天隔 ≤10 天、价格接得上）→ 接成一只，用后一个代码
      同时在交易的（多是 A / B 股）→ 只留成交额大的那只
  · 指数基金、权证、票据、SPAC 单位 → 不并（MLP、BDC、ADR 原面板里本来就有，照留，同一规则）
  · 坏点：
      「高低价可疑的日子」：最高价压回 max(开, 收)，最低价压回 min(开, 收)
      一天的尖刺：收盘比前一天、后一天都离谱 3 倍以上（比如 2007-06-13 一批纳斯达克票都印成 25.55、WB 2008-09-29 印成 0.01）→ 改成前一天的收盘
      单日涨 3 倍以上、不回来、前后 20 天成交量掉到一半以下（多半是漏了并股）→ 整只不并；成交量没掉的当真行情照留
      单日跌到三分之一以下、不回来（真的崩了，比如贝尔斯登、房利美）→ 照留
  · 结算：破产的（怎么退的.csv = 破产），最后交易日后一个交易日加一根 0 价 bar（清零）；
          其余在最后一根按最后收盘价结算（engine 碰到最后一根就按收盘平掉）
用法：python3 probe/补退市池_1129/建补退市池_1129.py     （约 10 分钟，峰值内存约 3GB）
前提：probe/并池2004_1107/ohlcv_panel_newpool.parquet 已用 烤并池2004修接缝_A路_1108.py 烤好（gitignore，3 分钟可复现）
"""
import glob, io, json, os, sys, time
import numpy as np, pandas as pd, pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
os.chdir(ROOT)
OLD_PANEL = "probe/并池2004_1107/ohlcv_panel_newpool.parquet"
OLD_META = "probe/并池2004_1107/panel_meta_newpool.parquet"
DEL = "market_ext_1105/退市股日线_1121/"
CUT = pd.Timestamp("2014-12-31")
FIELDS = ["open", "high", "low", "close", "volume", "dollar_volume"]
非普通股 = (r"\bETF\b|\bETN\b|ISHARES|PROSHARES|SPDR|POWERSHARES|DIREXION|\bINDEX\b|WARRANT|\bWTS?\b|\bNOTES?\b|"
          r"UNIT 1 COM|UNITS? 1 COM|UTS 1 COM|MITTS")   # 只拿掉指数基金 / 权证 / 票据 / SPAC 单位；MLP、BDC、ADR 原面板里本来就有（EPD、ARCC、BBD），照留
报 = {"★口径": __doc__.strip()[:2600]}


def 读旧面板():
    f = pq.ParquetFile(OLD_PANEL)
    wide = f.read().to_pandas()
    wide = wide.loc[:CUT]
    return wide


def 读退市库():
    cols = ["symbol", "cik", "polygon_composite_figi", "date", "open_adj", "high_adj", "low_adj", "close_adj",
            "volume_adj", "split_coefficient"]
    parts = []
    for f in sorted(glob.glob(DEL + "退市于*.parquet")):
        d = pd.read_parquet(f, columns=cols)
        d = d[(d.date <= "2014-12-31") & (d.date >= "2003-09-01")].copy()
        d["文件"] = os.path.basename(f)[3:-8]
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")
    return d


def 十大波动日对面板(d, close_old):
    r = close_old.astype("float32").pct_change(fill_method=None)
    R = r.to_numpy(); dates = r.index; cols = np.array(r.columns)
    hits = {}
    for s, g in d.groupby("symbol"):
        g = g.set_index("date").close_adj
        rr = g.pct_change().where(g.shift() >= 1)
        rr = rr[rr.index.isin(dates)].dropna()
        if len(rr) < 30:
            continue
        top = rr.abs().nlargest(10).index
        ii = dates.get_indexer(top); v = rr.loc[top].to_numpy()
        h = (np.abs(R[ii, :] - v[:, None]) < 0.002).sum(0)
        j = np.flatnonzero(h >= 8)
        if len(j):
            hits[s] = [str(x) for x in cols[j]]
    return hits


def 清坏点(d):
    """返回 (清过的 d, 要整只拿掉的票, 计数)。"""
    sus = pd.read_csv(DEL + "高低价可疑的日子.csv", encoding="utf-8-sig")
    sus["日期"] = pd.to_datetime(sus["日期"])
    key = pd.MultiIndex.from_frame(sus[["代码", "日期"]].rename(columns={"代码": "symbol", "日期": "date"}))
    m = pd.MultiIndex.from_frame(d[["symbol", "date"]]).isin(key)
    oc_hi = d[["open_adj", "close_adj"]].max(axis=1); oc_lo = d[["open_adj", "close_adj"]].min(axis=1)
    d.loc[m, "high_adj"] = oc_hi[m]; d.loc[m, "low_adj"] = oc_lo[m]
    n_hl = int(m.sum())
    # 单日 3 倍
    d = d.reset_index(drop=True)
    g = d.groupby("symbol", sort=False)
    prev = g.close_adj.shift(1); nxt = g.close_adj.shift(-1)
    # 一天的尖刺：这一天的收盘比前一天、后一天都离谱 3 倍以上（同一个方向）→ 改成前一天的收盘
    up_sp = (d.close_adj > 3 * prev) & (d.close_adj > 3 * nxt)
    dn_sp = (d.close_adj < prev / 3) & (d.close_adj < nxt / 3)
    spike = up_sp | dn_sp
    n_spike = int(spike.sum())
    for c in ("open_adj", "high_adj", "low_adj", "close_adj"):
        d.loc[spike, c] = prev[spike]
    # 改平以后再算：涨 3 倍以上不回来的，看前后 20 天成交量 —— 成交量掉到一半以下，多半是漏了并股（价格 × N、股数 ÷ N）→ 整只不并；
    # 成交量没掉的是真行情（比如 HGSI 2009-07-20、IDIX 2014-06-09），照留
    g = d.groupby("symbol", sort=False)
    prev = g.close_adj.shift(1)
    r = d.close_adj / prev
    vb = g.volume_adj.transform(lambda v: v.shift(1).rolling(20, min_periods=5).median())
    va = g.volume_adj.transform(lambda v: v[::-1].shift(1).rolling(20, min_periods=5).median()[::-1])
    up = r > 3
    漏并股 = up & ((va / vb) < 0.5)
    真涨 = up & ~漏并股
    down = r < 1 / 3
    拿掉 = set(d.loc[漏并股, "symbol"])
    计 = {"高低价压回开收盘_天": n_hl, "一天尖刺改平_天": n_spike,
         "一天尖刺_明细": d.loc[spike, ["symbol", "date"]].astype(str).values.tolist(),
         "涨3倍不回来且成交量掉到一半以下_疑似漏并股_整只拿掉_只": len(拿掉),
         "疑似漏并股_明细": d.loc[漏并股, ["symbol", "date"]].astype(str).values.tolist(),
         "涨3倍不回来但成交量没掉_当真行情照留_天": int(真涨.sum()),
         "当真行情照留_明细": d.loc[真涨, ["symbol", "date"]].astype(str).values.tolist(),
         "跌到三分之一以下不回来_照留_天": int(down.sum()),
         "跌到三分之一以下_明细": d.loc[down, ["symbol", "date"]].astype(str).values.tolist()}
    return d, 拿掉, 计


def _名键(n):
    import re
    w = [x for x in re.sub(r"[^A-Z0-9 ]", " ", str(n).upper()).split() if x not in ("THE", "INC", "CORP", "CO")]
    return w[0] if w else ""


def 接同一家公司(d, 公司名):
    """同 CIK：前后接着的接起来（用后一个代码）；同时交易的只留成交额大的。
    ★ 退市库的 cik 列有一部分是错的（CUTTER & BUCK 和 PHARMACYCLICS 同一个 cik），所以再加一道：
      前后接着的 —— 隔 ≤10 天、价格接得上（0.9~1.1）；同时交易的 —— 公司名第一个词一样（SCR.A / SCR.B 这种）。"""
    d["dv"] = d.close_adj * d.volume_adj
    s = d.groupby("symbol").agg(cik=("cik", "first"), a=("date", "min"), b=("date", "max"),
                                dv=("dv", "median"), c0=("close_adj", "first"), c1=("close_adj", "last"))
    s = s[s.cik.notna() & (s.cik.astype(str).str.strip() != "")]
    改名 = {}; 同时 = []
    for cik, grp in s.groupby("cik"):
        if len(grp) < 2:
            continue
        grp = grp.sort_values("a")
        names = list(grp.index)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                x, y = grp.loc[names[i]], grp.loc[names[j]]
                if y.a > x.b:     # 前后接着
                    gap = (y.a - x.b).days
                    ok = gap <= 10 and 0.9 <= (y.c0 / x.c1 if x.c1 else 0) <= 1.1
                    if ok:
                        改名[names[i]] = names[j]
                elif _名键(公司名.get(names[i], "")) == _名键(公司名.get(names[j], "")) != "":   # 时间重叠、名字也一样
                    同时.append((names[i], names[j], float(x.dv), float(y.dv)))
    # 改名链：一路追到最后一个代码
    def 终点(x):
        seen = set()
        while x in 改名 and x not in seen:
            seen.add(x); x = 改名[x]
        return x
    映射 = {a: 终点(a) for a in 改名}
    丢 = set()
    for a, b, da, db in 同时:
        if 映射.get(a, a) == 映射.get(b, b):
            continue
        丢.add(a if da < db else b)
    d["symbol"] = d["symbol"].map(lambda x: 映射.get(x, x))
    d = d.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")
    return d, 映射, 丢, 同时


def main():
    t0 = time.time()
    wide = 读旧面板()
    cal = wide.index
    old_syms = list(wide["close"].columns)
    print(f"旧面板 {len(old_syms)} 只 × {len(cal)} 天（截到 2014-12-31）  {time.time()-t0:.0f}s", flush=True)

    d = 读退市库()
    总表 = pd.read_csv(DEL + "总表.csv", dtype=str, encoding="utf-8-sig")
    总表 = 总表[总表["交易天数"].notna()].drop_duplicates("代码", keep="last").set_index("代码")
    怎么退 = pd.read_csv(DEL + "怎么退的.csv", dtype=str, encoding="utf-8-sig").drop_duplicates("代码", keep="last").set_index("代码")["怎么退的"]
    报["退市库_2014年底以前有行情的_只"] = int(d.symbol.nunique())
    报["退市库_按退市年份文件_只"] = d.groupby("文件").symbol.nunique().to_dict()

    # 1) 不是普通股
    名 = 总表["公司名"].reindex(d.symbol.unique()).fillna("").str.upper()
    非 = set(名[名.str.contains(非普通股, regex=True)].index)
    非 |= {x for x in 名.index if x.endswith(("w", ".WD", ".WI", ".U", ".W", ".WS"))}   # 发行前交易（when-issued）、SPAC 单位、权证
    原因 = {x: "不是普通股" for x in 非}
    d = d[~d.symbol.isin(非)]
    报["不是普通股_不并_只"] = len(非)
    # 2) 和面板里同一只（换了代码）
    hits = 十大波动日对面板(d, wide["close"])
    原因.update({x: "和原面板里的票是同一只:" + ",".join(v) for x, v in hits.items()})
    d = d[~d.symbol.isin(set(hits))]
    报["和面板里的票是同一只_不并_只"] = len(hits)
    报["和面板里的票是同一只_明细"] = hits
    print(f"非普通股 {len(非)}，和面板同一只 {len(hits)}  {time.time()-t0:.0f}s", flush=True)
    # 3) 同 CIK
    d, 映射, 丢, 同时 = 接同一家公司(d, 总表["公司名"].to_dict())
    原因.update({a: "换代码,接到:" + b for a, b in 映射.items()})
    原因.update({x: "同一家公司两只同时交易,丢成交额小的" for x in 丢})
    d = d[~d.symbol.isin(丢)]
    报["同一家公司换代码_接成一只_接掉的旧代码_只"] = len(映射)
    报["同一家公司换代码_明细"] = 映射
    报["同一家公司同时有两只在交易_丢掉成交额小的_只"] = len(丢)
    报["同一家公司同时两只_明细"] = 同时
    # 4) 坏点
    d, 拿掉, 计 = 清坏点(d)
    原因.update({x: "疑似漏并股" for x in 拿掉})
    d = d[~d.symbol.isin(拿掉)]
    报["坏点"] = 计
    print(f"同CIK接 {len(映射)} 丢 {len(丢)}；坏点 {({k: v for k, v in 计.items() if not isinstance(v, list)})}  {time.time()-t0:.0f}s", flush=True)
    # 5) 和旧面板代码撞名的（退市库里本来该带后缀，防万一）
    撞 = set(d.symbol) & set(old_syms)
    原因.update({x: "和面板代码撞名" for x in 撞})
    d = d[~d.symbol.isin(撞)]
    报["每只没并进来的原因"] = 原因
    报["和面板代码撞名_不并_只"] = sorted(撞)
    d = d[d.date.isin(cal)]

    # 6) 铺到日历上
    new_syms = sorted(d.symbol.unique())
    piv = {}
    for f, c in (("open", "open_adj"), ("high", "high_adj"), ("low", "low_adj"), ("close", "close_adj"), ("volume", "volume_adj")):
        piv[f] = d.pivot(index="date", columns="symbol", values=c).reindex(index=cal, columns=new_syms)
    meta_rows = []
    原代码 = {v: k for k, v in 映射.items()}
    清零 = 0
    文件of = d.groupby("symbol")["文件"].last().to_dict()
    for s in new_syms:
        cl = piv["close"][s]
        v = cl.notna().to_numpy()
        if v.sum() == 0:
            continue
        fi, la = int(np.flatnonzero(v)[0]), int(np.flatnonzero(v)[-1])
        last = cal[la]
        库码 = 原代码.get(s, s)
        how = 怎么退.get(s, 怎么退.get(库码, "不知道"))
        z = None
        退了 = last < CUT   # 2014-12-31 那天还在交易的，在这一段看来没退市
        if 退了 and how == "破产" and la + 1 < len(cal):
            z = cal[la + 1]
            for f in ("open", "high", "low", "close"):
                piv[f].iat[la + 1, piv[f].columns.get_loc(s)] = 0.0
            piv["volume"].iat[la + 1, piv["volume"].columns.get_loc(s)] = 0.0
            清零 += 1
        meta_rows.append({"symbol": s, "status": "ok", "n_bars": int(v.sum()), "first_bar": cal[fi], "last_bar": last,
                          "delisted": bool(退了), "zero_bar": z,
                          "settlement_basis": ("破产清零" if z is not None else ("最后收盘价" if 退了 else "")),
                          "settlement_price": (0.0 if z is not None else (float(cl.iloc[la]) if 退了 else None)),
                          "settlement_fallback_last_close": bool(退了 and z is None),
                          "size_group": "unknown", "sector": "",
                          "来源": "退市库1121", "怎么退的": how,
                          "退市库年份文件": str(文件of.get(s, ""))})
    piv["dollar_volume"] = piv["close"] * piv["volume"]
    报["破产清零_只"] = 清零
    newwide = pd.concat({f: piv[f] for f in FIELDS}, axis=1)
    allw = pd.concat([wide, newwide], axis=1)
    allw.columns = pd.MultiIndex.from_tuples(allw.columns, names=["field", "symbol"])
    allw = allw.sort_index(axis=1)
    allw.to_parquet(os.path.join(HERE, "面板_补退市_1129.parquet"))
    om = pd.read_parquet(OLD_META)
    om["来源"] = "原面板"; om["怎么退的"] = ""; om["退市库年份文件"] = ""
    nm = pd.DataFrame(meta_rows).set_index("symbol")
    meta = pd.concat([om, nm])
    # 截到 2014：退市日在 2015 以后的在这一段看来就是没退市
    zb = pd.to_datetime(meta["zero_bar"], errors="coerce")
    meta["zero_bar"] = zb.where(zb <= CUT, pd.NaT)
    meta.to_parquet(os.path.join(HERE, "面板元数据_补退市_1129.parquet"))
    报["新面板"] = {"原面板_只": len(old_syms), "并进来的退市库_只": len(nm), "合计_只": int(allw["close"].shape[1]),
                 "日历": f"{cal[0].date()} → {cal[-1].date()}"}
    print(json.dumps(报["新面板"], ensure_ascii=False), f"{time.time()-t0:.0f}s", flush=True)
    del wide, newwide, piv
    排名表(allw["dollar_volume"].astype("float32"))
    io.open(os.path.join(HERE, "建补退市池_报告_1129.json"), "w", encoding="utf-8").write(
        json.dumps(报, ensure_ascii=False, indent=1, default=str))
    print(f"写完 {time.time()-t0:.0f}s")


def 排名表(dv):
    """照抄 建排名表2004_1107.py：当年第一个交易日，回看之前 60 个交易日的日均成交额排名。"""
    import csv as _csv
    idx = dv.index; rows = []; 年 = {}
    for year in range(idx.min().year, idx.max().year + 1):
        ys = idx[idx.year == year]
        base = ys[0]; hist = idx[idx < base][-60:]
        if len(hist) < 60:
            continue
        blk = dv.loc[hist]; adv = blk.mean(axis=0, skipna=True); valid = blk.notna().sum(axis=0)
        adv = adv[(valid >= 30) & adv.notna() & (adv > 0)].sort_values(ascending=False)
        for i, (sym, v) in enumerate(adv.items(), 1):
            rows.append({"year": year, "base_date": base.strftime("%Y-%m-%d"), "rank": i,
                         "tier": "大" if i <= 500 else ("中" if i <= 2000 else "小"), "symbol": sym,
                         "avg_dollar_volume_60d": round(float(v), 1), "dollar_vol_price": "close",
                         "seg_id": "", "company_id": "", "seg_start": "", "seg_end": "", "end_type": "",
                         "renamed_to": "", "old_symbol": "", "old_size": ""})
        年[str(year)] = int(len(adv))
    p = os.path.join(HERE, "排名表_补退市_1129.csv")
    with io.open(p, "w", encoding="utf-8", newline="") as fh:
        w = _csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    报["排名表_每年排进的只数"] = 年


if __name__ == "__main__":
    main()
