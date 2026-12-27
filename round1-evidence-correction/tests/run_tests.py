# -*- coding: utf-8 -*-
"""Real test runner with per-execution evidence records (no formula-derived counts).

Correction task: Q12-SPEC-TOOLING-ROUND1-CORRECTION-01.
Every subprocess call is executed once and recorded in evidence/executions/EX-XXXX.json.
"""
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "generator"))
from correction_core import (ROOT, environment, execution_records, run_subprocess,
                             set_execution_id, set_phase, utc, write_json)


def main():
    set_phase("CORRECTION_TEST_RUN")
    results = {
        "schema": "q12-spec-tooling-round1-correction-01-test-results/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "started_utc": utc(), "environment": environment(),
        "sections": {}, "not_executed": [],
        "is_correction_reexecution": True,
    }
    all_ok = True
    execution_ids = []
    py = sys.executable

    # 1. Core unittest suite
    rec = run_subprocess([py, "-X", "utf8", "-I", "-B", "-m", "unittest",
                          "discover", "-s", "tests", "-p", "test_*.py", "-v"],
                         category="TEST")
    execution_ids.append(rec["execution_id"])
    results["sections"]["core_unittest"] = {
        "execution_id": rec["execution_id"], "command": rec["command"],
        "exit_code": rec["exit_code"], "stdout_log": rec["stdout_log"],
        "stdout_sha256": rec["stdout_sha256"],
        "last_line": rec["stderr"].strip().splitlines()[-1] if rec["stderr"].strip() else "",
    }
    all_ok &= (rec["exit_code"] == 0)

    # 2. Generator determinism (repeat 2) on core outputs
    det = []
    for cid in ("normal-root", "normal-derived"):
        inp = "fixtures/%s.json" % cid
        out = "evidence/generated/%s" % cid
        r = run_subprocess([py, "-X", "utf8", "-I", "-B", "generator/generate.py",
                            "--input", inp, "--out", out, "--repeat", "2"],
                           category="TEST", rel_input=inp,
                           rel_output=out + "/core-output.json")
        execution_ids.append(r["execution_id"])
        core = json.loads(open(os.path.join(ROOT, out, "core-output.json"), encoding="utf-8").read())
        rep = json.loads(open(os.path.join(ROOT, out, "generator-repeat.json"), encoding="utf-8").read())
        det.append({"case_id": cid, "execution_id": r["execution_id"],
                    "exit_code": r["exit_code"], "command": r["command"],
                    "input_sha256": r["input_sha256"],
                    "core_output": out + "/core-output.json",
                    "core_output_sha256": r["output_sha256"],
                    "core_bundle_bytes": core["bundle_bytes"],
                    "core_bundle_sha256": core["bundle_sha256"],
                    "identities_bytes": core["identities_bytes"],
                    "identities_sha256": core["identities_sha256"],
                    "repeat_identical": rep["all_identical"],
                    "stdout_log": r["stdout_log"]})
        all_ok &= (r["exit_code"] == 0 and rep["all_identical"] is True)
    results["sections"]["generator_determinism"] = det

    # 3. Fixture matrix CLI runs (generate -> validate)
    cat = json.load(open(os.path.join(ROOT, "fixtures", "catalog.json"), encoding="utf-8"))
    exit_map = {"PASS": 0, "FAIL": 2, "BLOCKED": 3}
    matrix = []
    for c in cat["cases"]:
        cid = c["case_id"]
        inp = c["input"]
        out = "evidence/generated/fixtures/" + cid
        vout = "evidence/runs/validations/" + cid + ".json"
        g = run_subprocess([py, "-X", "utf8", "-I", "-B", "generator/generate.py",
                            "--input", inp, "--out", out],
                           category="TOOL_CALL", rel_input=inp,
                           rel_output=out + "/bundle.json")
        v = run_subprocess([py, "-X", "utf8", "-I", "-B", "validator/validate.py",
                            "--bundle", out + "/bundle.json", "--out", vout],
                           category="VALIDATION", rel_input=out + "/bundle.json",
                           rel_output=vout)
        execution_ids.extend([g["execution_id"], v["execution_id"]])
        vr = json.load(open(os.path.join(ROOT, vout.replace("/", os.sep)), encoding="utf-8"))
        status_ok = (v["exit_code"] == exit_map[c["expected_status"]]
                     and vr["status"] == c["expected_status"])
        miss = [code for code in c["expected_codes"]
                if not any(code in chk["code"] for chk in vr["checks"])]
        ok = status_ok and not miss and g["exit_code"] == 0
        all_ok &= ok
        matrix.append({"case_id": cid, "expected_status": c["expected_status"],
                       "actual_status": vr["status"],
                       "generate_execution_id": g["execution_id"],
                       "validate_execution_id": v["execution_id"],
                       "expected_exit_code": exit_map[c["expected_status"]],
                       "generate_exit_code": g["exit_code"],
                       "validate_exit_code": v["exit_code"],
                       "input_sha256": g["input_sha256"],
                       "bundle_sha256": g["output_sha256"],
                       "validation_output": vout,
                       "validation_sha256": v["output_sha256"],
                       "stdout_log": v["stdout_log"],
                       "expected_codes": c["expected_codes"],
                       "missing_codes": miss,
                       "unresolved_spec_ids": vr["unresolved_spec_ids"],
                       "ok": ok})
    results["sections"]["fixture_matrix"] = {
        "count": len(matrix), "passed": sum(1 for x in matrix if x["ok"]),
        "cases": matrix,
        "categories": {s: sum(1 for x in matrix if x["expected_status"] == s)
                       for s in ("PASS", "FAIL", "BLOCKED")},
    }
    results["finished_utc"] = utc()
    results["all_ok"] = bool(all_ok)
    # Derived ONLY from recorded execution IDs; no arithmetic formula.
    results["execution_ids"] = execution_ids
    results["execution_count"] = len(set(execution_ids))
    assert results["execution_count"] == len(execution_ids), "duplicate execution IDs"
    assert results["execution_count"] == len(execution_records()), "execution ledger mismatch"
    write_json("evidence/test-results.json", results, actor="tests/run_tests.py")
    print(json.dumps({"all_ok": results["all_ok"],
                      "unittest_exit": rec["exit_code"],
                      "determinism": len(det),
                      "fixture_cases": len(matrix),
                      "fixture_passed": results["sections"]["fixture_matrix"]["passed"],
                      "recorded_subprocess_executions": results["execution_count"]},
                     ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
