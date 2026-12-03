# -*- coding: utf-8 -*-
"""《960》=《817》：四样工具只在 Gemini 说的「适用条件」里再验一遍（丁 · 2026-12-03）

单子：《953》~《959》那批等回踩单（补全池子含退市，老规矩止损、出场）。每样工具算一个「好处」，在「适用」和「不适用」两堆里各算一次：
  ① 支撑位打分（956，不含偷看的到位 K 线，满分 9）：好处 = 分 ≥6.5 的每笔 % − 分 <6.5 的每笔 %。
     适用 = 大盘顺风（成交额前 500 只站上 50 日线 ≥50%）且这只票在 200 日线上；不适用 = 票在 200 日线下。（财报前 3 天那条没有数，没做）
  ② 回撤 0.382 / 0.618（956 的之字转向）：好处 = 回撤 ≤0.382 的每笔 % − 回撤 >0.618 的每笔 %。
     适用 = 前一波涨幅 ≥25% 且回调缩量（回调那段日均量 < 上涨那段日均量）；不适用 = 前一波涨幅 <15%。
  ③ 浮盈后跟均线：老规矩前半程不动，浮盈 2.5 倍风险以后收盘破线第二天走；稳的跟 50 日线、标准的跟 EMA20、妖的跟 EMA10。
     好处 = 同一单「跟线」减「老规矩」的每笔 %（一一配对）。适用 = 明确的牛市（标普在 200 日线上、200 日线比 20 天前高、且不在横盘）；
     不适用 = 横盘（标普 40 天涨跌在 ±4% 内、且宽度 40%~60%）。
  ④ 被止损后再进：初始止损被打掉后 2 天内收盘站回进场价，第二天开盘再买一次（止损 = 扫掉那段最低 − 0.5 ATR，2.5 ATR / 9% 上限，出场老规矩）。
     好处 = 再进那单的每笔 %。适用 = 强牛市（同 ③ 的牛市）、第 1 个平台（站上 200 日线以后这只票第 1 次突破）、
     被扫那天缩量（< 前 50 天均量）、站回那天放量（> 前 50 天均量）；不适用 = 其余。
验收（任务板 12-03 15:40）：每格每段 ≥50 笔；适用条件里的好处要明显大过不适用的；两段同方向；门槛挪两成不塌；
  随机对照：把「适用 / 不适用」的标签在同一段的单子里打乱 2,000 次，看「适用好处 − 不适用好处」排在第几分位（这批 8 样一起测，要 ≥99 分位才算有统计，95~98 记「有苗头」）。
用法：python3 适用条件重验_1203.py
"""
import os, sys, importlib, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out10"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); G = importlib.import_module("出场Gemini_1202"); B = G.B; H7 = importlib.import_module("后半程和乘数_1202"); S6 = importlib.import_module("支撑打分和回撤深度_1202")
rng = np.random.default_rng(960)


def 好处_分组(P, 好, 坏):
    return (np.nanmean(P[好]) - np.nanmean(P[坏])) if 好.sum() and 坏.sum() else np.nan


def 随机分位(fn, 适, 不适, n=2000):
    """fn(mask) → 好处。实际差 = fn(适) − fn(不适)；把 适/不适 两堆合起来随机重分（保持两堆大小），看实际差排第几。"""
    real = fn(适) - fn(不适); pool = np.flatnonzero(适 | 不适); na = int(适.sum()); xs = []
    for _ in range(n):
        p = rng.permutation(pool); a = np.zeros_like(适); b = np.zeros_like(适); a[p[:na]] = True; b[p[na:]] = True
        x = fn(a) - fn(b)
        if np.isfinite(x): xs.append(x)
    xs = np.array(xs); return real, round(float((xs < real).mean() * 100), 1)


if __name__ == "__main__":
    行 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "idx", "宽度500")}
        V = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float); O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]
        idx = pd.to_datetime(数["idx"]); 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); cd = pd.read_parquet(os.path.join(HERE, f"条件_{段}.parquet")).reset_index(drop=True)
        Q, 再, ED, EF, EP, RPS, A0, JJ, _ = G.造单(数, ev, "老规矩", "老", 0); R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(len(Q), bool)); N = len(Q)
        k = ED[:, 0]; km = k - 1; c_ = cd.iloc[Q].reset_index(drop=True); E = EP[:, 0]
        # 大盘
        spy = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(HERE)), "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"].reindex(idx).ffill()
        s200 = spy.rolling(200).mean(); 牛 = ((spy > s200) & (s200 > s200.shift(20))).to_numpy(); r40 = spy.pct_change(40).to_numpy(); 宽 = 数["宽度500"]
        横 = (np.abs(r40) <= 0.04) & (宽 >= 0.4) & (宽 <= 0.6); 牛 = 牛 & ~横; 顺风 = 宽 >= 0.5
        ma200 = pd.DataFrame(C).rolling(200, min_periods=200).mean().to_numpy()
        # ① 支撑打分（读 956 逐笔）
        s6 = pd.read_csv(os.path.join(HERE, "out6/每一单的分.csv")); s6 = s6[s6.段 == 段名].reset_index(drop=True); assert len(s6) == N
        分 = s6.不含到位K线.to_numpy(); 票上200 = C[km, JJ] > ma200[km, JJ]
        for 门槛 in (6.5, 5.2, 7.8):
            适 = 顺风[km] & 票上200; 不适 = ~票上200
            fn = lambda m, g=门槛: 好处_分组(P, m & (分 >= g), m & (分 < g))
            real, pc = 随机分位(fn, 适, 不适)
            行.append(dict(段=段名, 工具="①支撑位打分", 门槛=f"分≥{门槛}", 适用笔数=int(适.sum()), 适用里好的笔数=int((适 & (分 >= 门槛)).sum()), 不适用笔数=int(不适.sum()),
                          不适用里好的笔数=int((不适 & (分 >= 门槛)).sum()), 适用里好处=round(fn(适), 2), 不适用里好处=round(fn(不适), 2), 全部好处=round(fn(np.ones(N, bool)), 2),
                          适用减不适用=round(real, 2), 随机分位=pc))
        # ② 回撤深度：之字转向重算前一波（起点低、高）
        A20 = pd.DataFrame(np.fmax(H - L, np.fmax(np.abs(H - np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]])), np.abs(L - np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]]))))).rolling(20, min_periods=20).mean().to_numpy()
        lo0 = np.full(N, np.nan); hi0 = np.full(N, np.nan); 缩 = np.zeros(N, bool); 回比 = s6.回撤比.to_numpy()
        cache = {}
        for i in range(N):
            j = int(JJ[i])
            if j not in cache:
                a_ = np.full(C.shape[0], np.nan); b_ = np.full(C.shape[0], np.nan); S6.之字(H, L, C, A20, j, a_, b_); cache[j] = (a_, b_)
            a_, b_ = cache[j]; l0 = a_[km[i]]; h1 = b_[km[i]]; lo0[i] = l0; hi0[i] = h1
            if np.isfinite(l0) and np.isfinite(h1):
                win = np.arange(max(0, km[i] - 400), km[i] + 1)
                ph = win[np.flatnonzero(H[win, j] == h1)]; pl = win[np.flatnonzero(L[win, j] == l0)]
                if len(ph) and len(pl):
                    ph = ph[-1]; pl = pl[pl <= ph]
                    if len(pl):
                        pl = pl[-1]; up = np.nanmean(V[pl:ph + 1, j]); dn = np.nanmean(V[ph + 1:k[i], j]) if k[i] > ph + 1 else np.nan
                        缩[i] = np.isfinite(dn) and dn < up
        涨幅 = hi0 / lo0 - 1
        for 大, 小 in ((0.25, 0.15), (0.20, 0.12), (0.30, 0.18)):
            适 = (涨幅 >= 大) & 缩; 不适 = 涨幅 < 小
            fn = lambda m: 好处_分组(P, m & (回比 <= 0.382), m & (回比 > 0.618))
            real, pc = 随机分位(fn, 适, 不适)
            行.append(dict(段=段名, 工具="②回撤0.382/0.618", 门槛=f"前一波≥{int(大*100)}%且缩量 / <{int(小*100)}%", 适用笔数=int(适.sum()), 适用里好的笔数=int((适 & (回比 <= 0.382)).sum()),
                          不适用笔数=int(不适.sum()), 不适用里好的笔数=int((不适 & (回比 <= 0.382)).sum()), 适用里好处=round(fn(适), 2), 不适用里好处=round(fn(不适), 2),
                          全部好处=round(fn(np.ones(N, bool)), 2), 适用减不适用=round(real, 2), 随机分位=pc))
        # ③ 浮盈后跟均线（按股性挑线），和老规矩逐笔配对
        Cs = pd.DataFrame(C); 线 = {"稳的": Cs.rolling(50, min_periods=50).mean().to_numpy(), "标准的": Cs.ewm(span=20, adjust=False, min_periods=20).mean().to_numpy(),
                                  "妖的": Cs.ewm(span=10, adjust=False, min_periods=10).mean().to_numpy()}; del Cs
        类 = c_.类别.to_numpy()
        for actR in (2.5, 2.0, 3.0):
            P2 = np.full(N, np.nan)
            for i in range(N):
                cl = 类[i] if 类[i] in 线 else "标准的"; ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
                H7.X出场(O, H, L, C, 线[cl], int(JJ[i]), int(k[i]), float(E[i]), float(E[i] - RPS[i]), 1.5, actR, ed, ef, ep)
                _, p_, _ = B.单笔(ed[None], ef[None], ep[None], np.array([RPS[i]]), np.array([True])); P2[i] = p_[0]
            dP = P2 - P
            适 = 牛[km]; 不适 = 横[km]; fn = lambda m: np.nanmean(dP[m]) if m.sum() else np.nan
            real, pc = 随机分位(fn, 适, 不适)
            行.append(dict(段=段名, 工具="③浮盈后跟均线（按股性挑线）", 门槛=f"浮盈{actR}R后", 适用笔数=int(适.sum()), 不适用笔数=int(不适.sum()),
                          适用里好处=round(fn(适), 2), 不适用里好处=round(fn(不适), 2), 全部好处=round(fn(np.ones(N, bool)), 2), 适用减不适用=round(real, 2), 随机分位=pc))
        # ④ 被止损后再进
        vm50 = pd.DataFrame(V).shift(1).rolling(50, min_periods=40).mean().to_numpy()
        # 第几个平台：站上 200 日线以后这只票第几次突破
        平台 = np.zeros(N, int); evt = ev.t.to_numpy(); evj = ev.j.to_numpy()
        for i in range(N):
            j = int(JJ[i]); t = int(evt[Q[i]]); below = np.flatnonzero(C[:t, j] < ma200[:t, j]); start = below[-1] + 1 if len(below) else 0
            平台[i] = int(((evj == j) & (evt >= start) & (evt < t)).sum()) + 1
        for 天, 量倍 in ((2, 1.0), (2, 0.8), (2, 1.2)):
            rr = []
            for i in range(N):
                n_ = int((ED[i] >= 0).sum())
                if not (n_ == 2 and EP[i, 1] <= E[i] - RPS[i] + 1e-9): continue
                s = int(ED[i, 1]); j = int(JJ[i])
                for d in range(s + 1, min(C.shape[0] - 1, s + 天 + 1)):
                    if np.isfinite(C[d, j]) and C[d, j] >= E[i]:
                        E2 = O[d + 1, j]; a2 = 数["ATR"][d, j]
                        if not np.isfinite(E2): break
                        S2 = np.nanmin(L[k[i]:d + 1, j]) - 0.5 * a2
                        if not (E2 - S2 > 0) or E2 - S2 > 2.5 * a2 or E2 - S2 > 0.09 * E2: break
                        ed, ef, ep = G.出一单(数, "老规矩", j, d + 1, E2, S2); _, p_, _ = B.单笔(ed[None], ef[None], ep[None], np.array([E2 - S2]), np.array([True]))
                        适 = 牛[d] and 平台[i] == 1 and (V[s, j] < 量倍 * vm50[s, j]) and (V[d, j] > 量倍 * vm50[d, j])
                        rr.append((p_[0], 适)); break
            rr = np.array(rr, dtype=float) if rr else np.zeros((0, 2)); Pr = rr[:, 0]; 适 = rr[:, 1] > 0; 不适 = ~适
            fn = lambda m: np.nanmean(Pr[m]) if m.sum() else np.nan
            real, pc = 随机分位(fn, 适, 不适) if 适.sum() and 不适.sum() else (np.nan, np.nan)
            行.append(dict(段=段名, 工具="④被止损后再进", 门槛=f"{天}天内站回、量×{量倍}", 适用笔数=int(适.sum()), 不适用笔数=int(不适.sum()), 适用里好处=round(fn(适), 2),
                          不适用里好处=round(fn(不适), 2), 全部好处=round(fn(np.ones(len(Pr), bool)), 2), 适用减不适用=round(real, 2) if np.isfinite(real) else np.nan, 随机分位=pc))
        print(段, "done", flush=True)
    T = pd.DataFrame(行); T["每格够50笔"] = np.where((T.适用笔数 >= 50) & (T.不适用笔数 >= 50), "", "⚠")
    T.to_csv(os.path.join(OUT, "适用条件重验.csv"), index=False, encoding="utf-8-sig"); print(T.to_string())
