"""运行时挂钩（engine/ 一个字节不改，做法同《786》的 VCP 不偷看）：
① engine/ops_exits_1029.py 早写好了技-10、技-13 原著离场的算子，但它只挂在旧执行器 engine.chain 上；
   手册跑的是 engine_v2.chain，所以「认不出」。这里把同一套算子也挂到 engine_v2.chain 上。
② 技-8 原著「3~5 天不启动就走」：引擎的时间止损不看赚没赚，所以在本进程里给离场判断加一条：
   进场后第 N 个交易日收盘 ≤ 买入价 → 当天收盘定、次日开盘走（和引擎所有离场同一个成交口径）。"""
import re, sys
import numpy as np

def install():
    from engine import ops_exits_1029 as X
    from engine_v2 import chain as V2
    X.install()                                   # 认算子、认配置类型、换 matrices.exit_signal_matrix
    if getattr(V2, "_跑批3挂过", False): return
    orig = V2._one_stop
    def _one_stop(m, j, i, entry_px, spec):
        if (spec or {}).get("type") in X._STOP_TYPES:
            saved = X._orig_one_stop; X._orig_one_stop = orig
            try: return X._one_stop(m, j, i, entry_px, spec)
            finally: X._orig_one_stop = saved
        return orig(m, j, i, entry_px, spec)
    V2._one_stop = _one_stop; V2._跑批3挂过 = True

class _不启动:
    """包住 m.exit_sig：引擎在离场判断里取 m.exit_sig[i, j] 时，顺手看这一笔是不是第 N 天还没涨过买入价。
    这一笔的买入价、买入日从引擎自己的持仓记录（调用处的 p）里拿 —— 只用当天收盘及以前的数。"""
    def __init__(self, base, close, N):
        self.base, self.close, self.N, self.触发 = base, close, N, 0
        self.shape, self.dtype = base.shape, base.dtype
    def __getitem__(self, key):
        v = bool(self.base[key])
        if v or not (isinstance(key, tuple) and len(key) == 2): return v
        i, j = key; p = sys._getframe(1).f_locals.get("p")
        if isinstance(p, dict) and "entry_i" in p and i - p["entry_i"] == self.N:
            c = self.close[i, j]
            if np.isfinite(c) and c <= p["entry"]: self.触发 += 1; return True
        return False

def 改矩阵(m, 名):
    g = re.match(r"技-8(?:-横3周)?-原著-(\d)天不启动就走", 名)
    if g: m.exit_sig = _不启动(np.asarray(m.exit_sig), np.asarray(m.close), int(g.group(1)))
    return m
