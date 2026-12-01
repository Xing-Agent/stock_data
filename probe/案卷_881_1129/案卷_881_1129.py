# -*- coding: utf-8 -*-
"""《881》脾性表重做 · 第一部分「案例」：每一个大顶、大底一行，再按上涨、下跌、横盘三种时候分段列。引擎外。
用法：python3 案卷_881_1129.py QQQ   →  out/QQQ_案例.md + out/QQQ_*.csv
口径（都写进报告「怎么认的」一节）：
  大顶大底：周线收盘（复权）之字形，回落 / 反弹 ≥ 门槛 才算（卡里「历史性格」：普通 ETF 20%，三倍杠杆和个股 40%）。相邻两档（门槛 ±5 个点）也跑，看切出来的变不变。
  顶 / 底在哪一天：两个之字形转折之间日线收盘最高 / 最低的那天。
  做顶区：顶前后收盘在顶价 ×(1 − 带宽) 之上的那一段（带宽：QQQ / SPY 10%）；中间掉出去不到 40 个交易日又回来的，算同一个区（两个顶中间回落一成也认得出）；不越过前后两个大转折。
         「正式跌下来」= 最后一次掉出去、之后 40 天都没回来的那天。做底区反过来。
  区里的高点 / 低点：日线最高价 / 最低价的小之字形（带宽的三分之一，QQQ 是 3.3%）。列出来的价位是**不复权的原价**（和看图软件默认对得上），算涨跌用复权价。
  形态：照《807》第 5 条 / Gemini 的排他次序认一个（尖 → 头肩 / 箱子 / 两个 → 楔形或高点降低 → 说不清）：
    尖顶：做顶 < 4 周、前 4 周涨 > 25%（底反过来）；头肩：左肩 = 头左边区里最高的高点、右肩 = 右边最高的，两个肩都比头低 3% 以上、相差 5% 以内、离头各 2 周以上；
    箱子：≥ 3 个高点在 2% 以内；两个顶：另一个高点和顶差 3% 以内、隔 3~15 周；楔形：新高一次比一次高得少；高点降低：顶之后又有一个低 2% 以上的高点。
  下面这些是原来那套（可以同时有几种），放在「看着也像」里：
    尖顶 / V 形底：区里离顶价 3% 以内的高点只有一个（隔 2 周以内的算同一个）；
    两个顶 / 三个顶：区里离顶价 3% 以内的高点有 2 / 3 个，中间至少隔 2 周；
    头肩：区里顶的左右各有一个比顶低 2% 以上的高点，两个肩相差不到 4%；
    箱子（平行）：做顶区 ≥ 8 周，区里 ≥ 3 个高点、≥ 2 个低点，高点都在 4% 以内、低点都在 4% 以内；
    高点降低：顶之后、正式跌下来之前，又出了一个比顶低 2% 以上的高点；
    高点抬高但越来越没劲：顶是一串抬高的高点里的最后一个，最后一次比前一个高出的幅度，小于前一次；
    向上打流动性（假突破）：顶比区里前一个高点高出不到 3%，10 天内收盘又回到那个前高下面。
  量：做顶区日均量 ÷ 进区前 60 天日均量；顶那天的量 ÷ 前 50 天日均量。
  跌下来的第一段：顶以后日线之字形（5%）第一个低点、之后的反抽高点；反抽到了哪里：颈线（区里顶两侧最低的那个低点）、20 日线、箱子下沿，差 1.5% 以内算碰到。
  黄灯 / 红灯：照卡里 big_cycle_lights.md 原样算（周线 / 日线收盘）。
  段：顶到底 = 下跌段，底到顶 = 上涨段。段里的回调 / 反弹 = 日线收盘之字形 5%。回调低点「踩到哪条线」= 低点在 20 / 50 / 200 日线上方 2% 以内或者更低，就算踩到（或跌破）了那条线；反弹高点在线下方 2% 以内或更高，算弹到（或冲过）了。
     台阶式 / 一口气：段里 ≥ 8% 的回调 0 次 = 一口气，1 次 = 中间，≥ 2 次 = 台阶式。急跌 / 阴跌：段 ≤ 13 周，或最狠的 4 周占了全段跌幅的 60% 以上 = 急跌，否则阴跌。
  横盘：日线收盘在一个箱子里（最高收盘 − 最低收盘 ≤ 8 倍 ATR14 中位数，而且不超过 15%）、≥ 40 天；相邻两档（6 倍 / 30 天、10 倍 / 50 天）也跑。
     往哪边破：箱子结束后第一次收盘出箱。假动作：破之前 10 天里，最低价先碰到箱底（往上破的）/ 最高价先碰到箱顶（往下破的），差 0.25 倍 ATR 以内也算。"""
import os, sys, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 数据
def 读ETF(s, 起=None, 止="2021-12-31"):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index()
    k = d.adjusted_close / d.close; x = pd.DataFrame({"o": d.open * k, "h": d.high * k, "l": d.low * k, "c": d.adjusted_close, "v": d.volume, "hr": d.high, "lr": d.low, "cr": d.close})
    return x.loc[起:止]

def 读ETF长(s, 起=None, 止="2021-12-31"):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/指数ETF_1993起_1122/{s}_日线_1993起.csv"), parse_dates=["date"]).set_index("date").sort_index()
    k = d.adjusted_close / d.close
    return pd.DataFrame({"o": d.open * k, "h": d.high * k, "l": d.low * k, "c": d.adjusted_close, "v": d.volume, "hr": d.high, "lr": d.low, "cr": d.close}).loc[起:止]


def 读ETF拼(s, 起=None, 止="2021-12-31"):
    """1993 起那份（Yahoo，到 2004 年）接 2003-09 起那份（Polygon）：在接缝那天把前一段的复权价乘一个系数对齐，原价不动。"""
    a = 读ETF长(s); b = 读ETF(s, None, 止); 缝 = b.index[0]
    r = b.c.iat[0] / a.c.loc[缝] if 缝 in a.index else 1.0
    a = a.loc[:缝 - pd.Timedelta(days=1)].copy()
    for k in ("o", "h", "l", "c"): a[k] *= r
    return pd.concat([a, b]).loc[起:止]


def 读个股(s, 起=None, 止="2021-12-31"):
    """个股用 2004 并池那份面板（已按拆股、分红折算），原价那几列也用它（写明）。"""
    import pyarrow.parquet as pq
    f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); cols = [f"('{x}', '{s}')" for x in ("open", "high", "low", "close", "volume")]
    t = pq.read_table(f, columns=cols + ["date"]).to_pandas(); t = t.set_index("date") if "date" in t.columns else t; t.index = pd.to_datetime(t.index)
    t.columns = [c[0] if isinstance(c, tuple) else c.split("'")[1] for c in t.columns]
    x = pd.DataFrame({"o": t.open, "h": t.high, "l": t.low, "c": t.close, "v": t.volume}).dropna(subset=["c"]); x["hr"], x["lr"], x["cr"] = x.h, x.l, x.c
    return x.loc[起:止]


def 读币(s, 起=None, 止=None):
    d = pd.read_csv(os.path.join(ROOT, f"market_tech_exam_1118/{s}_日线_Coinbase.csv")); d["date"] = pd.to_datetime(d.time).dt.tz_localize(None).dt.normalize(); d = d.set_index("date").sort_index()
    x = pd.DataFrame({"o": d.open, "h": d.high, "l": d.low, "c": d.close, "v": d.volume}); x["hr"], x["lr"], x["cr"] = x.h, x.l, x.c
    return x.loc[起:止]


def 读指数(名, 起=None, 止="2021-12-31"):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/指数长历史_1123/{名}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index()
    x = pd.DataFrame({"o": d.open, "h": d.high, "l": d.low, "c": d.close, "v": d.volume}).loc[起:止]
    x["h"] = x.h.where(x.h.notna() & (x.h > 0), x.c); x["l"] = x.l.where(x.l.notna() & (x.l > 0), x.c); x["hr"], x["lr"], x["cr"] = x.h, x.l, x.c; return x

# ---------------------------------------------------------------- 工具
def 之字(p, thr):
    """收盘之字形：返回 [(位置, 'H'/'L')]。thr 是比例。"""
    piv = []; 向 = 0; hi = lo = 0
    for i in range(1, len(p)):
        if 向 >= 0 and p[i] > p[hi]: hi = i
        if 向 <= 0 and p[i] < p[lo]: lo = i
        if 向 >= 0 and p[i] <= p[hi] * (1 - thr):
            if 向 == 0 or True: piv.append((hi, "H")); 向 = -1; lo = i
        elif 向 <= 0 and p[i] >= p[lo] * (1 + thr):
            piv.append((lo, "L")); 向 = 1; hi = i
    # 去掉连续同向（只留更极端的）
    out = []
    for i, t in piv:
        if out and out[-1][1] == t:
            if (t == "H" and p[i] > p[out[-1][0]]) or (t == "L" and p[i] < p[out[-1][0]]): out[-1] = (i, t)
        else: out.append((i, t))
    return out

def 高低之字(h, l, thr):
    """最高 / 最低价的之字形（区里认高点、低点用）。"""
    piv = []; 向 = 0; hi = lo = 0
    for i in range(1, len(h)):
        if h[i] > h[hi] and 向 >= 0: hi = i
        if l[i] < l[lo] and 向 <= 0: lo = i
        if 向 >= 0 and l[i] <= h[hi] * (1 - thr): piv.append((hi, "H")); 向 = -1; lo = i
        elif 向 <= 0 and h[i] >= l[lo] * (1 + thr): piv.append((lo, "L")); 向 = 1; hi = i
    if 向 == 1: piv.append((hi, "H"))
    elif 向 == -1: piv.append((lo, "L"))
    return piv

def 周(d): return d.resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna(subset=["c"])

def 灯(d):
    """照 big_cycle_lights.md：黄灯（周线）、红灯（日线）亮起的日期。"""
    w = 周(d).c; m40 = w.rolling(40).mean(); 黄 = (w < w.shift(1).rolling(13).min()) & (m40 < m40.rolling(52).max())
    黄日 = list(w.index[黄 & ~黄.shift(1, fill_value=False)])
    c = d.c.to_numpy(); n = len(c); s200 = d.c.rolling(200).mean().to_numpy(); 红日 = []
    sl = np.array([i for i in range(3, n - 3) if c[i] < c[i - 3:i].min() and c[i] < c[i + 1:i + 4].min()])
    亮 = False; 下 = 0; 破 = -1; 破后最低 = np.inf; 反弹 = False
    for t in range(220, n):
        下 = 下 + 1 if c[t] < s200[t] else 0
        if 亮:
            if all(c[t - j] > s200[t - j] for j in range(10)) and s200[t] > s200[t - 20]: 亮 = False
            continue
        lows = sl[(sl >= t - 65) & (sl <= t - 3)]                       # 只用已经认得出的波段低点（右边要 3 天）
        if len(lows) == 0: continue
        箱 = np.median(c[lows]); 急 = c[t] < 箱 and c[t] < s200[t] and c[t] / c[t - 10] - 1 <= -0.10
        慢 = False
        if s200[t] <= s200[t - 20] and 下 >= 10:
            if 破 < 0 and c[t] < 箱 * 0.985: 破 = t; 破后最低 = c[t]; 反弹 = False
            elif 破 >= 0:
                if t - 破 > 15 or c[t] >= 箱: 破 = -1
                else:
                    if c[t] > c[t - 1]: 反弹 = True
                    if 反弹 and c[t] < 破后最低: 慢 = True
                    破后最低 = min(破后最低, c[t])
        if 急 or 慢: 红日.append(d.index[t]); 亮 = True; 破 = -1
    return 黄日, 红日

def 线(d):
    return {k: d.c.rolling(k, min_periods=k).mean().to_numpy() for k in (20, 50, 200)}

def 踩到(价, i, L, tol=0.02, 上=True):
    """回调低点（上=True）：到没到 20 / 50 / 200 日线（离线 2% 以内或更低都算到了）。反弹高点：弹没弹到（离线 2% 以内或更高）。返回 (到20, 到50, 到200)，线没算出来的是 None。"""
    out = []
    for k in (20, 50, 200):
        m = L[k][i]
        if not np.isfinite(m): out.append(None)
        else: out.append(bool(价 <= m * (1 + tol)) if 上 else bool(价 >= m * (1 - tol)))
    return tuple(out)


def 落点文字(xs, 上):
    xs = [x for x in xs if x[2] is not None]
    if not xs: return "—", (0, 0, 0, 0)
    n = len(xs); a, b, c_ = (sum(x[j] for x in xs) for j in range(3))
    词 = "踩到或跌破" if 上 else "弹到或冲过"
    return f"{n} 次里：{词} 20 日线 {a} 次、50 日线 {b} 次、200 日线 {c_} 次", (n, a, b, c_)


def f(x, p=0): return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else (f"{x:+.{p}%}" if p >= 0 else str(x))
def 日(x): return pd.Timestamp(x).strftime("%Y-%m-%d")

# ---------------------------------------------------------------- 顶和底
def 列点(点, 主价, 高, d, 最多=10):
    """关键高点 / 低点：离最高（最低）6% 以内的，按时间排，原价。"""
    if not 点: return "—"
    m = 主价 if 主价 is not None else (max(p for _, p in 点) if 高 else min(p for _, p in 点))
    z = [(i, p) for i, p in 点 if (p >= m * 0.94 if 高 else p <= m * 1.06)][-最多:]
    raw = d.hr.to_numpy() if 高 else d.lr.to_numpy()
    return "；".join(f"{日(d.index[i])} {raw[i]:.2f}" for i, _ in z)


def 关键位(d, 顶, K, 末, 止):
    """跌到关键位有没有弹、跌破以后反抽过没过、之后怎么走（底反过来）。K 是复权价。返回 (dict, 图上的点)。"""
    c, h, l, o = d.c.to_numpy(), d.h.to_numpy(), d.l.to_numpy(), d.o.to_numpy(); idx = d.index; n = len(c); 原 = (d.cr / d.c).to_numpy()
    pc = np.r_[np.nan, c[:-1]]; A = pd.Series(np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)).rolling(14, min_periods=5).mean().to_numpy()
    s = (lambda x: x) if 顶 else (lambda x: -x)                         # 顶：往下是「跌」；底：反过来
    H, L_, C = (h, l, c) if 顶 else (-l, -h, -c); K_ = s(K)
    out = {}; 点 = []; 止 = min(n - 1, max(止, 末 + 260))
    碰 = next((j for j in range(末 + 1, 止 + 1) if L_[j] <= K_ + 0.01 * abs(K)), None)
    if 碰 is None: return dict(碰到关键位="没" + ("跌" if 顶 else "涨") + "到"), 点
    破 = next((j for j in range(碰, 止 + 1) if C[j] < K_), None)
    end = 破 if 破 is not None else min(止, 碰 + 40); 弹 = (H[碰:end + 1].max() - K_) / abs(K) if end >= 碰 else 0.0; jb = 碰 + int(np.argmax(H[碰:end + 1]))
    out["碰到关键位"] = f"{日(idx[碰])}；" + ("碰到当天就收在关键位" + ("下面" if 顶 else "上面") + "，没有" + ("弹" if 顶 else "回落") if 弹 <= 0.002 else f"碰到以后{'弹' if 顶 else '回落'}了 {弹:.1%}") + f"（到 {日(idx[jb])} {abs(H[jb]) * 原[jb]:.2f}）" + ("" if 破 is not None else "，后来没有收盘跌破" if 顶 else "，后来没有收盘站上去")
    点 += [("碰到关键位", 日(idx[碰]), round(abs(L_[碰]) * 原[碰], 2))]
    if 破 is None: return out, 点
    点 += [("收盘跌破" if 顶 else "收盘站上", 日(idx[破]), round(float(d.cr.iat[破]), 2))]
    win = range(破 + 1, min(n, 破 + 41)); 过 = None
    for j in win:
        if C[j] > K_ and C[j - 1] > K_ and j - 1 > 破: 过 = j; break
    if 过 is not None:
        结 = "过了（连着两天收回到关键位上面）" if 顶 else "没守住（连着两天跌回关键位下面）"; jr = 过
    else:
        jr = 破 + 1 + int(np.argmax(H[破 + 1:min(n, 破 + 41)])) if 破 + 1 < n else 破
        距 = (K_ - H[jr]) / (A[jr] if np.isfinite(A[jr]) and A[jr] > 0 else abs(K) * 0.01)
        结 = ("碰到没过（反抽到关键位 0.5 倍 ATR 以内，没收回去）" if 顶 else "踩到守住了（回踩到关键位 0.5 倍 ATR 以内，没跌回去）") if 距 <= 0.5 else f"没" + ("抽" if 顶 else "踩") + f"回来（最近还差 {距:.1f} 倍 ATR）"
    out["跌破后反抽" if 顶 else "站上后回踩"] = f"{结}：{日(idx[jr])} {abs(H[jr] if 过 is None else C[jr]) * 原[jr]:.2f}"
    点 += [(("反抽高点" if 顶 else "回踩低点") if 过 is None else ("收回关键位" if 顶 else "跌回关键位"), 日(idx[jr]), round(abs(H[jr] if 过 is None else C[jr]) * 原[jr], 2))]
    后 = lambda m: (c[min(n - 1, jr + m)] / c[jr] - 1) if jr + m < n else np.nan
    out["之后20天"] = f"{后(20):+.1%}" if np.isfinite(后(20)) else "数据到头"; out["之后60天"] = f"{后(60):+.1%}" if np.isfinite(后(60)) else "数据到头"
    out["_结果"] = ("过了" if 顶 else "没守住") if 过 is not None else (("碰到没过" if 顶 else "踩到守住") if ("碰到没过" in 结 or "守住了" in 结) else "没回来"); out["_后60"] = 后(60); out["_弹"] = 弹; out["_后20"] = 后(20)
    return out, 点


def 认(d, i0, 类, 带, 界=None):
    """i0 = 顶（类='顶'）或底在日线里的位置。返回一行 dict。"""
    c, h, l, v = d.c.to_numpy(), d.h.to_numpy(), d.l.to_numpy(), d.v.to_numpy(); idx = d.index; n = len(c); P = c[i0]; 顶 = 类 == "顶"
    out_ = (lambda j: c[j] < P * (1 - 带)) if 顶 else (lambda j: c[j] > P * (1 + 带))
    lo_, hi_ = 界 if 界 else (0, n - 1)
    a = i0; 连 = 0; j = i0                                              # 往前找：出区连续不到 40 天的算区里的一段（两个顶中间回落一成也算一个顶）
    while j > lo_:
        j -= 1; 连 = 连 + 1 if out_(j) else 0
        if 连 >= 40: break
        if 连 == 0: a = j
    b = i0; 连 = 0; j = i0
    while j < hi_:
        j += 1; 连 = 连 + 1 if out_(j) else 0
        if 连 >= 40: break
        if 连 == 0: b = j
    破 = b + 1 if b + 1 < n else None
    hh, ll = (h, l)
    piv = 高低之字(hh[a:b + 1], ll[a:b + 1], 带 / 3); piv = [(a + i, t) for i, t in piv]
    极 = "H" if 顶 else "L"; 反 = "L" if 顶 else "H"; 价 = hh if 顶 else ll
    点 = [(i, 价[i]) for i, t in piv if t == 极]; 谷 = [(i, (ll if 顶 else hh)[i]) for i, t in piv if t == 反]
    if not 点: 点 = [(i0, 价[i0])]
    k = int(np.argmax([p for _, p in 点])) if 顶 else int(np.argmin([p for _, p in 点])); 主i, 主价 = 点[k]
    近 = [(i, p) for i, p in 点 if (p >= 主价 * 0.97 if 顶 else p <= 主价 * 1.03)]
    近2 = [近[0]]
    for i, p in 近[1:]:
        if i - 近2[-1][0] >= 10: 近2.append((i, p))
    周数 = (idx[b] - idx[a]).days / 7; 标 = []
    if len(近2) == 1: 标.append("尖顶（区里只有一个高点）" if 顶 else "V 形底（区里只有一个低点）")
    if len(近2) == 3: 标.append("三个顶" if 顶 else "三个底")
    elif len(近2) == 2: 标.append("两个顶" if 顶 else "两个底")
    左 = [(i, p) for i, p in 点[:k] if (p <= 主价 * 0.98 if 顶 else p >= 主价 * 1.02)]; 右 = [(i, p) for i, p in 点[k + 1:] if (p <= 主价 * 0.98 if 顶 else p >= 主价 * 1.02)]
    if 左 and 右 and abs(左[-1][1] / 右[0][1] - 1) < 0.04: 标.append("头肩顶" if 顶 else "头肩底")
    if 周数 >= 8 and len(点) >= 3 and len(谷) >= 2 and max(p for _, p in 点) / min(p for _, p in 点) - 1 < 0.04 and max(p for _, p in 谷) / min(p for _, p in 谷) - 1 < 0.04:
        标.append("箱子（平行）" + ("，派发" if 顶 else "，吸筹"))
    if 右 and 顶: 标.append("高点降低")
    if 右 and not 顶: 标.append("低点抬高")
    if 顶 and k >= 2 and 点[k - 1][1] > 点[k - 2][1] and 主价 > 点[k - 1][1] and (主价 / 点[k - 1][1]) < (点[k - 1][1] / 点[k - 2][1]): 标.append("高点抬高但越来越没劲")
    if not 顶 and k >= 2 and 点[k - 1][1] < 点[k - 2][1] and 主价 < 点[k - 1][1] and (点[k - 1][1] / 主价) < (点[k - 2][1] / 点[k - 1][1]): 标.append("低点降低但越跌越没劲")
    if k >= 1:
        前 = 点[k - 1][1]
        if 顶 and 主价 > 前 and 主价 / 前 - 1 < 0.03 and any(c[j] < 前 for j in range(主i, min(n, 主i + 11))): 标.append("向上打流动性（冲过前高又掉回来）")
        if not 顶 and 主价 < 前 and 1 - 主价 / 前 < 0.03 and any(c[j] > 前 for j in range(主i, min(n, 主i + 11))): 标.append("往下砸一下又收回来（假跌破）")
    if not 标: 标 = ["说不清"]
    if any(x.startswith("头肩") for x in 标) and 标[0].startswith(("尖顶", "V 形底")):   # 区里只有一个最高点、但两边有肩的，算头肩
        h_ = [x for x in 标 if x.startswith("头肩")][0]; 标.remove(h_); 标.insert(0, h_)
    # 量
    vv = pd.Series(v, dtype=float); 区量 = np.nanmean(vv[a:b + 1]) / np.nanmean(vv[max(0, a - 60):a]) if a >= 20 and np.isfinite(vv[max(0, a - 60):a]).any() else np.nan
    极日量 = vv[主i] / np.nanmean(vv[max(0, 主i - 50):主i]) if 主i >= 20 else np.nan
    颈 = None
    if len(近2) >= 2:
        z = [p for i, p in 谷 if 近2[0][0] < i < 近2[-1][0]]
        if z: 颈 = min(z) if 顶 else max(z)
    箱边 = (min(p for _, p in 谷) if 谷 else None) if 顶 else (max(p for _, p in 谷) if 谷 else None)
    # 第一段
    第一 = {}
    if 破 is not None:
        seg = c[i0:min(n, i0 + 400)]; zz = 之字(seg if 顶 else seg, 0.05)
        zz = [(i0 + i, t) for i, t in zz if i > 0]
        p1 = [x for x in zz if x[1] == ("L" if 顶 else "H")]
        if p1:
            j1 = p1[0][0]; nxt = [x for x in zz if x[0] > j1 and x[1] == ("H" if 顶 else "L")]
            if nxt:
                j2 = nxt[0][0]; 段1 = c[j1] / P - 1; 反抽 = (c[j2] - c[j1]) / (P - c[j1]) if P != c[j1] else np.nan
                L = 线(d); 到 = []
                if 颈 and abs(c[j2] / 颈 - 1) <= 0.015: 到.append("颈线")
                if np.isfinite(L[20][j2]) and abs(c[j2] / L[20][j2] - 1) <= 0.015: 到.append("20 日线")
                if 箱边 and abs(c[j2] / 箱边 - 1) <= 0.015: 到.append("箱子边" if 顶 else "箱子上沿")
                if (顶 and c[j2] > (箱边 or np.inf)) or ((not 顶) and c[j2] < (箱边 or -np.inf)): 到.append("回到区里")
                天 = (idx[j1] - idx[i0]).days; 时 = f"{天} 天" if 天 < 14 else f"{天 // 7} 周"
                第一 = dict(第一段=f"{段1:+.1%}，{时}到 {日(idx[j1])}", 反抽=(f"{'反抽' if 顶 else '回踩'}到 {日(idx[j2])}，收回第一段的 {反抽:.0%}" if 反抽 <= 1 else f"第一段走完就是这一轮的{'底' if 顶 else '顶'}，之后{'涨过了顶' if 顶 else '跌破了底'}"),
                            反抽到=("、".join(到) if 到 else "都没到"), 走法=("一口气" if 反抽 < 0.382 else ("先" + ("反抽" if 顶 else "回踩") + "一大截再走" if 反抽 <= 1 else "—")))
    # ---- 排他次序（《807》第 5 条 / Gemini《806》）：尖 → 头肩 / 箱子 / 两个 → 楔形或高点降低 → 说不清
    前4 = c[i0] / c[max(0, i0 - 20)] - 1; 名 = (lambda x, y: x if 顶 else y)
    间隔 = lambda i, j: abs(i - j)
    同高 = lambda p, tol: (abs(p / 主价 - 1) <= tol)
    if 周数 < 4 and ((前4 > 0.25) if 顶 else (前4 < -0.25)): 排 = 名("尖顶", "V 形底")
    else:
        左3 = [p for i, p in 点[:k] if (p <= 主价 / 1.03 if 顶 else p >= 主价 * 1.03)]; 右3 = [p for i, p in 点[k + 1:] if (p <= 主价 / 1.03 if 顶 else p >= 主价 * 1.03)]
        箱3 = [近2[0]] if 近2 else []
        for i, p in 近2[1:]:
            if 同高(p, 0.02): 箱3.append((i, p))
        两 = [(i, p) for i, p in 点 if i != 主i and 同高(p, 0.03) and 15 <= 间隔(i, 主i) <= 75]
        肩 = None
        if k >= 1 and k + 1 < len(点):                                   # 左肩 = 头左边最高的那个高点，右肩 = 头右边最高的那个（底反过来）
            lsel = max(点[:k], key=lambda x: x[1]) if 顶 else min(点[:k], key=lambda x: x[1]); rsel = max(点[k + 1:], key=lambda x: x[1]) if 顶 else min(点[k + 1:], key=lambda x: x[1])
            低3 = (lambda p: p <= 主价 / 1.03) if 顶 else (lambda p: p >= 主价 * 1.03)
            if 低3(lsel[1]) and 低3(rsel[1]) and abs(lsel[1] / rsel[1] - 1) <= 0.05 and 主i - lsel[0] >= 10 and rsel[0] - 主i >= 10: 肩 = (lsel[0], rsel[0])
        if 肩: 排 = 名("头肩顶", "头肩底") + f"（左肩 {日(idx[肩[0]])}、右肩 {日(idx[肩[1]])}）"
        elif len([x for x in 近2 if 同高(x[1], 0.02)]) >= 3: 排 = 名("箱子（≥3 个高点在 2% 以内）", "箱子（≥3 个低点在 2% 以内）")
        elif 两: 排 = 名("两个顶（隔 3~15 周、差 3% 以内）", "两个底（隔 3~15 周、差 3% 以内）")
        elif 顶 and "高点抬高但越来越没劲" in 标: 排 = "楔形（新高越来越没劲）"
        elif (not 顶) and "低点降低但越跌越没劲" in 标: 排 = "楔形（新低越来越没劲）"
        elif 右: 排 = 名("高点降低", "低点抬高")
        else: 排 = "说不清"
    if 周数 < 4 and not 排.startswith(("尖", "V")): 排 += "（做区不到 4 周，很快）"
    旧 = [x for x in 标 if x.split("（")[0] not in 排]
    # ---- 关键位：两个顶 / 三个顶 / 头肩用颈线，其余用区里最低的那个低点（底反过来）
    颈 = None
    if len(近2) >= 2:
        z = [p for i, p in 谷 if 近2[0][0] < i < 近2[-1][0]]
        if z: 颈 = min(z) if 顶 else max(z)
    箱边 = (min(p for _, p in 谷) if 谷 else None) if 顶 else (max(p for _, p in 谷) if 谷 else None)
    K = 颈 if 颈 is not None else (箱边 if 箱边 is not None else (ll[a:b + 1].min() if 顶 else hh[a:b + 1].max()))
    K名 = "颈线" if 颈 is not None else ("区里最低的低点" if 顶 else "区里最高的高点")
    末 = max(i for i, _ in 点); 关, 点们 = 关键位(d, 顶, K, 末, 界[1] if 界 else n - 1)
    k原 = d.cr.iat[末] / c[末]
    点们 = [(名("顶", "底"), 日(idx[i0]), round(float(d.cr.iat[i0]), 2))] + [(名("区里高点", "区里低点"), 日(idx[i]), round(float((d.hr if 顶 else d.lr).iat[i]), 2)) for i, _ in 点] + \
          [(名("区里低点", "区里高点"), 日(idx[i]), round(float((d.lr if 顶 else d.hr).iat[i]), 2)) for i, _ in 谷] + [(f"关键位（{K名}）", "水平线", round(K * k原, 2))] + 点们
    次 = ""
    if 末 != 主i:
        次 = f"{日(idx[末])} {float((d.hr if 顶 else d.lr).iat[末]):.2f}（比{名('顶', '底')}{'低' if 顶 else '高'} {abs(价[末] / 主价 - 1):.1%}，在{名('顶', '底')}之后 {(idx[末] - idx[主i]).days // 7} 周）"
    row = dict(类=类, 日期=日(idx[i0]), 收盘=round(float(d.cr.iat[i0]), 2), 程序认的=排, 看着也像="、".join(旧) or "—", 破位前最后一个高点=(次 or "—"), _末=末, _点=点们, **关, 做区=f"{日(idx[a])} ~ {日(idx[b])}（{周数:.0f} 周）",
               **{("区里的高点" if 顶 else "区里的低点"): 列点(点, 主价, 顶, d), ("区里的低点" if 顶 else "区里的高点"): 列点(谷, None, not 顶, d)},
               颈线=(round(颈 * d.cr.iat[i0] / P, 2) if 颈 else "—"), 关键位=f"{K名} {K * k原:.2f}", 区里量比进区前=(f"{区量:.2f} 倍" if np.isfinite(区量) else "没量"), 极点那天量比前50天=(f"{极日量:.2f} 倍" if np.isfinite(极日量) else "没量"),
               正式出区=(日(idx[破]) if 破 is not None else "数据到头还没出区"), **第一)
    # 两个底：第二只脚
    if len(近2) >= 2:
        (i1, p1_), (i2, p2_) = 近2[-2], 近2[-1]                          # 最后两个（离跌下来 / 起来最近的）
        v1 = np.nanmean(vv[max(0, i1 - 2):i1 + 3]); v2 = np.nanmean(vv[max(0, i2 - 2):i2 + 3])
        rr = (d.hr if 顶 else d.lr).to_numpy(); row["第二只脚"] = ((f"{len(近2)} 个：" + "；".join(f"{日(idx[i])} {rr[i]:.2f}" for i, _ in 近2) + "。最后两个：") if len(近2) > 2 else "") + (f"前一个 {日(idx[i1])} {rr[i1]:.2f}，后一个 {日(idx[i2])} {rr[i2]:.2f}（{'高' if p2_ > p1_ else '低'} {abs(p2_ / p1_ - 1):.1%}），隔 {(idx[i2] - idx[i1]).days // 7} 周；"
                          + (f"后一次的量是前一次的 {v2 / v1:.2f} 倍" if np.isfinite(v1) and v1 > 0 and np.isfinite(v2) else "没量"))
    return row


def 跑(名, d, 门槛, 带, 前置说明="", 四列开=False, 要个股=False):
    w = 周(d); wc = w.c.to_numpy(); zz = 之字(wc, 门槛); c = d.c.to_numpy(); idx = d.index; n = len(c)
    # 周线转折 → 日线极点
    转 = []
    for k, (i, t) in enumerate(zz):
        lo_ = w.index[zz[k - 1][0]] if k > 0 else idx[0]; hi_ = w.index[zz[k + 1][0]] if k + 1 < len(zz) else idx[-1]
        m = (idx > lo_) & (idx <= hi_) if k > 0 else (idx <= hi_)
        j = np.where(m)[0]; jj = j[np.argmax(c[j])] if t == "H" else j[np.argmin(c[j])]; 转.append((jj, t))
    # 最后一个转折可能还没被确认，照之字形规则只留确认过的
    黄, 红 = 灯(d); L = 线(d); rows = []
    for k, (i, t) in enumerate(转):
        r = 认(d, i, "顶" if t == "H" else "底", 带, (转[k - 1][0] if k > 0 else 0, 转[k + 1][0] if k + 1 < len(转) else n - 1))
        if k == 0: r["程序认的"] = "（数据开头，不算）"
        r["标签"] = "大" + ("顶" if t == "H" else "底")
        if t == "H":
            前顶 = [x for x in 转[:k] if x[1] == "H"]
            if 前顶 and c[i] < c[前顶[-1][0]] and not any(c[前顶[-1][0]:i] > c[前顶[-1][0]] * 1.0001): r["标签"] = "熊市里的反弹顶（比上一个顶低，上一个顶还没收复）"
            if k + 1 < len(转):
                jb = 转[k + 1][0]; z = np.where(c[jb:] >= c[i])[0]
                if (idx[jb] - idx[i]).days / 7 <= 20 and len(z) and (idx[jb + z[0]] - idx[jb]).days / 7 <= 26: r["标签"] = "牛市里的深调（跌不到 20 周、半年内收复）"
        else:
            后底 = [x for x in 转[k + 1:] if x[1] == "L"]
            if 后底 and c[后底[0][0]] < c[i]: r["标签"] = "熊市里的反弹底（后面还有更低的底）"
            if k > 0:
                jt = 转[k - 1][0]; z = np.where(c[i:] >= c[jt])[0]
                if (idx[i] - idx[jt]).days / 7 <= 20 and len(z) and (idx[i + z[0]] - idx[i]).days / 7 <= 26 and "熊市" not in r["标签"]: r["标签"] = "牛市里的深调（跌不到 20 周、半年内收复）"
        if t == "H" and 四列开:
            import importlib.util as _u; _sp = _u.spec_from_file_location("四", os.path.join(HERE, "四列_881_1201.py")); _m = _u.module_from_spec(_sp); _sp.loader.exec_module(_m)
            r.update(_m.四列(d, i, 要个股))
        if r.get("_末") is not None and k + 1 < len(转) and r["_末"] != i:
            j = 转[k + 1][0]; r["破位前最后一个高点"] += f"；从这个点算{'跌' if t == 'H' else '涨'} {c[j] / c[r['_末']] - 1:+.0%}"
        if k + 1 < len(转):
            j = 转[k + 1][0]; r["之后"] = f"{'跌' if t == 'H' else '涨'} {c[j] / c[i] - 1:+.0%}、{(idx[j] - idx[i]).days // 7} 周到 {日(idx[j])}"
        else:
            r["之后"] = f"到数据最后一天（{日(idx[-1])}）{c[-1] / c[i] - 1:+.0%}，还没走完"
        if k > 0: r["之前"] = f"从 {日(idx[转[k - 1][0]])} 起 {c[i] / c[转[k - 1][0]] - 1:+.0%}、{(idx[i] - idx[转[k - 1][0]]).days // 7} 周"
        if t == "H":
            def 第一个(ds):
                z = [x for x in ds if idx[i] - pd.Timedelta(days=90) <= x <= (idx[转[k + 1][0]] if k + 1 < len(转) else idx[-1])]
                if not z: return "没亮"
                x = z[0]; jx = idx.searchsorted(x); jx = min(jx, n - 1); return f"{日(x)}（顶{'后' if x >= idx[i] else '前'} {abs((x - idx[i]).days)} 天，离顶 {c[jx] / c[i] - 1:+.0%}）"
            r["黄灯"] = 第一个(黄); r["红灯"] = 第一个(红)
        else:
            前顶 = [x for x in 转[:k] if x[1] == "H"]
            if 前顶:
                P0 = c[前顶[-1][0]]; z = np.where(c[i:] >= P0)[0]
                r["回到前高"] = f"{日(idx[i + z[0]])}，用了 {(idx[i + z[0]] - idx[i]).days // 7} 周" if len(z) else f"到 {日(idx[-1])} 还没回到"
        rows.append(r)
    # 段
    段们 = []
    for k in range(len(转) - 1):
        i, t = 转[k]; j = 转[k + 1][0]; 上 = t == "L"; seg = c[i:j + 1]
        zz5 = [(i + a, tt) for a, tt in 之字(seg, 0.05)]
        if 上:
            run = np.maximum.accumulate(seg); dd = (seg / run - 1).min()
            回 = [(a, c[a]) for a, tt in zz5 if tt == "L" and a > i]; 深 = []
            for a, p in 回:
                pk = c[i:a].max(); 深.append((a, p / pk - 1))
            大 = [x for x in 深 if x[1] <= -0.08]; 落点, 计 = 落点文字([踩到(c[a], a, L, 上=True) for a, _ in 深], True)
            段们.append(dict(段="上涨", 从=日(idx[i]), 到=日(idx[j]), 幅度=f"{c[j] / c[i] - 1:+.0%}", 周数=(idx[j] - idx[i]).days // 7, 最深回调=f"{dd:.0%}",
                            回调次数=f"≥5% 的 {len(深)} 次、≥8% 的 {len(大)} 次", 回调踩到=落点, _计=计,
                            走法=("一口气" if len(大) == 0 else ("中间" if len(大) == 1 else "台阶式"))))
        else:
            run = np.minimum.accumulate(seg); ru = (seg / run - 1).max()
            弹 = [(a, c[a]) for a, tt in zz5 if tt == "H" and a > i]; 高 = []
            for a, p in 弹:
                tr = c[i:a].min(); 高.append((a, p / tr - 1))
            落点, 计 = 落点文字([踩到(c[a], a, L, 上=False) for a, _ in 高], False); wk = (idx[j] - idx[i]).days / 7
            s4 = pd.Series(seg, index=idx[i:j + 1]); 最狠4周 = (s4 / s4.shift(20) - 1).min() if len(s4) > 20 else seg[-1] / seg[0] - 1
            急 = wk <= 13 or (np.isfinite(最狠4周) and np.log(1 + 最狠4周) / np.log(c[j] / c[i]) >= 0.6)
            段们.append(dict(段="下跌", 从=日(idx[i]), 到=日(idx[j]), 幅度=f"{c[j] / c[i] - 1:+.0%}", 周数=int(wk), 最大反弹=f"{ru:+.0%}",
                            反弹次数=f"≥5% 的 {len(高)} 次", 反弹到哪不行了=落点, _计=计, 走法=("急跌" if 急 else "阴跌")))
    return rows, 段们, (黄, 红)


def 横盘(d, W=8, N=40, 最宽=0.15):
    c, h, l = d.c.to_numpy(), d.h.to_numpy(), d.l.to_numpy(); idx = d.index; n = len(c)
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    out = []; i = 20
    while i < n - N:
        j = i; hi = lo = c[i]; a0 = np.nanmedian(A[max(0, i - 60):i + 1])
        while j + 1 < n:
            hi2, lo2 = max(hi, c[j + 1]), min(lo, c[j + 1])
            if hi2 - lo2 > W * a0 or hi2 / lo2 - 1 > 最宽: break
            hi, lo = hi2, lo2; j += 1
        if j - i + 1 >= N:
            k = j + 1; 向 = "数据到头"; 假 = "—"
            if k < n:
                向 = "往上破" if c[k] > hi else "往下破"; 窗 = range(max(i, k - 10), k)
                if 向 == "往上破": 假 = "有（" + 日(idx[min(窗, key=lambda q: l[q])]) + " 先往下碰了箱底）" if any(l[q] <= lo + 0.25 * a0 for q in 窗) else "没有"
                else: 假 = "有（" + 日(idx[max(窗, key=lambda q: h[q])]) + " 先往上碰了箱顶）" if any(h[q] >= hi - 0.25 * a0 for q in 窗) else "没有"
            kk = d.cr.iat[j] / c[j]; out.append(dict(从=日(idx[i]), 到=日(idx[j]), 周数=(idx[j] - idx[i]).days // 7, 箱子=f"{lo * kk:.2f} ~ {hi * kk:.2f}（宽 {hi / lo - 1:.1%}）", 之后=向, 破之前的假动作=假))
            i = j + 1
        else: i += 1
    return out


def md表(rows, cols):
    if not rows: return "（没有）\n"
    s = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows: s += "| " + " | ".join(str(r.get(c, "—")).replace("|", "/") for c in cols) + " |\n"
    return s


if __name__ == "__main__":
    tk = sys.argv[1]
    cfg = json.load(open(os.path.join(HERE, "配置.json"), encoding="utf-8"))[tk]
    for 片 in cfg["片"]:
        d = {"ETF": 读ETF, "ETF长": 读ETF长, "ETF拼": 读ETF拼, "指数": 读指数, "个股": 读个股, "币": 读币}[片["类"]](片["源"], 片.get("起"), 片.get("止", "2021-12-31"))
        rows, 段们, _ = 跑(tk, d, cfg["门槛"], cfg["带"], 四列开=cfg.get("四列", False), 要个股=cfg.get("领涨股", False)); 箱 = {f"{W}/{N}": 横盘(d, W, N) for W, N in ((8, 40), (6, 30), (10, 50))}
        敏 = {}
        for g in (cfg["门槛"] - 0.05, cfg["门槛"] + 0.05):
            r2, _, _ = 跑(tk, d, g, cfg["带"]); 敏[f"{g:.0%}"] = [(x["类"], x["日期"]) for x in r2]
        pd.to_pickle(dict(rows=rows, 段=段们, 箱=箱, 敏=敏, 起=日(d.index[0]), 止=日(d.index[-1])), os.path.join(OUT, f"{tk}_{片['名']}.pkl"))
        print(片["名"], len(rows), len(段们), {k: len(v) for k, v in 箱.items()}, flush=True)
