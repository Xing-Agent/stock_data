# -*- coding: utf-8 -*-
"""《856》第四步：「这只票的历史还管不管用」检验程序。每只票、每种习惯、每个月各答一次三个问题。只读第一步的事件表，可以每月重跑。引擎外。

用法：python3 第四步_历史还管不管用_1129.py [z=2.0] [到哪个月=最后]
  输出 out/第四步_每月状态_z{z}.parquet（全部历史，每票每习惯每月一行）、out/第四步_小表_最新月_z{z}.csv（每只票一张小表，卡里出计划时读）、
       out/第四步_验证_z{z}.csv（程序本身有没有用）。

每个月 m（只用 m 月以前、结果已经知道的事件）：
  ① 还在不在：最近 3 个月（m−3 ~ m−1）的平均，和之前 12 个月（m−15 ~ m−4）的平均比；
     差得超过 z × 标准误（之前 12 个月里一次事件的标准差 ÷ √最近 3 个月的次数）就算「变了」。z 跑 1.5 / 2 / 2.5。最近 3 个月不到 5 次就不判，沿用上个月的状态。
  ② 该看多长：四种猜法 —— 最近 6 个月、12 个月、24 个月、全部历史（变了以后只算变了之后那一段）—— 各自过去猜「之后 3 个月」猜错多少；
     只用已经能对答案的月份（那 3 个月在 m 以前已经走完），取最近 24 次的误差平方平均，最小的那个就是这只票现在该用的长度。另外和「所有票最近 12 个月的平均」比。
  ③ 什么时候切换：一旦判「变了」，变点记成 m−3（最近 3 个月的开头），之后只用变点以后的事件；变点以后不到 20 次，先用所有票的平均。
  状态：「管用」= 没变，而且它自己最好的那种猜法比所有票的平均准；「不稳、用全体平均」= 所有票的平均更准；「刚变、数据不够」= 变点以后不到 20 次。
  现在的数：状态是「管用」用它自己最好的那种长度量出来的数；另外两种用所有票的平均（同类：个股 / ETF / 币各自算）。
验证（第 ③ 段的数是不是真的更像它自己）：每个月，按程序当时的状态分组，看之后 3 个月的实际值和「程序给的数」差多少，和「直接用所有票平均」差多少。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out")
Z = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
长度们 = {"最近6个月": 6, "最近12个月": 12, "最近24个月": 24, "全部历史": 9999}


def 准备():
    E = pd.concat([pd.read_parquet(os.path.join(D, "事件_日线.parquet")), pd.read_parquet(os.path.join(D, "事件_小时.parquet"))], ignore_index=True)
    E["习惯"] = E.习惯.astype(str); E = E[E.知道日.dt.year >= 2004]; E["月"] = E.知道日.dt.to_period("M")
    E["v2"] = E.值.astype(float) ** 2
    g = E.groupby(["票", "习惯", "月"]).agg(s=("值", "sum"), s2=("v2", "sum"), n=("值", "size")).reset_index()
    MM = pd.read_parquet(os.path.join(D, "每月_波动成交额.parquet")); 类 = MM.drop_duplicates("票").set_index("票").类.to_dict(); 类.update({"SPY": "ETF", "QQQ": "ETF"})
    g["类"] = g.票.map(类).fillna("个股"); return g


def 跑(g):
    allm = pd.period_range(g.月.min(), g.月.max(), freq="M"); T = len(allm); pos = {p: i for i, p in enumerate(allm)}
    # 所有票（同类、同习惯）每个月的「最近 12 个月平均」：给「全体平均」用
    pool = {}
    for (hb, cl), x in g.groupby(["习惯", "类"]):
        S = np.zeros(T); C = np.zeros(T); ii = x.月.map(pos).to_numpy(); np.add.at(S, ii, x.s.to_numpy()); np.add.at(C, ii, x.n.to_numpy())
        cS = np.r_[0, np.cumsum(S)]; cC = np.r_[0, np.cumsum(C)]; m = np.arange(T); lo = np.maximum(0, m - 12)
        with np.errstate(invalid="ignore", divide="ignore"): pool[(hb, cl)] = (cS[m] - cS[lo]) / (cC[m] - cC[lo])
    rows = []
    for (s, hb), x in g.groupby(["票", "习惯"]):
        cl = x.类.iloc[0]; S = np.zeros(T); S2 = np.zeros(T); C = np.zeros(T); ii = x.月.map(pos).to_numpy()
        S[ii] = x.s.to_numpy(); S2[ii] = x.s2.to_numpy(); C[ii] = x.n.to_numpy()
        cS = np.r_[0, np.cumsum(S)]; cS2 = np.r_[0, np.cumsum(S2)]; cC = np.r_[0, np.cumsum(C)]; P = pool[(hb, cl)]
        win = lambda a, b: (cS[b] - cS[a], cS2[b] - cS2[a], cC[b] - cC[a])        # 月 [a, b)
        first = int(ii.min()); 变点 = first; 上次变 = None; 状态prev = None; 历史误差 = {k: [] for k in list(长度们) + ["所有票平均"]}; 猜 = {}
        for m in range(first + 15, min(T, int(ii.max()) + 2)):                # 到这只票最后有事件那个月的下一个月为止
            # ① 变没变（最近 3 个月 vs 之前 12 个月，都在变点以后）
            a0 = max(变点, m - 15); r_s, r_s2, r_n = win(m - 3, m); p_s, p_s2, p_n = win(a0, m - 3)
            变了 = False
            if r_n >= 5 and p_n >= 20:
                mu = p_s / p_n; sd = np.sqrt(max(p_s2 / p_n - mu ** 2, 1e-12)); 变了 = abs(r_s / r_n - mu) > Z * sd / np.sqrt(r_n)
            if 变了: 变点 = m - 3; 上次变 = allm[m - 3]
            # ② 各种长度现在的猜法（只用变点以后）
            now = {}
            for k, L in 长度们.items():
                a = max(变点, m - L); s_, _, n_ = win(a, m); now[k] = s_ / n_ if n_ >= 20 * min(L, 12) / 12 else np.nan
            now["所有票平均"] = P[m]
            # 对答案：m−3 那个月给出的猜法，现在 [m−3, m) 已经走完
            if m - 3 in 猜:
                a_s, _, a_n = win(m - 3, m)
                if a_n >= 5:
                    act = a_s / a_n
                    for k, v in 猜[m - 3].items():
                        if np.isfinite(v): 历史误差[k].append((v - act) ** 2)
                del 猜[m - 3]
            猜[m] = now
            mse = {k: np.mean(v[-24:]) if len(v) >= 6 else np.nan for k, v in 历史误差.items()}
            own = {k: mse[k] for k in 长度们 if np.isfinite(mse[k]) and np.isfinite(now[k])}
            n_since = win(变点, m)[2]
            if n_since < 20: 状态 = "刚变、数据不够"; 用 = "所有票平均"
            elif own and (not np.isfinite(mse["所有票平均"]) or min(own.values()) < mse["所有票平均"]): 用 = min(own, key=own.get); 状态 = "管用"
            else: 状态 = "不稳、用全体平均"; 用 = "所有票平均"
            # 之后 3 个月的实际值（验证用；程序本身不用）
            f_s, _, f_n = win(m, min(T, m + 3)) if m + 3 <= T else (np.nan, np.nan, 0)
            rows.append((s, hb, cl, str(allm[m]), now[用] if np.isfinite(now[用]) else now["所有票平均"], 用, 状态, str(上次变) if 上次变 is not None else "", bool(变了),
                         now["所有票平均"], f_s / f_n if f_n >= 5 else np.nan, n_since, (win(变点, m)[0] / n_since) if n_since > 0 else np.nan))
    return pd.DataFrame(rows, columns=["票", "习惯", "类", "月", "现在的数", "用的是多长的历史", "状态", "上次变是什么时候", "这个月判变了", "所有票平均", "之后3个月实际", "变点以后次数", "变点以后平均"])


if __name__ == "__main__":
    g = 准备(); R = 跑(g); R.to_parquet(os.path.join(D, f"第四步_每月状态_z{Z}.parquet"))
    L = R.sort_values("月").groupby(["票", "习惯"]).tail(1).copy()                    # 每只票取它自己最后一个月（美股是 2021-12）
    L["掺着用的数_k50"] = np.where(np.isfinite(L.变点以后平均), (L.变点以后次数 * L.变点以后平均 + 50 * L.所有票平均) / (L.变点以后次数 + 50), L.所有票平均)
    L.drop(columns=["之后3个月实际"]).to_csv(os.path.join(D, f"第四步_小表_最新月_z{Z}.csv"), index=False)
    V = R.dropna(subset=["之后3个月实际", "现在的数", "所有票平均"]).copy()
    V["程序误差"] = (V.现在的数 - V.之后3个月实际) ** 2; V["全体误差"] = (V.所有票平均 - V.之后3个月实际) ** 2
    W = V.groupby(["习惯", "类", "状态"]).agg(票月数=("票", "size"), 程序给的数_猜错=("程序误差", "mean"), 直接用全体_猜错=("全体误差", "mean")).reset_index()
    W["程序比全体好多少pct"] = ((1 - W.程序给的数_猜错 / W.直接用全体_猜错) * 100).round(1)
    tot = V.groupby(["习惯", "类"]).agg(票月数=("票", "size"), 程序给的数_猜错=("程序误差", "mean"), 直接用全体_猜错=("全体误差", "mean")).reset_index().assign(状态="全部")
    tot["程序比全体好多少pct"] = ((1 - tot.程序给的数_猜错 / tot.直接用全体_猜错) * 100).round(1)
    W = pd.concat([W, tot]).sort_values(["习惯", "类", "状态"]); W.to_csv(os.path.join(D, f"第四步_验证_z{Z}.csv"), index=False)
    # 第二版：掺着用 —— 变点以后它自己的平均，按次数往全体平均拉：(n×自己 + k×全体) ÷ (n + k)，k 跑 20 / 50 / 100
    rows = []
    for k in (20, 50, 100):
        V["掺"] = np.where(np.isfinite(V.变点以后平均), (V.变点以后次数 * V.变点以后平均 + k * V.所有票平均) / (V.变点以后次数 + k), V.所有票平均)
        V["掺误差"] = (V.掺 - V.之后3个月实际) ** 2
        t = V.groupby(["习惯", "类"]).agg(票月数=("票", "size"), 掺着用_猜错=("掺误差", "mean"), 直接用全体_猜错=("全体误差", "mean")).reset_index()
        t["k"] = k; t["掺着用比全体好多少pct"] = ((1 - t.掺着用_猜错 / t.直接用全体_猜错) * 100).round(1); rows.append(t)
    pd.concat(rows).to_csv(os.path.join(D, f"第四步_验证_掺着用_z{Z}.csv"), index=False); print(pd.concat(rows).pivot_table(index=["习惯", "类"], columns="k", values="掺着用比全体好多少pct").to_string())
    S = R.groupby(["习惯", "类"]).状态.value_counts(normalize=True).unstack(fill_value=0).round(3); S.to_csv(os.path.join(D, f"第四步_状态占比_z{Z}.csv"))
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); print(W.to_string(index=False)); print(S.to_string()); print("DONE", len(R))
