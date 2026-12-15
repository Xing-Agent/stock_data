# -*- coding: utf-8 -*-
"""跑批-6（主-策略 12-15 10:15 第 4 件 ①）：把 78 样工具的计算器（平铺版 probe/工具算_1213/成品/tool_calc.py）按类别拆成几份小文件，
每份自己能跑、只带自己要用的那部分公用代码。草稿，不动 skills_v2/。

大白话：
  1. 从平铺版成品出发（它已经和原文件逐字比过，736 组全同）。
  2. 每份只留这一类的工具：工具清单（TOOLS、各 tools_*.py 的 TOOLS_EXT）里别的类的条目删掉。
  3. 再把用不到的函数删掉：从入口 main 和留下的那几样工具出发，顺着「谁调用了谁」找一遍，找不到的就是这份用不上的，删。
     K 盒子（key_levels 的函数）也一样，只留这份里真用到的。
  4. 每份在空目录里和原来的完整计算器逐字比（这一类的每样工具 × 3 只真票 + 假数据 × 拿着 / 没拿着）。
用法：python3 拆小_tool_calc.py          → 出 probe/卡瘦身_1215/工具拆小/*.py 和 大小表
      python3 拆小_tool_calc.py --check  → 再逐字比
"""
import ast, json, os, subprocess, sys, tempfile, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TOOLS_DIR = os.path.join(ROOT, "probe", "工具算_1213")
FULL = os.path.join(TOOLS_DIR, "成品", "tool_calc.py")
OUT = os.path.join(HERE, "工具拆小")

# 分组：文件名 → (说明, 判断这样工具归不归这份的条件)。条件看工具的「哪一类」和它原来在哪份文件里。
GROUPS = [
    ("止损", "止损（7 样）", lambda cat, mod: cat == "止损"),
    ("止盈", "止盈（9 样）", lambda cat, mod: cat == "止盈"),
    ("进场加仓", "进场、加仓、减仓（17 样）", lambda cat, mod: cat in ("进场", "加仓", "减仓")),
    ("仓位", "仓位（tool_calc 里的 4 样）", lambda cat, mod: cat == "仓位" and mod == "tool_calc"),
    ("账户", "账户（tools_account 的 5 样，类别也写的是仓位）", lambda cat, mod: mod == "tools_account"),
    ("做空", "做空（7 样）", lambda cat, mod: cat == "做空"),
    ("日内", "日内 / 小周期挂件（8 样）", lambda cat, mod: cat == "小周期挂件"),
    ("形态", "形态（7 样）", lambda cat, mod: cat == "形态"),
    ("大盘", "看大环境（8 样）", lambda cat, mod: cat == "看大环境"),
    ("选股", "选股（6 样；任务板的清单里没有这一类，单独一份）", lambda cat, mod: cat == "选股"),
]


def load_orig():
    import importlib.util as U
    sys.path.insert(0, TOOLS_DIR)
    sp = U.spec_from_file_location("tool_calc", os.path.join(TOOLS_DIR, "tool_calc.py")); T = U.module_from_spec(sp)
    sys.modules["tool_calc"] = T; sp.loader.exec_module(T)
    return T


def group_keys(T):
    out = {}
    for name, _, f in GROUPS:
        out[name] = [k for k, v in T.TOOLS.items() if f(v[3], v[0].__module__)]
    allk = [k for ks in out.values() for k in ks]
    assert sorted(allk) == sorted(T.TOOLS) and len(allk) == len(set(allk)), "分组没盖全或有重复"
    return out


# ---------------------------------------------------------------- 只留这一类的工具清单条目
def filter_tool_dicts(src, keep):
    tree = ast.parse(src); lines = src.splitlines(keepends=True); edits = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and (node.targets[0].id == "tc_TOOLS" or node.targets[0].id.endswith("_TOOLS_EXT")) and isinstance(node.value, ast.Dict):
            d = node.value
            # 每一条（键到值的结尾）原样保留或整段删掉
            kept = []
            for k, v in zip(d.keys, d.values):
                if isinstance(k, ast.Constant) and k.value in keep:
                    seg = "".join(lines[k.lineno - 1:v.end_lineno])
                    kept.append(seg.rstrip().rstrip(",") + ",\n")
            new = "%s = {\n%s}\n" % (node.targets[0].id, "".join(kept))
            edits.append((node.lineno - 1, node.end_lineno, new))
    for a, b, r in sorted(edits, reverse=True):
        lines[a:b] = [r]
    return "".join(lines)


# ---------------------------------------------------------------- 删掉用不到的顶层定义
def _refs(node):
    names, attrs = set(), set()
    for x in ast.walk(node):
        if isinstance(x, ast.Name):
            names.add(x.id)
        elif isinstance(x, ast.Attribute):
            attrs.add(x.attr)
    return names, attrs


def prune(src):
    tree = ast.parse(src); body = tree.body
    info = []   # (类型, 定义的名字 / (盒子, 属性), 用到的名字, 用到的属性)
    for n in body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nm, at = _refs(n); info.append(("def", {n.name}, nm, at))
        elif isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) for t in n.targets):
            nm, at = _refs(n.value); info.append(("def", {t.id for t in n.targets}, nm, at))
        elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Attribute) and isinstance(n.targets[0].value, ast.Name):
            nm, at = _refs(n.value); info.append(("box", (n.targets[0].value.id, n.targets[0].attr), nm, at))
        else:
            nm, at = _refs(n); info.append(("keep", None, nm, at))
    used_n, used_a = {"main", "TOOLS"}, set()
    keep = [k == "keep" for k, *_ in info]
    for i, (k, d, nm, at) in enumerate(info):
        if k == "keep":
            used_n |= nm; used_a |= at
    changed = True
    while changed:
        changed = False
        for i, (k, d, nm, at) in enumerate(info):
            if keep[i]:
                continue
            hit = (k == "def" and d & used_n) or (k == "box" and d[1] in used_a and d[0] in used_n)
            if hit:
                keep[i] = True; changed = True
                used_n |= nm; used_a |= at
                if k == "box": used_n.add(d[0])
    lines = src.splitlines(keepends=True); cut = 0
    for n, kp in sorted(zip(body, keep), key=lambda z: -z[0].lineno):
        if not kp:
            a = n.lineno - 1 - (len(n.decorator_list) if hasattr(n, "decorator_list") else 0)
            lines[a:n.end_lineno] = []; cut += 1
    return "".join(lines), cut, sum(keep)


def build():
    T = load_orig(); groups = group_keys(T)
    full = open(FULL, encoding="utf-8").read()
    os.makedirs(OUT, exist_ok=True); rows = []
    for name, desc, _ in GROUPS:
        keys = groups[name]
        src = filter_tool_dicts(full, set(keys))
        src, cut, kept = prune(src)
        src = src.replace('"""技术面工具成品（平铺版）', '"""技术面工具成品（平铺版）·只含「%s」这一类：%s\n（由 probe/卡瘦身_1215/拆小_tool_calc.py 从完整平铺版裁出来：别的类的工具和用不到的函数删掉了）\n' % (name, "、".join(keys)), 1)
        ast.parse(src)
        p = os.path.join(OUT, "tool_calc_%s.py" % name)
        open(p, "w", encoding="utf-8").write(src)
        rows.append((name, desc, len(keys), os.path.getsize(p), len(src), kept, cut))
    full_b = os.path.getsize(FULL)
    tab = ["| 文件 | 管哪些工具 | 几样 | 大小 | 是完整版的 |", "|---|---|---|---|---|"]
    for name, desc, n, b, c, kept, cut in rows:
        tab.append("| `tool_calc_%s.py` | %s | %d | %.0f KB（%s 字） | %.0f%% |" % (name, desc, n, b / 1024, "{:,}".format(c), b / full_b * 100))
    tab.append("| 完整平铺版 `成品/tool_calc.py` | 全部 | 78 | %.0f KB（%s 字） | 100%% |" % (full_b / 1024, "{:,}".format(len(full))))
    open(os.path.join(OUT, "大小表.md"), "w", encoding="utf-8").write("\n".join(tab) + "\n")
    print("\n".join(tab))
    return T, groups


def check(T, groups):
    sys.path.insert(0, os.path.join(ROOT, "probe", "算法脚本_1214"))
    import 平铺打包 as PB
    cases = PB.tool_cases(T)
    tmp = tempfile.mkdtemp(prefix="拆小自测_"); runner = os.path.join(tmp, "_跑.py")
    open(runner, "w", encoding="utf-8").write(PB._RUNNER)
    total = bad = 0
    for name, _, _ in GROUPS:
        keys = set(groups[name]); mine = [(d, p) for d, p in cases if p.get("tool") in keys]
        mine.append((cases[0][0], {"tool": "乱写的工具"}))
        prod = os.path.join(OUT, "tool_calc_%s.py" % name); shutil.copy(prod, tmp)
        cf = os.path.join(tmp, "_c_%s.json" % name); json.dump(mine, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run([sys.executable, "-I", runner, os.path.join(tmp, os.path.basename(prod)), cf], cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            print(name, "跑不起来：", r.stderr[-800:]); bad += len(mine); total += len(mine); continue
        got = json.loads(r.stdout); b = 0
        for (d, p), g in zip(mine, got):
            want = T.main(json.loads(json.dumps(d)), dict(p))
            if p["tool"] == "乱写的工具":      # 报错时列「能算的工具」：小文件只列自己这一类，本来就该不一样；只比报错那句
                ok = json.loads(g).get("error") == want.get("error")
            else:
                ok = g == json.dumps(want, ensure_ascii=False, sort_keys=True)
            if not ok:
                b += 1
                if b <= 3: print("  对不上：", name, json.dumps(p, ensure_ascii=False)[:120])
        total += len(mine); bad += b
        print("%s：%d 组，逐字相同 %d 组" % (name, len(mine), len(mine) - b))
    print("合计 %d 组，对不上 %d 组；空目录 %s" % (total, bad, tmp))
    return bad


if __name__ == "__main__":
    T, g = build()
    if "--check" in sys.argv:
        sys.exit(1 if check(T, g) else 0)
