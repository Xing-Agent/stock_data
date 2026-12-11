#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预备-盯盘 · 手册补档跑批（《1036》第 1 件，2026-12-11）。engine/、engine_v2/ 一个字节不动。

大白话：两段用的是《786》原样的两份代码，只在本进程里换三处：
  ① 链换成 补档链_1211（engine_v2/chain.py 的拷贝 + 三个挂点；不挂零件时逐行一样）；
  ② 配置按 变体_1211.配置() 改（只有布林那条改了离场）；
  ③ 结果写到本目录 out_<段>/，不碰原来的目录。
  2015–2021 = probe/成绩单_1122/跑手册全套_1122.py 段「一」，照 probe/手册重写_1206/跑技术面_2015到2021_1206.py 截到 2021-12-31；
  2005–2014 = probe/补退市池_1129/跑手册全套_两个池_1129.py 池「新」（补全退市股的池子）。
用法：python3 跑补档_1211.py --one 一|二 <版本名>      （一 = 2015–2021，二 = 2005–2014）
      python3 跑补档_1211.py 一|二 [版本名前缀…]          （逐条子进程，跑过的跳过）
"""
import io, os, sys, json, time, traceback, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
END = "2021-12-31"
os.environ.setdefault("XING_ROOT", ROOT)
段名 = {"一": "2015-2021", "二": "2005-2014"}


def 载入(段):
    OUT = os.path.join(HERE, f"out_{段名[段]}")
    if 段 == "一":
        SRC = os.path.join(ROOT, "probe/成绩单_1122/跑手册全套_1122.py")
        src = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
        rep = [('OUT = os.path.join(HERE, "out_手册")', f'OUT = {OUT!r}'),
               ('lj = mod("lj", os.path.join(J, "联合回测_1122.py")); B, FIX = lj.装()',
                'lj = mod("lj", os.path.join(J, "联合回测_1122.py")); B, FIX = lj.装()\n'
                '        from engine import cache as _C\n'
                f'        _C._PANEL = {{k: v.loc[:{END!r}] for k, v in _C._PANEL.items()}}\n'
                '        _pm0 = _C.panel_meta\n'
                '        def _pm(*a, **k):\n'
                '            import pandas as _pd; _m = _pm0(*a, **k).copy()\n'
                '            if "zero_bar" in _m: _z = _pd.to_datetime(_m["zero_bar"], errors="coerce"); _m.loc[_z > _pd.Timestamp(' + repr(END) + '), "zero_bar"] = None\n'
                '            return _m\n'
                '        _C.panel_meta = _pm'),
               ('mk = pd.read_parquet(os.path.join(POOL, "流动性池掩膜_中.parquet")); s, e = data.PERF_START, data.PERF_END',
                f'mk = pd.read_parquet(os.path.join(POOL, "流动性池掩膜_中.parquet")).loc[:{END!r}]; s, e = data.PERF_START, {END!r}'),
               ('"同样仓位的标普": cj.成绩单(cj.等仓位标普(perf, ex)), ', '')]
        cnt = {"from engine_v2 import chain": 2, 'raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))': 2}
    else:
        SRC = os.path.join(ROOT, "probe/补退市池_1129/跑手册全套_两个池_1129.py")
        src = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
        rep = [('    OUT = os.path.join(HERE, f"out_{池}")\n', f'    OUT = {OUT!r}\n'),
               ('"同样仓位的标普": cj.成绩单(cj.等仓位标普(perf, ex))', '')]
        cnt = {"from engine_v2 import chain": 1, 'raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))': 1}
    for a, b in rep:
        assert src.count(a) == 1, a; src = src.replace(a, b)
    for a, n in cnt.items():
        assert src.count(a) == n, (a, src.count(a))
    src = src.replace("from engine_v2 import chain", f"sys.path.insert(0, {HERE!r}); import 补档链_1211 as chain")
    src = src.replace('raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))',
                      '_底 = _V.V[名][0]; raw = _V.配置(名, yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", _底 + ".yaml"), encoding="utf-8"))); chain.HOOK.clear(); chain.HOOK.update(_V.挂点(名, lambda: data.load_benchmark("SPY")["close"].astype(float)))')
    sys.path.insert(0, HERE)
    import 变体_1211 as _V
    g = {"__file__": SRC, "__name__": "orig", "_V": _V}; sys.path.insert(0, os.path.dirname(SRC))
    exec(compile(src, "orig", "exec"), g)
    return g, OUT


def 一条(段, 名):
    g, OUT = 载入(段); os.makedirs(OUT, exist_ok=True); t = time.time()
    try:
        rec = g["跑一条"](名, "一" if 段 == "一" else "新")
        if 段 == "一": assert rec["窗口"].endswith(END), rec["窗口"]
    except Exception as ex_:
        rec = {"名": 名, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-3000:]}
    rec["秒"] = round(time.time() - t, 1); rec["段"] = 段名[段]
    json.dump(rec, io.open(os.path.join(OUT, f"成绩单_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(("FAIL " if "跑失败" in rec else "ok   ") + 段名[段], 名, rec["秒"], flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        一条(sys.argv[2], sys.argv[3]); sys.exit(0)
    段 = sys.argv[1]; pre = sys.argv[2:]
    sys.path.insert(0, HERE); import 变体_1211 as _V
    OUT = os.path.join(HERE, f"out_{段名[段]}"); os.makedirs(OUT, exist_ok=True)
    for n in _V.V:
        if pre and not any(n.startswith(p) for p in pre): continue
        if os.path.exists(os.path.join(OUT, f"成绩单_{n}.json")): continue
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), "--one", 段, n]).returncode
        if not os.path.exists(os.path.join(OUT, f"成绩单_{n}.json")):
            json.dump({"名": n, "跑失败": f"子进程退出码 {rc}（多半是内存不够被杀）"}, io.open(os.path.join(OUT, f"子进程被杀_{n}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print("KILLED", n, rc, flush=True)
    print("DONE", 段名[段], flush=True)
