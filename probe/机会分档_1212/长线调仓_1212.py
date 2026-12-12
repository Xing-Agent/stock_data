# -*- coding: utf-8 -*-
"""《1132》长线仓位的动态调仓（预备-组合 · 2026-12-12，任务：任务板 12-12 15:40 主-策略 → 预备-组合）

对象：拿几个月到几年的持仓类策略，单子用别人跑好的逐笔（进场、出场照抄，不改规则）：
  · 温斯坦（技-3 原著·前 10 只等权，预备-盯盘借的，两段）；相邻：前 30 只等权；
  · 基本面三条（手册-1 跑的行业档「排名前 20%、季度换」流水：基-4 神奇公式、基-5 德雷曼低市盈率、基-6 收购者倍数；只有 2015–2021 算数）。
    任务单写的是「神奇公式、价值 + 动量、特里·史密斯」，后两条手册-1 还没给排名，先用仓库里有流水的这三条。

每一笔先定「满仓」= 进场那天净值 × 目标权重（温斯坦前 10 只 = 10%，前 30 只和基本面 30 只 = 1/30）。然后：
  V0 一开始就下满（照原样）；V1 一开始下一半，不动；
  V2 一开始下一半 + 技术面（照 Lin 的说法）：
      加到满：周收盘连着两周在 30 周线上方、30 周线比 4 周前高（站稳），之后出现一周收盘低于此前最高周收盘、但没收破 30 周线（回踩不破），
              再一周收盘创新高 → 下一个交易日开盘把剩下的买满（只加一次）；
      减半：周收盘跌破 30 周线 → 下一个交易日开盘卖掉当时还拿着的一半（之后又站回 30 周线上方，才可能再触发一次）；
      清掉：减半以后，日收盘跌破「跌破 30 周线之前 13 周里的最低价」（前低）→ 下一个交易日开盘全卖；
      其余照原来的出场走。相邻档：初始 1/3、1/2、2/3；周线 26、30、34 周。
  V3 一开始下一半 + 基本面：拿着的时候每出一份财报（SEC 受理时间的下一个交易日）：营收、净利润同比增速都比上一季快 → 加到满（只加一次）；
      连续两份财报都是两样同时变慢 → 卖掉当时还拿着的一半（只一次）。每股收益用净利润代。只有 2015–2021 算数（2005–2014 列出来但不算）。
  V4 = V2 + V3。
报：每年赚、最深亏、最差一年、最差单月、夏普、2008 秋（2008-09-01~2009-03-09）和 2020 年 3 月（02-19~03-23）段内最深、加上去那部分自己的盈亏；
    并照 Lin 12-12 的规矩，按进场时这只票自己的行情（收盘在 30 周线上且 30 周线向上 = 涨；下方且向下 = 跌；其余 = 横盘）分三组报每笔，
    和「把行情标签随机打乱 500 次」比。
价：逐笔里的价是引擎的折算口径，我们的日线（取日线_1212.py，从 1 小时线拼的，只到 2021-12-31）口径可能不同 → 每一笔按进场那天的开盘价比例把逐笔的价折过来。
用法：python3 长线调仓_1212.py     输出 out/长线调仓_账户.csv、out/长线调仓_按行情.csv、out/长线调仓_加的那部分.csv
"""
import os, sys, glob, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
CACHE2 = os.environ.get("XING_CACHE2", "/tmp/w2"); sys.path.insert(0, HERE)
from 打标签_1212 import SPY线
sp = importlib.util.spec_from_file_location("jj", os.path.join(HERE, "加减仓_1212.py")); JJ = importlib.util.module_from_spec(sp); sp.loader.exec_module(JJ)
季报 = JJ.季报; 费 = 0.0005; 止 = pd.Timestamp("2021-12-31")
借 = os.path.join(ROOT, "probe/手册补档_1211/预备-盯盘/借给预备-组合_1212")
基 = os.path.join(ROOT, "probe/手册补档_1211/手册-1/out_基本面融合_2015")


def 读逐笔():
    L = []
    for 版, w in (("温斯坦·前10只", 0.10), ("温斯坦·前30只", 1 / 30)):
        for 段 in ("2005-2014", "2015-2021"):
            x = pd.read_csv(os.path.join(借, f"逐笔_技-3-原著·{版[4:]}等权_{段}.csv"))
            L.append(pd.DataFrame(dict(策略=版, 段=段, 票=x.票, 进=pd.to_datetime(x.进场日), 出=pd.to_datetime(x.出场日), 进价=x.进场价, 出价=x.出场价, 权重=w)))
    for 号, 名 in (("基-4", "神奇公式"), ("基-5", "德雷曼低市盈率"), ("基-6", "收购者倍数")):
        x = pd.read_csv(os.path.join(基, f"流水_{号}-行业-前20pct-quarterly.csv"))
        L.append(pd.DataFrame(dict(策略=f"{号} {名}", 段="2015-2021", 票=x.symbol, 进=pd.to_datetime(x.entry_date), 出=pd.to_datetime(x.exit_date),
                                   进价=x.entry_price, 出价=x.exit_price, 权重=1 / 30)))
    T = pd.concat(L, ignore_index=True)
    T = T[(T.进 <= 止)].copy(); T["截断"] = T.出 > 止; T["出"] = T.出.clip(upper=止)
    return T.reset_index(drop=True)


def 日历():
    s = SPY线()
    return s.index[s.index <= 止]


def 腿(r, g, f0, L, 用技术, 用基本, 季):
    """返回 [(开始日, 价, 占满仓几成, [(出场日, 价, 卖掉当时还剩的几成), ...])]。g = 这只票的日线（已在进出之间）。"""
    k = g.open.iloc[0] / r.进价 if r.进价 > 0 else 1.0          # 逐笔口径 → 我们日线口径
    ep = g.open.iloc[0]; d_out = g.index[-1]                      # 出场日对到我们日线里最后一个交易日
    xp = g.close.iloc[-1] if r.截断 else r.出价 * k                # 被 2021-12-31 截断的，按那天收盘算
    r = r._replace(出=d_out) if hasattr(r, "_replace") else r
    base = [g.index[0], ep, f0, [(d_out, xp, 1.0)]]; legs = [base]; 加 = None; 事 = []
    if 用技术:
        wk = g.close.resample("W-FRI").last().dropna(); wl = g.low.resample("W-FRI").min().reindex(wk.index)
        hist = 全周[r.票]; ma = hist.rolling(L, min_periods=L).mean().reindex(wk.index); ma4 = hist.rolling(L, min_periods=L).mean().shift(4).reindex(wk.index)
        站 = 0; 站稳 = False; 回踩 = False; mx = -np.inf; 破 = False; 前低 = None; 减过 = False
        for i, (d, c) in enumerate(wk.items()):
            if not np.isfinite(ma.get(d, np.nan)): mx = max(mx, c); continue
            nxt = g.index[g.index > d]
            if len(nxt) == 0: break
            t1 = nxt[0]
            if c > ma[d] and ma[d] > ma4[d]: 站 += 1
            else: 站 = 0
            if 加 is None and f0 < 1:
                if not 站稳 and 站 >= 2: 站稳 = True; mx = max(mx, c); continue
                if 站稳:
                    if c < mx and c >= ma[d]: 回踩 = True
                    elif 回踩 and c > mx:
                        加 = t1; legs.append([t1, g.open.loc[t1], 1 - f0, [(d_out, xp, 1.0)]]); 事.append(("加", t1))
            mx = max(mx, c)
            if c < ma[d] and not 破:
                破 = True; 前低 = wl.loc[:d].iloc[-14:-1].min() if len(wl.loc[:d]) > 1 else wl[d]
                for lg in legs:
                    if lg[0] <= t1: lg[3] = [(t1, g.open.loc[t1], 0.5)] + lg[3]
                事.append(("减半", t1))
            elif c >= ma[d] and 破:
                破 = False
            if 破 and 前低 is not None:
                wkdays = g.loc[(g.index > d) & (g.index <= (wk.index[i + 1] if i + 1 < len(wk) else g.index[-1]))]
                hit = wkdays[wkdays.close < 前低]
                if len(hit):
                    dd = hit.index[0]; nx = g.index[g.index > dd]
                    if len(nx):
                        t2 = nx[0]
                        for lg in legs:
                            if lg[0] <= t2: lg[3] = [x for x in lg[3] if x[0] < t2] + [(t2, g.open.loc[t2], 1.0)]
                        legs = [lg for lg in legs if lg[0] <= t2]; 事.append(("清", t2)); return legs, 事
    if 用基本 and 季 is not None:
        慢 = 0; 减过 = False
        for q in 季.itertuples():
            ad = pd.Timestamp(q.acc); nx = g.index[g.index > ad]
            if len(nx) == 0 or not (g.index[0] < nx[0] < d_out): continue
            t = nx[0]
            if not (np.isfinite(q.yoy_rev) and np.isfinite(q.yoy_rev_上季) and np.isfinite(q.yoy_ni) and np.isfinite(q.yoy_ni_上季)): continue
            快 = q.yoy_rev > q.yoy_rev_上季 and q.yoy_ni > q.yoy_ni_上季; 变慢 = q.yoy_rev < q.yoy_rev_上季 and q.yoy_ni < q.yoy_ni_上季
            慢 = 慢 + 1 if 变慢 else 0
            if 快 and 加 is None and f0 < 1:
                加 = t; legs.append([t, g.open.loc[t], 1 - f0, [(d_out, xp, 1.0)]]); 事.append(("加·财报", t))
            if 慢 >= 2 and not 减过:
                for lg in legs:
                    if lg[0] <= t: lg[3] = [(t, g.open.loc[t], 0.5)] + lg[3]
                减过 = True; 事.append(("减半·财报", t))
    return legs, 事


def 每笔收益(legs):
    """以「满仓」为 1，这一笔赚了满仓的百分之几。"""
    tot = 0.0; ep0 = legs[0][1]
    for st, p, f, ex in legs:
        left = f
        for d, px, fr in sorted(ex, key=lambda x: (x[0], x[2])):
            q = left * fr; tot += q * (px * (1 - 费) - p * (1 + 费)) / ep0; left -= q
    return tot


def 账户(T, 腿表, 权重, days, C):
    """C: dict 票 -> 收盘价 Series（我们日线口径）。"""
    cash = 1.0; pos = {}; eq = pd.Series(np.nan, index=days); 开 = {}; 加 = []
    ev_open = {}; ev_x = {}
    for i, legs in 腿表.items():
        for j, (st, p, f, ex) in enumerate(legs):
            ev_open.setdefault(st, []).append((i, j))
            for d, px, fr in ex: ev_x.setdefault(d, []).append((i, j, px, fr))
    E = 1.0
    for t in days:
        for i, j in ev_open.get(t, []):
            st, p, f, ex = 腿表[i][j]
            if j == 0: 开[i] = 权重[i] * E / p                  # 满仓股数，进场那天定
            if i not in 开: continue
            sh = f * 开[i]; cost = sh * p * (1 + 费)
            if cost > cash: sh = max(0.0, cash / (p * (1 + 费))); cost = sh * p * (1 + 费)
            cash -= cost; pos[(i, j)] = sh
            if j > 0: 加.append((i, sh, p))
        for i, j, px, fr in sorted(ev_x.get(t, []), key=lambda x: x[3]):
            if (i, j) not in pos: continue
            q = pos[(i, j)] * fr; cash += q * px * (1 - 费); pos[(i, j)] -= q
            if pos[(i, j)] <= 1e-12: del pos[(i, j)]
        mv = 0.0
        for (i, j), sh in pos.items():
            c = C[T.票[i]].get(t, np.nan)
            if not np.isfinite(c): c = C[T.票[i]].loc[:t].dropna().iloc[-1] if len(C[T.票[i]].loc[:t].dropna()) else 0
            mv += sh * c
        E = cash + mv; eq[t] = E
    return eq


def 指标(eq):
    eq = eq.dropna(); y = len(eq) / 252; dd = (eq / eq.cummax() - 1)
    ya = eq.resample("YE").last(); yr = ya.pct_change(); yr.iloc[0] = ya.iloc[0] - 1
    m = eq.resample("ME").last(); mr = m.pct_change(); mr.iloc[0] = m.iloc[0] - 1
    r = eq.pct_change().dropna()
    out = dict(每年赚=eq.iloc[-1] ** (1 / y) - 1, 最深亏=dd.min(), 最差一年=yr.min(), 最差单月=mr.min(), 夏普=r.mean() / r.std() * np.sqrt(252))
    for nm, a, z in (("2008 秋段内最深", "2008-09-01", "2009-03-09"), ("2020 年 3 月段内最深", "2020-02-19", "2020-03-23")):
        s = eq.loc[pd.Timestamp(a) - pd.Timedelta(days=3):z]
        out[nm] = (s / s.cummax() - 1).min() if len(s) > 5 else np.nan
    return out


全周 = {}
def main():
    T = 读逐笔(); days_all = 日历()
    D = pd.concat([pd.read_parquet(os.path.join(CACHE2, f"日线_{k}.parquet"), columns=["symbol", "date", "open", "high", "low", "close"]).assign(段号=k) for k in "一二"])
    D = D[D.symbol.isin(set(T.票))]
    G = {}
    for (s, k), g in D.groupby(["symbol", "段号"]): G[(s, k)] = g.set_index("date").sort_index()
    for s in set(T.票):
        parts = [G[(s, k)].close for k in "一二" if (s, k) in G]
        if parts:
            c = pd.concat(parts); c = c[~c.index.duplicated(keep="last")].sort_index(); 全周[s] = c.resample("W-FRI").last().dropna()
    季 = {}
    rows, regs, adds = [], [], []
    版本们 = [("V0 一开始就下满", 1.0, 30, False, False), ("V1 一开始下一半，不动", 0.5, 30, False, False),
             ("V2 下一半 + 技术面（30 周线）", 0.5, 30, True, False), ("V2 相邻：初始 1/3", 1 / 3, 30, True, False), ("V2 相邻：初始 2/3", 2 / 3, 30, True, False),
             ("V2 相邻：26 周线", 0.5, 26, True, False), ("V2 相邻：34 周线", 0.5, 34, True, False),
             ("V3 下一半 + 基本面", 0.5, 30, False, True), ("V4 下一半 + 技术面 + 基本面", 0.5, 30, True, True)]
    for (策, 段), TT in T.groupby(["策略", "段"]):
        TT = TT.reset_index(drop=True); k = "一" if 段.startswith("2005") else "二"
        days = days_all[(days_all >= pd.Timestamp(段[:4] + "-01-01")) & (days_all <= pd.Timestamp(段[5:] + "-12-31"))]
        C = {s: G[(s, k)].close if (s, k) in G else pd.Series(dtype=float) for s in TT.票.unique()}
        ok = np.array([(s, k) in G and len(G[(s, k)].loc[r.进:r.出]) > 0 for s, r in zip(TT.票, TT.itertuples())])
        TT = TT[ok].reset_index(drop=True); 缺 = int((~ok).sum())
        # 进场时这只票自己的行情
        reg = []
        for r in TT.itertuples():
            w = 全周.get(r.票, pd.Series(dtype=float)).loc[:r.进 - pd.Timedelta(days=1)]
            m = w.rolling(30, min_periods=30).mean()
            if len(m.dropna()) < 5: reg.append("不知道"); continue
            up = w.iloc[-1] > m.iloc[-1]; rise = m.iloc[-1] > m.iloc[-5]
            reg.append("涨" if up and rise else ("跌" if (not up) and (not rise) else "横盘"))
        TT["行情"] = reg
        ret = {}
        for nm, f0, L, 技, 基本 in 版本们:
            if 基本 and k == "一" and not 策.startswith("温斯坦"): continue
            腿表 = {}; 事件 = {}
            for i, r in enumerate(TT.itertuples()):
                g = G[(r.票, k)].loc[r.进:r.出]
                if 基本 and r.票 not in 季:
                    try: 季[r.票] = 季报(r.票)
                    except Exception: 季[r.票] = None
                legs, 事 = 腿(r, g, f0, L, 技, 基本, 季.get(r.票) if 基本 else None)
                腿表[i] = legs; 事件[i] = 事
            eq = 账户(TT, 腿表, TT.权重.to_dict(), days, C)
            x = 指标(eq); rr = np.array([每笔收益(腿表[i]) for i in range(len(TT))]); ret[nm] = rr
            # 加上去那部分
            加腿 = [(i, lg) for i in 腿表 for lg in 腿表[i][1:]]
            a_ret = []
            for i, lg in 加腿:
                st, p, f, ex = lg; left = f; tot = 0.0
                for d, px, fr in sorted(ex, key=lambda z: (z[0], z[2])):
                    q = left * fr; tot += q * (px * (1 - 费) - p * (1 + 费)) / 腿表[i][0][1]; left -= q
                a_ret.append(tot)
            a_ret = np.array(a_ret)
            rows.append(dict(策略=策, 段=段, 版本=nm, 笔数=len(TT), 对不上我们日线的笔数=缺, **x,
                             加过的笔数=len(加腿), 加的那部分赚的占=(a_ret > 0).mean() if len(a_ret) else np.nan,
                             加的那部分合计_占满仓=a_ret.sum() if len(a_ret) else np.nan,
                             减过半的笔数=sum(1 for e in 事件.values() if any(z[0].startswith("减") for z in e)),
                             清掉的笔数=sum(1 for e in 事件.values() if any(z[0] == "清" for z in e)),
                             算数=not (基本 and k == "一")))
            print(策, 段, nm, round(x["每年赚"], 4), round(x["最深亏"], 4), flush=True)
        # 按行情分三组：每笔收益（以满仓为 1），各版本减 V0；随机打乱行情标签 500 次
        rng = np.random.default_rng(12)
        lab = TT.行情.to_numpy()
        for nm, rr in ret.items():
            for g_ in ("涨", "横盘", "跌", "不知道", "合在一起"):
                m = (lab == g_) if g_ != "合在一起" else np.ones(len(lab), bool)
                if m.sum() == 0: continue
                d0 = rr - ret["V0 一开始就下满"]; d1 = rr - ret["V1 一开始下一半，不动"]
                row = dict(策略=策, 段=段, 版本=nm, 行情=g_, 笔数=int(m.sum()), 每笔赚_占满仓=rr[m].mean(), 中位=np.median(rr[m]), 赚的占=(rr[m] > 0).mean(),
                           比一开始下满多=d0[m].mean(), 比下一半不动多=d1[m].mean())
                if g_ not in ("合在一起",) and m.sum() >= 5 and nm not in ("V0 一开始就下满",):
                    sim = np.array([d1[rng.permutation(lab) == g_].mean() for _ in range(500)])
                    row["比下一半不动多_在随机打乱里的分位"] = (sim < d1[m].mean()).mean() * 100
                regs.append(row)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "长线调仓_账户.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(regs).to_csv(os.path.join(OUT, "长线调仓_按行情.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 260)
    print(pd.DataFrame(rows)[["策略", "段", "版本", "每年赚", "最深亏", "最差一年", "2008 秋段内最深", "2020 年 3 月段内最深", "加过的笔数", "加的那部分合计_占满仓", "算数"]].round(3).to_string())


if __name__ == "__main__":
    main()
