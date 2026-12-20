# -*- coding: utf-8 -*-
"""把 probe/卡瘦身_1218/xt-* 试验版换回正式卡名，写到指定目录（默认 probe/卡瘦身_1218/正式版_staging/）。
不碰 skills_v2；要上线时由主-策略把 staging 盖到 skills_v2 再过闸。
做三件事：① 目录名和 name: 换回正式名 ② 正文里的 xt-… 引用换回正式名、去掉「（瘦版试验）」 ③ 不带 references/*_full.md（旧版留底在 git 里），正文里指向它的那一行删掉。"""
import os, re, shutil, sys
SRC = "probe/卡瘦身_1218"
DST = sys.argv[1] if len(sys.argv) > 1 else SRC + "/正式版_staging"
real = sorted(d for d in os.listdir("skills_v2") if os.path.isdir("skills_v2/" + d))
def xt(n): return ("xt-" + n[5:]) if n.startswith("xing-") else ("xt-" + n)
MAP = {xt(n): n for n in real}
have = sorted(d for d in os.listdir(SRC) if d.startswith("xt-") and os.path.isdir(SRC + "/" + d))
miss = [k for k in MAP if k not in have]; extra = [d for d in have if d not in MAP]
assert not miss and not extra, (miss, extra)
keys = sorted(MAP, key=len, reverse=True)
pat = re.compile("|".join(re.escape(k) + r"(?![A-Za-z0-9-])" for k in keys))
def fix(t):
    t = pat.sub(lambda m: MAP[m.group(0)], t)
    t = re.sub(r"（瘦版试验[^）]*）", "", t)
    t = re.sub(r"（瘦版 v[0-9.]+ · [0-9-]+）", "", t)
    t = "\n".join(l for l in t.split("\n") if "_full.md" not in l)
    return t
if os.path.exists(DST): shutil.rmtree(DST)
n = 0
for d in have:
    for root, dirs, files in os.walk(SRC + "/" + d):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            if f.endswith(".pyc") or f.endswith("_full.md"): continue
            p = os.path.join(root, f); rel = os.path.relpath(p, SRC + "/" + d)
            q = os.path.join(DST, MAP[d], rel); os.makedirs(os.path.dirname(q), exist_ok=True)
            if f.endswith((".md", ".py", ".json", ".csv", ".txt", ".yaml", ".yml")):
                try:
                    t = open(p, encoding="utf-8").read()
                    open(q, "w", encoding="utf-8").write(fix(t) if f.endswith(".md") or f.endswith(".py") else t)
                except UnicodeDecodeError:
                    shutil.copy(p, q)
            else:
                shutil.copy(p, q)
            n += 1
left = []
for root, _, files in os.walk(DST):
    for f in files:
        if f.endswith((".md", ".py")):
            t = open(os.path.join(root, f), encoding="utf-8").read()
            if re.search(r"xt-[a-z]", t): left.append(os.path.join(root, f))
print("写了", n, "个文件到", DST, "；还残留 xt- 的文件：", left[:8])
