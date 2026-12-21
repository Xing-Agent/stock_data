"""《1267》跑 6 = Gemini 次序表 P2（《1266》）：把「箱体挂回踩 + 1.5R 平一半」换成多周期均线差（EWMAC）连续信号。
信号（Carver 2015，Gemini 给的默认值）：
  价格 P = 按每天真实涨跌连起来的指数（换月跳空不算）；波动 σ = P × 日收益的 36 天指数加权标准差
  每组 (快, 慢)：(EMA快 − EMA慢) / σ，再除以它自己过去一年的平均绝对值（只用当时以前的数），截在 ±2；几组等权平均 = S
  开仓：S > 阈值做多（允许做空时 S < −阈值做空）；平仓：多单 S 掉到「阈值 − 缓冲」以下，空单反之。每天收盘算、第二天生效。
  三档：快 (8,32)(16,64)(32,128) 阈值 0.4 缓冲 0.15；默认 (16,64)(32,128)(64,256) 0.5 / 0.2；慢 (32,128)(64,256)(128,512) 0.6 / 0.25
仓位：持仓的每个品种等风险（目标波动 / 自己的波动），组合用过去 60 天波动缩到一年 10%（只为好比，影响量级不影响好坏）。
成本：每次换手按每边 2 跳 + 万一。数据：国内逐合约（2019–2021 / 2022–2026-11），新浪连续对照（2006–2014 / 2015–2024）。
另报：同期「品种池等权一直拿多单」当对照（看是不是只是吃了商品整体上涨）。
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E
from importlib import import_module
P4 = import_module('跑4_时间序列动量组合_1221')

OUT = 'probe/商品_1213/out/'
TIERS = {'快档': ([(8, 32), (16, 64), (32, 128)], 0.40, 0.15),
         '默认档': ([(16, 64), (32, 128), (64, 256)], 0.50, 0.20),
         '慢档': ([(32, 128), (64, 256), (128, 512)], 0.60, 0.25)}


def ewmac_S(R, pairs):
    r = R.fillna(0)
    P = np.exp(np.log1p(r).cumsum())
    sig = P * r.ewm(span=36, min_periods=30).std()
    out = 0
    for f, s in pairs:
        raw = (P.ewm(span=f, min_periods=f).mean() - P.ewm(span=s, min_periods=s).mean()) / sig
        scale = raw.abs().rolling(252, min_periods=120).mean().shift(1)
        out = out + (raw / scale).clip(-2, 2)
    return out / len(pairs)


def positions(S, thr, buf, allow_short):
    pos = np.zeros(S.shape)
    Sv = S.values
    for j in range(S.shape[1]):
        p = 0
        for i in range(S.shape[0]):
            x = Sv[i, j]
            if np.isnan(x):
                p = 0
            elif p == 0:
                p = 1 if x > thr else (-1 if allow_short and x < -thr else 0)
            elif p == 1 and x < thr - buf:
                p = -1 if allow_short and x < -thr else 0
            elif p == -1 and x > -(thr - buf):
                p = 1 if x > thr else 0
            pos[i, j] = p
    return pd.DataFrame(pos, index=S.index, columns=S.columns)


def run(R, PX, tick, pairs, thr, buf, allow_short, port_vol=0.10):
    S = ewmac_S(R, pairs)
    pos = positions(S, thr, buf, allow_short)
    vol = R.rolling(60, min_periods=40).std() * np.sqrt(252)
    w = (pos * 0.40 / vol).replace([np.inf, -np.inf], np.nan).fillna(0)
    n = R.notna().sum(axis=1).replace(0, np.nan)
    w = w.div(n, axis=0).fillna(0).shift(1).fillna(0)              # 前一天收盘定、当天生效
    raw = (w * R.fillna(0)).sum(axis=1)
    pv = raw.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252)
    lev = (port_vol / pv).clip(upper=5).fillna(0)
    W = w.mul(lev, axis=0)
    cost = (W.diff().abs() * (2 * tick / PX + 1e-4)).sum(axis=1).fillna(0)
    pr = (W * R.fillna(0)).sum(axis=1) - cost
    # 交易笔数和胜率（按一段持仓算一笔，粗算）
    chg = (pos != pos.shift()).sum().sum()
    return pr, int(chg)


if __name__ == '__main__':
    rows = []
    for kind in ['逐合约', '连续']:
        R0, PX0, tick0, sec0 = P4.returns_futures(kind)
        for pool, drop in [('全部', []), ('删贵金属', ['AU', 'AG'])]:
            cols = [c for c in R0.columns if c not in drop]
            R, PX, tick = R0[cols], PX0[cols], tick0[cols]
            # 对照：池子等权一直拿多（同样按波动缩到 10%）
            bh = R.fillna(0).mean(axis=1)
            bh = bh * (0.10 / (bh.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
            rows += [dict(数据=kind, 品种池=pool, **r) for r in P4.report(bh, P4.SEG[kind], '对照：等权一直拿多')]
            for tier, (pairs, thr, buf) in TIERS.items():
                for short in (False, True):
                    pr, n = run(R, PX, tick, pairs, thr, buf, short)
                    name = f'EWMAC {tier}' + ('（多空）' if short else '（只做多）')
                    rows += [dict(数据=kind, 品种池=pool, 进出次数=n, **r) for r in P4.report(pr, P4.SEG[kind], name)]
                    print(kind, pool, name, 'done', flush=True)
    T = pd.DataFrame(rows)
    T.to_csv(f'{OUT}跑6_P2_EWMAC.csv', index=False, encoding='utf-8-sig')
    pd.set_option('display.width', 250)
    print(T.drop(columns=['逐年']).to_string())
