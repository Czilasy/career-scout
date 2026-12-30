# Phase 1 Data Model: 接入第三平台智通直聘（051）

本文件定义智通岗位字段映射、`plan_item` 结构、筛选配置与快照、字典/城市快照 JSON 以及 SQLite 041 迁移模型。所有映射只作用于 `zhitong` 树枝；BOSS/智联既有数据结构与快照值不变。

---

## 1. 岗位实体（内存 job dict 与 `jobs` 表持久化）

### 1.1 列表 JSON 行（`posData.posItems[i]`）→ 统一岗位 job dict

`ZhitongCdpSource.fetch_list` 产出的每条 `jobs` 元素（满足 `store_jobs.upsert_job` 参数及编排层 `platform_job_id`/`canonical_url`/`extra` 读取）：

| job dict 键 | 来源（列表 JSON） | 规则 / 兜底 |
|---|---|---|
| `platform` | 常量 `"zhitong"` | 固定 |
| `platform_job_id` | `positionKey` | 去空白非空字符串；缺失/空则跳过该条并计入 `quality_counts.invalid_row_skipped` |
| `job_id` | `positionKey` | 与 `platform_job_id` 同值（兼容轮询/批处理键习惯） |
| `canonical_url` | 由 `urlCityEn` + `positionKey` 构造并归一 | `https://www.job5156.com/{urlCityEn}/job_{quote(positionKey, safe='')}`；经 `normalize_zhitong_job_url` 校验非空 |
| `source_url` | 同 `canonical_url` | 干净无 query/hash 链接 |
| `title` | `posName` | 字符串，原样保留（去首尾空白） |
| `company` | `comName` | 公司全称（跨平台去重主依据）；为空时取 `comShortName` |
| `salary` | `salaryStr` | 登录态下原文（如 `"8-13K·13薪"`、`"面议"`）；为空保留 `""`（若整页响应判定未登录，在更早阶段报 `not_logged_in`，不落到单条） |
| `location` | `workLocationStr` | 为空时由 `cityName` + `-` + `townName` 拼接（有则拼） |
| `experience` | `reqWorkYearStr` | 原文，如 `"1-3年"`、`"经验不限"` |
| `degree` | `reqDegreeStr` | 原文，如 `"大专"`、`"本科"` |
| `extra` | 见下方 1.2 表 | dict，列表与详情合并后的标准键集合 |

### 1.2 `extra` 标准键（列表产出与详情合并共用键名）

| `extra` 键 | 列表 JSON 来源 | 详情 `#pcDetail` / DOM 来源 | 说明 |
|---|---|---|---|
| `numeric_id` | `posId`（转字符串） | `data-posid`（若有） | 数字内部 ID，仅存档不替代 `positionKey` |
| `company_short_name` | `comShortName` | — | 企业简称 |
| `company_scale` | `employeeNumberStr` | 列表已有值优先（详情若有对应规模字段再补缺） | 企业规模展示文本，供 `scale` 本地/AI 精筛读取 |
| `company_property` | `comPropertyStr` | 列表已有值优先 | 公司性质文本（如 `"民营"`、`"上市公司"`）。**键名固定 `company_property`，禁用智联专属键 `company_nature`** |
| `company_industry` | `comIndustryStr` | `data-comindustry`（非空则更新/补缺） | **公司行业**（`posTypeFirstStr` 是职类不是行业，严禁混用） |
| `welfare_list` | `complexLabelList`（福利字符串数组） | 详情若有福利字段非空则补充，否则保留列表福利数组 | 福利数组（FR-022 标准键） |
| `keyword_tags` | 列表实测关键词标签字段（若有） | `ul.keyword-tags li` 文本数组 | **关键词标签列表**（FR-022 指定键名，与福利 `welfare_list` 分开） |
| `job_category_path` | `posTypeFirstStr`、`posTypeSecondStr` | — | 职位类别路径，供词根过滤与展示 |
| `recruiter_activity_text` | `activeLabel`（如 `"当前在线"`） | `data-activelabel` | 活跃标签原文；详情 `detail` dict 顶层也放同名键供 `normalize_detail_activity` 读取 |
| `recruiter_activity.FIELD_KEY`（引用常量，不写死字符串） | 列表阶段由 `normalize_activity(activeLabel)` 预计算 | 由编排层 `normalize_detail_activity("zhitong", detail)` 覆盖更新 | 结构化活跃事实，供活跃筛选直接读取 |
| `refresh_time_text` | `freDateStr` | `data-fredatestr` | **刷新时间原文**（FR-022 指定键名），仅展示/留存，**不当发布日期或招聘者活跃时间** |
| `city_name` / `town_name` | `cityName` / `townName` | `data-cityname` / `data-townname` | 城市/镇区原文 |
| `url_city_en` | `urlCityEn` | URL path 首段 | 详情 URL 构造段 |
| `city_code` | 城市码映射查得 | `data-citycode` | 智通内部城市码 |

**`detail` dict 标准顶层键（FR-022，`fetch_detail`/`fetch_details_batch` 的 `SourceOutcome.detail` 必须完整包含）**：
`platform`（恒为 `"zhitong"`）、`platform_job_id`（`positionKey`）、`title`、`company`、`salary`、`location`、`experience`、`degree`、`jd`、`canonical_url`、`source_url`，以及 `recruiter_activity_text` 和合并后的 `extra`。其中 `title`/`company`/`salary`/`location`/`experience`/`degree` 优先取详情 `data-*`/推导值非空者，否则回落列表原值；`canonical_url` 与 `source_url` 均为归一后的干净官方详情 URL。

**合并原则（`fetch_detail` 与 `fetch_details_batch` 内由智通私有函数执行）**：
- 顶层 `title`/`company`/`location`/`experience`/`degree`：以列表非空值为主，原值为空时用详情非空值补齐；`jd` 只取详情 `pre.pos-desc`（正常招聘态）非空正文。
- `extra`：`{**list_extra, **{k: v for k, v in detail_extra.items() if v not in (None, "", [])}}` 浅合并（非空详情值优先补齐/更新动态项如 `company_industry`/`welfare_list`/`recruiter_activity_text`），再由编排层把 `recruiter_activity` 事实键写入。
- 下架（`not_found`）与结构异常（`invalid_output`）岗位**不产出详情 JD**，`pipeline_exec_details` 按既有单项失败/下架口径记 `jd_failed_code`/`jd_failed_reason` 并过滤不入有效结果（`source_not_found` 不进 `hard_stop` 墙码，不触发换号）。

---

## 2. `plan_item` 模型（智通私有白名单）

由 `webui/zhitong/input_adapter.py` `build_plan_item` 构造，供 `ZhitongCdpSource.fetch_list` 与轮询子范围 `apply_resume_fields`/`compute_input_hash` 使用：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `platform` | str | 是 | 恒为 `"zhitong"` |
| `keyword` | str | 是 | 非空去空白关键词 |
| `city` | dict | 是 | 城市快照：`{"name": 城市规范名, "label": 展示标签, "platform_code": 城市码非空串, "mapping_version": 1}`（全国用非空 `platform_code` 哨兵，见 R15） |
| `route_city_code` | str | 是 | 路由/导航城市码（通常等于 `city["platform_code"]`；区/镇组合时保留上级城市码，供浏览器导航城市定位） |
| `area_id` | str | 是（可空串） | 当前组合的区/县/镇码（`location["district_code"]` 非空时取其值；纯城市/全国搜索为 `""`） |
| `district_name` | str | 是（可空串） | 当前区/县/镇展示名（无则 `""`，仅用于断点键/日志摘要） |
| `combo_key` | str | 是 | 组合键（来自编排层 `combo_key`，如 `"关键词|城市·区"`） |
| `target_pages` | int | 是 | `>=1` 目标页数（子范围轮询可改小，改后须重算 `input_hash`） |
| `start_page` | int | 是 | `>=1` 起始 `pn`（`apply_resume_fields` 更新此字段） |
| `page_size` | int | 是 | 恒为 `20` |
| `input_hash` | str | 是 | 64 位 sha256 hex（算法见下） |
| `list_output_path` | str \| None | 否 | 产物路径透传（智通不落 HTML 混拼文件；可用于 JSON 诊断快照路径） |
| `existing_jobs` | list[dict] | 否 | 轮询/断点接力已抓岗位（`build_plan_item` 由 `existing_jobs` 写入，用于跨子范围 `positionKey` 去重） |

**`input_hash` 计算**（`compute_zhitong_plan_hash(plan_item, target_pages)`，对齐智联 hash 语义）：
```text
payload = {
  "platform": "zhitong",
  "keyword": <strip 后 keyword>,
  "city": city 快照 dict,
  "route_city_code": str(route_city_code),
  "area_id": str(area_id),
  "target_pages": int(target_pages),
}
input_hash = sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
```
- `start_page`、`existing_jobs`、`list_output_path` **不参与** `input_hash`，保证断点续跑与轮询改 `start_page` 时范围身份不变（`account_round_robin.py` 切子范围后用 `compute_input_hash(sub_plan, sub_target_pages)` 重算）。
- **禁入键（`_FORBIDDEN_PLAN_KEYS`）**：`source_filters`、`filters`、`screening_fields`、`stage`、`company_nature`、以及所有不在上述白名单内的未知键。出现任一禁入键或未知键 → 校验失败，`fetch_list` 返回 `failed_code="source_invalid_output"`（若 `input_hash` 不匹配则 `"source_input_drift"`）。

---

## 3. 远端列表请求参数模型（`zhitong/filters.py` `to_remote_params(values)`）

输入：智通扁平筛选值 `values: dict[str, list[str]]`（值为 `filter_schema` 的 `option.value` 集合）。输出：传给 `/s/result` 的查询参数字典（全部字符串值，键严格属于白名单 `REMOTE_PARAM_KEYS`）。

- **基础参数（始终存在，不由筛选控制）**：`keyword`、`searchKeywordFrom="1"`、`dataVersion=""`、`pn`、`pageSize="20"`、`city`、`areaIdList`、`locationList`。
- **筛选参数（仅在有对应非空选择时添加）**：

| 筛选键 | `/s/result` 参数 | 生成规则 |
|---|---|---|
| `salary` | `salary` / `maxSalary` | 由所选档位值解析出 `(lo, hi)` 区间集合取外包络 `[min_lo, max_hi]`（开口上限记 `None`）。`min_lo > 0` 时写 `salary=str(min_lo)`，否则省略；`max_hi is not None` 时写 `maxSalary=str(max_hi)`，开口时省略。多档不连续产生的中间空洞由本地/AI 精筛把关。单位均为元（如 5K以下 → 仅 `maxSalary=5000`；5-10K → `salary=5000&maxSalary=10000`；50K以上 → 仅 `salary=50000`） |
| `experience` | `workyearRangeList` | 按字典快照把所选经验档位映射为官方区间 token（如 `1_3` 等），合并为不重叠有序区间或逗号分隔值（多区间序列化格式以 Phase 0 官网实测为准）；「经验不限」不发 `workyearRangeList` |
| `degree` | `degreeList` | 所选 `degree` option 对应的 `degree2` 字典 id 列表序列化 |
| `scale` | `employeeNumberList` | 所选 `scale` option 对应的 `comScale` 字典 id 列表序列化 |
| `industry` | `industryList` | 所选 `industry` option 对应的 `industryV2` 近似行业 id（公共 10 大类到智通细分树为粗筛近似，最终由本地/AI 按 `company_industry` 精筛） |
| `company_property` | `comPropertyList` | 所选值映射的 `comType` 字典 id 列表序列化 |
| `welfare_tags` | `taoLabelList` | 福利中文名列表（来自字典快照中文 label），序列化 |
| `job_category` | `posTypeList` | 所选职类的 `jobCode` 列表序列化 |
| `update_in` | `updateIn` | 单选（或取首值），官方枚举码 `7` / `14` / `30` / `60` / `90`；不在枚举内拒绝/忽略并报输入校验失败（校验阶段拦截） |
| `urgent_only` | `urgentFlag` | 选中急招时固定 `"1"`，未选不传 |
| `sort_by` | `sortBy` | 单选：`"0"`（默认，可不传或传 `"0"`，统一传选中码）/ `"8"`（最新）/ `"6"`（高薪） |
| `recruiter_activity` | **无（纯本地）** | 绝不映射远端参数，只由本地活跃过滤执行 |

- `REMOTE_PARAM_KEYS` 白名单仅含上表 `/s/result` 参数名；`to_remote_params` 输出自检只允许白名单键，杜绝参数注入。

---

## 4. 平台筛选 Schema 与条件快照结构

### 4.1 `PlatformFilterSchema`（`platforms_zhitong.py` 构建，12 字段固定顺序）

1. 公共 6 键：`salary`、`experience`、`degree`、`industry`、`scale`、`recruiter_activity`；
2. 智通私有 6 键（固定顺序）：`company_property`、`welfare_tags`、`job_category`、`update_in`、`urgent_only`、`sort_by`。

每个 `FilterField` 的 `multiple`：
- `multiple=True`：`salary`、`experience`、`degree`、`industry`、`scale`、`company_property`、`welfare_tags`、`job_category`（多选取并集/外包络）；
- `multiple=False`（单选）：`recruiter_activity`（与现有 BOSS/智联一致）、`update_in`、`urgent_only`（布尔开关型单选）、`sort_by`（排序单选）。
- `validate_filter_values("zhitong", values)` 复用现有 `platforms_filters.py`：未知字段（含 `stage`、`company_nature`）或非法 option `value` 直接返回 `(False, ...)`，包装为 `ValueError`/`filter_validation_failed`。

### 4.2 `ConditionSnapshotV2`（前端内存与 `search_packages` 存库）

```jsonc
{
  "snapshotVersion": 2,
  "mappingVersion": "b096-v2-2026-09-27",
  "unifiedValues": {
    "salary": [], "experience": [], "degree": [], "industry": [], "scale": [], "recruiter_activity": []
  },
  "platformValues": {
    "boss": { /* BOSS 原字段 */ },
    "zhilian": { /* 智联原字段 */ },
    "zhitong": {
      "salary": [], "experience": [], "degree": [], "industry": [], "scale": [], "recruiter_activity": [],
      "company_property": [], "welfare_tags": [], "job_category": [], "update_in": [], "urgent_only": [], "sort_by": []
    }
  },
  "overrides": { "boss": {}, "zhilian": {}, "zhitong": {} },
  "exclusiveValues": {
    "boss": { "stage": [] },
    "zhilian": { "company_nature": [] },
    "zhitong": {
      "company_property": [], "welfare_tags": [], "job_category": [],
      "update_in": [], "urgent_only": [], "sort_by": []
    }
  }
}
```

- **后端 `search_packages.py` 归一化**：
  - 输入 `platformValues`/`overrides`/`exclusiveValues` 的平台键集合允许为 `{"boss","zhilian"}`（旧两平台）或 `{"boss","zhilian","zhitong"}`（新三平台），其他组合拒绝；
  - 对旧两平台输入，输出仍只含 `boss`/`zhilian` 键（不注入 `zhitong`），保证已存快照反序列化文本与语义不变；
  - 对含 `zhitong` 的输入，`platformValues.zhitong` 规范化公共 6 键 + 私有 6 键数组，`exclusiveValues.zhitong` 规范 6 私有键，`overrides.zhitong` 只保留公共可覆盖键（6 私有键不进 `overrides`）。
- **前端 `validateConditionSnapshot` / 快照恢复合并函数**：
  - 读取旧两平台快照时允许缺 `zhitong` 层，在返回给内存应用的副本中补默认空 `zhitong`（`platformValues.zhitong`、`exclusiveValues.zhitong` 空数组），不抛「缺少 platformValues.zhitong」错误；
  - `boss` 与 `zhilian` 层仍按原逻辑严格必填；恢复时 `applyUnifiedToPlatforms` 与私有层合并保证 BOSS/智联值逐字一致。

---

## 5. 静态快照 JSON 结构

### 5.1 `data/zhitong_city_codes.json`（`mapping_version: 1`）

```json
{
  "mapping_version": 1,
  "nationwide_code": "<官网全国码或非空哨兵 NATIONAL>",
  "cities": [
    {
      "code": "<官网城市码字符串，非空唯一>",
      "name": "东莞",
      "label": "东莞",
      "url_city_en": "dongguan",
      "districts": [
        {"code": "<区/县/镇官方码字符串>", "name": "凤岗镇", "kind": "town"}
      ]
    }
  ]
}
```
- `url_city_en`：构造 `https://www.job5156.com/{url_city_en}/job_...` 的官方英文城市段；缺失 `url_city_en` 的城市不允许静默拼 URL，详情 URL 用列表行自带 `urlCityEn` 优先生成。
- `districts`：按平台官方事实包含区/县/镇（不做商圈 `business`；直筒子市下辖镇直接作为可选 `districts` 项，`kind="town"`）。编码时校验同一城市内 `code` 唯一、非空，城市间 `code` 唯一（满足 `PlatformCityCatalog` 唯一性约束）。

### 5.2 `data/zhitong_filter_options.json`（`filter_schema_version: 1`）

```json
{
  "filter_schema_version": 1,
  "dictionaries": {
    "degree2": [{"value": "<id>", "label": "<学历名>"}],
    "comType": [{"value": "<id>", "label": "<企业性质名>"}],
    "comScale": [{"value": "<id>", "label": "<规模名>"}],
    "industryV2": [{"value": "<id>", "label": "<行业名>"}],
    "jobNew": [{"value": "<jobCode>", "label": "<职类名>", "parent": "<父码或空>"}]
  },
  "url_bands": {
    "salary": [{"value": "<私有稳定码>", "label": "5K以下", "lo": 0, "hi": 5000}],
    "experience": [{"value": "<私有稳定码>", "label": "1-3年", "tokens": ["1_3"]}],
    "update_in": [{"value": "7", "label": "7天内"}],
    "sort_by": [{"value": "8", "label": "最新优先"}]
  }
}
```
- 结构在 Phase 0 依据官网字典接口真实返回字段提取后冻结（上面字段名表示意映射，实施时一次性固定进快照生成脚本与测试 fixture，之后运行时只读本 JSON，不在每次任务里联网拉字典）。
- 字典快照读取函数带进程内 `lru_cache` 且允许测试注入临时路径；文件缺失/损坏时 `platforms_zhitong` 构建空 options，使 `enabled_for_new_tasks=False` 并给出可读 `availability_reason`（`platforms_checks.check_platform_fixture_integrity` 能捕获空 options 与空城市目录）。

---

## 6. SQLite Schema 变更（Migration 041）与不变量

### 6.1 变更范围

| 表 | 变更前（v38 建立至今） | 变更后（041） |
|---|---|---|
| `flows` | `selection TEXT NOT NULL CHECK (selection IN ('all', 'boss', 'zhilian'))` | `selection TEXT NOT NULL CHECK (selection IN ('all', 'boss', 'zhilian', 'zhitong'))` |
| `flow_tracks` | `platform TEXT NOT NULL CHECK (platform IN ('boss', 'zhilian'))` | `platform TEXT NOT NULL CHECK (platform IN ('boss', 'zhilian', 'zhitong'))` |

- **列、约束、外键、索引全保留**：
  - `flows`：`id` PK、`profile_id` FK→`candidate_profiles(id) ON DELETE CASCADE`、`start_key`、`created_at`、`updated_at`，及原 `idx_flows_profile_start_key`（部分唯一索引）、`idx_flows_profile_updated` 等 `sqlite_master` 中全部非 autoindex 索引；
  - `flow_tracks`：`id` PK、`UNIQUE (flow_id, platform)`、4 个外键（`flow_id`→`flows(id) ON DELETE CASCADE`，`scrape_run_id`→`search_runs(id) ON DELETE SET NULL`，`screen_run_id`→`screening_runs(id) ON DELETE SET NULL`，`result_run_id`→`screening_runs(id) ON DELETE SET NULL`）、全部默认值与原非 autoindex 索引。
- **无变更的表**：`jobs`（`platform` 列无 CHECK，天然接受 `'zhitong'`）、`screening_runs` / `search_runs` / 反馈与结果表（已核实无 platform CHECK；实施 Phase 0 再跑一次 `SELECT name, sql FROM sqlite_master WHERE sql LIKE '%CHECK%zhilian%'` 确认没有遗漏 CHECK 约束，若发现额外 CHECK 一并纳入 041 重建清单并在 plan 白名单内登记）。

### 6.2 迁移与升级前备份不变量

1. 从 `1 <= source_version < 41` 的真实库升级前，`_bootstrap_migration_backup` 已生成 SHA-256 + `quick_check` 通过的一致性 `.sqlite` 备份与 manifest（存于 gitignored `.career-scout/backups/`），备份失败则中止启动且不写源库（FR-047）。
2. **历史迁移文件零改动**：`store_migrations_v7.py` 的历史建表函数 `_flow_migration_statements()` **不修改**；041 新表 DDL 完整写在 `zhitong_migration.py` 中（自带含 `'zhitong'` 的 CHECK 与原全部列、UNIQUE、FK 子句）。
3. **迁移前存量预检**：041 执行前在同一事务内预检 `flows.selection` 与 `flow_tracks.platform` 存量值均在旧合法集合内且外键有效，发现非法存量行立即抛错回滚中止迁移，不改原表。
4. 041 迁移幂等：检查 `flows` 与 `flow_tracks` 在 `sqlite_master` 中的建表 SQL 是否已含 `'zhitong'`——两者都已含则幂等收尾（只补 `schema_migrations` version=41 记录），v40 旧 CHECK 库执行一次表重建；重开库再跑 `_migrate` 不会二次重建或丢行。
3. 迁移前后 `flows` 与 `flow_tracks` 中所有 `boss`/`zhilian`/`all` 行的 `SELECT *` 内容逐行完全一致；`PRAGMA foreign_key_check` 返回 0 行；迁移后新插入 `zhitong` Flow 与 Track 成功，插入未知平台（如 `'foo'`）被 CHECK 拒绝。
4. 冻结旧 schema 的测试夹具（patch 掉中间某些迁移）遵循 `store_migrations_v1.py` L97-152 的 `latest >= 40` 守卫，不被 041 强推而报错。
