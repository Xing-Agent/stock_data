# -*- coding: utf-8 -*-
"""跑批-5 · 12-15：《1115》同一批单子（跑批-3 回放.py 原样复制，只在「碰到等待区」那一步多算一样），按卡里真的出场办法重算：
进场 = 等待区挂单价 E（和《1115》一样，碰到就按 E 成交）；止损 S、第一目标 T1 冻在挂单那份计划上（和《1115》一样）。
出场：到 1.5 倍风险先平一半，止损挪到成本；剩下的到第一目标或被止损（成本价）；第一目标比 1.5 倍风险还近的，到第一目标整笔平。
碰到那天只查止损（和《1115》一样）；同一天既碰止损又到 1.5 倍 / 目标，算止损（保守）；60 个交易日还没走完的，第 60 天按收盘平掉剩下的。
不算成本，不算跳空（止损按止损价、目标按目标价成交，和《1115》一样）。
随机对照：同一只票随便挑 3 天按收盘进，止损、目标离进场的百分比和真单一样，同样的出场办法。
用法：python3 卡出场回放.py → 卡出场_单笔.parquet（再跑 出表.py）。"""
"""主-策略 12-14 21:30：「历史上这种走法出现过几次」。
把 skills_v2/xing-ta-master/scripts/key_levels.py 里 plan() 现在这套规则搬到美股个股日线上逐日回放（只读，skills_v2 一个字不动）。
每个交易日 t（这只票当天在池子里），只用 t 及以前的 240 根日线（和卡里一样，没有 5 分钟线时用日线找结构）：
  a = 14 天 ATR；摆动点左右各 5 根；一段至少 3 倍 ATR；强 >7.2 倍 ATR 从 0.382 起等、中 >4.6 倍从 0.5、弱从 0.618；底线 0.618；
  止损 = 0.618 外半个 ATR；第一目标 = 这一段终点；在近的一头进到第一目标不到 1.3 倍风险时，进场价改成刚好 1.3 倍的那个价（卡里就这么写）。
  状态「有效」（含「终点还没确认」）算一次；同一只票、同一方向、同一个起点的段只算第一次出现那天，价位就冻在那天。
之后：第二天起 60 个交易日内，价格碰到进场价（做多：最低 ≤ 进场价；跳空开在下面按开盘价成交）= 碰到等待区；
     碰到之前先越过第一目标 = 没碰到（价格自己走了）。
     碰到以后 60 个交易日内：先碰止损 / 先碰第一目标 / 两头都没到。碰到那天只查止损；同一天两头都碰算止损。
另一份：日线判成下跌（卡里的 regime：收盘 < 20 日线 < 50 日线且 20 日线向下）时的逆势多单（downtrend_long）：
  进场 = 下方最近支撑（一年内摆动低点并档），止损 = 支撑下一个日线 ATR，目标 = 上方最近压力和这段跌幅 0.382 里近的那个。
  1 小时止跌信号没有历史 1 小时线，没算，碰到支撑就算进。同一段下跌（做空那份计划的起点）只算第一次。
随机对照：同一只票随便挑一天按收盘进，止损、目标离进场的百分比和真单一样，60 天内先到哪头（每笔抽 10 次）；另报纯按距离算的「抛硬币」期望 = 止损距离 ÷（止损距离 + 目标距离）。
只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
TIERS = [0.382, 0.5, 0.618]; DEAD = 0.618; NWIN = 240; SW = 5; LEG = 3.0

def 摆动(H, L, n=SW):
    T = len(H); hs = np.zeros(T, bool); ls = np.zeros(T, bool)
    for i in range(n, T - n):
        wh = H[i - n:i + n + 1]; wl = L[i - n:i + n + 1]
        if H[i] == wh.max() and (H[i - n:i] < H[i]).all(): hs[i] = True
        if L[i] == wl.min() and (L[i - n:i] > L[i]).all(): ls[i] = True
    return hs, ls

def zigzag(pts, mm):
    piv = []
    for i, t, v in pts:
        if not piv: piv.append((i, t, v)); continue
        pi, pt, pv = piv[-1]
        if t == pt:
            if (t == "H" and v > pv) or (t == "L" and v < pv): piv[-1] = (i, t, v)
        elif abs(v - pv) >= mm: piv.append((i, t, v))
    return piv

def 并档(levels, width):
    out = []
    for i, v in sorted(levels, key=lambda x: x[1]):
        if out and v - out[-1]["hi"] <= width:
            g = out[-1]; g["vals"].append(v); g["hi"] = v; g["last"] = max(g["last"], i)
        else: out.append({"vals": [v], "hi": v, "last": i})
    return [(sum(g["vals"]) / len(g["vals"]), len(g["vals"]), g["last"]) for g in out]

def 计划(side, t, ws, H, L, C, TR, hsi, lsi, a):
    """照 key_levels.plan() 的价位部分。返回 None 或 dict。ws = 窗口第一根。"""
    pts = sorted([(i, "H", H[i]) for i in hsi] + [(i, "L", L[i]) for i in lsi])
    piv = zigzag(pts, LEG * a)
    we, wsx = ("H", "L") if side == "long" else ("L", "H")
    leg = None
    for k in range(len(piv) - 1, 0, -1):
        if piv[k][1] == we and piv[k - 1][1] == wsx: leg = (piv[k - 1], piv[k]); break
    if not leg: return None
    (si, _, sv), (ei, _, ev) = leg; prov = False
    if side == "long":
        seg = H[ei:t + 1]; m = ei + int(np.argmax(seg))
        if H[m] > ev: ei, ev, prov = m, H[m], True
    else:
        seg = L[ei:t + 1]; m = ei + int(np.argmin(seg))
        if L[m] < ev: ei, ev, prov = m, L[m], True
    rng = abs(ev - sv); sign = -1 if side == "long" else 1
    lvl = lambda f: ev + sign * f * rng
    if ei < t:
        if side == "long": ext = L[ei + 1:t + 1].min(); cdepth = (ev - C[ei + 1:t + 1].min()) / rng if rng else 0
        else: ext = H[ei + 1:t + 1].max(); cdepth = (C[ei + 1:t + 1].max() - ev) / rng if rng else 0
    else: ext = ev; cdepth = 0.0
    lo14 = max(ws, ei - 13); a_end = TR[lo14:ei + 1].mean() if ei >= ws else a
    mult = rng / a_end if a_end else 0
    grade = "强" if mult > 7.2 else "中" if mult > 4.6 else "弱"
    start = max({"强": .382, "中": .5, "弱": .618}[grade], .382)
    near, far = lvl(start), lvl(DEAD); stop = far + sign * 0.5 * a; t1 = ev
    ok = cdepth <= DEAD and not ((side == "long" and ext < sv) or (side == "short" and ext > sv))
    rr = abs(t1 - near) / abs(near - stop) if near != stop else None
    entry = near if (rr or 0) >= 1.3 else (t1 + 1.3 * stop) / 2.3
    return dict(ok=ok, prov=prov, si=si, sv=sv, ei=ei, ev=ev, grade=grade, mult=mult, near=near, far=far, stop=stop, t1=t1, rr=rr, entry=entry, f382=lvl(.382))

def 走(side, t, O, H, L, C, E, S, T1):
    """第二天起：60 天内碰进场价；碰到后 60 天内先到哪头。返回 (碰到?, 结果, 碰到日, 先越过目标没碰到?)  结果: 1 目标 / -1 止损 / 0 都没到 / 9 同日两头算止损"""
    n = len(C); hit = -1
    for d in range(t + 1, min(n, t + 61)):
        if not np.isfinite(C[d]): continue
        if side == "long":
            if L[d] <= E: hit = d; break
            if H[d] >= T1: return 0, None, -1, 1
        else:
            if H[d] >= E: hit = d; break
            if L[d] <= T1: return 0, None, -1, 1
    if hit < 0: return 0, None, -1, 0
    for d in range(hit, min(n, hit + 61)):
        if not np.isfinite(C[d]): continue
        if side == "long":
            sl = L[d] <= S; tg = H[d] >= T1 and d > hit
        else:
            sl = H[d] >= S; tg = L[d] <= T1 and d > hit
        if sl and tg: return 1, 9, hit, 0
        if sl: return 1, -1, hit, 0
        if tg: return 1, 1, hit, 0
    return 1, 0, hit, 0

def 随机(side, j, O, H, L, C, ok, ds, dt, rng, k=10):
    """同一只票随机挑 k 天按收盘进，止损 / 目标按百分比，60 天内先到哪头。返回先到目标的比例、先到止损的比例。"""
    cand = np.flatnonzero(ok); cand = cand[cand < len(C) - 61]
    if len(cand) == 0: return np.nan, np.nan
    g = t_ = s_ = 0
    for d0 in rng.choice(cand, k):
        e = C[d0]
        if side == "long": S, T1 = e * (1 - ds), e * (1 + dt)
        else: S, T1 = e * (1 + ds), e * (1 - dt)
        r = 0
        for d in range(d0 + 1, d0 + 61):
            if not np.isfinite(C[d]): continue
            sl = (L[d] <= S) if side == "long" else (H[d] >= S); tg = (H[d] >= T1) if side == "long" else (L[d] <= T1)
            if sl: r = -1; break
            if tg: r = 1; break
        g += 1; t_ += (r == 1); s_ += (r == -1)
    return t_ / g, s_ / g

def 结局(side, hit, H, L, C, S, T1):
    n = len(C)
    for d in range(hit, min(n, hit + 61)):
        if not np.isfinite(C[d]): continue
        if side == "long": sl = L[d] <= S; tg = H[d] >= T1 and d > hit
        else: sl = H[d] >= S; tg = L[d] <= T1 and d > hit
        if sl and tg: return 9
        if sl: return -1
        if tg: return 1
    return 0


def 卡出场(side, hit, H, L, C, E, S, T1, start_day_check_stop_only=True):
    """返回 (R 倍数, 怎么走的)。R 按一整笔算（平一半的部分按一半权重）。"""
    n = len(C); risk = abs(E - S)
    if not (risk > 0): return np.nan, "风险为零"
    sg = 1 if side == "long" else -1
    P1 = E + sg * 1.5 * risk; half = False; stop = S; last = hit
    def 到(x, lvl): return (H[x] >= lvl) if sg == 1 else (L[x] <= lvl)
    def 破(x, lvl): return (L[x] <= lvl) if sg == 1 else (H[x] >= lvl)
    rT1 = sg * (T1 - E) / risk
    for d in range(hit, min(n, hit + 61)):
        if not np.isfinite(C[d]): continue
        last = d
        if d == hit:
            if 破(d, S): return -1.0, "止损"
            continue
        if not half:
            if 破(d, S): return -1.0, "止损"
            if rT1 <= 1.5 and 到(d, T1): return rT1, "第一目标比 1.5 倍近，整笔到目标"
            if 到(d, P1):
                half = True
                if 到(d, T1): return 0.75 + 0.5 * rT1, "平一半后剩下的到目标（同一天）"
                continue
        else:
            if 破(d, E): return 0.75, "平一半后剩下的在成本走掉"
            if 到(d, T1): return 0.75 + 0.5 * rT1, "平一半后剩下的到目标"
    rc = sg * (C[last] - E) / risk
    return (0.75 + 0.5 * rc, "平一半后 60 天到期按收盘") if half else (rc, "60 天到期按收盘")

def 卡随机(side, j, O, H, L, C, ok, ds, dt, rng, k=3):
    cand = np.flatnonzero(ok); cand = cand[cand < len(C) - 61]
    if len(cand) == 0: return np.nan, np.nan
    rs = []
    for d0 in rng.choice(cand, k):
        e = C[d0]
        S, T1 = (e * (1 - ds), e * (1 + dt)) if side == "long" else (e * (1 + ds), e * (1 - dt))
        r, _ = 卡出场(side, d0, H, L, C, e, S, T1)
        if np.isfinite(r): rs.append(r)
    return (float(np.mean([x > 0 for x in rs])), float(np.mean(rs))) if rs else (np.nan, np.nan)

def 一只(args):
    """每天收盘照当天的 K 线重算一遍计划（和用户每天来问一样），挂单价用前一天收盘算出来的；第二天最低碰到就算碰到等待区，止损、目标冻在挂单那份计划上。
    同一只票、同一方向、同一个起点的段只算一次。没碰到就结束的三种：计划不再有效 / 换了一段 / 挂了 60 天没碰到。"""
    段, j = args
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
    O, H, L, C = (z[k][:, j].astype(float) for k in ("O", "H", "L", "C")); Mk = z["M"][:, j]; idx = pd.to_datetime(z["idx"])
    a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); 段内 = np.asarray(idx >= a0); okd = 段内 & Mk & np.isfinite(C)
    fin = np.isfinite(C) & np.isfinite(H) & np.isfinite(L)
    if fin.sum() < 300: return [], []
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    hs, ls = 摆动(np.where(fin, H, -np.inf), np.where(fin, L, np.inf))
    ma20 = pd.Series(C).rolling(20).mean().to_numpy(); ma50 = pd.Series(C).rolling(50).mean().to_numpy()
    rng = np.random.default_rng(1215 + j); hidx = np.flatnonzero(hs); lidx = np.flatnonzero(ls)
    done = {"long": set(), "short": set(), "dt": set()}; st = {"long": None, "short": None, "dt": None}; out = []; out_dt = []
    def 记(kind, s, touched, res, why, ds=np.nan, dt=np.nan, hit=-1):
        rt = rs = np.nan
        if touched:
            sd = "long" if kind == "dt" else kind
            cr, cw = 卡出场(sd, hit, H, L, C, s["E"], s["S"], s["T1"]); rw, rr = 卡随机(sd, j, O, H, L, C, okd & fin, ds, dt, rng)
            rt, rs = (cr, cw), (rw, rr, hit)
        if kind == "dt": out_dt.append((段, j, s["t0"], s["够"], touched, res, why, ds, dt, rt, rs, s["天"]))
        else: out.append((段, j, s["t0"], kind, s["grade"], s["prov"], s["rr够"], touched, res, why, ds, dt, rt, rs, s["天"]))
        done[kind].add(s["key"]); st[kind] = None
    for t in np.flatnonzero(段内):
        # 1) 先拿昨天收盘挂的单子查今天这根
        if fin[t]:
            for kind in ("long", "short", "dt"):
                s = st[kind]
                if s is None: continue
                E, S, T1 = s["E"], s["S"], s["T1"]; sd = "short" if kind == "short" else "long"
                if (sd == "long" and L[t] <= E) or (sd == "short" and H[t] >= E):
                    记(kind, s, 1, 结局(sd, t, H, L, C, S, T1), "", abs(E - S) / E, abs(T1 - E) / E, t)
        ws = t - NWIN + 1
        okw = ws >= 0 and fin[ws:t + 1].all()
        a = TR[t - 13:t + 1].mean() if okw else np.nan
        if not (a > 0): okw = False
        if okw:
            hsi = hidx[(hidx >= ws + SW) & (hidx <= t - SW)]; lsi = lidx[(lidx >= ws + SW) & (lidx <= t - SW)]
        P = {}
        for side in ("long", "short"):
            p = 计划(side, t, ws, H, L, C, TR, hsi, lsi, a) if okw else None
            P[side] = p
            s = st[side]; good = p is not None and p["ok"]
            if s is not None:
                if good and p["si"] == s["key"]:
                    s["E"], s["S"], s["T1"] = p["entry"], p["stop"], p["t1"]; s["天"] += 1
                    if s["天"] > 60: 记(side, s, 0, None, "挂了 60 天没碰到")
                else:
                    记(side, s, 0, None, "计划不再有效" if not good else "换了一段")
            if st[side] is None and good and okd[t] and p["si"] not in done[side]:
                st[side] = dict(key=p["si"], t0=t, grade=p["grade"], prov=p["prov"], rr够=p["rr"] is not None and p["rr"] >= 1.3, E=p["entry"], S=p["stop"], T1=p["t1"], 天=0)
        # 2) 下跌行情逆势多单
        s = st["dt"]; good = False
        if okw and C[t] < ma20[t] < ma50[t] and ma20[t] < ma20[t - 3]:
            sp = P["short"]; last = C[t]
            sup = [v for v, c, i in 并档([(i, L[i]) for i in lsi], 0.5 * a) if v < last]
            res_ = [v for v, c, i in 并档([(i, H[i]) for i in hsi], 0.5 * a) if v > last]
            if sup:
                s1 = round(max(sup), 2); f382 = sp["f382"] if sp else None
                R = sorted(set([round(v, 2) for v in res_] + ([f382] if f382 and f382 > last else [])))
                if R:
                    good = True; key = ("段", sp["si"]) if sp else ("支撑", s1); E, S, T1 = s1, s1 - a, R[0]
        if s is not None:
            if good and key == s["key"]:
                s["E"], s["S"], s["T1"] = E, S, T1; s["天"] += 1
                if s["天"] > 60: 记("dt", s, 0, None, "挂了 60 天没碰到")
            else:
                记("dt", s, 0, None, "不再判下跌或没有支撑 / 压力" if not good else "换了一段")
        if st["dt"] is None and good and okd[t] and key not in done["dt"]:
            st["dt"] = dict(key=key, t0=t, 够=(T1 - E) / (E - S) >= 1.3, E=E, S=S, T1=T1, 天=0)
    for kind in ("long", "short", "dt"):
        if st[kind] is not None: 记(kind, st[kind], 0, None, "数据到头")
    return out, out_dt

if __name__ == "__main__":
    jobs = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); N = z["C"].shape[1]
        jobs += [(段, j) for j in range(N) if z["M"][:, j].any()]
    A, B = [], []
    with Pool(2) as pl:
        for i, (o, od) in enumerate(pl.imap_unordered(一只, jobs, chunksize=8)):
            A += o; B += od
            if i % 300 == 0: print(i, len(jobs), len(A), len(B), flush=True)
    A = pd.DataFrame(A, columns=["段", "j", "t", "方向", "强弱", "终点未确认", "rr够1点3", "碰到", "结果", "没碰到为什么", "止损距", "目标距", "卡", "随机", "挂了几天"])
    B = pd.DataFrame(B, columns=["段", "j", "t", "倍数够1点3", "碰到", "结果", "没碰到为什么", "止损距", "目标距", "卡", "随机", "挂了几天"])
    for X in (A, B):
        X["R"] = [c[0] if isinstance(c, tuple) else np.nan for c in X.卡]; X["怎么走的"] = [c[1] if isinstance(c, tuple) else None for c in X.卡]
        X["随机赚钱占比"] = [c[0] if isinstance(c, tuple) else np.nan for c in X.随机]; X["随机平均R"] = [c[1] if isinstance(c, tuple) else np.nan for c in X.随机]
        X["碰到日"] = [c[2] if isinstance(c, tuple) else -1 for c in X.随机]
        X.drop(columns=["卡", "随机"], inplace=True)
    A.to_parquet(os.path.join(HERE, "卡出场_单笔.parquet"), index=False); B.to_parquet(os.path.join(HERE, "卡出场_逆势单_单笔.parquet"), index=False)
    print("done", len(A), len(B))
