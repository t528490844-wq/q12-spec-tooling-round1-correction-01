# 最终文件集合与统计口径收敛报告

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：2026-12-27T09:55:33Z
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
| 主体文件 | 434 | 433 | 500 |
| SHA256SUMS 条数 | 435 | 434 | 501 |
| 内部文件总数（含 Manifest + SHA清单） | 436 | 435 | 502 |
| 主体字节 | 983034 | 979952 | 见 `MANIFEST.json#body_bytes`（权威值） |
| 内部总字节 | 1153915 | 1150521 | 见 `MANIFEST.json#total_bytes`（权威值） |

原始 ZIP `q12-spec-tooling-round1.zip` 声明 SHA `afce9cd13415727cad81b8c41e6b8e372b5aa35618798badb0fe39c3fc4b9ea1`，在授权可检查范围内未定位到该文件，故状态为 `DECLARED_NOT_LOCALLY_VERIFIED`，未伪造复核；以原始目录 `D:\q12` 的 436 个文件 / 1153915 B 逐文件哈希作为整改基线，且已复核原始 436 文件未变更。

## 生成前后文件集合差异
- 新增主体文件：262 个（见 `evidence/file-set-reconciliation.json#differences.files_added`）
- 移除主体文件：196 个
- 修改主体文件：18 个
- 未修改主体文件：220 个
