# Q12-SPEC-TOOLING-ROUND1-CORRECTION-01 整改总报告

- 任务性质：Round-1 已交付工具链的最终证据收敛与独立审计补强；非生产实施、非 R10.1 通过
- 原始基准：`D:\q12`（436 文件 / 1,153,915 B，逐文件哈希复核未变）；声明原始 ZIP `q12-spec-tooling-round1.zip` SHA `afce9cd13415727cad81b8c41e6b8e372b5aa35618798badb0fe39c3fc4b9ea1` 未在授权可检查范围内定位，状态 `DECLARED_NOT_LOCALLY_VERIFIED`，未伪造复核
- 独立整改目录：`D:\q12\round1-evidence-correction`（运行前空目录、真实路径检测通过、未使用废止目录）

## 复审发现与整改对照

| 项 | 原始 Round-1 复审发现 | 整改结果 | 证据 |
|---|---|---|---|
| A 文件集合与验证报告 | `final-verification.json` 停在 433 主体 / 434 SHA条 / 435 总文件；实际 434/435/436 | 固定规则 `SR-FIXED-R10.1-CORRECTION-01`：499 主体 + Manifest + SHA清单 = 501 内部文件，SHA清单 500 条；ZIP 容器与旁证单列 | `reports/FILE_SET_RECONCILIATION_REPORT.md`、`MANIFEST.json`、`evidence/final-verification.json` |
| B 写入台账与目录状态 | 台账 501 条，边界报告与运行后状态写 484 条 | 台账唯一来源 `evidence/write-targets.csv`（549 条，序号连续、0 越界）；运行后状态 497 文件、`write_targets_count=549`；边界报告同样 549 条 | `reports/BOUNDARY_AUDIT_REPORT.md`、`evidence/post-run-directory-state.json` |
| C 执行次数 | 宣称 79 次来自公式 `3+len(det)+2*len(matrix)`；独立记录 77 条；最终化 3 次验证未留档 | 删除公式推算；整改期真实执行 79 条独立记录（TEST 3 / TOOL_CALL 37 / VALIDATION 39），全部标 `is_correction_reexecution=true`；原始 79 次标 `UNVERIFIABLE`，3 次未留档标 `EVIDENCE_MISSING` | `reports/EXECUTION_RECONCILIATION_REPORT.md`、`evidence/execution-index.json`、`evidence/executions/EX-*.json` |
| D 目录边界真实性 | `reparse_point=false`、`external_paths_read=[]` 为静态赋值；`audit_io.py` 仅 abspath/commonpath | 真实 `GetFileAttributesW(0x400)` + `FindFirstFileW(dwReserved0)` + `os.path.islink` + `os.path.realpath` 检测 9 路径全 `CHECKED_PASS`；历史隔离标 `HISTORICAL_EVIDENCE_INSUFFICIENT`，当前复核不替代历史运行时证据 | `generator/boundary_audit.py`、`evidence/realpath-reparse-check.json`、`evidence/read-targets.csv` |
| E 最终化可审计性 | 报告/清单刷新顺序导致陈旧统计与未留档验证子进程 | 预登记输出路径、固定点收敛、两次记录化验证子进程、打包后外部只读核验旁证；最终 14/14 一致性检查与 `sha256sum -c` 500/500 OK | `evidence/finalization-flow.json`、`.zip.final-check.json`、`tests/verify_delivery.py` |

## 工具链主体变更清单
已通过主体（Schema、Fixture 定义、核心规范化/身份/引用规则）未改语义；仅作必要工程修改并附新增测试：
- `generator/spec_core.py`：授权根断言改为独立整改目录；
- `generator/audit_io.py`：改为 `correction_core` 统一台账 shim；
- `generator/boundary_audit.py`、`generator/correction_core.py`、`generator/capture_baseline.py`（新增）：真实路径检测、统一写入/读取/执行台账、基线采集；
- `generator/generate.py`、`validator/rules.py`：生成与校验输出纳入统一写入台账；
- `generator/finalize_delivery.py`、`tests/run_tests.py`、`tests/verify_delivery.py`：收敛最终化、删除公式推算、14 组一致性检查；
- `tests/test_correction_evidence.py`（新增）：真实路径/台账/执行记录新增测试（unittest 17/17 OK）。

完整逐文件差异见 `reports/DIFF_VS_ORIGINAL_ROUND1.md` 与 `evidence/file-set-reconciliation.json`。

## 未决与门禁
- 21 条原 `UNRESOLVED_SPEC` 规则与 4 条整改证据缺口（历史重解析、历史外部读取、历史执行次数、原始 ZIP）如实保留，未伪造通过。
- 未修改生产代码/生产 Schema/白名单/冻结包/生产校验器/生产样例/`q12/hash.js`；未运行生产测试、数学重算、GPU 回读、RNG 回归；未执行 Git commit/tag；未启动 G2 / Phase 2/3/5 / S1.6；任务 10 继续关闭，任务 11 核验边界不变。
- 门禁：`G-P2F-PROOF = NOT PASS`、`G2_authorized = false`、`R10.1 = NOT PASS`。提交 GPT 第二轮独立复审与 Owner 最终决定，开发不自行宣布验收通过或进入下一阶段。
