# -*- coding: utf-8 -*-
"""预备-盯盘 · 四样在 5 分钟 / 15 分钟线上重验，2016–2021 六年（2026-12-10）。用法：python3 跑盘中线_1210.py 5|15
数据：market_ext_1105/盘中线_2016_2021_1209（数据-1 12-09 交，《922》）。5 分钟 = 每年成交额前 100 并起来的 ~200 只；15 分钟 = 前 300 并起来的 ~500 只；加 SPY、QQQ 等 ETF。
口径：当时的代码按《取数名单_研究库代码对当时代码》换成研究库代码；价格每天乘一个系数，折到 1 小时线（盯盘_二.npz）的口径
  （系数 = 那天 1 小时线收盘 ÷ 这份数据的收盘），这样 REST、flat 两段和拆股都对齐；量反着除。前一天最高、日线向上、前 20 天成交额全用 1 小时线那份。
  某根缺（那几分钟没成交）用前一根收盘补、量记 0；第一根或最后一根缺的那天不要。TQQQ、SOXL、SOXX 1 小时线里没有，不用。
「能做」再加一条当天的：前 20 天成交额在这份名单里排前 100（5 分钟）/ 前 300（15 分钟），名单是按年挑的，这条让它按天来。
其余规则和《1162》15 分钟那份一样，只是时间按原话切：午盘静默 11:30–14:00 / 11:00–14:30 / 12:00–13:30；开盘区间 15 / 30 / 45 分钟，区间走完到 11:30 之间第一根收盘站上进；
做空：开盘 30 分钟以后、14:30 以前第一根「SPY 收盘跌破开盘 30 分钟低点、这根最高没碰到当天均价」，均价用这份数据算。
"""
import os, sys, importlib, time, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209"); t0 = time.time(); 成本 = K.成本
BAR = int(sys.argv[1]); NB = 390 // BAR; PER = 30 // BAR
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
Dh = K.读("二"); hm = {s: i for i, s in enumerate(Dh["syms"])}; hd = {d: i for i, d in enumerate(Dh["days"])}
对照 = pd.read_csv(os.path.join(HERE, "取数名单_研究库代码对当时代码_2016到2021_1209.csv"))
周期名 = "五分钟" if BAR == 5 else "十五分钟"
L_ = []
for f in sorted(glob.glob(os.path.join(ROOT, f"market_ext_1105/盘中线_2016_2021_1209/{周期名}_20*.parquet"))):
    x = pd.read_parquet(f, columns=["date", "ticker", "open", "high", "low", "close", "volume", "time_et"])
    x["年"] = x.date.str[:4].astype(int)
    m = x.merge(对照, left_on="ticker", right_on="source_ticker", how="left")
    m = m[m.symbol.notna() & (m.年 >= m.起) & (m.年 <= m.止) | (m.symbol.isna() & m.ticker.isin(Dh["syms"]))]
    m["symbol"] = m.symbol.fillna(m.ticker)
    m = m[m.symbol.isin(Dh["syms"])]
    m["k"] = ((m.time_et.str[:2].astype(int) * 60 + m.time_et.str[3:5].astype(int)) - 570) // BAR
    L_.append(m[["symbol", "date", "k", "open", "high", "low", "close", "volume"]]); print(os.path.basename(f), len(m), round(time.time() - t0), flush=True)
X = pd.concat(L_, ignore_index=True); del L_
X = X[(X.k >= 0) & (X.k < NB)].drop_duplicates(["symbol", "date", "k"])
syms = np.array(sorted(X.symbol.unique())); days = np.array(sorted(X.date.unique()), dtype="datetime64[D]")
si = np.searchsorted(syms, X.symbol.to_numpy()); di = np.searchsorted(days, X.date.to_numpy().astype("datetime64[D]"))
A = np.full((len(syms), len(days), NB, 5), np.nan, np.float32)
A[si, di, X.k.to_numpy()] = X[["open", "high", "low", "close", "volume"]].to_numpy(np.float32); del X
# 补缺的根：用前一根收盘补，量 0
for j in range(1, NB):
    miss = ~np.isfinite(A[:, :, j, 3]) & np.isfinite(A[:, :, j - 1, 3])
    for c in range(4): A[:, :, j, c] = np.where(miss, A[:, :, j - 1, 3], A[:, :, j, c])
    A[:, :, j, 4] = np.where(miss, 0, A[:, :, j, 4])
# 折到 1 小时线口径
f_ = np.full((len(syms), len(days)), np.nan, np.float32)
dix = np.array([hd.get(d, -1) for d in days])
for i, s in enumerate(syms):
    j = hm[s]; ok = dix >= 0
    f_[i, ok] = Dh["dC"][j, dix[ok]] / A[i, ok, -1, 3]
bad = ~np.isfinite(f_) | (f_ <= 0)
print("能对上 1 小时线收盘的票·天", int((~bad).sum()), "对不上（半日、缺数）", int(bad.sum()), "系数中位", float(np.nanmedian(f_)), flush=True)
A[bad] = np.nan
for c in range(4): A[:, :, :, c] *= f_[:, :, None]
A[:, :, :, 4] /= f_[:, :, None]
print("读好", A.shape, round(A.nbytes / 1e9, 2), "GB", round(time.time() - t0), flush=True)


# 日线：1 小时线拼的（2015 起）
Dh = K.读("二"); hm = {s: i for i, s in enumerate(Dh["syms"])}; hd = {d: i for i, d in enumerate(Dh["days"])}


def 日线特征(A, syms, days):
    """返回 dict：前高、日线向上、前20天成交额、跳空、全（26 根都在）。能用小时线拼的就用，不能的用 15 分钟自己拼。"""
    nS, nD = A.shape[:2]; 全 = np.isfinite(A[..., 3]).all(2) & np.isfinite(A[..., 0]).all(2)
    out = {k: np.full((nS, nD), np.nan) for k in ("前高", "前收", "前20天成交额")}; up = np.zeros((nS, nD), bool)
    own_dC = np.where(全, A[:, :, -1, 3], np.nan); own_dH = np.where(全, np.nanmax(A[..., 1], 2), np.nan)
    for i, s in enumerate(syms):
        if True:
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
    dv = np.where(out["能做"], out["前20天成交额"], np.nan); rk = (-np.nan_to_num(dv, nan=-1)).argsort(0).argsort(0)
    out["能做"] &= rk < (100 if BAR == 5 else 300)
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
    m["样本"] = "2016–2021 六年，一个窗口（大涨行情，含 2018 年底、2020 年 3 月两次急跌）"
    if d is not None and len(d):
        yy = days[d].astype("datetime64[Y]").astype(int) + 1970; pp = p[np.isfinite(r)] if len(p) == len(r) else p
        yy = yy[np.isfinite(r)] if len(yy) == len(r) else yy
        m["分年每笔赚pct"] = " ".join(f"{y}:{np.nanmean(pp[yy == y]):+.3f}({int((yy == y).sum())})" for y in np.unique(yy))
    rows.append(m); print({k: m.get(k) for k in ("组", "样", "档", "笔数", "胜率pct", "每笔平均R", "每笔平均赚pct", "不扣成本每笔赚pct", "每笔赚pct排在随机第几分位")}, flush=True)


def 钟(k): m = 570 + BAR * k; return f"{m // 60:02d}:{m % 60:02d}"


ETFS = ["SPY", "QQQ", "IWM", "DIA", "SMH", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
isE = np.isin(syms, ETFS); A_all, syms_all = A, syms
G1, s1, d1 = A_all[isE], syms_all[isE], days
for 组, A, syms, days in ((f"ETF组·{int(isE.sum())}只·2016-2021", A_all[isE], syms_all[isE], days), (f"个股组·{周期名}名单·2016-2021", A_all[~isE], syms_all[~isE], days)):
    F = 日线特征(A, syms, days); nS, nD = A.shape[:2]
    O, H, L, C, V = (A[..., i] for i in range(5))
    能做 = F["能做"] if 组.startswith("个股") else (F["全"] & np.isfinite(F["前高"]) & np.isfinite(F["前收"]))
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
        for h0 in range(0, NB - 1, PER):
            kk = (k >= h0) & (k < h0 + PER)
            rk = h0 + g.integers(0, PER, len(rs)); rk = np.minimum(rk, NB - 2)
            RE = C[rs, rd, rk]; RS = runL[rs, rd, rk]; o2 = np.isfinite(RE) & ((RE - RS) / RE > 0.001)
            RX, _ = 出场(A, rs[o2], rd[o2], rk[o2], RE[o2], RS[o2]); rp = K.赚pct(RE[o2], RX)
            if kk.sum():
                记(组, "1·午盘不追·按钟点", f"{趋名}·突破出在 {钟(h0)}-{钟(h0 + PER)}", E[kk], S[kk], X[kk], extra=dict(假突破pct=round(float(假[kk].mean() * 100), 1)), 随机p=rp, d=d[kk])
        st_ = 570 + BAR * k
        for 档名, a, b in (("不加（全天都追）", 0, 0), ("默认 静默11:30-14:00", 690, 840), ("偏紧 静默11:00-14:30", 660, 870), ("偏松 静默12:00-13:30", 720, 810)):
            keep = ~((st_ >= a) & (st_ < b))
            记(组, "1·午盘不追·加和不加", f"{趋名}·{档名}", E[keep], S[keep], X[keep], d=d[keep])
        if 趋名 == "日线向上":
            for Kx in (None, 0.8, 1.0, 1.2):
                X2, how = 出场(A, s, d, k, E, S, K挪=Kx)
                记(组, "3·挪成本·用在第一次突破单上", "不挪" if Kx is None else f"到{Kx}倍挪成本", E, S, X2, extra=dict(打回成本走的pct=round(float((how == 2).mean() * 100), 1)))
    # ---------- 2 开盘区间突破 ----------
    for Mm in (15, 30, 45):
        nb = Mm // BAR
        ORH = np.max(H[:, :, :nb], 2); ORL = np.min(L[:, :, :nb], 2); ORM = (ORH + ORL) / 2
        vOR = np.sum(V[:, :, :nb], 2); vavg = np.full_like(vOR, np.nan)
        vavg[:, 1:] = pd.DataFrame(vOR.T).rolling(20, min_periods=15).mean().to_numpy().T[:, :-1]
        量比 = vOR / vavg
        last_k = (690 - 570) // BAR - 1          # 11:30 前最后一根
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
        del runH, runL, lvl, brk, first
        tp = (H + L + C) / 3; vwap = np.nancumsum(tp * V, 2) / np.nancumsum(V, 2)
        SA = G1[isy]; stp = (SA[:, :, 1] + SA[:, :, 2] + SA[:, :, 3]) / 3; svw = np.nancumsum(stp * SA[:, :, 4], 1) / np.nancumsum(SA[:, :, 4], 1)
        dollar = np.where(能做, F["前20天成交额"], np.nan)
        for gmin in (0.0025, 0.005, 0.01):
            trig = {}
            for di_, dd in enumerate(days):
                j = dmap.get(dd)
                if j is None or not (Fs["跳空"][isy, j] <= -gmin): continue
                orl = np.min(SA[j, :PER, 2])
                for kk in range(PER, (870 - 570) // BAR):
                    if SA[j, kk, 3] < orl and SA[j, kk, 1] < svw[j, kk]: trig[di_] = (kk, j); break
            for topN in (50, 100, 200):
                ss, ddl, kl, rss = [], [], [], []
                g = np.random.default_rng(5)
                for di_, (kk, j) in trig.items():
                    col = dollar[:, di_]; order = np.argsort(-np.nan_to_num(col, nan=-1)); pool = order[:topN]; pool = pool[np.isfinite(col[pool])]
                    orl_s = np.min(L[pool, di_, :PER], 1)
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

pd.DataFrame(rows).to_csv(os.path.join(OUT, f"盘中线{BAR}分钟_汇总_1210.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0))
