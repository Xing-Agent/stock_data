# -*- coding: utf-8 -*-
"""对冲保命的随机对照：保命状态（利差升≥0.8 那版）整段在本段日子里随机平移（首尾接起来，保命天数和每一段长短都不变），重跑 200 次。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.argv = ["x"]
src = open(os.path.join(HERE, "对冲保命_1206.py"), encoding="utf-8").read().split("rows = []; 曲线 = {}")[0]
g = {"__file__": os.path.join(HERE, "对冲保命_1206.py"), "__name__": "x"}; exec(compile(src, "对冲", "exec"), g)
rng = np.random.default_rng(9934); out = []
for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
    z = np.load(os.path.join(g["D1"], f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
    idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(g["D1"], f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
    d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]
    JJ = ev.j.to_numpy(np.int64); K950 = -ev.adv60.fillna(0).to_numpy(); 强 = ev.强_老.to_numpy()
    Q, _, ED, EF, EP, RPS, A0, _, _ = g["G"].造单(数, ev, "老规矩", "老", 0)
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    ed[Q], ef[Q], ep[Q], rps[Q], ok[Q] = ED, EF, EP, RPS, True
    a0前 = np.where(ok, 数["ATR"][np.maximum(ed[:, 0] - 1, 0), JJ], np.nan); 用 = ok & (强 <= 0.2)
    dix = pd.DatetimeIndex(idx.astype("datetime64[ns]")); spyr = g["sc"].pct_change().reindex(dix).fillna(0).to_numpy()
    s_, _ = g["状态"](0.8); 真 = s_.reindex(dix).ffill().fillna(False).to_numpy(bool)
    def 跑(保, h):
        k = np.where(ok, ed[:, 0], 0); M = np.where(ok & 保[np.maximum(k - 1, 0)], 0.4, 1.0)
        eq, npos, inv, ntr = g["Z"].账户全(C, ed, ef, ep, rps, a0前, JJ, K950, 用, M, 数["tb3"], d0, d1, 2, 0.0005, 1e9)
        if h > 0:
            r = np.zeros(len(eq)); r[d0 + 1:d1 + 1] = eq[d0 + 1:d1 + 1] / eq[d0:d1] - 1
            hed = np.zeros(len(eq)); hed[d0 + 1:d1 + 1] = np.where(保[d0:d1], h * inv[d0:d1] * (-spyr[d0 + 1:d1 + 1] - 0.0089 / 252), 0.0)
            eq = eq.copy(); eq[d0:d1 + 1] = eq[d0] * np.cumprod(1 + np.r_[0, (r + hed)[d0 + 1:d1 + 1]])
        m = g["A1"].量(eq, idx, None, d0, d1); return m["年化pct"], m["最深回撤pct"]
    for h in (0.0, 0.5):
        真年, 真撤 = 跑(真, h); 年 = []; 撤 = []
        for _ in range(200):
            sh = rng.integers(1, d1 - d0); 保 = 真.copy(); 保[d0:d1 + 1] = np.roll(真[d0:d1 + 1], sh)
            y, d = 跑(保, h); 年.append(y); 撤.append(d)
        年 = np.array(年); 撤 = np.array(撤)
        out.append(dict(段=段, 反向标普=h, 真年化=真年, 随机年化中位=np.median(年), 真年化排在随机分位=(年 < 真年).mean() * 100,
                        真最深回撤=真撤, 随机回撤中位=np.median(撤), 真回撤浅于随机的比例=(撤 < 真撤).mean() * 100))
        print(out[-1], flush=True)
pd.DataFrame(out).to_csv(os.path.join(HERE, "out/对冲随机.csv"), index=False, encoding="utf-8-sig")
