# -*- coding: utf-8 -*-
"""《961》：用过 950 套（偷看下单）的要紧结论，用不偷看的写法重出一张总表（丁 · 2026-12-03）

下单那一刻知道什么（每条都过一遍）：
  · 进场：挂单价 = 箱顶线 − 合深度 × ATR（突破那天收盘就算好）；跌到就按 min(开盘, 挂单价) 成交。挂单前知道。
  · 止损：成交那天最低 − 0.5 ATR，收盘以后才挂上（从第二天起算）。不用来决定做不做、买多少。
  · 下单量（不偷看）：每股风险按 0.8 × 成交前一天的 14 日 ATR 估（952 套的 1.5 ATR 也改用前一天的）（0.8 是止损宽度的中位数），单只最多 20%，1% 净值风险。偷看版（原 950 套）按真实止损宽度下单，并排给出。
  · 强弱、大盘：都用突破那天收盘的值。
  · 止损上限（不偷看）：挂单时就能算的宽度 = 挂单价离「计划止损」多远。计划止损写成 挂单价 − c × ATR（ATR 取突破那天），
    所以「计划宽度超过 X% 不挂单」= 「ATR ÷ 挂单价 > X% ÷ c 就不挂」。给 ATR/价 门槛 6% / 8% / 11% / 14% 四档
    （c = 0.5 时对应 X = 3% / 4% / 5.5% / 7%；c = 0.8 时对应 X = 4.8% / 6.4% / 8.8% / 11.2%）。另给《958》的「收盘一看太宽当天卖」版。
总表：老规矩；强弱前 20%（相邻 10/15/25/30%，加随机对照：同样多的单子随机挑 300 次）；大盘开关（池子宽度 50/30）；
      《953》的跟均线、吊灯；《954》Gemini 三档（老止损）；《957》后半程跟 EMA 三档（不加上限）。两段，三个账户（950 偷看、950 不偷看、952）。
用法：python3 不偷看总表_1203.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out11"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); G = importlib.import_module("出场Gemini_1202")
H7 = importlib.import_module("后半程和乘数_1202"); Z = importlib.import_module("中间档和ABC_1203")
rng = np.random.default_rng(961)


def 摊开(nE, Q, ED, EF, EP, RPS, A0):
    """把按成交单排的结果摊回到每个突破事件上（没成交的 ok=False）。"""
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); r = np.full(nE, np.nan); a = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    ed[Q], ef[Q], ep[Q], r[Q], a[Q], ok[Q] = ED, EF, EP, RPS, A0, True
    return ed, ef, ep, r, a, ok


if __name__ == "__main__":
    acc = []; one = []; 随 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Cs = pd.DataFrame(C); MAs = {n: Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (30, 50, 100)}
        for n in (5, 10, 15, 20, 30): 数[f"ema{n}"] = Cs.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
        数["ma200"] = Cs.rolling(200, min_periods=200).mean().to_numpy(); 数["V"] = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float)
        del Cs
        JJ = ev.j.to_numpy(np.int64); f952 = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy(); 强 = ev.强_老.to_numpy()
        # 挂单价（不偷看的上限要用）
        lim = np.where(np.isfinite(ev.合占比) & (ev.合占比 >= 1 / 3) & np.isfinite(ev.合深度), ev.线 - ev.合深度 * ev.A, np.nan)
        挂 = np.where(np.isfinite(lim), lim, C[ev.t.to_numpy(), JJ]); atr_t = 数["ATR"][ev.t.to_numpy(), JJ]; 计划 = atr_t / 挂
        倍 = A1.大盘(数, "宽度50/30"); 一 = np.ones(nE)

        def 账(组, 单, 用, M=None, 只看=("950偷看", "950不偷看", "952")):
            ed, ef, ep, rps, a0, ok = 单
            if M is None: M = 一
            a0前 = np.where(ok, 数["ATR"][np.maximum(ed[:, 0] - 1, 0), JJ], np.nan)   # 下单量用成交前一天的 ATR（当天的 ATR 要收盘才知道）
            for 套名, 套, f, K in (("950偷看", 0, np.ones(nE, bool), K950), ("950不偷看", 2, np.ones(nE, bool), K950), ("952", 1, f952, K952)):
                if 套名 not in 只看: continue
                eq, npos, inv, ntr = Z.账户全(C, ed, ef, ep, rps, a0 if 套 == 0 else a0前, JJ, K, ok & 用 & f, M, 数["tb3"], d0, d1, 套, 0.0005, 1e9)
                m = A1.量(eq, idx, None, d0, d1)
                acc.append(dict(段=段名, 账户=套名, 组=组, 候选笔数=int((ok & 用 & f).sum()), **m,
                                年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                                平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1)))
            return acc[-1]

        def 笔(组, 单, 用):
            ed, ef, ep, rps, a0, ok = 单; R, P, D = B.单笔(ed, ef, ep, rps, ok & 用); m = ok & 用
            one.append(dict(段=段名, 组=组, **Z.统计(P[m], R[m], D[m])))

        全 = np.ones(nE, bool)
        Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0); 老 = 摊开(nE, Q, ED, EF, EP, RPS, A0)
        # 1 老规矩
        账("老规矩", 老, 全); 笔("老规矩", 老, 全)
        # 2 强弱：前 p%，加随机对照
        for p in (0.10, 0.15, 0.20, 0.25, 0.30):
            s_ = 强 <= p; 账(f"强弱老前{int(p*100)}%", 老, s_); 笔(f"强弱老前{int(p*100)}%", 老, s_)
        s20 = (强 <= 0.20) & 老[5]; nn = int(s20.sum()); pool = np.flatnonzero(老[5])
        for 套名, 套 in (("950不偷看", 2), ("952", 1)):
            real = [r for r in acc if r["段"] == 段名 and r["账户"] == 套名 and r["组"] == "强弱老前20%"][0]
            xs = []; dds = []
            for _ in range(300):
                m = np.zeros(nE, bool); m[rng.choice(pool, nn if 套 == 2 else int((s20 & f952).sum()), replace=False)] = True
                f = np.ones(nE, bool) if 套 == 2 else f952
                if 套 == 1:
                    pool2 = np.flatnonzero(老[5] & f952); m = np.zeros(nE, bool); m[rng.choice(pool2, int((s20 & f952).sum()), replace=False)] = True
                a0前 = np.where(老[5], 数["ATR"][np.maximum(老[0][:, 0] - 1, 0), JJ], np.nan)
                eq, *_ = Z.账户全(C, 老[0], 老[1], 老[2], 老[3], a0前, JJ, K950 if 套 == 2 else K952, m & f, 一, 数["tb3"], d0, d1, 套, 0.0005, 1e9)
                mm = A1.量(eq, idx, None, d0, d1); xs.append(mm["年化pct"]); dds.append(mm["最深回撤pct"])
            xs = np.array(xs); dds = np.array(dds)
            随.append(dict(段=段名, 账户=套名, 强弱前20年化=real["年化pct"], 随机同样多年化中位=round(float(np.median(xs)), 2), 随机95分位=round(float(np.percentile(xs, 95)), 2),
                           随机99分位=round(float(np.percentile(xs, 99)), 2), 强弱排在随机第几分位=round(float((xs < real["年化pct"]).mean() * 100), 1),
                           强弱前20回撤=real["最深回撤pct"], 随机回撤中位=round(float(np.median(dds)), 1)))
        # 3 大盘开关
        k_e = np.where(老[5], 老[0][:, 0], 0); 倍_e = np.where(老[5], 倍[k_e], 1.0)
        账("大盘开关：池子宽度50/30", 老, 倍_e > 0, 倍_e)
        账("强弱前20%+大盘开关", 老, (强 <= 0.2) & (倍_e > 0), 倍_e)
        # 4 止损上限（不偷看：挂单时按 ATR/挂单价 判断）
        for Y in (0.06, 0.08, 0.11, 0.14):
            m = 计划 <= Y; 账(f"上限不偷看：ATR/挂单价≤{int(Y*100)}%", 老, m); 笔(f"上限不偷看：ATR/挂单价≤{int(Y*100)}%", 老, m)
        # 偷看版上限对照
        for nm, xa, xp in (("3ATR或11%", 3.0, 0.11), ("2.5ATR或9%", 2.5, 0.09), ("2ATR或7%", 2.0, 0.07)):
            m = (老[3] / 老[4] <= xa) & (老[3] / 老[2][:, 0] <= xp); 账(f"上限偷看版（当初就不做）：{nm}", 老, m); 笔(f"上限偷看版（当初就不做）：{nm}", 老, m)
        # 收盘一看太宽当天卖（不偷看）：把超上限那几单改成当天收盘全走
        for nm, xa, xp in (("3ATR或11%", 3.0, 0.11), ("2.5ATR或9%", 2.5, 0.09), ("2ATR或7%", 2.0, 0.07)):
            ed, ef, ep, rps, a0, ok = [x.copy() for x in 老]; wide = ok & ((rps / a0 > xa) | (rps / ep[:, 0] > xp))
            for q in np.flatnonzero(wide):
                kk = ed[q, 0]; ed[q, 1:] = -1; ef[q, 1:] = 0; ep[q, 1:] = 0; ed[q, 1] = kk; ef[q, 1] = -9.0; ep[q, 1] = C[kk, JJ[q]]
            单 = (ed, ef, ep, rps, a0, ok); 账(f"上限不偷看（收盘一看太宽当天卖）：{nm}", 单, 全); 笔(f"上限不偷看（收盘一看太宽当天卖）：{nm}", 单, 全)
        # 5 《953》出场
        for 出场 in ("跟均线30日线", "跟均线50日线", "跟均线100日线", "吊灯2.5倍ATR", "吊灯3倍ATR", "吊灯4倍ATR"):
            单 = B.造单(数, ev, 出场, MAs); 账(f"953·{出场}", 单, 全); 笔(f"953·{出场}", 单, 全)
        # 6 《954》Gemini 三档（老止损）
        for 档 in ("基准", "偏紧", "偏宽"):
            Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, 档, "老", 0); 单 = 摊开(nE, Q, ED, EF, EP, RPS, A0)
            账(f"954·Gemini{档}（老止损）", 单, 全); 笔(f"954·Gemini{档}（老止损）", 单, 全)
        # 7 《957》后半程跟 EMA（不加上限）
        for nm, actR, n in (("2.0R后跟EMA15", 2.0, 15), ("2.5R后跟EMA20", 2.5, 20), ("3.0R后跟EMA30", 3.0, 30)):
            Q, ED, EF, EP, RPS, A0, _ = H7.造单(数, ev, np.full(nE, 1.5), actR, n); 单 = 摊开(nE, Q, ED, EF, EP, RPS, A0)
            账(f"957·{nm}", 单, 全); 笔(f"957·{nm}", 单, 全)
        print(段, "done", flush=True)
        pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户总表.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(随).to_csv(os.path.join(OUT, "强弱随机对照.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
