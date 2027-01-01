# Implementation Plan: 测试体系全面化与 CI/CD 工程改进

**Branch**: `053-test-suite-and-cicd-overhaul` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/053-test-suite-and-cicd-overhaul/spec.md`

## Summary

两块交付，一条交付链。

**A 测试体系**：先全盘审计（后端 195 文件 + 前端 17 个 spec），产出五类条目与 337 项差额归因；再按登记表处置约 146 处后端源码断言与 84 处前端读文件断言（删 / 改行为断言 / 留策略守卫）；同时把行数红线归位到仓库卫生检查、把 15 处平台跳过降到 4 处、把 6 个轮次复审文件按契约合并；然后把建库改成「建一次模板、用例复制」并按依赖类型分三层；最后补三轴覆盖矩阵（平台/入口/状态）与四类测试自身守卫。

**B CI/CD**：把两个同构作业拆成「push 快检查」与「夜间/PR/tag 全量」，Windows 不再跑全量；Windows 打包搬上云端并与 Mac 合并到同一发布流水线，两个包挂同一发布页、都同步镜像；版本一致性核对前置到构建之前；补全历史敏感信息扫描脚本。

**关键判断**：A 部分不改产品运行代码。B 部分必然改打包脚本与流水线，这是「Windows 云端出包」的直接前提。

## Technical Context

**Language/Version**: Python 3.11、Node 20、Vue 3 + TypeScript

**Primary Dependencies**: Flask、SQLite（迁移至版本 42）、PyInstaller、vitest、`uv`、npm

**Storage**: SQLite；测试使用临时库，正式库在用户数据目录

**Testing**: 后端 `unittest`（静态声明 4,089 个方法，实际执行 3,752 项）；前端 `vitest`

**Target Platform**: Windows（本地与 CI）、macOS（云端 CI）、Linux（云端 CI）

**Project Type**: 桌面应用（Python 后端 + Vue 前端 + PyInstaller 打包）

**Performance Goals**: 干净全量不慢于改动前（当前约 25 分钟）；快层 ≤ 5 分钟；push 快检查 ≤ 10 分钟

**Constraints**: 只动测试侧（A）；打包脚本不得依赖本机环境（B）；平台唯一注册点不可扩散

**Scale/Scope**: 后端 195 个测试文件、79,457 行；前端 17 个含读文件断言的 spec；4 个平台；2 个打包目标

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原则 | 判定 | 说明 |
|---|---|---|
| I 职责分层 | 通过 | 只新增测试基建文件，不向产品文件追加逻辑 |
| II 单文件尺寸边界 | 通过 | 新增测试文件各自 ≤ 800 行；产品文件一个不动 |
| III 引用方向 | 通过 | 测试 → 产品单向；产品不得 import 测试。新增的 `tests/__init__.py` 只做进程级钩子，不被产品引用 |
| IV 拆分与重构纪律 | 通过 | 本 Spec 本身就是测试体系改造的专用 Spec，不混入功能开发 |
| V 验证门禁 | 通过 | 见 Verification Gate；分批实施只在链末跑一次干净全量 |

## File Boundaries

*GATE: Must be completed before `/speckit-tasks`.*

### Allowed files（允许新增或修改）

**后端测试**

- `tests/**`（全部现有测试文件，按登记表删改）
- `tests/__init__.py`（新增，进程级只读钩子）
- `tests/db_template.py`（新增）
- `tests/tiers.py`（新增）
- `tests/run_tier.py`（新增）
- `tests/test_repo_hygiene.py`（修改：并入行数红线、分层归属校验）
- `tests/test_platform_coverage_matrix.py`（新增）
- `tests/test_entry_coverage_matrix.py`（新增）
- `tests/test_state_coverage_matrix.py`（新增）
- `tests/test_test_health.py`（新增）
- `tests/test_architecture_boundaries.py`（新增）
- `tests/coverage_manifests/`（新增目录：入口清单、状态清单、豁免与棘轮登记）

**前端测试**

- `webui/src/**/__tests__/**`（现有 spec 文件的删改；注意 `jobFeedback.spec.ts` **已存在 532 行**，其中 504-531 行已是 `safeCanonicalUrl` 的行为断言，只做核对与补用例，禁止重写）
- `webui/src/__tests__/platformCoverage.spec.ts`（新增）

**CI/CD 与发布**

- `.github/workflows/ci.yml`（改造：拆快检查与全量）
- `.github/workflows/release-macos.yml`（改造：合并为双平台发布流水线，或改名）
- `packaging/build_exe.ps1`（修改 4 处：依赖自动装、打包器调用方式、镜像地址注入、平台前置断言）
- `packaging/career_scout.spec` 与 `packaging/career_scout_macos.spec`（两个 spec 都要补两个缺失的数据文件，见 T063；已核实属真实缺陷，无附加条件）
- `scripts/publish_mirror.ps1`（修改：与流水线解耦，支持环境变量传入凭据）
- `scripts/release_check.ps1`（如已存在则修改，不存在则新增：版本一致性前置检查）
- `scripts/scan_git_history.py`（新增：全历史敏感信息扫描）
- `AGENTS.md`（仅在分层命令与红线位置变更后同步文档，需用户确认措辞）
- `README.md`（仅同步全量测试命令，见 T005）

### Forbidden files（明确不许碰）

- `webui/**` 的产品运行代码（除 `webui/src/**/__tests__/**`）
- `webui/store.py`、`webui/platform_specs.py`、`webui/updater.py`、`webui/app.py`
- `scripts/boss/**`、`scripts/zhilian/**`、`scripts/zhitong/**`、`scripts/qiancheng/**`（抓取实现）
- `data/**` 下的平台快照（不得为凑矩阵而修改平台数据）
- `pyproject.toml` 的版本号（本 Spec 不提版本）
- `.gitignore` 的既有规则（可追加，不可删除）

### New files（职责与行数预估）

| 文件 | 职责 | 预估行数 |
|---|---|---|
| `tests/__init__.py` | 进程启动时挂模板库钩子与真实等待探测 | ≤ 60 |
| `tests/db_template.py` | 模板库构建、复制、排除开关 | ≤ 180 |
| `tests/tiers.py` | 三层归属清单（模块名元组） | ≤ 220 |
| `tests/run_tier.py` | 按层运行入口，并支持按清单文件跑子集 | ≤ 80 |
| `tests/test_platform_coverage_matrix.py` | 平台轴 15 维度检查 | ≤ 420 |
| `tests/test_entry_coverage_matrix.py` | 入口轴双向检查 | ≤ 200 |
| `tests/test_state_coverage_matrix.py` | 状态轴双向检查 | ≤ 200 |
| `tests/test_test_health.py` | 孤儿、恒跳过、空壳断言、无上限超时 | ≤ 480 |
| `tests/test_architecture_boundaries.py` | 树干零平台名棘轮、注册点收敛 | ≤ 260 |
| `tests/coverage_manifests/entries.py` | 用户可见入口清单 | ≤ 200 |
| `tests/coverage_manifests/states.py` | 任务状态与结果分桶清单 | ≤ 200 |
| `tests/coverage_manifests/baselines.py` | 全部基线与棘轮的**唯一存放处** | ≤ 160 |
| `scripts/scan_git_history.py` | 全历史敏感信息扫描 | ≤ 220 |
| `webui/src/__tests__/platformCoverage.spec.ts` | 前端平台列表一致与 URL 规范化登记 | ≤ 180 |

### Reference direction

测试 → 产品，单向。新增测试基建只被测试文件引用。`tests/__init__.py` 会被所有测试模块间接加载，因此只允许做进程级一次性钩子，不得定义业务断言。

### Line gate

所有新增测试文件 ≤ 800 行；`tests/test_repo_hygiene.py` 修改后仍 ≤ 800 行，超出则先拆分再并入规则。

### Rationale

新增独立文件而不是追加到现有测试文件，原因有三：一是 `test_repo_hygiene.py` 已接近职责上限，再塞分层校验会混两种职责；二是三轴矩阵各自依赖不同的清单来源（注册表 / 路由 / 状态定义），放在一起会导致改动时互相牵连；三是测试基建（模板库、分层清单）需要被所有测试加载，只能放在包入口，不能放在某个测试文件里。

## Verification Gate

*GATE: Must be completed before `/speckit-tasks`.*

- 开发、调试和返修只安排聚焦测试、原失败用例与直接受影响回归；不得为每个 Task 或每个批次重复安排后端全量。
- 同一用户目标的所有批次收敛后，最终门禁才运行一次干净的后端全量、前端测试、`npm run build` 和仓库卫生检查。
- 全量失败后先按失败清单做聚焦返修；没有相关改动禁止重跑全量，修复并重新收敛后才允许下一次最终全量确认。
- 本 Spec 的特殊门禁：
  - 改动前先跑一次干净全量，记录耗时与用例数，作为对照基线（**全 Spec 只跑这一次基线**）。
  - 每一批删除/合并完成后，只跑该批涉及的聚焦测试与故障注入验证，不跑全量。
  - 链末跑一次干净全量，与基线对比耗时与用例数。
- 发布流水线验收必须在真实 GitHub 环境执行；无法执行时在报告中明确写「未执行」。
- 转公有与分支保护属于外部不可逆动作，本 Spec 只完成扫描脚本与配置准备，动作本身等用户单独授权。

## Project Structure

### Documentation (this feature)

```text
specs/053-test-suite-and-cicd-overhaul/
├── spec.md              # 需求规格（已冻结）
├── plan.md              # 本文件
├── research.md          # 已验证事实与关键决策依据
├── data-model.md        # 登记表与矩阵格子结构
├── quickstart.md        # 运行与验证命令
├── checklists/
│   └── requirements.md  # 需求质量清单
└── tasks.md             # 任务清单（下一步生成）
```

### Source Code (repository root)

```text
tests/
├── __init__.py                       # 新增：进程级钩子
├── db_template.py                    # 新增：模板库
├── tiers.py                          # 新增：三层归属
├── run_tier.py                       # 新增：按层运行
├── coverage_manifests/               # 新增：入口/状态/豁免登记
│   ├── entries.py
│   ├── states.py
│   └── baselines.py
├── test_platform_coverage_matrix.py  # 新增
├── test_entry_coverage_matrix.py     # 新增
├── test_state_coverage_matrix.py     # 新增
├── test_test_health.py               # 新增
├── test_architecture_boundaries.py   # 新增
└── （现有 195 个测试文件按登记表删改）

webui/src/
└── __tests__/                        # 前端测试改动与新增

.github/workflows/
├── ci.yml                            # 改造
└── release-macos.yml                 # 改造为双平台发布

packaging/
└── build_exe.ps1                     # 修改 4 处

scripts/
├── publish_mirror.ps1                # 修改
├── release_check.ps1                 # 修改或新增
└── scan_git_history.py               # 新增
```

**Structure Decision**: 沿用现有单仓结构。测试基建集中在 `tests/` 根，因为需要一个包级入口来挂载进程钩子；矩阵清单放在 `tests/coverage_manifests/` 子目录，避免与测试文件混在一起被自动发现。

## 前置核实结果（Phase 0 已完成 3 项，2 项转为任务）

| 编号 | 事项 | 结论 |
|---|---|---|
| 1 | 前端读文件断言的逐条清单 | 未完成，转为任务 **T011**（口径由 T003 先固定）。已知分布在 17 个 spec 文件，`discovery.spec.ts`、`platformVisualCoverage.spec.ts`、`DiscoveryView.spec.ts` 是重点 |
| 2 | 打包数据文件是否收集完整 | **已完成，属真实缺陷**。`data/` 下 8 个 json，spec 只收集 6 个；缺 `zhilian_districts.json`、`boss_business_districts.json`，而 `webui/location_catalog.py:17-18` 定义、`:165` 实际读取。修法见任务 **T063** |
| 3 | 入口清单与状态清单规模 | 未完成，转为任务 **T051 / T052**。风险：若规模超出预期，先按「用户可见入口 + 任务状态 + 结果分桶」收窄，不为凑数量而把小组件纳入 |
| 4 | 模板库在 Windows 上的复制行为 | **已完成，可行**。实测全新建库 558.9 ms、复制模板 24.3 ms（约 23 倍）；只复制 `.db` 安全（WAL 已在最后连接关闭时 checkpoint）；两个坑：只读模板会让副本继承只读位（须 `copyfile` + `chmod 0o666`）、`db_meta.env` 会被烤进模板（建模板时须设 `CAREER_SCOUT_ENV=test`）。详见 [research.md](./research.md) 决策 1 |
| 5 | 测试模块导入方式变更的影响面 | **已完成，可行**。加 `tests/__init__.py` 后 `-t .` 可收集，用例数三组一致；无阻断风险；顺带修掉「同一文件以两个模块名各导入一次」的现存问题。连带改动 4 个文件 5 处。详见 [research.md](./research.md) 决策 2 |

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| 覆盖矩阵需要读前端 TypeScript 文件（跨语言） | 前后端平台列表一致、前端筛选标签合法这两格只能靠读 TS 源文件，Python 无法 import | 只查后端注册表会漏掉前端漏登记，而那正是当前 6 处硬编码平台名的来源 |
| 新增 `tests/__init__.py` 改变模块导入身份 | 模板库钩子必须在任何用例导入前生效，唯一可靠入口是包初始化 | 逐文件改 `setUp` 需要改 77 个文件，冲突面与工作量都是 10 倍 |
| 三个矩阵文件而非一个 | 三轴的清单来源与失败消息完全不同，合并会让改动互相牵连 | 合并成一个文件会超过 800 行红线，且失败定位变差 |
