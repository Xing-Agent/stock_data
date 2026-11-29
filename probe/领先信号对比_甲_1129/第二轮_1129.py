# -*- coding: utf-8 -*-
"""《861》《606》领先信号第二轮 · 引擎外 · 美股只读到 2021-12-31。和《552》的写法并排。
新写法（照《606》，括号里是另试档；★ = 拍板没写死、我定的）：
  宽度 A：标普离 65 天最高收盘 2% 以内（1%、3%），且站上 50 日线比例的 5 天平均 < 40%（35%、45%）。
          解除：比例回到 60% 以上；或者亮着期间先跌破 20%、再回升过 30%。（★解除用当天比例，不用平均）
  宽度 B（背离）：标普收盘创 65 天新高，且比例的 10 天平均比「前一波峰值」低 10 个百分点以上（15）。
          ★前一波峰值 = 10 天平均在 65 天前到 10 天前之间的最高值。
          解除：10 天平均回到 60% 以上；或者 10 天内从 30% 以下冲到 65% 以上。
  HYG÷IEF 均线：比值跌破自己的 50 日线，且 50 日线比 10 天前低。★解除：连续 20 天不满足（拍板没写，沿用 552）。
          离一年高点回撤 3% = 预警、5% = 确认（552 已有，这里分两级报）。
  BAA10Y 均线：利差站上自己的 50 日线，且比一年最低走阔 0.5 个百分点（0.4、0.75）。★解除同上。BAA 用前一天的数。
  BAA10Y Z 值：(利差 − 过去 252 天均值) ÷ 过去 252 天标准差 > 1.5（另报 1.25、1.75）。★解除同上。
  黄灯 + BAA 分两级：升 0.5 = 警惕（只停开新多单）；升 1.0 = 确认（才减仓）。
  VIX÷VIX3M 确认：比值（当天，不平均）≥ 1.00 连续 3 天（2、5 天；0.98、1.02），且标普收在 50 日线下。解除：< 0.92 连续 3 天。
          用法比较：「黄灯一亮就减仓」vs「黄灯亮着、VIX 也亮了才减仓」。
报法：认出几个顶、提前多久（离顶天数 / 离顶跌了多少）、一共亮几次、对应几个不同的顶、虚惊拆两类（一年内再跌 6%~10% / 不到 6%）。"""
import os, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("一", os.path.join(HERE, "领先信号对比_1129.py")); A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)
sp = importlib.util.spec_from_file_location("热", os.path.join(HERE, "热力图_黄灯加BAA_1129.py")); H = importlib.util.module_from_spec(sp); sp.loader.exec_module(H)


def 事件2(on, off, 名):
    """on：亮的条件；off(i, 亮起那天 i0)：解除条件（函数）。返回 (事件列表, 亮着状态)。"""
    c = on.fillna(False).to_numpy(bool); idx = on.index; ev = []; st = np.zeros(len(c), bool); 亮 = False; cur = None; i0 = 0
    for i in range(len(c)):
        if not 亮 and c[i]: 亮 = True; i0 = i; cur = {"确认": idx[i], "路": 名, "解除": None}; ev.append(cur)
        elif 亮 and off(i, i0): 亮 = False; cur["解除"] = idx[i]
        st[i] = 亮
    return ev, pd.Series(st, index=idx)


def 满20(cond):
    c = cond.fillna(False).to_numpy(bool)
    def off(i, i0, _k=[0]):
        return False
    return c


if __name__ == "__main__":
    D, br, hy, baa, v3, vix = A.读数(); idx = D.index; c = D.close
    黄 = [e for e in A.T13.十三周(D, 13) if e["确认"] <= A.封]
    for e in 黄: e["确认"] = idx[idx <= e["确认"]][-1]
    黄状 = A.灯状态(黄, idx)
    b = br.pct_above_50dma.reindex(idx).ffill(limit=3); b5 = b.rolling(5, min_periods=4).mean(); b10 = b.rolling(10, min_periods=8).mean()
    hi65 = c.rolling(65).max(); 新高65 = c >= hi65
    前峰 = b10.shift(10).rolling(55, min_periods=40).max()
    hyr = hy.reindex(idx).ffill(limit=3); hm = hyr.rolling(50).mean()
    baar = baa.reindex(idx).ffill(limit=5).shift(1); baaup = baar - baar.rolling(252, min_periods=120).min(); bm = baar.rolling(50).mean()
    z = (baar - baar.rolling(252, min_periods=200).mean()) / baar.rolling(252, min_periods=200).std()
    vr = (vix / v3).dropna().reindex(idx).ffill(limit=3); 下50 = c < c.rolling(50).mean()
    bv = b.to_numpy(); b10v = b10.to_numpy(); vrv = vr.to_numpy()
    EV = {}
    # 宽度 A
    for d in (1, 2, 3):
        for T in (35, 40, 45):
            on = (c >= (1 - d / 100) * hi65) & (b5 < T)
            def offA(i, i0):
                if bv[i] >= 60: return True
                seg = bv[i0:i + 1]; low = np.where(seg < 20)[0]
                return bool(len(low) and (seg[low[0]:] > 30).any() and bv[i] > 30)
            EV[f"宽度A·离高点{d}%·<{T}%"] = 事件2(on, offA, "A")
    # 宽度 B
    for g in (10, 15):
        on = 新高65 & (b10 < 前峰 - g)
        def offB(i, i0):
            if b10v[i] >= 60: return True
            w = b10v[max(0, i - 9):i + 1]; return bool(np.nanmin(w) < 30 and b10v[i] > 65)
        EV[f"宽度B·背离{g}点"] = 事件2(on, offB, "B")
    # 552 的写法（从第一轮直接拿）
    hi252 = c.rolling(252, min_periods=120).max(); 近顶 = c >= 0.90 * hi252
    for T in (40, 50, 60): EV[f"552宽度<{T}%"] = A.事件((近顶 & (b10 < T)) & b10.notna(), "552")
    # 信用
    EV["HYG÷IEF·跌破50日线且50日线向下"] = A.事件((hyr < hm) & (hm < hm.shift(10)) & hm.notna(), "HYG均线")
    hydd = hyr / hyr.rolling(252, min_periods=120).max() - 1
    EV["HYG÷IEF·回撤3%（预警）"] = A.事件((hydd <= -0.03) & hydd.notna(), "HYG"); EV["HYG÷IEF·回撤5%（确认）"] = A.事件((hydd <= -0.05) & hydd.notna(), "HYG")
    for Y in (0.4, 0.5, 0.75): EV[f"BAA10Y·站上50日线+升{Y}"] = A.事件((baar > bm) & (baaup >= Y) & bm.notna(), "BAA均线")
    for Zt in (1.25, 1.5, 1.75): EV[f"BAA10Y·Z值>{Zt}"] = A.事件((z > Zt) & z.notna(), "BAAZ")
    for Y in (0.5, 0.75, 1.0): EV[f"552·BAA10Y升{Y}"] = A.事件((baaup >= Y) & baaup.notna(), "552")
    _, b05 = A.事件((baaup >= 0.5) & baaup.notna(), "x"); _, b10_ = A.事件((baaup >= 1.0) & baaup.notna(), "x")
    EV["黄灯+BAA升0.5（警惕）"] = A.事件(黄状 & b05, "组"); EV["黄灯+BAA升1.0（确认）"] = A.事件(黄状 & b10_, "组")
    # VIX 确认
    for nd in (2, 3, 5):
        for T in (0.98, 1.00, 1.02):
            on = (vr >= T).astype(int).rolling(nd).sum().eq(nd) & 下50
            def offV(i, i0): return bool(i >= 2 and np.all(vrv[i - 2:i + 1] < 0.92))
            EV[f"VIX÷VIX3M·≥{T:.2f}连{nd}天+破50日线"] = 事件2(on, offV, "VIX")
    # 评分
    起 = {"1987起": pd.Timestamp("1987-01-02"), "1997起（2000 顶近似）": pd.Timestamp("1997-01-02"), "2007-07起": pd.Timestamp("2007-07-17")}
    def 段(k):
        if "宽度" in k: return ["1997起（2000 顶近似）", "2007-07起"]
        if "HYG" in k or "VIX" in k: return ["2007-07起"]
        if "BAA" in k: return ["1987起", "1997起（2000 顶近似）", "2007-07起"]
        return []
    res = {"说明": __doc__, "黄灯": {g: H.拆(D, 黄, s0) for g, s0 in 起.items()}, "信号": {}}
    for k, (ev, _) in EV.items(): res["信号"][k] = {g: H.拆(D, ev, 起[g]) for g in 段(k)}
    # VIX 用法比较：黄灯一亮就减仓 vs 黄灯亮着且 VIX 确认也亮着才减仓
    cmp = {}
    for k in [x for x in EV if x.startswith("VIX")]:
        vst = EV[k][1]; ev_b, _ = A.事件(黄状 & vst, "黄+VIX", 解除天=20)
        SA = H.拆(D, 黄, 起["2007-07起"]); SB = H.拆(D, ev_b, 起["2007-07起"])
        多亏 = {}
        for t, ra in SA["逐顶"].items():
            rb = SB["逐顶"].get(t)
            多亏[t] = None if (rb is None or rb[0] == "没亮" or ra[0] == "没亮") else {"黄灯减仓那天离顶%": ra[1], "等VIX减仓那天离顶%": rb[1], "多跌了%": round(rb[1] - ra[1], 1),
                                                                               "晚了几天": (pd.Timestamp(rb[0]) - pd.Timestamp(ra[0])).days}
        cmp[k] = {"黄灯一亮就减": {x: SA[x] for x in ("认出", "一共亮了几次", "虚惊·跌不到6%", "虚惊·跌6%到10%")}, "等VIX也亮才减": {x: SB[x] for x in ("认出", "一共亮了几次", "虚惊·跌不到6%", "虚惊·跌6%到10%")}, "大顶上多跌了多少": 多亏}
    res["VIX用法比较（2007-07起）"] = cmp
    json.dump(res, open(os.path.join(OUT, "第二轮_汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print("DONE")
