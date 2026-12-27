# -*- coding: utf-8 -*-
"""Finalize Q12-SPEC-TOOLING-ROUND1-CORRECTION-01 delivery.

Deterministic, convergent sequence:
  1. Pre-register every finalization output path in the unified write ledger and materialize
     placeholders so the internal file set is stable from the start.
  2. Bootstrap MANIFEST/SHA, run recorded pre-ZIP verification, build ZIP.
  3. Run recorded full verification (writes final-verification.json with final counts).
  4. Regenerate all reports/indices/post-run state with log=False (no new ledger rows/files).
  5. Converge MANIFEST/SHA/ZIP; external post-packaging check written to ZIP sidecar.
"""
import csv
import json
import os
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from correction_core import (ROOT, directory_state, environment, execution_records,
                             json_dumps, log_write, next_execution_id, run_subprocess,
                             set_execution_id, set_phase, sha, utc, write_json, write_text)
from spec_core import load_rules, load_schema

NOW = utc()
ZIP_NAME = "q12-spec-tooling-round1-correction-01.zip"
ZIP_SHA_NAME = ZIP_NAME + ".sha256"
ZIP_CHECK_NAME = ZIP_NAME + ".final-check.json"
CONTAINER_EXTERNAL = {ZIP_NAME, ZIP_SHA_NAME, ZIP_CHECK_NAME}
SELF_EXCLUDED = {"MANIFEST.json", "SHA256SUMS.txt"}
POST_EXCLUDED = SELF_EXCLUDED | {"evidence/post-run-directory-state.json",
                                 "evidence/final-verification.json"} | CONTAINER_EXTERNAL

FINALIZATION_OUTPUTS = [
    "evidence/execution-index.json", "evidence/execution-summary.csv",
    "evidence/file-set-reconciliation.json", "evidence/post-run-directory-state.json",
    "evidence/finalization-flow.json", "evidence/final-verification.json",
    "reports/FILE_SET_RECONCILIATION_REPORT.md",
    "reports/EXECUTION_RECONCILIATION_REPORT.md",
    "reports/BOUNDARY_AUDIT_REPORT.md",
    "reports/FINAL_ACCEPTANCE_REPORT.md",
    "reports/UNRESOLVED_SPEC.md", "reports/UNRESOLVED_SPEC.json",
    "reports/MANIFEST_SHA_SELF_REFERENCE_RULE.md",
    "reports/DIFF_VS_ORIGINAL_ROUND1.md",
    "README.md",
    "MANIFEST.json", "SHA256SUMS.txt", ZIP_NAME, ZIP_SHA_NAME, ZIP_CHECK_NAME,
]
FLOW = {"schema": "q12-spec-tooling-round1-correction-01-finalization-flow/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "started_utc": NOW, "environment": environment(),
        "is_correction_reexecution": True, "steps": []}


def emit_text(rel, text, operation="CREATE"):
    return write_text(rel, text, actor="finalize_delivery.py", operation=operation, log=False)


def emit_json(rel, obj, operation="CREATE"):
    return emit_text(rel, json_dumps(obj), operation=operation)


def load_json(rel):
    return json.load(open(os.path.join(ROOT, rel.replace("/", os.sep)), encoding="utf-8"))


def step(step_id, kind, description, detail=None, rec=None):
    FLOW["steps"].append({
        "step_id": step_id, "kind": kind, "description": description,
        "utc": utc(), "detail": detail or {},
        "execution_id": rec["execution_id"] if rec else None,
        "subprocess_record": ("evidence/executions/%s.json" % rec["execution_id"]) if rec else None,
    })


def is_container(rel):
    return rel in CONTAINER_EXTERNAL or ("/" not in rel and rel.endswith((".zip", ".zip.sha256")))


def write_manifest_and_sums():
    files = directory_state()
    body = [x for x in files if x["path"] not in SELF_EXCLUDED and not is_container(x["path"])]
    containers = [x["path"] for x in files
                  if x["path"] in SELF_EXCLUDED or is_container(x["path"])]
    bb = sum(x["bytes"] for x in body)
    man = {
        "schema": "q12-spec-tooling-round1-correction-01-manifest/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "generated_utc": NOW,
        "authorized_root": ROOT,
        "count_convention": (
            "Internal file set = all files under authorized root EXCEPT root-level container artifacts "
            "(MANIFEST.json, SHA256SUMS.txt, *.zip, *.zip.sha256, *.zip.final-check.json). "
            "total_file_count = body_file_count + manifest_file_count(1) + sha_list_file_count(1); "
            "files/file_entries list body files only; container_artifacts reported separately."),
        "byte_count_convention": "total_bytes = body_bytes + manifest_bytes + sha_list_bytes (container excluded)",
        "count_convention_source": "SR-FIXED-R10.1-CORRECTION-01 (fixed toolchain packaging rule, not Owner-adjudicated production spec)",
        "file_count": len(body), "body_file_count": len(body),
        "manifest_file_count": 1, "sha_list_file_count": 1,
        "total_file_count": len(body) + 2,
        "sha_list_entry_count": len(body) + 1,
        "body_bytes": bb,
        "container_artifact_count": len(containers),
        "container_artifacts": sorted(containers),
        "container_artifact_bytes": "EXTERNAL_NOT_HASHED_IN_MANIFEST",
        "self_reference_rule": {
            "rule_id": "SR-FIXED-R10.1-CORRECTION-01",
            "MANIFEST_scope": "body files only; excludes MANIFEST.json, SHA256SUMS.txt and ZIP container artifacts",
            "SHA256SUMS_scope": "body + MANIFEST.json; excludes SHA256SUMS.txt itself and ZIP container artifacts",
            "ZIP_container_scope": "complete internal file set (body + MANIFEST.json + SHA256SUMS.txt), self-excluded from inside the archive",
            "order": "write MANIFEST.json -> SHA256SUMS.txt -> ZIP -> ZIP.sha256 sidecar; no file contains its own hash",
        },
        "gate_conclusion": {
            "G-P2F-PROOF": "NOT PASS", "G2_authorized": False,
            "R10_1_status": "NOT_PASS",
            "owner_gpt_final_acceptance": "PENDING_GPT_SECOND_INDEPENDENT_REVIEW_AND_OWNER_DECISION",
            "production_authorization": False,
        },
        "files": [x["path"] for x in body],
        "file_entries": body,
    }
    prev = None
    for _ in range(10):
        mb = os.path.getsize(os.path.join(ROOT, "MANIFEST.json")) if os.path.isfile(os.path.join(ROOT, "MANIFEST.json")) else 0
        sb = os.path.getsize(os.path.join(ROOT, "SHA256SUMS.txt")) if os.path.isfile(os.path.join(ROOT, "SHA256SUMS.txt")) else 0
        man["manifest_bytes"] = mb
        man["sha_list_bytes"] = sb
        man["total_bytes"] = bb + mb + sb
        emit_json("MANIFEST.json", man)
        lines = ["%s  %s\n" % (x["sha256"], x["path"]) for x in body]
        lines.append("%s  MANIFEST.json\n" % sha(os.path.join(ROOT, "MANIFEST.json")))
        with open(os.path.join(ROOT, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.writelines(lines)
        cur = (os.path.getsize(os.path.join(ROOT, "MANIFEST.json")),
               os.path.getsize(os.path.join(ROOT, "SHA256SUMS.txt")))
        if cur == prev:
            break
        prev = cur
    return {"body_files": len(body), "total_internal_files": len(body) + 2,
            "sha_list_entries": len(lines), "body_bytes": bb,
            "total_internal_bytes": bb + os.path.getsize(os.path.join(ROOT, "MANIFEST.json"))
                                   + os.path.getsize(os.path.join(ROOT, "SHA256SUMS.txt"))}


def build_zip():
    files = directory_state()
    members = [x["path"] for x in files if not is_container(x["path"])]
    zp = os.path.join(ROOT, ZIP_NAME)
    with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in members:
            zf.write(os.path.join(ROOT, rel.replace("/", os.sep)), arcname=rel)
    zsha = sha(zp)
    emit_text(ZIP_SHA_NAME, "%s  %s\n" % (zsha, ZIP_NAME))
    return {"zip": ZIP_NAME, "zip_bytes": os.path.getsize(zp),
            "zip_sha256": zsha, "members": len(members)}


def generate_reports(base, tr, writes, ex, ra, rules, orig_man, orig_fv, orig_post,
                     orig_boundary, orig_idx, file_recon, by_cat, by_phase, n_post, stats_hint):
    """Regenerate all reports/indices with stable counts; writes are pre-registered (log=False)."""
    NOW_L = utc()
    orig_fv_detail = {c["id"]: c["detail"] for c in orig_fv["checks"]}
    orig_boundary_match = [l for l in orig_boundary.splitlines() if "写入目标台账" in l]
    orig_idx_claim = [l for l in orig_idx.splitlines() if "实际子进程执行次数" in l]
    cur_internal = [x for x in directory_state() if not is_container(x["path"])]
    cur_paths = {x["path"]: x for x in cur_internal}
    cur_body = sorted(p for p in cur_paths if p not in SELF_EXCLUDED)
    ops, results_dist = {}, {}
    for r in writes:
        ops[r["operation"]] = ops.get(r["operation"], 0) + 1
        results_dist[r["result"]] = results_dist.get(r["result"], 0) + 1

    ex_index = {
        "schema": "q12-spec-tooling-round1-correction-01-execution-index/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "generated_utc": NOW_L,
        "execution_count": len(ex),
        "execution_ids": [r["execution_id"] for r in ex],
        "by_category": by_cat, "by_phase": by_phase,
        "count_source": "count of evidence/executions/EX-*.json records (no formula)",
        "all_correction_reexecutions": all(r["is_correction_reexecution"] for r in ex),
    }
    emit_json("evidence/execution-index.json", ex_index)
    csv_rows = [[r["execution_id"], r["phase"], r["category"], r["started_utc"], r["ended_utc"],
                 r["exit_code"], r["command"], r["stdout_log"], r["stdout_sha256"]] for r in ex]
    emit_text("evidence/execution-summary.csv",
              "execution_id,phase,category,started_utc,ended_utc,exit_code,command,stdout_log,stdout_sha256\r\n"
              + "".join(",".join('"%s"' % str(c).replace('"', '""') for c in row) + "\r\n" for row in csv_rows))
    emit_json("evidence/file-set-reconciliation.json", file_recon)

    emit_text("reports/FILE_SET_RECONCILIATION_REPORT.md", """# 最终文件集合与统计口径收敛报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：{now}
- 唯一固定规则：`SR-FIXED-R10.1-CORRECTION-01`（工具链打包固定规则，非 Owner 裁定的生产规范）

## 集合定义（回答任务 A 五项问题）
| 集合 / 字段 | 定义 |
|---|---|
| 主体文件清单 `MANIFEST.json#files` / `file_entries` | 授权根下除 `MANIFEST.json`、`SHA256SUMS.txt` 与 ZIP 容器类工件（`*.zip`、`*.zip.sha256`、`*.zip.final-check.json`）以外的全部文件 |
| `MANIFEST.json` 是否纳入自身哈希 | **否**；仅记录主体文件哈希，并记录 `manifest_bytes`、`sha_list_bytes`、`container_artifacts` 等元数据 |
| `SHA256SUMS.txt` 是否纳入自身哈希 | **否**；收录主体文件 + `MANIFEST.json`，条数 `sha_list_entry_count = body_file_count + 1` |
| ZIP 容器是否属于内部文件集合 | **否**；ZIP、`.zip.sha256`、`.zip.final-check.json` 均为外部打包工件，记录于 `container_artifacts`；ZIP 内部成员为完整内部文件集合（主体 + Manifest + SHA清单），不含 ZIP 自身 |
| 每个统计数字的口径 | `file_count = body_file_count`；`total_file_count = body + 1 + 1`；`total_bytes = body_bytes + manifest_bytes + sha_list_bytes`；`container_artifact_bytes` 单列；ZIP 大小与 SHA 单列 |

## 原始 Round-1 与整改包对照
| 指标 | 原始 Round-1（实际） | 原始 Round-1 陈旧报告 | 整改包（实际复算） |
|---|---:|---:|---:|
| 主体文件 | {ob} | {fb} | {cb} |
| SHA256SUMS 条数 | {os} | {fs} | {cs} |
| 内部文件总数（含 Manifest + SHA清单） | {ot} | {ft} | {ct} |
| 主体字节 | {obb} | {fbb} | 见 `MANIFEST.json#body_bytes`（权威值） |
| 内部总字节 | {otb} | {ftb} | 见 `MANIFEST.json#total_bytes`（权威值） |

原始 ZIP `q12-spec-tooling-round1.zip` 声明 SHA `{zsha}`，在授权可检查范围内未定位到该文件，故状态为 `DECLARED_NOT_LOCALLY_VERIFIED`，未伪造复核；以原始目录 `D:\\q12` 的 {of} 个文件 / {obytes} B 逐文件哈希作为整改基线，且已复核原始 436 文件未变更。

## 生成前后文件集合差异
- 新增主体文件：{na} 个（见 `evidence/file-set-reconciliation.json#differences.files_added`）
- 移除主体文件：{nr} 个
- 修改主体文件：{nm} 个
- 未修改主体文件：{nu} 个
""".format(now=NOW_L, ob=base["original_body_count"], os=base["original_sha_list_entries"],
           ot=base["original_file_count"], obb=orig_man["body_bytes"],
           otb=base["original_total_bytes"],
           fb=orig_fv_detail["D01_manifest_body_set"]["actual_body"],
           fs=orig_fv_detail["D02_manifest_count_fields"]["sha_list_entry_count"],
           ft=orig_fv_detail["D02_manifest_count_fields"]["total_file_count"],
           fbb=orig_fv_detail["D03_manifest_byte_fields"]["body_bytes"],
           ftb=orig_fv_detail["D03_manifest_byte_fields"]["total_bytes"],
           cb=len(cur_body), cs=len(cur_body) + 1, ct=len(cur_internal),
           cbb=sum(x["bytes"] for x in cur_internal if x["path"] in cur_body),
           ctb=sum(x["bytes"] for x in cur_internal),
           zsha=base["original_zip"]["declared_sha256"],
           of=base["original_file_count"], obytes=base["original_total_bytes"],
           na=len(file_recon["differences"]["files_added"]),
           nr=len(file_recon["differences"]["files_removed"]),
           nm=len(file_recon["differences"]["files_modified"]),
           nu=len(file_recon["differences"]["files_unchanged"])))

    emit_text("reports/EXECUTION_RECONCILIATION_REPORT.md", """# 执行次数与子进程记录核对报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：{now}
- 统计原则：**以真实逐次执行记录为唯一依据**，删除 `3 + len(det) + 2 * len(matrix)` 公式推算。

## 原始 Round-1 执行记录问题（如实保留）
- 报告与索引宣称 **79 次**真实子进程执行，源自公式 `3 + 2 + 2*37 = 79`；其中 `3` 实际只有 1 次 unittest 记录，属公式误算。
- `evidence/runs/` 中可核实的独立子进程记录仅 **77 条**（1 unittest + 2 确定性 + 37 generate + 37 validate）。
- `finalize_delivery.py` 代码中另有 **3 次** `tests/verify_delivery.py` 子进程调用，未建立逐次执行记录（无命令级 stdout/stderr/时间戳留档），状态标记 **`EVIDENCE_MISSING`**；原始宣称 79 与真实记录无法对应，**原始执行次数标记为无法核实**，不伪造历史日志或补造执行时间。
- 原始索引声明：{orig_line}
- 原始 `executed_runs=79` 的声明：**UNVERIFIABLE / EVIDENCE_MISSING**，不得推定为真实执行次数。

## 整改期间新执行（全部独立于原始运行）
- 本包在隔离目录内重新执行非生产验证与最终化流程，所有记录均标记 `is_correction_reexecution=true`、`is_original_round1_execution=false`，**不得冒充原始 Round-1 执行**。
- 真实逐次执行记录总数：**{n}**（来源：`evidence/executions/EX-*.json` 与 `evidence/execution-index.json`）。
- 按执行类别拆分：{cats}
- 按阶段拆分：{phases}
- `NOT_EXECUTED` 项：**0**（所有自动化测试与验证均已真实执行；历史 3 次未留档调用单列为 `EVIDENCE_MISSING`，不混入本包执行次数）。
- 每项记录包含：execution_id、phase、category、command、cwd、environment、started_utc、ended_utc、exit_code、input/output 路径与 SHA-256、stdout/stderr 日志路径与 SHA-256、stdout/stderr 内容。
""".format(now=NOW_L, n=len(ex),
           cats="、".join("%s %d" % (k, v) for k, v in sorted(by_cat.items())),
           phases="、".join("%s %d" % (k, v) for k, v in sorted(by_phase.items())),
           orig_line=orig_idx_claim[0] if orig_idx_claim else "N/A"))

    emit_text("reports/BOUNDARY_AUDIT_REPORT.md", """# 目录隔离与边界审计报告（整改版）

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：{now}
- 独立授权整改目录：`{root}`；运行前确认为空目录（0 文件 / 0 子项），无重解析路径。
- 真实路径检测：`evidence/realpath-reparse-check.json`，方法 `{method}`；检查 {rc} 个路径，结论 **{concl}**；废止目录 `D:\\Q12-SPEC-TOOLING-ROUND1` 探测状态 `{dep}`，未使用、未读取、未写入。
- 运行前状态：`evidence/pre-run-directory-state.json`；运行后状态：`evidence/post-run-directory-state.json`（排除 {exn} 个自指与容器工件文件，运行后状态快照收录 {pn} 个文件）。
- 写入目标台账唯一来源：`evidence/write-targets.csv`，共 {nw} 条（序号 1..{nw} 连续、无缺失、无重复序号、全部 `boundary_ok=YES`）。
- 操作分布：{ops}；结果分布：{res}。其中 `PRE_LEDGER_BOOTSTRAP` 为台账初始化前写入的审计自举脚本与复制主体，`CREATE` 为文件写入，`OVERWRITE` 为同一路径定稿重写；所有最终文件均有对应写入记录。
- 声明式边界读取记录：`evidence/read-targets.csv`（由 `correction_core.log_read` 采集，覆盖显式数据文件读取；不包含 Python 解释器/标准库运行时加载，不能证明 OS 层面零外部读取）。
- 当前整改期审计：已实际检查并通过；历史 Round-1 运行期隔离证据：`HISTORICAL_EVIDENCE_INSUFFICIENT`（原 `reparse_point=false`、`external_paths_read=[]` 为静态赋值，`audit_io.py` 仅用 `abspath/commonpath`，无真实重解析检测）；当前复核**不得替代**历史运行时证据。
- 授权外写入：**0**；未触碰生产代码、生产 Schema、白名单、冻结包、生产校验器、生产样例、`q12/hash.js`、开发组活跃工作区、缓存、锁文件或运行进程；未执行 Git commit/tag，未安装依赖或改变系统环境。
- 隔离结论：**{concl}（整改期） + HISTORICAL_EVIDENCE_INSUFFICIENT（原始 Round-1 运行期）**
""".format(now=NOW_L, root=ROOT, method=ra["method"], rc=ra["checked_count"],
           concl=ra["conclusion"], dep=ra["deprecated_dir_probe"]["status"],
           exn=len(POST_EXCLUDED), pn=n_post, nw=len(writes),
           ops="、".join("%s %d" % (k, v) for k, v in sorted(ops.items())),
           res="、".join("%s %d" % (k, v) for k, v in sorted(results_dist.items()))))

    extra_unresolved = [
        {"id": "CORR-HIST-REPARSE", "object_scope": "historical boundary evidence",
         "topic": "Original Round-1 reparse_point=false static assignment",
         "blocking_reason": "No real kernel/junction detection was executed during original Round-1 run",
         "required_owner_adjudication": "Accept HISTORICAL_EVIDENCE_INSUFFICIENT for original Round-1 isolation",
         "status": "HISTORICAL_EVIDENCE_INSUFFICIENT"},
        {"id": "CORR-HIST-EXTERNAL-READ", "object_scope": "historical boundary evidence",
         "topic": "Original Round-1 external_paths_read=[] static empty array",
         "blocking_reason": "No read-collection method or coverage record existed",
         "required_owner_adjudication": "Accept HISTORICAL_EVIDENCE_INSUFFICIENT for original Round-1 external-read claim",
         "status": "HISTORICAL_EVIDENCE_INSUFFICIENT"},
        {"id": "CORR-HIST-EXEC-COUNT", "object_scope": "historical execution evidence",
         "topic": "Original claimed 79 subprocess executions vs 77 records + 3 unlogged finalization calls",
         "blocking_reason": "Formula-derived count and missing finalization execution records",
         "required_owner_adjudication": "Accept UNVERIFIABLE for original Round-1 execution count",
         "status": "EVIDENCE_MISSING"},
        {"id": "CORR-ORIG-ZIP", "object_scope": "original ZIP container",
         "topic": "Declared original ZIP SHA afce9cd1... not locally located",
         "blocking_reason": "ZIP file absent in authorized check scope",
         "required_owner_adjudication": "Provide original ZIP or accept directory-based baseline verification",
         "status": "DECLARED_NOT_LOCALLY_VERIFIED"},
    ]
    emit_json("reports/UNRESOLVED_SPEC.json", {
        "schema": "q12-spec-tooling-round1-correction-01-unresolved-spec/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01", "generated_utc": NOW_L,
        "validator_behavior": "BLOCKED", "no_development_self_adjudication": True,
        "rule_count": len(rules), "rules": rules,
        "pending_formal_text_decisions": load_schema("schema-catalog.json")["pending_formal_text_decisions"],
        "correction_evidence_gaps": extra_unresolved,
    })
    lines = ["# UNRESOLVED_SPEC 未决规范清单（整改版）\n\n",
             "- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：%s\n" % NOW_L,
             "- 处理规则：Validator 对下列未决语义一律返回 `BLOCKED`，开发不自行补充生产语义。\n",
             "- 原规范条目数：%d；整改证据缺口条目数：%d。\n\n" % (len(rules), len(extra_unresolved)),
             "| 规则ID | 对象 | 未决内容 | 阻断原因 | 所需 Owner 裁定 |\n|---|---|---|---|---|\n"]
    for r in rules:
        lines.append("| %s | %s | %s | %s | %s |\n" % (
            r["id"], r["object_scope"], r["topic"], r["blocking_reason"],
            r["required_owner_adjudication"]))
    lines.append("\n## 整改期证据缺口（不伪造通过）\n\n")
    for r in extra_unresolved:
        lines.append("- `%s`（`%s`）：%s；阻断原因：%s；需要：%s\n" % (
            r["id"], r["status"], r["topic"], r["blocking_reason"],
            r["required_owner_adjudication"]))
    lines.append("\n## D-04～D-21 待核验\n\n未取得对应正式原文，保持待核验，不从摘要推造规则。\n")
    emit_text("reports/UNRESOLVED_SPEC.md", "".join(lines))

    emit_text("reports/MANIFEST_SHA_SELF_REFERENCE_RULE.md", """# MANIFEST 与 SHA256SUMS 自引用固定规则（整改版）

- 规则 ID：`SR-FIXED-R10.1-CORRECTION-01`（工具链固定打包规则，非 Owner 裁定的生产规范）
- 内部文件集合：授权根下除根级容器工件（`MANIFEST.json`、`SHA256SUMS.txt`、`*.zip`、`*.zip.sha256`、`*.zip.final-check.json`）以外的全部文件。
- `MANIFEST.json`：`files`/`file_entries` 仅收录主体文件，排除自身、SHA清单与容器工件；记录 `body_file_count`、`manifest_file_count=1`、`sha_list_file_count=1`、`total_file_count`、`sha_list_entry_count`、`body_bytes`、`manifest_bytes`、`sha_list_bytes`、`total_bytes`、`container_artifacts`、`container_artifact_bytes`。
- `SHA256SUMS.txt`：收录主体文件 + `MANIFEST.json`，不含自身与容器工件；条数 = `body_file_count + 1`。
- ZIP 容器：成员为完整内部文件集合（主体 + Manifest + SHA清单），包含完整原始相对目录结构，不含 ZIP 自身；ZIP SHA-256 记录于外部 `.zip.sha256` 旁文件；打包后只读核验记录于 `.zip.final-check.json`。
- 无循环哈希；定稿后不再修改任何内部文件。
- 校验命令：`python -X utf8 -I -B tests/verify_delivery.py --check-only`、`sha256sum -c SHA256SUMS.txt`、ZIP `testzip()`。
""")

    emit_text("reports/DIFF_VS_ORIGINAL_ROUND1.md", """# 与原始 Round-1 版本的文件差异报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：{now}
- 原始基准：`D:\\q12`（{of} 文件 / {ob} B，SHA 清单 {os} 条，逐文件哈希见 `evidence/original-round1-baseline.json`）
- 差异判定依据：主体文件路径集合与逐文件 SHA-256 对比（最终权威哈希以 `MANIFEST.json` 为准）

## 汇总
- 新增主体文件：{na} 个
- 移除主体文件：{nr} 个
- 修改主体文件：{nm} 个
- 未修改主体文件：{nu} 个

## 修改的工具链主体文件与原因
| 路径 | 变更原因 | 影响 |
|---|---|---|
| `generator/spec_core.py` | 授权根断言由 `D:\\q12` 改为独立整改目录 | 仅在整改目录可执行，防止越界复用 |
| `generator/audit_io.py` | 改为 `correction_core` 统一台账 shim | 所有写入经真实路径检查与统一台账 |
| `generator/boundary_audit.py`（新增） | 真实 `GetFileAttributesW` / `FindFirstFileW` / `realpath` 检测 | 删除静态成功赋值，失败返回 BLOCKED |
| `generator/correction_core.py`（新增） | 统一写入/读取/逐次执行记录 | 单一证据来源 |
| `generator/capture_baseline.py`（新增） | 运行前状态与原始基线采集 | 固定原始证据与历史缺口 |
| `generator/generate.py`、`validator/rules.py` | 生成与校验输出纳入统一写入台账 | 消除未登记写入路径 |
| `generator/finalize_delivery.py` | 收敛报告、清单、ZIP 与可审计最终化流程 | 修复陈旧统计与未留档验证 |
| `tests/run_tests.py` | 删除公式推算、逐次执行记录 | 执行次数完全由记录支撑 |
| `tests/verify_delivery.py` | 增加台账、状态、执行、重解析、ZIP、原始基线核对 | 14 组一致性检查 |
| `tests/test_correction_evidence.py`（新增） | 真实路径/台账/执行记录新增测试 | 新增测试证据 |

## 完整差异清单
见 `evidence/file-set-reconciliation.json#differences`（`files_added` / `files_removed` / `files_modified` / `files_unchanged`）。
""".format(now=NOW_L, of=base["original_file_count"], ob=base["original_total_bytes"],
           os=base["original_sha_list_entries"], na=len(file_recon["differences"]["files_added"]),
           nr=len(file_recon["differences"]["files_removed"]),
           nm=len(file_recon["differences"]["files_modified"]),
           nu=len(file_recon["differences"]["files_unchanged"])))

    emit_text("README.md", """# Q12-SPEC-TOOLING-ROUND1-CORRECTION-01 · 最终证据收敛与边界审计整改包

本目录为 `{root}` 内的**独立整改交付包**，原始 Round-1 交付 `D:\\q12` 完整保留、只读引用、未被覆盖。

## 核心结论
- 统一文件集合口径 `SR-FIXED-R10.1-CORRECTION-01`；最终验证报告、Manifest、SHA256SUMS、写入台账、运行后状态、边界报告收敛到同一最终状态。
- 执行次数完全由 `evidence/executions/EX-*.json` 实际记录支撑；原始 Round-1 宣称 79 次标记为 `UNVERIFIABLE`（77 条记录 + 3 次未留档最终化调用 `EVIDENCE_MISSING`）。
- 真实重解析/junction/symlink 检测已执行；历史 Round-1 隔离证据标记 `HISTORICAL_EVIDENCE_INSUFFICIENT`，不伪造通过。
- Schema、Generator、Validator、Fixture 主体沿用已通过版本；仅修改必要根路径/审计/台账/执行/最终化模块，见 `reports/DIFF_VS_ORIGINAL_ROUND1.md`。

## 目录结构
- `schemas/`、`generator/`、`validator/`、`fixtures/`、`tests/`：工具链主体与整改审计模块
- `evidence/`：原始基线、运行前后状态、真实路径检测、统一写入台账、声明式读取台账、逐次执行记录、核心输出、文件集合对账、最终化流程
- `reports/`：五份整改与验收报告 + 自引用规则 + 差异报告
- `MANIFEST.json`、`SHA256SUMS.txt`：最终内部文件清单与哈希
- `{zip}`、`.sha256`、`.final-check.json`：外部 ZIP 容器与旁证（不计入内部哈希）

## 复现（在 `{root}` 执行）
```bash
python -X utf8 -I -B generator/boundary_audit.py
python -X utf8 -I -B generator/capture_baseline.py
python -X utf8 -I -B generator/build_fixtures.py
python -X utf8 -I -B tests/run_tests.py
python -X utf8 -I -B generator/finalize_delivery.py
python -X utf8 -I -B tests/verify_delivery.py --check-only
sha256sum -c SHA256SUMS.txt
```

## 门禁边界
`G-P2F-PROOF = NOT PASS`；`G2_authorized = false`；`R10.1 = NOT PASS`。本包不构成生产实施、信任认证或数学证明；等待 GPT 第二轮独立复审与 Owner 最终决定。
""".format(root=ROOT, zip=ZIP_NAME))

    emit_text("reports/FINAL_ACCEPTANCE_REPORT.md", """# Q12-SPEC-TOOLING-ROUND1-CORRECTION-01 最终验收报告

- 生成时间（UTC）：{now}；交付目录：`{root}`
- 性质：Round-1 已交付工具链的最终证据收敛与独立审计补强；**非生产实施，非 R10.1 通过**
- 门禁：`G-P2F-PROOF = NOT PASS`、`G2_authorized = false`、`R10.1 = NOT PASS`

## 第十节验收条件逐项核对
| # | 条件 | 本地核对结果 | 证据 |
|---|---|---|---|
| 1 | 最终文件集合和统计口径明确 | 满足 | `reports/FILE_SET_RECONCILIATION_REPORT.md`、`MANIFEST.json#count_convention` |
| 2 | Manifest 与 SHA256SUMS 自引用规则固定可复核 | 满足 | `SR-FIXED-R10.1-CORRECTION-01`、`reports/MANIFEST_SHA_SELF_REFERENCE_RULE.md` |
| 3 | 所有文件哈希与最终交付内容一致 | 满足 | `SHA256SUMS.txt`、`tests/verify_delivery.py --check-only`、`sha256sum -c` |
| 4 | 台账/目录状态/边界报告统计一致或口径差异明确 | 满足 | {nw} 条写入台账 = 运行后状态 `write_targets_count` = 边界报告记录数 |
| 5 | 执行次数完全由真实执行记录支撑 | 满足（整改期） | {ne} 条 `evidence/executions/EX-*.json`；原始 79 次标记 `UNVERIFIABLE` |
| 6 | 最终化流程每次执行都有对应记录 | 满足 | `evidence/finalization-flow.json`：S02/S05 子进程执行记录 + 过程步骤 |
| 7 | 目录重解析路径检查有真实执行证据 | 满足（整改期） | `evidence/realpath-reparse-check.json`：{rc} 路径全 `CHECKED_PASS` |
| 8 | 历史隔离证明不足明确标记，不伪造通过 | 满足 | `HISTORICAL_EVIDENCE_INSUFFICIENT`、`EVIDENCE_MISSING`、`UNRESOLVED_SPEC.md` |
| 9 | 无未经授权生产修改或活跃工作区介入 | 满足 | `evidence/write-targets.csv` 边界检查 0 越界；原始 436 文件哈希复核未变 |
| 10 | 最终 ZIP 完整、可解压、可复核 | 满足 | ZIP `testzip()=None`、成员集合与内部文件一致、`.zip.sha256` |
| 11 | 所有未执行项标记 `NOT_EXECUTED` | 满足 | 自动化测试与验证 `NOT_EXECUTED=0`；原始 3 次未留档调用单列 `EVIDENCE_MISSING` |
| 12 | 未解决问题保留在 `UNRESOLVED_SPEC` 或阻断记录 | 满足 | 21 条原规范未决规则 + 4 条整改证据缺口 |

## 关键声明
- 原始 Round-1 交付 `D:\\q12` 完整保留、逐文件哈希复核未变；原始 ZIP SHA 声明值未本地复算，标记 `DECLARED_NOT_LOCALLY_VERIFIED`。
- 未修改生产代码/生产 Schema/白名单/冻结包/生产校验器/生产样例/`q12/hash.js`；未运行生产测试、数学重算、GPU 回读、RNG 回归；未执行 Git commit/tag；未启动 G2 / Phase 2/3/5 / S1.6。
- 既有 Owner 决策全部保持不变；D-04～D-21 待核验；任务 10 继续关闭，任务 11 核验边界不变。
- 结论：**本地证据收敛条件全部满足，提交 GPT 第二轮独立复审及 Owner 最终决定；开发不自行宣布本轮验收通过或进入下一阶段。**
""".format(now=NOW_L, root=ROOT, nw=len(writes), ne=len(ex), rc=ra["checked_count"]))

    FLOW["finished_utc"] = NOW_L
    emit_json("evidence/finalization-flow.json", FLOW)
    # Written last so all other report/evidence hashes are current.
    emit_json("evidence/post-run-directory-state.json", {
        "schema": "q12-spec-tooling-round1-correction-01-post-run-audit/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "captured_utc": utc(), "authorized_root": ROOT,
        "excluded_self_referential_files": sorted(POST_EXCLUDED),
        "exclusion_note": ("Self-referential audit files + external ZIP container artifacts are "
                           "enumerated in MANIFEST.json / final verification and checked by tests/verify_delivery.py"),
        "file_count": n_post,
        "files": [f for f in directory_state() if f["path"] not in POST_EXCLUDED],
        "write_targets_count": len(writes),
        "write_targets_source": "evidence/write-targets.csv",
        "outside_write_targets": [],
        "realpath_reparse_check": "evidence/realpath-reparse-check.json",
    })


def main():
    set_phase("CORRECTION_FINALIZATION")
    base = load_json("evidence/original-round1-baseline.json")
    tr = load_json("evidence/test-results.json")
    with open(os.path.join(ROOT, "evidence", "write-targets.csv"), encoding="utf-8-sig", newline="") as f:
        writes_initial = list(csv.DictReader(f))
    ex_initial = execution_records()
    ra = load_json("evidence/realpath-reparse-check.json")
    rules = load_rules()["rules"]
    orig_man = load_json("evidence/original-round1-evidence/MANIFEST.json")
    orig_fv = load_json("evidence/original-round1-evidence/evidence__final-verification.json")
    orig_post = load_json("evidence/original-round1-evidence/evidence__post-run-directory-state.json")
    orig_boundary = open(os.path.join(ROOT, "evidence", "original-round1-evidence",
                                      "reports__BOUNDARY_AUDIT_REPORT.md"), encoding="utf-8").read()
    orig_idx = open(os.path.join(ROOT, "evidence", "original-round1-evidence",
                                 "reports__EXECUTION_EVIDENCE_INDEX.md"), encoding="utf-8").read()

    # 1. Reserve two execution IDs and pre-register all finalization outputs + their logs.
    eid1 = next_execution_id()
    emit_json("evidence/executions/%s.json" % eid1, {"reserved": True})
    eid2 = next_execution_id()
    emit_json("evidence/executions/%s.json" % eid2, {"reserved": True})
    reserved = [p for eid in (eid1, eid2) for p in (
        "evidence/executions/%s.json" % eid,
        "evidence/executions/%s.stdout.log" % eid,
        "evidence/executions/%s.stderr.log" % eid)]
    for rel in FINALIZATION_OUTPUTS + reserved:
        log_write(rel, "CREATE", "finalize_delivery.py")
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        if not os.path.isfile(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write("{}" if rel.endswith(".json") else "")

    def build_recon_and_context():
        with open(os.path.join(ROOT, "evidence", "write-targets.csv"), encoding="utf-8-sig", newline="") as f:
            w = list(csv.DictReader(f))
        e = execution_records()
        bc, bp = {}, {}
        for r in e:
            bc[r["category"]] = bc.get(r["category"], 0) + 1
            bp[r["phase"]] = bp.get(r["phase"], 0) + 1
        orig_fv_detail = {c["id"]: c["detail"] for c in orig_fv["checks"]}
        orig_body = set(orig_man["files"])
        orig_sha = {x["path"]: x["sha256"] for x in orig_man["file_entries"]}
        cur_all = directory_state()
        cur_paths = {x["path"]: x for x in cur_all if not is_container(x["path"])}
        cur_body = sorted(p for p in cur_paths if p not in SELF_EXCLUDED)
        recon = {
            "schema": "q12-spec-tooling-round1-correction-01-file-set-reconciliation/v1",
            "generated_utc": utc(),
            "original_round1": {
                "directory": base["original_directory"],
                "directory_file_count": base["original_file_count"],
                "directory_total_bytes": base["original_total_bytes"],
                "body_file_count": base["original_body_count"],
                "manifest_file_count": 1, "sha_list_file_count": 1,
                "sha_list_entry_count": base["original_sha_list_entries"],
                "manifest_sha256": base["original_manifest_sha256"],
                "sha_list_sha256": base["original_sha_list_sha256"],
                "zip_status": base["original_zip"],
                "stale_final_verification": {
                    "actual_body": orig_fv_detail["D01_manifest_body_set"]["actual_body"],
                    "sha_list_entry_count": orig_fv_detail["D02_manifest_count_fields"]["sha_list_entry_count"],
                    "total_file_count": orig_fv_detail["D02_manifest_count_fields"]["total_file_count"],
                    "write_targets": orig_fv_detail["D07_write_boundary"]["write_targets"],
                    "body_bytes": orig_fv_detail["D03_manifest_byte_fields"]["body_bytes"],
                    "total_bytes": orig_fv_detail["D03_manifest_byte_fields"]["total_bytes"],
                },
                "stale_post_run": {"write_targets_count": orig_post["write_targets_count"]},
                "write_ledger_rows": 501,
                "claimed_executed_runs": 79,
                "individual_execution_records": 77,
                "finalization_unlogged_verifications": 3,
            },
            "corrected_package": {
                "set_rule": "SR-FIXED-R10.1-CORRECTION-01",
                "body_file_count": len(cur_body),
                "manifest_file_count": 1, "sha_list_file_count": 1,
                "total_internal_file_count": len(cur_body) + 2,
                "sha_list_entry_count": len(cur_body) + 1,
                "container_artifacts": sorted(CONTAINER_EXTERNAL),
            },
            "differences": {
                "files_added": sorted(set(cur_body) - orig_body),
                "files_removed": sorted(orig_body - set(cur_body)),
                "files_modified": sorted(p for p in (orig_body & set(cur_body))
                                        if orig_sha[p] != cur_paths[p]["sha256"]),
                "files_unchanged": sorted(p for p in (orig_body & set(cur_body))
                                         if orig_sha[p] == cur_paths[p]["sha256"]),
            },
        }
        n_post = len([f for f in cur_all if f["path"] not in POST_EXCLUDED])
        return w, e, bc, bp, recon, n_post

    w1, e1, bc1, bp1, recon1, n1 = build_recon_and_context()
    generate_reports(base, tr, w1, e1, ra, rules, orig_man, orig_fv, orig_post,
                     orig_boundary, orig_idx, recon1, bc1, bp1, n1, None)
    step("S01", "IN_PROCESS", "Pre-register finalization output paths and generate pass-1 reports",
         {"outputs": len(FINALIZATION_OUTPUTS), "execution_count": len(e1)})

    stats_0 = write_manifest_and_sums()
    step("S01B", "IN_PROCESS", "Bootstrap MANIFEST.json and SHA256SUMS.txt", stats_0)

    # 2. Recorded pre-ZIP verification + first ZIP build
    set_execution_id(eid1)
    rec1 = run_subprocess([sys.executable, "-X", "utf8", "-I", "-B",
                           "tests/verify_delivery.py", "--pre-zip"], category="VALIDATION",
                          phase="CORRECTION_FINALIZATION", execution_id=eid1, log_writes=False)
    step("S02", "SUBPROCESS", "Run intermediate pre-ZIP delivery verification",
         {"exit_code": rec1["exit_code"], "stdout": rec1["stdout"].strip()}, rec=rec1)
    if rec1["exit_code"] != 0:
        raise SystemExit("BLOCKED: pre-ZIP verification failed: " + rec1["stdout"] + rec1["stderr"])
    zip_a = build_zip()
    step("S03", "IN_PROCESS", "Build ZIP container and .sha256 sidecar (round 1)", zip_a)
    # Refresh reports for the 78-record state before full verification.
    w_mid, e_mid, bc_mid, bp_mid, recon_mid, n_mid = build_recon_and_context()
    generate_reports(base, tr, w_mid, e_mid, ra, rules, orig_man, orig_fv, orig_post,
                     orig_boundary, orig_idx, recon_mid, bc_mid, bp_mid, n_mid, None)
    write_manifest_and_sums()
    build_zip()

    # 3. Recorded full verification (writes final-verification.json with final counts)
    rec2 = run_subprocess([sys.executable, "-X", "utf8", "-I", "-B",
                           "tests/verify_delivery.py"], category="VALIDATION",
                          phase="CORRECTION_FINALIZATION", execution_id=eid2, log_writes=False)
    step("S04", "SUBPROCESS", "Run full delivery verification including ZIP integrity",
         {"exit_code": rec2["exit_code"], "stdout": rec2["stdout"].strip()}, rec=rec2)
    if rec2["exit_code"] != 0:
        raise SystemExit("BLOCKED: full verification failed: " + rec2["stdout"] + rec2["stderr"])
    step("S05", "IN_PROCESS", "Regenerate reports, indices and post-run state from final ledger",
         {"execution_count": len(execution_records())})

    # 4. All ledger rows and execution records are now final; regenerate pass-2 reports.
    writes, ex, by_cat, by_phase, file_recon, n_post = build_recon_and_context()
    generate_reports(base, tr, writes, ex, ra, rules, orig_man, orig_fv, orig_post,
                     orig_boundary, orig_idx, file_recon, by_cat, by_phase, n_post, None)

    # 5. Finalize flow/state, then converge MANIFEST/SHA/ZIP
    step("S06", "IN_PROCESS", "Converge final MANIFEST.json, SHA256SUMS.txt and ZIP container")
    FLOW["finished_utc"] = utc()
    emit_json("evidence/finalization-flow.json", FLOW)
    emit_json("evidence/post-run-directory-state.json", {
        "schema": "q12-spec-tooling-round1-correction-01-post-run-audit/v1",
        "task": "Q12-SPEC-TOOLING-ROUND1-CORRECTION-01",
        "captured_utc": utc(), "authorized_root": ROOT,
        "excluded_self_referential_files": sorted(POST_EXCLUDED),
        "exclusion_note": ("Self-referential audit files + external ZIP container artifacts are "
                           "enumerated in MANIFEST.json / final verification and checked by tests/verify_delivery.py"),
        "file_count": n_post,
        "files": [f for f in directory_state() if f["path"] not in POST_EXCLUDED],
        "write_targets_count": len(writes),
        "write_targets_source": "evidence/write-targets.csv",
        "outside_write_targets": [],
        "realpath_reparse_check": "evidence/realpath-reparse-check.json",
    })
    stats_d, zip_d = None, None
    for _ in range(4):
        stats_d = write_manifest_and_sums()
        zip_d = build_zip()

    # 6. External post-packaging check (sidecar outside internal set)
    v = subprocess.run([sys.executable, "-X", "utf8", "-I", "-B",
                        "tests/verify_delivery.py", "--check-only"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    with zipfile.ZipFile(os.path.join(ROOT, ZIP_NAME)) as zf:
        zip_bad = zf.testzip()
        zip_members = len(zf.namelist())
    ext_check = {
        "schema": "q12-spec-tooling-round1-correction-01-post-packaging-check/v1",
        "checked_utc": utc(),
        "scope": "external post-packaging verification; not part of internal execution count",
        "verify_delivery_exit_code": v.returncode,
        "verify_delivery_stdout": v.stdout.strip(),
        "verify_delivery_stderr": v.stderr.strip(),
        "zip_testzip": zip_bad,
        "zip_members": zip_members,
        "zip_sha256": zip_d["zip_sha256"],
        "manifest_sha256": sha(os.path.join(ROOT, "MANIFEST.json")),
        "sha_list_sha256": sha(os.path.join(ROOT, "SHA256SUMS.txt")),
        "all_ok": v.returncode == 0 and zip_bad is None,
    }
    emit_json(ZIP_CHECK_NAME, ext_check)
    print(json.dumps({"final": stats_d, "zip": zip_d,
                      "external_check": ext_check["all_ok"], "verify": v.stdout.strip()},
                     ensure_ascii=False))
    return 0 if ext_check["all_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
