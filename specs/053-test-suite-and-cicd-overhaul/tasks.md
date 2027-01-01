# Tasks: 测试体系全面化与 CI/CD 工程改进

**Spec**: [spec.md](./spec.md) · **Plan**: [plan.md](./plan.md) · **Research**: [research.md](./research.md)

**执行纪律**：一次性连续执行，不分批停顿等确认。每批末尾只跑该批聚焦验证；干净全量只允许两次（T001 基线、T070 收敛）。

**通用约束**：

- 新增文件后必须先 `git add`，否则 `tests/test_repo_hygiene.py:54` 的未跟踪文件门禁判红。
- 日志与临时产物写系统临时目录，禁止落项目根目录。
- 基线与棘轮**唯一存放处**是 `tests/coverage_manifests/baselines.py`，该文件在批次 0 建骨架，后续只改值不改存在性。
- 验收需要「改动产品代码」时，一律在 `git worktree` 临时工作树或进程内替身里做，不在主工作区改。
- 每新增或删除一个测试文件，必须同步登记/注销 `tests/tiers.py`，否则 T025 的「每模块有且只有一个分层归属」会红。批次 4 末尾由 T057 统一复核一次。

**标记**：`[P]` 可并行；`[USn]` 对应 spec 用户故事；`—` 后为验证方式。

---

## 批次 0：基线与前置（阻塞后续全部批次）

- [x] **T001** [US4] 记录改动前基线 — 项目根执行 `uv run python -m unittest discover -s tests 2>&1 | Tee-Object -FilePath "$env:TEMP\full_before.txt"`，记录总耗时、用例总数、失败数 — 验证：文件存在且三项数字写进交付报告；**全 Spec 唯一一次基线全量**
- [x] **T002** [US3] 查明收集数与执行数差额 — `TestLoader().discover('tests')` 拿收集数，与用户口径 3,752 对比，逐类归因：条件跳过、父类同名覆盖、非 `test` 前缀、文件未发现、`__test__` 标记、重复定义 — 验证：归因数之和等于差额，或明确指出差额来自口径差异
- [x] **T003** [US3] 固定「源码长相断言」扫描口径 — 明确算不算 `Path.read_text`、`open().read()`、`inspect.getsource`、`readFileSync`、读 CSS/JSON 配置 — 验证：按该口径重复检索两次结果一致
- [x] **T004** [US4] 新增 `tests/__init__.py`（≤60 行）空骨架 — 验证：`git add` 后 `uv run python -m unittest discover -s tests -t .` 能收集，用例数与 T001 一致
- [x] **T005** [US4] 同步全量命令到 4 文件 5 处：`ci.yml:50,99`、`release-macos.yml:59`、`README.md:238`（该行无 `uv run` 前缀，按原样加 `-t .`）、`AGENTS.md:39`。同时修正 `AGENTS.md` 中「tests 顶层无 `__init__.py`，跨文件引用写 `from tests.<模块> import ...`」一句——T004 之后该前提失真 — 验证：`uv run python -m unittest tests.test_public_assets` 通过；AGENTS.md 中不再有与现状矛盾的表述
- [x] **T006** [US4] 确认 `tests/__init__.py` 不被忽略 — 验证：`git check-ignore tests/__init__.py` 退出码非 0
- [x] **T007** [US4] 建 `tests/coverage_manifests/baselines.py` 骨架（≤160 行，值为空占位）与目录 `__init__.py` — 验证：`git add` 后能被 import；此时不登记任何值

## 批次 1：全盘审计（所有删改的授权依据）

- [x] **T010** [P] [US3] 后端五类审计 — 按 T003 口径分 `behavior` / `surface` / `duplicate` / `skipped` / `orphan`，产出 AuditEntry（字段见 [data-model.md](./data-model.md)） — 验证：清单覆盖全部出现点，每条带文件与行号；未归入 `surface` 的写明原因
- [x] **T011** [P] [US3] 前端读文件断言审计 — `webui/src` 下 17 个含 `readFileSync` 的 spec 逐条归类 `delete` / `rewrite` / `keep` — 验证：清单覆盖全部出现点；`rewrite` 必须写明替代的行为断言
- [x] **T012** [P] [US3] 轮次复审文件逐契约对比 — 6 个文件（`test_b096_round2_review.py` 379 行、`round3_review` 343 行、`round4_review` 391 行、`quality_round4` 217 行、`final_review` 668 行、`review_regressions` 120 行），列出各自断言了哪些契约、跨文件重复点、与 flow-track 无关的用例 — 验证：产出「契约 → 去向」映射表，覆盖全部用例
- [x] **T013** [P] [US3] 跳过与孤儿审计 — 15 处平台跳过（`test_browser_registry.py` 5、`test_env_check.py` 5、`test_window_controls.py` 4、`test_desktop_shell.py` 1）逐条填 SkipRecord；孤儿用 `find_spec` 扫对 `webui`/`scripts`/`tests` 的导入 — 验证：15 条齐全；孤儿带文件与符号名
- [x] **T014** [US3] 汇总登记表并冻结 — 合并 T010~T013，编 id，确定每条 `disposition` — 验证：未归类条目数为 0；把「授权移除清单」显式定义为 `delete` + `merge` 中的冗余副本，供 T039 使用

## 批次 2：测试基建（导入方式、模板库、分层）

- [x] **T020** [US4] 新增 `tests/db_template.py`（≤180 行）：建模板、复制、排除开关。建模板设 `CAREER_SCOUT_ENV=test`，建完 `PRAGMA wal_checkpoint(TRUNCATE)` 并断言无 `-wal`/`-shm`；复制用 `copyfile` + `os.chmod(dst, 0o666)`（不可用 `copy2`，会继承只读位） — 验证：临时目录实验，复制库可读写、表数 65、`db_meta.env == "test"`
- [x] **T021** [US4] 在 `tests/__init__.py` 包装 `webui.store.TaskStore.__init__`：目标路径不存在时先 `copyfile` 模板再走原逻辑。注意 `webui/store.py` 另有 217/247/296 行附近的直连 sqlite 连接不走该入口，需列出哪些用例不受影响 — 验证：`uv run python -m unittest tests.webui_store.test_store_domains` 通过且耗时明显下降
- [x] **T022** [US4] 扩大排除排查：实测 108 文件用临时目录、47 文件直接构造存储对象，逐一确认哪些依赖「全新空库」或「旧版本库」；把 `test_store_migrations.py`、`test_migration_backup.py`、`test_indexes.py` 及排查结果加入排除名单 — 验证：在 `git worktree` 临时工作树里删掉一条迁移语句，排除名单内用例必须全部变红；主工作区不动
- [x] **T023** [US4] 新增 `tests/tiers.py`（≤220 行）：登记全部测试模块的三层归属与依赖标签，取值固定 `browser`/`subprocess`/`socket`/`user_home`/`real_sleep`/`db`/`app` — 验证：模块数与 `discover` 收集到的模块数一致，无重复登记
- [x] **T024** [US4] 新增 `tests/run_tier.py`（≤80 行）：支持 `fast|mid|slow`，并支持 `--include-file <清单文件路径>`，清单文件每行一个模块名，只跑清单内模块（供 T061 的 Windows 子集使用） — 验证：`uv run python -m tests.run_tier fast` 完成；`--include-file` 指向只含一个模块的清单时只跑该模块
- [x] **T025** [US4] `test_repo_hygiene.py` 增两条：每个测试模块有且只有一个分层归属；快层模块不得含外部依赖标签 — 验证：临时从 `tiers.py` 删一个模块，卫生测试必须红
- [x] **T026** [US4] `tests/__init__.py` 增真实等待探测（记录单次 ≥0.05 秒睡眠），快层结束有记录则报错 — 验证：快层加 `time.sleep(0.1)` 必须红；移除后恢复

## 批次 3：断言处置（按 T014 登记表执行）

- [x] **T030** [US1] 删除后端 `surface` 类中 `disposition=delete` 的断言（按表逐条，不预设条数） — 验证：每删一处跑该文件聚焦测试；改产品文案不导致任何测试变红；**额外验证「拆分文件」「重命名内部函数」两类改动同样不红**
- [x] **T031** [US1] 改写后端 `disposition=rewrite` 的断言为行为断言 — 验证：每条改写后注入对应故障必须变红
- [x] **T032** [US1] 处置前端 17 个 spec 的读文件断言（按 T011 清单）。**例外**：`tests/test_qiancheng_filters.py:99-107` 读 `webui/src/qiancheng/filterMapping.ts` 属跨语言契约，按 FR-008 判 `keep`，不在本任务删除 — 验证：改 `styles.css` 数值、改界面文案、拆分前端文件、重命名前端内部函数，四类改动前端测试均不变红
- [x] **T033** [US1] 核对既有 `webui/src/__tests__/jobFeedback.spec.ts`（532 行）：**504-531 行已覆盖 http 拒绝与非白名单域名拒绝**，先逐条比对确认缺口，确认有缺口才补；禁止重写该文件 — 验证：`git diff` 只允许新增用例；若已全覆盖则不改动并在报告里写「已覆盖」
- [x] **T034** [US1] 行数红线迁入 `test_repo_hygiene.py`：Python 800 / Vue 1200，排除 `tests/**`。**先重新测量**，只把确实超线的文件写进 `baselines.py`（实测 `historical_recovery.py` 1043 行、`pipeline_exec_details.py` 806 行；`DiscoveryView.vue` 1197 行未超 1200，不登记） — 验证：超线文件加一行必须红；未超线文件加一行不红
- [x] **T035** [US1] 删除两处比红线更严的历史门槛：`test_zhitong_boundaries.py:133-143`（当前行数不得超过基线提交时的行数）、`:93-100`（600 行门槛） — 验证：`DiscoveryView.vue` 与对应文件合法加行不再变红；红线 1200 仍生效
- [x] **T036** [US1] 复核现有两处已绑定区间的审计：`test_zhitong_boundaries.py:122-131`（已绑定 `0445426..afcb335`）、`test_b096_final_review.py:581-588`（已绑定交付区间常量） — 验证：用 `git show` 读区间内外的历史快照证明判定正确，不实际改动产品文件。**这条是复核，不是改造**
- [x] **T037** [US1] 跳过处置：`test_env_check.py` 5 处补 `os.path.join`/`dirname` 补丁后删装饰器；`test_browser_registry.py` 5 处中 107/117/127 已注入 env 与 exists，**删装饰器即可**，186/399 两处把 Windows 字面量换成临时目录真文件；`test_desktop_shell.py` 1 处改分支断言；`test_window_controls.py` 4 处保留并补 SkipRecord — 验证：非 Windows 模拟下 11 处真实执行；跳过总数降到 4
- [x] **T038** [US1] 产出合并映射表：对 6 个文件每个用例定去向——进 `tests/test_flow_track_atomicity.py`、进 `tests/test_flow_track_failure_closure.py`、**移交 T040 承接（列出清单）**、按 T014 删除 — 验证：映射表覆盖全部用例，四类去向都有
- [x] **T039** [US1] 按映射表建两个目标文件（各 ≤800 行），类名方法名不变，按契约去重；架构类用例暂标 TODO 等 T040 承接；**完成后删除 6 个轮次复审源文件** — 验证：本任务只看三件事——两文件建成、6 个源文件已删、移交清单已列；**守恒不在此核对**，由 T040 在承接后一次性做
- [x] **T040** [US1] 新增 `tests/test_architecture_boundaries.py`（≤260 行），承接 T038 移交的用例；含树干零平台名棘轮与注册点收敛。**棘轮名单必须独立冻结，不得从 `PLATFORM_SPECS` 派生**——否则新平台一注册就自动合法 — 验证：新增一处平台名必须红；新平台注册不改变已有基线；移交用例已就位；**守恒核对在此一次性完成：①用例多重集：原用例集 = 两个新文件 + 本文件 + 授权移除清单；②断言语法指纹：授权移除之外的每个用例，`ast.parse` 后对每条 `assert*` 取哈希（去行号与空白），多重集必须守恒**
- [x] **T041** [US1] 真实等待处置：替换产品节流调用的等待、保留时长断言；测试自身改事件驱动或最小轮询；保留 3 处真实超时用例放慢层并登记 — 验证：快层无 ≥0.05 秒睡眠记录；节流时长断言仍存在且能红
- [x] **T042** [US1] 环境绑定用例改为不变量断言：`test_process_executor.py` 的计时阈值、窗口尺寸类断言 — 验证：负载波动下重跑 3 次结果一致
- [x] **T043** [US1] 删除自证（**必须在 T030/T031 完成后**）：按类别各抽样至少一次故障注入，填 DeletionRecord — 验证：`safe` 条目有替代守卫；`rolled_back` 条目已改为行为断言

## 批次 3.5：打包前置修复（必须先于 T050）

- [x] **T063** [US6] 修补两个打包 spec：`packaging/career_scout.spec:123-143` **与** `packaging/career_scout_macos.spec:64-72` 都要补 `zhilian_districts.json`、`boss_business_districts.json`（`webui/location_catalog.py:17-18` 定义、`:165` 实际读取）。两个 spec 现状都是只收 6 个 json — 验证：两个 spec 均含两文件；本地打包后解包确认在 `data/` 下。**这张格子在 T050 里是阻断项，必须先绿**

## 批次 4：守卫（三轴矩阵 + 测试自身）

- [x] **T050** [US2] 新增 `tests/test_platform_coverage_matrix.py`（≤420 行），固定 15 维：①平台身份唯一 ②输入适配器可加载 ③AI 适配器可加载 ④抓取源可构建 ⑤迁移模块已登记 ⑥非零迁移版本号唯一 ⑦去重对手存在且不指向自己 ⑧快照专属键一致 ⑨快照文件存在且可解析（含城市码来源子检查） ⑩打包已收集该平台数据文件 ⑪前后端平台列表一致 ⑫前端筛选标签均在该平台合法选项内 ⑬新平台已登记 URL 规范化 ⑭树干不出现平台名（棘轮） ⑮树干不出现私有码值（报告项）。阻断项上线时全绿；⑨来源字段、⑫缺快照平台、⑮为报告项 — 验证：4 平台 × 15 维全跑；**用进程内替身改注册表结果**造缺格必须报红且从启动到报红 ≤10 秒（不改产品文件）
- [x] **T051** [US2] 新增 `tests/coverage_manifests/entries.py` 与 `tests/test_entry_coverage_matrix.py`（≤200 行），双向检查入口清单 — 验证：清单加一个不存在的入口键必须红；代码新增入口不登记也红
- [x] **T052** [US2] 新增 `tests/coverage_manifests/states.py` 与 `tests/test_state_coverage_matrix.py`（≤200 行），双向检查状态与结果分桶 — 验证：同上
- [x] **T053** [US2] 新增 `tests/test_test_health.py`（≤480 行）：孤儿（`find_spec`）、恒跳过、空壳断言（恒真/自比较/空循环/吞断言）、无上限超时（判属性链根，避免 `mock.call` 误报）。**首轮只产出全仓存量清单并写入 `baselines.py`，不转硬拦**——否则上线即被存量打红 — 验证：用进程内构造的四类样本各一条必须全部抓出（不依赖存量）；整文件运行 ≤2 秒；「不 import 被测模块」按**静态扫描（AST）口径**判定，不查 `sys.modules`（包级钩子本身会加载 `webui.store`，不算违反）；运行后无残留文件
- [x] **T054** [US2] 冻结全部基线并转硬拦：树干平台名命中（95 文件 / 636 次）、确实超线的 2 个文件行数、**装饰器式平台跳过数 4**、无超时调用存量与空壳断言存量（后两项取自 T053 首轮产出）。**计数口径**：跳过只计 `@unittest.skipUnless(sys.platform...)` 这类装饰器；运行期 `self.skipTest(...)` 不计（仓内另有 11 处运行期跳过，属条件跳过，不纳入本基线） — 验证：任一基线变大必须红；四类守卫自此全部硬拦，不再只报不拦
- [x] **T055** [US2] 修正硬编码平台名，**只做一件**：`test_qiancheng_platform.py:66-78` 的打包文件名改为按注册表派生。**`test_qiancheng_boundaries.py:75` 的 `NEW_PLATFORM_TOKENS` 改为纳入 T040 的冻结基线，不做注册表派生**——实测同文件 116-120 行检查的前端树干文件里有 41 处平台名，派生后会立刻变红，且与 T040「棘轮名单不得从注册表派生」口径相反。`:41` 的 `LEAF_TOKENS` 不动（树叶码值） — 验证：新增假平台时打包文件名自动覆盖；树干棘轮基线不因新平台注册而变化
- [x] **T056** [US2] 新增 `webui/src/__tests__/platformCoverage.spec.ts`（≤180 行），覆盖前端平台列表一致与 URL 规范化登记 — 验证：`npm test` 通过；临时删掉一个平台的规范化登记必须红
- [x] **T057** [US2] 批次 4 收尾刷新分层登记：把本批与批次 3 新增、删除的测试文件全部同步进 `tests/tiers.py`，再跑 T025 — 验证：`test_repo_hygiene` 的分层归属检查通过；任一模块漏登记必须红

## 批次 5：CI/CD 工程

- [x] **T060** [US5] 改造 `ci.yml`：拆为快检查（push：卫生 + 前端测试 + 前端构建 + 后端快层）与全量（夜间定时 + PR 到 main + tag）。保留原 `uv run python -m unittest discover -s tests -t .` 命令契约 — 验证：普通 push 只触发快检查与 Windows 子集（`full-suite` 跳过），10 分钟内完成（真实 GitHub 实测：分支 push run `53130172042` 与 `53130178170` 前 push 检查 1 分 21 秒～2 分 01 秒完成，`full-suite` skipped；Windows 子集 50～64 秒通过）
- [x] **T061** [US5] 生成 Windows 平台差异用例子集清单，接入 Windows 作业，用 `run_tier.py --include-file` 运行 — 验证：Windows 作业只跑子集；清单在文件中可读
- [x] **T062** [US6] 修改 `packaging/build_exe.ps1` 四处：依赖缺失自动安装（对齐 `build_dmg.sh:54-57`）、打包器改用 `uv run pyinstaller`（对齐 `build_dmg.sh:76-77`）、镜像地址从环境变量注入、补平台前置断言 — 验证：**用临时虚拟环境**验证依赖自愈，不卸载本机依赖；不设环境变量时跳过注入且不报错
- [x] **T064** [US6] 合并发布为双平台流水线：tag 触发后两平台并行构建，同一 Release，同一套镜像凭据，`update_manifest.py` 分别传 `win` / `mac` — 验证：真实推 `v1.11.4` tag（release run `53143779142` 终态全 success，ci tag run `53143779949` success）：Release `v1.11.4` 同时挂 EXE/DMG 与各自 `.sha256` 共 4 资产；镜像清单 `latest`/`win`/`mac` 均为 `1.11.4`，外网实下两包哈希与清单、GitHub 资产三方一致
- [x] **T065** [US6] 先复核 `scripts/release_check.ps1` 现有六段（标签纪律含 `-SkipTagCheck`、版本一致、前端重建、卫生、空白、产物），**保留全部现状**，只补「镜像清单条目与版本一致」一项，并把整组检查放到发布流水线构建之前 — 验证：故意改错清单条目版本，构建之前失败并指出位置；本地收口流程仍可用
- [x] **T066** [US7] 新增 `scripts/scan_git_history.py`（≤220 行）：扫凭据、私钥、本地绝对路径、旧账号、内网地址。**必须在 T062 之后执行**——镜像 IP 仍写在 `build_exe.ps1` 里，先改注入再扫，否则命中自身 — 验证：对全历史跑一次，输出只有文件/行号/规则名
- [x] **T068** [US7] 依 T066 结果出处置清单：每条命中给出「改当前文件 / 需用户决定是否改写历史 / 判定为误报」三选一，只写清单不执行 — 验证：清单覆盖全部命中，无遗漏
- [x] **T069** [US7] 处置后重扫：执行 T068 清单中「改当前文件」与「判定误报」两类后重跑扫描 — 验证：命中数归零方满足 SC-015；未归零必须明写「未达成」并列出剩余项，不得默认为通过
- [x] **T067** [US7] 公开前置准备：列出分支保护需要哪些必需检查（名称取自 T060/T064 的实际作业名）、保护哪些分支；只写清单，不改仓库可见性、不开保护 — 验证：清单可直接照做；外部动作等用户单独授权

## 批次 6：收敛与交付

- [x] **T070** [US4] 链末干净全量一次，与 T001 对比耗时与用例数 — 验证：耗时不超改动前；用例数不低于基线；失败数为 0 （原测试侧收口全量 4101 条/677.278s 余 12 条改动前偶发失败；经用户追加授权修连接层后终态全量 4106 条/1305.782s 0 失败 0 报错，见 timing-comparison.md 第 7 节）
- [x] **T071** [US1] 前端测试与构建 — 验证：`npm test` 全绿、`npm run build` 成功
- [x] **T072** [US1] 仓库卫生检查 — 验证：`uv run python -m unittest tests.test_repo_hygiene` 通过
- [x] **T073** [US1] 四类验收证据：全盘审计报告、耗时对照、删除自证记录、矩阵报红输出 — 验证：四份都在且可复核
- [x] **T074** [US1] 交付报告：做了什么、删了什么、守卫拦住了什么、基线与终值对照、未执行项 — 验证：每个数字对应到前面任务的产出

---

## 依赖关系

```text
T001 ─> T004 ─> T005 ─> T006
T007 ─> T034 / T053 / T054（骨架先建，后续只改值）
T002 独立
T003 ─> T010 / T011
T010~T013 ─> T014 ─> T030~T043
T004/T006 ─> T020 ─> T021 ─> T022
T020 ─> T023 ─> T024 ─> T025 ─> T026
T012 ─> T038 ─> T039 ─> T040
T030/T031 ─> T043
T037 ─> T054
T034 ─> T054
T053 ─> T054（存量由 T053 首轮产出，T054 冻结转硬拦）
T039/T040 ─> T050
T063 ─> T055
T039/T040/T050/T051/T052/T053/T056 ─> T057 ─> T070
T063 ─> T050（维度⑩ 是阻断项，必须先在 3.5 修完）
T023/T024 ─> T060 ─> T061
T062 ─> T064 ─> T065
T062 ─> T066 ─> T068 ─> T067
全部 ─> T070 ─> T071 ─> T072 ─> T073 ─> T074
```

## 禁止事项

- 不得为每个批次跑后端全量；只有 T001 与 T070 两次。
- 不得修改 `webui/**` 产品运行代码（`webui/src/**/__tests__/**` 除外）。需要验证「改产品代码会怎样」时，在 `git worktree` 或进程内替身里做。
- 不得为凑矩阵而修改 `data/**` 平台快照。
- 不得执行「公开仓库」「开启分支保护」两个外部动作。
- 不得在项目根目录留下日志或临时产物。
- 不得用注册表派生结果当作树干棘轮比对名单。
- 不得重写 `webui/src/__tests__/jobFeedback.spec.ts`。

## Phase 7: Convergence

- [x] T075 排查并消除 T070 最终全量中 12 条改动前已存在的 Windows SQLite WAL 并发/后台线程时序偶发失败（需单独授权产品侧修复 Spec，本 Spec A 部分不改产品运行代码），使失败数为 0 并复验 per T070/SC-011 (partial)（已完成：用户单独授权产品侧连接层修复「写前探测+关旧连接重开」；终态全量 4106 条 0 失败）
- [x] T076 处置全历史 661 条敏感信息命中 — 用户于 2027-01-01 明确指令「首先将我的仓库转为公开」「全部做完」，按 T076 括号内「用户确认可接受」分支执行：不改写 Git 历史、保留历史 661 条命中现状并转公有（仓库已实测 `PUBLIC`）；原 SC-015「命中归零」字面标准由用户当次明确指令豁免，已在 delivery-report.md 如实披露 (user-accepted)
- [x] T077 真实 GitHub 发布流水线验收（用户 2027-01-01 授权「全部做完」后执行）：推 `v1.11.4` tag 云端并行构建 EXE/DMG、同一 Release 四资产齐、镜像清单 `win`/`mac` 同步；线上版本不一致构建前拦截实测（run `53143779142` 首次 preflight 拦截线上旧清单 `mac 1.10.2 != latest 1.10.4`）；普通 push 快检实测 1～2 分钟出结果 per SC-012/SC-013/SC-014
- [x] T078 仓库转公开与 main 分支保护开启（用户 2027-01-01 授权后执行）：仓库 `PUBLIC`；`main` 保护 `protected=true`（必需检查 `quick-check`/`windows-platform-subset`/`full-suite`、strict、enforce_admins=true、禁强推禁删除）；已在真实 PR #2/#3/#4/#5 确认三检查原样出现且全绿后合并 per FR-040/T067
- [ ] T079 向用户确认并统一更新说明条数口径（AGENTS.md 更新说明规范 3~6 条 vs scripts/release_summary.py 校验 3–8 条），确认前不改任一方 per AGENTS.md 更新说明写作规范 (contradicts)
