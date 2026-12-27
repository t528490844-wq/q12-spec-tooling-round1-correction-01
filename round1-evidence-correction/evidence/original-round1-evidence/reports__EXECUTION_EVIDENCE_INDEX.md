# 真实执行证据索引

- 任务：`Q12-SPEC-TOOLING-ROUND1`；生成时间（UTC）：2026-12-27T06:55:38Z
- 环境：`python 3.13.14` / `win32` / 运行参数 `-X utf8 -I -B`
- 实际子进程执行次数：**79**（全部真实执行；`NOT_EXECUTED` 项：**0**）
- 核心单元测试：`unittest` 13/13 OK，退出码 0；日志 `evidence/runs/core-unittest.stdout.log`、结构化记录 `evidence/runs/core-unittest.json`
- 确定性复现：`normal-root` 与 `normal-derived` 各 `--repeat 2`，`all_identical=true`，核心输出 bytes/SHA 见 `evidence/generated/*/core-output.json`
- Fixture 矩阵：37/37 匹配期望状态（PASS 4 / FAIL 12 / BLOCKED 21），每条含 generate 与 validate 两次真实运行（命令、环境、退出码、输入/输出 SHA、stdout/stderr 日志）
- 汇总结果：`evidence/test-results.json`；最终只读一致性核验：`evidence/final-verification.json`
- 所有输出文件 SHA-256 见 `SHA256SUMS.txt`；逐文件字节与哈希见 `MANIFEST.json`
