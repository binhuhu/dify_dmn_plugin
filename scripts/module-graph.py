#!/usr/bin/env python3
"""dmn_client 模块依赖图（静态读 import，不导入插件）：每个模块的顶层 import、函数里的 import、环（顶层 / 连函数里的一起算）。
判法与 plugin/tests/test_module_layers.py 同一份代码（从它载入），这个脚本只把图打出来。

用法：python3 -I scripts/module-graph.py [--plugin <插件目录>] [--json]
"""

import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugin", default=os.path.join(HERE, "..", "plugin"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location(
        "module_layers", os.path.join(a.plugin, "tests", "test_module_layers.py")
    )
    ml = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ml)
    _, top, lazy, via = ml.graph(os.path.abspath(a.plugin))
    both = {m: top[m] | lazy[m] for m in top}
    out = {
        "modules": {
            m: {"top": sorted(top[m]), "lazy": sorted(lazy[m])} for m in sorted(top)
        },
        "fan_in": {m: sum(1 for k in top if m in top[k]) for m in sorted(top)},
        "top_level_cycles": [sorted(k) for k in ml.knots(top)],
        "knots": [sorted(k) for k in ml.knots(both)],
        "base_names_via_route_table": via,
    }
    if a.json:
        json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return
    for m, e in out["modules"].items():
        print(
            "%-26s in=%-2d -> %s%s"
            % (
                m,
                out["fan_in"][m],
                ", ".join(e["top"]),
                ("  | 函数里: " + ", ".join(e["lazy"])) if e["lazy"] else "",
            )
        )
    print("顶层环：", out["top_level_cycles"])
    print("结（连函数里的 import）：", [(len(k), k) for k in out["knots"]])


if __name__ == "__main__":
    main()
