# Tasks: 接入第五平台猎聘（054）

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Research**: [research.md](./research.md) | **Preconditions**: [preconditions.md](./preconditions.md)

**范围**: 本文件定义任务与前置门禁；Phase 0 已获用户授权并完成，T001–T070 已实施并通过聚焦回归。

**状态（2027-01-02）**: Phase 0 P001–P006 全部完成（P006 已获用户授权并确认树干窄挂载）；T001–T070 已完成（实现、聚焦回归与交叉审查修复均已落地，版本 1.12.0）；T071 已完成单平台真机一轮（列表 + 企业/猎头详情 + 公开 HTTP 接口，见 [e2e-evidence.md](./e2e-evidence.md)），「全部」五轨同轨真机测试经用户 2027-01-02 明确授权跳过；T072 已完成（后端全量 4207 用例通过、前端 93 文件 1855 用例通过、`npm run build` 与卫生检查通过）。全部任务已收口。

**图例**: `[P]` 可并行；`[US1]`…`[US8]` 为任务阶段标签，映射见文末。每项先写失败测试，再写最小实现。

---

## Phase 0：Pre-054 前置（不属 054 实施）

> 详见 [preconditions.md](./preconditions.md)。A 类复核通过；B1–B4 已完成（2027-01-02 登录态真机核实与证据留存）；B5 已完成（用户已确认树干窄挂载例外并明确授权全量实施）。

- [x] P001 复核 052 平台注册表脚手架仍成立：`webui/platform_specs.py` 唯一装配注册表、三处平台键元组从 `platform_keys()` 派生、懒加载工厂/迁移注册表、`webui/src/platformRegistry.ts` 前端唯一注册点（见 preconditions.md A1–A6）
- [x] P002 复核干净基线：HEAD `da5ad45`、版本 `1.11.4`、无旧 054 实现残留、端口 9226 空闲（见 preconditions.md A7–A8）
- [x] P003 **用户本人登录猎聘账号**：用户已在独立 Chrome profile（`.chrome-profiles/liepin-verify`，CDP 9226）手动完成登录；确认搜索页、列表/字典接口、两类详情页可用，探测期间未触发风控/登录墙/验证码（preconditions.md B1）
- [x] P004 登录态真机重新采集平台事实：列表/字典接口、请求头与请求体（含跨子域 CORS/credentials）、分页与越界异常、列表字段、两类详情页 DOM/JD、筛选参数收窄效果、完整城市表（370 城市）、风控/反调试线索已核实；脱敏证据已留存到 `tests/fixtures/liepin/`：`cond_init.json`、`city_codes.json`、`search_job_page_0.json`、`detail_enterprise.json`、`detail_headhunter.json`、`observed_filter_probe.json`（已脱敏，不含 Cookie/账号/个人数据）（preconditions.md B2）
- [x] P005 补齐树叶清单并冻结契约：已更新 `spec.md`、`contracts/platform-parameters.md`、`data-model.md`、`research.md`；每项写清来源与核实日期；`salaryCode` 未收窄（首版不下发、本地硬筛）、`compKind` 无法从卡片核实（首版不纳入）、`currentPage` 越界异常已标注实现约束（preconditions.md B3）
- [x] P006 用户逐项确认 Plan 中列明的树干窄挂载例外（`AGENTS.md:33`：`webui/platforms.py` try-import、`webui/store_migrations.py` + 平台无关薄壳 `webui/store_migrations_v11.py`、`webui/store_migrations_v1.py` 追加 `<43` 守卫、主题 token CSS），并明确授权进入具体实施（preconditions.md B5；2027-01-02 已获用户授权并确认）

## Phase 1：Setup（共享前置）

- [x] T001 确认 `.specify/feature.json` 指向 `specs/054-add-liepin-platform`，`tests/fixtures/liepin/` 与 `data/` 目录存在
- [x] T002 [P] 由登录态重采的官方 `cond-init` 证据生成 `data/liepin_filter_options.json`：只写核实字段与码值，带 `source`、`verified_at`；不写 `jobKind` 等未核实字段
- [x] T003 [P] 由官方城市字典/官方页面重采生成 `data/liepin_city_codes.json`：只存城市级，不存区县；全国处理方式按核实结果记录
- [x] T004 [P] 生成/补齐脱敏 fixture：以已留存的登录态证据 `search_job_page_0.json`、`cond_init.json`、`city_codes.json`、`detail_enterprise.json`、`detail_headhunter.json`、`observed_filter_probe.json` 为基础，补边界与异常样本 `list_page_1.json`、`list_page_20_last.json`、`list_page_21_overflow.json`（越界异常全量，用于测试禁止请求/截断）、`true_zero.json`、`all_duplicate_page.json`、`card_anomalies.json`、`invalid_structure.json`、`api_error_1400.json`、`api_risk_zero.json`、`verification_captcha.json`、`login_wall.json`、`about_blank.json`、`rate_limit_text.json`、`detail_verification.json`（场景必须覆盖；逐项脱敏检查，不得含 Cookie/账号/个人数据）
- [x] T005 [P] `tests/test_liepin_filters.py` 快照校验：数量、必填字段、无重复 code、行业叶子规则、无未核实字段
- [x] T006 [P] `pyproject.toml` 登记 `data/liepin_*.json`；写 `tests/test_liepin_packaging.py` 的 wheel 内容失败测试

## Phase 2：Foundational（阻塞所有故事）

- [x] T007 `webui/platform_specs.py` 追加 `liepin` PlatformSpec：key/显示名「猎聘」/短标签/端口 9226/profile 后缀 `.liepin`/registration_module/工厂路径/迁移模块与版本 43/去重对手 `(boss, zhilian, zhitong, qiancheng)`/快照键/专属筛选键（工厂与迁移模块由 T008/T012/T022 创建，追加元数据即可导入）；配套 `tests/test_liepin_dedupe.py` 断言猎聘四对手、四平台对手不变、缺对手配置必须失败；写「未知平台不回退 BOSS」失败测试
- [x] T008 [P] 新建 `webui/platforms_liepin.py`：注册、筛选 schema、城市目录、URL 归一、`.liepin` 登录空间；`webui/platforms.py` 追加 `platforms_liepin` try-import 与 re-export（树枝缺失可启动）；配套 `tests/test_liepin_platform.py` 验证平台键/显示名/端口/profile/URL 归一/登录空间
- [x] T009 [P] 新建 `webui/liepin/__init__.py`（只写树枝包说明，不导入子模块）
- [x] T010 [P] 实现 `webui/liepin/filters.py`：快照加载、远端参数映射、城市查询、行业叶子/大类、标签查询；配套 `tests/test_liepin_filters.py` 通过
- [x] T011 [P] 实现 `scripts/liepin/urls.py`：官方域名 allowlist、企业职位/猎头职位两类 URL 归一、计划输入 hash；配套 `tests/test_liepin_urls.py`
- [x] T012 新建 `webui/liepin/migration.py`（树枝）与 `webui/store_migrations_v11.py`（树干平台无关薄壳，镜像 v10，树枝缺失不落版本）（迁移 43：CHECK 放宽、存量预检、表重建、依赖通用 `migration_backup`）；`webui/store_migrations.py` 接入 v11 mixin；`webui/store_migrations_v1.py` 追加 `current < 43` 守卫；配套 `tests/test_liepin_migration.py`、`tests/test_migration_backup.py`
- [x] T013 [P] 后端测试骨架 `tests/test_liepin_boundaries.py`：扫描树干平台名/码值、树枝互相 import、跨平台叶子隔离；在 `tests/tiers.py` 登记新增测试模块与依赖标签；确认 `tests/test_platform_coverage_matrix.py` 的 15 维阻断项覆盖猎聘（`cities` 非空、`exclusive_keys` 等于非公共 schema 字段、`LIEPIN_MAPPING` 标签合法、前后端平台列表一致、打包 hiddenimports），按需同步 `tests/coverage_manifests/baselines.py`（`TRUNK_PLATFORM_TOKENS`、`NEW_PLATFORM_TOKENS`、`TRUNK_PRIVATE_CODE_TOKENS`）
- [x] T014 [P] 平台查表接线测试 `tests/test_liepin_app_wiring.py`：容量、最新轮、AI 过滤器、条件快照往返（旧四平台快照不变）、未知平台显式报错/不回退 BOSS

## Phase 3：US1 单平台独立跑通（P1，MVP）

**目标**: 在登录态真机核实完成的前提下，用猎聘单平台抓取关键词 + 城市 1–2 页，岗位入库并在结果页可见。
**独立验收**: 自动化聚焦测试全通过；真机部分归 Phase 12（必须先登录）。

- [x] T015 [P] [US1] 实现 `scripts/liepin/cdp.py`：直接以目标 URL 新建标签（`/json/new?url=` 或等价直接创建）、页面会话、求值、后台详情标签、超时与错误分类；配套 `tests/test_liepin_search_runner.py`、`tests/test_liepin_detail_runner.py`
- [x] T016 [P] [US1] 实现 `scripts/liepin/search.py`：预检（登录墙/验证码/空白页/限流）、页内 fetch 构造与公开头、`currentPage` 分页 runner、平台上限归因、信号分类；配套 fixture 测试
- [x] T017 [P] [US1] 实现 `webui/liepin/list_parser.py`：卡片字段映射、URL 归一、重复/非法卡片计数、页内计数；配套 `tests/test_liepin_list_parser.py`
- [x] T018 [P] [US1] 实现 `webui/liepin/detail_parser.py`：两类详情载荷 → JD + 标准字段，风控信号优先；配套 `tests/test_liepin_detail_parser.py`
- [x] T019 [P] [US1] 实现 `webui/liepin/input_adapter.py`：计划项、输入 hash、断点字段、白名单校验（全国码/城市/页码）；配套 `tests/test_liepin_input_adapter.py`
- [x] T020 [P] [US1] 实现 `webui/liepin/ai_adapter.py`：AI 筛选字段/薪资/行业适配；独占键返回空集；配套 `tests/test_liepin_ai_adapter.py`
- [x] T021 [US1] 实现 `webui/liepin/source_support.py`：常量、信号映射、脱敏日志、默认粗筛读取、登录态缓存
- [x] T022 [US1] 实现 `webui/liepin/source.py` 与工厂：`LiepinCdpSource` 实现 `JobSource`；`fetch_list` 走页内列表；`fetch_detail`/`fetch_details_batch` 走详情后台标签读取（测试注入 runner）；配套 `tests/test_liepin_source.py`
- [x] T023 [US1] 实现 `scripts/liepin/detail.py`：详情预检、后台标签直开读取与批量详情 runner；配套 detail runner 测试
- [x] T024 [US1] 验证注册表工厂装配：`build_cdp_source("liepin", ...)` 返回猎聘 source 且不落 BOSS 默认分支；`resolve_platform_input_adapter("liepin")` / `resolve_platform_ai_adapter("liepin")` 可加载（注册元数据在 T007/T008/T022 完成）；配套失败测试
- [x] T025 [US1] 后端集成：`/api/platforms`、`/api/options`、`/api/filter-labels`、`/api/result-history` 支持猎聘；`tests/test_liepin_integration.py` 验证提交单平台并入库
- [x] T026 [US1] 前端注册：`webui/src/platformRegistry.ts`（PLATFORM_KEYS/BADGE_STYLES/LABELS/SHORT_LABELS/FILTER_BRANCHES/URL_NORMALIZERS）、`webui/src/liepin/filterMapping.ts`（必须导出 `LIEPIN_MAPPING` 供 053 矩阵校验标签合法性）、`webui/src/liepin/url.ts`
- [x] T027 [US1] 主题与前端测试：`webui/src/themes/base/theme.css`（light/dark token、ai-insight、jd-content）、`webui/src/themes/kaleido/theme.css`；`webui/src/__tests__/liepinFilterMapping.spec.ts`、`liepinProgress.spec.ts`；更新 `platformCoverage.spec.ts`、`platformVisualCoverage.spec.ts`、`types.spec.ts` 等受影响的四平台断言

## Phase 4：US2 全部五轨并行（P1）

**目标**: 「全部」= BOSS + 智联 + 智通 + 前程无忧 + 猎聘五轨并行且互不影响。
**独立验收**: 五轨同时运行，单轨暂停/继续/终止/重试只作用于本轨；猎聘轨异常不终止其他四轨。

- [x] T028 [US2] `tests/test_liepin_parallel.py`：五轨 `selection="all"` 展开、单轨暂停/继续/终止/失败重试、单轨异常隔离（猎聘轨注入登录墙/验证码/风控）
- [x] T029 [US2] 五轨资源隔离：验证现有注册表派生已覆盖 9226 / `.liepin` 的独立端口与 profile、打开/关闭/删除保护、冲突检查、冻结身份核对与账号轮换（预期无需修改树干；若测试失败先暂停并获确认后再最小修改）
- [x] T030 [US2] 前端五轨进度与平台选择/并行流程注册查表（只注册/查表，不写猎聘业务到旧文件）；补五轨进度测试
- [x] T031 [US2] 猎聘轨提交前/运行中的登录态处理：未登录或遇登录墙/验证码时如实停工并提示用户登录，不自动绕过；配套测试

## Phase 5：US3 实时数据诚实（P1）

**目标**: 成功、真正 0 结果、平台上限、登录墙/验证码/风控、结构异常、空白页、详情缺失都能如实展示。
**独立验收**: 末页/平台上限场景显示「平台上限」而不是「暂无岗位」且不请求越界页；验证/风控显示对应原因并停工；结构异常显示失败。

- [x] T032 [US3] 映射 `SourceOutcome`：success / empty / partial / failed / verification_required / paused
- [x] T033 [US3] 空结果证据：关键词、城市、页码、响应摘要；用 `true_zero.json` 验证真正 0 结果
- [x] T034 [US3] 平台上限归因与越界防护：以响应 `pagination.totalPage` 截断（`0 <= currentPage < totalPage`），禁止请求越界页（`currentPage=21` 异常全量样本仅用于负向测试），到达末页返回正确 reason；`tests/test_liepin_search_runner.py`
- [x] T035 [US3] 登录墙、验证码、风控 `flag:0`、限流文案、`about:blank` 映射到对应错误/验证状态并整轨停工，不自动绕过；配套 fixture 测试
- [x] T036 [US3] 结构异常/字段缺失/参数错误（`-1400` 等）返回 `invalid_output`，不静默入库
- [x] T037 [US3] 详情失败/超时/遇验证/空正文：按信号处理并如实记录详情缺失，不伪造 JD
- [x] T038 [US3] 前端进度与错误提示测试（如 `liepinProgress.spec.ts`）：平台上限、登录失效、验证拦截、结构异常状态可见且文案正确
- [x] T039 [US3] 全重复页防死循环、分页边界（首屏/末页/超上限）测试覆盖

## Phase 6：US4 结果、历史、导出、继续筛选、重抓、反馈（P1）

**目标**: 猎聘岗位打通结果页、历史抽屉、继续筛选、重抓、CSV 导出、岗位反馈与原链接。
**独立验收**: 五平台混合结果中猎聘岗位不丢失，筛选/历史/导出/反馈/外链全部可用且老平台不变。

- [x] T040 [US4] 验证 `webui/results_api.py`、`webui/result_history_api.py` 已有注册表派生（`platform_keys()`）对 `liepin` 生效（预期无需改树干），补五平台混合结果/历史回归断言
- [x] T041 [US4] 验证继续筛选/重抓查表派生对 `liepin` 生效（`webui/pipeline_jobs_api.py`、`webui/store_runs.py`、`webui/flow_service.py` 预期无需修改），补重抓走 `fetch_details_batch` 的测试
- [x] T042 [US4] 验证 `webui/result_export.py` 对 `liepin` 派生生效（预期无需改树干），补 CSV 导出保留猎聘岗位断言
- [x] T043 [US4] 验证 `webui/result_feedback_backfill.py`、`webui/job_feedback_api.py` 对 `liepin` 派生生效（预期无需改树干），补反馈保存/回填测试
- [x] T044 [US4] 验证外链与反馈由前端 URL normalizer/平台注册表派生：只放行猎聘官方域名，未知平台不回退 BOSS；补前端/后端测试（若需改动 `jobFeedback.ts` 等树干文件先暂停获确认）
- [x] T045 [US4] 验证前端结果/历史/筛选/反馈/配置包查表挂载对 `liepin` 生效（`discoveryResultSource`、`useSearchDraftSlots`、`useLocationDraft`、历史抽屉、一键筛选等只查注册表）；补前端测试，若发现遗漏先暂停确认
- [x] T046 [US4] 猎聘岗位结果页、历史抽屉、继续筛选、重抓、反馈、原链接验证测试通过

## Phase 7：US5 浏览器账号空间与登录态（P2）

**目标**: 猎聘独立 profile、端口、登录态、账号弹窗与删除保护。
**独立验收**: `.liepin` profile 与 9226 端口不与其他平台争用；删除猎聘账号不影响其他平台；登录提示明确。

- [x] T047 [US5] 验证 `webui/pipeline_exec_chrome.py` known_profiles、`webui/platforms_checks.py` 端口冲突、`webui/account_round_robin_sources.py` 已由 `PLATFORM_SPECS`/`derive_profile_dir` 派生覆盖 9226/`.liepin`（预期无需改树干，若失败先暂停确认），补五平台资源隔离测试
- [x] T048 [US5] 验证 `webui/frozen_browser_identity.py` 已按注册表解析猎聘冻结身份/profile/端口（预期无需修改），补猎聘冻结身份测试
- [x] T049 [US5] 验证 `webui/settings_api.py` 删除保护已按 `PLATFORM_SPECS` 派生覆盖 9226/`.liepin` 且不误删其他平台 profile（预期无需改树干），补测试
- [x] T050 [US5] 登录态由用户本人维护：日志/代码不保存不回显账号密码或 Cookie；登录失效提示用户重新登录；补脱敏日志测试与 fixture 脱敏检查（不得含 Cookie/账号/个人数据）
- [x] T051 [US5] 验证前端「浏览器账号」弹窗与账号入口按注册表显示猎聘登录引导（需要登录时明确提示）；补前端测试（预期无需改旧组件，若需改动先暂停确认）

## Phase 8：US6 平台配置包（P2）

**目标**: 配置包/条件快照支持 `liepin`，旧四平台配置包与草稿恢复不变。
**独立验收**: 保存含猎聘筛选值的配置包可完整恢复；旧四平台快照原样可用；未知平台显式报错。

- [x] T052 [US6] 验证 `webui/search_packages.py` 已由 `platform_keys()` / `PLATFORM_SPECS` 派生猎聘槽位、快照键与专属键（预期无需改树干，若失败先暂停确认），补旧四平台快照不变断言
- [x] T053 [US6] 配置包保存/载入/校验测试：未知平台显式报错、缺平台时按规则补齐、损坏包拒绝；配套测试
- [x] T054 [US6] 验证前端配置包面板与草稿初始化按注册表支持猎聘槽位；补前端测试（预期无需改旧组件，若需改动先暂停确认）
- [x] T055 [US6] 新旧配置包往返验证测试通过

## Phase 9：US7 老库升级（P3）

**目标**: 迁移 43 升级老库，历史四平台数据可读、可回滚、有备份。
**独立验收**: 42→43 自动升级成功，四平台行/索引/外键不变，迁移前备份存在且可恢复。

- [x] T056 [US7] 在 T012 已实现迁移 43 的基础上，补四平台老库 42→43 升级集成 fixture：升级成功、备份判定、表重建保留行/索引/外键、未知平台拒绝；`tests/test_liepin_migration.py`
- [x] T057 [US7] 验证迁移 43 薄壳与备份（T012/T056 产物）：`webui/store_migrations_v11.py` 调用 `run_platform_migration(43, conn)`，树枝缺失不落版本；补/对齐 `tests/test_migration_backup.py`、`tests/webui_store/test_store_migrations.py` 断言（预期无需改产品代码）
- [x] T058 [US7] 升级后历史结果/流程可读，老数据不变；迁移前后比对测试通过

## Phase 10：US8 打包、文档与版本（P3）

**目标**: 打包包含猎聘快照，README/模块地图/版本/CHANGELOG 同步，前端可构建。
**独立验收**: wheel/EXE 含 `data/liepin_*.json`；README 与模块地图含猎聘；版本位置一致；`npm run build` 通过。

- [x] T059 [US8] `packaging/career_scout.spec`、`packaging/career_scout_macos.spec` 收集 `data/liepin_*.json` 与 hiddenimports；补 wheel/打包内容测试
- [x] T060 [US8] `README.md` 平台列表、账号说明、外链说明、文件结构同步猎聘；补文档检查
- [x] T061 [US8] `.specify/memory/constitution.md` 模块地图追加 liepin 条目（追加式）
- [x] T062 [US8] 版本提升：按用户确认的版本执行 `scripts/bump_version.py`（`minor` 或 `--set`），同步 `pyproject.toml`、`webui/package.json`、`webui/package-lock.json`、`uv.lock`、`scripts/boss_cdp_raw.py`、`tests/test_desktop_shell.py`、`README.md` 标题与 CHANGELOG（只写用户可感知变化）
- [x] T063 [US8] 前端 `npm run build` 通过；构建产物检查与版本一致性检查

## Phase 11：Polish 与边界

- [x] T064 [P] 树干扫描与 053 平台覆盖矩阵：非 `liepin` 文件不出现猎聘私有码值、字段名、平台特例；`tests/test_liepin_boundaries.py`；`tests/test_platform_coverage_matrix.py` 猎聘 15 维阻断项全部通过（含 `cities` 非空、`exclusive_keys` 等于非公共 schema 字段、`LIEPIN_MAPPING` 标签合法、前后端平台列表一致、打包 hiddenimports）；`tests/coverage_manifests/baselines.py` 基线同步
- [x] T065 [P] 树枝隔离：`webui/liepin/*`、`scripts/liepin/*`、`webui/platforms_liepin.py` 不 import BOSS/智联/智通/前程无忧专属模块；AST import 扫描
- [x] T066 [P] 跨平台叶子隔离矩阵：A 平台码值不出现在 B 平台映射/选项/快照；换掉猎聘叶子，四平台输出差异为 0
- [x] T067 [P] 老平台零改动核查：四平台抓取/筛选专属文件 Git diff 行数为 0；老平台计划项/profile/端口/筛选映射/快照黄金等价
- [x] T068 新文件体量与红线：Python ≤800 行（目标 ≤600）、迁移薄壳 ≤30 行、Vue 不新增超限组件、门面只组装/re-export
- [x] T069 同步既有测试硬编码四平台名单为五平台（按实际受影响清单：`test_platforms.py`、`test_architecture_boundaries.py`、`test_qiancheng_*`、`test_zhitong_*`、`test_b096_flow_*`、`test_flow_*`、`test_047_history_lifecycle.py`、`test_latest_round.py`、`test_perf_history_summary.py`、`tests/webui_store/test_store_migrations.py`、`tests/coverage_manifests/baselines.py` 等）
- [x] T070 聚焦回归：所有 `test_liepin_*`、`test_migration_backup` 与直接受影响的老平台测试通过

## Phase 12：真机验收与交付链门禁（独立执行）

- [x] T071 真机验收（必须在用户本人已登录的猎聘专用浏览器环境）：单平台一轮 +「全部」五轨一轮，确认结果页、历史、导出、继续筛选、重抓、反馈、原链接；记录通过/失败/未执行项；若遇登录墙/验证码/风控如实记录并停工，不绕过；**自动化打桩与全 mock 测试不作为真机验收依据**。→ 2027-01-02 已执行并记录单平台真实一轮（列表 42 条、企业/猎头详情与 JD、公开 HTTP `/api/execute-search` + `/api/job-detail` 全部通过）；「全部」五轨同轨真机测试经用户 2027-01-02 明确授权跳过（用户原话明确授权跳过多平台同轨真机测试），由五轨自动化测试覆盖；详见 [e2e-evidence.md](./e2e-evidence.md)。
- [x] T072 交付链收敛后一次干净门禁：后端全量 `uv run python -m unittest discover -s tests -t .`（含 `tests.test_platform_coverage_matrix` 猎聘 15 维阻断项全部通过）、前端全量 `npm test`、`npm run build`、`uv run python -m unittest tests.test_repo_hygiene`、`git diff --check`、`git status`

---

## Story Mapping（tasks → spec）

| tasks 标签 | spec 用户故事/FR | 说明 |
|---|---|---|
| US1 | US1 | 单平台完整闭环 |
| US2 | US2 | 五轨并行 |
| US3 | US1（进度/上限/验证/详情失败） | 结果诚实 |
| US4 | US4 | 去重对手表（T007 测试落地）+ 结果/历史/导出/反馈 |
| US5 | US3（账号与登录） | 独立浏览器空间与登录提示 |
| US6 | US3（配置包） | 配置包兼容 |
| US7 | US5（迁移） | 老库升级 |
| US8 | FR-018/FR-032/FR-034 + US3 | 打包/模块地图/文档/版本 |
| Polish | US5/FR-029/FR-030/FR-036~FR-038 | 边界、叶子隔离、覆盖矩阵、门禁 |

## Dependencies

```text
Phase 0（P001–P006，B5 未完成不得开始 T001）→ Phase 1 → Phase 2
Phase 2 → US1（T015–T027）
US1 → US2（T028–T031）
US1 → US3（T032–T039）
US1 → US4（T040–T046）
Phase 2 → US5（T047–T051）、US6（T052–T055）、US7（T056–T058）
US4 + US5 + US6 + US7 → US8（T059–T063）
全部 → Polish（T064–T070）→ 真机验收（T071）→ 交付链门禁（T072）
```

- US2、US3、US4 可在 US1 完成后并行。
- US5、US6、US7 只依赖 Phase 2，可与 US2–US4 并行。
- US8 必须等 US4–US7 收敛后执行。
- 真机验收必须在所有实现任务完成且用户登录态可用时执行；未执行则保持 `[ ]`（用户明确授权跳过的范围除外，须在任务记录中注明授权）。

## Parallel Execution Examples

**US1 并行组**
- T015 CDP、T017 列表解析、T018 详情解析、T019 输入适配、T020 AI 适配、T016 搜索 runner 可同时进行。
- T021/T022 依赖 T015–T020 完成后串行；T023 依赖 T015/T018。

**US2/US3/US4 并行组**
- 五轨装配（T028–T031）、实时诚实（T032–T039）、结果/历史/导出/反馈（T040–T046）三组互不共享核心文件，可在 US1 后并行。

**Polish 并行组**
- T064 树干扫描、T065 树枝隔离、T066 叶子矩阵、T067 老平台零改动可并行。

## Implementation Strategy

- **前置**: Phase 0 全部完成后才开始 T001；P001–P005 已完成（2027-01-02），**P006（用户确认树干窄挂载例外并授权实施）尚未完成**；未授权不进入具体实施。
- **MVP**: Phase 1 + Phase 2 + US1（T001–T027），在登录态真机证据支撑下跑通单平台。
- **增量**: US2 → US3 → US4 接上全部功能；US5/US6/US7 补账号、配置包、迁移；US8 收口。
- **测试纪律**: 每个任务先写失败测试；开发期只跑聚焦测试；交付链收敛后一次全量。
- **诚实门禁**: 未核实平台事实不写实现；真机未执行不勾 T071（用户明确授权跳过的范围除外，须注明授权）；全 mock 测试不等同真机验收；禁止把任务提前勾成完成。
