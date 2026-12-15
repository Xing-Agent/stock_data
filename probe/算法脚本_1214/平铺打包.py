# -*- coding: utf-8 -*-
"""跑批-6（主-策略 12-14 21:30 那条）：出「平铺版」单文件成品——不用 exec / compile / types.ModuleType，代码直接平铺在一个文件里。
技术那边要是说沙箱不许 exec，就换这一版。改了原文件以后重跑本脚本就出新成品。

大白话：几份原文件拼进一个文件，最怕的是「名字撞车」（好几份都有叫 r2、_d、main 的函数，后来的会把前面的盖掉）。
这里的做法是：每份原文件里自己定义的顶层名字，统一加上这份文件的前缀（比如 key_levels 的 swings 变成 kl_swings），
文件里用到它的地方跟着一起改；别的什么都不动（注释、空行、字符串原样保留）。改名靠 Python 自带的分词器逐个找名字，
「点后面的名字」（属性）和「括号里 名字=」（关键字参数）不改。改完以后在空目录里和原文件逐字比，对不上就是没打成。

  · 原来去别处拿 key_levels 的地方（K.xxx），改成同一个文件里的一个「K」盒子，盒子里放 key_levels 的全部函数（改过名的那份）。
  · 回测底座找 backtest_rules 的地方，改成同一个文件里的「backtest_rules」盒子。
  · tool_calc 原来按文件名去同目录找 tools_*.py 并进来；平铺版里这些文件已经在同一个文件里了，改成文件末尾把它们的 TOOLS_EXT
    按原来一样的顺序（文件名排序）、原来一样的规矩（同代号先到先得）并进 TOOLS。
  · tools_entry_add 原来 from tool_calc import r2 等几个小函数，平铺版里直接指向 tool_calc 那份（和原来被 tool_calc 加载时用的是同一份）。
  · 每份原文件末尾的 if __name__ == "__main__" 那段去掉，成品自己有一个。
  · 打完检查：成品里不能出现 exec( / compile( / ModuleType / import key_levels / import backtest_ / sys.path / importlib。

用法：python3 平铺打包.py            → 出 probe/算法脚本_1214/成品_平铺/ 四份 + probe/工具算_1213/成品/tool_calc.py
      python3 平铺打包.py --check    → 再在空目录里和原文件逐字比
"""
import ast, glob, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
KL = os.path.join(ROOT, "skills_v2", "xing-ta-master", "scripts", "key_levels.py")
TOOLS_DIR = os.path.join(ROOT, "probe", "工具算_1213")
FORBID = ("exec(", "compile(", "ModuleType", "import key_levels", "import backtest_", "sys.path", "importlib", "spec_from_file_location")


def _read(p):
    return open(p, encoding="utf-8").read()


def _sha(p):
    return hashlib.sha256(_read(p).encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------- 顶层名字
def top_names(tree):
    """这份文件自己在顶层定义的名字（函数、类、赋值），不含 import 进来的模块名。"""
    out = []
    def add(n):
        if n not in out and not (n.startswith("__") and n.endswith("__")):
            out.append(n)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for tg in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                for x in ast.walk(tg):
                    if isinstance(x, ast.Name):
                        add(x.id)
    return out


def import_names(tree):
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names: out.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for a in node.names: out.add(a.asname or a.name)
    return out


# ---------------------------------------------------------------- 删掉几段（按行号），其余原样
def drop_nodes(src, tree, pred, repl=None):
    """把满足 pred 的顶层语句整段换成 repl(node)（默认删掉）。只动那几行，别的原样。"""
    lines = src.splitlines(keepends=True); cuts = []
    for node in tree.body:
        if pred(node):
            cuts.append((node.lineno - 1, node.end_lineno, repl(node) if repl else ""))
    for a, b, r in sorted(cuts, reverse=True):
        lines[a:b] = [r]
    return "".join(lines), len(cuts)


def is_main_guard(n):
    return isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name) and n.test.left.id == "__name__"


def is_kl_import(n):
    return isinstance(n, ast.Try) and any(isinstance(x, ast.Import) and any(a.name == "key_levels" for a in x.names) for x in n.body)


def is_toolcalc_import(n):
    return isinstance(n, ast.Try) and any(isinstance(x, ast.ImportFrom) and x.module == "tool_calc" for x in n.body)


def is_call(n, fname):
    return isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) and n.value.func.id == fname


def replace_def(src, tree, fname, new_src):
    s, n = drop_nodes(src, tree, lambda x: isinstance(x, ast.FunctionDef) and x.name == fname, lambda x: new_src)
    if n != 1:
        raise SystemExit("找不到函数 %s（找到 %d 个），原文件是不是改了？" % (fname, n))
    return s


# ---------------------------------------------------------------- 改名（分词器逐个找，只改名字，别的原样）
def rename(src, mapping):
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    edits = []; depth = 0
    sig = [t for t in toks if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT)]
    for k, t in enumerate(sig):
        if t.type == tokenize.OP and t.string in "([{":
            depth += 1
        elif t.type == tokenize.OP and t.string in ")]}":
            depth -= 1
        if t.type != tokenize.NAME or t.string not in mapping:
            continue
        prev = sig[k - 1] if k else None; nxt = sig[k + 1] if k + 1 < len(sig) else None
        if prev is not None and prev.type == tokenize.OP and prev.string == ".":
            continue                                    # 属性名：obj.name
        if nxt is not None and nxt.type == tokenize.OP and nxt.string == "=" and depth > 0 and not (prev is not None and prev.string in ("[",)):
            # 括号里「名字=」是关键字参数 / 默认参数，不改（已查过：这几份文件里没有参数名和顶层名字撞的）
            continue
        edits.append((t.start, t.end, mapping[t.string]))
    lines = src.splitlines(keepends=True)
    for (r1, c1), (r2, c2), new in sorted(edits, reverse=True):
        assert r1 == r2
        ln = lines[r1 - 1]; lines[r1 - 1] = ln[:c1] + new + ln[c2:]
    return "".join(lines)


# ---------------------------------------------------------------- 一份原文件 → 平铺好的一段
class Mod:
    def __init__(self, name, path, prefix):
        self.name, self.path, self.prefix = name, path, prefix
        self.src = _read(path)

    def build(self, extra_map=None, special=None):
        src = self.src; tree = ast.parse(src)
        src, _ = drop_nodes(src, tree, is_main_guard); tree = ast.parse(src)
        if special:
            src = special(src); tree = ast.parse(src)
        names = top_names(tree)
        clash = import_names(tree) & set(names)
        if clash:
            raise SystemExit("%s：顶层名字和 import 的名字撞了：%s" % (self.name, clash))
        self.names = names
        self.map = {n: self.prefix + n for n in names}
        if extra_map:
            self.map.update(extra_map)
        return rename(src, self.map)


def box(var, mod):
    """一个「盒子」：box.原名 = 改过名的那个。给 K.xxx、backtest_rules.xxx、ctx["K"].xxx 这种写法用。"""
    lines = ["%s = _盒子()" % var]
    for n in mod.names:
        lines.append("%s.%s = %s" % (var, n, mod.map[n]))
    return "\n".join(lines) + "\n"


HEAD = '''# -*- coding: utf-8 -*-
"""{title}

⚠ 平铺版：由 probe/算法脚本_1214/平铺打包.py 生成，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑，不用 exec / compile，不去别处找文件。入口：main(data, params)，和原文件一样。
做法：各份原文件的代码原样平铺在下面，只是每份自己定义的顶层名字加了前缀（{prefixes}），免得互相盖掉。
原文件指纹（sha256 前 12 位）：{hashes}
"""


class _盒子:
    """放一组函数的空盒子（代替原来的 import 模块）。"""
    pass

'''

TAIL = '''

if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
'''


def sec(title, body):
    return "\n\n# " + "=" * 70 + "\n# " + title + "\n# " + "=" * 70 + "\n" + body


def write(path, title, mods, parts):
    text = HEAD.format(title=title, prefixes="、".join("%s → %s" % (m.name, m.prefix) for m in mods),
                       hashes="；".join("%s %s" % (os.path.relpath(m.path, ROOT), _sha(m.path)) for m in mods)) + "".join(parts) + TAIL
    for f in FORBID:
        if f in text:
            raise SystemExit("成品 %s 里还有「%s」，没打成。" % (path, f))
    ast.parse(text)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)
    return path


def _sub1(pat, repl, src, what):
    new, n = re.subn(pat, repl, src)
    if n != 1:
        raise SystemExit("%s：对不上（找到 %d 处）" % (what, n))
    return new


# ---------------------------------------------------------------- 三份算数成品
def kl_mod():
    m = Mod("key_levels", KL, "kl_"); body = m.build()
    return m, sec("key_levels（原文件全部，改了名）", body) + "\n" + box("K", m)


def build_calc():
    out = os.path.join(HERE, "成品_平铺"); paths = []
    km, kpart = kl_mod()
    # 回测：key_levels + backtest_rules + backtest_core
    rm = Mod("backtest_rules", os.path.join(HERE, "backtest_rules.py"), "rules_")
    rbody = rm.build(special=lambda s: replace_def(s, ast.parse(s), "_k", "def _k():\n    return K   # 平铺版：用同一个文件里的 K 盒子\n"))
    cm = Mod("backtest_core", os.path.join(HERE, "backtest_core.py"), "core_")
    def core_special(s):
        s, n = drop_nodes(s, ast.parse(s), is_kl_import, lambda x: "# 平铺版：K 由同一个文件里的盒子提供\n")
        if n != 1: raise SystemExit("backtest_core：找不到 import key_levels 那段")
        return replace_def(s, ast.parse(s), "_R", "def _R():\n    return backtest_rules   # 平铺版：用同一个文件里的盒子\n")
    cbody = cm.build(special=core_special)
    parts = [kpart, sec("backtest_rules（跑批-5）", rbody), "\n" + box("backtest_rules", rm), sec("backtest_core（跑批-6）", cbody),
             "\n\nmain = core_main\nrun = core_run\nrules_main = rules_main   # 只列信号、不回测时用\n"]
    paths.append(write(os.path.join(out, "backtest.py"), "回测成品（平铺版）= 回测底座 backtest_core + 进场规则 backtest_rules + key_levels。", [km, rm, cm], parts))
    for name, pre, title in (("calc_returns", "cr_", "收益算术成品（平铺版）= calc_returns + key_levels。"),
                             ("calc_valuation", "cv_", "估值算术成品（平铺版）= calc_valuation + key_levels。"),
                             ("calc_personal", "cp_", "个人算数成品（平铺版，V3 小星用）= calc_personal + key_levels。")):
        m = Mod(name, os.path.join(HERE, name + ".py"), pre)
        def sp(s, nm=name):
            s, n = drop_nodes(s, ast.parse(s), is_kl_import, lambda x: "# 平铺版：K 由同一个文件里的盒子提供\n")
            if n != 1: raise SystemExit(nm + "：找不到 import key_levels 那段")
            return s
        body = m.build(special=sp)
        paths.append(write(os.path.join(out, name + ".py"), title, [km, m], [kpart, sec(name, body), "\n\nmain = %smain\n" % pre]))
    return paths


# ---------------------------------------------------------------- 78 样工具成品
def build_tools():
    km, kpart = kl_mod()
    tc = Mod("tool_calc", os.path.join(TOOLS_DIR, "tool_calc.py"), "tc_")
    def tc_special(s):
        s, n = drop_nodes(s, ast.parse(s), is_kl_import, lambda x: "# 平铺版：K 由同一个文件里的盒子提供\n")
        if n != 1: raise SystemExit("tool_calc：找不到 import key_levels 那段")
        s, n = drop_nodes(s, ast.parse(s), lambda x: is_call(x, "_load_ext"), lambda x: "# 平铺版：_load_ext() 挪到文件末尾（各 tools_*.py 都摆好以后再并）\n")
        if n != 1: raise SystemExit("tool_calc：找不到 _load_ext() 那一行")
        return replace_def(s, ast.parse(s), "_load_ext", "def _load_ext():\n    pass   # 平铺版：各 tools_*.py 已经在同一个文件里，见文件末尾那几行\n")
    tcbody = tc.build(special=tc_special)
    ext = sorted(glob.glob(os.path.join(TOOLS_DIR, "tools_*.py")))       # 和原来 _load_ext 一样：按文件名排序
    mods = []; parts = [kpart, sec("tool_calc（主-策略）", tcbody)]
    for k, path in enumerate(ext):
        nm = os.path.basename(path)[:-3]; pre = "t%d_" % (k + 1)
        m = Mod(nm, path, pre)
        def sp(s, nm=nm):
            t = ast.parse(s)
            s, n = drop_nodes(s, t, is_kl_import, lambda x: "# 平铺版：K 由同一个文件里的盒子提供\n")
            t = ast.parse(s)
            def tcimp(node):   # from tool_calc import a, b → a = tc_a; b = tc_b（原来被 tool_calc 加载时拿到的就是 tool_calc 那份）
                imp = [x for x in node.body if isinstance(x, ast.ImportFrom) and x.module == "tool_calc"][0]
                return "".join("%s = tc_%s   # 平铺版：原来 from tool_calc import %s\n" % (a.asname or a.name, a.name, a.name) for a in imp.names)
            s, _ = drop_nodes(s, t, is_toolcalc_import, tcimp)
            return s
        body = m.build(special=sp)
        mods.append(m); parts.append(sec("%s（%s）" % (nm, os.path.relpath(path, ROOT)), body))
    # 末尾：照原来 _load_ext 的规矩并进来
    merge = ["\n\n# ---- 平铺版的 _load_ext：按文件名顺序，把各 tools_*.py 的 TOOLS_EXT 并进 TOOLS（同代号先到先得，和原来一样）"]
    for m in mods:
        if "TOOLS_EXT" in m.map:
            merge.append("for _k, _v in %s.items():\n    if _k not in tc_TOOLS:\n        tc_TOOLS[_k] = _v" % m.map["TOOLS_EXT"])
    merge.append("\nmain = tc_main\nTOOLS = tc_TOOLS\n")
    parts.append("\n".join(merge))
    return [write(os.path.join(TOOLS_DIR, "成品", "tool_calc.py"), "技术面工具成品（平铺版）= tool_calc + %d 份 tools_*.py + key_levels。" % len(mods),
                  [km, tc] + mods, parts)]


# ---------------------------------------------------------------- 空目录逐字比
_RUNNER = ("import json, sys, importlib.util\n"
           "sp = importlib.util.spec_from_file_location('p', sys.argv[1]); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)\n"
           "cases = json.load(open(sys.argv[2], encoding='utf-8'))\n"
           "print(json.dumps([json.dumps(m.main(d, p), ensure_ascii=False, sort_keys=True) for d, p in cases], ensure_ascii=False))\n")


def _cmp(product, orig_main, cases, tmp):
    shutil.copy(product, tmp)
    runner = os.path.join(tmp, "_跑.py")
    if not os.path.exists(runner):
        open(runner, "w", encoding="utf-8").write(_RUNNER)
    cf = os.path.join(tmp, "_cases_%s.json" % os.path.basename(product)[:-3]); json.dump(cases, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run([sys.executable, "-I", runner, os.path.join(tmp, os.path.basename(product)), cf], cwd=tmp, capture_output=True, text=True)
    if r.returncode:
        print(os.path.basename(product), "成品跑不起来：", r.stderr[-1500:]); return len(cases), len(cases), 0
    got = json.loads(r.stdout); bad = 0; err = 0
    for (d, p), g in zip(cases, got):
        want = json.dumps(orig_main(json.loads(json.dumps(d)), dict(p)), ensure_ascii=False, sort_keys=True)
        if g != want:
            bad += 1
            if bad <= 5: print("  对不上：", json.dumps(p, ensure_ascii=False)[:160])
        err += '"error"' in g[:12] or g.startswith('{"error"')
    return len(cases), bad, err


def _load(path, name):
    import importlib.util as U
    sp = U.spec_from_file_location(name, path); m = U.module_from_spec(sp); sp.loader.exec_module(m); return m


def check():
    tmp = tempfile.mkdtemp(prefix="平铺自测_"); total = bad_all = 0
    sys.path.insert(0, HERE)
    import 打成单文件 as P1
    cases = P1._cases()
    orig = {"backtest": _load(os.path.join(HERE, "backtest_core.py"), "bc_o").main,
            "calc_returns": _load(os.path.join(HERE, "calc_returns.py"), "cr_o").main,
            "calc_valuation": _load(os.path.join(HERE, "calc_valuation.py"), "cv_o").main,
            "calc_personal": _load(os.path.join(HERE, "calc_personal.py"), "cp_o").main}
    cases = cases + personal_cases()
    for prod in ("backtest", "calc_returns", "calc_valuation", "calc_personal"):
        mine = [(d, p) for k, d, p in cases if k == prod]
        n, b, e = _cmp(os.path.join(HERE, "成品_平铺", prod + ".py"), orig[prod], mine, tmp)
        print("%s（平铺版）：%d 组，逐字相同 %d 组（其中报错的 %d 组也和原文件报得一样）" % (prod, n, n - b, e)); total += n; bad_all += b
    # 工具：78 样 × 真票 / 假数据 × 没拿着 / 拿着
    sys.path.insert(0, TOOLS_DIR)
    import importlib.util as U   # 原来正常 import tool_calc 时，tools_entry_add 拿到的是 tool_calc 自己那份小函数；这里照那样加载
    sp = U.spec_from_file_location("tool_calc", os.path.join(TOOLS_DIR, "tool_calc.py")); T = U.module_from_spec(sp)
    sys.modules["tool_calc"] = T; sp.loader.exec_module(T)
    tcases = tool_cases(T)
    n, b, e = _cmp(os.path.join(TOOLS_DIR, "成品", "tool_calc.py"), T.main, tcases, tmp)
    print("tool_calc（平铺版，%d 样工具）：%d 组，逐字相同 %d 组（其中报错的 %d 组也和原文件报得一样）" % (len(T.TOOLS), n, n - b, e)); total += n; bad_all += b
    print("合计 %d 组，对不上 %d 组；空目录：%s" % (total, bad_all, tmp))
    return bad_all


def personal_cases():
    import gzip
    def load(sym):
        d = sorted([r for r in json.load(gzip.open(os.path.join(ROOT, "market_ext_1105", sym, "daily.json.gz"), "rt"))["data"] if r.get("close") and r["date"][:10] <= "2021-12-31"], key=lambda r: r["date"])
        return {"bars": [{"date": r["date"][:10], "open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "volume": r["volume"]} for r in d],
                "actions": [{"action_type": "split", "effective_date": r["date"][:10], "split_coefficient": float(r["split_coefficient"])} for r in d if float(r.get("split_coefficient") or 1) != 1]}
    data = {"NVDA": load("NVDA"), "TSLA": load("TSLA"), "KO": load("KO")}
    PR = [{"symbol": "NVDA", "shares": 50, "cost": 200, "sector": "半导体"}, {"symbol": "TSLA", "shares": 20, "cost": 700, "sector": "汽车"}, {"symbol": "KO", "shares": 100, "cost": 55}]
    P2 = [{"symbol": "AAA", "shares": 100, "cost": 50, "price": 100, "sector": "科技"}, {"symbol": "BBB", "shares": 200, "cost": 20, "price": 30, "sector": "科技"}, {"symbol": "CCC", "shares": 50, "cost": 80, "price": 40}]
    out = []
    for d, pos in ((data, PR), ({}, P2)):
        for prm in ({"calc": "concentration"}, {"calc": "scenario", "move_pct": -25}, {"calc": "scenario", "move_pct": 10, "symbol": pos[0]["symbol"]},
                    {"calc": "size", "symbol": pos[2]["symbol"], "risk_pct": 1, "max_single_pct": 20, "entry": 60, "stop": 55},
                    {"calc": "size", "symbol": pos[0]["symbol"], "risk_pct": 0.5, "max_single_pct": 30},
                    {"calc": "over_limit", "max_single_pct": 25, "max_sector_pct": 40}, {"calc": "乱写"}, {"calc": "concentration", "positons": pos}):
            out.append(("calc_personal", d, dict(prm, positions=pos, cash=5000) if "positons" not in prm else prm))
    out.append(("calc_personal", data, {"calc": "size", "symbol": "KO", "account_value": 50000, "risk_pct": 1, "max_single_pct": 20}))
    return out


def tool_cases(T):
    import gzip, csv, random, datetime
    def load(sym, asof="2021-12-31"):
        p = os.path.join(ROOT, "market_ext_1105", sym, "daily.json.gz")
        d = sorted([r for r in json.load(gzip.open(p, "rt"))["data"] if r.get("close") and r["date"][:10] <= asof], key=lambda r: r["date"])
        acts = [{"action_type": "split", "effective_date": r["date"][:10], "split_coefficient": float(r["split_coefficient"])} for r in d if float(r.get("split_coefficient") or 1) != 1]
        return [{"date": r["date"][:10], "open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "volume": r["volume"]} for r in d], acts
    spy = [{"date": r["date"], "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close_adj"]), "volume": float(r["volume"])}
           for r in csv.DictReader(open(os.path.join(ROOT, "market_ext_1105", "指数ETF长历史_1120", "SPY_日线.csv"))) if r["date"] <= "2021-12-31"]
    rnd = random.Random(7); px = 50.0; fake = []; d0 = datetime.date(2019, 1, 1)
    for i in range(320):
        o = px * (1 + rnd.gauss(0, 0.01)); c = o * (1 + rnd.gauss(0.0005, 0.02))
        fake.append({"date": str(d0 + datetime.timedelta(days=i)), "open": o, "high": max(o, c) * 1.01, "low": min(o, c) * 0.99, "close": c, "volume": 1000000 + i}); px = c
    cases = []
    sets = []
    for sym, asof, held in (("NVDA", "2021-11-22", {"entry_date": "2021-10-13", "entry": 211.0, "stop": 212.0, "first_stop": 196.0, "shares": 300, "earnings_date": "2021-11-17"}),
                            ("CROX", "2021-06-15", {"entry_date": "2021-04-27", "entry": 95.0, "stop": 96.0, "shares": 150, "earnings_date": "2021-07-29", "timing": "before_open"}),
                            ("CELH", "2021-12-31", {"entry_date": "2021-10-01", "entry": 74.0, "shares": 100})):
        bars, acts = load(sym, asof)
        sets.append(({"market": {"bars": bars, "actions": acts}, "index": {"bars": spy}}, asof, held))
    sets.append(({"market": {"bars": fake}}, None, {"entry_date": fake[-30]["date"], "entry": fake[-30]["close"], "shares": 200}))
    for data, asof, held in sets:
        for key in T.TOOLS:
            for h in (False, True):
                prm = {"tool": key, "capital": 50000}
                if asof: prm["as_of"] = asof
                if h: prm.update(held)
                cases.append((data, prm))
    cases.append((sets[0][0], {"tool": "list"}))
    cases.append((sets[0][0], {"tool": "乱写的工具"}))
    return cases


if __name__ == "__main__":
    for p in build_calc() + build_tools():
        print("打好了：", os.path.relpath(p, ROOT), "%.0f KB" % (os.path.getsize(p) / 1024))
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
