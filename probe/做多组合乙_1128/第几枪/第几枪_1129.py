# -*- coding: utf-8 -*-
"""《860》第二样：「只打第一枪」单独验。底子 = 《675》各档的候选根（/tmp/w/小时线版_<档>/包*.parquet），四样都满足（扳机 + 方向 + 位置 + 盈亏比）。
「一段」= 同一个起点、同一个高点的那一次回踩（《675》里的段号）；第 k 枪 = 这一次回踩里第 k 个扳机进的单子（同一只票同时只拿一笔，前一笔平了才数下一枪）。
报：只做第 1 枪 / 前 2 枪 / 前 3 枪 / 全做。
★★ 主对照用 D（见 随机骰子）：不偷看的随机 —— 每根「方向 + 位置 + 盈亏比够」的 K 线按扳机出现的频率掷骰子，掷中就进，其余挑法和我们一样。
  A、C 两种照报，但都偏向随机：段是「创了新高才切出下一段」，一段有几根要等它走完才知道；同一段里越靠后的根越好（查过：段里最后 20% 的根每笔 +0.86R，最前 20% 的根 −0.93R），
  按段随机挑一根，等于事先知道这段多长。
★ 另加对照 C（见 随机同段）：《860》要的「每段只挑一次」随机（下面 A）有个毛病 —— 段是按「创了新高就算新的一段」切的，涨得顺的时候会切出很多根数很少、马上就创新高的短段，
  随机每段挑一根，这些短段的权重和一段跌下去的长段一样大，而我们因为「同时只拿一笔」，在顺的时候拿着第一笔，后面那些短段根本进不去。所以 A 偏向随机那一边。
随机对照（1,000 次，笔数一样）：从「方向 + 位置」的根里抽，而且也「每一段最多挑 N 次」——
  先随机挑段，再在段里随机挑根；N = 1 每段一根，N = 2、3 每段最多 N 根（段里根数不够就全拿），全做 = 不限段、直接随机挑根。
另报（只有 V 形能干净地数）：「第几次回踩」= 同一轮 V 里第几个不同的高点；对应卡里闸⑤「只做前两次回踩」（每次回踩只打第一枪）。
回踩那套的「一段趋势」起点是最近一个 4 小时摆动低点，每次回踩完新的低点一认出来起点就换了，数「第几次回踩」几乎永远是 1，所以不报。"""
import os, sys, json, glob
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(HERE)); import 做多组合_1128 as K0
CACHE = os.environ.get("XING_CACHE", "/tmp/w")


def 挑N(g, N):
    m = (g.扳 & g.向 & g.区 & g.比).to_numpy(); Y = g[m]; keep = []; busy = -1; cnt = {}
    for r in Y.itertuples():
        if r.进 <= busy: continue
        k = cnt.get(r.段号, 0)
        if N is not None and k >= N: continue
        keep.append(r.Index); busy = int(r.出); cnt[r.段号] = k + 1
    return g.loc[keep]


def 挑回踩次(g, M):
    """V 形：同一轮 V（同一个起点）里第几次回踩（不同高点按出现先后数），每次回踩只打第一枪；只做前 M 次。"""
    st = (g.段号 // 1e6).to_numpy(); 次 = {}; 序 = np.zeros(len(g), int); seen = {}
    zz = (g.向 & g.区).to_numpy()
    for j, (s, d) in enumerate(zip(st, g.段号.to_numpy())):
        if zz[j] and (s, d) not in seen:
            seen[(s, d)] = 次.get(s, 0) + 1; 次[s] = seen[(s, d)]
        序[j] = seen.get((s, d), 99)
    m = (g.扳 & g.向 & g.区 & g.比).to_numpy() & (序 <= M); Y = g[m]; keep = []; busy = -1; used = set()
    for r in Y.itertuples():
        if r.进 <= busy or r.段号 in used: continue
        keep.append(r.Index); busy = int(r.出); used.add(r.段号)
    return g.loc[keep]


def 随机N(池, M, 我们, N, reps=1000, seed=860):
    if M == 0: return {}
    rng = np.random.default_rng(seed); R = 池.R.to_numpy()
    if N is None:
        if len(池) < M: return dict(说明="池子不够")
        mr = np.array([R[rng.choice(len(池), M, replace=False)].mean() for _ in range(reps)])
    else:
        key = pd.factorize(池.品种.astype(str) + "|" + 池.段号.astype(str))[0]
        o = np.argsort(key, kind="stable"); R = R[o]; k = key[o]
        st = np.r_[0, np.flatnonzero(np.diff(k)) + 1]; sz = np.diff(np.r_[st, len(k)])
        cap = np.minimum(sz, N); 段数 = len(st)
        if cap.sum() < M: return dict(说明="池子不够", 段数=int(段数))
        mr = np.empty(reps); n = len(k)
        for q in range(reps):
            # 段里随机排序 → 每段取前 N 根；段的先后也随机 → 按段的先后取够 M 根
            o2 = np.lexsort((rng.random(n), k)); rk = np.arange(n) - st[k[o2]]
            sel = o2[rk < N]; lr = rng.permutation(段数)[k[sel]]
            sel = sel[np.argsort(lr, kind="stable")][:M]
            mr[q] = R[sel].mean()
    return dict(随机每笔R_中位=round(float(np.median(mr)), 3), 随机每笔R_95分位=round(float(np.quantile(mr, 0.95)), 3),
                我们排在第几分位=round(float((mr < 我们.R.mean()).mean()) * 100, 1))


@njit(cache=True)
def _选(sym, 进, 出, leg, ok, N):
    n = len(sym); sel = np.zeros(n, np.bool_); busy = -1; cur = -1
    cntk = np.full(n, -1, np.int64); cntv = np.zeros(n, np.int64)   # 段号 → 已打几枪（段号重新编码成 0..n-1）
    for i in range(n):
        if sym[i] != cur: cur = sym[i]; busy = -1
        if not ok[i] or 进[i] <= busy: continue
        g = leg[i]
        if N > 0 and cntv[g] >= N: continue
        sel[i] = True; busy = 出[i]; cntv[g] += 1
    return sel


def 随机骰子(Z, 我们, N, reps=1000, seed=862):
    """D（主对照）：不偷看的随机进场。在「方向 + 位置 + 盈亏比够」的根上，每一根按扳机出现的频率掷骰子，掷中就当它是扳机，
    其余照我们的挑法（同一只同时一笔、每段最多 N 枪）。只用到当时已经有的东西，段多长不用知道。"""
    if not len(我们): return {}
    Zs = Z.sort_values(["品种", "进"]); sym = pd.factorize(Zs.品种)[0].astype(np.int64); 进 = Zs.进.to_numpy(np.int64); 出 = Zs.出.to_numpy().astype(np.int64)
    leg = pd.factorize(Zs.品种.astype(str) + "|" + Zs.段号.astype(str))[0].astype(np.int64); R = Zs.R.to_numpy()
    base = (Zs.向 & Zs.区 & Zs.比).to_numpy(); p = float((Zs.扳 & Zs.向 & Zs.区 & Zs.比).sum()) / max(base.sum(), 1)
    rng = np.random.default_rng(seed); mr = np.empty(reps); nn = np.empty(reps)
    for t in range(reps):
        sel = _选(sym, 进, 出, leg, base & (rng.random(len(R)) < p), N if N is not None else 0)
        mr[t] = R[sel].mean(); nn[t] = sel.sum()
    return dict(D_掷骰子_每笔R中位=round(float(np.median(mr)), 3), D_掷骰子_95分位=round(float(np.quantile(mr, 0.95)), 3), D_掷骰子笔数中位=int(np.median(nn)),
                D_我们排在第几分位=round(float((mr < 我们.R.mean()).mean()) * 100, 1))


def 随机同段(池, 我们, reps=1000, seed=861):
    """C：段不变、每段笔数不变，只把我们在这一段里的进场根换成这一段里随机的一根（方向 + 位置的根里挑）。
    这样比的就只是「第几枪」本身，段挑哪些、每段几笔都一样。"""
    if not len(我们): return {}
    key池 = 池.品种.astype(str) + "|" + 池.段号.astype(str); key我 = 我们.品种.astype(str) + "|" + 我们.段号.astype(str)
    q = key我.value_counts()
    P = 池.assign(_k=key池.to_numpy()); P = P[P._k.isin(q.index)]
    codes, uniq = pd.factorize(P._k); o = np.argsort(codes, kind="stable"); R = P.R.to_numpy()[o]; k = codes[o]
    st = np.r_[0, np.flatnonzero(np.diff(k)) + 1]; quota = q.reindex(uniq).to_numpy()
    rng = np.random.default_rng(seed); n = len(k); mr = np.empty(reps)
    for t in range(reps):
        o2 = np.lexsort((rng.random(n), k)); rk = np.arange(n) - st[k[o2]]
        mr[t] = R[o2[rk < quota[k[o2]]]].mean()
    return dict(C_同段随机换一根_中位=round(float(np.median(mr)), 3), C_我们排在第几分位=round(float((mr < 我们.R.mean()).mean()) * 100, 1))


档们 = [("默认(摆动5·拿60)", "默认"), ("摆动2", "摆动2"), ("摆动3", "摆动3"), ("拿40", "拿40"), ("拿120", "拿120")]
段们 = [("2015–2021", None), ("2015–2018", (2015, 2018)), ("2019–2021", (2019, 2021))]
res = []
for 档名, 档 in 档们:
    S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(CACHE, f"小时线版_{档}/包*.parquet")))], ignore_index=True)
    for 套, 套名 in ((1, "V形"), (0, "回踩")):
        for dv in (False, True):
            X = S[(S.套 == 套) & (S.日线版 == dv) & (~S.期末没走完)]
            yr = pd.to_datetime(X.进时).dt.year
            for 段名, yy in 段们:
                if 档 != "默认" and 段名 != "2015–2021": continue      # 相邻档只报整段（省时间）
                Z = X if yy is None else X[(yr >= yy[0]) & (yr <= yy[1])]
                池 = Z[Z.向 & Z.区]
                for N, Nn in ((1, "只做第1枪"), (2, "前2枪"), (3, "前3枪"), (None, "全做")):
                    Y = pd.concat([挑N(g, N) for _, g in Z.groupby("品种")])
                    d = dict(档=档名, 套=套名, 版=("日线版" if dv else "小时线版"), 段=段名, 枪=Nn, 笔数=int(len(Y)), 每笔R=round(float(Y.R.mean()), 3) if len(Y) else None,
                             每笔pct=round(float(Y.pct.mean()) * 100, 3) if len(Y) else None, 赚钱笔占比=round(float((Y.R > 0).mean()) * 100, 1) if len(Y) else None)
                    d.update(随机骰子(Z, Y, N)); d.update(随机N(池, len(Y), Y, N)); d.update(随机同段(池, Y))
                    if len(Y) < 30: d["备注"] = "样本不够"
                    res.append(d); print(档名, 套名, d["版"], 段名, Nn, d["笔数"], d["每笔R"], "D", d.get("D_掷骰子_每笔R中位"), d.get("D_我们排在第几分位"), "A", d.get("随机每笔R_中位"), d.get("我们排在第几分位"), d.get("C_同段随机换一根_中位"), d.get("C_我们排在第几分位"), flush=True)
                if 套 == 1 and 档 == "默认":
                    for M_ in (1, 2, 3, 99):
                        Y = pd.concat([挑回踩次(g, M_) for _, g in Z.groupby("品种")])
                        d = dict(档=档名, 套=套名, 版=("日线版" if dv else "小时线版"), 段=段名, 枪=f"每次回踩第1枪·只做前{M_}次回踩" if M_ < 99 else "每次回踩第1枪·回踩次数不限",
                                 笔数=int(len(Y)), 每笔R=round(float(Y.R.mean()), 3) if len(Y) else None, 每笔pct=round(float(Y.pct.mean()) * 100, 3) if len(Y) else None)
                        # 只报笔数和每笔：A、C 两种随机有偏（见开头），D 要按「第几次回踩」掷骰子还没写，不报分位
                        if len(Y) < 30: d["备注"] = "样本不够"
                        res.append(d); print(档名, 套名, d["版"], 段名, d["枪"], d["笔数"], d["每笔R"], d.get("我们排在第几分位"), flush=True)
    del S
    json.dump(res, open(os.path.join(OUT, "第几枪.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE")
