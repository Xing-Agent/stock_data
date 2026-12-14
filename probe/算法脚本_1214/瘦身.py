# -*- coding: utf-8 -*-
"""把单文件成品瘦身：① 去掉从 main 出发用不到的函数和表（成品里整份带着 key_levels，其实只用到几个函数）；
② 去掉注释、文档串、空行。逻辑和输出的字一个不动；瘦完必须拿逐字比的检查过一遍才算数。
用法：python3 瘦身.py 源文件 目标文件 [入口名，默认 main，可逗号分隔多个]"""
import ast, sys


def _names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}


def _strs(node):
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier()}


def slim(src, roots=("main",)):
    t = ast.parse(src)
    removable = {}          # 名字 -> 语句（没有装饰器的函数 / 类，或者只给一个名字赋值、右边没有调用的语句）
    keep = []
    for st in t.body:
        if isinstance(st, (ast.FunctionDef, ast.ClassDef)) and not st.decorator_list:
            removable.setdefault(st.name, []).append(st)
        elif isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) and not any(isinstance(n, ast.Call) for n in ast.walk(st.value)):
            removable.setdefault(st.targets[0].id, []).append(st)
        else:
            keep.append(st)
    used = set(roots)
    for st in keep:
        used |= _names(st) | _strs(st)
    done = set()
    while True:
        new = [n for n in used if n in removable and n not in done]
        if not new:
            break
        for n in new:
            done.add(n)
            for st in removable[n]:
                used |= _names(st) | _strs(st)      # 字符串里像名字的也算用到（globals()[...] 这种查法）
    t.body = [st for st in t.body if st in keep or any(st in removable[n] for n in done)]
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str):
                n.body = b[1:] or [ast.Pass()]
    return "# -*- coding: utf-8 -*-\n" + ast.unparse(t) + "\n", sorted(set(removable) - done)


if __name__ == "__main__":
    s = open(sys.argv[1], encoding="utf-8").read()
    o, dropped = slim(s, tuple((sys.argv[3] if len(sys.argv) > 3 else "main").split(",")))
    open(sys.argv[2], "w", encoding="utf-8").write(o)
    print("%s: %d → %d 字节，去掉 %d 个用不到的名字" % (sys.argv[1].split("/")[-1], len(s.encode()), len(o.encode()), len(dropped)))
