"""B 包：《964》止损止盈 11 样（底子 = 默认做法强弱前 20% 的等回踩单）。每笔单子同一笔、换工具前后各算一次，
「差」= 换了这样工具以后这一笔多赚几倍风险（R 都按底子那一笔的风险算，才好比）。再按信号那天这只票自己的行情分组。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F
D964 = f"{F.ROOT}/probe/大盘强弱换尺子_1201"; sys.path.insert(0, D964)
X = importlib.import_module("止损止盈工具箱_1206"); B = importlib.import_module("出场进账户_1201")
rows = []; 单 = []
for 段 in ("一", "二"):
    z = np.load(f"{D964}/数_{段}.npz", allow_pickle=True); 数 = {k: z[k] for k in z.files}; 数["V"] = np.load(f"{D964}/量_{段}.npz")["V"].astype(float)
    ev = pd.read_parquet(f"{D964}/突破_{段}.parquet").reset_index(drop=True)
    a = "2005-01-03" if 段 == "一" else "2015-01-02"; idx = pd.to_datetime(数["idx"]); keep = (idx[ev.t.to_numpy()] >= pd.Timestamp(a))
    Cs = pd.DataFrame(数["C"]); MAs = {n: Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (20, 50, 100)}; del Cs
    强 = (ev.强_老.to_numpy() <= 0.2) & keep
    底 = X.造单(数, ev, MAs, 0, 0, 0, 0.0); R0, P0, D0 = B.单笔(*底[:4], 底[5] & 强); RPS0 = 底[3]
    base = pd.DataFrame({"j": ev.j, "t": ev.t}); F.贴(base, 段)
    for 名, 止式, 出式, 参们, 档名们 in X.工具们:
        for p, 档 in zip(参们, 档名们):
            u = X.造单(数, ev, MAs, 止式, p if 止式 else 0, 出式, p if 出式 else 0.0)
            R, P, Dd = B.单笔(*u[:4], u[5] & 强)
            m = 强 & 底[5] & u[5] & np.isfinite(P) & np.isfinite(P0)
            # 换了以后这一笔的钱 ÷ 底子那一笔的风险（每股），这样两边都按同一个风险比
            Rn = R * u[3] / RPS0
            df = base[m].copy(); df["R"] = Rn[m] - R0[m]; df["R工具"] = Rn[m]; df["R底子"] = R0[m]; df["P差"] = P[m] - P0[m]
            df["工具"] = 名; df["档"] = 档 + ("（主档）" if 档 == 档名们[1] else ""); df["段"] = 段; 单.append(df)
    print(段, "done", flush=True)
U = pd.concat(单, ignore_index=True); U.to_parquet(os.path.join(HERE, "B_止损止盈_单笔.parquet"), index=False)
for (名, 档), g in U.groupby(["工具", "档"], sort=False):
    for 定义 in ("周线30", "日线150", "摆动", "大盘"):
        段们 = {s: (g[g.段 == s], None) for s in ("一", "二")}
        rr = F.报(名, 档, 段们, 定义, base=None, 带分位=(定义 == "周线30" or "主档" in 档))
        for r in rr:   # 补上「用这样工具时」每笔几倍风险、胜率（不是差）
            s = "一" if r["段"] == "2005–2014" else "二"; gg = g[g.段 == s]
            mm = (gg[定义] != -9) if r["行情"] == "合计" else (gg[定义] == {"涨": 1, "跌": -1, "横盘": 0}[r["行情"]])
            r["用了每笔R"] = round(float(gg.loc[mm, "R工具"].mean()), 3) if mm.any() else None; r["用了胜率pct"] = round(float((gg.loc[mm, "R工具"] > 0).mean() * 100), 1) if mm.any() else None
            r["不用每笔R"] = round(float(gg.loc[mm, "R底子"].mean()), 3) if mm.any() else None
            r["差R"] = r.pop("每笔R", None); r.pop("胜率pct", None)
        rows += rr
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "B_止损止盈.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "B_止损止盈_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.档.str.contains("主档") & (J.定义 == "周线30")].to_string())
