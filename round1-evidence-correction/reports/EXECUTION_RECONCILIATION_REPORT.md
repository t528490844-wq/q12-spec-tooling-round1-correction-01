# 执行次数与子进程记录核对报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：2026-12-27T09:55:33Z
- 统计原则：**以真实逐次执行记录为唯一依据**，删除 `3 + len(det) + 2 * len(matrix)` 公式推算。

## 原始 Round-1 执行记录问题（如实保留）
- 报告与索引宣称 **79 次**真实子进程执行，源自公式 `3 + 2 + 2*37 = 79`；其中 `3` 实际只有 1 次 unittest 记录，属公式误算。
- `evidence/runs/` 中可核实的独立子进程记录仅 **77 条**（1 unittest + 2 确定性 + 37 generate + 37 validate）。
- `finalize_delivery.py` 代码中另有 **3 次** `tests/verify_delivery.py` 子进程调用，未建立逐次执行记录（无命令级 stdout/stderr/时间戳留档），状态标记 **`EVIDENCE_MISSING`**；原始宣称 79 与真实记录无法对应，**原始执行次数标记为无法核实**，不伪造历史日志或补造执行时间。
- 原始索引声明：- 实际子进程执行次数：**79**（全部真实执行；`NOT_EXECUTED` 项：**0**）
- 原始 `executed_runs=79` 的声明：**UNVERIFIABLE / EVIDENCE_MISSING**，不得推定为真实执行次数。

## 整改期间新执行（全部独立于原始运行）
- 本包在隔离目录内重新执行非生产验证与最终化流程，所有记录均标记 `is_correction_reexecution=true`、`is_original_round1_execution=false`，**不得冒充原始 Round-1 执行**。
- 真实逐次执行记录总数：**79**（来源：`evidence/executions/EX-*.json` 与 `evidence/execution-index.json`）。
- 按执行类别拆分：TEST 3、TOOL_CALL 37、VALIDATION 39
- 按阶段拆分：CORRECTION_FINALIZATION 2、CORRECTION_TEST_RUN 77
- `NOT_EXECUTED` 项：**0**（所有自动化测试与验证均已真实执行；历史 3 次未留档调用单列为 `EVIDENCE_MISSING`，不混入本包执行次数）。
- 每项记录包含：execution_id、phase、category、command、cwd、environment、started_utc、ended_utc、exit_code、input/output 路径与 SHA-256、stdout/stderr 日志路径与 SHA-256、stdout/stderr 内容。
