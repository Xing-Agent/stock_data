# -*- coding: utf-8 -*-
"""盯-5 ~ 盯-9 出表：每组和「现在的做法」按同一笔单子配对比（每笔 R、每笔 %、胜率、盈亏比、利润因子），六年里几年同方向，外加每样自己要的计数。"""
import os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
A = pd.read_parquet(os.path.join(OUT, "逐笔_1212.parquet")); 账 = {x["组"]: x for x in json.load(open(os.path.join(OUT, "账户_1212.json"), encoding="utf-8"))}
基名 = {"1h": "现在的做法·1h", "15": "现在的做法·15m"}


def 统计(x):
    r = x.R.dropna(); p = x.pct.dropna()
    if len(r) == 0: return {}
    w = p[p > 0]; l = p[p <= 0]
    return dict(笔数=len(r), 每笔R=round(r.mean(), 3), 每笔pct=round(p.mean(), 2), 胜率pct=round((p > 0).mean() * 100, 1),
                盈亏比=round(w.mean() / -l.mean(), 2) if len(w) and len(l) and l.mean() < 0 else np.nan,
                利润因子=round(w.sum() / -l.sum(), 2) if l.sum() < 0 else np.nan)


def 配对(名, 基):
    a = A[(A.组 == 名) & A.成交].set_index("q"); b = A[(A.组 == 基) & A.成交].set_index("q")
    c = a.index.intersection(b.index)
    dp = a.loc[c, "pct"] - b.loc[c, "pct"]; dr = a.loc[c, "R"] - b.loc[c, "R"]
    yr = b.loc[c, "年"]
    by = dp.groupby(yr).sum()
    tot = dp.sum(); same = int((np.sign(by) == np.sign(tot)).sum()) if tot != 0 else 0
    return dict(两边都成交的笔数=len(c), 每笔多赚pct=round(dp.mean(), 3), 每笔多赚R=round(dr.mean(), 3), 结果不一样的笔数=int((dp.abs() > 1e-9).sum()),
                六年里几年同方向=f"{same}/{len(by)}", 分年每笔多赚pct={int(k): round(v / max((yr == k).sum(), 1), 2) for k, v in by.items()})


rows = []
for 名 in A.组.unique():
    粒 = "15" if 名.endswith("15m") else "1h"; 基 = 基名[粒]
    x = A[(A.组 == 名) & A.成交]
    d = dict(组=名, 成交笔数=len(x), 没成交=int((A.组 == 名).sum() - len(x)), **统计(x))
    if 名 != 基: d.update(配对(名, 基))
    a = 账[名]; d.update(账户年化pct=a["年化pct"], 账户最深亏损pct=a["最深亏损pct"], 账户做了几笔=a["做了几笔"], 账户利润因子=a["利润因子"],
                        账户分年pct=a["分年pct"])
    b = 账[基]
    if 名 != 基:
        d["账户六年里几年比现在好"] = f"{sum(1 for y in a['分年pct'] if a['分年pct'][y] > b['分年pct'][y])}/{len(a['分年pct'])}"
    rows.append(d)
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "总表_1212.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(T[["组", "成交笔数", "笔数", "每笔R", "每笔pct", "胜率pct", "盈亏比", "利润因子", "每笔多赚pct", "每笔多赚R", "结果不一样的笔数", "六年里几年同方向", "账户年化pct", "账户最深亏损pct", "账户做了几笔", "账户六年里几年比现在好"]].to_string())

# ---------- 每样自己要的数 ----------
特 = {}
B1 = A[(A.组 == "现在的做法·1h")].set_index("q")
# 盯-5：错过的单子后来（按现在的做法）怎么样；两边都成交的进场价差多少
g5 = A[A.组 == "盯-5 碰到后等1h收在进场价上才进"].set_index("q")
错过 = g5.index[~g5.成交 & B1.loc[g5.index, "成交"]]
both = g5.index[g5.成交 & B1.loc[g5.index, "成交"]]
特["盯-5"] = dict(错过笔数=len(错过), 错过的那些按现在做法=统计(B1.loc[错过]), 两边都成交=len(both),
                  进场价贵了多少pct中位=round(float(((g5.loc[both, "E"] / B1.loc[both, "E"] - 1) * 100).median()), 2),
                  进场价贵了多少R中位=round(float(((g5.loc[both, "E"] - B1.loc[both, "E"]) / B1.loc[both, "risk"]).median()), 2),
                  两边都成交的按现在做法=统计(B1.loc[both]), 两边都成交的按盯5=统计(g5.loc[both]))
# 盯-6：被扫一针又收回去
st = B1[B1.成交 & (B1.出因 == "止损")]
特["盯-6"] = dict(现在碰止损走的笔数=len(st), 其中当天收盘又回到止损上方的笔数=int(st.扫一针.sum()), 占比pct=round(float(st.扫一针.mean() * 100), 1))
for 名 in ("盯-6B 收盘在止损下才走·次日开盘卖", "盯-6C 破止损0.25ATR才走", "盯-6C 破止损0.5ATR才走", "盯-6C 破止损0.75ATR才走"):
    g = A[A.组 == 名].set_index("q")
    sw = st.index[st.扫一针 == 1]
    特["盯-6"][名] = dict(被扫一针的那些_现在每笔R=round(float(B1.loc[sw, "R"].mean()), 3), 被扫一针的那些_换了以后每笔R=round(float(g.loc[sw, "R"].mean()), 3),
                         没被扫的止损单_现在每笔R=round(float(B1.loc[st.index[st.扫一针 == 0], "R"].mean()), 3),
                         没被扫的止损单_换了以后每笔R=round(float(g.loc[st.index[st.扫一针 == 0], "R"].mean()), 3),
                         换了以后最惨一笔R=round(float(g.R.min()), 2), 现在最惨一笔R=round(float(B1.R.min()), 2))
# 盯-7：按成交时段分组，后 1/3/5 天
def 段(m, 粒):
    if m >= 960: return "突破当天收盘买（不分时段）"
    if 粒 == "15": return "开盘头30分钟" if m < 600 else ("最后30分钟" if m >= 930 else "盘中")
    return "头一根09:30-10:30" if m < 630 else ("最后半小时15:30-16:00" if m >= 930 else "盘中")
g7 = []
for 名, 粒, 只15 in (("现在的做法·1h", "1h", False), ("现在的做法·15m", "15", True)):
    x = A[(A.组 == 名) & A.成交].copy()
    if 只15: x = x[x.全是15分钟]
    x["时段"] = [段(m, 粒) for m in x.成交分钟]
    for k, g in x.groupby("时段"):
        g7.append(dict(数据=名, 时段=k, 笔数=len(g), **{f"后{n}天平均pct": round(g[f"后{n}天pct"].mean(), 2) for n in (1, 3, 5)},
                       **{f"后{n}天中位pct": round(g[f"后{n}天pct"].median(), 2) for n in (1, 3, 5)}, 整笔每笔R=round(g.R.mean(), 3),
                       六年里每年笔数={int(y): int(v) for y, v in g.年.value_counts().sort_index().items()}))
特["盯-7"] = g7
# 盯-8：低开到进场价下面的那些
gp = B1.index[B1.成交 & B1.跳空成交]
特["盯-8 进场"] = dict(开盘就在进场价下面成交的笔数=len(gp), 追_现在=统计(B1.loc[gp]))
for 名 in ("盯-8 低开到进场价下·不追等回来", "盯-8 低开到进场价下·放弃"):
    g = A[A.组 == 名].set_index("q")
    特["盯-8 进场"][名] = dict(这批里成交了=int(g.loc[gp, "成交"].sum()), 这批成交的=统计(g.loc[gp][g.loc[gp, "成交"]]))
for 名, 基 in (("盯-8 低开到止损下·等60分钟", "现在的做法·1h"), ("盯-8 低开到止损下·等15分钟·15m", "现在的做法·15m"),
              ("盯-8 低开到止损下·等30分钟·15m", "现在的做法·15m"), ("盯-8 低开到止损下·等60分钟·15m", "现在的做法·15m")):
    g = A[A.组 == 名].set_index("q"); b = A[A.组 == 基].set_index("q")
    c = g.index[g.成交 & b.成交]; diff = c[(g.loc[c, "pct"] - b.loc[c, "pct"]).abs() > 1e-9]
    特.setdefault("盯-8 止损", {})[名] = dict(结果不一样的笔数=len(diff), 这些按现在做法=统计(b.loc[diff]), 这些按等一等=统计(g.loc[diff]))
# 盯-9：碰到又回去没平
g9 = A[A.组 == "盯-9C 碰目标后等1h收完·收在目标上才平"].set_index("q")
特["盯-9"] = dict(碰到目标又收回去没平的笔数=int((g9.碰没平 > 0).sum()), 一共碰了没平几次=int(g9.碰没平.sum()))
json.dump(特, open(os.path.join(OUT, "每样的数_1212.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
print(json.dumps(特, ensure_ascii=False, indent=1, default=float)[:6000])
