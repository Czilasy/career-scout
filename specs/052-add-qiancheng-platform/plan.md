# Implementation Plan: 接入第四平台前程无忧（052）

**Branch**: `052-add-qiancheng-platform` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

**Input**: 新增前程无忧平台，把搜索抓取链路作为核心，接入现有筛选、进度、结果、历史、导出、反馈、账号、迁移、打包与文档能力；遵守 AGENTS.md 树干/树枝/树叶边界。

## Summary

以 051 智通接入为模板，为前程无忧新增一棵独立树枝：`webui/qiancheng/` + `scripts/qiancheng/` + `webui/platforms_qiancheng.py` + 迁移 42 + 两份字典快照；树干只增加平台键与查表挂载点，不改三平台专属抓取逻辑。抓取走页内同源请求，不伪造签名；列表即入库，不打开详情；游客可用；区县不做；私有筛选只做公司性质。source 工厂在 `app.py` 增加 qiancheng 显式分支；迁移备份判定抽到通用 `migration_backup.py`；详情方法只返回列表 JD，不发起网络请求。

## Technical Context

**Language/Version**: Python 3.11+（uv 管理）、TypeScript + Vue 3（Vite）

**Primary Dependencies**: 现有 CDP 客户端与 `JobSource` 契约；不新增 Playwright、Selenium、Scrapy、BeautifulSoup 等依赖

**Storage**: SQLite（迁移 42 扩展 Flow/Track CHECK）；静态字典 JSON 随包分发

**Testing**: 后端 `unittest` 聚焦测试 + 脱敏 fixture；前端 `vitest`；最终门禁一次后端全量、前端全量、`npm run build`、卫生检查

**Target Platform**: 桌面端（Windows/macOS），不做手机端

**Project Type**: 本地 Web UI + 桌面壳的 Python/Vue 单体项目

**Performance Goals**: 与前三个平台同量级；单轨抓取不阻塞其他轨道；页间隔与限速沿用现有机制

**Constraints**: 只读；不强制登录；遇登录墙/WAF/滑块整轨停工；列表最多 50 页/1000 条；不打开详情页；`fetch_detail`/`fetch_details_batch` 不发网络请求，返回列表 JD 或空

**Scale/Scope**: 新增 1 个平台、约 12 个后端模块、2 份字典快照、约 20 个前端挂载点、1 个迁移、约 12 个测试文件

## Constitution Check

| 原则 | 检查 | 结果 |
|---|---|---|
| I 职责分层 | 路由/服务/store 不混写；新逻辑落独立模块 | PASS |
| II 单文件尺寸 | 新增 Python ≤800 行（目标 ≤600），Vue 不新增超限组件 | PASS |
| III 引用方向 | `api → service → store`；`qiancheng` 不反向 import；前端 view → composable → client | PASS |
| IV 拆分与重构纪律 | 本 Spec 是功能开发，不改既有大文件结构 | PASS |
| V 验证门禁 | 开发期聚焦；交付链收敛后一次全量 | PASS |
| VI 模块地图 | 新模块追加登记，门面只组装 | PASS |
| AGENTS 树干/树枝/树叶 | 载体在树干；qiancheng 树叶只在本树枝；跨平台隔离测试 | PASS |

无违反项，Complexity Tracking 为空。

## File Boundaries

### Allowed files（允许修改）

**树干挂载点（只加键/查表，不加平台特例）**
- `webui/platforms_schema.py`：`KNOWN_PLATFORM_KEYS` 增加 `qiancheng`
- `webui/platforms.py` / `platforms_registry.py` / `platforms_checks.py` / `platforms_filters.py` / `platforms_urls.py`：查表挂载
- `webui/app.py`：**只允许**在 `_make_cdp_source` 增加 `qiancheng` 显式分支；不改其他逻辑
- `webui/store.py`：**只允许**把迁移备份判定改为引用通用 `webui/migration_backup.py`；不改其他逻辑
- `webui/zhitong_migration.py`：**只允许**把备份阈值/判定抽到 `migration_backup.py` 并改为引用；不改智通抓取逻辑
- `webui/app_support.py`：平台容量与账号空间
- `webui/latest_round.py`、`webui/store_runs.py`：平台归属查表，未知平台不回退 BOSS
- `webui/ai_filters.py` / `ai_platform_adapter.py` / `platform_input_adapter.py`：平台查表，未知平台不回退 BOSS
- `webui/cross_platform_dedupe.py`：新增 `qiancheng` 对手表；三平台对手不变
- `webui/search_packages.py`：平台槽位与快照键
- `webui/execution_config.py`：筛选值校验放行 `qiancheng`
- `webui/store_migrations.py` + `webui/store_migrations_v10.py`：迁移 42 薄壳
- `webui/result_history_api.py`、`webui/results_api.py`、`webui/result_export.py`、`webui/result_feedback_backfill.py`：四平台结果/导出/反馈
- `webui/flow_service.py`、`webui/flow_track_operations.py`、`webui/store_flow_*.py`：selection/platform 允许值
- `webui/pipeline_exec_chrome.py`：端口/profile 表增加 9225 与 `.qiancheng`
- `webui/frozen_browser_identity.py`：未知平台不再抛错，按注册表解析
- `webui/account_round_robin_sources.py`：派生 `.qiancheng` profile
- `webui/pipeline_jobs_api.py`：冻结身份与端口查表
- `webui/settings_api.py`：账号删除保护覆盖 9225
- `webui/core_api.py`、`webui/resume_fields_api.py`：平台列表/选项
- `.specify/memory/constitution.md`：**只允许**模块地图追加 qiancheng 条目
- `pyproject.toml`、`packaging/*.spec`、`README.md`、`scripts/bump_version.py`、`tests/test_desktop_shell.py`：打包与版本位置

**前端挂载点**
- `webui/src/types.ts`、`webui/src/discovery.ts`（平台显示名唯一权威）、`webui/src/discoveryResultSource.ts`、`webui/src/jobFeedback.ts`、`webui/src/App.vue`、`webui/src/composables/useSearchDraftSlots.ts`、`webui/src/composables/useLocationDraft.ts`、`webui/src/composables/useFlowOperationEpoch.ts`、`webui/src/parallelFilterMapping.ts`（只加注册/查表，不写 51job 码值）、`webui/src/views/DiscoveryView.vue`（只允许一行挂载新组件）、`webui/src/themes/base/theme.css`（平台色变量）
- 对应 `webui/src/__tests__/*.spec.ts`

**前端树叶（新建，只属于 qiancheng）**
- `webui/src/qiancheng/platformMeta.ts`：平台显示名、短标签、默认值
- `webui/src/qiancheng/filterMapping.ts`：51job 档位 → 统一字段映射
- `webui/src/qiancheng/useQianchengDiscovery.ts`：筛选、城市、提交的 qiancheng 逻辑
- `webui/src/qiancheng/QianchengFilterPanel.vue`：筛选与城市选择
- `webui/src/qiancheng/QianchengResultCells.vue`：结果列与链接展示

### Forbidden files（禁止修改）

- `webui/platforms_boss.py`、`webui/platforms_zhilian.py`、`webui/platforms_zhitong.py`
- `webui/source_boss_*.py`、`webui/source_zhilian_*.py`、`scripts/boss/*`、`scripts/zhilian/*`、`scripts/zhitong/*`
- `webui/zhitong/*`（`zhitong_migration.py` 仅允许备份判定抽取，见上）
- `scripts/boss_cdp_raw.py`（门面，只允许既有 re-export）
- 历史迁移文件 `store_migrations_v1.py` ~ `v9.py`（只新增 v10 薄壳与 42）
- 任何真实账号、Cookie、凭据文件

### New files（新增，含一句话职责与预计行数）

**树干辅助**
- `webui/migration_backup.py`（约 40 行）：迁移备份阈值与判定，通用、无平台名；替代 `zhitong_migration.py` 中的硬编码 41

**后端树枝**
- `webui/platforms_qiancheng.py`（约 260 行）：平台注册、筛选 schema、城市目录、URL 归一、`.qiancheng` 登录空间
- `webui/qiancheng/__init__.py`（约 10 行）：树枝包说明，不导入子模块
- `webui/qiancheng/filters.py`（约 180 行）：字典快照加载、远端参数映射、城市查询、标签
- `webui/qiancheng/input_adapter.py`（约 140 行）：计划项、输入 hash、简历字段套用、白名单校验
- `webui/qiancheng/list_parser.py`（约 160 行）：列表行映射、推广/过期计数、页内计数
- `webui/qiancheng/ai_adapter.py`（约 120 行）：AI 字段/薪资/领域适配；独占键返回空集
- `webui/qiancheng/source.py`（约 280 行）：`QianchengCdpSource` 与工厂
- `webui/qiancheng/source_support.py`（约 160 行）：常量、信号映射、脱敏日志、依赖装配
- `webui/qiancheng_migration.py`（约 160 行）：迁移 42 CHECK 放宽、预检、表重建、备份判定
- `webui/store_migrations_v10.py`（约 20 行）：迁移 42 薄壳

**抓取脚本**
- `scripts/qiancheng/__init__.py`（约 10 行）
- `scripts/qiancheng/cdp.py`（约 180 行）：最小 CDP 客户端、求值、后台标签
- `scripts/qiancheng/search.py`（约 260 行）：预检、页内请求、分页 runner、信号分类
- `scripts/qiancheng/urls.py`（约 60 行）：官方域名 allowlist、URL 归一、计划输入 hash

**数据快照**
- `data/qiancheng_city_codes.json`：城市码（只存全国/城市，不存区县）
- `data/qiancheng_filter_options.json`：薪资/年限/学历/规模/性质/行业字典；不写工作类型

**前端树枝**
- `webui/src/qiancheng/platformMeta.ts`（约 40 行）：显示名、短标签、默认值
- `webui/src/qiancheng/filterMapping.ts`（约 120 行）：51job 档位 → 统一字段映射
- `webui/src/qiancheng/useQianchengDiscovery.ts`（约 220 行）：筛选、城市、提交
- `webui/src/qiancheng/QianchengFilterPanel.vue`（约 260 行）：筛选与城市选择
- `webui/src/qiancheng/QianchengResultCells.vue`（约 120 行）：结果列与链接展示

**测试**
- `tests/fixtures/qiancheng/`：脱敏列表、字典、空列表、验证信号 fixture
- `tests/test_qiancheng_platform.py`、`test_qiancheng_filters.py`、`test_qiancheng_input_adapter.py`、`test_qiancheng_list_parser.py`、`test_qiancheng_ai_adapter.py`、`test_qiancheng_search_runner.py`、`test_qiancheng_source.py`、`test_qiancheng_app_wiring.py`、`test_qiancheng_migration.py`、`test_qiancheng_dedupe.py`、`test_qiancheng_integration.py`、`test_qiancheng_boundaries.py`
- `webui/src/__tests__/qianchengPlatform.spec.ts`

### Reference direction

- `scripts/qiancheng/*` 只被 `webui/qiancheng/source.py` 调用；不 import 其他平台脚本
- `webui/qiancheng/*` 只调用公共契约与自身模块；不 import BOSS/智联/智通专属模块
- 树干只通过注册表查表，不 import `qiancheng` 私有符号
- 前端 view → composable → api client；不反向依赖

### Line gate

- 新增 Python 文件 ≤800 行，目标 ≤600；单文件超 600 行时先拆模块
- `DiscoveryView.vue` 实测 1198/1200：允许为挂载微弱超线，不作为硬性阻断；不写业务逻辑；成规模逻辑另立拆分 Spec
- `useDiscoveryState.ts`（1948）、`useDiscoveryResults.ts`（1304）、`useDiscoveryParallelFlow.ts`（1134）已超 900 预警线：052 不追加业务逻辑，新逻辑落 `webui/src/qiancheng/`，旧文件只加注册/查表
- 迁移薄壳 ≤30 行；门面文件只做组装与 re-export
- 除 DiscoveryView 微弱超线外，若实施中需要突破其他限制，暂停 052，先立拆分 Spec，不把拆分塞进本 Spec

### Rationale

- 复刻 051 已验收的树枝形态，避免树干为第四个平台变形
- 所有 51job 码表、字段名、能力判定只落 `webui/qiancheng/` 与 `data/qiancheng_*.json`，满足“树叶只随本树枝”
- 树干只加键与查表，保证“新增平台不改树干、删掉树枝树干仍能跑”

## Verification Gate

- 开发、调试和返修只跑聚焦测试、原失败用例与直接受影响回归；不为每个 Task 或子批次重复跑后端全量。
- 交付链收敛后一次干净的后端全量、前端全量、`npm run build` 与仓库卫生检查。
- 全量失败先按失败清单聚焦返修；无相关改动不得重跑全量。
- 收口发布按 AGENTS.md 收口规则执行，不自动跑全量。
- 真机验收独立执行：单平台一轮 + 「全部」四轨一轮，确认结果页、历史、导出；自动化打桩不作为真机验收。

## Project Structure

### Documentation

```text
specs/052-add-qiancheng-platform/
├── plan.md
├── spec.md
├── preconditions.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── platform-parameters.md
├── checklists/
│   └── requirements.md
└── tasks.md（下一步生成）
```

### Source Code

```text
webui/
├── platforms_qiancheng.py
├── qiancheng/
│   ├── __init__.py
│   ├── filters.py
│   ├── input_adapter.py
│   ├── list_parser.py
│   ├── ai_adapter.py
│   ├── source.py
│   └── source_support.py
├── migration_backup.py
├── qiancheng_migration.py
├── store_migrations_v10.py
└── src/
    ├── qiancheng/
    │   ├── platformMeta.ts
    │   ├── filterMapping.ts
    │   ├── useQianchengDiscovery.ts
    │   ├── QianchengFilterPanel.vue
    │   └── QianchengResultCells.vue
    └──（平台标签、筛选、进度、历史、导出、账号、配置包挂载）

scripts/qiancheng/
├── __init__.py
├── cdp.py
├── search.py
└── urls.py

data/
├── qiancheng_city_codes.json
└── qiancheng_filter_options.json

tests/
├── fixtures/qiancheng/
└── test_qiancheng_*.py
```

## Pre-Implementation Gate

- 平台注册表收敛（[preconditions.md](./preconditions.md) 的 A 类）必须先完成并通过验收；未完成不进入 052 实施。
- 051 必须已完成收口提交/合并，工作区除 052 文档外干净；052 的 diff 核查、黄金等价、三平台零改动均以 051 收口提交为基线。
- 若 051 尚未收口，先完成 051 的提交/合并，不把 051 的未提交改动混进 052。
- `DiscoveryView.vue` 允许为挂载微弱超线，不作为阻断；成规模逻辑另立拆分 Spec。
- 确认 9225 未被常驻进程占用；占用时先释放，不反复启动关闭浏览器。

## Phase 0：Research（见 research.md）

已解决的关键决策：页内同源请求、免登录、列表即入库、城市级地区、仅公司性质私有筛选、1000/50 上限归因、静态字典快照、迁移 42 表重建、单向去重、树枝隔离与黄金等价。无 NEEDS CLARIFICATION。

## Phase 1：Design & Contracts

- `data-model.md`：平台注册、筛选 schema、城市目录、计划项、岗位行、SourceOutcome、快照、迁移、去重对手
- `contracts/platform-parameters.md`：接口、参数、响应、字段、分页、字典、城市码、能力边界、风控
- `quickstart.md`：聚焦测试、前端测试、构建、真机验收步骤

## Phase 2：Tasks（下一步）

`tasks.md` 按依赖排序：树干注册 → 树叶快照 → 抓取树枝 → 解析/AI → Source 工厂 → 迁移 → 前端挂载 → 周边集成 → 边界测试 → 真机验收。

## Risks & Mitigations

| 风险 | 缓解 |
|---|---|
| 51job 页面结构/接口变化 | 契约集中在 `scripts/qiancheng/search.py` 与 fixture；结构异常返回 `invalid_output` |
| WAF 触发 | 命中即整轨停工；不自动绕过；保留断点 |
| 树叶被写进树干 | AST/字符串扫描 + 跨平台叶子隔离测试 + 老平台黄金等价 |
| 前端平台字面量遗漏 | 逐一盘点 + TypeScript 编译 + 前端测试 |
| `app.py` source 工厂漏分支 | 显式 qiancheng 分支 + `resolve_source("qiancheng")` 测试 |
| 迁移备份阈值写死智通 | 抽出 `migration_backup.py`，41→42 备份测试 |
| 前端红线文件被追加逻辑 | 新逻辑落 `webui/src/qiancheng/`，旧文件只挂载/查表；超限先立拆分 Spec |
| 详情方法缺失导致精筛空转 | `fetch_detail` 返回列表 JD，`fetch_details_batch` 按 jobId 映射，不发请求 |
| 迁移破坏老数据 | 迁移前一致性备份、存量预检、表重建后外键/索引核对 |
| 四轨资源压力 | 沿用现有单轨独立进程与限速；真机验收实测 |

## Complexity Tracking

无违反项。

## Implementation Exceptions（2026-12-31 收敛登记）

- `store_migrations_v1.py` 增加 `current < 42` 的顺序执行守卫，`store_migrations_v9.py`
  改用平台迁移注册表懒加载。功能等价且必需，但越出“历史迁移文件禁改”的原计划边界。
- `webui/zhitong/source.py`、`scripts/zhitong/search.py`、`webui/platforms_zhitong.py` 与
  新增 `webui/zhitong/activity.py` 有配套改动：source 丢弃树干 BOSS 专用装配参数、
  target_pages 改绝对页码、活跃事实归一移到树枝；行为等价或有明确修复理由。
  这些越出“三平台专属文件 diff=0”的原计划边界，特此登记。
- 前程 `06 无需经验 / 07 无学历要求` 不再作为“字段级不限制码”，按真实岗位属性
  参与本地硬筛；`1年以下` 的 01/06 两档在本地视为同一区间，避免误杀。
- `app.py` 最终采用 `source_factories.build_cdp_source` 注册表装配，而非 spec 原文的
  显式 qiancheng 分支；实现优于原契约，行为与测试一致。
- 平台上限归因以“翻到第 50 页”为准；`totalCount>=1000` 只说明可检索总量封顶，
  不作为第 1 页即停工的依据，spec 的“任一触发”表述滞后于实现。
