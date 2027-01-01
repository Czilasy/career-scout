# Data Model: 登记表与矩阵结构

本文件定义实施过程中必须产出的六份登记数据。它们不是运行时数据结构，而是测试基建里的静态清单或测试产出的记录文件；落地位置见每节末尾。

## 1. AuditEntry（审计条目）

全盘审计的每一条发现，是后续所有删改的授权来源。

| 字段 | 类型 | 约束 |
|---|---|---|
| `id` | 字符串 | 形如 `A-<类别首字母>-<三位序号>`，全局唯一 |
| `category` | 枚举 | `behavior`（验证行为）/ `surface`（验证源码长相）/ `duplicate`（重复沉淀）/ `skipped`（恒跳过）/ `orphan`（孤儿） |
| `file` | 路径 | 相对仓库根 |
| `line` | 整数 | 起始行号 |
| `subject` | 字符串 | 这条断言实际在守什么，一句话 |
| `disposition` | 枚举 | `delete` / `rewrite` / `keep` / `merge` |
| `rationale` | 字符串 | 为什么这样处置；`keep` 必须写明「行为测试为什么替代不了」 |
| `evidence` | 字符串 | 佐证，例如「已被某 spec 的某个断言覆盖」或「注入故障后无其他用例变红」 |

**约束**：`disposition` 为 `delete` 的条目，必须有一条对应的 DeletionRecord。

**落地位置**：`tests/coverage_manifests/` 下的清单模块（Python 常量），或 Spec 目录内的报告文件；二选一，选定后不得两处并存。

## 2. TierAssignment（分层归属）

| 字段 | 类型 | 约束 |
|---|---|---|
| `module` | 字符串 | 模块全名，形如 `tests.webui_app.test_webui_app_core` |
| `tier` | 枚举 | `fast` / `mid` / `slow` |
| `dependencies` | 字符串集合 | 从 `browser` / `subprocess` / `socket` / `user_home` / `real_sleep` / `db` / `app` 中选 |
| `note` | 字符串 | 边界情况说明，可空 |

**约束**：

- 所有测试模块必须出现且仅出现一次；未登记与重复登记都由仓库卫生检查判红。
- `tier` 与 `dependencies` 必须自洽：含 `browser` / `subprocess` / `socket` / `user_home` / `real_sleep` 任一者不得为 `fast`；含 `db` / `app` 且无上述依赖者为 `mid`；其余为 `fast`。

**落地位置**：`tests/tiers.py`。

## 3. MatrixCell（矩阵格子）

| 字段 | 类型 | 约束 |
|---|---|---|
| `axis` | 枚举 | `platform` / `entry` / `state` |
| `subject` | 字符串 | 平台键、入口标识或状态名 |
| `dimension` | 字符串 | 维度名，见 spec FR-024 至 FR-026 |
| `grade` | 枚举 | `block` / `report` / `ratchet` |
| `result` | 枚举 | `pass` / `fail` / `missing` / `baseline` |
| `detail` | 字符串 | 失败或基线时的具体说明 |

**约束**：

- `grade=block` 的格子上线时必须全为 `pass`。
- `grade=ratchet` 的格子结果记 `baseline`，并与 Baseline 中的登记值比较。
- 报错消息必须包含 `subject` 与 `dimension`，让人一眼知道缺哪一格。

**落地位置**：`tests/test_platform_coverage_matrix.py`、`tests/test_entry_coverage_matrix.py`、`tests/test_state_coverage_matrix.py`。

## 4. Baseline（棘轮与豁免登记）

| 字段 | 类型 | 约束 |
|---|---|---|
| `name` | 字符串 | 例如 `trunk_platform_tokens` / `oversized_files` / `skipped_tests` / `no_timeout_calls` |
| `value` | 整数或映射 | 当前基线值 |
| `direction` | 枚举 | 固定 `decrease_only` |
| `note` | 字符串 | 为什么允许存量 |

**约束**：任何基线值只允许减少；增加必须视为失败并给出理由。登记值变化时更新本表并在交付报告里说明。

**当前必须登记的基线**：

- 树干平台名命中：95 个文件、636 次；**唯一存放处是 `baselines.py`，`test_architecture_boundaries.py` 只读不另建名单**（计数式与名单式不得混用，否则新增平台名而总数不变时抓不到）
- 超限文件行数：只登记实测超线的 2 个文件（`historical_recovery.py` 1043 行、`pipeline_exec_details.py` 806 行）；AGENTS.md 点名的其余文件实测未超，不登记
- 平台条件跳过：4 处（处置完成后）
- 无上限阻塞调用：实施前扫描得出的存量数
- 空壳断言与零断言：直接硬拦，实施时把存量登记为本基线，此后新增一条即红（不设「观察期」，否则与「四类守卫全部实施」冲突）

**落地位置**：`tests/coverage_manifests/baselines.py`。

## 5. DeletionRecord（删除登记）

| 字段 | 类型 | 约束 |
|---|---|---|
| `audit_id` | 字符串 | 对应 AuditEntry.id |
| `original_behavior` | 字符串 | 这条断言原本想守什么 |
| `fault_injected` | 字符串 | 注入了什么故障 |
| `red_before` | 字符串集合 | 注入后变红的用例（改动前） |
| `red_after` | 字符串集合 | 注入后变红的用例（改动后） |
| `verdict` | 枚举 | `safe`（有其他守卫接管）/ `rolled_back`（无用例变红，已回退改行为断言） |

**约束**：按类别抽样，每类至少一条；`rolled_back` 的条目对应的断言必须真实存在且为行为断言。

## 6. SkipRecord（跳过登记）

| 字段 | 类型 | 约束 |
|---|---|---|
| `test` | 字符串 | 用例标识 |
| `condition` | 字符串 | 跳过条件原文 |
| `reason` | 字符串 | 为什么不能改掉 |
| `coverage_gap` | 字符串 | 非该平台上的覆盖缺口 |
| `shipped_on_other_platform` | 布尔 | 该行为在非跳过平台上是否发布 |

**约束**：`shipped_on_other_platform=true` 且 `reason` 为空时，不允许保留跳过——因为那意味着有发布行为却没人测。

## 7. ReleaseArtifact（发布产物）

| 字段 | 类型 | 约束 |
|---|---|---|
| `platform` | 枚举 | `win` / `mac` |
| `filename` | 字符串 | 必须匹配 `CareerScout-v<版本>.<扩展名>` |
| `version` | 字符串 | 必须等于项目版本与标签版本 |
| `sha256` | 字符串 | 与同名 `.sha256` 文件内容一致 |
| `size` | 整数 | 字节 |
| `mirror_synced` | 布尔 | 是否已同步到镜像 |

**约束**：两个平台共用一份清单、一个版本号；任一平台的 `filename` 版本与清单 `latest` 不符时，客户端会回退 GitHub 复核（该保护已存在，需回归验证）。

## 关系

```text
AuditEntry ──1:1──> DeletionRecord        （处置为 delete 时）
AuditEntry ──1:1──> SkipRecord            （类别为 skipped 时）
AuditEntry ──n:1──> 合并目标文件           （处置为 merge 时）
TierAssignment ──独立──> 无外键，全量覆盖模块
MatrixCell ──n:1──> Baseline              （grade=ratchet 时）
ReleaseArtifact ──n:1──> Release           （两平台挂同一发布页）
```
