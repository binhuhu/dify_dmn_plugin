"""route_table_store 的 op 只在 dmn_client/store_ops.py 一处登记（2026-11-28，外部评审 0.5.47 逐条核 2.3 中风险 4）：
工具收哪些 op、拒别的 op 时那句话列哪些、工具说明 llm_description 列哪些，三处对着这一处核。拒的那句话照 0.5.38 逐字不变。"""

import os

import yaml

from dmn_client.store_ops import (
    ENTRY_OPS,
    EXPECTED_VERSION_OPTIONAL,
    EXPECTED_VERSION_REQUIRED,
    OP_INVALID_LISTED,
)

TOOL_YAML = os.path.join(os.path.dirname(__file__), "..", "tools", "route_table_store.yaml")

# 0.5.38 的那句话（协调裁定 152：老调用照老样答），逐字
OP_INVALID_0538 = (
    "op 只能是 table / history / version / save / undo / check / draft / draft_save / draft_discard / publish / "
    "vocabulary / writers / usage / prune / saved / ledger / catalog / bundle_check / bundle / bundle_save / "
    "bundle_discard / bundle_publish / bundle_rollback"
)


def _llm_listed():
    doc = yaml.safe_load(open(TOOL_YAML, encoding="utf-8"))
    op = next(p for p in doc["parameters"] if p["name"] == "op")
    text = op["llm_description"].rstrip(".")
    return {w.strip() for w in text.replace(" or ", ", ").split(",") if w.strip()}


def test_the_refusal_text_is_0538_s_word_for_word():
    assert "op 只能是 " + " / ".join(OP_INVALID_LISTED) == OP_INVALID_0538


def test_every_op_the_refusal_names_is_taken():
    assert set(OP_INVALID_LISTED) <= ENTRY_OPS


def test_the_tool_s_llm_description_lists_exactly_the_ops_it_takes():
    assert _llm_listed() == set(ENTRY_OPS)


def test_the_tool_takes_its_ops_from_the_register():
    src = open(
        os.path.join(os.path.dirname(__file__), "..", "tools", "route_table_store.py"),
        encoding="utf-8",
    ).read()
    assert "op not in ENTRY_OPS" in src and "OP_INVALID_LISTED" in src
    assert "op not in OPS" not in src  # the old chain of sixteen tests is gone


def test_an_unknown_op_answers_as_before():
    from tools.route_table_store import RouteTableStoreTool

    tool = RouteTableStoreTool.__new__(RouteTableStoreTool)

    class _Msg:
        def __init__(self, kind, value):
            self.kind, self.value = kind, value

    tool.create_json_message = lambda v: _Msg("json", v)
    tool.create_variable_message = lambda k, v: _Msg(k, v)
    tool.runtime = type("R", (), {"credentials": {}})()
    out = list(RouteTableStoreTool._invoke(tool, {"op": "nope"}))
    body = out[0].value
    assert body["status_code"] == 400
    assert body["result"]["error"]["code"] == "ROUTE_STORE_OP_INVALID"
    assert body["result"]["error"]["message"] == OP_INVALID_0538


def _body_lists():
    """{"Required": {...}, "Optional": {...}}: the ops the body_json description names for expected_version."""
    doc = yaml.safe_load(open(TOOL_YAML, encoding="utf-8"))
    text = next(p for p in doc["parameters"] if p["name"] == "body_json")["llm_description"]
    out = {}
    for part in text.split(". "):
        for kind in ("Required", "Optional"):
            if part.startswith(kind + " on: "):
                names = part[len(kind + " on: ") :].rstrip(".")
                out[kind] = {w.strip() for w in names.split(",") if w.strip()}
    return out


def test_expected_version_ops_are_named_once_and_the_tool_says_them():
    """2026-11-28 (清单第 9 件): which writes carry expected_version is registered in store_ops; the tool's body_json
    description names exactly those, and every one is an op the tool takes."""
    assert _body_lists() == {
        "Required": set(EXPECTED_VERSION_REQUIRED),
        "Optional": set(EXPECTED_VERSION_OPTIONAL),
    }
    assert not set(EXPECTED_VERSION_REQUIRED) & set(EXPECTED_VERSION_OPTIONAL)
    assert set(EXPECTED_VERSION_REQUIRED) | set(EXPECTED_VERSION_OPTIONAL) <= ENTRY_OPS
    assert "ROUTE_TABLE_STALE" in _llm_body()


def _llm_body():
    doc = yaml.safe_load(open(TOOL_YAML, encoding="utf-8"))
    return next(p for p in doc["parameters"] if p["name"] == "body_json")["llm_description"]
