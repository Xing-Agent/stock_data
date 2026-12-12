# -*- coding: utf-8 -*-
"""《1124》账户模拟第二版（预备-组合 · 2026-12-10）：把 Gemini《1123》给的做法加进去，其余口径和《1122》（账户上限_1209.py）一样。

新加的（每一样都只用前一天收盘以前知道的东西）：
  · 分桶：'一堆' = 所有多单一堆；'三桶' = Gemini 的三个宏观桶，按 SEC 行业码对 GICS 一级板块再归桶（我们自己对的，待核）：
        高弹性科技 = 信息技术、通信服务；防御 = 日常消费、医疗保健、公用事业；其余（能源、工业、原材料、金融、可选消费、房地产）= 周期。
    再加「跨桶合并」：新单和别的桶里的老单子压力相关 ≥ 门槛，就把那笔老单子也算进新单的桶。
    压力相关 = min(1, max(前 60 天相关, 前 250 天相关) + 0.15)（Gemini 的「取大值」写法；VIX 那种写法库里没有 VIX，没跑）。
  · 推保本的单子每笔留「残余风险」（占净值 0.05% / 0.10% / 0.15%）。
  · 全账户上限（所有桶加起来）。
  · 到上限：剩下的额度 ≥ 门槛（0.20% / 0.25% / 0.30%）就减到剩下的额度，不到就不开。
  · 防守期：① 净值从参照高点回撤 ≥ x%，或 ② 最近 10 个交易日里整笔打到硬止损 ≥ k 笔 → 第二天起 c 个交易日不开新单，之后每笔 0.25%，
    直到「净值赚回触发时亏掉的一半」或「连着两笔到过第一目标（平过半）的单子赚钱平仓」才恢复 0.5%。
    恢复那天把参照高点重设为当天净值（不重设的话，回撤还挂在 x% 附近会马上再触发；这一条是我们自己定的）。
  · 闲置现金按 3 个月美债收益率（FRED DGS3MO，只读到 2021-12-31）每天计息，可开可关。
  · 多算两个指标：最差单月、夏普（日收益，减去 3 个月美债）。
"""
import os, csv, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
import importlib.util
_sp = importlib.util.spec_from_file_location("v1", os.path.join(HERE, "账户上限_1209.py")); V1 = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(V1)
费 = V1.费; 段名 = V1.段名

# —— 行业 → 三桶 ——
_ns = {}
exec(open(os.path.join(ROOT, "probe/行业_1120/build_industry.py"), encoding="utf-8").read().split("def main")[0], _ns)
RULES = _ns["RULES"]
def _板块(sic):
    try: s = int(sic)
    except Exception: return None
    for a, b, g in RULES:
        if a <= s <= b: return g
    return None
_sic = {r[0]: r[3] for r in json.load(open(os.path.join(ROOT, "probe/行业_1120/step1.json")))}
桶表 = {"信息技术": 0, "通信服务": 0, "日常消费": 2, "医疗保健": 2, "公用事业": 2}
def 桶(sym):
    g = _板块(_sic.get(sym)); return 桶表.get(g, 1), g


def 备(段):
    P = V1.备(段)
    syms = sorted(P["T"]["票"].unique())
    bk = np.array([桶(s)[0] for s in syms]); P["桶"] = bk[P["tr"]["j"]]
    P["板块缺"] = sum(1 for s in syms if 桶(s)[1] is None)
    r = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/DGS3MO.csv"), parse_dates=["observation_date"])
    r = r[r.observation_date <= "2021-12-31"].set_index("observation_date")["DGS3MO"]
    r = pd.to_numeric(r, errors="coerce").reindex(P["days"]).ffill().fillna(0).to_numpy() / 100 / 252
    P["rf"] = r
    return P


def 跑(P, 分桶="一堆", 桶上限=None, 全上限=None, 残余=0.0, 模式="拒", 最小=0.0025, 合并门槛=None,
      回撤触发=None, 止损触发=None, 冷却天=5, 计息=False, 笔数=None, 种子=0, 风险=0.005, 去掉=None,
      速率=None, 回撤半仓=None, 排序=None, 倍数=None):
    """12-11 加（《1126》）：速率=(天, 最多) 最近几个交易日（含今天）最多新开几笔；回撤半仓=(触发, 恢复) 净值离历史最高回撤 ≥ 触发就每笔 0.25%，收窄到 ≤ 恢复就回到 0.5%（不停单）；
    排序=('高'|'低', 窗) 同一天几笔按前一天收盘时过去「窗」天的涨幅从高到低（或从低到高）排，没数的随机排在后面。"""
    tr = P["tr"]; C = P["C"]; R = P["R"]; days = P["days"]; nd = len(days); d0 = P["d0"]; rf = P["rf"]
    rng = np.random.default_rng(种子)
    by_e = {}; events = {}
    for k in range(P["n"]):
        by_e.setdefault(tr["e"][k], []).append(k)
        if tr["h"][k] >= 0: events.setdefault(tr["h"][k], []).append((k, "半"))
        events.setdefault(tr["f"][k], []).append((k, "终"))
    cash = 1.0; pos = {}; eq = np.full(nd, np.nan); 开日 = []; 半仓 = False
    开 = np.zeros(P["n"], bool); 拦 = np.zeros(P["n"], bool)
    防守 = False; 冷到 = -1; 参照高 = 1.0; 触发净值 = None; 触发亏 = 0.0; 连赢 = 0; 止损日 = []; 触发次 = 0; 防守天 = 0; 投入 = []
    cache = {}
    def rho(i, k, t):
        key = (tr["j"][i], tr["j"][k], t)
        if key in cache: return cache[key]
        out = 0.0
        for w in (60, 250):
            Rw = R[max(0, t - w):t]; x = Rw[:, tr["j"][k]]; y = Rw[:, tr["j"][i]]; m = np.isfinite(x) & np.isfinite(y)
            if w == 60 and m.sum() < 36: out = 1.0; break
            if m.sum() >= w * 0.6: out = max(out, np.corrcoef(x[m], y[m])[0, 1])
        out = min(1.0, out + 0.15) if out < 1.0 else 1.0
        cache[key] = out; return out
    for t in range(d0, nd):
        E0 = eq[t - 1] if t > d0 else 1.0
        if t > d0: 参照高 = max(参照高, E0)
        # —— 防守期判定（前一天收盘）——
        if not 防守:
            hit = (回撤触发 is not None and E0 <= 参照高 * (1 - 回撤触发)) or \
                  (止损触发 is not None and sum(1 for d in 止损日 if d >= t - 10) >= 止损触发)
            if hit:
                防守 = True; 冷到 = t + 冷却天 - 1; 触发净值 = E0; 触发亏 = max(0.0, 参照高 - E0); 连赢 = 0; 触发次 += 1; 止损日 = []
        else:
            if (E0 >= 触发净值 + 0.5 * 触发亏) or 连赢 >= 2:
                防守 = False; 参照高 = E0
        if 防守: 防守天 += 1
        def 风(i, v):
            if v[1] is None: return 0.0           # 当天刚成交的，下面按计划风险算
            if v[2]: return 残余 * E0
            return max(0.0, v[0] * (tr["ep"][i] - v[1]))
        if 回撤半仓 is not None and t > d0:
            dd = 1 - E0 / max(np.nanmax(eq[d0:t]), 1.0)
            if not 半仓 and dd >= 回撤半仓[0]: 半仓 = True; 触发次 += 1
            elif 半仓 and dd <= 回撤半仓[1]: 半仓 = False
        if 半仓: 防守天 += 1
        cand = list(by_e.get(t, [])); rng.shuffle(cand); 当日 = []
        if 排序 is not None and len(cand) > 1:
            w = 排序[1]
            def 涨(k):
                a = C[t - 1, tr["j"][k]]; b = C[t - 1 - w, tr["j"][k]] if t - 1 - w >= 0 else np.nan
                return a / b - 1 if np.isfinite(a) and np.isfinite(b) and b > 0 else np.nan
            v = {k: 涨(k) for k in cand}
            ok = [k for k in cand if np.isfinite(v[k])]; no = [k for k in cand if not np.isfinite(v[k])]
            ok.sort(key=lambda k: v[k], reverse=(排序[0] == "高")); cand = ok + no
        for k in cand:
            if 去掉 is not None and 去掉[k]: 拦[k] = True; continue
            if t <= 冷到: 拦[k] = True; continue
            if 速率 is not None and sum(1 for d in 开日 if d > t - 速率[0]) >= 速率[1]: 拦[k] = True; continue
            rk = (风险 / 2 if (防守 or 半仓) else 风险) * (倍数[k] if 倍数 is not None else 1.0)   # 12-12 加：倍数 = 每笔单子的下注倍数（《1129》按机会分档）
            a = tr["atr"][k]
            if not np.isfinite(a) or a <= 0: a = tr["ep"][k] - tr["sp"][k]
            sh = rk * E0 / (0.8 * a); plan = rk * E0
            if 笔数 is not None and len(pos) >= 笔数: 拦[k] = True; continue
            room = np.inf
            if 桶上限 is not None:
                def 同桶(i):
                    if 分桶 == "一堆" or P["桶"][i] == P["桶"][k]: return True
                    return 合并门槛 is not None and rho(i, k, t) >= 合并门槛
                heat = sum(风(i, v) for i, v in pos.items() if 同桶(i)) + sum(p for i, p in 当日 if 同桶(i))
                room = min(room, 桶上限 * E0 - heat)
            if 全上限 is not None:
                heat_all = sum(风(i, v) for i, v in pos.items()) + sum(p for _, p in 当日)
                room = min(room, 全上限 * E0 - heat_all)
            if room < plan - 1e-12:
                if 模式 == "减" and room >= 最小 * E0:
                    sh *= room / plan; plan = room
                else:
                    拦[k] = True; continue
            sh = min(sh, 0.20 * E0 / tr["ep"][k])
            cost = sh * tr["ep"][k] * (1 + 费)
            if cost > cash:
                if cash <= 0.01 * E0: 拦[k] = True; continue
                sh = cash / (tr["ep"][k] * (1 + 费)); cost = cash
            cash -= cost; pos[k] = [sh, None, False]; 开[k] = True; 当日.append((k, plan)); 开日.append(t)
        for k, _ in 当日: pos[k][1] = tr["sp"][k]
        for k, typ in events.get(t, []):
            if k not in pos: continue
            v = pos[k]
            if typ == "半" and not v[2]:
                q = v[0] / 2; cash += q * tr["hp"][k] * (1 - 费); v[0] -= q; v[2] = True; v[1] = tr["ep"][k]
            elif typ == "终":
                cash += v[0] * tr["fp"][k] * (1 - 费); 半过 = v[2]; del pos[k]
                if tr["止损走"][k] and tr["R"][k] < 0: 止损日.append(t)
                if 防守:
                    连赢 = 连赢 + 1 if (半过 and tr["R"][k] > 0) else 0
        if 计息 and cash > 0: cash *= (1 + rf[t])
        mv = sum(v[0] * C[t, tr["j"][k]] for k, v in pos.items() if np.isfinite(C[t, tr["j"][k]]))
        eq[t] = cash + mv; 投入.append(mv / eq[t] if eq[t] > 0 else 0)
    return eq[d0:], 开, 拦, dict(触发次=触发次, 防守天占比=防守天 / (nd - d0), 平均投入=float(np.mean(投入)))


def 指标(eq, P, 开):
    x = V1.指标(eq, P, 开, None)
    days = P["days"][P["d0"]:].to_numpy(); s = pd.Series(eq, index=days)
    m = s.resample("ME").last(); mr = m.pct_change(); mr.iloc[0] = m.iloc[0] / 1.0 - 1
    r = s.pct_change().dropna().to_numpy(); rf = P["rf"][P["d0"] + 1:P["d0"] + 1 + len(r)]
    x.update(最差单月=mr.min(), 夏普=(r - rf).mean() / (r - rf).std() * np.sqrt(252))
    return x
