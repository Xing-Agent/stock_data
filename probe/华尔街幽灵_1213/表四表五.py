"""主-策略 12-14 11:20 要的表四、表五。
表四：碰箱底（真单） 对 「一样紧的随机」（随机挑一天，止损 = 当天最低 − 0.3ATR），换两把尺子：
  尺子一 = 每笔 % 加起来 ÷ 第一笔风险 % 加起来；尺子二 = 每笔冒本金 0.5%、单笔仓位封顶本金 20%，每笔赚本金 %。
  随机抽 200 次（每次：合格的日子里每天 2% 机会被抽中、同一只票 10 天内只算一次，和《1111》一样），报真单排第几个百分位。
  L = 20/40/60，两段，两种出场（1.5R 平一半 / 不平），只做第一笔、不加仓；再按这只票周线30 涨/跌/横盘各报一遍。
表五：3′ 九档里到了第二个顶的单子，「盘涨上来」和「不是盘涨上来（当天平掉一部分）」各有多少后来真突破区间顶
  （收盘 > 区间顶 + 0.25ATR）。两种量法：A 还在场时（和《1112》一样）；B 不管在不在场，第二个顶以后 60 天内。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"; sys.path.insert(0, HERE); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import 包三 as P3, 包四 as P4, 包四_3撇 as P3p, 行情标签 as G
FEE = 0.0005

@njit(cache=True)
def 候选(H, L, C, A, Mk, Lb):
    T, N = C.shape; out = []
    for j in range(N):
        for t in range(Lb + 1, T - 62):
            if not Mk[t, j]: continue
            a = A[t - 1, j]
            if not (a > 0): continue
            hi = -1e18; lo = 1e18
            for u in range(t - Lb, t):
                if H[u, j] > hi: hi = H[u, j]
                if L[u, j] < lo: lo = L[u, j]
            h = hi - lo
            if not (h >= 2.5 * a): continue
            up = False; dn = False
            for u in range(t - Lb, t):
                if C[u, j] >= lo + 2 * h / 3: up = True
                if C[u, j] <= lo + h / 3: dn = True
            if not (up and dn): continue
            out.append((j, t, hi, lo, a))
    return out

@njit(cache=True)
def 批走(O, H, L, C, V, VA, A, J, Tt, HI, LO, AA, 平半):
    n = len(J); P = np.empty(n); RK = np.empty(n)
    for i in range(n):
        r = P3.走(O, H, L, C, V, VA, A, J[i], Tt[i], HI[i], LO[i], AA[i], 1.0, 0.0, 0.0, 0, 0, False, 平半)
        P[i] = r[0]; RK[i] = r[5]
    return P, RK

@njit(cache=True)
def 抽(J, Tt, u):
    n = len(J); m = np.zeros(n, np.bool_); lastj = -1; last = -99
    for i in range(n):
        if J[i] != lastj: lastj = J[i]; last = -99
        if Tt[i] - last < 10: continue
        if u[i] <= 0.02: m[i] = True; last = Tt[i]
    return m

@njit(cache=True)
def 走5(O, H, L, C, V, VA, A, RG, j, t, hi, lo, a, T, w1, w2, w3, 加, D, U, M, S, K, 加回法):
    """返回 pct, 种类(0没到第二个顶 1盘涨 2平了), 盘涨后突破过区间顶, 平了以后区间维持天数, 加回了没有, 加回那部分R, 加回那部分pct"""
    n = C.shape[0]; k = t + 1; E1 = O[k, j]
    if not (E1 == E1): return np.nan, 0, 0, -1, 0.0, 0.0, 0.0, 0.0
    st = lo - 0.3 * a; R1 = E1 - st
    if not (R1 > 0): return np.nan, 0, 0, -1, 0.0, 0.0, 0.0, 0.0
    mid = (hi + lo) / 2; h = hi - lo
    qty = w1; cost = w1 * E1; cash = -w1 * E1 * (1 + FEE); fills = 1
    上 = 0; 加二 = False; 加三 = False; brk = -1; pend2 = False; pend3 = False; 回踩低 = 0.0
    到目标 = False; P1 = 0.0; d1 = -1; 回调 = False; 低点 = 1e18; 种类 = 0; 区顶 = 0.0; 区底 = 0.0; d2 = -1
    卖量 = 0.0; rB = np.nan; 突破过 = 0; 区间天 = -1; 加回 = 0; qB = 0.0; EB = 0.0; stB = 0.0; 破日 = -1; pendB = False; Rb = np.nan; Pb = np.nan; last = k
    for d in range(k, min(n, k + 121)):
        o = O[d, j]; hh = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        last = d; aa = A[d - 1, j]
        if d > k and (pend2 or pend3) and o == o and 种类 == 0:
            w = w2 if pend2 else w3; navg = (cost + w * o) / (qty + w)
            if o - aa >= navg + 0.1 * aa:
                qty += w; cost += w * o; cash -= w * o * (1 + FEE); fills += 1
                if pend2:
                    m5 = 1e18
                    for u in range(max(k, d - 5), d):
                        if L[u, j] < m5: m5 = L[u, j]
                    st = max(st, max(m5 - 0.2 * aa, E1))
                else: st = max(st, 回踩低 - 0.3 * aa)
            if pend2: 加二 = True
            else: 加三 = True
            pend2 = False; pend3 = False
        if pendB and o == o:
            qB = 卖量; EB = o; cash -= qB * o * (1 + FEE); 加回 = 1; pendB = False; rB = (EB - stB) / EB
        # 止损（主仓位、加回那部分分开）
        if qB > 0 and l <= stB:
            px = min(o, stB) if o == o else stB; cash += qB * px * (1 - FEE)
            Rb = (px * (1 - FEE) - EB * (1 + FEE)) / (EB - stB); Pb = qB * (px - EB) * 100 / E1; qB = 0.0
        if d > k and qty > 0 and l <= st:
            px = min(o, st) if o == o else st; cash += qty * px * (1 - FEE); qty = 0.0
        if qty <= 0 and qB <= 0 and d > k: return cash * 100 / E1, 种类, 突破过, d2, 区顶, 区底, 0.0, 0.0
        # 第二个顶
        if 种类 == 0:
            if not 到目标 and hh >= T: 到目标 = True; P1 = hh; d1 = d; 回调 = False; 低点 = 1e18
            elif 到目标:
                if hh > P1 + 0.5 * aa: P1 = hh; d1 = d; 回调 = False; 低点 = 1e18
                elif hh > P1 and not 回调: P1 = hh; d1 = d
                if d > d1: 低点 = min(低点, l)
                if (not 回调) and l <= P1 - D * aa: 回调 = True
                if 回调 and hh >= P1 - 0.5 * aa and hh <= P1 + 0.5 * aa:
                    d2 = d; 区顶 = max(P1, hh); 区底 = 低点
                    up = 0; ok = True
                    for u in range(d - M + 1, d + 1):
                        if C[u, j] > C[u - 1, j]: up += 1
                        if H[u, j] - L[u, j] >= A[u - 1, j]: ok = False
                        if VA[u, j] > 0 and V[u, j] > 1.5 * VA[u, j]: ok = False
                    if ok and up >= U: 种类 = 1
                    else:
                        种类 = 2; 卖量 = qty * S; cash += 卖量 * c * (1 - FEE); cost *= (1 - S); qty -= 卖量
        elif d > d2:
            if c > 区顶 + 0.25 * aa: 突破过 = 1
            if 种类 == 2 and 区间天 < 0 and (c > 区顶 + 0.25 * aa or c < 区底 - 0.25 * aa): 区间天 = d - d2
            if 种类 == 2 and 加回 == 0 and not pendB and RG[d, j] == 1:
                if 加回法 == 0:
                    if l < 区底 and 破日 < 0: 破日 = d; 破低 = l
                    if 破日 >= 0:
                        if l < 破低: 破低 = l
                        if c > 区底 and d - 破日 <= K: pendB = True; stB = 破低 - 0.3 * aa
                        elif d - 破日 > K: 破日 = -1
                else:
                    if l <= 区底 + (区顶 - 区底) / 3 and c > o and c > 区底: pendB = True; stB = l - 0.3 * aa
        if 加 == 1 and 种类 == 0:
            if (not 加二) and not pend2 and brk < 0:
                if c > mid: 上 += 1
                else: 上 = 0
                if 上 >= 2 and d >= k + 1:
                    rng_ = max(H[d, j], H[d - 1, j]) - min(L[d, j], L[d - 1, j])
                    if rng_ <= 0.35 * h and VA[d, j] > 0 and V[d, j] <= 0.85 * VA[d, j] and V[d - 1, j] <= 0.85 * VA[d - 1, j]: pend2 = True
            if brk < 0 and c >= hi + 0.25 * aa and hh > l and (c - l) / (hh - l) >= 0.7 and VA[d, j] > 0 and V[d, j] >= 1.6 * VA[d, j]: brk = d
            elif brk >= 0 and (not 加三) and not pend3 and d <= brk + 6 and d > brk:
                if l <= hi + 0.25 * aa and l >= hi - 0.25 * aa and c >= hi - 0.15 * aa and c > o: pend3 = True; 回踩低 = l
    if qB > 0:
        Rb = (C[last, j] * (1 - FEE) - EB * (1 + FEE)) / (EB - stB); Pb = qB * (C[last, j] - EB) * 100 / E1
    if 种类 == 2 and 区间天 < 0: 区间天 = last - d2
    return (cash + (qty + qB) * C[last, j] * (1 - FEE)) * 100 / E1, 种类, 突破过, d2, 区顶, 区底, 0.0, 0.0


def 尺(p, rk):
    return p.sum() / rk.sum(), (np.minimum(0.5 / rk, 0.2) * p).mean()

if __name__ == "__main__":
    段名 = {"一": "2005–2014", "二": "2015–2021"}; 行名 = {1: "涨", -1: "跌", 0: "横盘"}; T4 = []; T5 = []; 抽样记录 = []
    档们 = [("主档 D1 4/5 平50% 3天收回", 1.0, 4, 5, 0.5, 3, 0), ("D1.5", 1.5, 4, 5, 0.5, 3, 0), ("D2", 2.0, 4, 5, 0.5, 3, 0),
           ("盘涨3/5", 1.0, 3, 5, 0.5, 3, 0), ("盘涨5/7", 1.0, 5, 7, 0.5, 3, 0), ("平30%", 1.0, 4, 5, 0.3, 3, 0), ("平70%", 1.0, 4, 5, 0.7, 3, 0),
           ("5天收回", 1.0, 4, 5, 0.5, 5, 0), ("回踩下三分之一收阳就加回", 1.0, 4, 5, 0.5, 3, 1)]
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        RG = G.周线30(C, z["idx"]); idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); rnd = np.random.default_rng(1062).random(C.shape)
        ok0 = np.asarray(idx >= a0)
        # ---------- 表四 ----------
        for Lb in (20, 40, 60):
            re = np.array(P3.找(H, L, C, A, Mk, Lb, False, rnd)); re = re[ok0[re[:, 1].astype(int)]]
            cd = np.array(候选(H, L, C, A, Mk, Lb)); Jc = cd[:, 0].astype(np.int64); Tc = cd[:, 1].astype(np.int64)
            LOc = L[Tc, Jc].astype(np.float64); okc = ok0[Tc]; rgc = RG[Tc, Jc]
            Jr = re[:, 0].astype(np.int64); Tr = re[:, 1].astype(np.int64); rgr = RG[Tr, Jr]
            for 平半, 出场 in ((True, "1.5R 平一半"), (False, "不在 1.5R 平一半")):
                Pr, RKr = 批走(O, H, L, C, V, VA, A, Jr, Tr, re[:, 2].copy(), re[:, 3].copy(), re[:, 4].copy(), 平半)
                Pc, RKc = 批走(O, H, L, C, V, VA, A, Jc, Tc, cd[:, 2].copy(), LOc, cd[:, 4].copy(), 平半)
                fr = np.isfinite(Pr); fc = np.isfinite(Pc) & okc
                g_ = np.random.default_rng(1214 + Lb + (0 if 平半 else 7)); 抽们 = [抽(Jc, Tc, g_.random(len(Jc))) & fc for _ in range(200)]
                for 行 in (None, 1, -1, 0):
                    mr = fr & ((rgr != -9) if 行 is None else (rgr == 行)); mcg = (rgc != -9) if 行 is None else (rgc == 行)
                    r1, r2 = 尺(Pr[mr], RKr[mr]); s1 = []; s2 = []; sn = []
                    for m in 抽们:
                        mm = m & mcg; a_, b_ = 尺(Pc[mm], RKc[mm]); s1.append(a_); s2.append(b_); sn.append(mm.sum())
                    s1 = np.array(s1); s2 = np.array(s2)
                    T4.append(dict(段=段名[段], L=Lb, 出场=出场, 行情="合计" if 行 is None else 行名[行], 真单笔数=int(mr.sum()), 随机每次笔数_中位=int(np.median(sn)),
                                   真单风险pct_中位=round(float(np.median(RKr[mr])), 2), 随机风险pct_中位=round(float(np.median(RKc[抽们[0] & mcg])), 2),
                                   尺一_真单=round(r1, 3), 尺一_随机中位=round(float(np.median(s1)), 3), 尺一_随机5到95=f"{np.percentile(s1, 5):.3f}~{np.percentile(s1, 95):.3f}", 尺一_真单分位=round(float((s1 < r1).mean() * 100), 1),
                                   尺二_真单=round(r2, 4), 尺二_随机中位=round(float(np.median(s2)), 4), 尺二_随机5到95=f"{np.percentile(s2, 5):.4f}~{np.percentile(s2, 95):.4f}", 尺二_真单分位=round(float((s2 < r2).mean() * 100), 1),
                                   真单仓位封顶的比例pct=round(float((RKr[mr] < 2.5).mean() * 100), 1), 随机仓位封顶的比例pct=round(float((RKc[抽们[0] & mcg] < 2.5).mean() * 100), 1),
                                   尺二每笔实际冒险pct_真单=round(float(np.minimum(0.5, 0.2 * RKr[mr]).mean()), 3), 尺二每笔实际冒险pct_随机=round(float(np.minimum(0.5, 0.2 * RKc[抽们[0] & mcg]).mean()), 3),
                                   每笔R_真单=round(float((Pr[mr] / RKr[mr]).mean()), 3), 每笔R_随机中位=round(float(np.median([(Pc[m & mcg] / RKc[m & mcg]).mean() for m in 抽们[:50]])), 3)))
                print(段, Lb, 出场, len(re), len(cd), flush=True)
        # ---------- 表五 ----------
        d = pd.DataFrame(P3.找(H, L, C, A, Mk, 40, False, rnd), columns=["j", "t", "hi", "lo", "a"]); d["j"] = d.j.astype(int); d["t"] = d.t.astype(int)
        d = d[idx[d.t.values] >= a0].reset_index(drop=True)
        d["T"] = [P4.目标(H, A, int(j), int(t), hi, lo, a)[0] for j, t, hi, lo, a in zip(d.j, d.t, d.hi, d.lo, d.a)]
        n = C.shape[0]
        for 加, 加名 in ((1, "三笔加仓"), (0, "只做第一笔40%")):
            for 名, D_, U_, M_, S_, K_, 法 in 档们:
                r = np.array([走5(O, H, L, C, V, VA, A, RG, int(j), int(t), hi, lo, a, T, .4, .4, .2, 加, D_, U_, M_, S_, K_, 法) for j, t, hi, lo, a, T in zip(d.j, d.t, d.hi, d.lo, d.a, d["T"])])
                x = d[["j", "t"]].copy(); x["种类"] = r[:, 1].astype(int); x["A"] = r[:, 2]; x["d2"] = r[:, 3].astype(int); x["顶"] = r[:, 4]; x = x[x.种类 > 0]
                B = []
                for j, d2, 顶 in zip(x.j.values, x.d2.values, x.顶.values):
                    e = min(n, d2 + 61); cc = C[d2 + 1:e, j]; aa = A[d2:e - 1, j]; B.append(float(np.any(cc > 顶 + 0.25 * aa)))
                x["B"] = B
                for 种, 种名 in ((1, "盘涨上来（继续拿）"), (2, "不是盘涨（当天平掉一部分）")):
                    g = x[x.种类 == 种]
                    gg = np.random.default_rng(5); allA = x.A.values; allB = x.B.values; k_ = len(g)
                    dA = [allA[gg.choice(len(x), k_, replace=False)].mean() for _ in range(2000)]; dB = [allB[gg.choice(len(x), k_, replace=False)].mean() for _ in range(2000)]
                    T5.append(dict(段=段名[段], 加=加名, 档=名, 组=种名, 笔数=len(g), A_在场时真突破pct=round(g.A.mean() * 100, 1) if len(g) else None, B_60天内真突破pct=round(g.B.mean() * 100, 1) if len(g) else None,
                                   A_随便挑同样笔数的分位=round(float((np.array(dA) < g.A.mean()).mean() * 100), 1), B_随便挑同样笔数的分位=round(float((np.array(dB) < g.B.mean()).mean() * 100), 1)))
        print(段, "表五 done", flush=True)
    T4 = pd.DataFrame(T4); T4.to_csv(os.path.join(HERE, "核1214b_表四.csv"), index=False)
    T5 = pd.DataFrame(T5); T5.to_csv(os.path.join(HERE, "核1214b_表五.csv"), index=False)
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T4.to_string()); print(T5.to_string())
