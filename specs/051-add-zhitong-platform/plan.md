# Implementation Plan: 接入第三平台智通直聘（051）

**Branch**: `051-add-zhitong-platform`（Spec Kit 标识名；**不自动执行 `git checkout -b` 或任何 Git 写操作**，分支/worktree 与 050 落盘方式由用户在编码前确认） | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/051-add-zhitong-platform/spec.md`（已冻结 FR-001~FR-048）

## Summary

在 Career Scout Preview 中新增第三个独立招聘平台「智通直聘」（平台键 `zhitong`，域名 `job5156.com`），进入「全部」模式后与 BOSS、智联三轨并行、各自进度卡、单轨控制与单轨异常隔离，并完整接通结果筛选、历史、导出、重抓、反馈、继续筛选、配置包/草稿与账号管理血管。

**技术路线**：
1. **独立树枝抓取链路**：在已登录智通的独立 Chrome 窗口（独立 `.zhitong` profile 目录 + 默认独立 CDP 端口 `9224`）内，用页内同源 `fetch` 调官方 JSON 列表接口 `GET /s/result`（`pn`/`pageSize=20`，不与首屏 10 条 SSR 混拼），强制登录态；详情通过后台标签打开归一化详情 URL，读 `input#pcDetail` 的 `data-state` 状态机与 `pre.pos-desc`。智通私有代码不 import 任何 BOSS/智联专属平台、source 或脚本模块，不引入 Playwright/BS4 等新依赖。
2. **筛选策略**：远端粗筛（`/s/result` 官方参数）+ 本地/AI 精筛把关。智通 `filter_schema` 为公共 6 键 + 智通私有 6 键（共 12 键），不含 BOSS `stage` 与智联 `company_nature`，复用现有 `validate_filter_values` 自动拒绝跨平台独占键，零改动 `platforms_filters.py`。远端粗筛参数在智通私有 `ZhitongCdpSource.fetch_list` 内由注入的 `coarse_filter_provider`（读取该 scrape run 的 `execution_params["auto_screen_fields"]` 或对应 track 的 `confirmed_filters_snapshot`）生成，绕过 `core.py` 对 `script_params.filters` 的 422 限制与超限 `pipeline_exec_search.py`。
3. **保守叶子过滤与信号熔断**：推广标记字段经 Phase 0 登录真实样本核实后冻结为私有常量（核实前不凭猜测误杀）；词根噪音过滤只在标题/职位类别/标签全不含核心词根（英文按单词边界）时剔除，拿不准一律放行。限速、超时、页/详情间隔、熔断（`SourceCircuitBreaker`）、空结果二次确认（`SourceOutcome.reported_empty`）全部使用项目自有体系。
4. **树干只做注册与查表**：通用主干改动全部落在白名单挂载点（平台键常量、输入适配器映射、source 组装查表、AI adapter 映射、活跃解析分支、显式单向跨平台去重表 `DEDUPE_PEER_PLATFORMS`、SQLite 041 表重建迁移链与升级前备份纯函数挂载），不写智通私有算法。BOSS/智联专属文件零改动，BOSS/智联跨平台去重输出 100% 不变（BOSS 只对智联、智联只对 BOSS），智通单向额外与 BOSS+智联去重。
5. **050 并行保护**：编码前置门禁要求 050 先落盘（提交）并经用户确认基线；对 `latest_round.py`、`useLatestRound.ts`、`result_history_api.py`、`DiscoveryView.vue`、`useDiscoveryResults.ts` 等 050 交叉文件仅做白名单限定的平台值最小追加，不改 050 算法行；`constitution.md` 仅在收敛阶段追加 051 模块地图行，保留全部 050 条目与规则文本。

---

## Technical Context

**Language/Version**: Python 3.11+（后端，`unittest` 体系）、TypeScript + Vue 3 `<script setup>`（前端，`webui/`）。

**Primary Dependencies**: 项目既有依赖——`websockets`/`websocket-client` 系既有 WebSocket 库（Phase 0 核对 `pyproject.toml` 与 `scripts/zhilian/cdp.py` 实际导入名后仅 import 第三方包本身，不 import 智联脚本）、`urllib`/`sqlite3` 标准库、Vue 3 / Pinia / Vue Router（前端既有栈）。**禁止新增 Playwright、Selenium、Scrapy、BeautifulSoup 等任何运行时依赖**；不改 `pyproject.toml` 依赖与版本字段，不碰 `package.json`/`package-lock.json`。

**Storage**:
- 既有 SQLite 数据库（`jobs`、`flows`、`flow_tracks` 等）：迁移版本从当前 **40** 升至 **41**（表重建放宽 `flows.selection` 与 `flow_tracks.platform` 的 CHECK 约束含 `'zhitong'`），升级前自动生成一致性 SQLite 备份与 manifest。
- 新增静态 JSON 快照：`data/zhitong_city_codes.json`（城市与区/县/镇码 + `url_city_en`）与 `data/zhitong_filter_options.json`（`degree2`/`comType`/`comScale`/`industryV2`/`jobNew` 等字典与 URL 档位映射）。

**Testing**:
- 后端 `unittest`：聚焦 `uv run python -m unittest tests.test_zhitong_... -v`；收敛后一次全量 `uv run python -m unittest discover -s tests`；卫生测试 `uv run python -m unittest tests.test_repo_hygiene`。
- 前端 Vitest（`webui/` 目录下）：聚焦 `npx vitest run <paths>`；收敛后一次 `npm test` 与 `npm run build`（含 `vue-tsc --noEmit && vite build`）。

**Target Platform**: Windows 10/11 桌面端（Flask 本地后端 + Vue 桌面/网页界面），打包形态为 PyInstaller 桌面端（Windows `career_scout.spec` 与 macOS `career_scout_macos.spec` 同步登记智通数据快照，保持跨平台打包配置一致）。

**Project Type**: 本地 Web 桌面混合应用（Python 后端 `webui/` + 采集脚本 `scripts/` + SQLite 存储 + Vue 3 前端 `webui/src/`）。

**Performance Goals**: 不劣化 BOSS/智联任何现有吞吐与调度；智通同平台内任务串行、与 BOSS/智联 lane 并行；分页与详情间隔复用项目自有 pacing 参数与可中断 `sleeper`，不采用外部脚本的 3~8s/每日 20 条上限。

**Constraints**:
- 树干/树枝硬边界：智通私有算法与解析全部内聚在 `webui/zhitong/`、`webui/platforms_zhitong.py`、`scripts/zhitong/` 与 `webui/zhitong_migration.py`；BOSS/智联专属文件 diff = 0。
- 跨平台单向去重（用户拍板选 A）：BOSS↔智联照旧互去重；智通额外跟 BOSS+智联去重；BOSS/智联绝不拿智通去重。
- 文件尺寸红线（宪法 II）：Python 业务文件 ≤800 行（目标 ≤600 预警线内）、Vue 组件 ≤1200 行（目标 ≤900 预警线）；超限存量文件不向其中追加新职责、新函数或净行数（`DiscoveryView.vue` 修改须净行数 ≤0）。
- 门面纪律：`webui/app.py`/`webui/store.py`/`webui/source.py` 只组装/re-export 不写私有逻辑；`webui/source.py` 本需求 0 改动。
- 测试 100% mock（禁真实 Chrome/账号/外网）；遵守卫生测试对 logger（`webui.logging_setup.get_logger`）、无静默 `except: pass`、无本地绝对路径/敏感串的要求。
- **平台参数独立（新增）**：BOSS/智联/智通三家的字段名、筛选码值、分页、URL、详情提取、登录空间、风控信号逐项归属平台，统一以 `contracts/platform-parameters.md` 为准；标 `[待实测]` 的项不得猜测或启用，禁止 `else` 回落。
- **严格只读边界（FR-024）**：智通接入只读取 `/s/result` 列表与官方详情页；严禁调用/模拟投递、官网收藏、联系招聘者、获取联系方式等写/隐私接口，严禁实现自动绕过验证码逻辑（遇验证码只报 `source_verification_required` 停工）。
- **历史迁移文件不改（FR-047）**：041 通过新增顺序迁移文件/模块扩展 CHECK，历史迁移文件 `store_migrations_v2.py`~`v8.py`（含 `v7.py`）0 改动；迁移前预检存量行合法，升级前强制一致性备份且备份失败中止。

**Scale/Scope**: 新增后端/脚本/迁移模块约 12 个 + 2 个 JSON 快照 + 约 12 个 Python 测试文件与脱敏 fixtures + 1~2 个前端测试文件；最小薄改约 32 个后端共用挂载点、约 20 个前端血管文件（含 5 个受限 050 交叉文件）和打包 3 处。

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 宪法条款 | 门禁要求 | 本方案符合性论证 | 结论 |
|---|---|---|---|
| I. 数据完整与失败诚实 | 不伪造数据、下架/空结果/风控如实区分 | 强制登录态拦截游客残数据；详情只认 `data-state`（下架 `source_not_found`、未知 `source_invalid_output`）；空结果走 `reported_empty` + 现有二次确认；页内过滤剩 0 不冒充翻到底 | PASS |
| II. 模块尺寸与结构门禁 | Python ≤800（600 预警）、Vue ≤1200（900 预警）；超限文件不追加；门面只组装/re-export | 所有新增 Python 模块目标 ≤480 行（最大 `webui/zhitong/source.py` ≤480 预估）；不新建超 200 行 Vue 组件（无新 Vue 组件需求，复用现有进度卡循环与弹窗）；超限文件（`pipeline_exec_search.py`/`exec_search_api.py`/`pipeline_exec_details.py`/`recrawl_task.py`/`core.py`）0 改动；`DiscoveryView.vue` 只改净行数 ≤0 的字面值/循环；`app.py` 净增 ≤0，`store.py` 只替换两处表达式调用纯函数，`source.py` 0 改动 | PASS（编码 Phase 0 与收敛各实测一次行数） |
| III. 测试与质量 | 聚焦测试先行、契约覆盖 | 每个智通模块配独立 `tests/test_zhitong_*.py` 与前端 spec，测试任务先于或同批于实现并先验证 RED | PASS |
| IV. 安全与隐私 | 日志脱敏、不泄露 Cookie/凭据、路径安全 | 登录 Cookie 仅在浏览器页内 `fetch` 携带，不出现在日志/文件；`safe_log`/`failed_reason` 只写白名单状态与计数；`store_jobs` URL 归一拒绝非官方 host | PASS |
| V. 验证门禁 | 开发期聚焦，收敛后一次干净全量 + 前端 + build + 卫生 | `Verification Gate` 与 `tasks.md` 严格按此拆：开发期只有聚焦测试任务；最终门禁只生成一组全量→`npm test`→`npm run build`→`test_repo_hygiene` 任务 | PASS |
| VI. 平台插件与模块地图 | 平台走注册表；新文件同批登记模块地图 | 通过 `register_platform` 自注册 + `platforms.py` 导入触发；`_PLATFORM_INPUT_ADAPTERS`/`_ADAPTERS`/`_make_cdp_source` 均用查表；所有新增源码文件在收敛门禁前追加登记进 `.specify/memory/constitution.md` 模块地图（保留 050 条目原样） | PASS |
| VII. 简洁与最小改动 | 只改必要文件，不顺手重构 | 不改 `location_catalog.py`（首选 0 改）、不改 `pipeline_exec_filters.py`、不改 `platforms_filters.py`、不改 `pyproject.toml` 版本与智联打包既有遗漏行 | PASS |
| AGENTS 树/枝三检验 | ① 新平台不改树枝外私有逻辑；② 删智通树枝后 BOSS/智联仍能独立跑；③ 私有参数不进主干分支 | 智通所有解析/筛选/词根/迁移 SQL 在私有文件；主干只登记键与查表映射；自动化 `test_zhitong_boundaries.py` 做 AST import 扫描与 BOSS/智联输出黄金等价校验 | PASS |

**Phase 1 后复核**: 设计完成后 `plan-item`/`SourceOutcome`/筛选映射契约与 `spec.md` FR-001~FR-048 逐条对齐（映射表见 `tasks.md` 末尾 FR 覆盖索引），无 Constitution 违规需豁免项。

---

## File Boundaries

*GATE: Must be completed before `/speckit-tasks`。本章节经用户审阅确认 `plan.md` 后才进入编码。*

### 1. 允许新增的「树枝」文件白名单（New files — 全部新建，路径与职责固定）

| 文件路径 | 职责（私有逻辑内聚处） | 预计行数 / 上限 |
|---|---|---|
| `webui/platforms_zhitong.py` | 智通 12 字段 `filter_schema`（从字典快照组装 options）、`ZhitongCityCatalog`、URL 归一、`.zhitong` profile 派生、登录空间解析（`profile_key=zhitong:<account>`）、模块底部 `_register_zhitong()` 自注册。从 `webui.platforms_schema`/`webui.platforms_registry` 导入数据类与注册函数，**不 import `webui.platforms` 门面** | ~180 / ≤400 |
| `webui/zhitong/__init__.py` | 包说明 docstring（不导入子模块避免副作用与循环 import） | ~5 |
| `webui/zhitong/filters.py` | 字典快照加载缓存、公共/私有筛选值 → `/s/result` 远端参数映射 `to_remote_params`、薪资外包络、`REMOTE_PARAM_KEYS` 白名单、智通城市/区镇查询函数（供 `location_scope`/`location_api` 调用）、筛选字段中文 label 表 | ~330 / ≤500 |
| `webui/zhitong/input_adapter.py` | `build_zhitong_plan_item`、`compute_zhitong_plan_hash`、`apply_zhitong_resume_fields`、`validate_zhitong_plan_item`、`ZHITONG_INPUT_ADAPTER` | ~150 / ≤300 |
| `webui/zhitong/list_parser.py` | `PROMOTION_RULES`（Phase 0 登录样本核实后冻结）、词根提取与英文边界匹配、`RELEVANCE_TEXT_FIELDS`、列表行映射与页内过滤计数、预计算活跃事实 | ~260 / ≤400 |
| `webui/zhitong/detail_parser.py` | `normalize_activity(activeLabel)`、`parse_detail_dom`（`data-state` 状态机 + 字段提取）、`merge_detail_into_job` 合并规则 | ~230 / ≤350 |
| `webui/zhitong/ai_adapter.py` | `ZhitongAiAdapter(PlatformAiAdapter)`（覆写 `ai_platform_adapter.py` 列出的字段映射/薪资/文本方法，`job_stage_codes`/`job_company_nature_codes` 返回空集，`domain_selection` 返回 `None`） | ~180 / ≤300 |
| `webui/zhitong/source.py` | `ZhitongCdpSource`（实现 JobSource 全部鸭子接口）与 `make_zhitong_cdp_source(store, ...)` 工厂（注入默认 `coarse_filter_provider`、`on_detail_extra` 持久化回调）、`clone_zhitong_source` 克隆构造函数 | ~480 / ≤600 |
| `scripts/zhitong/__init__.py` | 包说明 docstring | ~5 |
| `scripts/zhitong/cdp.py` | 基于既有第三方 WebSocket 依赖的最小 CDP 客户端：连接页面、`Runtime.evaluate`（带 `awaitPromise` 与 `returnByValue`）、后台标签创建/导航/渲染等待/关闭；不 import 任何智联/BOSS 模块 | ~200 / ≤350 |
| `scripts/zhitong/search.py` | `preflight`/`probe_login`、页内 `fetch` `/s/result` JSON 请求与状态码/风控/登录信号分类、`run_search_plan` 分页 runner（页回调、四类终止、去重、过滤剩 0 继续翻页、可中断 `sleeper`） | ~420 / ≤550 |
| `scripts/zhitong/detail.py` | 后台标签读取 `#pcDetail` 与 `pre.pos-desc`/`ul.keyword-tags li` 及页面风控信号、`fetch_detail_via_cdp`/`fetch_details_batch_via_cdp`（`gap_min`/`gap_max`/`reset_every`/取消检查/标签关闭清理） | ~330 / ≤500 |
| `webui/zhitong_migration.py` | 041 新表完整 DDL（自带含 `'zhitong'` 的 CHECK 与原列/UNIQUE/FK，不改历史 DDL 文件）、迁移前存量行合法性预检、表重建纯函数（幂等、保留索引与外键、`foreign_key_check` 校验）及升级前备份判定纯函数 `should_backup_before_migration`/`migration_backup_target_version` | ~260 / ≤380 |
| `webui/store_migrations_v9.py` | `StoreMigrationsV9Mixin` 薄壳，`_migration_041` 调用 `webui/zhitong_migration.py`（薄壳不写复杂 SQL） | ~45 / ≤80 |
| `data/zhitong_city_codes.json` | 城市与区/县/镇快照（含 `mapping_version`、`url_city_en`） | JSON 数据 |
| `data/zhitong_filter_options.json` | 字典快照（`degree2`/`comType`/`comScale`/`industryV2`/`jobNew`/福利 + `url_bands` + `workyear` token 映射） | JSON 数据 |
| `tests/fixtures/zhitong/*.json` | 脱敏列表/详情/DOM fixture 与推广标记核实记录（`promotion_verification.json` 记录样本时间、字段分布与结论，不含 Cookie/账号隐私） | JSON 测试数据 |
| `tests/test_zhitong_platform.py` | 注册、schema、城市目录、URL 归一、登录空间/profile/端口、独占字段互斥测试 | ≤400 |
| `tests/test_zhitong_filters.py` | `to_remote_params` 公共/私有映射、薪资外包络、白名单键、`recruiter_activity` 不映射、区镇码查询测试 | ≤350 |
| `tests/test_zhitong_input_adapter.py` | `plan_item` 白名单构造、`input_hash` 稳定性与 `compute_input_hash`/`apply_resume_fields` 配合、禁入键校验测试 | ≤250 |
| `tests/test_zhitong_list_parser.py` | 列表字段映射、推广剔除、`IT` 边界与中文核心词根保守排除、计数测试 | ≤300 |
| `tests/test_zhitong_detail_parser.py` | `data-state` 状态机、下架残留正文忽略、未知态/缺失态 `invalid_output`、活跃标签映射、extra 合并测试 | ≤300 |
| `tests/test_zhitong_search_runner.py` | mock 页内 `fetch` 的分页 runner 测试：页码、终止 4 条件、页回调事件字段、`PageEventPersistenceError` 透传、取消与 `sleeper`、信号分类 | ≤400 |
| `tests/test_zhitong_detail_runner.py` | mock CDP 后台标签的详情 runner 测试：标签开闭清理、条间间隔、`reset_every`、取消、风控信号上抛 | ≤300 |
| `tests/test_zhitong_source.py` | `ZhitongCdpSource` 契约（`isinstance JobSource`）、`SourceOutcome` 各分支、熔断 record/open、详情 extra 回填、克隆参数测试 | ≤400 |
| `tests/test_zhitong_migration.py` | 041 迁移前后 BOSS/智联行/索引/外键不变、CHECK 接受 zhitong 拒绝非法值、幂等、升级前一致性备份生成与 SHA-256 校验测试 | ≤350 |
| `tests/test_zhitong_dedupe.py` | 单向跨平台去重：BOSS/智联对手不含智通、智通对手为 BOSS+智联 | ≤200 |
| `tests/test_zhitong_integration.py` | 全 mock 三轨 Flow（`all` 展开 3 轨）、单轨控制/异常隔离、预检/账号克隆、结果筛选/历史/导出/反馈接口、配置包/快照兼容集成测试 | ≤550 |
| `tests/test_zhitong_boundaries.py` | AST import 边界扫描（智通模块 0 import BOSS/智联专属模块与脚本）、FR-024 只读/反绕过静态扫描（无平台写接口 URL、无 POST/PUT/DELETE 请求、无过验证码破解代码）、模块地图登记检查、BOSS/智联输出黄金等价测试（永久测试不依赖特定 git commit） | ≤300 |
| `webui/src/__tests__/zhitongPlatform.spec.ts` | 前端三平台类型/标签/`MAPPING` 与后端 schema label 契约一致/快照兼容/`safeCanonicalUrl` 测试 | ≤350 |

### 2. 允许修改的后端「共用挂载点」白名单（只加注册/查表/常量/薄委托，不写智通私有业务算法）

> 以下行号均为 2026-12-30 只读参考值，编码 Phase 0 先重核。凡未在本表明确列出的后端文件，一律不许修改（除非在 Phase 0 核对时发现确实阻塞智通且经用户确认补充进白名单）。

| 文件路径 | 允许改法（精确约束） | 对 BOSS/智联影响 |
|---|---|---|
| `webui/platforms_schema.py` | L17 `KNOWN_PLATFORM_KEYS` 元组末尾加 `"zhitong"`；L28 附近新增 `ZHITONG_DEFAULT_CDP_PORT = 9224` 常量。不改 `_EXCLUSIVE_FIELDS` 与 dataclass 结构 | `boss`/`zhilian` 键序保持在前两位；端口常量不变 |
| `webui/platforms.py` | 兼容门面仅追加：import `webui.platforms_zhitong`（触发 `_register_zhitong()`）与 re-export `ZHITONG_*` 常量/纯函数（含加入 `__all__`），不加分支逻辑 | 仅触发额外模块自注册，不改变 BOSS/智联注册内容 |
| `webui/platform_input_adapter.py` | `_PLATFORM_INPUT_ADAPTERS` 增加 `"zhitong"` 项（可函数内延迟 import 防循环），`resolve_platform_input_adapter` 对未知平台仍显式报错 | BOSS/智联 adapter 对象与行为不变 |
| `webui/location_scope.py` | `_KNOWN_PLATFORMS` 加 `"zhitong"`；`normalize_locations` 对 `platform == "zhitong"` 用 `webui/zhitong/filters.py` 的目录查询校验城市与区/县/镇码（不查 BOSS `location_catalog`），拒绝商圈时智联原报错文案不变、智通报智通文案；其余函数逻辑不变 | BOSS/智联地点规范化输出逐字一致 |
| `webui/location_api.py` | 地区选项接口在 `platform == "zhitong"` 时从智通快照返回城市/区镇选项（返回结构与现有接口一致，`businesses` 为空或不含），不改 BOSS/智联分支（实施前重核端点名，若已按注册表派发则只补适配项） | BOSS/智联接口响应不变 |
| `webui/app.py` | 仅 `_make_cdp_source`（L255-292）组装函数：改为查表/显式分支构造（保留原 BOSS `ctx.source_class`/默认参数覆盖语义与智联构造参数 100% 不变），`zhitong` 调 `make_zhitong_cdp_source(store=store, ...)`（`store` 为 `create_app` 闭包内已有变量），保留 `try/except` 失败返回 `None` 语义并记日志。门面内不写私有逻辑，净增行数 ≤0 | BOSS/智联 source 实例类型、参数、异常兜底完全不变 |
| `webui/core_api.py` | L241-255 预检构造：保留 BOSS 与 `zhilian` 原分支不变，把兜底 `else` 改为 `elif platform == "zhilian"` 保留原构造 + 新增 `elif platform == "zhitong"` 调智通工厂/构造（并传正确 `cdp_port`/`browser_account`/`profile_key`），未知平台不落入智联 | BOSS/智联预检对象与参数不变 |
| `webui/account_round_robin_sources.py` | L28-32 目录映射补智通 `.zhitong` 派生；`clone_source` L50 `if platform == "zhilian":` 保持智联原代码块不动，在 BOSS 兜底前插入 `if platform == "zhitong":` 调 `clone_zhitong_source`（函数体只一行委托 + return）；BOSS 子进程分支不动 | BOSS 子进程克隆与智联进程内克隆逐字不变 |
| `webui/settings_api.py` | L347-350 打开浏览器目录派生：保留 BOSS `derive_boss_profile_dir` 与智联 `derive_zhilian_profile_dir` 分支，补 `zhitong` 分支调 `derive_zhitong_profile_dir`（修正原 `else` 对非 boss 一律派生智联目录的问题——改后 BOSS 仍走 boss、智联仍走 zhilian）；L402-461 删除保护：在现有 BOSS/智联保护块后追加智通端口/目录冲突检查与关闭智通浏览器分支（只新增独立块，不改原 BOSS/智联行） | BOSS/智联打开与删除保护行为不变 |
| `webui/platforms_checks.py` | `check_login_space_conflict` L144-149：`platform == "zhilian"` 保持原逻辑，`zhitong` 分支解析智通空间目录/端口比较，BOSS 分支不变 | BOSS/智联冲突检查结果逐字不变 |
| `webui/frozen_browser_identity.py` | L166-174 `resolve_platform_space`（及该文件内同类 `platform` 目录/端口派生分支）把 `if zhilian ... else boss` 改为显式三分支：`zhilian` 原样、`zhitong` 调智通解析、`boss` 原样；`bind_frozen_source_profile` 若需设置 `cdp_port` 属性确认对智通通用生效（L157-160 按属性存在性设置即可） | BOSS/智联冻结身份解析不变 |
| `webui/pipeline_exec_chrome.py` | `ensure_chrome_ready` L88-113 `known_profiles` 集合中加入智通 `.zhitong` 派生目录（1~3 行） | 集合只扩大合法识别范围，BOSS/智联命中判断不变 |
| `webui/app_support.py` | `PlatformExecutionCapacity._PLATFORMS`（L35）加 `"zhitong"`；L426 `_resume_platform in {'boss', 'zhilian'}` 加 `'zhitong'`。若 L564 等处有直接平台构造 source 的硬编码（Phase 0 重核），改为调 `ctx.make_cdp_source` 或查表且不改变 BOSS/智联实例参数 | BOSS/智联 lane 分配、参数不变；总并发槽位增加 1 个智通槽 |
| `webui/store_flow_core.py` | L12-14 `FLOW_PLATFORMS`/`_FLOW_SELECTIONS` 加 `"zhitong"`（顺序 `("boss", "zhilian", "zhitong")`）；`_validate_flow_filters` 允许平台键含 `zhitong`（L49 循环已通用，只需允许键集合含智通） | 旧 `boss`/`zhilian`/`all` 输入校验与落库值不变 |
| `webui/store_flow_claims.py` | L32 `"all"` 展开改为 `tuple(FLOW_PLATFORMS)`（结果 `("boss","zhilian","zhitong")`）；L51 `ORDER BY CASE platform WHEN 'boss' THEN 0 WHEN 'zhilian' THEN 1 ELSE 2 END` | 两平台旧 flow 中 boss 仍在 zhilian 前，顺序不变 |
| `webui/flow_service.py` | L31 `_PLATFORM_SET`（或等值元组）加 `"zhitong"`；L569/577-584 `_platforms_for_selection` 支持 `zhitong` 与 `all`→三平台，相关报错文案同步包含智通；Phase 0 grep 本文件其余 `"boss", "zhilian"` 校验点同法补齐 | `boss`/`zhilian`/`all` 原有轨道调度与映射语义除 `all` 增智通轨外不变 |
| `webui/execution_config.py` | L399 `_KNOWN_PLATFORM_KEYS` 加 `"zhitong"` | BOSS/智联配置解析不变 |
| `webui/cross_platform_dedupe.py` | 新增模块级常量 `DEDUPE_PEER_PLATFORMS = {"boss": ("zhilian",), "zhilian": ("boss",), "zhitong": ("boss", "zhilian")}`；L131 附近对手平台获取改为查该表（禁止遍历 `KNOWN_PLATFORM_KEYS`） | BOSS 对手恒为智联、智联对手恒为 BOSS，100% 不变 |
| `webui/search_packages.py` | `_normalize_condition_snapshot`（L241-290）允许平台键集合为 `{"boss","zhilian"}` 或 `{"boss","zhilian","zhitong"}`：前者不写入 `zhitong` 键（旧快照原文不变），后者规范化 `zhitong` 的 `platformValues`/`overrides`/`exclusiveValues` 层 | 旧快照规范化输出键与值完全不变 |
| `webui/ai_platform_adapter.py` | 在 `_ADAPTERS` 定义及 `resolve_platform_ai_adapter` 之后文件末尾追加函数内/底部注册 `ZhitongAiAdapter()`（底部 `from webui.zhitong.ai_adapter import ZhitongAiAdapter` 后 `_ADAPTERS["zhitong"] = ZhitongAiAdapter()`，避免与 `PlatformAiAdapter` 基类循环 import） | BOSS/智联 adapter 实例与 `resolve_platform_ai_adapter` 行为不变 |
| `webui/ai_filters.py` | L64 平台归一函数把 `{"boss", "zhilian"}` 扩为含 `"zhitong"`（或查 `KNOWN_PLATFORM_KEYS`）；Phase 0 读 `_salary_hard_mismatch` 模块函数确认其调用 `adapter.salary_hard_mismatch` 而非绕过 adapter 的 BOSS 解析——若绕过 adapter 导致智通薪资硬筛错误，仅允许把该处改为调用对应 adapter 的 `salary_hard_mismatch` 方法（BOSS/智联返回结果需测试证明不变） | BOSS/智联硬筛结果不变 |
| `webui/recruiter_activity.py` | `normalize_detail_activity`（L110-121）加 `zhitong` 分支（函数内 import 智通 `normalize_activity`）；若列表/筛选侧存在平台白名单（Phase 0 grep 该文件 `"zhilian"`）同步放行 `zhitong` | BOSS/智联活跃解析与 evaluate 阈值逻辑不变 |
| `webui/store_migrations.py` | import `StoreMigrationsV9Mixin` 并加进 `StoreMigrationsMixin` 基类列表（+2 行） | 纯 mixin 组装 |
| `webui/store_migrations_v1.py` | 仅在 `_migrate` 调度链 L152 后按 L133-152 同款模式追加 `if current < 41:` 且 `latest >= 40` 守卫调 `self._migration_041()`；**不修改任何历史 `_migration_XXX` 函数体**（符合 FR-047 不得改动历史迁移文件语义） | 旧迁移步骤顺序与守卫逻辑不变 |
| `webui/store.py` | 门面只替换 L201 条件表达式与 L208 文件名中的目标版本表达式，分别调用 `webui/zhitong_migration.py` 的 `should_backup_before_migration(source_version)` 与 `migration_backup_target_version(source_version)`（保留 `_MIGRATION_BACKUP_TARGET_VERSION = 28` 常量，不写新函数/SQL，净增行数 ≤1） | `<28` 备份行为不变；28~40 升级新增升级前安全备份；≥41 不重复备份 |
| `webui/pipeline_jobs_api.py` | L208-220 重抓：`ensure_chrome_ready` 端口参数改为 `frozen_cdp_port if frozen_platform in ("zhilian", "zhitong") else None`（BOSS 仍 `None`）；平台 URL host 检查补 `zhitong`（若 `normalize_job_link_for_platform` 已覆盖则保持通用）；L225 `make_cdp_source` 保持传 `platform` | BOSS 单岗位重抓端口与 URL 行为不变，智联端口传值不变 |
| `webui/tuning_rounds.py` | 仅 L189 条件元组把 `"zhilian"` 处扩为 `("zhilian", "zhitong")`（两行条件各加成员） | BOSS manifest 校验行为不变 |
| `webui/resume_identity.py` | 仅当 Phase 0 读 L455-530 确认存在「非 zhilian 即 boss」的平台身份分支会影响智通时，允许补显式 `zhitong` 分支（不改 BOSS/智联分支结果）；若确认与智通无关则 0 改动并在任务汇报说明 | BOSS/智联结果不变 |
| `pyproject.toml` | 仅 `[tool.setuptools.force-include]`（L44-47）追加 `data/zhitong_city_codes.json` 与 `data/zhitong_filter_options.json` 两行；**不改 `version` 与依赖，不补智联遗漏行** | 版本与依赖不变 |
| `packaging/career_scout.spec` | 仅 `datas`（L126-127 后）追加上述两个智通 JSON 两行 | 原有 datas 不变 |
| `packaging/career_scout_macos.spec` | 仅 `datas`（L67-68 后）追加上述两个智通 JSON 两行 | 原有 datas 不变 |

**核实后预期 0 改动（不写任务去改它们，用测试验证自动生效）**:
- `webui/browser_support.py`（L119-132 已循环 `list_platform_keys()` 投影 `platforms` 含端口与目录）；
- `webui/platforms_filters.py`（独占校验只拦 `stage`/`company_nature`，智通 12 键互斥由 schema 字段天然完成）；
- `webui/platforms_registry.py`（`register_platform`/`validate_platform_key`/`is_known_platform_key` 已按 `KNOWN_PLATFORM_KEYS` 查表；登录空间/端口/目录解析的真实入口是 `webui/platforms_checks.resolve_login_space(platform, ...)` 与 `webui/platforms_schema.PlatformRegistry.resolve_login_space`。**2026-12-30 全仓 grep 实测：不存在 `resolve_cdp_port` / `resolve_profile_dir` / `login_space_port` 三个函数**，原稿把它们写进本行属于未核实假设；实施前跑单测确认 `resolve_login_space("zhitong", ...)` 无需额外改动，若确有 `else` 兜底智联分支再经用户确认追加薄挂载）；
- `webui/scripts/login_state_cache.py` 即 `scripts/login_state_cache.py`（按 `(account, platform)` 键读写，测试验证 `"zhitong"` 键）；
- `webui/screen_flow.py`（后端继续筛选上下文构建按轨道记录泛化，Phase 0 用集成测试验证智通上下文可生成）。

### 3. 受限「050 交叉文件」最小追加白名单（必须在 050 落盘基线上改，只加 `zhitong` 平台值）

| 文件路径 | 允许改的位置与上限 | 严禁改动 |
|---|---|---|
| `webui/latest_round.py` | 仅 L15 与 L87 两处集合字面量 `{"boss", "zhilian"}` → `{"boss", "zhilian", "zhitong"}`（修改行数 ≤2 行） | 最新轮次归属、占位、取消回退等一切算法与函数结构 |
| `webui/src/composables/useLatestRound.ts` | 仅平台数组字面量与平台类型联合/Record 初始化加入 `'zhitong'`（如 L48 及 TS 编译直接指出的平台 Record 初始化处，修改行数 ≤5 行，不新增函数） | 050 轮次请求竞态、占位推导、取消/恢复逻辑 |
| `webui/result_history_api.py` | 仅 L15、L34 两处 `_PLATFORMS` 集合/元组加 `"zhitong"` | 050 在 `result_history_api.py` 改动的任何查询/归属逻辑行 |
| `webui/src/composables/useDiscoveryResults.ts` | 仅双平台过滤白名单、`resultRunIds` 初始/合流平台数组与平台标签映射中补 `zhitong`（修改行数 ≤8 行，优先用共享 `PLATFORMS` 常量） | 050 `useLatestRound` 调用与结果合流归属逻辑 |
| `webui/src/views/DiscoveryView.vue`（超限 + 050 文件） | 仅 L594 平台筛选 tab 数组加 `'zhitong'`、L1054/1057 重抓二选一提示与按钮改为 `v-for` 渲染平台数组（合并行实现**净行数 ≤0**）、L1185 `:platforms="['boss', 'zhilian']"` 加 `'zhitong'`；不新增任何 script 函数或 style 块，改后总行数 ≤ 改前总行数 | 050 `latestRound`、占位、放弃/取消相关所有代码与样式 |

### 4. 允许修改的前端「普通血管」文件白名单（非超限文件；不改 BOSS/智联映射值）

| 文件路径 | 允许改法 |
|---|---|
| `webui/src/types.ts` | L9 `Platform` 加 `'zhitong'`；`ConditionSnapshotV2`（L478-485）`platformValues` 的 `zhitong` 可选/必带与 `overrides`、`exclusiveValues` 的 `zhitong` 可选 6 键类型扩展；导出共享常量 `PLATFORMS = ["boss", "zhilian", "zhitong"] as const`（或放 `parallelFilterMapping.ts` 统一导出，只选一处避免多处真源） |
| `webui/src/discovery.ts` | L37 `ResultPlatformFilter`、L43 `RoundStatusScope` 类型加 `"zhitong"`；`platformLabel`（L208）、`roundScopeLabel`（L189/214）与平台显示名/标签映射函数增加 `zhitong` 映射（「智通」/「智通直聘」），非 BOSS/智联非智通未知值不静默归 BOSS（`platformDisplayName` 对未知平台返回原字符串） |
| `webui/src/parallelFilterMapping.ts` | 严格按 `contracts/filters-and-urls.md` 第 4 节：只新增 `MAPPING` 的 `zhitong` 列（不改任何 `boss`/`zhilian` 数组项）、`EXCLUSIVE_KEYS`/`EXCLUSIVE_ALL`/`FIELD_UNRESTRICTED_CODES` 加 `zhitong` 键，把 `applyUnifiedToPlatforms`/`applyUnifiedFieldToPlatforms`/`computeOverrides`/`projectSemanticToUnified`/`buildConditionSnapshot`/`validateConditionSnapshot` 中的 `boss`/`zhilian` 对象字面量与循环改为平台常量遍历或补 `zhitong` 项（`boss`/`zhilian` 计算结果值不变） |
| `webui/src/composables/useDiscoveryState.ts` | `platformValues` 初始化（L22/157）含 `zhitong` 默认对象；L18/374/385/399/471 类型联合与平台数组支持 `zhitong`；`recrawlPlatformGuide`（L463 附近）`guide` 增加 `zhitong` 计数/布尔（保留 `boss`/`zhilian` 键与含义） |
| `webui/src/composables/useDiscoveryParallelFlow.ts` | 把 L272/316/567/575/658/703/735/766/788/792/793/813/817/818 处写死的 `["boss", "zhilian"]` 循环与「非 zhilian 即 boss」三元改为平台常量遍历或显式 `selection` 映射（`all` → `["boss","zhilian","zhitong"]`，单选 → `[selection]`）；单轨控制 key 集合包含智通；对 `zhitong` 轨 `autoScreenFields` 始终传 `platformValues["zhitong"]`（供远端粗筛读取，BOSS/智联原传值逻辑不动） |
| `webui/src/composables/useDiscoveryTasks.ts` | L176/243/789/798/858 类型联合改为 `Platform`，重抓不确定岗位候选平台逻辑改为遍历实际有 `uncertainCount > 0` 的平台（含 `zhitong`），不再落入非 boss 即 zhilian |
| `webui/src/composables/useDiscoverySearch.ts` | L395 `filterValues` 初始化等对象字面量补 `zhitong: {}`（Phase 0 grep 本文件 `zhilian` 全量核对类型/重置点） |
| `webui/src/composables/useDiscoveryFlowCoordinator.ts` | L622 `{ boss: "", zhilian: "" }` 及本文件其他 `boss`/`zhilian` Record 初始化/校验补 `zhitong`（Phase 0 grep `zhilian` 本文件逐项核对，不改 050 协调逻辑——若本文件在 050 工作区有改动则按 050 受限规则最小追加） |
| `webui/src/composables/useDiscoveryWorkflow.ts` | L338/419 `{ boss: "", zhilian: "" }` 补 `zhitong: ""`（及其他平台 Record 初始化点） |
| `webui/src/composables/discoveryResultSource.ts` | L6 `createEmptyPlatformRecord` 返回对象补 `zhitong: ""`（与泛型类型参数匹配） |
| `webui/src/composables/useLocationDraft.ts` | L13 `return { boss: {}, zhilian: {} }` 补 `zhitong: {}`；L30 `(["boss", "zhilian"] as const)` 改为含 `"zhitong"` 的平台常量；本文件 `locations` 草稿类型同步含 `zhitong` |
| `webui/src/screenFlow.ts` | L5 `ContinueTarget` 加 `"zhitong"`；L13/175 白名单加 `platform === "zhitong"`；`continueTargets` 支持 `"zhitong"` 目标与上下文筛选（仅当 `contexts["zhitong"]` 存在且符合原资格条件时包含，保证现有只传 boss/zhilian 上下文的测试返回仍为 `["boss","zhilian"]`） |
| `webui/src/jobFeedback.ts` | L278/315 `platform` 白名单/类型允许 `zhitong`；L324-338 `safeCanonicalUrl` 新增显式 `platform === "zhitong"` 分支：仅接受 host 为 `job5156.com` 或其 `.job5156.com` 子域且 path 匹配官方详情形式，剥 query/hash 返回干净链接；BOSS/智联分支一行不动 |
| `webui/src/api/discovery.ts`（条件项） | 仅当 Phase 0 Glob 确认该文件存在且含平台类型/参数白名单时补 `zhitong`（当前 `src/discovery.ts` 已核实存在，`src/api/discovery.ts` 是否存在以 Glob 结果为准，不存在则不创建） |
| `webui/src/components/JobWorkspace.vue` | L24/46/53-54 平台筛选 tab 与类型支持 `zhitong`（label「智通」）；`safeJobUrl`（L426-437）增加 `zhitong` host 分支（BOSS 仍要求 `zhipin.com`、智联仍要求 `zhaopin.com`）；`EXTRA_LABEL_MAP`（L449-460）补 `company_property: "公司性质"`、`numeric_id: "平台编号"` 展示映射；L544/551 过滤条件包含 `zhitong`；L61/776 跨平台重复簇成员（`extra.cross_platform_dup_of`）的平台短名与对端副本链接必须走 `platformLabel`/`safeJobUrl` 并支持 `zhitong`（测试构造含智通的重复簇，断言显示「智通」与智通规范链接、不套用 BOSS/智联文案）；胶囊样式沿用现有默认样式规则不新增大段 CSS |
| `webui/src/components/ResultHistoryDrawer.vue`（**Phase 0 先查是否属 050 在改文件**） | 若有 050 未提交改动则按受限规则最小追加；否则：L61 类型加 `'zhitong'`，L79-84 新增 `zhitongItems` 计算属性与 `platformCounts` 补 `zhitong`（净增少量行，检查组件 ≤1200），L386 tabs 数组加 `'zhitong'`，L575 区域循环加 `'zhitong'`（或合并为 `['boss','zhilian','zhitong'].map`），L583 数据源 `platform === 'boss' ? bossItems : zhilianItems` 改为查表 `{ boss: bossItems, zhilian: zhilianItems, zhitong: zhitongItems }`，页签标题映射补「智通」 |
| `webui/src/components/OneClickScreenDialog.vue` | L66/78/107-109/119-125/149/152/185：`parallelValues` 初始化含 `zhitong` 空数组、`activeParallelPage`/`platform` 类型加 `'zhitong'`、`platforms` prop 默认缺省回退数组改为三平台（显式传 `['boss','zhilian']` 的调用方仍只显示两平台）、`activePlatformLabel` 支持智通 |
| `webui/src/components/ContinuePlatformGuide.vue` | `guide` prop 类型加可选 `zhitong?: boolean`（或 `zhitong: boolean` 同步更新父组件传入），当 `guide` 的 `zhitong` 字段为真时渲染「只继续智通」按钮（`@click="emit('choose', 'zhitong')"`），BOSS/智联按钮原样 |
| `webui/src/components/PlatformFilterBar.vue` | L40 平台标签映射 Record 补 `zhitong: "智通"`（及 props 平台类型如有联合字面量改为 `Platform`） |

### 5. 允许最小更新断言的「既有测试」白名单（只更新两平台数量/版本号断言，不删改行为测试）

- `tests/test_platforms.py`（L529 等 `else` 二选一或平台集合断言——把测试辅助映射改为显式平台分支，新增 zhitong 期望；原 BOSS/智联断言值不改）；
- `tests/webui_store/test_store_migrations.py`（L1179/1232/1233 `schema_version() == 40` 更新为 `41`，以及若有 `28~40` 升级前不备份的断言更新为新备份契约；原有 BOSS/智联数据保留断言一字不改且必须继续通过）；
- `tests/test_b096_flow_api.py`、`tests/test_b096_final_review.py`（仅当其中断言 `KNOWN_PLATFORM_KEYS`/`FLOW_PLATFORMS` 严格等于二平台元组、或 `all` 展开严格等于两轨时，把该集合/展开期望更新为三平台；其余 BOSS/智联流程断言不动）；
- `tests/test_b096_store_flow.py`、`tests/test_b096_store_flow_claims.py`（仅当断言 `selection="all"` 建轨数恒为 2 时更新为 3 轨期望，且新增断言验证 2 平台显式 selection 或旧两轨记录仍兼容；原 boss/zhilian track 字段断言不动）；
- `tests/test_flow_service.py`、`tests/test_store_flows.py` 等若存在同类 `selection="all"` 两轨硬编码断言（Phase 0 运行上述聚焦回归确认实际失败清单后，只把失败清单中「两平台数量假设」断言最小更新并记录原因，**禁止为了让测试过而改生产逻辑去排除智通**）；
- 前端：`webui/src/__tests__/types.spec.ts`（L28 `expectTypeOf<Platform>().toEqualTypeOf<...>()` 更新为三平台联合）、`webui/src/test/setup.ts`（L117/187 mock `latest-round` 返回的 platform 字面量类型如有联合收窄补 `'zhitong'`）、以及本表涉及组件/composable 对应 `.spec.ts` 文件——**只允许追加新的 `zhitong` 测试用例**，若既有用例因合法行为扩展（如 `all` 默认三平台、`JobWorkspace` 平台 tab 多了一个「智通」导致按 index/文本精确匹配失败）需调整选择器，只允许把断言改得更明确（如显式按平台 label 定位），不得删除或放宽 BOSS/智联行为断言。对 050 专属测试文件（`test_latest_round*.py`、`useLatestRound.spec.ts` 等）**一律不改**（它们对 050 算法行为的断言应原样通过；若因 `zhitong` 平台存在而失败，停止并报告用户，不篡改 050 测试）。

### 6. 严禁修改黑名单（Forbidden files — 触碰即验收失败）

1. **BOSS 专属**: `webui/platforms_boss.py`、`webui/source_boss*.py`（含 `source_boss_cdp.py`、`source_boss_cdp_detail.py`、`source_boss_defaults.py` 等全部 `source_boss*`）、`scripts/boss*`、`scripts/boss/**`、`data/city_codes.json`、`data/boss_business_districts.json`。
2. **智联专属**: `webui/platforms_zhilian.py`、`webui/source_zhilian*.py`（含 `source_zhilian_cdp.py`、`source_zhilian_defaults.py`、`source_zhilian_runtime_adapter.py` 等全部 `source_zhilian*`）、`scripts/zhilian/**`、`data/zhilian_city_codes.json`、`data/zhilian_districts.json`。
3. **超限与核心主干（本方案刻意绕开，0 改动）**: `webui/pipeline_exec_search.py`、`webui/exec_search_api.py`、`webui/pipeline_exec_details.py`、`webui/core.py`、`webui/pipeline_exec_filters.py`、`webui/runners/pipeline_task.py`、`webui/runners/recrawl_task.py`、`webui/source.py`、`webui/source_breaker.py`、`webui/store_jobs.py`、`webui/screen_flow.py`、`webui/location_catalog.py`（首选 0 改）、`webui/flow_api.py`、`webui/flow_submission_service.py`、`webui/flow_ai_coordinator.py`、`webui/flow_preflight_recovery.py`（这些文件已通过 `ctx.make_cdp_source`/`auto_screen_fields`/泛型 track 流程天然支持智通；Phase 0 测试若发现其中仍有阻塞智通的二选一硬编码，**停止并报告用户请求扩白名单**，不擅自改）。
4. **050 专属与 specs**: `webui/flow_abandon.py`、`webui/store_flow_cancel.py`、`specs/050-latest-round-ui-fixes/**`、其他非 051 specs、050 专属测试文件。
5. **治理、依赖与版本文件**: `AGENTS.md`、`pyproject.toml` 的 `version`/`dependencies`、`webui/package.json`、`webui/package-lock.json`、`uv.lock`、`.specify/scripts/**`、`.specify/templates/**`、`hooks/**`；以及**全部历史迁移文件/历史迁移函数**：`webui/store_migrations_v2.py`~`webui/store_migrations_v8.py`（含 `store_migrations_v7.py` 的 `_flow_migration_statements` 与 `_migration_038` 等全部内容，FR-047 明确要求不得改动历史迁移文件）和 `webui/store_migrations_v1.py` 中 001~040 的历史迁移函数体（仅允许在 `_migrate` 末尾追加 041 顺序调用块）。`.specify/memory/constitution.md` 只允许在收敛步骤按第 3 节规则**追加模块地图新行**（见下方第 7 小节），其余字节不改。

### 7. 模块地图登记规则（`.specify/memory/constitution.md`）

- 只在「模块地图」表格区域末尾（`### 模块地图` 小节内，紧随现有文件行之后，不插到 050 三行之前也不删 050 三行）追加所有新增源码文件条目：`webui/platforms_zhitong.py`、`webui/zhitong/` 下各 `.py`（含 `__init__.py` 若现有地图收录包文件则对齐同格式）、`scripts/zhitong/` 下各 `.py`、`webui/zhitong_migration.py`、`webui/store_migrations_v9.py`、两个 `data/zhitong_*.json`（若地图登记 data 文件则对齐，纯测试文件按地图惯例决定是否列出——Phase 0 看地图格式与卫生测试是否校验 `__init__.py`/`data` 后保持一致格式）。
- 规则文本、L285-287 050 三行、版本号/修订记录均不改动（如仓库惯例要求登记时不动版本段则不动版本段）。

- **Reference direction**: 前端 view/component → composable → api/discovery client；后端 HTTP API（`core_api`/`settings_api`/`flow_service`）→ 注册表/工厂查表（`platforms_registry`、`platform_input_adapter`、`ai_platform_adapter`）→ 智通私有适配器（`webui/zhitong/source.py`）→ 智通私有解析/脚本 runner（`webui/zhitong/{filters,list_parser,detail_parser,input_adapter}` 与 `scripts/zhitong/`）；store 迁移链（`store_migrations*`）→ `zhitong_migration.py` 纯 SQL 函数。智通私有模块可 import 通用主干基础件（`platforms_schema`、`platforms_registry`、`source_breaker`、`logging_setup`、`recruiter_activity` 纯工具函数、`ai_platform_adapter.PlatformAiAdapter` 基类、`core` 纯数值解析工具若有需要但优先自实现），**严禁反向**：任何 BOSS/智联专属模块绝不 import 智通模块；`platforms.py` 只在门面做注册触发 import；`ai_platform_adapter.py` 底部注册智通 adapter（基类定义之后）。

- **Line gate**: 所有新 Python 业务文件 ≤800 行且目标 ≤600 预警线；所有修改后 Python 文件不超过其改前行数（除纯注册表条目型新增 ≤+8 行的非超限白名单文件；超限文件净行数 ≤0）；Vue 文件 ≤1200 行，`DiscoveryView.vue` 严格净行数 ≤0。每个任务阶段结束用简单行数统计核对本阶段触碰文件。

- **Rationale**: 智通私有规则全部放入独立 `webui/zhitong/` 包、`platforms_zhitong.py`、`scripts/zhitong/` 与 `zhitong_migration.py`，主干只保留可枚举的注册与查表点。这样满足用户「树和树干」铁律，也使 FR-024、FR-042~FR-047 可用 AST 扫描、只读边界静态检查、`git diff` 与黄金输出等价测试客观验收，不依赖口头保证。

---

## Verification Gate

- 开发、调试和返修只安排聚焦测试、原失败用例与直接受影响回归；不得为每个 Task、子 Spec 或前置拆分重复安排后端全量。
- 同一用户目标的所有前置与实现收敛后（含模块地图登记完成），最终门禁才运行一次干净的后端全量（`uv run python -m unittest discover -s tests`）、前端测试（`npm test`）、`npm run build` 和仓库卫生检查（`uv run python -m unittest tests.test_repo_hygiene`）。
- 全量失败后先保存失败清单并按失败清单做聚焦返修；没有相关代码改动禁止重跑全量，修复并重新收敛后才允许下一次最终全量确认。
- 收口发布任务（版本提升、打包、提交、推送、Release）：本需求默认不包含发布收口；如用户后续明确要求发布，按根 `AGENTS.md` 收口规则执行卫生测试、hooks、`git diff --check`、`git status` 和 `scripts/release_check.ps1`（若存在），不擅自提升版本或提交推送。
- `git add`/`git commit` 仅在用户明确授权后执行；跑完整 `test_repo_hygiene` 前若新文件尚处于 untracked，须先征得用户授权按显式文件清单 `git add`（禁止 `git add -A`）。未获授权时如实汇报 untracked 检查未执行/未通过原因。

---

## Project Structure

### Documentation (this feature)

```text
specs/051-add-zhitong-platform/
├── spec.md              # 已冻结需求（FR-001~FR-048）
├── checklists/
│   └── requirements.md  # 需求质量清单（已存在，不改动其冻结结论）
├── plan.md              # 本文件
├── research.md          # Phase 0 决策记录
├── data-model.md        # Phase 1 数据模型与 041 schema
├── contracts/
│   ├── plan-item.md
│   ├── job-source-signals.md
│   ├── platform-parameters.md
│   └── filters-and-urls.md
├── quickstart.md        # 自动化与人工验收指南
└── tasks.md             # 任务拆解（Phase 0~4）
```

### Source Code (repository root)

```text
webui/
├── platforms_schema.py          # [薄改] KNOWN_PLATFORM_KEYS + 默认端口常量
├── platforms.py                 # [薄改门面] 触发 platforms_zhitong 自注册与常量 re-export
├── platforms_zhitong.py         # [新增树枝] schema/城市目录/URL 归一/登录空间/自注册
├── platform_input_adapter.py    # [薄改] _PLATFORM_INPUT_ADAPTERS 注册
├── location_scope.py            # [薄改] 智通地点规范化查智通快照
├── location_api.py              # [薄改] 智通区/镇选项查询
├── app.py                       # [薄改门面组装] _make_cdp_source 显式查表
├── core_api.py                  # [薄改] 预检 source 显式分支
├── account_round_robin_sources.py # [薄改] 智通目录与进程内克隆委托
├── settings_api.py              # [薄改] 打开/删除浏览器智通目录与端口保护
├── platforms_checks.py          # [薄改] 登录空间冲突智通分支
├── frozen_browser_identity.py   # [薄改] 冻结身份平台空间显式分支
├── pipeline_exec_chrome.py      # [薄改] known_profiles 含智通目录
├── app_support.py               # [薄改] 执行容量平台集与恢复平台集
├── store_flow_core.py           # [薄改] FLOW_PLATFORMS 含智通
├── store_flow_claims.py         # [薄改] all 三轨展开与稳定排序
├── flow_service.py              # [薄改] 选择值校验与三轨展开
├── result_history_api.py        # [受限 050 文件] 仅 _PLATFORMS 加智通
├── execution_config.py          # [薄改] _KNOWN_PLATFORM_KEYS 加智通
├── cross_platform_dedupe.py     # [薄改] DEDUPE_PEER_PLATFORMS 单向去重表
├── search_packages.py           # [薄改] 条件快照双/三平台信封兼容
├── ai_platform_adapter.py       # [薄改] 底部注册 ZhitongAiAdapter
├── ai_filters.py                # [薄改] platform_from 支持 zhitong
├── recruiter_activity.py        # [薄改] normalize_detail_activity 智通分支
├── store_migrations.py          # [薄改] 聚合 StoreMigrationsV9Mixin
├── store_migrations_v1.py       # [薄改] _migrate 链登记 041
├── store_migrations_v9.py       # [新增薄壳] StoreMigrationsV9Mixin._migration_041（store_migrations_v7.py 历史文件 0 改动）
├── zhitong_migration.py         # [新增私有] 041 表重建纯函数与备份判定
├── store.py                     # [薄改门面 2 处表达式] 调用备份判定纯函数
├── pipeline_jobs_api.py         # [薄改] 单岗位重抓端口与 host
├── tuning_rounds.py             # [薄改 1~2 行] 旧 manifest 平台校验拒绝 zhitong
├── resume_identity.py           # [条件薄改] 仅非智联即 BOSS 分支影响智通时补
├── latest_round.py              # [受限 050 文件] 仅 L15/L87 集合加 zhitong
└── zhitong/                     # [新增智通私有子包]
    ├── __init__.py
    ├── filters.py
    ├── input_adapter.py
    ├── list_parser.py
    ├── detail_parser.py
    ├── ai_adapter.py
    └── source.py

scripts/
└── zhitong/                     # [新增智通私有脚本包，不 import 其他平台脚本]
    ├── __init__.py
    ├── cdp.py
    ├── search.py
    └── detail.py

data/
├── zhitong_city_codes.json       # [新增快照]
└── zhitong_filter_options.json   # [新增快照]

tests/
├── fixtures/zhitong/            # [新增脱敏 fixtures 与推广核实记录]
└── test_zhitong_*.py            # [新增 12 个聚焦测试模块]

webui/src/
├── types.ts                     # [薄改] Platform 联合与快照类型、共享平台常量
├── discovery.ts                 # [薄改] 平台类型/标签/筛选映射
├── parallelFilterMapping.ts     # [薄改] zhitong MAPPING 列与私有键
├── jobFeedback.ts               # [薄改] 反馈平台与 safeCanonicalUrl 智通分支
├── screenFlow.ts                # [薄改] 继续筛选目标支持智通
├── api/discovery.ts             # [条件薄改] 仅当文件存在且含平台类型时
├── composables/
│   ├── useDiscoveryState.ts
│   ├── useDiscoveryParallelFlow.ts
│   ├── useDiscoveryTasks.ts
│   ├── useDiscoverySearch.ts
│   ├── useDiscoveryFlowCoordinator.ts
│   ├── useDiscoveryWorkflow.ts
│   ├── discoveryResultSource.ts
│   ├── useLocationDraft.ts
│   ├── useDiscoveryResults.ts   # [受限 050 文件] 最小平台值追加
│   └── useLatestRound.ts        # [受限 050 文件] 最小平台值追加
├── components/
│   ├── JobWorkspace.vue
│   ├── ResultHistoryDrawer.vue  # 若 050 在改按受限规则
│   ├── OneClickScreenDialog.vue
│   ├── ContinuePlatformGuide.vue
│   └── PlatformFilterBar.vue
├── views/
│   └── DiscoveryView.vue        # [受限 050 + 超限文件] 净行数 ≤0 平台值替换
└── __tests__/
    └── zhitongPlatform.spec.ts  # [新增前端测试]

pyproject.toml                   # [薄改 force-include +2 行]
packaging/career_scout.spec      # [薄改 datas +2 行]
packaging/career_scout_macos.spec # [薄改 datas +2 行]
.specify/memory/constitution.md  # [仅模块地图末尾追加 051 新文件行]
```

**Structure Decision**: 采用「私有子包 `webui/zhitong/` + 脚本私有子包 `scripts/zhitong/` + 独立注册模块 `webui/platforms_zhitong.py` + 独立迁移纯函数/薄 mixin」的树枝结构，通用主干只经注册表与显式映射表调用。不新建任何 Vue 组件，全部复用现有三轨进度卡与筛选面板容器，通过平台常量驱动渲染。

---

## Phase 设计要点

### Phase 0：基线、授权与事实核实门禁（不写业务功能代码，但允许建快照/fixture 生成与测试骨架）

1. **基线与授权核对（阻塞后续所有编码）**：
   - 只读确认 `git status --short`、`git branch --show-current`、050 文件是否已提交。若 050 仍有未提交改动，向用户请求二选一决定（先为 050 做独立 commit，或用户自行处理后再开始 051），**AI 不擅自 commit/checkout**。
   - 检测 `9224` 端口占用；若被非智通进程监听，统一在 `ZHITONG_DEFAULT_CDP_PORT` 选用未占用端口（如 9225）并确认测试不硬编码冲突端口。
2. **登录态真实样本核实（一次性、只读网页、不写入用户库）**：
   - 需用户在独立的智通窗口完成登录后配合（若 Phase 0 时用户暂未登录，可先用**合成样本 + 明确标记未登录核实**推进纯逻辑编码，但在推广常量未冻结前 `PROMOTION_RULES` 保持空、不臆杀；必须在真机验收前完成登录样本核实并如实汇报）。
   - 提取两项事实并冻结进 `data/zhitong_filter_options.json` / `list_parser.py` / `tests/fixtures/zhitong/`：
     a) **推广标记字段**：比对同页 DOM 带推广标识卡片对应 `positionKey` 的 JSON 字段与相邻自然岗字段，确定精确判定规则（字段名 + 真值/枚举集合），写入 `promotion_verification.json`（脱敏，仅记录 positionKey 哈希前缀或样本序号与字段值，不记 Cookie）。若样本不足或字段歧义，宁可保守取「多重信号同时成立才判推广」的子集并在记录中注明。
     b) **字典与 URL 参数编码**：在已登录页内调用官网字典接口（参照官网 `common.getDictionary`），提取 `degree2`、`comType`、`comScale`、`industryV2`、`jobNew`/`tagJobs`、福利标签与经验 token（特别是「经验不限」「1年以下」对应的 `workyearRangeList` 值）以及多选参数分隔符（逗号 `,` 还是重复参数）、单选/排序默认值；裁剪为纯映射数据写入两个 `data/zhitong_*.json` 快照。
   - 用 Python 脚本一次性生成两个 JSON 快照（生成脚本可放临时目录不入库，入库的是冻结 JSON 快照本身与来源/版本元数据字段，保证打包与运行时只读本地 JSON）。
   c) **平台独立参数矩阵**：按 `contracts/platform-parameters.md` 逐项核对三家参数归属；智通侧标 `[待实测]` 的项必须在 Phase 0 回填，未回填的字段不得启用。
3. **既有契约基线测试**：改代码前先跑 `tests/test_platforms.py`、`tests/webui_store/test_store_migrations.py`、`tests/test_b096_flow_api.py`、`tests/test_b096_final_review.py` 并记录真实 pass/fail；grep 检查 `resolve_login_space`（真实入口；`resolve_cdp_port`/`resolve_profile_dir` 全仓不存在）/`location_api.py`/`ai_filters.py::_salary_hard_mismatch`/`resume_identity.py`/`ResultHistoryDrawer.vue` 是否在 050 改动列表中，把核实结论记入任务执行汇报。**2026-12-30 实测基线：246 tests / 1 fail（`test_discovery_view_respects_line_red_line`，`DiscoveryView.vue` 1203 行 > 1200 红线；HEAD 版本同为 1203 行、050 对该文件净 0 行，属基线既有红，不是 050 新引入），处置待用户决定：修复或书面记录豁免。**

### Phase 1：智通私有树枝模块与私有 runner（全 mock 聚焦测试，US1 核心）

- 实现顺序（依赖自底向上，标注 `[P]` 的任务文件互不重叠可并行）：
  1. 先写测试 RED（`test_zhitong_filters`、`test_zhitong_input_adapter`、`test_zhitong_list_parser`、`test_zhitong_detail_parser`、`test_zhitong_platform`），再实现 `filters.py`、`input_adapter.py`、`list_parser.py`、`detail_parser.py`、`platforms_zhitong.py`；
  2. `scripts/zhitong/cdp.py` + `search.py` + `detail.py` 配 `test_zhitong_search_runner.py`/`test_zhitong_detail_runner.py`（用假 CDP/evaluate 传输层注入返回录制 fixture，完全离线）；
  3. `ai_adapter.py` 与 `source.py`（`ZhitongCdpSource` + 工厂）配 `test_zhitong_source.py`。
- 本阶段结束只跑 `tests/test_zhitong_*.py` 中本阶段相关聚焦模块，不碰主干挂载文件（`platforms_zhitong.py` 自注册可在测试中显式 import 该模块后验证 `get_platform("zhitong")`，不需要先改 `platforms.py`）。

### Phase 2：后端树干注册与血管挂载（US1/US2/US4/US5 + 迁移）

- 按 `File Boundaries` 第 2、3 节白名单逐文件薄挂载；每完成一组挂载立即跑对应聚焦回归（`test_platforms.py`、`test_zhitong_platform.py`、迁移测试、去重测试、轮询/预检/历史/配置包聚焦测试）。
- 同步在 `tests/test_zhitong_integration.py` 验证 `selection="all"` 三轨、`latest_round.py` 对 `zhitong` 的识别、克隆参数、`stage`/`company_nature` 互斥、单向去重与 041 升级前备份。

### Phase 3：前端血管与三轨界面（US1/US2/US3）

- 先改 `types.ts` + `parallelFilterMapping.ts` + `discovery.ts` 并跑类型/映射聚焦测试；再改 composables 与组件、`DiscoveryView.vue`（净行数 ≤0）。
- 测试：新增 `zhitongPlatform.spec.ts`，在相关组件/composable 现有 spec 中追加智通用例；开发期只跑受影响 vitest 文件；`npx vue-tsc --noEmit` 可在类型改动完成后做一次类型收敛检查（不等同于最终 build 全量）。

### Phase 4：边界证明、模块地图登记与一次性最终门禁

1. 跑 `tests/test_zhitong_boundaries.py`（AST import 扫描、行数门禁、BOSS/智联黄金输出等价）与人工 `git diff` 核对黑名单文件 0 修改行；
2. 追加 `.specify/memory/constitution.md` 模块地图 051 新文件行（保留 050 条目）；
3. 向用户汇报准备进入最终门禁，说明将运行一次后端全量/前端 `npm test`/`npm run build`/卫生测试，并请求 `git add` 显式清单授权（用于卫生测试的 untracked 检查）；
4. 按 `Verification Gate` 各执行一次最终门禁，失败按失败清单聚焦返修、收敛后再确认；
5. 向用户提交简洁中文交付汇报（完成项、测试结果、diff 边界证据、真机验收待配合清单、打包智联既有漏配提醒），停下等待真机验收或下一步指令，**不擅自 commit/push**。

---

## Risks and Mitigations

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| **050 未落盘即并行编码**，互相覆盖或把 050 混进 051 diff | 极高（污染在途需求与 git 历史） | Phase 0 T001 硬阻塞门禁：050 必须先提交或用户明确指定隔离方案；未满足前 051 编码任务一律不开始；受限 050 文件 diff 行数上限校验 |
| **推广标记字段未经验证导致误杀普通岗或漏杀推广** | 中 | Phase 0 登录样本核实后才写 `PROMOTION_RULES`；核实前常量默认为空不剔除；单测同时覆盖「空规则不误杀」与「确认规则下精确剔除推广」；`promotion_verification.json` 留证 |
| **官网部分字典/多选参数编码与预期不符**（如 `workyearRangeList` 1年以下 token、多选分隔符） | 中 | Phase 0 从已登录官网字典接口与真实搜索请求 URL 核实后写入 JSON 快照与 `filters.py`；文档对未核实项明确标「待 Phase 0 实测核实」，不把猜测值写成既成事实；本地/AI 精筛作为第二道兜底 |
| **跨平台去重误把智通作为 BOSS/智联对手** | 高（直接污染老平台结果） | 显式 `DEDUPE_PEER_PLATFORMS` 常量表替换遍历 `KNOWN_PLATFORM_KEYS`；`test_zhitong_dedupe.py` 与 BOSS/智联黄金去重输出断言锁死 |
| **平台归一/工厂 `else` 把智通悄悄当 BOSS 或智联** | 高（智通串到 BOSS 端口/AI 字段） | 已识别并列出全部关键兜底点：`ai_filters.py` L64、`latest_round.py` L15、`frozen_browser_identity.py` L166、`core_api.py` L245、`settings_api.py` L347、`JobWorkspace.vue`/`jobFeedback.ts`/`ResultHistoryDrawer.vue` 等，全部改显式分支/查表并配测试 |
| **`pipeline_exec_details.py` 只回写 `jd` 导致详情 extra 丢失** | 中（公司性质/规模/行业详情补不上） | 在 `ZhitongCdpSource` 私有合并函数中把详情字段合并进传入的 `job` dict 的 `extra`/缺失顶层字段（与 L800 `e = dict(job)` 衔接），并通过 `on_detail_extra` 调 `store.update_job_extra` 持久化；0 改超限详情编排器 |
| **`input_hash` 与账号轮询子范围拆分校验冲突** | 中（轮询切账号时报 `source_input_drift`） | `input_hash` 只算范围键（不含 `start_page`/`existing_jobs`/筛选参数）；`compute_zhitong_plan_hash` 与 `apply_resume_fields` 严格按 `PlatformInputAdapter` 契约实现并用 `account_round_robin` 式子范围测试验证 |
| **端口 9224 被用户其他 Chrome/程序占用** | 中（串连错窗口或预检失败） | 默认 `9224` 常量化；Phase 0 查占用；预检校验 `/json/version` 与页面 profile/登录空间归属，冲突报错拒绝复用，绝不 kill 无关进程或退回 9222/9223 |
| **超限文件被改超线 / `DiscoveryView.vue` 行数增长** | 中（违反宪法 II 门禁） | 白名单明确净行数约束；每个阶段边界测试实测触碰文件行数；`DiscoveryView.vue` 模板改 `v-for` 合并减少行数 |
| **卫生测试失败（untracked、`getLogger`、静默 `except`、版本号）** | 中 | 编码纪律写死：`webui.logging_setup.get_logger`、无裸 `pass` 且 except 留痕、`pyproject.toml`/`package*.json` 版本号不动；最终门禁前征得授权按显式路径 `git add` 新文件 |
| **智联 `zhilian_city_codes.json` 在 `pyproject.toml` force-include 既有漏配** | 低（仅影响 wheel 打包智联城市快照，非 051 引入） | 本 Spec **不修**（避免越界改智联行为/配置）；只在最终交付汇报中作为既有问题单独提醒用户，由用户决定是否另开任务 |

---

## Complexity Tracking

无宪法违规需要豁免（不填违规豁免表）。

补充说明「为什么新增多个小模块而非全部塞进一个文件」：
- 若把列表解析、详情解析、筛选映射、AI adapter、CDP 适配器全塞进一个 `zhitong.py`，将超过宪法 800 行红线并失去职责单一性；
- 拆为 `webui/zhitong/` 下 7 个职责单一的小文件（每个 150~480 行）+ 注册模块 `platforms_zhitong.py` + `scripts/zhitong/` 3 个浏览器侧脚本，既保证每个文件远低于 600 预警线，又使 import 边界扫描、单独 mock 单测与并行开发 `[P]` 任务互不干扰。
