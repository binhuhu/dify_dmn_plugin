#!/usr/bin/env python3
"""route_table_store 的 op 登记（plugin/dmn_client/store_ops.py，用例 plugin/tests/test_store_ops.py）的成批变异：每条改一处，
必须被杀掉。NOT_APPLIED（改不上）> 0 或有活下来的，退出码 1。

用法：mutate-store-ops.py [--plugin <插件目录>] [--python <解释器>] [--only 1,2] [--out <结果.json>]
引擎照 mutate-save-gate.py：在插件目录的一份临时拷贝里改，不碰原目录。
"""

import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "mutate_save_gate", os.path.join(HERE, "mutate-save-gate.py")
)
ENGINE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ENGINE)

SO = "dmn_client/store_ops.py"
TOOL = "tools/route_table_store.py"
YAML = "tools/route_table_store.yaml"
T = ["tests/test_store_ops.py"]

# (number, what it breaks, file, old, new, tests)
MUTANTS = [
    (1, "工具不收 cases 三个 op（登记漏一组）", SO, "        *GATE_OPS,\n", "", T),
    (
        2,
        "拒的那句话多列一个 0.5.38 以后加的 op",
        SO,
        "    CATALOG,\n    *BUNDLE_OPS,\n)",
        "    CATALOG,\n    *BUNDLE_OPS,\n    V2_VOCABULARY,\n)",
        T,
    ),
    (
        3,
        "拒的那句话少列一个",
        SO,
        "    LEDGER,\n    CATALOG,\n    *BUNDLE_OPS,\n)",
        "    LEDGER,\n    *BUNDLE_OPS,\n)",
        T,
    ),
    (
        4,
        "工具说明漏列 writers",
        YAML,
        "alias_reads, writers, cases",
        "alias_reads, cases",
        T,
    ),
    (
        5,
        "工具说明多列一个不收的 op",
        YAML,
        "reactivate or lifecycle.",
        "reactivate, purge or lifecycle.",
        T,
    ),
    (
        6,
        "工具不照登记判（谁都收）",
        TOOL,
        "        if op not in ENTRY_OPS:\n",
        "        if False:\n",
        T,
    ),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugin", default=os.path.join(HERE, "..", "plugin"))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    only = {int(x) for x in a.only.split(",") if x.strip()}
    ENGINE.MUTANTS, ENGINE.T = MUTANTS, T
    sys.exit(ENGINE.run(os.path.abspath(a.plugin), a.python, only, a.out))


if __name__ == "__main__":
    main()
