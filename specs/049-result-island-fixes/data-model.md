# Data Model: 049 结果页与灵动岛 22 项一致性修复

**日期**: 2026-12-28 | **关联**: [spec.md](./spec.md) / [plan.md](./plan.md)

本文定义本次修复涉及的状态词表、字段结构、判别联合、派生真值表与键规则。**不涉及任何数据库 schema 变更、不做迁移、不改历史落库数据。**

## 1. 判定与分桶映射（修复 22 / 1 / 2）

### 1.1 `verdict` 归一（前端唯一纯函数 `normalizeResultVerdict`）

| 输入 `verdict` | 归一后标准值 | 页面分桶（`partitionPipelineResult`） | 结果计数（`resultCountsFromPipeline`） | CSV 已筛选轮分区 |
|---|---|---|---|---|
| `"match"` | `"match"` | `matched`（匹配） | `match` 计数 | 第 1 段「匹配：」 |
| `"not_match"` | `"not_match"` | `unmatched`（不匹配） | 不匹配计数 | 第 2 段「不匹配：」 |
| `"mismatch"`（历史别名） | `"not_match"` | `unmatched`（不匹配） | 不匹配计数（**不计入 pending**） | 第 2 段「不匹配：」，判定列 `verdict` 写归一后的标准值 `"not_match"` |
| `"uncertain"` | `"uncertain"` | `uncertain`（待确认） | `pending` 计数 | 第 3 段「待确认：」 |
| `undefined` / `null` / `""` | `"uncertain"`（展示归一） | `uncertain`（待确认） | `pending` 计数 | 第 3 段「待确认：」，判定列固定写 `"uncertain"`（保证值域闭合） |
| 其它未知非空值 | 原值 | `uncertain`（沿用现有 else 分支） | `pending`（沿用现有兜底，不把未知值静默当 match） | 第 3 段「待确认：」，判定列写原值 |

**注意**：`dropped` 不在 `result.jobs` 中，而在 `result.dropped` 数组里，独立构成第 4 段「已筛除：」，不参与 `verdict` 分桶。

### 1.2 重抓解决判定 `recrawl_target_resolved` 真值表（修复 2）

| `verdict` 键存在性 | `verdict` 值 | `jd` 是否非空 | 返回值（是否解决） |
|---|---|---|---|
| 存在且非空串 | `"match"` / `"not_match"` / `"mismatch"` | 任意（true 或 false） | `True` |
| 存在且非空串 | `"uncertain"` 或其它非空非解决值 | true 或 false | `False` |
| 不存在，或值为 `None`、`""`、纯空白 | 缺失/空 | true | `True`（仅补到 JD 仍算解决） |
| 不存在，或值为 `None`、`""`、纯空白 | 缺失/空 | false | `False` |

## 2. 结果轮状态与整轮派生（修复 6 / 8 / 21）

### 2.1 既有词表（不可扩展新词）

- **结果轮状态 `result_status`**（`store_flow_results.py:8` `RESULT_STATUS_VALUES`）：`"done"`、`"partial"`、`"scraped_only"`、`"missing"`、`"unknown"`。
- **轨道执行状态 `track.status`**：`queued`、`running`、`paused`、`done`、`succeeded`、`failed`、`interrupted`、`stopped`、`cancelled` 等。**严禁用 `track.status` 推导 `result_status`**。
- **完整性结论 `IntegrityConclusion`**：`"succeeded"`、`"empty"`、`"partial"`、`"interrupted"`、`"unverifiable"`、`"failed"`。

### 2.2 整轮 `result_status` 真值表（严格按序匹配，命中即返回）

设本轮所有轨道结果状态集合为 $S = \{t_i.result\_status\}$：

| 优先级 | 条件 | 整轮 `result_status` | 说明 |
|---|---|---|---|
| 1 | $S$ 非空且所有元素均为 `done` | `done` | 全轨彻底完成 |
| 2 | $S$ 非空且所有元素均为 `scraped_only` | `scraped_only` | 全轨仅抓取未筛选 |
| 3 | $S$ 含任一 `partial` | `partial` | 按说明书 bullet 顺序优先于 missing/unknown |
| 4 | $S$ 含任一 `missing` 或 `unknown`，**或** $S$ 为空集，**或** 含词表外无法识别的值 | `unknown` | 未完成且不可当完成结论；前端映射为 `unknown` 快照态，不显示完成 |
| 5 | 其余情况（即非空、无 `partial`/`missing`/`unknown`，且为 `done` 与 `scraped_only` 混合） | `partial` | `done`+`scraped_only` 混合视为未彻底完成；未筛平台由 FR-008 单独标注 |

### 2.3 整轮 `integrity` 聚合规则（对象结构，不是字符串）

- **类型**：与 `IntegritySnapshot` 一致的 JSON 对象（含 `conclusion`、`label` 等字段），或 `null`。
- **收集范围（严格对应说明书「各轨 task-state/结果快照」两类来源）**：
  1. **有绑定结果轮（`result_run_id` 非空）的轨道**：调用 `WhiteboxService(store).integrity_for_result(str(result_run_id), 关联运行 id)` 获取结果快照完整性（与历史详情同源）。
  2. **无结果轮、但已有持久化运行的轨道**（典型如失败/中断轨只有 `screen_run_id` 或 `scrape_run_id`）：按与任务状态接口同源的白箱报告口径调 `WhiteboxService(store).report(owner_kind, owner_id)["integrity"]`——有 `screen_run_id` 时 `owner_kind="screening"`、`owner_id=screen_run_id`；否则有 `scrape_run_id` 时 `owner_kind="scrape"`、`owner_id=scrape_run_id`。读取异常说明无可用白箱证据时，用 `get_logger` 记录 debug 后跳过该轨（记 `None`），不裸吞异常也不让整轮接口报错。
  3. 既无 `result_run_id` 也无运行 id 的轨道贡献 `None`。
- **挑选规则**：过滤掉 `None`、非 dict、`conclusion` 非合法 6 值（`succeeded`/`empty`/`partial`/`interrupted`/`unverifiable`/`failed`）或空串的项；剩余为空 → 返回 `None`。否则按权重 `failed(6) > unverifiable(5) > interrupted(4) > partial(3) > empty(2) > succeeded(1)` 选出权重最大的那条快照，**原样返回该条完整 dict**（同权重并列取遍历序第一条；`partial` 高于 `empty` 为说明书授权的 Spec 写死细化）。
- **前端写入链路**：`HTTP results.integrity` → `fetchCurrentFlowResult` 写入 `newer.data.integrity` 与 `merged.integrity` → 应用结果时写入抓取与筛选快照的 `integrity`（不为空）；`syncRestoredRoundCounts` 从 task-state 读到 `integrity` 时也写回对应快照不丢弃 → 胶囊状态载荷 → `DynamicIsland` 的 `props.status.integrity.conclusion` / 芯片 / 通知详情。

### 2.4 历史标签投影（修复 21：严格沿用现有标签词表，不发明新标签）

- **现有标签词表（源码已核实）**：
  - `discovery.ts:174-182` 已有 `historyStatusLabel(status, jobCount)`：`scraped_only` → `"已抓取，未筛选"`，`done`/`succeeded`/`completed` → `"完成"`，`partial`/`completed_with_pending` → `"部分结果"`，其它 → `""`（017 契约「标签只有三种，未知不渲染」）。
  - 抽屉 `ResultHistoryDrawer.vue:203-209` 已有 `flowStatusLabel`：优先调 `historyStatusLabel`，未命中再查抽屉既有扩展映射与「状态未知」；`:213-217` 已有 `flowResultBearingStatus(status, hasResultRound, jobCount)` 处理结果轮删除后的降级。
  - 顶部标签 `useDiscoveryState.ts:601-603` `historyStatusText` 已调 `historyStatusLabel(historyRound.value.status, ...)`，**本就正确、保持不改**。
- **抽屉轨道行 `flowTrackStatus`（`ResultHistoryDrawer.vue:247-249`）**：
  - 传给 `flowResultBearingStatus` 的第一个状态参数写死为：`(flowTrackHistoryItem(track)?.status || String(track.result_status || "") || track.status)`——其中 `flowTrackHistoryItem(track)`（现有 :103-105）按 `track.result_run_id` 从 `roundItemsById` 查到 `HistoryRoundItem`（其 `status` 字段定义见 `resultHistory.ts:9`）；若 `FlowHistoryTrack` 类型未声明 `result_status`，用既有类型断言方式读取，不新增 import 行。
  - 第二、三参数（`hasResultRound`、`jobCount`）与调用外层 `flowResultBearingStatus(...)` 全部保持原代码不动（一行函数体替换、零新标签字面、净行数 ≤0）。
- **流程卡 `flowCardStatus`（`ResultHistoryDrawer.vue:253-260`）多轨合成规则**：
  - `discovery.ts` 新增唯一纯函数 `flowCardResultStatus(tracks: Array<{ status?: string; resultStatus?: string; hasResultRound: boolean }>, fallbackFlowStatus: string): string`（不 import 组件/composable）：
    1. 取 `hasResultRound === true` 的轨道集合 $T_r$；若 $T_r$ 为空 → 返回 `fallbackFlowStatus`。
    2. 将 $T_r$ 每轨状态取 `(resultStatus || status)` 小写（`succeeded`/`completed` 归一为 `done`）：全 `done` → `"done"`；含任一 `partial` → `"partial"`；`done` 与 `scraped_only` 混合 → `"partial"`；全 `scraped_only` → `"scraped_only"`；其余 → `"partial"`。
  - 流程卡把该纯函数返回值作为第一个参数传给现有 `flowResultBearingStatus(合成状态, 原有 hasResultRound 表达式, 原岗位总数表达式)`，最终标签字面仍全部由现有 `flowStatusLabel`/`historyStatusLabel` 输出。

## 3. 前端四类最新结果拉取返回模型（修复 7）

### 3.1 `FetchLatestOutcome` 判别联合（TypeScript）

```ts
export type FetchLatestOutcome =
  | { kind: "ok"; value: MergedLatestResult }
  | { kind: "empty" }
  | { kind: "failed" }
  | { kind: "stale" };
```

类型导出位置：放在 `useDiscoveryState.ts`（与 `MergedLatestResult` :2068 同文件相邻，`discoveryDeps.ts` 与 `useDiscoveryTasks.ts` 已从该文件 import `MergedLatestResult`，可直接合并进既有 type import 行，不新增 import 行数）。

### 3.2 各返回分支触发条件（写死，防歧义）

| `kind` | 精确触发条件 | 是否弹错误提示 | `returnToLatest` 行为 |
|---|---|---|---|
| `ok` | 接口成功返回、payload/结果有效、通过全部新鲜度与归属校验，返回 `{ kind: "ok", value }` | 否 | 保持先拉后清；应用结果并确保 `resultRunIds` 已写回（复用唯一 `setResultRunId` 写入 helper） |
| `empty` | `/api/latest-pipeline-result` 明确返回 `!data.has_result` 或 `!data.result`（真实无结果），且非 Flow 已锁路径 | 否 | 走既有清空并落 01（`DiscoveryHistoryMode.spec.ts:133-137` 锁定） |
| `failed` | `apiRequest` 或 `fetchFlowResults` 抛异常进入 `catch`（网络失败、5xx/4xx 异常） | fetch 层保留原有提示（若原路径有 notify）；`returnToLatest` 不重复弹第二条同文案提示 | **保留当前历史现场**（不清 `pipelineResult`、不清 `resultRunIds`、不跳步），确保已有重试提示可见 |
| `stale`（主动作废/过期） | ① `requestEpoch !== workflowEpoch`；② `scrapeBusy`/`screenBusy`/`recrawlBusy` 为 true；③ 有活体任务且 `data.scrape_task_id` 与当前 `scrapeTaskId` 不一致；④ `platform` 非合法平台值；⑤ Flow 路径无 `payload`（`null`/`undefined`）、`payload.flow_id` 与请求 `flowId` 不一致、或调用方 `isStillCurrent()` 返回 false | **否**（主动作废不报错） | 保持当前现场，直接返回，不清空、不提示重试、不跳步 |

**非 `returnToLatest` 调用方统一规则**：`loadLatestResult`（:215-223）、`useDiscoveryTasks.ts` 5 处调用（:226/:411/:909/:1056/:1081）只在 `outcome.kind === "ok"` 时取 `outcome.value` 继续原有后续逻辑；`empty`/`failed`/`stale` 全部走原来 `fetched == null` 时的同一 early-return / 兜底分支（行为与改造前完全一致，只消除原先把“失败”当“无结果”误处理的 `returnToLatest` 特殊路径）。

## 4. 通知模型扩展（修复 10 / 11 / 12 / 13 / 16）

### 4.1 统一目标类型别名与 `Notice`（`types.ts`）

- 在 `types.ts` 定义并导出唯一目标类型别名：`export type NoticeTarget = "task" | "results" | "attention" | "reminders" | "none";`
- `Notice`（`types.ts:497`）扩展可选字段：`target?: NoticeTarget`、`kind?: string`（业务事件类型如 `interest`/`export`）、`round?: string | number | null`。**不加 `eventKey` 字段**。`IslandNavTarget` 枚举保持不变（`"none"` 绝不进入真实步骤导航枚举）。

### 4.2 面板行类型 `IslandNotice` 与打断类型 `IslandInterruptContent`（三层类型一致）

- `IslandNoticeTarget`（`useIslandNotices.ts:62`）改为别名引用：`export type IslandNoticeTarget = NoticeTarget;`（type import 合并既有行），`IslandNotice`（:43-58）的 `target: IslandNoticeTarget` 因此自动支持 `"none"`；`IslandNotice` 接口体不新增字段（`kind`/`round` 沿用现有）。
- `IslandInterruptContent.target`（`useIslandCarousel.ts:48`）改为 `NoticeTarget`（type import 合并既有行）。三层 `target` 类型完全同源，`App.vue` 传递无 TS 冲突。
- `showNotice` 归一目标规则（覆盖所有两参 `notify` 纯提示）：`next.target` 显式非空则用显式值；未传时按输入 `next.tone`：`info`/`success` → `"none"`，`warning`/`error` → `"task"`。结果写入 `pushInterruptOrDefer` content `target`，经 `onSinkInterrupt`（`c.target ?? "task"`）传给 `sinkInterrupt`（`sinkInterrupt` 用 `{ ...notice }` 展开已保留 `target`，其函数体无需改 target）。
- `sinkInterrupt` 与 `pushNotice` 的 `round` 赋值改为 `notice.round || currentRound()`（不覆盖非空显式值，缺省用当前轮 token）；`currentRound()` 返回第二参 `roundId`（即 `App.vue` 传入的 `sceneStore.roundEpoch`）是通知轮次 token 的唯一源。
- `IslandNoticesApi` 增加导出 `currentRoundToken: ComputedRef<string>`（`computed(currentRound)`），供面板做跨轮比较。

### 4.3 去重键、未读与跨轮标题签名（跨文档一字不差）

- **10 秒去重键 `noticeDedupeKey(n: Notice): string`**（`discovery.ts`）：`n.kind` 非空 → `` `${n.kind}:${String(n.round ?? "")}:${String(n.target ?? "")}` ``；否则回退 `` `${n.tone}:${n.message}` ``。`App.vue` `showNotice` 使用它。
- **未读与角标**：界面角标与面板未读统一取 `useIslandNotices` 已导出的 `unreadCount`。`useIslandCarousel.badgeCount` 保留内部队列长度实现不变，只更新注释；提供 `clearInterruptQueue()` 清未沉入打断队列（供全部已读/关闭标已读时同步调用）。
- **跨轮标题纯函数签名（`discovery.ts`）**：`export function islandCompletedTitle(input: { kind: string; title: string; round?: string }, currentRoundToken: string): string`——`input.kind === "completed" && input.round && currentRoundToken && input.round !== currentRoundToken` → `"上一轮任务已完成"`；否则 → `"本轮任务已完成"`。存储 `notice.title` 不改。

## 5. 未筛快照持久化与归档（修复 9）

- **防重判定**：`save_scraped_only_round` 查重范围由「仅未筛轮」扩大为「同一来源/流程对应的**所有可见轮类型**」（含已精筛完成轮与部分完成轮）；命中已有可见轮时不重复插入一条新的 `scraped_only` 结果快照（幂等返回既有记录或按原函数既有幂等返回约定处理，实施前先 Read `result_rounds.py:214-300` 保持返回结构兼容）。
- **时间字段**：
  - `started_at`、`finished_at`：沿用调用方传入的真实抓取开始/结束时间（`results_api.py:234-235` 既有传参，不改）。
  - `created_at`：写该轮真实抓取时间（优先取显式 `created_at` 参数，未提供时取 `started_at`），不再使用补存当下的 `_now()`；更新既有行时也不把 `created_at` 刷新成补存时刻。
- **归档范围 `archive_flow_results(flow_id, profile_id)`**：
  集合 $A$ = 本 Flow 各轨绑定的 `result_run_id`（既有） ∪ 本 Flow 各轨 `scrape_run_id` 派生的、**未绑定到任何轨道 `result_run_id`** 的、`record_kind` 对应未筛快照且 `status == "scraped_only"` 的 `screening_runs` 记录（限定同 `profile_id`、`archived_at IS NULL`）。
  - **具体关联键确认规则（实施前必查）**：游离未筛快照与 `scrape_run_id` 的关联字段在 `screening_runs` 表（如 `scrape_run_id`/`source_run_id` 或快照 payload 内 `source_run_id`）——实施任务 T009 第一步先 Read `result_rounds.py` 与 `store_scrape_only_mixin.py` 中写入 `scraped_only` 行时记录来源 run 的列名，按**实际写入列**精确匹配，绝不靠猜列名写 SQL；只匹配 `flow["tracks"][*]["scrape_run_id"]` 集合内的来源 run，确保兄弟 Flow 或别的轮次快照绝不混入。

## 6. 岗位反馈回填与 `rejectedIds`（修复 19）

- **`_marked` / `_applied` 写入值**：
  - 收藏命中：`job["_marked"] = "interested"`；
  - 否则不感兴趣命中：`job["_marked"] = "rejected"`；
  - 均不命中：不设置 `_marked` 键（或置 `None`——统一**删除 `_marked` 键**，与新建 dict 一致；前端 `job._marked === "interested"` 与 `job._marked` 真值判断均兼容）；
  - 已投递命中：`job["_applied"] = True`，未命中删除 `_applied` 键。
- **`rejectedIds` 存储结构**：仍为 `Set<string>`（类型不变，零外溢），元素为复合键：
  `rejectedKey = `${platform}::${roundKey}::${jobId(job)}``，由 `useDiscoveryResults.ts`（或 `discovery.ts`）导出的唯一纯函数 `buildRejectedKey(job, fallbackPlatform, fallbackRound)` 生成。
  - `platform` 取 `job.platform` 或当前平台兜底；
  - `roundKey` 取 `job._result_run_id || resultRunIds[platform] || historyRound 的 run_id || "current"`；
  - 写入/删除（`toggleRejected`）、查询（新增 `isJobRejectedMarked(job)` 供视图替换 `rejectedIds.has(jobId(job))`）、收藏联动删除（`toggleInterest` 内 `next.delete(...)` 改传同一复合键）全部使用这一个纯函数。
  - 在 `loadLatestResult` 成功切换应用新轮、`enterHistoryRound` 切换历史轮、`returnToLatest` 处理（成功或真实无结果）时将 `rejectedIds.value` 重置为空 `Set`，配合开新一轮/切画像/简历分析完成既有清空点保证跨轮零残留。
