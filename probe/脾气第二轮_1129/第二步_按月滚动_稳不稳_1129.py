# -*- coding: utf-8 -*-
"""《856》第二、三步：按月滚动，看「过去 L 个月量出来的习惯」管不管「之后 F 个月」。只读第一步的事件表，可以反复跑。
每只票、每个习惯、每个月 m：
  过去 = 知道日在 [m−L, m−1] 这几个整月里的事件的平均值（不含 m 月，所以和后面不重叠）；次数 ≥ 20×L/12 才算（12 个月 ≥ 20 次）。
  后面 = 知道日在 [m+隔, m+隔+F−1] 的平均值；次数 ≥ max(3, 5×F/3) 才算（3 个月 ≥ 5 次）。
  全部历史 = m 月以前所有事件的平均（只用以前的）。
看什么：
  ① 截面相关：每个月，把所有够数的票的「过去」和「后面」放一起算相关，再对所有月取平均。只比同一个月的票，大盘涨跌这种所有票一起变的东西不算进去。
  ② 对照一：同一个月里把「后面」随机换给别的票，200 次。
  ③ 对照二：按每个月的波动（ATR ÷ 股价，上个月底的）把个股分五档，在档内算相关，再平均。
  ④ 去掉长期平均：「过去 − 全部历史」和「后面 − 全部历史」的相关 —— 最近一年和它自己的老样子不一样的那部分，后面还在不在。
  ⑤ 谁猜得准：猜「后面」用三种数 —— 它自己最近 L 个月、它自己全部历史、所有票最近 L 个月的平均；比平均猜错多少（误差平方的平均，越小越准）。
  ⑥ 隔得越远越不像：隔 0 / 12 / 24 / 36 个月以后的那 3 个月。
分组：个股按上个月底的 60 天日均成交额每月分三档（大 / 中 / 小）；19 只 ETF；币（BTC、ETH 只有两只，只看④⑤）。小时线的习惯：个股同样三档，SPY、QQQ 算 ETF。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out"); pd.set_option("display.width", 260); pd.set_option("display.max_rows", 400)
RNG = np.random.default_rng(8561)


def 月表(E):
    E = E.assign(月=E.知道日.dt.to_period("M")); g = E.groupby(["票", "习惯", "月"], observed=True).值.agg(["sum", "count"]).reset_index()
    return g


def 滚动(g, L, F, 隔):
    """返回每个 (票, 习惯, 月) 的 过去、后面、全部历史 和次数。"""
    out = []
    allm = pd.period_range(g.月.min(), g.月.max(), freq="M"); pos = {p: i for i, p in enumerate(allm)}; T = len(allm)
    for (s, hb), x in g.groupby(["票", "习惯"], observed=True):
        S = np.zeros(T); C = np.zeros(T); ii = x.月.map(pos).to_numpy(); S[ii] = x["sum"].to_numpy(); C[ii] = x["count"].to_numpy()
        cS = np.r_[0, np.cumsum(S)]; cC = np.r_[0, np.cumsum(C)]
        m = np.arange(L, T - 隔 - F + 1)
        if len(m) == 0: continue
        pS = cS[m] - cS[m - L]; pC = cC[m] - cC[m - L]; fS = cS[m + 隔 + F] - cS[m + 隔]; fC = cC[m + 隔 + F] - cC[m + 隔]; aS = cS[m]; aC = cC[m]
        ok = (pC >= 20 * L / 12) & (fC >= max(3, 5 * F / 3))
        if ok.any():
            out.append(pd.DataFrame({"票": s, "习惯": hb, "月": allm[m[ok]], "过去": pS[ok] / pC[ok], "后面": fS[ok] / fC[ok], "全部历史": aS[ok] / aC[ok], "过去次数": pC[ok], "后面次数": fC[ok]}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def 截面(R, col_x="过去", col_y="后面", by=None, 最少=10, 抽=0):
    cs = []; sh = []
    keys = ["月"] + ([by] if by else [])
    for k, x in R.groupby(keys, observed=True):
        if len(x) < 最少: continue
        a = x[col_x].to_numpy(); b = x[col_y].to_numpy()
        if a.std() == 0 or b.std() == 0: continue
        cs.append(np.corrcoef(a, b)[0, 1])
        if 抽: sh.append([np.corrcoef(a, RNG.permutation(b))[0, 1] for _ in range(抽)])
    if not cs: return np.nan, np.nan, np.nan, 0
    cs = np.array(cs); res = (round(cs.mean(), 3), round(cs.mean() / (cs.std(ddof=1) / np.sqrt(len(cs))), 1) if len(cs) > 2 else np.nan)
    band = round(float(np.percentile(np.array(sh).mean(axis=0), 95)), 3) if 抽 and sh else np.nan
    return res[0], res[1], band, len(cs)


if __name__ == "__main__":
    E = pd.concat([pd.read_parquet(os.path.join(D, "事件_日线.parquet")).assign(线="日线"), pd.read_parquet(os.path.join(D, "事件_小时.parquet")).assign(线="小时")], ignore_index=True)
    E = E[E.知道日.dt.year >= 2005]; E["习惯"] = E.习惯.astype(str)
    MM = pd.read_parquet(os.path.join(D, "每月_波动成交额.parquet")); MM["月"] = MM.月.astype("period[M]")
    MM = MM.sort_values("月"); MM["月"] = MM.月 + 1                     # 上个月底的数，给这个月分档用
    类 = MM.drop_duplicates("票").set_index("票").类.to_dict(); 类.update({"SPY": "ETF", "QQQ": "ETF"})
    st = MM[MM.类 == "个股"].copy(); st["成交额档"] = st.groupby("月").成交额.transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=["小票", "中票", "大票"]))
    st["波动档"] = st.groupby("月").波动.transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False))
    档 = st.set_index(["票", "月"])[["成交额档", "波动档"]]
    g = 月表(E); 多 = {}
    for (L, F, 隔) in [(12, 3, 0), (6, 3, 0), (24, 3, 0), (12, 1, 0), (12, 6, 0), (12, 3, 12), (12, 3, 24), (12, 3, 36)]:
        R = 滚动(g, L, F, 隔); R["类"] = R.票.map(类)
        R = R.join(档, on=["票", "月"]); R["组"] = np.where(R.类 == "个股", R.成交额档.astype(str), R.类)
        多[(L, F, 隔)] = R; print("滚完", L, F, 隔, len(R), flush=True)
    R0 = 多[(12, 3, 0)]; R0.to_parquet(os.path.join(D, "滚动_12月量_3月看.parquet"))
    rows = []
    for hb in sorted(R0.习惯.unique()):
        for 组 in ["大票", "中票", "小票", "ETF", "币"]:
            x = R0[(R0.习惯 == hb) & (R0.组 == 组)]
            if len(x) == 0: continue
            r = dict(习惯=hb, 组=组, 够数的票=x.票.nunique(), 够数的票月=len(x), 每票每年平均次数=round(x.过去次数.mean(), 0))
            if 组 != "币":
                c, t, band, nm = 截面(x, 抽=50 if 组 in ("大票", "ETF") else 20, 最少=8 if 组 == "ETF" else 10)
                r.update(截面相关=c, 截面相关t=t, 随便配对_95pct=band, 用了几个月=nm)
                if 组 != "ETF":
                    cw, tw, _, _ = 截面(x, by="波动档"); r["同一波动档内相关"] = cw
            d1 = x.过去 - x.全部历史; d2 = x.后面 - x.全部历史; r["去掉长期平均后相关"] = round(np.corrcoef(d1, d2)[0, 1], 3) if len(x) > 20 else np.nan
            mu = R0[(R0.习惯 == hb) & (R0.类 == x.类.iloc[0])].groupby("月").过去.mean(); 全体 = x.月.map(mu)
            e1 = ((x.后面 - x.过去) ** 2).mean(); e2 = ((x.后面 - x.全部历史) ** 2).mean(); e3 = ((x.后面 - 全体) ** 2).mean()
            r.update(猜错_自己最近12月=round(e1, 4), 猜错_自己全部历史=round(e2, 4), 猜错_所有票最近12月=round(e3, 4), 最准的=["自己最近12月", "自己全部历史", "所有票最近12月"][int(np.argmin([e1, e2, e3]))])
            for (L, F, 隔), RR in 多.items():
                if (L, F, 隔) == (12, 3, 0) or 组 == "币": continue
                y = RR[(RR.习惯 == hb) & (RR.组 == 组)]; c2, _, _, _ = 截面(y, 最少=8 if 组 == "ETF" else 10)
                r[f"相关_量{L}月看{F}月隔{隔}"] = c2
            rows.append(r); print(hb, 组, r.get("截面相关"), flush=True)
    A = pd.DataFrame(rows); A.to_csv(os.path.join(D, "表_稳不稳.csv"), index=False); print(A.to_string(index=False)); print("DONE")
