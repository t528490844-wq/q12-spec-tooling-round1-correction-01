# UNRESOLVED_SPEC 未决规范清单（整改版）

- 任务：`Q12-SPEC-TOOLING-ROUND1-CORRECTION-01`；生成时间（UTC）：2026-12-27T09:55:33Z
- 处理规则：Validator 对下列未决语义一律返回 `BLOCKED`，开发不自行补充生产语义。
- 原规范条目数：21；整改证据缺口条目数：4。

| 规则ID | 对象 | 未决内容 | 阻断原因 | 所需 Owner 裁定 |
|---|---|---|---|---|
| SPEC-OD-FULL-SCOPE | OwnerDecision | 完整 Scope 匹配 | 无 Owner 明确批准的完整 Scope 匹配定义 | 给出完整 Scope 匹配规则及边界 |
| SPEC-OD-SET-VS-ALL | OwnerDecision | 集合与 ALL 的优先级 | 无 Owner 明确批准的优先级定义 | 裁定集合与 ALL 的优先级与冲突规则 |
| SPEC-OD-REJECTED-OVERRIDE | OwnerDecision | 多条 REJECTED 与 override 冲突 | 无 Owner 明确批准的冲突消解规则 | 裁定多条 REJECTED 与 override 的冲突消解 |
| SPEC-OD-PARTIAL-SUPERSEDE | OwnerDecision | 部分 supersede | 无 Owner 明确批准的部分取代规则 | 裁定部分 supersede 的合法性与作用范围 |
| SPEC-OD-TIME-ORDER | OwnerDecision | 时间排序 | 无 Owner 明确批准的时间排序与时钟语义 | 裁定时间排序依据与时钟/时区规则 |
| SPEC-OD-REVOCATION | OwnerDecision | 撤销传播 | 无 Owner 明确批准的撤销传播规则 | 裁定撤销传播范围与下游影响 |
| SPEC-OD-OTHER | OwnerDecision | 其他缺乏明确规范依据的决策语义 | 未取得对应正式规范原文 | 提供正式规范原文并明确可执行语义 |
| SPEC-SM-TRUST-SIG | SnapshotManifest | ExternalTrustRoot 真实签名验证 | 本轮明确排除真实签名验证 | 后续轮次单独授权真实签名验证范围 |
| SPEC-SM-TRUST-ROTATION | SnapshotManifest | 密钥轮换 | 本轮明确排除密钥轮换 | 单独裁定密钥轮换规则 |
| SPEC-SM-TRUST-GENESIS | SnapshotManifest | 完整创世信任链认证 | 本轮明确排除创世信任链认证 | 单独裁定创世信任链认证规则 |
| SPEC-SM-TRUST-RECOVERY | SnapshotManifest | 恢复记录 | 本轮明确排除恢复记录 | 单独裁定恢复记录规则 |
| SPEC-SM-SOURCE-STATUS | SnapshotManifest | source_snapshot_status 超出引用存在性的批准语义 | 本轮仅批准引用约束与状态字段规则，未批准来源审批/认证状态语义 | 裁定额外状态字段语义 |
| SPEC-FA-SEQ | FileVerificationRecord | verification_seq 分配规则 | 无 Owner 明确批准的分配规则 | 裁定 verification_seq 分配与唯一性规则 |
| SPEC-FA-STATE-DERIVATION | FileVerificationRecord | 状态派生规则 | 无 Owner 明确批准的状态派生规则 | 裁定状态派生与五维度独立性的具体实现 |
| SPEC-FA-REVOCATION | FileVerificationRecord | 撤销传播 | 无 Owner 明确批准的撤销传播规则 | 裁定撤销传播规则 |
| SPEC-FA-CONCURRENCY | FileVerificationRecord | 并发冲突处理 | 无 Owner 明确批准的并发冲突处理规则 | 裁定并发冲突消解规则 |
| SPEC-PR-216-144 | FileArtifact | 216 Proof Obligations 与 144 Software Certificate Obligations 映射 | 4.4 明确两者独立，不推定映射 | 如需映射，须由 Owner 明确给出对应关系 |
| SPEC-PR-HISTORICAL-PROVEN | FileArtifact | 历史 PROVEN 继承为当前数学状态 | 4.4 明确历史 PROVEN 不自动继承 | 如需继承规则，须由 Owner 明确裁定 |
| SPEC-OD-D04-D21 | OwnerDecision | D-04～D-21 规则重裁或推造 | 未取得对应正式原文，按第五节须保持待核验 | 提供 D-04～D-21 正式原文并逐项裁定 |
| SPEC-OD-READJUDICATE | OwnerDecision | 重裁既有批准决策 / P2-1 / 阶段授权 | 第五节禁止重裁或改变既有 Owner 决策 | Owner 明确书面变更既有决策（本轮不得执行） |
| SPEC-PENDING-RESOLUTION | PendingFileRecord | 未决文件记录的消解状态 | 无明确批准的非裁定消解规则 | 裁定 PendingFileRecord 的消解语义 |

## 整改期证据缺口（不伪造通过）

- `CORR-HIST-REPARSE`（`HISTORICAL_EVIDENCE_INSUFFICIENT`）：Original Round-1 reparse_point=false static assignment；阻断原因：No real kernel/junction detection was executed during original Round-1 run；需要：Accept HISTORICAL_EVIDENCE_INSUFFICIENT for original Round-1 isolation
- `CORR-HIST-EXTERNAL-READ`（`HISTORICAL_EVIDENCE_INSUFFICIENT`）：Original Round-1 external_paths_read=[] static empty array；阻断原因：No read-collection method or coverage record existed；需要：Accept HISTORICAL_EVIDENCE_INSUFFICIENT for original Round-1 external-read claim
- `CORR-HIST-EXEC-COUNT`（`EVIDENCE_MISSING`）：Original claimed 79 subprocess executions vs 77 records + 3 unlogged finalization calls；阻断原因：Formula-derived count and missing finalization execution records；需要：Accept UNVERIFIABLE for original Round-1 execution count
- `CORR-ORIG-ZIP`（`DECLARED_NOT_LOCALLY_VERIFIED`）：Declared original ZIP SHA afce9cd1... not locally located；阻断原因：ZIP file absent in authorized check scope；需要：Provide original ZIP or accept directory-based baseline verification

## D-04～D-21 待核验

未取得对应正式原文，保持待核验，不从摘要推造规则。
