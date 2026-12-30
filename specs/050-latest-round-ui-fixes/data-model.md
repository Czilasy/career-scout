# Data Model: 最新一轮与历史交互小修（050）

本 Spec 不新增数据库表、不修改 schema。以下为只读投影与解析模型。

## 1. LatestRoundDescriptor（最新轮描述符）

后端 `webui/latest_round.py` 解析输出，前端 `useLatestRound.ts` 消费；同时作为 `GET /api/result-history/latest-round` 响应主体与 `is_latest` 计算依据。

| 字段 | 类型 | 说明 |
|---|---|---|
| `state` | `"active" \| "completed" \| "empty"` | `active`：最新位被当前未完成/失败的新轮占据；`completed`：最新位为最后完全完成的一轮；`empty`：无占位新轮且无完成轮 |
| `flow_id` | `string \| null` | 最新轮 ID；真实 Flow 为 flows.id；legacy 轮为其结果快照 run_id（虚拟 Flow id）；`empty` 为 `null` |
| `selection` | `"all" \| "boss" \| "zhilian" \| null` | 最新轮流程选择：`all`=聚合双平台；`boss`/`zhilian`=单平台 |
| `mode` | `"all" \| "boss" \| "zhilian" \| null` | 前端展示模式派生值，当前等于 `selection` |
| `legacy` | `boolean` | 是否为无真实 Flow 行的旧单平台结果快照虚拟轮 |
| `status` | `string \| null` | flow 派生状态（`running/queued/paused/interrupted/failed/stopped/done/unknown` 等）；legacy 取其 track 派生状态 |
| `archived` | `boolean \| null` | `completed` 时：该轮绑定的结果快照是否全部已归档（仅信息，不参与最新判定）；`active`/`empty` 为 `null` |
| `result_run_ids` | `Record<platform, string>` | 各平台绑定的结果快照 run_id（BOSS/智联）；无结果平台不出现；active 进行中可含已完成平台 |
| `tracks` | `Array<{platform, status, stage, result_run_id}>` | 该轮各平台轨道摘要（stage 缺省 null；供 UI 摘要，恢复仍以刷新后的 flow 投影为准） |

### 1.1 状态判定规则（先看最新可见轮是否占位，否则只认完全完成轮）

输入：
- `flows = store.list_flows(profile_id, include_legacy=True)`：已按 `created_at DESC, id DESC` 排序（真实 Flow + legacy 虚拟轮）。
- 可见轮次去重：取真实 Flow 所有 `track.result_run_id` 组成 `real_result_ids`；legacy 虚拟轮若 `id ∈ real_result_ids` 则过滤（与 `list_flow_history` 一致）；legacy 虚拟轮还必须严格满足其自身 `profile_id == 请求 profile_id`（不接受 `NULL/''` 全局 legacy 行），**`profile_id` 为空/全局 legacy 行不参与最新轮归属**。
- 历史快照集合：解析器自行调用 `store.list_history_rounds(profile_id=profile_id)`（**不带 platform 过滤的 profile 级全量行**）；不得复用 `ResultHistoryService.list_history(platform, profile_id)` 已按平台裁剪的行，否则在 `platform=boss` 时看不到最新智联 legacy/聚合轮导致 `is_latest` 错算。
- 快照元数据：对候选 `result_run_id` 通过既有 `store.get_screening_run(run_id)` 读取 `archived_at` 等（归档仅用于 `archived` 信息字段）。

判定顺序：
1. 若无可归属可见轮次 → `state="empty"`。
2. 令 `head = 可见轮次[0]`（最新一轮）：
   - 若 `head` 是**真实 Flow** 且 `status ∉ {"done", "stopped"}`（即 `queued/running/paused/interrupted/failed/unknown`）→ 返回 `state="active"`（含半成功 `done+failed` 导致 flow.status=`failed` 的情形：视为未完成当前轮占位，旧完成轮退位；`failed/unknown` 未取消前不得自动回退）。
   - 其余情况（`head` 为 `done`、`stopped` 或 legacy）进入第 3 步。
3. **最近完全完成轮**：从可见轮次第 1 项起向旧扫描，取第一个满足以下任一条件的轮次作为 `completed`：
   - **真实 Flow**：`status == "done"` 且至少一条 track 有非空 `result_run_id`（该快照存在即可，**不要求有岗位行**；输出 0 岗位的完成轮仍是最新完成轮，最新页应展示空结果态而非回退更早旧岗位）；若该真实 Flow 为 `stopped`/`failed`/`unknown`/active（含半成功失败轮被取消后）则**跳过**；
   - **legacy 虚拟轮**：存在于 profile 级历史结果集合中（有岗位快照）、严格归属当前画像且未被去重；归档不影响。legacy 轮按既有 `list_history_rounds` 口径（结果快照且至少 1 条 `screening_results` 行，含旧 `scraped_only`/partial 快照）均视为可展示的历史结果轮，**0 岗位完成轮规则只适用于真实 Flow `done`**（legacy 无岗位行不会出现在历史集合中，故不参与最新）。
   - 跳过所有旧未完成/失败/已取消轮：一旦最新头轮是 `stopped`，回退只认更早的完全完成轮（构造 `A completed → B failed → C stopped` 时必须回退 A，而不是旧的失败轮 B）。
   - `archived`：对命中的 `result_run_ids` 读取快照 `archived_at`，全部非空则 `true`（仅信息）。
4. 无完全完成轮 → `state="empty"`。

说明：由于只允许 `head` 成为 active 占位，更旧的未完成/失败轮不会在取消新轮后顶到最新位；半成功聚合轮的已有平台结果仍保留在历史抽屉可按既有路径查看/导出。

### 1.2 状态转换（用户行为 → 最新位）

```text
[empty] --开始新一轮并创建 Flow--> [active(queued/running/paused/interrupted/failed/unknown)]
[active] --本轮全部轨道正常完成(done)--> [completed(本轮；即使已归档仍是 completed/latest)]
[active/未完成/失败] --先取消活体任务→abandon 收口(stopped)--> [completed(回退上一完全完成轮，即使已归档)]
[completed] --开始下一轮(创建新 Flow)--> [active(新轮；上一完成轮退位)] --完成--> [completed(新轮)]
[completed] --被归档--> [completed(不变，仍为最新；历史第一轮同时可回看)]
[active] --暂停/中断/失败未取消--> [active(仍占最新位，不自动回退)]
半成功(done+failed) --未取消--> [active(占位)]；--取消/放弃--> 跳过，回退上一完全完成轮（原已有一轨结果留在历史）
```

边界规则：
- 用户从已完成轮点击“开始新一轮”但尚未创建新 Flow：旧完成轮仍是 completed/latest，不触发 abandon；新 Flow 创建后才转 active 占位。
- `POST /api/flows/<flow_id>/abandon`：
  - 活体任务探测由 `flow_api` 路由向 `flow_abandon` 服务注入 `has_active_tasks(flow_id)` 探针：同时检查进程内 `ctx.tasks`（running/queued/preflight 任务）与持久化 running/queued 任务记录；**不复用** `flow_has_active_tracks`（它含 paused/interrupted，本接口需要允许收口无活体任务的 paused/interrupted 轮）。
  - 若探针判定仍有活体任务 → 返回 409 `flow_has_active_tasks`；必须先用既有取消任务路径安全停止任务。前端固定顺序：先执行既有活动任务取消，再对残留非 done/stopped Flow 调 abandon 收口，避免 worker 迟到完成写入已取消轨道。
  - 已 `done`/`stopped` → 幂等返回不改。
  - 对无活体任务的未完成/失败/暂停/中断轮：把非完成轨道（`queued/running/paused/interrupted/failed/cancelled/stopped`）统一置 `cancelled` + `error_code=user_cancelled`，已完成（`done`）轨道保留，使 Flow 派生状态变为 `stopped`；不删除任何结果/历史。
  - 说明：`unknown` 是 Flow 派生状态名，不一定是轨道列值；store 仅转换实际存在的非 done 轨道状态。
  - 不改变 `_TRACK_STATUS_TRANSITIONS` 与 `cancel_task_atomic` 既有语义。
- 025 冷启动自动开始新一轮（`collapseFinishedRoundOnColdStart`）保持既有行为；冷启动回到步骤 01 不代表最新完成轮改判历史：解析仍返回该 completed 轮，历史→「回到最新」仍落回它。
- `profile_id` 缺省的旧全局 `is_latest` 读取保留既有口径；传入 `profile_id` 时全部按本模型。
- 无画像归属的全局 legacy 快照不参与任何画像最新归属；只在历史列表按既有兼容展示。

### 1.3 历史列表 `is_latest`

- `ResultHistoryService.list_history(platform, profile_id)`：
  - 传入 `profile_id` 时：仅当描述符 `state == "completed"` 且该条目 `run_id ∈ latest_round.result_run_ids` → `is_latest=true`；`state == "active"` 时全部 false；归档不取消最新资格。
  - `profile_id is None`：保持原“该平台最新未归档 run_id”兼容口径不变。

## 2. 与现有数据/接口映射（无 schema 变更）

| 现有实体/字段 | 用途 |
|---|---|
| `flows(id, profile_id, selection, created_at, updated_at)` | 轮次顺序与 `selection`/`mode` |
| `flow_tracks(flow_id, platform, status, result_run_id, error_code, ...)` | 判定 active/stopped/done、`tracks` 摘要、`result_run_ids` |
| `screening_runs(id, profile_id, record_kind='result_snapshot', archived_at, status)` | `archived` 汇总（`get_screening_run`）、legacy 虚拟轮来源 |
| `store.list_flows(include_legacy=True)` | 真实 Flow + legacy 虚拟轮统一候选（`created_at DESC, id DESC`） |
| `store.list_history_rounds(profile_id)` | 有效历史轮集合（legacy 候选、`is_latest` 对齐、`list_history` 复用传参） |
| `store.get_screening_run(run_id)` | 读取候选结果快照的 `archived_at` 等元数据 |
| `store.abandon_flow(flow_id, profile_id)`（新增） | 显式放弃残留未完成轮的持久化标记；前置无活体任务 |

## 3. 前端展示、加载协议与共享调用方语义

| 描述符 | `parallelMode` | 平台/主题 | 数据/导航行为 | 备注 |
|---|---|---|---|---|
| `active`, `selection="all"` | `true` | 主题 all、`parallelAllSelected=true` | 同步当前 Flow 投影（`/api/flows/current` 已按解析器选同一真实 Flow）；走既有 `unfinishedRoundStep`/进度页导航；不拉旧结果 | 进行中/失败/半成功占位 |
| `active`, `selection="boss"\|"zhilian"` | `false` | 平台=selection、主题该平台 | 同上 | 单平台新轮占位 |
| `completed`, `selection="all"` | `true` | 主题 all、`parallelAllSelected=true`、`resultPlatformFilter="all"` | 按 `descriptor.flow_id` 直读 `/api/flows/<flow_id>/results`（不依赖 `currentFlowId` 投影相等，校验响应 flow_id/profile 与请求纪元）；恢复双轨道 runIds 与双平台功能 | 含已归档聚合轮、取消新轮后的旧完成轮、0 岗位完成轮（展示空结果态） |
| `completed`, `selection="boss"\|"zhilian"`（真实或 legacy） | `false` | 平台=selection、主题该平台、`resultPlatformFilter="all"` | 同一 flow results 路径（legacy 以虚拟 flow id 读取） | 单平台/旧轮 |
| `empty` | 清理 | 清理结果与历史现场 | 不清用户输入，按既有空态/上传页落点 | 无最新轮 |

**描述符为唯一行动绑定**：`completed` 后 `descriptor.flow_id` 是结果展示与双平台能力（筛选、待确认重抓、导出、灵动岛、双平台进度）的唯一当前轮绑定；`/api/flows/current` 仅作为实时投影返回同一个真实 Flow。归档不改变任何操作权限（归档只标记历史可回看），重抓/补筛等操作沿用既有业务规则（可能触发既有新轮创建/取消流程），本 Spec 不新增或禁用其能力。

**`fetchMergedLatestResult` 共享调用方语义**（保留既有 `FetchLatestOutcome.kind` 体系，新增 `active` 分支 `kind: "ok" | "active" | "empty" | "stale" | "failed"`）：
- `ok`：带 flow 结果与描述符，按既有 `loadLatestResult` 逻辑加载；`stale` 保留既有请求过期/当前轮变化语义。
- `active`：带描述符，不自动开新轮、不拉旧结果，由既有活体/进度恢复路径接管。
- `empty`：只有 `kind === "empty"` 且无本地活体状态时，025 既有 `maybeAutoStartNewRound` 才允许自动开始新一轮。
- `failed`：展示既有错误提示且不重置清场、不自动开新轮。
- 调用方清单：`useDiscoveryTasks.ts` 5 处（约 L240/418/913/1065/1090）+ `useDiscoveryResults.ts` 的 `loadLatestResult`（约 L227）与 `returnToLatest`（约 L986）；全部适配并加回归断言；任何状态均不允许静默落 `/api/latest-pipeline-result`。

**加载顺序**（`returnToLatest` / 最新恢复）：
1. 取描述符；失败则不进入加载、保留历史现场并提示，严禁回退旧接口。
2. 调用 `applyLatestRoundContext(descriptor)`：由 `useLatestRound.ts` 的 `createLatestRoundContextApplier(ctx)` 工厂实现全部逻辑（设置 `parallelMode`、平台/主题、`parallelAllSelected`、必要时刷新 flow 投影）；`DiscoveryView.vue` 仅保留一行依赖注入 wiring（不写状态判断/分支逻辑；该 1 行 wiring 与删除可见 caption 抵消净行数，超红线文件 1 行例外已获产品确认）；不恢复任何分类、筛选、滚动旧值。
3. `active` → 同步投影后计算 `unfinishedRoundStep` 并走既有进度导航；`completed` → 按描述符 `flow_id` 直读并校验后写入结果；`empty` → 清场落空态。
4. 回到最新完成后 `resultPlatformFilter` 固定 `"all"`，分类由既有 `setPipelineResult` 默认规则决定；不恢复 `JobWorkspace` 滚动或历史前选中分类。

旧路径退场：UI 最新恢复/回到最新不再请求 `/api/latest-pipeline-result`；该接口保留原单平台快照语义供兼容调用/既有恢复闸门测试。

## 4. 归档语义边界（本次不改）

- 归档仍只是 `screening_runs.archived_at` 标记：结果不删、仍可历史回看/导出/删除；归档触发点与保留上限、删除资格不变。
- 唯一变化：归档标记不再决定“谁是最新”；最新归属只看 `LatestRoundDescriptor`。
