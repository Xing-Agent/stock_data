#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务板 · 丁第 2 件之二：34 条「参数挪两成」（《850》第 6 条）（丁 · 2026-12-01）

大白话：把每条策略进场、止损、出场里的数字参数一起往下挪 20%、再一起往上挪 20%，各重跑一遍引擎，看《540》口径（3R）的成绩塌不塌。
  「一起挪」：同一条策略里这几处的数字同时乘 0.8 或 1.2（整数四舍五入、最少 1；0 还是 0）。这比一次只挪一个更狠。
  不挪的（属于写法、不是判断）：offset_days、baseline_offset_days、fractal_half_width、atr_period、mfi_period、adx_period、rsi_period。
  选股范围、大盘、仓位、成本一律不动。
两段：2005–2014 用补全的池子（同《696》）；2015–2021 用 2015 那张面板（同《成绩单_1122》段一的环境，回测截到 2021-12-31，不读 2022 以后）。
  2015–2021 的「原样」也照同样截到 2021 年重跑一遍，免得原来那版（跑到 2025）和挪过的比不齐。
过没过：往下、往上两版，3R 每年赚都 > 0、且都不低于原样的一半，算「没塌」。
一条一个子进程，跑过的跳过，可断点续跑。engine/ 不改。
用法：python3 参数挪两成_1201.py              （全跑）
      python3 参数挪两成_1201.py --one <段> <名> <倍数>
"""
import copy, io, json, os, subprocess, sys, time, traceback, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out_成本和参数", "流水_参数")
不挪 = {"offset_days", "baseline_offset_days", "fractal_half_width", "atr_period", "mfi_period", "adx_period", "rsi_period"}


def 挪(raw, f):
    n = [0]
    def walk(o):
        if isinstance(o, dict):
            for k, v in list(o.items()):
                if k in ("source",) or k in 不挪: continue
                if isinstance(v, bool): continue
                if isinstance(v, int): o[k] = max(1, int(round(v * f))) if v != 0 else 0; n[0] += 1
                elif isinstance(v, float): o[k] = v * f; n[0] += 1
                else: walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    for sec in ("entry", "initial_stop", "trailing_stop", "exit"):
        if sec in raw: walk(raw[sec])
    return raw, n[0]


def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def 跑一条(段, 名, f):
    import yaml, numpy as np, pandas as pd
    raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))
    raw, n = 挪(raw, f) if f != 1.0 else (raw, 0)
    if 段 == "二":
        import 环境2004补退市_1129 as ENV
        env = ENV.install("新"); hs = env["留出池"]
        sys.path.insert(0, os.path.join(ROOT, "probe/成绩单_1122")); import 跑手册全套_修坏点_1123 as X; X.修面板()
        from engine import cache, matrices
        from engine_v2 import chain
        has = cache._PANEL["close"].loc[:ENV.END].notna().any(); dev = [x for x in env["dev"] if bool(has.get(x, False))]
        mk = ENV.掩膜("新", "中"); s, e = ENV.START, ENV.END
    else:
        lj = mod("lj", os.path.join(ROOT, "probe/联合_1122/联合回测_1122.py")); B, FIX = lj.装()
        from engine import matrices, data, cache
        from engine_v2 import chain
        hold = json.load(io.open(B.HOLD, encoding="utf-8")); dev, hs = hold["研发池名单"], set(hold["留出池名单"])
        mk = pd.read_parquet(os.path.join(ROOT, "probe/流动性池_1114/流动性池掩膜_中.parquet")); s, e = data.PERF_START, "2021-12-31"
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev)
    if 段 == "一": FIX.拿掉(m)
    u = m.universe & mk.reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(dtype=bool); m.universe = u
    r = chain.run_chain(chain.ChainConfig.from_dict(copy.deepcopy(raw)), dev, s, e, m=m, total_return=True, pyramid=None)
    L = r.ledger
    if len(L) and (set(L["symbol"].astype(str)) & hs): raise RuntimeError("留出池漏进来")
    perf = mk.index[(mk.index >= s) & (mk.index <= e)]
    eq = r.equity.reindex(perf).ffill(); ex = r.exposure.reindex(perf).fillna(0)
    tag = {0.8: "下", 1.2: "上", 1.0: "原样"}[f]; d = os.path.join(OUT, tag); os.makedirs(d, exist_ok=True)
    pd.DataFrame({"eq": eq, "expo": ex}).to_parquet(os.path.join(d, f"日线_{段}_{名}.parquet")); L.to_csv(os.path.join(d, f"流水_{段}_{名}.csv"), index=False)
    return {"名": 名, "段": 段, "倍数": f, "挪了几处": n, "笔数": len(L)}


if __name__ == "__main__":
    if len(sys.argv) > 4 and sys.argv[1] == "--one":
        段, 名, f = sys.argv[2], sys.argv[3], float(sys.argv[4]); t = time.time()
        try: rec = 跑一条(段, 名, f)
        except Exception as ex_: rec = {"名": 名, "段": 段, "倍数": f, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1); tag = {0.8: "下", 1.2: "上", 1.0: "原样"}[f]
        os.makedirs(os.path.join(OUT, tag), exist_ok=True)
        json.dump(rec, io.open(os.path.join(OUT, tag, f"记录_{段}_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   "), 段, 名, f, rec["秒"], flush=True); sys.exit(0)
    from 跑手册全套_两个池_1129 import 三十四条
    任务 = [("一", n, 1.0) for n in 三十四条] + [(段, n, f) for 段 in ("二", "一") for f in (0.8, 1.2) for n in 三十四条]
    for 段, n, f in 任务:
        tag = {0.8: "下", 1.2: "上", 1.0: "原样"}[f]
        if os.path.exists(os.path.join(OUT, tag, f"记录_{段}_{n}.json")): continue
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), "--one", 段, n, str(f)]).returncode
        if not os.path.exists(os.path.join(OUT, tag, f"记录_{段}_{n}.json")):
            print("KILLED", 段, n, f, rc, flush=True)
    print("DONE", flush=True)
