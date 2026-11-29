"""Module layering of dmn_client, held as a gate (high cohesion, low coupling; Brian 11-28 「业务结构化标准化实现上是高内聚低耦合」).

What is held, all read statically from the source (ast), nothing imported:

1. Leaves import nothing from dmn_client: the shared base (core), the name and id grammars, the contract's limit copy, the
   deployment's three app ids, the FEEL cell reader, the request-id register, the client's errors.
2. No import cycle among top-level imports.
3. Function-level imports (the way a lower module reaches up without a top-level cycle) are exactly the pinned list
   LAZY: a new one is red (move the shared piece down into a lower module, or pin it here with the reason), and one that is
   gone is red too (take it off, so the list stays the truth).
4. The modules tied into one knot by imports (top-level and function-level together) are exactly KNOTS: a module that
   joins is red; when a refactor takes one out, shrink the pin.
5. The shared base is defined once (core) and taken from there: no other module defines RouteTableError, canon, digest or a
   copy of _need, and no dmn_client module takes those names through route_table (it only re-exports them for old callers).
6. The runtime never imports the offline psn package; dmn_client never imports the tool or endpoint layer.

Reproduce: python3 -I ../scripts/module-graph.py   (from plugin/: prints the graph, the cycles and the knots)
"""

import ast
import os

PLUGIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PKG = "dmn_client"
BASE_NAMES = {"RouteTableError", "canon", "digest", "_need", "STAMP"}

LEAVES = {
    "core",
    "scene_id",
    "table_names",
    "chain_limits",
    "deployment",
    "feel_cells",
    "request_ids",
    "node_tool_outputs",
    "client",
    "psn.structure",
}

# module -> the dmn_client modules it imports inside a function (2026-11-28, after core.py took the shared base)
LAZY = {
    "decision_v2": {"core", "request_ids", "route_table", "settings"},
    "declarations": {"decision_v2", "request_ids", "search_plan", "stored_tables"},
    "dmn_xml": {"core", "dmn_xml_v2", "route_store"},
    "dmn_xml_v2": {"dmn_xml", "feel_expr"},
    "psn.types": {"capability_catalog", "catalog"},
    "query_executor": {"node_contract"},
    "route_store": {"storage_care", "two_state"},
    "route_table": {
        "candidate_filter",
        "capability_catalog",
        "decision_v2",
        "entity_objects",
        "save_gate",
        "scene_id",
        "search_plan",
        "stored_tables",
        "table_lifecycle",
        "table_names",
    },
    "save_gate": {"decision_executor", "stored_tables"},
    "storage_care": {"table_lifecycle"},
    "stored_tables": {"decision_v2", "route_table"},
    "table_lifecycle": {"route_store", "two_state"},
    "vocabulary": {"decision_v2", "request_ids", "route_store", "settings"},
}

# the knots (strongly connected components of size > 1, function-level imports included). 0.5.47-rc1 had one of 21
# modules (route_table re-exported the shared base, so everything that raised a refusal sat in it); core.py took 5 out.
# The rest is route_table's StorageTables reaching up into the per-table checks: see docs/reviews (外部评审 0.5.47 逐条核).
KNOTS = [
    {
        "catalog",
        "decision_executor",
        "decision_v2",
        "declarations",
        "entity_objects",
        "route_store",
        "route_table",
        "save_gate",
        "scene_bundle",
        "scene_spelling",
        "search_plan",
        "storage_care",
        "stored_tables",
        "table_lifecycle",
        "two_state",
        "vocabulary",
    },
    {"dmn_xml", "dmn_xml_v2"},
]


def _modules(root, package):
    out = {}
    base = os.path.join(root, package)
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            if f.endswith(".py"):
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, root)[:-3].replace(os.sep, ".")
                if rel.endswith(".__init__"):
                    rel = rel[: -len(".__init__")]
                out[rel] = p
    return out


def _short(m):
    return m[len(PKG) + 1 :] if m.startswith(PKG + ".") else m


def graph(root=PLUGIN):
    """(modules, top, lazy, base_via_route_table): edges as short names inside dmn_client."""
    mods = _modules(root, PKG)
    top = {_short(m): set() for m in mods}
    lazy = {_short(m): set() for m in mods}
    via = []
    for m, p in mods.items():
        tree = ast.parse(open(p, encoding="utf-8").read())
        first = {id(n) for n in tree.body}
        base = m if p.endswith("__init__.py") else m.rsplit(".", 1)[0]
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            targets = []
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    b = base
                    for _ in range(node.level - 1):
                        b = b.rsplit(".", 1)[0]
                    mod = b + ("." + node.module if node.module else "")
                else:
                    mod = node.module or ""
                for a in node.names:
                    cand = mod + "." + a.name
                    targets.append(cand if cand in mods else mod)
                if mod == PKG + ".route_table":
                    via += [(_short(m), a.name) for a in node.names if a.name in BASE_NAMES]
            else:
                targets = [a.name for a in node.names]
            for t in targets:
                if t in mods and t != m:
                    (top if id(node) in first else lazy)[_short(m)].add(_short(t))
    return mods, top, lazy, via


def knots(edges):
    index, low, stack, on, out, counter = {}, {}, [], set(), [], [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(edges[v]):
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = set()
            while True:
                w = stack.pop()
                on.discard(w)
                comp.add(w)
                if w == v:
                    break
            if len(comp) > 1:
                out.append(comp)

    for v in sorted(edges):
        if v not in index:
            visit(v)
    return out


def test_leaves_import_nothing_from_the_package():
    _, top, lazy, _ = graph()
    bad = {m: sorted(top[m] | lazy[m]) for m in LEAVES if top[m] | lazy[m]}
    assert not bad, "leaf modules must not import dmn_client modules: %s" % bad


def test_no_cycle_among_top_level_imports():
    _, top, _, _ = graph()
    assert knots(top) == [], "top-level import cycle: %s" % knots(top)


def test_function_level_imports_are_the_pinned_ones():
    _, _, lazy, _ = graph()
    got = {m: t for m, t in lazy.items() if t}
    new = {m: sorted(t - LAZY.get(m, set())) for m, t in got.items() if t - LAZY.get(m, set())}
    gone = {m: sorted(t - got.get(m, set())) for m, t in LAZY.items() if t - got.get(m, set())}
    assert not new, (
        "new function-level imports (a lower module reaching up): %s — move the shared piece down, "
        "or pin it in LAZY with the reason" % new
    )
    assert not gone, "pinned function-level imports that are gone (take them off LAZY): %s" % gone


def test_the_knots_are_the_pinned_ones():
    _, top, lazy, _ = graph()
    both = {m: top[m] | lazy[m] for m in top}
    got = sorted((sorted(k) for k in knots(both)), key=lambda k: k[0])
    want = sorted((sorted(k) for k in KNOTS), key=lambda k: k[0])
    assert got == want, "import knots changed: %s (pinned %s)" % (got, want)


def test_the_shared_base_is_defined_once_and_taken_from_core():
    mods, _, _, via = graph()
    core_tree = ast.parse(open(mods[PKG + ".core"], encoding="utf-8").read())
    core_bodies = {
        _body(n)
        for n in core_tree.body
        if isinstance(n, ast.FunctionDef) and n.name in ("canon", "digest")
    }
    copies = []
    for m, p in mods.items():
        if _short(m) == "core":
            continue
        for node in ast.parse(open(p, encoding="utf-8").read()).body:
            if isinstance(node, ast.ClassDef) and node.name == "RouteTableError":
                copies.append((_short(m), node.name))
            if isinstance(node, ast.FunctionDef) and _body(node) in core_bodies:
                # same body as core's canon / digest (local_plan's RFC 8785 digest is another contract, not a copy)
                copies.append((_short(m), node.name))
            if isinstance(node, ast.FunctionDef) and _is_need_copy(node):
                copies.append((_short(m), node.name))
    assert not copies, "copies of the shared base (take it from dmn_client.core): %s" % copies
    assert not via, (
        "base names taken through route_table (take them from dmn_client.core): %s" % via
    )


def _body(fn):
    """A function's body without its docstring, as an ast dump (names and constants, no positions)."""
    body = fn.body
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(getattr(body[0], "value", None), ast.Constant)
    ):
        body = body[1:]
    return "\n".join(ast.dump(s) for s in body)


def _is_need_copy(fn):
    """def X(ok, code, message, path=""): if not ok: raise RouteTableError(code, message, path)"""
    args = [a.arg for a in fn.args.args]
    if args != ["ok", "code", "message", "path"] or len(fn.body) != 1:
        return False
    s = fn.body[0]
    return (
        isinstance(s, ast.If)
        and isinstance(s.test, ast.UnaryOp)
        and isinstance(s.test.op, ast.Not)
        and len(s.body) == 1
        and isinstance(s.body[0], ast.Raise)
        and isinstance(s.body[0].exc, ast.Call)
        and getattr(s.body[0].exc.func, "id", None) == "RouteTableError"
    )


def test_the_runtime_never_imports_psn_nor_the_tool_layer():
    mods, top, lazy, _ = graph()
    bad = [
        (m, t)
        for m in top
        if not m.startswith("psn")
        for t in top[m] | lazy[m]
        if t == "psn" or t.startswith("psn.")
    ]
    assert not bad, "runtime modules import the offline psn package: %s" % bad
    up = []
    for m, p in mods.items():
        for node in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
            if isinstance(node, ast.ImportFrom) and not node.level and node.module:
                head = node.module.split(".")[0]
            elif isinstance(node, ast.Import):
                head = node.names[0].name.split(".")[0]
            else:
                continue
            if head in ("tools", "endpoints", "main"):
                up.append((_short(m), head))
    assert not up, "dmn_client imports the tool / endpoint layer: %s" % up
    for layer in ("tools", "endpoints"):
        for f in sorted(os.listdir(os.path.join(PLUGIN, layer))):
            if f.endswith(".py"):
                tree = ast.parse(open(os.path.join(PLUGIN, layer, f), encoding="utf-8").read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                        PKG + ".psn"
                    ):
                        raise AssertionError("%s/%s imports the offline psn package" % (layer, f))
