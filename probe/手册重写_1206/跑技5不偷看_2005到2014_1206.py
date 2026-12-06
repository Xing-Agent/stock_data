#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""技-5 五个版本，2005–2014，补全的池子（含退市股）——和丁 11-29 那一轮完全同一份代码（跑手册全套_两个池_1129.py，池 = 新），
唯一的差别：VCP 换成不偷看的写法（VCP不偷看_1206.py）。输出到 out_2005到2014_技5不偷看/。engine/ 一个字节不改。"""
import io, os, sys, json, time, traceback, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "probe/补退市池_1129/跑手册全套_两个池_1129.py"); 核对 = os.environ.get("XING_PLAIN") == "1"
OUT = os.path.join(HERE, "out_2005到2014_核对原样" if 核对 else "out_2005到2014_技5不偷看")
名单 = ["技-5-原著", "技-5-原著-中值", "技-5-原著-宽松端", "技-5-行业", "技-5-XING"]

def 载入():
    src = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
    for a, b in [('    log = X.修面板()\n', '    log = X.修面板()\n' if 核对 else f'    log = X.修面板()\n    sys.path.insert(0, {HERE!r}); import VCP不偷看_1206 as _V; _V.install()\n'),
                 ('    OUT = os.path.join(HERE, f"out_{池}")\n', f'    OUT = {OUT!r}\n')]:
        assert src.count(a) == 1, a; src = src.replace(a, b)
    g = {"__file__": SRC, "__name__": "orig"}; sys.path.insert(0, os.path.dirname(SRC)); exec(compile(src, "orig", "exec"), g); return g

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        名 = sys.argv[2]; g = 载入(); t = time.time()
        try: rec = g["跑一条"](名, "新")
        except Exception as ex_: rec = {"名": 名, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(OUT, f"成绩单_二_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   ") + 名, rec["秒"], flush=True); sys.exit(0)
    for n in 名单:
        if os.path.exists(os.path.join(OUT, f"成绩单_二_{n}.json")): continue
        subprocess.run([sys.executable, os.path.abspath(__file__), "--one", n])
    print("DONE")
