# -*- coding: utf-8 -*-
"""Capture isolated pre-run state, real reparse audit, and original Round-1 baseline inventory."""
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boundary_audit import audit_tree, probe_path, DEPRECATED_DIR
from correction_core import (ROOT, utc, sha, directory_state, log_write, write_json,
                             mkdir, environment)

ORIG = r"D:\q12"
ORIG_ZIP_SHA_DECLARED = "afce9cd13415727cad81b8c41e6b8e372b5aa35618798badb0fe39c3fc4b9ea1"
ORIG_EVIDENCE_COPY = (
    "evidence/pre-run-directory-state.json",
    "evidence/post-run-directory-state.json",
    "evidence/final-verification.json",
    "evidence/write-targets.csv",
    "evidence/test-results.json",
    "reports/BOUNDARY_AUDIT_REPORT.md",
    "reports/EXECUTION_EVIDENCE_INDEX.md",
    "reports/FINAL_ACCEPTANCE_REPORT.md",
    "reports/MANIFEST_SHA_SELF_REFERENCE_RULE.md",
    "MANIFEST.json",
    "SHA256SUMS.txt",
)


def original_inventory():
    out = []
    for r, ds, fs in os.walk(ORIG):
        ds[:] = sorted(d for d in ds
                       if d not in ("__pycache__", "round1-evidence-correction"))
        for fn in sorted(fs):
            p = os.path.join(r, fn)
            out.append({"path": os.path.relpath(p, ORIG).replace("\\", "/"),
                        "bytes": os.path.getsize(p), "sha256": sha(p)})
    return sorted(out, key=lambda x: x["path"])


def main():
    mkdir("evidence", actor="capture_baseline.py", log=False)
    # Register every pre-existing file (copied toolchain + audit bootstrap scripts) in the
    # unified ledger so that every final file has an authoritative write-target record.
    bootstrap = sorted(x["path"] for x in directory_state()
                       if x["path"] not in ("evidence/write-targets.csv", "evidence/read-targets.csv"))
    for rel in bootstrap:
        log_write(rel, "PRE_LEDGER_BOOTSTRAP", "capture_baseline.py")
    log_write("evidence/write-targets.csv", "CREATE", "capture_baseline.py")
    log_write("evidence/read-targets.csv", "CREATE", "capture_baseline.py")

    reparse = audit_tree()
    write_json("evidence/realpath-reparse-check.json", reparse, actor="capture_baseline.py")
    log_write("evidence/realpath-reparse-check.json", "CREATE", "capture_baseline.py")
    if reparse["conclusion"] == "BLOCKED":
        raise SystemExit("BLOCKED: real reparse audit failed")

    orig_files = original_inventory()
    orig_man = json.load(open(os.path.join(ORIG, "MANIFEST.json"), encoding="utf-8"))
    orig_sums = [l for l in open(os.path.join(ORIG, "SHA256SUMS.txt"), encoding="utf-8") if l.strip()]
    baseline = {
        "schema": "q12-spec-tooling-round1-correction-01-original-baseline/v1",
        "captured_utc": utc(),
        "original_directory": ORIG,
        "original_file_count": len(orig_files),
        "original_body_count": orig_man["body_file_count"],
        "original_sha_list_entries": len(orig_sums),
        "original_total_bytes": sum(x["bytes"] for x in orig_files),
        "original_manifest_sha256": sha(os.path.join(ORIG, "MANIFEST.json")),
        "original_sha_list_sha256": sha(os.path.join(ORIG, "SHA256SUMS.txt")),
        "original_zip": {
            "name": "q12-spec-tooling-round1.zip",
            "declared_sha256": ORIG_ZIP_SHA_DECLARED,
            "local_zip_status": "NOT_LOCATED_IN_AUTHORIZED_SCOPE",
            "verification": "DECLARED_NOT_LOCALLY_VERIFIED",
            "note": ("The original ZIP was not present in authorized locations, so its SHA-256 was "
                     "not recomputed. Original directory D:\\q12 is used as baseline evidence and was "
                     "hash-verified file-by-file. No ZIP hash is fabricated."),
        },
        "historical_isolation_evidence": {
            "original_pre_run_reparse_point": "STATIC_FALSE_NO_REAL_DETECTION",
            "original_external_paths_read": "STATIC_EMPTY_ARRAY_NO_COLLECTION_METHOD",
            "original_audit_io": "ABSPATH_AND_COMMONPATH_ONLY_NO_REALPATH_OR_JUNCTION_CHECK",
            "status": "HISTORICAL_EVIDENCE_INSUFFICIENT",
            "note": ("Current correction-time recheck is NOT a substitute for historical runtime "
                     "isolation evidence. Historical claims remain marked insufficient."),
        },
        "deprecated_dir_probe": reparse["deprecated_dir_probe"],
        "files": orig_files,
    }
    write_json("evidence/original-round1-baseline.json", baseline, actor="capture_baseline.py")
    log_write("evidence/original-round1-baseline.json", "CREATE", "capture_baseline.py")

    mkdir("evidence/original-round1-evidence", actor="capture_baseline.py")
    for rel in ORIG_EVIDENCE_COPY:
        src = os.path.join(ORIG, rel.replace("/", os.sep))
        dst_rel = "evidence/original-round1-evidence/" + rel.replace("/", "__")
        dst = os.path.join(ROOT, dst_rel.replace("/", os.sep))
        with open(src, "rb") as f:
            data = f.read()
        with open(dst, "wb") as f:
            f.write(data)
        log_write(dst_rel, "CREATE", "capture_baseline.py")

    pre = {
        "schema": "q12-spec-tooling-round1-correction-01-pre-run-audit/v1",
        "captured_utc": utc(),
        "authorized_root": ROOT,
        "directory_created_as_empty": True,
        "empty_verified_before_bootstrap": True,
        "bootstrap_files_before_ledger": bootstrap,
        "state_at_capture": directory_state(),
        "realpath_reparse_check": "evidence/realpath-reparse-check.json",
        "realpath_reparse_conclusion": reparse["conclusion"],
        "environment": environment(),
        "deprecated_dir_status": reparse["deprecated_dir_probe"]["status"],
        "deprecated_dir_used": False,
        "overlap_with_production_or_frozen_or_active_workspace": "NO",
    }
    write_json("evidence/pre-run-directory-state.json", pre, actor="capture_baseline.py")
    log_write("evidence/pre-run-directory-state.json", "CREATE", "capture_baseline.py")
    print(json.dumps({"ok": True, "original_files": len(orig_files),
                      "original_bytes": baseline["original_total_bytes"],
                      "reparse": reparse["conclusion"],
                      "deprecated_probe": reparse["deprecated_dir_probe"]["status"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
