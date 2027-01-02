# Preconditions: 054 猎聘接入前置

**复核日期**: 2027-01-02

**Status**: A 类（平台注册表脚手架）复核通过；B1–B4 已完成（2027-01-02 登录态真机核实、证据留存与树叶清单）；B5 已完成（2027-01-02 用户确认树干窄挂载例外并明确授权全量实施）。全部 A/B 类前置已满足，054 已进入实施并完成 T001–T070。

**依据**:
- `AGENTS.md` 功能开发流程与「树干、树枝与树叶」规则；
- `specs/052-add-qiancheng-platform/preconditions.md` 与 `tasks.md` Phase 0：052 已完成平台注册表收敛，054 不再重复做收敛，但必须复核脚手架仍然成立；
- `AGENTS.md` 第 32 行：「新增平台必须附『树叶清单』（码表、字段、能力有无、来源与核实日期），未完成不得实现」。

## 1. A 类：平台注册表脚手架（052 已完成，054 复核通过）

| # | 位置 | 复核结果 | 状态 |
|---|---|---|---|
| A1 | `webui/platform_specs.py` | `PLATFORM_SPECS` 为唯一后端装配注册表；`platform_keys()` 从注册表派生；054 在唯一注册点追加 `liepin` 一项（另有下文列明的窄挂载载体，不属于第二注册点） | 通过 |
| A2 | `webui/platforms_schema.py`、`webui/execution_config.py`、`webui/store_flow_core.py` | 三处平台键元组均已从 `platform_keys()` 派生，不再有第二份手写平台清单 | 通过 |
| A3 | `webui/platform_specs.py` | `input_adapter_factory` / `ai_adapter_factory` / `source_factory` / `migration_module` 均为延迟加载路径；各平台注册模块经 `webui/platforms.py` 的 try-import 间接加载，缺失时兜底不阻断启动；平台私有码值不写入树干 | 通过 |
| A4 | `webui/platform_migrations.py` | 迁移按 `PlatformSpec.migration_module` 懒加载；树枝缺失时跳过并返回未执行（不阻断启动） | 通过 |
| A5 | `webui/source_factories.py` | `build_cdp_source` 按注册表装配，不再在 `app.py` 写平台 `if/elif` | 通过 |
| A6 | `webui/src/platformRegistry.ts` | 前端唯一注册点：平台键、显示名、短标签、徽标色、筛选分支与 URL 归一器均查注册表 | 通过 |
| A7 | 仓库基线 | 旧 054 实现已整轮回滚；HEAD `da5ad45`，版本 `1.11.4`，工作区无实现改动（仅本 Spec 文档） | 通过 |
| A8 | 浏览器端口 | 默认 CDP 端口 9226 当前无监听进程占用 | 通过（实施前需再核对一次） |

### A 类例外说明

- 054 仍需要窄改的树干载体文件（`webui/platforms.py` 的注册分支 try-import、`webui/store_migrations.py` 接入 v11 mixin、`webui/store_migrations_v1.py` 追加 `< 43` 守卫、主题 CSS 平台 token）沿用 052 已验证的挂载方式，在 Plan 的 File Boundaries 中逐项列明；不得新增任何平台特例。
- 若实施时发现需要在树干新增平台专属分支或改公共 schema，必须暂停并单独说明理由、获用户确认，不在 054 内擅自扩展。

## 2. B 类：054 专属前置（2027-01-02 已全部完成）

| # | 前置条件 | 当前现状 | 验收标准 | 状态 |
|---|---|---|---|---|
| B1 | 用户本人登录猎聘账号 | **已完成（2027-01-02）**：用户本人手动登录独立 profile（`.chrome-profiles/liepin-verify`，CDP 9226）；登录态下搜索页、列表/字典接口、两类详情页均可用；登录态探测期间未触发风控/登录墙/验证码 | 用户在猎聘专用浏览器窗口（独立 user-data-dir，CDP 端口 9226，不使用个人日常 Chrome profile）手动完成登录（扫码/账号密码由用户操作，不读取不保存凭据），实施方确认猎聘搜索页与至少一个岗位详情页可用。因 054 尚未实现，产品 UI 暂无猎聘入口：登录窗口可用独立 Chrome user-data-dir 直接启动打开 `https://www.liepin.com/`（或经用户同意在 T008 后通过产品「浏览器账号」入口创建猎聘账号）；仅用于登录与真机核实，不是实现代码 | 已完成 |
| B2 | 登录态真机重新采集平台事实 | **已完成（2027-01-02）**：登录态下已重新采集列表接口/请求头/请求体/响应、分页与越界异常、列表字段、两类详情页 DOM/JD、官方字典、完整城市表（370 城市）、筛选收窄效果；脱敏证据已留存到 `tests/fixtures/liepin/`：`cond_init.json`、`city_codes.json`、`search_job_page_0.json`、`detail_enterprise.json`、`detail_headhunter.json`、`observed_filter_probe.json`（已检查不含 Cookie/账号/手机号/邮箱/个人姓名） | 在登录态下重新采集：列表接口/请求头/请求体/响应（含跨子域 CORS/credentials 行为）、分页与平台上限、列表字段、两类详情页 DOM/JD、官方字典、完整城市表、筛选收窄效果、登录墙/验证码/风控信号；原始样本脱敏（去除 Cookie、账号、个人数据）后留存为 `tests/fixtures/liepin/` 证据 | 已完成 |
| B3 | 树叶清单逐项补齐 | **已完成（2027-01-02）**：`spec.md` 树叶清单、`contracts/platform-parameters.md`、`data-model.md` 已按登录态核实结果更新；`salaryCode` 未观察到收窄（首版不下发，本地硬筛）、`compKind` 无法从卡片核实（首版不纳入私有筛选）、`page21` 越界异常已标注实现约束 | 每个树叶类目（接口、字段、分页、链接、详情、城市、筛选字典、能力有无、判定口径）写清来源与核实日期，写入 `spec.md` 与 `contracts/platform-parameters.md`，无来源项不得进入代码或快照 | 已完成 |
| B4 | 需求决策冻结 | `spec.md` 已冻结 12 条需求决策（含端口 9226、profile `.liepin`、迁移 43、登录前置、私有筛选候选口径） | 决策已冻结；若 B2/B3 真机核实推翻某条候选（如私有筛选字段、分页参数、登录策略），先回到 `clarify` 更新 Spec/Plan/Tasks 后再继续 | 已完成（真机若推翻则回 clarify） |
| B5 | 用户确认窄挂载例外并授权进入实施 | **已完成（2027-01-02）**：用户明确授权按最新 SPEC 全量执行并确认树干窄挂载例外；实际树干载体为 `webui/platforms.py` try-import、`webui/store_migrations.py`、平台无关薄壳 `webui/store_migrations_v11.py`、`webui/store_migrations_v1.py` 追加 `<43` 守卫、`webui/platform_specs.py`、前端唯一注册表与主题 token CSS | 用户逐项确认 Plan 中列明的树干窄挂载载体，并明确授权进入实施后才开始 T001 | 已完成 |

## 3. 验收门禁

1. A 类全部通过（本文件已复核；实施前再核对基线、端口与注册表状态）。
2. B1 用户确认已登录，实施方能打开猎聘搜索页与至少一个岗位详情页（2027-01-02 已完成）。
3. B2 采集完成且证据脱敏留存，不得只有结论没有样本（已完成，见 `tests/fixtures/liepin/`）。
4. B3 树叶清单没有「待核实 / 未核实 / 不完整」项（已完成，见 `spec.md` 与 `contracts/platform-parameters.md`）。
5. B5 用户逐项确认树干窄挂载例外（`AGENTS.md:33`）并明确授权进入实施（已完成，2027-01-02）。
6. 以上任一项未满足：**不得进入 T001，不得把相关任务勾成完成，不得用离线测试通过代替真机核实或真机验收**；遇到登录墙、验证码或风控时如实报告并停工，不绕过。

## 4. 与 054 的关系

- 本文件是 054 的**实施前置**，不是实现内容；054 SPEC/Plan/Tasks 可在此门禁完成前完成文档评审与交叉审查，但 T001 必须等待 B 类完成。
- 052 的 A 类（平台注册表收敛）已在 052 收口；054 不再新增脚手架改造任务，只做注册与查表挂载。
- B 类已全部完成，`tasks.md` 的 Phase 0 P001–P006 已勾选；若今后回退到未授权状态，对应 Phase 0 任务必须恢复未勾选并停止实施。
