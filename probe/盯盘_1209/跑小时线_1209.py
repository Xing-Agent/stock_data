# -*- coding: utf-8 -*-
"""预备-盯盘 · 四样在 1 小时线上验（2026-12-09）。用法：python3 跑小时线_1209.py 一|二   先跑 备数_1209.py。

1 午盘不追突破：当天第一次「小时线收盘站上 max(前一天最高, 当天前面几根最高)」算突破，按它出在哪一根分组。
   进场 = 那根收盘；止损 = 当天到那根为止的最低；拿到收盘。「假」= 收盘跌回突破位以下。
   静默档（小时线只能切整点半）：默认 11:30–13:30（第 2、3 根），偏紧 11:30–14:30（第 2–4 根），偏松 12:30–13:30（第 3 根）。
   Gemini 原话是 11:30–14:00 / 11:00–14:30 / 12:00–13:30，小时线切不出来，15 分钟线那份（跑十五分钟_1209.py）按原话切。
2 开盘区间突破（区间 = 头一小时 09:30–10:30，比 Gemini 的 30 分钟宽一档）：第 1 根（10:30–11:30）收盘站上区间高点进；
   止损 区间中点（默认）/ 区间低点；收盘平。条件：日线向上；头一小时量 ≥ 前 20 天头一小时均量的 1.2 / 1.5 / 2.0 倍。
3 挪成本：用在 1、2 的单子上（日内）：到 0.8 / 1.0 / 1.2 倍风险，下一根起止损挪到进场价；和不挪并排。
   （持有几天到几周的默认做法那份在 跑挪成本_波段_1209.py。）
4 日内做空：SPY 低开 ≥ 0.25% / 0.5% / 1.0%；第 k 根（k=1..4，进场最晚 14:30）收盘跌破头一小时低点，且这根最高没碰到当天均价（VWAP，用小时线典型价近似）；
   在前 20 天成交额最大的 50 / 100 / 200 只里，挑同样收在自己头一小时低点和均价下方、从昨收算起比 SPY 弱得最多的 5 只空；
   止损 = 这只当天到那根为止的最高；收盘平。
随机：1 = 同样的票和天，在同一根随便买；2 = 同样过了条件的票和天，第 1 根收盘不管突没突破都买、止损距离从 ORB 单子里抽；
      4 = 同样的触发日、同一根，在同一名单里随便挑 5 只空；另加「不看大盘」：弱龙头规则在没触发的日子照样空。
"""
import os, sys, time, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209")
段 = sys.argv[1]; 段名 = "2005-2014" if 段 == "一" else "2015-2021"; t0 = time.time()
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
D = K.读(段); O, H, L, C, V = D["O"], D["H"], D["L"], D["C"], D["V"]; nS, nD = D["dC"].shape
yr = D["days"].astype("datetime64[Y]").astype(int) + 1970
print(段名, "读好", nS, nD, round(time.time() - t0), flush=True)
rows = []; 逐笔 = []
etf = np.isin(D["syms"], ["SPY", "QQQ", "IWM", "DIA", "SMH", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"])
能做 = D["能做"] & ~etf[:, None]


def 记(样, 档, r, extra=None, 随机池=None, 账=None, p=None):
    """r = 每笔 R；p = 每笔扣完成本赚进场价的百分之几；随机池 = 随机那批的 p（和随机比用 %，不用 R：随机单止损距离不一样，R 不能直接比）。"""
    m = K.量(r, p); m.update(dict(段=段名, 样=样, 档=档))
    if extra: m.update(extra)
    if 随机池 is not None and m["笔数"]:
        q, med = K.分位(np.nanmean(p[np.isfinite(r)]), 随机池, int(np.isfinite(r).sum())); m["随机每笔赚pct中位"] = med; m["每笔赚pct排在随机第几分位"] = q
    if 账 is not None:
        a = K.账户(*账, nd=nD); m["账户年化pct(每笔0.5%·一天最多5笔)"] = a[0]; m["账户最深亏损pct"] = a[1]; m["账户做了几笔"] = a[2]
    rows.append(m); print({k: m.get(k) for k in ("样", "档", "笔数", "胜率pct", "盈亏比", "每笔平均R", "每笔平均赚pct", "每笔赚pct排在随机第几分位", "账户年化pct(每笔0.5%·一天最多5笔)")}, round(time.time() - t0), flush=True)


# ================= 1 午盘不追突破 =================
前高 = D["前高"].astype(np.float32)
lvl = np.empty((nS, nD, 7), np.float32); runH = np.full((nS, nD), -np.inf, np.float32); runL = np.full((nS, nD), np.inf, np.float32)
lowto = np.empty((nS, nD, 7), np.float32)
for k in range(7):
    lvl[:, :, k] = np.fmax(前高, runH)
    runH = np.fmax(runH, H[:, :, k]); runL = np.fmin(runL, L[:, :, k]); lowto[:, :, k] = runL
brk = C > lvl            # 第 k 根收盘站上「前一天最高、当天前面几根最高」里更高的那个
first = np.zeros_like(brk); seen = np.zeros((nS, nD), bool)
for k in range(6):
    first[:, :, k] = brk[:, :, k] & ~seen; seen |= brk[:, :, k]
钟点 = {0: "09:30-10:30", 1: "10:30-11:30", 2: "11:30-12:30", 3: "12:30-13:30", 4: "13:30-14:30", 5: "14:30-15:30"}
for 趋势名, 趋势 in (("日线向上", D["日线向上"]), ("不看日线", np.ones((nS, nD), bool))):
    ev_s, ev_d, ev_k = [], [], []
    for k in range(6):
        s, d = np.nonzero(first[:, :, k] & 能做 & 趋势); ev_s.append(s); ev_d.append(d); ev_k.append(np.full(len(s), k))
    s = np.concatenate(ev_s); d = np.concatenate(ev_d); k = np.concatenate(ev_k)
    E = C[s, d, k].astype(float); S = lowto[s, d, k].astype(float); ok = (E - S) / E > 0.001
    s, d, k, E, S = s[ok], d[ok], k[ok], E[ok], S[ok]
    X, how = K.出场(D, s, d, k, E, S); r = K.R倍(E, S, X); pc = K.赚pct(E, X)
    lv = lvl[s, d, k]; 假 = C[s, d, 6] < lv
    rank = -D["前20天成交额"][s, d]
    # 随机：同样能做、同样日线条件的票和天，在同一根随便买
    for kk in range(6):
        rs, rd = np.nonzero(能做 & 趋势)
        g = np.random.default_rng(kk); pick = g.choice(len(rs), min(len(rs), 300000), replace=False); rs, rd = rs[pick], rd[pick]
        kk_ = np.full(len(rs), kk); RE = C[rs, rd, kk].astype(float); RS = lowto[rs, rd, kk].astype(float); ok2 = (RE - RS) / RE > 0.001
        RX, _ = K.出场(D, rs[ok2], rd[ok2], kk_[ok2], RE[ok2], RS[ok2]); rr = K.赚pct(RE[ok2], RX)
        m = k == kk
        记("1·午盘不追·按钟点分组", f"{趋势名}·突破出在 {钟点[kk]}", r[m], p=pc[m], extra=dict(假突破pct_收盘跌回突破位=round(float(假[m].mean() * 100), 1),
           风险占进场价中位pct=round(float(np.median((E[m] - S[m]) / E[m] * 100)), 2)), 随机池=rr)
    for 档名, mute in (("不加（全天都追）", []), ("默认 静默11:30-13:30", [2, 3]), ("偏紧 静默11:30-14:30", [2, 3, 4]), ("偏松 静默12:30-13:30", [3])):
        keep = ~np.isin(k, mute)
        记("1·午盘不追·加和不加", f"{趋势名}·{档名}", r[keep], p=pc[keep], 账=(d[keep], r[keep], rank[keep]))
    if 趋势名 == "日线向上":
        逐笔.append(pd.DataFrame(dict(段=段名, 样="1午盘", 票=D["syms"][s], 日=D["days"][d], 根=k, 进=E, 止=S, 出=X, R=r, 假=假)))
        # 3 挪成本（日内）用在 1 的单子上
        for Kx in (None, 0.8, 1.0, 1.2):
            X2, how2 = K.出场(D, s, d, k, E, S, K挪=Kx); r2 = K.R倍(E, S, X2)
            记("3·挪成本·日内·用在午盘那批突破单上", "不挪（拿到收盘）" if Kx is None else f"到{Kx}倍风险挪成本", r2, p=K.赚pct(E, X2), extra=
               dict(打回成本走的pct=round(float((how2 == 2).mean() * 100), 1)), 账=(d, r2, rank))

# ================= 2 开盘区间突破（头一小时） =================
ORH = H[:, :, 0]; ORL = L[:, :, 0]; ORM = (ORH + ORL) / 2
量比 = V[:, :, 0] / D["前20天头一小时量"]
基 = 能做 & (C[:, :, 1] > ORH)
risk_pool = []
for 名, cond in (("不加（不看日线、不看量）", 基), ("只看日线向上", 基 & D["日线向上"]),
                ("日线向上+量≥1.2倍", 基 & D["日线向上"] & (量比 >= 1.2)), ("日线向上+量≥1.5倍（Gemini默认）", 基 & D["日线向上"] & (量比 >= 1.5)),
                ("日线向上+量≥2.0倍", 基 & D["日线向上"] & (量比 >= 2.0))):
    for 止名, SS in (("止损区间中点", ORM), ("止损区间低点", ORL)):
        s, d = np.nonzero(cond); k = np.ones(len(s), int)
        E = C[s, d, 1].astype(float); S = SS[s, d].astype(float); ok = (E - S) / E > 0.001; s, d, k, E, S = s[ok], d[ok], k[ok], E[ok], S[ok]
        X, how = K.出场(D, s, d, k, E, S); r = K.R倍(E, S, X)
        rp = (E - S) / E
        # 随机：同样条件（日线向上+量）的票和天，第 1 根收盘不管突没突破都买，止损距离从这批 ORB 单子里抽
        cq = 能做 & (D["日线向上"] if "日线" in 名 else True) & ((量比 >= float(名.split("≥")[1][:3])) if "≥" in 名 else True)
        rs, rd = np.nonzero(cq); g = np.random.default_rng(7)
        if len(rs) > 300000: pick = g.choice(len(rs), 300000, replace=False); rs, rd = rs[pick], rd[pick]
        RE = C[rs, rd, 1].astype(float); RS = RE * (1 - g.choice(rp, len(rs)))
        RX, _ = K.出场(D, rs, rd, np.ones(len(rs), int), RE, RS); rr = K.赚pct(RE, RX)
        rank = -量比[s, d]
        记("2·开盘区间突破（头一小时）", f"{名}·{止名}", r, p=K.赚pct(E, X), extra=dict(风险占进场价中位pct=round(float(np.median(rp * 100)), 2),
           碰止损pct=round(float((how == 1).mean() * 100), 1)), 随机池=rr, 账=(d, r, rank))
        if 名.startswith("日线向上+量≥1.5") and 止名 == "止损区间中点":
            逐笔.append(pd.DataFrame(dict(段=段名, 样="2ORB60", 票=D["syms"][s], 日=D["days"][d], 根=k, 进=E, 止=S, 出=X, R=r, 假=False)))
            for Kx in (None, 0.8, 1.0, 1.2):
                X2, how2 = K.出场(D, s, d, k, E, S, K挪=Kx); r2 = K.R倍(E, S, X2)
                记("3·挪成本·日内·用在开盘区间突破单上", "不挪（拿到收盘）" if Kx is None else f"到{Kx}倍风险挪成本", r2, p=K.赚pct(E, X2), extra=
                   dict(打回成本走的pct=round(float((how2 == 2).mean() * 100), 1)), 账=(d, r2, rank))

# ================= 4 日内做空 =================
isy = int(np.nonzero(D["syms"] == "SPY")[0][0])
tp = (H + L + C) / 3; cv = np.nancumsum(tp * V, 2); del tp; cvol = np.nancumsum(V, 2); vwap = (cv / np.where(cvol > 0, cvol, np.nan)).astype(np.float32); del cv, cvol   # 到第 k 根为止的均价
spy_gap = D["跳空"][isy]; spyC = C[isy]; spyH = H[isy]; spyL0 = L[isy, :, 0]; spyV = vwap[isy]
dollar = np.where(能做, D["前20天成交额"], np.nan)
rk = (-dollar).argsort(0).argsort(0).astype(np.int32)       # 每天按成交额排名，0 = 最大（NaN 排最后）
rk = np.where(np.isfinite(dollar), rk, 99999)
ret_k = C / D["前收"][:, :, None] - 1


def 做空(gmin, topN, k_days, 随机=False, 不看大盘=False, seed=0):
    """k_days: {天: 第几根}。返回 s, d, k, E, S。"""
    ss, dd, kk = [], [], []
    g = np.random.default_rng(seed)
    for d, k in k_days.items():
        pool = np.nonzero((rk[:, d] < topN) & 能做[:, d])[0]
        if 随机:
            if len(pool) < 5: continue
            pick = g.choice(pool, 5, replace=False)
        else:
            w = pool[(C[pool, d, k] < L[pool, d, 0]) & (C[pool, d, k] < vwap[pool, d, k])]
            rel = ret_k[w, d, k] - (spyC[d, k] / D["前收"][isy, d] - 1)
            w = w[rel < 0]; rel = rel[rel < 0]
            pick = w[np.argsort(rel)[:5]]
        ss.append(pick); dd.append(np.full(len(pick), d)); kk.append(np.full(len(pick), k))
    if not ss: return [np.zeros(0, int)] * 3 + [np.zeros(0)] * 2
    s = np.concatenate(ss); d = np.concatenate(dd); k = np.concatenate(kk)
    E = C[s, d, k].astype(float)
    hi = np.full(len(s), -np.inf)
    for j in range(7):
        hi = np.where(j <= k, np.fmax(hi, H[s, d, j]), hi)
    return s, d, k, E, hi


def 触发日(gmin, 认反抽=False):
    out = {}
    for d in range(nD):
        if not (spy_gap[d] <= -gmin) or not np.isfinite(spy_gap[d]): continue
        for k in range(1, 5):
            c1 = spyC[d, k] < spyL0[d]; c2 = spyH[d, k] < spyV[d, k]
            c3 = (spyH[d, k] > spyC[d, k - 1]) if 认反抽 else True
            if c1 and c2 and c3: out[d] = k; break
    return out


for gmin in (0.0025, 0.005, 0.01):
    for 认反抽 in (False, True):
        kd = 触发日(gmin, 认反抽)
        for topN in (50, 100, 200):
            s, d, k, E, S = 做空(gmin, topN, kd)
            X, how = K.出场(D, s, d, k, E, S, 方向=-1); r = K.R倍(E, S, X, 方向=-1)
            ok = np.isfinite(r) & (S > E * 1.001); s, d, k, E, S, X, r, how = s[ok], d[ok], k[ok], E[ok], S[ok], X[ok], r[ok], how[ok]
            rs_, rd_, rk_, RE, RS = 做空(gmin, topN, kd, 随机=True, seed=1)
            RX, _ = K.出场(D, rs_, rd_, rk_, RE, RS, 方向=-1); rr = K.赚pct(RE, RX, 方向=-1); rr = rr[RS > RE * 1.001]
            名 = f"SPY低开≥{gmin*100:.2f}%{'·要有反抽' if 认反抽 else ''}·前{topN}只里挑"
            rank = np.zeros(len(r))
            记("4·日内做空", 名, r, p=K.赚pct(E, X, 方向=-1), extra=dict(触发天数=len(kd), 碰止损pct=round(float((how == 1).mean() * 100), 1) if len(how) else np.nan,
               风险占进场价中位pct=round(float(np.median((S - E) / E * 100)), 2) if len(E) else np.nan), 随机池=rr, 账=(d, r, rank))
            if gmin == 0.005 and not 认反抽 and topN == 100:
                逐笔.append(pd.DataFrame(dict(段=段名, 样="4做空", 票=D["syms"][s], 日=D["days"][d], 根=k, 进=E, 止=S, 出=X, R=r, 假=False)))
                # 不看大盘：没触发的日子，第 2 根（11:30–12:30）收盘照样按弱龙头规则空
                kd2 = {dd_: 2 for dd_ in range(30, nD) if dd_ not in kd}
                s2, d2, k2, E2, S2 = 做空(0, topN, kd2)
                X2, _ = K.出场(D, s2, d2, k2, E2, S2, 方向=-1); okk = S2 > E2 * 1.001; r2 = K.R倍(E2, S2, X2, 方向=-1)[okk]
                记("4·日内做空", "对照：不看大盘，没触发的日子照样空弱龙头（前100只、11:30-12:30收盘进）", r2, p=K.赚pct(E2, X2, 方向=-1)[okk])
                for Kx in (0.8, 1.0, 1.2):
                    X3, how3 = K.出场(D, s, d, k, E, S, 方向=-1, K挪=Kx); r3 = K.R倍(E, S, X3, 方向=-1)
                    记("3·挪成本·日内·用在做空单上", f"到{Kx}倍风险挪成本（对照是上面「SPY低开≥0.50%·前100只」不挪）", r3, p=K.赚pct(E, X3, 方向=-1), extra=
                       dict(打回成本走的pct=round(float((how3 == 2).mean() * 100), 1)), 账=(d, r3, rank))

pd.DataFrame(rows).to_csv(os.path.join(OUT, f"小时线_汇总_{段}.csv"), index=False, encoding="utf-8-sig")
pd.concat(逐笔).to_parquet(os.path.join(OUT, f"小时线_逐笔_{段}.parquet"))
# 分年：午盘按钟点、ORB 默认、做空默认
z = pd.concat(逐笔); z["年"] = pd.to_datetime(z.日).dt.year
z["组"] = np.where(z.样 == "1午盘", "1午盘·" + z.根.map(钟点), z.样)
fy = z.groupby(["组", "年"]).R.agg(笔数="size", 每笔平均R="mean", 胜率=lambda x: (x > 0).mean() * 100).round(3).reset_index()
fy.to_csv(os.path.join(OUT, f"小时线_分年_{段}.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0), flush=True)
