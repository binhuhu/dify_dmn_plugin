"""0.5.48-rc2: the capability table's service cell may carry call (调用), checked at store time.

Sources: DMN 2.0 §一 :318 / :322, §十 :659 (地址写在这一行「怎么供」的「调用」一小格，口令不进表) and :366 (存前核：主机、签名方式码、
请求模板只引本行输入、不出口令); 裁定 2026-11-24「能力号到接口调用」A 句与四条护栏 (Brian「三句照推荐」); 协调 11-30 02:1x:
three checks only (the address's shape, the auth code in its closed set, the template's references: this row's inputs
and fixed values, no derived names); the host whitelist is the fetch graph's, checked at run time, not here; caps go in
paging, whose writing is unchanged.

Hosts, paths, headers and values are invented (toy-*.example); nothing here is a real address.
"""

import copy

import pytest
from test_capability_catalog import refused
from test_capability_modes_and_service import first, run, sample, save_op, service, with_service
from test_route_table import FakeStorage

from dmn_client import capability_catalog as CC
from dmn_client.stored_tables import content_sha256, validate

INVALID, AUTH, CRED, REF = (
    "CAPABILITY_CALL_INVALID",
    "CAPABILITY_CALL_AUTH_UNKNOWN",
    "CAPABILITY_CALL_CREDENTIAL",
    "CAPABILITY_CALL_REF_NOT_INPUT",
)
PATH = "capabilities[0].service.call"
# sample()'s first row takes one input, holderKey


def call(**over):
    c = {
        "host_path": "toy-fetch.example:8000/toy/coupons/list",
        "method": "GET",
        "auth": "NONE",
        "headers": ["x-toy-app:toy-sidebar"],
        "request": {"query": {"holder": "$holderKey", "size": "50", "lang": "zh-CN"}},
        "window_days": 30,
        "ok": {"path": ["errno"], "values": [0, "0"], "required": True},
        "shape": "rows",
        "rows_path": ["data", "list"],
        "row_id_field": "toy_id",
    }
    c.update(copy.deepcopy(over))
    return c


def with_call(c):
    return with_service(dict(service(), call=c))


# ── a table without call answers as 0.5.48-rc1 did ──────────────────────────


def test_a_service_without_call_is_stored_and_digested_as_before():
    d = with_service(service())
    out = first(validate(d))["service"]
    assert "call" not in out and list(out) == list(CC.SERVICE_KEYS)
    assert content_sha256(validate(with_service(service()))) == content_sha256(validate(d))


def test_a_service_refused_without_call_keeps_rc1s_words():
    e = refused(with_service(dict(service(), url="toy")), "capabilities[0].service")
    assert e.message == "service = " + " / ".join(CC.SERVICE_KEYS)
    s = service()
    del s["paging"]
    assert refused(with_service(s)).message == "service = " + " / ".join(CC.SERVICE_KEYS)


def test_a_service_with_call_and_a_key_missing_names_the_optional_cell():
    s = dict(service(), call=call())
    del s["batch"]
    e = refused(with_service(s), "capabilities[0].service")
    assert "（可加 call）" in e.message


# ── a call that is right is taken as written ─────────────────────────────────


def test_a_call_is_taken_after_the_ten_cells_and_changes_the_digest():
    out = first(validate(with_call(call())))["service"]
    assert list(out) == [*CC.SERVICE_KEYS, "call"] and out["call"] == call()
    assert content_sha256(validate(with_call(call()))) != content_sha256(
        validate(with_service(service()))
    )


@pytest.mark.parametrize("auth", CC.CALL_AUTHS)
def test_each_auth_code_of_the_closed_set_is_taken(auth):
    assert first(validate(with_call(call(auth=auth))))["service"]["call"]["auth"] == auth


def test_the_closed_set_is_the_four_codes():
    assert CC.CALL_AUTHS == ("NONE", "CALLER_OPTIMUS", "KEEL_STATIC", "ORDER_GATEWAY")


@pytest.mark.parametrize(
    "c",
    [
        {
            "host_path": "10.0.0.1:8000/a/b",
            "method": "POST",
            "auth": "NONE",
        },  # only the three required
        call(
            request={
                "body": {"holder": "$holderKey", "page": 1, "size": 20, "flag": True, "none": None}
            }
        ),
        call(request={"builder": "TOY_SQL"}),
        call(request={"query": {"holder": "$holderKey", "start_time": "", "end_time": ""}}),
        call(shape="object", root=["data"]),
        call(host_path="toy-fetch.example/x"),
    ],
)
def test_calls_of_the_locate_line_s_writing_are_taken(c):
    assert first(validate(with_call(c)))["service"]["call"] == c


def test_a_row_with_a_call_saves_through_the_store():
    s = FakeStorage()
    status, out = save_op(s, with_call(call()))
    assert status == 200, out
    got = run(s, "table", out["table"])[1]
    assert got["doc"]["capabilities"][0]["service"]["call"] == call()


# ── the address's shape ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "host_path",
    [
        "http://toy-fetch.example/x",
        "https://toy-fetch.example/x",
        "user@toy-fetch.example/x",
        "toy-fetch.example/x?a=1",
        "/toy/x",
        "toy-fetch.example",
        "",
        7,
        None,
        "toy fetch.example/x",
    ],
)
def test_an_address_without_a_host_and_path_is_refused(host_path):
    refused(with_call(call(host_path=host_path)), PATH + ".host_path", code=INVALID)


def test_no_scheme_anywhere_in_the_cell():
    refused(with_call(call(headers=["x-toy-ref:http://toy.example/a"])), PATH, "协议", code=INVALID)


def test_the_required_keys_are_the_address_the_method_and_the_auth_code():
    assert CC.CALL_REQUIRED_KEYS == ("host_path", "method", "auth")


# written out, not read from CC (a mutant that drops one from CC would drop its case too)
@pytest.mark.parametrize("missing", ["host_path", "method", "auth"])
def test_a_call_without_a_required_key_is_refused(missing):
    c = call()
    del c[missing]
    refused(with_call(c), PATH, code=INVALID)


@pytest.mark.parametrize("extra", ["url", "address", "secret_ref", "limit"])
def test_a_call_with_a_key_of_its_own_is_refused(extra):
    refused(with_call(dict(call(), **{extra: "toy"})), PATH, code=INVALID)


@pytest.mark.parametrize("value", [None, "toy", [], 7])
def test_a_call_that_is_not_an_object_is_refused(value):
    refused(with_call(value), PATH, code=INVALID)


@pytest.mark.parametrize("method", ["", None, 1])
def test_a_call_without_a_method_is_refused(method):
    refused(with_call(call(method=method)), PATH, code=INVALID)


# ── the auth code ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "auth", ["none", "HMAC", "SECRET_KEY", "", None, ["NONE"], "CALLER_OPTIMUS "]
)
def test_an_auth_code_outside_the_closed_set_is_refused(auth):
    refused(with_call(call(auth=auth)), PATH + ".auth", code=AUTH)


# ── no credential in the cell ────────────────────────────────────────────────


@pytest.mark.parametrize(
    "over",
    [
        {"headers": ["Authorization:Bearer-toyvalue"]},
        {"headers": ["x-toy-token:abc"]},
        {"request": {"query": {"holder": "$holderKey", "password": "toy"}}},
        {"request": {"query": {"holder": "$holderKey", "api_key": "toy"}}},
        {"request": {"body": {"holder": "$holderKey", "sign": "Ab3dEf6hIj9kLm2n"}}},  # key-like
        {"request": {"body": {"holder": "$holderKey", "client_secret": "toy"}}},
        {"host_path": "toy-fetch.example:8000/toy/token/get"},
        {"ok": {"path": ["credential"], "values": [0], "required": True}},
    ],
)
def test_a_credential_literal_in_the_cell_is_refused(over):
    refused(with_call(call(**over)), PATH, code=CRED)


# ── the request template refers to this row's inputs only ────────────────────


@pytest.mark.parametrize(
    "value",
    [
        "$uid",  # not an input of the row
        "$holderKey:int",  # a conversion is not the input (no derived names)
        "$holderKey:account_uid",
        "$window_start",  # derived, not an input of this row
        "pre$holderKey",
        "$holderKey$holderKey",
        "$",
        "${holderKey}",
    ],
)
def test_a_reference_to_anything_but_this_row_s_inputs_is_refused(value):
    refused(with_call(call(request={"query": {"holder": value}})), PATH, "本行入参", code=REF)


def test_a_reference_in_a_header_or_nested_value_is_held_to_the_same_rule():
    refused(with_call(call(headers=["x-toy-who:$uid"])), PATH, code=REF)
    refused(with_call(call(request={"body": {"a": [{"b": "$other"}]}})), PATH, code=REF)
    taken = call(request={"body": {"a": [{"b": "$holderKey"}]}})
    assert first(validate(with_call(taken)))["service"]["call"] == taken


def test_another_row_s_input_is_not_this_row_s():
    d = with_call(
        call(request={"query": {"order": "$orderKey"}})
    )  # orderKey is row 1's input, not row 0's
    refused(d, PATH, code=REF)
    d = sample()
    d["capabilities"][1]["service"] = dict(
        service(), call=call(request={"query": {"order": "$orderKey"}})
    )
    assert validate(d)["capabilities"][1]["service"]["call"]["request"] == {
        "query": {"order": "$orderKey"}
    }


# ── caps stay in paging's existing writing (协调 11-30 ①) ──────────────────


@pytest.mark.parametrize("extra", [{"max_rows": 50}, {"max_pages": 1}, {"page_param": "page"}])
def test_paging_keeps_its_writing(extra):
    s = service()
    s["paging"] = dict(s["paging"], **extra)
    refused(with_service(dict(s, call=call())), "capabilities[0].service.paging")


def test_a_service_level_limit_cell_is_not_a_cell():
    refused(
        with_service(dict(service(), call=call(), limit={"max_rows": 50})),
        "capabilities[0].service",
    )
