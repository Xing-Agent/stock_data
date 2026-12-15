# -*- coding: utf-8 -*-
"""跑批-1 · 12-15 · 任务板第 1 件：币上真测「等 1 小时信号再进」。BTC、ETH 两只。
三种进场并排（计划、等待区、止损、第一目标都用同一套，照《1080》共用定义）：
  ① 碰到就进：这一段第一次摸到 0.5 线（等待区 0.5～0.618），按 0.5 线（或更低的开盘价）进。
  ② 日线近似（和《1116》第 1 层一样）：信号日 T（日线三选一形态，振幅 ≥0.6×ATR 日 ★0.5/0.7）+ T+1 挂一天突破单 = T 日最高 + 0.05×ATR 日，
     高开不超过 0.3×ATR 日按开盘进，更多不追。
  ③ 真 1 小时信号：当天用前一天收盘那份日线计划，1 小时线某一根摸进等待区（最低 ≤0.5 线、最低 ≥0.618 线 − 0.25×ATR 日、收盘 ≥0.618 线），
     并且是合格的长下影或阳包阴（门槛照《1228》第 5 题，★松 / 中 / 紧三档）；下一根 1 小时突破信号棒最高 + 0.05×ATR(1H) 才进，不突破就撤、接着等。
       中档 长下影：振幅 ≥0.8×ATR(1H)、下影 ≥60% 振幅、收在上 40%；阳包阴：前一根阴线实体 ≥0.4×ATR(1H)、这一根收阳且实体包住前一根、收在顶部 25%。
       松档 0.6 / 50% / 上 50%；0.3 / 顶部 35%。紧档 1.0 / 70% / 上 30%；0.5 / 顶部 15%。
     ★ 没加《1228》说的「信号棒量 ≥0.8 倍 1H 20 均量」（任务单没要）。
每一段（同一个涨势起点）三种进场各最多进一次。
出场一律用甲，**都在 1 小时线上走**（同一把尺子）：+1.5R 平一半、止损挪成本、剩下到第一目标或被止损；时间止损 15 天（另报不加）。
  进场那一根如果最低碰到止损，按亏 1R 算（和《1116》「同一天既进又碰止损」同口径，粒度换成 1 小时）。进出各 5 个基点。
数据：Coinbase 现货 15 分钟线（BTC 2015-07 起，ETH 2016-05 起）合成 1 小时线和 UTC 日线；旁证再用 Binance USDT 永续 15 分钟线（2019-09 / 2019-11 起）跑一遍。
两段：2017–2021、2022–2026（到数据最后一天）。日线计划窗口 240 根，下单那一刻只用当时已有的 K 线。
"""
import os, sys, glob, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); import 回放 as R
NWIN, SW = 240, 5; FEE = 0.0005
源 = sys.argv[1] if len(sys.argv) > 1 else "Coinbase现货"
TIERS = {"松": dict(lw_rg=0.6, lw_sh=0.50, lw_top=0.50, en_body=0.3, en_top=0.35),
         "中": dict(lw_rg=0.8, lw_sh=0.60, lw_top=0.40, en_body=0.4, en_top=0.25),
         "紧": dict(lw_rg=1.0, lw_sh=0.70, lw_top=0.30, en_body=0.5, en_top=0.15)}


def 读(sym):
    if 源 == "Coinbase现货":
        fs = sorted(glob.glob(f"{ROOT}/market_ext_1105/币_15分钟线和资金费_1122/现货15分钟_Coinbase/{sym}_*.parquet"))
    else:
        fs = sorted(glob.glob(f"{ROOT}/market_ext_1105/币_15分钟线和资金费_1122/永续15分钟_Binance/{sym}_*.parquet"))
    x = pd.concat([pd.read_parquet(f) for f in fs])
    tcol = [c for c in x.columns if "time" in c.lower()][0]
    x = x.rename(columns={tcol: "t"}); x["t"] = pd.to_datetime(x["t"], utc=True)
    x = x.sort_values("t").drop_duplicates("t").set_index("t")[["open", "high", "low", "close", "volume"]].astype(float)
    h = x.resample("1h").agg(dict(open="first", high="max", low="min", close="last", volume="sum")).dropna(subset=["close"])
    d = x.resample("1D").agg(dict(open="first", high="max", low="min", close="last", volume="sum")).dropna(subset=["close"])
    return h, d


def 段名(ts):
    return "2017–2021" if ts.year <= 2021 else "2022–2026"


def 甲(Hh, Lh, Ch, Oh, k0, E, S, T1, tstop_h, entry_bar_checks=True):
    """1 小时线上走出场甲。k0 = 进场那一根的位置。返回 (R, 出场位置, 出场原因)。"""
    R0 = E - S
    if not (R0 > 0): return np.nan, k0, "无效"
    cost = FEE * E
    if entry_bar_checks and Lh[k0] <= S: return (S - E - cost - FEE * S) / R0, k0, "进场那根碰止损"
    pos = 1.0; stop = S; half = False; p15 = E + 1.5 * R0; pnl = 0.0; n = len(Ch); why = "数据到头"
    k = k0
    for k in range(k0 + 1, n):
        o = Oh[k]
        if Lh[k] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; why = "止损" if not half else "挪到成本的止损"; break
        if not half and Hh[k] >= min(p15, T1):
            if T1 <= p15:
                px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; why = "第一目标"; break
            px = max(o, p15); pnl += 0.5 * (px - E); cost += FEE * 0.5 * px; pos = 0.5; half = True; stop = E
            if Hh[k] >= T1:
                px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; why = "第一目标"; break
        elif half and Hh[k] >= T1:
            px = max(o, T1); pnl += pos * (px - E); cost += FEE * pos * px; pos = 0.0; why = "第一目标"; break
        if (tstop_h > 0 and k - k0 >= tstop_h) or k - k0 >= 120 * 24:
            pnl += pos * (Ch[k] - E); cost += FEE * pos * Ch[k]; pos = 0.0; why = "时间止损"; break
    if pos > 0: pnl += pos * (Ch[k] - E); cost += FEE * pos * Ch[k]
    return (pnl - cost) / R0, k, why


def 一只(sym):
    h, d = 读(sym)
    O, H, L, C, V = (d[c].to_numpy() for c in ("open", "high", "low", "close", "volume")); idx = d.index; n = len(C)
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)]); ATR = pd.Series(TR).rolling(14).mean().to_numpy()
    hs, ls = R.摆动(H, L); hidx = np.flatnonzero(hs); lidx = np.flatnonzero(ls)
    Oh, Hh, Lh, Ch = (h[c].to_numpy() for c in ("open", "high", "low", "close")); th = h.index
    pch = np.r_[Ch[0], Ch[:-1]]; TRh = np.maximum.reduce([Hh - Lh, np.abs(Hh - pch), np.abs(Lh - pch)]); Ah = pd.Series(TRh).rolling(14).mean().shift(1).to_numpy()  # ATR(1H) 用到前一根
    dayk = np.searchsorted(th.values, idx.values)                    # 每个 UTC 日第一根 1 小时线的位置
    dayk_end = np.r_[dayk[1:], len(Ch)]
    # 本只票自己的大趋势（日线 200 日线，收盘在线上且线比 20 天前高 = 涨，反之 = 跌，其余横盘），用到前一天
    ma = pd.Series(C).rolling(200).mean(); own = (((C > ma) & (ma > ma.shift(20))).astype(int) - ((C < ma) & (ma < ma.shift(20))).astype(int)).to_numpy()
    st = None; done = set(); rows = []; sig2 = []; sig3 = []
    start = idx.searchsorted(pd.Timestamp("2017-01-01", tz="UTC"))
    def 记(kind, tier, t_day, k, E, S, T1, a):
        for ts in (15 * 24, 0):
            r, kx, why = 甲(Hh, Lh, Ch, Oh, k, E, S, T1, ts)
            rows.append(dict(币=sym, 段=段名(idx[t_day]), 进场=kind, 档=tier, 时间止损="15天" if ts else "不加", si=st["si"], 段起点=str(idx[st["si"]].date()),
                             进场日=str(idx[t_day].date()), 进场时刻=str(th[k]), 进场价=E, 止损价=S, 第一目标价=T1, 风险pct=round((E - S) / E * 100, 2),
                             R=r, 出场时刻=str(th[kx]), 出场原因=why, 拿了几小时=kx - k, 自己行情={1: "涨", -1: "跌", 0: "横盘"}[int(own[t_day - 1])] if t_day >= 1 else "横盘"))
    for t in range(start, n):
        if st is not None:
            near, far, S, T1, a = st["near"], st["far"], st["S"], st["T1"], st["a"]
            k_a, k_b = dayk[t], dayk_end[t]
            # ① 碰到就进
            if not st["碰过"] and L[t] <= near:
                st["碰过"] = True
                k = next(k for k in range(k_a, k_b) if Lh[k] <= near)
                记("①碰到就进", "-", t, k, min(Oh[k], near), S, T1, a)
            # ② 日线信号日 T = t → 触发看 t+1（三档振幅）
            rg = H[t] - L[t]
            if L[t] <= near and L[t] >= far - 0.25 * a and C[t] >= far and t + 1 < n:
                p1 = (min(O[t], C[t]) - L[t]) >= 0.45 * rg and (C[t] - L[t]) >= 0.45 * rg
                p2 = C[t] > O[t] and (H[t] - C[t]) <= 0.25 * rg and C[t] > C[t - 1]
                p3 = C[t] > O[t] and H[t] <= H[t - 1] and L[t] >= L[t - 1] and V[t] < V[t - 1]
                if p1 or p2 or p3:
                    for tier, thr in (("振幅0.5", 0.5), ("振幅0.6", 0.6), ("振幅0.7", 0.7)):
                        if rg < thr * a or (tier in st["进过2"]): continue
                        sig2.append(dict(币=sym, si=st["si"], 档=tier, 信号日=str(idx[t].date())))
                        trig = H[t] + 0.05 * a; o1 = O[t + 1]; E = None; k = None
                        if o1 > trig:
                            if o1 - trig <= 0.3 * a: E = o1; k = dayk[t + 1]
                        else:
                            for kk in range(dayk[t + 1], dayk_end[t + 1]):
                                if Hh[kk] >= trig: E = max(Oh[kk], trig); k = kk; break
                        if E is not None:
                            st["进过2"].add(tier); 记("②日线近似", tier, t + 1, k, E, S, T1, a)
            # ③ 真 1 小时信号（当天的每一根）
            for tier, p in TIERS.items():
                entered = tier in st["进过3"]          # 进过了也照样把信号棒记下来（算重合用），只是不再进
                for k in range(max(k_a, 1), k_b):
                    if k + 1 >= len(Ch) or not np.isfinite(Ah[k]) or Ah[k] <= 0: continue
                    if not (Lh[k] <= near and Lh[k] >= far - 0.25 * a and Ch[k] >= far): continue
                    rgh = Hh[k] - Lh[k]
                    if rgh <= 0: continue
                    lw = rgh >= p["lw_rg"] * Ah[k] and (min(Oh[k], Ch[k]) - Lh[k]) >= p["lw_sh"] * rgh and (Ch[k] - Lh[k]) >= (1 - p["lw_top"]) * rgh
                    en = (Ch[k - 1] < Oh[k - 1] and (Oh[k - 1] - Ch[k - 1]) >= p["en_body"] * Ah[k] and Ch[k] > Oh[k] and Ch[k] >= Oh[k - 1] and Oh[k] <= Ch[k - 1]
                          and (Hh[k] - Ch[k]) <= p["en_top"] * rgh)
                    if not (lw or en): continue
                    sig3.append(dict(币=sym, si=st["si"], 档=tier, 信号日=str(idx[t].date()), 信号时刻=str(th[k]), 形态="长下影" if lw else "阳包阴"))
                    trig = Hh[k] + 0.05 * Ah[k]
                    if not entered and Hh[k + 1] >= trig:
                        st["进过3"].add(tier); dd = int(np.searchsorted(idx.values, th[k + 1].floor("D").to_datetime64()))
                        记("③真1小时信号", tier, dd, k + 1, max(Oh[k + 1], trig), S, T1, a); entered = True
        # 今天收盘重算计划（同《1116》一_找信号.py）
        ws = t - NWIN + 1; p = None
        if ws >= 0:
            a = TR[t - 13:t + 1].mean()
            if a > 0:
                hsi = hidx[(hidx >= ws + SW) & (hidx <= t - SW)]; lsi = lidx[(lidx >= ws + SW) & (lidx <= t - SW)]
                p = R.计划("long", t, ws, H, L, C, TR, hsi, lsi, a)
        good = p is not None and p["ok"]
        if st is not None:
            if good and p["si"] == st["si"]:
                rng = p["ev"] - p["sv"]; st.update(near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a, ei=p["ei"]); st["天"] += 1
                if st["天"] > 60: done.add(st["si"]); st = None
            else:
                done.add(st["si"]); st = None
        if st is None and good and p["si"] not in done:
            rng = p["ev"] - p["sv"]
            st = dict(si=p["si"], t0=t, near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a, ei=p["ei"], 天=0, 碰过=False, 进过2=set(), 进过3=set())
    return rows, sig2, sig3, (h, d)


def 指标(r):
    r = np.asarray(r, float); r = r[np.isfinite(r)]; n = len(r)
    if n == 0: return dict(笔数=0)
    pos = r[r > 0]; neg = r[r < 0]; top = np.sort(r)[::-1][:max(1, int(round(n * 0.15)))]
    return dict(笔数=n, 每笔平均R=round(r.mean(), 3), 利润因子=round(pos.sum() / -neg.sum(), 2) if len(neg) else None, 胜率_净赚过0点1R=round((r > 0.1).mean() * 100, 1),
                整笔赚钱占比=round((r > 0).mean() * 100, 1), 盈亏比=round(pos.mean() / -neg.mean(), 2) if len(pos) and len(neg) else None,
                前15pct大单占总盈利=round(top[top > 0].sum() / pos.sum() * 100, 1) if len(pos) else None, 最长连亏=int(max((len(s) for s in "".join("L" if x < 0 else "W" for x in r).split("W")), default=0)),
                标记="样本不够" if n < 30 else ("不到100笔" if n < 100 else ""))


if __name__ == "__main__":
    allr, s2, s3, data = [], [], [], {}
    for sym in ("BTC", "ETH"):
        r, a, b, hd = 一只(sym); allr += r; s2 += a; s3 += b; data[sym] = hd; print(sym, len(r), flush=True)
    T = pd.DataFrame(allr); tag = 源
    # 随机对照：同一只币、进场日前后 20 天里随便一天的随便一小时按开盘进，止损、第一目标离进场的百分比和真单一样，出场一样，×200
    rng = np.random.default_rng(1215); RD = np.full((200, len(T)), np.nan)
    for sym in ("BTC", "ETH"):
        h, d = data[sym]; Oh, Hh, Lh, Ch = (h[c].to_numpy() for c in ("open", "high", "low", "close")); th = h.index.values
        ix = np.flatnonzero(T.币.values == sym)
        for i in ix:
            k0 = int(np.searchsorted(th, pd.Timestamp(T.进场时刻.iat[i]).to_datetime64())); ds = (T.进场价.iat[i] - T.止损价.iat[i]) / T.进场价.iat[i]; dt = (T.第一目标价.iat[i] - T.进场价.iat[i]) / T.进场价.iat[i]
            ts = 15 * 24 if T.时间止损.iat[i] == "15天" else 0
            for m in range(200):
                k = k0 + int(rng.integers(-20 * 24, 20 * 24 + 1))
                if k < 1 or k >= len(Ch) - 1: continue
                e = Oh[k]; RD[m, i] = 甲(Hh, Lh, Ch, Oh, k, e, e * (1 - ds), e * (1 + dt), ts)[0]
    rows = []
    for (段, 进场, 档, tsn), g in T.groupby(["段", "进场", "档", "时间止损"]):
        for 行 in ("合计", "涨", "跌", "横盘"):
            x = g if 行 == "合计" else g[g.自己行情 == 行]
            if len(x) == 0: continue
            mm = np.nanmean(RD[:, x.index.values], axis=1); real = x.R.mean()
            rows.append(dict(段=段, 进场=进场, 档=档, 时间止损=tsn, 自己行情=行, **指标(x.R.values), 随机_每笔平均R=round(float(np.nanmean(mm)), 3),
                             真单减随机=round(float(real - np.nanmean(mm)), 3), 真单在随机200次里的分位=round(float((mm < real).mean() * 100), 1)))
        # 两只合起来跨两段：放在 段=两段合计
    for (进场, 档, tsn), g in T.groupby(["进场", "档", "时间止损"]):
        mm = np.nanmean(RD[:, g.index.values], axis=1)
        rows.append(dict(段="两段合计", 进场=进场, 档=档, 时间止损=tsn, 自己行情="合计", **指标(g.R.values), 随机_每笔平均R=round(float(np.nanmean(mm)), 3),
                         真单减随机=round(float(g.R.mean() - np.nanmean(mm)), 3), 真单在随机200次里的分位=round(float((mm < g.R.mean()).mean() * 100), 1)))
    Tb = pd.DataFrame(rows); Tb.to_csv(os.path.join(OUT, f"表_三种进场_{tag}.csv"), index=False, encoding="utf-8-sig")
    T.to_csv(os.path.join(OUT, f"逐笔_三种进场_{tag}.csv"), index=False, encoding="utf-8-sig")
    # ②和③ 选出来的进场：同一段（同一个涨势起点）两边都进了吗？同一天进吗？
    ov = []
    t15 = T[T.时间止损 == "15天"]
    for t2 in ("振幅0.5", "振幅0.6", "振幅0.7"):
        for t3 in ("松", "中", "紧"):
            A = t15[(t15.进场 == "②日线近似") & (t15.档 == t2)]; B = t15[(t15.进场 == "③真1小时信号") & (t15.档 == t3)]
            ka = set(zip(A.币, A.si)); kb = set(zip(B.币, B.si)); da = set(zip(A.币, A.进场日)); db = set(zip(B.币, B.进场日))
            near = sum(any(c == b and abs((pd.Timestamp(x) - pd.Timestamp(y)).days) <= 1 for c, y in db) for b, x in da)
            ov.append({"日线近似档": t2, "1小时档": t3, "日线近似笔数": len(A), "1小时笔数": len(B), "同一段两边都进": len(ka & kb),
                       "占日线近似pct": round(len(ka & kb) / max(len(ka), 1) * 100, 1), "占1小时pct": round(len(ka & kb) / max(len(kb), 1) * 100, 1),
                       "同一天进": len(da & db), "同一天占日线近似pct": round(len(da & db) / max(len(da), 1) * 100, 1), "前后一天内占日线近似pct": round(near / max(len(da), 1) * 100, 1)})
    S3 = pd.DataFrame(s3)
    for o in ov:
        A = t15[(t15.进场 == "②日线近似") & (t15.档 == o["日线近似档"])]; sd = (pd.to_datetime(A.进场日) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
        ss = set(zip(S3[S3.档 == o["1小时档"]].币, S3[S3.档 == o["1小时档"]].信号日)) if len(S3) else set()
        o["日线信号日当天也有合格1小时信号棒pct"] = round(np.mean([(c, x) in ss for c, x in zip(A.币, sd)]) * 100, 1) if len(A) else None
    pd.DataFrame(ov).to_csv(os.path.join(OUT, f"②③重合_{tag}.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(s3).to_csv(os.path.join(OUT, f"③所有1小时信号棒_{tag}.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(Tb[(Tb.自己行情 == "合计") & (Tb.时间止损 == "15天")][["段", "进场", "档", "笔数", "每笔平均R", "利润因子", "胜率_净赚过0点1R", "随机_每笔平均R", "真单减随机", "真单在随机200次里的分位"]].to_string(index=False))
    print(pd.DataFrame(ov).to_string(index=False))
