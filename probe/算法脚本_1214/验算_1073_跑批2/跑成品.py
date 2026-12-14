import json, sys, importlib.util, os
D = sys.argv[1]; cases = json.load(open(sys.argv[2])); out = []
mods = {}
for n in ("backtest", "calc_returns", "calc_valuation"):
    sp = importlib.util.spec_from_file_location(n, os.path.join(D, n + ".py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); mods[n] = m
for mod, data, p in cases: out.append(json.dumps(mods[mod].main(data, p), ensure_ascii=False, sort_keys=True))
json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False)
