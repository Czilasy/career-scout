# Contract: 最新轮只读/放弃接口与 `is_latest` 语义（050）

## 1. `GET /api/result-history/latest-round`

只读查询指定画像的最新一轮归属描述符，供启动恢复与「回到最新」使用。路径命中 `/api/result-history` 既有本地会话令牌保护前缀（与同前缀其他接口相同鉴权），不需要改 `app.py`。

### Request

- Method: `GET`
- Path: `/api/result-history/latest-round`
- Auth：沿用现有本地会话令牌头 `X-Boss-Token`（前端 `webui/src/api.ts` 自动附带）；缺失/错误时按 `app.py` 既有行为返回 403 `{"error": "缺少有效的本地会话令牌"}`
- Query：
  - `profile_id`（必填，非空字符串）

### Response 200

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "completed",
    "flow_id": "94cbd22855d8456b",
    "selection": "all",
    "mode": "all",
    "legacy": false,
    "status": "done",
    "archived": true,
    "result_run_ids": {
      "boss": "run-boss-1216",
      "zhilian": "run-zhilian-1216"
    },
    "tracks": [
      {"platform": "boss", "status": "done", "stage": null, "result_run_id": "run-boss-1216"},
      {"platform": "zhilian", "status": "done", "stage": null, "result_run_id": "run-zhilian-1216"}
    ]
  }
}
```

字段定义见 `data-model.md` §1；空态示例：

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "empty",
    "flow_id": null,
    "selection": null,
    "mode": null,
    "legacy": false,
    "status": null,
    "archived": null,
    "result_run_ids": {},
    "tracks": []
  }
}
```

### 四类典型响应（验收用）

> 判定补充：只有最新头轮（可见轮次第 1 项）是未完成/失败真实 Flow 时才返回 `active`；一旦头轮为 `stopped`，回退只认更早的**完全完成轮**（真实 Flow `status=done` 且有结果快照，或归属当前画像的 legacy 结果轮），跳过其间旧的 failed/unknown/active 轮。0 岗位的 `done` 真实 Flow 仍返回 `completed`；`profile_id` 为空的全局 legacy 行不参与最新归属。

1. **进行中/未完成（含失败未取消、半成功 done+failed）的新轮占位**：

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "active",
    "flow_id": "flow-new-running",
    "selection": "all",
    "mode": "all",
    "legacy": false,
    "status": "running",
    "archived": null,
    "result_run_ids": {"boss": "run-b"},
    "tracks": [
      {"platform": "boss", "status": "done", "stage": null, "result_run_id": "run-b"},
      {"platform": "zhilian", "status": "running", "stage": "screen", "result_run_id": null}
    ]
  }
}
```

（`paused`/`interrupted`/`failed`/`unknown`/`queued` 同属 `active` 占位；`failed` 时 `status="failed"`，前端走既有当前轮/进度状态，不落旧完成轮。）

2. **最新完成轮为已归档聚合轮**：

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "completed",
    "flow_id": "94cbd22855d8456b",
    "selection": "all",
    "mode": "all",
    "legacy": false,
    "status": "done",
    "archived": true,
    "result_run_ids": {
      "boss": "run-boss-1216",
      "zhilian": "run-zhilian-1216"
    },
    "tracks": [
      {"platform": "boss", "status": "done", "stage": null, "result_run_id": "run-boss-1216"},
      {"platform": "zhilian", "status": "done", "stage": null, "result_run_id": "run-zhilian-1216"}
    ]
  }
}
```

即使库里另有更早的未归档单平台轮（如旧智联轮），`flow_id` 仍必须是该最新完成聚合轮。

3. **最新完成轮为单平台真实 Flow / legacy 结果轮**：

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "completed",
    "flow_id": "run-legacy-boss-1",
    "selection": "boss",
    "mode": "boss",
    "legacy": true,
    "status": "done",
    "archived": false,
    "result_run_ids": {"boss": "run-legacy-boss-1"},
    "tracks": [
      {"platform": "boss", "status": "done", "stage": null, "result_run_id": "run-legacy-boss-1"}
    ]
  }
}
```

（legacy 的 `flow_id` 即结果快照 `screening_runs.id`，可直接调用 `GET /api/flows/<flow_id>/results?profile_id=...` 读取岗位。）

4. **新一轮被取消（`stopped`）后的回退**：

```json
{
  "ok": true,
  "profile_id": "profile-1",
  "latest_round": {
    "state": "completed",
    "flow_id": "94cbd22855d8456b",
    "selection": "all",
    "mode": "all",
    "legacy": false,
    "status": "done",
    "archived": true,
    "result_run_ids": {
      "boss": "run-boss-1216",
      "zhilian": "run-zhilian-1216"
    },
    "tracks": [
      {"platform": "boss", "status": "done", "stage": null, "result_run_id": "run-boss-1216"},
      {"platform": "zhilian", "status": "done", "stage": null, "result_run_id": "run-zhilian-1216"}
    ]
  }
}
```

最新的真实 Flow 状态为 `stopped`（经 `/api/flows/<id>/abandon` 或既有取消路径）时被跳过，回退到上一完成轮。

### Errors

| HTTP | `error_code` | 触发 |
|---|---|---|
| 403 | （既有保护响应，无 `error_code`） | 缺失/错误 `X-Boss-Token` 等本地会话保护失败，响应沿用 `{"error": "缺少有效的本地会话令牌"}` |
| 422 | `profile_id_required` | 缺少 `profile_id` |
| 404 | `profile_not_found` | `profile_id` 对应画像不存在 |
| 500 | `persistence_failed` | store 读取异常 |

业务错误响应沿用项目既有约定：

```json
{
  "ok": false,
  "error": "profile_id_required",
  "error_code": "profile_id_required",
  "message": "profile_id 不能为空"
}
```

## 2. `GET /api/result-history` 的 `is_latest` 语义

- 响应字段与形状不变，仅更新 `is_latest` 计算口径：
  - 传入 `profile_id` 时：仅当最新轮解析结果 `state == "completed"` 且该历史条目的 `run_id` 属于 `latest_round.result_run_ids` → `true`；
  - `state == "active"`（新轮占位）时，所有历史单平台轮次 `is_latest=false`；
  - 已归档的最后完成轮仍可 `is_latest=true`；更早的未归档轮不再错误为 `true`；
  - 解析器必须基于**不带 platform 过滤的 profile 级完整历史行**判定（`list_history` 已按平台过滤的行不能直接复用）；`profile_id` 为空的全局 legacy 行不得成为任何画像最新轮的 `run_id`；
  - `profile_id` 缺省（无画像范围的旧全局兼容读）保留既有“该平台最新未归档”口径不变。
- 历史抽屉「最新」徽标（`history-latest-badge`）随之与最新区一致；抽屉排序、删除、导出结构不变。

## 3. `POST /api/flows/<flow_id>/abandon`

显式放弃一个未完成/失败的新轮，用于“取消后最新位回到上一完成轮”和从失败/暂停页开始新一轮前的持久化收尾。

### Request

- Method: `POST`
- Path: `/api/flows/<flow_id>/abandon`
- Body（JSON）：
  ```json
  {"profile_id": "profile-1"}
  ```
- Auth：沿用 `/api/flows/...` 现有 `X-Boss-Token` 本地令牌保护（缺失/错误 403，沿用 `app.py` 既有响应）。

### Behavior

- Flow 归属当前 `profile_id` 校验通过后：
  - 活体任务探测：`flow_abandon` 服务接收由 `flow_api` 路由注入的 `has_active_tasks` 探针，同时检查进程内 `ctx.tasks` 中仍有 running/queued（含 preflight）任务与该 Flow 的持久化 running/queued 任务记录；**不得复用** `store_flow_claims.flow_has_active_tracks`（它把 paused/interrupted 也算活跃，而本接口允许收口无活体任务的 paused/interrupted 轮）。
  - 若探针判定仍有活体任务 → 返回 409 `flow_has_active_tasks`，不做任何轨道修改；调用方必须先走既有活动任务取消路径，避免 worker 迟到写入已取消终态。
  - 若 Flow 派生状态已为 `done` 或 `stopped` → 幂等成功，返回该 Flow，不做任何修改；
  - 否则（无活体任务的未完成/失败/暂停/中断轮）将非完成轨道（`queued/running/paused/interrupted/failed/cancelled/stopped`）统一置为 `cancelled`、`error_code=user_cancelled`；`done` 轨道保留；Flow 派生状态变为 `stopped`；不删除任何结果快照/历史数据。
  - 说明：`unknown` 只是 Flow 派生状态名，不要求作为轨道列值处理；已 `stopped` Flow 的幂等前置返回保证不会重复改写。
  - 前端固定调用顺序：先取消活动任务，再调用本接口收口残留 failed/暂停/中断轨道；已完成轮不调用本接口。
- 成功响应沿用既有 Flow 响应形状：

```json
{
  "ok": true,
  "flow": {
    "id": "flow-new-running",
    "profile_id": "profile-1",
    "selection": "all",
    "status": "stopped",
    "tracks": []
  }
}
```

### Errors

| HTTP | `error_code` | 触发 |
|---|---|---|
| 403 | （既有保护响应，无 `error_code`） | 缺失/错误 `X-Boss-Token` 鉴权失败（沿用 `app.py` 既有响应） |
| 404 | `flow_not_found` | Flow 不存在/不属于该 profile |
| 409 | `flow_has_active_tasks` | Flow 仍有 running/queued 活体任务，需先取消任务 |
| 422 | `profile_id_required` / `invalid_json` | 参数缺失或非法 |
| 500 | `persistence_failed` | store 写入异常 |

## 4. `GET /api/flows/current` 语义更新（结果形状不变）

- 返回的 `flow` 改为按最新轮解析器选择**真实 Flow**：
  - `latest_round.state=active`（真实 Flow 占位）→ 返回该真实 Flow；
  - `latest_round.state=completed` 且 `legacy=false` → 返回该最近完成真实 Flow（忽略归档）；
  - `latest_round.state=completed` 但 `legacy=true`（最新轮是 legacy 结果轮）或 `empty` → 返回 `flow=null`（不返回更早的真实 Flow）。
- 排序口径随解析器改为 `created_at DESC, id DESC`（原 `get_current_flow` 为 `updated_at DESC, created_at DESC`），相关测试预期同步更新。
- 响应字段/形状不变；实时任务轮询/暂停恢复/操作轨道仍针对返回的真实 Flow。`FlowService.get_current_flow` / store 内部方法不变，仅路由读取口径统一到最新轮解析器。

## 5. 前端消费契约（`useLatestRound.ts`）

- `fetchLatestRound(profileId): Promise<LatestRoundDescriptor>`
  - 调用 `GET /api/result-history/latest-round?profile_id=...`（共享 api client 自动附本地令牌）；
  - HTTP 非 2xx / `ok=false` / 网络异常 → 抛错（不返回旧接口兜底数据）；
  - 调用方必须把错误转成既有失败提示并保留历史现场，不得静默落到 `/api/latest-pipeline-result`。
- `abandonUnfinishedFlow(flowId, profileId): Promise<void>`：调用 `POST /api/flows/<flow_id>/abandon`；仅在既有活动任务取消完成后对残留非 done/stopped Flow 调用；失败抛错由 `useDiscoveryTasks` 中止重置并提示。
- `latestRoundMode(descriptor)`：`selection === "all"` → 聚合模式；`boss`/`zhilian` → 对应单平台模式；`null` → `null`。
- `createLatestRoundContextApplier(ctx)`（`useLatestRound.ts` 工厂）返回 `applyLatestRoundContext(descriptor)` 注入 `discoveryDeps`：设置 `parallelMode`、平台/主题、`parallelAllSelected`，必要时刷新当前 Flow 投影；全部逻辑在新 composable 内，`DiscoveryView.vue` 仅一行构造注入、不追加状态判断逻辑；不得恢复分类、筛选、滚动等旧展示状态。
- 数据加载顺序：先解析描述符 → 应用上下文并同步 Flow 投影 → `active` 走既有进度/活体导航；`completed` 仅按 `descriptor.flow_id` 直读 `GET /api/flows/<flow_id>/results?profile_id=...`（不要求实时 `currentFlowId` 相等，校验响应 flow_id/profile 与请求纪元）；`empty` 走空态。
- **描述符 `flow_id` 是唯一当前轮行动绑定**：`/api/flows/current` 仅作实时投影返回同一真实 Flow；归档不改变操作权限，平台筛选、待确认重抓、导出、灵动岛、双平台进度等沿用既有业务规则（重抓/补筛可能触发既有新轮创建/取消流程），本 Spec 不新增/禁用能力；浏览器验收覆盖归档最新轮上的入口存在与点击行为。
- **`fetchMergedLatestResult` 共享调用方语义**：保留既有 `FetchLatestOutcome` 的 `kind` 判别体系并新增 `active` 分支：`kind: "ok" | "active" | "empty" | "stale" | "failed"`：
  - `ok`：携带最新轮 flow 结果与描述符，按既有 `loadLatestResult` 逻辑加载；
  - `active`：携带描述符，不自动开始新一轮、不拉旧结果，由既有活体/进度恢复路径接管；
  - `empty`：仅当无本地活体状态时允许 025 `maybeAutoStartNewRound` 自动开始新一轮；
  - `stale`：保留既有“请求已过期/当前轮已变化”语义；
  - `failed`：展示既有错误，不重置清场、不自动开新轮；
  - 全部调用方（`useDiscoveryTasks` 5 处：约 L240/418/913/1065/1090，以及 `useDiscoveryResults` 内部 `loadLatestResult` 约 L227、`returnToLatest` 约 L986）逐一适配并加回归断言；任何状态均不静默调用 `/api/latest-pipeline-result`。
- 025 冷启动自动开始新一轮保持既有行为，不因本契约改变。

## 6. 不改动的既有契约

- 归档接口 `POST /api/result-history/archive-latest` 请求/响应不变；
- `/api/flows/<flow_id>/results`、轨道暂停/恢复/重试/取消接口现有字段与行为不变；
- `/api/latest-pipeline-result` 保留原单平台快照语义与响应形状，仅不再被最新页/回到最新消费；
- 历史删除接口、历史详情 `/api/result-history/<run_id>` 不变。
