# Data Model: 054 猎聘平台接入

**Date**: 2027-01-02 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

> 平台事实均已于 2027-01-02 登录态真机核实，脱敏证据见 `tests/fixtures/liepin/`；未纳入首版的能力在对应条目注明。

## 1. 平台注册项（LiepinRegistration）

| 字段 | 类型 | 说明 | 校验 |
|---|---|---|---|
| key | string | 固定 `liepin` | 必填、唯一、不可变 |
| display_name | string | 「猎聘」 | 必填 |
| short_label | string | 「猎聘」 | 必填 |
| domains | list[string] | `liepin.com` 官方域名（外链白名单见 `contracts/platform-parameters.md`） | 外链只放行官方域名 |
| profile_suffix | string | `.liepin` | 与默认端口 9226 绑定 |
| default_cdp_port | int | `9226` | 与现有四平台不冲突 |
| filter_schema | FilterSchema | 公共 5 类 + `recruiter_activity` 占位 + 私有 2 字段（`finance_stage`、`publish_time`） | 选项非空、来源可追溯；`exclusive_keys == {"finance_stage","publish_time"}` |
| city_catalog | CityCatalog | 全国 `410` + 370 城市级选项 + 13 热门城市 | 不含区县；至少一个城市 |
| url_normalizer | callable | `/job/19<jobId>.shtml` 与 `/a/<jobId>.shtml` 归一 | 只接受官方域名 |
| source_factory | callable | `LiepinCdpSource` 工厂 | 实现 JobSource |

## 2. 筛选 schema

### FilterOption

| 字段 | 类型 | 说明 |
|---|---|---|
| code | string | 官方码值 |
| label | string | 官方标签 |
| group | string? | 行业等分组 |

### FilterSchema

| 字段 | 类型 | 说明 |
|---|---|---|
| salary | list[FilterOption] | 官方 `salaries` 7 项：`0$3`…`60$999`；首版可用于本地硬筛，**不下发 `salaryCode`**（实测未收窄） |
| experience | list[FilterOption] | 官方 `workExperiences` 7 项：`1`、`2`、`0$1`、`1$3`、`3$5`、`5$10`、`10$999`，映射 `workYearCode` |
| degree | list[FilterOption] | 官方 `educations` 7 项：`010` 博士…`090` 初中及以下，映射 `eduLevel` |
| industry | list[FilterOption] | 官方 `industries` 15 大类 + 125 叶子码（每类 1 个「不限」+ 子项），映射 `industry`（仅叶子码） |
| scale | list[FilterOption] | 官方 `compScales` 8 项：`010` 1-49人…`080` 10000人以上，映射 `compScale` |
| recruiter_activity | 占位字段 | 未提供取值，按未知处理且不拦截 |
| finance_stage（私有） | list[FilterOption] | 官方 `financeStages` 9 项：`01` 天使轮…`99` 其他，映射 `compStage` |
| publish_time（私有） | list[FilterOption] | 官方 `pubTimes` 5 项：`1` 一天以内、`3` 三天以内、`7` 一周以内、`30` 一个月以内（空码「不限」不作为筛选值），映射 `pubTime` |

约束：所有选项来自 `data/liepin_filter_options.json`（由 `tests/fixtures/liepin/cond_init.json` 生成）；快照缺失或关键选项为空时平台 `enabled_for_new_tasks=false`。`company_nature`/`jobKind` 首版不进入 schema。

## 3. 城市目录

### CityNode

| 字段 | 类型 | 说明 |
|---|---|---|
| code | string | 官方城市码（如 `050020` 广州） |
| name | string | 官方城市名 |
| province_code / province_name | string | 所属省级代码/名称 |
| level | enum | country / city（不存 district） |

- 全国：`410`（不作为城市入列表）。
- 城市级：370 个选项：4 个直辖市（`010` 北京、`020` 上海、`030` 天津、`040` 重庆）+ 366 个地级/县级市条目；香港/澳门/台湾为省级条目、无下级城市，不强行生成城市项。
- `hotCities` 14 项（含全国）中 13 个非全国城市均在 370 城市中；数据源为官方 `get-all-dq`，见 `tests/fixtures/liepin/city_codes.json`。

## 4. 计划项（LiepinPlanItem）

| 字段 | 类型 | 说明 |
|---|---|---|
| keyword | string | 用户关键词（`key`） |
| city_code | string | 城市码或全国 `410`（请求同时写入 `dq` 与 `city`） |
| city_name | string | 展示名 |
| start_page | int | 用户页码，≥1；远端 `currentPage = start_page - 1`（0 基） |
| end_page | int | ≥start_page；上限由查询响应的 `pagination.totalPage` 决定，不得请求越界页 |
| remote_params | dict | 官方参数快照（`workYearCode`/`eduLevel`/`industry`/`compScale`/`compStage`/`pubTime` 等；`salaryCode` 首版留空） |
| filter_snapshot | dict | 公共 + 私有筛选原值，用于复现与去重 |
| pass_through | dict | 查询响应的 `passThroughData`（`ckId/skId/fkId/sfrom/scene`），用于后续页 |
| input_hash | string | 稳定 SHA-256（keyword+city+params+pages） |

## 5. 岗位行（LiepinJobRow）

| 字段 | 类型 | 说明（实测映射） |
|---|---|---|
| platform | string | `liepin` |
| platform_job_id | string | `job.jobId` |
| title | string | `job.title` |
| company | string | `comp.compName` |
| salary_text | string | `job.salary` |
| area | string | `job.dq` |
| experience | string | `job.requireWorkYears` |
| degree | string | `job.requireEduLevel` |
| company_size | string? | `comp.compScale` |
| company_stage | string? | `comp.compStage` |
| company_industry | string? | `comp.compIndustry` |
| company_nature | string? | `comp.compNature`（列表恒为 null） |
| recruiter_name / recruiter_title | string? | `recruiter.recruiterName/recruiterTitle`（入库按现有模型脱敏/映射，不写联系方式） |
| refresh_time | string? | `job.refreshTime`（`yyyyMMddHHmmss`） |
| labels / tags | list | `job.labels` |
| top_job / adv_view_flag | bool | `job.topJob` / `job.advViewFlag`（保留并计数，不凭猜测剔除） |
| job_kind | string | `job.jobKind`（`1` 猎头、`2` 企业） |
| jd | string | 详情页 `.job-intro-container [data-selector="job-intro-content"]` 正文；为空如实记「详情缺失」，不伪造 |
| url | string | `jobKind=2`→`https://www.liepin.com/job/19<jobId>.shtml`；`jobKind=1`→`https://www.liepin.com/a/<jobId>.shtml` |
| extra | dict | 其余原始字段（`g`/`j`/`dataPromId`、`compId`、`link`、详情 JSON-LD 等白名单标准键） |

校验：`platform_job_id` 必填且稳定；结构或关键字段缺失返回 `invalid_output`；非官方域名 URL 拒绝；`compNature` 为 null 不补造。

## 6. 结果契约（SourceOutcome）

沿用现有 `SourceOutcome`：
- `status`: success / empty / partial / failed / verification_required / paused
- `empty_evidence`: 空列表时的合法证据（关键词、城市、页码、响应摘要）
- `counts`: 抓取数、入库数、异常/重复/剔除计数
- `reason`: 平台上限、登录失效、验证拦截、风控、结构异常、网络失败等

## 7. 快照

### liepin_city_codes.json（由 `tests/fixtures/liepin/city_codes.json` 生成）

```json
{
  "version": 1,
  "source": "api-dok.liepin.com/api/com.liepin.bd.p.v4.get-all-dq?part=part_1,country,province&sc=0&from=component",
  "verified_at": "2027-01-02",
  "nationwide": {"code": "410", "name": "全国"},
  "hot_cities": [{"code": "010", "name": "北京"}],
  "cities": [{"code": "010", "name": "北京", "province_code": "010", "province_name": "北京"}],
  "total": 370
}
```

### liepin_filter_options.json（由 `tests/fixtures/liepin/cond_init.json` 生成）

```json
{
  "version": 1,
  "source": "liepin pc-search-job-cond-init",
  "verified_at": "2027-01-02",
  "salary": [{"code": "5$10", "label": "5K-10k"}],
  "work_experience": [{"code": "3$5", "label": "3-5年"}],
  "education": [{"code": "040", "label": "本科"}],
  "company_scale": [{"code": "030", "label": "100-499人"}],
  "company_nature": [{"code": "030", "label": "私营·民营企业"}],
  "finance_stage": [{"code": "02", "label": "A轮"}],
  "publish_time": [{"code": "1", "label": "一天以内"}],
  "industry": [{"code": "H0009", "label": "人工智能", "group": "AI/互联网/IT"}]
}
```

注：`company_nature` 可保留快照字典但不进入首版筛选 schema；`publish_time` 不存空码「不限」；行业只存叶子码及大类分组（`不限` 不作为可选项）。

## 8. 迁移 43

- 目标表：`flows.selection`、`flow_tracks.platform`
- 变更：CHECK 允许值追加 `liepin`
- 方式：表重建 + 数据复制 + 索引/外键重建（复用 `rebuild_flow_tables(conn)` 约定）
- 前置：一致性备份（`migration_backup.should_backup_before_migration(42)` 必须为真）、存量行预检、迁移后行数与约束核对
- 薄壳：`webui/store_migrations_v11.py` 仅调用 `run_platform_migration(43, conn)`；树枝缺失不写版本号
- 回滚：迁移前备份可恢复；不修改历史迁移文件

## 9. 去重对手

| 当前平台 | 对手平台 |
|---|---|
| boss | zhilian（现状不变） |
| zhilian | boss（现状不变） |
| zhitong | boss, zhilian（现状不变） |
| qiancheng | boss, zhilian, zhitong（现状不变） |
| liepin | boss, zhilian, zhitong, qiancheng |

约束：每个已知平台必须有对手配置；缺配置测试失败；禁止静默空对手。

## 10. 状态流转

```text
idle → preflight → list(page 1..N) → detail(JD) → done
                   ↘ verification_required / login_required（登录墙/验证码/风控）
                   ↘ failed（结构异常/网络失败/反调试空白页）
                   ↘ paused（用户暂停，保留断点）
```

- 分页：`currentPage` 0 基，`pageSize=40`，以 `pagination.totalPage` 限制；越界 `currentPage` 返回异常全量，必须禁止请求。`hasNext` 恒 false 不可使用。
- 断点：已成功页、当前页、已入库 jobId 集合、最近 `passThroughData`；恢复时跳过已完成页，按现有规则续跑。

## 11. 登录空间与凭据边界

- 独立浏览器账号与独立 profile（后缀 `.liepin`，默认端口 9226）。
- 登录由用户本人在专用窗口完成；实施方与代码不读取、不保存、不回显账号密码或 Cookie。
- 登录态失效/登录墙：整轨停工并提示用户重新登录，不自动换号、不重试风暴。

## 12. 详情读取契约

- `fetch_detail(job_id)` / `fetch_details_batch(job_ids)`：通过独立后台标签直接以详情 URL 新建读取 JD，读完关闭。
- 当前岗位字段作用域：`.job-apply-container .job-title/.salary/.job-properties`；JD：`.job-intro-container [data-selector="job-intro-content"]`；另可用 schema.org `JobPosting` JSON-LD 兜底；禁止使用页面底部推荐区的 `.job-detail-box`/`.job-salary` 等选择器。
- 遇登录墙/验证码/风控/结构异常：按现有信号处理，不伪造 JD；超时/空正文如实记为详情缺失。
- 不向详情页提交任何写操作（不投递、不收藏、不联系招聘者）。
