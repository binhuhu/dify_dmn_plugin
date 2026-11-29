#!/usr/bin/env python3
"""并发（外部评审 0.5.47 清单第 9 件：开放模式写也进进程内锁、写表带 expected_version 在锁内比头版）的成批变异：每条改一处，必须
被杀掉。NOT_APPLIED（改不上）> 0 或有活下来的，退出码 1。

用例：plugin/tests/test_concurrency_open_lock.py（两线程同存、排队、锁内比对、三种 expected_version、cases_save、签名模式），
plugin/tests/test_store_ops.py（expected_version 的 op 只在 store_ops 一处登记，工具说明照它）。

用法：mutate-concurrency.py [--plugin <插件目录>] [--python <解释器>] [--only 1,2] [--out <结果.json>]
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

TS = "dmn_client/two_state.py"
CORE = "dmn_client/core.py"
SG = "dmn_client/save_gate.py"
SO = "dmn_client/store_ops.py"
YAML = "tools/route_table_store.yaml"
T = ["tests/test_concurrency_open_lock.py", "tests/test_store_ops.py"]

UNSIGNED = (
    "            return recorded(\n"
    "                _dispatch(storage, op, table, version, body, parsed, has_writer, who, now, new_id),\n"
    "                who,\n"
    "            )\n"
)
LOCKED = "        with _MUTATION_LOCK:\n            if not need:\n"
CASES_CHECK = (
    '    if "expected_version" in body:\n'
    "        # 2026-11-28 (清单第 9 件): optional; left out, cases_save answers as before. Sent: the head the suite was written\n"
    "        # against, checked as a save checks its own (core.need_head), in the write lock two_state holds for cases_save\n"
    "        need_head(\n"
    '            body["expected_version"],\n'
    '            head["version"],\n'
    '            "表 %s 刚被改过（插件里是第 %d 版，请求是第 %s 版）：读最新版、对它重跑用例后再存用例"\n'
    '            % (table, head["version"], body["expected_version"]),\n'
    "        )\n"
)
SUITE = '    suite = validate_suite(body["cases"], table)\n'

# (number, what it breaks, file, old, new, tests)
MUTANTS = [
    (
        1,
        "开放模式（不要签名的写）不进锁",
        TS,
        LOCKED,
        "        if not need:\n" + UNSIGNED + LOCKED,
        T,
    ),
    (
        2,
        "只有开放模式进锁，签名模式下不要写手的写照旧在锁外",
        TS,
        LOCKED,
        "        if not need and not opened:\n" + UNSIGNED + LOCKED,
        T,
    ),
    (
        3,
        "比对挪到锁外：锁里只试跑一遍核版次，真写在锁外",
        TS,
        LOCKED,
        "        if not need:\n"
        "            with _MUTATION_LOCK:\n"
        "                _dispatch(DryRun(storage), op, table, version, body, parsed, has_writer, who, now, new_id)\n"
        + UNSIGNED
        + LOCKED,
        T,
    ),
    (
        4,
        "进程内锁形同虚设（换成不锁的空上下文）",
        TS,
        "_MUTATION_LOCK = threading.RLock()\n",
        "import contextlib\n_MUTATION_LOCK = contextlib.nullcontext()\n",
        T,
    ),
    (
        5,
        "去掉版本比对（谁来都放）",
        CORE,
        "    _need(type(expected) is int and expected == have, STALE, message, path)\n",
        "    _need(True, STALE, message, path)\n",
        T,
    ),
    (
        6,
        "比对不核类型（True、2.0 当成版次）",
        CORE,
        "type(expected) is int and expected == have",
        "expected == have",
        T,
    ),
    (
        7,
        "拒码换掉",
        CORE,
        'STALE = "ROUTE_TABLE_STALE"\n',
        'STALE = "ROUTE_TABLE_CONFLICT"\n',
        T,
    ),
    (
        8,
        "拒时 path 不指 expected_version",
        CORE,
        'def need_head(expected, have, message, path="expected_version"):\n',
        'def need_head(expected, have, message, path=""):\n',
        T,
    ),
    (
        9,
        "cases_save 不比 expected_version",
        SG,
        '    if "expected_version" in body:\n',
        "    if False:\n",
        T,
    ),
    (
        10,
        "cases_save 的 expected_version 变成必填（不传的老调用被改了回答）",
        SG,
        '    if "expected_version" in body:\n',
        "    if True:\n",
        T,
    ),
    (
        11,
        "cases_save 比错了头版",
        SG,
        '            body["expected_version"],\n            head["version"],\n',
        '            body["expected_version"],\n            head["version"] + 1,\n',
        T,
    ),
    (
        12,
        "cases_save 先核用例集、后比版次",
        SG,
        CASES_CHECK + SUITE,
        SUITE + CASES_CHECK,
        T,
    ),
    (
        13,
        "cases_save 不进锁",
        TS,
        "            check_caller(storage, caller_app)\n"
        "            with _MUTATION_LOCK:\n"
        "                who = None\n"
        "                if not opened:\n"
        "                    parse_writers(writers)\n"
        '                    who = verify(writers, parsed.get("writer"), op, sent, vstr, parsed, now())\n'
        "                # 0.5.44 (E2 / E5)",
        "            check_caller(storage, caller_app)\n"
        "            if True:\n"
        "                who = None\n"
        "                if not opened:\n"
        "                    parse_writers(writers)\n"
        '                    who = verify(writers, parsed.get("writer"), op, sent, vstr, parsed, now())\n'
        "                # 0.5.44 (E2 / E5)",
        T,
    ),
    (
        14,
        "登记漏了 cases_save（可选那一组空了）",
        SO,
        "EXPECTED_VERSION_OPTIONAL = (CASES_SAVE,)\n",
        "EXPECTED_VERSION_OPTIONAL = ()\n",
        T,
    ),
    (
        15,
        "工具说明漏列 prune",
        YAML,
        "Required on: save, prune, deactivate.",
        "Required on: save, deactivate.",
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
