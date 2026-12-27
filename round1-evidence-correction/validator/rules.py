# -*- coding: utf-8 -*-
"""Executable Validator rules for Q12-SPEC-TOOLING-ROUND1.

Statuses:
  PASS    - structural, identity, reference and approved invariants only;
            explicitly NOT a production certification or trust authentication.
  FAIL    - illegal structure, identity, reference or approved invariant.
  BLOCKED - unadjudicated / UNRESOLVED_SPEC semantics; development must not invent rules.
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "generator"))
from spec_core import (APPROVED_OBJECTS, APPROVED_RULE_IDS, ID_FIELD, MAIN_OBJECTS,
                       PROVENANCE, ROOT, STATE_DIMENSIONS, SUPPORT_OBJECTS, canonical_bytes,
                       expected_object_id, load_rules, load_schema, sha256_bytes, validate_schema)


def _by_id(bundle, obj_type):
    return {o[ID_FIELD[obj_type]]: o for o in bundle["objects"].get(obj_type, [])
            if isinstance(o, dict) and ID_FIELD[obj_type] in o}


def validate_bundle(bundle):
    checks = []
    unresolved = []

    def add(code, ok, detail=""):
        checks.append({"code": code, "status": "PASS" if ok else "FAIL", "detail": detail})

    def block(rule_id, detail=""):
        if rule_id not in unresolved:
            unresolved.append(rule_id)
        checks.append({"code": "U_" + rule_id, "status": "BLOCKED", "detail": detail})

    # S00 bundle envelope and approved entity boundary
    keys = sorted(bundle.get("objects", {}).keys())
    extra = [k for k in keys if k not in APPROVED_OBJECTS]
    add("S00_approved_object_boundary", not extra and bundle.get("spec_scope") == "Q12-SPEC-TOOLING-ROUND1",
        {"main": list(MAIN_OBJECTS), "support": list(SUPPORT_OBJECTS), "extra": extra,
         "spec_scope": bundle.get("spec_scope")})
    add("S00_no_unresolved_symbolic_refs", not bundle.get("unresolved_symbolic_refs"),
        {"unresolved_symbolic_refs": bundle.get("unresolved_symbolic_refs", [])})

    # S01 executable schema validation
    for t in APPROVED_OBJECTS:
        sch = load_schema("%s.schema.json" % t)
        for i, obj in enumerate(bundle.get("objects", {}).get(t, [])):
            errs = validate_schema(obj, sch)
            add("S01_%s[%d]" % (t, i), not errs, {"errors": errs})

    # I01 deterministic identity recomputation
    for t in APPROVED_OBJECTS:
        for obj in bundle.get("objects", {}).get(t, []):
            if not isinstance(obj, dict) or ID_FIELD[t] not in obj:
                continue
            exp = expected_object_id(t, obj)
            add("I01_%s_%s" % (t, obj[ID_FIELD[t]]), obj[ID_FIELD[t]] == exp,
                {"declared": obj[ID_FIELD[t]], "expected": exp})

    idx = {t: _by_id(bundle, t) for t in APPROVED_OBJECTS}
    all_ids = {oid for d in idx.values() for oid in d}

    # R01 reference integrity
    ref_map = {
        "PendingFileRecord": {"file_ref": "FileReference", "owner_ref": "OwnerIdentity"},
        "FileVerificationRecord": {"artifact_ref": "FileArtifact",
                                   "recorded_by_owner_ref": "OwnerIdentity"},
        "SnapshotManifest": {"created_by_owner_ref": "OwnerIdentity",
                             "signature_ref": "TrustAnchorRecord"},
        "OwnerDecision": {"decided_by_owner_ref": "OwnerIdentity"},
    }
    ref_errors = []
    for t in APPROVED_OBJECTS:
        for obj in bundle["objects"].get(t, []):
            if not isinstance(obj, dict):
                continue
            for field, target_type in ref_map.get(t, {}).items():
                v = obj.get(field)
                if v is None:
                    continue
                if v not in idx[target_type]:
                    ref_errors.append("%s.%s -> %s (missing in %s)" % (t, field, v, target_type))
            for field in ("source_refs", "artifact_refs"):
                for v in obj.get(field, []) or []:
                    if v not in idx["FileReference"]:
                        ref_errors.append("%s.%s -> %s (missing FileReference)" % (t, field, v))
            if t == "SnapshotManifest" and obj.get("source_snapshot_ref") is not None:
                v = obj["source_snapshot_ref"]
                if v not in idx["FileReference"]:
                    ref_errors.append("SnapshotManifest.source_snapshot_ref -> %s (missing FileReference)" % v)
            if t == "OwnerDecision":
                for v in obj.get("target_refs", []):
                    if v not in all_ids:
                        ref_errors.append("OwnerDecision.target_refs -> %s (missing target)" % v)
            if t == "FileReference":
                tk, tid = obj.get("target_kind"), obj.get("target_id")
                if tk not in APPROVED_OBJECTS or tid not in idx.get(tk, {}):
                    ref_errors.append("FileReference target %s:%s missing" % (tk, tid))
                else:
                    target = idx[tk][tid]
                    exp_sha = (target["content_sha256"] if tk == "FileArtifact"
                               else sha256_bytes(canonical_bytes(target)))
                    if obj.get("target_sha256") is not None and obj["target_sha256"] != exp_sha:
                        ref_errors.append("FileReference %s target_sha256 mismatch" % obj.get(ID_FIELD[t]))
                    if obj.get("provenance") == "RAW_FACT" and not (
                            tk == "FileArtifact" and target.get("provenance") == "RAW_FACT"):
                        ref_errors.append("FileReference %s RAW_FACT provenance mismatch" % obj.get(ID_FIELD[t]))
                    if obj.get("provenance") == "ADJUDICATION" and not (
                            tk == "FileArtifact" and target.get("provenance") == "ADJUDICATION"):
                        ref_errors.append("FileReference %s ADJUDICATION provenance mismatch" % obj.get(ID_FIELD[t]))
    add("R01_reference_integrity", not ref_errors, {"errors": ref_errors})

    # F01-F05 FileArtifact two-phase approved invariants
    refs = idx["FileReference"]
    arts = idx["FileArtifact"]
    cycles = []
    for aid, a in arts.items():
        seen = set()
        stack = [aid]
        while stack:
            cur = stack.pop()
            if cur in seen:
                cycles.append(aid)
                break
            seen.add(cur)
            art = arts.get(cur)
            if not art:
                continue
            for rid in art.get("source_refs", []):
                r = refs.get(rid)
                if r and r.get("target_kind") == "FileArtifact" and r.get("target_id") in arts:
                    stack.append(r["target_id"])
    add("F01_no_identity_cycle", not cycles, {"cycles": sorted(set(cycles))})

    raw_writeback = []
    for aid, a in arts.items():
        if a.get("provenance") == "RAW_FACT" and a.get("source_refs"):
            raw_writeback.append("%s RAW_FACT has source_refs" % aid)
    for fv in bundle["objects"].get("FileVerificationRecord", []):
        a = arts.get(fv.get("artifact_ref"))
        if a and fv.get("observed_sha256") != a.get("content_sha256"):
            raw_writeback.append("FileVerificationRecord %s observed_sha256 != artifact %s content_sha256"
                                 % (fv.get("record_id"), fv.get("artifact_ref")))
    add("F02_no_raw_fact_writeback", not raw_writeback, {"errors": raw_writeback})
    add("F03_first_verification_identity_computable",
        all(a.get(ID_FIELD["FileArtifact"]) == expected_object_id("FileArtifact", a) for a in arts.values()),
        {"artifact_count": len(arts)})
    mutable_fields = ("verification_state", "verification_seq", "status", "adoption_status",
                      "approved", "proven", "signature_verified")
    mutable_hits = [aid for aid, a in arts.items() if any(k in a for k in mutable_fields)]
    add("F04_fileartifact_no_mutable_state", not mutable_hits, {"hits": mutable_hits})
    phase_errors = []
    phase1 = {fv.get("artifact_ref") for fv in bundle["objects"].get("FileVerificationRecord", [])
              if fv.get("phase") == "PHASE_1"}
    for fv in bundle["objects"].get("FileVerificationRecord", []):
        owner = idx["OwnerIdentity"].get(fv.get("recorded_by_owner_ref"))
        if not owner or owner.get("authorized_for_adjudication") is not True:
            phase_errors.append("%s unauthorized recorder" % fv.get("record_id"))
        if fv.get("phase") == "PHASE_2" and fv.get("artifact_ref") not in phase1:
            phase_errors.append("%s PHASE_2 without PHASE_1" % fv.get("record_id"))
    add("F05_two_phase_structure", not phase_errors, {"errors": phase_errors})

    # M01 SnapshotManifest ROOT/DERIVED + signature claim scope
    sm_errors = []
    for sm in bundle["objects"].get("SnapshotManifest", []):
        kind = sm.get("snapshot_kind")
        sref, sstat = sm.get("source_snapshot_ref"), sm.get("source_snapshot_status")
        if kind == "ROOT":
            if sref is not None or sstat != "NOT_APPLICABLE_ROOT":
                sm_errors.append("ROOT %s has source ref/status" % sm.get("manifest_id"))
        elif kind == "DERIVED":
            r = refs.get(sref)
            if sref is None or r is None or r.get("target_kind") != "SnapshotManifest" \
                    or r.get("target_id") not in idx["SnapshotManifest"] or sstat != "REF_PRESENT":
                sm_errors.append("DERIVED %s invalid source_snapshot_ref/status" % sm.get("manifest_id"))
        if "signature_status" in sm and sm.get("signature_status") != "STRUCTURE_ONLY_NOT_AUTHENTICATED":
            sm_errors.append("%s claims trust authentication" % sm.get("manifest_id"))
    add("M01_snapshot_source_and_signature_scope", not sm_errors, {"errors": sm_errors})

    # D01 OwnerDecision authority and approved rule ids
    d_errors = []
    for dec in bundle["objects"].get("OwnerDecision", []):
        owner = idx["OwnerIdentity"].get(dec.get("decided_by_owner_ref"))
        if not owner or owner.get("authorized_for_adjudication") is not True:
            d_errors.append("%s unauthorized decider" % dec.get("decision_id"))
    add("D01_decision_authority_and_approved_rules", not d_errors, {"errors": d_errors})

    # P01 data/state principles (216/144 mapping violation is BLOCKED, not self-adjudicated FAIL)
    pa = bundle.get("principle_assertions", {})
    p_ok = (pa.get("five_state_dimensions_independent") is True
            and pa.get("historical_proven_not_inherited") is True
            and pa.get("no_production_semantics_invented") is True)
    add("P01_data_state_principles", p_ok, {"principle_assertions": pa,
        "independent_dimensions": list(STATE_DIMENSIONS), "provenance": list(PROVENANCE)})
    if pa.get("obligations_216_144_not_mapped") is not True:
        block("SPEC-PR-216-144", "obligations_216_144_not_mapped is not True")

    # U01-U03 unresolved semantics -> BLOCKED
    rule_by_trigger = {r["trigger"]: r["id"] for r in load_rules()["rules"]}
    triggers = list(bundle.get("unresolved_triggers", []))
    for dec in bundle["objects"].get("OwnerDecision", []):
        triggers.extend(dec.get("semantic_triggers", []))
        for rid in dec.get("declared_rule_ids", []):
            if rid.startswith("D-") and rid not in APPROVED_RULE_IDS:
                triggers.append("D04_TO_D21_ADJUDICATION")
    for t in triggers:
        rid = rule_by_trigger.get(t)
        if rid:
            block(rid, "trigger=%s" % t)
        else:
            block("SPEC-OD-OTHER", "unknown_undefined_trigger=%s" % t)
    if bundle["objects"].get("FileVerificationRecord"):
        block("SPEC-FA-SEQ", "verification_seq allocation has no approved definition; structural checks only")
        block("SPEC-FA-STATE-DERIVATION", "verification state derivation has no approved definition")
        block("SPEC-FA-REVOCATION", "revocation propagation has no approved definition")
        block("SPEC-FA-CONCURRENCY", "concurrency conflict handling has no approved definition")
    if bundle["objects"].get("PendingFileRecord"):
        block("SPEC-PENDING-RESOLUTION", "pending file resolution has no approved non-adjudication semantics")

    fails = [c["code"] for c in checks if c["status"] == "FAIL"]
    if fails:
        status = "FAIL"
    elif unresolved:
        status = "BLOCKED"
    else:
        status = "PASS"
    return {
        "schema": "q12-spec-tooling-round1-validation-result/v1",
        "case_id": bundle.get("case_id"),
        "status": status,
        "claim_scope": ("STRUCTURAL_IDENTITY_REFERENCE_APPROVED_INVARIANTS_ONLY_NOT_PRODUCTION_CERTIFICATION"
                        if status == "PASS" else "NOT_CERTIFIED"),
        "check_count": len(checks),
        "passed": sum(1 for c in checks if c["status"] == "PASS"),
        "failed": fails,
        "unresolved_spec_ids": unresolved,
        "checks": checks,
    }


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if os.path.commonpath([root, os.path.abspath(args.out)]) != root:
        raise SystemExit("BLOCKED: output outside D:\\q12")
    if os.path.commonpath([root, os.path.abspath(args.bundle)]) != root:
        raise SystemExit("BLOCKED: input outside D:\\q12")
    with open(args.bundle, encoding="utf-8") as f:
        bundle = json.load(f)
    result = validate_bundle(bundle)
    from audit_io import log_write, resolve as resolve_boundary
    vrel = os.path.relpath(args.out, root).replace("\\", "/")
    vpath = resolve_boundary(vrel)
    os.makedirs(os.path.dirname(vpath), exist_ok=True)
    with open(vpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    log_write(vrel, "CREATE", "validator/validate.py")
    print(json.dumps({"case_id": result["case_id"], "status": result["status"],
                      "passed": result["passed"], "checks": result["check_count"],
                      "failed": result["failed"], "unresolved_spec_ids": result["unresolved_spec_ids"]},
                     ensure_ascii=False))
    return {"PASS": 0, "FAIL": 2, "BLOCKED": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
