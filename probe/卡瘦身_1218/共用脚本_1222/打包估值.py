# 把 calc_valuation、data_check、valuation_run 打成一个文件（平台上一个脚本文件就能跑，不靠同目录 import）
import sys, os
here = os.path.dirname(os.path.abspath(__file__))
def rd(n): return open(os.path.join(here, n), encoding="utf-8").read()
out = ['# -*- coding: utf-8 -*-', '"""估值一次跑完（打包版，2026-12-22）。源文件在 probe/卡瘦身_1218/共用脚本_1222/，别直接改这个。"""',
       'import sys as _sys, types as _types', '',
       'def _装(名字, 代码):', '    m = _types.ModuleType(名字); m.__file__ = 名字 + ".py"; _sys.modules[名字] = m', '    exec(compile(代码, 名字 + ".py", "exec"), m.__dict__); return m', '']
for n in ("calc_valuation", "data_check"):
    out.append('%s = _装(%r, %r)' % (n, n, rd(n + ".py")))
fr = open(os.path.join(here, "..", "..", "解耦_1221", "shared", "fin_run.py"), encoding="utf-8").read()
out.append('fin_run = _装("fin_run", %r)' % fr)
vr = rd("valuation_run.py").replace("import calc_valuation\nimport data_check\nimport fin_run\n", "")
out.append(vr)
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
