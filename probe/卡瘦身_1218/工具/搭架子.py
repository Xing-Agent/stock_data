# -*- coding: utf-8 -*-
"""给手写瘦版卡搭目录：原卡 references/scripts/templates 原样带过来，原 SKILL.md 留底为 references/<新名>_full.md。
用法：python3 搭架子.py <skills_v2/原卡目录> <新名> ；新 SKILL.md 由人另写。"""
import os, shutil, sys
src, new = sys.argv[1].rstrip("/"), sys.argv[2]
d = "probe/卡瘦身_1218/" + new
keep = open(d + "/SKILL.md", encoding="utf-8").read() if os.path.exists(d + "/SKILL.md") else None
if os.path.exists(d): shutil.rmtree(d)
os.makedirs(d)
for sub in ("references", "scripts", "templates"):
    if os.path.isdir(src + "/" + sub): shutil.copytree(src + "/" + sub, d + "/" + sub, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
os.makedirs(d + "/references", exist_ok=True)
shutil.copy(src + "/SKILL.md", d + "/references/%s_full.md" % new)
if keep: open(d + "/SKILL.md", "w", encoding="utf-8").write(keep)
print(d)
