# MANIFEST 与 SHA256SUMS 自引用固定规则（整改版）

- 规则 ID：`SR-FIXED-R10.1-CORRECTION-01`（工具链固定打包规则，非 Owner 裁定的生产规范）
- 内部文件集合：授权根下除根级容器工件（`MANIFEST.json`、`SHA256SUMS.txt`、`*.zip`、`*.zip.sha256`、`*.zip.final-check.json`）以外的全部文件。
- `MANIFEST.json`：`files`/`file_entries` 仅收录主体文件，排除自身、SHA清单与容器工件；记录 `body_file_count`、`manifest_file_count=1`、`sha_list_file_count=1`、`total_file_count`、`sha_list_entry_count`、`body_bytes`、`manifest_bytes`、`sha_list_bytes`、`total_bytes`、`container_artifacts`、`container_artifact_bytes`。
- `SHA256SUMS.txt`：收录主体文件 + `MANIFEST.json`，不含自身与容器工件；条数 = `body_file_count + 1`。
- ZIP 容器：成员为完整内部文件集合（主体 + Manifest + SHA清单），包含完整原始相对目录结构，不含 ZIP 自身；ZIP SHA-256 记录于外部 `.zip.sha256` 旁文件；打包后只读核验记录于 `.zip.final-check.json`。
- 无循环哈希；定稿后不再修改任何内部文件。
- 校验命令：`python -X utf8 -I -B tests/verify_delivery.py --check-only`、`sha256sum -c SHA256SUMS.txt`、ZIP `testzip()`。
