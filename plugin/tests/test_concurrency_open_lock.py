"""2026-11-28 (外部评审 0.5.47 D2, 清单第 9 件): every write of a table runs in this process's write lock, open mode too, so
the head a write reads, its expected_version check (core.need_head) and its write are one step against every other
write in the process. Separate processes are the host's to serialise (see test_v0524_signed_replay's known limit).

All ids, tables and storage here are synthetic."""

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from deployment_fixtures import MAINTENANCE_APP, in_config
from test_route_table import FakeStorage
from test_v0524_two_state import live
from toy_route_fixtures import v3

from dmn_client import core, two_state
from dmn_client.route_table import StorageTables
from dmn_client.two_state import run_entry

TABLE = "dispatch.route"
VERSION_KEY = re.compile(r"^route-table:[^:]+:v\d+$")


class PausedStorage(FakeStorage):
    """The first write of a version key waits until released: a second write that is not held back by the lock gets
    past its version check while the first is still writing."""

    def __init__(self):
        super().__init__()
        self.entered, self.release, self.paused = threading.Event(), threading.Event(), False
        self.armed, self.version_writes = False, []

    def set(self, key, val):
        if self.armed and VERSION_KEY.match(key):
            self.version_writes.append(key)
            if not self.paused:
                self.paused = True
                self.entered.set()
                assert self.release.wait(5)
        super().set(key, val)


def save(storage, expected, writers="OPEN", note="open", **extra):
    body = {**v3(note=note), **extra}
    if expected is not _LEFT_OUT:
        body["expected_version"] = expected
    return run_entry(
        storage, "save", TABLE, None, json.dumps(body), writers=writers, caller_app=MAINTENANCE_APP
    )


_LEFT_OUT = object()


def race(storage, second_expected, writers):
    """First save (expected 1) pauses inside its write; a second save starts. Returns (second finished before the first
    was released, [first, second])."""
    storage.armed = True
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(in_config(save), storage, 1, writers, "first")
        assert storage.entered.wait(5)
        second = pool.submit(in_config(save), storage, second_expected, writers, "second")
        try:
            second.result(timeout=0.5)
            early = True
        except Exception:
            early = False
        storage.release.set()
        return early, [first.result(timeout=10), second.result(timeout=10)]


@pytest.mark.parametrize("writers", ["OPEN", None, ""])
def test_two_open_saves_of_one_table_one_takes_effect_the_other_is_stale(writers):
    st = live(PausedStorage())
    early, (a, b) = race(st, 1, writers)
    assert not early  # the second waited for the first's write
    assert a[0] == 200, a
    assert b[0] == 409 and b[1]["error"]["code"] == core.STALE, b
    assert StorageTables(st).load(TABLE)["version"] == 2
    assert StorageTables(st).load(TABLE)["note"] == "first"
    assert len(st.version_writes) == 1


def test_a_queued_open_save_naming_the_new_head_goes_through_after_the_first():
    st = live(PausedStorage())
    early, (a, b) = race(st, 2, "OPEN")
    assert not early
    assert a[0] == 200 and b[0] == 200, (a, b)
    head = StorageTables(st).load(TABLE)
    assert head["version"] == 3 and head["note"] == "second"


def test_open_save_waits_for_the_lock():
    st, started = live(FakeStorage()), threading.Event()

    def waiting():
        started.set()
        return save(st, 1)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with two_state._MUTATION_LOCK:
            fut = pool.submit(in_config(waiting))
            assert started.wait(5)
            with pytest.raises(Exception):
                fut.result(timeout=0.3)
        assert fut.result(timeout=10)[0] == 200


def test_expected_version_right_wrong_and_left_out():
    st = live(FakeStorage())
    assert save(st, 1)[0] == 200
    before = dict(st.data)
    status, out = save(st, 1)  # the head is 2 now
    assert status == 409 and out["error"]["code"] == core.STALE
    assert out["error"]["path"] == "expected_version"
    assert st.data == before
    # left out: answered as before 2026-11-28 (save always required it)
    status, out = save(st, _LEFT_OUT)
    assert status == 409 and out["error"]["code"] == core.STALE
    assert "页面是第 None 版" in out["error"]["message"]
    assert st.data == before
    assert save(st, 2)[0] == 200


@pytest.mark.parametrize("bad", [True, "2", 2.0, None])
def test_expected_version_must_be_an_int(bad):
    st = live(FakeStorage())
    assert save(st, 1)[0] == 200
    status, out = save(st, bad)
    assert status == 409 and out["error"]["code"] == core.STALE, out


def test_need_head_is_the_one_rule():
    core.need_head(3, 3, "x")
    for expected in (2, 4, True, "3", None, 3.0):
        with pytest.raises(core.RouteTableError) as exc:
            core.need_head(expected, 3, "x")
        assert exc.value.code == "ROUTE_TABLE_STALE" and exc.value.path == "expected_version"


# ── cases_save: expected_version optional ──────────────────────────────────────────────────────────


def cases_save(storage, **extra):
    # a suite that is not an object: refused by the suite's own check (TABLE_CASES_INVALID), which comes after the
    # expected_version check, so the answer says which of the two a request got to
    body = {"table": TABLE, "cases": [], **extra}
    return run_entry(
        storage,
        "cases_save",
        TABLE,
        None,
        json.dumps(body),
        writers="OPEN",
        caller_app=MAINTENANCE_APP,
    )


def test_cases_save_expected_version_left_out_right_and_wrong():
    st = live(FakeStorage())
    before = dict(st.data)
    left_out, right = cases_save(st), cases_save(st, expected_version=1)
    assert left_out == right  # past the version check either way, to the suite's own refusal
    assert left_out[0] == 400 and left_out[1]["error"]["code"] == "TABLE_CASES_INVALID", left_out
    for wrong in (0, 2, True, "1", None):
        status, out = cases_save(st, expected_version=wrong)
        assert status == 409 and out["error"]["code"] == core.STALE, out
        assert out["error"]["path"] == "expected_version"
    assert st.data == before


def test_cases_save_is_in_the_write_lock():
    st, started = live(FakeStorage()), threading.Event()

    def waiting():
        started.set()
        return cases_save(st, expected_version=0)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with two_state._MUTATION_LOCK:
            fut = pool.submit(in_config(waiting))
            assert started.wait(5)
            with pytest.raises(Exception):
                fut.result(timeout=0.3)
        assert fut.result(timeout=10)[0] == 409


# ── signed mode: unchanged ─────────────────────────────────────────────────────────────────────────


def test_signed_mode_save_without_a_writer_on_another_table_is_serialised_too():
    """Signed mode, a write that needs no writer (need False): before 2026-11-28 it ran outside the lock."""
    st, started = FakeStorage(), threading.Event()
    body = {**v3(table="trial.lock"), "expected_version": 0}

    def waiting():
        started.set()
        return run_entry(
            st, "save", "trial.lock", None, json.dumps(body), writers=two_state_writers()
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        with two_state._MUTATION_LOCK:
            fut = pool.submit(in_config(waiting))
            assert started.wait(5)
            with pytest.raises(Exception):
                fut.result(timeout=0.3)
        status, out = fut.result(timeout=10)
    assert status == 200, out


def two_state_writers():
    from test_v0524_two_state import TWO

    return TWO
