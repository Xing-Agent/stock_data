# -*- coding: utf-8 -*-
"""《1073》跑批-5 自测：① 假数据 30 组 × 每条规则（默认参数 + 改一组参数）不报错、「中文」里没有 None/nan/代号；
② 同一输入连跑 3 遍逐字相同（main 和接进 backtest_core 两种）；③ 3 只真票 NVDA、XOM、CAT（只读到 2021-12-31）每条规则打印「中文」，
策略库那几条再接 backtest_core 跑一遍回测打印。"""
import os, sys, json, gzip, csv, random
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(HERE); ROOT = os.path.abspath(os.path.join(TOP, "..", ".."))
sys.path.insert(0, TOP)
import backtest_rules as R
import backtest_core as C


def 假(n, seed):
    import datetime as dt
    rnd = random.Random(seed); px = 20 + rnd.random() * 200; out = []; day = dt.date(2012, 1, 2)
    for i in range(n):
        while day.weekday() > 4: day += dt.timedelta(1)
        r = rnd.gauss(0.0003, [0.01, 0.025, 0.05][seed % 3]); o = px * (1 + rnd.gauss(0, 0.006) + (0.05 if rnd.random() < 0.01 else 0)); c = o * (1 + r)
        out.append(dict(date=day.isoformat(), open=o, high=max(o, c) * (1 + abs(rnd.gauss(0, 0.007))), low=min(o, c) * (1 - abs(rnd.gauss(0, 0.007))), close=c,
                        volume=(0 if seed == 5 else rnd.randint(1, 20) * 1e5)))
        px = c; day += dt.timedelta(1)
    if seed == 7: out[50]["close"] = None
    return out


def 读json(sym):
    d = json.load(gzip.open(os.path.join(ROOT, "market_ext_1105", sym, "daily.json.gz"))); rows = d.get("bars") or d.get("data") or d.get("values")
    rows = [r for r in rows if str(r["date"])[:10] <= "2021-12-31"]
    acts = [{"action_type": "split", "effective_date": str(r["date"])[:10], "split_coefficient": float(r["split_coefficient"])} for r in rows if float(r.get("split_coefficient") or 1) != 1]
    bars = [dict(date=str(r["date"])[:10], open=float(r["open"]), high=float(r["high"]), low=float(r["low"]), close=float(r["close"]), volume=float(r["volume"] or 0)) for r in rows]
    return {"market": {"bars": bars, "actions": acts}}


ALT = {"n": 5, "pct": 3, "fast": 20, "slow": 50, "period": 2, "level": 10, "ratio": 3, "lookback": 30, "months": 12, "count": 9, "threshold": 10.0}
bad = 0; calls = 0
for s in range(30):
    n = random.Random(s).choice([35, 80, 260, 700, 1500]); bars = 假(n, s)
    for k, v in R.RULES.items():
        args_alt = {a: ALT[a] for a in v[3] if a in ALT}
        for args in ({}, args_alt):
            r = R.main({"market": {"bars": bars}}, {"rule": k, "rule_args": args}); calls += 1
            if "error" in r and not str(r["error"]).startswith("日线不够"):
                bad += 1; print("报错", s, k, args, r)
            t = r.get("中文", "")
            for w in ("None", "nan", "_", "{"):
                if w in t: bad += 1; print("中文里有", repr(w), s, k, t[:150])
            if "error" not in r:
                sig = R.signals([b for b in bars if b.get("close")], k, **args)
                if len(sig) != len([b for b in bars if b.get("close")]): bad += 1; print("长度不对", s, k)
                ex = R.exit_signals([b for b in bars if b.get("close")], k)
                if ex is not None and len(ex) != len(sig): bad += 1; print("卖出信号长度不对", s, k)
print("一、假数据 30 组 × %d 条规则 × 2 种参数 = %d 次调用：出问题 %d 处" % (len(R.RULES), calls, bad))

same = 0; tot = 0; data = {"NVDA": 读json("NVDA"), "XOM": 读json("XOM"), "CAT": 读json("CAT")}
for sym, d in data.items():
    for k in R.RULES:
        outs = [json.dumps(R.main(d, {"rule": k}), ensure_ascii=False, sort_keys=True) for _ in range(3)]; tot += 1; same += len(set(outs)) == 1
    for k in ("down_streak", "weinstein_stage2", "oneil_cup"):
        ex = (R.strategy_exit(k) or {}).get("exit_rule") or {"hold_days": 5}
        outs = [json.dumps(C.main(d, {"rule": k, "exit": ex, "start": "2012-01-01"}), ensure_ascii=False, sort_keys=True, default=str) for _ in range(3)]; tot += 1; same += len(set(outs)) == 1
print("二、同一输入连跑 3 遍：%d 组里 %d 组逐字相同" % (tot, same))

print("\n三、真票打印（只读到 2021-12-31）")
for sym, d in data.items():
    print("\n==========", sym, "==========")
    for k in R.RULES:
        r = R.main(d, {"rule": k, "as_of": "2021-12-31"})
        print("【%s】%s" % (R.RULES[k][1], r.get("中文") or r))

print("\n四、策略库那几条接 backtest_core 回测（2012-01-01 起，出场照原著能照做的部分）")
for sym, d in data.items():
    for k in ("turtle_20", "weinstein_stage2", "oneil_cup", "darvas_box", "connors_rsi2", "down_streak"):
        se = R.strategy_exit(k); ex = (se or {}).get("exit_rule") or {}
        if not ex: ex = {"hold_days": 10}
        r = C.main(d, {"rule": k, "exit": ex, "start": "2012-01-01"})
        print("\n【%s · %s · 出场 %s】%s" % (sym, R.RULES[k][1], ex, r.get("中文") or r))
        if se and se["exit_rule"] != ex: print("  （原著出场底座做不了，这里拿 10 天代替）")
