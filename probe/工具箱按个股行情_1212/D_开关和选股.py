"""D 包：大环境五样（开关）和选股两样（过滤），放到 C 包那两批「不挑行情」的单子上：
每笔按信号那天开关 / 过滤说「能做」还是「不做」分两堆，差 = 能做那堆每笔 − 不做那堆每笔（百分点，底子出场）。再按这只票自己的行情分组。
  标普在 200 日线上：标普收盘 > 200 日线 → 能做。
  派发日：过去 25 天里标普跌 ≥0.2% 且量比前一天大的天数 ≥6 → 不做。
  波动率指数：VIX 收盘 > 30 → 不做。
  宽度：池子里站上 50 日线的票占比 < 55% → 不做（《992》的口径，用 数_*.npz 的「宽度500」）。
  跟进日：标普离一年高点跌 ≥10% → 停；之后从最低点算第 4~15 天出现涨 ≥1.25% 且量比前一天大 → 重开（欧奈尔，常见取法）。
  创一年新高（选股）：收盘离 252 天最高 ≤5%。
  走势模板（选股）：收盘 > 50 > 150 > 200 日线，200 日线比 20 天前高，比一年低点高 ≥30%，离一年高点 ≤25%。
只用信号那天收盘及以前的数。"""
import os, sys, gzip, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F
U = pd.read_parquet(os.path.join(HERE, "C_地盘单子.parquet"))
vx = pd.DataFrame(json.load(gzip.open(f"{F.ROOT}/market_macro_1105/VIX/daily.json.gz"))["data"]); vx = pd.Series(vx.close.values, pd.to_datetime(vx.date))
for 段 in ("一", "二"):
    z = np.load(f"{F.ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); idx = pd.to_datetime(z["idx"]); m = U.段 == 段
    O, C = z["O"], z["C"]; t = U.loc[m, "t"].values; j = U.loc[m, "j"].values
    E = O[t + 1, j]; U.loc[m, "风险比"] = (E - U.loc[m, "S"].values) / E
    s = pd.Series(z["spyC"], idx); v = pd.Series(z["spyV"], idx)
    上200 = (s > s.rolling(200).mean()).to_numpy()
    dd = ((s.pct_change() <= -0.002) & (v > v.shift(1))).astype(int).rolling(25).sum().to_numpy()
    vix = vx.reindex(idx).ffill().to_numpy()
    宽 = z["宽度500"].astype(float)
    # 跟进日开关
    hi = s.rolling(252, min_periods=60).max().to_numpy(); sv = s.to_numpy(); vv = v.to_numpy(); 开 = np.ones(len(sv), bool); on = True; low_i = None
    for i in range(1, len(sv)):
        if on and sv[i] <= 0.9 * hi[i]: on = False; low_i = i
        if not on:
            if sv[i] < sv[low_i]: low_i = i
            dday = i - low_i
            if 4 <= dday <= 15 and sv[i] / sv[i - 1] - 1 >= 0.0125 and vv[i] > vv[i - 1]: on = True
        开[i] = on
    Cs = pd.DataFrame(C); m50, m150, m200 = (Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (50, 150, 200))
    h252 = pd.DataFrame(z["H"]).rolling(252, min_periods=200).max().to_numpy(); l252 = pd.DataFrame(z["L"]).rolling(252, min_periods=200).min().to_numpy(); del Cs
    c = C[t, j]
    U.loc[m, "标普200上"] = 上200[t]; U.loc[m, "派发日少"] = dd[t] < 6; U.loc[m, "VIX不高"] = ~(vix[t] > 30); U.loc[m, "宽度够"] = ~(宽[t] < 0.55); U.loc[m, "跟进日开"] = 开[t]
    U.loc[m, "近一年新高"] = c >= 0.95 * h252[t, j]
    U.loc[m, "走势模板"] = (c > m50[t, j]) & (m50[t, j] > m150[t, j]) & (m150[t, j] > m200[t, j]) & (m200[t, j] > m200[np.maximum(t - 20, 0), j]) & (c >= 1.3 * l252[t, j]) & (c >= 0.75 * h252[t, j])
U["R"] = U["底子"] * U["风险比"] * 100
rows = []
for 批, g in U.groupby("批"):
    for k in ("标普200上", "派发日少", "VIX不高", "宽度够", "跟进日开", "近一年新高", "走势模板"):
        for 定义 in ("周线30", "日线150", "摆动"):
            gg = g.assign(_k=g[k].astype(bool))
            rr = F.报(k, 批, {s: (gg[(gg.段 == s) & gg._k], gg[(gg.段 == s) & ~gg._k]) for s in ("一", "二")}, 定义, 带分位=(定义 == "周线30"))
            for r in rr: r["能做每笔pct"] = r.pop("每笔R", None); r["不做每笔pct"] = r.pop("底子每笔R", None); r["不做笔数"] = r.pop("底子笔数", None); r["差pct"] = r.get("差R")
            rows += rr
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "D_开关和选股.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动")]).rename(columns={"一段差R": "一段差pct", "二段差R": "二段差pct"}); J.to_csv(os.path.join(HERE, "D_开关和选股_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.定义 == "周线30"].to_string())
print(T[(T.定义 == "周线30")][["工具", "档", "段", "行情", "笔数", "不做笔数"]].head(8).to_string())
