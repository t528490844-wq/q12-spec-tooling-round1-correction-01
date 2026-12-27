# -*- coding: utf-8 -*-
"""Deterministic fixture builder for Q12-SPEC-TOOLING-ROUND1."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_io import write_json
from spec_core import ROOT

RAW_SHA = "11" * 32
DER_SHA = "22" * 32
BAD_SHA = "33" * 32
DELETED = {"SnapshotManifest": ["snm_root"], "OwnerDecision": ["dec_01"], "FileReference": ["ref_root_snapshot"]}

CASES = {}


def case(cid, status, codes=None, **kw):
    CASES[cid] = dict(case_id=cid, expected_status=status, expected_codes=codes or [], **kw)


case("normal-root", "PASS", ["S00_approved_object_boundary", "R01_reference_integrity",
                             "F01_no_identity_cycle", "F02_no_raw_fact_writeback",
                             "F03_first_verification_identity_computable",
                             "F04_fileartifact_no_mutable_state", "F05_two_phase_structure",
                             "M01_snapshot_source_and_signature_scope",
                             "D01_decision_authority_and_approved_rules", "P01_data_state_principles"])
case("normal-derived", "PASS", ["M01_snapshot_source_and_signature_scope"],
     base="normal-root",
     objects={"SnapshotManifest": [
         {"key": "snm_derived", "schema_version": "q12-spec-tooling-r10.1/1",
          "snapshot_kind": "DERIVED", "source_snapshot_ref": "@FileReference:ref_root_snapshot",
          "source_snapshot_status": "REF_PRESENT", "created_by_owner_ref": "@OwnerIdentity:owner_a",
          "artifact_refs": ["@FileReference:ref_derived"], "signature_ref": "@TrustAnchorRecord:anchor_a", "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}]})
case("boundary-empty-lists", "PASS", ["M01_snapshot_source_and_signature_scope"],
     base="normal-root",
     objects={"SnapshotManifest": [
         {"key": "snm_root", "schema_version": "q12-spec-tooling-r10.1/1",
          "snapshot_kind": "ROOT", "source_snapshot_ref": None,
          "source_snapshot_status": "NOT_APPLICABLE_ROOT",
          "created_by_owner_ref": "@OwnerIdentity:owner_a", "artifact_refs": [],
          "signature_ref": None, "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}]},
     delete_objects={"FileReference": ["ref_root_snapshot"]})
case("boundary-minimal-objects", "PASS", ["S00_approved_object_boundary"],
     base="normal-root", delete_objects=DELETED)

# Illegal structure / identity / reference
case("illegal-structure-unknown-type", "FAIL", ["S00_approved_object_boundary"],
     base="normal-root", generator_options={"add_unknown_object_type": True})
case("illegal-structure-mutable-state", "FAIL", ["S01_FileArtifact[0]", "F04_fileartifact_no_mutable_state"],
     base="normal-root", objects={"FileArtifact": [
         {"key": "art_derived", "logical_name": "derived/snapshot_01.json",
          "provenance": "DERIVED", "content_sha256": DER_SHA, "content_bytes": 128,
          "source_refs": ["@FileReference:ref_raw"], "verification_state": "PROVEN"}]})
case("illegal-identity-break", "FAIL", ["I01_"],
     base="normal-root", generator_options={"break_identity_for": ["art_raw"]})
case("illegal-reference-missing", "FAIL", ["R01_reference_integrity"],
     base="normal-root", generator_options={"ref_overrides": {
         "FileReference:ref_derived": {"target_id": "ART-" + "0" * 32, "target_sha256": DER_SHA}}})
case("illegal-identity-cycle", "FAIL", ["S00_no_unresolved_symbolic_refs"],
     base="normal-root", objects={"FileArtifact": [
         {"key": "art_derived", "logical_name": "derived/snapshot_01.json",
          "provenance": "DERIVED", "content_sha256": DER_SHA, "content_bytes": 128,
          "source_refs": ["@FileReference:ref_raw"]},
         {"key": "art_a", "logical_name": "derived/a.json", "provenance": "DERIVED",
          "content_sha256": BAD_SHA, "content_bytes": 8, "source_refs": ["@FileReference:ref_b"]},
         {"key": "art_b", "logical_name": "derived/b.json", "provenance": "DERIVED",
          "content_sha256": BAD_SHA, "content_bytes": 8, "source_refs": ["@FileReference:ref_a"]}],
         "FileReference": [
             {"key": "ref_raw", "target_kind": "FileArtifact", "target_key": "art_raw", "provenance": "RAW_FACT"},
             {"key": "ref_derived", "target_kind": "FileArtifact", "target_key": "art_derived", "provenance": "DERIVED"},
             {"key": "ref_root_snapshot", "target_kind": "SnapshotManifest", "target_key": "snm_root", "provenance": "DERIVED"},
             {"key": "ref_a", "target_kind": "FileArtifact", "target_key": "art_a", "provenance": "DERIVED"},
             {"key": "ref_b", "target_kind": "FileArtifact", "target_key": "art_b", "provenance": "DERIVED"}]})
case("illegal-raw-fact-source", "FAIL", ["F02_no_raw_fact_writeback"],
     base="normal-root", objects={"FileArtifact": [
         {"key": "art_raw", "logical_name": "raw/fact_01.bin", "provenance": "RAW_FACT",
          "content_sha256": RAW_SHA, "content_bytes": 64, "source_refs": ["@FileReference:ref_derived"]}]})
case("illegal-raw-fact-writeback", "FAIL", ["F02_no_raw_fact_writeback", "SPEC-FA-SEQ"],
     base="normal-root", objects={"FileVerificationRecord": [
         {"key": "fv1", "artifact_ref": "@FileArtifact:art_raw", "phase": "PHASE_1",
          "verification_seq": 1, "observed_sha256": BAD_SHA,
          "recorded_by_owner_ref": "@OwnerIdentity:owner_a"}]})
case("illegal-trust-claim", "FAIL", ["S01_TrustAnchorRecord[0]"],
     base="normal-root", objects={"TrustAnchorRecord": [
         {"key": "anchor_a", "anchor_ref": "EVID-ANCHOR-A", "signing_key_ref": "KEY-A",
          "signature_present": True, "signature_status": "VERIFIED_AUTHENTICATED"}]})
case("illegal-snapshot-trust-claim", "FAIL", ["M01_snapshot_source_and_signature_scope"],
     base="normal-root", objects={"SnapshotManifest": [
         {"key": "snm_root", "schema_version": "q12-spec-tooling-r10.1/1",
          "snapshot_kind": "ROOT", "source_snapshot_ref": None,
          "source_snapshot_status": "NOT_APPLICABLE_ROOT",
          "created_by_owner_ref": "@OwnerIdentity:owner_a", "artifact_refs": [],
          "signature_ref": "@TrustAnchorRecord:anchor_a", "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED", "trust_authentication_claim": True}]})
case("illegal-decision-authority", "FAIL", ["D01_decision_authority_and_approved_rules"],
     base="normal-root",
     objects={"OwnerIdentity": [
         {"key": "owner_a", "display_name": "Owner A", "authorized_for_adjudication": True, "identity_ref": "EVID-OWNER-A"},
         {"key": "owner_unauth", "display_name": "Unauthorized Actor", "authorized_for_adjudication": False, "identity_ref": "EVID-ACTOR-X"}],
         "OwnerDecision": [
             {"key": "dec_01", "decided_by_owner_ref": "@OwnerIdentity:owner_unauth",
              "target_refs": ["@FileReference:ref_raw"], "decision_text": "Unauthorized decision",
              "declared_rule_ids": ["D-02"], "semantic_triggers": []}]})
case("illegal-root-source-ref", "FAIL", ["M01_snapshot_source_and_signature_scope"],
     base="normal-root", objects={"SnapshotManifest": [
         {"key": "snm_root", "schema_version": "q12-spec-tooling-r10.1/1",
          "snapshot_kind": "ROOT", "source_snapshot_ref": "@FileReference:ref_root_snapshot",
          "source_snapshot_status": "REF_PRESENT", "created_by_owner_ref": "@OwnerIdentity:owner_a",
          "artifact_refs": [], "signature_ref": None, "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}]})
case("illegal-derived-bad-status", "FAIL", ["M01_snapshot_source_and_signature_scope"],
     base="normal-derived", objects={"SnapshotManifest": [
         {"key": "snm_derived", "schema_version": "q12-spec-tooling-r10.1/1",
          "snapshot_kind": "DERIVED", "source_snapshot_ref": "@FileReference:ref_root_snapshot",
          "source_snapshot_status": "NOT_APPLICABLE_ROOT",
          "created_by_owner_ref": "@OwnerIdentity:owner_a", "artifact_refs": [],
          "signature_ref": None, "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}]})

# UNRESOLVED_SPEC decision semantics
_OD_TRIGGERS = [
    ("unresolved-decision-scope", "FULL_SCOPE_MATCHING", "SPEC-OD-FULL-SCOPE"),
    ("unresolved-decision-set-all", "SET_VS_ALL_PRECEDENCE", "SPEC-OD-SET-VS-ALL"),
    ("unresolved-decision-rejected-override", "MULTIPLE_REJECTED_OVERRIDE_CONFLICT", "SPEC-OD-REJECTED-OVERRIDE"),
    ("unresolved-decision-partial-supersede", "PARTIAL_SUPERSEDE", "SPEC-OD-PARTIAL-SUPERSEDE"),
    ("unresolved-decision-time-order", "TIME_ORDERING", "SPEC-OD-TIME-ORDER"),
    ("unresolved-decision-revocation", "REVOCATION_PROPAGATION", "SPEC-OD-REVOCATION"),
    ("unresolved-decision-other", "OTHER_UNDEFINED_DECISION_SEMANTICS", "SPEC-OD-OTHER"),
]
for cid, trig, rule in _OD_TRIGGERS:
    case(cid, "BLOCKED", [rule], base="normal-root", unresolved_triggers=[trig])

case("unresolved-d04-adjudication", "BLOCKED", ["SPEC-OD-D04-D21"],
     base="normal-root", objects={"OwnerDecision": [
         {"key": "dec_01", "decided_by_owner_ref": "@OwnerIdentity:owner_a",
          "target_refs": ["@FileReference:ref_raw"],
          "decision_text": "Attempt to decide D-11 without formal source text",
          "declared_rule_ids": ["D-11"], "semantic_triggers": []}]})
case("unresolved-readjudicate", "BLOCKED", ["SPEC-OD-READJUDICATE"],
     base="normal-root", unresolved_triggers=["READJUDICATE_APPROVED_DECISIONS"])

# UNRESOLVED_SPEC two-phase verification semantics (structure valid -> BLOCKED)
case("unresolved-verification-two-phase", "BLOCKED",
     ["F05_two_phase_structure", "SPEC-FA-SEQ", "SPEC-FA-STATE-DERIVATION",
      "SPEC-FA-REVOCATION", "SPEC-FA-CONCURRENCY"],
     base="normal-root", objects={"FileVerificationRecord": [
         {"key": "fv1", "artifact_ref": "@FileArtifact:art_derived", "phase": "PHASE_1",
          "verification_seq": 1, "observed_sha256": DER_SHA,
          "recorded_by_owner_ref": "@OwnerIdentity:owner_a"},
         {"key": "fv2", "artifact_ref": "@FileArtifact:art_derived", "phase": "PHASE_2",
          "verification_seq": 2, "observed_sha256": DER_SHA,
          "recorded_by_owner_ref": "@OwnerIdentity:owner_a"}]})
case("unresolved-pending-file", "BLOCKED", ["SPEC-PENDING-RESOLUTION"],
     base="normal-root", objects={"PendingFileRecord": [
         {"key": "pnd1", "file_ref": "@FileReference:ref_derived",
          "reason_code": "PENDING-OWNER_ADJUDICATION", "owner_ref": "@OwnerIdentity:owner_a"}]})

# UNRESOLVED_SPEC trust / snapshot / principle semantics
for cid, trig, rule in [
    ("unresolved-trust-signature", "TRUST_REAL_SIGNATURE_VERIFICATION", "SPEC-SM-TRUST-SIG"),
    ("unresolved-trust-key-rotation", "TRUST_KEY_ROTATION", "SPEC-SM-TRUST-ROTATION"),
    ("unresolved-trust-genesis", "TRUST_GENESIS_CHAIN_AUTHENTICATION", "SPEC-SM-TRUST-GENESIS"),
    ("unresolved-trust-recovery", "TRUST_RECOVERY_RECORDS", "SPEC-SM-TRUST-RECOVERY"),
    ("unresolved-snapshot-source-status", "SNAPSHOT_UNDEFINED_SOURCE_STATUS_SEMANTICS", "SPEC-SM-SOURCE-STATUS"),
    ("unresolved-verification-state-derivation", "VERIFICATION_STATE_DERIVATION", "SPEC-FA-STATE-DERIVATION"),
    ("unresolved-verification-revocation", "VERIFICATION_REVOCATION_PROPAGATION", "SPEC-FA-REVOCATION"),
    ("unresolved-verification-concurrency", "VERIFICATION_CONCURRENCY_CONFLICT", "SPEC-FA-CONCURRENCY"),
    ("unresolved-historical-proven", "HISTORICAL_PROVEN_INHERITANCE", "SPEC-PR-HISTORICAL-PROVEN"),
]:
    case(cid, "BLOCKED", [rule], base="normal-root", unresolved_triggers=[trig])

case("unresolved-216-144-mapping", "BLOCKED", ["SPEC-PR-216-144"],
     base="normal-root",
     principle_assertions={"obligations_216_144_not_mapped": False},
     unresolved_triggers=["PROOF_216_CERT_144_MAPPING"])


def main():
    base = {
        "case_id": "normal-root",
        "expected_status": "PASS",
        "expected_codes": [],
        "objects": {
            "OwnerIdentity": [
                {"key": "owner_a", "display_name": "Owner A",
                 "authorized_for_adjudication": True, "identity_ref": "EVID-OWNER-A"}],
            "TrustAnchorRecord": [
                {"key": "anchor_a", "anchor_ref": "EVID-ANCHOR-A",
                 "signing_key_ref": "KEY-A", "signature_present": True,
                 "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}],
            "FileReference": [
                {"key": "ref_raw", "target_kind": "FileArtifact", "target_key": "art_raw", "provenance": "RAW_FACT"},
                {"key": "ref_derived", "target_kind": "FileArtifact", "target_key": "art_derived", "provenance": "DERIVED"},
                {"key": "ref_anchor", "target_kind": "TrustAnchorRecord", "target_key": "anchor_a", "provenance": "DERIVED"},
                {"key": "ref_root_snapshot", "target_kind": "SnapshotManifest", "target_key": "snm_root", "provenance": "DERIVED"}],
            "FileArtifact": [
                {"key": "art_raw", "logical_name": "raw/fact_01.bin", "provenance": "RAW_FACT",
                 "content_sha256": RAW_SHA, "content_bytes": 64, "source_refs": []},
                {"key": "art_derived", "logical_name": "derived/snapshot_01.json", "provenance": "DERIVED",
                 "content_sha256": DER_SHA, "content_bytes": 128,
                 "source_refs": ["@FileReference:ref_raw"]}],
            "SnapshotManifest": [
                {"key": "snm_root", "schema_version": "q12-spec-tooling-r10.1/1",
                 "snapshot_kind": "ROOT", "source_snapshot_ref": None,
                 "source_snapshot_status": "NOT_APPLICABLE_ROOT",
                 "created_by_owner_ref": "@OwnerIdentity:owner_a",
                 "artifact_refs": ["@FileReference:ref_raw", "@FileReference:ref_derived"],
                 "signature_ref": "@TrustAnchorRecord:anchor_a", "signature_status": "STRUCTURE_ONLY_NOT_AUTHENTICATED"}],
            "OwnerDecision": [
                {"key": "dec_01", "decided_by_owner_ref": "@OwnerIdentity:owner_a",
                 "target_refs": ["@FileReference:ref_raw"],
                 "decision_text": "Preserve D-02 grid parameters as approved baseline",
                 "declared_rule_ids": ["D-02", "D-03"], "semantic_triggers": []}],
        },
        "principle_assertions": {
            "five_state_dimensions_independent": True,
            "obligations_216_144_not_mapped": True,
            "historical_proven_not_inherited": True,
            "no_production_semantics_invented": True,
        },
        "unresolved_triggers": [],
        "generator_options": {},
    }
    write_json("fixtures/base.json", base, actor="build_fixtures.py")
    catalog = []
    for cid, c in CASES.items():
        overlay = {k: v for k, v in c.items() if k != "expected_codes"}
        overlay["expected_codes"] = c.get("expected_codes", [])
        if overlay.get("base") is None and cid == "normal-root":
            overlay.pop("base", None)
        else:
            overlay.setdefault("base", "normal-root")
        write_json("fixtures/%s.json" % cid, overlay, actor="build_fixtures.py")
        catalog.append({"case_id": cid, "expected_status": c["expected_status"],
                        "expected_codes": c.get("expected_codes", []),
                        "input": "fixtures/%s.json" % cid})
    write_json("fixtures/catalog.json", {
        "schema": "q12-spec-tooling-round1-fixture-catalog/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1",
        "base": "fixtures/base.json",
        "count": len(catalog),
        "categories": {"PASS": sum(1 for c in catalog if c["expected_status"] == "PASS"),
                       "FAIL": sum(1 for c in catalog if c["expected_status"] == "FAIL"),
                       "BLOCKED": sum(1 for c in catalog if c["expected_status"] == "BLOCKED")},
        "cases": catalog,
    }, actor="build_fixtures.py")
    print(json.dumps({"fixtures": len(catalog), "categories": {
        s: sum(1 for c in catalog if c["expected_status"] == s) for s in ("PASS", "FAIL", "BLOCKED")}},
        ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
