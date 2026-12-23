"""期权回测架子 · 公用：数据格式、读数、Black-Scholes、反推 IV/Delta、标的日线、财报日、除息日。
大白话：这一份只管「把数读进来、把价格和 Delta 算对」，不管策略。"""
import os, gzip, json, glob, math
import numpy as np, pandas as pd

ROOT = "/home/claude/stock_data"; 封 = pd.Timestamp("2021-12-31")

# ---------- 一、数据格式（《1038》第 2 步：一行 = 一张合约一天） ----------
# 我们内部统一用这些列名；数据组交来的列名不一样，就在 列名对照 里加一行，别改下游代码。
列 = ["日期", "标的", "到期日", "行权价", "类型", "开", "高", "低", "收", "成交量", "买一价", "卖一价", "未平仓量", "隐含波动率", "Delta"]
必有 = ["日期", "标的", "到期日", "行权价", "类型", "收"]
列名对照 = {  # 左边是可能收到的名字，右边是我们的名字
    "date": "日期", "underlying": "标的", "underlying_ticker": "标的", "ticker_underlying": "标的", "expiration_date": "到期日", "expiration": "到期日",
    "strike_price": "行权价", "strike": "行权价", "contract_type": "类型", "type": "类型", "cp": "类型", "open": "开", "high": "高", "low": "低",
    "close": "收", "volume": "成交量", "bid": "买一价", "ask": "卖一价", "open_interest": "未平仓量", "oi": "未平仓量",
    "implied_volatility": "隐含波动率", "iv": "隐含波动率", "delta": "Delta"}


def 规整(df):
    df = df.rename(columns={c: 列名对照.get(str(c).lower(), c) for c in df.columns})
    缺 = [c for c in 必有 if c not in df.columns]
    if 缺: raise ValueError(f"期权数据缺必有列 {缺}；收到的列：{list(df.columns)}")
    for c in 列:
        if c not in df.columns: df[c] = np.nan
    df["日期"] = pd.to_datetime(df["日期"]); df["到期日"] = pd.to_datetime(df["到期日"])
    t = df["类型"].astype(str).str.upper().str[0]; df["类型"] = t.map({"C": "C", "P": "P"})
    for c in ["行权价", "开", "高", "低", "收", "成交量", "买一价", "卖一价", "未平仓量", "隐含波动率", "Delta"]: df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["日期"] <= 封]                                              # 美股只读到 2021-12-31
    return df[列].sort_values(["日期", "到期日", "类型", "行权价"]).reset_index(drop=True)


def 读链(目录, 标的, 起=None, 止=None):
    """读 <目录>/<标的>/<年>.parquet 或 .csv.gz（《1038》约定的放法）。"""
    fs = sorted(glob.glob(os.path.join(目录, 标的, "*.parquet")) + glob.glob(os.path.join(目录, 标的, "*.csv.gz")) + glob.glob(os.path.join(目录, 标的, "*.csv")))
    if not fs: raise FileNotFoundError(f"{目录}/{标的}/ 下没有期权文件")
    ps = []
    for f in fs:
        y = os.path.basename(f).split(".")[0]
        if y.isdigit() and ((起 and int(y) < pd.Timestamp(起).year) or (止 and int(y) > pd.Timestamp(止).year)): continue
        ps.append(pd.read_parquet(f) if f.endswith(".parquet") else pd.read_csv(f))
    df = 规整(pd.concat(ps, ignore_index=True))
    for c in ("行权价", "开", "高", "低", "收", "买一价", "卖一价", "未平仓量", "隐含波动率", "Delta"): df[c] = df[c].astype("float32")   # 省一半内存
    df["类型"] = df["类型"].astype("category"); df["标的"] = df["标的"].astype("category")
    if "标的" in df and df["标的"].isna().all(): df["标的"] = 标的
    if 起: df = df[df["日期"] >= pd.Timestamp(起)]
    if 止: df = df[df["日期"] <= pd.Timestamp(止)]
    return df


def 体检(df):
    """数据到了先跑这个：每年多少行、哪些字段空、买卖价倒挂几行。"""
    g = df.groupby(df["日期"].dt.year)
    out = pd.DataFrame({"行数": g.size(), "天数": g["日期"].nunique()})
    for c in ["买一价", "卖一价", "未平仓量", "隐含波动率", "Delta", "成交量"]: out[c + "_空%"] = g[c].apply(lambda s: round(s.isna().mean() * 100, 1))
    out["卖<买_行"] = g.apply(lambda x: int((x["卖一价"] < x["买一价"]).sum()))
    return out


# ---------- 二、Black-Scholes（欧式公式，美式期权近似用；Delta 只拿来挑合约，不拿来算钱） ----------
_SQ2 = math.sqrt(2.0)
def N(x):
    x = np.asarray(x, float); from scipy.special import ndtr; return ndtr(x)


def bs(S, K, T, sig, r, q, 类型):
    S, K, T, sig = (np.asarray(a, float) for a in (S, K, T, sig)); T = np.maximum(T, 1e-6); sig = np.maximum(sig, 1e-4)
    d1 = (np.log(S / K) + (r - q + 0.5 * sig ** 2) * T) / (sig * np.sqrt(T)); d2 = d1 - sig * np.sqrt(T)
    c = S * np.exp(-q * T) * N(d1) - K * np.exp(-r * T) * N(d2); p = c - S * np.exp(-q * T) + K * np.exp(-r * T)
    isc = np.asarray(类型) == "C"
    return np.where(isc, c, p), np.where(isc, np.exp(-q * T) * N(d1), np.exp(-q * T) * (N(d1) - 1))


def 反推IV(价, S, K, T, r, q, 类型, lo=0.01, hi=5.0, 步=60):
    """二分法，向量化。价格低于内在价值或高于上限的给 NaN。"""
    价 = np.asarray(价, float); a = np.full_like(价, lo); b = np.full_like(价, hi)
    pa, _ = bs(S, K, T, a, r, q, 类型); pb, _ = bs(S, K, T, b, r, q, 类型)
    ok = np.isfinite(价) & (价 > pa) & (价 < pb)
    for _ in range(步):
        m = 0.5 * (a + b); pm, _ = bs(S, K, T, m, r, q, 类型); up = pm < 价; a = np.where(up, m, a); b = np.where(up, b, m)
    return np.where(ok, 0.5 * (a + b), np.nan)


def 补Delta(链, 标的日线, 方法="历史波动率", r=None):
    """没有 Delta 时补上。方法：'历史波动率'（《1042》默认：收盘价 + 20 日历史波动率反推）或 '隐含波动率'（用买卖中间价反推 IV 再算）。
    只用当天收盘及以前的数。原来有 Delta 的行不动。"""
    df = 链.copy(); need = df["Delta"].isna()
    if not need.any(): return df
    S = 标的日线["收"].reindex(df["日期"]).to_numpy(); T = (df["到期日"] - df["日期"]).dt.days.to_numpy() / 365.0
    rr = (r if r is not None else 无风险().reindex(df["日期"]).ffill().fillna(0.0).to_numpy())
    if 方法 == "隐含波动率":
        mid = np.where(df["买一价"].notna() & df["卖一价"].notna(), (df["买一价"] + df["卖一价"]) / 2, df["收"])
        sig = 反推IV(mid, S, df["行权价"].to_numpy(), T, rr, 0.0, df["类型"].to_numpy())
        hv = 标的日线["HV20"].reindex(df["日期"]).to_numpy(); sig = np.where(np.isfinite(sig), sig, hv)
    else:
        sig = 标的日线["HV20"].reindex(df["日期"]).to_numpy()
    _, d = bs(S, df["行权价"].to_numpy(), T, sig, rr, 0.0, df["类型"].to_numpy())
    df.loc[need, "Delta"] = d[need.to_numpy()].astype(df["Delta"].dtype)
    return df


# ---------- 三、标的日线（未复权价：期权的行权价对的是当天实际价格）、无风险利率、财报日、除息日 ----------
def 无风险():
    z1 = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_一.npz", allow_pickle=True); z2 = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_二.npz", allow_pickle=True)
    s = pd.concat([pd.Series(z1["tb3"], pd.to_datetime(z1["idx"])), pd.Series(z2["tb3"], pd.to_datetime(z2["idx"]))])
    return s[~s.index.duplicated(keep="last")].sort_index()


def 标的日线(标的):
    """返回 未复权 开高低收量 + 拆股系数 + 当天分红 + HV20；另给一套「拆股复权」价，专门给信号用（箱体不能被拆股劈断）。"""
    f = f"{ROOT}/market_ext_1105/指数ETF长历史_1120/{标的}_日线.csv"
    if os.path.exists(f):
        d = pd.read_csv(f, parse_dates=["date"]).set_index("date")
        D = pd.DataFrame({"开": d.open, "高": d.high, "低": d.low, "收": d.close, "量": d.volume, "分红": d.dividend_amount, "拆股": d.split_coefficient})
    else:
        rows = []
        for f2, op in ((f"{ROOT}/exam_pre2016_1107/{标的}/daily.json.gz", gzip.open), (f"{ROOT}/exam_1042/{标的}/daily.json", open), (f"{ROOT}/market_ext_1105/{标的}/daily.json.gz", gzip.open)):
            if os.path.exists(f2): rows += json.load(op(f2))["data"]
        if not rows: raise FileNotFoundError(f"没有 {标的} 的日线")
        d = pd.DataFrame(rows); d["date"] = pd.to_datetime(d["date"]); d = d.drop_duplicates("date").set_index("date").sort_index()
        D = pd.DataFrame({"开": d.open, "高": d.high, "低": d.low, "收": d.close, "量": d.volume, "分红": d.dividend_amount.fillna(0), "拆股": d.split_coefficient.fillna(1)})
    D = D.loc[:封].astype(float)
    # 拆股复权（往前除）：拆股当天以前的价都除以之后累计的拆股系数
    k = D["拆股"].replace(0, 1.0); f_ = k[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    for a, b in (("开", "复开"), ("高", "复高"), ("低", "复低"), ("收", "复收")): D[b] = D[a] / f_
    D["复量"] = D["量"] * f_; D["复权因子"] = f_
    lr = np.log(D["复收"]).diff(); D["HV20"] = lr.rolling(20).std() * np.sqrt(252)
    return D


def 财报日(标的):
    """8-K 2.02 公告：返回「公告后第一个能交易的日子」（盘后公布 → 第二天）。ETF 没有财报，返回空。"""
    e = pd.read_csv(f"{ROOT}/probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz", usecols=["folder", "effective_trade_date", "is_main_release"])
    e = e[(e.folder == 标的) & (e.is_main_release == True)].dropna(subset=["effective_trade_date"])
    return pd.DatetimeIndex(sorted(pd.to_datetime(e.effective_trade_date).unique()))


def 除息日(D): return pd.DatetimeIndex(D.index[D["分红"] > 0])
