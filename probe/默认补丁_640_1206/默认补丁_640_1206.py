# -*- coding: utf-8 -*-
"""《640》跑批-2：给默认做法打四个补丁（Gemini 当反方挑的，《829》），一样一样加、再全加，两段各报。引擎外。
默认做法 = 丁《961》那套不偷看的：箱体突破后等回踩（挂单价 = 箱顶线 − 合深度 × ATR，20 天内跌到才成交；没有合深度的突破当天收盘买）、
只做强弱老定义前 20%、老规矩出场（1.5R 平一半、挪到成本、最多 120 天）、账户 = 950 不偷看（100 万、最多 10 只、每笔 1% 风险 ÷ 0.8 × 成交前一天 ATR、单只 ≤ 20%、单边 5 个基点）。
直接用丁的代码和备好的数（probe/大盘强弱换尺子_1201/，准备_1201.py、取量_1202.py 现烤的 npz）。

补丁（下单那一刻知道什么，逐条查过）：
  ① 穿透成交：第 d 天开盘就低于挂单价 → 按开盘价成交（开盘时知道）；否则最低价要低于「挂单价 − x × 前一天的 ATR20」才算成交，按挂单价。x = 0.10 / 0.15 / 0.25。
     ATR20 = 20 天真实波幅的简单平均，用成交前一天的（挂单时知道）。
  ② 财报前 N 个交易日不开新单：成交那天到之后 N 个交易日里有财报（财报日历公布在前，挂单时知道），这张单不做。N = 2 / 3 / 5。
     财报日历（8-K 2.02）只有 2014 年起；2005–2013 年没有，那几年这个补丁等于没加（照实报覆盖率）。
  ③ 一个行业最多 K 只：账户里同一行业已经拿着 K 只就不再买这个行业。K = 2 / 3 / 4。行业 = 面板元数据的 sector；没有行业的票不受限（照实报覆盖率）。
  ④ 退市清算：持仓碰到这只票最后一条价格（之后没数了、而且不是数据本身到头）那天出场的，看最后一天：量 < 前 20 天均量的三成，或者收盘比 20 天前跌了一半以上，就按最后一价的五折清算。
用法：python3 默认补丁_640_1206.py"""
import os, sys, importlib, importlib.util
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
D = os.path.join(ROOT, "probe/大盘强弱换尺子_1201"); sys.path.insert(0, D)
A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); G = importlib.import_module("出场Gemini_1202"); Z = importlib.import_module("中间档和ABC_1203")
sp = importlib.util.spec_from_file_location("基", os.path.join(ROOT, "probe/脾性表_1129/基准表_1129.py")); 基 = importlib.util.module_from_spec(sp); sp.loader.exec_module(基)
起始 = Z.起始 if hasattr(Z, "起始") else 1e6


@njit(cache=True)
def 账户行业(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, tb, d0, d1, fee, 行业, 上限, 起始):
    """丁的 账户全（套 2 = 950 不偷看）原样，只加一条：同一行业已拿着 上限 只就不买（行业 < 0 不受限；上限 <= 0 不限）。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0; 挡 = 0
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); rk = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - fee); sh[q] -= s_; rk[q] = 0.0
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 起始
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 10: break
            q = buck[b]; px = EP[q, 0]
            if 上限 > 0 and 行业[q] >= 0:
                k_ = 0
                for u in range(nact):
                    if 行业[act[u]] == 行业[q]: k_ += 1
                if k_ >= 上限: 挡 += 1; continue
            if not (A0[q] > 0): continue
            full = eqprev * 0.01 / (0.8 * A0[q])
            if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            cost = full * px * (1 + fee)
            if cost > cash: full = cash / (px * (1 + fee)); cost = cash
            if full * px < 0.002 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1; rk[q] = full * RPS[q]
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - fee); sh[q] = 0.0; open_[q] = False; rk[q] = 0.0
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, ntr, 挡


def 造单补(数, ev, 穿, 财报N, 财报日, 清算):
    """丁的 造单(老规矩, 老止损, 不再进) 加补丁 ①②④。返回按事件摊开的 (ed, ef, ep, rps, a0前, ok) 和计数。"""
    O, H, L, C, ATR, V = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"], 数["V"]; nd, nJ = C.shape; A20 = 数["ATR20"]; 末 = 数["末"]
    nE = len(ev); ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); a0 = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    计 = dict(财报挡=0, 清算=0, 清算_量骤降=0, 清算_跌一半=0, 碰到最后一条价=0)
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if not np.isfinite(L[d, j]): continue
                if 穿 <= 0:
                    if L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
                else:
                    if np.isfinite(O[d, j]) and O[d, j] <= lim: k = d; E = O[d, j]; break
                    if np.isfinite(A20[d - 1, j]) and L[d, j] <= lim - 穿 * A20[d - 1, j]: k = d; E = lim; break
            if k < 0: continue
        if 财报N > 0:
            es = 财报日.get(数["syms"][j])
            if es is not None and len(es):
                lo_, hi_ = 数["idxD"][k], 数["idxD"][min(nd - 1, k + 财报N)]
                if ((es >= lo_) & (es <= hi_)).any(): 计["财报挡"] += 1; continue
        a = ATR[k, j]; S = L[k, j] - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        e_, f_, p_ = G.出一单(数, "老规矩", j, k, E, S)
        # ④ 退市清算
        m_ = int((e_ >= 0).sum()); 出日 = int(e_[m_ - 1])
        if 出日 == 末[j] and 末[j] < nd - 1:
            计["碰到最后一条价"] += 1
            if 清算:
                v0 = V[出日, j]; vm = np.nanmean(V[max(0, 出日 - 20):出日, j]); c20 = C[max(0, 出日 - 20), j]
                量 = np.isfinite(v0) and np.isfinite(vm) and vm > 0 and v0 < 0.3 * vm; 跌 = np.isfinite(c20) and c20 > 0 and C[出日, j] <= 0.5 * c20
                if 量 or 跌: p_[m_ - 1] *= 0.5; 计["清算"] += 1; 计["清算_量骤降"] += int(量); 计["清算_跌一半"] += int(跌)
        ed[q], ef[q], ep[q], rps[q], a0[q], ok[q] = e_, f_, p_, E - S, ATR[max(k - 1, 0), j], True
    return (ed, ef, ep, rps, a0, ok), 计


if __name__ == "__main__":
    财报日 = {k: v.astype("datetime64[D]") for k, v in 基.财报表().items()}
    rows = []; 覆盖 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(D, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); 数["idxD"] = idx; 数["V"] = np.load(os.path.join(D, f"量_{段}.npz"))["V"].astype(float)
        H, L, C = 数["H"], 数["L"], 数["C"]; pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]])
        tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); 数["ATR20"] = pd.DataFrame(tr).rolling(20, min_periods=20).mean().to_numpy()
        fin = np.isfinite(C); 数["末"] = np.where(fin.any(0), C.shape[0] - 1 - np.argmax(fin[::-1], axis=0), -1)
        ev = pd.read_parquet(os.path.join(D, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev); JJ = ev.j.to_numpy(np.int64)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        强 = ev.强_老.to_numpy() <= 0.20; K950 = -ev.adv60.fillna(0).to_numpy()
        meta = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/面板元数据_补退市_1129.parquet" if 段 == "一" else "probe/newpool_1106/panel_meta_newpool.parquet"))
        sec = meta.sector.reindex(数["syms"]).replace({"": np.nan, "Unknown": np.nan, "None": np.nan}); codes = {s: i for i, s in enumerate(sorted(sec.dropna().unique()))}
        行业 = np.array([codes.get(x, -1) if isinstance(x, str) else -1 for x in sec.to_numpy()], np.int64)[JJ]
        # 覆盖率
        yrs = pd.DatetimeIndex(idx[ev.t.to_numpy()]).year
        for y in sorted(set(yrs)):
            ss = set(数["syms"][JJ[(yrs == y) & 强]]); 有 = sum(1 for s in ss if s in 财报日 and ((财报日[s] >= np.datetime64(f"{y}-01-01")) & (财报日[s] <= np.datetime64(f"{y}-12-31"))).any())
            覆盖.append(dict(段=段名, 年=y, 强弱前20的票=len(ss), 有财报日的=有))
        delisted = 数["末"][JJ] < C.shape[0] - 1
        覆盖.append(dict(段=段名, 年="行业", 强弱前20的票=int(len(set(JJ[强]))), 有财报日的=f"有行业 {int((行业[强] >= 0).sum())} / {int(强.sum())} 个突破；退市股的突破里有行业 {int(((行业 >= 0) & delisted & 强).sum())} / {int((delisted & 强).sum())}"))

        def 跑(组, 档, 穿=0.0, 财=0, K=0, 清=False):
            单, 计 = 造单补(数, ev, 穿, 财, 财报日, 清); ed, ef, ep, rps, a0, ok = 单; 用 = ok & 强
            eq, npos, inv, ntr, 挡 = 账户行业(C, ed, ef, ep, rps, a0, JJ, K950, 用, 数["tb3"], d0, d1, 0.0005, 行业, K, 起始)
            m = A1.量(eq, idx, None, d0, d1); R, P, Dd = B.单笔(ed, ef, ep, rps, 用)
            s = Z.统计(P[用], R[用], Dd[用])
            rows.append(dict(段=段名, 补丁=组, 档=档, 成交笔数=int(用.sum()), 账户买了几笔=int(ntr), 年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 夏普=m["夏普"],
                             年化除以回撤=m["年化除以回撤"], 利润因子=s.get("利润因子"), 胜率pct=s.get("赚钱占比pct"), 每笔R=s.get("每笔R"), 每笔pct=s.get("每笔pct"),
                             平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 行业满了没买=int(挡), **{k: v for k, v in 计.items()},
                             **{k: v for k, v in m.items() if k.startswith("熊_")}))
            print(段名, 组, 档, m["年化pct"], m["最深回撤pct"], int(用.sum()), flush=True)
        跑("不加（默认做法）", "—")
        for x in (0.10, 0.15, 0.25): 跑("① 穿透成交", f"{x:.2f} × ATR20", 穿=x)
        for n_ in (2, 3, 5): 跑("② 财报前不开新单", f"前 {n_} 天", 财=n_)
        for k_ in (2, 3, 4): 跑("③ 一个行业最多几只", f"{k_} 只", K=k_)
        跑("④ 退市清算", "五折", 清=True)
        跑("全加（主档）", "0.15 / 3 天 / 3 只 / 五折", 穿=0.15, 财=3, K=3, 清=True)
        跑("全加（松档）", "0.10 / 2 天 / 4 只 / 五折", 穿=0.10, 财=2, K=4, 清=True)
        跑("全加（紧档）", "0.25 / 5 天 / 2 只 / 五折", 穿=0.25, 财=5, K=2, 清=True)
        del 数
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "表_640.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(覆盖).to_csv(os.path.join(OUT, "表_640_覆盖.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
