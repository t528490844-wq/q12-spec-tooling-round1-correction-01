# Q12-SPEC-TOOLING-ROUND1-CORRECTION-01 · 最终证据收敛与边界审计整改包

本目录为 `d:\q12\round1-evidence-correction` 内的**独立整改交付包**，原始 Round-1 交付 `D:\q12` 完整保留、只读引用、未被覆盖。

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
- `q12-spec-tooling-round1-correction-01.zip`、`.sha256`、`.final-check.json`：外部 ZIP 容器与旁证（不计入内部哈希）

## 复现（在 `d:\q12\round1-evidence-correction` 执行）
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
