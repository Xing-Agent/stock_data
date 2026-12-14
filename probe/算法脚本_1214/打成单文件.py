# -*- coding: utf-8 -*-
"""《1073》跑批-6：把算数脚本打成「自己一个文件就能跑」的成品，放 成品/。改了原文件以后重跑一遍就出新成品。

大白话：平台跑卡里的脚本，只认引用的那一个文件。原来四份脚本都去别的文件里拿东西（key_levels.py；回测底座还要 backtest_rules.py），
到了平台上旁边没有那些文件，会直接报错。这个脚本把要用的东西都装进一个文件里。

做法（写死）：
  1. key_levels.py 里只拿用得到的那几个函数（_as_data、_as_params、adjust_for_splits、_clean，以及它们再用到的），
     用语法树按原文一字不改地抄出来，连同 key_levels.py 顶上的 import（都是 Python 自带的）。
  2. 每份原文件里「去找 key_levels / backtest_rules」的那几行（import、sys.path、按路径加载）换成直接用装在同一个文件里的那一份。
     换哪几行是写死的：原文件里那几行变了，这里会直接报错停下，不会悄悄打出一个坏成品。
  3. 每一份原文件的代码原样放进成品，各自一个独立的名字空间（互相不串名字），入口还是 main(data, params)。
  4. 打完检查：成品里不能出现 import key_levels、import backtest_、sys.path、importlib，有就报错。
用法：python3 打成单文件.py            → 生成 成品/backtest.py、成品/calc_returns.py、成品/calc_valuation.py
      python3 打成单文件.py --check    → 另外在一个空目录里把成品和原文件的输出逐字比一遍
"""
import ast, hashlib, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
KL = os.path.join(ROOT, "skills_v2", "xing-ta-master", "scripts", "key_levels.py")
OUT = os.path.join(HERE, "成品")
FORBID = ("import key_levels", "import backtest_", "sys.path", "importlib", "spec_from_file_location")


def _read(p):
    return open(p, encoding="utf-8").read()


# ---------------------------------------------------------------- 1. key_levels 里用得到的那几个函数（按原文抄）
def key_levels_subset(roots):
    src = _read(KL); tree = ast.parse(src)
    defs = {}; order = []; imports = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(ast.get_source_segment(src, node))
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defs[node.name] = node; order.append(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    defs[t.id] = node; order.append(t.id)
    need = set(); todo = list(roots)
    while todo:
        n = todo.pop()
        if n in need or n not in defs:
            continue
        need.add(n)
        for x in ast.walk(defs[n]):
            if isinstance(x, ast.Name) and x.id in defs and x.id not in need:
                todo.append(x.id)
    missing = [r for r in roots if r not in defs]
    if missing:
        raise SystemExit("key_levels.py 里找不到：%s" % missing)
    seen = set(); parts = []
    for n in order:
        if n in need and id(defs[n]) not in seen:
            seen.add(id(defs[n])); parts.append(ast.get_source_segment(src, defs[n]))
    head = '"""从 skills_v2/xing-ta-master/scripts/key_levels.py 原样抄出来的几个取数小函数（打包脚本自动抄，不改写）。"""\n'
    return head + "\n".join(imports) + "\n\n\n" + "\n\n\n".join(parts) + "\n", sorted(need)


def k_names_used(src):
    return sorted(set(re.findall(r"\bK\.([A-Za-z_]\w*)", src)))


# ---------------------------------------------------------------- 2. 换掉「去别的文件里拿」的那几行（写死，对不上就停）
KL_BLOCK = re.compile(
    r"try:\n    import key_levels as K\nexcept (?:ImportError|Exception):\n    sys\.path\.insert\(0, os\.path\.join\(os\.path\.dirname\(os\.path\.abspath\(__file__\)\), "
    r"\"\.\.\", \"\.\.\", \"skills_v2\", \"xing-ta-master\", \"scripts\"\)\)\n    import key_levels as K\n")
RULES_K = re.compile(r"def _k\(\):\n    global _K\n    if _K is None:\n(?:        .*\n)+?    return _K\n")
CORE_R = re.compile(r"def _R\(\):\n    try:\n        import importlib\n        sys\.path\.insert\(0, os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)\n"
                    r"        return importlib\.import_module\(\"backtest_rules\"\)\n    except Exception:\n        return None\n")


def _sub_once(pat, repl, src, what):
    new, n = pat.subn(repl, src)
    if n != 1:
        raise SystemExit("%s：原文件里那几行对不上（找到 %d 处，应该是 1 处），先看看原文件是不是改了。" % (what, n))
    return new


def prep(name, src):
    if name == "backtest_rules":
        return _sub_once(RULES_K, "def _k():\n    return K   # 成品：用同一个文件里装好的 key_levels\n", src, name + " 的 _k()")
    src = _sub_once(KL_BLOCK, "# 成品：K（key_levels 那几个函数）由同一个文件装好，不再去别处找\n", src, name + " 的 import key_levels")
    if name == "backtest_core":
        src = _sub_once(CORE_R, "def _R():\n    return backtest_rules   # 成品：用同一个文件里装好的那一份\n", src, name + " 的 _R()")
    return src


# ---------------------------------------------------------------- 3. 拼成一个文件
TEMPLATE = '''# -*- coding: utf-8 -*-
"""{title}

⚠ 这是打包脚本 probe/算法脚本_1214/打成单文件.py 生成的成品，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑：不用 key_levels.py，也不用别的文件。入口：main(data, params)，和原文件一样。
里面装了：{parts}
原文件指纹（sha256 前 12 位）：{hashes}
"""
import types as _types


def _装(名字, 代码, **注入):
    m = _types.ModuleType(名字)
    m.__dict__.update(注入)
    m.__file__ = __file__
    exec(compile(代码, "成品/" + 名字, "exec"), m.__dict__)
    return m


{blocks}

main = {entry}.main
{extra}

if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {{}}), ensure_ascii=False, indent=1))
'''


def _lit(code):
    """把一段代码放进成品：用 repr 写成字符串，原文一个字不动。"""
    return repr(code)


def build(product, title, mods, entry, extra=""):
    """mods: [(模块名, 原文件路径)]，按依赖顺序。key_levels 子集自动加在最前。"""
    srcs = {n: _read(p) for n, p in mods}
    roots = sorted({x for s in srcs.values() for x in k_names_used(s)} | {"_as_data", "_as_params", "adjust_for_splits", "_clean"})
    kl_code, kl_names = key_levels_subset(roots)
    blocks = ["# ---- key_levels 子集：%s\nkey_levels = _装(\"key_levels\", %s)\nK = key_levels" % ("、".join(kl_names), _lit(kl_code))]
    inject = {"K": "key_levels"}
    for n, p in mods:
        code = prep(n, srcs[n])
        inj = ", ".join("%s=%s" % (k, v) for k, v in inject.items())
        blocks.append("# ---- %s（原文件 %s）\n%s = _装(\"%s\", %s, %s)" % (n, os.path.relpath(p, ROOT), n, n, _lit(code), inj))
        inject[n] = n
    hashes = "；".join("%s %s" % (os.path.relpath(p, ROOT), hashlib.sha256(_read(p).encode("utf-8")).hexdigest()[:12]) for p in [KL] + [p for _, p in mods])
    text = TEMPLATE.format(title=title, parts="key_levels 子集（%s）、%s" % ("、".join(kl_names), "、".join(n for n, _ in mods)),
                           hashes=hashes, blocks="\n\n".join(blocks), entry=entry, extra=extra)
    for f in FORBID:
        # 检查拼好的成品（包括字符串里的代码）
        if f in text:
            raise SystemExit("成品 %s 里还有「%s」，打包没成。" % (product, f))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, product)
    open(path, "w", encoding="utf-8").write(text)
    compile(text, path, "exec")
    return path


PRODUCTS = [
    ("backtest.py", "回测成品 = 回测底座（backtest_core，跑批-6）+ 进场规则（backtest_rules，跑批-5）+ key_levels 取数小函数。",
     [("backtest_rules", os.path.join(HERE, "backtest_rules.py")), ("backtest_core", os.path.join(HERE, "backtest_core.py"))], "backtest_core",
     "rules_main = backtest_rules.main   # 只列信号、不回测时用\nrun = backtest_core.run\n"),
    ("calc_returns.py", "收益算术成品 = calc_returns（跑批-4）+ key_levels 取数小函数。",
     [("calc_returns", os.path.join(HERE, "calc_returns.py"))], "calc_returns", ""),
    ("calc_valuation.py", "估值算术成品 = calc_valuation（跑批-1）+ key_levels 取数小函数。",
     [("calc_valuation", os.path.join(HERE, "calc_valuation.py"))], "calc_valuation", ""),
]


# ---------------------------------------------------------------- 4. 自测：空目录里跑成品，和原文件逐字比
def _cases():
    sys.path.insert(0, os.path.join(HERE, "验算_1073_跑批2"))
    from 共用 import 原始
    cases = []
    for s in ("KO", "NVDA", "XOM", "CELH", "TSLA"):
        d = 原始(s)
        for prm in ({"rule": "海龟"}, {"rule": "康纳斯"}, {"rule": "海龟汤"}, {"rule": "TD"}, {"rule": "欧奈尔"}, {"rule": "温斯坦"}, {"rule": "达瓦斯"},
                    {"rule": "法伯"}, {"rule": "down_streak", "n": 3, "hold_days": 5}, {"rule": "连跌", "rule_args": {"n": 3}, "stop_pct": 8, "target_pct": 15},
                    {"rule": "金叉", "exit_below_ma": 50, "allow_overlap": True}, {"rule": "down_streak", "n": 3, "hold": 5}, {"rule": "乱写"},
                    {"signals": ["2020-03-16", "2021-05-12"], "start": "2020-01-01"}):
            cases.append(("backtest", d, prm))
        for prm in ({"calc": "change", "period": "5y"}, {"calc": "change", "period": "ytd"}, {"calc": "dca", "period": "5y", "amount": 1000},
                    {"calc": "hold", "buy_date": "2020-03-23", "n": 20}, {"calc": "乱写"}):
            cases.append(("calc_returns", d, prm))
    cases.append(("calc_returns", {}, {"calc": "一笔", "entry": 210, "shares": 100, "stop": 200, "target": 240}))
    公司 = {   # 跑批-2《644》验估值用的那 5 家（2021 年报大致的数，只当输入）
        "KO": dict(price=59.21, shares=4340, eps=2.25, revenue=38655, net_income=9771, ebitda=12620, book_value=22999, debt=42761, cash=12625, fcf=11258, dps=1.68, growth_pct=6),
        "NVDA": dict(price=294.11, shares=2535, eps=1.73 * 4, revenue=26914, net_income=9752, ebitda=11351, book_value=26612, debt=10946, cash=21208, fcf=8049, dps=0.16, growth_pct=25),
        "CELH": dict(price=74.59, shares=75, eps=-0.05, revenue=314, net_income=-3, ebitda=10, book_value=219, debt=0, cash=15, fcf=-23, dps=0, growth_pct=60),
        "HON": dict(price=208.51, shares=696, eps=7.91, revenue=34392, net_income=5542, ebitda=8000, book_value=18569, debt=20000, cash=10959, fcf=5182, dps=3.77, growth_pct=7)}
    for f in 公司.values():
        P = dict(f, unit="百万美元", shares_unit="百万股")
        for prm in (dict(P, tool="ratios"), dict(P, tool="dcf"), dict(P, tool="multiples", metric="net_income", low=15, mid=20, high=25)):
            cases.append(("calc_valuation", None, prm))
    segs = [dict(name="航空", metric="ebitda", value=3500, low=12, mid=14, high=16), dict(name="自动化", metric="ebitda", value=2800, low=13, mid=15, high=18, net_debt=3000),
            dict(name="材料", metric="net_income", value=900, low=12, mid=15, high=18)]
    cases.append(("calc_valuation", None, dict(公司["HON"], unit="百万美元", shares_unit="百万股", tool="sotp", segments=segs, corporate_cost=-600)))
    cases.append(("calc_valuation", None, {"tool": "乱写"}))
    return cases


def check():
    import importlib.util
    def load(n):
        sp = importlib.util.spec_from_file_location(n + "_原", os.path.join(HERE, n + ".py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
    orig = {"backtest": load("backtest_core"), "calc_returns": load("calc_returns"), "calc_valuation": load("calc_valuation")}
    tmp = tempfile.mkdtemp(prefix="成品自测_")
    for f in ("backtest.py", "calc_returns.py", "calc_valuation.py"):
        shutil.copy(os.path.join(OUT, f), tmp)
    runner = os.path.join(tmp, "_跑.py")
    open(runner, "w", encoding="utf-8").write(
        "import json, sys, importlib.util\n"
        "sp = importlib.util.spec_from_file_location('p', sys.argv[1]); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)\n"
        "cases = json.load(open(sys.argv[2], encoding='utf-8'))\n"
        "print(json.dumps([json.dumps(m.main(d, p), ensure_ascii=False, sort_keys=True) for d, p in cases], ensure_ascii=False))\n")
    cases = _cases(); bad = 0; total = 0
    for prod in ("backtest", "calc_returns", "calc_valuation"):
        mine = [(d, p) for k, d, p in cases if k == prod]
        cf = os.path.join(tmp, "_cases_%s.json" % prod); json.dump(mine, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
        # -I：不读当前目录、不读环境变量里的路径，旁边真的什么都没有
        r = subprocess.run([sys.executable, "-I", runner, os.path.join(tmp, prod + ".py"), cf], cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            print(prod, "成品跑不起来：", r.stderr[-800:]); bad += len(mine); continue
        got = json.loads(r.stdout)
        for (d, p), g in zip(mine, got):
            want = json.dumps(orig[prod].main(json.loads(json.dumps(d)), dict(p)), ensure_ascii=False, sort_keys=True)
            total += 1
            if g != want:
                bad += 1; print("对不上：", prod, json.dumps(p, ensure_ascii=False)[:120])
        print("%s：%d 组，成品和原文件逐字相同 %d 组" % (prod, len(mine), len(mine) - sum(1 for (d, p), g in zip(mine, got) if g != json.dumps(orig[prod].main(json.loads(json.dumps(d)), dict(p)), ensure_ascii=False, sort_keys=True))))
    print("合计 %d 组，对不上 %d 组；空目录：%s（里面只有三份成品和跑的小脚本）" % (total, bad, tmp))
    return bad


if __name__ == "__main__":
    for prod, title, mods, entry, extra in PRODUCTS:
        p = build(prod, title, mods, entry, extra)
        print("打好了：", os.path.relpath(p, ROOT), "%.0f KB" % (os.path.getsize(p) / 1024))
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
