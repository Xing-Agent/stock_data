"""突破打法：三种上法 × 相邻三档（离现价 k、止损 s，一次只动一个）× 出场甲（时间止损 15 天；另报不加）× 随机 ×200（同一只票、实际进场日前后 20 天随便挑一天按开盘进，止损、第一目标百分比一样）。
算账、出场、随机都是《1116》二_算账.py 同一份。1R = 一整份仓位从第一笔进场价到止损的风险；「先一半再加」= 0.5×第一笔 + 0.5×第二笔（第二笔的 R 按它自己的风险折回整份），没加上就只有前一半。"""
import os, sys, numpy as np, pandas as pd, importlib
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/整套重测_1215"); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
Z = importlib.import_module("二_算账"); import 行情标签 as G
P = pd.read_parquet(os.path.join(HERE, "突破计划.parquet"))
段名 = {"一": "2005–2014", "二": "2015–2021"}; 年数 = {"一": 10, "二": 7}; 行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}
def 回撤(ed, r):
    o = np.argsort(ed, kind="stable"); c = np.cumsum(r[o]); return float((c - np.maximum.accumulate(np.r_[0, c])[1:]).min())
rows = []; 计数 = []
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); idx = pd.to_datetime(z["idx"])
    RG = G.周线30(C, z["idx"]); lo = int(np.argmax(np.asarray(idx >= pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")))); hi = len(idx); T = len(idx)
    for k, s in ((1.0, 1.0), (0.5, 1.0), (1.5, 1.0), (1.0, 0.75), (1.0, 1.5)):
        p = P[(P.段 == 段) & (P.k == k)].reset_index(drop=True)
        if s == 1.0: 计数.append(dict(段=段名[段], 离现价=k, 给过计划=len(p), 二十天内突破=int((p.突破日 >= 0).sum()), 突破后十天内回踩不破=int((p.回踩日 >= 0).sum()), 回踩前先跌回=int(p.回踩前破了.sum())))
        x = p[(p.突破日 >= 0) & (p.突破日 + 2 < T)].copy()
        J = x.j.values.astype(np.int64); e1 = (x.突破日.values + 1).astype(np.int64); E1 = O[e1, J]; S = x.突破位.values - s * x.a.values; T1 = x.第一目标.values
        ok = np.isfinite(E1) & (E1 > S); x, J, e1, E1, S, T1 = x[ok], J[ok], e1[ok], E1[ok], S[ok], T1[ok]
        r = x.回踩日.values.astype(np.int64); e2 = np.where(r >= 0, r + 1, 0); E2 = np.where(r >= 0, O[np.minimum(e2, T - 1), J], np.nan)
        加 = (r >= 0) & (e2 < T - 1) & np.isfinite(E2) & (E2 > S)
        for i in np.flatnonzero(加):
            if L[e1[i]:r[i] + 1, J[i]].min() <= S[i]: 加[i] = False          # 加之前已经碰过止损，就不加
        rg = RG[x.突破日.values, J]
        for ts, ts名 in ((15, "时间止损 15 天"), (0, "不加时间止损")):
            R1 = Z.批(O, H, L, C, J, e1, E1, S, T1, ts)
            R2 = np.full(len(J), np.nan); ii = np.flatnonzero(加)
            R2[ii] = Z.批(O, H, L, C, J[ii], e2[ii], E2[ii], S[ii], T1[ii], ts)
            M1 = Z.随机(O, H, L, C, J, e1, (E1 - S) / E1, (T1 - E1) / E1, ts, lo, hi - 1, 1224, 200)
            M2 = np.full_like(M1, np.nan); M2[:, ii] = Z.随机(O, H, L, C, J[ii], e2[ii], (E2[ii] - S[ii]) / E2[ii], (T1[ii] - E2[ii]) / E2[ii], ts, lo, hi - 1, 1225, 200)
            w = np.where(加, (E2 - S) / (E1 - S), 0.0)
            法们 = {"先一半，回踩不破再加": (0.5 * R1 + 0.5 * np.nan_to_num(R2) * w, 0.5 * M1 + 0.5 * np.nan_to_num(M2) * w, np.ones(len(J), bool), e1),
                   "一次上满": (R1, M1, np.ones(len(J), bool), e1),
                   "只做回踩不破那一半": (R2, M2, 加, e2)}
            for 法, (rr0, mm0, keep, ed) in 法们.items():
                for 行 in ("合计", 1, -1, 0):
                    mk = keep & (np.ones(len(J), bool) if 行 == "合计" else (rg == 行))
                    if mk.sum() == 0: continue
                    rr = rr0[mk]; dm = np.nanmean(mm0[:, mk], axis=1); rp = Z.指标(mm0[:20, mk].ravel())
                    d = dict(段=段名[段], 离现价ATR=k, 止损ATR=s, 上法=法, 时间止损=ts名, 行情=行 if 行 == "合计" else 行名[行], **Z.指标(rr, J[mk], ed[mk], 年数[段]),
                             最深回撤_R=round(回撤(ed[mk], rr), 1), 最深回撤_每笔冒0点5pct=f"{回撤(ed[mk], rr) * 0.5:.1f}%",
                             随机_每笔平均R=round(float(np.nanmean(dm)), 3), 真单减随机=round(float(np.nanmean(rr) - np.nanmean(dm)), 3),
                             真单在随机200次里的分位=round(float((dm < np.nanmean(rr)).mean() * 100), 1), 随机_整笔赚钱占比=rp.get("整笔赚钱占比"),
                             止损离进场中位pct=round(float(np.median(((E1 - S) / E1)[mk])) * 100, 2), 目标离进场中位pct=round(float(np.median(((T1 - E1) / E1)[mk])) * 100, 2))
                    rows.append(d)
        print(段, k, s, len(J), int(加.sum()), flush=True)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "表_突破打法.csv"), index=False); pd.DataFrame(计数).to_csv(os.path.join(HERE, "表_计划走到哪一步.csv"), index=False); print("done")
