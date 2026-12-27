

# ===== 样包：程序写好的答案直接展示（《1642》《1664》，2026-12-27）。接在 key_levels.py 最后，前面一个字不动 =====
_main_before_render = main


def main(data, params):
    """只在「某只股票能不能买」、中文、单只股票、整份答案里没有要模型填的空时，多返回 render_md；其余照旧。"""
    out = _main_before_render(data, params)
    try:
        p = params if isinstance(params, dict) else json.loads(params or "{}")
        need = str(p.get("need") or "buy").lower()
        if need != "buy" or str(p.get("lang") or "zh").lower() != "zh" or p.get("shares") or p.get("cost") or infer_kind(p) != "stock":
            return out
        if not isinstance(out, dict) or out.get("error"):
            return out
        k = next(iter(out), "")
        md = out.get(k)
        if not k.startswith("回答就照这个写") or not isinstance(md, str) or not md.startswith("**"):
            return out
        if _re.search(r"（先联网|（一句话|（补查|None|nan|没算成", md):     # 还有空要模型填，或数不全：不直接展示
            return out
        op = next((v for a, v in out.items() if a.startswith("下次开盘") and isinstance(v, str)), None)
        out["render_md"] = {"v": 1, "lang": "zh", "md": md.strip()}
        out["用户已经看到上面那份（render_md），别重复，也别改数"] = "用户还问了别的，只答那一件，最多两句" + ("；说到开盘时间照这句：" + op if op else "")
    except Exception:
        pass
    return out
