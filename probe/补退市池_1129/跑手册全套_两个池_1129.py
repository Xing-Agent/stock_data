#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《858》第二步第 1 项的底子：34 条技术面版本，2005–2014，旧池 / 新池各跑一遍引擎，存流水和每天净值（丁 · 2026-11-29）

大白话：照 probe/成绩单_1122/跑手册全套_修坏点_1123.py 那一套（研发池、流动性池中档、含分红、套 11-23 的坏点修正、
原样不挂件、同样存「随机进场 5 次」），唯一的差别是环境换成 环境2004补退市_1129.install(池)：
  旧 = 原来的面板 + 原来的掩膜；新 = 补了退市股的面板 + 新掩膜。两边同一份代码、同一个留出池、同一份坏点修正。
输出：out_旧/、out_新/，文件名和 out_手册_修/ 一样（流水_二_<名>.csv、日线_二_<名>.parquet、成绩单_二_<名>.json）。
一条一个子进程，跑过的跳过，可断点续跑。engine/ 不改。
用法：python3 跑手册全套_两个池_1129.py 旧|新            （全跑）
      python3 跑手册全套_两个池_1129.py --one 旧|新 <名>
"""
import copy, io, json, os, subprocess, sys, time, traceback, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CJ = os.path.join(ROOT, "probe/成绩单_1122")
三十四条 = ["trend_following", "trend_following-原著-唐奇安反向通道离场", "技-1", "技-1-原著-唐奇安反向通道离场", "技-10", "技-11-XING",
          "技-11-两日结构", "技-11-行业", "技-12", "技-13", "技-14-XING", "技-14-原著", "技-14-行业", "技-14-行业-RSI2", "技-2", "技-3-XING",
          "技-3-原著", "技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-4-原著", "技-4-原著-中值", "技-4-原著-宽松端", "技-4-行业",
          "技-5-XING", "技-5-原著", "技-5-原著-中值", "技-5-原著-宽松端", "技-5-行业", "技-6-XING", "技-6-原著", "技-6-行业", "技-8",
          "技-8-行业-时间止损20日"]


def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def 跑一条(名, 池):
    import yaml, numpy as np, pandas as pd
    sys.path.insert(0, HERE); sys.path.insert(0, CJ); sys.path.insert(0, ROOT)
    cj = mod("cj", os.path.join(CJ, "成绩单_1122.py"))
    import 环境2004补退市_1129 as ENV
    env = ENV.install(池); hs = env["留出池"]
    import 跑手册全套_修坏点_1123 as X
    log = X.修面板()
    from engine import cache, matrices, data
    from engine_v2 import chain
    has = cache._PANEL["close"].loc[:ENV.END].notna().any(); dev = [x for x in env["dev"] if bool(has.get(x, False))]
    raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev)
    mk = ENV.掩膜(池, "中"); s, e = ENV.START, ENV.END
    perf = mk.index; u = m.universe & mk.reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(dtype=bool); m.universe = u
    r = chain.run_chain(chain.ChainConfig.from_dict(copy.deepcopy(raw)), dev, s, e, m=m, total_return=True, pyramid=None)
    L = r.ledger
    if len(L) and (set(L["symbol"].astype(str)) & hs): raise RuntimeError("留出池漏进来")
    OUT = os.path.join(HERE, f"out_{池}")
    eq = r.equity.reindex(perf).ffill(); ex = r.exposure.reindex(perf).fillna(0)
    pd.DataFrame({"eq": eq, "expo": ex}).to_parquet(os.path.join(OUT, f"日线_二_{名}.parquet")); L.to_csv(os.path.join(OUT, f"流水_二_{名}.csv"), index=False)
    one = {"策略": cj.成绩单(eq, L, ex), "同样仓位的标普": cj.成绩单(cj.等仓位标普(perf, ex))}
    if len(L):
        C = cache._PANEL["close"].reindex(columns=list(m.symbols)).astype(float); U = pd.DataFrame(u, index=m.index, columns=list(m.symbols))
        rs = [cj.成绩单(cj.随机进场(L, C, U, eq, 种子=k)) for k in range(5)]
        one["随机进场_5次中位"] = {k: float(np.median([x[k] for x in rs])) for k in ("每年赚pct", "最深亏损pct", "每年赚除以最深亏损", "最差一年pct")}
    return {"名": 名, "池": 池, "窗口": f"{perf[0].date()} → {perf[-1].date()}", "票数": len(dev), "坏点修正条数": len(log), "结果": one}


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--one":
        池, 名 = sys.argv[2], sys.argv[3]; OUT = os.path.join(HERE, f"out_{池}"); os.makedirs(OUT, exist_ok=True); t = time.time()
        try: rec = 跑一条(名, 池)
        except Exception as ex_: rec = {"名": 名, "池": 池, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(OUT, f"成绩单_二_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   ") + 池, 名, rec["秒"], flush=True); sys.exit(0)
    池 = sys.argv[1]; OUT = os.path.join(HERE, f"out_{池}"); os.makedirs(OUT, exist_ok=True)
    for n in 三十四条:
        if os.path.exists(os.path.join(OUT, f"成绩单_二_{n}.json")): continue
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), "--one", 池, n]).returncode
        if not os.path.exists(os.path.join(OUT, f"成绩单_二_{n}.json")):      # 子进程被杀（多半是内存不够）也要留下记录，不许悄悄跳过
            json.dump({"名": n, "池": 池, "跑失败": f"子进程退出码 {rc}（没写出结果，多半是内存不够被杀）"}, io.open(os.path.join(OUT, f"子进程被杀_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print("KILLED", 池, n, rc, flush=True)
    print("DONE", 池, flush=True)
