# -*- coding: utf-8 -*-
"""预备-盯盘 · 四样在 15 分钟线上验，按 Gemini 原话的时间切（2026-12-09）。用法：python3 跑十五分钟_1209.py

数据（只开 2020、2021 两个文件，2022 起一行不读）：
  ETF 组 = 十五分钟线_1120/第一组：SPY、QQQ、SOXX、TQQQ、SOXL、KORU，2020-01 ~ 2021-12（两年）
  个股组 = 十五分钟线_1120/第二组：最活跃 200 只，只有 2021 年（一年）
  日线向上、前一天最高、前 20 天成交额：个股和 SPY/QQQ 用 盯盘_二.npz（1 小时线拼的日线，2015 起，够长）；另外 4 只 ETF 用 15 分钟线自己拼（2020 年头 50 天算不出，不做）。
  一天 26 根（09:30 … 15:45 起），不满 26 根的日子（半日交易日、缺数）整天不要。
1 午盘不追：当天第一次「15 分钟收盘站上 max(前一天最高, 当天前面最高)」；静默 默认 11:30–14:00、偏紧 11:00–14:30、偏松 12:00–13:30（突破那根的起点落在窗口里就不追）。
2 开盘区间突破：区间 15 / 30 / 45 分钟；区间走完到 11:30 之间第一根收盘站上区间高点进；止损 区间中点 / 区间低点；拿到收盘（16:00，Gemini 说 15:55，差 5 分钟）。
  条件：日线向上；区间里的量 ≥ 前 20 天同一段均量的 1.2 / 1.5 / 2.0 倍。
3 挪成本：到 0.8 / 1.0 / 1.2 倍风险，下一根起止损挪到进场价。
4 日内做空（只有个股组 2021 年能做）：SPY 低开 ≥ 0.25% / 0.5% / 1.0%；开盘 30 分钟以后、14:30 以前，第一根「SPY 收盘跌破开盘 30 分钟低点、这根最高没碰到当天均价」；
  在 200 只里按前 20 天成交额挑前 50 / 100 / 200 只，选收在自己开盘 30 分钟低点和均价下方、比 SPY 弱得最多的 5 只；止损 = 当天到那根的最高；收盘平。
"""
import os, sys, importlib, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209"); t0 = time.time(); 成本 = K.成本
M = os.path.join(ROOT, "market_ext_1105/十五分钟线_1120")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
NB = 26


def 读组(files):
    L = []
    for f in files:
        x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"])
        x = x[x.session == "regular"]
        t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York")
        L.append(pd.DataFrame({"s": x.symbol.to_numpy(), "d": t.dt.tz_localize(None).dt.normalize().to_numpy(), "k": (((t.dt.hour * 60 + t.dt.minute) - 570) // 15).to_numpy(),
                               "o": x.open_adj.to_numpy(float), "h": x.high_adj.to_numpy(float), "l": x.low_adj.to_numpy(float), "c": x.close_adj.to_numpy(float), "v": x.volume_adj.to_numpy(float)}))
    X = pd.concat(L, ignore_index=True)
    X = X[(X.d <= "2021-12-31") & (X.k >= 0) & (X.k < NB)].drop_duplicates(["s", "d", "k"])
    syms = np.array(sorted(X.s.unique())); days = np.array(sorted(X.d.unique()), dtype="datetime64[D]")
    si = np.searchsorted(syms, X.s.to_numpy()); di = np.searchsorted(days, X.d.to_numpy().astype("datetime64[D]"))
    A = np.full((len(syms), len(days), NB, 5), np.nan)
    A[si, di, X.k.to_numpy()] = X[["o", "h", "l", "c", "v"]].to_numpy()
    return A, syms, days


G1, s1, d1 = 读组([f"{M}/第一组_6只ETF_2020_2026/2020.parquet", f"{M}/第一组_6只ETF_2020_2026/2021.parquet"])
G2, s2, d2 = 读组([f"{M}/第二组_最活跃200只_2021_2025/2021.parquet"])
print("ETF 组", G1.shape, "个股组", G2.shape, round(time.time() - t0), flush=True)
# 日线：1 小时线拼的（2015 起）
Dh = K.读("二"); hm = {s: i for i, s in enumerate(Dh["syms"])}; hd = {d: i for i, d in enumerate(Dh["days"])}


def 日线特征(A, syms, days):
    """返回 dict：前高、日线向上、前20天成交额、跳空、全（26 根都在）。能用小时线拼的就用，不能的用 15 分钟自己拼。"""
    nS, nD = A.shape[:2]; 全 = np.isfinite(A[..., 3]).all(2) & np.isfinite(A[..., 0]).all(2)
    out = {k: np.full((nS, nD), np.nan) for k in ("前高", "前收", "前20天成交额")}; up = np.zeros((nS, nD), bool)
    own_dC = np.where(全, A[:, :, -1, 3], np.nan); own_dH = np.where(全, np.nanmax(A[..., 1], 2), np.nan)
    for i, s in enumerate(syms):
        if s in hm:
            j = hm[s]; idx = np.array([hd.get(d, -1) for d in days])
            m = idx >= 0
            out["前高"][i, m] = Dh["前高"][j, idx[m]]; out["前收"][i, m] = Dh["前收"][j, idx[m]]
            out["前20天成交额"][i, m] = Dh["前20天成交额"][j, idx[m]]; up[i, m] = Dh["日线向上"][j, idx[m]]
        else:
            c = pd.Series(own_dC[i]); sma = c.rolling(50, min_periods=40).mean()
            out["前高"][i, 1:] = own_dH[i, :-1]; out["前收"][i, 1:] = own_dC[i, :-1]
            u = (c > sma) & (sma > sma.shift(10)); up[i, 1:] = u.to_numpy()[:-1]
            out["前20天成交额"][i, 1:] = pd.Series(own_dC[i] * np.nansum(A[i, :, :, 4], 1)).rolling(20, min_periods=15).mean().to_numpy()[:-1]
    out["日线向上"] = up; out["全"] = 全
    out["跳空"] = A[:, :, 0, 0] / out["前收"] - 1
    out["能做"] = 全 & (out["前收"] >= 5) & (out["前20天成交额"] >= 1e7) & (np.abs(out["跳空"]) < 0.3)
    return out


def 出场(A, s, d, k, E, S, 方向=1, K挪=None):
    O = A[s, d, :, 0]; H = A[s, d, :, 1]; L = A[s, d, :, 2]; C = A[s, d, :, 3]
    n = len(s); px = C[:, -1].copy(); how = np.zeros(n, np.int8); done = np.zeros(n, bool); st = S.copy(); R = np.abs(E - S); 挪 = np.zeros(n, bool)
    for j in range(1, NB):
        act = (~done) & (j > k)
        hit = act & ((L[:, j] <= st) if 方向 == 1 else (H[:, j] >= st))
        p = np.minimum(O[:, j], st) if 方向 == 1 else np.maximum(O[:, j], st)
        px[hit] = p[hit]; how[hit] = np.where(挪[hit], 2, 1); done |= hit
        if K挪 is not None:
            up = act & ~done & ~挪 & ((H[:, j] >= E + K挪 * R) if 方向 == 1 else (L[:, j] <= E - K挪 * R))
            st[up] = E[up]; 挪 |= up
    return px, how


rows = []


def 记(组, 样, 档, E, S, X, 方向=1, extra=None, 随机p=None, d=None):
    r = K.R倍(E, S, X, 方向); p = K.赚pct(E, X, 方向)
    m = K.量(r, p); m.update(dict(组=组, 样=样, 档=档))
    if len(r): m["不扣成本每笔赚pct"] = round(float(np.nanmean(p + 成本 * (1 + X / E) * 100)), 3)
    if d is not None and len(d): m["涉及天数"] = int(len(np.unique(d)))
    if extra: m.update(extra)
    if 随机p is not None and m["笔数"]:
        q, med = K.分位(np.nanmean(p), 随机p, int(np.isfinite(r).sum())); m["随机每笔赚pct中位"] = med; m["每笔赚pct排在随机第几分位"] = q
    m["样本"] = "只有两年（2020–2021），不下结论" if 组.startswith("ETF") else "只有一年（2021），不下结论"
    rows.append(m); print({k: m.get(k) for k in ("组", "样", "档", "笔数", "胜率pct", "每笔平均R", "每笔平均赚pct", "不扣成本每笔赚pct", "每笔赚pct排在随机第几分位")}, flush=True)


def 钟(k): m = 570 + 15 * k; return f"{m // 60:02d}:{m % 60:02d}"


for 组, A, syms, days in (("ETF组·6只·2020-2021", G1, s1, d1), ("个股组·最活跃200只·2021", G2, s2, d2)):
    F = 日线特征(A, syms, days); nS, nD = A.shape[:2]
    O, H, L, C, V = (A[..., i] for i in range(5))
    能做 = F["能做"] if 组.startswith("个股") else (F["全"] & np.isfinite(F["前高"]))
    # ---------- 1 午盘不追 ----------
    runH = np.maximum.accumulate(np.nan_to_num(H, nan=-1), 2); runL = np.minimum.accumulate(np.nan_to_num(L, nan=1e18), 2)
    lvl = np.empty_like(C); lvl[:, :, 0] = F["前高"]; lvl[:, :, 1:] = np.fmax(F["前高"][:, :, None], runH[:, :, :-1])
    brk = C > lvl; first = brk & (np.cumsum(brk, 2) == 1); first[:, :, -1] = False
    for 趋名, 趋 in (("日线向上", F["日线向上"]), ("不看日线", np.ones((nS, nD), bool))):
        s, d, k = np.nonzero(first & (能做 & 趋)[:, :, None])
        E = C[s, d, k]; S = runL[s, d, k]; ok = (E - S) / E > 0.001; s, d, k, E, S = s[ok], d[ok], k[ok], E[ok], S[ok]
        X, _ = 出场(A, s, d, k, E, S); 假 = C[s, d, -1] < lvl[s, d, k]
        # 随机：同样能做的票和天，在同一个半小时里随便一根买，止损 = 当天到那根的最低
        rs, rd = np.nonzero(能做 & 趋); g = np.random.default_rng(1)
        for h0 in range(0, NB - 1, 2):
            kk = np.isin(k, [h0, h0 + 1])
            rk = h0 + g.integers(0, 2, len(rs)); rk = np.minimum(rk, NB - 2)
            RE = C[rs, rd, rk]; RS = runL[rs, rd, rk]; o2 = np.isfinite(RE) & ((RE - RS) / RE > 0.001)
            RX, _ = 出场(A, rs[o2], rd[o2], rk[o2], RE[o2], RS[o2]); rp = K.赚pct(RE[o2], RX)
            if kk.sum():
                记(组, "1·午盘不追·按钟点", f"{趋名}·突破出在 {钟(h0)}-{钟(h0 + 2)}", E[kk], S[kk], X[kk], extra=dict(假突破pct=round(float(假[kk].mean() * 100), 1)), 随机p=rp, d=d[kk])
        st_ = 570 + 15 * k
        for 档名, a, b in (("不加（全天都追）", 0, 0), ("默认 静默11:30-14:00", 690, 840), ("偏紧 静默11:00-14:30", 660, 870), ("偏松 静默12:00-13:30", 720, 810)):
            keep = ~((st_ >= a) & (st_ < b))
            记(组, "1·午盘不追·加和不加", f"{趋名}·{档名}", E[keep], S[keep], X[keep], d=d[keep])
        if 趋名 == "日线向上":
            for Kx in (None, 0.8, 1.0, 1.2):
                X2, how = 出场(A, s, d, k, E, S, K挪=Kx)
                记(组, "3·挪成本·用在第一次突破单上", "不挪" if Kx is None else f"到{Kx}倍挪成本", E, S, X2, extra=dict(打回成本走的pct=round(float((how == 2).mean() * 100), 1)))
    # ---------- 2 开盘区间突破 ----------
    for Mm in (15, 30, 45):
        nb = Mm // 15
        ORH = np.max(H[:, :, :nb], 2); ORL = np.min(L[:, :, :nb], 2); ORM = (ORH + ORL) / 2
        vOR = np.sum(V[:, :, :nb], 2); vavg = np.full_like(vOR, np.nan)
        vavg[:, 1:] = pd.DataFrame(vOR.T).rolling(20, min_periods=15).mean().to_numpy().T[:, :-1]
        量比 = vOR / vavg
        last_k = (690 - 570) // 15 - 1          # 11:15 那根是 11:30 前最后一根
        b2 = (C > ORH[:, :, None]); b2[:, :, :nb] = False; b2[:, :, last_k + 1:] = False
        f2 = b2 & (np.cumsum(b2, 2) == 1)
        for 名, cond in (("不加", 能做), ("只看日线向上", 能做 & F["日线向上"]), ("日线向上+量≥1.2倍", 能做 & F["日线向上"] & (量比 >= 1.2)),
                        ("日线向上+量≥1.5倍（Gemini默认）", 能做 & F["日线向上"] & (量比 >= 1.5)), ("日线向上+量≥2.0倍", 能做 & F["日线向上"] & (量比 >= 2.0))):
            for 止名, SS in (("止损区间中点", ORM), ("止损区间低点", ORL)):
                s, d, k = np.nonzero(f2 & cond[:, :, None]); E = C[s, d, k]; S = SS[s, d]; ok = (E - S) / E > 0.001
                s, d, k, E, S = s[ok], d[ok], k[ok], E[ok], S[ok]
                X, how = 出场(A, s, d, k, E, S)
                # 随机：同样条件的票和天，区间走完后第一根收盘就买（不管突没突破），止损距离从这批里抽
                rs, rd = np.nonzero(cond); g = np.random.default_rng(2)
                if len(E) and len(rs):
                    rk = np.full(len(rs), nb); RE = C[rs, rd, nb]; RS = RE * (1 - g.choice((E - S) / E, len(rs)))
                    o2 = np.isfinite(RE); RX, _ = 出场(A, rs[o2], rd[o2], rk[o2], RE[o2], RS[o2]); rp = K.赚pct(RE[o2], RX)
                else: rp = None
                记(组, f"2·开盘区间突破·区间{Mm}分钟", f"{名}·{止名}", E, S, X, extra=dict(碰止损pct=round(float((how == 1).mean() * 100), 1) if len(how) else np.nan), 随机p=rp, d=d)
                if Mm == 30 and 名.startswith("日线向上+量≥1.5") and 止名 == "止损区间中点":
                    for Kx in (0.8, 1.0, 1.2):
                        X2, how2 = 出场(A, s, d, k, E, S, K挪=Kx)
                        记(组, "3·挪成本·用在开盘30分钟区间突破单上", f"到{Kx}倍挪成本（对照=上一行不挪）", E, S, X2, extra=dict(打回成本走的pct=round(float((how2 == 2).mean() * 100), 1)))
    # ---------- 4 日内做空（个股组）----------
    if 组.startswith("个股"):
        isy = int(np.nonzero(s1 == "SPY")[0][0]); dmap = {d: i for i, d in enumerate(d1)}; Fs = 日线特征(G1, s1, d1)
        tp = (H + L + C) / 3; vwap = np.nancumsum(tp * V, 2) / np.nancumsum(V, 2)
        SA = G1[isy]; stp = (SA[:, :, 1] + SA[:, :, 2] + SA[:, :, 3]) / 3; svw = np.nancumsum(stp * SA[:, :, 4], 1) / np.nancumsum(SA[:, :, 4], 1)
        dollar = np.where(能做, F["前20天成交额"], np.nan)
        for gmin in (0.0025, 0.005, 0.01):
            trig = {}
            for di_, dd in enumerate(days):
                j = dmap.get(dd)
                if j is None or not (Fs["跳空"][isy, j] <= -gmin): continue
                orl = np.min(SA[j, :2, 2])
                for kk in range(2, (870 - 570) // 15):
                    if SA[j, kk, 3] < orl and SA[j, kk, 1] < svw[j, kk]: trig[di_] = (kk, j); break
            for topN in (50, 100, 200):
                ss, ddl, kl, rss = [], [], [], []
                g = np.random.default_rng(5)
                for di_, (kk, j) in trig.items():
                    col = dollar[:, di_]; order = np.argsort(-np.nan_to_num(col, nan=-1)); pool = order[:topN]; pool = pool[np.isfinite(col[pool])]
                    orl_s = np.min(L[pool, di_, :2], 1)
                    w = pool[(C[pool, di_, kk] < orl_s) & (C[pool, di_, kk] < vwap[pool, di_, kk])]
                    rel = C[w, di_, kk] / F["前收"][w, di_] - SA[j, kk, 3] / Fs["前收"][isy, j]
                    w = w[np.argsort(rel)][:5]; w = w[np.sort(rel)[:5] < 0] if len(w) else w
                    ss += list(w); ddl += [di_] * len(w); kl += [kk] * len(w)
                    if len(pool) >= 5: rss += [(p_, di_, kk) for p_ in g.choice(pool, 5, replace=False)]
                s = np.array(ss, int); d = np.array(ddl, int); k = np.array(kl, int)
                if len(s) == 0: 记(组, "4·日内做空", f"SPY低开≥{gmin*100:.2f}%·前{topN}只", np.zeros(0), np.zeros(0), np.zeros(0)); continue
                E = C[s, d, k]; S = np.array([np.max(H[a, b, :c + 1]) for a, b, c in zip(s, d, k)]); ok = S > E * 1.001
                s, d, k, E, S = s[ok], d[ok], k[ok], E[ok], S[ok]
                X, how = 出场(A, s, d, k, E, S, 方向=-1)
                R_ = np.array(rss); RE = C[R_[:, 0], R_[:, 1], R_[:, 2]]; RS = np.array([np.max(H[a, b, :c + 1]) for a, b, c in R_]); o2 = RS > RE * 1.001
                RX, _ = 出场(A, R_[o2, 0], R_[o2, 1], R_[o2, 2], RE[o2], RS[o2], 方向=-1); rp = K.赚pct(RE[o2], RX, -1)
                记(组, "4·日内做空", f"SPY低开≥{gmin*100:.2f}%·前{topN}只", E, S, X, 方向=-1, extra=dict(触发天数=len(trig)), 随机p=rp, d=d)
                if gmin == 0.005 and topN == 100:
                    for Kx in (0.8, 1.0, 1.2):
                        X2, how2 = 出场(A, s, d, k, E, S, 方向=-1, K挪=Kx)
                        记(组, "3·挪成本·用在做空单上", f"到{Kx}倍挪成本（对照=SPY低开≥0.50%·前100只）", E, S, X2, 方向=-1, extra=dict(打回成本走的pct=round(float((how2 == 2).mean() * 100), 1)))

pd.DataFrame(rows).to_csv(os.path.join(OUT, "十五分钟_汇总.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0))
