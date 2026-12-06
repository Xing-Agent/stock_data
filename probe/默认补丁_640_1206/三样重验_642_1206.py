# -*- coding: utf-8 -*-
"""《642》跑批-2：在新的成交门槛下重验三样，再加两种不靠挂单的买法。引擎外。两段各报，只给数字。
成交门槛：主用「跌穿 1 分钱（原始价）」，老算法、跌穿 0.1% 并排（《641》）。默认做法和账户同《640》《641》（丁《961》不偷看那套）。
  ① 只做强弱前 20% 对 不挑（加随机对照：从全部成交单里随机挑和前 20% 一样多的，跑账户 300 次）；
  ② 等回踩（挂单）对 突破第二天开盘买（止损 = 进场那天最低 − 0.5 ATR，收盘后才挂，和默认一样）；
  ③ 1.5 倍风险平一半、剩下挪成本（老规矩）对 不分批：
       不分批 A = 到 1.5 倍风险不卖、只把止损挪到成本，最多 120 天；不分批 B = 到 1.5 倍风险全卖；
  两种不靠挂单的买法（都只做强弱前 20%）：
     (a) 最低价回踩到挂单价（门槛照主档）那天以后，第二天开盘买；
     (b) 回踩到位、而且当天收盘站在挂单价上方，第二天开盘买。
  下单那一刻知道什么：(a)(b) 都在回踩那天收盘以后才认、第二天开盘进；「第二天开盘买」不看第二天的任何价。止损都是进场那天最低 − 0.5 ATR，收盘后才挂、第二天起作用。"""
import os, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("门", os.path.join(HERE, "成交门槛_641_1206.py")); 门 = importlib.util.module_from_spec(sp); sp.loader.exec_module(门)
补 = 门.补; A1, B, G, Z = 补.A1, 补.B, 补.G, 补.Z; rng = np.random.default_rng(642)


def 出场(数, 方式, j, k, E, S):
    if 方式 == "老规矩": return G.出一单(数, "老规矩", j, k, E, S)
    O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]; n = C.shape[0]; ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
    ed[0] = k; ef[0] = 1.0; ep[0] = E; risk = E - S; tgt = E + 1.5 * risk; st = S; be = False; last = k
    for d in range(k + 1, min(n, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        if L[d, j] <= st:
            ed[1] = d; ef[1] = -9.0; ep[1] = st if np.isnan(O[d, j]) else min(O[d, j], st); return ed, ef, ep
        if H[d, j] >= tgt:
            if 方式 == "不分批B":
                ed[1] = d; ef[1] = -9.0; ep[1] = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); return ed, ef, ep
            if not be: be = True; st = E
    ed[1] = last; ef[1] = -9.0; ep[1] = C[last, j]; return ed, ef, ep


def 造单(数, ev, 门槛, 买法, 出法):
    """门槛：老 / 分 / 千。买法：挂单 / 次日开盘（突破第二天）/ 回踩次日 / 站上次日。"""
    O, L, C, ATR, F = 数["O"], 数["L"], 数["C"], 数["ATR"], 数["F"]; nd = C.shape[0]; nE = len(ev)
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); a0 = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        k = -1
        if 买法 == "次日开盘":
            if t + 1 < nd and np.isfinite(O[t + 1, j]): k = t + 1; E = O[k, j]
        elif lim < 0:
            if 买法 == "挂单": k, E = t, C[t, j]                         # 没有合深度的：突破当天收盘买（和默认一样）
        else:
            for d in range(t + 1, min(nd, t + 21)):
                if not np.isfinite(L[d, j]): continue
                δ = 0.0 if 门槛 == "老" else (0.01 / F[d, j] if 门槛 == "分" else 0.001 * lim)
                碰 = L[d, j] <= lim - δ
                if 买法 == "挂单":
                    if 门槛 == "老":
                        if 碰: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
                    else:
                        if np.isfinite(O[d, j]) and O[d, j] <= lim - δ: k = d; E = O[d, j]; break
                        if 碰: k = d; E = lim; break
                elif 买法 == "回踩次日":
                    if 碰:
                        if d + 1 < nd and np.isfinite(O[d + 1, j]): k = d + 1; E = O[k, j]
                        break
                elif 买法 == "站上次日":
                    if 碰 and C[d, j] > lim:
                        if d + 1 < nd and np.isfinite(O[d + 1, j]): k = d + 1; E = O[k, j]
                        break
        if k < 0: continue
        a = ATR[k, j]; S = L[k, j] - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        e_, f_, p_ = 出场(数, 出法, j, k, E, S)
        ed[q], ef[q], ep[q], rps[q], a0[q], ok[q] = e_, f_, p_, E - S, ATR[max(k - 1, 0), j], True
    return ed, ef, ep, rps, a0, ok


if __name__ == "__main__":
    rows = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(补.D, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); 数["idxD"] = idx; C = 数["C"]; syms = list(数["syms"]); F = np.ones(C.shape)
        for j, s in enumerate(syms):
            x = 门.拆[门.拆.ticker == s.split("__")[0]]
            for dd, rt in zip(x.d.to_numpy(), x.ratio.to_numpy()):
                if np.isfinite(rt) and rt > 0: F[idx < dd, j] *= rt
        数["F"] = F
        ev = pd.read_parquet(os.path.join(补.D, f"突破_{段}.parquet")).reset_index(drop=True); JJ = ev.j.to_numpy(np.int64); 强 = ev.强_老.to_numpy() <= 0.20; K950 = -ev.adv60.fillna(0).to_numpy()
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"; 无行业 = np.full(len(ev), -1, np.int64)

        def 账(s, 用):
            ed, ef, ep, rps, a0, ok = s; 用 = 用 & ok
            eq, npos, inv, ntr, _ = 补.账户行业(C, ed, ef, ep, rps, a0, JJ, K950, 用, 数["tb3"], d0, d1, 0.0005, 无行业, 0, 补.起始)
            m = A1.量(eq, idx, None, d0, d1); R, P, Dd = B.单笔(ed, ef, ep, rps, 用); st = Z.统计(P[用], R[用], Dd[用])
            return dict(成交笔数=int(用.sum()), 年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 夏普=m["夏普"], 每笔R=st.get("每笔R"), 每笔pct=st.get("每笔pct"),
                        胜率pct=st.get("赚钱占比pct"), 利润因子=st.get("利润因子"), 账户买了几笔=int(ntr), 熊2008=m.get("熊_2008_pct"), 熊2020=m.get("熊_2020_pct"))
        for 门槛 in ("分", "老", "千"):
            门名 = {"分": "跌穿 1 分钱（主档）", "老": "老算法", "千": "跌穿 0.1%"}[门槛]
            s = 造单(数, ev, 门槛, "挂单", "老规矩")
            # ① 强弱
            r强 = 账(s, 强); r全 = 账(s, np.ones(len(ev), bool))
            pool = np.flatnonzero(s[5]); n_ = int((s[5] & 强).sum()); 随 = []
            for _ in range(300):
                m = np.zeros(len(ev), bool); m[rng.choice(pool, n_, replace=False)] = True; 随.append(账(s, m)["年化pct"])
            随 = np.array(随)
            rows.append(dict(段=段名, 门槛=门名, 哪一样="① 强弱", 做法="只做强弱前 20%（默认）", **r强, 随机挑同样多_年化中位=round(float(np.median(随)), 2), 排在随机第几分位=round(float((随 < r强["年化pct"]).mean() * 100), 1)))
            rows.append(dict(段=段名, 门槛=门名, 哪一样="① 强弱", 做法="不挑", **r全))
            # ③ 出场
            for 出法, 名 in (("不分批A", "不分批 A：到 1.5R 只挪成本"), ("不分批B", "不分批 B：到 1.5R 全卖")):
                rows.append(dict(段=段名, 门槛=门名, 哪一样="③ 出场", 做法=名, **账(造单(数, ev, 门槛, "挂单", 出法), 强)))
            # (a)(b)
            rows.append(dict(段=段名, 门槛=门名, 哪一样="不靠挂单", 做法="(a) 回踩到挂单价，第二天开盘买", **账(造单(数, ev, 门槛, "回踩次日", "老规矩"), 强)))
            rows.append(dict(段=段名, 门槛=门名, 哪一样="不靠挂单", 做法="(b) 回踩到位、收盘站在挂单价上方，第二天开盘买", **账(造单(数, ev, 门槛, "站上次日", "老规矩"), 强)))
            print(段名, 门名, r强["年化pct"], np.median(随), flush=True)
        # ② 突破第二天开盘买（和门槛无关）
        rows.append(dict(段=段名, 门槛="—", 哪一样="② 进场", 做法="突破第二天开盘买", **账(造单(数, ev, "分", "次日开盘", "老规矩"), 强)))
        del 数
    T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "表_642.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T.to_string())
