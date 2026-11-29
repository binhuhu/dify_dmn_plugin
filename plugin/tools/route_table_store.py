"""Node tool boundary: read or save a route table in this plugin's tool storage (see dmn_client.route_store).

0.5.24 (D14): through dmn_client.two_state.run_entry. The five delivery-chain tables are written as a draft, then
published; every write to them is signed by a writer registered in this node's writers parameter."""

import json

from dify_plugin import Tool

from dmn_client.deployment import configured
from dmn_client.route_store import error
from dmn_client.save_gate import FETCH_APP
from dmn_client.store_ops import ENTRY_OPS, OP_INVALID_LISTED
from dmn_client.two_state import run_entry


class RouteTableStoreTool(Tool):
    @configured  # 0.5.44-rc3: the deployment's three app ids come from the provider credentials
    def _invoke(self, tool_parameters):
        op = (tool_parameters.get("op") or "").strip()
        if op not in ENTRY_OPS:
            # the list is 0.5.38's, word for word (coordination ruling 152: an old call answers as it did); the ops added
            # since are named in the op parameter's description (dmn_client/store_ops.py holds both lists)
            status, body = error(
                400, "ROUTE_STORE_OP_INVALID", "op 只能是 " + " / ".join(OP_INVALID_LISTED)
            )
        else:
            # 2026-11-20 (存表自动闸 ③): a route table's save reads its changed solutions' published start form
            token = FETCH_APP.set(_fetcher(self.session))
            try:
                status, body = self._run(tool_parameters, op)
            finally:
                FETCH_APP.reset(token)
        yield self.create_json_message({"status_code": status, "result": body})
        yield self.create_variable_message("status_code", status)
        yield self.create_variable_message("result_json", json.dumps(body, ensure_ascii=False))
        yield self.create_variable_message("result", body)

    def _run(self, tool_parameters, op):
        return run_entry(
            self.session.storage,
            op,
            (tool_parameters.get("table") or "").strip(),
            (tool_parameters.get("version") or "").strip() or None,
            tool_parameters.get("body_json") or None,
            writers=tool_parameters.get("writers"),
            caller_app=getattr(self.session, "app_id", None),
            caller_user=getattr(
                getattr(self, "runtime", None), "user_id", None
            ),  # 0.5.29: saved_by.user
        )


def _fetcher(session):
    """The published start form of an app, through the session; None when this runtime has no such call."""
    app = getattr(session, "app", None)
    fetch = getattr(app, "fetch_app", None)
    return fetch if callable(fetch) else None
