# Implementation Plan: 接入第五平台猎聘（054）

**Branch**: `054-add-liepin-platform` | **Date**: 2027-01-02 | **Spec**: [spec.md](./spec.md)

**Input**: 新增猎聘平台，把其搜索抓取链路作为核心，接入现有筛选、进度、结果、历史、导出、反馈、账号、迁移、打包与文档能力；遵守 AGENTS.md 树干/树枝/树叶边界。

**实施状态**: 已完成收口（2027-01-02）——前置 B1–B5 已完成；T001–T070 已实施（版本 1.12.0），交叉审查问题已修复并通过聚焦回归；单平台真机一轮记录见 [e2e-evidence.md](./e2e-evidence.md)，「全部」五轨同轨真机测试经用户 2027-01-02 明确授权跳过，T072 最终门禁已完成。

## Summary

以 052 前程无忧接入为模板，为猎聘新增一棵独立树枝：`webui/liepin/` + `scripts/liepin/` + `webui/platforms_liepin.py` + 迁移 43 + 两份字典快照；树干只增加唯一注册点（`webui/platform_specs.py`、`webui/src/platformRegistry.ts`）与 052 已验证的窄挂载载体，不改四平台专属抓取/筛选逻辑。

关键差异（相对 052）：
- 登录策略不同：猎聘真机核实与真机验收必须在用户本人已登录的专用浏览器窗口中完成；运行遇登录墙/验证码/风控整轨停工，不绕过。
- 列表卡片不含 JD：详情在独立后台标签直接以 URL 新建读取，读完关闭；两类详情模板的 DOM 必须先真机核实。
- 平台事实已于 2027-01-02 登录态真机核实（证据见 `tests/fixtures/liepin/`）；仍须先完成 [preconditions.md](./preconditions.md) B5（用户确认树干窄挂载例外并授权实施）才进入 T001，未授权不进入具体实施。

## Technical Context

**Language/Version**: Python 3.11+（uv 管理）、TypeScript + Vue 3（Vite）

**Primary Dependencies**: 现有 CDP 客户端与 `JobSource` 契约；不新增 Playwright、Selenium、Scrapy、BeautifulSoup 等依赖

**Storage**: SQLite（迁移 43 扩展 Flow/Track CHECK）；静态字典 JSON 随包分发

**Testing**: 后端 `unittest` 聚焦测试 + 脱敏 fixture；前端 `vitest`；最终门禁一次后端全量、前端全量、`npm run build`、卫生检查

**Target Platform**: 桌面端（Windows/macOS），不做手机端

**Project Type**: 本地 Web UI + 桌面壳的 Python/Vue 单体项目

**Performance Goals**: 与前四平台同量级；单轨抓取不阻塞其他轨道；页间隔沿用现有机制（默认 ≥1.2s，可配置更保守）

**Constraints**: 只读；真机核实/验收必须登录态；遇登录墙/验证码/风控整轨停工；分页按登录态核实契约（`currentPage` 0 基、`pageSize=40`、以 `pagination.totalPage` 截断且禁止越界页、`hasNext` 不可用）；`salaryCode` 首版不下发（本地硬筛）、`company_nature`/`jobKind` 不进入 schema；详情后台标签直开读取（当前岗位字段作用域 `.job-apply-container`，JD 选择器 `.job-intro-container [data-selector="job-intro-content"]`），不脚本二次跳转；不绕过、不伪造正文

**Scale/Scope**: 新增 1 个平台、约 11 个后端模块 + 5 个抓取脚本模块、2 份字典快照、1 个迁移、约 18 个测试文件、2 个前端树枝文件

## Constitution Check

| 原则 | 检查 | 结果 |
|---|---|---|
| I 职责分层 | 路由/服务/store 不混写；新逻辑落独立模块 | PASS |
| II 单文件尺寸 | 新增 Python ≤800 行（目标 ≤600），Vue 不新增超限组件 | PASS |
| III 引用方向 | `api → service → store`；`liepin` 不反向 import；前端 view → composable → client | PASS |
| IV 拆分与重构纪律 | 本 Spec 是功能开发，不改既有大文件结构 | PASS |
| V 验证门禁 | 开发期聚焦；交付链收敛后一次全量 | PASS |
| VI 模块地图 | 新模块追加登记，门面只组装 | PASS |
| AGENTS 树干/树枝/树叶 | 载体在树干；liepin 树叶只在本树枝；跨平台隔离测试；未完成树叶清单不实现 | PASS（待 Phase 0 补树叶清单） |

无违反项，Complexity Tracking 为空。

## File Boundaries

### Allowed files（允许修改）

**唯一注册点（只加注册项/查表，不加平台特例）**
- `webui/platform_specs.py`：`PLATFORM_SPECS` 追加 `liepin` 项（key/显示名/端口 9226/profile `.liepin`/registration_module/工厂路径/迁移模块与版本 43/去重对手/exclusive_keys）
- `webui/src/platformRegistry.ts`：`PLATFORM_KEYS`、`PLATFORM_BADGE_STYLES`、`PLATFORM_LABELS`、`PLATFORM_SHORT_LABELS`、`PLATFORM_FILTER_BRANCHES`、`PLATFORM_URL_NORMALIZERS` 追加 `liepin` 项

**052 已验证的窄挂载载体（沿用既有扩展点，不加平台分支逻辑）**
- `webui/platforms.py`：追加 `platforms_liepin` 的 try-import/re-export（兼容门面；树枝缺失可启动）
- `webui/store_migrations.py`：接入 `StoreMigrationsV11Mixin`
- `webui/store_migrations_v1.py`：`_migrate` 追加 `current < 43` 的顺序守卫（仅追加 43 分支，不改历史版本分支）
- `webui/src/themes/base/theme.css`：追加猎聘平台 token 与 `ai-insight`/`jd-content` 对应变量（只追加，不改老平台）
- `webui/src/themes/kaleido/theme.css`：追加猎聘 accent token（只追加）
- `.specify/memory/constitution.md`：模块地图追加 liepin 条目（追加式）
- `pyproject.toml`、`packaging/career_scout.spec`、`packaging/career_scout_macos.spec`：数据文件与 hiddenimports
- `README.md`、`CHANGELOG.md`、版本位置（按 `scripts/bump_version.py` 规则）
- 既有测试中硬编码四平台名单的断言（按实际失败清单同步扩为五平台，只同步期望、不放松断言）：`tests/test_platforms.py`、`tests/test_architecture_boundaries.py`、`tests/test_qiancheng_app_wiring.py`、`tests/test_qiancheng_boundaries.py`、`tests/test_qiancheng_e2e.py`、`tests/test_qiancheng_integration.py`、`tests/test_qiancheng_migration.py`、`tests/test_zhitong_app_wiring.py`、`tests/test_zhitong_dedupe.py`、`tests/test_b096_flow_*.py`、`tests/test_flow_*.py`、`tests/test_047_history_lifecycle.py`、`tests/test_latest_round.py`、`tests/test_migration_backup.py`、`tests/test_perf_history_summary.py`、`tests/webui_store/test_store_migrations.py`、`tests/webui_store/test_store_domains.py` 等；前端 `webui/src/__tests__/platformCoverage.spec.ts`、`platformVisualCoverage.spec.ts`、`types.spec.ts`、`parallelFilterMapping.spec.ts`、`zhitongPlatform.spec.ts` 等实际受影响的硬编码断言
- `tests/coverage_manifests/baselines.py`：按 053 平台覆盖矩阵同步 `TRUNK_PLATFORM_TOKENS`、`NEW_PLATFORM_TOKENS`、`TRUNK_PRIVATE_CODE_TOKENS`、`TRUNK_RATCHET_EXCLUDED_FILES`、模块行数/引用计数等基线（只随真实新增同步，不放松规则）
- `tests/tiers.py`：登记新增 `tests.test_liepin_*` 的分层归属与依赖标签
- `tests/test_platform_coverage_matrix.py`：只读验证（不修改测试语义）；新平台注册后自动纳入 15 维矩阵，必须全阻断项通过

> 若实施中发现必须修改上述范围之外的树干文件（新增平台特例或改公共 schema），先暂停、说明理由并获用户确认；不得擅自扩大。

### Forbidden files（禁止修改）

- `webui/platforms_boss.py`、`webui/platforms_zhilian.py`、`webui/platforms_zhitong.py`、`webui/platforms_qiancheng.py`
- `webui/source_boss_*.py`、`webui/source_zhilian_*.py`、`webui/zhitong/*`、`webui/qiancheng/*`
- `scripts/boss/*`、`scripts/zhilian/*`、`scripts/zhitong/*`、`scripts/qiancheng/*`
- 历史迁移文件 `store_migrations_v1.py` 的既有版本分支（只追加 43 守卫）与 `v2~v10`
- `webui/zhitong_migration.py`、`webui/qiancheng_migration.py`、`webui/platform_migrations.py`、`webui/migration_backup.py`（老平台迁移与通用迁移机制只读复用，不改）
- `webui/results_api.py`、`webui/result_history_api.py`、`webui/pipeline_exec_chrome.py`、`webui/platforms_checks.py`、`webui/account_round_robin_sources.py`、`webui/frozen_browser_identity.py`、`webui/settings_api.py`、`webui/search_packages.py`、`webui/result_export.py`、`webui/result_feedback_backfill.py`、`webui/job_feedback_api.py`、`webui/flow_service.py`、`webui/pipeline_jobs_api.py`、`webui/store_runs.py` 等已由 052 收敛为注册表派生：**默认只读验证并补回归测试，不为猎聘修改**；若验证发现派生缺口，必须先暂停说明并按 `AGENTS.md:33` 获用户确认后才可例外修改
- 任何真实账号、Cookie、凭据文件；不得读取/保存/回显用户密码或 Cookie

### New files（新增，含职责与预计行数）

**后端树枝**
- `webui/platforms_liepin.py`（约 260 行）：平台注册、筛选 schema、城市目录、URL 归一、`.liepin` 登录空间
- `webui/liepin/__init__.py`（约 10 行）：树枝包说明，不导入子模块
- `webui/liepin/filters.py`（约 180 行）：字典快照加载、远端参数映射、城市查询、标签
- `webui/liepin/input_adapter.py`（约 150 行）：计划项、输入 hash、简历字段套用、白名单校验
- `webui/liepin/list_parser.py`（约 160 行）：列表卡片映射、重复/非法卡片计数、页内计数
- `webui/liepin/detail_parser.py`（约 160 行）：详情载荷 → JD 正文与标准字段，风控信号优先
- `webui/liepin/ai_adapter.py`（约 120 行）：AI 字段/薪资/行业适配；独占键返回空集
- `webui/liepin/source.py`（约 300 行）：`LiepinCdpSource` 与工厂，实现 JobSource
- `webui/liepin/source_support.py`（约 170 行）：常量、信号映射、脱敏日志、默认粗筛读取、登录态缓存
- `webui/liepin/migration.py`（约 160 行）：迁移 43 CHECK 放宽、预检、表重建、备份判定
- `webui/store_migrations_v11.py`（约 30 行）：迁移 43 平台无关薄壳，委托 `run_platform_migration(43, conn)`，树枝缺失不落版本

**抓取脚本**
- `scripts/liepin/__init__.py`（约 10 行）：脚本包说明
- `scripts/liepin/urls.py`（约 70 行）：官方域名 allowlist、两类职位 URL 归一、计划输入 hash
- `scripts/liepin/cdp.py`（约 200 行）：最小 CDP 客户端、直接以 URL 新建标签（`/json/new?url=`）、求值、后台详情标签管理
- `scripts/liepin/search.py`（约 280 行）：预检（登录墙/验证码/空白页/限流）、页内 fetch 构造与公开头、`currentPage` 分页 runner、`pagination.totalPage` 截断与越界页防护、平台上限归因、信号分类
- `scripts/liepin/detail.py`（约 160 行）：详情预检、后台标签读取、批量详情 runner

**数据快照**
- `data/liepin_city_codes.json`：城市码（只存全国/城市，不存区县；来源与核实日期）
- `data/liepin_filter_options.json`：薪资/经验/学历/规模/性质/融资阶段/发布时间/行业字典（字段名以核实结果为准；不写 `jobKind`）

**前端树枝**
- `webui/src/liepin/filterMapping.ts`（约 120 行）：统一条件映射、专属键与字段级不限制码（全部来自核实后的字典）
- `webui/src/liepin/url.ts`（约 60 行）：猎聘职位链接归一与平台识别

**测试**
- `tests/fixtures/liepin/`：脱敏列表、详情、空列表、平台上限、登录墙、验证码、风控、空白页、结构异常 fixture（全部来自登录态真机重采）
- `tests/test_liepin_platform.py`、`test_liepin_filters.py`、`test_liepin_urls.py`、`test_liepin_input_adapter.py`、`test_liepin_list_parser.py`、`test_liepin_detail_parser.py`、`test_liepin_ai_adapter.py`、`test_liepin_search_runner.py`、`test_liepin_detail_runner.py`、`test_liepin_source.py`、`test_liepin_app_wiring.py`、`test_liepin_migration.py`、`test_liepin_dedupe.py`、`test_liepin_parallel.py`、`test_liepin_packaging.py`、`test_liepin_integration.py`、`test_liepin_boundaries.py`
- `webui/src/__tests__/liepinFilterMapping.spec.ts`（必须导出 `LIEPIN_MAPPING`，供 053 平台覆盖矩阵校验标签合法性）、`webui/src/__tests__/liepinProgress.spec.ts`

### Reference direction

- `scripts/liepin/*` 只被 `webui/liepin/source.py` 调用；不 import 其他平台脚本
- `webui/liepin/*` 只调用公共契约与自身模块；不 import BOSS/智联/智通/前程无忧专属模块
- 树干只通过注册表查表，不 import `liepin` 私有符号
- 前端 view → composable → api client；不反向依赖

### Line gate

- 新增 Python 文件 ≤800 行，目标 ≤600；单文件超 600 行先拆模块
- Vue 不新增超限组件；新逻辑落 `webui/src/liepin/`，旧前端文件只做注册/查表挂载
- 迁移薄壳 ≤30 行；门面文件只做组装与 re-export
- 若实施中需要突破红线，暂停 054，先立拆分 Spec，不把拆分塞进本 Spec

### Rationale

- 复用 052 已验收的注册表与窄挂载方式，避免树干为第五个平台再次变形
- 猎聘所有码表、字段、能力判定与选择器只落 `webui/liepin/`、`scripts/liepin/`、`webui/platforms_liepin.py` 与 `data/liepin_*.json`
- 平台事实未登录态核实前不写实现，避免把前期游客态线索固化成错误契约

## Verification Gate

- 开发、调试和返修只跑聚焦测试、原失败用例与直接受影响回归；不为每个 Task 或子批次重复跑后端全量。
- 交付链收敛后一次干净的后端全量、前端全量、`npm run build` 与仓库卫生检查。
- 全量失败先按失败清单聚焦返修；无相关改动不得重跑全量。
- 收口发布按 AGENTS.md 收口规则执行，不自动跑全量。
- 真机验收独立执行：单平台一轮 +「全部」五轨一轮，必须在用户本人登录态；自动化打桩与全 mock 测试不作为真机验收。

## Pre-Implementation Gate

- [preconditions.md](./preconditions.md) 的 A 类（052 平台注册表脚手架复核）已通过；实施前再核对一次。
- **B 类状态（2027-01-02）**：
  1. B1 已完成：用户本人已登录专用窗口（`.chrome-profiles/liepin-verify`，CDP 9226），搜索页/接口/两类详情页可用；
  2. B2 已完成：登录态真机重采与脱敏证据已留存到 `tests/fixtures/liepin/`（`cond_init.json`、`city_codes.json`、`search_job_page_0.json`、`detail_enterprise.json`、`detail_headhunter.json`、`observed_filter_probe.json`）；
  3. B3 已完成：树叶清单、契约与数据模型已按实测更新（`salaryCode` 不下发、`company_nature`/`jobKind` 不纳入、越界页异常约束已写入）；
  4. **B5 未完成且为硬阻塞**：用户逐项确认本 Plan 列明的树干窄挂载例外（`AGENTS.md:33`：`webui/platforms.py` try-import、`webui/store_migrations.py`、`webui/store_migrations_v1.py` 追加 `<43` 守卫、主题 token CSS）并明确授权进入实施。
- B4 需求决策 12 条已冻结，真机核实新增的范围收窄（`salaryCode` 不下发、`company_nature`/`jobKind` 不纳入首版、分页动态 `totalPage`）已回填 Spec/Contract，2027-01-02 复核后无需再回 clarify。
- 工作区除 054 文档外干净（无实现代码）；若用户已授权实施，实施开始前再次检查 `git status`。
- 确认端口 9226 未被常驻进程占用；占用时先释放，不反复启动关闭浏览器。
- 若 B 类任一未满足：停在文档阶段，不进入 T001，不把任何实现或真机验收任务勾选为完成。

## Phase 0：Research（见 research.md）

已解决的关键决策（2027-01-02 登录态真机核实）：页内请求与公开头（跨子域 `credentials: include` 可用、`X-XSRF-TOKEN`/`X-Fscp-Bi-Stat` 非必需）、登录态前置与遇登录墙/验证停工、列表无 JD 需详情后台标签直读（`.job-apply-container` 作用域 + `.job-intro-container [data-selector="job-intro-content"]`）、分页以 `pagination.totalPage` 截断且禁止越界页、城市级地区（370 城市 + 全国 410）、官方字典 12 组码值、`salaryCode` 首版不下发（本地硬筛）、私有筛选只纳入 `finance_stage`/`publish_time`（`company_nature`/`jobKind` 不纳入首版）、静态字典快照、迁移 43 表重建、单向去重、树枝隔离与「不做虚假完成」。

登录态真机核实已完成并固化到 `tests/fixtures/liepin/`；**当前仅剩 B5（用户确认树干窄挂载例外并授权实施）未完成，阻塞 T001**。需求层无 `NEEDS CLARIFICATION`。

## Phase 1：Design & Contracts

- `contracts/platform-parameters.md`：已核实的接口、请求头、请求体、响应结构、分页与越界异常、详情选择器、官方字典（含完整码表）、城市表、筛选收窄实测、风控线索与登录/只读边界
- `data-model.md`：注册项、筛选 schema、城市目录、计划项、岗位行、SourceOutcome、快照、迁移 43、去重对手、状态流转、登录空间与详情读取契约
- `quickstart.md`：聚焦测试、前端测试、构建、真机验收步骤（登录前置）、回滚与验收对照

## Phase 2：Tasks（见 tasks.md）

`tasks.md` 按依赖排序：Phase 0 前置门禁（含未完成的 B 类阻塞任务）→ Setup → Foundational（注册/快照/迁移骨架）→ US1 单平台闭环 → US2 五轨并行 → US3 实时数据诚实 → US4 结果/历史/导出/周边 → US5 浏览器账号空间 → US6 平台配置包 → US7 老库升级 → US8 打包/文档/版本 → Polish 边界测试 → 真机验收 → 交付链门禁。

## Risks & Mitigations

| 风险 | 缓解 |
|---|---|
| 未登录就实现导致虚假完成 | Phase 0 B 类硬门禁：未登录/未补树叶清单前禁止 T001，Tasks 对应项保持未勾选 |
| 猎聘反调试（脚本跳转→about:blank） | 只用直接以目标 URL 新建标签（`/json/new?url=` 或等价方式）；about:blank 视为异常并提示重开 |
| 游客态/高频风控 | 真机核实与验收使用登录态且低频；信号命中即整轨停工；不绕过验证码 |
| 详情页两类模板不一致 | 先登录态真机核实两类 DOM，再用候选容器 + 正文标记切片兜底；失败如实记缺失 |
| 树叶被写进树干 | AST/字符串扫描 + 跨平台叶子隔离测试 + 老平台黄金等价 |
| 分页上限误判 | 登录态复核 `currentPage`/页大小/上限；`hasNext` 不用于终止判断；fixture 覆盖平台上限 |
| 前端平台字面量遗漏 | 覆盖矩阵 + TypeScript 编译 + 前端测试 |
| 迁移破坏老数据 | 迁移前一致性备份、存量预检、表重建后核对索引/外键 |
| 字典缺失导致假选项 | 快照缺失时平台 `enabled_for_new_tasks=false` |
| 公开测试/文档泄露凭据 | 不采集账号密码/Cookie 明文；fixture 脱敏；凭据只留在浏览器 |

## Complexity Tracking

无违反项。

## Project Structure

### Documentation

```text
specs/054-add-liepin-platform/
├── spec.md
├── preconditions.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── platform-parameters.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code（实施阶段目标，当前尚未创建）

```text
webui/
├── platforms_liepin.py
├── liepin/
│   ├── __init__.py
│   ├── filters.py
│   ├── input_adapter.py
│   ├── list_parser.py
│   ├── detail_parser.py
│   ├── ai_adapter.py
│   ├── source.py
│   ├── source_support.py
│   └── migration.py
├── store_migrations_v11.py
└── src/
    ├── liepin/
    │   ├── filterMapping.ts
    │   └── url.ts
    └──（平台注册表、主题 token、周边查表挂载）

scripts/liepin/
├── __init__.py
├── urls.py
├── cdp.py
├── search.py
└── detail.py

data/
├── liepin_city_codes.json
└── liepin_filter_options.json

tests/
├── fixtures/liepin/
└── test_liepin_*.py
```
