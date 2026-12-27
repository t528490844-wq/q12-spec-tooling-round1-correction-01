# -*- coding: utf-8 -*-
"""Deterministic Generator for Q12-SPEC-TOOLING-ROUND1.

Input: fixture input.json (symbolic @TYPE:KEY references).
Output: canonical bundle.json, identities.json, core-output.json, and optional
generator-repeat.json (--repeat 2). No writes outside D:\\q12.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec_core import (APPROVED_OBJECTS, ID_FIELD, ROOT, canonical_bytes, expected_object_id,
                       identity_digest, sha256_bytes)
from audit_io import log_write, resolve as resolve_boundary

SYMBOLIC = re.compile(r"^@([A-Za-z]+):([A-Za-z0-9_.-]+)$")


def _resolve_value(val, known):
    if isinstance(val, str):
        m = SYMBOLIC.match(val)
        if m:
            t, k = m.group(1), m.group(2)
            return known.get((t, k))
        return val
    if isinstance(val, list):
        return [_resolve_value(x, known) for x in val]
    if isinstance(val, dict):
        return {k: _resolve_value(v, known) for k, v in val.items()}
    return val


def _pending_symbols(val):
    out = set()
    if isinstance(val, str):
        m = SYMBOLIC.match(val)
        if m:
            out.add((m.group(1), m.group(2)))
    elif isinstance(val, list):
        for x in val:
            out |= _pending_symbols(x)
    elif isinstance(val, dict):
        for x in val.values():
            out |= _pending_symbols(x)
    return out


def generate(spec):
    """Return (bundle, identities, diagnostics). Pure deterministic function."""
    case_id = spec["case_id"]
    objects_in = spec["objects"]
    opts = spec.get("generator_options", {})
    known = {}
    resolved = {}
    pending = {}
    for t in APPROVED_OBJECTS:
        for item in objects_in.get(t, []):
            key = item["key"]
            raw = {k: v for k, v in item.items() if k != "key"}
            if t == "FileReference" and "target_key" in raw:
                tk = raw.pop("target_key")
                raw["target_id"] = "@%s:%s" % (raw["target_kind"], tk)
            raw["object_type"] = t
            pending[(t, key)] = raw
    order = []
    while pending:
        progressed = False
        for k in sorted(pending, key=lambda x: (x[0], x[1])):
            raw = pending[k]
            syms = _pending_symbols(raw)
            if all(s in known for s in syms):
                obj = _resolve_value(raw, known)
                t, key = k
                for okey, oval in opts.get("ref_overrides", {}).items():
                    if okey == "%s:%s" % (t, key) and isinstance(oval, dict):
                        for field, fval in oval.items():
                            obj[field] = fval
                # deterministic target_sha256 for FileReference (must precede identity computation)
                if t == "FileReference" and isinstance(obj.get("target_id"), str):
                    target = None
                    for other in resolved.get(obj["target_kind"], []):
                        if other[ID_FIELD[obj["target_kind"]]] == obj["target_id"]:
                            target = other
                            break
                    if target is not None:
                        if obj["target_kind"] == "FileArtifact":
                            obj["target_sha256"] = target["content_sha256"]
                        else:
                            obj["target_sha256"] = sha256_bytes(canonical_bytes(target))
                oid = expected_object_id(t, obj)
                if key in opts.get("break_identity_for", []):
                    oid = oid[:-1] + ("0" if oid[-1] != "0" else "1")
                obj[ID_FIELD[t]] = oid
                known[k] = oid
                resolved.setdefault(t, []).append(obj)
                order.append("%s:%s" % (t, key))
                del pending[k]
                progressed = True
        if not progressed:
            break
    unresolved = sorted("%s:%s" % (t, k) for t, k in pending)
    bundle = {
        "bundle_id": "BND-%s" % sha256_bytes(canonical_bytes({"case_id": case_id, "order": order}))[:32],
        "schema_version": "q12-spec-tooling-r10.1/1",
        "spec_scope": "Q12-SPEC-TOOLING-ROUND1",
        "case_id": case_id,
        "generator_options": opts,
        "principle_assertions": spec.get("principle_assertions", {
            "five_state_dimensions_independent": True,
            "obligations_216_144_not_mapped": True,
            "historical_proven_not_inherited": True,
            "no_production_semantics_invented": True,
        }),
        "unresolved_triggers": spec.get("unresolved_triggers", []),
        "objects": {t: sorted(resolved.get(t, []), key=lambda o: o[ID_FIELD[t]])
                    for t in APPROVED_OBJECTS},
        "unresolved_symbolic_refs": unresolved,
    }
    if opts.get("add_unknown_object_type"):
        bundle["objects"]["UNAPPROVED_ENTITY"] = [{"object_type": "UNAPPROVED_ENTITY"}]
    identities = {
        "case_id": case_id,
        "identities": {entry: {"object_id": known[tuple(entry.split(":", 1))],
                               "identity_sha256": identity_digest(
                                   entry.split(":", 1)[0],
                                   next(o for o in resolved[entry.split(":", 1)[0]]
                                        if o[ID_FIELD[entry.split(":", 1)[0]]] == known[tuple(entry.split(":", 1))]))}
                       for entry in order},
        "generation_order": order,
        "unresolved_symbolic_refs": unresolved,
    }
    return bundle, identities, unresolved


def load_spec(path):
    """Load a fixture input, resolving chained base overlays down to fixtures/base.json."""
    path = os.path.abspath(path)
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    if os.path.basename(path) == "base.json":
        return spec
    base_name = spec.get("base", "base")
    base_path = os.path.join(os.path.dirname(path), base_name + ".json")
    base = load_spec(base_path)
    out = json.loads(json.dumps(base))
    out["case_id"] = spec["case_id"]
    out["expected_status"] = spec.get("expected_status", base.get("expected_status"))
    out["expected_codes"] = spec.get("expected_codes", [])
    out["generator_options"] = dict(base.get("generator_options", {}))
    out["generator_options"].update(spec.get("generator_options", {}))
    out["unresolved_triggers"] = list(base.get("unresolved_triggers", [])) + list(spec.get("unresolved_triggers", []))
    out["principle_assertions"] = dict(base.get("principle_assertions", {}))
    out["principle_assertions"].update(spec.get("principle_assertions", {}))
    objs = json.loads(json.dumps(base.get("objects", {})))
    deletes = spec.get("delete_objects", {})
    for t, dkeys in deletes.items():
        objs[t] = [x for x in objs.get(t, []) if x["key"] not in set(dkeys)]
    for t, items in spec.get("objects", {}).items():
        by_key = {x["key"]: x for x in objs.get(t, [])}
        for item in items:
            by_key[item["key"]] = item
        objs[t] = [by_key[k] for k in sorted(by_key)]
    out["objects"] = objs
    return out


def write_outputs(spec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    bundle, identities, unresolved = generate(spec)
    files = {
        "bundle.json": canonical_bytes(bundle),
        "identities.json": canonical_bytes(identities),
        "core-output.json": canonical_bytes({
            "case_id": spec["case_id"],
            "canonical_rule": "UTF-8; sort_keys=True; separators=(',', ':'); allow_nan=False; trailing LF",
            "bundle_bytes": len(canonical_bytes(bundle)),
            "bundle_sha256": sha256_bytes(canonical_bytes(bundle)),
            "identities_bytes": len(canonical_bytes(identities)),
            "identities_sha256": sha256_bytes(canonical_bytes(identities)),
            "object_count": sum(len(v) for v in bundle["objects"].values()
                                if isinstance(v, list) and v and isinstance(v[0], dict)
                                and "object_type" in v[0]),
            "unresolved_symbolic_refs": unresolved,
        }),
    }
    for name, data in files.items():
        rel = os.path.relpath(os.path.join(out_dir, name), ROOT).replace("\\", "/")
        p = resolve_boundary(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        log_write(rel, "CREATE", "generator/generate.py")
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repeat", type=int, default=1)
    args = ap.parse_args()
    root = os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if os.path.commonpath([root, os.path.abspath(args.out)]) != root:
        raise SystemExit("BLOCKED: output outside D:\\q12")
    spec = load_spec(args.input)
    files = write_outputs(spec, args.out)
    repeat_report = None
    if args.repeat > 1:
        runs = []
        for i in range(args.repeat):
            r = write_outputs(spec, os.path.join(args.out, "repeat_%d" % (i + 1)))
            runs.append({k: {"bytes": len(v), "sha256": sha256_bytes(v)} for k, v in r.items()})
        identical = all(runs[0] == r for r in runs[1:])
        repeat_report = {"case_id": spec["case_id"], "repeats": args.repeat,
                         "all_identical": identical, "runs": runs,
                         "core_bundle_bytes": files["bundle.json"] and len(files["bundle.json"]),
                         "core_bundle_sha256": sha256_bytes(files["bundle.json"])}
        rrel = os.path.relpath(os.path.join(args.out, "generator-repeat.json"), ROOT).replace("\\", "/")
        rp = resolve_boundary(rrel)
        with open(rp, "wb") as f:
            f.write(canonical_bytes(repeat_report))
        log_write(rrel, "CREATE", "generator/generate.py")
    print(json.dumps({"case_id": spec["case_id"],
                      "core_bundle_bytes": len(files["bundle.json"]),
                      "core_bundle_sha256": sha256_bytes(files["bundle.json"]),
                      "repeat_identical": repeat_report["all_identical"] if repeat_report else None},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
