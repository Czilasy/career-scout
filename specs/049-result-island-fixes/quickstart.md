# Quickstart: 049 实施与验收运行指南（未来获准实施时使用）

**注意**：本指南供用户下达**正式实施命令**后的阶段使用。当前 SPEC 前置阶段**不执行**本文中的产品测试或构建命令。

## 0. 开始前硬检查（每次开工前）

在仓库根目录（本地克隆的项目根目录，下文命令一律使用仓库相对路径）执行：

```powershell
git rev-parse --abbrev-ref HEAD   # 预期输出：049-result-island-fixes
git status --short                # 只允许看到 specs/049-result-island-fixes 的暂存/文档改动；若出现其它来源的产品改动，先停下核对
Get-Content .specify/feature.json # 预期 feature_directory 指向 specs/049-result-island-fixes
```

- 运行脚本统一用 `pwsh` / PowerShell 7；后端统一通过 `uv run python` 调用。
- **测试输出纪律**：所有日志重定向或临时脚本一律放系统临时目录 `$env:TEMP`，禁止写入仓库根目录或仓库内任何位置。

## 1. 每条修复（T001–T022）的标准循环

严格按 `tasks.md` 的 T 编号顺序串行执行（T022 修复 18 必须在 T001–T021 全部通过后单独做）。

### 1.1 RED：先写失败测试

1. 按 `tasks.md` 该任务的「测试文件与锚点」写入新用例或按契约更新被点名的旧断言。
2. 只运行该任务的聚焦测试，确认**新用例失败**，且失败原因正是该缺陷行为（断言不符合预期），而不是导入错误、语法错误或测试夹具错误。
   - 若改的是纯函数且函数尚未创建，允许先建立最小占位实现（或桩）再跑测试确认断言 RED，但禁止直接抄最终逻辑后补跑形式测试。

**后端单条聚焦命令模板**（PowerShell）：

```powershell
$log = Join-Path $env:TEMP "cs049-Txxx-backend.log"
uv run python -m unittest tests.test_recrawl_task -v *> $log
Get-Content $log -Tail 40
```

**前端单条聚焦命令模板**（在 `webui/` 目录执行）：

```powershell
$log = Join-Path $env:TEMP "cs049-Txxx-frontend.log"
Push-Location webui; try { npm test -- src/composables/__tests__/useDiscoveryResults.spec.ts *> $log } finally { Pop-Location }
Get-Content $log -Tail 50
```

> 命令工作目录纪律：`webui/package.json` 的 `test` 脚本已是 `vitest run`，无需再加 `--run`。前端命令统一写成 `Push-Location webui; try { npm test -- <相对 webui 路径> } finally { Pop-Location }`，禁止裸 `cd webui` 后不恢复目录。后端 `unittest -k` 不支持 `or` 逻辑表达式，本特性聚焦测试直接跑目标测试模块文件（单文件属聚焦测试而非全量），并核对 `Ran N` 且 N > 0。

### 1.2 GREEN：最小实现

- 只改 `plan.md` `File Boundaries` 中该任务允许的文件；只实现该条说明书与 `contracts/` 约定的逻辑。
- 注释用中文；新增共享逻辑只写一处；不修改「禁止改动清单」与 `plan.md` `Forbidden files`。

### 1.3 聚焦回归与行数门禁自检

1. 运行该任务的「聚焦测试 + 直接相邻回归」（每个任务在 `tasks.md` 中已列出具体命令）。
2. 检查行数门禁（PowerShell 只读命令）：

```powershell
@(
  'webui/runners/recrawl_task.py',
  'webui/results_api.py',
  'webui/pipeline_jobs_api.py',
  'webui/src/views/DiscoveryView.vue',
  'webui/src/components/ResultHistoryDrawer.vue',
  'webui/src/components/DynamicIsland.vue',
  'webui/src/App.vue'
) | ForEach-Object { "{0,5}  {1}" -f (Get-Content -LiteralPath $_ -Encoding UTF8).Count, $_ }
```

对照上限：`recrawl_task.py` ≤810；`results_api.py` ≤654（目标 ≤600）；`pipeline_jobs_api.py` ≤681；`DiscoveryView.vue` ≤1199；`ResultHistoryDrawer.vue` ≤1159；`DynamicIsland.vue` ≤1051；`App.vue` ≤943。超限先下沉/精简到门禁内再汇报。

### 1.4 类型检查与逐条汇报

- 涉及 TS 类型签名改动（T001、T004、T010、T013、T015–T017 等）的任务，额外在 `webui/` 运行一次 `npx vue-tsc --noEmit`（若项目 `build` 内联了 `vue-tsc`，也可按 `package.json` 脚本中的类型检查命令单独跑，不必做生产打包），确保跨文件类型对齐，避免把类型错误攒到最后。
- 向用户汇报本条：修复编号（与任务号）、修改文件列表（含新增测试）、RED 证据摘要、聚焦与相邻测试命令及通过数、行数自检结果、剩余风险/未测边界。**未获用户下一步节奏许可时不擅自跨批狂奔；严格遵守用户对「逐条/逐批停下确认」的要求。**

## 2. 各用户故事阶段独立验收点（可整组跑对应聚焦测试）

| 故事 | 建议一次性运行的聚焦测试范围（前端在 `webui/` 下用 `npm test -- <files>` 或 `Push-Location webui` 包裹执行；后端用 `uv run python -m unittest <modules>`） |
|---|---|
| US1（T001–T002） | 后端：`uv run python -m unittest tests.test_result_export tests.test_b096_flow_api tests.webui_app.test_webui_app_taskrun`；前端：`discovery.spec.ts`、`useDiscoveryState.spec.ts`、`useDiscoveryResults.spec.ts`、`JobWorkspace.spec.ts` |
| US2（T003–T009） | 后端：`uv run python -m unittest tests.test_recrawl_task tests.test_b096_flow_api tests.test_b096_flow_store tests.test_flow_result_summary tests.test_result_rounds tests.test_scrape_only_store tests.test_scrape_only tests.test_b096_flow_history`；前端：`useDiscoveryResults.spec.ts`、`useDiscoveryState.spec.ts`、`useDiscoveryTasks.spec.ts`、`DiscoveryView.spec.ts`、`DiscoveryScrapeOnly.spec.ts`、`discoveryResultSource.spec.ts` |
| US3（T010–T011） | 前端：`useDiscoveryResults.spec.ts`、`useDiscoveryTasks.spec.ts`、`useDiscoveryExecution.spec.ts`、`useDiscoveryFlowCoordinator.spec.ts`、`useDiscoveryParallelFlow.spec.ts`、`DiscoveryHistoryMode.spec.ts` |
| US4（T012–T014） | 前端：`useDiscoveryState.spec.ts`、`useIslandNotices.spec.ts`、`useDiscoveryIslandBridge.spec.ts`、`App.spec.ts`、`DynamicIsland.spec.ts`、`useDiscoveryFlowCoordinator.spec.ts` |
| US5（T015–T017） | 前端：`useIslandNotices.spec.ts`、`useIslandCarousel.spec.ts`、`App.spec.ts`、`DynamicIsland.spec.ts`、`IslandNoticePanel.spec.ts` |
| US6（T018–T020） | 前端：`DynamicIsland.spec.ts`、`useIslandNotices.spec.ts`、`IslandNoticePanel.spec.ts`、`useIslandCarousel.spec.ts`、`discovery.spec.ts` |
| US7（T021） | 后端：`uv run python -m unittest tests.test_result_feedback_backfill tests.test_result_history tests.test_b096_flow_api tests.webui_app.test_webui_app_taskrun`；前端：`useDiscoveryResults.spec.ts`、`DiscoveryView.spec.ts`、`DiscoveryHistoryMode.spec.ts` |
| US8（T022，独立末批） | 前端：灵动岛全部相关 spec（`DynamicIsland.spec.ts`、`IslandNoticePanel.spec.ts`、`App.spec.ts`、`useIslandNotices.spec.ts`、`useIslandCarousel.spec.ts`、`useDiscoveryIslandBridge.spec.ts`）及本特性新增结构检查 |

## 3. 全交付链收敛后的唯一一次全量门禁（T023–T026）

**前置**：T001–T022 全部完成、聚焦回归全绿、行数门禁与类型检查全部通过。

1. **后端全量（只跑一次）**：
   ```powershell
   $log = Join-Path $env:TEMP "cs049-final-backend-full.log"
   uv run python -m unittest discover -s tests *> $log
   Get-Content $log -Tail 60
   ```
   - 若全量失败：保存失败清单，只重跑失败用例及直接受影响回归进行聚焦修复；**没有相关代码/测试改动严禁重跑全量**；修复后聚焦通过并收敛后才允许再跑一次全量确认。
   - 若唯一失败是未提交/未跟踪新文件卫生门禁：先检查是否还有未 `git add` 的新增测试/模块文件（**暂存不等于 commit**，只执行 `git add` 具体新文件路径前仍须核对用户是否允许暂存代码；若用户禁止任何 `git add` 代码文件，则如实报告卫生门禁因「未跟踪文件未提交」失败、产品测试 0 失败，不得擅自 commit 绕过）。
2. **前端全量测试**（在 `webui/`）：
   ```powershell
   $log = Join-Path $env:TEMP "cs049-final-frontend-test.log"
   npm test *> $log
   Get-Content $log -Tail 40
   ```
3. **前端生产构建（含类型检查）**（在 `webui/`）：
   ```powershell
   $log = Join-Path $env:TEMP "cs049-final-build.log"
   npm run build *> $log
   Get-Content $log -Tail 40
   ```
4. **仓库卫生与状态核对**：
   ```powershell
   uv run python -m unittest tests.test_repo_hygiene
   git diff --check
   git status --short
   ```
   - 确认无根目录 `.log`、临时 `.py`、数据库文件，无禁改文件（`ParallelPlatformProgress.vue`、`flow_service.py`、`app.py`、`store.py` 等）出现在改动列表中。
   - `webui/dist` 构建产物已被 `.gitignore` 忽略，属正常本地构建输出，不执行提交。

## 4. 本特性明确不执行的验证/操作

- 不执行 `git commit`、`git push`、打 tag、发布 Release、打包 EXE/DMG（除非用户另行明确授权）。
- 不重启用户本地正在运行的 Flask / Vite / 桌面服务（用户未授权重启；如用户要求重启验证，严格走 AGENTS 五步重启纪律：查端口 PID → 杀旧进程 → 启新服务 → 查端口确认新 PID → 浏览器/curl 验证）。
- 不改正式数据库 `~/.career-scout/webui/webui.db`，不做正式历史删除或补写。
- 不把 `tests/test_e2e_smoke.py` 声称为真实浏览器/真实账号端到端验收；如用户要求真实端到端验收，通过项目对外入口在已就绪真实环境执行，登录态不可用或遇风控/验证码时立即停止并如实记录跳过项。
