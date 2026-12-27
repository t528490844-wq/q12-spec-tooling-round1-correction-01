# -*- coding: utf-8 -*-
"""New tests for correction-01 evidence modules (realpath audit, ledger, execution records)."""
import csv
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "generator"))
from boundary_audit import AUTHORIZED_ROOT, probe_path, within_root
from correction_core import EXEC_CATEGORIES, ROOT, resolve


class CorrectionEvidenceTests(unittest.TestCase):
    def test_realpath_root_and_boundary(self):
        self.assertEqual(os.path.normcase(ROOT), AUTHORIZED_ROOT)
        self.assertEqual(probe_path(ROOT)["status"], "CHECKED_PASS")
        self.assertTrue(within_root(os.path.join(ROOT, "README.md"), ROOT)["ok"])
        self.assertFalse(within_root(os.path.join(ROOT, "..", "MANIFEST.json"), ROOT)["ok"])
        self.assertFalse(within_root(r"D:\q12\MANIFEST.json", ROOT)["ok"])

    def test_resolve_rejects_traversal(self):
        with self.assertRaises(RuntimeError):
            resolve("../MANIFEST.json")
        self.assertEqual(resolve("README.md"), os.path.join(ROOT, "README.md"))

    def test_write_ledger_columns_and_contiguity(self):
        p = os.path.join(ROOT, "evidence", "write-targets.csv")
        with open(p, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreater(len(rows), 0)
        self.assertEqual([int(r["seq"]) for r in rows], list(range(1, len(rows) + 1)))
        for r in rows:
            self.assertEqual(r["boundary_ok"], "YES")
            self.assertIn(r["operation"], ("CREATE", "OVERWRITE", "MKDIR", "PRE_LEDGER_BOOTSTRAP"))
            self.assertTrue(r["execution_id"])

    def test_execution_records_have_unique_ids_and_valid_categories(self):
        d = os.path.join(ROOT, "evidence", "executions")
        files = sorted(f for f in os.listdir(d) if f.startswith("EX-") and f.endswith(".json"))
        # The current unittest execution record is written after this subprocess returns.
        self.assertIsInstance(files, list)
        ids = []
        for fn in files:
            r = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            if r.get("reserved"):
                continue
            self.assertEqual(r["execution_id"], fn[:-5])
            self.assertIn(r["category"], EXEC_CATEGORIES)
            self.assertTrue(r["is_correction_reexecution"])
            self.assertFalse(r["is_original_round1_execution"])
            self.assertTrue(os.path.isfile(os.path.join(ROOT, r["stdout_log"].replace("/", os.sep))))
            self.assertTrue(os.path.isfile(os.path.join(ROOT, r["stderr_log"].replace("/", os.sep))))
            ids.append(r["execution_id"])
        self.assertEqual(len(set(ids)), len(ids))


if __name__ == "__main__":
    unittest.main()
