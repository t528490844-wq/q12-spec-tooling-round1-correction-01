# 与原始 Round-1 版本的文件差异报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：2026-12-27T09:55:33Z
- 原始基准：`D:\q12`（436 文件 / 1153915 B，SHA 清单 435 条，逐文件哈希见 `evidence/original-round1-baseline.json`）
- 差异判定依据：主体文件路径集合与逐文件 SHA-256 对比（最终权威哈希以 `MANIFEST.json` 为准）

## 汇总
- 新增主体文件：262 个
- 移除主体文件：196 个
- 修改主体文件：18 个
- 未修改主体文件：220 个

## 修改的工具链主体文件与原因
| 路径 | 变更原因 | 影响 |
|---|---|---|
| `generator/spec_core.py` | 授权根断言由 `D:\q12` 改为独立整改目录 | 仅在整改目录可执行，防止越界复用 |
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
