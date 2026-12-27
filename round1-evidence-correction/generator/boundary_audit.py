# -*- coding: utf-8 -*-
"""Real Windows path / reparse-point / junction / symlink boundary audit.

Correction task: Q12-SPEC-TOOLING-ROUND1-CORRECTION-01.
Authorized root: D:\\q12\\round1-evidence-correction.

No static 'reparse_point = false' or 'external_paths_read = []' success values are used.
Every result is derived from actual kernel API / os.path.realpath / os.path.islink calls.
Detection failure returns BLOCKED rather than defaulting to safe.
"""
import ctypes
import datetime
import json
import os
from ctypes import wintypes

AUTHORIZED_ROOT = os.path.normcase(os.path.abspath(r"D:\q12\round1-evidence-correction"))
ORIGINAL_ROOT = os.path.normcase(os.path.abspath(r"D:\q12"))
DEPRECATED_DIR = r"D:\Q12-SPEC-TOOLING-ROUND1"
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
IO_REPARSE_TAG_SYMLINK = 0xA000000C
IO_REPARSE_TAG_APPEXECLINK = 0x8000001B

_kernel32 = ctypes.windll.kernel32
_kernel32.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetFileAttributesW.restype = wintypes.DWORD
_kernel32.FindFirstFileW.restype = ctypes.c_void_p
_kernel32.FindClose.argtypes = [ctypes.c_void_p]
_kernel32.FindClose.restype = wintypes.BOOL
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class WIN32_FIND_DATAW(ctypes.Structure):
    _fields_ = [
        ("dwFileAttributes", wintypes.DWORD),
        ("ftCreationTime", wintypes.FILETIME),
        ("ftLastAccessTime", wintypes.FILETIME),
        ("ftLastWriteTime", wintypes.FILETIME),
        ("nFileSizeHigh", wintypes.DWORD),
        ("nFileSizeLow", wintypes.DWORD),
        ("dwReserved0", wintypes.DWORD),
        ("dwReserved1", wintypes.DWORD),
        ("cFileName", wintypes.WCHAR * 260),
        ("cAlternateFileName", wintypes.WCHAR * 14),
    ]


_kernel32.FindFirstFileW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(WIN32_FIND_DATAW)]


def utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def probe_path(path):
    """Return raw kernel + python evidence for one path; never assume safety."""
    p = os.path.abspath(path)
    rec = {
        "path": p,
        "checked_utc": utc(),
        "status": "NOT_EXECUTED",
        "attributes_hex": None,
        "reparse_flag_by_attributes": None,
        "reparse_tag_hex": None,
        "reparse_tag_name": None,
        "os_path_islink": None,
        "realpath": None,
        "realpath_equals_path": None,
        "error": None,
    }
    try:
        attrs = _kernel32.GetFileAttributesW(p)
        if attrs == INVALID_FILE_ATTRIBUTES or attrs < 0:
            rec["status"] = "ABSENT"
            rec["error"] = "GetFileAttributesW=INVALID_FILE_ATTRIBUTES(%d)" % ctypes.get_last_error()
            return rec
        rec["attributes_hex"] = hex(attrs)
        rec["reparse_flag_by_attributes"] = bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)
        rec["os_path_islink"] = bool(os.path.islink(p))
        rec["realpath"] = os.path.realpath(p)
        rec["realpath_equals_path"] = os.path.normcase(rec["realpath"]) == os.path.normcase(p)

        fd = WIN32_FIND_DATAW()
        query = p + "*" if p.endswith("\\") else p
        handle = _kernel32.FindFirstFileW(query, ctypes.byref(fd))
        if handle in (None, INVALID_HANDLE_VALUE):
            rec["status"] = "UNABLE_TO_CHECK"
            rec["error"] = "FindFirstFileW failed (%d)" % ctypes.get_last_error()
            return rec
        try:
            tag = fd.dwReserved0
            rec["reparse_tag_hex"] = hex(tag)
            rec["reparse_tag_name"] = {
                IO_REPARSE_TAG_MOUNT_POINT: "IO_REPARSE_TAG_MOUNT_POINT",
                IO_REPARSE_TAG_SYMLINK: "IO_REPARSE_TAG_SYMLINK",
                IO_REPARSE_TAG_APPEXECLINK: "IO_REPARSE_TAG_APPEXECLINK",
            }.get(tag, "NONE" if tag == 0 else "OTHER_REPARSE_TAG")
        finally:
            _kernel32.FindClose(handle)

        has_reparse = (rec["reparse_flag_by_attributes"] or rec["os_path_islink"]
                       or rec["reparse_tag_hex"] not in (None, "0x0"))
        if has_reparse:
            rec["status"] = "CHECKED_RISK"
        elif not rec["realpath_equals_path"]:
            rec["status"] = "CHECKED_RISK"
        else:
            rec["status"] = "CHECKED_PASS"
        return rec
    except Exception as exc:
        rec["status"] = "UNABLE_TO_CHECK"
        rec["error"] = repr(exc)
        return rec


def within_root(path, root=AUTHORIZED_ROOT):
    """Resolve final path and prove it stays inside authorized root; BLOCKED on failure."""
    try:
        target = os.path.abspath(path)
        real = os.path.realpath(target)
        r_root = os.path.realpath(root)
        if os.path.normcase(r_root) != AUTHORIZED_ROOT:
            raise RuntimeError("root realpath outside authorized root: %s" % r_root)
        if os.path.commonpath([r_root, real]) != r_root or os.path.normcase(real) == r_root:
            raise RuntimeError("target outside root after realpath: %s" % real)
        # Also check each existing ancestor below root for reparse/junction
        cur = target
        r_root_nc = os.path.normcase(r_root)
        while os.path.normcase(cur) != r_root_nc:
            pr = probe_path(cur)
            if pr["status"] in ("UNABLE_TO_CHECK", "CHECKED_RISK"):
                raise RuntimeError("ancestor boundary check %s: %s" % (pr["status"], cur))
            if pr["status"] == "ABSENT":
                # Target not yet created; its existing parent chain remains inside root.
                break
            parent = os.path.dirname(cur)
            if parent == cur or os.path.normcase(parent) == r_root_nc:
                break
            cur = parent
        return {"ok": True, "target": target, "realpath": real, "root_realpath": r_root}
    except Exception as exc:
        return {"ok": False, "status": "BLOCKED", "error": repr(exc), "target": path}


def audit_tree(root=AUTHORIZED_ROOT):
    """Audit root, every component from D:\\ down, and every subdirectory under root."""
    checked = []
    # ancestor components from drive root to authorized root
    components = []
    cur = os.path.abspath(root)
    while True:
        components.append(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    components.reverse()
    for c in components:
        checked.append(probe_path(c))
    # all subdirectories under root
    for r, ds, fs in os.walk(root):
        ds.sort()
        for d in ds:
            if d == "__pycache__":
                continue
            checked.append(probe_path(os.path.join(r, d)))
    statuses = {}
    for c in checked:
        statuses[c["status"]] = statuses.get(c["status"], 0) + 1
    risk = any(c["status"] in ("CHECKED_RISK", "UNABLE_TO_CHECK") for c in checked)
    return {
        "schema": "q12-spec-tooling-round1-correction-01-realpath-reparse-audit/v1",
        "checked_utc": utc(),
        "authorized_root": root,
        "method": ("ctypes kernel32.GetFileAttributesW(FILE_ATTRIBUTE_REPARSE_POINT=0x400) + "
                   "kernel32.FindFirstFileW(dwReserved0 reparse tag) + os.path.islink + os.path.realpath"),
        "checked_paths": checked,
        "checked_count": len(checked),
        "status_counts": statuses,
        "conclusion": "BLOCKED" if risk else "CHECKED_PASS_NO_REPARSE_NO_JUNCTION_NO_SYMLINK",
        "deprecated_dir_probe": probe_path(DEPRECATED_DIR),
    }


if __name__ == "__main__":
    res = audit_tree()
    print(json.dumps({"conclusion": res["conclusion"], "checked_count": res["checked_count"],
                      "status_counts": res["status_counts"],
                      "deprecated_dir": res["deprecated_dir_probe"]["status"]}, ensure_ascii=False))
    raise SystemExit(0 if res["conclusion"] != "BLOCKED" else 3)
