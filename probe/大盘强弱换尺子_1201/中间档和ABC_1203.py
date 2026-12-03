# -*- coding: utf-8 -*-
"""《958》=《816》第 1、4 条（丁 · 2026-12-03）

① 中间档账户：只做收盘 ≥5 美元、20 日日均成交额 ≥500 万的；仓位照 952 套（单只最多 10%、1% 风险 ÷ 1.5 倍 ATR、空钱算国债利息）；
   滑点 + 手续费单边 15 个基点（另给一版 5 个基点，好分清是门槛的事还是滑点的事）。
   「等回踩」和「等回踩 + 强弱老前 20%」，和 950 套、952 套并排。
   现有单子按「谁在带 × 大票小票」分格报单笔；风格倾斜（对路 ×1.2、不对路 ×0.8 风险）进账户。
② A / B / C 机会分档：四样里中几样（突破前波动收窄、突破当天放量 ≥2 倍、和当前风格对路、止损紧 ≤0.6 ATR），
   中 3~4 样 A、2 样 B、0~1 样 C。先报单笔是不是 A > B > C，再进账户：每笔亏 1.5% / 1% / 0.5%，所有持仓的总风险不超过 8%
   （挪到成本以后那只不算风险）。相邻档：分档线三档、仓位三档、总风险 6% / 10%。和固定 1% 比。止损上限 3 ATR / 11%、2 ATR / 7% 各一版。
每样都按 Lin 12-03 的三样条件分开报（标普在 200 日线上下、谁在带、稳 / 标准 / 妖），不到 100 笔的标出来。
用法：python3 中间档和ABC_1203.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out8"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); B = G.B
起始 = 1_000_000.0


@njit(cache=True)
def 账户全(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, M, tb, d0, d1, 套, fee, 风险顶):
    """套 0 = 950 套（单只 ≤20%、1%×M 风险 ÷ 每股风险）；套 1 = 952 套 / 中间档（单只 ≤10%、1%×M 风险 ÷ 1.5 ATR、空钱算利息）。
    fee = 单边成本；风险顶 = 所有还没挪到成本的持仓，按进场时「股数 × 每股风险」加起来不超过净值的这个比例。最多 10 只。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0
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
        if 套 == 1 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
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
        tot = 0.0
        for u in range(nact): tot += rk[act[u]]
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 10: break
            q = buck[b]; px = EP[q, 0]; r1 = 0.01 * M[q]
            if r1 <= 0: continue
            if 套 == 0:
                if not (RPS[q] > 0): continue
                full = eqprev * r1 / RPS[q]
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            elif 套 == 1:
                if not (A0[q] > 0): continue
                full = min(0.10 * eqprev / px, r1 * eqprev / (1.5 * A0[q]))
            else:                                   # 套 2：950 套，但下单量不看成交那天的最低（那要收盘才知道），按 0.8 ATR 当每股风险
                if not (A0[q] > 0): continue
                full = eqprev * r1 / (0.8 * A0[q])
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            cost = full * px * (1 + fee)
            if cost > cash: full = cash / (px * (1 + fee)); cost = cash
            if full * px < 0.002 * eqprev: continue
            if tot + full * RPS[q] > 风险顶 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1; rk[q] = full * RPS[q]; tot += rk[q]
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
    return eq, npos, inv, ntr


def 统计(P, R, D, 名=None):
    P = np.asarray(P); R = np.asarray(R); D = np.asarray(D); ok = np.isfinite(P); P, R, D = P[ok], R[ok], D[ok]
    if len(P) == 0: return dict(笔数=0)
    g = P[P > 0].sum(); l = -P[P < 0].sum()
    return dict(笔数=len(P), 不到100笔="⚠" if len(P) < 100 else "", 每笔pct=round(float(P.mean()), 2), 每笔R=round(float(R.mean()), 3),
                赚钱占比pct=round(float((P > 0).mean() * 100), 1), 利润因子=round(float(g / l), 2) if l > 0 else np.nan, 拿几天=round(float(D.mean()), 1))


if __name__ == "__main__":
    acc = []; one = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "tb3", "idx")}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        cd = pd.read_parquet(os.path.join(HERE, f"条件_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Q, 再, ED, EF, EP, RPS, A0, JJ, _ = G.造单(数, ev, "老规矩", "老", 0); R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(len(Q), bool))
        e_ = ev.iloc[Q].reset_index(drop=True); c_ = cd.iloc[Q].reset_index(drop=True); N = len(Q)
        价 = e_.收盘.to_numpy(); adv20 = e_.adv20.to_numpy(); 强 = (e_.强_老 <= 0.2).to_numpy()
        f950 = np.ones(N, bool); f952 = (价 >= 10) & (adv20 >= 2e7); f中 = (价 >= 5) & (adv20 >= 5e6)
        K950 = -e_.adv60.fillna(0).to_numpy(); K952 = e_.强_新.fillna(1.0).to_numpy()
        宽ATR = RPS / A0; 宽pct = RPS / EP[:, 0]
        对路 = c_.对路.to_numpy()
        套们 = (("950套", 0, f950, K950, 0.0005), ("950套·下单不偷看", 2, f950, K950, 0.0005), ("952套", 1, f952, K952, 0.0005), ("中间档·单边15bp", 1, f中, K952, 0.0015), ("中间档·单边5bp", 1, f中, K952, 0.0005))

        def 账(部分, 组, 用, M, 套名, 套, f, K, fee, 顶=1e9):
            eq, npos, inv, ntr = 账户全(数["C"], ED, EF, EP, RPS, A0, JJ, K, 用 & f, M, 数["tb3"], d0, d1, 套, fee, 顶)
            m = A1.量(eq, idx, None, d0, d1)
            acc.append(dict(段=段名, 部分=部分, 账户=套名, 组=组, 候选笔数=int((用 & f).sum()), **m, 年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                            平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1)))

        def 单(部分, 组, m, 条件列=True, 额外成本=0.0):
            base = dict(段=段名, 部分=部分, 组=组)
            one.append({**base, "条件": "全部", **统计(P[m] - 额外成本, R[m], D[m])})
            if 条件列 and 组 in ("950套那批（全部）",) or (条件列 and "默认" in 组):
                for col in ("标普200", "带", "类别"):
                    for v in sorted(c_[col].unique()):
                        mm = m & (c_[col] == v).to_numpy(); one.append({**base, "条件": f"{col}:{v}", **统计(P[mm] - 额外成本, R[mm], D[mm])})

        一 = np.ones(N)
        # ① 中间档账户
        for 套名, 套, f, K, fee in 套们:
            账("①中间档", "等回踩", np.ones(N, bool), 一, 套名, 套, f, K, fee)
            账("①中间档", "等回踩+强弱老前20%", 强, 一, 套名, 套, f, K, fee)
            账("①中间档", "风格倾斜：对路×1.2、不对路×0.8", np.ones(N, bool), np.where(对路, 1.2, 0.8), 套名, 套, f, K, fee)
            账("①中间档", "风格倾斜1.3/0.7", np.ones(N, bool), np.where(对路, 1.3, 0.7), 套名, 套, f, K, fee)
            账("①中间档", "风格倾斜1.1/0.9", np.ones(N, bool), np.where(对路, 1.1, 0.9), 套名, 套, f, K, fee)
        单("①单笔", "950套那批（全部）", f950); 单("①单笔", "中间档那批（扣单边15bp）", f中, 额外成本=0.2); 单("①单笔", "952套那批", f952)
        单("①单笔", "中间档里被952筛掉的（扣单边15bp）", f中 & ~f952, 额外成本=0.2)
        for 带 in ("小票带", "大科技带"):
            for 大小 in ("大票", "小票"):
                m = (c_.带 == 带).to_numpy() & (c_.大小 == 大小).to_numpy()
                单("①谁在带×大小", f"{带}×{大小}", m, 条件列=False)
        单("①对路", "对路", 对路); 单("①对路", "不对路", ~对路)
        # ② A / B / C
        for 档, (xs, xv, xr) in (("分档线·默认（收窄≤0.8、放量≥2、止损≤0.6ATR）", (0.8, 2.0, 0.6)), ("分档线·偏严（0.7、2.5、0.5）", (0.7, 2.5, 0.5)), ("分档线·偏宽（0.9、1.5、0.7）", (0.9, 1.5, 0.7))):
            n4 = (c_.收窄比.to_numpy() <= xs).astype(int) + (c_.放量倍数.to_numpy() >= xv).astype(int) + 对路.astype(int) + (宽ATR <= xr).astype(int)
            级 = np.where(n4 >= 3, "A", np.where(n4 == 2, "B", "C"))
            for g in "ABC": 单("②ABC单笔", f"{档}|{g}", 级 == g)
            for g in "ABC": 单("②ABC单笔·上限3ATR或11%", f"{档}|{g}", (级 == g) & (宽ATR <= 3) & (宽pct <= 0.11), 条件列=False)
            if 档.startswith("分档线·默认"):
                for 上限, xa, xp in (("3ATR或11%", 3.0, 0.11), ("2ATR或7%", 2.0, 0.07)):
                    用 = (宽ATR <= xa) & (宽pct <= xp)
                    for 套名, 套, f, K, fee in 套们[:4]:
                        账("②ABC账户", f"固定1%|{上限}", 用, 一, 套名, 套, f, K, fee)
                        账("②ABC账户", f"固定1%+总风险8%|{上限}", 用, 一, 套名, 套, f, K, fee, 0.08)
                        for 名, (mA, mB, mC), 顶 in (("ABC 1.5/1/0.5 总8%", (1.5, 1.0, 0.5), 0.08), ("ABC 1.25/1/0.75 总8%", (1.25, 1.0, 0.75), 0.08),
                                                    ("ABC 2/1/0.5 总8%", (2.0, 1.0, 0.5), 0.08), ("ABC 1.5/1/0.5 总6%", (1.5, 1.0, 0.5), 0.06), ("ABC 1.5/1/0.5 总10%", (1.5, 1.0, 0.5), 0.10)):
                            Mx = np.where(级 == "A", mA, np.where(级 == "B", mB, mC))
                            账("②ABC账户", f"{名}|{上限}", 用, Mx, 套名, 套, f, K, fee, 顶)
            else:
                用 = (宽ATR <= 3) & (宽pct <= 0.11); Mx = np.where(级 == "A", 1.5, np.where(级 == "B", 1.0, 0.5))
                for 套名, 套, f, K, fee in 套们[:4]: 账("②ABC账户", f"ABC 1.5/1/0.5 总8%|3ATR或11%|{档}", 用, Mx, 套名, 套, f, K, fee, 0.08)
        print(段, "done", flush=True)
        pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
