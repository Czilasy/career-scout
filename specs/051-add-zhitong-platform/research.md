# Phase 0 Research: 接入第三平台智通直聘（051）

**输入**: `specs/051-add-zhitong-platform/spec.md`（已冻结，FR-001~FR-048）、根 `AGENTS.md`（树干/树枝、验证命令、超限文件清单）、`.specify/memory/constitution.md`（原则 II/V/VI/VII）。

本文件只记录技术选型与事实依据，不包含任何业务代码改动。文中行号为 2026-12-30 只读核对结果，编码 Phase 0 须重核。

---

## R1. 列表数据源：官方 JSON 接口 `/s/result`，拒绝 SSR 混拼与外部过时 HTML 选择器

- **Decision**: 在已登录智通的 Chrome 页面上下文（`https://www.job5156.com` 同源标签）内执行 `fetch("https://www.job5156.com/s/result?" + query, {credentials: "include", headers: {isAsync: "true"}})`，解析 JSON `posData.posItems` 与 `posData.pageCount`。
- **基础查询参数**: `keyword=<关键词>`、`searchKeywordFrom="1"`、`dataVersion=""`、`pn=<页码，从 start_page 起>`、`pageSize=20`、`city=<城市码，全国为官网全国码或空串>`、`areaIdList=<单个区/县/镇码>`、`locationList=<areaIdList 非空时等于 areaIdList，否则等于 city>`。
- **Rationale**:
  - 实测游客搜索页首屏 SSR HTML 只有 10 条且 `hasMore=False`、薪资为空；登录 JSON 接口单页 `pageSize=20`、带完整字段。混拼会造成页码口径错乱与字段不一致（spec Edge Cases）。
  - 外部 GitHub 脚本 `flash` 使用 `li.pos-item` 选择器，现站列表卡片已是 `<article class="v2-job">`，HTML 抓取路径已过时。直接走官方 JSON 接口不受 DOM 改版影响，也能拿到列表初筛所需的 `employeeNumberStr`、`comPropertyStr`、`comIndustryStr`、`activeLabel`（FR-018）。
  - 多值查询参数序列化（如 `degreeList`、`comPropertyList` 等多选码的分隔符）以 Phase 0 登录态页面实际请求 URL 核实为准；`areaIdList` 官方上限 9 个，因框架按「关键词 × 单个区/镇」拆组合，每组合只传 1 个区/镇码，天然不触顶。
- **Alternatives considered**:
  - 解析搜索页 HTML / SSR：否决（只有 10 条、薪资空、选择器已变、分页口径不一致）。
  - 独立 HTTP 客户端直接请求（不经浏览器页内 `fetch`）：否决（易丢 Cookie/同源上下文与浏览器 TLS/指纹环境，且平台有极验风控；页内 `fetch` 最贴近真实用户操作）。
  - 引入 Playwright / Selenium / BeautifulSoup：否决（FR-011 禁止新增此类运行时依赖，项目已有自有 CDP 体系）。

## R2. CDP 通信与浏览器隔离：进程内自有 CDP 实现，不 import 智联/BOSS 脚本

- **Decision**: 新增智通私有最小 CDP 客户端 `scripts/zhitong/cdp.py` 与适配器 `webui/zhitong/source.py`（`ZhitongCdpSource`）。底层 WebSocket 库复用 `pyproject.toml` 已声明的既有依赖（与 `scripts/zhilian/cdp.py` 使用的 `websocket` 包同源，编码前核对 import 名，**只 import 第三方库，不 import `scripts.zhilian.*`**）。
- **详情读取方式**: 通过 CDP `Target.createTarget` 或 `/json/new` 后台新建标签打开规范化详情 URL，读取渲染后的 DOM（`input#pcDetail` 属性与 `pre.pos-desc` innerText），读取完关闭自己创建的标签（`Target.closeTarget`），绝不关闭/导航用户原有标签。
- **Rationale**: 满足 FR-019 与 AGENTS「树枝」边界；智通代码对 `webui/platforms_boss.py`、`webui/platforms_zhilian.py`、`webui/source_boss*.py`、`webui/source_zhilian*.py`、`scripts/boss*`、`scripts/zhilian/**` 的 import 次数为 0（FR-043 用 AST 自动扫描验证）。
- **通用主干组件复用（允许且鼓励）**: `webui/source_breaker.py` 的 `SourceOutcome`、`SourceCircuitBreaker`、`JobSource` Protocol、`PageEventPersistenceError`；`webui/platforms_registry.py` 的 `get_platform`/`register_platform`；`webui/recruiter_activity.py` 的统一事实结构。

## R3. 强制登录态与独立登录空间（`.zhitong` + 端口 9224）

- **Decision**:
  - 登录空间解析 `resolve_zhitong_login_space(browser_account, *, boss_profile_dir)` 返回 `LoginSpace(platform="zhitong", browser_account=..., profile_key=f"zhitong:{browser_account}", cdp_port=ZHITONG_DEFAULT_CDP_PORT)`。注意 `LoginSpace.__post_init__` 强制校验 `profile_key == f"{platform}:{browser_account}"`（`platforms_schema.py` L286-293）。
  - profile 目录派生：`str(boss_profile_dir).rstrip("/\\") + ".zhitong"`，与 BOSS 基础目录、智联 `.zhilian` 目录严格不同。
  - 默认 CDP 端口常量 `ZHITONG_DEFAULT_CDP_PORT = 9224` 定义在 `webui/platforms_schema.py`（与 `BOSS_DEFAULT_CDP_PORT=9222`、`ZHILIAN_DEFAULT_CDP_PORT=9223` 并列）。Phase 0 先检测 9224 是否被非智通进程占用；若冲突，统一改此一处常量并在全局查表生效，不散落数字字面量。
  - 登录判定信号：在搜索页/接口上下文检查页面 `data-login`（或登录态标记）与登录后接口返回字段（如 `salaryStr` 非空、`posData` 正常返回）。未登录返回 `not_logged_in` signal → `source_login_required`（`error_registry.py` L75 已注册），接入现有引导登录/暂停流程。
  - 登录状态缓存：复用 `scripts/login_state_cache.py` 的 `(browser_account, platform)` 键（其内部 dict 按平台键索引，编码时验证 `"zhitong"` 键读写无白名单限制并补测试）。
- **Rationale**: 游客列表仅 10 条、薪资空、详情正文砍半，以游客数据入库会污染筛选与去重（FR-006）。端口冲突时绝不 kill 无关进程、绝不复用 9222/9223。

## R4. 分页终止、断点续跑与空结果契约

- **翻页规则**: 对每个 `plan_item` 从 `start_page` 起逐页请求 `pn`，每页完成（含本地推广/词根过滤、产出页事件）后调用 `on_page_completed(event)`。
- **页事件字段（对齐 `pipeline_exec_search.py` L257-298 消费口径）**:
  - `page`：本次已完成的绝对页码（`pn`）；
  - `resume_page`：下一次应续跑的页码（正常完成本页后为 `pn + 1`）；
  - `target_pages`：本组合目标页数；
  - `jobs_count`：截至本页累计保留的有效岗位数；
  - `jobs_snapshot`：截至本页累计保留的有效岗位列表副本（供 `resume_jobs` 断点快照与账号轮询接力，见 `pipeline_exec_search.py` L269-274 与 `account_round_robin.py` L428-430）；
  - `stop_reason`（末页时给出）、`has_more`（`pn < pageCount` 且无重复页）、`empty_result`（仅明确空页证据事件）。
  - 回调抛 `PageEventPersistenceError` 时必须原样向上抛出（`source_breaker.py` L35-36 契约），不得吞掉后伪造成功。
- **翻页终止四条件（FR-013）**:
  1. 已抓满目标页数（`pn - start_page + 1 >= target_pages`）→ `stop_reason="target_reached"`，`scope_complete=True`；
  2. `pn >= pageCount`（接口报告页数已达末页）→ `stop_reason="page_count_reached"`，`source_exhausted=True`，`scope_complete=True`；
  3. 接口原始 `posItems` 为空 → 正常停止，`source_exhausted=True`（若首页即空且无错误信号，走空结果上报）；
  4. 本页全部 `positionKey` 均已在此前页面出现过（集合无新增）→ `stop_reason="duplicate_page"` 防死循环停止。
- **过滤剩 0 条 ≠ 翻到底**: 某一页 20 条经推广/词根过滤剩 0 条时，只要未满足上述四终止条件，继续翻下一页，绝不中途停止。
- **空结果契约（FR-017）**: 全部目标范围正常结束且最终有效 `jobs` 为空时（无论是接口本身无数据，还是原始数据全部被推广/噪音剔除），使用 `SourceOutcome.reported_empty(...)`：
  - 该方法内部构造 `ok=True, jobs=[], empty_result=True`（`source_breaker.py` L146-168），符合 `pipeline_exec_search.py` L426 `if outcome.ok and outcome.empty_result:` 的二次确认入口；
  - 提供合法 `empty_evidence={"kind": ..., "fixture_version": "zhitong-list-v1", "marker": ...}`（三键非空，`source_breaker.py` L23-33 强制）；接口原始空用 `kind="api_pos_items_empty"`，过滤后为空用 `kind="filtered_to_empty"`（marker 仅写脱敏常量/计数，不写 JD 或公司名），并在 `quality_counts` 写入 `promotion_filtered` 与 `irrelevant_filtered` 计数。
  - 二次确认重试与认证空落定（`SourceOutcome.empty_success`）完全复用主干现有逻辑，智通不自己宣布「认证空」。

## R5. 详情页状态机与字段回填（不改超限的 `pipeline_exec_details.py`）

- **详情解析（`webui/zhitong/detail_parser.py`）**: 先判页面级登录/验证码/限流信号（命中则直接返回平台级 signal），再读唯一 `input#pcDetail`：
  - `data-state == "正常招聘"`：读 `pre.pos-desc` innerText；非空则产出 `jd` 与 `data-*` 字段，signal `ok`；正文为空则 signal `invalid_output`（结构异常）。
  - `data-state in ("停止招聘", "已过期")`：signal `not_found` → `SourceOutcome.failure(failed_code="source_not_found", ...)`（`error_registry.py` L120 已注册「岗位不存在或已下架」，不在 `SourceCircuitBreaker.SIGNAL_CODES` 内，不触发换号/熔断）。**即使页面残留旧 `pre.pos-desc` 正文也绝不读取为 JD**。
  - `data-state` 为其他未知文字、或 `#pcDetail` 不存在、`data-state` 属性缺失：signal `invalid_output` → `SourceOutcome.failure(failed_code="source_invalid_output", failed_reason="详情状态未知或结构异常: ...")`。**绝不映射为风控/登录失效，也绝不当作下架静默丢弃整批**（FR-021）。
- **关键主干事实（只读核实）**: `webui/pipeline_exec_details.py` 属 AGENTS L19 超限文件，且其 L799-815 合并详情结果时只做 `e = dict(job)`、`e["jd"] = jd_by_idx.get(idx, "")` 和写入 `extra[recruiter_activity.FIELD_KEY]`，**不会把 `outcome.detail` 里的其他字段或 `extra` 合并进岗位**。
- **Decision（零主干改动实现 FR-022）**: 在 `ZhitongCdpSource.fetch_detail` 成功且 `fetch_details_batch` 汇总时，于智通私有模块内完成：
  1. `detail` dict 返回 FR-022 要求的全部标准键：`platform="zhitong"`、`platform_job_id`（`positionKey`）、`title`、`company`、`salary`、`location`、`experience`、`degree`、`jd`、`canonical_url`、`source_url`，外加 `recruiter_activity_text` 与合并后的 `extra`；
  2. `extra` 键名严格对齐 spec：`welfare_list`（福利数组，列表 `complexLabelList`）、`company_scale`、`company_industry`（复核后非空更新）、`keyword_tags`（详情 `ul.keyword-tags li` 关键词标签数组）、`refresh_time_text`（`freDateStr`/`data-fredatestr` 刷新时间原文，仅展示留存，不当发布日期或活跃时间）以及 `company_property`/`numeric_id` 等；列表与详情按非空详情优先补齐合并；
  3. 合并结果写回传给批处理的对应 `job` dict（与编排层 `jobs` 元素为同一 dict 引用，`e = dict(job)` 自然带上合并结果），并通过可选回调 `on_detail_extra`（工厂默认用 `store.update_job_extra`）持久化到 `jobs.extra_json`（回调异常记日志不阻断抓取）；
  4. 详情批量（FR-023）全部使用项目自有执行/限速/超时/重试/熔断参数与策略；遇未登录、验证、限流、封禁信号**整批立即中止**并返回对应 `source_*` 码；单条普通网络超时/不可达按项目现有有限重试与失败记录规则处理，不静默吞错。

## R6. 筛选 schema、前端 EXCLUSIVE_KEYS 与远端粗筛参数传递（核心机制核实）

### 6.1 后端 schema 与独占校验（无需改 `platforms_filters.py`）

- 后端公共 6 键（`platforms_schema.py` L58-60 `_BOSS_COMMON_FIELDS`）为：`salary`、`experience`、`degree`、`industry`、`scale`、`recruiter_activity`。
- 后端独占校验（`platforms_filters.py` L66-69）只检查 `_BOSS_EXCLUSIVE_FIELDS=("stage",)` 与 `_ZHILIAN_EXCLUSIVE_FIELDS=("company_nature",)`；其他字段只要存在于该平台自己的 `filter_schema.fields` 即合法。
- **Decision**: 智通 `filter_schema` 共 **12 个字段**：公共 6 键 + 智通私有 6 键（`company_property`、`welfare_tags`、`job_category`、`update_in`、`urgent_only`、`sort_by`），字段顺序固定。
  - 不含 `stage`、不含 `company_nature`。因此把 BOSS `stage` 或智联 `company_nature` 传给智通，会被 `validate_filter_values` 现有的「字段不在本平台 schema」分支拒绝（`filter_validation_failed`），无需改 `platforms_filters.py` 或 `_EXCLUSIVE_FIELDS`。
  - 反向：智通 6 私有键传给 BOSS/智联时，因不在 BOSS/智联 schema 中，同样被现有校验拒绝。
  - `recruiter_activity` 的 options 直接复用 `recruiter_activity.filter_option_pairs()`（与 BOSS/智联完全一致），纯本地筛选，不映射任何远端 URL 参数。
  - 其余公共 5 键 + 私有 6 键的 `FilterOption.value` 采用智通私有稳定码（存入快照与 `platformValues.zhitong`），`label` 采用中文展示名；`to_remote_params(values)` 负责把 option `value` 列表转换为 `/s/result` 查询参数。

### 6.2 前端 `parallelFilterMapping.ts` 映射规则（防私有键被公共映射覆盖）

- **核实事实**:
  - `UNIFIED_FILTER_SCHEMA`（6 个统一维度）→ `MAPPING[unifiedKey][platform]` 存的是**该平台 schema 的 option `label`**，经 `platformFieldValues` 查 `option.label` 转成 `option.value` 写入 `platformValues[platform]`。
  - `applyUnifiedToPlatforms` 每次只重写 `UNIFIED_FILTER_FIELDS`（6 个公共键），其余键由 `normalizePlatformValues(current?.[platform])` 原样保留。
  - `EXCLUSIVE_KEYS`（纯前端概念，与后端 `_EXCLUSIVE_FIELDS` 无代码耦合）标记「平台私有、不由统一公共字段驱动」的键：`computeOverrides` 跳过它们（不放进公共 `overrides`），`buildConditionSnapshot` 把它们收进 `exclusiveValues[platform]`。
- **Decision**:
  - `EXCLUSIVE_KEYS` 增加 `zhitong: ["company_property", "welfare_tags", "job_category", "update_in", "urgent_only", "sort_by"]`，`EXCLUSIVE_ALL` 增加 `zhitong` 键，其值为这 6 个私有键各自对应空数组 `[]` 的对象。
  - `MAPPING` 的 6 个公共维度各**只新增 `zhitong` 键**（值指向智通 schema 中真实存在的 option `label`），`boss`/`zhilian` 列一个字符都不改；`platformValues` 初始化与 `conditionSnapshot` 校验/恢复兼容 `zhitong`（见 `contracts/filters-and-urls.md` 的完整 label 对照表）。
  - 智通 6 私有键通过 `exclusiveValues.zhitong` 持久化，`restore`/`normalizeConditionSnapshot` 时合并回 `platformValues.zhitong`；旧快照只有 `exclusiveValues.boss/zhilian` 时，补齐智通默认空数组用于新任务初始化，**绝不改写已存快照文件中的 boss/zhilian 原值**。

### 6.3 远端粗筛值如何到达 `ZhitongCdpSource`（绕开 `core.py` 与超限 `pipeline_exec_search.py` 的干净路径）

- **核实事实（重要，避免踩坑）**:
  1. `webui/core.py` `validate_search_request`（L349-380）明确**拒绝** HTTP `script_params` 里非空的 `filters`/`salary` 等筛选键（422 `search_filters_not_supported`）并强制 `validated["filters"] = {}`。所以不能通过 `script_params.filters` 传智通远端粗筛值。
  2. `webui/pipeline_exec_search.py`（超限文件，禁止堆新逻辑）在 L220/L242 只把 `combo["source_filters"]` 传给 `build_plan_item(source_filters=...)`；而 Flow 模式下 `source_filters` 除 BOSS 商圈外为 `{}`。
  3. 前端 `useDiscoveryParallelFlow.ts` L787-790 已把每个平台的筛选值放进 `confirmed_filters`（单平台为 `platformValues[platform]` 扁平 dict；`all` 模式为 V2 `ConditionSnapshot` 整体），提交体还带 `autoScreenFields`（即 `platformValues[platform]` 扁平 dict）；后端 `flow_submission_service.py` L87 与 `exec_search_api.py` L117 将 `auto_screen_fields` 存进 scrape run 的 `execution_params`，续跑恢复路径（`flow_preflight_recovery.py` L474 等）也会还原它。
  4. `runners/pipeline_task.py` L138-144 调 `ctx.make_cdp_source(..., run_id=task_id)` 创建 source，`task_id` 就是 scrape run id。
- **Decision**:
  - `ZhitongCdpSource` 构造器接收可选 `coarse_filter_provider: Callable[[str], dict] | None`（入参 `run_id`，返回智通扁平筛选值 dict）。`plan_item` **保持纯净**（不含 `source_filters`、不含任何筛选字段，完全符合 `source_breaker.py` L370-372 的 `JobSource` 契约，也满足 FR-031「`plan_item` 遵循智通自己的白名单结构」）。
  - 在 `app.py` `_make_cdp_source`（工厂组装职责）的查表中，智通项调用 `webui/zhitong/source.py` 的 `make_zhitong_cdp_source(store=store, browser_account=..., cdp_port=..., profile_key=..., run_id=...)`，由智通私有工厂注入默认 `coarse_filter_provider`：
    1. 优先读 `store.get_screening_run(run_id)` 对应记录的 `execution_params["auto_screen_fields"]`（若为 dict 且含智通筛选键）；
    2. 若为空，按该 run 关联的 `flow_id` 与 `platform="zhitong"` 查 `flow_tracks.confirmed_filters_snapshot`：若含 `platformValues` 键则取 `platformValues["zhitong"]`，否则视其为扁平 `platformValues["zhitong"]` 等价 dict；
    3. 过滤掉非智通 schema 键后传给 `zhitong.filters.to_remote_params(values)`，生成 `/s/result` 远端粗筛参数并入请求 URL。
  - 若 provider 返回 `{}`（例如纯抓取不筛选、或用户未选任何筛选），则不附加筛选参数，只按关键词+地区抓列表；后续本地/AI 精筛照常运行。
  - **效果**: `core.py`、`pipeline_exec_search.py`、`runners/pipeline_task.py`、`pipeline_exec_filters.py` **全部 0 改动**，FR-027 远端粗筛完整落地，且 `input_hash` 只描述搜索范围（关键词/城市/地区/页数），与智联 `_compute_zhilian_plan_hash` 语义一致（筛选值变化不影响断点页范围身份；输入校验同时核对 `plan_item` 字段白名单，拒绝任何 `stage`/`company_nature`/`source_filters` 混入）。

## R7. 推广广告剔除：先核实登录样本，后冻结常量（FR-015）

- **Decision**:
  - 私有常量放 `webui/zhitong/list_parser.py`：`PROMOTION_RULES`（字段名 + 判定为推广的取值集合/真值规则）。
  - 候选字段（`topFlag`、`bProductionFlagEvery`、`enhancedExposure` 等）在游客 row0 样本上不稳定（游客首行缺 `topFlag`），**不得凭猜测直接写死过滤**。
  - **Phase 0 编码首步（T004）**：用已登录的智通测试 profile 在真实浏览器页内调一次 `/s/result`，同时对照页面 DOM 中明确带「推广/广告」标识卡片的链接/`positionKey`，比对 JSON 中对应条目与相邻自然条目字段差异，确定「在自然岗恒为 0/False/缺省、在推广岗恒为真/特定码」的字段与取值，写入 `PROMOTION_RULES` 并落脱敏 fixture（`tests/fixtures/zhitong/list_promotion_sample.json`）。
  - 若样本核实前测试先行：`PROMOTION_RULES` 默认空元组（此时推广函数不剔除任何行，单元测试用 monkeypatch 注入合成规则验证过滤机制），核实后更新常量并取消 monkeypatch 跑真实 fixture 断言。
- **Rationale**: 宁可暂不剔除未确认的推广，也绝不因猜测误删正常岗位（FR-015 明确要求）。

## R8. 保守关键词词根噪音排除（FR-016）

- **Decision**（`webui/zhitong/list_parser.py` 纯函数）:
  1. **提取核心词根** `extract_core_roots(keyword)`：
     - 先按中英文逗号/分号/斜杠/空白拆成短语（一般 `plan_item.keyword` 已是单词，逗号拆分兜底多词输入）；
     - 中文短语：保留完整短语作为词根，并去除常见职位通用后缀（`工程师`、`专员`、`经理`、`主管`、`助理`、`顾问`、`总监`、`实习生`、`实习`、`负责人`、`代表` 等，私有后缀常量表）得到业务核心词；核心词长度 ≥2 个汉字时一并加入词根集合。例如 `软件测试工程师` → `{"软件测试工程师", "软件测试"}`，`IT` → `{"IT"}`，`C++` → `{"C++"}`。
  2. **匹配规则**：
     - 含 ASCII 字母/数字的词根（如 `IT`、`C++`、`Java`、`CAD`）：用正则 `(?<![A-Za-z0-9])` + `re.escape(root)` + `(?![A-Za-z0-9])`（忽略大小写）做**单词边界匹配**——确保 `IT` 不命中 `TITOK`/`WAIT`，命中 `IT工程师`、`IT 运维`、`资深IT`；`C++工程师` 中 `++` 后接中文属于边界可正常命中。
     - 纯中文词根：子串包含匹配。
  3. **判定范围与保守放行**:
     - 参与判定的字段白名单：职位标题 `posName`、职位类别 `posTypeFirstStr`/`posTypeSecondStr`、技能/福利/关键词标签 `complexLabelList` 及 Phase 0 实测确认的技能标签字段（私有常量 `RELEVANCE_TEXT_FIELDS` 统一登记键名）。
     - 任一字段命中任一核心词根 → **保留**；只有所有字段都不含任何词根 → **剔除**并累计 `irrelevant_filtered`。
     - 若标题与标签字段全部缺失/非字符串（拿不准）→ **保留**（交后续本地/AI 精筛）。
- **Rationale**: 平台在关键词召回不足时会硬塞跨类目推荐岗位；保守词根层只挡「完全八竿子打不着」的明显噪音，擦边与模糊岗位全部留给现有筛选体系。

## R9. 跨平台单向去重（已冻结选 A）

- **Decision**: `webui/cross_platform_dedupe.py` 定义模块级显式映射表 `DEDUPE_PEER_PLATFORMS = {"boss": ("zhilian",), "zhilian": ("boss",), "zhitong": ("boss", "zhilian")}`，对手平台查询处（L131 附近，实施前重核函数名与循环）改为查 `DEDUPE_PEER_PLATFORMS.get(current_platform, ())`，**禁止继续遍历 `KNOWN_PLATFORM_KEYS`**。
- **语义**:
  - BOSS 轨跨平台去重只看智联历史岗位 → 输出与接入前 100% 一致；
  - 智联轨只看 BOSS → 输出与接入前 100% 一致；
  - 智通轨同时看 BOSS + 智联历史岗位 → 避免同一公司同一岗位在三个平台重复呈现。
- **Rationale**: 用户拍板 A 单向规则。若沿用「遍历平台总名单」，一旦 `KNOWN_PLATFORM_KEYS` 加入智通，BOSS/智联的去重对手会自动多出智通，反过来污染现有平台去重结果（用户已明确指出这是必须防住的缺陷）。

## R10. AI 平台适配、平台归一化与招聘者活跃

- **`ai_filters.py` L64 隐藏回退（必须修）**: 现 `return normalized if normalized in {"boss", "zhilian"} else "boss"` 会把 `"zhitong"` 悄悄归一成 `"boss"`。改为 `return normalized if normalized in KNOWN_PLATFORM_KEYS else "boss"`（`boss`/`zhilian` 结果不变，`"zhitong"` 正确返回 `"zhitong"`，未知字符串保持原有默认行为；新平台内部入口本身经 `validate_platform_key` 显式报错）。
- **`ai_platform_adapter.py`**: `_ADAPTERS` 字典薄注册 `"zhitong": ZhitongAiAdapter()`（实现在 `webui/zhitong/ai_adapter.py`），避免 `resolve_platform_ai_adapter` L426 缺省回退 `boss` adapter。基类为 `PlatformAiAdapter`（L21，非抽象基类，`key`/`filter_fields` 为类属性，可实例化无参构造），参照 `ZhilianAiAdapter`（L241-413）覆写：
  - `key = "zhitong"`；`filter_fields = ("experience", "degree", "scale", "industry")`。**原因**：本地硬筛 `_job_criteria_hard_mismatch`（`ai_filters.py` L321-332）遍历 `adapter.filter_fields` 后调用 `adapter.job_codes(job, field)`，而基类 `job_codes`（L206-216）的 `readers` 只分发 `experience`/`degree`/`scale`/`stage`/`industry`/`company_nature` 六个键，其他键恒返回空集。因此 `filter_fields` 只放这 4 个有真实 reader 的键（不含 `company_property`，避免假参与；也不含 BOSS `stage` 与智联 `company_nature`）。
  - 覆写 `job_stage_codes` 与 `job_company_nature_codes` 恒返回 `set()`（同 `ZhilianAiAdapter` 对 `job_stage_codes` 的处理，绝不把智通 `comPropertyStr` 塞进智联 `company_nature` 通道）；`job_experience_codes`/`job_degree_codes`/`job_scale_codes` 经 `value_code` 映射到 schema option `value`。
  - `option_maps(field)` 从 `get_platform("zhitong").filter_schema.get_field(field)` 构建 `label→value` 与 `value→label`（若 schema 无该字段显式抛 `ValueError`，不回退）；`_UNRESTRICTED_CODES` 全部设为空 `frozenset()`（智通用空列表表示不限，无 `0`/`-1` 哨兵码，防止岗位自身 `-1` 语义被误剔——`is_unrestricted` 仅对 `_UNRESTRICTED_CODES` 命中的码生效）。
  - `job_field_text(job, field)` 从统一 job 结构读：`experience`/`degree`/`salary` 读顶层，`scale` 读 `extra["company_scale"]`，`industry` 读 `extra["company_industry"]`，`company_property` 读 `extra["company_property"]`；覆写 `_job_filter_tag_text` 读 `extra.welfare_list`（不读 BOSS 的 `tags`/`job_labels`）；`job_value_label` 对 `scale`/`industry`/`company_property` 返回对应原文本而非智联 `company_{field}` 拼接。
  - `salary_selected_bounds` 解析智通 `salary` 私有 value（`s_0_5000` 等）或从快照 `url_bands` 查 `(lo, hi)` 返回 `[(lo, hi_or_None)]`，`salary_hard_mismatch` 基于该区间与岗位 `salary` 文本区间判断是否相交（「面议」/解析不出数值返回 `False` 不误杀）；覆写 `salary_selected_bounds`/`salary_hard_mismatch` 后 `ai_filters.py` L333-336 的薪资硬筛即可正确工作。
  - `domain_selection` 显式返回 `None`（关闭 BOSS 私有领域逻辑在智通上的影响）；`screen_hard_fields_text`/`screen_input_note`/`screen_fields`/`detail_fields`/`build_criteria_description` 覆写为智通字段口径：`company_property`（企业性质）文本进入 AI 参考与 criteria 描述，`welfare_tags`/`job_category` 只作远端粗筛参数不写成 AI 硬门槛，`update_in`/`urgent_only`/`sort_by` 是搜索控制参数，**既不进本地硬杀也不写进 AI 评分 criteria 文本**（避免 AI 把「7 天内发布」「按最新排序」当成岗位能力要求误判）；`company_nature` 相关 AI 文案字段不出现在智通 `detail_fields`/`screen_fields` 中。
- **`recruiter_activity.py`**: `normalize_detail_activity`（L110-121）增加 `"zhitong"` 分支调用 `webui/zhitong/detail_parser.py` 的 `normalize_activity(text)`（惰性 import 智通私有模块，避免模块加载期循环依赖），从 `detail.get("recruiter_activity_text")` 或 `detail["extra"]` 中读取活跃标签。
  - 标签映射：`当前在线`/`在线`/`刚刚活跃`/`分钟前活跃`/`小时前活跃`/`今日活跃` → 已知活跃，下界 0 天（最近活跃事实 dict 键名与 `recruiter_activity.py` 现有 parser 完全对齐）；`昨日活跃`/`近1日活跃` 等按现有下界天数口径；`近N日内活跃`（N≥2）→ 下界天数按现有保守口径（不夸大活跃度）；`近期活跃`/`近期内活跃` 等无明确时间下界文本、空串、未知文本 → `known=False`（未知，`lower` 不拦截）。
  - 列表初筛：`list_parser.py` 把 `activeLabel` 同时写入 `job["extra"]["recruiter_activity_text"]` 并预计算 `extra[recruiter_activity.FIELD_KEY]`（调用同一个私有 `normalize_activity`），使列表阶段活跃筛选与详情阶段口径一致；抓完详情后由现有 `pipeline_exec_details.py` 自动用详情 `data-activelabel` 覆盖更新。
  - 绝不把职位刷新时间 `freDateStr` 当作招聘者活跃时间（FR-022，`freDateStr` 只存 `extra.refresh_time_text` 供展示留存）。

## R11. 账号池、克隆、预检与登录空间保护

- **进程内克隆**: `webui/account_round_robin_sources.py`：
  - `clone_source`（L46-108）对 `zhitong` 走进程内实例克隆分支（调 `ZhitongCdpSource` 的新实例构造或 `clone` 方法），传新账号的 `browser_account`、`cdp_port`（目标账号智通端口，默认 `9224` 或账号配置端口）、`profile_key`、`run_id`、`cancel_event`、`breaker` 重置/独立实例及同一 `coarse_filter_provider`/`store`；**绝不落入 BOSS `ScraperExecutor` 子进程分支**（FR-010）。BOSS 子进程克隆分支一行不动。
  - 切号 profile 目录解析处（L28-32）加入智通 `.zhitong` 目录派生（走 `resolve_login_space("zhitong", ...)` 与 `derive_zhitong_profile_dir`，不另写路径拼接逻辑）。
  - `ZhitongCdpSource` 实现 `recheck_login()` 与 `preflight_after_profile_switch()`（后者返回 `recheck_login()`，供 `account_round_robin.py` L337/L512 通过 `getattr(candidate, "preflight_after_profile_switch", None)` 调用）。
- **编排层鸭子类型兼容**: `ZhitongCdpSource` 公开属性/方法与 `pipeline_exec_*` 及 `account_round_robin` 对齐：`platform`、`cdp_port`、`browser_account`、`profile_key`、`run_id`、`breaker`（`SourceCircuitBreaker` 实例，`is_open()`/`open_failure_code()`/`record_signal()`/`record_success()`/`try_reset()`）、`cancel_event`（`threading.Event`）、`preflight()`、`recheck_login()`、`preflight_after_profile_switch()`、`fetch_list()`、`fetch_detail()`、`fetch_details_batch()`、`cancel()`/`close()`（对齐智联公开的取消/资源清理入口，Phase 0 grep 核实编排层调用的全部方法名）。`_try_breaker_recovery` 可选不实现（`pipeline_exec_details.py` L442 用 `callable(getattr(...))` 判空，安全跳过）。
- **通用保护路径挂载**（全部只加查表/注册值，不改 BOSS/智联分支结果）:
  - `webui/settings_api.py` L347-350 打开账号浏览器目录派生、L402-461 删除账号端口与目录保护；
  - `webui/platforms_checks.py` `check_login_space_conflict` L144-149（现 `else zhilian` 对智通会错拿智联目录/端口去比较，必须给 `zhitong` 正确分支；`boss`/`zhilian` 结果逐字不变）；
  - `webui/frozen_browser_identity.py` L166 `if platform == "zhilian":` 分支（补 `zhitong` 分支，未知平台抛错，不得落入 BOSS）；
  - `webui/pipeline_exec_chrome.py` L88-113 `ensure_chrome_ready` 的 `known_profiles` 集合必须包含 `.zhitong` 派生目录（防误判为未知 profile 拒绝启动）；
  - `webui/core_api.py` L241-255 预检 `else ZhilianCdpSource` 改为显式工厂查表（含 `zhitong`）；
  - `webui/pipeline_jobs_api.py` L208-220 单岗位重抓：L220 `ensure_chrome_ready(frozen_cdp_port if frozen_platform == 'zhilian' else None, ...)` 对智通会传 `None`（落到 9222 BOSS 端口）→ 改为智通/智联传各自 `frozen_cdp_port`（BOSS 仍传 `None` 走原有逻辑），L208-210 平台 URL host 与冻结身份检查兼容 `zhitong`；
  - `webui/tuning_rounds.py` L189 遗留 BOSS manifest 平台归属校验：把 `"zhitong"` 与 `"zhilian"` 一样显式拒绝（1 行条件元组加成员），防智通 manifest 被误当 BOSS 证据。

## R12. Flow/Track、结果历史、去重与条件快照（「血管」接通清单）

### 12.1 后端 Flow/Track 与执行器

- `store_flow_core.py`：`FLOW_PLATFORMS`/`_FLOW_SELECTIONS` 扩入 `"zhitong"`（或改为引用 `KNOWN_PLATFORM_KEYS` 派生，保持 boss/zhilian 顺序在前，zhitong 排最后，保证 track 顺序稳定为 `boss, zhilian, zhitong`）。
- `store_flow_claims.py` L32 `platforms = ("boss", "zhilian") if selection == "all" else (selection,)` → `"all"` 展开为 `tuple(FLOW_PLATFORMS)`（`("boss", "zhilian", "zhitong")`）；L51 `ORDER BY CASE platform WHEN 'boss' THEN 0 ELSE 1 END` → 改为 `WHEN 'boss' THEN 0 WHEN 'zhilian' THEN 1 ELSE 2 END`（boss/zhilian 相对顺序不变，zhitong 固定第三，与 `platforms` 元组顺序一致）。
- `flow_service.py`：`_platforms_for_selection`（L577-583）与报错文案加入 `zhitong`；`_platform_allowed`（L31 `platform in ("boss", "zhilian")`）改为引用允许集合。
- `app_support.py`：`PlatformExecutionCapacity._PLATFORMS`（L35）加 `"zhitong"`（同平台 lane 内串行、跨平台 lane 间并行；AI 车道同样复用）；L426 `_resume_platform in {'boss', 'zhilian'}` 改含 `'zhitong'`。
- `execution_config.py` L399 私有 `_KNOWN_PLATFORM_KEYS` 加 `"zhitong"`（或直接引用公共 `KNOWN_PLATFORM_KEYS`）。
- `result_history_api.py` L15/L34 `_PLATFORMS` 加 `"zhitong"`（**050 正在改此文件**，须在 050 落盘后基于其代码只改这两处集合，不碰 050 函数体）。
- `search_packages.py` `_normalize_condition_snapshot`（L241-290）：目前强制 `set(raw) == {"boss","zhilian"}` 且「never repair or fill missing fields」。为兼容 FR-039：
  - 接受两种合法输入：`{"boss","zhilian"}`（旧两平台信封，原样规范化各层，**不写入 `zhitong` 键**，保证存库内容与历史恢复语义不变）或 `{"boss","zhilian","zhitong"}`（三平台信封，三层都按对应平台 schema 校验规范化）；
  - 缺 `boss` 或 `zhilian` 或出现未知键仍拒绝；`zhitong` 的 `exclusiveValues` 行校验 6 个私有键（缺省空数组补齐仅限新提交的三平台信封内部规范化，旧两平台快照绝不写入 `zhitong`）。
  - 前端 `validateConditionSnapshot` 同步允许 `platformValues.zhitong` / `exclusiveValues.zhitong` 缺省（读取时按默认空值补齐到内存状态），保存新快照时写出完整三平台值。
- `cross_platform_dedupe.py`：见 R9 单向表。

### 12.2 050 最新一轮归属文件中的硬编码（必须点名，不能漏）

- 实测 `webui/latest_round.py`（050 新增模块，已登记在 `constitution.md` L285）：
  - L15 `return platform if platform in {"boss", "zhilian"} else "boss"`；
  - L87 `if selection not in {"all", "boss", "zhilian"}:`。
  若不改这两行，用户跑智通单轨或选智通查看「最新一轮」时，`latest_round.py` 会把 `zhitong` 归一成 `"boss"`，导致智通结果被忽略甚至串到 BOSS 最新轮——直接违反 FR-003/FR-036~FR-038/FR-046。
- 前端 `webui/src/composables/useLatestRound.ts`（050 文件，`constitution.md` L287）L48 `for (const platform of ["boss", "zhilian"] as const)` 同样只枚举两平台。
- **Decision**: 将 `webui/latest_round.py` 与 `webui/src/composables/useLatestRound.ts` 列入**受限白名单（仅 050 落盘后最小追加平台值）**：只允许把 `"zhitong"` 加入上述平台集合/数组/联合类型字面量，**严禁改动 050 的轮次归属、占位、取消回退或放弃逻辑行**。在 tasks 中单独成任务并写明改前/改后 diff 行数上限（≤4 行）及回归测试（跑 `tests/test_latest_round.py` 与 `useLatestRound.spec.ts`）。

## R13. 前端「非 BOSS 即智联」二选一硬编码治理原则

- **共性病灶**: 现有代码大量使用 `platform === "boss" ? ... : ...`（非 boss 即 zhilian）或 `platform === "zhilian" ? "zhilian" : "boss"`（非 zhilian 即 boss）。直接加 `Platform` 联合类型后，这类三元表达式会把 `zhitong` 悄悄归入智联或 BOSS。
- **统一改法**:
  1. 平台列表/集合：统一引用 `KNOWN_PLATFORMS = ["boss", "zhilian", "zhitong"] as const`（前端共享常量，放 `types.ts` 或 `parallelFilterMapping.ts` 导出，不另造多处数组）或显式 `["boss", "zhilian", "zhitong"]`；`selection === "all"` 展开全部三平台。
  2. 标签/颜色/主题：`platformLabel`（`discovery.ts` L208-212）加 `zhitong: "智通"` 与显示名映射「智通直聘」，保留未知值原样返回不默认 BOSS；`roundScopeLabel`、`platformTagStyle`/`themePlatform` 等映射函数对 `zhitong` 返回自己的标签/中性主题色（默认沿用现有中性/主题机制，FR-005 不做独立复杂视觉改版），BOSS/智联配色不变。
  3. 二选一三元表达式：改为显式映射表（如 `{boss: ..., zhilian: ..., zhitong: ...}[platform]`）或显式三态分支，禁止保留 `else zhilian`/`else boss` 吞掉智通；对真正未知的异常 `platform` 返回空或抛错，不静默回退。
  4. `jobFeedback.ts` `safeCanonicalUrl`（L324-338）：现在非 `zhilian` 直接走 BOSS URL 规则，智通链接会被返回 `null`。新增显式 `platform === "zhitong"` 分支校验 `job5156.com` 干净详情 URL，与 `JobWorkspace.vue` L426-430 外链 host 白名单同步放行 `job5156.com` 及其子域。
  5. 重抓不确定岗位（`useDiscoveryTasks.ts` L787-798、L858；`useDiscoveryState.ts` L463 `recrawlPlatformGuide`）：原来「两平台都有不确定岗位才弹二选一」，改为按 `uncertainByPlatform` 中实际有数量的平台集合生成候选列表（含 `zhitong`）；只有智通一家有不确定岗位时直接选智通，不再落入 `bossCount > 0 ? "boss" : "zhilian"`。

## R14. SQLite 迁移 041 与升级前强制备份（精确核实版）

- **核实事实**:
  - 当前最新迁移为 **40**（`webui/store_migrations_v8.py` `_migration_040` 仅给 `search_packages` 加 `condition_snapshot_json` 列）。`store_migrations_v7.py`（`StoreMigrationsV7Mixin`）负责 `_migration_038`（建 `flows`/`flow_tracks`）与 `_migration_039`。
  - `flows.selection` CHECK 在 `store_migrations_v7.py` L24：`CHECK (selection IN ('all', 'boss', 'zhilian'))`；`flow_tracks.platform` CHECK 在同文件 L35：`CHECK (platform IN ('boss', 'zhilian'))`。此后无 `flows`/`flow_tracks` 表重建；其他表 `platform TEXT` 列（如 `store_migrations_v4.py` L275）**无 CHECK 约束**。
  - mixin 聚合在 `webui/store_migrations.py`（`StoreMigrationsMixin(StoreMigrationsV8Mixin, ...)`），`store_migrations_v1.py` `_migrate` 以 `if current < N:` + `latest >= N-1` 守卫依次调用。
  - 升级前一致性备份在 `store.py` `_bootstrap_migration_backup`（L179-210）：`_MIGRATION_BACKUP_TARGET_VERSION = 28`（L162），`source_version >= 28` 直接跳过备份（L201），文件名带 `-to-v{target}`。
- **Decision**:
  1. 新建 `webui/zhitong_migration.py`（智通专属 DDL 与重建纯函数，<250 行）+ `webui/store_migrations_v9.py`（`StoreMigrationsV9Mixin` 薄壳 `_migration_041`，<60 行，内部调 `zhitong_migration` 函数）。
  2. `webui/store_migrations.py` 加 `StoreMigrationsV9Mixin` 到 `StoreMigrationsMixin` 基类（1 import + 基类列表 1 项）；`webui/store_migrations_v1.py` L152 后按 033-040 同款守卫加 `if current < 41:` 块（验证库实际已到 40 才执行 `self._migration_041()`，兼容冻结旧版本测试夹具）。
  3. `_migration_041` 用表重建扩两个 CHECK（`selection IN ('all','boss','zhilian','zhitong')`、`platform IN ('boss','zhilian','zhitong')`）：
     - 幂等：若 `sqlite_master.sql` 已含 `'zhitong'`，只确保 `schema_migrations` 记录 41 存在并返回；
     - 单事务内（DDL 前先备份由 `_bootstrap_migration_backup` 保证；重建过程在同一 connection 事务/受控 FK 关闭流程执行）：读出 `sqlite_master` 中 `flows`/`flow_tracks` 的全部非 `sqlite_autoindex_` 索引 `sql` → 建 `flows_new_041`/`flow_tracks_new_041`（保留原列名/顺序/NOT NULL/DEFAULT/`UNIQUE(flow_id, platform)`/全部 `FOREIGN KEY ... ON DELETE` 子句）→ 全列 `INSERT ... SELECT` 拷贝 → `DROP` 旧表 → `RENAME` 新表 → 重放原索引 DDL → `PRAGMA foreign_key_check` 必须为空 → 写 `schema_migrations` version=41 → 提交。
     - **严禁改动任何历史迁移文件（FR-047）**：`store_migrations_v7.py` 的 `_migration_038`/`_flow_migration_statements` **0 改动**（列入黑名单）；041 新表的完整 DDL（含 `'zhitong'` CHECK 与原全部列/约束/外键）直接写在 `zhitong_migration.py` 私有常量中，不依赖改历史 DDL 工厂。测试若用 `_flow_migration_statements()` 建基础表，须接着执行 `_migration_041()`（或完整 `_migrate`）升级到 041 表结构后再测 `zhitong` 写入；
     - **迁移前存量合法性预检（FR-047）**：重建前在同一事务内查询 `SELECT DISTINCT selection FROM flows` 与 `SELECT DISTINCT platform FROM flow_tracks`，确认全部属于旧合法集合（`{'all','boss','zhilian'}` / `{'boss','zhilian'}`）且 `flow_tracks` 引用的 `flows.id` 等外键有效；发现非法存量值立即抛错回滚中止迁移（外层已先完成一致性备份，原表结构不被破坏）。
  4. `store.py` 门面最小改动（不把备份策略逻辑写进门面）：在 `zhitong_migration.py` 定义 `should_backup_before_migration(source_version: int) -> bool`（`1 <= source_version < 41`）与 `migration_backup_target_version(source_version: int) -> int`（`28` 当 `<28`，否则 `41`），`store.py` 仅把 L201/L208 两处表达式改为调用这两个纯函数（`_MIGRATION_BACKUP_TARGET_VERSION = 28` 常量保留，净改动 0 新增函数行）。效果：`1 <= source_version < 41` 的旧库升级 041 前全部生成 SQLite backup API 一致性备份 + manifest（保留 28 以下既有行为，28~40 升级也新增安全备份）；`source_version >= 41` 不重复备份。
  5. 既有测试同步（写入白名单的测试维护项）：`tests/webui_store/test_store_migrations.py` L1179/1232/1233 断言 `schema_version() == 40` 改为 `41`，若有断言 `source_version` 在 28~40 不生成备份的用例同步更新为「<41 升级前生成备份，>=41 不生成」，并新增 041 迁移不变量测试（boss/zhilian 存量行、索引、外键、CHECK 拒绝非法平台、回滚安全）。

## R15. 字典快照与打包（只加智通，不替智联补漏）

- **快照文件**:
  - `data/zhitong_city_codes.json`：城市码（含 `code`/`name`/`label`/`url_city_en`/`en`）+ 每城市的区/县/镇列表（`districts: [{code, name, kind: "district"|"town", districts? 子级}]`；东莞/中山等直筒子市或镇级城市按其官方层级快照，前端 `LocationPicker` 选中镇时作为 `district_code`/`district_name` 提交）。全国条目用非空哨兵码 `ZHITONG_NATIONWIDE_CODE`（`CityEntry.platform_code` 强制非空字符串，见 `platforms_schema.py` L236，因此不能存空串；生成远端请求时 `city=""`）。
  - `data/zhitong_filter_options.json`：字典快照（`degree2`→`degree`、`comType`→`company_property`、`comScale`→`scale`、`tagJobs`/`posType`→`job_category`、`industryV2`→`industry`、经验/福利字典及官网筛选 URL 参数映射版本），来源为官网字典接口（`/dictionary/jobNew` 等，参照官网 `common.getDictionary` 实际返回结构），Phase 0 在已登录页内拉取并脱敏/裁剪为纯 `{value, label, code...}` 结构，剔除任何用户数据。
- **`ZhitongCityCatalog`**: `platforms_zhitong.py` 实现 `ZhitongCityCatalog`（或适配为 `PlatformCityCatalog` 实例）从 `data/zhitong_city_codes.json` 构建 `CityEntry(name, label, platform_code, mapping_version=1)` 元组。注意 `PlatformCityCatalog` 要求 `entries` 非空、`name` 与 `platform_code` 均唯一，否则 `check_platform_fixture_integrity` 失败会导致 `enabled_for_new_tasks=False`。打包缺失或快照损坏时按现有机制禁用新任务并如实报错，不回退 BOSS。
- **打包文件最小追加**:
  - `pyproject.toml` L44-47 `[tool.setuptools.force-include]`：只追加 `"data/zhitong_city_codes.json" = "data/zhitong_city_codes.json"` 与 `"data/zhitong_filter_options.json" = "data/zhitong_filter_options.json"` 两行。
  - `packaging/career_scout.spec` L126-127、`packaging/career_scout_macos.spec` L67-68 `datas`：只各追加两行智通 JSON。**核实更正**：两个 `.spec` 文件其实已经包含 `zhilian_city_codes.json`（`career_scout.spec` L127、`career_scout_macos.spec` L68），真正漏配 `zhilian_city_codes.json` 的只有 `pyproject.toml` force-include。
  - **既有问题不顺手修**: `pyproject.toml` 漏配 `zhilian_city_codes.json`（及确认 `zhilian_districts.json` 是否需配）属智联既有打包问题，本 Spec 不修改任何智联打包行，仅在最终汇报中向用户单独提示一句供其决定是否另开任务。

## R16. 并行 050 基线、分支授权与验证节奏

- **当前工作区事实（2026-12-30 只读核实）**: 工作区在 050 分支/工作树上，`050` 大量文件已暂存或在工作区修改（`webui/latest_round.py`、`webui/flow_abandon.py`、`webui/flow_api.py`、`webui/store_flow_cancel.py`、`webui/result_history_api.py`、`webui/result_history*.py`、`webui/src/composables/useLatestRound.ts`、`useDiscoveryResults.ts`、`DiscoveryView.vue` 等），`.specify/memory/constitution.md` 也含 050 本地新增的三行模块地图（L285-287）。
- **Decision（前置硬约束，写入 Phase 0 门禁 T001）**:
  - 本 Spec 文档阶段**不执行任何 git 写操作**（不 `checkout`、不 `add`、不 `commit`、不跑 `.specify/scripts/` 下任何脚本）。
  - 进入编码前必须由用户确认两件事之一：① 050 已提交落盘（commit），051 在其之上开始；② 用户明确授权先为 050 单独提交再开始 051。AI 不得擅自把 050 与 051 混进同一个 commit，也不得擅自 `git checkout -b` 丢掉/覆盖工作区改动。是否新建分支或 worktree 完全按用户指令执行（`AGENTS.md` L5 规则）。
  - 若共用文件同时被 050 改过（`result_history_api.py`、`DiscoveryView.vue`、`useDiscoveryResults.ts`、`latest_round.py`、`useLatestRound.ts`、`.specify/memory/constitution.md`），只在 050 落盘后的文本基础上做**指定行的最小追加/查表替换**，保留 050 全部逻辑行与 `constitution.md` L285-287 三条目原样不动。
- **测试与验证门禁（AGENTS L31-40 + constitution V）**:
  - 单元测试框架为 **`unittest`**，全量命令 `uv run python -m unittest discover -s tests`；聚焦命令 `uv run python -m unittest tests.test_zhitong_... -v`。
  - 前端测试在 `webui/` 下 `npm test`（`vitest run`），聚焦 `npx vitest run <spec 路径>`；前端构建 `npm run build`（含 `vue-tsc --noEmit && vite build`）。
  - 开发期只跑聚焦测试与原失败/直接受影响回归；全部用户故事与边界收敛后，**只跑一次**干净的后端全量、`npm test`、`npm run build` 与卫生测试 `uv run python -m unittest tests.test_repo_hygiene`。全量失败保留失败清单，只跑失败聚焦返修，无相关代码改动绝不重跑全量。
  - 自动化测试 100% mock 网络/CDP/浏览器/账号，禁真实 Chrome、禁真实账号、禁外网。真实浏览器三平台并行验收单独列为需用户配合的手动步骤并如实汇报，不用 `test_e2e_smoke.py` 冒充。
- **仓库卫生测试硬约束（`tests/test_repo_hygiene.py` 只读核实，编码必须内建遵守）**:
  - 日志器：所有 `webui/` 与 `scripts/` 下新 `.py` 文件必须用 `from webui.logging_setup import get_logger` + `logger = get_logger(__name__)`，AST 扫描禁止任何 `getLogger(...)` 调用（`test_no_bare_logging_getlogger` L334-363）。
  - 异常处理：`except` 块禁止裸 `pass`（全局 pass-only 基线上限为 4，`test_silent_except_pass_baseline` L295-332 新增即超标），也禁止仅含裸表达式的静默吞异常（L365-395）；所有兜底 except 块必须写 `logger.debug/exception(...)` 或明确赋值/返回并带留痕调用。
  - 跟踪状态：`test_no_untracked_non_ignored_files`（L54）要求跑仓库卫生全量时新文件已被 Git 跟踪（`git add` 暂存即可消除 untracked，无需 commit）。`git add` 与 `commit` 属于 Git 写操作，按 `AGENTS.md` L5 须取得用户明确授权；最终卫生门禁前用显式 051 文件路径列表向用户申请 `git add`（禁止 `git add -A` 误加无关文件），若未获授权则如实报告该单测未过原因，不谎报卫生全绿。
  - 版本一致性：`test_version_consistency` 校验 `pyproject.toml` 与 `webui/package.json`/`package-lock.json` 版本号一致——051 只改 `pyproject.toml` 的 `force-include`，**绝不改任何 `version` 字段、不碰 `package.json` 与 `package-lock.json`**。
