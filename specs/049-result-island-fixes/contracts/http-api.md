# HTTP API Contract: 049 结果与重抓相关接口

**日期**: 2026-12-28 | **关联**: [spec.md](../spec.md) · [data-model.md](../data-model.md)

本契约只列出本特性发生行为/字段变化的接口与需保持不变的重抓/补抓边界。未列出的接口契约全部不变。

## 1. `GET /api/pipeline-result/export.csv`（修复 1）

### 1.1 请求参数与组合规则

| 参数 | 规则 |
|---|---|
| `run_id` | 单轮导出；或前端非历史模式且 `resultPlatformFilter !== "all"` 时传当前平台对应的单个结果轮 `run_id`（**不同时传 `run_ids`**，也不额外叠加冲突参数） |
| `run_ids` | 逗号分隔多轮导出（历史多轮或前端 `resultPlatformFilter === "all"` 非历史双平台展示集合）；后端按既有规则合并 payloads |
| `platform` | 历史/兼容单平台过滤参数按既有逻辑保留；非历史前端单平台筛选时**优先走单 `run_id` 参数**，避免触发后端 `run_ids` + `platform` 冲突 409（`results_api.py:550` 附近） |
| `missing_tracks` | 前端按**当前过滤后的展示集合**计算并传递（与 04 当前可见轨一致）；缺失轨规则不变 |
| `profile_id` | 按既有规则携带并校验 |

### 1.2 状态白名单（两处判定分支都必须一致）

- 按 `run_id` 校验分支（原 `results_api.py:546` 附近）与按 `run_ids` 校验分支（原 `:583` 附近）的允许状态集合均加入 `scraped_only`：
  `{"done", "succeeded", "partial", "scraped_only"}`（可用共享常量/既有可见状态集合表达，但两处判定结果必须一致）。
- 状态为 `scraped_only` 的结果轮请求导出 MUST 返回 `200`（不再返回 409 `result_not_ready`）；`failed`/`queued`/`running` 等未完成状态仍返回既有 409 `result_not_ready`；无结果仍返回既有 404。

### 1.3 CSV 格式（UTF-8 带 BOM `\ufeff`，`text/csv`）

- **表头 `columns`（固定 9 列，顺序写死）**：
  `title, company, salary, location, experience, degree, verdict, reason, job_link`
  - `verdict` 为新增判定列，位于 `reason` 之前；所有数据单元格继续经 `csv_safe_cell` 防公式注入处理（由 `results_api.py` 注入 `boss.csv_safe_cell` 到纯函数模块）。
- **`job_link` 取值**：`job.get("canonical_url") or job.get("source_url") or ""`（与现有逻辑一致）。
- **已筛选轮（导出集合中结果轮 `status` 非 `scraped_only`；若多轮混合，非 `scraped_only` 轮按四段、全部均为 `scraped_only` 时按两段；混合导出时按主流非未筛口径或逐 payload 归属分区，最简确定规则为：当所选导出集合全部为 `scraped_only` 轮时走两段口径，否则全部按四段口径对各自 jobs/dropped 与 verdict 分区）**：
  - 分组顺序与标题行字面（**每个标题行无条件写入，即使该段 0 行也写标题行**；标题写在该行 `title` 列，其余列空）：
    1. `匹配：` —— `result.jobs` 中 `verdict === "match"` 的行；`verdict` 列写 `"match"`；`reason` 写 `job.get("verdict_reason") or job.get("reason") or ""`（主字段 `verdict_reason`，兜底不丢已有原因）。
    2. `不匹配：` —— `result.jobs` 中 `verdict === "not_match"` 或 `"mismatch"` 的行；`verdict` 列写 `"not_match"`（`mismatch` 归一后标准值）；`reason` 写 `job.get("verdict_reason") or ""`。
    3. `待确认：` —— `result.jobs` 中 `verdict` 为 `"uncertain"`、空串、`None` 或缺失的行；`verdict` 列写 `"uncertain"`（原值缺省时写 `"uncertain"`，保证值域闭合）；`reason` 写 `job.get("verdict_reason") or ""`。
    4. `已筛除：` —— `result.dropped` 中所有行；`verdict` 列写 `"dropped"`；`reason` 写该行原有 `job.get("reason") or job.get("verdict_reason") or ""`（**保留淘汰原因，绝不清空**）。
  - **清除旧 bug**：不再对匹配/结果行强制写 `"reason": ""`（原 `:630`），所有非特殊说明的原因列均按上述规则填真实原因。
- **未筛选轮（导出集合全部为 `scraped_only`）两段口径（010 保护，不改分组文案）**：
  - 第 1 段标题字面仍为 `"匹配："`：写入各轮 `result.jobs` 行，**行构造与 `reason` 取值完全沿用原代码对 `jobs` 的处理方式（原代码第一段 `reason` 写 `""` 的行为在 `scraped_only` 分支中原样保留，不做任何改动）**；唯一变化是表头新增 `verdict` 列，该行 `verdict` 列取岗位自身 `verdict`（缺省空串 `""`）。
  - 第 2 段标题字面仍为 `"不匹配："`：写入各轮 `result.dropped` 行，沿用原代码 `dropped` 行构造方式（`reason` 保留该行原 `reason` 不动），`verdict` 列固定写 `"dropped"`。
- **响应头与文件名**：`Content-Disposition` 文件名规则保持 `career_scout_jobs_<platform_label>.csv` 不变（`platform_label` 规则不变）。

## 2. `GET /api/latest-pipeline-result`（修复 1）

- 带 `run_id` 查询参数时的状态白名单（原 `results_api.py:343`）由 `("succeeded", "partial", "scraped_only")` 改为 `("done", "succeeded", "partial", "scraped_only")`。
- **验收必须显式补 `done` run_id 用例**：构造 `status="done"` 的结果快照并按 `run_id` 查询，返回 `200` 且 `has_result: true`（不能返回 `has_result: false`）；`succeeded` 兼容查询保持通过。
- 响应体新增/回填字段：`result.jobs` 内岗位继续携带 `_marked` / `_applied`（改由 `result_feedback_backfill.py` 产出，语义不变，见第 5 节）。

## 3. `GET /api/flows/<flow_id>/results`（修复 6 + 修复 19）

### 3.1 请求

- 查询参数 `profile_id` 必填（缺失仍返回 422 `profile_id_required`）；Flow 不存在或不归属返回 404；读取异常返回 503（既有错误码不变）。

### 3.2 响应结构

外层不变：`{"ok": true, "results": { ... }}`。`results` 在既有键（`flow_id`、`profile_id`、`selection`、`status`、`tracks`、`jobs`、`screened_count`）基础上**新增两个顶层键**：

| 新键 | 类型 | 规则 |
|---|---|---|
| `result_status` | `string`（`done` / `partial` / `scraped_only` / `unknown`，永不返回 `missing` 或 `null`——由 `data-model.md` §2.2 五条规则派生；输入 track 为 `missing` 时整轮输出 `unknown`） | 后端唯一派生整轮状态；前端只读此字段作整轮结果状态，不再用单轨 `result_status` 或 `track.status` |
| `integrity` | `object \| null`（完整 `IntegritySnapshot` dict：`conclusion`、`label` 等） | 从各轨**结果快照与任务状态（task-state）**完整性按 `conclusion` 最坏优先级 `failed > unverifiable > interrupted > partial > empty > succeeded` 挑选的完整 dict（有结果轮取 `integrity_for_result`；无结果轮有运行取同源白箱 `report` 的 `integrity`）；无有效结论时为 `null` |

- **轨道对象字段不变量**：每个 `track` 原有字段全部保留，其中：
  - `track.status`：仍是轨道执行状态（`done`/`failed`/...），不改；
  - `track.result_status`：仍是该轨结果轮状态（`derive_result_status` 产出），不改；
  - `track.result_run_id`、`track.scrape_run_id`、`track.screen_run_id`：原样保留，前端导出、重抓归属判定继续读取。
- **前端类型同步契约**：
  - `FlowResultsProjection`（`useDiscoveryParallelFlow.ts:54`）显式声明 `result_status?: string` 与 `integrity?: IntegritySnapshot | null`；
  - `CurrentFlowResultsFetcher`（`useDiscoveryResults.ts:63`）返回对象类型显式声明 `result_status?: string` 与 `integrity?: IntegritySnapshot | null`；
  - `fetchCurrentFlowResult` 内部默认 `apiRequest` 分支（`useDiscoveryResults.ts:582-589` 的内联类型）同样补上 `result_status?: string` 与 `integrity?: IntegritySnapshot | null`（内联类型在同一文件内，属允许修改范围），保证两条取数分支类型完全一致。

### 3.3 Flow 结果反馈回填

- 同一响应返回前对岗位行调用共享回填 helper：`track["jobs"]` 与 `track.get("dropped")` 中的 dict 按第 5 节规则回填 `_marked` / `_applied`（`results["jobs"]` 与各 track `jobs` 共享引用时自动一致；对 `results["jobs"]` 也保证已回填）。

## 4. `GET /api/result-history/<run_id>`（修复 19）

- 既有鉴权与不存在规则不变（`profile_id` 与轮归属不一致返回 `round_not_found` 404；无结果 404）。
- 成功响应（顶层 `ok: true, has_result: true, result: {...}`）中 `result.jobs` 与 `result.dropped` 的 dict 行按第 5 节回填 `_marked` / `_applied`。
- `profile_id` 取 `_profile_id_arg()`（query 参数 `profile_id`），store 用路由注册参数 `store`；`profile_id` 缺失或无效时不报错，返回原数据不背书上错误标记。
- `GET /api/result-history/flows/<flow_id>`（流程历史详情）若其返回条目内嵌了历史轮岗位列表且进入页面展示收藏按钮，实施时先确认其返回结构：本契约**明确只强制改 `/api/result-history/<run_id>` 与 Flow 当前结果两处详情回填**（说明书点名 `result_history_api.py:68-76`），流程历史列表接口（`:40-66`）不改。

## 5. 共享回填字段语义（三处接口一致）

`apply_job_feedback_marks(store, profile_id, jobs)` 对每个 dict 岗位行：

- 先删除旧键 `_marked` 与 `_applied`（幂等清理）；
- 命中该画像有效收藏（`list_screening_interested` 对应岗位）：`item["_marked"] = "interested"`；
- 否则命中该画像 `status == "deleted"` 的不感兴趣记录：`item["_marked"] = "rejected"`；
- 命中该画像 `applied_at` 非空的记录（独立判断）：`item["_applied"] = True`；
- 匹配键与 `results_api.py:383-435` 原实现逐字一致：**库侧**取已存岗位 `stored.get("canonical_url")` 规范化 URL 集合与末段去 `.html`/`.htm` 的 slug 集合；**岗位侧**取 `item.get("source_url") or item.get("job_link") or ""` 规范化 URL；命中条件为 `(url 非空且 url 在库侧 URL 集合中) or (slug 集合非空且 str(item.get("job_id", "")) 在 slug 集合中)`；
- 未命中时不保留 `_marked` / `_applied` 键（前端读取为 `undefined`/`null`，表示未收藏/未不感兴趣）。

## 6. 重抓与补抓接口契约（边界保护，不改接口形状）

- **单岗位补抓 `POST /api/pipeline/jobs/<job_id>/jd`**：
  - 请求体仍需 `source_run_id`，且必须是当前待确认岗位的结果轮；`source_run_id` 缺失或岗位不在待确认桶仍返回 **409**（错误码/`error` 字段保持既有测试期望不变）。
  - 业务执行继续走共享重抓任务（补 JD + AI 重判），仅 docstring 注释修正，接口返回形状与异步任务行为不变。
- **重抓任务状态判定（后端内部 `recrawl_target_resolved`）**：
  - 影响的是重抓任务的汇总结果 `recrawl_status`（`succeeded` vs `partial`）与任务消息（仍有 N 个待确认时消息含「重抓完成，但仍有 N 个岗位待确认」），HTTP 轮询接口字段结构不变，前端 `pollRecrawl` 读取原字段即可显示正确提示（前端绿色「待确认岗位已重抓完成」不再误弹是因为后端正确给出 `partial`；实施时在 `useDiscoveryTasks.ts` 确认前端提示分支确实由后端 `recrawl_status`/消息驱动——若前端忽略 `recrawl_status` 强行写死绿文案，须在 `useDiscoveryTasks.ts` 白名单内一并按 `recrawl_status` 判断展示）。
