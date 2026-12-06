# -*- coding: utf-8 -*-
"""《641》第一步（12-06 17:25 主-策略改的）：成交门槛三档并排，查「正好碰到」的单子。引擎外。
默认做法同《640》（丁《961》那套不偷看的；强弱前 20%；老规矩出场；950 不偷看账户）。
成交门槛（下单那一刻知道什么：挂单价突破那天收盘算好；成交看当天开盘、最低价，是当天发生的事，不是事后才知道的数）：
  ① 老算法：开盘或最低价 ≤ 挂单价就算成交，按 min(开盘, 挂单价)；
  ② 跌穿 1 分钱：开盘 ≤ 挂单价 − 1 分钱按开盘价成交；否则最低价 ≤ 挂单价 − 1 分钱才算，按挂单价。1 分钱是**没折算的原始价**上的 1 分钱：
     面板价格只按拆股折算过（不折分红），原始价 = 面板价 × 这天以后所有拆股比例的乘积（拆股表 probe/market_1105/polygon_splits_aligned_1107.csv）；
  ③ 跌穿 0.1%：同上，门槛换成挂单价 × 0.1%。
另外查：老算法里「正好碰到、没跌穿 1 分钱」的有几笔、原来每笔多少；《640》0.15 倍 ATR20 砍掉的那几十笔里，有多少其实跌穿了 1 分钱以上；
「正好碰到」那天是不是坏点：当天量比前 20 天均量、下影线多长；2015 年起再用小时线看最低价出在哪个时段（盘前 / 盘中 / 盘后）、那根小时线成交几笔。
用法：python3 成交门槛_641_1206.py"""
import os, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("补", os.path.join(HERE, "默认补丁_640_1206.py")); 补 = importlib.util.module_from_spec(sp); sp.loader.exec_module(补)
ROOT = 补.ROOT; D = 补.D; A1, B, G, Z = 补.A1, 补.B, 补.G, 补.Z
拆 = pd.read_csv(os.path.join(ROOT, "probe/market_1105/polygon_splits_aligned_1107.csv"))
拆["d"] = pd.to_datetime(拆.aligned_date.fillna(拆.execution_date)).values.astype("datetime64[D]")


def 造单门槛(数, ev, 模式, 穿atr=0.0):
    """模式：'老' / '分' / '千' / 'atr'（640 的 0.15 倍 ATR20）。返回 (ed, ef, ep, rps, a0, ok) 和每个事件的 (成交日, 挂单价, 当天最低)。"""
    O, L, C, ATR = 数["O"], 数["L"], 数["C"], 数["ATR"]; nd = C.shape[0]; F = 数["F"]; A20 = 数["ATR20"]
    nE = len(ev); ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); a0 = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    k_ = np.full(nE, -1); limv = np.full(nE, np.nan)
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if not np.isfinite(L[d, j]): continue
                if 模式 == "老": δ = 0.0
                elif 模式 == "分": δ = 0.01 / F[d, j]
                elif 模式 == "千": δ = 0.001 * lim
                else: δ = 穿atr * A20[d - 1, j] if np.isfinite(A20[d - 1, j]) else np.inf
                if 模式 == "老":
                    if L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
                elif 模式 == "atr":
                    if np.isfinite(O[d, j]) and O[d, j] <= lim: k = d; E = O[d, j]; break
                    if L[d, j] <= lim - δ: k = d; E = lim; break
                else:
                    if np.isfinite(O[d, j]) and O[d, j] <= lim - δ: k = d; E = O[d, j]; break
                    if L[d, j] <= lim - δ: k = d; E = lim; break
            if k < 0: continue
            limv[q] = lim
        a = ATR[k, j]; S = 数["L"][k, j] - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        e_, f_, p_ = G.出一单(数, "老规矩", j, k, E, S)
        ed[q], ef[q], ep[q], rps[q], a0[q], ok[q] = e_, f_, p_, E - S, ATR[max(k - 1, 0), j], True; k_[q] = k
    return (ed, ef, ep, rps, a0, ok), k_, limv


if __name__ == "__main__":
    rows = []; 查 = []; 坏 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(D, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); 数["idxD"] = idx; 数["V"] = np.load(os.path.join(D, f"量_{段}.npz"))["V"].astype(float)
        H, L, C, O = 数["H"], 数["L"], 数["C"], 数["O"]; pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]])
        tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); 数["ATR20"] = pd.DataFrame(tr).rolling(20, min_periods=20).mean().to_numpy()
        syms = list(数["syms"]); F = np.ones(C.shape)
        for j, s in enumerate(syms):
            x = 拆[拆.ticker == s.split("__")[0]]
            for dd, rt in zip(x.d.to_numpy(), x.ratio.to_numpy()):
                if np.isfinite(rt) and rt > 0: F[idx < dd, j] *= rt
        数["F"] = F
        ev = pd.read_parquet(os.path.join(D, f"突破_{段}.parquet")).reset_index(drop=True); JJ = ev.j.to_numpy(np.int64); 强 = ev.强_老.to_numpy() <= 0.20; K950 = -ev.adv60.fillna(0).to_numpy()
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        单 = {}
        for 名, 模式, x in (("① 老算法：最低价 ≤ 挂单价", "老", 0), ("② 跌穿 1 分钱（原始价）", "分", 0), ("③ 跌穿 0.1%", "千", 0), ("《640》跌穿 0.15 倍 ATR20", "atr", 0.15)):
            s, kk, lv = 造单门槛(数, ev, 模式, x); 单[模式] = (s, kk, lv); ed, ef, ep, rps, a0, ok = s; 用 = ok & 强
            eq, npos, inv, ntr, _ = 补.账户行业(C, ed, ef, ep, rps, a0, JJ, K950, 用, 数["tb3"], d0, d1, 0.0005, np.full(len(ev), -1, np.int64), 0, 补.起始)
            m = A1.量(eq, idx, None, d0, d1); R, P, Dd = B.单笔(ed, ef, ep, rps, 用); st = Z.统计(P[用], R[用], Dd[用])
            rows.append(dict(段=段名, 成交门槛=名, 成交笔数=int(用.sum()), 年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 夏普=m["夏普"], 每笔R=st.get("每笔R"), 每笔pct=st.get("每笔pct"),
                             胜率pct=st.get("赚钱占比pct"), 利润因子=st.get("利润因子"), 账户买了几笔=int(ntr)))
            print(段名, 名, m["年化pct"], m["最深回撤pct"], int(用.sum()), flush=True)
        # 「正好碰到」：老算法成交、但最低价没跌穿 1 分钱（开盘也不在挂单价 1 分钱以下）
        (s0, k0, l0) = 单["老"]; ok0 = s0[5] & 强 & np.isfinite(l0); R0, P0, _ = B.单笔(*s0[:4], ok0)
        正好 = np.zeros(len(ev), bool); 跌穿分 = np.zeros(len(ev), bool)
        for q in np.flatnonzero(ok0):
            k = k0[q]; j = JJ[q]; δ = 0.01 / F[k, j]
            if L[k, j] > l0[q] - δ and not (np.isfinite(O[k, j]) and O[k, j] <= l0[q] - δ): 正好[q] = True
        # 640 的 0.15 倍 ATR 砍掉的（老算法成交、0.15 那档没成交）
        (s1, k1, _) = 单["atr"]; 砍 = ok0 & ~s1[5]
        for q in np.flatnonzero(砍):
            k = k0[q]; j = JJ[q]
            if L[k, j] <= l0[q] - 0.01 / F[k, j] or (np.isfinite(O[k, j]) and O[k, j] <= l0[q] - 0.01 / F[k, j]): 跌穿分[q] = True
        查.append(dict(段=段名, 老算法成交笔数=int(ok0.sum()), 正好碰到没跌穿1分钱=int(正好.sum()), 正好碰到的每笔R=round(float(np.nanmean(R0[正好])), 3), 其余的每笔R=round(float(np.nanmean(R0[ok0 & ~正好])), 3),
                       正好碰到里赚3R以上的=int((R0[正好] >= 3).sum()), 被640砍掉的=int(砍.sum()), 砍掉的里其实跌穿了1分钱以上=int((砍 & 跌穿分).sum()), 砍掉的原来每笔R=round(float(np.nanmean(R0[砍])), 3)))
        # 坏点：正好碰到那天的量、下影线；2015 年起看小时线
        V = 数["V"]; ATR = 数["ATR"]
        for q in np.flatnonzero(正好):
            k = k0[q]; j = JJ[q]; vm = np.nanmean(V[max(0, k - 20):k, j]); 坏.append(dict(段=段名, 票=syms[j], 日=str(idx[k]), 挂单价=round(l0[q], 4), 最低=round(L[k, j], 4), 原始价挂单价=round(l0[q] * F[k, j], 2), 原始价最低=round(L[k, j] * F[k, j], 2),
                                                                                     量比20日均量=round(V[k, j] / vm, 2) if vm > 0 else np.nan, 下影线ATR=round((min(O[k, j], C[k, j]) - L[k, j]) / ATR[k, j], 2), 收盘离挂单价ATR=round((C[k, j] - l0[q]) / ATR[k, j], 2), 每笔R=round(R0[q], 2)))
        del 数
    T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "表_641_门槛.csv"), index=False, encoding="utf-8-sig")
    Q = pd.DataFrame(查); Q.to_csv(os.path.join(OUT, "表_641_正好碰到.csv"), index=False, encoding="utf-8-sig")
    W = pd.DataFrame(坏)
    # 小时线：2015 起，最低价出在哪个时段、那根成交几笔
    hs = []
    for y in sorted(set(W[W.段 == "2015-2021"].日.str[:4])):
        f = os.path.join(ROOT, f"market_ext_1105/小时线_1119/全量_2015_2025/{y}.parquet")
        if not os.path.exists(f): continue
        h = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "low", "volume", "trades"]); h["日"] = h.time_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        for r in W[(W.段 == "2015-2021") & (W.日.str[:4] == y)].itertuples():
            x = h[(h.symbol == r.票.split("__")[0]) & (h.日 == r.日)]
            if x.empty: hs.append(dict(票=r.票, 日=r.日, 小时线="没有")); continue
            i = x.low.idxmin(); reg = x[x.session == "regular"]
            hs.append(dict(票=r.票, 日=r.日, 小时线="有", 全天最低出在=x.session[i], 盘中最低_原始价=round(reg.low.min(), 2) if len(reg) else np.nan, 那根小时线成交笔数=int(x.trades[i]) if np.isfinite(x.trades[i]) else -1, 那根量=int(x.volume[i])))
    W = W.merge(pd.DataFrame(hs), on=["票", "日"], how="left") if hs else W
    W.to_csv(os.path.join(OUT, "表_641_正好碰到逐笔.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); print(T.to_string()); print(Q.to_string())
    print(W.describe().round(2).to_string())
    if "全天最低出在" in W: print(W.全天最低出在.value_counts(dropna=False))
