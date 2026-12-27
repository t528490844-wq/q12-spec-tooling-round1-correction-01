# 目录隔离与边界审计报告（整改版）

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：2026-12-27T09:55:33Z
- 独立授权整改目录：`d:\q12\round1-evidence-correction`；运行前确认为空目录（0 文件 / 0 子项），无重解析路径。
- 真实路径检测：`evidence/realpath-reparse-check.json`，方法 `ctypes kernel32.GetFileAttributesW(FILE_ATTRIBUTE_REPARSE_POINT=0x400) + kernel32.FindFirstFileW(dwReserved0 reparse tag) + os.path.islink + os.path.realpath`；检查 9 个路径，结论 **CHECKED_PASS_NO_REPARSE_NO_JUNCTION_NO_SYMLINK**；废止目录 `D:\Q12-SPEC-TOOLING-ROUND1` 探测状态 `ABSENT`，未使用、未读取、未写入。
- 运行前状态：`evidence/pre-run-directory-state.json`；运行后状态：`evidence/post-run-directory-state.json`（排除 7 个自指与容器工件文件，运行后状态快照收录 498 个文件）。
- 写入目标台账唯一来源：`evidence/write-targets.csv`，共 550 条（序号 1..550 连续、无缺失、无重复序号、全部 `boundary_ok=YES`）。
- 操作分布：CREATE 445、MKDIR 1、OVERWRITE 39、PRE_LEDGER_BOOTSTRAP 64；结果分布：SUCCESS 549。其中 `PRE_LEDGER_BOOTSTRAP` 为台账初始化前写入的审计自举脚本与复制主体，`CREATE` 为文件写入，`OVERWRITE` 为同一路径定稿重写；所有最终文件均有对应写入记录。
- 声明式边界读取记录：`evidence/read-targets.csv`（由 `correction_core.log_read` 采集，覆盖显式数据文件读取；不包含 Python 解释器/标准库运行时加载，不能证明 OS 层面零外部读取）。
- 当前整改期审计：已实际检查并通过；历史 Round-1 运行期隔离证据：`HISTORICAL_EVIDENCE_INSUFFICIENT`（原 `reparse_point=false`、`external_paths_read=[]` 为静态赋值，`audit_io.py` 仅用 `abspath/commonpath`，无真实重解析检测）；当前复核**不得替代**历史运行时证据。
- 授权外写入：**0**；未触碰生产代码、生产 Schema、白名单、冻结包、生产校验器、生产样例、`q12/hash.js`、开发组活跃工作区、缓存、锁文件或运行进程；未执行 Git commit/tag，未安装依赖或改变系统环境。
- 隔离结论：**CHECKED_PASS_NO_REPARSE_NO_JUNCTION_NO_SYMLINK（整改期） + HISTORICAL_EVIDENCE_INSUFFICIENT（原始 Round-1 运行期）**
