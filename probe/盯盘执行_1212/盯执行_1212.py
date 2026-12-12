# -*- coding: utf-8 -*-
"""预备-盯盘 · 《1042》第 2 件：同一份波段计划（默认做法），盯盘的人在执行上能不能做得更好 —— 盯-5 ~ 盯-9（2026-12-12）。

大白话：单子不换，就是默认做法在 2016–2021 出的那批（《685》《1181》的对照 1：强弱前两成的箱体突破 → 挂单等回踩 → 止损 = 成交那天最低 − 0.5 ATR
→ 到 1.5 倍风险平一半、剩下挪到成本 → 最多 120 天）。只换「怎么执行」，在 1 小时线（全部单子都有）和 15 分钟线（约一半单子有）上一根一根重走。

「现在的做法」在盘中线上的写法（每样都拿它当对照）：
  进场：挂限价单，某根最低碰到进场价就成交，价 = min(那根开盘, 进场价)（开盘就在下面 = 按开盘价成交）。突破那天收盘直接买的单子（没有回踩位）不受盘中执行影响。
  止损：成交那天收盘才定（那天最低 − 0.5 ATR），第二天起生效；某根最低碰到就走，价 = min(那根开盘, 止损)。
  目标：到 1.5 倍风险挂限价单卖一半，价 = max(那根开盘, 目标)；卖完止损挪到成本，下一根起生效。
  同一根里止损和目标都碰到：算先碰止损（偏保守，和日线账户一样）。最多拿 120 个交易日，到期按收盘走。成本：每次成交 5 个基点。
盯-5 进场：碰到进场价以后，等那根 1 小时线（或之后某根）收盘在进场价上方才进，按那根收盘价；20 天窗口里一直没收上去 = 错过。
盯-6 止损：A 现在 / B 收盘在止损下方才走，第二天开盘卖 / C 盘中跌破「止损 − k 个 ATR」才走（k = 0.25 / 0.5 / 0.75；Gemini 给的 0.5，相邻两档我们填）。挪到成本以后的止损同样办。
盯-7 时段：按成交落在哪个时段分三组（15 分钟线：开盘头 30 分钟 / 盘中 / 最后 30 分钟；1 小时线：头一根 09:30–10:30 / 盘中 / 最后半小时），看成交后 1、3、5 天收盘比进场价涨跌多少。
盯-8 跳空：
  进场位：开盘就低于进场价（挂单按开盘价成交）的 —— 追（现在）/ 不追，等价格回到进场价再按进场价买 / 放弃。
  止损位：开盘就低于止损的 —— 开盘就走（现在）/ 等 15、30、60 分钟（30 是任务单给的，15、60 我们填），到时收盘还在止损下方就走，回到止损上方就接着拿。
盯-9 到目标：A 挂限价单（现在）/ B 碰到后等那根 1 小时线收完，按收盘价平一半 / C 同 B，但收盘回到目标下方就不平，接着等下一次。
下单那一刻知道什么：进场价、止损、目标都是突破那天 / 成交那天收盘就定的（照默认做法）；盘中每根只用到这根为止的价；「等收盘」「等 1 小时线收完」都按收完那一刻的价成交。
用法：python3 盯执行_1212.py     输出 out/
"""
import os, sys, glob, importlib.util, time, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
t0 = time.time(); FEE = 0.0005
sys.argv = sys.argv[:1]
sp = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
D = M.准备("二"); 数 = D["数"]; O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; idx = D["idx"]; syms = 数["syms"]; ev = D["ev"]
nd = C.shape[0]; D2016 = int(np.searchsorted(idx, np.datetime64("2016-01-04")))
基 = M.跑(D); print("对照1 2015-2021", M.量(D, 基), flush=True)
# 候选单子：默认做法会下的（用），成交在 2016 年及以后
Q = np.flatnonzero(D["用"] & (D["ed"][:, 0] >= D2016)); print("候选", len(Q), flush=True)

# ---------------- 盘中线：1 小时、15 分钟，每天乘系数折到日线口径（系数 = 日线收盘 ÷ 这份当天最后一根收盘）----------------
hz = np.load("/tmp/w/盯盘_二.npz", allow_pickle=True); HB = hz["B"]; hsy = {s: i for i, s in enumerate(hz["syms"])}; hdy = {d: i for i, d in enumerate(hz["days"].astype("datetime64[D]"))}
对照 = pd.read_csv(os.path.join(ROOT, "probe/盯盘_1209/取数名单_研究库代码对当时代码_2016到2021_1209.csv"))
need = set(syms[D["JJ"][Q]])
F15 = {}
for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/盘中线_2016_2021_1209/十五分钟_20*.parquet"))):
    x = pd.read_parquet(f, columns=["date", "ticker", "open", "high", "low", "close", "time_et"]); x["年"] = x.date.str[:4].astype(int)
    m = x.merge(对照, left_on="ticker", right_on="source_ticker", how="left")
    m = m[(m.symbol.notna() & (m.年 >= m.起) & (m.年 <= m.止)) | (m.symbol.isna() & m.ticker.isin(need))]
    m["symbol"] = m.symbol.fillna(m.ticker); m = m[m.symbol.isin(need)]
    m["k"] = ((m.time_et.str[:2].astype(int) * 60 + m.time_et.str[3:5].astype(int)) - 570) // 15
    for (s, d), g in m.groupby(["symbol", "date"]):
        a = np.full((26, 4), np.nan); kk = g.k.to_numpy(); ok = (kk >= 0) & (kk < 26)
        a[kk[ok]] = g[["open", "high", "low", "close"]].to_numpy(float)[ok]
        F15[(s, np.datetime64(d, "D"))] = a
print("15 分钟线读好", len(F15), "票·天", round(time.time() - t0), flush=True)


def 当天(j, d, 粒):
    """返回 (O,H,L,C 四个数组, 每根起点分钟, 是不是真的盘中线)。缺了就用日线一根顶上。"""
    s = syms[j]; dd = idx[d]
    a = None; st = None
    if 粒 == "15" and (s, dd) in F15:
        a = F15[(s, dd)].copy(); st = 570 + 15 * np.arange(26)
        for b in range(1, 26):                                   # 缺的根用前一根收盘补
            if not np.isfinite(a[b, 3]) and np.isfinite(a[b - 1, 3]): a[b] = a[b - 1, 3]
        if not (np.isfinite(a[0]).all() and np.isfinite(a[-1, 3])): a = None
    src = 2 if a is not None else 0
    if a is None and 粒 in ("1h", "15") and s in hsy and dd in hdy:
        b = HB[hsy[s], hdy[dd], :, :4].astype(float)
        if np.isfinite(b).all(): a = b; st = 570 + 60 * np.arange(7); src = 1
    if a is None or not np.isfinite(C[d, j]):
        return np.array([O[d, j]]), np.array([H[d, j]]), np.array([L[d, j]]), np.array([C[d, j]]), np.array([570]), False
    g = C[d, j] / a[-1, 3]
    if not np.isfinite(g) or g <= 0:
        return np.array([O[d, j]]), np.array([H[d, j]]), np.array([L[d, j]]), np.array([C[d, j]]), np.array([570]), False
    a = a * g
    return a[:, 0], a[:, 1], a[:, 2], a[:, 3], st, src


def 一笔(q, 粒="1h", 进="挂单", 止="盘中", k止=0.5, 跳止=0, 目="限价"):
    """走一笔。返回 dict（腿、R、% 等），没成交返回 None（附原因）。"""
    r = ev.iloc[q]; j = int(r.j); t = int(r.t); lim = -1.0
    if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
    info = dict(q=q, 票=syms[j], 跳空成交=False, 成交分钟=-1, 有盘中线=True, 全是15分钟=True)
    if lim < 0:
        k, E = t, C[t, j]; info["成交分钟"] = 960
    else:
        k = -1; 碰了 = False
        for d in range(t + 1, min(nd, t + 21)):
            o, h, l, c, st, real = 当天(j, d, 粒); info["有盘中线"] &= bool(real); info["全是15分钟"] &= (real == 2)
            for b in range(len(o)):
                if 进 == "确认":
                    if not 碰了 and l[b] <= lim: 碰了 = True
                    if 碰了 and c[b] > lim: k, E = d, c[b]; info["成交分钟"] = int(st[b]); break
                else:
                    if (not 碰了) and l[b] <= lim:
                        碰了 = True
                        gap = (b == 0 and o[b] <= lim)
                        if gap and 进 == "低开放弃": return None
                        if gap and 进 == "低开等回来":
                            continue                       # 等后面某根最高回到进场价
                        k, E = d, min(o[b], lim); info["跳空成交"] = gap; info["成交分钟"] = int(st[b]); break
                    if 碰了 and 进 == "低开等回来" and h[b] >= lim:
                        k, E = d, lim; info["成交分钟"] = int(st[b]); info["跳空成交"] = True; break
            if k >= 0: break
        if k < 0: return None
    a = ATR[k, j]; S = L[k, j] - 0.5 * a
    if not (E - S > 0) or not np.isfinite(S): return None
    risk = E - S; tgt = E + 1.5 * risk; stp = S; half = False; legs = [(k, 1.0, E)]; last = k; 碰没平 = 0; 扫一针 = 0; 明开走 = False
    出因 = "到期"
    for d in range(k + 1, min(nd, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        o, h, l, c, st, real = 当天(j, d, 粒); info["有盘中线"] &= bool(real); info["全是15分钟"] &= (real == 2)
        if 明开走:
            legs.append((d, -9.0, o[0])); 出因 = "收盘确认后开盘走"; break
        lvl = stp - (k止 * ATR[d - 1, j] if 止 == "破ATR" else 0.0)
        待挪 = False; done = False
        等到 = -1
        if 跳止 and o[0] < stp and 止 == "盘中":
            等到 = 570 + 跳止                                   # 跳空低开到止损下：等到这一刻收盘再看
        for b in range(len(o)):
            if 待挪: stp = max(stp, E); lvl = stp - (k止 * ATR[d - 1, j] if 止 == "破ATR" else 0.0); 待挪 = False
            end_min = (st[b] + (60 if len(o) == 7 else 15)) if real else 960
            if 等到 > 0:
                if end_min < 等到: continue
                if end_min >= 等到 and 等到 > 0:
                    if c[b] < stp: legs.append((d, -9.0, c[b])); 出因 = f"跳空等{跳止}分钟后走"; done = True; break
                    等到 = -1; continue
            if 止 in ("盘中", "破ATR") and l[b] <= lvl:
                px = min(o[b], lvl); legs.append((d, -9.0, px)); 出因 = "止损"; done = True
                if c[-1] >= stp: 扫一针 = 1
                break
            if (not half) and h[b] >= tgt:
                if 目 == "限价": legs.append((d, -0.5, max(o[b], tgt))); half = True; 待挪 = True
                elif 目 == "收完平": legs.append((d, -0.5, c[b])); half = True; 待挪 = True
                elif 目 == "收完在上才平":
                    if c[b] >= tgt: legs.append((d, -0.5, c[b])); half = True; 待挪 = True
                    else: 碰没平 += 1
        if done: break
        if 待挪: stp = max(stp, E)
        if 止 == "收盘确认" and C[d, j] < stp:
            if d + 1 < nd and np.isfinite(O[d + 1, j]): 明开走 = True
            else: legs.append((d, -9.0, C[d, j])); 出因 = "收盘确认"; break
    else:
        legs.append((last, -9.0, C[last, j]))
    if legs[-1][1] != -9.0: legs.append((last, -9.0, C[last, j]))
    # 收益：一份 = 1 股
    sh = 1.0; pnl = 0.0; fees = E * FEE
    for (d_, f_, p_) in legs[1:]:
        x = 0.5 if f_ == -0.5 else sh
        pnl += x * (p_ - E); fees += x * p_ * FEE; sh -= x
    info.update(k=k, E=E, S=S, risk=risk, legs=legs, R=(pnl - fees) / risk, pct=(pnl - fees) / E * 100, 出因=出因, 碰没平=碰没平, 扫一针=扫一针,
                出日=legs[-1][0], 年=int(str(idx[k])[:4]),
                **{f"后{n}天pct": (C[k + n, j] / E - 1) * 100 if k + n < nd and np.isfinite(C[k + n, j]) else np.nan for n in (1, 3, 5)})
    return info


def 跑组(名, **kw):
    rows = []; 没成 = 0
    for q in Q:
        x = 一笔(q, **kw)
        if x is None: 没成 += 1; rows.append(dict(q=q, 成交=False)); continue
        x["成交"] = True; rows.append(x)
    df = pd.DataFrame(rows); df["组"] = 名
    return df


def 账户(df, 名):
    """把这组的腿塞回同一个账户（100 万、最多 10 只、单只 ≤ 20%、每笔亏 1%、进出 5 个基点），从 2016-01-04 起。"""
    ed = D["ed"].copy(); ef = D["ef"].copy(); ep = D["ep"].copy(); rps = D["rps"].copy(); a0 = D["a0"].copy(); 用 = D["用"].copy()
    用[:] = False
    for x in df.itertuples():
        if not x.成交: continue
        q = x.q; L_ = x.legs; ed[q] = -1; ef[q] = 0; ep[q] = 0
        for i, (d_, f_, p_) in enumerate(L_[:4]): ed[q, i] = d_; ef[q, i] = f_; ep[q, i] = p_
        rps[q] = x.risk; a0[q] = ATR[max(L_[0][0] - 1, 0), D["JJ"][q]]; 用[q] = True
    D2 = dict(D); D2.update(ed=ed, ef=ef, ep=ep, rps=rps, a0=a0, d0=D2016)
    X = np.full(D["nE"], -1, np.int64)
    for q in np.flatnonzero(用):
        X[q] = ed[q][ed[q] >= 0].max()
    D2["X"] = X
    r = M.跑(D2, 用=用); m = M.量(D2, r)
    eq = r[0]; yi = pd.Series(eq[D2016:], index=pd.DatetimeIndex(idx[D2016:])).resample("YE").last()
    yr = (yi / yi.shift(1).fillna(1e6) - 1) * 100
    m["分年pct"] = {int(k.year): round(float(v), 1) for k, v in yr.items()}
    m["组"] = 名
    return m


if __name__ == "__main__":
    组们 = [
        ("现在的做法·1h", dict(粒="1h")),
        ("盯-5 碰到后等1h收在进场价上才进", dict(粒="1h", 进="确认")),
        ("盯-6B 收盘在止损下才走·次日开盘卖", dict(粒="1h", 止="收盘确认")),
        ("盯-6C 破止损0.25ATR才走", dict(粒="1h", 止="破ATR", k止=0.25)),
        ("盯-6C 破止损0.5ATR才走", dict(粒="1h", 止="破ATR", k止=0.5)),
        ("盯-6C 破止损0.75ATR才走", dict(粒="1h", 止="破ATR", k止=0.75)),
        ("盯-8 低开到进场价下·不追等回来", dict(粒="1h", 进="低开等回来")),
        ("盯-8 低开到进场价下·放弃", dict(粒="1h", 进="低开放弃")),
        ("盯-8 低开到止损下·等60分钟", dict(粒="1h", 跳止=60)),
        ("盯-9B 碰目标后等1h收完按收盘平", dict(粒="1h", 目="收完平")),
        ("盯-9C 碰目标后等1h收完·收在目标上才平", dict(粒="1h", 目="收完在上才平")),
        ("现在的做法·15m", dict(粒="15")),
        ("盯-8 低开到止损下·等15分钟·15m", dict(粒="15", 跳止=15)),
        ("盯-8 低开到止损下·等30分钟·15m", dict(粒="15", 跳止=30)),
        ("盯-8 低开到止损下·等60分钟·15m", dict(粒="15", 跳止=60)),
    ]
    全 = []; 账 = []
    for 名, kw in 组们:
        df = 跑组(名, **kw); 全.append(df); a = 账户(df, 名); 账.append(a)
        print(名, "成交", int(df.成交.sum()), "账户", a["年化pct"], a["最深亏损pct"], a["做了几笔"], round(time.time() - t0), flush=True)
    A = pd.concat(全, ignore_index=True)
    A.drop(columns=["legs"]).to_parquet(os.path.join(OUT, "逐笔_1212.parquet"))
    A[["组", "q", "legs"]].assign(legs=A.legs.astype(str)).to_csv(os.path.join(OUT, "腿_1212.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(账).to_json(os.path.join(OUT, "账户_1212.json"), force_ascii=False, orient="records", indent=1)
    # 原来的日线账户（不经盘中线）从 2016 起，当对账参照
    D3 = dict(D); D3["d0"] = D2016; r3 = M.跑(D3); print("原日线账户·2016起", M.量(D3, r3), flush=True)
    json.dump(M.量(D3, r3), open(os.path.join(OUT, "原日线账户_2016起.json"), "w"), ensure_ascii=False, default=float)
    print("DONE", round(time.time() - t0))
