"""期权回测架子 · 主体：拿信号表 + 期权链，按《848》四件套的默认做法逐笔走，记账、出成绩、和随机比。
Gemini 的四条回测规矩（全部写死在这里，不许关）：
  ① 买按卖一价、卖按买一价；② 只挑未平仓量 ≥500、买卖价差 ≤8%（÷ 中间价）的合约；
  ③ 卖方碰到财报日、除息日前 2 个交易日强制平；④ 标的和期权用同一天的数（默认：当天收盘定、当天收盘的买卖价成交；
     可选 --次日成交：当天收盘定、第二天收盘的买卖价成交，更保守）。
另外我们加的：拆股前一天全平（真实合约会按拆股调整，架子不模拟）；到期那天按内在价值结算，认沽到期价内 = 被行权接货。
每一笔「下单那一刻知道什么」：信号日收盘以前的标的数据 + 当天这张合约的收盘买卖价、未平仓量（Delta 没有就用当天收盘价和 20 日历史波动率反推）。"""
import os, sys, math, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 工具 as U

# 默认做法（《848》表）+ 相邻三档。★ = 我们填的（原著/行业没给），要跑三档。
默认 = {
    "期-1": dict(天数=(60, 90), delta=-0.50, 三档=(-0.35, -0.50, -0.65), 权利金上限=0.005, 到目标平=0.5, 剩天走=21),
    "期-2": dict(天数=(30, 45), 选法="等待区", delta=-0.25, 三档=(-0.15, -0.25, -0.35), 单只上限=0.15, 止盈=0.5, 接货后最多拿=60),
    "期-3": dict(天数=(30, 45), 选法="目标", delta=0.25, 三档=(0.15, 0.25, 0.35), 止盈=0.5, 止损倍=2.0, 风险=0.01),
    "期-4": dict(天数=(60, 90), delta=-0.25, 三档=(-0.15, -0.25, -0.40), 保费上限=0.025, 剩天走=21, 赚几倍走=3.0),   # ★ 「危机过去」= 标的收盘创 252 天新高；赚到 3 倍就卖：我们定的
}
单只股票上限 = 0.25; OI门槛 = 500; 价差门槛 = 0.08; 起始资金 = 100_000.0; 每张 = 100


class 链:
    """一只标的的期权链。补 Delta；加中间价、价差、剩几天。为了省内存不按天、按到期日复制数据，只存行号，用到时再切。"""
    def __init__(self, df, D, delta法="历史波动率"):
        df = U.补Delta(df, D, delta法)
        for c in ("开", "高", "低", "成交量", "隐含波动率"):              # 回测用不到的列先扔掉
            if c in df: df = df.drop(columns=c)
        df["中"] = ((df["买一价"] + df["卖一价"]) / 2).astype("float32"); df["价差比"] = ((df["卖一价"] - df["买一价"]) / df["中"]).astype("float32")
        df["剩天"] = (df["到期日"] - df["日期"]).dt.days.astype("int16")
        df["能做"] = (df["未平仓量"] >= OI门槛) & (df["价差比"] <= 价差门槛) & (df["买一价"] > 0)
        df = df.sort_values(["日期", "到期日", "类型", "行权价"]).reset_index(drop=True)
        self.df = df; d = df["日期"].to_numpy(); self._日 = np.unique(d)
        self._起 = np.searchsorted(d, self._日, "left"); self._止 = np.searchsorted(d, self._日, "right")
        self._按到期 = df.groupby("到期日").indices; self._缓存 = {}

    def 当天(self, d):
        k = np.searchsorted(self._日, np.datetime64(d))
        if k >= len(self._日) or self._日[k] != np.datetime64(d): return None
        return self.df.iloc[self._起[k]:self._止[k]]

    def 报价(self, d, key):
        """某张合约某天的收盘买卖价。第一次用到这张合约时才把它的整段报价切出来。"""
        if key not in self._缓存:
            ix = self._按到期.get(key[0])
            if ix is None: self._缓存[key] = {}
            else:
                g = self.df.iloc[ix]; g = g[(g["类型"] == key[1]) & (g["行权价"] == key[2])]
                self._缓存[key] = g.set_index("日期")[["买一价", "卖一价", "收"]].to_dict("index")
        return self._缓存[key].get(d)

    def 挑(self, d, 类型, 天数, delta=None, 行权价规则=None, 避开=None):
        g = self.当天(d)
        if g is None: return None, "当天没有期权数据"
        g = g[(g["类型"] == 类型) & (g["剩天"] >= 天数[0]) & (g["剩天"] <= 天数[1])]
        if 避开 is not None and len(避开): g = g[[not ((避开 > d) & (避开 <= e)).any() for e in g["到期日"]]]
        放宽 = False
        if g.empty:                                    # 天数窗口里没有到期日（只有月度到期时常见）：放宽到 21~60 天里离中间最近的那个，记下来
            g0 = self.当天(d); g = g0[(g0["类型"] == 类型) & (g0["剩天"] >= 21) & (g0["剩天"] <= 天数[1] + 20)]
            if 避开 is not None and len(避开): g = g[[not ((避开 > d) & (避开 <= e)).any() for e in g["到期日"]]]
            if g.empty: return None, "没有合适天数的到期日（放宽到 21~(上限+20) 天也没有）"
            放宽 = True
        mid = (天数[0] + 天数[1]) / 2; e = g.loc[(g["剩天"] - mid).abs().idxmin(), "到期日"]; g = g[g["到期日"] == e]
        g = g[g["能做"]]
        if g.empty: return None, "这个到期日没有过得了未平仓量和价差两道门的合约"
        if 行权价规则 is not None:
            r = 行权价规则(g)
            if r is None or len(r) == 0: return None, "按行权价规则没挑到"
            row = r.iloc[0]
        else:
            row = g.loc[(g["Delta"] - delta).abs().idxmin()]
        row = row.copy(); row["放宽天数"] = 放宽
        return row, ""



def _下几天有事(事件, D, d, k=2):
    i = D.index.get_loc(d); e = D.index[min(len(D) - 1, i + k)]
    return bool(((事件 > d) & (事件 <= e)).any())


def _明天拆股(D, d):
    i = D.index.get_loc(d); return i + 1 < len(D) and D["拆股"].iloc[i + 1] != 1


def 走一笔(sig, C, D, 参, 档delta, eq, 事件, 次日=False):
    """一笔从开仓走到全部了结。记账口径：现金流 + 期权按中间价盯市 + 股票按收盘价盯市；结束时的值 = 这一笔赚了多少美元。
    返回 (记录, 逐日盯市 Series)。"""
    typ = sig["类型"]; d0 = sig["日期"]
    if d0 not in D.index: return None, None
    i0 = D.index.get_loc(d0) + (1 if 次日 else 0)
    if i0 >= len(D): return None, None
    dx = D.index[i0]; S0 = float(D["收"].iloc[i0])
    rec = dict(信号日=d0.date(), 成交日=dx.date(), 标的=sig["标的"], 类型=typ, 标的价=S0)
    买 = typ in ("期-1", "期-4"); ct = "C" if typ == "期-3" else "P"
    规则 = None
    if 档delta is None and typ == "期-2" and 参["选法"] == "等待区":
        lim = sig["等待区价"]; 规则 = lambda g: g[g["行权价"] <= lim].sort_values("行权价", ascending=False)
    if 档delta is None and typ == "期-3" and 参["选法"] == "目标":
        tg = sig["第一目标"]; 规则 = lambda g: g[g["行权价"] >= tg].sort_values("行权价")
    row, why = C.挑(dx, ct, 参["天数"], delta=(档delta if 档delta is not None else 参["delta"]), 行权价规则=规则,
                    避开=(事件["财报"] if typ == "期-3" else None))
    if row is None: rec.update(结果="没做", 原因=why); return rec, None
    事件 = 事件["财报"].union(事件["除息"])
    exp = row["到期日"]; K = float(row["行权价"]); key = (exp, ct, K)
    px0 = float(row["卖一价"] if 买 else row["买一价"])
    if typ == "期-1": n = math.floor(参["权利金上限"] * eq / (px0 * 每张))
    elif typ == "期-2": n = math.floor(参["单只上限"] * eq / (K * 每张))
    elif typ == "期-3": n = min(int(参["风险"] * eq / max(sig["现货进场价"] - sig["现货止损"], 1e-9) // 每张), int(单只股票上限 * eq / (sig["现货进场价"] * 每张)))   # 12-23 加：股票市值封顶账户 25%
    else: n = int(eq // (S0 * 每张))
    if n <= 0: rec.update(结果="没做", 原因="按仓位规矩算出来 0 张"); return rec, None
    if typ == "期-4" and px0 / S0 > 参["保费上限"]: rec.update(结果="没做", 原因=f"保费 {px0 / S0:.1%} 超过 2.5%"); return rec, None
    rec.update(到期日=exp.date(), 行权价=K, 进场Delta=round(float(row["Delta"]), 2), 张数=n, 进场价=px0,
               进场价差比=round(float(row["价差比"]), 3), 进场未平仓量=int(row["未平仓量"]), 放宽天数=bool(row["放宽天数"]), 剩天=int((exp - dx).days))
    现金 = (-px0 if 买 else px0) * 每张 * n; 持 = n; 股 = 0; 中 = (row["买一价"] + row["卖一价"]) / 2
    if typ == "期-3": 股 = n * 每张; 现金 -= 股 * sig["现货进场价"]
    hi252 = D["收"].rolling(252, min_periods=200).max().to_numpy()
    marks = {}; 出因 = None; 出日 = None; 平半 = False; 接货 = False; 叫走 = False; 股到期 = None
    if typ == "期-2": 股到期 = None
    if typ == "期-3": 股到期 = D.index[min(len(D) - 1, i0 + 120)]
    for i in range(i0, len(D)):
        d = D.index[i]; S = float(D["收"].iloc[i]); Lo = float(D["低"].iloc[i])
        if 持 > 0:
            q = C.报价(d, key)
            if q is not None and np.isfinite(q["买一价"]) and np.isfinite(q["卖一价"]): 中 = (q["买一价"] + q["卖一价"]) / 2; bid, ask = q["买一价"], q["卖一价"]
            else: bid = ask = 中                                           # 当天没报价：沿用上一个中间价
            剩 = (exp - d).days; 平 = 0; 因 = None
            if i > i0:
                if _明天拆股(D, d): 平, 因 = 持, "拆股前一天平"
                elif typ == "期-1":
                    if S > sig["现货止损"]: 平, 因 = 持, "涨破空单止损"
                    elif not 平半 and Lo <= sig["第一目标"]: 平, 因 = max(1, round(持 * 参["到目标平"])), "到第一目标平一部分"; 平半 = True
                    elif not 平半 and 剩 <= 参["剩天走"]: 平, 因 = 持, "剩 21 天还没到目标"
                    elif 平半 and (剩 <= 参["剩天走"] or S > sig["现货进场价"]): 平, 因 = 持, "平过一部分后：剩 21 天或回到进场价上面"
                elif typ == "期-2":
                    if ask <= px0 * (1 - 参["止盈"]): 平, 因 = 持, "赚到一半平"
                    elif S < sig["现货止损"]: 平, 因 = 持, "跌破现货止损平"
                    elif _下几天有事(事件, D, d): 平, 因 = 持, "财报/除息前 2 天平"
                elif typ == "期-3":
                    if Lo <= sig["现货止损"]: 平, 因 = 持, "股票碰到止损"
                    elif ask <= px0 * (1 - 参["止盈"]): 平, 因 = 持, "认购赚到一半平"
                    elif ask >= px0 * (1 + 参["止损倍"]): 平, 因 = 持, "认购亏到 2 倍认赔"
                    elif _下几天有事(事件, D, d): 平, 因 = 持, "财报/除息前 2 天平"
                elif typ == "期-4":
                    if np.isfinite(hi252[i]) and S >= hi252[i]: 平, 因 = 持, "危机过去（创一年新高）卖回"
                    elif bid >= px0 * 参["赚几倍走"]: 平, 因 = 持, "赚到 3 倍卖回"
                    elif 剩 <= 参["剩天走"]: 平, 因 = 持, "剩 21 天卖回"
            if 平 == 0 and 持 > 0 and (i + 1 >= len(D) or D.index[i + 1] > exp):     # 到期那天：按内在价值结算
                if ct == "P":
                    if 买: 现金 += max(K - S, 0) * 每张 * 持
                    elif S < K: 现金 -= K * 每张 * 持; 股 += 持 * 每张; 接货 = True; 股到期 = D.index[min(len(D) - 1, i + 参["接货后最多拿"])]
                else:
                    if S > K: 现金 += K * 股; 股 = 0; 叫走 = True
                持 = 0; 出因 = "到期" + ("被行权接货" if 接货 else "被叫走" if 叫走 else "作废"); 出日 = d
            elif 平 > 0:
                现金 += (bid if 买 else -ask) * 每张 * 平; 持 -= 平; 出日 = d
                if 持 == 0: 出因 = 因
        if 股 > 0 and 持 == 0:                                               # 只剩股票：按现货计划管
            sell = False
            if typ == "期-3" and Lo <= sig["现货止损"] and i > i0:            # 12-23 改：盘中碰止损按止损价卖（跳空按开盘），和对照一样
                卖 = min(float(D["开"].iloc[i]), sig["现货止损"]); 现金 += 股 * 卖; 股 = 0; 出日 = d; 出因 = (出因 or "") + " → 股票碰止损卖"
            elif typ == "期-3" and (d >= 股到期 or _明天拆股(D, d)): sell = True
            if typ == "期-2" and (S < sig["现货止损"] or S >= sig["第一目标"] or d >= 股到期 or _明天拆股(D, d)): sell = True
            if sell: 现金 += 股 * S; 股 = 0; 出日 = d; 出因 = (出因 or "") + " → 股票按现货计划卖"
        marks[d] = 现金 + (中 if 买 else -中) * 每张 * 持 + 股 * S
        if 持 == 0 and 股 == 0: break
    m = pd.Series(marks)
    rec.update(结果="做了", 出场日=出日.date() if 出日 is not None else None, 出场原因=出因, 盈亏=round(float(m.iloc[-1]), 2), 拿几天=len(m),
               接货=接货, 被叫走=叫走, 占账户pct=round(abs(px0 * 每张 * n) / eq * 100, 2))
    if typ == "期-3": rec["对照_只拿股票"] = round(只拿股票(sig, D, i0, n * 每张), 2); rec["对照_只拿股票_同出场"] = round(只拿股票_同出场(sig, D, i0, n * 每张), 2)
    if typ == "期-4":
        seg = D["收"].iloc[i0:i0 + len(m)]; rec["期间标的最大跌幅pct"] = round(float((seg / seg.iloc[0]).min() - 1) * 100, 1)
        rec["保险盈亏占股票市值pct"] = round(float(m.iloc[-1]) / (S0 * 每张 * n) * 100, 2)
    return rec, m


def 只拿股票(sig, D, i0, sh):
    """期-3 的对照：同样的股票、不卖认购，按现货默认做法走（1.5R 卖一半、止损提到成本、最多 120 天、跳空按开盘价）。"""
    E, st = sig["现货进场价"], sig["现货止损"]; R = E - st; tg = E + 1.5 * R; got = 0.0; half = False
    for i in range(i0 + 1, min(len(D), i0 + 121)):
        o, h, l, c = (float(D[k].iloc[i]) for k in ("开", "高", "低", "收"))
        if l <= st: return got + (sh / 2 if half else sh) * (min(o, st) - E)
        if not half and h >= tg: got = sh / 2 * (max(o, tg) - E); half = True; st = E
    return got + (sh / 2 if half else sh) * (c - E)


def 只拿股票_同出场(sig, D, i0, sh):
    """期-3 的第二个对照：股票出场和期-3 里的股票一模一样（碰止损按止损价、跳空按开盘；最多 120 天收盘走；不卖一半）。"""
    E, st = sig["现货进场价"], sig["现货止损"]
    for i in range(i0 + 1, min(len(D), i0 + 121)):
        o, l, c = (float(D[k].iloc[i]) for k in ("开", "低", "收"))
        if l <= st: return sh * (min(o, st) - E)
    return sh * (c - E)


class 账户:
    """按进场日顺序一笔笔走；每笔的仓位按「进场那天的账户」算（只用那天以前已经发生的盈亏）。"""
    def __init__(self): self.走过 = []
    def 当天(self, d):
        return 起始资金 + sum(float(m.loc[:d].iloc[-1]) for m in self.走过 if m.index[0] <= d)
    def 曲线(self, 日历):
        tot = pd.Series(0.0, index=日历)
        for m in self.走过:
            s = m.reindex(日历).ffill(); s[日历 < m.index[0]] = 0.0; tot += s.fillna(0.0)
        return 起始资金 + tot


def 跑(sigs, 链们, Ds, 事件们, 档=None, 次日=False):
    A = 账户(); recs = []
    for _, s in sigs.sort_values("日期").iterrows():
        t = s["标的"]
        if t not in 链们: continue
        r, m = 走一笔(s, 链们[t], Ds[t], 默认[s["类型"]], 档, A.当天(s["日期"]), 事件们[t], 次日)
        if r is None: continue
        recs.append(r)
        if m is not None and len(m): A.走过.append(m)
    return pd.DataFrame(recs), A


def 成绩(R, A, 日历, 起, 止):
    if R is None or len(R) == 0: return dict(笔数=0)
    sd = pd.to_datetime(R["信号日"]); r = R[(R["结果"] == "做了") & (sd >= 起) & (sd <= 止)]
    c = A.曲线(日历).loc[起:止]
    out = dict(笔数=len(r), 没做=int(((R["结果"] == "没做") & (sd >= 起) & (sd <= 止)).sum()))
    if len(c) > 20:
        yrs = len(c) / 252; out["每年赚pct"] = round(((c.iloc[-1] / c.iloc[0]) ** (1 / yrs) - 1) * 100, 2); out["最深亏pct"] = round(float((c / c.cummax() - 1).min()) * 100, 1)
    if len(r):
        w = r["盈亏"][r["盈亏"] > 0]; l = r["盈亏"][r["盈亏"] <= 0]
        out.update(胜率pct=round(len(w) / len(r) * 100, 1), 利润因子=(round(w.sum() / -l.sum(), 2) if l.sum() < 0 else None), 合计盈亏=round(r["盈亏"].sum(), 0))
    return out


def 随机信号(真, Ds, rng, 起, 止):
    """每一笔真信号换成同一只票、同一段时间里随机的一天；价位按真信号离收盘几个 ATR 原样搬过去。"""
    out = []
    for _, s in 真.iterrows():
        D = Ds[s["标的"]]; idx = D.index[(D.index >= 起) & (D.index <= 止)]
        if len(idx) < 30: continue
        A = (D["高"] - D["低"]).rolling(14).mean(); d0 = s["日期"]; a0 = A.get(d0, np.nan); c0 = D["收"].get(d0, np.nan)
        d = idx[rng.integers(20, len(idx) - 5)]; a = A[d]; c = D["收"][d]
        n = dict(s); n["日期"] = d
        for k in ("现货进场价", "现货止损", "第一目标", "等待区价"):
            if np.isfinite(s[k]) and np.isfinite(a0) and a0 > 0: n[k] = c + (s[k] - c0) / a0 * a
        out.append(n)
    return pd.DataFrame(out)
