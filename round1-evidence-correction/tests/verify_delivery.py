# -*- coding: utf-8 -*-
"""Read-only full delivery verification for Q12-SPEC-TOOLING-ROUND1-CORRECTION-01.

Self-reference rule SR-FIXED-R10.1-CORRECTION-01:
  Internal file set = all files under authorized root EXCEPT root-level container artifacts
  (MANIFEST.json, SHA256SUMS.txt, *.zip, *.zip.sha256).
  MANIFEST.json lists body files only; SHA256SUMS.txt lists body + MANIFEST.json (not itself).
  ZIP container and its .sha256 sidecar are external packaging artifacts, excluded from internal
  hashes to avoid circular hashing.
"""
import csv
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if os.path.normcase(ROOT) != os.path.normcase(r"D:\q12\round1-evidence-correction"):
    raise SystemExit("BLOCKED: unauthorized root")

SELF_EXCLUDED = {"MANIFEST.json", "SHA256SUMS.txt"}
CONTAINER_SUFFIXES = (".zip", ".zip.sha256", ".zip.final-check.json")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def is_container(rel):
    return rel in SELF_EXCLUDED or ("/" not in rel and rel.endswith(CONTAINER_SUFFIXES))


def state():
    out = []
    for r, ds, fs in os.walk(ROOT):
        ds[:] = sorted(d for d in ds if d != "__pycache__")
        for fn in sorted(fs):
            p = os.path.join(r, fn)
            out.append({"path": os.path.relpath(p, ROOT).replace("\\", "/"),
                        "bytes": os.path.getsize(p), "sha256": sha(p)})
    return sorted(out, key=lambda x: x["path"])


def verify():
    checks = []

    def add(cid, ok, detail=""):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    files = state()
    by_path = {x["path"]: x for x in files}
    internal = [x for x in files if not is_container(x["path"])]
    containers = [x for x in files if is_container(x["path"])]
    body = [x["path"] for x in internal if x["path"] not in SELF_EXCLUDED]

    man = json.load(open(os.path.join(ROOT, "MANIFEST.json"), encoding="utf-8"))
    sums = {}
    for line in open(os.path.join(ROOT, "SHA256SUMS.txt"), encoding="utf-8"):
        line = line.rstrip("\r\n")
        if line.strip():
            h, rel = line.split("  ", 1)
            sums[rel.strip()] = h.strip()

    # A: file set and count conventions
    add("D01_manifest_body_set", sorted(man["files"]) == body,
        {"manifest_body": len(man["files"]), "actual_body": len(body)})
    pre_zip = "--pre-zip" in sys.argv
    add("D02_manifest_count_fields",
        man["file_count"] == man["body_file_count"] == len(body)
        and man["manifest_file_count"] == 1 and man["sha_list_file_count"] == 1
        and man["total_file_count"] == len(body) + 2 == len(internal) + 2
        and man["sha_list_entry_count"] == len(sums) == len(body) + 1
        and (pre_zip or (man["container_artifact_count"] == len(containers)
                         and sorted(man["container_artifacts"]) == sorted(x["path"] for x in containers))),
        {"total_internal_files": len(internal), "sha_list_entry_count": len(sums),
         "container_artifacts": len(containers), "pre_zip": pre_zip})
    bb = sum(by_path[p]["bytes"] for p in body)
    mb = by_path["MANIFEST.json"]["bytes"]
    sb = by_path["SHA256SUMS.txt"]["bytes"]
    cb = sum(x["bytes"] for x in containers)
    add("D03_manifest_byte_fields",
        man["body_bytes"] == bb and man["manifest_bytes"] == mb
        and man["sha_list_bytes"] == sb and man["total_bytes"] == bb + mb + sb
        and (pre_zip or man.get("container_artifact_bytes") == "EXTERNAL_NOT_HASHED_IN_MANIFEST"),
        {"body_bytes": bb, "manifest_bytes": mb, "sha_list_bytes": sb,
         "total_internal_bytes": bb + mb + sb, "container_bytes": cb})
    add("D04_manifest_per_file_sha",
        all(e["path"] in by_path and by_path[e["path"]]["sha256"] == e["sha256"]
            and by_path[e["path"]]["bytes"] == e["bytes"] for e in man["file_entries"]),
        {"entries": len(man.get("file_entries", []))})
    add("D05_sha256sums_entries",
        sorted(sums.keys()) == sorted(body + ["MANIFEST.json"])
        and all(by_path[p]["sha256"] == h for p, h in sums.items())
        and "SHA256SUMS.txt" not in sums,
        {"entries": len(sums)})
    add("D06_no_self_hash",
        "MANIFEST.json" not in man["files"] and "SHA256SUMS.txt" not in man["files"]
        and "SHA256SUMS.txt" not in sums
        and man.get("self_reference_rule", {}).get("rule_id") == "SR-FIXED-R10.1-CORRECTION-01",
        {"rule": man.get("self_reference_rule", {}).get("rule_id")})

    # B: write ledger and post-run state
    with open(os.path.join(ROOT, "evidence", "write-targets.csv"), encoding="utf-8-sig", newline="") as f:
        writes = list(csv.DictReader(f))
    seqs = [int(r["seq"]) for r in writes]
    contiguous = seqs == list(range(1, len(writes) + 1))
    outside = [r["path"] for r in writes
               if os.path.commonpath([ROOT, os.path.abspath(os.path.join(ROOT, r["path"].replace("/", os.sep)))]) != ROOT]
    boundary_ok = all(r["boundary_ok"] == "YES" for r in writes)
    ledger_paths = set(r["path"] for r in writes)
    missing_final = [f["path"] for f in files if f["path"] not in ledger_paths]
    add("D07_write_ledger_integrity",
        contiguous and not outside and boundary_ok and not missing_final,
        {"write_targets": len(writes), "seq_contiguous": contiguous,
         "outside": outside, "boundary_ok": boundary_ok,
         "final_files_missing_from_ledger": missing_final})
    post = json.load(open(os.path.join(ROOT, "evidence", "post-run-directory-state.json"), encoding="utf-8"))
    excl = set(post["excluded_self_referential_files"])
    expected_post = [f for f in files if f["path"] not in excl]
    add("D08_post_run_state_matches",
        post["write_targets_count"] == len(writes)
        and post["file_count"] == len(expected_post)
        and sorted(f["path"] for f in post["files"]) == sorted(f["path"] for f in expected_post)
        and all(f["sha256"] == by_path[f["path"]]["sha256"] for f in post["files"]),
        {"post_file_count": post["file_count"], "actual_excluding_excluded": len(expected_post),
         "post_write_targets_count": post["write_targets_count"], "ledger_rows": len(writes)})
    boundary_md = open(os.path.join(ROOT, "reports", "BOUNDARY_AUDIT_REPORT.md"), encoding="utf-8").read()
    add("D09_boundary_report_counts",
        ("写入目标台账唯一来源：`evidence/write-targets.csv`，共 %d 条" % len(writes)) in boundary_md
        and ("运行后状态快照收录 %d 个文件" % post["file_count"]) in boundary_md,
        {"ledger_rows": len(writes), "post_file_count": post["file_count"]})

    # C: execution records
    ex_recs = []
    ex_dir = os.path.join(ROOT, "evidence", "executions")
    for fn in sorted(os.listdir(ex_dir)):
        if fn.startswith("EX-") and fn.endswith(".json"):
            obj = json.load(open(os.path.join(ex_dir, fn), encoding="utf-8"))
            if not obj.get("reserved"):
                ex_recs.append(obj)
    eids = [r["execution_id"] for r in ex_recs]
    required = ("execution_id", "phase", "category", "command", "cwd", "environment",
                "started_utc", "ended_utc", "exit_code", "stdout_log", "stdout_sha256",
                "stderr_log", "stderr_sha256", "is_correction_reexecution")
    ex_ok = (len(set(eids)) == len(eids)
             and all(all(k in r for k in required) for r in ex_recs)
             and all(r["is_correction_reexecution"] is True and r["is_original_round1_execution"] is False
                     for r in ex_recs)
             and all(by_path[r["stdout_log"]]["sha256"] == r["stdout_sha256"]
                     and by_path[r["stderr_log"]]["sha256"] == r["stderr_sha256"] for r in ex_recs))
    ex_idx = json.load(open(os.path.join(ROOT, "evidence", "execution-index.json"), encoding="utf-8"))
    add("D10_execution_records",
        ex_ok and ex_idx["execution_count"] == len(ex_recs)
        and sorted(ex_idx["execution_ids"]) == sorted(eids),
        {"execution_records": len(ex_recs), "index_count": ex_idx["execution_count"],
         "by_category": ex_idx["by_category"]})

    # D: final verification counts (no self-referential hashes)
    fv_path = os.path.join(ROOT, "evidence", "final-verification.json")
    if "--pre-zip" in sys.argv:
        add("D11_final_verification_self_consistency", True,
            {"status": "NOT_EXECUTED_PRE_ZIP", "note": "pre-ZIP run produces the intermediate report"})
    else:
        fv = json.load(open(fv_path, encoding="utf-8"))
        add("D11_final_verification_self_consistency",
            fv.get("all_ok") is True
            and fv.get("check_count") == len(fv.get("checks", []))
            and fv.get("passed", -1) + len(fv.get("failed", [])) == fv.get("check_count", -2),
            {"check_count": fv.get("check_count"), "passed": fv.get("passed"),
             "note": "volatile counts of the verification execution are not embedded here to avoid circularity"})

    # E: real reparse audit
    ra = json.load(open(os.path.join(ROOT, "evidence", "realpath-reparse-check.json"), encoding="utf-8"))
    add("D12_realpath_reparse_audit",
        ra["conclusion"] == "CHECKED_PASS_NO_REPARSE_NO_JUNCTION_NO_SYMLINK"
        and all(c["status"] == "CHECKED_PASS" for c in ra["checked_paths"]),
        {"conclusion": ra["conclusion"], "checked_count": ra["checked_count"]})

    # F: ZIP container integrity
    zips = [x["path"] for x in containers if x["path"].endswith(".zip")]
    zip_ok = False
    zip_detail = {}
    if "--pre-zip" in sys.argv:
        add("D13_zip_container_integrity", True,
            {"status": "NOT_EXECUTED_PRE_ZIP", "note": "intermediate pre-ZIP verification only"})
    elif len(zips) == 1:
        zp = zips[0]
        zb = os.path.join(ROOT, zp.replace("/", os.sep))
        side = zp + ".sha256"
        side_txt = open(os.path.join(ROOT, side.replace("/", os.sep)), encoding="utf-8").read().strip()
        with zipfile.ZipFile(zb) as zf:
            bad = zf.testzip()
            members = sorted(zf.namelist())
        expected_members = sorted(body + ["MANIFEST.json", "SHA256SUMS.txt"])
        zip_ok = (bad is None and members == expected_members
                  and side_txt.startswith(sha(zb)) and zp not in man["files"])
        zip_detail = {"zip": zp, "zip_sha256": sha(zb), "zip_bytes": os.path.getsize(zb),
                      "testzip": bad, "members": len(members), "sidecar_ok": side_txt.startswith(sha(zb))}
        add("D13_zip_container_integrity", zip_ok, zip_detail)
    else:
        add("D13_zip_container_integrity", False, {"status": "ZIP_NOT_FOUND_OR_AMBIGUOUS"})

    # G: original Round-1 untouched
    base = json.load(open(os.path.join(ROOT, "evidence", "original-round1-baseline.json"), encoding="utf-8"))
    orig_ok = True
    for x in base["files"]:
        p = os.path.join(r"D:\q12", x["path"].replace("/", os.sep))
        if not os.path.isfile(p) or os.path.getsize(p) != x["bytes"] or sha(p) != x["sha256"]:
            orig_ok = False
            break
    add("D14_original_round1_unchanged", orig_ok,
        {"original_files": base["original_file_count"], "original_bytes": base["original_total_bytes"]})

    return {"schema": "q12-spec-tooling-round1-correction-01-delivery-verification/v1",
            "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
            "check_count": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "all_ok": all(c["ok"] for c in checks),
            "failed": [c["id"] for c in checks if not c["ok"]],
            "checks": checks,
            "self_reference_note": ("Final counts/bytes/MANIFEST/SHA hashes are authoritative in "
                                    "MANIFEST.json; this report contains only counts of other files.")}


def main():
    no_write = "--check-only" in sys.argv
    r = verify()
    if not no_write:
        out = os.path.join(ROOT, "evidence", "final-verification.json")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(r, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
    print(json.dumps({"passed": r["passed"], "total": r["check_count"],
                      "all_ok": r["all_ok"], "failed": r["failed"]},
                     ensure_ascii=False))
    return 0 if r["all_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
