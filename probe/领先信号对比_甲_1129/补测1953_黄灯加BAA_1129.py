# -*- coding: utf-8 -*-
"""《861》第三条：「黄灯 + BAA」往前补测。数据《864》：Baa 减 10 年国债，月度 1953-04 起、周度 1962 起（FRED 整月 / 整周平均）。
不偷看：月度值到下个月第一个交易日才算知道；周度值（周五结束那周）到下一周第一个交易日才算知道。之后按交易日往后沿用。
BAA 亮 = 利差比一年内（252 个交易日）最低高出 Y；Y 扫 0.4~1.4。连续 20 个交易日不满足才解除。黄灯 N 周扫 10~16。
时段：月度 1954-04 起（留一年算「一年内最低」）、周度 1963-01 起，都到 2021-12-31。另在 1987–2021 上把月度、周度、日度三种并排，看换频率差多少。
每格报：认出几个顶 / 一共亮几次 / 对应几个不同的顶 / 虚惊（一年内再跌不到 6%、跌 6%~10%）/ 认出时离顶中间值。"""
import os, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); ROOT = os.path.dirname(os.path.dirname(HERE))
sp = importlib.util.spec_from_file_location("一", os.path.join(HERE, "领先信号对比_1129.py")); A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)
sp = importlib.util.spec_from_file_location("热", os.path.join(HERE, "热力图_黄灯加BAA_1129.py")); H = importlib.util.module_from_spec(sp); sp.loader.exec_module(H)
LH = os.path.join(ROOT, "market_macro_1105/领先信号_1128/长历史利率_1129")


def 能用(s, 频, idx):
    """把月度 / 周度值挪到「数出来之后」的第一个交易日，再按交易日往后沿用。"""
    s = s.loc[:A.封]
    if 频 == "月": avail = s.index + pd.offsets.MonthBegin(1)               # 1953-04-01 那个月的均值 → 1953-05-01 起能用
    else: avail = s.index + pd.Timedelta(days=3)                            # 周五那周的均值 → 下周一起能用
    pos = idx.searchsorted(avail); keep = pos < len(idx)
    x = pd.Series(s.to_numpy()[keep], index=idx[pos[keep]]); x = x[~x.index.duplicated(keep="last")]
    return x.reindex(idx).ffill()


def 读(f):
    x = pd.read_csv(os.path.join(LH, f), parse_dates=["date"]).set_index("date").value_pct; return pd.to_numeric(x, errors="coerce").dropna()


if __name__ == "__main__":
    D = A.G.L.读("标普500指数").loc[:A.封]; idx = D.index
    _, _, _, baa_d, _, _ = A.读数()
    序列 = {"月度": 能用(读("Baa减10年国债_月.csv"), "月", idx), "周度": 能用(读("Baa减10年国债_周.csv"), "周", idx),
            "日度": baa_d.reindex(idx).ffill(limit=5).shift(1)}
    起 = {"月度": pd.Timestamp("1954-05-03"), "周度": pd.Timestamp("1963-01-07"), "日度": pd.Timestamp("1987-01-02")}
    黄 = {}
    for N in range(10, 17):
        Y = [e for e in A.T13.十三周(D, N) if e["确认"] <= A.封]
        for e in Y: e["确认"] = idx[idx <= e["确认"]][-1]
        黄[N] = (Y, A.灯状态(Y, idx))
    res = {"说明": __doc__}
    for 频, s in 序列.items():
        up = s - s.rolling(252, min_periods=200).min()
        for 段名, s0 in ((f"{频}·全段", 起[频]), (f"{频}·1987起", pd.Timestamp("1987-01-02"))):
            if 频 == "日度" and 段名.endswith("全段"): continue
            r = {"黄灯单独": {N: H.拆(D, 黄[N][0], s0) for N in 黄}, "BAA单独": {}, "格子": {}}
            for y10 in range(4, 15):
                yv = y10 / 10; bev, b状 = A.事件((up >= yv) & up.notna(), "BAA"); r["BAA单独"][f"{yv:.1f}"] = H.拆(D, bev, s0)
                for N in 黄:
                    ev, _ = A.事件(黄[N][1] & b状, "组合"); r["格子"][f"{N}周|{yv:.1f}"] = H.拆(D, ev, s0)
            res[段名] = r; print(段名, "顶数", r["黄灯单独"][13]["真大顶"], flush=True)
    json.dump(res, open(os.path.join(OUT, "补测1953_黄灯加BAA.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    for 段名 in [k for k in res if k != "说明"]:
        r = res[段名]; print(f"\n=== {段名}（{r['黄灯单独'][13]['真大顶']} 个顶）黄灯13周单独：认出{r['黄灯单独'][13]['认出']} 虚惊{r['黄灯单独'][13]['虚惊·跌不到6%']}+{r['黄灯单独'][13]['虚惊·跌6%到10%']} 亮{r['黄灯单独'][13]['一共亮了几次']}")
        print("Y | BAA单独 认出/虚惊 | 黄灯13周+BAA 认出/虚惊/离顶中位 | 黄灯10~16周+BAA 认出范围/虚惊范围")
        for y10 in range(4, 15):
            k = f"{y10/10:.1f}"; b = r["BAA单独"][k]; g = r["格子"][f"13周|{k}"]; gs = [r["格子"][f"{N}周|{k}"] for N in range(10, 17)]
            print(f"{k} | {b['认出']}/{b['虚惊·跌不到6%']}+{b['虚惊·跌6%到10%']} | {g['认出']}/{g['虚惊·跌不到6%']}+{g['虚惊·跌6%到10%']}/{g['亮时离顶%中位']} | "
                  f"{min(x['认出'] for x in gs)}~{max(x['认出'] for x in gs)} / {min(x['虚惊·跌不到6%']+x['虚惊·跌6%到10%'] for x in gs)}~{max(x['虚惊·跌不到6%']+x['虚惊·跌6%到10%'] for x in gs)}")
    print("DONE")
