# Career Scout 项目规则

本仓库公开。以下规则约束所有人与所有 AI 代理。`AGENTS.md` 是本项目规则唯一权威；`CONTRIBUTING.md` 面向人类贡献者，`packaging/README.md` 面向打包发布操作，二者只保留各自特有内容并引用本文件。

本文件继承 Codex 全局个人规则，只补充 Career Scout 的项目专属约束。项目规则可以细化全局规则，但不构成提交、推送、发布、删除文件或修改外部数据的授权；这些动作仍需遵守全局授权边界。

## 设计前必读

- 本项目只面向桌面使用，不考虑手机端适配。开发、审查和验收均不包含手机端布局或交互，不因手机端问题扩展任务范围；Spec、Plan、Tasks 中的相关要求以本规则为准。
- 本地开发设计新东西前，先看 `roadmap/README.md`（路由：本目录有什么、去哪找）与 `PLATFORM_KNOWLEDGE.md`（平台线索、外部参考入口）；该目录仅本地存在且已 `.gitignore`，公开仓库不含。有可借鉴零件就借鉴，没有现成方案再自由发挥。
- 做前端视觉设计（新主题、换肤、改版式、新页面、调色）前，先看 `design/` 下的界面设计图，**以图为准、不从代码推断视觉**（该目录仅本地存在且已 `.gitignore`；页面编号与规则见 `design/README.md`）。
- 用户明确要求学习相关内容时，优先查看 `.learnmap/`（该目录仅本地存在且已 `.gitignore`）。

## 功能开发流程与架构边界

- 本项目的功能需求必须先完成 grill-me 边界质询并冻结需求；冻结后进入完整 Spec Kit 流程：`speckit-constitution → speckit-clarify（按需）→ speckit-specify → speckit-plan → speckit-tasks → speckit-implement → speckit-converge`。该项目硬性流程不替代全局授权边界。
- 项目架构原则、文件边界与职责分层以 `.specify/memory/constitution.md` 为准；Plan/Tasks 必须写明允许修改、禁止修改、新增文件和引用方向。
- 主题实现统一存放于 `webui/src/themes/`，每个独立主题一个子目录，样式、组件、动效、资源、预览和专属测试集中存放；公共组件不得写入具体独立主题的专属实现，主题通过统一注册入口接入。通用明暗切换、长按 1 秒打开主题选择及偏好保存逻辑必须保留，模块约定见 `webui/src/themes/README.md`。
- 文件规模红线：Python 文件原则上不超过 800 行，Vue 文件原则上不超过 1200 行。超过红线的文件在未拆分前，普通功能不得继续向其中追加新逻辑；拆分必须单独建立 Spec。行数红线与超限债务棘轮统一由 `tests.test_repo_hygiene` 执行（排除 `tests/**`），超限基线唯一登记于 `tests/coverage_manifests/baselines.py` 的 `OVERSIZED_FILES`（只降不升）。以下为 2026-09-14 实测的超限产品文件（仅作定位线索，不代表实时行数，实时是否超限以红线检查为准）：`scripts/maintenance/historical_recovery.py`、`webui/exec_search_api.py`、`webui/pipeline_exec_details.py`、`webui/pipeline_exec_search.py`、`webui/runners/recrawl_task.py`、`webui/task_continue_api.py`、`webui/updater.py`、`webui/src/views/DiscoveryView.vue`（Vue 文件，红线 1200）。

## 树干、树枝与树叶（通用、平台专属与平台私有取值的边界）

- 树干 = 通用：报错、提示、历史、结果状态、流程规则，以及前端筛选框架、输入框、字段名、schema 与快照格式等共用载体。
- 树枝 = 平台专属：抓取脚本、平台字段、接口与页面细节、平台侧判定手法，只属于该平台。
- 树叶 = 平台私有取值：城市码、薪资/年限/学历/性质/规模/行业档位、字段枚举、能力有无与判定口径；只随本树枝，必须逐平台查清，不得共用、上移或横移。
- 载体公用、取值不公用：同一个学历框，选项来自当前平台的树叶；禁止把 A 平台码值带到 B 平台。
- 树叶必须带来源（官方字典、真机样本、页面选项）与核实日期，无来源不得入库。
- 在任一平台发现的问题，先剥离成通用问题在树干解决，再让各平台适配；问题在哪发现不等于在哪修。
- 归属看"逻辑为谁服务"，不看文件位置；树干中不得出现平台名、平台字段或平台特例。
- 方向唯一：树枝适配树干，不是树干适配树枝。
- 检验四条：新增平台不改树干；删掉任一树枝树干仍能跑；树干找不到平台名；换掉任一平台树叶，其它平台输出不变。
- 新增平台必须附"树叶清单"（码表、字段、能力有无、来源与核实日期），未完成不得实现；测试须证明 A 平台码值不出现在 B 平台。
- 唯一注册点：新增平台只允许在 `webui/platform_specs.py` 与 `webui/src/platformRegistry.ts` 登记，树干其余文件零平台改动；确需改动树干载体（schema、快照格式、流程契约等）时，须单独说明理由并获用户确认。

## 开发验证节奏与命令

- 开发、调试和返修过程中只运行聚焦测试、原失败用例和直接受影响的必要相邻回归；禁止每次修改后机械运行后端全量。
- 同一个用户目标下的前置拆分、功能实现和返修视为一条交付链，不得让每个子 Spec、子批次各自重复运行后端全量。
- 整条交付链全部收敛后才运行一次干净的后端全量：`uv run python -m unittest discover -s tests -t .`（`-t .` 不可省，确保测试模块以 `tests.*` 包内身份导入并加载 `tests/__init__.py` 进程级钩子）。全量失败时必须保留失败清单与输出，先只跑失败用例及受影响范围；禁止为了获取失败名称或确认未修复状态立即重跑全量。
- 只有实际修复完成、原失败用例与直接回归通过并再次收敛后，才允许进行下一次最终全量确认；两次全量之间必须有明确相关改动和聚焦通过证据。
- 分层运行：测试模块的 fast/mid/slow 归属唯一登记在 `tests/tiers.py`，按层运行 `uv run python -m tests.run_tier fast`（或 `mid`/`slow`）；Windows 平台差异子集清单在 `tests/windows_platform_subset.txt`，用 `uv run python -m tests.run_tier --include-file tests/windows_platform_subset.txt` 运行。
- 前端测试：在 `webui/` 执行 `npm test`。
- 前端构建：在 `webui/` 执行 `npm run build`。
- `tests/test_e2e_smoke.py` 是使用临时数据库、测试客户端和外部边界桩的跨层自动化冒烟，不得冒充真实浏览器、真实账号和真实数据的端到端验收。
- 本项目暂不把某个测试文件指定为真实 E2E 命令；用户要求真实端到端测试时，必须经由项目对外入口使用项目已就绪的真实环境，无法执行时明确报告未执行。

## DB 标识与查库

- 每个 Career Scout 数据库都应有一行 `db_meta(id=1)`，`env` 只允许 `live` 或 `test`。
- 用户说“查最新流程/最新数据”时，先运行 `uv run python scripts/db_info.py`（或 `--db` 指定库）确认 `env` 和最新 run，再查询；不要默认项目内 `.webui-state` 为正式数据。
- 正式运行库在用户数据目录 `~/.career-scout/webui/webui.db`；`.webui-state` 和临时目录里的库都是测试/隔离库。

## 提交与推送

- 提交或推送前先运行：`uv run python -m unittest tests.test_repo_hygiene`，失败禁止提交和推送。
- 查看 `git status` 与 `git diff --cached`，确认没有无关文件、临时文件、密钥或不应提交产物。
- 提交信息使用 Conventional Commits（`feat|fix|docs|style|refactor|test|perf|build|ci|chore|revert`）；卫生测试校验最近 3 条非 merge 提交格式。
- 卫生检查须阻断本地设计、运行数据及构建产物入库，校验全部版本位置；凭据命中只报告文件、行号与规则，不回显命中内容。钩子保留失败详情，失败不得换解释器绕过。
- 已结束交付的文件范围审计固定在其历史提交区间，保留原范围与越界拒绝检查；不得用旧 Spec 白名单永久限制后续已授权改动。

## 钩子

- `hooks/pre-commit`：卫生测试 + 暂存区 whitespace 检查，失败阻断提交。
- `hooks/pre-push`：卫生测试 + 待推送差异 + 提交身份 + 前端现场构建校验（产物不入库，推送前用当前源码重建验证），失败阻断推送。
- 启用方式：`git config core.hooksPath hooks`；卫生测试校验该配置已启用。

## 收口任务验证与命令边界
- 本节只定义已获授权后的动作范围、顺序和检查，不自动授予提交、推送、上传、发布、推 tag 或删除产物的权限。
- 提交、推送、打包、发布、删旧产物等收口任务默认只运行：`uv run python -m unittest tests.test_repo_hygiene`、hooks、`git diff --check`、`git status`、`scripts/release_check.ps1`（若已生成）。
- 收口任务默认不跑全量后端测试、全量前端测试或额外 `npm run build`；只有用户明确要求“全量/全部测试/完整验证”时才执行。
- 命令意图映射：
  - “提交push” = commit + push；若所在主题分支已并入 main，随本次收口一并删除该分支并清理相关临时工作树；不含创建 Release、推 tag、上传资产。
  - “并入/合并/合入 main” = commit + 并入 main + push + 删除已并入的主题分支（本地与远端同名分支）+ 清理相关临时工作树；不含创建 Release、推 tag、上传资产。
  - “构建/打包” = 构建本地 EXE/DMG 与 SHA256；不含 GitHub Release。
  - “删旧版/删除旧构建” = 只删除 `.release/` 内非当前版本产物；不删除源码、历史记录或 `.release` 目录本身。
  - “发布/上传/推 tag/创建 Release” = 外部发布动作，必须单独明确授权。
- 用户明确指定版本号时直接采用；低于当前版本时说明应用内更新影响即可，不阻塞执行。
- 版本提升优先使用 `scripts/bump_version.py`；用户指定任意版本时使用 `--set <version>`。

## 文件边界

- 不提交真实 Key、Cookie、密码、本地绝对路径、旧账号名或旧项目名。
- 本地运行数据、缓存、构建产物、测试生成物、凭据文件一律加入 `.gitignore`，禁止 `git add -f`。
- 新增文件先判断是否公开、是否对别人运行项目必要；`git status` 出现意外新文件时优先处理，不要直接提交。

## 提交身份

- 作者与提交者邮箱必须为 `czyooutzilas@gmail.com`。

## 版本与发布

- 版本提升必须用 `scripts/bump_version.py`（`patch|minor|major` 或用户指定 `--set x.y.z`），同步：`pyproject.toml`、`webui/package.json`、`webui/package-lock.json`、`uv.lock`、`scripts/boss_cdp_raw.py`、`tests/test_desktop_shell.py`、`README.md` 标题，并生成 CHANGELOG 条目。
- 语义：patch=Bug 修复、文案、样式或小型兼容功能；minor=独立且明显扩展产品能力的兼容功能；major=破坏兼容性的变更、重大重构或里程碑。
- 构建产物命名 `CareerScout-v<version>.*`；`.release/` 已有同名产物时，`packaging/build_exe.ps1` 必须显式传 `-Force` 才允许覆盖。`build_exe.ps1` 的打包镜像地址从环境变量 `CAREER_SCOUT_MIRROR_HOST`（或 `MIRROR_HOST`）注入，未设置则跳过。
- 用户明确授权推送 `v*` tag 后，双平台发布流水线 `.github/workflows/release-macos.yml`（workflow 名 `release`）按 `release-preflight`（构建前核对版本、CHANGELOG 摘要与镜像清单一致性）→ 并行 `test-gate`（Linux 后端全量 + 前端测试）与 `test-gate-windows`（Windows 平台差异子集）→ 并行 `build-exe`/`build-dmg` → `publish-mirror` → `publish-release` 顺序执行：两包齐全后先由 `publish-mirror` 调 `scripts/publish_mirror.ps1 -RequireAllPlatforms` 上传两包、远程核对 SHA256 并在服务端自包含单进程内合并、一次原子替换 `$MIRROR_PATH/manifest.json` 的 `win`/`mac` 条目（缺任一必需镜像 vars/secrets 即硬失败，不跳过、不 `continue-on-error`），回读确认远端清单两平台均指向本次版本后，才由 `publish-release` 把 EXE、DMG 及各自 `.sha256` 与从 CHANGELOG 提取的同源正文一次挂到同一 Release。手动触发（`workflow_dispatch`）只跑前置检查、测试与并行构建自检，不推镜像、不建 Release。发布后核对该 tag 的 Release 四个资产与镜像清单 `win`/`mac` 均已就位；推 tag、上传、创建 Release 本身仍需单独明确授权。

## 方向类记录写法

- 用户语言中出现「方向」一词（如"记个方向""这是我们以后的方向"）时，记录必须写成**抽象、宏大、自包含**的方向表述：独立成文、不依赖任何具体案例也能看懂，任何 AI 拿起来就能理解。
- 方向记录**禁止**：用具体事情当例子（具体岗位、某次筛选、具体数字等）、写具体做法或优化步骤、聚焦单一事件。
- 正例：`AI 筛选判定分层可靠化 —— 确定性判定规则化、模糊判定归 AI、判定可复核`。
- 反例：`某轮筛选里日薪岗一个放行一个拦截`——这是 Bug 现象，应进 BACKLOG 的 Bug 条目，不是方向。
- Bug 条目允许写具体现象细节；方向条目不写，两者不要混。

## 文档卫生

- README 等说明文档随功能/行为变化实时更新；新增或变更用户可感知能力时，先检查相关文档是否需要同步。
- 更新说明（GitHub Release Notes 与 CHANGELOG 条目）只允许简单列表：
  修复：
  -xxx
  增加：
  -xxx
  优化：
  -xxx
- 条目正文禁止标题（`##` / `###`）、加粗等符号，禁止英文术语与晦涩字段名；一句话说清用户可感知改动。CHANGELOG 保留 `## [版本号]` 标题用于定位。

### 更新说明写作规范

面向用户的更新说明（CHANGELOG 条目与 GitHub Release Notes 同一份文字，从 CHANGELOG 读取填充）按以下口径写：

1. **只写用户能感觉到的事**：写"用户得到什么"（增加/优化/修复后的体验），不写"怎么做到的"（不写测试、代码结构、内部重构、技术细节，也不出现"补抓一轮""重新确认""合并计算"这类机制词）。
2. **每条一句话、一件事、一行以内（约 25 字封顶，含类别词）**；出现"并、还、也"多半是两件事，拆成两条或砍掉次要的。全版按用户价值排序，3~6 条封顶，凑数的不要。
3. **不列清单、不抄原文、不举细节例子**：不罗列字段或名词清单，不引用界面文案原文，不写"如双休、大小周和 996"式的具体举例。
4. **类别词表**（每条开头用其一）：
   - `增加`：多了用户能用的新东西
   - `优化`：用起来更顺、更快、更好看
   - `修复`：之前坏了/不对的事，现在好了
5. **素材平时攒、发布时取**：开发/还债每完成一件用户可感知的事，随手以本口径记进 CHANGELOG；发布时直接读对应版本条目填入 GitHub Release，不现场编。
6. **正反例**：
   - 反例（太简）：`修复：常规修复`；反例（太技术）：`重构 filterGroups 派生逻辑，新增 12 种旋转动效`。
   - 反例（太细）：`抓取中断后剩余岗位会自动补抓一轮，能救回来的都会救回来`；`简历画像会记录公司、任职区间和毕业时间等可靠信息`。
   - 正例：`增加：全新的万花筒彩蛋主题，可长按顶部入口切换`；`优化：浏览器与账号入口合并，切换账号更顺手`；`修复：抓取中断后不再丢岗位`。

## 测试卫生

- 删除产品功能或模块时，同一次改动必须把对应测试、假件与常量一并删除，不留孤儿测试。
- 共用他处测试假件用引用，不整段复制（tests 顶层已有 `__init__.py`，跨文件引用写 `from tests.<模块> import ...`，禁止以裸 `test_xxx` 顶层模块名重复导入同一文件）。
- 进仓库的自动测试必须自身可执行；靠手动开关（如环境变量）才能跑的，必须在文件头标注“手动资产”，不得默默恒跳过。
- 没有实际调用方就不写“预留”产品函数。
- 大重构收尾时顺手做一次零引用盘点，确认无孤儿代码再收工。

## 测试输出纪律

- 测试日志、输出重定向禁止写入项目根目录，一律使用系统临时目录（`$env:TEMP`）。
- 自产临时文件（日志、缓存、测试产物）当轮清理；发现根目录出现中转文件立即删除，不得以已被 `.gitignore` 忽略为由保留。
