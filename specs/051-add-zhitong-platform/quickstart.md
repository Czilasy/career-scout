# Quickstart: 智通直聘（051）验证指南

本指南分为 **A. 自动化离线验证（全 mock，无需 Chrome/账号/外网）** 与 **B. 真机人工验收（需用户配合真实浏览器与登录账号）**。
严格遵守 `AGENTS.md` L31-40 与宪法原则 V：**开发期只跑聚焦测试；整条交付链收敛后只跑一次干净全量 + 前端测试 + 构建 + 卫生检查**。`tests/test_e2e_smoke.py` 只是跨层 mock 冒烟，不得冒充真实端到端验收。

---

## A. 自动化离线验证（全 mock）

### A.0 前置准备检查（只读）

在仓库根目录（本文件所在仓库）执行：
```powershell
# 确认 050 已落盘且工作区无 050 未提交混杂改动（只读）
git status --short
git log --oneline -5
# 确认默认智通端口未被非智通进程占用（只读，9224 为默认候选）
Get-NetTCPConnection -LocalPort 9224 -State Listen -ErrorAction SilentlyContinue
# 核对快照 JSON 可解析且非空
uv run python -c "import json; c=json.load(open('data/zhitong_city_codes.json',encoding='utf-8')); f=json.load(open('data/zhitong_filter_options.json',encoding='utf-8')); print(len(c['cities']), len(f['dictionaries']['degree2']))"
```

> **2026-12-30 实测前置状态**：050 改动尚未提交（15 staged + 25 unstaged）；T003 基线 246 tests / 1 fail（`DiscoveryView.vue` 1203 > 1200，HEAD 同为 1203，属既有红）；`data/zhitong_*.json` 与 `tests/fixtures/zhitong/` 尚不存在。A.0 的 JSON 校验在 T005 完成前必然失败，属预期，不得据此误判为 051 代码问题。

### A.1 开发期聚焦测试（按阶段只跑相关模块）

在仓库根目录执行后端 `unittest` 聚焦测试（均为 mock runner / mock store / 临时 sqlite 文件）：

```powershell
# 平台注册、城市目录、URL 归一、schema 与独占拒绝、登录空间/端口/profile 派生
uv run python -m unittest tests.test_zhitong_platform -v

# 远端参数映射（薪资外包络、字典 id、私有参数、recruiter_activity 不映射、黑名单键拦截）
uv run python -m unittest tests.test_zhitong_filters -v

# plan_item 构造、input_hash 稳定性、白名单校验与 source_input_drift 映射
uv run python -m unittest tests.test_zhitong_input_adapter -v

# 列表 JSON 解析、推广剔除（登录样本冻结常量）、词根边界（IT 不命中 TITOK/WAIT）、分页终止与页回调
uv run python -m unittest tests.test_zhitong_list_parser tests.test_zhitong_search_runner -v

# 详情 #pcDetail 状态机（正常/下架残留正文/未知态/缺失）与 recruiter_activity 解析、extra 合并
uv run python -m unittest tests.test_zhitong_detail_parser -v

# ZhitongCdpSource JobSource 契约、空结果 reported_empty、熔断、取消、批量详情、克隆
uv run python -m unittest tests.test_zhitong_source -v

# 041 迁移（CHECK 扩智通、boss/zhilian 行/索引/外键不变、幂等、升级前强制一致性备份）
uv run python -m unittest tests.test_zhitong_migration -v

# 单向跨平台去重（BOSS/智联去重结果不含智通对手，智通对手含 BOSS+智联）
uv run python -m unittest tests.test_zhitong_dedupe -v

# 三轨并行/单轨隔离/工厂查表/账号轮询/预检/历史/配置包 AI 适配血管集成
uv run python -m unittest tests.test_zhitong_integration tests.test_zhitong_boundaries -v

# 既有直接受影响回归（开发期按需聚焦跑，非全量）
uv run python -m unittest tests.test_platforms tests.webui_store.test_store_migrations tests.test_b096_flow_service tests.test_b096_flow_api -v
```

在 `webui/` 目录下执行前端聚焦 Vitest：
```powershell
Set-Location webui
npx vitest run src/__tests__/zhitongPlatform.spec.ts src/__tests__/parallelFilterMapping.spec.ts src/__tests__/types.spec.ts
npx vitest run src/components/__tests__/ResultHistoryDrawer.spec.ts src/components/__tests__/ParallelPlatformProgress.spec.ts src/components/__tests__/JobWorkspace.spec.ts src/components/__tests__/OneClickScreenDialog.spec.ts
Set-Location ..
```
（以上命令中新增测试文件以 `tasks.md` 实际路径为准。）

### A.2 全 mock 功能验收对照表（对应 spec 验收场景）

| 验收项 | 自动化测试断言要点 | 对应 FR |
|---|---|---|
| 智通注册与身份 | `get_platform("zhitong")` 返回「智通直聘」、`default_cdp_port=9224`、12 字段 schema、`resolve_login_space` 的 `profile_key` 为 `zhitong:<account>`、目录后缀 `.zhitong`；`validate_filter_values` 拒绝 `stage` 与 `company_nature` | FR-001/006/007/008/030 |
| 单平台闭环 | mock preflight `ok` → 分页 JSON → 剔除推广与无词根噪音 → 详情 `正常招聘` 入库 `platform="zhitong"`；`未登录` 返回 `source_login_required` | FR-006/011~018/019~026 |
| 详情状态机 | `正常招聘` 出 JD；`停止招聘`/`已过期` 带残留正文仍 `source_not_found`；未知文字/缺 `data-state`/缺 `pcDetail` 返回 `source_invalid_output`（非风控码） | FR-021/022 |
| 翻页与空页 | 过滤后剩 0 条的中间页继续翻下一页；重复 `positionKey` 页停止防死循环；`start_page` 续跑不重抓前页；`on_page_completed` 每页触发且事件含 `resume_page`/`jobs_snapshot`；最终空列表返回合法 `reported_empty` 并进二次确认 | FR-013/014/017 |
| 词根边界 | `IT` 命中 `IT工程师`、不命中 `TITOK`/`WAIT`；标题不含但技能标签含核心词根放行；标题/类别/标签全不含才剔除；拿不准放行 | FR-016 |
| 远端粗筛参数 | 薪资多档合并为 `salary`/`maxSalary` 外包络（含开口 50K 以上、纯下限 5K 以下）；`recruiter_activity` 不产生 URL 参数；参数键全部在 `REMOTE_PARAM_KEYS` 白名单内 | FR-027/028/029 |
| 三轨并行与隔离 | `selection="all"` 在 DB 与 `flow_service` 展开为 `("boss","zhilian","zhitong")` 三轨；智通注入 `source_verification_required` 或 `source_login_required` 停工后，BOSS/智联轨继续到完成；对智通单轨 pause/resume/stop/retry 不改变 BOSS/智联状态 | FR-002/003/004 |
| 登录空间隔离 | BOSS、智联、智通分别解析出各自端口（9222/9223/9224）与各自 profile 目录；端口 9224 被未知进程/profile 占用时报冲突，不 kill 不复用；删除账号保护覆盖智通 | FR-007/008/009 |
| 单向跨平台去重 | `current_platform="boss"` 对手只有 `zhilian`；`"zhilian"` 对手只有 `boss`；`"zhitong"` 对手为 `("boss","zhilian")` | FR-034/035 |
| 历史/结果/导出/反馈/URL | 结果过滤 `platform="zhitong"` 保留智通岗位、历史抽屉「智通」tab 显示智通轮次（不错显智联）、CSV 导出含智通、反馈接口接受 `zhitong`、外链与 URL 归一只放行 `job5156.com` 干净 `/.../job_<key>`（含相对路径补全） | FR-020/036/037/038/040 |
| 严格只读边界 | 智通代码只请求 `/s/result` 与官方详情 GET 页面，无投递/官网收藏/联系招聘者写接口 URL、无自动过验证码破解实现；本地岗位反馈只写本地库 | FR-024 |
| 旧快照/配置包兼容 | 仅含 `boss`/`zhilian` 的旧快照校验通过、恢复后 BOSS/智联值逐字不变、存库 JSON 不含 `zhitong` 改写；新三平台快照保存后恢复智通公共与 6 私有筛选完整 | FR-039 |

### A.3 边界与树/枝自动扫描（`tests/test_zhitong_boundaries.py`）

1. **import 依赖扫描**：用 AST 遍历 `webui/zhitong/**/*.py`、`webui/platforms_zhitong.py`、`scripts/zhitong/**/*.py`，断言没有任何 `Import`/`ImportFrom` 指向：
   - `webui.platforms_boss`、`webui.platforms_zhilian`、`webui.source_boss*`、`webui.source_zhilian*`（含 `webui.source` 门面中重导出的 BOSS/智联符号：`from webui.source import ...` 只允许导入 `SourceOutcome` 或直接从 `webui.source_breaker` 导入，扫描禁止智通模块从 `webui.source` 导入 `BossCdpSource`/`ZhilianCdpSource`）；
   - `scripts.boss*`、`scripts.zhilian*`、`scripts/boss*`、`scripts/zhilian*`。
   - 也扫描 `webui/zhitong` 与 `scripts/zhitong` 模块名不包含对 BOSS/智联私有脚本的子进程调用（命令行参数指向 `scripts/zhilian/...` 等）。
2. **专属文件零改动检查（在交付核对时人工/git 核对，不写依赖特定 git 分支状态而误伤的永久单测）**：
   - `git diff <051基线commit> -- webui/platforms_boss.py webui/platforms_zhilian.py webui/source_boss_cdp.py webui/source_boss_cdp_detail.py webui/source_zhilian_cdp.py webui/source_zhilian_defaults.py webui/source_zhilian_runtime_adapter.py scripts/boss scripts/zhilian specs/050-latest-round-ui-fixes` 必须为空；
   - 若基线后 050 已合入提交，`specs/050-latest-round-ui-fixes` 的 diff 以 051 起点 commit 为基准计算为 0。
3. **BOSS/智联输出等价测试**（在 `tests/test_zhitong_boundaries.py` 中硬编码黄金期望/对比夹具，或对照 git 基线导出快照）：
   - BOSS/智联的 `build_plan_item`、`input_hash`、profile 目录派生、默认端口、登录空间解析、`normalize_job_url`、AI adapter 实例类型与 `filter_fields`、`build_criteria_description`、筛选 schema `to_dict()`、跨平台去重对手集合，与 051 编码前基线 100% 相等（`test_platforms.py` 原有断言不改值全部通过即为强证据）。

### A.4 收敛后最终门禁（只跑一次，由授权执行阶段执行）

前置：所有用户故事、边界扫描、聚焦返修全部通过，工作区无无关临时文件。按顺序各执行一次：

```powershell
# 1. 后端全量（AGENTS.md L35 唯一指定命令）
uv run python -m unittest discover -s tests

# 2. 前端全量测试与构建（在 webui/ 下）
Set-Location webui
npm test
npm run build
Set-Location ..

# 3. 仓库卫生测试
uv run python -m unittest tests.test_repo_hygiene

# 4. 检查 whitespace 与状态（只读）
git diff --check
git status --short
```

**失败处理纪律**：若第 1 步全量失败，立即保存失败测试清单与输出到临时目录（不入库），停止重跑全量；只针对失败用例与受影响范围跑聚焦测试并修复；修复并聚焦通过、再次收敛后才允许进行下一次全量确认。严禁「无代码改动重跑全量碰运气」。

---

## B. 真机人工验收清单（需用户配合，AI 不得宣称自动完成）

> 只有在用户明确配合开启真实浏览器并登录智通账号时才执行。以下每一步执行后都要如实向用户汇报实际看到的结果；无法执行或用户未配合时，明确报告「真机验收未执行」，不得把 mock 测试写成真机通过。

1. **独立浏览器与端口确认**：
   - 打开浏览器账号管理弹窗，确认每个账号下出现「智通直聘」卡片/入口，且 `platforms` 中含 `zhitong`（端口 `9224`）。
   - 点击「打开智通浏览器」，确认弹出独立的 Chrome 窗口（非 BOSS 9222、非智联 9223 窗口），检查其 `--user-data-dir` 以 `.zhitong` 结尾，其他两个平台窗口不受影响。
2. **登录态强制拦截**：
   - 在未登录智通的窗口下单独启动「智通直聘」任务：确认任务在预检阶段以「未登录/登录失效」提示停止，提示去智通窗口登录，不抓游客 10 条残缺数据。
   - 用户在智通窗口手动登录（扫码/密码）后重新启动：确认预检通过。
3. **智通单平台完整闭环（US1）**：
   - 选关键词（如 `嵌入式软件` 与 `IT`）、选「东莞」或「东莞-凤岗镇」区/镇、设页数 2~3、选智通私有筛选（如企业性质、发布时间 7 天内、排序最新）启动。
   - 核对：进度显示为智通，拉取接口页大小 20 条（非 SSR 10 条）；无明确推广卡片混入、无明显跨行业硬塞噪音（如搜 `IT` 混入纯餐饮服务员且标题/类别/标签均无 IT 字样）；下架岗位（`停止招聘`）不入有效结果；岗位详情 JD 完整、公司性质/规模/行业/福利展示正常、外链点击打开 `https://www.job5156.com/.../job_...` 干净链接且能正常打开。
4. **「全部」三平台并行与隔离（US2/US3）**：
   - 三个窗口分别确认 BOSS、智联、智通均已登录；选择「全部」启动。
   - 核对第 02/03/04 页出现 **BOSS、智联、智通三张独立进度卡**，各自计数推进、互不抢目录。
   - 在智通进度卡点「暂停」再「继续」：确认 BOSS 与智联进度持续前进不受影响。
   - 人为在智通窗口退出登录（或触发滑块）制造单轨异常：确认智通卡如实显示「登录失效」或「需要验证码」并停止，BOSS/智联继续跑至完成。
   - 查看第 04 页结果：「全部」下能看到智通岗位，切到「智通」筛选只剩智通；导出 CSV 含智通行；历史抽屉切到「智通」页签显示智通轮次；对一条智通岗位做本地岗位反馈（如标记想投，**只写本项目本地库，不触发智通官网收藏/投递写接口**）后刷新确认状态保存。
5. **跨平台单向去重（US4）**：
   - 先跑一轮 BOSS/智联，再跑智通，确认智通结果中与 BOSS/智联重复的公司岗位已按跨平台规则去重。
   - 再跑一轮 BOSS 或智联，确认 BOSS/智联结果中不出现因智通历史记录而被误剔除的新岗位。
6. **升级前备份验证**：
   - 若用户允许用旧版本数据库副本测试（绝不直接拿正式库冒险），先备份 `~/.career-scout/webui/webui.db` 到临时目录后启动升级，确认 `.career-scout/backups/` 下生成了升级前 `.sqlite` 备份与 manifest，且升级后历史 BOSS/智联记录完整。不在用户正式库上擅自做破坏性试验。
