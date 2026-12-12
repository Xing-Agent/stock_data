"""A 包：《994》进场五样（单笔结果现成，在 probe/工具箱进场_1206/out/），贴个股行情重分。底子 = 同一批的默认等回踩单。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F
主档 = {"E1 突破当天买": "不追过5%", "E2 回踩均线缩量买": "20日线", "E3 缩量回调后放量启动": "放量1.3倍", "E4 口袋支点": "10天", "E5 波动一次比一次小": "最后一段≤10%"}
rows = []
D = {s: F.贴(pd.read_parquet(f"{F.ROOT}/probe/工具箱进场_1206/out/单笔_{s}.parquet"), s) for s in ("一", "二")}
for 工具 in 主档:
    for 档 in sorted(D["一"].loc[D["一"].工具 == 工具, "档"].unique()):
        for 定义 in ("周线30", "日线150", "摆动", "大盘"):
            段们 = {s: (D[s][(D[s].工具 == 工具) & (D[s].档 == 档)], D[s][D[s].工具 == "底子 等回踩"]) for s in D}
            rows += F.报(工具, 档 + ("（主档）" if 档 == 主档[工具] else ""), 段们, 定义, 带分位=(定义 == "周线30" or 档 == 主档[工具]))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "A_进场五样.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "A_进场五样_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.档.str.contains("主档")].to_string())
