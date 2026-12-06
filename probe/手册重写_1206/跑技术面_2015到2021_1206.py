#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《785》第一步 1：技术面 34 个版本，2015–2021 那一段重跑（引擎外脚本，engine/ 一个字节不改）。

大白话：拿 11-22 跑手册全套的同一份代码，只改三处——
  ① 结束日从 2025-12-31 改成 2021-12-31；
  ② 行情面板载入后第一步就截到 2021-12-31（2022 年以后封存，不读不算）；
  ③ 不再算「同样仓位的标普」（Lin 12-06：不拿拿着不动当尺子），只留策略自己的成绩和随机进场。
输出到 out_2015到2021/，逐笔流水一并存（后面按标普 200 日线上 / 下分格要用）。可断点续跑。
用法：cd 仓库根 && XING_ROOT=$PWD python3 probe/手册重写_1206/跑技术面_2015到2021_1206.py
"""
import io, os, sys, json, subprocess, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "probe/成绩单_1122/跑手册全套_1122.py")
OUT = os.path.join(HERE, "out_2015到2021" + ("_VCP不偷看" if os.environ.get("XING_VCP_FIX") == "1" else "")); END = "2021-12-31"

def 载入():
    src = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
    rep = [
        ('OUT = os.path.join(HERE, "out_手册")', f'OUT = {OUT!r}'),
        # ② 面板截断：装() 之后立刻截
        ('lj = mod("lj", os.path.join(J, "联合回测_1122.py")); B, FIX = lj.装()',
         'lj = mod("lj", os.path.join(J, "联合回测_1122.py")); B, FIX = lj.装()\n'
         '        from engine import cache as _C\n'
         f'        _C._PANEL = {{k: v.loc[:{END!r}] for k, v in _C._PANEL.items()}}\n'
         '        _pm0 = _C.panel_meta\n'
         '        def _pm(*a, **k):\n'
         '            import pandas as _pd; _m = _pm0(*a, **k).copy()\n'
         '            if "zero_bar" in _m: _z = _pd.to_datetime(_m["zero_bar"], errors="coerce"); _m.loc[_z > _pd.Timestamp(' + repr(END) + '), "zero_bar"] = None\n'
         '            return _m\n'
         '        _C.panel_meta = _pm\n'
         '        if os.environ.get("XING_VCP_FIX") == "1":\n'
         f'            sys.path.insert(0, {HERE!r}); import VCP不偷看_1206 as _V; _V.install()'),
        # ① 结束日
        ('mk = pd.read_parquet(os.path.join(POOL, "流动性池掩膜_中.parquet")); s, e = data.PERF_START, data.PERF_END',
         f'mk = pd.read_parquet(os.path.join(POOL, "流动性池掩膜_中.parquet")).loc[:{END!r}]; s, e = data.PERF_START, {END!r}'),
        # ③ 不算同样仓位的标普
        ('"同样仓位的标普": cj.成绩单(cj.等仓位标普(perf, ex)), ', ''),
    ]
    for a, b in rep:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    g = {"__file__": SRC, "__name__": "orig"}; sys.path.insert(0, os.path.dirname(SRC))
    exec(compile(src, "orig", "exec"), g)
    return g

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    g = 载入()
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        名 = sys.argv[2]; t = time.time()
        try:
            rec = g["跑一条"](名, "一")
            assert rec["窗口"].endswith(END), rec["窗口"]
        except Exception as ex_:
            rec = {"名": 名, "段": "一", "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(OUT, f"成绩单_2015到2021_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   "), 名, rec["秒"], flush=True); sys.exit(0)
    names = ["buy_and_hold"] + g["mod"]("w2", os.path.join(g["W2"], "跑第二段_1120.py")).名单()
    if len(sys.argv) > 1 and sys.argv[1] == "--list": print(len(names), names); sys.exit(0)
    for n in names:
        if os.path.exists(os.path.join(OUT, f"成绩单_2015到2021_{n}.json")): continue
        subprocess.run([sys.executable, os.path.abspath(__file__), "--one", n])
    print("DONE")
