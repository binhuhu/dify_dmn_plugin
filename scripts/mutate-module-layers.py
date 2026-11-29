#!/usr/bin/env python3
"""模块分层闸（plugin/tests/test_module_layers.py）的成批变异：每条往源码里加一处坏依赖，跑分层闸，必须被杀掉。NOT_APPLIED
（改不上）> 0 或有活下来的，退出码 1。

用法：mutate-module-layers.py [--plugin <插件目录>] [--python <解释器>] [--only 1,2] [--out <结果.json>]
引擎照 mutate-save-gate.py：在插件目录的一份临时拷贝里改，不碰原目录。分层闸只静态读源码，不导入插件，所以这些变异不会因为
导入出错被「误杀」：杀掉它的只能是闸本身。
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

CORE = "dmn_client/core.py"
SET = "dmn_client/settings.py"
SB = "dmn_client/stored_batch.py"
SC = "dmn_client/storage_care.py"
CAT = "dmn_client/catalog.py"
SI = "dmn_client/solution_invoke.py"
T = ["tests/test_module_layers.py"]

SET_IMPORT = "from dmn_client.core import _need\n"
SB_IMPORT = "from dmn_client.core import RouteTableError, _need\n"
NEED_COPY = (
    '\n\ndef _need(ok, code, message, path=""):\n    if not ok:\n'
    "        raise RouteTableError(code, message, path)\n\n\n"
)

# (number, what it breaks, file, old, new, tests)
MUTANTS = [
    (
        1,
        "叶子（共享底座）往上 import 包里的模块",
        CORE,
        "import hashlib\nimport json\n",
        "import hashlib\nimport json\n\nfrom dmn_client import table_names  # noqa: F401\n",
        T,
    ),
    (
        2,
        "顶层环：settings 顶层 import two_state（two_state 顶层 import settings）",
        SET,
        SET_IMPORT,
        "from dmn_client import two_state  # noqa: F401\n" + SET_IMPORT,
        T,
    ),
    (
        3,
        "新加一处函数里的 import（下层往上够）",
        SB,
        '    return len(text.encode("utf-8", "surrogatepass"))\n',
        "    from dmn_client import save_gate  # noqa: F401\n\n"
        '    return len(text.encode("utf-8", "surrogatepass"))\n',
        T,
    ),
    (
        4,
        "钉着的函数里 import 没了、清单不跟（过时条目）",
        SC,
        "    from dmn_client.table_lifecycle import table_keys  # noqa\n",
        "    table_keys = None  # noqa\n",
        T,
    ),
    (
        5,
        "共享底座的 _need 又抄一份",
        CAT,
        "from dmn_client.core import RouteTableError, _need, digest\n",
        "from dmn_client.core import RouteTableError, _need, digest\n" + NEED_COPY,
        T,
    ),
    (
        6,
        "底座的名字又经 route_table 拿",
        SET,
        SET_IMPORT,
        "from dmn_client.route_table import _need\n",
        T,
    ),
    (
        7,
        "RouteTableError 在别处又定义一个",
        SET,
        SET_IMPORT,
        SET_IMPORT + "\n\nclass RouteTableError(Exception):\n    pass\n\n\n",
        T,
    ),
    (
        8,
        "运行时模块 import 离线的 psn",
        SI,
        "from dmn_client.core import RouteTableError\n",
        "from dmn_client.core import RouteTableError\nfrom dmn_client.psn import structure  # noqa: F401\n",
        T,
    ),
    (
        9,
        "dmn_client 往上 import 工具层",
        SB,
        SB_IMPORT,
        SB_IMPORT + "from tools import invoke_solution  # noqa: F401\n",
        T,
    ),
    (
        10,
        "一个模块加入结（顶层 import 结里的模块、结里有模块在函数里读它）",
        SET,
        SET_IMPORT,
        SET_IMPORT + "from dmn_client import stored_tables  # noqa: F401\n",
        T,
    ),
    (
        11,
        "canon 在别处照抄一份",
        SB,
        SB_IMPORT,
        SB_IMPORT
        + "\n\ndef canon(value):\n    return json.dumps(\n        value, ensure_ascii=False, "
        'sort_keys=True, separators=(",", ":"), allow_nan=False\n    )\n\n\n',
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
