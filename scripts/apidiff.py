#!/usr/bin/env python3
"""Find what a release breaks, from the code itself, and check the changelog and version say so.

  python apidiff.py OLD NEW [--changelog CHANGELOG.md] [--json]

OLD and NEW are folders or git refs (v1.4.0, main, HEAD~5, ...): refs are read with
`git archive`, nothing is checked out. Compares, for Python projects:

  public API   modules, functions, classes, methods, re-exports in __init__.py, __all__;
               every parameter: removed, renamed, now required, moved, keyword-only, default changed;
               public UPPER_CASE constants whose value changed
  CLI          argparse add_argument / add_parser and click options: flags removed, defaults changed
  env vars     os.environ[...], os.environ.get, os.getenv: removed, newly required
  Python       requires-python / python_requires raised

Each finding is BREAKING (callers or users must change something), BEHAVIOUR (same call,
different result: should be in the notes) or ADDED. With --changelog, checks the section for
the new version names every breaking and behaviour change. Versions come from pyproject.toml,
setup.py or __version__; the bump is checked against semver (breaking -> major, or minor
while 0.x; added -> minor).

Exit status: 0 if every breaking/behaviour change is in the changelog and the version bump
is big enough (without --changelog: if the bump is big enough), 1 otherwise, 2 on a setup problem.
"""
import argparse
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

SKIP_DIRS = {"tests", "test", "testing", "docs", "doc", "examples", "example", "benchmarks", "build", "dist",
             "venv", ".venv", "env", "node_modules", "site-packages", "__pycache__"}


# ---------------------------------------------------------------- loading trees

def materialize(src, tmp_root):
    """A folder as is, or a git ref extracted with git archive into a temp folder."""
    if os.path.isdir(src):
        return os.path.abspath(src), src
    try:
        data = subprocess.run(["git", "archive", "--format=tar", src], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        err = getattr(e, "stderr", b"") or b""
        raise SystemExit(f"apidiff: {src!r} is neither a folder nor a git ref in this repository"
                         f" ({err.decode(errors='replace').strip() or e})")
    dest = tempfile.mkdtemp(prefix="apidiff-", dir=tmp_root)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        members = [m for m in tar.getmembers() if not (m.name.startswith("/") or ".." in m.name.split("/"))]
        tar.extractall(dest, members=members)
    return dest, f"git:{src}"


def python_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in filenames:
            if not f.endswith(".py") or f in ("setup.py", "conftest.py", "noxfile.py") \
                    or f.startswith("test_") or f.endswith("_test.py"):
                continue
            yield os.path.join(dirpath, f)


def module_name(root, path):
    rel = os.path.relpath(path, root).replace(os.sep, "/")[:-3]
    parts = rel.split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def is_public(dotted):
    return bool(dotted) and not any(p.startswith("_") for p in dotted.split("."))


# ---------------------------------------------------------------- reading one tree

def signature(fn, method=False):
    a = fn.args
    params = []
    pos = list(a.posonlyargs) + list(a.args)
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for i, (arg, d) in enumerate(zip(pos, defaults)):
        kind = "posonly" if i < len(a.posonlyargs) else "pos"
        params.append({"name": arg.arg, "kind": kind, "default": None if d is None else ast.unparse(d)})
    if a.vararg:
        params.append({"name": a.vararg.arg, "kind": "varargs", "default": None})
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        params.append({"name": arg.arg, "kind": "kwonly", "default": None if d is None else ast.unparse(d)})
    if a.kwarg:
        params.append({"name": a.kwarg.arg, "kind": "varkw", "default": None})
    if method:
        decos = {ast.unparse(d) for d in fn.decorator_list}
        if "staticmethod" not in decos and params and params[0]["kind"] in ("pos", "posonly"):
            params = params[1:]  # self / cls
    return params


def literal_names(node):
    try:
        v = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None
    return list(v) if isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v) else None


def read_module(tree, is_init):
    api = {"functions": {}, "classes": {}, "constants": {}, "names": set()}
    declared_all = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            api["functions"][node.name] = signature(node)
            api["names"].add(node.name)
        elif isinstance(node, ast.ClassDef):
            methods, attrs = {}, {}
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not item.name.startswith("_") or item.name in ("__init__", "__call__"):
                        if any(ast.unparse(d) == "property" for d in item.decorator_list):
                            attrs[item.name] = "property"
                        else:
                            methods[item.name] = signature(item, method=True)
                elif isinstance(item, ast.Assign):
                    for t in item.targets:
                        if isinstance(t, ast.Name) and not t.id.startswith("_"):
                            attrs[t.id] = ast.unparse(item.value)
                elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) \
                        and not item.target.id.startswith("_"):
                    attrs[item.target.id] = ast.unparse(item.value) if item.value else ""
            api["classes"][node.name] = {"methods": methods, "attrs": attrs,
                                         "bases": [ast.unparse(b) for b in node.bases]}
            api["names"].add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    if t.id == "__all__" and node.value is not None:
                        declared_all = literal_names(node.value)
                    else:
                        api["names"].add(t.id)
                        if t.id.isupper() and node.value is not None:
                            api["constants"][t.id] = ast.unparse(node.value)
        elif isinstance(node, (ast.Import, ast.ImportFrom)) and is_init:
            for alias in node.names:
                if alias.name != "*":
                    api["names"].add(alias.asname or alias.name.split(".")[0])
    public = set(declared_all) if declared_all is not None else {n for n in api["names"] if not n.startswith("_")}
    api["public"] = public
    return api


ENV_FUNCS = {"os.getenv", "getenv", "os.environ.get", "environ.get"}


def read_tree(root):
    modules, env, cli, errors = {}, {}, {}, []
    for path in python_files(root):
        try:
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
        except (SyntaxError, UnicodeDecodeError) as e:
            errors.append(f"{os.path.relpath(path, root)}: {e}")
            continue
        name = module_name(root, path)
        if is_public(name):
            modules[name] = read_module(tree, path.endswith("__init__.py"))
        where = os.path.relpath(path, root).replace(os.sep, "/")
        # argparse accepts unambiguous prefixes of long options unless allow_abbrev=False
        abbrev = not any(isinstance(n, ast.Call) and ast.unparse(n.func).endswith("ArgumentParser")
                         and any(k.arg == "allow_abbrev" and ast.unparse(k.value) == "False" for k in n.keywords)
                         for n in ast.walk(tree))
        for node in ast.walk(tree):
            # environment variables
            if isinstance(node, ast.Call) and ast.unparse(node.func) in ENV_FUNCS and node.args \
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                var = node.args[0].value  # .get / getenv return None when unset: optional
                env.setdefault(var, {"required": False, "where": where})
            elif isinstance(node, ast.Subscript) and ast.unparse(node.value) in ("os.environ", "environ") \
                    and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str) \
                    and isinstance(node.ctx, ast.Load):
                env.setdefault(node.slice.value, {"required": False, "where": where})
                env[node.slice.value]["required"] = True
            # CLI: argparse, click
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                strs = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                kw = {k.arg: ast.unparse(k.value) for k in node.keywords if k.arg}
                attr = node.func.attr
                if attr == "add_argument" and strs:
                    flags = [s for s in strs if s.startswith("-")] or strs[:1]
                    key = max(flags, key=len)
                    cli[key] = {"flags": flags, "default": kw.get("default"), "where": where, "abbrev": abbrev,
                                "required": kw.get("required") == "True" or not strs[0].startswith("-")}
                elif attr == "add_parser" and strs:
                    cli["command " + strs[0]] = {"flags": ["command " + strs[0]], "default": None, "where": where,
                                                 "required": False}
                elif attr in ("option", "argument") and ast.unparse(node.func.value) == "click" and strs:
                    flags = [s.split("/")[0] for s in strs if s.startswith("-")] or strs[:1]
                    key = max(flags, key=len)
                    cli[key] = {"flags": flags, "default": kw.get("default"), "where": where,
                                "required": attr == "argument" or kw.get("required") == "True"}
    return {"modules": modules, "env": env, "cli": cli, "meta": read_meta(root), "errors": errors}


def read_meta(root):
    meta = {"version": None, "requires_python": None, "name": None}
    pp = os.path.join(root, "pyproject.toml")
    if os.path.isfile(pp):
        text = open(pp, encoding="utf-8").read()
        project = re.search(r"^\[project\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
        block = project.group(1) if project else text
        for key, field in (("version", "version"), ("requires_python", "requires-python"), ("name", "name")):
            m = re.search(rf'^\s*{field}\s*=\s*["\']([^"\']+)["\']', block, re.M)
            if m:
                meta[key] = m.group(1)
    sp = os.path.join(root, "setup.py")
    if os.path.isfile(sp):
        text = open(sp, encoding="utf-8").read()
        for key, field in (("version", "version"), ("requires_python", "python_requires"), ("name", "name")):
            m = re.search(rf'{field}\s*=\s*["\']([^"\']+)["\']', text)
            if m and not meta[key]:
                meta[key] = m.group(1)
    if not meta["version"]:
        # __version__ in a package __init__.py first, then in any module (single-file tools)
        for path in sorted(python_files(root), key=lambda p: (not p.endswith("__init__.py"), p.count(os.sep), p)):
            m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', open(path, encoding="utf-8").read(), re.M)
            if m:
                meta["version"] = m.group(1)
                break
    return meta


# ---------------------------------------------------------------- comparing

def finding(kind, area, target, message, mention):
    return {"kind": kind, "area": area, "target": target, "message": message, "mention": mention}


def compare_params(target, short, old, new, out):
    oldn = {p["name"]: p for p in old}
    newn = {p["name"]: p for p in new}
    oldpos = [p["name"] for p in old if p["kind"] in ("posonly", "pos")]
    newpos = [p["name"] for p in new if p["kind"] in ("posonly", "pos")]
    renamed = {}
    for i, name in enumerate(oldpos):
        if name not in newn and i < len(newpos) and newpos[i] not in oldn:
            renamed[name] = newpos[i]
    gone = [p for p in old if p["name"] not in newn and p["name"] not in renamed and p["kind"] not in ("varargs", "varkw")]
    fresh = [q for q in new if q["name"] not in oldn and q["name"] not in renamed.values()
             and q["kind"] not in ("varargs", "varkw")]
    if len(gone) == 1 and len(fresh) == 1 and gone[0]["default"] == fresh[0]["default"]:
        renamed[gone[0]["name"]] = fresh[0]["name"]
    has_varkw = any(p["kind"] == "varkw" for p in new)
    for kind in ("varargs", "varkw"):
        o = [p for p in old if p["kind"] == kind]
        if o and not any(p["kind"] == kind for p in new):
            star = "*" if kind == "varargs" else "**"
            out.append(finding("breaking", "api", target, f"no longer accepts {star}{o[0]['name']}", [short]))
    for p in old:
        if p["kind"] in ("varargs", "varkw"):
            continue
        name = p["name"]
        if name in renamed:
            kw = " and made keyword-only" if newn[renamed[name]]["kind"] == "kwonly" and p["kind"] != "kwonly" else ""
            out.append(finding("breaking", "api", target,
                               f"parameter `{name}` renamed to `{renamed[name]}`{kw} (calls passing {name} fail)",
                               [short, name]))
            continue
        if name not in newn:
            extra = " (now swallowed by **kwargs and ignored)" if has_varkw else ""
            out.append(finding("breaking", "api", target, f"parameter `{name}` removed{extra}", [short, name]))
            continue
        q = newn[name]
        if p["kind"] in ("pos", "posonly") and q["kind"] == "kwonly":
            out.append(finding("breaking", "api", target, f"parameter `{name}` is now keyword-only", [short, name]))
        elif p["kind"] == "pos" and q["kind"] == "posonly":
            out.append(finding("breaking", "api", target, f"parameter `{name}` is now positional-only", [short, name]))
        elif p["kind"] in ("pos", "posonly") and q["kind"] in ("pos", "posonly") \
                and oldpos.index(name) != newpos.index(name):
            out.append(finding("breaking", "api", target,
                               f"parameter `{name}` moved from position {oldpos.index(name) + 1} to "
                               f"{newpos.index(name) + 1}", [short, name]))
        if p["default"] is not None and q["default"] is None and q["kind"] not in ("varargs", "varkw"):
            out.append(finding("breaking", "api", target, f"parameter `{name}` is now required", [short, name]))
        elif p["default"] is not None and q["default"] is not None and p["default"] != q["default"]:
            out.append(finding("behaviour", "api", target,
                               f"default of `{name}` changed: {p['default']} -> {q['default']}", [short, name]))
    for q in new:
        if q["name"] in oldn or q["name"] in renamed.values() or q["kind"] in ("varargs", "varkw"):
            continue
        if q["default"] is None:
            out.append(finding("breaking", "api", target, f"new required parameter `{q['name']}`",
                               [short, q["name"]]))
        else:
            out.append(finding("added", "api", target, f"new optional parameter `{q['name']}={q['default']}`",
                               [short, q["name"]]))


def compare(old, new):
    out = []
    om, nm = old["modules"], new["modules"]
    for mod in sorted(om):
        if mod not in nm:
            out.append(finding("breaking", "api", mod, "module removed (imports of it fail)", [mod.split(".")[-1]]))
            continue
        o, n = om[mod], nm[mod]
        for name in sorted(o["public"] - n["public"]):
            parents = [mod.rsplit(".", i)[0] for i in range(1, mod.count(".") + 1)]
            if any(p in om and p in nm and name in om[p]["public"] and name not in nm[p]["public"] for p in parents):
                continue  # already reported where users import it from
            what = "function" if any(name in m["functions"] for m in om.values()) else \
                "class" if any(name in m["classes"] for m in om.values()) else "name"
            out.append(finding("breaking", "api", f"{mod}.{name}",
                               f"{what} removed (`from {mod} import {name}` fails)", [name]))
        for name in sorted(n["public"] - o["public"]):
            parents = [mod.rsplit(".", i)[0] for i in range(1, mod.count(".") + 1)]
            if any(p in nm and name in nm[p]["public"] and not (p in om and name in om[p]["public"]) for p in parents):
                continue
            out.append(finding("added", "api", f"{mod}.{name}", "new", [name]))
        for name in sorted(o["public"] & n["public"]):
            target = f"{mod}.{name}"
            if name in o["functions"] and name in n["functions"]:
                compare_params(target + "()", name, o["functions"][name], n["functions"][name], out)
            elif name in o["classes"] and name in n["classes"]:
                oc, nc = o["classes"][name], n["classes"][name]
                for meth in sorted(set(oc["methods"]) - set(nc["methods"])):
                    if meth not in nc["attrs"]:
                        out.append(finding("breaking", "api", f"{target}.{meth}()", "method removed", [meth]))
                for meth in sorted(set(nc["methods"]) - set(oc["methods"])):
                    if not meth.startswith("_"):
                        out.append(finding("added", "api", f"{target}.{meth}()", "new method", [meth]))
                for meth in sorted(set(oc["methods"]) & set(nc["methods"])):
                    label = name if meth == "__init__" else meth
                    compare_params(f"{target}()" if meth == "__init__" else f"{target}.{meth}()", label,
                                   oc["methods"][meth], nc["methods"][meth], out)
                for attr in sorted(set(oc["attrs"]) - set(nc["attrs"]) - set(nc["methods"])):
                    out.append(finding("breaking", "api", f"{target}.{attr}", "attribute removed", [attr]))
                for base in oc["bases"]:
                    if base not in nc["bases"] and base not in ("object",):
                        out.append(finding("breaking", "api", target,
                                           f"no longer a subclass of {base} (except/isinstance checks change)",
                                           [name, base.split(".")[-1]]))
            if name in o["constants"] and name in n["constants"] and o["constants"][name] != n["constants"][name]:
                out.append(finding("behaviour", "api", target,
                                   f"value changed: {o['constants'][name]} -> {n['constants'][name]}", [name]))

    oc, nc = old["cli"], new["cli"]
    new_flags = {f: k for k, v in nc.items() for f in v["flags"]}
    old_flag_set = {f for v in oc.values() for f in v["flags"]}
    gone_cli = [k for k, v in oc.items() if not any(f in new_flags for f in v["flags"])]
    new_cli = [k for k, v in nc.items() if not any(f in old_flag_set for f in v["flags"])]
    for key, v in sorted(oc.items()):
        if not any(f in new_flags for f in v["flags"]):
            label = key if key.startswith("command ") else f"option {key}"
            prefix_of = [f for k2, v2 in nc.items() if v2.get("abbrev") and v2["where"] == v["where"]
                         for f in v2["flags"] if key.startswith("--") and f.startswith(key) and f != key]
            if len(prefix_of) == 1:
                out.append(finding("behaviour", "cli", key,
                                   f"{label} removed, but argparse still accepts it as an abbreviation of "
                                   f"{prefix_of[0]}: it breaks as soon as another option starts with {key}",
                                   [key.replace("command ", "")]))
                continue
            hint = f"; replaced by {new_cli[0]}?" if len(gone_cli) == 1 and len(new_cli) == 1 else ""
            out.append(finding("breaking", "cli", key, f"{label} removed (scripts using it fail{hint})",
                               [key.replace("command ", "")]))
            continue
        nk = new_flags[next(f for f in v["flags"] if f in new_flags)]
        if v["default"] != nc[nk]["default"]:
            out.append(finding("behaviour", "cli", key, f"default changed: {v['default']} -> {nc[nk]['default']}",
                               [key]))
        if nc[nk]["required"] and not v["required"]:
            out.append(finding("breaking", "cli", key, "now required", [key]))
    old_flags = {f for v in oc.values() for f in v["flags"]}
    for key, v in sorted(nc.items()):
        if not any(f in old_flags for f in v["flags"]):
            kind = "breaking" if v["required"] and not key.startswith("command ") else "added"
            label = key if key.startswith("command ") else f"option {key}"
            out.append(finding(kind, "cli", key, f"new required {label}" if kind == "breaking" else f"new {label}",
                               [key.replace("command ", "")]))

    oe, ne = old["env"], new["env"]
    gone_env, new_env = sorted(set(oe) - set(ne)), sorted(set(ne) - set(oe))
    for var in gone_env:
        hint = f" ({new_env[0]} is read instead?)" if len(gone_env) == 1 and len(new_env) == 1 else ""
        out.append(finding("breaking", "env", var, f"no longer read: setting it now does nothing{hint}", [var]))
    for var in sorted(set(ne) - set(oe)):
        kind = "breaking" if ne[var]["required"] else "added"
        out.append(finding(kind, "env", var, "new required environment variable" if kind == "breaking"
                           else "new environment variable", [var]))

    orq, nrq = old["meta"]["requires_python"], new["meta"]["requires_python"]
    if orq != nrq and nrq:
        lo = lambda s: tuple(int(x) for x in re.findall(r">=\s*(\d+)\.(\d+)", s or "")[0]) \
            if re.search(r">=\s*\d+\.\d+", s or "") else (0, 0)
        if lo(nrq) > lo(orq):
            out.append(finding("breaking", "python", "requires-python", f"raised: {orq or 'any'} -> {nrq}",
                               [".".join(map(str, lo(nrq)))]))
    return out


# ---------------------------------------------------------------- changelog and version

def changelog_section(path, version):
    text = open(path, encoding="utf-8").read()
    heads = [m for m in re.finditer(r"^(#{1,3}\s.*|.+\n[=-]{3,})$", text, re.M)]
    ver_heads = [m for m in heads if re.search(r"\d+\.\d+", m.group(0))]
    chosen = None
    if version:
        chosen = next((m for m in ver_heads if re.search(rf"(?<![\d.]){re.escape(version)}(?![\d.])", m.group(0))), None)
    note = ""
    if chosen is None and ver_heads:
        chosen = ver_heads[0]
        note = f" (no heading for {version}; used the top one)" if version else ""
    if chosen is None:
        return text, "whole file", note
    nxt = next((m for m in ver_heads if m.start() > chosen.start()), None)
    body = text[chosen.start(): nxt.start() if nxt else len(text)]
    return body, chosen.group(0).strip().splitlines()[0], note


def mentioned(section, words):
    for w in words:
        if not re.search(rf"(?<![\w-]){re.escape(w)}(?![\w])", section, re.I):
            return False
    return True


def parse_version(v):
    m = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", v or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def required_bump(findings, old_v):
    major0 = old_v and old_v[0] == 0
    if any(f["kind"] == "breaking" for f in findings):
        return "minor" if major0 else "major"
    if any(f["kind"] == "added" for f in findings):
        return "minor"
    return "patch"


def actual_bump(o, n):
    if not o or not n or n <= o:
        return None
    return "major" if n[0] > o[0] else "minor" if n[1] > o[1] else "patch"


def next_version(o, bump):
    if bump == "major":
        return f"{o[0] + 1}.0.0"
    if bump == "minor":
        return f"{o[0]}.{o[1] + 1}.0"
    return f"{o[0]}.{o[1]}.{o[2] + 1}"


# ---------------------------------------------------------------- main

LABEL = {"breaking": "BREAKING", "behaviour": "BEHAVIOUR CHANGES", "added": "ADDED"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", help="folder or git ref of the previous release")
    ap.add_argument("new", help="folder or git ref of the new release")
    ap.add_argument("--changelog", help="changelog / release notes file to check")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    tmp = tempfile.mkdtemp(prefix="apidiff-")
    old_root, old_label = materialize(a.old, tmp)
    new_root, new_label = materialize(a.new, tmp)
    old, new = read_tree(old_root), read_tree(new_root)
    if not old["modules"] and not old["cli"]:
        print(f"apidiff: no Python modules found in {old_label}", file=sys.stderr)
        sys.exit(2)

    findings = compare(old, new)
    section = heading = note = None
    if a.changelog:
        cl = a.changelog if os.path.isabs(a.changelog) or os.path.isfile(a.changelog) \
            else os.path.join(new_root, a.changelog)
        if not os.path.isfile(cl):
            print(f"apidiff: changelog not found: {a.changelog}", file=sys.stderr)
            sys.exit(2)
        section, heading, note = changelog_section(cl, new["meta"]["version"])
        for f in findings:
            f["in_changelog"] = mentioned(section, f["mention"])

    ov, nv = parse_version(old["meta"]["version"]), parse_version(new["meta"]["version"])
    need = required_bump(findings, ov)
    got = actual_bump(ov, nv)
    order = ["patch", "minor", "major"]
    if ov and nv:
        version_ok = got is not None and order.index(got) >= order.index(need)
    else:
        version_ok = True  # can't tell; the report says so
    shutil.rmtree(tmp, ignore_errors=True)

    if a.json:
        print(json.dumps({"old": old_label, "new": new_label, "old_version": old["meta"]["version"],
                          "new_version": new["meta"]["version"], "required_bump": need, "actual_bump": got,
                          "findings": findings, "changelog_heading": heading}, indent=2))
    else:
        name = new["meta"]["name"] or os.path.basename(os.path.abspath(a.new.rstrip("/\\"))) if os.path.isdir(a.new) \
            else new["meta"]["name"] or "release"
        print(f"breaking-news: {name} {old['meta']['version'] or '?'} -> {new['meta']['version'] or '?'}"
              f"   ({old_label} vs {new_label})".strip())
        for err in old["errors"] + new["errors"]:
            print(f"  (skipped, cannot parse: {err})")
        for kind in ("breaking", "behaviour", "added"):
            fs = [f for f in findings if f["kind"] == kind]
            if not fs:
                continue
            print(f"\n{LABEL[kind]} ({len(fs)})" + ("   [in the notes?]" if a.changelog else ""))
            for f in fs:
                mark = ("yes " if f["in_changelog"] else "NO  ") if a.changelog else ""
                print(f"  {mark}{f['target']}: {f['message']}")
        if not findings:
            print("\nNo changes to the public API, CLI, environment variables or Python requirement.")
        print()
        must = [f for f in findings if f["kind"] in ("breaking", "behaviour")]
        if a.changelog:
            added = [f for f in findings if f["kind"] == "added"]
            got_must = sum(f["in_changelog"] for f in must)
            got_added = sum(f["in_changelog"] for f in added)
            print(f"Changelog section \"{heading}\"{note}:")
            print(f"  names {got_must} of {len(must)} breaking and behaviour changes, {got_added} of {len(added)} additions")
            if any(f["kind"] == "breaking" for f in findings) and not re.search(r"breaking", section, re.I):
                print("  has no 'Breaking changes' heading or mention")
        if ov and nv:
            if got is None:
                print(f"Version: still {new['meta']['version']} (not above {old['meta']['version']}); "
                      f"these changes need a {need} bump: {next_version(ov, need)}.")
            elif version_ok:
                print(f"Version: {old['meta']['version']} -> {new['meta']['version']} ({got} bump) is enough.")
            else:
                print(f"Version: {old['meta']['version']} -> {new['meta']['version']} is a {got or 'no'} bump; "
                      f"these changes need a {need} bump: {next_version(ov, need)}.")
        else:
            print(f"Version: could not read both versions; these changes need a {need} bump.")

    ok = version_ok and (not a.changelog or all(f["in_changelog"] for f in findings
                                                if f["kind"] in ("breaking", "behaviour")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
