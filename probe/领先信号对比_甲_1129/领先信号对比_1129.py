# -*- coding: utf-8 -*-
"""《594》三个领先信号 vs 黄灯、红灯（《527 拍板》第 3 条）· 引擎外，engine/ 没动；美股 2022-01-01 以后：读进来立刻切掉，不进计算。
黄灯 = probe/大周期三步走_1125/十三周对照_1125.py 的 十三周(D, 13)（卡 big_cycle_lights.md 的定义，《587》复核过）；
红灯 = 改写版_1125.py 的 日线版(D, 解除要箱底=False)（解除照卡：连续 10 天在 200 日线上且 200 日线比 20 天前高，不要求收回箱底；箱 65 天、破 1.5%、急跌 10 天一成、200 日线，卡上同一套）；都在标普 500 指数日线上算。
打分照 改写版_1125.py 的 评()：真大顶 = 标普回落两成以上；「认出」= 亮灯落在「顶 → 熊底」之间；
虚惊 = 不在任何「顶 → 熊底」里的亮灯，之后一年最多再跌不到一成。另加：
  · 同一轮大跌里每一次亮都数（不只数第一次）；
  · 宽口径：窗口从「顶之前 6 个月」算起（领先信号本来就该在顶前亮，窄口径会把顶前亮的算成「别的报警」）。

三个领先信号「亮」的写法：《527》Gemini 回复原文还没进仓库，拍板只写了信号名字、没给数，下面全是我定的，每个跑相邻三档：
  S1 宽度背离：标普离它一年内最高收盘不到 10%（还在顶部附近），且「站上 50 日线比例」10 天平均 < T，T = 40 / 50 / 60（%）。
  S2a 信用（HYG÷IEF）：比值比它一年内最高值低了 ≥ X，X = 3 / 5 / 7（%）。
  S2b 信用（BAA10Y）：利差比它一年内最低值高出 ≥ Y，Y = 0.5 / 0.75 / 1.0 个百分点。FRED 隔天才发布，用前一天的数（挪一天）。
  S3 VIX÷VIX3M：5 天平均 ≥ T，T = 0.95 / 1.00 / 1.05（≥1 = 近月恐慌比远月高，期限结构倒挂）。
  亮 = 条件从不满足变成满足；解除 = 连续 20 个交易日不满足（★我定的，没另试）。解除前不重复数。
  「几个一起亮」：各信号在「亮着（未解除）」的状态里，同一天亮着的个数 ≥ k 才算亮。
所有信号用当天收盘就能知道的数（不偷看）。"""
import os, json, gzip, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
封 = pd.Timestamp("2021-12-31")
sp = importlib.util.spec_from_file_location("十三", os.path.join(ROOT, "probe/大周期三步走_1125/十三周对照_1125.py")); T13 = importlib.util.module_from_spec(sp); sp.loader.exec_module(T13); G = T13.G
LS = os.path.join(ROOT, "market_macro_1105/领先信号_1128")


def 切(s): return s.loc[:封]


def 读数():
    D = G.L.读("标普500指数").loc[:封]
    br = 切(pd.read_csv(os.path.join(LS, "标普500_站上50日线比例/标普500_站上50日线比例.csv"), parse_dates=["date"]).set_index("date"))
    hy = 切(pd.read_csv(os.path.join(LS, "信用利差/HYG除以IEF_复权.csv"), parse_dates=["date"]).set_index("date").hyg_div_ief)
    baa = pd.read_csv(os.path.join(LS, "信用利差/BAA10Y_FRED.csv"), parse_dates=["date"]).set_index("date").value_pct
    baa = 切(pd.to_numeric(baa, errors="coerce").dropna())
    v3 = 切(pd.read_csv(os.path.join(LS, "VIX3M/VIX3M_日线.csv"), parse_dates=["date"]).set_index("date").close)
    j = json.load(gzip.open(os.path.join(ROOT, "market_macro_1105/VIX/daily.json.gz")))
    vix = pd.DataFrame([r for r in j["data"] if r["date"] <= "2021-12-31"]); vix = vix.set_index(pd.to_datetime(vix.date)).close.astype(float)
    return D, br, hy, baa, v3, vix


def 事件(cond, 名, 解除天=20):
    """cond：布尔序列（交易日）。返回 [{确认, 路, 解除}] 和「亮着」的状态序列。"""
    c = cond.fillna(False).to_numpy(bool); idx = cond.index; ev = []; st = np.zeros(len(c), bool); on = False; off = 0; cur = None
    for i in range(len(c)):
        if not on and c[i]: on = True; off = 0; cur = {"确认": idx[i], "路": 名, "解除": None}; ev.append(cur)
        elif on:
            off = 0 if c[i] else off + 1
            if off >= 解除天: on = False; cur["解除"] = idx[i]
        st[i] = on
    return ev, pd.Series(st, index=idx)


def 灯状态(ev, idx):
    s = pd.Series(False, index=idx)
    for e in ev: s.loc[e["确认"]:(e["解除"] - pd.Timedelta(days=1)) if e["解除"] is not None else idx[-1]] = True
    return s


def 评(D, ev, 起, 前=0):
    """前 = 认顶窗口往前放几个月。返回 概要 + 逐顶 + 别的报警（每轮里的每一次都数）。"""
    c = D.close; idx = D.index; tops = [(a, b) for a, b in G.L.真顶(c) if idx[a] < 封 and idx[a] >= 起]
    全 = [e for e in ev if e["确认"] <= 封]                          # 段开始前亮起、到顶时还亮着的，也要算「到顶时已亮着」
    ev = [e for e in 全 if 起 <= e["确认"]]; 用 = set(); rows = []
    for a, b in tops:
        ta = idx[a]; w0 = ta - pd.DateOffset(months=前); tb = G.熊底(c, a)
        亮着 = [e for e in 全 if e["确认"] < w0 and (e["解除"] is None or e["解除"] >= ta)]          # 顶之前就亮了、到顶那天还亮着
        x = 亮着[-1:] + [e for e in ev if w0 <= e["确认"] <= tb]
        row = {"顶": str(ta.date()), "熊底": str(tb.date()), "整轮跌幅%": round((c.loc[tb] / c.iloc[a] - 1) * 100, 1), "这一轮里亮了几次": len(x), "到顶时已亮着": bool(亮着)}
        if x:
            e = x[0]; 用 |= {id(y) for y in x}; px = float(c.loc[:e["确认"]].iloc[-1])
            row.update({"第一次亮": str(e["确认"].date()), "离顶天": int((e["确认"] - ta).days), "亮时离顶%": round((px / c.iloc[a] - 1) * 100, 1), "亮后还要跌%": round((c.loc[tb] / px - 1) * 100, 1)})
        else: row["第一次亮"] = "没亮"
        # 顶前 6 个月内亮过的（不算「认出」）：亮的那天到顶，标普又涨了多少
        pre = [e for e in ev if ta - pd.DateOffset(months=6) <= e["确认"] < ta and e not in 亮着]
        row["顶前6个月内亮过"] = [f"{str(e['确认'].date())}（之后到顶又涨{(c.iloc[a] / float(c.loc[:e['确认']].iloc[-1]) - 1) * 100:.1f}%）" for e in pre]
        rows.append(row)
    别 = []
    for e in ev:
        if id(e) in 用: continue
        t = e["确认"]; px = float(c.loc[:t].iloc[-1]); fut = c.loc[t:t + pd.Timedelta(days=365)]
        别.append({"亮": str(t.date()), "一年内最多再跌%": round((fut.min() / px - 1) * 100, 1)})
    T = pd.DataFrame(rows); F = pd.DataFrame(别); y = T[T["第一次亮"] != "没亮"] if len(T) else T
    S = {"真大顶": int(len(T)), "认出": int(len(y)), "一共亮了几次": int(len(ev)), "落在大跌里的次数": int(T["这一轮里亮了几次"].sum()) if len(T) else 0,
         "别的亮灯": int(len(F)), "其中虚惊": int((F["一年内最多再跌%"] > -10).sum()) if len(F) else 0,
         "亮时离顶%中位": float(y["亮时离顶%"].median()) if len(y) else None}
    return S, T, F


if __name__ == "__main__":
    D, br, hy, baa, v3, vix = 读数(); idx = D.index; c = D.close
    黄 = T13.十三周(D, 13); 黄 = [e for e in 黄 if e["确认"] <= 封]
    # 黄灯确认是周五（周线），挪到那周最后一个交易日
    for e in 黄: e["确认"] = idx[idx <= e["确认"]][-1]
    红 = [e for e in G.日线版(D, 解除要箱底=False) if e["确认"] <= 封]
    hi252 = c.rolling(252, min_periods=120).max(); 近顶 = c >= 0.90 * hi252
    b10 = br.pct_above_50dma.reindex(idx).ffill(limit=3).rolling(10, min_periods=8).mean()
    hyr = hy.reindex(idx).ffill(limit=3); hydd = hyr / hyr.rolling(252, min_periods=120).max() - 1
    baar = baa.reindex(idx).ffill(limit=5).shift(1); baaup = baar - baar.rolling(252, min_periods=120).min()
    vr = (vix / v3).dropna().reindex(idx).ffill(limit=3).rolling(5, min_periods=4).mean()
    信号 = {}
    for T in (40, 50, 60): 信号[f"宽度<{T}%"] = (近顶 & (b10 < T)) & b10.notna()
    for X in (3, 5, 7): 信号[f"HYG÷IEF回落{X}%"] = (hydd <= -X / 100) & hydd.notna()
    for Y in (0.5, 0.75, 1.0): 信号[f"BAA10Y升{Y}"] = (baaup >= Y) & baaup.notna()
    for T in (0.95, 1.00, 1.05): 信号[f"VIX÷VIX3M≥{T:.2f}"] = (vr >= T) & vr.notna()
    EV = {k: 事件(v, k) for k, v in 信号.items()}
    黄状 = 灯状态(黄, idx); 红状 = 灯状态(红, idx)
    # 一起亮：中间档（宽度<50、HYG÷IEF回落5%、VIX÷VIX3M≥1.00）为主；另报三档全用最松 / 最紧
    组 = {}
    for 档, (a, b_, v_) in {"中档": ("宽度<50%", "HYG÷IEF回落5%", "VIX÷VIX3M≥1.00"), "松档": ("宽度<60%", "HYG÷IEF回落3%", "VIX÷VIX3M≥0.95"), "紧档": ("宽度<40%", "HYG÷IEF回落7%", "VIX÷VIX3M≥1.05")}.items():
        s = [EV[a][1], EV[b_][1], EV[v_][1]]; n = sum(x.astype(int) for x in s)
        组[f"三个里两个同时亮·{档}"] = n >= 2; 组[f"三个都亮·{档}"] = n >= 3
        组[f"黄灯+三个里任一个·{档}"] = 黄状 & (n >= 1); 组[f"黄灯+三个里两个·{档}"] = 黄状 & (n >= 2)
    for Y in (0.5, 0.75, 1.0):
        组[f"宽度<50%+BAA10Y升{Y}同时亮"] = EV["宽度<50%"][1] & EV[f"BAA10Y升{Y}"][1]; 组[f"黄灯+BAA10Y升{Y}"] = 黄状 & EV[f"BAA10Y升{Y}"][1]
    for k, v in 组.items(): EV[k] = 事件(v, k, 解除天=20)      # 组合也用同一条：连续 20 天不满足才算解除
    # 各自能算的时段（含一年的预热）
    起 = {"宽度": pd.Timestamp("1997-01-01"), "宽度准": pd.Timestamp("2004-11-18"), "HYG": pd.Timestamp("2008-04-11"), "BAA": pd.Timestamp("1987-01-02"), "VIX": pd.Timestamp("2007-07-17")}
    def 段(k):
        if "HYG" in k or "三个" in k: return [("2008-04起（盖 2020；2007 顶在预热里）", 起["HYG"])] if False else [("2007-07起", 起["VIX"])]
        if "VIX" in k: return [("2007-07起", 起["VIX"])]
        if "BAA" in k and "宽度" in k: return [("1997起（2000 顶近似）", 起["宽度"])]
        if "BAA" in k: return [("1987起", 起["BAA"]), ("1997起", 起["宽度"]), ("2007-07起", 起["VIX"])]
        if "宽度" in k: return [("1997起（2000 顶近似）", 起["宽度"]), ("2007-07起", 起["VIX"])]
        return []
    out = {"说明": __doc__, "黄灯": {}, "红灯": {}, "信号": {}}
    段们 = {"1987起": 起["BAA"], "1997起（2000 顶近似）": 起["宽度"], "1997起": 起["宽度"], "2007-07起": 起["VIX"]}
    for g, s0 in 段们.items():
        for nm, ev in (("黄灯", 黄), ("红灯", 红)):
            out[nm][g] = {f"窄口径": 评(D, ev, s0)[0], "宽口径(顶前6个月起)": 评(D, ev, s0, 6)[0], "逐顶": 评(D, ev, s0, 6)[1].to_dict("records"), "逐顶窄": 评(D, ev, s0)[1].to_dict("records"), "别的": 评(D, ev, s0)[2].to_dict("records")}
    for k, (ev, _) in EV.items():
        out["信号"][k] = {}
        for g, s0 in 段(k):
            S0, T0, F0 = 评(D, ev, s0); S6, T6, F6 = 评(D, ev, s0, 6)
            out["信号"][k][g] = {"窄口径": S0, "宽口径(顶前6个月起)": S6, "逐顶": T6.to_dict("records"), "逐顶窄": T0.to_dict("records"), "别的": F6.to_dict("records")}
    # HYG 从 2007-04 才有，一年内最高要攒数据：2007-10 那个顶时只有半年数据，单独标
    out["数据起点"] = {"标普指数": str(idx[0].date()), "宽度": str(br.index[0].date()), "宽度准": "2003-11-18", "HYG÷IEF": str(hy.index[0].date()), "BAA10Y": str(baa.index[0].date()), "VIX3M": str(v3.index[0].date()), "VIX": str(vix.index[0].date()), "止": "2021-12-31"}
    json.dump(out, open(os.path.join(OUT, "汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    # 核对：全历史黄灯、红灯应和卡上一样（黄 59 次、13/13、虚惊 29；红 13/13、虚惊 13）
    for nm, ev in (("黄灯", 黄), ("红灯", 红)):
        S, T, F = 评(D, ev, pd.Timestamp("1928-01-01")); print("核对", nm, S)
    print("DONE")
