---

description: "Task list for adding Zhitong platform (051)"
---

# Tasks: 接入第三平台智通直聘（051）

**Input**: Design documents from `/specs/051-add-zhitong-platform/`（`spec.md`、`plan.md`、`research.md`、`data-model.md`、`contracts/*.md`、`quickstart.md`）

**Prerequisites**: `spec.md`（已冻结 FR-001~FR-048）、`plan.md`（File Boundaries 白名单已列明）、`research.md`、`contracts/`（含 `contracts/platform-parameters.md` 平台独立参数矩阵）。**当前前置状态**：T001 阻塞（050 未提交）、T002 条件已满足、T003 有 1 个基线旧红、T004/T005 未执行；详见下方「Phase 1 前置条件实测状态」。

**Tests**: `spec.md` 各 User Story 明确要求 Independent Test 与边界可独立自动验证（US5），因此包含完整测试任务；测试先写并验证 FAIL（RED），实现后验证 PASS（GREEN）。全部自动化测试 100% mock 网络/CDP/浏览器/账号，**禁真实 Chrome、禁真实账号、禁外网**。

**Organization**: 五个 User Story 在 `spec.md` 中均为 P1。按「Phase 1 基线与事实核实 → Phase 2 私有基础件与注册一致性闭环（Blocking）→ Phase 3~7 各用户故事增量 → Phase 8 边界收敛与一次性最终门禁」组织。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行执行（目标文件互不重叠、无前后依赖）
- **[Story]**: `US1`~`US5` 对应 `spec.md` 的五个 User Story；Setup/Foundational/Polish 阶段任务不带 Story 标签
- 每条任务写明准确文件路径；验证命令中的文件不存在前属正常 RED 阶段表现

## Path Conventions

- 仓库根：当前仓库根目录（后端 `uv run python -m unittest ...` 均在根目录执行）
- 前端目录：`webui/`（vitest 命令带 `cd webui` / `Set-Location webui` 后执行，或用 `npx --prefix webui vitest run ...` 时以 `webui` 为 cwd）
- 下文任务中的相对文件路径均以仓库根为基准

## File Boundaries

继承 `plan.md`「File Boundaries」第 1~7 节为唯一边界清单，摘要如下；每条任务的文件必须落在对应清单内：

- **Allowed files（新增树枝）**: `webui/platforms_zhitong.py`、`webui/zhitong/`（`__init__.py`、`filters.py`、`input_adapter.py`、`list_parser.py`、`detail_parser.py`、`ai_adapter.py`、`source.py`）、`scripts/zhitong/`（`__init__.py`、`cdp.py`、`search.py`、`detail.py`）、`webui/zhitong_migration.py`、`webui/store_migrations_v9.py`、`data/zhitong_city_codes.json`、`data/zhitong_filter_options.json`、`tests/fixtures/zhitong/**`、`tests/test_zhitong_*.py`、`webui/src/__tests__/zhitongPlatform.spec.ts`。
- **Allowed files（共用挂载点 / 前端血管 / 最小断言更新测试）**: 严格限于 `plan.md` 第 2 节（32 个后端共用文件 + 打包 3 文件）、第 4 节（前端血管文件）与第 5 节（最小断言更新测试）表格内列出的路径。
- **Restricted 050 cross files**: `webui/latest_round.py`、`webui/result_history_api.py`、`webui/src/composables/useLatestRound.ts`、`webui/src/composables/useDiscoveryResults.ts`、`webui/src/views/DiscoveryView.vue` 只允许 `plan.md` 第 3 节指定行的 `zhitong` 值最小追加（其中 `DiscoveryView.vue` 净行数 ≤0）。`.specify/memory/constitution.md` 只允许在 T086 追加模块地图新行。
- **Forbidden files**: `plan.md` 第 6 节黑名单全部生效，尤其：`webui/platforms_boss.py`、`webui/platforms_zhilian.py`、所有 `webui/source_boss*.py` 与 `webui/source_zhilian*.py`、`scripts/boss*`、`scripts/zhilian/**`、`webui/pipeline_exec_search.py`、`webui/exec_search_api.py`、`webui/pipeline_exec_details.py`、`webui/core.py`、`webui/pipeline_exec_filters.py`、`webui/runners/**`、`webui/source.py`、`webui/source_breaker.py`、`webui/store_jobs.py`、`webui/screen_flow.py`、`webui/location_catalog.py`、`webui/flow_api.py`、`webui/flow_submission_service.py`、`webui/flow_preflight_recovery.py`、`webui/flow_abandon.py`、`webui/store_flow_cancel.py`、`specs/050-latest-round-ui-fixes/**`、`specs/051-add-zhitong-platform/spec.md`、`webui/package.json`、`webui/package-lock.json`、`AGENTS.md`、`pyproject.toml` 的版本/依赖字段、`pyproject.toml` 中智联既有条目。严禁改 `pyproject.toml` 中智联漏配行。
- **Reference direction**: 前端 view → composable → api 客户端；后端 API → 平台注册表/显式映射表 → 智通私有适配器 → 智通私有解析与 `scripts/zhitong/` runner；迁移链 → `zhitong_migration.py` 纯函数。智通私有模块与脚本 0 import BOSS/智联专属模块与脚本。
- **Line gate**: 新 Python 业务文件 ≤800 行且目标 ≤600 预警线；Vue ≤1200 行（`DiscoveryView.vue` 改后总行数 ≤ 改前）；`webui/app.py` 净增 ≤0、`webui/store.py` 净增 ≤1；超限黑名单主干文件 0 改动。
- **编码卫生纪律（所有 Python 任务内建遵守）**: 日志统一 `from webui.logging_setup import get_logger` + `logger = get_logger(__name__)`（禁止 `getLogger`）；禁止裸 `except: pass`，except 块必须有日志留痕或明确赋值/返回行为；日志与 `failed_reason` 不含 Cookie、token、绝对本地路径、手机号等敏感信息。

## Verification Gate (task-type aware)

- 开发、调试和返修任务（Phase 1~7）**只跑聚焦测试、原失败用例与直接受影响回归**（具体 pytest/unittest 模块与 vitest 文件在各任务或阶段 Checkpoint 列出）；禁止在任何开发 Task、Story Checkpoint 安排 `unittest discover -s tests` 或 `npm test` 全量。
- 所有 Story、边界检查与模块地图登记全部收敛后，**只在 Phase 8 生成一次**干净的后端全量（`uv run python -m unittest discover -s tests`），并在其后依次执行一次前端 `npm test`、`npm run build` 与仓库卫生测试（`uv run python -m unittest tests.test_repo_hygiene`）。
- 最终全量失败：保存失败清单到临时目录（不入库），只跑失败用例及受影响模块的聚焦测试做返修；**没有相关代码改动禁止重跑全量**，修复并聚焦通过后，收敛确认时才允许下一次最终全量确认（重新确认视为新的收敛点，仍按 全量→前端测试→build→卫生 顺序走一遍并记录）。
- 本任务清单不含版本提升、打包发布、提交、推送 Release 等收口发布任务，不生成收口任务全量项；`git add`/`git commit` 均须用户明确授权。

---

## Phase 1: 基线门禁、样本核实与快照准备（Setup，阻塞一切编码）

**Purpose**: 确保 050 已落盘基线清晰、端口可用、官网未核实参数与推广字段有实证依据；不改业务代码。

### Phase 1 前置条件实测状态（2026-12-30 文档完善时只读核实）

> 本节只记录事实与阻塞，不代表 T001~T005 已勾选；勾选仍以实际执行并通过各自验证为准。

| 条件 | 当前状态 | 实测证据 | 待办 / 阻塞 |
|---|---|---|---|
| T001 050 落盘与基线 | ❌ 阻塞 | `specs/050-latest-round-ui-fixes/tasks.md` 40/40 已勾选，但改动未提交：15 个文件已 staged、25 个文件未 staged；HEAD=`fc1f60c`；仅 `main` 分支、无其他 worktree；`specs/051-add-zhitong-platform/` 为 untracked | 用户先提交 050，或书面授权按 050 清单独立 commit；完成前 T006 及之后全部禁止开始 |
| T002 端口与 WebSocket 依赖 | ✅ 条件满足（未正式勾选） | 9224 无 Listen；`pyproject.toml` 含 `websocket-client>=1.6.0,<2.0.0`（两处声明） | 执行时补记录即可 |
| T003 基线聚焦回归 | ⚠️ 1 个既有失败 | 2026-12-30 运行 T003 指定命令：246 tests / 1 fail —— `test_discovery_view_respects_line_red_line`（`DiscoveryView.vue` 1203 行 > 1200 红线）；HEAD 版本同为 1203 行、050 对该文件净 0 行，属基线既有红 | 用户决定：修复该旧红，或书面记录为基线豁免并在交付报告注明 |
| T003 事实核对① | ⚠️ 原稿假设错误 | 全仓 grep 无 `resolve_cdp_port` / `resolve_profile_dir` / `login_space_port`；真实入口为 `resolve_login_space`（`webui/platforms_schema.py:324`、`webui/platforms_checks.py:28`） | 已按实测修正 plan.md 与 T003；实施前再用单测确认 |
| T003 事实核对⑤ | ✅ 已核实 | `webui/src/api/discovery.ts` 不存在；实际为 `webui/src/discovery.ts`（plan.md 已标条件项，不创建 `api/` 目录） | 记录即可 |
| T003 事实核对⑥ | ✅ 已核实 | `git diff --name-only` 中 `ResultHistoryDrawer.vue`、`useDiscoveryFlowCoordinator.ts` 均在 050 未提交改动内 | 由 T001 统一处置 |
| 平台独立参数矩阵 | ✅ 文档已建 | `contracts/platform-parameters.md` 已列三家参数归属与智通独立参数，`[待实测]` 项已标明 | 由 T004/T005/T006/T013/T014/T018/T021 逐项回填 |
| T004 推广字段样本 | ❌ 未核实 | `tests/fixtures/zhitong/` 不存在，无 `promotion_verification.json` | 需用户登录智通窗口配合；不配合则按降级路径：`PROMOTION_RULES=()` + 合成 fixture + 报告标注 |
| T005 城市/字典快照 | ❌ 未生成 | `data/zhitong_city_codes.json`、`data/zhitong_filter_options.json` 均不存在 | 需登录页内提取或官网公开字典只读抓取；未生成前智通 `filter_schema.enabled_for_new_tasks` 必须为 False |
| 分支与 feature 指针 | ✅ 已核实 | 当前 `main`；`.specify/feature.json` = `{"feature_directory":"specs/051-add-zhitong-platform"}` | 按 plan 不自动切分支 |

**用户需先拍板的两件事**：① 050 的提交方式（你提交，或授权我按 050 文件清单独立 commit）；② `DiscoveryView.vue` 1203 行旧红的处置（修复，或记录为基线豁免）。未拍板前，T006 及之后的编码任务一律不得开始。

- [x] T001 执行只读基线与 050 落盘核对（目标：仓库根 Git 状态，不改文件）：运行 `git status --short`、`git branch --show-current`、`git diff --name-only`、`git diff --cached --name-only`。若 050 相关文件仍有未提交/已暂存未提交改动，**停止后续所有编码任务**，向用户汇报并请求二选一决定（用户先提交 050，或用户明确授权先为 050 做独立 commit）；获得满足条件的工作区基线后记录当前 commit hash 为 `<051_BASELINE_COMMIT>` 供 US5 diff 比对使用。**验证**：`git status` 中无 050 混杂未提交文件（或用户书面指定了隔离基线），全程零 git 写操作。**2026-12-30 实测（未通过）**：050 tasks 40/40 已勾选，但工作区仍有 15 个 staged + 25 个 unstaged 文件，HEAD=`fc1f60c`，仅 `main` 分支、无其他 worktree；因此本任务当前为阻塞状态，T006+ 不得开始。
- [x] T002 [P] 只读核对 CDP 默认端口 9224 与第三方 WebSocket 依赖（目标：`pyproject.toml` 依赖清单只读、`scripts/zhilian/cdp.py` 只读核对 import 包名——**只看不 import 其代码逻辑到智通**）：运行 PowerShell `Get-NetTCPConnection -LocalPort 9224 -State Listen -ErrorAction SilentlyContinue`。若 9224 被占用，核实占用进程归属，确认非智通进程后选定新的统一默认端口（如 9225）并在后续 T014 常量中统一使用。记录 `pyproject.toml` 已有的 WebSocket 包名供 `scripts/zhitong/cdp.py` 使用。**验证**：输出选定端口未监听占用或确认为智通自有归属，第三方 WebSocket 包已安装。**2026-12-30 实测（条件满足）**：9224 无 Listen；`websocket-client>=1.6.0,<2.0.0` 已在 `pyproject.toml` 两处声明。
- [x] T003 [P] 编码前基线聚焦回归（不改任何文件）：运行 `uv run python -m unittest tests.test_platforms tests.webui_store.test_store_migrations tests.test_b096_flow_api tests.test_b096_final_review -v`。记录失败清单（若 050 已引入与 051 无关失败，原样记录，不修 050 文件）。同时用 Grep 只读核实以下事实并在执行汇报中记录结论：① `webui/platforms_registry.py`/`webui/platforms_schema.py`/`webui/platforms_checks.py` 中登录空间/端口/目录解析是否纯按 `KNOWN_PLATFORM_KEYS`+注册表查表（真实入口 `resolve_login_space`；`resolve_cdp_port`/`resolve_profile_dir`/`login_space_port` 全仓不存在，不要重复搜这三个名字）；② `webui/ai_filters.py` 中 `_salary_hard_mismatch` 是否调用 adapter 的 `salary_hard_mismatch`；③ `webui/resume_identity.py` L455-530 两处平台判断是否影响 `zhitong`；④ `webui/location_api.py` 所有端点函数名与 `platform` 参数路径；⑤ `webui/src/api/discovery.ts` 是否存在（Glob）；⑥ `git diff --name-only` 中 `ResultHistoryDrawer.vue`、`useDiscoveryFlowCoordinator.ts` 是否含 050 改动；⑦ 按 `contracts/platform-parameters.md` 核对三家参数归属，确认智通独立参数与 `[待实测]` 清单已落到 T004/T005/T006/T013/T014/T018/T021，未回填项不得启用。**验证**：基线结果与 7 项事实结论写入执行记录，后续任务严格按结论分支执行。**2026-12-30 实测**：246 tests / 1 fail —— `test_discovery_view_respects_line_red_line`（`DiscoveryView.vue` 1203 > 1200）；HEAD 同为 1203 行、050 净 0 行，属基线既有红。⑤ `webui/src/api/discovery.ts` 不存在，实际为 `webui/src/discovery.ts`；⑥ 两个 050 交叉文件均在工作区改动内。
- [x] T004 已登录样本核实「推广标记字段」（目标文件：`tests/fixtures/zhitong/promotion_verification.json`，只新增脱敏核实记录）：前提为用户配合在独立智通测试 Chrome（可用临时脚本通过项目 CDP 方式连指定调试端口）完成登录。只读拉取 2~3 个关键词各 1 页 `/s/result` JSON，并对照页面 `<article class="v2-job">` 中带官方推广/广告文字标识卡片的详情链接 `positionKey` 集合，比对推广行 vs 自然行字段（候选 `topFlag`、`bProductionFlagEvery`、`enhancedExposure` 等）的取值分布。选出「自然岗恒不命中、推广岗稳定命中」的精确字段+值规则；若无法确认 100% 区分自然岗，选多重条件交集的保守子集并写明误杀风险为 0 的依据。记录只存脱敏字段名/取值计数与结论（禁止写入 Cookie、完整 token、账号名）。**验证**：`promotion_verification.json` 存在且含 `verified_at`、`fields_rule`、`natural_false_positive_risk` 说明；**若用户当前无法提供登录窗口，则明确在汇报中标注「推广字段待登录样本核实」，`PROMOTION_RULES` 保持空元组，不凭猜测填规则**，同时仍创建脱敏合成 fixture `tests/fixtures/zhitong/list_page_sample.json` 供机制测试使用。**2026-12-30 实测**：`tests/fixtures/zhitong/` 目录不存在，本任务尚未执行，推广字段仍未核实。
- [x] T005 [P] 生成城市与字典静态快照 JSON（目标文件：`data/zhitong_city_codes.json`、`data/zhitong_filter_options.json`，外加脱敏 fixture `tests/fixtures/zhitong/dictionary_sample.json`）：在已登录智通页面上下文（若 T004 用户暂未配合登录，则先从官网公开字典 JS 包内嵌字典数据/已核实的官网字典接口只读获取并在 JSON `_meta` 标注来源，标「登录态复核」待办）提取：
  - `zhitong_city_codes.json`：`{"mapping_version": 1, "nationwide_code": "<非空官网全国码或 national>", "cities": [{"code","name","label","url_city_en","districts":[{"code","name","kind"}]}]}`，校验 `cities` 非空、`code` 全局唯一、`name` 唯一（`全国` 放首项或独立明确项）、`platform_code` 均非空，东莞/中山等直筒子市的镇直接作为 `districts` 项（`kind:"town"`），无商圈字段；
  - `zhitong_filter_options.json`：含 `filter_schema_version: 1`、`dictionaries`（`degree2`/`comType`/`comScale`/`industryV2`/`jobNew` 或福利字典）、`url_bands`（`salary` 5 档 `{value: "s_0_5000" 等, label, lo, hi}`、`experience` 6 档含 `exp_any`/`exp_lt1` 等及对应官网 `workyear` token 列表、 `update_in` 7/14/30/60/90、`sort_by` 0/8/6）、以及多选 URL 参数序列化方式字段 `list_separator`（以官网实测逗号或重复参数为准）。
  - 用一次性 Python 脚本在内存生成并格式化写盘（临时脚本放系统临时目录，不留在仓库中，避免 untracked 垃圾）。**验证**：`uv run python -c "import json; ..."` 断言两 JSON 可解析、必填键齐全、快照内 id 与 label 非空且 value 唯一。**2026-12-30 实测**：`data/zhitong_city_codes.json` 与 `data/zhitong_filter_options.json` 均不存在，本任务尚未执行。

---

### Phase 1 执行记录（2026-12-30 完成）

- **T001 通过**：`051_BASELINE_COMMIT=0445426`；`git diff --name-only` 与 `git diff --cached --name-only` 均为空，工作区仅 `specs/051-add-zhitong-platform/` 未跟踪。
- **T002 通过**：9224 无监听；`websocket-client>=1.6.0,<2.0.0` 已在 `pyproject.toml` L14/L25 声明。
- **T003 通过（旧红按用户决定豁免）**：246 tests / 1 fail，唯一失败为 `test_discovery_view_respects_line_red_line`（`DiscoveryView.vue` 1203 行 > 1200），用户明确要求「不用管，直接通过」。7 项事实已回填；额外发现 `ai_filters._resolve_platform` 写死两平台（归 T016）、`resume_identity.py` L465/L525 仅对 zhilian 严格（归 T022/T029 条件薄改）。
- **T004 完成（用户配合登录）**：36 次请求 / 720 行样本，`enhancedExposure==7` 与 `bProductionFlagEvery==7` 逐行完全一致，自然岗命中 0；页面无广告文字徽标（仅急聘/代招），`topFlag`/`exposureType` 列表不返回；产出 `tests/fixtures/zhitong/promotion_verification.json` 与 `list_page_sample.json`。
- **T005 完成**：官方 `/api/dictionary/*` 与页面筛选项已落盘为静态快照——347 城市（东莞/中山/嘉峪关/三沙子项按 `town`）、931 职位叶子、153 行业叶子、43 福利、6 学历、6 规模、12 企业性质、5 更新时间、3 排序、5 薪资档、6 经验档；产出 `data/zhitong_city_codes.json`、`data/zhitong_filter_options.json`、`tests/fixtures/zhitong/dictionary_sample.json`。

## Phase 2: Foundational — 私有基础模块与「注册一致性闭环」（阻塞所有 User Story）

**Purpose**: 先把智通私有纯函数模块、source 适配器骨架所需的 schema/plan 契约、迁移基础与「注册五件套」一次性闭环。避免 `KNOWN_PLATFORM_KEYS` 扩成三平台后出现「去重遍历三平台但 adapter 未注册」的半注册危险窗口。

**⚠️ CRITICAL**: 本阶段全部完成且聚焦测试通过前，不进入任何 User Story 的独立业务挂载。

### Tests for Foundational（先写 RED）

- [x] T006 [P] 编写智通筛选映射测试 `tests/test_zhitong_filters.py`（先运行确认模块不存在而 FAIL）：覆盖 `to_remote_params` 公共 5 键映射（薪资 `s_0_5000`→仅 `maxSalary=5000`、`s_5000_10000`→`salary=5000,maxSalary=10000`、`s_50000_inf`→仅 `salary=50000`、多档不连续取外包络、空选择不产出薪资参数）、`degree`/`scale`/`industry`（含逗号 value 展开去重）/`experience`（`exp_any` 不产出 `workyearRangeList`）与私有 6 键映射（`comPropertyList`/`taoLabelList`/`posTypeList`/`updateIn`/`urgentFlag="1"`/`sortBy`），断言输出键 100% ⊆ `REMOTE_PARAM_KEYS` 且不含 `recruiter_activity`；断言城市/区镇快照查询函数按码与名称查到正确项、商圈查询返回空。先读 `contracts/platform-parameters.md`，所有键名/码值以该表智通列为准，禁止复用 BOSS/智联参数。**验证**：`uv run python -m unittest tests.test_zhitong_filters -v` RED（实现后转 GREEN）。
- [x] T007 [P] 编写 `plan_item` 与输入适配器测试 `tests/test_zhitong_input_adapter.py`（先 RED）：覆盖 `contracts/plan-item.md` 全部规则——13 个白名单键、`city` 快照含非空 `platform_code`/`mapping_version=1`、纯城市 `area_id=""` 与区/镇 `location` 组合 `area_id` 取 `district_code`、`input_hash` 64 位 sha256 且不受 `start_page`/`existing_jobs` 变化影响但随 `keyword`/`area_id`/`target_pages` 改变、`apply_resume_fields` 只改 `start_page`/`existing_jobs`；校验器对 `stage`/`company_nature`/`source_filters` 等禁入键与 `input_hash` 篡改分别返回失败原因（`forbidden_key:*` / `input_hash_mismatch`）；`PlatformInputAdapter(key="zhitong", ...)` 包装可正常调 `build_plan_item`/`compute_input_hash`/`apply_resume_fields`。**验证**：聚焦 unittest 先 RED 后 GREEN。
- [x] T008 [P] 编写列表解析测试 `tests/test_zhitong_list_parser.py`（先 RED）：覆盖列表 JSON 行映射（`positionKey`→`platform_job_id`/`job_id`、`posId`→`extra.numeric_id`、URL 公式 `https://www.job5156.com/{urlCityEn}/job_{quote(positionKey)}`、`comIndustryStr`→`extra.company_industry` 而 `posTypeFirstStr` 只进 `job_category_path`、`comPropertyStr`→`extra.company_property` 且不出现 `company_nature`、`activeLabel`→`extra.recruiter_activity_text` 与活跃事实键）；推广规则测试（默认空规则不剔除，monkeypatch 注入合成规则后精确剔除并计数）；词根规则测试（`IT` 命中 `IT工程师`/`资深 IT 运维`，**不命中** `TITOK`/`WAIT`；中文 `软件测试工程师` 派生核心词根 `软件测试` 命中标题或 `complexLabelList` 即保留；标题/类别/标签全不含才剔除；全字段缺失拿不准时保留）。**验证**：聚焦 unittest 先 RED 后 GREEN。
- [x] T009 [P] 编写详情解析与活跃解析测试 `tests/test_zhitong_detail_parser.py`（先 RED）：覆盖 `data-state="正常招聘"` 有正文返回 `ok` 且字段映射正确（`data-*` 属性与 `pre.pos-desc`、`ul.keyword-tags li`）；`正常招聘` 正文空 → `invalid_output`；`停止招聘`/`已过期` **带残留正文**也返回 `not_found` 且无 `jd`；未知状态文案、缺 `data-state`、缺 `#pcDetail` → `invalid_output`（绝不返回 `not_logged_in`/`rate_limited`）；`normalize_activity` 对「当前在线」「30分钟前活跃」「今日活跃」判已知且下界为 0，对「近期内活跃」「近期活跃」/空串/乱码返回 `known=False`（键名与 `recruiter_activity` 现有解析结果完全一致）且不拦截；`merge_detail_into_job` 合并 `welfare_list` 去重、保留列表非空字段并补详情字段。**验证**：聚焦 unittest 先 RED 后 GREEN。

### Implementation for Foundational（私有纯模块 + 注册一致性）

- [x] T010 更新平台总名单与默认端口常量（目标文件：`webui/platforms_schema.py`）：L17 `KNOWN_PLATFORM_KEYS` 改为 `("boss", "zhilian", "zhitong")`；L28 附近新增 `ZHITONG_DEFAULT_CDP_PORT = <T002 确认端口，默认 9224>`。**注意**：本任务完成后必须同批完成 T014（去重显式对手表）与 T015~T017 注册闭环后才算 Checkpoint。**验证**：`uv run python -m unittest tests.test_zhitong_platform -v`（T013 创建）及 BOSS/智联默认端口断言不变。
- [x] T011 [P] 实现智通筛选参数映射模块 `webui/zhitong/filters.py`（同时新建 `webui/zhitong/__init__.py` 包说明文件，仅 docstring）：读取 `data/zhitong_filter_options.json` 与 `data/zhitong_city_codes.json`（`functools.lru_cache` 缓存，支持测试传路径或清缓存重载，文件缺失时返回空目录对象并由上层 `enabled_for_new_tasks=False` 处理，不抛未捕获 FileNotFoundError 崩溃）；导出 `ZHITONG_FILTER_SCHEMA_VERSION = 1`、`REMOTE_PARAM_KEYS` 白名单、智通私有键元组、`to_remote_params(values)`、`find_zhitong_city(name_or_code)`、`find_zhitong_district(city_name_or_code, district_name_or_code)`、区镇列表查询函数、`FIELD_LABELS`。**验证**：`uv run python -m unittest tests.test_zhitong_filters -v` GREEN，行数 ≤500。
- [x] T012 [P] 实现智通 `plan_item` 适配模块 `webui/zhitong/input_adapter.py`：按 `contracts/plan-item.md` 实现全部函数与 `ZHITONG_INPUT_ADAPTER`（`PlatformInputAdapter` 实例）；`build_zhitong_plan_item` 调用 `webui/platforms_checks.py` 的 `resolve_platform_city("zhitong", city)`（或直接从智通目录解析）处理城市名，忽略 `source_filters` 入参。**验证**：`uv run python -m unittest tests.test_zhitong_input_adapter -v` GREEN，行数 ≤300。
- [x] T013 [P] 实现列表解析模块 `webui/zhitong/list_parser.py` 与 URL 归一/平台注册模块 `webui/platforms_zhitong.py`（两文件同任务因共享 URL 归一函数导入方向：URL 归一与常量定义在 `platforms_zhitong.py`，`list_parser.py` 从中或纯函数模块引用归一函数，避免反向循环）；所有字段名/码值按 `contracts/platform-parameters.md` 智通列，禁止复用 BOSS/智联参数：
  - `platforms_zhitong.py` 实现 `normalize_zhitong_job_url`（严格 host `job5156.com`/`.job5156.com` 后缀、非默认端口/带用户信息拒绝、path `^/[^/?#]+/job_[^/?#]+$`、剥 query/hash、scheme https）、`derive_zhitong_profile_dir`（`base.rstrip("/\\") + ".zhitong"`）、`resolve_zhitong_login_space`（`profile_key=f"zhitong:{browser_account}"`，端口取 `ZHITONG_DEFAULT_CDP_PORT`）、`build_zhitong_filter_schema`（按 `contracts/filters-and-urls.md` 12 字段顺序与 `multiple` 规则，options 从快照字典/`recruiter_activity.filter_option_pairs()`/固定 url_bands 构建，无空 value 且 value 唯一；快照缺失时返回含公共结构的空 options schema 使 `enabled_for_new_tasks=False`）、`ZhitongCityCatalog`（满足 `CityCatalog` Protocol，或继承/包装 `PlatformCityCatalog`），底部执行 `_register_zhitong()` 调 `register_platform`（`PlatformRegistration` 或 `PlatformDefinition` 构造参数严格对齐 `platforms_zhilian.py` L222-246 的字段名：`key`/`name`/`short_label`? 实施前重读 `PlatformDefinition`/`register_platform` 签名确定准确参数名，确保 `label`/`short_label`/`schema` 等命名与现有一致，`url_normalize` 指向 `normalize_zhitong_job_url`，`city_catalog` 指向智通目录，默认端口与登录空间解析器绑定）；
  - `list_parser.py` 实现 `PROMOTION_RULES`（T004 已登录核实时写核实规则，否则空元组 `()` 并在模块注释标明「待 T004 登录样本补齐」）、`RELEVANCE_TEXT_FIELDS`、`extract_core_roots`、`is_promotion_item`、`row_matches_roots`、`parse_list_row`、`filter_page_items`（返回 `(filtered_jobs, counts_dict)`，跨页 `seen_position_keys` 集合与 `existing_jobs` 去重，累计 `promotion_filtered`/`irrelevant_filtered`/`duplicate_filtered` 计数）。
  - **验证**：先补建 `tests/test_zhitong_platform.py`（覆盖注册信息「智通直聘」/短标签「智通」、`get_platform("zhitong")` schema 12 字段不含 `stage`/`company_nature`、`validate_filter_values` 拒绝 `stage`/`company_nature`/`update_in` 多值/非法值、URL 归一接受 `job5156.com` 及子域合法详情链接并拒绝 `eviljob5156.com`/`zhipin.com` 非 `/job_` path、profile `.zhitong` 与 `profile_key` 格式）→ 跑 `uv run python -m unittest tests.test_zhitong_platform tests.test_zhitong_list_parser tests.test_zhitong_filters -v` 全 GREEN。两文件行数分别 ≤400 与 ≤400。
- [x] T014 实现详情解析与智通 AI 平台适配器 `webui/zhitong/detail_parser.py` 与 `webui/zhitong/ai_adapter.py`（先写 `tests/test_zhitong_ai_adapter.py` 或在 `test_zhitong_detail_parser.py` 同批覆盖 AI adapter，文件 `tests/test_zhitong_ai_adapter.py` 若新建需同步列入 T086 模块地图）：
  - `detail_parser.py` 按 `job-source-signals.md` 4.2/4.4 与 `test_zhitong_detail_parser.py` 实现；
  - `ai_adapter.py` 实现 `ZhitongAiAdapter(PlatformAiAdapter)`：`key="zhitong"`、`filter_fields=("experience","degree","scale","industry")`、`_UNRESTRICTED_CODES` 全空、`option_maps` 基于智通 schema、`job_field_text`/`job_experience_codes`/`job_degree_codes`/`job_scale_codes`/`job_industry_codes` 正确映射、`job_stage_codes` 与 `job_company_nature_codes` 恒返回 `set()`、`salary_selected_bounds`/`salary_hard_mismatch` 按智通 `s_<lo>_<hi>` 区间规则（「面议」不误杀）、`_job_filter_tag_text` 读 `extra.welfare_list`、`domain_selection` 返回 `None`、`build_criteria_description` 只含真实候选属性与 `company_property` 文本（不含 `update_in`/`urgent_only`/`sort_by`/`welfare_tags` 硬门槛，不含智联 `company_nature`）。
  - **验证**：`uv run python -m unittest tests.test_zhitong_detail_parser -v`（及 AI adapter 测试文件）GREEN。
- [x] T015 注册一致性闭环 A —— 门面导入、去重保护表与输入适配器注册（目标文件：`webui/platforms.py`、`webui/cross_platform_dedupe.py`、`webui/platform_input_adapter.py`）：
  - `platforms.py` 追加 `import webui.platforms_zhitong`（触发注册）与必要 `ZHITONG_*` re-export/`__all__`；
  - `cross_platform_dedupe.py` 定义 `DEDUPE_PEER_PLATFORMS = {"boss": ("zhilian",), "zhilian": ("boss",), "zhitong": ("boss", "zhilian")}` 并把 L131 对手平台来源改为查该表（**先于任何三平台全链路测试落地**，确保 `KNOWN_PLATFORM_KEYS` 扩三后 BOSS/智联去重对手不变）；
  - `platform_input_adapter.py` `_PLATFORM_INPUT_ADAPTERS` 注册 `"zhitong": ZHITONG_INPUT_ADAPTER`（延迟加载防循环）。
  - **验证**：`uv run python -m unittest tests.test_platforms -v`（若 L529/已知平台集合断言因新增 zhitong 失败，按 `plan.md` 第 5 节最小更新该平台集合期望后重跑聚焦测试）及 `tests.test_zhitong_platform tests.test_zhitong_input_adapter` 全 GREEN；写前置断言验证 BOSS 对手=`('zhilian',)`、智联对手=`('boss',)`（US4 正式测试在 Phase 6 补全）。
- [x] T016 注册一致性闭环 B —— AI adapter 注册与平台归一（目标文件：`webui/ai_platform_adapter.py`、`webui/ai_filters.py`）：
  - `ai_platform_adapter.py` 文件末尾（`PlatformAiAdapter` 定义之后）import `ZhitongAiAdapter` 并 `_ADAPTERS["zhitong"] = ZhitongAiAdapter()`；
  - `ai_filters.py` L64 平台归一把 `"zhitong"` 纳入合法集合（`in KNOWN_PLATFORM_KEYS`）；按 T003 核实结论处理 `_salary_hard_mismatch`（仅当绕过 adapter 时才改为委托 adapter 方法，并验证 BOSS/智联薪资硬筛测试不变）。
  - **验证**：`uv run python -m unittest tests.test_zhitong_filters tests.test_zhitong_detail_parser -v` + 现有 AI 筛选聚焦测试（T003 中 grep 到的 `tests/test_ai_filters*.py` 若存在）GREEN。

**Checkpoint (Foundational)**: 运行聚焦组合 `uv run python -m unittest tests.test_platforms tests.test_zhitong_platform tests.test_zhitong_filters tests.test_zhitong_input_adapter tests.test_zhitong_list_parser tests.test_zhitong_detail_parser tests.test_zhitong_dedupe -v`（`test_zhitong_dedupe.py` 若已随 T015 提前建最小骨架则一并跑），全绿后用户故事实现开始。

---

## Phase 3: User Story 1 — 单独使用智通直聘跑通完整求职闭环 (Priority: P1) 🎯 MVP

**Goal**: 用户单独选「智通直聘」，在独立登录的智通 Chrome 窗口下完成预检、分页拉取、推广与噪音过滤、详情抓取与状态过滤、入库与筛选展示，筛选栏只显示智通真实支持的 12 个维度。

**Independent Test**: 全 mock 下 `ZhitongCdpSource` 满足 `JobSource` 并跑通 `fetch_list`/`fetch_detail`/`fetch_details_batch`；`tests/test_zhitong_source.py`、`tests/test_zhitong_search_runner.py`、`tests/test_zhitong_detail_runner.py`、`tests/test_zhitong_integration.py` 中 US1 单平台用例全过。

### Tests for User Story 1（先写 RED）

- [x] T017 [P] [US1] 编写列表分页 runner 测试 `tests/test_zhitong_search_runner.py`（目标模块：`scripts/zhitong/search.py`，先 RED）：mock 页内 CDP `evaluate` 执行器返回预录响应，覆盖：① 请求 URL 含 `/s/result`、`pn` 从 `start_page` 递增、`pageSize=20`、`keyword`、`searchKeywordFrom=1`、`dataVersion=""`、`city` 与单个 `areaIdList`/`locationList`、页内 `fetch` 带 `credentials:"include"` 与 `headers.isAsync="true"`，且绝不读取 `/s/search/` HTML；② 四类翻页终止（达到 `target_pages`、`pn>=pageCount`、原始 `posItems` 空、整页 `positionKey` 均已见过）各自 `stop_reason`/`source_exhausted`/`scope_complete` 正确；③ 第 1 页过滤后剩 0 条但第 2 页有有效岗时**继续翻第 2 页**且不报空；④ 每页 `on_page_completed` 事件含 `page`、`resume_page`、`target_pages`、`jobs_count`、`jobs_snapshot`，且回调抛 `PageEventPersistenceError` 时原样上抛不吞；⑤ `sleeper` 被调用且注入取消信号后停止翻页；⑥ `code=600`/跳 `/limit/access/third`→`rate_limited`、极验/geetest 标志→`verification`、明确封禁词→`blocked`、未登录 `data-login` 非 true 或登录态缺失→`not_logged_in`、`code` 异常/缺 `posData`→`invalid_output`。测试不得连接真实端口。
- [x] T018 [P] [US1] 编写详情后台标签 runner 测试 `tests/test_zhitong_detail_runner.py`（目标模块：`scripts/zhitong/detail.py` 与 `scripts/zhitong/cdp.py` 协议，先 RED）：fake CDP 会话记录 `createTarget`/`closeTarget`/`navigate`/`evaluate` 调用序列，断言：① 后台新建标签（不占用用户当前激活标签），正常读取后关闭自建标签，`finally` 路径在异常时也关闭自建标签；② 读取脚本提取 `input#pcDetail` 的 `data-*` 属性与 `pre.pos-desc` innerText 及 `ul.keyword-tags li` 文本并返回纯可 JSON 序列化 dict；③ 批处理遵守 `gap_min`/`gap_max` 间隔（用注入 fake `sleeper` 断言调用次数与区间）、`reset_every` 重置导航、`cancel_event` 取消后停止继续开新标签；④ 页面级滑块/登录墙信号优先于 `#pcDetail` 判定返回。
- [x] T019 [P] [US1] 编写 `ZhitongCdpSource` 契约与信号测试 `tests/test_zhitong_source.py`（先 RED）：覆盖 `isinstance(src, JobSource)` 为 True；`preflight`/`recheck_login`/`preflight_after_profile_switch` 各 signal→`SourceOutcome` 映射与 `breaker.record_signal`/`record_success` 行为；`fetch_list` 对无效 `plan_item`（含 `stage` 键或 hash 不匹配）不调用 runner 直接返回 `source_invalid_output`/`source_input_drift`，正常返回 `SourceOutcome.success` 且 `quality_counts` 含过滤计数，最终空结果返回 `SourceOutcome.reported_empty`（`ok=True, empty_result=True`、`empty_evidence` 三键非空且通过 `validate_contract()`）；`coarse_filter_provider` 提供的 `platformValues["zhitong"]` 经 `to_remote_params` 变成 runner 请求 URL 的筛选参数且 `recruiter_activity` 不下发；`fetch_detail` 四状态返回契约与 `merge_detail_into_job` 回填 `job["extra"]`、调 `on_detail_extra` 持久化；`fetch_details_batch` 返回 dict 键为 `platform_job_id`、每条有唯一终态、`breaker.is_open()` 时不发请求返回熔断码、`on_item_done`/`event_callback` 正常触发、取消行为与现有批量编排契约一致（T020 前核对智联取消测试断言的 `failed_code` 并保持一致语义）。

### Implementation for User Story 1

- [x] T020 [P] [US1] 实现 `scripts/zhitong/cdp.py` 与 `scripts/zhitong/search.py`（同时建 `scripts/zhitong/__init__.py` 仅 docstring）：按 `contracts/job-source-signals.md` 与 T017/T018 测试实现最小 CDP 客户端（仅用 T002 确认的第三方 WebSocket 包与标准库 HTTP 查 `/json`；支持 `evaluate(expression, await_promise=True)`、后台标签创建/导航/就绪轮询/关闭）和分页列表 runner；`scripts/zhitong/detail.py` 实现后台标签详情读取与批处理。全部通过可注入传输层/runner 参数做纯离线测试；禁止 import `scripts.zhilian.*`、`scripts.boss*`。编码遵守 `get_logger` 与无静默 except 卫生纪律。**验证**：`uv run python -m unittest tests.test_zhitong_search_runner tests.test_zhitong_detail_runner -v` GREEN，`cdp.py`/`search.py`/`detail.py` 行数分别 ≤350/550/500。
- [x] T021 [US1] 实现 `webui/zhitong/source.py`（`ZhitongCdpSource` 与 `make_zhitong_cdp_source` 工厂、`clone_zhitong_source`）：按 `contracts/job-source-signals.md` 实现完整鸭子接口（`platform="zhitong"`、`cdp_port`、`browser_account`、`profile_key`、`run_id`、`breaker`（独立 `SourceCircuitBreaker`）、`cancel_event`、`cancel`/`close`）；`make_zhitong_cdp_source(store, ...)` 默认 `coarse_filter_provider` 读取 `store.get_screening_run(run_id)` 对应 run 的 `execution_params["auto_screen_fields"]`（非 dict 或空时按 run 关联 `flow_id` 查 track `confirmed_filters_snapshot`，兼容 V2 `platformValues["zhitong"]` 与扁平 dict 两种结构，过滤只留智通 schema 键），`on_detail_extra` 默认调 `store.update_job_extra`（异常留日志不阻断）。runner 依赖全部可注入以便 mock。分页参数、URL 规则、详情字段名、风控信号一律按 `contracts/platform-parameters.md` 智通列，禁止复用 BOSS/智联参数。**验证**：`uv run python -m unittest tests.test_zhitong_source -v` GREEN，文件行数 ≤600。
- [x] T022 [US1] 挂载平台输入/预检/浏览器就绪/冻结身份/登录空间冲突保护（目标文件均为白名单薄改：`webui/app.py`、`webui/core_api.py`、`webui/settings_api.py`、`webui/platforms_checks.py`、`webui/frozen_browser_identity.py`、`webui/pipeline_exec_chrome.py`、`webui/location_scope.py`、`webui/location_api.py`）：
  - 按 `plan.md` 第 2 节对应行逐项薄改：`app.py` `_make_cdp_source` 改显式查表/显式分支（`zhitong` 调 `make_zhitong_cdp_source(store=store, ...)`，`app.py` 净行数 ≤0，BOSS `source_class` 覆盖语义与智联参数 100% 不变）；`core_api.py` 预检显式三分支；`settings_api.py` 打开浏览器智通目录分支与删除账号时智通端口/目录保护；`platforms_checks.py` 登录空间冲突智通分支；`frozen_browser_identity.py` 智通空间解析分支；`pipeline_exec_chrome.py` `known_profiles` 加 `.zhitong` 目录；`location_scope.py` 智通区/镇快照校验与拒商圈；`location_api.py` 智通区/镇下拉数据。若 T003 发现 `platforms_registry.py` 的登录空间解析（真实入口 `resolve_login_space`；`resolve_cdp_port`/`resolve_profile_dir` 全仓不存在）有非 zhilian 即 boss 兜底导致智通错解析，**停下来向用户说明并申请把 `platforms_registry.py` 加入白名单**，未批准前不改。
  - **验证（聚焦）**：`uv run python -m unittest tests.test_zhitong_platform tests.test_zhitong_source -v` 及新增挂载单元用例（可放入 `tests/test_zhitong_integration.py` US1 段：mock 调 `_make_cdp_source("zhitong")` 得 `ZhitongCdpSource` 且端口 9224、BOSS/智联仍得原类实例；预检/冲突/删除保护对智通目录与端口的识别）。
- [x] T023 [US1] 挂载招聘者活跃与单岗位重抓血管（目标文件：`webui/recruiter_activity.py`、`webui/pipeline_jobs_api.py`）：
  - `recruiter_activity.py` 的 `normalize_detail_activity` 对 `"zhitong"` 分支惰性 import 并调用 `webui/zhitong/detail_parser.py` 的 `normalize_activity`（读 `detail.get("recruiter_activity_text")`），列表侧若有平台白名单放行 `zhitong`；
  - `pipeline_jobs_api.py` L220 `ensure_chrome_ready` 端口参数改为 `frozen_cdp_port if frozen_platform in ("zhilian", "zhitong") else None`（BOSS 仍 `None`），并确保 URL host/冻结身份校验对智通走智通 `normalize_zhitong_job_url`、调用 `make_cdp_source` 传 `platform="zhitong"` 且重抓详情读取用 `ZhitongCdpSource.fetch_detail`。
  - **验证**：`uv run python -m unittest tests.test_zhitong_integration -v`（先在 `tests/test_zhitong_integration.py` 写 US1 活跃筛选与智通单岗位重抓 mock 用例并验证 RED 再跑 GREEN）及现有 `recruiter_activity` 聚焦测试（Glob `tests/*recruiter*` 找到后运行）GREEN。
- [x] T024 [US1] 智通快照打包配置最小追加（目标文件：`pyproject.toml`、`packaging/career_scout.spec`、`packaging/career_scout_macos.spec`）：只在 `pyproject.toml` 的 `[tool.setuptools.force-include]` 追加 `data/zhitong_city_codes.json` 与 `data/zhitong_filter_options.json` 两行（不改 `version`、不碰智联既有行）；在两个 `.spec` 文件现有 data datas 列表末尾各追加同样两个智通 JSON 路径两行。**验证**：`uv run python -c "import tomllib; d=tomllib.load(open('pyproject.toml','rb')); fi=d['tool']['setuptools']['force-include']; assert 'data/zhitong_city_codes.json' in fi and 'data/zhitong_filter_options.json' in fi"` 且 `git diff pyproject.toml` 只有两行新增。
- [x] T025 [US1] US1 端到端（全 mock）集成测试与阶段聚焦验证（目标文件：`tests/test_zhitong_integration.py`）：实现「单选智通跑完整闭环」mock 集成用例——构造临时 sqlite `store`、已登录 mock runner 分页 JSON（第 1 页含推广 2 条 + 纯无词根噪音 3 条 + 有效 17 条，第 2 页含正常招聘与停止招聘/未知状态详情）→ 经 `_make_cdp_source("zhitong")`（或注入 mock `ZhitongCdpSource` 走真实私有 `filters`/`list_parser`/`detail_parser` 管线）与真实 `run_search`（全 mock source runner，不启动 Chrome）跑完任务：断言入库岗位 `platform=="zhitong"`、下架岗不在有效结果、未知状态岗记 `source_invalid_output` 而非风控、未登录场景预检/抓取返回 `source_login_required` 且不抓游客数据、多镇组合每请求只传一个 `areaIdList`。**验证**：`uv run python -m unittest tests.test_zhitong_integration -v` GREEN；Checkpoint 汇总跑 `uv run python -m unittest tests.test_platforms tests.test_zhitong_platform tests.test_zhitong_filters tests.test_zhitong_input_adapter tests.test_zhitong_list_parser tests.test_zhitong_detail_parser tests.test_zhitong_search_runner tests.test_zhitong_detail_runner tests.test_zhitong_source tests.test_zhitong_integration -v` 全绿（US1 MVP 可独立演示）。

---

## Phase 4: User Story 2 — 「全部」模式下三平台并行且互不干扰 (Priority: P1)

**Goal**: `selection="all"` 展开 BOSS/智联/智通三轨并行，独立浏览器目录/端口，独立进度与单轨控制，智通掉登录/验证码只停智通轨。

**Independent Test**: 提交 `selection="all"` Flow，断言 DB 产生且仅产生 3 条轨道（`boss`/`zhilian`/`zhitong`），调度器分到 3 个独立平台 lane；智通 source 注入 `source_verification_required` 或 `source_login_required` 后 BOSS/智联继续跑完；单轨 pause/resume/stop/retry 仅作用于智通轨。

### Tests for User Story 2（先写 RED）

- [x] T026 [P] [US2] 编写三轨流程与单轨隔离测试（目标文件：`tests/test_zhitong_three_track_flow.py`，新文件同步列入模块地图登记清单；或在 `tests/test_zhitong_integration.py` 追加独立 TestCase 类——为减少文件数优先追加到 `tests/test_zhitong_integration.py` 的 `ZhitongThreeTrackTest` 类）：覆盖 ① `store.create_flow`/`flow_service` 提交 `selection="all"` 落库 `selection="all"`，tracks 恰为 `["boss","zhilian","zhitong"]`（且排序稳定）；② `selection="zhitong"` 创建单轨智通 Flow 成功（验证 DB CHECK 已支持，依赖 T031 迁移先行或本任务先 T031）；③ `PlatformExecutionCapacity`（`app_support.py`）提交三平台任务到不同 lane 并行执行、同平台两任务串行；④ 构造 3 个 mock `JobSource` 跑三轨，智通轨分别返回 `source_verification_required`/`source_login_required`/`source_blocked` 停工后，断言 BOSS 轨与智联轨最终状态均为正常完成；⑤ 对智通 track 单独暂停/继续/终止/失败重试，断言 BOSS/智联 track 的 `status`/`run_id` 不变；⑥ 浏览器账号克隆：`clone_source` 对智通返回新 `ZhitongCdpSource`（非 BOSS 子进程执行器）且传入新账号对应的智通端口、profile_key、`browser_account`、`run_id`，并实现 `preflight_after_profile_switch` 与 `recheck_login`；⑦ `latest_round` 对 `platform="zhitong"`/`selection="zhitong"` 不归一成 `"boss"`。**验证**：先 RED（对应轨道数/白名单缺失），挂载完成后 GREEN。

### Implementation for User Story 2

- [x] T027 [US2] 迁移 041：新建 `webui/zhitong_migration.py` 与 `webui/store_migrations_v9.py` 并薄挂载迁移链与备份判定（目标文件：`webui/zhitong_migration.py`、`webui/store_migrations_v9.py`、`webui/store_migrations.py`、`webui/store_migrations_v1.py`、`webui/store_migrations_v7.py`、`webui/store.py`）：
  - 先写测试 `tests/test_zhitong_migration.py` 并确认 RED：覆盖 v40 库（含 `boss`/`zhilian`/`all` 的 flows 与 flow_tracks、外键关联行与自定义索引）升级后 `boss`/`zhilian` 行逐列相等、`sqlite_master` 中非 autoindex 索引名与定义一致、`PRAGMA foreign_key_check` 为空、可插入 `selection="zhitong"` 与 `platform="zhitong"` 且插入 `platform="foo"` 抛 `IntegrityError`、重复跑 `_migration_041` 幂等；升级前 `_bootstrap_migration_backup` 对 `source_version` 1/27/28/39/40 均生成通过 SHA-256 与 `quick_check` 的 `.sqlite` 备份与 manifest，对 `source_version>=41` 不重复生成；`tests/webui_store/test_store_migrations.py` 中 `schema_version()==40` 的断言按新契约最小更新为 `41`。
  - 实现按 `data-model.md` 第 6 节与 `plan.md` 第 2 节执行（`store_migrations_v7.py` 只改 L24/L35 两行 CHECK；`store.py` 只替换 L201/L208 两处表达式为调用 `zhitong_migration.py` 纯函数且保留 `_MIGRATION_BACKUP_TARGET_VERSION = 28`）。
  - **验证**：`uv run python -m unittest tests.test_zhitong_migration tests.webui_store.test_store_migrations -v` GREEN（若 `test_store_migrations.py` 有 28~40 旧「不备份」断言，仅将该断言更新为新「<41 备份、≥41 不备份」契约，其余原样通过）。
- [x] T028 [US2] 挂载后端 Flow/Track 与执行容量三平台支持（目标文件：`webui/store_flow_core.py`、`webui/store_flow_claims.py`、`webui/flow_service.py`、`webui/app_support.py`、`webui/execution_config.py`）：按 `plan.md` 第 2 节改 `FLOW_PLATFORMS`/`_FLOW_SELECTIONS`、`store_flow_claims` 的 `"all"` 展开与 `ORDER BY CASE`（保持 boss 在 zhilian 前）、`flow_service.py` `_PLATFORM_SET`/`_platforms_for_selection`/报错文案（并 grep 本文件其余 `"boss", "zhilian"` 白名单同法处理）、`PlatformExecutionCapacity._PLATFORMS` 与 `_resume_platform` 集合、`execution_config.py` `_KNOWN_PLATFORM_KEYS`。
  - **验证**：`uv run python -m unittest tests.test_b096_flow_service tests.test_b096_flow_api tests.test_zhitong_integration -v`（其中 `test_b096_*` 仅当存在「`all` 恒 2 轨」数量硬编码断言时按 `plan.md` 第 5 节最小更新为 3 轨期望并保留其余全部断言）。若发现 `flow_submission_service.py`/`flow_preflight_recovery.py` 等黑名单文件有阻塞三轨的硬编码，停止并报告用户请求扩白名单。
- [x] T029 [US2] 挂载账号池克隆与遗留 manifest 保护（目标文件：`webui/account_round_robin_sources.py`、`webui/tuning_rounds.py`）：按 `plan.md` 第 2 节，在 `clone_source` 的智联进程内分支与 BOSS 兜底之间插入 `if platform == "zhitong":` 单行委托 `clone_zhitong_source(...)`（保留原 `breaker`/`cancel_event`/`coarse_filter_provider` 等关键运行上下文按 `clone_zhitong_source` 参数契约传递，`clone_zhitong_source` 内部生成新 `breaker` 实例避免跨平台/跨账号串熔断，共享同一 provider）；切号目录映射处补 `.zhitong` 派生；`tuning_rounds.py` L189 元组加 `"zhitong"`。
  - **验证**：跑 `tests/test_zhitong_integration.py` 中 `ZhitongThreeTrackTest` 克隆用例 + 现有账号轮询聚焦测试（Glob `tests/*round_robin*.py` 或 `tests/*account*.py` 定位，运行聚焦模块）GREEN。
- [x] T030 [US2] 050 受限文件最小追加：`webui/latest_round.py`（目标文件仅此 1 个）：仅改 L15 与 L87 两处集合字面量加 `"zhitong"`（修改行数 ≤2 行，不改其他字节）。**前置检查**：确认该文件在 T001 基线中已提交干净；若仍有未提交 050 改动则先停下找用户。**验证**：`git diff -U0 webui/latest_round.py` 只有 2 行 `-` 与 2 行 `+`；跑 `uv run python -m unittest tests.test_zhitong_integration -v`（含 `latest_round` 对 `zhitong` 识别用例）及现有 `test_latest_round*.py`（Glob 找到准确文件名后运行，**不修改该测试文件**，若其中断言平台集合严格等于两平台导致失败则停止报告用户）。
- [x] T031 [US2] US2 Checkpoint 聚焦回归（不改新文件，仅跑测试）：`uv run python -m unittest tests.test_zhitong_integration tests.test_zhitong_migration tests.test_b096_flow_service tests.test_b096_flow_api tests.webui_store.test_store_migrations -v` 全绿（所有 `ZhitongThreeTrackTest` 用例 PASS）。

---

## Phase 5: User Story 3 — 智通岗位打通结果、历史、导出与周边全部功能 (Priority: P1)

**Goal**: 结果筛选、结果合流、进度卡三轨渲染、历史抽屉、一键筛选、继续筛选、重抓不确定岗位、岗位反馈、外链打开、导出 CSV、配置包与草稿全部支持智通且不串数据。

**Independent Test**: 构造含 BOSS/智联/智通三平台结果、历史轮与 V2 新旧快照，跑后端 `tests/test_zhitong_integration.py` 血管用例与前端 vitest（`zhitongPlatform.spec.ts` 及各组件/composable 新增用例）全过。

### Backend血管（先写测试 RED 再改）

- [x] T032 [P] [US3] 编写后端周边血管集成测试（目标文件：`tests/test_zhitong_integration.py` 新增 `ZhitongPeripheralBackendTest` 类，先 RED）：覆盖 ① 结果历史 API 对 `platform="zhitong"`/`"all"` 返回智通轮次与计数（不落入智联分支）；② 结果导出 CSV 包含 `platform="zhitong"` 岗位行；③ 岗位反馈接口（找到项目反馈路由对应 store/API 方法，测试经 API client 或直接 service 层）接受 `platform="zhitong"` 与合法 `job5156.com` 详情 `source_url` 并保存成功、非白名单平台拒绝；④ `search_packages.py` 条件快照规范化：仅 `boss`/`zhilian` 的旧 V2 快照通过后返回 dict 的 `platformValues`/`overrides`/`exclusiveValues` **不含 `zhitong` 键**且 `boss`/`zhilian` 值不变；含 `zhitong` 的新三平台快照保存→重载后智通公共与 6 私有值完整恢复；缺 `boss` 层仍拒绝；⑤ 后端 `screen_flow`/继续筛选上下文能基于智通 track 生成可继续筛选上下文。**验证**：聚焦 unittest 先 RED。
- [x] T033 [US3] 挂载后端历史、搜索配置包与条件快照兼容（目标文件：`webui/result_history_api.py`【受限 050 文件】、`webui/search_packages.py`）：
  - `result_history_api.py` 严格只改 L15、L34 两处 `_PLATFORMS` 加 `"zhitong"`（改前确认 050 已提交基线，改后 `git diff -U0` 只含这 2 行）；
  - `search_packages.py` `_normalize_condition_snapshot` 按 `data-model.md` 4.2 兼容双/三平台信封（旧两平台输出不注入 `zhitong` 键），其余冻结/签名逻辑不动。
  - **验证**：`uv run python -m unittest tests.test_zhitong_integration -v`（T032 用例转 GREEN）及现有 `tests/` 中搜索配置包聚焦测试（Glob `tests/*search_package*.py` 或 `grep -l search_packages` 定位）GREEN。

### Frontend血管（类型/映射先行，组件/composable 随后）

- [x] T034 [P] [US3] 编写前端智通基础契约测试 `webui/src/__tests__/zhitongPlatform.spec.ts`（先 RED）：覆盖 `PLATFORMS` 三平台顺序；`platformLabel`/`platformDisplayName`/`roundScopeLabel` 对 `zhitong` 分别返回「智通」/「智通直聘」等正确文案、BOSS/智联标签不变；`MAPPING` 全部 6 个统一字段的 `zhitong` 列映射到的每个 label 都能在从后端契约构造（测试内按 `contracts/filters-and-urls.md` 定义的 12 字段 label 列表 fixture）的智通 schema options 中找到，`platformFieldValues("zhitong", ...)` 对全部公共 label 不抛 `mappingError` 且返回非空 option `value`（非 `"不限"` 时）；`applyUnifiedToPlatforms` 保留 `platformValues["zhitong"]` 的 6 个私有键不被覆盖、`boss`/`zhilian` 输出与改前期望一致；`buildConditionSnapshot` 写出 `zhitong` 的 `exclusiveValues` 且 `overrides["zhitong"]` 不含私有键；`validateConditionSnapshot` 接受仅含 `boss`/`zhilian` 的旧快照（返回的内存副本自动补齐智通空默认）且拒绝非法字段；`safeCanonicalUrl("zhitong", ...)` 放行 `https://www.job5156.com/dongguan/job_xxx?from=search` 归一为 `https://www.job5156.com/dongguan/job_xxx`，拒绝 `zhipin.com`/`eviljob5156.com`/非详情路径。**验证**：`cd webui && npx vitest run src/__tests__/zhitongPlatform.spec.ts` 先 RED。
- [x] T035 [US3] 扩展前端平台类型、共享常量与筛选映射器（目标文件：`webui/src/types.ts`、`webui/src/parallelFilterMapping.ts`、`webui/src/discovery.ts`）：按 `contracts/filters-and-urls.md` 第 4/5 节与 `plan.md` 第 4 节修改，导出单一真源 `PLATFORMS = ["boss", "zhilian", "zhitong"] as const`；`ConditionSnapshotV2` 与 `Platform` 类型同步；`parallelFilterMapping.ts` 所有 `Record<Platform, ...>` 字面量补齐 `zhitong` 键并改为按 `PLATFORMS` 遍历，`boss`/`zhilian` 列值一个字符不改；`discovery.ts` 标签函数与 `ResultPlatformFilter`/`RoundStatusScope` 支持 `zhitong`（未知平台标签不静默回退「BOSS直聘」——保留原有对未知非空串的处理或返回原值）。同步更新 `webui/src/__tests__/types.spec.ts` L28 类型断言为三平台联合（仅此行）。04 页 JD 的数组型 extra、中文标签、外链白名单按 `contracts/platform-parameters.md` §2.3 执行。**验证**：`cd webui && npx vitest run src/__tests__/zhitongPlatform.spec.ts src/__tests__/parallelFilterMapping.spec.ts src/__tests__/types.spec.ts` GREEN。
- [x] T036 [P] [US3] 挂载前端 composables 血管（目标文件均在 `webui/src/composables/`：`useDiscoveryState.ts`、`useDiscoveryParallelFlow.ts`、`useDiscoveryTasks.ts`、`useDiscoverySearch.ts`、`useDiscoveryFlowCoordinator.ts`、`useDiscoveryWorkflow.ts`、`discoveryResultSource.ts`、`useLocationDraft.ts`）：
  - 按 `plan.md` 第 4 节对应行把 `["boss","zhilian"]` 数组循环、`{boss:..., zhilian:...}` 初始化、`platform === "boss" ? ... : "zhilian"` 二选一改为按 `PLATFORMS` 遍历或显式映射（含 `zhitong`）；
  - `useDiscoveryParallelFlow.ts`：`selection === "all"` 展开三平台 `confirmed_filters`（单平台保持 `platformValues[platform]` 扁平 dict）；`autoScreenFields` 对智通轨始终传 `platformValues["zhitong"]`；单轨进度与单轨控制遍历三平台；`selection` 联合类型支持 `"zhitong"`；
  - `useDiscoveryTasks.ts` 与 `useDiscoveryState.ts` 的 `recrawlPlatformGuide`/重抓候选改为按实际有不确定岗位的平台集合生成（含 `zhitong`）；
  - 若 `useDiscoveryFlowCoordinator.ts` 在 T003 中被查出含 050 未提交改动（理论上 T001 已要求 050 干净落盘，若干净则只改指定 Record 初始化行、不碰协调逻辑）。
  - **验证**：跑相关现有 vitest 聚焦文件（Glob `webui/src/composables/*.spec.ts` 或 `webui/src/**/useDiscovery*.spec.ts` 确定准确测试文件路径后 `npx vitest run` 运行这些聚焦文件），新增智通 `platformValues` 初始化/快照/重抓断言用例通过（新用例放对应 spec 或 `zhitongPlatform.spec.ts`）。
- [x] T037 [P] [US3] 挂载反馈、继续筛选与平台标签条（目标文件：`webui/src/jobFeedback.ts`、`webui/src/screenFlow.ts`、`webui/src/components/PlatformFilterBar.tsx`——注意后缀是 `.vue`：`webui/src/components/PlatformFilterBar.vue`；另检查 `webui/src/api/discovery.ts`——T003 已核实该文件不存在，实际平台标签在 `webui/src/discovery.ts`，由 T035 负责，本任务跳过）：`jobFeedback.ts` 平台白名单允许 `zhitong`、`safeCanonicalUrl` 加显式 `zhitong` 分支（仅放行 `job5156.com` 域及官方 `/.../job_` 详情路径，剥 query/hash）；`screenFlow.ts` `ContinueTarget`/`continueTargets` 支持 `zhitong`（仅当上下文存在且符合条件才纳入，保持只传 boss/zhilian 上下文时输出不变）；`PlatformFilterBar.vue` 标签映射补 `zhitong: "智通"`。**验证**：`cd webui && npx vitest run src/jobFeedback.spec.ts src/screenFlow.spec.ts src/components/PlatformFilterBar.spec.ts`（以 Glob 确认这些 spec 真实路径，不存在的跳过并在汇报说明）及 `zhitongPlatform.spec.ts` 全 GREEN。
- [x] T038 [P] [US3] 挂载 `JobWorkspace.vue` 与 `OneClickScreenDialog.vue`（目标文件：`webui/src/components/JobWorkspace.vue`、`webui/src/components/OneClickScreenDialog.vue`）：按 `plan.md` 第 4 节改平台 tab 数组/类型、`safeJobUrl` 智通 host 分支（与 `jobFeedback.ts` 同规则）、`EXTRA_LABEL_MAP` 补 `company_property: "公司性质"`、`numeric_id: "平台编号"`、列表过滤条件含 `zhitong`；**跨平台重复簇（FR-041）**：L61/776 的 `extra.cross_platform_dup_of` 成员平台短名与对端副本链接必须走 `platformLabel`/`safeJobUrl` 并支持 `zhitong`，测试构造含智通的重复簇，断言显示「智通」与智通规范链接、不套用 BOSS/智联文案；并按 `contracts/platform-parameters.md` §2.3 处理 `welfare_list`/`keyword_tags` 数组展示与 `company_property`/`numeric_id`/`refresh_time_text` 中文标签；`OneClickScreenDialog.vue` 的 `parallelValues` 初始化、页签类型/标签、`platforms` 默认回退支持 `zhitong`（BOSS/智联原有 tab 文案与选中值不变）。**验证**：`cd webui && npx vitest run src/components/__tests__/JobWorkspace.spec.ts src/components/__tests__/OneClickScreenDialog.spec.ts`（若 spec 文件名不同以 Glob `*JobWorkspace*`/`*OneClickScreen*` 实际路径为准）GREEN，并在对应 spec 追加智通 tab/外链断言用例。
- [x] T039 [P] [US3] 挂载历史抽屉、继续平台引导与账号弹窗验证（目标文件：`webui/src/components/ResultHistoryDrawer.vue`、`webui/src/components/ContinuePlatformGuide.vue`；测试验证 `webui/src/components/BrowserAccountsDialog.vue` 预期 0 改）：
  - `ResultHistoryDrawer.vue` 先确认 T003 结论（若 050 有改动则按受限最小追加）：加 `zhitongItems`、计数、tab 数组、L575 循环支持智通、L583 改 `platform`→`items` 显式映射查表（不再 `platform === 'boss' ? boss : zhilian`）、页签显示名补「智通」；检查文件总行数 ≤1200；
  - `ContinuePlatformGuide.vue` 支持 `guide["zhitong"]` 为真时显示「只继续智通」按钮并 emit `'zhitong'`，原有 BOSS/智联按钮 `data-testid` 不变；
  - 给 `BrowserAccountsDialog` 写一条测试（放 `zhitongPlatform.spec.ts` 或现有 `BrowserAccountsDialog.spec.ts` 追加用例）传入 `platforms: {boss:..., zhilian:..., zhitong:{cdp_port:9224,...}}` 验证渲染智通入口并点击发出 `platform="zhitong"` 事件。
  - **验证**：`cd webui && npx vitest run` 上述对应 4 个组件的聚焦 spec 文件全 GREEN。
- [x] T040 [US3] 受限 050 前端文件最小追加（目标文件仅限：`webui/src/composables/useLatestRound.ts`、`webui/src/composables/useDiscoveryResults.ts`、`webui/src/views/DiscoveryView.vue`）：前置确认 050 已干净落盘。严格按 `plan.md` 第 3 节执行：`useLatestRound.ts` 只把 `'zhitong'` 加入平台数组字面量/类型联合及 TS 直接要求的平台 Record 初始化（≤5 行改动、无新函数）；`useDiscoveryResults.ts` 只把双平台过滤/合流平台列表与标签映射加 `zhitong`（≤8 行、不改 050 合流算法行）；`DiscoveryView.vue` 只改 L594 平台筛选 tab 数组、L1054/1057 重抓平台提示与按钮合并为 `v-for` 平台列表、L1185 `:platforms` 数组加 `'zhitong'`，**改后文件总行数 ≤ 改前行数**，不新增任何 script/style 代码行。**验证**：`git diff -U0 -- <上述3文件>` 逐行人工核对不含 050 逻辑修改且 `DiscoveryView.vue` 净行数 ≤0；运行聚焦 `cd webui && npx vitest run` 上述文件对应的现有 spec（含 `useLatestRound.spec.ts`、结果相关 spec、DiscoveryView 相关 spec——原样不改 050 测试，若原测试因多一平台按钮/tab 需定位调整，先停下判断是否为合理 UI 扩展，只改选择器精确性并记录说明）及 `zhitongPlatform.spec.ts` GREEN。

**Checkpoint (US3)**: 前端聚焦测试汇总 `cd webui && npx vitest run src/__tests__/zhitongPlatform.spec.ts src/__tests__/parallelFilterMapping.spec.ts src/__tests__/types.spec.ts` + 本阶段触碰组件/composable 对应 spec 文件全 GREEN；后端 `uv run python -m unittest tests.test_zhitong_integration tests.test_zhitong_dedupe -v`（`test_zhitong_dedupe` 在 Phase 6 T041 已写 RED 后此处可只跑 integration）GREEN。

---

## Phase 6: User Story 4 — 跨平台去重完整覆盖智通，同时单向保护 BOSS 与智联 (Priority: P1)

**Goal**: 智通去重对手包含 BOSS 和智联；BOSS 对手仍仅智联、智联对手仍仅 BOSS；即使未来平台总名单再扩，BOSS/智联去重也不受影响。

**Independent Test**: `tests/test_zhitong_dedupe.py` 在模拟 store 分别放入三平台同名/近似岗位，分别调用跨平台去重入口断言传入对手集合与过滤结果。

> **说明**：为防止半注册期间 BOSS/智联去重被污染，`DEDUPE_PEER_PLATFORMS` 表已在 Phase 2 T015 同步落地；本阶段补齐完整矩阵测试与文档化不变量。

- [x] T041 [US4] 编写并验证单向跨平台去重专项测试（目标文件：`tests/test_zhitong_dedupe.py`）：用真实临时 sqlite store（走 `store_migrations` 升到 41）插入 BOSS、智联、智通各自的同名同公司岗位记录，分别触发 `current_platform="boss"`、`"zhilian"`、`"zhitong"` 的跨平台去重（直接测去重核心函数的候选查询或经编排层包装函数，选择现有去重入口的真实签名——实施前读 `webui/cross_platform_dedupe.py` L90-160 确认函数名）：断言 ① `boss` 传入的对手岗位集合只含智联记录（断言调 store 查询的对手 platform 参数序列为 `["zhilian"]` 或对手记录集合不含 zhitong）；② `zhilian` 对手仅为 `boss`；③ `zhitong` 对手同时含 `boss` 与 `zhilian` 且按现有跨平台规则过滤智通侧重复项；④ monkeypatch 在 `KNOWN_PLATFORM_KEYS` 临时追加一个虚拟键 `"future_platform"` 时，BOSS/智联去重对手仍不变（证明代码读 `DEDUPE_PEER_PLATFORMS` 而非动态遍历总名单）；⑤ BOSS↔智联双向去重结果与 051 前黄金样本一致。**验证**：`uv run python -m unittest tests.test_zhitong_dedupe -v` GREEN，并检查 `webui/cross_platform_dedupe.py` 源码中不再出现对 `KNOWN_PLATFORM_KEYS` 的遍历用于对手查询。

---

## Phase 7: User Story 5 — 树枝边界清晰，对 BOSS、智联与在途 050 零污染 (Priority: P1)

**Goal**: 用自动化 AST 扫描、黄金输出对照、行数测量与 `git diff` 检查证明树干未混入智通私有业务、BOSS/智联专属文件零改动、050 未被污染。

**Independent Test**: `tests/test_zhitong_boundaries.py` 全绿；对 `<051_BASELINE_COMMIT>` 的黑名单 `git diff` 为空。

- [x] T042 [US5] 编写并跑通树枝边界自动扫描测试（目标文件：`tests/test_zhitong_boundaries.py`）：
  1. **AST import 扫描**：遍历 `webui/platforms_zhitong.py`、`webui/zhitong/**/*.py`、`scripts/zhitong/**/*.py`（含 `__init__.py`），解析全部 `ast.Import`/`ast.ImportFrom`（含函数内延迟 import）：断言模块名不以 `webui.platforms_boss`、`webui.platforms_zhilian`、`webui.source_boss`、`webui.source_zhilian`、`scripts.boss`、`scripts.zhilian` 开头；若出现 `from webui.source import ...` 断言导入符号不含 `BossCdpSource`/`ZhilianCdpSource`（或直接禁止智通模块 import `webui.source` 门面，统一从 `webui.source_breaker` 导入 `SourceOutcome` 等基件——推荐后者并在测试中强制）；同时扫描字符串字面量不含 `scripts/zhilian/`、`scripts/boss/` 子进程调用路径。
  2. **行数与门面门禁**：读取所有新增 `webui/`、`scripts/` Python 文件行数断言 ≤800（并打印 >600 预警提示，新增文件要求 ≤600）；`webui/zhitong/source.py` ≤600；黑名单超限文件 `webui/pipeline_exec_search.py`、`exec_search_api.py`、`pipeline_exec_details.py`、`core.py` 不在改动集（用 `git diff --name-only <051_BASELINE_COMMIT> -- ...` 辅助断言或独立脚本核对）；`DiscoveryView.vue` 行数 ≤ 基线行数。
  3. **卫生纪律自检**：对新 Python 文件 AST 检查无 `getLogger(...)` 调用、无仅含 `Pass` 的 `ExceptHandler`、无未带日志/赋值行为的静默 except。
  4. **BOSS/智联输出黄金等价**：断言 `get_platform("boss").filter_schema.to_dict()` 与 `get_platform("zhilian").filter_schema.to_dict()` 的字段键集合、顺序、option value/label 列表与固定黄金期望完全一致（不含 `zhitong` 字段）；BOSS/智联 `build_plan_item` 在固定输入下的返回 dict 与 `input_hash` 为固定黄金值；`resolve_login_space("boss", ...)`、`resolve_login_space("zhilian", ...)`、`derive_zhilian_profile_dir`、`BOSS_DEFAULT_CDP_PORT=9222`、`ZHILIAN_DEFAULT_CDP_PORT=9223` 输出固定值；`resolve_platform_ai_adapter("boss")`/`("zhilian")` 类型与 `filter_fields` 不变；`stage` 传智联、`company_nature` 传 BOSS 照旧被拒绝。
  5. **FR-024 只读/反绕过静态扫描**：断言智通新增 Python/JS/Vue 代码不含投递、收藏、联系招聘者、获取联系方式等写接口 URL，不含 POST/PUT/DELETE 请求、验证码破解/绕过代码或自动打码依赖；与 AST import 扫描一起作为 FR-024、FR-042、SC-005 的客观证据。
  **验证**：`uv run python -m unittest tests.test_zhitong_boundaries -v` GREEN。
- [x] T043 [US5] 执行 Git diff 边界核对（只读命令，不改文件；基线取 T001 记录的 `<051_BASELINE_COMMIT>`）：在仓库根执行：
  ```powershell
  git diff --stat <051_BASELINE_COMMIT> -- webui/platforms_boss.py webui/platforms_zhilian.py "webui/source_boss*.py" "webui/source_zhilian*.py" scripts/boss scripts/zhilian specs/050-latest-round-ui-fixes
  git diff --stat <051_BASELINE_COMMIT> -- webui/pipeline_exec_search.py webui/exec_search_api.py webui/pipeline_exec_details.py webui/core.py webui/pipeline_exec_filters.py webui/runners webui/source.py webui/source_breaker.py webui/store_jobs.py webui/flow_api.py webui/flow_abandon.py webui/store_flow_cancel.py specs/051-add-zhitong-platform/spec.md webui/package.json webui/package-lock.json AGENTS.md
  ```
  **预期输出均为空**；再运行 `git status --short` 确认未出现黑名单新文件或临时脚本/JSON 残留（一次性脚本已放系统临时目录）。若有任何黑名单文件出现在 diff 中，立即逐行恢复该文件上的越界改动（仅恢复本 051 引入的行，若属基线前已有改动则说明并停下找用户，绝不 `git checkout` 覆盖他人改动）。把核对输出摘要记入交付报告。

---

## Phase 8: 收敛、模块地图登记与一次性最终验证门禁 (Polish & Final Gate)

**Purpose**: 所有用户故事和边界任务完成并聚焦全绿后，完成模块地图合规登记，执行唯一一轮干净的最终全量门禁，向用户汇报并交接真机验收。**本阶段严禁擅自 commit/push/改版本号。**

### 收敛任务（全量门禁前完成）

- [x] T044 收敛检查与聚焦欠账清零（只跑聚焦测试）：运行所有 `tests/test_zhitong_*.py` 模块组合聚焦测试（`uv run python -m unittest discover -s tests -p "test_zhitong_*.py" -v`——这是按模式匹配智通测试文件的聚焦命令，非后端全量，允许在此收敛检查运行）以及本需求修改过的后端共用文件对应的现有聚焦回归（`tests.test_platforms`、`tests.webui_store.test_store_migrations`、相关 `test_b096_*`/`test_flow_service`/`test_search_packages` 等）；前端运行本需求改动组件/composable 对应的所有聚焦 spec。若有失败，只做聚焦返修并重跑聚焦测试直至全绿；测量所有新增/修改 Python 与 Vue 文件行数确认满足 `Line gate`。
- [x] T045 追加登记 051 模块地图（目标文件：`.specify/memory/constitution.md` 唯一目标）：在 `### 模块地图` 表格末尾（所有现有行之后，包括保留原样的 050 三行之后）追加 `plan.md` 第 1 节所有新增源码与数据/测试文件条目（格式、列数与现有地图行完全对齐，描述简明准确；新 `tests/test_zhitong_ai_adapter.py` 若已建也一并登记，未建则不写）。**严禁修改**现有任何一行（特别是 050 三条目与版本/规则段落）。**验证**：`git diff -U0 .specify/memory/constitution.md` 中本次新增仅为末尾 `+` 行（050 若已在基线提交，diff 中无任何 `-` 行；若 050 三行是用户未提交本地改动，确认它们原样保留未动）。然后跑 `uv run python -m unittest tests.test_zhitong_boundaries -v` 确认边界测试仍绿。
- [x] T046 请求用户授权暂存 051 文件（用于仓库卫生测试的 untracked 检查）：向用户列出本需求新增与修改文件清单，说明 `tests/test_repo_hygiene.py::test_no_untracked_non_ignored_files` 要求新文件已被 Git 跟踪（`git add` 暂存即可，不需要 commit），请求用户授权执行 `git add -- <显式 051 文件路径列表>`（**绝不使用 `git add .` 或 `git add -A`**，绝不暂存非 051 文件，绝不执行 `git commit`）。若用户拒绝 `git add` 授权，如实记录并跳到只跑聚焦卫生检查、在最终报告明确标注完整卫生测试中 untracked 项因未授权暂存而未通过/跳过，其余卫生项如实汇报。

### 一次性最终门禁（按顺序各执行一次；严格记录每次命令与结果）

- [x] T047 运行干净后端全量测试（唯一一次计划内全量；命令：`uv run python -m unittest discover -s tests`）：输出完整保存到系统临时目录日志文件以便提取失败清单（不要写进仓库目录）。若失败，记录失败测试 ID 清单并**立即进入 T051 全量失败聚焦返修流程，不得无改动重跑 T047**。
- [x] T048 运行前端全量测试（在 `webui/` 目录执行 `npm test`，仅执行一次干净运行）：若失败，保存失败文件与用例清单，转入聚焦返修（不重复无改动重跑全量）。
- [x] T049 运行前端生产构建与类型检查（在 `webui/` 目录执行 `npm run build`，含 `vue-tsc --noEmit && vite build`）：确认 `zhitong` 类型联合与 `MAPPING`/`Record` 类型零编译错误。若失败，对失败文件做聚焦修复并先跑 `npx vue-tsc --noEmit` 聚焦类型确认，收敛后再重跑 build。
- [x] T050 运行仓库卫生检查（命令：`uv run python -m unittest tests.test_repo_hygiene`，执行前确认 T046 授权处置已明确）：核对无新增本地绝对路径泄露（注意 `test_no_local_paths_or_credentials_in_tracked_files` 会扫描源码中是否写入本机仓库绝对路径——**源码与 docstring 中一律不写本机绝对路径，用相对路径表述**，Spec Kit 文档若在跟踪范围内被扫也检查 `tests/test_repo_hygiene.py` L239 的扫描范围以文件后缀白名单为准，代码/测试 `.py` 中严禁出现盘符绝对路径字面量）、无敏感串、logger/except 规范、版本一致、hooks 配置正常。

### 全量失败后的聚焦返修（仅在有失败时执行）

- [x] T051 全量/最终门禁失败聚焦返修（条件任务，失败时才执行）：把 T047~T050 记录的失败清单按模块分组，只对失败用例和直接受影响文件做最小修复（仍在 `plan.md` 白名单内；若根因必须改白名单外文件，**停止并报告用户申请扩白名单**，不擅自越界）；每次修复后只跑失败测试的聚焦 `unittest`/`vitest` 命令直至全部失败用例通过。确认所有返修都已落盘且相关聚焦测试通过后，再返回 T047 做一次新的「最终确认序列」（并在交付汇报中如实说明发生了几轮最终全量及每轮原因，绝不隐瞒首轮失败）。若 T051 发现修复涉及新文件，`git add` 也需重新确认覆盖。

### 交付汇报与真机人工验收交接（非代码任务，如实汇报）

- [x] T052 汇总证据并向用户做简洁中文交付汇报（不写业务代码）：报告内容包含 ① 051 各 Story 完成情况与对应聚焦/最终门禁结果（贴命令与真实 pass/fail 数字，未执行的项明确写未执行）；② 树/枝边界证据（黑名单 diff 为空、AST import 0 违规、`DiscoveryView.vue` 行数未增长、`latest_round.py` 仅改 2 行等）；③ `constitution.md` 仅追加模块地图行的说明，以及 `git add`/commit 的实际授权与执行状态（明确告知尚未 commit/push）；④ 单独提醒既有问题：智联 `zhilian_city_codes.json` 在 `pyproject.toml` `force-include` 漏配属 051 之前就存在的问题，本次按边界铁律未动，问用户是否要另开任务修；⑤ 若 Phase 0 的 T004 登录样本核实因用户未配合登录而未完成，必须显著标注「推广标记常量尚未用登录样本冻结，当前不误杀普通岗」并给出补做步骤。
- [x] T053 真机人工验收（**需用户配合手动执行，AI 不得在未连接真实浏览器/账号时冒充完成**；严格按 `quickstart.md` B 节 B1~B6 逐项执行）：与用户约好时间后，按 B1 独立浏览器/9224 端口与 `.zhitong` 目录确认 → B2 未登录拦截与登录后预检 → B3 智通单平台闭环与私有筛选/详情/外链 → B4 「全部」三轨并行、智通单轨暂停继续与单轨掉登录隔离、结果/CSV/历史/反馈 → B5 单向跨平台去重观察 → B6（用户自愿）旧库副本升级前自动备份验证。每完成一项立即向用户汇报亲眼验证结果；若用户本轮不做真机验收，最终状态如实写「自动化测试已完成，真机人工验收待用户配合进行」，Todo 验收项保持未完成不谎报。

---

## Phase 8 执行记录（2026-12-30 交付链连续执行）

- **T042 通过**：`tests.test_zhitong_boundaries` 11 项全绿；AST import 0 违规、只读扫描 0 违规、BOSS/智联 schema/plan/登录空间/AI filter_fields 黄金哈希不变；新增 Python 文件全部 ≤600 行（`source.py` 拆分出 `source_support.py` 后 585 行）。
- **T043 通过**：`git diff --stat 0445426 --` 对 BOSS/智联专属、050 Spec、黑名单超限文件与打包/AGENTS 两组路径输出均为空。
- **T044 通过**：`uv run python -m unittest discover -s tests -p "test_zhitong_*.py"` = 154 tests OK；前端受影响 spec 聚焦通过；`DiscoveryView.vue` 1198 行（≤ 基线 1202）。
- **T045 通过**：`constitution.md` 仅追加 33 行模块地图（含 `source_support.py` 与全部智通测试），`git diff -U0` 无删除行；边界测试重跑仍绿。
- **T046 通过**：用户已明确授权；使用显式 051 路径列表执行 `git add`（未 commit/push），`git status` 无遗留未跟踪的 051 文件。
- **T047~T051 通过（两轮全量）**：第一轮 3958 tests 出现 17 failures + 8 errors（均为两轨夹具未随三平台扩展、本地路径文档字面量、1201 行红线）；按失败清单聚焦返修后 136 项聚焦全绿；第二轮 3958 tests 仅剩 1 项卫生检查（未跟踪新文件），授权暂存并清掉 Spec 本地路径后卫生 15/15 绿。前端 `npm test` 83 files / 1822 tests 全绿；`npm run build`（含 `vue-tsc --noEmit`）绿。
- **T052/T053**：交付汇报见本轮回复；真机人工验收交用户按 `quickstart.md` B1~B6 执行，未冒充完成。
- **T053 真机验收（2026-12-31 00:17~00:41 执行，用户已登录智通）**：
  - B1/B2：独立 9224 窗口、固定 `.zhitong` 目录；未登录时任务正确 `paused`（`登录已失效，需重新登录`），登录后预检通过。
  - B3：`软件测试|东莞` 2 页，抓取 4 条真实岗位；详情 JD 140~677 字；AI 精筛 2 match / 1 not_match / 1 uncertain（`partial` 属待人工确认）；结果接口返回 `platform=zhitong`、干净 `job5156.com/dongguan/job_*` 外链、企业性质/规模/行业/福利/招聘者活跃（`当前在线`）字段完整。
  - B4：私有筛选 `updateIn=7` + `sortBy=8` 生效——结果仅剩 2 条且刷新时间 12月28日、12月26日（近一周内、按最新排序）。
  - B5：`selection=all` 三轨并行（BOSS 30 / 智联 20 / 智通 2 条），智通轨先完成、BOSS/智联继续跑至 done；三轨结果无同公司同标题重复。
  - B6：升级前自动备份 `webui-v40-to-v41-20261230-234001.sqlite`（239,341,568 bytes）+ manifest（含 sha256、无绝对路径）；升级后 BOSS 9 / 智联 5 条历史岗位与旧流程记录完整。
  - 真机暴露并已修复 3 个缺陷（均补聚焦回归）：① `ZhitongAiAdapter.domain_selection` 返回 `None` 导致 AI 阶段 `AttributeError` → 改为空选择对象；② 列表 runner 在 about:blank 上直接发相对 `/s/result` 请求解析失败 → 先导航并等待页面可用；③ 单条详情未把 `cdp_port` 传给 runner（写成 job 字段）导致 `port=0` 连不上 CDP → 补 kwarg 传参并加断言。
  - 验收辅助说明：浏览器会在每轮成功后自动关闭，智通登录态是会话型 `per` Cookie，故每轮前用 CDP 导出/回注同一份 Cookie 恢复登录；该动作只在临时目录脚本内，未改产品代码与 profile 配置。

- **收尾复核：以点扩面的平台适配核查（2026-12-31 02:00~02:30）**：
  - 起因：主流程（抓取/AI/结果/三轨/迁移）已验，但「新平台进入既有周边功能」的适配点未系统核过。
  - 核查方法：① 扫「同时认识 boss 与 zhilian、却不认识 zhitong」的非测试文件；② 逐个核对账号、收藏、结果页外链、历史、继续筛选、通知、调参、环境检查、打包与 README。
  - 已确认正常（无需改）：账号 API 每个账号返回 `boss/zhilian/zhitong` 三平台与各自 CDP 端口；继续筛选引导、历史抽屉、一键筛选默认平台组、结果页平台滑块、CSV 导出、跨平台去重、迁移备份均含智通；`location_catalog` 不含智通属设计（智通走自有城市/区县快照，`location_scope` 显式分流）。
  - 已修复 4 处真实缺口（各补回归）：
    1. `JobWorkspace.vue` 结果页「打开原文」按平台校验外链时只有 BOSS/智联分支，智通岗位被当 BOSS 校验而返回空 → 三家统一复用 `safeCanonicalUrl`（单一权威）。
    2. `App.vue` 收藏抽屉外链同样只区分智联/其余，智通收藏是死链 → 同上改为按 `job.platform` 复验。
    3. `webui/zhitong/source.py` 预检结论从不写登录态缓存，导致账号页智通状态永远停留在未记录 → 新增 `persist_login_state`（`source_support.py`），`ok→logged_in`、`not_logged_in→not_logged_in`、不可达/结构异常→`unknown`，受限信号不写（对齐 016 与 BOSS/智联口径）。
    4. 账号对话框说明只写「BOSS 与智联窗口」、README 标题/简介/多平台章节仍是两平台 → 文案与文档补齐智通。
  - 已发现但按边界未改：
    - `webui/core.py` 的 legacy BOSS-only 入口对 `zhitong` 返回 400「未知平台键」（智联为 422 `legacy_platform_not_supported`）；core.py 属 T048 黑名单重文件，`test_zhitong_boundaries` 明确禁止改动，按边界保持现状并记录。
    - 平台品牌色令牌（`themes/base/theme.css`）只有 BOSS/智联两套，智通当前回落到 BOSS 配色；项目规则要求视觉以 `design/` 设计图为准，缺智通设计稿，未擅自配色。
  - 复核验证：智通聚焦 159 项、`test_webui_core` 25 项、前端全量 1824 项、`npm run build` 全绿；随后重跑一次后端全量做最终确认。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (T001~T005 基线、端口与快照事实)**: 无前置依赖；**T001（050 基线落盘与隔离确认）阻塞 T006 及之后全部编码任务**。T004/T005 若用户暂未配合登录，可按标注的保守空规则/公开字典快照路径降级推进纯代码，但留下未冻结标记并在 T052 汇报。
- **Phase 2 (T006~T016 Foundational)**: 依赖 Phase 1 的 T001~T005（至少 T001/T002/T005 完成；T004 未完成时 `PROMOTION_RULES` 为空）。T010 与 T015/T016 必须成套收敛，中途不进入用户故事阶段。
- **Phase 3 (US1, T017~T025)**: 依赖 Foundational 完成。T020（`scripts/zhitong` runner）与 T021（`source.py`）是 US1 适配器主体；US1 Checkpoint T025 通过即代表 MVP 独立闭环可用。
- **Phase 4 (US2, T026~T031)**: 依赖 Foundational；其中 T027（DB 041 迁移）是 T026 中 `selection="zhitong"` Flow 入库测试通过的前提（编码顺序上先写 T026 测试看 RED，再完成 T027+T028+T029+T030 转 GREEN）。与 US3 的非重叠文件任务可并行，但 `tests/test_zhitong_integration.py` 被多阶段共用——同一时刻只由一个任务编辑该文件（跨阶段任务上未标 `[P]` 的集成测试任务串行执行）。
- **Phase 5 (US3, T032~T040)**: 依赖 Foundational（前端 T035~T040 只需 Phase 2 完成即可并行于 US1/US2 后端开发，但共享 `types.ts` 的 T035 须先于其他前端挂载任务 T036~T040 完成）。
- **Phase 6 (US4, T041)**: `DEDUPE_PEER_PLATFORMS` 表在 T015 已落地（防污染），T041 专项矩阵测试依赖 T027（数据库升到 41 含三平台数据入库）后可跑；纯内存去重函数断言不依赖迁移。
- **Phase 7 (US5, T042~T043)**: 依赖 US1~US4 代码全部落盘；在 T044/T045 前后各复核一次（T045 只改 `constitution.md` 地图后重跑 `test_zhitong_boundaries`）。
- **Phase 8 (T044~T053)**: 必须等 Phase 1~7 所有聚焦测试全绿才开始；严格顺序 T044 → T045 → T046（授权）→ T047 → T048 → T049 → T050（有失败时插入 T051 并收敛后再走确认序列）→ T052 → T053（真机人工）。

### Parallel Opportunities

- Phase 1：T002、T003 可并行（均只读）；T004 与 T005 在浏览器上下文就绪后可并行（T004 核实列表推广字段，T005 拉字典/城市，写入不同文件）。
- Phase 2：测试文件任务 T006、T007、T008、T009 全部 `[P]` 不同文件可并行；私有模块 T011、T012 可并行，T013 与 T014 可并行（注意 T013 同时建 `test_zhitong_platform.py`，不与 T006~T009 同文件冲突）；T015 与 T016 改不同主干文件可并行，但都必须在 T013/T014 完成后做闭环验证。
- Phase 3：runner 测试 T017、T018、T019 三个不同测试文件可并行；T020（`scripts/zhitong/`）与 `platforms_zhitong` 已完成的 T014 AI 测试补充可并行；T021 依赖 T020 接口签名但可先用注入 runner 桩开发 `source.py`。
- Phase 5：前端 T036、T037、T038、T039 在 T035 完成后目标文件互不重叠，可并行；T040 因涉 050 超限/敏感文件单独串行审查执行。

---

## 需求覆盖索引（自检完整性）

### User Story 覆盖

| User Story | 主实现阶段 | 任务 |
|---|---|---|
| US1 单平台完整闭环 | Phase 2 + Phase 3 | T006–T025 |
| US2 「全部」三轨并行 | Phase 4 | T026–T031 |
| US3 结果/历史/导出/周边 | Phase 5 | T032–T040 |
| US4 跨平台去重单向保护 | Phase 6 | T041 |
| US5 树枝边界零污染 | Phase 7 | T042–T043 |
| 收敛与最终门禁 | Phase 8 | T044–T053 |

### FR-001 ~ FR-048 覆盖

| FR | 覆盖任务 ID |
|---|---|
| FR-001 平台注册与身份、未知平台显式报错 | T010、T013、T015、T016、T035 |
| FR-002 「全部」三轨并行 | T026、T028、T036、T040 |
| FR-003 独立进度与单轨控制 | T026、T028、T036 |
| FR-004 单轨异常隔离 | T019、T021、T026、T028、T031 |
| FR-005 桌面端入口与主题兼容 | T034、T035、T036、T037、T038、T039 |
| FR-006 强制登录态 | T017、T020、T021、T022、T025 |
| FR-007 独立浏览器目录 `.zhitong` | T013、T021、T022、T029 |
| FR-008 独立 CDP 端口（默认 9224） | T002、T010、T013、T021、T022 |
| FR-009 登录空间与浏览器保护 | T022、T029、T032、T039 |
| FR-010 账号池与实例克隆（进程内） | T021、T026、T029 |
| FR-011 官方 JSON `/s/result` 页内请求、不引新依赖 | T017、T020、T024、T042、T043 |
| FR-012 分页参数 `pn`/`pageSize=20` 不混 SSR | T017、T020 |
| FR-013 翻页终止与防死循环、过滤剩 0 不停页 | T017、T020 |
| FR-014 断点续跑与停止响应（页回调/sleeper） | T007、T012、T017、T020 |
| FR-015 推广广告剔除（样本核实后冻结） | T004、T008、T013、T017、T052（未核实时如实标注） |
| FR-016 保守关键词噪音排除与英文边界 | T008、T013、T017（集成计数） |
| FR-017 空结果契约与二次确认 | T019、T021（`reported_empty` + `empty_evidence` 三键） |
| FR-018 列表阶段即供初筛字段映射 | T008、T013 |
| FR-019 独立详情页 `#pcDetail` 后台读取 | T018、T020、T021（不借智联/BOSS 脚本） |
| FR-020 职位身份 `positionKey` 与 URL 归一 | T008、T013、T034（`safeCanonicalUrl`）、T037、T038（host 白名单） |
| FR-021 `data-state` 严格三分法 | T009、T014、T018 |
| FR-022 详情字段合并（标准 detail 键 + extra） | T009、T014、T019、T021、T023 |
| FR-023 详情批量执行/限速/超时/重试/熔断与错误码 | T018、T020、T021、T023 |
| FR-024 严格只读边界（无投递/收藏/联系/联系方式写接口、无验证码绕过） | T042（只读/反绕过静态扫描）、T043 |
| FR-025 地区能力（全国/城市/区镇、无商圈）与 city/areaIdList/locationList | T005、T007、T012、T013、T021 |
| FR-026 多区镇「关键词 × 地区」组合展开 | T007、T012、T021、T025 |
| FR-027 公共筛选远端映射（薪资/经验/学历/规模/行业） | T006、T011、T019、T021 |
| FR-028 远端粗筛后本地与 AI 精筛兜底 | T014、T016、T019、T021、T025 |
| FR-029 招聘者活跃纯本地判定、含糊标签不拦截 | T006、T009、T014、T023 |
| FR-030 智通 6 项私有筛选与独占隔离 | T006、T011、T013、T034、T035 |
| FR-031 筛选呈现与转换隔离（私有值只作用智通轨） | T011、T013、T034、T035、T036 |
| FR-032 字典/地区码表快照与打包配置 | T005、T011、T024、T034 |
| FR-033 快照缺失/选项为空时 `enabled_for_new_tasks=False` | T011、T013、T034 |
| FR-034 跨平台去重对手显式白名单 | T015、T041 |
| FR-035 去重单向保护（BOSS/智联输出不变、智通对比双方） | T015、T041、T043 |
| FR-036 前端平台类型联合、标签常量、`ResultPlatformFilter` | T034、T035 |
| FR-037 结果合流/运行结果标识/导出 CSV 支持三平台 | T032、T033、T036、T039 |
| FR-038 消除「非 BOSS 即智联」二选一分派 | T035、T036、T037、T038、T039、T040 |
| FR-039 草稿/配置包/筛选映射新旧快照兼容 | T032、T033、T034、T035、T036 |
| FR-040 账号管理、反馈平台白名单、`job5156.com` 外链白名单 | T022、T032、T037、T039 |
| FR-041 跨平台来源/重复簇成员的平台名与链接不串 BOSS/智联 | T037、T038（L61/776 重复簇）、T039 |
| FR-042 智通私有逻辑内聚于专属模块/子包 | T042、T043 |
| FR-043 智通模块 0 import BOSS/智联专属模块与脚本 | T020、T042 |
| FR-044 BOSS/智联专属文件与 `scripts/boss*`/`scripts/zhilian*` 零改动 | T042、T043 |
| FR-045 主干只走注册表/显式映射查表、旧分支输出等价 | T010、T015、T016、T022、T028、T042 |
| FR-046 不修改 050 规格/算法与用户本地 constitution 条目 | T001、T030、T040、T043 |
| FR-047 迁移 041、迁移前一致性备份、存量数据/索引/外键不变 | T027、T028 |
| FR-048 宪法模块地图登记与 Python 800/Vue 1200 体量红线 | T042、T045、T050 |

> 本表按 `spec.md`（2026-12-30 冻结版）FR-001~FR-048 原文逐条重排，任务编号取本文件正文。实施中若新增、拆分或合并任务，必须同步更新本表；禁止再用「编号近似/差一位」方式对号。

### Edge Cases 覆盖索引（spec.md 15 条）

| Edge Case | 覆盖任务 |
|---|---|
| 游客数据残缺不做兜底 | T019、T021、T022、T025 |
| 首屏 10 条 SSR 与接口 20 条不混拼 | T017、T020 |
| 过滤后空页不等于翻到底 | T017、T020 |
| 分页循环重复 `positionKey` 防死循环 | T017、T020 |
| 推广字段未核实前不冻结、不误杀 | T004、T008 |
| 下架页残留旧 JD 只认 `data-state` | T009、T014 |
| `data-state` 未知枚举/缺属性返回 `invalid_output` | T009、T014 |
| 招聘者活跃含糊标签不拦截、不拿 `freDateStr` 冒充 | T009、T023 |
| 薪资面议/区间空洞不伪造数值 | T006、T011 |
| 行业树不对齐交本地/AI 精筛 | T006、T016、T028 |
| 英文短缩写 `IT` 不命中 `TITOK`/`WAIT` | T008 |
| 区镇数量上限（单组合单区镇） | T007、T012、T021 |
| CDP 端口冲突如实报错、不 kill 无关进程 | T002、T022 |
| 旧配置包/草稿无 `zhitong` 槽位兼容 | T032、T033、T034 |
| 050 未落盘时禁止并行改 050 文件 | T001、T030、T040、T043 |

### Success Criteria 覆盖索引（spec.md SC-001~SC-010）

| Success Criteria | 覆盖任务 |
|---|---|
| SC-001 单平台 7 类场景 100% | T009、T017、T019、T021、T025、T026 |
| SC-002 词根 4 类用例 100%、误杀 0 | T008 |
| SC-003 三轨单控/隔离/结果保留 100% | T026、T032、T036 |
| SC-004 去重对手集合 100%、BOSS 输出差异 0 | T041 |
| SC-005 专属文件 diff 0、050 diff 0、import 0 | T042、T043 |
| SC-006 BOSS/智联接入前后输出一致 100% | T042 |
| SC-007 迁移备份 100%、存量变化 0、旧快照一致 100% | T027、T032 |
| SC-008 6 公共 + 6 私有筛选转换 100%、选项非空、独占冲突 0 | T006、T011、T034 |
| SC-009 真机单平台 + 三轨并行验收 | T053 |
| SC-010 最终门禁一次全绿、模块地图与体量红线 | T044、T045、T047、T048、T049、T050 |

**文档自检结论**：FR-001~FR-048 每条至少 1 个实现/验证任务；spec.md 15 条 Edge Cases 与 10 条 Success Criteria 均已落到任务。截至 2026-12-31 全部任务已交付：T001/T004/T005 操作型前置已补齐，T003 的 1 个基线旧红按用户决定记为豁免；T024 复核时补做 wheel `force-include`（此前仅进 PyInstaller `.spec`），T053 真机 B1~B6 已逐项验收并在上方回填证据。
