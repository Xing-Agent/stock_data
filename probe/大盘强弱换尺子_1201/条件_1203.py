# -*- coding: utf-8 -*-
"""Lin 12-03 总规矩的三样条件 + 958 要的几样，按突破事件一次算好（丁 · 2026-12-03）

每个突破事件（突破_{段}.parquet 的每一行）加这些列，全部只用突破那天收盘以前（含当天）的数：
  标普200   ：SPY 复权收盘在它 200 日均线上（True）/ 下
  带        ：「小票带」= IWM÷SPY 的 63 天涨幅 > QQQ÷RSP 的 63 天涨幅；否则「大科技带」（照《816》，两样比谁大，二选一）
  类别      ：这只票过去 252 天「20 日 ATR ÷ 收盘」的中位数：<2.8% 稳的，>5% 妖的，中间标准的
  大小      ：当天全部有数的票里按 60 日日均成交额排名，前 500 名算「大票」（标普 500 那个量级），其余「小票」（没有干净的历史市值，用成交额排名代替；我们的面板每天只有 1,300~2,200 只有数）
  对路      ：(小票带 且 小票) 或 (大科技带 且 大票)
  收窄      ：突破前一天的 14 日 ATR ÷ 之前 100 天 14 日 ATR 的平均 ≤0.8（「突破前波动收窄」）
  放量倍数  ：突破当天量 ÷ 前 50 天平均量
用法：python3 条件_1203.py   → 写 条件_{段}.parquet
"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
ETF = os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120")
def 价(t, idx): return pd.read_csv(os.path.join(ETF, f"{t}_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"].reindex(idx).ffill().to_numpy()

for 段 in ("一", "二"):
    z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); C = z["C"]; H = z["H"]; L = z["L"]; ATR = z["ATR"]; M = z["M"]
    idx = pd.to_datetime(z["idx"]); V = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float)
    spy, qqq, rsp, iwm = (价(t, idx) for t in ("SPY", "QQQ", "RSP", "IWM"))
    spy200 = pd.Series(spy).rolling(200, min_periods=200).mean().to_numpy(); 标普200 = spy > spy200
    r1 = pd.Series(qqq / rsp).pct_change(63).to_numpy(); r2 = pd.Series(iwm / spy).pct_change(63).to_numpy(); 小带 = r2 > r1
    pc = np.vstack([np.full((1, C.shape[1]), np.nan), C[:-1]]); TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
    a20c = pd.DataFrame(TR).rolling(20, min_periods=20).mean().to_numpy() / C
    adv60 = pd.DataFrame(C * V).rolling(60, min_periods=40).mean().to_numpy()
    名次 = pd.DataFrame(adv60).rank(axis=1, ascending=False).to_numpy()
    vm50 = pd.DataFrame(V).shift(1).rolling(50, min_periods=40).mean().to_numpy()
    atrm100 = pd.DataFrame(ATR).shift(1).rolling(100, min_periods=80).mean().to_numpy()
    ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); t = ev.t.to_numpy(); j = ev.j.to_numpy()
    out = pd.DataFrame(index=ev.index)
    out["标普200"] = np.where(np.isfinite(spy200[t]), np.where(标普200[t], "标普在200日线上", "标普在200日线下"), "不知道")
    out["带"] = np.where(np.isfinite(r1[t]) & np.isfinite(r2[t]), np.where(小带[t], "小票带", "大科技带"), "不知道")
    med = np.array([np.nanmedian(a20c[max(0, tt - 251):tt + 1, jj]) for tt, jj in zip(t, j)])
    out["波动中位"] = med; out["类别"] = np.where(~np.isfinite(med), "不知道", np.where(med < 0.028, "稳的", np.where(med > 0.05, "妖的", "标准的")))
    rk = 名次[t, j]; out["成交额名次"] = rk; out["大小"] = np.where(np.isfinite(rk) & (rk <= 500), "大票", "小票")
    out["对路"] = ((out.带 == "小票带") & (out.大小 == "小票")) | ((out.带 == "大科技带") & (out.大小 == "大票"))
    prev = np.maximum(t - 1, 0); out["收窄比"] = ATR[prev, j] / atrm100[prev, j]; out["放量倍数"] = V[t, j] / vm50[t, j]
    out["池子当天几只"] = M[t].sum(axis=1)
    out.to_parquet(os.path.join(HERE, f"条件_{段}.parquet"))
    print(段, len(out), out.标普200.value_counts().to_dict(), out.带.value_counts().to_dict(), out.类别.value_counts().to_dict(), out.大小.value_counts().to_dict(),
          "池子中位", int(np.median(out.池子当天几只)))
