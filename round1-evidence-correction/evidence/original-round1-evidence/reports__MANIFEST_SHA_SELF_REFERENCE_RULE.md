# MANIFEST 与 SHA256SUMS 自引用固定规则

- 规则 ID：`SR-FIXED-R10.1-TOOLCHAIN`（本工具链固定处理规则，非 Owner 裁定的生产规范）
- `MANIFEST.json`：仅收录主体文件（`files` 与 `file_entries`），排除 `MANIFEST.json` 与 `SHA256SUMS.txt`；同时记录 `body_file_count`、`manifest_file_count=1`、`sha_list_file_count=1`、`total_file_count`、`sha_list_entry_count`、`body_bytes`、`manifest_bytes`、`sha_list_bytes`、`total_bytes`。
- `SHA256SUMS.txt`：收录除自身以外的全部文件（主体文件 + `MANIFEST.json`），即 `sha_list_entry_count = body_file_count + 1`。
- 写入顺序：先写 `MANIFEST.json`，再将其 SHA-256 写入 `SHA256SUMS.txt`；任何文件都不包含自身哈希，因此不存在循环哈希。
- `evidence/final-verification.json` 不复制最终计数与最终 Manifest/SHA 哈希，以保证定稿不动点收敛。
- 校验命令：`python -X utf8 -I -B tests/verify_delivery.py --check-only` 与 `sha256sum -c SHA256SUMS.txt`。
