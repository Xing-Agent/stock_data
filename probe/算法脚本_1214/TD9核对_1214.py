# -*- coding: utf-8 -*-
"""任务板 12-14 21:30 派给跑批-5：查策略库技-13 TD 9 胜率 0% 那条。独立逐笔重放，不进账户排队。
进场照 engine/configs/技-13.yaml：连着 9 天收盘低于 4 天前的收盘（backtest_rules.td_setup9 同一个写法），第 9 天收盘确认、第二天开盘买；
止损 = 这 9 天的最低价（缓冲 0）；唯一的卖法是收盘跌破止损、第二天开盘卖；不止盈、不限天数、不移止损。
股票池用丁的面板（probe/大盘强弱换尺子_1201/数_{一,二}.npz，研发池掩码 M，当天在池才进）。两段：2005–2014、2015–2021。
段末还没平的单子单独数，并按段末最后一天收盘估一个「要是那天结算」的赚亏（这正是库里两段对不上的地方）。
只读到 2021-12-31。用法：python3 TD9核对_1214.py → out/TD9核对.csv"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); import backtest_rules as R
rows = []; 明细 = []
for 写法 in ("引擎那样：盘中碰止损就按止损价卖（开盘就在止损下面按开盘价）；开盘已在止损下面的不进", "任务单字面：收盘跌破止损、第二天开盘卖"):
 for 段, 文件, d0s, d1s in (("2005-2014", "一", "2005-01-01", "2014-12-31"), ("2015-2021", "二", "2015-01-01", "2021-12-31")):
     z = np.load(os.path.join(ROOT, "probe/大盘强弱换尺子_1201", f"数_{文件}.npz"), allow_pickle=True)
     O, H, L, C, M = z["O"], z["H"], z["L"], z["C"], z["M"]; idx = pd.DatetimeIndex(z["idx"]); syms = z["syms"]
     d0 = int(idx.searchsorted(pd.Timestamp(d0s))); d1 = int(idx.searchsorted(pd.Timestamp(d1s), side="right")) - 1
     for j in range(C.shape[1]):
         c = C[:, j]
         if np.isfinite(c[d0:d1 + 1]).sum() < 30: continue
         bars = [dict(date=str(idx[t].date()), open=O[t, j], high=H[t, j], low=L[t, j], close=c[t], volume=1.0) if np.isfinite(c[t]) else dict(date=str(idx[t].date()), open=None, high=None, low=None, close=None, volume=None) for t in range(len(idx))]
         sig = R.td_setup9(bars)
         t = d0
         while t < d1:
             if not (sig[t] and M[t, j]) or t + 1 > d1 or not np.isfinite(O[t + 1, j]):
                 t += 1; continue
             stop = np.nanmin(L[t - 8:t + 1, j]); ein = O[t + 1, j]; ex = None
             引擎 = 写法.startswith("引擎")
             if 引擎 and ein <= stop:
                 t += 1; continue
             for k in range(t + 1, d1 + 1):
                 if 引擎 and np.isfinite(L[k, j]) and L[k, j] <= stop:
                     ex = (k, min(O[k, j], stop) if k > t + 1 else stop, "止损"); break
                 if (not 引擎) and np.isfinite(c[k]) and c[k] < stop:
                     nx = next((q for q in range(k + 1, d1 + 1) if np.isfinite(O[q, j])), None)
                     ex = (nx, O[nx, j], "止损") if nx is not None else (k, c[k], "止损·段末没有下一天开盘，按收盘")
                     break
             if ex is None:
                 last = max(q for q in range(t + 1, d1 + 1) if np.isfinite(c[q])) if np.isfinite(c[t + 1:d1 + 1]).any() else t + 1
                 ex = (last, c[last], "段末还拿着")
             明细.append(dict(写法=写法, 段=段, 票=syms[j], 信号日=str(idx[t].date()), 进场日=str(idx[t + 1].date()), 进场价=round(float(ein), 4), 止损=round(float(stop), 4),
                            进场就在止损下面=bool(ein <= stop), 出场日=str(idx[ex[0]].date()), 出场价=round(float(ex[1]), 4), 怎么出的=ex[2], 赚pct=round(float(ex[1] / ein - 1) * 100, 2)))
             t = ex[0] + 1 if ex[2] != "段末还拿着" else d1 + 1
D = pd.DataFrame(明细)
for (写法, 段), g in D.groupby(["写法", "段"], sort=False):
    for nm, x in (("平掉的（止损出的）", g[g.怎么出的.str.startswith("止损")]), ("段末还拿着的（按段末收盘估）", g[g.怎么出的 == "段末还拿着"]), ("两样合在一起", g)):
        r = x.赚pct; gp = r[r > 0].sum(); gl = -r[r < 0].sum()
        rows.append(dict(写法=写法, 段=段, 哪批=nm, 笔数=len(x), 赚钱的笔数=int((r > 0).sum()), 赚钱占比pct=round(float((r > 0).mean() * 100), 1) if len(x) else np.nan,
                         利润因子_按每笔涨跌=round(gp / gl, 2) if gl > 0 else np.nan, 每笔平均pct=round(float(r.mean()), 2) if len(x) else np.nan,
                         进场就在止损下面的笔数=int(x.进场就在止损下面.sum())))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "out", "TD9核对.csv"), index=False, encoding="utf-8-sig")
D.to_csv(os.path.join(HERE, "out", "TD9核对_逐笔.csv"), index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).to_string()); w = D[D.写法.str.startswith("引擎") & D.怎么出的.str.startswith("止损") & (D.赚pct > 0)]; print("止损出场却赚钱的：", len(w)); print(w.head(10).to_string())
