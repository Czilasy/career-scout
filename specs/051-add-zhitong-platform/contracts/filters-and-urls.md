# Contract: 智通筛选 Schema、映射、地区参数与 URL 归一（051）

**实现位置**:
- 平台注册与 schema：`webui/platforms_zhitong.py`（独立树枝模块，模块加载时调用 `_register_zhitong()`，与智联 `platforms_zhilian.py` L249 自注册模式一致）；
- 参数映射与地区查询：`webui/zhitong/filters.py`；
- 前端映射扩展：`webui/src/parallelFilterMapping.ts`、`webui/src/types.ts`。

---

## 1. URL 规则与归一函数 `normalize_zhitong_job_url(raw) -> str`

- **允许 host（FR-020）**：`job5156.com`、`www.job5156.com`、`m.job5156.com` 及合法 `.job5156.com` 子域（`host == "job5156.com" or host.endswith(".job5156.com")`，禁止 `eviljob5156.com` 通过）。scheme 接受 `https`（`http` 统一升级为 `https`），或协议相对 `//host/...`；含 `username`/`password` 或非默认端口拒绝返回 `""`。
- **支持合法相对路径（FR-020）**：输入以 `/` 开头（非 `//`）的合法详情相对路径（如 `/dongguan/job_abc`）时，补 `https://www.job5156.com` 前缀后按同样规则归一。
- **官方详情 URL 生成公式**：`https://www.job5156.com/{url_city_en}/job_{quote(position_key, safe="")}`。
  - `url_city_en` 来自列表行 `urlCityEn` 或 `data/zhitong_city_codes.json` 中该城市码对应的 `url_city_en`；
  - `position_key` 来自 `positionKey`；若 `positionKey` 含特殊字符用 `urllib.parse.quote(positionKey, safe="")` 编码。
- **归一规则**：
  - 先对 `//...` 补 `https:`，对 `/...` 相对路径补 `https://www.job5156.com`；校验 host 在上述白名单且 path 匹配 `^/[^/?#]+/job_[^/?#]+$`；
  - 通过后**统一输出** `https://www.job5156.com/<原首段城市slug>/job_<原job_key>`（host 规范为 `www.job5156.com`，path 中各段保持原编码值不二次解码污染，追踪 query 与 fragment 一律剥离）；
  - 非白名单域名、非 `/.../job_<key>` 路径（如列表页 `/s/result`、公司主页、外链跳转页）一律返回 `""`（使 `store_jobs.upsert_job` 得到 `platform_url_mismatch` 或详情输入校验拒绝）。

## 2. 登录空间与 profile 目录

- `resolve_zhitong_login_space(browser_account, *, boss_profile_dir) -> LoginSpace`：
  - `browser_account`、`boss_profile_dir` 非空，否则 `ValueError`；
  - 返回 `LoginSpace(platform="zhitong", browser_account=browser_account, profile_key=f"zhitong:{browser_account}", cdp_port=ZHITONG_DEFAULT_CDP_PORT)`。
- `derive_zhitong_profile_dir(boss_profile_dir) -> str`：`str(boss_profile_dir).rstrip("/\\") + ".zhitong"`（空输入抛 `ValueError`）。

## 3. 智通 `filter_schema`（`ZHITONG_FILTER_SCHEMA_VERSION = 1`）

固定 12 字段顺序与 `multiple`：

| # | key | label（界面显示） | multiple | options 来源与 value 规范 |
|---|---|---|---|---|
| 1 | `salary` | 薪资范围 | True | 5 档（固定私有 value + 固定 label，见下表 4.1） |
| 2 | `experience` | 经验要求 | True | 6 档（`exp_any`/`exp_lt1`/`exp_1_3`/`exp_3_5`/`exp_5_10`/`exp_10plus`，label 为 `经验不限`/`1年以下`/`1-3年`/`3-5年`/`5-10年`/`10年以上`） |
| 3 | `degree` | 学历 | True | 字典快照 `degree2` 映射为 7 个公共学历档 label（`初中及以下`、`高中`、`中专/中技`、`大专`、`本科`、`硕士`、`博士`，同档合并多个官方 id）；value 为私有稳定码（如 `degree_junior` 等）或官方逗号码（内部唯一即可，见 4.3） |
| 4 | `industry` | 行业 | True | 公共 10 大类 label 各对应一个智通近似 `industryV2` 映射（快照 `industry_map` 提供 10 个 label → 官方 id 列表）；value 用私有稳定码 |
| 5 | `scale` | 公司规模 | True | 6 档 label：`20人以下`、`20-99人`、`100-499人`、`500-999人`、`1000-9999人`、`10000人以上`，各映射 `comScale` id（一个公共档可对应多个官方区间 id 时用私有 value 分组映射）；value 用私有稳定码 |
| 6 | `recruiter_activity` | 招聘者活跃 | False | `recruiter_activity.filter_option_pairs()`（与 BOSS/智联完全同源：label `近一周`/`近一个月`/`近三个月`/`近半年`） |
| 7 | `company_property` | 企业性质 | True | 字典快照 `comType` 各项：`value = str(comType 官方 id)`，`label = 官方中文性质名` |
| 8 | `welfare_tags` | 福利标签 | True | 字典快照福利标签中文名列表：`value = 福利中文名`（与 `taoLabelList` 参数一致），`label = 福利中文名`（label/value 相同亦可，满足 `FilterOption` 非空唯一约束） |
| 9 | `job_category` | 职位类别 | True | 字典快照职位类别（`tagJobs`/`jobNew`）：`value = str(jobCode)`，`label = 官方职类名`（同名职类去重或带上级前缀消歧，确保 `FilterOption.value` 唯一） |
| 10 | `update_in` | 更新时间 | False | options：`("7","7天内")`、`("14","14天内")`、`("30","30天内")`、`("60","60天内")`、`("90","90天内")`（value 为官方 `updateIn` 码，label 以官网快照文案核对） |
| 11 | `urgent_only` | 只看急聘 | False | options：单值 `("1", "只看急聘")`（`platformValues["zhitong"]` 中存 `["1"]` 表示开启，`[]` 表示关闭） |
| 12 | `sort_by` | 排序方式 | False | options：`("0","智能匹配")`、`("8","最新")`、`("6","高薪")`（label 以官网真实文案快照核对；未选时 `sort_by=[]` 按默认 `"0"` 处理） |

- `FilterOption` 强制 `value` 非空字符串、`label` 非空字符串且同字段 `value` 唯一（`platforms_schema.py` L129-160）。**严禁**把空串 `""` 作为 `FilterOption.value`；「不限」不放进 options（前端统一用 `[]` 表示不限，见 `platformFieldValues` L255 遇到 `"不限"` 返回 `[]`）。
- **可用性门槛（FR-033）**：`PlatformFilterSchema(enabled_for_new_tasks=enabled, fields=tuple(fields))` 与 `PlatformRegistry` 均按快照完整性设置 `enabled`：当任一字段 `options` 为空、城市目录 `entries` 为空或快照文件缺失/损坏时，`schema.enabled_for_new_tasks=False` 且 `PlatformRegistry.enabled_for_new_tasks=False`、`availability_reason` 写明「智通字典码表或城市目录快照缺失/不完整」，**绝不伪造凑数选项或展示空选项**。快照齐全时 `enabled=True` 并通过 `check_platform_fixture_integrity`。
- **注册对象精确构造（`PlatformRegistry` 字段见 `platforms_schema.py` L310-319）**：`PlatformRegistry(key="zhitong", display_name="智通直聘", filter_schema=schema, city_catalog=catalog, enabled_for_new_tasks=enabled, availability_reason="" if enabled else ZHITONG_AVAILABILITY_REASON, default_cdp_port=ZHITONG_DEFAULT_CDP_PORT, normalize_job_url_fn=normalize_zhitong_job_url, resolve_login_space_fn=resolve_zhitong_login_space, source_factory=None)`。`PlatformRegistry` 无短标签字段，界面短标签「智通」由前端 `platformLabel("zhitong")` 与 `display_name` 映射提供。

## 4. 前端 `parallelFilterMapping.ts` 的 `MAPPING` 与私有键

### 4.1 `MAPPING` 新增 `zhitong` 列（`boss`/`zhilian` 列一行不动）

`MAPPING[field][platform]` 的 key 是 `UNIFIED_FILTER_SCHEMA` 的**中文 label**，value 是智通 `filter_schema` 对应字段中真实存在的 **option.label** 列表。以下映射表中智通目标 label 必须与第 3 节 schema options 的 label **逐字一致**（编码时写交叉断言测试：遍历 `MAPPING` 所有平台列，断言每个 mappedLabel 都在对应平台 schema option labels 中，`parallelFilterMapping.spec.ts` 同步覆盖三平台）：

- **`salary`**（智通 5 个 option label 固定为 `5K以下`、`5K-10K`、`10K-20K`、`20K-50K`、`50K以上`，对应私有 value `s_0_5000`/`s_5000_10000`/`s_10000_20000`/`s_20000_50000`/`s_50000_inf`）：
  - `"5K 以下"` → `["5K以下"]`
  - `"5K-10K"` → `["5K-10K"]`
  - `"10K-20K"` → `["10K-20K"]`
  - `"20K-50K"` → `["20K-50K"]`
  - `"50K 以上"` → `["50K以上"]`
- **`experience`**（智通 option label 固定为 `经验不限`、`1年以下`、`1-3年`、`3-5年`、`5-10年`、`10年以上`）：
  - `"经验不限"` → `["经验不限"]`（`exp_any`：`to_remote_params` 不生成 `workyearRangeList`）
  - `"1年以下"` → `["1年以下"]`（`exp_lt1`：映射快照 `workyear` token，Phase 0 从官网字典/URL 生成器核实 `1年以下` 对应 token）
  - `"1-3年"` → `["1-3年"]`、`"3-5年"` → `["3-5年"]`、`"5-10年"` → `["5-10年"]`、`"10年以上"` → `["10年以上"]`
- **`degree`**（智通 option label 固定为 7 个公共学历 label）：
  - `"初中及以下"`→`["初中及以下"]`、`"高中"`→`["高中"]`、`"中专/中技"`→`["中专/中技"]`、`"大专"`→`["大专"]`、`"本科"`→`["本科"]`、`"硕士"`→`["硕士"]`、`"博士"`→`["博士"]`。
  - value 规范：智通 `degree` options 的 `value` 直接用**官方 `degree2` id 逗号串或单 id**（如单 id `"12"`，合并档用 `"12,13"`，`to_remote_params` 把所选 option value 按 `,` 展开去重后作为 `degreeList` 值）。这样无需私有码二次查表，且与智联 `value` 风格一致。同理 `scale` 的 option `value` 用官方 `comScale` id 或逗号串，`industry` 的 option `value` 用官方 `industryV2` id 或逗号串；`to_remote_params` 统一把逗号串展开拍平去重。`salary` 与 `experience` 因需外包络/合并，保留结构化私有 value（`s_...` / `exp_...`）由 `to_remote_params` 查表解析。
- **`industry`**（智通 10 个 option label 固定为 10 个公共行业 label，保证 1:1 精确映射且 label 不跨多个统一档导致反投影歧义）：
  - 10 个统一行业 label → `[<同名智通行业 label>]`。
- **`scale`**（智通 6 个 option label 固定为 6 个公共规模 label）：
  - 6 个统一规模 label → `[<同名智通规模 label>]`。
- **`recruiter_activity`**：
  - `"近一周"`→`["近一周"]`、`"近一个月"`→`["近一个月"]`、`"近三个月"`→`["近三个月"]`、`"近半年"`→`["近半年"]`。

### 4.2 前端映射器其他必改点（`parallelFilterMapping.ts`）

为通过 TypeScript `Record<Platform, ...>` 类型检查且逻辑正确，以下位置同步加入 `zhitong`（均用循环或补键，不改 boss/zhilian 值）：
1. `EXCLUSIVE_KEYS`：`zhitong: ["company_property", "welfare_tags", "job_category", "update_in", "urgent_only", "sort_by"]`；
2. `EXCLUSIVE_ALL`：`zhitong` 键对应上述 6 键空数组对象；
3. `FIELD_UNRESTRICTED_CODES`：加 `zhitong: {}`（智通不用 `0`/`-1` 哨兵码表示不限，`[]` 即不限）；
4. `applyUnifiedToPlatforms`、`applyUnifiedFieldToPlatforms`、`computeOverrides`：把 `{boss:..., zhilian:...}` 字面量与 `for (const platform of ["boss", "zhilian"])` 改为按 `PLATFORM_KEYS = ["boss", "zhilian", "zhitong"] as const` 循环构造/遍历；
5. `projectSemanticToUnified` L390 反投影循环加 `"zhitong"`（注意：因智通私有 `welfare_tags` 等不在 `MAPPING` 内，不受影响；公共 label 智通与智联若有重叠 label 仍遵循「唯一命中才反投影」原规则不变）；
6. `buildConditionSnapshot`：`platformValues` 加 `zhitong: normalizePlatformValues("zhitong", final?.zhitong)`，`exclusiveValues` 加 `zhitong: Object.fromEntries(EXCLUSIVE_KEYS.zhitong.map(...))`；
7. `validateConditionSnapshot`：
   - `boss`、`zhilian` 的 `platformValues`/`overrides` 层保持必填（原报错文案不变）；
   - `"zhitong"` 层改为**可选**：当 `platformValues["zhitong"]` 缺失时补 `normalizePlatformValues("zhitong", undefined)`（即 6 私有键空数组），存在但非对象/字段非数组时抛格式错误；`overrides["zhitong"]` 缺失时补 `{}`；`exclusiveValues["zhitong"]` 缺失时 6 私有键各补 `[]`，存在时各键经 `exclusive("zhitong", key)` 规范化；
   - 同时在返回的 `platformValues["zhitong"]` 中合并 `exclusiveValues["zhitong"]` 的 6 个键（若 `platformValues["zhitong"]` 对应键非空数组则保留，否则用 `exclusiveValues` 值——保证只把私有键存在 `exclusiveValues` 的快照恢复后 `platformValues["zhitong"]` 也完整）。

## 5. 类型定义扩展（`webui/src/types.ts`）

- `export type Platform = "boss" | "zhilian" | "zhitong";`（L9）
- `ConditionSnapshotV2`（L478-485）：`platformValues` 增加 `zhitong?: PlatformFilterValues`（兼容旧快照对象反序列化，或写为可选后与 mapper 对齐；建议 `platformValues` 保持 `Record<Platform, PlatformFilterValues>` 类型不变但在 `validateConditionSnapshot` 保证返回值必有 `zhitong`——若 TS 因 `raw` 输入检查报错，类型定义 `platformValues` 中 `zhitong?: PlatformFilterValues` 与现有 `exclusiveValues` 可选写法一致，调用处用 `validated.platformValues[platform] || {}` 读取已兼容可选）。
- `exclusiveValues` 增加 `zhitong?: { company_property?: string[]; welfare_tags?: string[]; job_category?: string[]; update_in?: string[]; urgent_only?: string[]; sort_by?: string[] };`。
- 筛选/结果平台联合类型：`webui/src/discovery.ts` L37 `ResultPlatformFilter = "all" | "boss" | "zhilian" | "zhitong"`，L43 `RoundStatusScope` 同步；`useDiscoveryState.ts`、`useDiscoveryTasks.ts`、`JobWorkspace.vue` 中 `"boss" | "zhilian"` 联合类型替换为 `Platform`（或 `"all" | Platform`）。

## 6. 城市与区/县/镇目录契约（`location_scope.py` 与 `/api/location-districts`）

- **城市解析**：`resolve_platform_city("zhitong", city_name)` 走 `ZhitongCityCatalog`（实现 `PlatformCityCatalog` 接口 `find`/`names`/`entries`），全国 `name="全国"` 对应 `platform_code = ZHITONG_NATIONWIDE_CODE`（非空常量，默认 `"national"` 或快照中的官网全国码）。远端请求 URL 参数中：`city = "" if platform_code == ZHITONG_NATIONWIDE_CODE 或官网全国码 else platform_code`；`areaIdList = area_id`（空则不传或空串，优先非空才带 `areaIdList` 键，`locationList = area_id or city_param`）。
- **区/县/镇查询接口**（前端 `LocationPicker` 用的接口）：
  - 现状：`location_api.py`（`location-options`/`districts` 等路由）调用 `location_catalog.get_districts(city)` / `find_district`（来自 `webui/location_catalog.py`，只认 BOSS 的 `city_codes.json` 与 `zhilian_districts.json`）。编码 Phase 0 用 Grep 核实 `location_api.py` 全部端点与 `webui/src/api/location*` 前端请求参数 `platform` 传递路径。
  - 接入要求：`location_api.py` 在 `platform == "zhitong"` 时从智通快照查询城市与 `districts`（`name`/`code`），返回与现有接口相同形状的结构 `{code, name, ...}`（`code` 为智通区/镇码），**不返回 `businesses`** 或返回空数组（智通不做商圈）；`boss`/`zhilian` 分支与返回结构 0 改动。若现有 `location_api.py` 已按 `get_platform(platform)` 派发则只需智通目录提供对应方法并在私有适配处转换形状，不写死平台私有字段进 BOSS 目录文件（`location_catalog.py` 只在通用派发处薄挂载或走 `platforms_checks` 查表，不改动 BOSS/智联城市码文件）。
- **`location_scope.py`**：
  - `_KNOWN_PLATFORMS` 改为 `("boss", "zhilian", "zhitong")`（或直接 `tuple(KNOWN_PLATFORM_KEYS)`）；
  - `normalize_locations`：`if platform in ("zhilian", "zhitong") and business_code:` 拒绝商圈（智联报错文案保持原样，智通报「智通直聘不支持商圈/镇外商业区条件，请选择区/县/镇」之类明确文案——注意智联原报错文案不改）；
  - 当 `platform == "zhitong"` 时，`city_entry` 与 `district` 校验改用智通城市/区镇快照查找（惰性 import `webui/zhitong/filters.py` 中对应的智通目录查询函数；禁止调用 BOSS 的 `location_catalog.find_district` 去 BOSS 区码表找智通镇名）。生成的 `location` dict 字段仍为 `{"city_name", "district_name", "city_code", "district_code", "business_name": None, "business_code": None, "label": "城市·区镇"}`，供 `expand_location_combinations` 原样组装 `combo`（`pipeline_exec_search.py` L221 `combo.get("location")` 由此传给 `build_zhitong_plan_item`）。

## 7. 独占与非法筛选校验验收矩阵

| 输入 | 平台 | 预期 |
|---|---|---|
| `{"stage": [...]}` | `zhitong` | `validate_filter_values` 抛 `ValueError`，HTTP 层映射 422 `filter_validation_failed` |
| `{"company_nature": [...]}` | `zhitong` | 同上拒绝 |
| `{"company_property": [...], "update_in": ["7"]}` | `boss` / `zhilian` | 拒绝（对方 schema 无此键） |
| `{"update_in": ["7", "14"]}`（多值） | `zhitong` | 拒绝（`multiple=False`） |
| `{"sort_by": ["999"]}` | `zhitong` | 拒绝（非 schema option value） |
| `{"recruiter_activity": [...]}` | `zhitong` | 合法（纯本地，不进 `to_remote_params`） |
