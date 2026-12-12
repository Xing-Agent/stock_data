"""把我们现货那边的计划变成期权要用的信号表。四个口子，每个都返回同一种表：
   日期（收盘定信号那天）、标的、类型（期-1..期-4）、现货进场价、现货止损、第一目标、等待区价、有效天数
价位一律换成当天未复权价（期权行权价对的是实际价格）。信号在复权价上算（箱体不能被拆股劈断），再乘回复权因子。

  期-1 买认沽代替做空：要「空单信号」。★ 现在接的是替身：默认做多那套箱体突破的镜像（收盘跌破 20 日箱底 0.3ATR、放量、箱宽 2~6ATR），
        止损 = 跌破日最高 + 0.5ATR，第一目标 = 进场 − 1.5R。真空单信号（做空五样、箱底跌破空）定下来以后换这一个函数就行。
  期-2 卖认沽等接货：默认做多（对照 B）的「等回踩」：挂单价 = 线 − 合深度×ATR（合占比 ≥ 1/3 时；否则不出等待区，这一笔不做）。
        等待区价 = 挂单价，现货止损 = 挂单价 − 0.5ATR（成交日最低价下单时还不知道，先这么估；成交后真止损 ≤ 这个数）。
  期-3 持股卖认购收租：默认做多真正成交以后（挂单 20 天内成交），拿着股票，到第一目标（1.5R）附近卖认购。
  期-4 持股买认沽当保险：《1101》Gemini 三级预警的「黄灯」（SPY、QQQ 才有，宽度数据只有标普）。"""
import os, sys, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 工具 as U
ROOT = U.ROOT


def _atr(h, l, c):
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()


要放量 = True   # 跑.py --不要放量 会把它改成 False（补充版，和《1103》同一个意思）


def _箱突破(o, h, l, c, v, WIN=20):
    """照抄 习惯甲_突破后回踩_1129.找突破 的进场部分（默认要放量）。"""
    n = len(c); atr = _atr(h, l, c)
    top = pd.Series(h).shift(1).rolling(WIN, min_periods=WIN).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy()
    va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy(); a1 = np.r_[np.nan, atr[:-1]]
    ev = []; last = -99
    vok = (v > 1.4 * va) if 要放量 else np.ones(n, bool)
    for i in np.where((c > top + 0.3 * a1) & vok & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]:
        if i - last < WIN or i + 1 >= n: continue
        if (h[i - WIN:i] >= top[i] - 0.25 * a1[i]).sum() < 2 or (l[i - WIN:i] <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; ev.append((int(i), float(top[i]), float(atr[i])))
    return ev, atr


_池 = None
def _合(dt):
    global _池
    if _池 is None:
        p = pd.concat([pd.read_parquet(f"{ROOT}/probe/大盘强弱换尺子_1201/突破_{s}.parquet")[["日", "合占比", "合深度"]] for s in ("一", "二")])
        p["日"] = pd.to_datetime(p["日"]); _池 = p.sort_values("日").drop_duplicates("日", keep="last").set_index("日")
    return _池["合占比"].asof(dt), _池["合深度"].asof(dt)


def 做多(标的, D):
    o, h, l, c, v = (D[k].to_numpy(float) for k in ("复开", "复高", "复低", "复收", "复量")); f = D["复权因子"].to_numpy(); idx = D.index
    ev, A = _箱突破(o, h, l, c, v); 期2 = []; 期3 = []
    for t, 线, At in ev:
        p, q = _合(idx[t])
        if not (np.isfinite(p) and p >= 1 / 3 and np.isfinite(q)): continue          # 不出等待区（追买那种不接期-2）
        lim = 线 - q * At; st0 = lim - 0.5 * A[t]           # 下单那一刻：挂单还没成交，真止损（成交日最低 − 0.5ATR）不知道，先按「挂单价 − 0.5ATR」估
        期2.append(dict(日期=idx[t], 标的=标的, 类型="期-2", 现货进场价=lim * f[t], 现货止损=st0 * f[t], 第一目标=(lim + 1.5 * (lim - st0)) * f[t], 等待区价=lim * f[t], 有效天数=20))
        for k in range(t + 1, min(len(c), t + 21)):                                    # 挂单 20 天内成交 → 有了股票 → 期-3
            if l[k] <= lim:
                E = min(o[k], lim); S = l[k] - 0.5 * A[k]
                if E > S: 期3.append(dict(日期=idx[k], 标的=标的, 类型="期-3", 现货进场价=E * f[k], 现货止损=S * f[k], 第一目标=(E + 1.5 * (E - S)) * f[k], 等待区价=np.nan, 有效天数=120))
                break
    return 期2 + 期3


def 做空替身(标的, D):
    o, h, l, c, v = (D[k].to_numpy(float) for k in ("复开", "复高", "复低", "复收", "复量")); f = D["复权因子"].to_numpy(); idx = D.index
    ev, A = _箱突破(-o, -l, -h, -c, v)                     # 价格取负 = 镜像：向上突破变成向下跌破
    out = []
    for t, _, At in ev:
        E = c[t]; S = h[t] + 0.5 * A[t]
        out.append(dict(日期=idx[t], 标的=标的, 类型="期-1", 现货进场价=E * f[t], 现货止损=S * f[t], 第一目标=(E - 1.5 * (S - E)) * f[t], 等待区价=np.nan, 有效天数=1))
    return out


def 黄灯(标的):
    if 标的 not in ("SPY", "QQQ"): return []
    sys.path.insert(0, f"{ROOT}/probe/大跌前空仓_1206/三级预警_1209"); Y = importlib.import_module("三级预警_1209")
    S = Y.准备(标的); out = []; last = -999
    for d in range(262, S["n"]):
        if S["idx"][d] > U.封: break
        if Y.黄条件(S, d):
            if d - last > 20: out.append(dict(日期=S["idx"][d], 标的=标的, 类型="期-4", 现货进场价=S["C"][d], 现货止损=np.nan, 第一目标=np.nan, 等待区价=np.nan, 有效天数=1))
            last = d                                       # 连着亮的算一次；灭了 20 天以上再亮算新的一次
    return out


def 全部(标的, D=None):
    D = U.标的日线(标的) if D is None else D
    rows = 做空替身(标的, D) + 做多(标的, D) + 黄灯(标的)
    cols = ["日期", "标的", "类型", "现货进场价", "现货止损", "第一目标", "等待区价", "有效天数"]
    return pd.DataFrame(rows, columns=cols).sort_values("日期").reset_index(drop=True)


if __name__ == "__main__":
    for t in ("SPY", "QQQ", "AAPL"):
        s = 全部(t); s = s[(s.日期 >= "2014-01-01") & (s.日期 <= "2021-12-31")]; print(t, s.groupby("类型").size().to_dict())
