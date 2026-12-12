# -*- coding: utf-8 -*-
"""盯-12 止盈：到了核心位置先平一部分（预备-盯盘，2026-12-12，北京时间）。

单子：默认做法（对照 1）2016–2021 那批，执行照《1166》「现在的做法·1h」（1 小时线一根一根走，挂单进、盘中止损、1.5 倍风险挂限价平一半、剩下挪成本、最多 120 天）。
改的只有一处：
  成交那天收完（止损也是那时定的），用到那天为止的日线找核心位置（定义同盯-10：位置_1212.py 里的区间顶，区间 ≥ 20 根、高度 ≥ 3 个日线 ATR）。
  如果「进场价 < 核心位置 ≤ 第一目标 + X 倍风险」（X = 0 / 0.5 / 1，任务单写的是「再往上不远」，没给数，三档全报），
  就把「1.5 倍风险平一半」换成「到核心位置挂限价平 f」（f = 1/3、1/2、2/3），平完止损挪到成本，剩下的照旧。有好几条取最低那条（最先碰到的）。
  范围里没有核心位置的单子不变。
大型突破（单独看）：突破那天（收完）满足三样 —— 突破那天收盘高过前 300 个交易日（约 60 周）的最高价；收盘在 150 日均线上面、150 日均线比 20 天前高（30 周线用 150 日线近似）；
  收盘在 50 日线上面、50 日线比 10 天前高。（「突破价」= 突破那天的收盘价；箱顶本身就在前 300 天里，所以用收盘比）这一撮逐笔列「提前平」和「不提前平」。
用法：python3 止盈核心_1212.py   输出 out/盯12_*.csv / json
"""
import os, sys, importlib.util, json, time
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE)
import 位置_1212 as W
sp = importlib.util.spec_from_file_location("盯执行", os.path.join(ROOT, "probe/盯盘执行_1212/盯执行_1212.py")); X = importlib.util.module_from_spec(sp); sp.loader.exec_module(X)
D, ev, syms, idx, C, H, L, O, ATR, nd, Q, FEE = X.D, X.ev, X.syms, X.idx, X.C, X.H, X.L, X.O, X.ATR, X.nd, X.Q, X.FEE
当天 = X.当天


def 核心_某天(j, y, k=3):
    """股票 j，用到第 y 天收完（含）为止的日线，返回区间顶的列表 [(P, 高度ATR)]。"""
    c = C[:y + 1, j]; ok = np.isfinite(c)
    if ok.sum() < 60: return []
    st = int(np.argmax(ok))
    h, l, c = H[st:y + 1, j], L[st:y + 1, j], C[st:y + 1, j]
    if not np.isfinite(c).all():
        good = np.isfinite(c) & np.isfinite(h) & np.isfinite(l)
        last_bad = np.flatnonzero(~good)
        st2 = last_bad[-1] + 1
        h, l, c = h[st2:], l[st2:], c[st2:]
        if len(c) < 60: return []
    d = pd.DataFrame({"H": h, "L": l, "C": c}); A = W.atr14(d)
    yy = len(c) - 1
    if not np.isfinite(A[yy]) or A[yy] <= 0: return []
    out = []
    n = W.N_SW
    for i in range(max(n, yy - W.最老), yy - n + 1):
        if not (h[i] == h[i - n:i + n + 1].max() and (h[i - n:i] < h[i]).all()): continue
        P = h[i]
        if (c[i + 1:yy + 1] > P).any(): continue
        a = i
        while a - 1 >= 0 and i - (a - 1) <= W.最长左 and c[a - 1] <= P: a -= 1
        if yy - a + 1 < W.最短区间: continue
        ht = (P - l[a:yy + 1].min()) / A[yy]
        if ht >= k: out.append((P, ht))
    return out


def 一笔(q, P核=None, f=0.5):
    """照 X.一笔(粒='1h') 的「现在的做法」，只是第一目标换成 P核、平掉 f。P核=None 就是原样（1.5R 平一半）。"""
    r = ev.iloc[q]; j = int(r.j); t = int(r.t); lim = -1.0
    if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
    if lim < 0:
        k, E = t, C[t, j]
    else:
        k = -1
        for d in range(t + 1, min(nd, t + 21)):
            o, h, l, c, st, real = 当天(j, d, "1h")
            for b in range(len(o)):
                if l[b] <= lim: k, E = d, min(o[b], lim); break
            if k >= 0: break
        if k < 0: return None
    a = ATR[k, j]; S = L[k, j] - 0.5 * a
    if not (E - S > 0) or not np.isfinite(S): return None
    risk = E - S; tgt = E + 1.5 * risk; frac = 0.5
    if P核 is not None:
        tgt, frac = P核, f
    stp = S; half = False; legs = [(k, 1.0, E)]; last = k; 打回 = False
    for d in range(k + 1, min(nd, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        o, h, l, c, st, real = 当天(j, d, "1h")
        待挪 = False; done = False
        for b in range(len(o)):
            if 待挪: stp = max(stp, E); 待挪 = False
            if l[b] <= stp:
                px = min(o[b], stp); legs.append((d, -9.0, px)); done = True
                if half and stp >= E: 打回 = True
                break
            if (not half) and h[b] >= tgt:
                legs.append((d, -frac, max(o[b], tgt))); half = True; 待挪 = True
        if done: break
        if 待挪: stp = max(stp, E)
    else:
        legs.append((last, -9.0, C[last, j]))
    if legs[-1][1] != -9.0: legs.append((last, -9.0, C[last, j]))
    sh = 1.0; pnl = 0.0; fees = E * FEE
    for (d_, f_, p_) in legs[1:]:
        x = -f_ if f_ > -1 else sh
        pnl += x * (p_ - E); fees += x * p_ * FEE; sh -= x
    return dict(q=q, 票=syms[j], j=j, t=t, k=k, E=E, S=S, risk=risk, legs=legs,
                R=(pnl - fees) / risk, pct=(pnl - fees) / E * 100, 平了=half, 打回=打回, 年=int(str(idx[k])[:4]), 出日=legs[-1][0])


def 大型突破(q):
    r = ev.iloc[q]; j = int(r.j); t = int(r.t)
    if t < 320: return False
    hh = np.nanmax(H[t - 300:t, j]) if np.isfinite(H[t - 300:t, j]).sum() > 250 else np.nan
    c = C[:t + 1, j]
    ma150 = np.nanmean(c[t - 149:t + 1]); ma150b = np.nanmean(c[t - 169:t - 19])
    ma50 = np.nanmean(c[t - 49:t + 1]); ma50b = np.nanmean(c[t - 59:t - 9])
    return bool(np.isfinite(hh) and c[t] > hh and c[t] > ma150 and ma150 > ma150b and c[t] > ma50 and ma50 > ma50b)


if __name__ == "__main__":
    t0 = time.time()
    base = {q: 一笔(q) for q in Q}
    base = {q: v for q, v in base.items() if v is not None}
    print("原样成交", len(base), round(time.time() - t0), flush=True)
    # 每笔找核心位置（成交那天收完）
    info = []
    for q, v in base.items():
        lv = 核心_某天(v["j"], v["k"])
        info.append(dict(q=q, 顶=[p for p, _ in lv if p > v["E"]], E=v["E"], risk=v["risk"], 大型=大型突破(q)))
    I = pd.DataFrame(info).set_index("q")
    rows = []; 账 = []
    df0 = pd.DataFrame(base.values()).assign(组="原样", X=np.nan, f=np.nan, 有核心=False)
    a0 = X.账户(df0.assign(成交=True), "原样"); 账.append(dict(组="原样", **{k_: a0[k_] for k_ in a0 if k_ != "组"}))
    rows.append(df0)
    for Xr in (0.0, 0.5, 1.0):
        for f in (1 / 3, 0.5, 2 / 3):
            out = []
            for q, v in base.items():
                tg = v["E"] + (1.5 + Xr) * v["risk"]
                c = [p for p in I.at[q, "顶"] if p <= tg]
                if c:
                    w = 一笔(q, P核=min(c), f=f); w["有核心"] = True
                else:
                    w = dict(v); w["有核心"] = False
                out.append(w)
            df = pd.DataFrame(out).assign(组="核心平%.2f·X=%.1f" % (f, Xr), X=Xr, f=f)
            a = X.账户(df.assign(成交=True), df.组.iloc[0]); 账.append(dict(组=df.组.iloc[0], **{k_: a[k_] for k_ in a if k_ != "组"}))
            rows.append(df)
            print(df.组.iloc[0], "有核心", int(df.有核心.sum()), "账户", a["年化pct"], a["最深亏损pct"], round(time.time() - t0), flush=True)
    A_ = pd.concat(rows, ignore_index=True)
    A_["大型"] = A_.q.map(I.大型)
    A_.drop(columns=["legs"]).to_parquet(os.path.join(OUT, "盯12_逐笔_1212.parquet"))
    pd.DataFrame(账).to_json(os.path.join(OUT, "盯12_账户_1212.json"), force_ascii=False, orient="records", indent=1)
    I.assign(顶=I.顶.astype(str)).to_csv(os.path.join(OUT, "盯12_每笔核心位置_1212.csv"), encoding="utf-8-sig")
    print("DONE", round(time.time() - t0))
