# Tasks: 接入第四平台前程无忧（052）

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Research**: [research.md](./research.md)

**范围**: 只生成任务，不进入实施。每项先写失败测试，再写最小实现。

**图例**: `[P]` 可并行；`[US1]`…`[US8]` 为任务阶段标签，映射见文末。

> **回填说明（2026-12-31）**：代码实现、聚焦测试与边界测试已收敛；任务逐项回填完成。
> 真机验收按 SC-009 单独执行，不以自动化打桩替代。
> T030/T031 的前端树枝最终以“通用组件 + `qiancheng/filterMapping.ts` + `qiancheng/url.ts`”
> 落地，未新建计划中的 5 个专有文件；交付形态以本条为准。

---

## Phase 0：Pre-052 前置（不属 052 实施）

> 详见 [preconditions.md](./preconditions.md)。以下 A 类完成并验收后才允许 T001；B 类仍在后续 Phase 挂载。

- [x] P001 建立 `PlatformSpec` 注册表：key、显示名、筛选 schema、城市、input_adapter、ai_adapter、source_factory、migration、profile、端口、去重对手、配置包键；配套 `tests/test_platform_registry.py`
- [x] P002 删除三份手写平台元组：`platforms_schema.py:17`、`execution_config.py:433`、`store_flow_core.py:12` 改为 `platform_keys()` 派生；配套一致性测试
- [x] P003 合并 `platform_input_adapter.py:180` 与 `ai_platform_adapter.py:429` 的 `_LAZY_*` 字典为一个注册表能力加载器；保留懒加载，消除循环导入压力
- [x] P004 迁移注册表：`store.py:198`、`store_migrations_v9.py:7` 不再直接 import `zhitong_migration`；改为登记 + 懒加载 + 分支缺失跳过；配套删树枝迁移测试
- [x] P005 `app.py:267-286` 的 source 工厂改为查注册表，删除 `if platform == "zhitong"` 分支类特例
- [x] P006 前端注册表：`webui/src/platformRegistry.ts` 派生 `Platform` 类型、`PLATFORMS`、显示名、平台色、档位映射加载器；公共文件只查注册表
- [x] P007 边界验收：fixture 假平台只加注册项即可通过；删除 `webui/zhitong/` 后启动、迁移、结果读取不崩；树干扫描无平台名/码值；三平台黄金样本差异为 0
- [x] P008 确认并更新 AGENTS.md 规则口径：新增平台只允许改唯一注册点，其他树干文件零改动（需用户确认）
- [x] P009 输出前置验收报告：A 类逐项通过/失败/未执行，B 类留给 052
- [x] P010 051 收口提交/合并（需用户明确授权；未授权不执行）

## Phase 1：Setup（共享前置）

- [x] T001 确认 `.specify/feature.json` 指向 `specs/052-add-qiancheng-platform`，且 `data/`、`tests/fixtures/qiancheng/` 目录存在
- [x] T002 [P] 从真机字典证据生成 `data/qiancheng_filter_options.json`：薪资 12、年限 6、学历 7、规模 7、性质 11、行业叶子；**不写工作类型**；每项带 code/label/source/verified_at
- [x] T003 [P] 从真机 `d_area` 生成 `data/qiancheng_city_codes.json`：只存省级与城市，**不存区县**；全国用 `city_code=null`，不定义哨兵码
- [x] T004 [P] 生成脱敏 fixture：`list_page_1.json`、`list_page_50.json`、`list_page_51_empty.json`、`true_zero.json`、`all_duplicate_page.json`、`invalid_structure.json`、`verification_waf.json`、`promotion_expire.json`
- [x] T005 [P] 在 `tests/test_qiancheng_filters.py` 写快照校验失败测试：数量、必填字段、无重复 code、行业仅叶子码、无区县、无工作类型
- [x] T006 [P] 在 `pyproject.toml` 登记 `data/qiancheng_*.json`，并写 `tests/test_qiancheng_packaging.py` 的 wheel 内容失败测试

## Phase 2：Foundational（阻塞所有故事）

- [x] T007 在 `webui/platforms_schema.py` 加入 `qiancheng` 到 `KNOWN_PLATFORM_KEYS`、平台顺序、显示名映射；写“未知平台不再回退 BOSS”的失败测试
- [x] T008 [P] 新建 `webui/platforms_qiancheng.py`：key、显示名「前程无忧」、短标签「前程」、官方域名、profile 后缀、筛选 schema、城市目录、URL 归一；此阶段不写 source 工厂
- [x] T009 [P] 新建 `webui/qiancheng/__init__.py`，只写树枝包说明，不导入子模块
- [x] T010 [P] 实现 `webui/qiancheng/filters.py`：快照加载、远端参数映射、城市查询、标签查询；配套 `tests/test_qiancheng_filters.py` 通过
- [x] T011 [P] 实现 `scripts/qiancheng/urls.py`：官方域名 allowlist、`jobHref` 归一、计划输入 hash；配套 `tests/test_qiancheng_urls.py`
- [x] T012 新建 `webui/migration_backup.py`（通用备份阈值/判定），改 `webui/store.py` 引用它，改 `webui/zhitong_migration.py` 只做备份判定抽取；配套 `tests/test_migration_backup.py`，覆盖 41→42 必须备份
- [x] T013 新建 `webui/qiancheng_migration.py` 与 `webui/store_migrations_v10.py`：迁移 42 放宽 `flows.selection`、`flow_tracks.platform` CHECK，含预检、一致性备份判定、表重建、索引/外键核对；配套 `tests/test_qiancheng_migration.py`
- [x] T014 在 `webui/store_migrations.py` 注册迁移 42，历史迁移文件零改动
- [x] T015 在 `webui/platforms_registry.py`、`platforms_checks.py`、`platforms_filters.py`、`platforms_urls.py`、`latest_round.py` 加入查表挂载，未知平台显式报错或标未知；配套 `tests/test_qiancheng_app_wiring.py`
- [x] T016 在 `webui/ai_platform_adapter.py`、`webui/ai_filters.py`、`webui/platform_input_adapter.py` 加入 `qiancheng` 查表，禁止回退 BOSS；配套失败测试
- [x] T017 在 `webui/cross_platform_dedupe.py` 增加 `qiancheng → (boss, zhilian, zhitong)`；三平台对手保持 `boss→(zhilian,)`、`zhilian→(boss,)`、`zhitong→(boss,zhilian)`；配套“缺配置即失败”测试
- [x] T018 更新 `webui/app_support.py` 平台容量与账号空间，补 `tests/test_qiancheng_app_wiring.py` 用例
- [x] T019 [P] 前端树干：`webui/src/types.ts`、`webui/src/discovery.ts`（显示名唯一权威）、`webui/src/parallelFilterMapping.ts`（只加注册/查表，不写 51job 码值），补编译级失败测试
- [x] T020 [P] 建立“树叶隔离”测试骨架：`tests/test_qiancheng_boundaries.py` 扫描树干平台名/码值、树枝互相 import、A 平台码值出现在 B 平台

## Phase 3：US1 单平台独立跑通（P1，MVP）

**目标**: 关键词 + 上海，抓 1–2 页，岗位入库并在结果页可见。
**独立验收**: 游客态与登录态各跑一遍；结果页出现前程无忧岗位，JD 非空，老平台无变化。

- [x] T021 [P] [US1] 实现 `scripts/qiancheng/cdp.py`：连接 9225、页面求值、后台标签、超时与错误分类；配套 `tests/test_qiancheng_search_runner.py`
- [x] T022 [P] [US1] 实现 `scripts/qiancheng/search.py`：预检、页内同源请求、`pageNum` 分页、50 页/`totalCount>=1000` 终止、平台上限归因、验证信号识别；配套 fixture 测试
- [x] T023 [P] [US1] 实现 `webui/qiancheng/list_parser.py`：列表行映射、JD、URL、推广/过期计数、结构异常返回 `invalid_output`；配套 `tests/test_qiancheng_list_parser.py`
- [x] T024 [P] [US1] 实现 `webui/qiancheng/input_adapter.py`：计划项、输入 hash、简历字段套用、白名单校验；配套 `tests/test_qiancheng_input_adapter.py`
- [x] T025 [P] [US1] 实现 `webui/qiancheng/source_support.py`：常量、信号映射、脱敏日志、依赖装配
- [x] T026 [US1] 实现 `webui/qiancheng/source.py` 与工厂：`QianchengCdpSource` 实现 `JobSource`；`fetch_detail`/`fetch_details_batch` 不发请求，返回列表 JD 或空；配套 `tests/test_qiancheng_source.py`
- [x] T027 [US1] 在 `webui/app.py` 的 `_make_cdp_source` 增加 `qiancheng` 显式分支；`resolve_source("qiancheng")` 不得落入 BOSS；配套失败测试
- [x] T028 [US1] 在平台注册表注册 `qiancheng` source 工厂，跑通单平台提交
- [x] T029 [US1] 后端集成：`webui/flow_service.py`、`flow_track_operations.py`、`store_flow_*.py` 允许 `qiancheng`，提交单平台并入库；配套 `tests/test_qiancheng_integration.py`
- [x] T030 [US1] 新建前端树枝：`webui/src/qiancheng/platformMeta.ts`、`filterMapping.ts`、`useQianchengDiscovery.ts`、`QianchengFilterPanel.vue`、`QianchengResultCells.vue`；`theme.css` 只加平台色变量
- [x] T031 [US1] 前端挂载：`DiscoveryView.vue` 只做挂载，允许因此微弱超 1200；不写业务逻辑；配套 `webui/src/__tests__/qianchengPlatform.spec.ts`
- [x] T032 [US1] 验证：游客态单平台、登录态单平台、空关键词、城市必填、全国（不传 jobArea）、1–2 页抓取、结果可查

## Phase 4：US2 全部四轨并行（P1）

**目标**: 「全部」= BOSS + 智联 + 智通 + 前程无忧，轨道互不影响。
**独立验收**: 四轨同时运行；暂停/继续/终止任一轨不影响其余三轨；老平台结果不变。

- [x] T033 [US2] 在 `webui/flow_service.py`、`webui/platforms.py` 扩展「全部」选择集为四平台；补四轨选择用例
- [x] T034 [US2] 在 `webui/search_packages.py`、`webui/app_support.py` 增加 `qiancheng` 轨道与容量；补四条轨道装配失败测试
- [x] T035 [US2] 并行执行：`qiancheng` 轨道独立进程/独立浏览器；暂停、继续、终止只作用于本轨；配套 `tests/test_qiancheng_parallel.py`
- [x] T036 [US2] 提交前可用性点名：未登录**不阻断**；只在浏览器不可用、字典缺失、端口冲突时明确提示，不静默跳过；配套失败测试
- [x] T037 [US2] 前端四轨：`useDiscoveryParallelFlow.ts` 只加注册/查表，qiancheng 逻辑落 `useQianchengDiscovery.ts`；补四轨状态测试
- [x] T038 [US2] 验证：四轨一轮、单轨暂停、单轨终止、其余轨继续、老平台结果与 051 黄金样本一致

## Phase 5：US3 实时进度与结果诚实（P1）

**目标**: 进度、缺口、平台上限、验证停工都如实呈现。
**独立验收**: 第 51 页显示“平台上限”而非“暂无岗位”；WAF 显示“需要验证”并停工；结构异常显示失败。

- [x] T039 [US3] 映射 `SourceOutcome`：success/empty/partial/failed/verification_required/paused
- [x] T040 [US3] 空列表证据：关键词、城市、页码、`status`、`totalCount`；用 `true_zero.json` 与 `list_page_51_empty.json` 区分真正 0 结果与平台上限
- [x] T041 [US3] 平台上限归因：50 页或 `totalCount>=1000` 触发时返回明确 reason；补 `tests/test_qiancheng_search_runner.py`
- [x] T042 [US3] 验证停工：登录墙、WAF、滑块、`acw_sc__v2`/访问验证信号映射 `verification_required`，整轨停工，不自动重试；用合成 fixture 验证
- [x] T043 [US3] 结构异常：字段缺失、`status!="1"`、items 非数组返回 `invalid_output`，不静默入库
- [x] T044 [US3] 前端进度：qiancheng 进度卡放 `webui/src/qiancheng/`，只向旧组件注册；补 `qianchengProgress.spec.ts`
- [x] T045 [US3] 验证：正常完成、真正空结果、平台上限、验证停工、结构异常五种状态均可见且文案不误导

## Phase 6：US4 结果、历史、继续筛选、重抓、导出、反馈（P1）

**目标**: 前程无忧岗位在现有全部结果消费链路可用。
**独立验收**: 结果页筛选、历史抽屉、继续筛选、重抓、CSV 导出、岗位反馈、原链接均可用。

- [x] T046 [US4] 在 `webui/results_api.py`、`result_history_api.py` 允许 `qiancheng`；补平台过滤失败测试
- [x] T047 [US4] 继续筛选/重抓：`webui/pipeline_jobs_api.py` 冻结身份与端口查表、`webui/store_runs.py` 平台归属、`webui/flow_service.py` 选择集；重抓使用 `fetch_details_batch` 的列表 JD，不开详情
- [x] T048 [US4] 在 `webui/result_export.py` 导出含 `qiancheng`，字段对齐；补 CSV 列与值测试
- [x] T049 [US4] 在 `webui/result_feedback_backfill.py` 支持 `qiancheng` 反馈回填
- [x] T050 [US4] 外链归一：`webui/src/jobFeedback.ts`、`webui/src/App.vue` 放行 `jobs.51job.com`/`we.51job.com`，未知平台不再降级 BOSS；配套测试
- [x] T051 [US4] 前端结果/历史/抽屉/导出/反馈：`discoveryResultSource.ts`、`useSearchDraftSlots.ts`、`useLocationDraft.ts`、历史组件、反馈组件；补前端测试
- [x] T052 [US4] 验证：结果页筛选、历史打开、继续筛选、重抓、导出、反馈、外链逐项走通

## Phase 7：US5 独立浏览器空间与账号（P2）

**目标**: 前程无忧独立 profile、端口、登录态缓存与删除保护。
**独立验收**: `.qiancheng` profile 可启动；9225 被占用时明确报错；删除账号不影响其他平台。

- [x] T053 [US5] `webui/pipeline_exec_chrome.py` known_profiles 增加 9225/`.qiancheng`；`platforms_checks.py` 端口归属；`account_round_robin_sources.py` 派生 `.qiancheng`；配套失败测试
- [x] T054 [US5] `webui/frozen_browser_identity.py` 未知平台不再抛错，按注册表解析；配套测试
- [x] T055 [US5] `webui/settings_api.py` 删除保护覆盖 9225/`.qiancheng`，不碰三平台 profile；配套测试
- [x] T056 [US5] 登录态缓存持久化：按平台缓存，重启后可恢复；补缓存读写测试
- [x] T057 [US5] 账号入口前端与文档：平台名、登录状态、启动/重启、错误提示；README 与账号说明加入独立 profile/端口
- [x] T058 [US5] 验证：启动、占用报错、重启恢复、删除保护四项通过

## Phase 8：US6 平台配置包（P2）

**目标**: 配置包支持 `qiancheng`，快照/导入/导出/校验/降级可用。
**独立验收**: 含 `qiancheng` 的配置包往返一致；旧配置包缺该平台时正常提示。

- [x] T059 [US6] 在 `webui/search_packages.py` 增加 `qiancheng` 快照键，旧快照原样保留；配套往返测试
- [x] T060 [US6] 配置包导入/导出/校验：未知平台显式提示，缺平台不阻塞其他平台
- [x] T061 [US6] 前端配置包界面：平台项、快照、降级提示；补前端测试
- [x] T062 [US6] 验证：新包往返、旧包降级、损坏包拒绝三项通过

## Phase 9：US7 老库升级与历史数据（P3）

**目标**: 迁移 42 后老库可用，历史数据可读，回滚有备份。
**独立验收**: 三平台老库升级成功；旧轮次/历史/导出仍可读；迁移前备份存在。

- [x] T063 [US7] 迁移 42 老库 fixture：三平台旧库升级、行数、索引、外键核对；补 `tests/test_qiancheng_migration.py`
- [x] T064 [US7] 历史数据可读：旧轮次、结果、导出在迁移后不变；补黄金样本对比
- [x] T065 [US7] 备份与回滚验收：迁移前一致性备份、失败中止、备份可恢复
- [x] T066 [US7] 验证：旧库升级、历史读取、备份恢复三项通过

## Phase 10：US8 打包、文档与跨平台适配（P3）

**目标**: 打包含字典快照，版本与文档同步，前端可构建。
**独立验收**: wheel/EXE 含 `data/qiancheng_*.json`；README 有四平台；版本位置一致。

- [x] T067 [US8] `packaging/*.spec` 收集 `data/qiancheng_*.json`；补 wheel 内容测试
- [x] T068 [US8] `README.md` 平台列表、账号说明、免责声明同步；补文档检查
- [x] T069 [US8] 版本提升到 1.11.0：`scripts/bump_version.py` 或 `--set`，同步 `pyproject.toml`、`webui/package.json`、`package-lock.json`、`uv.lock`、`scripts/boss_cdp_raw.py`、`tests/test_desktop_shell.py`、`README.md` 标题、CHANGELOG
- [x] T070 [US8] 前端 `npm run build` 通过；补构建产物检查
- [x] T071 [US8] 验证：wheel 内容、EXE 打包、README、版本一致性四项通过

## Phase 11：Polish 与边界

- [x] T072 [P] 树干扫描：非 qiancheng 文件中不出现 51job 码值、字段名、平台特例；补 `tests/test_qiancheng_boundaries.py`
- [x] T073 [P] 树枝隔离：`webui/qiancheng/*`、`scripts/qiancheng/*` 不 import BOSS/智联/智通专属模块；补 AST import 扫描
- [x] T074 [P] 跨平台叶子隔离矩阵：A 平台码值不出现在 B 平台映射/选项/快照；换掉 qiancheng 叶子，三平台输出差异为 0
- [x] T075 [P] 前端平台字面量盘点：四平台全部入口、筛选、进度、历史、导出、反馈、账号、配置包无遗漏
- [x] T076 [P] FR-044 核查：三平台抓取/筛选专属文件 Git diff 行数为 0；`zhitong_migration.py` 备份判定抽取行为等价；新增文件行数符合红线；DiscoveryView 允许挂载导致的微弱超线
- [x] T077 [P] FR-043：`.specify/memory/constitution.md` 模块地图追加 qiancheng 条目
- [x] T078 聚焦回归：所有 `test_qiancheng_*`、`test_migration_backup` 与直接受影响的三平台测试通过
- [x] T079 真机验收：游客态单平台一轮、登录态单平台一轮、「全部」四轨一轮；记录通过/失败/未执行项
- [x] T080 交付链收敛后一次门禁：后端全量、前端全量、`npm run build`、卫生检查、`git diff --check`、`git status`

---

## Story Mapping（tasks → spec）

| tasks 标签 | spec 用户故事/FR | 说明 |
|---|---|---|
| US1 | US1 | 单平台完整闭环 |
| US2 | US2 | 四轨并行 |
| US3 | US1（进度/上限/验证） | 结果诚实 |
| US4 | US3 | 结果/历史/导出/反馈 |
| US5 | US3（账号） | 独立浏览器空间 |
| US6 | US3（配置包） | 配置包兼容 |
| US7 | US5（迁移） | 老库升级 |
| US8 | FR-025/FR-027 + US3 | 打包/文档 |
| Polish | US4/US5/FR-043/FR-044 | 去重、边界、门禁 |

## Dependencies

```text
Phase 0（P001–P010）→ Phase 1 → Phase 2 → US1（T021–T032）
US1 → US2（T033–T038）
US1 → US3（T039–T045）
US1 → US4（T046–T052）
Phase 2 → US5（T053–T058）、US6（T059–T062）、US7（T063–T066）
US4 + US5 + US6 + US7 → US8（T067–T071）
全部 → Polish（T072–T080）
```

- US2、US3、US4 可在 US1 完成后并行。
- US5、US6、US7 只依赖 Phase 2，可与 US2–US4 并行。
- US8 必须等 US4–US7 收敛后执行。

## Parallel Execution Examples

**US1 并行组**
- T021 CDP、T023 列表解析、T024 输入适配、T025 信号映射可同时进行。
- T026 Source 工厂依赖 T021–T025 完成后串行。

**US2/US3/US4 并行组**
- 四轨装配、进度契约、结果消费三组互不共享文件，可在 US1 后并行。

**Polish 并行组**
- T072 树干扫描、T073 树枝隔离、T074 叶子矩阵、T075 前端盘点、T076 diff 核查可并行。

## Implementation Strategy

- **前置**: Phase 0（平台注册表收敛）+ 051 收口提交；未完成不进入 052 实施。
- **MVP**: Phase 1 + Phase 2 + US1（T001–T032）。
- **增量**: US2 → US3 → US4 接上全部功能；US5/US6/US7 补账号、配置包、迁移；US8 收口。
- **测试纪律**: 每个任务先写失败测试；开发期只跑聚焦测试；交付链收敛后一次全量。
- **不进入实施**: 本文件只定义任务，实施需等用户明确指令。
