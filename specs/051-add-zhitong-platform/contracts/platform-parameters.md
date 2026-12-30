# 平台独立参数对照与串用禁令

> 本契约是 051 的「平台参数宪法」：BOSS、智联、智通三家的字段名、码值、分页、URL、详情提取、登录空间、风控信号、活跃判定、extra 键，**逐项归属到平台**。实现时先查本表，再查平台 schema；本表标 `[待实测]` 的项，必须由对应任务在真机核验后回填，**禁止用 BOSS/智联的值猜测智通**。

## 0. 四条铁律

1. **各用各的参数**：任何字段名、筛选码值、分页参数、URL 规则、详情选择器、登录目录、端口，只属于一个平台，禁止跨平台复用。
2. **禁止 `else` 回落**：不允许 `if platform == "boss" ... else: 按智联` 或 `platform === "zhilian" ? "zhilian" : "boss"` 这类写法；未注册平台必须显式报错。
3. **未实测就标出来**：标 `[待实测]` 的参数不得冻结、不得启用对应功能；未核实前按降级路径处理并在交付报告点名。
4. **查表不写死**：所有平台差异通过注册表 / `filter_schema` / `city_catalog` / 平台常量查表；主干不写平台私有算法。

## 1. 三家参数总表

| 维度 | BOSS | 智联 | 智通 |
|---|---|---|---|
| 平台键 / 显示名 | `boss` / BOSS | `zhilian` / 智联 | `zhitong` / 智通直聘（短名「智通」） |
| 默认 CDP 端口 | 9222（已核实） | 9223（已核实） | 9224（计划候选，`[待实测]` 是否被占） |
| 登录空间 | BOSS profile 目录（已核实） | `.zhilian` 独立目录（已核实） | `.zhitong` 独立目录（计划） |
| 搜索入口 | `/wapi/zpgeek/search/joblist.json`（已核实） | `https://fe-api.zhaopin.com/c/i/search/positions`（已核实） | `/s/result` 页内 JSON（计划，`[待实测]`） |
| 分页参数 / 页大小 | `page` / 30（已核实） | `pageIndex` / 20（已核实） | `pn` / 20（计划，`[待实测]`） |
| 岗位 ID | `encryptJobId`（已核实） | `number` / `positionId`（已核实） | `posId`（计划，`[待实测]`） |
| 列表字段 | `jobName`、`salaryDesc`、`brandName`、`brandScaleName`、`brandStageName`、`brandIndustry`、`welfareList`、`jobExperience`、`jobDegree`（已核实） | `name`、`salary80`、`companyName`、`companySize`、`industryName`、`propertyName`、`workingExp`、`education`、`number`（已核实） | `posName`、`salary`、`companyName`、`comScale`、`comType`、`industryV2`、`welfare`、`posType`、`updateIn`（计划，`[待实测]` 真实 key） |
| 详情 / JD 提取 | `.job-detail-section` / `.job-sec` 提 `jd`，另提 `tags`（已核实） | `__INITIAL_STATE__.jobDetail.detailedPosition.jobDesc`，另提 `staff.lastOnlineTime`（已核实） | `#pcDetail`，按 `data-state` 三分，提 `jd`（计划，`[待实测]`） |
| 详情附加字段 | `welfare`（字符串）、`company_stage`、`company_scale`、`company_industry`、`tags`（已核实） | `company_nature_label`、`company_size`、`industry`、`recruiter_last_online_ms`、`recruiter_activity_text`（已核实） | `welfare_list`（数组）、`keyword_tags`（数组）、`company_property`、`numeric_id`、`refresh_time_text`、`company_scale`、`company_industry`（计划，`[待实测]`） |
| 筛选字段数 | **7**：6 公共 + `stage` 融资阶段（已核实） | **7**：6 公共 + `company_nature` 公司性质（已核实） | **12**：6 公共 + `company_property`、`welfare_tags`、`job_category`、`update_in`、`urgent_only`、`sort_by`（计划） |
| 筛选码值体系 | 薪资 402–407、经验 101–108、学历 202–209、规模 301–306、融资 801–808（已核实） | 薪资 `"0000,4000"` 等、经验 `"-1"/"0103"` 等、学历 1–12、规模 1–8、公司性质 1–16（已核实） | 薪资 `s_0_5000` 等、经验 `exp_any`/`exp_lt1` 等、企业性质 `comType` id、更新 7/14/30/60/90、排序 0/8/6（计划，`[待实测]` 真实码值） |
| 城市 / 区镇 | BOSS `city_map`（已核实） | 智联城市目录，全国 `jl0`（已核实） | 城市码 + 区镇码（`[待实测]`，不含商圈） |
| 外链规范 | `https://www.zhipin.com/job_detail/<encryptJobId>.html`（已核实） | `https://www.zhaopin.com/jobdetail/<id>.htm`，jobs/m 归一（已核实） | `https://www.job5156.com/.../job_...`（计划，`[待实测]` 精确 path） |
| 招聘者活跃 | 纯本地判定（已核实） | 详情 `staff.lastOnlineTime`（已核实） | 纯本地判定（计划） |
| 登录 / 风控信号 | 明文 `salaryDesc` 判登录；验证码/风控（已核实） | 登录、人机验证、限流、封禁 marker（已核实） | `[待实测]` |
| 空结果 / 状态 | 现有 BOSS 语义（已核实） | `not_found` / `invalid_output` 区分（已核实） | `data-state` 三分法（计划，`[待实测]` 枚举） |

## 2. 智通独立参数清单（实现时必须逐项接）

### 2.1 身份与登录

- 平台键 `zhitong`；显示名「智通直聘」；界面短名「智通」。
- 独立 CDP 端口 `9224`（候选）；独立 profile 目录 `.zhitong`；必须登录后才允许开跑。
- 账号池、登录空间、删除保护都按 `zhitong` 命名空间隔离，禁止复用 BOSS/智联目录。

### 2.2 列表与分页

- 页内接口 `/s/result`；分页 `pn`；页大小 `pageSize=20`；`[待实测]` 是否需要 `keyword`、城市、区镇、排序等额外参数。
- 岗位稳定 ID 用 `posId`；禁止拿标题/公司名拼 ID。
- 列表真实 JSON key 以 `[待实测]` 为准，计划字段见总表。

### 2.3 详情、JD 与 04 页展示

- 详情容器 `#pcDetail`；`data-state` 三分（在招 / 下架 / 未知），未知归 `invalid_output`。
- JD 正文落 `jd`；附加字段落 `extra`：`welfare_list`、`keyword_tags`、`company_property`、`numeric_id`、`refresh_time_text`、`company_scale`、`company_industry`。
- **04 页展示规则**：
  - 数组型 `extra`（`welfare_list`、`keyword_tags`）必须按列表/胶囊渲染，禁止因为“只显示字符串”而丢弃；
  - `company_property`、`numeric_id`、`refresh_time_text` 必须有中文标签，禁止把英文 key 直接展示给用户；
  - 「查看原岗位」必须走智通自己的 host/path 白名单，禁止落到 BOSS 分支；
  - 跨平台重复簇标题不得再写「双平台在招」，改为「多平台在招」/「跨平台在招」；
  - 平台徽标、空态文案、历史抽屉 tab 必须识别「智通」。

### 2.4 筛选（12 字段）

| # | key | 中文 | 多选 | 归属 | 状态 |
|---|---|---|---|---|---|
| 1 | `salary` | 薪资范围 | 是 | 公共 | 计划 |
| 2 | `experience` | 经验要求 | 是 | 公共 | 计划 |
| 3 | `degree` | 学历 | 是 | 公共 | 计划 |
| 4 | `industry` | 行业 | 是 | 公共 | 计划 |
| 5 | `scale` | 公司规模 | 是 | 公共 | 计划 |
| 6 | `recruiter_activity` | 招聘者活跃 | 否 | 公共（**本地判定，不下推**） | 计划 |
| 7 | `company_property` | 企业性质 | 是 | 智通私有 | `[待实测]` 选项 |
| 8 | `welfare_tags` | 福利标签 | 是 | 智通私有 | `[待实测]` 选项 |
| 9 | `job_category` | 职位类别 | 是 | 智通私有 | `[待实测]` 选项 |
| 10 | `update_in` | 更新时间 | 否 | 智通私有 | `[待实测]` 码值 |
| 11 | `urgent_only` | 只看急聘 | 否 | 智通私有 | `[待实测]` 码值 |
| 12 | `sort_by` | 排序方式 | 否 | 智通私有 | `[待实测]` 码值 |

- 智通私有键禁止出现在 BOSS/智联 schema；BOSS 的 `stage`、智联的 `company_nature` 也禁止出现在智通 schema。
- 多选参数分隔符（逗号 or 重复参数）、默认值、单选空值，`[待实测]` 后写入 `filters.py`，不得凭经验猜。

### 2.5 城市与区镇

- 支持全国 / 城市 / 区镇；**不支持商圈**。
- 城市码、区镇码来源 `[待实测]`；缺码时必须显式报 `city_mapping_missing`，禁止静默降级到全国。
- 多区镇组合按「关键词 × 地区」展开，单组合单区镇。

### 2.6 活跃、风控与状态

- 招聘者活跃纯本地判定，不得下推远端参数。
- 登录、人机验证、限流、封禁的真实页面 marker `[待实测]`，不得照抄智联 marker。
- `data-state` 枚举值 `[待实测]`；未知值一律 `invalid_output`，不得当在招。

## 3. 待实测清单（Phase 0 必须回填）

| 参数 | 影响 | 核实方式 | 负责任务 | 未核实时的降级 |
|---|---|---|---|---|
| 推广位判定字段 | 列表剔除规则 | 登录态同页 DOM/JSON 对照 | T004 | `PROMOTION_RULES=()`，不臆杀 |
| 6 个私有筛选选项 | schema/前端选项 | 登录态字典接口 + 页面 | T005、T006 | 该字段 options 为空 → 平台 `enabled_for_new_tasks=False` |
| 6 个公共筛选码值 | 远端参数 | 登录态 URL 生成器/接口 | T005、T011 | 公共筛选关闭或仅本地精筛 |
| 多选分隔符 | 参数序列化 | 登录态真实请求 | T005、T013 | 不得猜；对应字段禁用 |
| 薪资/经验/更新/排序 token | URL bands | 登录态真实请求 | T005、T011 | 仅本地精筛 |
| 城市/区镇码表 | 地区选择 | 官网公开字典/登录页 | T005、T010 | 缺码阻断，不降级 |
| 列表真实字段名 | parser | 录制 JSON fixture | T006、T013 | 合成 fixture 标未核实 |
| 详情字段/`data-state` | detail parser | 录制 HTML fixture | T014、T018 | 未知状态归 `invalid_output` |
| 登录/风控 marker | 预检/错误映射 | 登录态页面文本 | T019、T021 | 保守判定，不误封 |
| 外链精确 path | URL 归一 | 官网真实岗位链接 | T013、T034 | 不展示原岗位按钮 |

## 4. 防串参数验收（必须有的测试）

1. **跨平台字段拒绝**：把智通 6 个私有键传给 BOSS/智联 schema，必须 422；把 BOSS `stage` / 智联 `company_nature` 传给智通 schema，必须 422。
2. **注册表遍历**：遍历所有已注册平台，断言每个平台都有自己的 `filter_schema`、`default_cdp_port`、登录空间解析、URL 归一函数；不允许 `else` 回落。
3. **前端完整性**：`Platform` 联合类型覆盖所有注册平台；所有 `Record<Platform, ...>` 映射（独占键、映射表、无限制码、条件快照）必须齐全，漏一个就编译/测试失败。
4. **04 页展示**：用含智通的混合结果断言——平台徽标为「智通」、`welfare_list`/`keyword_tags` 正常展示、`company_property` 显示中文、原岗位链接为智通域名、重复簇标题不再写「双平台」。
5. **黄金对照**：接入智通前后，BOSS/智联的输出、筛选码值、历史轮次、导出 CSV 逐字一致。

## 5. 现有“两家写死”点与改法

| 位置 | 现状 | 改法 |
|---|---|---|
| `webui/src/types.ts` `Platform` | 只有 `boss` / `zhilian` | 加入 `zhitong`，让所有 `Record<Platform,...>` 编译期暴露缺口 |
| `webui/src/parallelFilterMapping.ts` `EXCLUSIVE_KEYS` / `EXCLUSIVE_ALL` | 只有两家 | 加智通 6 私有键 |
| 同文件 `MAPPING` / `FIELD_UNRESTRICTED_CODES` | 只有两家列 | 加智通列，值必须来自智通 schema |
| 同文件 `buildConditionSnapshot` | 只序列化 boss/zhilian | 加智通槽位；旧快照保持原样 |
| `webui/src/views/DiscoveryView.vue` `:platforms` | 写死 `['boss','zhilian']` | 改为注册平台列表 |
| `webui/src/components/JobWorkspace.vue` | 平台 tab、空态、URL 白名单、extra 标签只认两家 | 按平台 schema/参数表接智通 |
| `webui/src/composables/useDiscoveryResults.ts` | 历史轮次 `?:"boss"`、result_run_id、导出缺轨只认两家 | 改为显式平台键，禁止回落 |
| `webui/src/components/ResultHistoryDrawer.vue` | 只有 aggregate/boss/zhilian tab | 加智通 tab 与列表 |
| `webui/src/components/OneClickScreenDialog.vue` | 内部状态只有 boss/zhilian 两个桶 | 改为按 `platforms` 动态建桶 |
| `webui/src/components/BrowserAccountsDialog.vue` | 写死两家 | 从注册表取平台列表 |
| `webui/src/components/ContinuePlatformGuide.vue` | 只有两个按钮 | 按平台动态渲染 |
| `webui/src/listFilter.ts` | 固定 4 组 + “智联不支持福利”全局注释 | 结果页福利规则按平台声明；注释改为按平台说明 |
| `webui/platforms_schema.py` | 只有 BOSS/智联字段表 | 加智通字段表，保留 BOSS/智联不动 |
| `webui/platforms_filters.py` | 跨平台校验只认两家 | 改为通用「平台私有键 → 所属平台」校验 |
