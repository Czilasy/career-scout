# Specification Quality Checklist: 测试体系全面化与 CI/CD 工程改进

**Purpose**: Validate specification completeness and quality before proceeding to implementation
**Created**: 2027-01-01
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details leaking into requirements (路径与行号只出现在 plan/tasks)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders（spec.md 本体可读，技术细节在 plan/tasks）
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## 审查修正记录

### 第一轮：需求忠实度审查（对照用户原话）

| 发现 | 处置 |
|---|---|
| 前端测试完全没审，而用户点名「组件里旧字符串的断言」误报来自前端 | 新增 FR-003、US1 场景 1、T011/T032/T033，前端纳入范围 |
| 用户点名的「core.py 永久锁死的黑名单审计」在 spec 里完全没有 | 新增 FR-006、US1 场景 2；经复核两处已绑定区间，改造目标改为 `test_zhitong_boundaries.py:133-143` 与 `:93-100`（T035/T036） |
| 补齐维度只做了平台轴，用户原话是「平台、入口、状态」 | 新增 FR-025/FR-026，拆出三轴独立守卫（T050/T051/T052） |
| 轮次复审文件只搬运不合并，没解决「改一处要改几份」 | FR-013 改为按契约合并去重；T038 先出映射表再执行 |
| 版本核对只核文件间一致，用户原话是「包名与版本号不一致」 | FR-035 扩为四项：文件间、标签与项目、产物名与版本、清单条目与版本 |
| 用户问了「Windows 指 Windows 镜像、Mac 指 Mac 镜像」，spec 没说清 | FR-034 写明单主机、单清单、按平台键分条目及理由 |
| 提速仍是硬门槛，与「不要以提速为目标」冲突 | 新增「速度目标的处理方式」一节：时长为观测指标，唯一阻断条件是不慢于改动前 |
| 「全做」留了多个口子 | 逐条写明保留项（4 处跳过、报告项维度、棘轮基线）并说明为什么不算删减 |

### 第二轮：技术事实核对

| 发现 | 处置 |
|---|---|
| 文件数、断言数、复审文件数与本轮实测不符 | spec 基线表改为区间并标注「口径待 T003 固定」，T003 专门负责固定口径 |
| 覆盖矩阵有 5 个维度当前先天不满足，一上线就全红 | FR-024 改为三级（阻断/报告/棘轮），FR-027 要求阻断项上线时全绿 |
| 「迁移版本号全局唯一」会因两平台都为 0 报假冲突 | 改为只约束非零值 |
| 「树干不出现平台名」实测 636 次命中，清零要改产品代码 | 改为基线棘轮，且棘轮名单必须独立冻结、不得从注册表派生 |
| 断言指纹守恒与删除自相矛盾 | FR-014 改为「授权删除清单之外」的指纹守恒 |
| 每处删除都注入故障需数十小时 | FR/SC 改为按类别抽样，每类至少一次 |
| Windows 打包卡点是 4 处不是 3 处 | FR-038 列明 4 处 |

### 第三轮：可执行性审查

| 发现 | 处置 |
|---|---|
| T036 的两个目标已经改好，真正锁死的是另一条 | T036 改为复核任务；改造目标移到 T035 |
| 「8 个超限文件」实测只有 2 个真超线（1043、806 行），其余未超 | T034 改为先重新测量、只登记确实超线的 |
| T055 把树叶码值当成平台名 | 明确 `:41` 的 `LEAF_TOKENS` 不动，只收紧 `:75` |
| T021 没写清 patch 哪个符号 | 写明包装 `webui.store.TaskStore.__init__`，并列出手工直连 sqlite 的例外位置 |
| T038 是 2118 行一次性重写 | 拆为 T038（出映射表）+ T039（按表执行） |
| 基线会分散在四个文件里互相打架 | 指定 `coverage_manifests/baselines.py` 为唯一存放处 |
| T062 的验证方式会卸载本机依赖 | 改为临时虚拟环境验证 |
| 新增文件未 `git add` 会撞卫生门禁 | 通用约束里写明先暂存再跑卫生测试 |
| T060 拆 ci.yml 会破坏 `test_public_assets.py:38` | T060 增加约束：全量作业必须留在 ci.yml 并保留原命令字符串 |
| T066 扫描会命中已入库的镜像 IP | 加依赖：T062 先改注入，T066 后扫描 |

## Notes

- 三份文档（spec / plan / tasks）已按三轮独立审查修正完毕。
- 尚存的不确定性只有两处，都已排成任务而非假设：前端断言逐条清单（T011）、入口与状态清单规模（T051/T052）。
- 这两处的产出方式已定，若规模超预期，收窄规则写在 plan 的前置核实结果第 3 行。
