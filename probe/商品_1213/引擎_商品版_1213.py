"""《1261》预备-商品 · 回测程序（商品版，单独写，不动美股引擎）

两种数据：
  ETF   : market_ext_1105/商品_1213/ETF_Polygon/{T}.json.gz（拆股后的价格），不换月
  期货  : market_ext_1105/商品_1213/国内期货_新浪/{品种}/{合约}.csv，逐合约拼主力（见 build_main）

两种出场（进场完全一样，《1224》Gemini 第一件就是比这两样）：
  A 美股默认：到 1.5R 平一半、剩下挪到成本，最多 120 天
  B Gemini  ：不设目标；跌破前 20 日最低（空单：突破前 20 日最高）或从持仓最高点回撤 3 倍 ATR 就全走，最多 180 天

进场（照永续那份「默认做法币版」）：
  信号：日线收盘 > 前 20 天最高（做空镜像）。收盘才知道。
  挂单：箱顶 − 0.5×ATR14，挂 10 天；成交价 = min(开盘, 挂单价)。
  止损：成交那天最低 − k×ATR（k 默认 0.5，可调），第二天起生效；开盘越过止损按开盘价。
  同一天止损和目标都碰到，按先止损算。持仓或挂单中不接新信号（同一品种）。

下单那一刻知道什么：信号、挂单价都只用信号那天收盘以前的数；止损用成交当天收盘；
主力合约用前两天的持仓量定；行情标签用信号那天收盘。

成本：ETF 每边 0.05%；期货每边 2 跳滑点 + 万分之一手续费（滑点按下面 TICK 表，待核）。
行情标签（Lin 12-12 规矩）：信号那天，收盘在 150 日均线上方且均线比 5 天前高 = 涨；下方且更低 = 跌；其余 = 横盘。
随机对照：同一品种、同样笔数，信号日随机挑，其余规则一样，重复 N 次看真信号排第几。
"""
import glob, gzip, json, os, sys
import numpy as np, pandas as pd

ROOT = 'market_ext_1105/商品_1213/'
BOX, DEPTH, VALID, TP = 20, 0.5, 10, 1.5
FEE_ETF = 0.0005
# 国内：最小变动价位（元）、合约乘数。来自交易所现行规则，待核；历史上个别品种改过。
TICK = {'AU': (0.02, 1000), 'AG': (1, 15), 'CU': (10, 5), 'AL': (5, 5), 'ZN': (5, 5), 'RB': (1, 10),
        'HC': (1, 10), 'RU': (5, 10), 'FU': (1, 10), 'SC': (0.1, 1000), 'I': (0.5, 100), 'J': (0.5, 100),
        'JM': (0.5, 60), 'M': (1, 10), 'Y': (2, 10), 'P': (2, 10), 'C': (1, 10), 'A': (1, 10),
        'L': (1, 5), 'PP': (1, 5), 'SR': (1, 10), 'CF': (5, 5), 'TA': (2, 5), 'MA': (1, 10),
        'RM': (1, 10), 'OI': (1, 10)}
SECTOR = {'AU': '贵金属', 'AG': '贵金属', 'CU': '有色', 'AL': '有色', 'ZN': '有色',
          'RB': '黑色', 'HC': '黑色', 'I': '黑色', 'J': '黑色', 'JM': '黑色',
          'RU': '能化', 'FU': '能化', 'SC': '能化', 'L': '能化', 'PP': '能化', 'TA': '能化', 'MA': '能化',
          'M': '农产品', 'Y': '农产品', 'P': '农产品', 'C': '农产品', 'A': '农产品', 'SR': '农产品',
          'CF': '农产品', 'RM': '农产品', 'OI': '农产品'}


# ---------------- 数据 ----------------
def load_etf(t):
    j = json.load(gzip.open(f'{ROOT}ETF_Polygon/{t}.json.gz', 'rt', encoding='utf-8'))
    b = pd.DataFrame(j['bars_adjusted_true'])
    b['date'] = pd.to_datetime(b.t, unit='ms').dt.normalize()
    d = b.rename(columns={'o': 'open', 'h': 'high', 'l': 'low', 'c': 'close'})[['date', 'open', 'high', 'low', 'close']]
    d = d.set_index('date')
    d['px'] = d.close          # 算百分比用的真实价格（ETF 就是自己）
    d['contract'] = t
    return d


def load_cont(v):
    """新浪拼好的连续合约（对照用）。换月那天的跳空没扣掉，会混进盈亏，结论只能当参考。"""
    x = pd.read_csv(f'{ROOT}国内期货_新浪/{v}/{v}0_新浪连续.csv', parse_dates=['date']).set_index('date').sort_index()
    x = x[(x.close > 0) & (x.high >= x.low)]
    d = x[['open', 'high', 'low', 'close']].copy()
    d['px'] = d.close
    d['contract'] = f'{v}0'
    return d


def _code_month(v, code):
    s = code[len(v):]
    if len(s) == 4:
        return 2000 + int(s[:2]), int(s[2:])
    return None


def build_main(v, start='2005-01-01'):
    """逐合约拼主力：
    - 候选：交割月还远的合约（交割月前一个月起个人不能拿，提前换）。
    - 换月：后面某个合约持仓量连续 2 天超过当前主力，下一天开盘换；或当前合约离「交割月前一个月 1 号」不到 7 天，强制换到持仓最大的候选。
    - 只往后换，不换回。
    - 价差调整：换月那天，把以前的价格整体平移「新合约 − 旧合约」前一天收盘的差（只用于算信号和 R；百分比用真实合约价）。
    返回日线 DataFrame：open/high/low/close（调整后），px（当时真实合约收盘），contract，以及每次换月的记录。
    """
    fs = [f for f in glob.glob(f'{ROOT}国内期货_新浪/{v}/{v}*.csv') if '新浪连续' not in f]
    panel = {}
    for f in fs:
        code = os.path.basename(f)[:-4]
        ym = _code_month(v, code)
        if ym is None:
            continue
        x = pd.read_csv(f, parse_dates=['date']).set_index('date').sort_index()
        x = x[x.index >= start]
        if len(x) < 5:
            continue
        panel[code] = (ym, x)
    if not panel:
        return None, []
    codes = sorted(panel, key=lambda c: panel[c][0])
    days = sorted(set().union(*[panel[c][1].index for c in codes]))
    oi = pd.DataFrame({c: panel[c][1].open_interest for c in codes}).reindex(days)
    def deadline(c):
        y, m = panel[c][0]
        y2, m2 = (y, m - 1) if m > 1 else (y - 1, 12)
        return pd.Timestamp(y2, m2, 1) - pd.Timedelta(days=7)
    cur, rows, rolls = None, [], []
    for k, t in enumerate(days):
        cand = [c for c in codes if t < deadline(c) and t in panel[c][1].index]
        if cur is None:
            if k < 1 or not cand:
                continue
            prev = oi.iloc[k - 1][cand].dropna()
            if prev.empty:
                continue
            cur = prev.idxmax()
        else:
            nxt = None
            if t >= deadline(cur) or t not in panel[cur][1].index:
                prev = oi.iloc[k - 1][[c for c in cand if panel[c][0] > panel[cur][0]]].dropna() if k else pd.Series(dtype=float)
                nxt = prev.idxmax() if not prev.empty else None
            elif k >= 2:
                later = [c for c in cand if panel[c][0] > panel[cur][0]]
                if later:
                    a, b = oi.iloc[k - 2], oi.iloc[k - 1]
                    ok = [c for c in later if a.get(c, 0) > a.get(cur, 0) and b.get(c, 0) > b.get(cur, 0)]
                    if ok:
                        nxt = max(ok, key=lambda c: b.get(c, 0))
            if nxt and nxt != cur:
                # 前一天两边收盘的差
                pd_old = panel[cur][1].close.loc[:t].iloc[:-1] if t in panel[cur][1].index else panel[cur][1].close.loc[:t]
                pd_new = panel[nxt][1].close.loc[:t].iloc[:-1] if t in panel[nxt][1].index else panel[nxt][1].close.loc[:t]
                if len(pd_old) and len(pd_new):
                    rolls.append(dict(date=t, old=cur, new=nxt, gap=float(pd_new.iloc[-1] - pd_old.iloc[-1]),
                                      old_close=float(pd_old.iloc[-1])))
                cur = nxt
        if t not in panel[cur][1].index:
            continue
        r = panel[cur][1].loc[t]
        # 近远月：当天比主力晚到期、持仓最大的那个合约（算「近月贵还是远月贵」用，当天收盘知道）
        far = [c for c in codes if panel[c][0] > panel[cur][0] and t in panel[c][1].index]
        fc = max(far, key=lambda c: panel[c][1].open_interest.get(t, 0)) if far else None
        y0, m0 = panel[cur][0]
        rows.append(dict(date=t, open=r.open, high=r.high, low=r.low, close=r.close, px=r.close, contract=cur,
                         volume=r.volume, oi=r.open_interest,
                         far_close=panel[fc][1].close.get(t) if fc else np.nan,
                         far_months=((panel[fc][0][0] - y0) * 12 + panel[fc][0][1] - m0) if fc else np.nan))
    d = pd.DataFrame(rows).set_index('date')
    # 价差调整：从后往前累加
    adj = pd.Series(0.0, index=d.index)
    for rr in rolls:
        adj[adj.index < rr['date']] += rr['gap']
    for c in ['open', 'high', 'low', 'close']:
        d[c] = d[c] + adj
    return d, rolls


def prep(d):
    d = d.copy()
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d['atr'] = tr.rolling(14).mean()
    d['atr20'] = tr.rolling(20).mean()
    d['boxH'] = d.high.rolling(BOX).max().shift()
    d['boxL'] = d.low.rolling(BOX).min().shift()
    d['lo20'] = d.low.rolling(20).min()
    d['hi20'] = d.high.rolling(20).max()
    ma = d.close.rolling(150).mean()
    up, dn = (d.close > ma) & (ma > ma.shift(5)), (d.close < ma) & (ma < ma.shift(5))
    d['regime'] = np.where(up, '涨', np.where(dn, '跌', '横盘'))
    d.loc[ma.isna(), 'regime'] = None
    return d


# ---------------- 走单 ----------------
def trades(d, side, exit_mode='A', stopk=0.5, sig_days=None, cost=None, lock=False):
    """sig_days=None 用真信号；给一组日期就当随机对照的信号日。cost(i, px) 返回一边成本（占价格比例）。"""
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    A, BH, BL = d.atr.values, d.boxH.values, d.boxL.values
    LO20, HI20, PX = d.lo20.values, d.hi20.values, d.px.values
    n, out, i = len(d), [], 0
    # 一字板：全天一个价（高 = 低）且跟昨天收盘不一样 → 那天成交不了（lock=True 时生效，跑 5 起用）
    LK = np.zeros(n, bool)
    if lock:
        LK[1:] = (H[1:] == L[1:]) & (C[1:] != C[:-1])
    sigset = None if sig_days is None else set(sig_days)
    maxd = 120 if exit_mode == 'A' else 180
    while i < n - 1:
        if np.isnan(A[i]) or np.isnan(BH[i]) or d.regime.iat[i] is None:
            i += 1; continue
        if sigset is None:
            sig = C[i] > BH[i] if side == 1 else C[i] < BL[i]
        else:
            sig = i in sigset
        if not sig:
            i += 1; continue
        ref = (BH[i] if side == 1 else BL[i]) if sigset is None else C[i]
        lim = ref - side * DEPTH * A[i]
        j = next((j for j in range(i + 1, min(i + 1 + VALID, n))
                  if not LK[j] and ((side == 1 and L[j] <= lim) or (side == -1 and H[j] >= lim))), None)
        if j is None:
            i += VALID + 1; continue
        E = min(O[j], lim) if side == 1 else max(O[j], lim)
        S = L[j] - stopk * A[j] if side == 1 else H[j] + stopk * A[j]
        R = side * (E - S)
        if R <= 0 or np.isnan(R):
            i = j + 1; continue
        stop, half, parts, ext = S, False, [], E
        k = j + 1
        while k < n and k <= j + maxd:
            if LK[k]:                                # 封板那天走不了，止损顺延到下一个能成交的开盘
                k += 1; continue
            if side * (stop - O[k]) >= 0:           # 开盘就越过
                parts.append((1 if not half else 0.5, O[k], 'gap')); break
            if side * (stop - (L[k] if side == 1 else H[k])) >= 0:
                parts.append((1 if not half else 0.5, stop, 'stop' if not half else 'be')); break
            if exit_mode == 'A':
                tp = E + side * TP * R
                if not half and side * ((H[k] if side == 1 else L[k]) - tp) >= 0:
                    parts.append((0.5, tp, 'tp1')); half = True; stop = E
            else:
                ext = max(ext, H[k]) if side == 1 else min(ext, L[k])
                # 收盘后更新跟踪止损，第二天生效：前 20 日最低 / 最高点回撤 3 倍 ATR，取更紧的
                trail = max(LO20[k], ext - 3 * A[k]) if side == 1 else min(HI20[k], ext + 3 * A[k])
                stop = max(stop, trail) if side == 1 else min(stop, trail)
            k += 1
        else:
            k = min(k - 1, n - 1)
            parts.append((1 if not half else 0.5, C[k], 'time'))
        k = min(k, n - 1)
        gross = sum(f * side * (px - E) for f, px, _ in parts)      # 价格差（调整后序列上和真实合约一致）
        c1 = cost(E) if cost else FEE_ETF * E
        fees = 2 * c1
        out.append(dict(sig=d.index[i], fill=d.index[j], out=d.index[k], side=side, E=E, S=S, R=R,
                        R_mult=(gross - fees) / R, ret_pct=(gross - fees) / PX[j],   # 占当时真实价格
                        days=k - j, how=parts[-1][2], regime=d.regime.iat[i], contract=d.contract.iat[j]))
        i = k + 1
    return pd.DataFrame(out)


def summarize(t):
    if t is None or len(t) == 0:
        return dict(笔数=0)
    r = t.R_mult
    w, l = r[r > 0].sum(), -r[r <= 0].sum()
    return dict(笔数=len(r), 每笔R=round(r.mean(), 3), 胜率=round((r > 0).mean() * 100, 1),
                利润因子=round(w / l, 2) if l > 0 else None, 合计R=round(r.sum(), 1),
                最差一笔R=round(r.min(), 2), 拿几天中位=int(t.days.median()))


def random_rank(d, real, side, exit_mode, stopk, cost, nrand=200, seed=20261213):
    """真信号每笔 R 在随机里排第几（分位，越高越好）。"""
    if len(real) == 0:
        return None
    rng = np.random.default_rng(seed)
    ok = np.where(d.atr.notna() & d.boxH.notna() & d.regime.notna())[0]
    vals = []
    for _ in range(nrand):
        sd = rng.choice(ok, size=min(len(real) * 3, len(ok)), replace=False)   # 多给一些，挂单不一定成交
        t = trades(d, side, exit_mode, stopk, sig_days=sd, cost=cost)
        if len(t):
            vals.append(t.R_mult.iloc[:len(real)].mean())
    return round(float((np.array(vals) < real.R_mult.mean()).mean() * 100), 1)


def account(allt, risk=0.005, maxpos=6):
    """把所有品种的单子按进场时间排，同时最多 maxpos 笔，每笔亏 1R = 账户 0.5%（单利近似），报每年和最深回撤。"""
    if len(allt) == 0:
        return {}
    t = allt.sort_values('fill').reset_index(drop=True)
    open_until, kept = [], []
    for _, r in t.iterrows():
        open_until = [u for u in open_until if u > r.fill]
        if len(open_until) >= maxpos:
            continue
        open_until.append(r.out); kept.append(r)
    k = pd.DataFrame(kept)
    pnl = k.set_index('out').R_mult.sort_index() * risk
    eq = (1 + pnl).cumprod()
    yrs = max((k.out.max() - k.fill.min()).days / 365.25, 1e-9)
    by = pnl.groupby(pnl.index.year).sum()
    return dict(收下笔数=len(k), 每年=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1),
                最深回撤=round(((eq / eq.cummax()) - 1).min() * 100, 1),
                最差一年=f'{by.idxmin()} {by.min() * 100:.1f}%', 最好一年=f'{by.idxmax()} {by.max() * 100:.1f}%')
