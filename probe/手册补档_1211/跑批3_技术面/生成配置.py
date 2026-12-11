"""把要跑的版本写成配置（只写到本目录 配置/，engine/configs 一个字节不动）。"""
import copy, io, os, yaml
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "配置")
def ld(n): return yaml.safe_load(io.open(f"{ROOT}/engine/configs/{n}.yaml", encoding="utf-8"))
def dump(n, c): yaml.safe_dump(c, io.open(os.path.join(D, n + ".yaml"), "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
for n in ("技-10", "技-13", "技-8", "技-13-原著-四重离场"): dump(n, ld(n))          # 原样照抄：对账 + 技-13 原著
t10 = ld("技-10-原著-持仓2至5天离场")
for N in (2, 3, 4, 5):
    c = copy.deepcopy(t10); c["meta"]["name"] = f"技-10_海龟汤_原著离场_持仓{N}天"
    for r in c["exit"]["rules"]:
        if r["type"] == "time_stop": r["params"]["max_holding_days"] = N
    dump(f"技-10-原著-拿{N}天走", c)
print(sorted(os.listdir(D)))
