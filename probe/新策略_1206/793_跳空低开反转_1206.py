# -*- coding: utf-8 -*-
"""《790》第 3 样 → 报告《793》：非财报日跳空低开后的反转（Jegadeesh 1990；康纳斯 2008；规则照《824》第一件第 5 类）。engine/ 不动。

下单那一刻知道什么：
  · 信号日 t 收盘以后才知道的：t 日开高低收、t 日是不是标普成分、t 日收盘和 200 日线、t 日是不是财报反应日。
  · 跳空用 t−1 收盘和 t−1 为止的 ATR20 比；止损用 t 日最低价和 t 日为止的 ATR20。都是 t 收盘已知。
  · 进场 = t+1 开盘。「当日收盘前买」要用到当天收盘才知道收阳，算偷看，不做这一版。
  · 出场：盘中碰止损按止损价走（开盘就低于止损按开盘价）；收盘站上 5 日线 → 次日开盘走；拿满 N 天 → 第 N 天收盘走（进场那天算第 1 天）。
  · 同一只票手上有单时不接新信号。
规则：标普 500 成分（《338》成分表对到面板）；t 日收盘 > 200 日线；非财报日；开盘 < 前收 − k × ATR20；当天收阳（收 > 开）；
      收盘位置 (收−低)÷(高−低) ≥ 0.60。止损 = t 日最低 − 0.5 × ATR20。
相邻档：k = 1.0 / 1.5 / 2.0；最长 3 / 5 / 8 天。滑点单边 5 / 15 个基点。
财报日：probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz（is_main_release 的 effective_trade_date）。这张表 2014-01 才开始：
      2005–2013 没法剔财报日，那段照跑不剔，单独标出来；2015–2021 另报一版「不剔财报日」看这条过滤管多少。
疑似坏点：t−1 到出场之间有一天收盘对前收 ≥ 1.8 倍或 ≤ 1/1.8，或者跳空本身 ≤ 1/1.8 → 这笔不算，计数报出来。
账户口径（只为给「每年赚、最深亏」）：每笔占账户 10%，最多同时 10 笔；同一天信号多于空位，先接跳得深的（跳空 ÷ ATR 大的）。
随机对照：每一笔换成同一天标普成分里随机一只，t+1 开盘买、拿一样多天、最后一天收盘走、扣一样滑点；整批重抽 300 次。
"""
import io, json, os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import 公共_1206 as G

t0 = time.time()
days, syms, P = G.读面板()
O, H, L, C, V = P["open"], P["high"], P["low"], P["close"], P["volume"]; del P
nd, ns = C.shape
ADV = pd.DataFrame(C * V).rolling(20, min_periods=15).mean().to_numpy(np.float32)
mem, 计 = G.成分矩阵(days, syms, C, ADV); del ADV, V
up, _ = G.标普状态(days)
pc = np.vstack([np.full((1, ns), np.nan, np.float32), C[:-1]])
TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
ATR = pd.DataFrame(TR).rolling(20, min_periods=20).mean().to_numpy(np.float32); del TR
Cd = pd.DataFrame(C)
MA200 = Cd.rolling(200, min_periods=200).mean().to_numpy(np.float32)
MA5 = Cd.rolling(5, min_periods=5).mean().to_numpy(np.float32); del Cd
with np.errstate(invalid="ignore", divide="ignore"):
    ratio = C / pc
    bad = ((ratio >= 1.8) | (ratio <= 1 / 1.8)) & (C > 0)
badcum = np.cumsum(bad, axis=0, dtype=np.int32)
ATRp = np.vstack([np.full((1, ns), np.nan, np.float32), ATR[:-1]])

cal = pd.read_csv(os.path.join(ROOT, "probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz"))
cal = cal[cal.is_main_release & cal.effective_trade_date.notna()]
base = {}
for j, s in enumerate(syms): base.setdefault(s.split("__")[0], []).append(j)
财报 = np.zeros((nd, ns), bool)
for sy, d in zip(cal.symbols.astype(str), pd.to_datetime(cal.effective_trade_date)):
    i = days.searchsorted(d)
    if i >= nd or days[i] != d: continue
    for s in sy.split(";"):
        for j in base.get(s, []): 财报[i, j] = True
有日历 = days >= pd.Timestamp("2014-01-02")
print("准备好", round(time.time() - t0), flush=True)

with np.errstate(invalid="ignore", divide="ignore"):
    pos = (C - L) / (H - L)
    基 = mem & (C > MA200) & (C > O) & (pos >= 0.60) & np.isfinite(ATRp) & (ATRp > 0)
    深 = (pc - O) / ATRp                          # 跳了几个 ATR
del pos, MA200


def 出场(j, e, stop, maxd):
    """返回 (出场那根, 出场价, 怎么走的)。"""
    for i in range(e, min(nd, e + maxd)):
        if not np.isfinite(C[i, j]): return i - 1, float(C[i - 1, j]), "没价了"
        if L[i, j] <= stop:
            px = float(O[i, j]) if O[i, j] <= stop else float(stop)
            return i, px, "止损"
        if np.isfinite(MA5[i, j]) and C[i, j] > MA5[i, j] and i + 1 < nd and np.isfinite(O[i + 1, j]):
            return i + 1, float(O[i + 1, j]), "站上5日线"
        if i - e + 1 == maxd: return i, float(C[i, j]), "到期"
    i = min(nd, e + maxd) - 1; return i, float(C[i, j]), "数据尾"


def 跑(seg, k, maxd, 剔财报=True):
    a, b = (int(days.searchsorted(pd.Timestamp(x))) for x in G.段[seg])
    b = int(days.searchsorted(pd.Timestamp(G.段[seg][1]), side="right")) - 1
    sig = 基 & (深 > k)
    if 剔财报: sig = sig & ~财报
    tt, jj = np.nonzero(sig[a:b]); tt = tt + a
    order = np.lexsort((jj, tt)); 忙到 = np.full(ns, -1); out = []; 剔坏 = 0
    for q in order:
        t, j = int(tt[q]), int(jj[q])
        e = t + 1
        if e > b or t <= 忙到[j] or not np.isfinite(O[e, j]) or O[e, j] <= 0: continue
        if pc[t, j] > 0 and O[t, j] / pc[t, j] <= 1 / 1.8: 剔坏 += 1; continue
        stop = float(L[t, j] - 0.5 * ATR[t, j])
        x, px, how = 出场(j, e, stop, maxd)
        if badcum[max(x, t), j] - badcum[t - 1, j] > 0: 剔坏 += 1; 忙到[j] = x; continue
        ent = float(O[e, j]); R1 = ent - stop
        out.append(dict(票=syms[j], j=j, t=t, 信号日=days[t], 进场日=days[e], 出场日=days[x], 拿几天=x - e + 1, 进价=ent, 出价=px, 止损=stop,
                        怎么走=how, 毛收益=px / ent - 1, R=(px - ent) / R1 if R1 > 0 else np.nan, 跳几个ATR=float(深[t, j]),
                        标普200上=bool(up[t]), 财报日已知=bool(有日历[t]), 年=days[t].year))
        忙到[j] = x
    return pd.DataFrame(out), 剔坏


def 统计(df, slip):
    if not len(df): return dict(笔数=0)
    r = df["毛收益"].to_numpy() - 2 * slip * 1e-4
    w = r[r > 0].sum(); l = -r[r < 0].sum()
    return dict(笔数=int(len(r)), 胜率=float((r > 0).mean()), 利润因子=float(w / l) if l > 0 else np.inf, 平均每笔=float(r.mean()),
                中位每笔=float(np.median(r)), 平均R=float(np.nanmean(df["R"] - 2 * slip * 1e-4 * df["进价"] / (df["进价"] - df["止损"]))),
                最差一笔=float(r.min()), 平均拿几天=float(df["拿几天"].mean()),
                怎么走={k: int(v) for k, v in df["怎么走"].value_counts().items()})


def 账户(df, seg, slip):
    """每笔 10%、最多 10 笔；每天按持仓的日涨跌 × 10% 记账。"""
    a = int(days.searchsorted(pd.Timestamp(G.段[seg][0]))); b = int(days.searchsorted(pd.Timestamp(G.段[seg][1]), side="right")) - 1
    rr = np.zeros(b - a + 1); 占 = np.zeros(b - a + 1, int); 接了 = 0; 没位 = 0
    if len(df):
        df = df.assign(_e=df["进场日"].map(lambda d: days.get_loc(d)), _x=df["出场日"].map(lambda d: days.get_loc(d)))
        df = df.sort_values(["_e", "跳几个ATR"], ascending=[True, False])
        for _, z in df.iterrows():
            e, x, j = int(z._e), int(z._x), int(z.j)
            if np.any(占[e - a:min(x, b) - a + 1] >= 10): 没位 += 1; continue
            接了 += 1; 占[e - a:min(x, b) - a + 1] += 1
            path = [z.进价] + [float(C[i, j]) for i in range(e, x)] + [z.出价]
            for m, i in enumerate(range(e, x + 1)):
                if i > b: break
                rr[i - a] += 0.10 * (path[m + 1] / path[m] - 1)
            rr[e - a] -= 0.10 * slip * 1e-4; rr[min(x, b) - a] -= 0.10 * slip * 1e-4
    d = days[a:b + 1]; eq = np.cumprod(1 + rr); yr = G.每年(rr, d)
    return dict(年化=G.年化(eq, d), 最深回撤=G.最深回撤(eq), 最差一年=float(yr.min()), 最差一年是=int(yr.idxmin()),
                每年={int(k): float(v) for k, v in yr.items()}, 接了几笔=接了, 没空位放弃=没位, 平均占用仓位=float(占.mean() / 10))


def 随机(df, slip, reps=300, seed=793):
    rng = np.random.default_rng(seed); 平 = []; 胜 = []
    if not len(df): return {}
    tt = df["t"].to_numpy(); hd = df["拿几天"].to_numpy()
    pools = {t: np.flatnonzero(mem[t]) for t in np.unique(tt)}
    for _ in range(reps):
        rs = []
        for t, h in zip(tt, hd):
            e = t + 1; x = min(e + h - 1, nd - 1)
            for _try in range(20):
                j = pools[t][rng.integers(len(pools[t]))]
                if np.isfinite(O[e, j]) and np.isfinite(C[x, j]) and O[e, j] > 0 and badcum[x, j] - badcum[t - 1, j] == 0:
                    rs.append(C[x, j] / O[e, j] - 1 - 2 * slip * 1e-4); break
        rs = np.array(rs); 平.append(rs.mean()); 胜.append((rs > 0).mean())
    平 = np.array(平); me = df["毛收益"].mean() - 2 * slip * 1e-4
    return dict(次数=reps, 随机平均每笔_中位=float(np.median(平)), 随机平均每笔_5到95分位=[float(np.percentile(平, 5)), float(np.percentile(平, 95))],
                随机胜率_中位=float(np.median(胜)), 本策略平均每笔排在随机的分位=float((平 < me).mean()))


结果 = {"口径": __doc__.strip(), "档": {}, "随机": {}, "剔坏点": {}}
for seg in ("一", "二"):
    for 剔 in ((True, False) if seg == "二" else (True,)):
        for k in (1.0, 1.5, 2.0):
            for md in (3, 5, 8):
                df, nb = 跑(seg, k, md, 剔)
                tag = f"{seg}|{'剔财报日' if 剔 else '不剔财报日'}|跳{k}ATR|最长{md}天"
                结果["剔坏点"][tag] = nb
                if k == 1.5 and md == 5 and 剔:
                    df.drop(columns=["j"]).to_csv(os.path.join(HERE, "out", f"793_逐笔_{seg}_默认档_1206.csv"), index=False, encoding="utf-8-sig")
                for slip in (5, 15):
                    s = 统计(df, slip)
                    if len(df):
                        s["分状态"] = {nm: 统计(df[df["标普200上"] == v], slip) for nm, v in (("标普200上", True), ("标普200下", False))}
                        s["每年笔数"] = {int(y): int(n) for y, n in df.groupby("年").size().items()}
                        s["账户"] = 账户(df, seg, slip)
                        if seg == "一": s["2014年_有财报日历的那一年"] = 统计(df[df["年"] == 2014], slip)
                    结果["档"][f"{tag}|滑{slip}"] = s
                    if k == 1.5 and md == 5 and slip == 5:
                        结果["随机"][tag] = {f"滑{sl}": 随机(df, sl) for sl in (5, 15)}
                        sub = {nm: 随机(df[df["标普200上"] == v].reset_index(drop=True), 5, reps=200) for nm, v in (("标普200上", True), ("标普200下", False))}
                        结果["随机"][tag]["分状态_滑5"] = sub
                print(tag, len(df), round(time.time() - t0), flush=True)

io.open(os.path.join(HERE, "out", "793_结果_1206.json"), "w", encoding="utf-8").write(json.dumps(结果, ensure_ascii=False, indent=1, default=float))
print("完", round(time.time() - t0))
