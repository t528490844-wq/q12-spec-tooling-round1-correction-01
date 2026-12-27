# -*- coding: utf-8 -*-
"""Unified evidence ledger for Q12-SPEC-TOOLING-ROUND1-CORRECTION-01.

Single source of truth for:
  - write targets (evidence/write-targets.csv)
  - declared in-boundary reads (evidence/read-targets.csv)
  - individual subprocess execution records (evidence/executions/EX-XXXX.json + logs)
  - canonical path / realpath boundary enforcement (generator/boundary_audit.py)

All execution records are NEW executions performed during this correction in the isolated
directory D:\\q12\\round1-evidence-correction; they are never presented as original Round-1 runs.
"""
import contextvars
import csv
import datetime
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boundary_audit import AUTHORIZED_ROOT, within_root

ROOT = os.path.abspath(AUTHORIZED_ROOT)
if os.path.normcase(ROOT) != AUTHORIZED_ROOT:
    raise SystemExit("BLOCKED: unauthorized root %s" % ROOT)

EVIDENCE = os.path.join(ROOT, "evidence")
WRITE_LOG = os.path.join(EVIDENCE, "write-targets.csv")
READ_LOG = os.path.join(EVIDENCE, "read-targets.csv")
EXEC_DIR = os.path.join(EVIDENCE, "executions")
PHASE = contextvars.ContextVar("q12_phase", default="CORRECTION_EXECUTION")
EXEC_ID = contextvars.ContextVar("q12_exec_id", default="MANUAL_OR_BUILD")

WRITE_FIELDS = ["seq", "utc", "phase", "operation", "path", "canonical_path",
                "result", "execution_id", "actor", "boundary_ok"]
READ_FIELDS = ["seq", "utc", "phase", "path", "canonical_path",
               "result", "execution_id", "actor", "boundary_ok"]
EXEC_CATEGORIES = ("TEST", "VALIDATION", "REPORT_GENERATION", "TOOL_CALL")


def utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def json_dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def set_phase(phase):
    PHASE.set(phase)


def set_execution_id(eid):
    EXEC_ID.set(eid)


def rel_of(path):
    p = os.path.abspath(path)
    if os.path.normcase(os.path.commonpath([ROOT, p])) != ROOT:
        raise RuntimeError("BOUNDARY_VIOLATION: %s" % path)
    return os.path.relpath(p, ROOT).replace("\\", "/")


def resolve(rel):
    """Resolve rel strictly inside ROOT, including realpath/junction check."""
    p = os.path.abspath(os.path.join(ROOT, rel.replace("/", os.sep)))
    chk = within_root(p, ROOT)
    if not chk["ok"]:
        raise RuntimeError("BOUNDARY_VIOLATION: %s (%s)" % (rel, chk["error"]))
    return chk["target"]


def _next_seq(path, fields):
    if not os.path.isfile(path):
        return 1
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return (max(int(r["seq"]) for r in rows) + 1) if rows else 1


def _append(path, fields, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\r\n")
        if f.tell() == 0:
            w.writeheader()
        w.writerow(row)


def log_write(rel, operation, actor, result="SUCCESS", phase=None, execution_id=None):
    p = os.path.abspath(os.path.join(ROOT, rel.replace("/", os.sep)))
    chk = within_root(p, ROOT)
    _append(WRITE_LOG, WRITE_FIELDS, {
        "seq": _next_seq(WRITE_LOG, WRITE_FIELDS),
        "utc": utc(), "phase": phase or PHASE.get(), "operation": operation,
        "path": rel.replace("\\", "/"),
        "canonical_path": chk.get("realpath", ""),
        "result": result, "execution_id": execution_id or EXEC_ID.get(),
        "actor": actor, "boundary_ok": "YES" if chk["ok"] else "NO",
    })
    if not chk["ok"]:
        raise RuntimeError("BOUNDARY_VIOLATION: %s" % rel)


def log_read(rel, actor, result="SUCCESS", phase=None, execution_id=None):
    p = os.path.abspath(os.path.join(ROOT, rel.replace("/", os.sep)))
    chk = within_root(p, ROOT)
    _append(READ_LOG, READ_FIELDS, {
        "seq": _next_seq(READ_LOG, READ_FIELDS),
        "utc": utc(), "phase": phase or PHASE.get(),
        "path": rel.replace("\\", "/"),
        "canonical_path": chk.get("realpath", ""),
        "result": result, "execution_id": execution_id or EXEC_ID.get(),
        "actor": actor, "boundary_ok": "YES" if chk["ok"] else "NO",
    })
    if not chk["ok"]:
        raise RuntimeError("BOUNDARY_VIOLATION: %s" % rel)


def write_text(rel, text, actor="correction_core.py", operation="CREATE", log=True):
    p = resolve(rel)
    exists = os.path.isfile(p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if log:
        log_write(rel, "OVERWRITE" if exists else "CREATE", actor)
    return p


def write_json(rel, obj, actor="correction_core.py", operation="CREATE", log=True):
    return write_text(rel, json_dumps(obj), actor=actor, operation=operation, log=log)


def mkdir(rel, actor="correction_core.py", log=True):
    p = resolve(rel)
    if not os.path.isdir(p):
        os.makedirs(p, exist_ok=True)
        if log:
            log_write(rel, "MKDIR", actor)
    return p


def directory_state():
    out = []
    for r, ds, fs in os.walk(ROOT):
        ds[:] = sorted(d for d in ds if d != "__pycache__")
        for fn in sorted(fs):
            p = os.path.join(r, fn)
            out.append({"path": os.path.relpath(p, ROOT).replace("\\", "/"),
                        "bytes": os.path.getsize(p), "sha256": sha(p)})
    return sorted(out, key=lambda x: x["path"])


def environment():
    return {"python": sys.version.split()[0], "executable": sys.executable,
            "platform": sys.platform, "flags": "-X utf8 -I -B",
            "cwd": os.getcwd(), "pythonutf8": os.environ.get("PYTHONUTF8", "1"),
            "pycache_writes_disabled": True}


def next_execution_id():
    os.makedirs(EXEC_DIR, exist_ok=True)
    n = len([f for f in os.listdir(EXEC_DIR) if f.endswith(".json") and f.startswith("EX-")]) + 1
    while os.path.isfile(os.path.join(EXEC_DIR, "EX-%04d.json" % n)):
        n += 1
    return "EX-%04d" % n


def run_subprocess(argv, category, rel_stdout_log=None, rel_input=None, rel_output=None,
                   phase=None, execution_id=None, cwd=None, log_writes=True):
    """Execute one subprocess and write a complete individual execution record."""
    if category not in EXEC_CATEGORIES:
        raise ValueError("invalid execution category %s" % category)
    eid = execution_id or next_execution_id()
    ph = phase or PHASE.get()
    t0 = utc()
    proc = subprocess.run(argv, cwd=cwd or ROOT, capture_output=True, text=True, encoding="utf-8")
    t1 = utc()
    out_rel = rel_stdout_log or ("evidence/executions/%s.stdout.log" % eid)
    err_rel = "evidence/executions/%s.stderr.log" % eid
    write_text(out_rel, proc.stdout, actor=eid, operation="CREATE", log=False)
    write_text(err_rel, proc.stderr, actor=eid, operation="CREATE", log=False)
    if log_writes:
        log_write(out_rel, "CREATE", eid, phase=ph, execution_id=eid)
        log_write(err_rel, "CREATE", eid, phase=ph, execution_id=eid)
    rec = {
        "schema": "q12-spec-tooling-round1-correction-01-execution-record/v1",
        "execution_id": eid,
        "phase": ph,
        "category": category,
        "is_correction_reexecution": True,
        "is_original_round1_execution": False,
        "command": " ".join(argv),
        "argv": argv,
        "cwd": cwd or ROOT,
        "environment": environment(),
        "started_utc": t0, "ended_utc": t1, "exit_code": proc.returncode,
        "input": rel_input,
        "input_sha256": sha(os.path.join(ROOT, rel_input.replace("/", os.sep)))
                        if rel_input and os.path.isfile(os.path.join(ROOT, rel_input.replace("/", os.sep))) else None,
        "output": rel_output,
        "output_sha256": sha(os.path.join(ROOT, rel_output.replace("/", os.sep)))
                         if rel_output and os.path.isfile(os.path.join(ROOT, rel_output.replace("/", os.sep))) else None,
        "stdout_log": out_rel, "stdout_bytes": len(proc.stdout.encode("utf-8")),
        "stdout_sha256": sha(os.path.join(ROOT, out_rel.replace("/", os.sep))),
        "stderr_log": err_rel, "stderr_bytes": len(proc.stderr.encode("utf-8")),
        "stderr_sha256": sha(os.path.join(ROOT, err_rel.replace("/", os.sep))),
        "stdout": proc.stdout, "stderr": proc.stderr,
    }
    write_json("evidence/executions/%s.json" % eid, rec, actor=eid, operation="CREATE", log=False)
    if log_writes:
        log_write("evidence/executions/%s.json" % eid, "CREATE", eid, phase=ph, execution_id=eid)
    return rec


def execution_records():
    os.makedirs(EXEC_DIR, exist_ok=True)
    out = []
    for fn in sorted(os.listdir(EXEC_DIR)):
        if fn.startswith("EX-") and fn.endswith(".json"):
            with open(os.path.join(EXEC_DIR, fn), encoding="utf-8") as f:
                obj = json.load(f)
            if not obj.get("reserved"):
                out.append(obj)
    return out
