#!/usr/bin/env python3
"""《1033》跑批-3：技-10 海龟汤、技-13 TD 序列、技-8 高紧旗形 的原著离场，两段。
做法：拿《786》两段各自的原跑法（2015–2021 = 手册重写_1206 那份；2005–2014 = 丁 1129 补退市池那份），
只改三处：配置从本目录 配置/ 读；装上 挂钩.py；技-8 那几版在建好矩阵后加「N 天不启动就走」。engine/ 不改。
用法：python3 跑_1211.py --one 05-14|15-21 名      或  python3 跑_1211.py   （全跑，跑过的跳过）"""
import io, os, sys, json, time, traceback, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"; END = "2021-12-31"; CFG = os.path.join(HERE, "配置")
OUT = os.path.join(HERE, "out"); 名单 = ["技-10", "技-13", "技-8", "技-10-原著-拿2天走", "技-10-原著-拿3天走", "技-10-原著-拿4天走", "技-10-原著-拿5天走",
                                      "技-13-原著-四重离场", "技-13-原著-三重离场-去掉价格翻转", "技-8-原著-3天不启动就走", "技-8-原著-4天不启动就走", "技-8-原著-5天不启动就走", "技-8-横3周", "技-8-横3周-原著-3天不启动就走", "技-8-横3周-原著-4天不启动就走", "技-8-横3周-原著-5天不启动就走"]

def 换(src, rep):
    for a, b in rep:
        assert src.count(a) >= 1, a; src = src.replace(a, b)
    return src

def 载入(段):
    sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
    if 段 == "15-21":
        sys.path.insert(0, os.path.join(ROOT, "probe/手册重写_1206")); import importlib
        R = importlib.import_module("跑技术面_2015到2021_1206"); SRC = R.SRC
        # 照抄 1206 那份的三处替换（它的 载入() 里写死了，这里原样再做一遍，外加我们的）
        src0 = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
        import inspect; body = inspect.getsource(R.载入)
        ns = {"io": io, "os": os, "sys": sys, "SRC": SRC, "OUT": OUT, "END": END, "HERE": os.path.join(ROOT, "probe/手册重写_1206")}
        rep = eval(body.split("rep = ", 1)[1].split("\n    for a, b in rep")[0], ns)
        src = 换(src0, rep)
    else:
        SRC = os.path.join(ROOT, "probe/补退市池_1129/跑手册全套_两个池_1129.py")
        src = io.open(SRC, encoding="utf-8").read().split('if __name__ == "__main__":')[0]
        src = 换(src, [('    OUT = os.path.join(HERE, f"out_{池}")\n', f'    OUT = {OUT!r}\n')])
    src = 换(src, [('os.path.join(ROOT, "engine/configs", 名 + ".yaml")', f'os.path.join({CFG!r}, 名 + ".yaml")'),
                  ("r = chain.run_chain(", "import 挂钩 as _H; _H.改矩阵(m, 名); r = chain.run_chain(")])
    g = {"__file__": SRC, "__name__": "orig"}; sys.path.insert(0, os.path.dirname(SRC))
    exec(compile(src, "orig", "exec"), g)
    import 挂钩; 挂钩.install()
    return g

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 3 and sys.argv[1] == "--one":
        段, 名 = sys.argv[2], sys.argv[3]; t = time.time()
        try:
            g = 载入(段); rec = g["跑一条"](名, "一" if 段 == "15-21" else "新")
            assert str(rec["窗口"]).split("→")[-1].strip() <= END, rec["窗口"]
            import 挂钩, engine.ops_exits_1029 as X; rec["算子诊断"] = X.diagnostics()
        except Exception as ex_:
            rec = {"名": 名, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2500:]}
        rec["段"] = 段; rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(OUT, f"成绩单_{段}_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   "), 段, 名, rec["秒"], flush=True); sys.exit(0)
    for 段 in ("15-21", "05-14"):
        for n in 名单:
            if os.path.exists(os.path.join(OUT, f"成绩单_{段}_{n}.json")): continue
            subprocess.run([sys.executable, os.path.abspath(__file__), "--one", 段, n])
    print("DONE")
