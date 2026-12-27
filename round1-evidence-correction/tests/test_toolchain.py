# -*- coding: utf-8 -*-
"""Executable unit tests for Q12-SPEC-TOOLING-ROUND1 structural toolchain."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "generator"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "validator"))
from generate import generate, load_spec
from rules import validate_bundle
from spec_core import (APPROVED_OBJECTS, APPROVED_RULE_IDS, ID_FIELD, MAIN_OBJECTS,
                       SUPPORT_OBJECTS, canonical_bytes, expected_object_id, load_rules,
                       load_schema, sha256_bytes, validate_schema)

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FIX = os.path.join(ROOT, "fixtures")


class TestSchemas(unittest.TestCase):
    def test_01_catalog_scope(self):
        cat = load_schema("schema-catalog.json")
        self.assertEqual(tuple(cat["main_objects"]), MAIN_OBJECTS)
        self.assertEqual(tuple(cat["support_objects"]), SUPPORT_OBJECTS)
        self.assertEqual(len(cat["schema_files"]), 8)
        self.assertFalse(cat["entity_expansion_allowed"])
        self.assertEqual(cat["r10_1_status"], "NOT_PASS")

    def test_02_all_schemas_executable(self):
        for t in APPROVED_OBJECTS:
            sch = load_schema("%s.schema.json" % t)
            self.assertEqual(sch["properties"]["object_type"]["const"], t)
            self.assertTrue(validate_schema({}, sch), "empty object must be rejected")
            self.assertTrue(validate_schema({"object_type": "WRONG"}, sch))

    def test_03_schema_evaluator_rejects_bad_types_and_extra_fields(self):
        sch = load_schema("FileArtifact.schema.json")
        base = load_spec(os.path.join(FIX, "normal-root.json"))
        bundle, _, _ = generate(base)
        art = bundle["objects"]["FileArtifact"][0]
        self.assertEqual(validate_schema(art, sch), [])
        bad = dict(art, verification_state="PROVEN")
        self.assertTrue(validate_schema(bad, sch))
        bad2 = dict(art, content_sha256="XYZ")
        self.assertTrue(validate_schema(bad2, sch))

    def test_04_unresolved_rules_catalog(self):
        rules = load_rules()["rules"]
        ids = [r["id"] for r in rules]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 20)
        for r in rules:
            self.assertTrue(r["blocking_reason"])
            self.assertTrue(r["required_owner_adjudication"])


class TestGeneratorValidator(unittest.TestCase):
    def test_05_determinism_and_core_hashes(self):
        for cid in ("normal-root", "normal-derived"):
            spec = load_spec(os.path.join(FIX, cid + ".json"))
            b1, i1, u1 = generate(spec)
            b2, i2, u2 = generate(spec)
            self.assertEqual(canonical_bytes(b1), canonical_bytes(b2))
            self.assertEqual(canonical_bytes(i1), canonical_bytes(i2))
            self.assertEqual(u1, u2)
            core = {"bundle_bytes": len(canonical_bytes(b1)),
                    "bundle_sha256": sha256_bytes(canonical_bytes(b1))}
            self.assertEqual(core["bundle_bytes"], len(canonical_bytes(b1)))
            self.assertEqual(len(core["bundle_sha256"]), 64)

    def test_06_normal_root_pass_and_identity(self):
        spec = load_spec(os.path.join(FIX, "normal-root.json"))
        bundle, _, _ = generate(spec)
        for t in APPROVED_OBJECTS:
            for o in bundle["objects"][t]:
                self.assertEqual(o[ID_FIELD[t]], expected_object_id(t, o))
        r = validate_bundle(bundle)
        self.assertEqual(r["status"], "PASS")
        self.assertIn("NOT_PRODUCTION_CERTIFICATION", r["claim_scope"])
        self.assertEqual(r["failed"], [])
        self.assertEqual(r["unresolved_spec_ids"], [])

    def test_07_approved_decisions_only(self):
        spec = load_spec(os.path.join(FIX, "normal-root.json"))
        bundle, _, _ = generate(spec)
        for dec in bundle["objects"]["OwnerDecision"]:
            for rid in dec["declared_rule_ids"]:
                self.assertIn(rid, APPROVED_RULE_IDS)

    def test_08_fixture_matrix_statuses_and_codes(self):
        with open(os.path.join(FIX, "catalog.json"), encoding="utf-8") as f:
            cat = json.load(f)
        self.assertEqual(cat["count"], 37)
        for c in cat["cases"]:
            spec = load_spec(os.path.join(ROOT, c["input"]))
            bundle, _, _ = generate(spec)
            r = validate_bundle(bundle)
            self.assertEqual(r["status"], c["expected_status"], c["case_id"])
            for code in c["expected_codes"]:
                self.assertTrue(any(code in x["code"] for x in r["checks"]),
                                "%s missing %s" % (c["case_id"], code))

    def test_09_decision_unresolved_semantics_blocked(self):
        triggers = [r["trigger"] for r in load_rules()["rules"]
                    if r["object_scope"] == "OwnerDecision"]
        for trig in triggers:
            spec = load_spec(os.path.join(FIX, "normal-root.json"))
            spec["unresolved_triggers"] = [trig]
            bundle, _, _ = generate(spec)
            r = validate_bundle(bundle)
            self.assertEqual(r["status"], "BLOCKED", trig)
            self.assertEqual(r["failed"], [], trig)

    def test_10_two_phase_blocked_on_unresolved_seq(self):
        spec = load_spec(os.path.join(FIX, "unresolved-verification-two-phase.json"))
        bundle, _, _ = generate(spec)
        r = validate_bundle(bundle)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertTrue(any(x["code"] == "F05_two_phase_structure" and x["status"] == "PASS"
                            for x in r["checks"]))
        for rid in ("SPEC-FA-SEQ", "SPEC-FA-STATE-DERIVATION", "SPEC-FA-REVOCATION", "SPEC-FA-CONCURRENCY"):
            self.assertIn(rid, r["unresolved_spec_ids"])

    def test_11_signature_structure_only(self):
        spec = load_spec(os.path.join(FIX, "normal-root.json"))
        bundle, _, _ = generate(spec)
        for sm in bundle["objects"]["SnapshotManifest"]:
            self.assertEqual(sm["signature_status"], "STRUCTURE_ONLY_NOT_AUTHENTICATED")
        for t in load_rules()["rules"]:
            if t["object_scope"] == "SnapshotManifest":
                s2 = load_spec(os.path.join(FIX, "normal-root.json"))
                s2["unresolved_triggers"] = [t["trigger"]]
                b2, _, _ = generate(s2)
                self.assertEqual(validate_bundle(b2)["status"], "BLOCKED", t["id"])

    def test_12_illegal_inputs_failed(self):
        for cid in ("illegal-structure-unknown-type", "illegal-structure-mutable-state",
                    "illegal-identity-break", "illegal-reference-missing", "illegal-identity-cycle",
                    "illegal-raw-fact-source", "illegal-raw-fact-writeback",
                    "illegal-trust-claim", "illegal-snapshot-trust-claim",
                    "illegal-decision-authority", "illegal-root-source-ref",
                    "illegal-derived-bad-status"):
            spec = load_spec(os.path.join(FIX, cid + ".json"))
            bundle, _, _ = generate(spec)
            self.assertEqual(validate_bundle(bundle)["status"], "FAIL", cid)

    def test_13_boundary_no_external_writes(self):
        log = os.path.join(ROOT, "evidence", "write-targets.csv")
        with open(log, encoding="utf-8-sig", newline="") as f:
            import csv
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        for r in rows:
            p = os.path.abspath(os.path.join(ROOT, r["path"].replace("/", os.sep)))
            self.assertEqual(os.path.commonpath([ROOT, p]), ROOT, r["path"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
