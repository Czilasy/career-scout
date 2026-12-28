# UI & Dynamic Island Contract: 049 页面与灵动岛交互契约

**日期**: 2026-12-28 | **关联**: [spec.md](../spec.md) · [data-model.md](../data-model.md)

本契约把说明书中要求「在 Spec 写明位置/文案/口径」的 UI 细节一次性写死。只改桌面端；不改主题、配色方案与既有组件视觉风格，只复用既有类名与提示结构。

## 1. 04 结果页分桶、计数与导出展示同源（修复 1 / 8 / 22）

- **`mismatch` 归一**：所有进入前端的岗位先按 `normalizeResultVerdict(job.verdict)` 归一，`"mismatch"` 与 `"not_match"` 完全等价：
  - `partitionPipelineResult` 分入 `groups.unmatched`；
  - 岗位列表徽章显示「不匹配」既有徽章样式与文案（`JobWorkspace.vue` 原 `not_match` 分支）；
  - `resultCountsFromPipeline` 计入不匹配数，`pending` **排除** `mismatch`（注释同步写明依据：后端将 `mismatch` 作为 `not_match` 历史别名）。
- **视觉四桶与重抓计数分离（关键口径）**：
  - 视觉四桶 `groups`（匹配 / 不匹配 / 待确认 / 已筛除）在混合轨（一轨已筛一轨未筛）时**保持四桶不塌缩**，未筛轨抓取来的岗位仍出现在页面上（按既有 B-04 分桶口径留在待确认视觉桶，附带「未完成 AI 筛选」/待筛选说明）。
  - 与重抓绑定的计数和入口——`recrawlableUncertainCount`、重抓弹窗的 `uncertainByPlatform`、重抓实际发起列表——**只统计满足 `isRecrawlableJob` 的岗位**，因此自动排除：① 未筛轨（轨道 `result_status === "scraped_only"`）岗位；② 不属于当前绑定结果轮（`owner !== resultRunIds[platform]`）的只读/历史存量失败轨岗位；③ 非待确认岗位。
  - 上方胶囊/计数展示若引用 `resultCountsFromPipeline` 的 `pending`，保持与视觉四桶待确认桶一致（不制造同屏两个不同待确认数字）；用户能看到的「可重抓 N」始终等于 `recrawlableUncertainCount`。

### `isRecrawlableJob` 唯一判定契约（修复 3 / 8 / 20）

- 定义并只定义一次于 `useDiscoveryState.ts`（内部可委托 `discovery.ts` 纯函数，但 composable 对外只暴露一个 `isRecrawlableJob`），签名支持两种调用（**二选一固定为**）：
  `isRecrawlableJob(job: JobItem): boolean`（判断「岗位是否当前可重抓」）—— `recrawlableUncertainCount` 与 `uncertainByPlatform` 都是遍历待确认/候选岗位调用它过滤；单岗位补抓按钮在模板里对「当前这一行岗位」直接调 `isRecrawlableJob(job)`。
  - **按钮显隐条件定稿**：严格按说明书「条件同可重抓待确认计数」执行，`isRecrawlableJob(job)` 条件为：① 归属结果 run（先 Read 现有可重抓计数 owner 比较字段保持一致，通常为 `job._result_run_id` 或所属轨绑定结果 run）等于当前平台 `resultRunIds[platform]` 且非空；② 经 `normalizeResultVerdict` 归一后位于待确认桶（`uncertain`）；③ 所属轨 `result_status !== "scraped_only"`。**不叠加 `!job.jd`**；模板保留原 `!historyMode && !isScrapedOnly` 前缀（完整 `v-if="!historyMode && !isScrapedOnly && isRecrawlableJob(job)"`）。

- `DiscoveryView.vue` 中 `isRecrawlableJob` 由 `useDiscoveryState` 返回对象经既有解构语句合并取出，模板单行替换 `v-if` 为 `!historyMode && !isScrapedOnly && isRecrawlableJob(job)`（净行数 0）。

## 2. 混合轨「未筛平台单独标注」位置与文案（修复 8）

- **显示条件**：非 `historyMode`，且当前结果中**至少一条轨道 `result_status === "scraped_only"` 且另一条轨道 `result_status !== "scraped_only"`**（即混合轨；全轨未筛/单平台未筛仍走原 B038 整页「待筛选」口径，不显示此混合提示条）。
- **位置（写死锚点）**：04 结果页 `.result-tabs` 与现有提示所在的工具行（`DiscoveryView.vue:1036` 附近）——复用 `:1036` 现有 `<span class="command-note">` 提示样式元素结构（在其紧邻位置放混合轨提示元素，或合并该行表达式实现；「去筛选」可点击部分复用 `:1033` 的按钮样式类/点击处理 `enterScreenStep()` 去筛选入口）。**不新增 `<style>` CSS 规则块**，通过合并既有标签行/压缩多余空行使文件净行数 ≤0。
- **文案格式（写死模板）**：对每个处于 `scraped_only` 的轨道平台，显示：
  `<平台显示名>待筛选 <N>，去筛选`
  - 其中 `<平台显示名>` 取自项目既有平台显示名映射函数（禁止在树干 `discovery.ts` 里写死平台中文名——`discovery.ts` 纯函数接收已映射好的展示名或直接返回按平台 key 分组的数量数组 `{ platform, count }[]`，由视图用既有平台名映射渲染）；
  - `<N>` 为该未筛平台本次抓取的未筛选岗位数（取该轨结果/jobs 中未筛岗位计数，与该平台实际抓取展示数一致）；
  - 「去筛选」为可点击动作：点击后触发既有「对该平台去筛选/开始筛选」入口动作（复用页面已有的去筛选处理函数；若当前只有部分轨道未筛，沿用既有对该平台发起筛选的函数，不新写筛选提交逻辑）。若复用既有按钮组件则行点击触发同一处理函数。

## 3. 重抓入口三套口径（修复 20）

- 重抓浮动胶囊（`PendingRecrawlCapsule`）显隐与数字、点击打开的重抓弹窗各平台人数、弹窗确认后实际提交的岗位 id 列表，全部来自 `recrawlableUncertainCount` / 基于 `isRecrawlableJob` 的平台分组。
- `DiscoveryView.vue:1003` 的 CSS 类 `'has-pending-capsule'` 表达式改为与 :1007 `PendingRecrawlCapsule` 的 `v-if` 条件一致：`!historyMode && resultLoaded && !isScrapedOnly && recrawlableUncertainCount > 0`（只改这一行表达式，行数不变）。
- **保留项**：`chooseRecrawlPlatform`（`useDiscoveryTasks.ts:834-838`）设置 `resultPlatformFilter` 的副作用本轮**保留不改**；测试只断言统一后的计数与发起范围一致，不断言「选择平台不改筛选」。

## 4. 重抓完成与历史标签（修复 21）

- **tab 保持**：在 04 的任意分类页签（`matched` / `unmatched` / `uncertain` / `dropped` 等）触发重抓，完成后 `activeCategory` 保持原值，不自动切回 `matched`（通过 `setPipelineResult(..., { preservePresentation: true })` 或现有等效参数实现，实施前 Read `setPipelineResult` 参数类型确认字段名）。
- **历史模式重抓后刷新**：当 `historyMode === true` 触发并完成重抓后，重新拉取当前历史轮详情并更新 `historyRound` / 展示结果与顶部历史标签；停留在历史模式与当前历史轮，不跳回非历史最新轮。
- **历史标签映射（复用现有词表，不造新标签）**：历史抽屉轨道行 `flowTrackStatus` 与流程卡 `flowCardStatus` 把结果轮状态（轨道行取 `flowTrackHistoryItem(track)?.status || track.result_status || track.status`；流程卡取 `flowCardResultStatus` 多轨合成值）作为第一个参数交给现有 `flowResultBearingStatus` 与现有 `flowStatusLabel`/`historyStatusLabel` 输出标签（严格为现有「完成」「部分结果」「已抓取，未筛选」等既有字面），不再由轨道 `status=done` 误显「完成」；04 顶部 `historyStatusText` 已按 `historyRound.status` 正确显示，保持不变。详见 `data-model.md` §2.4。

## 5. 灵动岛状态、进度与落点（修复 4 / 13）

### 5.1 实时轨道事实投影来源（运行中不依赖 `pipelineResult.flow_tracks`）

运行中结果缓存尚未生成，**禁止**只从 `pipelineResult.flow_tracks` 读实时轨道状态。沿用与现有 `flowLiveWorker` 完全相同的投影模式：

- `useDiscoveryState.ts` 新增模块响应式状态 `flowIslandTracks`（元素结构 `FlowIslandTrackFact = { status: string; stage: string; hasScreenRun: boolean; done: number; total: number | null; message: string }`，纯通用字段无平台名）与 setter `setFlowIslandTracks(items: FlowIslandTrackFact[])`（挂入 `DiscoveryState` 返回对象），并在现有重置 `flowLiveWorker` 处（:1300 附近）同步清空 `flowIslandTracks.value = []`。
- `useDiscoveryFlowCoordinator.ts` 仿照现有 `:320` `watch(flow.hasLiveWorker, ...)`，在旁新增 watch 监听 `flowPresentation` 暴露的响应式轨道列表（`useDiscoveryFlowPresentation.ts:246` 的 `tracks` computed）与流程标识，映射每条轨道为 `FlowIslandTrackFact` 后调用 `state.setFlowIslandTracks`：
  - `status` = `String(track.status || "")`；
  - `stage` = 轨道阶段字段字符串（优先轨道 `stage`/`current_stage` 或当前快照 `progress.stage`，无则空串）；
  - `hasScreenRun` = 该轨 `screen_run_id` 非空；
  - `done` / `total` = 轨道进度 `done`/`total`（优先取轨道 `progress` 或 `snapshot.progress` 上的数值字段；非有限数值时 `done` 取 0、`total` 取 `null`）；
  - `message` = `track.message || track.reason || track.error || ""`。

### 5.2 `roundStatusPayload` 唯一状态优先级（与单平台 `:1452-1531` 一致）

当 `flowIslandTracks.value.length > 0` 时，按以下**严格顺序**判定，命中即返回：

1. **attention（最高优先级，不被兄弟轨 active 吞掉）**：存在 `status` 为 `failed` 或 `paused` 的轨道（已收尾轮次的陈旧 `interrupted` 残影按既有单平台残影谓词排除，不冒充活报警）：
   - 选轨顺序：先选 `failed` 轨，无 `failed` 再选 `paused` 轨；同级多条取数组第一条；
   - 胶囊 `state = "attention"`，`attention.kind` 对应 `"error"` 或 `"paused"`，消息取该轨 `message`；
   - 移除 `:1425` 中 `!flowHasActiveSibling` 对失败的阻断，保证兄弟轨运行中失败仍报警。
2. **running（次优先级，仅优先于 completed）**：无上述 attention 项且存在 `queued`/`running` active 轨：
   - `state = "running"`；
   - **聚合进度**：`doneSum` = 所有 active 轨 `done` 之和；只有当**所有 active 轨的 `total` 均为有效正数**时才给出分母 `totalSum`（各 active 轨 `total` 之和），否则分母视为未知只显示 `doneSum`（写死规则，无部分分母歧义）；
   - **phase**：任一 active 轨 `stage` 属于筛选阶段集合 `("screen", "screening", "ai")` → `phase = "screening"`，否则 → `phase = "scraping"`。
3. **completed（最后）**：无 attention 也无 active 轨（整轮全部轨道终态）才判 `completed`；计数用当前 `resultPlatformFilter` 过滤后的结果（`filteredPipelineResult`/`groups` 同源）。

- **失败/暂停落点（无问句）**：`attention` 分支传给 `capsuleNavigationMeta` 的 `stuckAt` 写死规则：
  - 所选异常轨 `stage` 在抓取阶段集合 `("scrape", "search", "pending")` → `"scrape"`（落 02）；
  - `stage` 在筛选阶段集合 `("screen", "screening", "ai")` → `"screen"`（落 03）；
  - `stage` 为空或不在上述集合时：`hasScreenRun === true` → `"screen"`，否则 → `"scrape"`。绝不硬编码固定 `"screen"`。
- **其它保护**：新并行轮启动清旧 `pipelineResult` 与 `resultLoaded`；036 实时态优先顺序不改；04 提前展示先到结果不改。

## 6. 灵动岛纯提示不跳转（修复 10）

### 6.1 三层统一目标类型

- `types.ts` 导出 `NoticeTarget = "task" | "results" | "attention" | "reminders" | "none"`，`Notice.target?: NoticeTarget`（另加可选 `kind?: string`、`round?: string | number | null`）。
- `useIslandNotices.ts`：`IslandNoticeTarget = NoticeTarget`（`IslandNotice.target` 自动含 `"none"`）；`useIslandCarousel.ts`：`IslandInterruptContent.target?: NoticeTarget`。三者类型完全同源，`App.vue` 与桥接层传参无 TS 冲突。

### 6.2 归一目标规则（覆盖两参 `notify` 纯提示）

- 统一在 `App.vue showNotice(next: Notice)` 计算 `target`：
  `const target = next.target ?? (next.tone === "info" || next.tone === "success" ? "none" : "task");`
  - 显式传了 `target` 的尊重显式值；未传 target 时 `info`/`success` 一律 `"none"`，`warning`/`error` 为 `"task"`。
  - 因此经 `deps.notify(msg, "info"/"success")` 发出的「已取消收藏」「导出成功」以及 `useDiscoverySearch` 等白名单外纯提示自动归 `"none"`，无需改源文件；任务类警告/错误提示默认仍 `"task"`。
- `showNotice` 把 `content.target` 设为该 `target`（替换写死的 `"task"`），经 `onSinkInterrupt` 的 `c.target ?? "task"` 原样进入面板 notice。`info/success` 染琥珀 `warning` 色调的 037 映射保留不动（判断去向只看 `target`）。

### 6.3 行点击与桥接短路、测试落点

- `DynamicIsland.vue` `onRowClick(notice: IslandNotice)` 首行：`if (notice.target === "none") { requestClose(); return; }`——只关闭面板（走既有关闭标已读），不 emit `navigate`，不触发 `navigationManualHold`。非 `"none"` 行走原逻辑。
- 测试断言：`DynamicIsland.spec.ts` 断言点击 `target:"none"` 行时 DynamicIsland 未 emit `"navigate"` 且触发关闭；`App.spec.ts` 走两参 `notify`/真实 `toggleInterest` 链路断言未发起导航且 `navigationManualHold` 未变。**不在 `IslandNoticePanel.spec.ts` 断言 `navigate`**（该组件只 emit `"row-click"`）。
- 桥接层 `useDiscoveryIslandBridge.ts` 对 `"none"` 显式短路返回，保留全部旧映射。

## 7. 灵动岛未读、去重与标题（修复 11 / 12 / 16）

### 7.1 未读与角标（角标 = `unreadCount`，与轮播队列计数解耦）

- **idle 清池**：`useIslandNotices` 自存上一次 `capsule.state` 字符串快照变量（初始 `undefined`，首次不触发清池）；只有「非 `idle` → `idle`」跃迁（保留原 `clearAll` 豁免语义）才清池。连续 `idle → idle` 不清池。
- **角标等式**：`DynamicIsland.vue` 角标只取面板未读数（与 `useIslandNotices.unreadCount` 同源），删掉 `+ 轮播队列长度/badgeCount` 相加项。正在展示未沉入的打断不计入角标，沉入未读计入角标，故**角标 == 面板可见未读行数**恒成立。
- **`badgeCount` 协调（无测试互斥）**：`useIslandCarousel.badgeCount` **保留内部队列长度实现不动**，只更新注释为「内部未沉入打断队列项数，不再叠加到胶囊未读角标」，并新增 `clearInterruptQueue()`（只清未沉入打断队列，不动 `activeLaneIndex` 与主 lane）。因此 `useIslandCarousel.spec.ts:130-156`（含 `:156`）与 `:130-172` 原样保持通过；「角标=panel 未读数」在 `DynamicIsland.spec.ts` / `App.spec.ts` 针对界面角标断言（`App.spec.ts:683`、:972-1011 若锁定旧叠加角标数值，按新等式更新其角标期望并注明依据 037 FR-005）。
- **dismiss / 关闭不复活**：全部已读（`markAllRead`）或关闭面板按快照标已读回调中同步调用 `clearInterruptQueue()`，杜绝残余队列稍后 sink 复活红点。
- **恢复后再故障**：`useIslandNotices` 用内部 Set 记录当前处于 attention 活跃期的告警类别（`error`/`paused`）；进入非 attention 状态时清空该活跃 Set（**不删任何面板行**，保护 037 FR-013 与 `useIslandNotices.spec.ts:88-105`）；再进 `attention` 遇到同类别时若不在活跃 Set 则视为新事件，把该行 `read` 重置为 `false` 并更新文案后加入活跃 Set；同一连续 attention 周期内不重复重置已读。

### 7.2 双胞胎消除与事件去重（动作层不再发状态跃迁提示）

- **严格按说明书改法**：有状态行的 `paused`/`error`/`completed` 跃迁只由状态层出一行（`completed` 保持 `read:true`），**动作层不再发同事件提示**：
  - 删除 `useDiscoveryTasks.ts` :272-277（完成提示）、:305（暂停提示）、:320（失败提示）三处 `deps.notify`（相邻清理逻辑、`showLoginGuide` 等副作用不动）；
  - 删除 `useDiscoveryExecution.ts` :1155-1158「任务已结束，已完成结果已保存」提示（:1160 `catch` 异常提示保留不动）。
  - 因此不会产生额外轮播打断，也不需要跨类别 `eventKey` 合并，面板自然只有 1 行对应通知，`IslandNotice.kind` 保持原五种值。
- **测试规则**：说明书明确改变此行为，若 `useDiscoveryTasks.spec.ts`/`useDiscoveryExecution.spec.ts` 有专门断言上述 4 处旧动作层 `notify` 必发的期望，允许同步更新为「动作层不再发该提示、由状态层通知呈现」并注释写明依据；037 FR-009（发出的普通 Notice 入队沉未读）既有测试必须原样通过，若 FR-009 保护测试本身因此失败且无法由状态层行满足则停下报告用户。
- **普通提示事件去重键**：`noticeDedupeKey(n: Notice)` 按 `data-model.md` §4.3（有 `kind` 用 `kind:round:target`，无 `kind` 回退 `tone:message`）替换 `App.vue` 原 `${tone}:${next.message}`。`notify` 支持可选第三参 `meta?: Partial<Notice>` 透传业务 `kind`（`useDiscoveryWorkflow`/`discoveryDeps` 类型同步），白名单内收藏、导出提示传入各自 `kind`，保证同文案不同事件不互吞；无状态普通提示照常入队沉未读。

### 7.3 跨轮 completed 标题（统一签名与当前轮来源）

- 当前轮 token 来自 `useIslandNotices` 新导出的 `currentRoundToken`（内部 `computed(currentRound)` 即 `sceneStore.roundEpoch`）；`completed` 行原有 `round: currentRound()` 已自带轮次，`sinkInterrupt`/`pushNotice` 改为 `notice.round || currentRound()`。
- 纯函数签名统一：`islandCompletedTitle(input: { kind: string; title: string; round?: string }, currentRoundToken: string): string`——跨轮 completed 返回 `"上一轮任务已完成"`，否则返回 `"本轮任务已完成"`；不改存储 `notice.title`（`useIslandNotices.spec.ts:27-44` 保持通过）。
- 接线：`IslandNoticePanel.vue` props 加可选 `currentRoundToken?: string` 并在 completed 标题处调上述函数（文件 ≤300 行）；`DynamicIsland.vue` 与 `App.vue` 透传该属性时**合并进标签已有属性行与既有类型行**，保持 `DynamicIsland.vue` ≤1051、`App.vue` ≤943 净行数 ≤0。

## 8. 绿/琥珀芯片与同源文案（修复 14 / 15）

### 8.1 胶囊完成态芯片（`DynamicIsland.vue`）

- 降级结论判定：`integrity?.conclusion` 存在且 `!== "succeeded"` 时，为降级态：
  - 显示**单个结论芯片**，文案用共享结论 label（`partial`→部分完成、`unverifiable`→无法确认、`failed`→执行失败、`interrupted`→任务已中断、`empty`→没有找到岗位；若结论不在映射内但有 `integrity.label` 则用 `label`）；
  - 该结论芯片**使用琥珀色/警示类 `c-amber`，绝不使用 `c-green`**（注意：`failed` 原本是否有专属红样式？说明书只要求「不得用 c-green」且「partial/unverifiable 等降级结论仍只显示结论芯片」；为最小改动，沿用现有模板对降级结论使用的非绿 class 逻辑——现有 `:591` 是 `integrityConclusion && integrityConclusion !== 'succeeded' ? 'c-amber' : 'c-green'`，保持该 class 绑定不变即自然满足不染绿！）。
  - 降级态不再同时渲染第二颗琥珀「待确认」芯片（`showAmber = false`）。
- 非降级态（`integrity` 缺失或 `conclusion === "succeeded"`）：
  - 绿芯片（`c-green`）文本**只写** `匹配 <M>`；
  - 琥珀芯片（`c-amber`）在 `pending > 0` 时**独立渲染** `待确认 <P>`（不再受 `!integrityConclusion` 限制，使 `integrity=succeeded` 时琥珀芯片不再消失，也无 `integrity` 时不重复）；
  - 保留 `completedValueTransition` 合并 key（绿芯片 key 与琥珀芯片 key 不随意变更导致既有 key 合并测试失败——实施时先 Read `:587-599` 与 `:660-737` 测试确认 key 生成方式，仅替换文本表达式，不动 key 绑定表达式）。

### 8.2 面板与胶囊文案同源

- 共享纯函数（`discovery.ts`）同时供 `DynamicIsland.vue` 与 `useIslandNotices.ts` 调用：
  - 正常完成（非降级、非未筛）：胶囊绿芯片 `匹配 M` + 琥珀芯片 `待确认 P`；面板 `completed` 详情保持 `匹配 M · 待确认 P`（数字同源，格式符合 037 P2-1 与说明书修复 14 边界不改）。
  - 降级态（partial/unverifiable 等）：胶囊显示结论文字，面板该行详情也显示**同一个结论文字**（结论优先，不再面板写「匹配 M · 待确认 P」而胶囊写「部分完成」）。
  - `scraped` 状态：胶囊 `scraped` 分支不再硬编码绕过结论——若该状态已带降级 `integrity` 结论则显示结论文字；无降级结论时显示与面板同源的「待筛选 N」（N 取 `results.matched`，与 `useIslandNotices.ts:93` 及胶囊现有数字源完全一致）。面板对应记录文案同样走该共享函数。

## 9. 轮播与面板排序（修复 17）

- **sink 防抽动（只采用视图层布局过渡方案 B）**：队列状态在 2.2s 到点时**立即从队列移除**该项（不在状态机里保留 `sinkingIds` 或延时占槽），`lanes` 数组、`activeLaneIndex` 与「当前展示第几项」语义完全不变（`useIslandCarousel.spec.ts:130-172` 零改动原样通过）；视觉防回弹在 `DynamicIsland.vue` 的 lane 列表渲染容器使用 Vue `<TransitionGroup>` 或现有 `motion-v` 布局过渡属性（先 Read 模板现状选改动最小的一种）实现移除时的平滑补位。
- **面板排序**：`IslandNoticePanel.vue` 先按既有 `KIND_ORDER`（`error: 0, paused: 1, interrupt: 2, notice: 3, completed: 4`，以源码现有表为准不改动）排序，当 `a.kind === b.kind` 时返回 `Number(b.at || 0) - Number(a.at || 0)`（新在上）。不加任何条数截断。

## 10. 灵动岛收拢（修复 18，T022 独立末批）

在 T001–T021 全部完成并验收后执行，验收三处唯一：

1. **唯一状态源**：前端灵动岛状态与结果状态只来自后端 `result_status` 与 Flow 投影/状态源（`roundStatusPayload` 单一口径），生产源码中无新的「用 `track.status` 推结果状态」分支（结构测试扫描排除 `__tests__`、`*.spec.ts`、`tests/`、mock/fixture）。
2. **唯一通知产生器**：通知记录统一带 `kind`/`target`/`round` 字段，由统一的 notice 构造/归一入口生成（`useIslandNotices` 导出工厂函数或统一归一函数，`App.showNotice`、投递提醒 watch、043 未收尾提醒 pushNotice 与状态跃迁都走该入口补齐字段），保留 `completed` 的 `read:true` 与 037 FR-009 普通通知入队沉未读。
3. **唯一落点**：所有点击跳转只经 `useDiscoveryIslandBridge` → `useIslandNavigation` 单一通道（保留 unread-gating 与历史退出规则；点历史/通知回最新当前轮规则不破）。
- 呈现层三种形态（胶囊实时 live、打断轮播、通知面板）全部保留，不合并成单一展示位。
- 验收：新增/更新结构测试 + 既有 037/041/049 灵动岛聚焦测试全部通过。
