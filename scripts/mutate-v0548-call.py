#!/usr/bin/env python3
"""0.5.48-rc2 能力表 service「调用」call 一格的成批变异（DMN 2.0 :366 存前核三样 + 不出口令；协调 11-30 02:1x 三裁）：
每条改一处，跑 tests/test_v0548_capability_call.py（几条另跑老用例），必须被杀掉。NOT_APPLIED（改不上）> 0 或有活下来的，退出码 1。

用法：mutate-v0548-call.py [--plugin <插件目录>] [--python <解释器>] [--only 1,2] [--out <结果.json>]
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

CC = "dmn_client/capability_catalog.py"
VOC = "dmn_client/vocabulary.py"
T = ["tests/test_v0548_capability_call.py"]
OLD = ["tests/test_capability_modes_and_service.py"]
PIN = ["tests/test_v0541_phase2.py"]

WIRE = '        out["call"] = _call(raw["call"], inputs or {}, p + ".call")\n'

# (number, what it breaks, file, old, new, tests)
MUTANTS = [
    # ── 一、接线 ──
    (1, "call 什么都不核、原样收", CC, WIRE, '        out["call"] = raw["call"]\n', T),
    (
        2,
        "核了但不留 call",
        CC,
        WIRE,
        '        _call(raw["call"], inputs or {}, p + ".call")\n',
        T,
    ),
    (
        3,
        "不把本行入参传进来（模板引用一律当外来）",
        CC,
        WIRE,
        '        out["call"] = _call(raw["call"], {}, p + ".call")\n',
        T,
    ),
    (
        4,
        "调用处不传本行入参",
        CC,
        '        out["service"] = _service(raw["service"], p + ".service", inputs)\n',
        '        out["service"] = _service(raw["service"], p + ".service")\n',
        T,
    ),
    # ── 二、service 键集 ──
    (
        5,
        "service 什么多余键都收",
        CC,
        "        and set(SERVICE_KEYS) <= set(raw) <= set(SERVICE_KEYS) | set(SERVICE_OPTIONAL_KEYS),\n",
        "        and set(SERVICE_KEYS) <= set(raw),\n",
        T + OLD,
    ),
    (
        6,
        "service 可加格多一个 limit",
        CC,
        'SERVICE_OPTIONAL_KEYS = ("call",)\n',
        'SERVICE_OPTIONAL_KEYS = ("call", "limit")\n',
        T,
    ),
    (
        7,
        "不带 call 的拒话也带「可加」（rc1 拒话变了）",
        CC,
        '            if type(raw) is dict and "call" in raw\n',
        "            if True\n",
        T,
    ),
    # ── 三、地址形状 ──
    (
        8,
        "主机路径不核",
        CC,
        '        type(raw["host_path"]) is str and HOST_PATH_RE.fullmatch(raw["host_path"]) is not None,\n',
        "        True,\n",
        T,
    ),
    (
        9,
        "主机路径收查询串",
        CC,
        '    r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252})(?::[0-9]{1,5})?/[A-Za-z0-9_./~%-]{0,400}$"\n',
        '    r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252})(?::[0-9]{1,5})?/[A-Za-z0-9_./~%?=&-]{0,400}$"\n',
        T,
    ),
    (
        10,
        "主机可省（路径开头也收）",
        CC,
        '    r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252})(?::[0-9]{1,5})?/[A-Za-z0-9_./~%-]{0,400}$"\n',
        '    r"^(?:[A-Za-z0-9][A-Za-z0-9.-]{0,252})?(?::[0-9]{1,5})?/[A-Za-z0-9_./~%-]{0,400}$"\n',
        T,
    ),
    (11, "整格不查协议", CC, '        "://" not in text,\n', "        True,\n", T),
    (
        12,
        "必写键少核 auth",
        CC,
        'CALL_REQUIRED_KEYS = ("host_path", "method", "auth")\n',
        'CALL_REQUIRED_KEYS = ("host_path", "method")\n',
        T,
    ),
    (
        13,
        "call 收任意键",
        CC,
        "        and set(CALL_REQUIRED_KEYS) <= set(raw) <= set(CALL_KEYS)\n",
        "        and set(CALL_REQUIRED_KEYS) <= set(raw)\n",
        T,
    ),
    (
        14,
        "method 可空",
        CC,
        '        and raw["method"] != "",\n',
        "        and True,\n",
        T,
    ),
    # ── 四、鉴权方式码 ──
    (
        15,
        "鉴权码不核",
        CC,
        '        raw["auth"] in CALL_AUTHS,\n',
        "        True,\n",
        T,
    ),
    (
        16,
        "鉴权闸集多一个码",
        CC,
        'CALL_AUTHS = ("NONE", "CALLER_OPTIMUS", "KEEL_STATIC", "ORDER_GATEWAY")\n',
        'CALL_AUTHS = ("NONE", "CALLER_OPTIMUS", "KEEL_STATIC", "ORDER_GATEWAY", "HMAC")\n',
        T,
    ),
    (
        17,
        "鉴权码不在闭集回错码",
        CC,
        '        "CAPABILITY_CALL_AUTH_UNKNOWN",\n',
        '        "CAPABILITY_CALL_INVALID",\n',
        T,
    ),
    # ── 五、不出口令 ──
    (18, "口令一律不查", CC, "        not bad,\n", "        True,\n", T),
    (
        19,
        "不看口令词干",
        CC,
        "        {w for w in CREDENTIAL_STEMS if w in low}\n",
        "        set()\n",
        T,
    ),
    (
        20,
        "不看口令段",
        CC,
        "        | {x.lower() for x in words if x.lower() in CREDENTIAL_SEGMENTS}\n",
        "",
        T,
    ),
    (
        21,
        "不看像密钥的一串",
        CC,
        '        | ({"（像密钥的一串）"} if any(KEY_LIKE.match(x) for x in words) else set())\n',
        "",
        T,
    ),
    (
        22,
        "只看值不看键（键里的 password 放过）",
        CC,
        '    words = [x for s in _strings(raw) for x in re.split(r"[^A-Za-z0-9]+", s) if x]\n'
        "    bad = sorted(\n"
        "        {w for w in CREDENTIAL_STEMS if w in low}\n",
        '    words = [x for s in _strings(raw, False) for x in re.split(r"[^A-Za-z0-9]+", s) if x]\n'
        "    bad = sorted(\n"
        "        {w for w in CREDENTIAL_STEMS if w in json.dumps(list(_strings(raw, False))).lower()}\n",
        T,
    ),
    # ── 六、模板只引本行入参 ──
    (
        23,
        "模板引用不核",
        CC,
        '        if "$" not in s:\n            continue\n',
        "        continue\n",
        T,
    ),
    (
        24,
        "引用只核写法、不核是不是本行入参",
        CC,
        "            m is not None and m.group(1) in names,\n",
        "            m is not None,\n",
        T,
    ),
    (
        25,
        "收「入参:转换」后缀",
        CC,
        'CALL_REF_TOKEN_RE = re.compile(r"^\\$([A-Za-z][A-Za-z0-9_]{0,63})$")\n',
        'CALL_REF_TOKEN_RE = re.compile(r"^\\$([A-Za-z][A-Za-z0-9_]{0,63})(?::[a-z_]+)?$")\n',
        T,
    ),
    (
        26,
        "引用可以嵌在串里（前后夹字也收）",
        CC,
        "        m = CALL_REF_TOKEN_RE.fullmatch(s)\n",
        '        m = CALL_REF_TOKEN_RE.fullmatch(s[s.index("$") :])\n',
        T,
    ),
    (
        27,
        "只看值不看键与请求头以外（嵌套不进）",
        CC,
        '    for s in _strings(raw):\n        if "$" not in s:\n',
        '    for s in [v for v in raw.values() if type(v) is str]:\n        if "$" not in s:\n',
        T,
    ),
    (
        28,
        "引用不在入参回错码",
        CC,
        '            "CAPABILITY_CALL_REF_NOT_INPUT",\n',
        '            "CAPABILITY_CALL_INVALID",\n',
        T,
    ),
    # ── 七、词表 ──
    (
        29,
        "词表不列鉴权码",
        VOC,
        '            "call_auths": list(CC.CALL_AUTHS),  # 0.5.48-rc2: 鉴权方式码闭集\n',
        "",
        PIN,
    ),
    (
        30,
        "词表不列 service 可加格",
        VOC,
        '            "service_optional_keys": list(CC.SERVICE_OPTIONAL_KEYS),\n',
        "",
        PIN,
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
