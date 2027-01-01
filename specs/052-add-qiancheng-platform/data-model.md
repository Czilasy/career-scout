# Data Model: 052 前程无忧平台接入

**Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

## 1. 平台注册项（QianchengRegistration）

| 字段 | 类型 | 说明 | 校验 |
|---|---|---|---|
| key | string | 固定 `qiancheng` | 必填、唯一、不可变 |
| display_name | string | 「前程无忧」 | 必填 |
| short_label | string | 「前程」 | 2 字 |
| domains | list[string] | `51job.com` 官方域名 | 外链只放行 |
| profile_suffix | string | `.qiancheng` | 与端口 9225 绑定 |
| filter_schema | FilterSchema | 公共 5 + 私有 1 | 选项非空 |
| city_catalog | CityCatalog | 全国 + 城市 | 至少一个城市 |
| url_normalizer | callable | `jobHref` 归一 | 只接受官方域名 |
| source_factory | callable | `QianchengCdpSource` | 实现 JobSource |

## 2. 筛选 schema

### FilterOption

| 字段 | 类型 | 说明 |
|---|---|---|
| code | string | 官方码值，如 `04` |
| label | string | 官方标签，如「国企」 |
| group | string? | 行业等分组 |

### FilterSchema

| 字段 | 类型 | 说明 |
|---|---|---|
| salary | list[FilterOption] | 12 项 |
| experience | list[FilterOption] | 6 项，映射 `workYear` |
| degree | list[FilterOption] | 7 项 |
| industry | list[FilterOption] | 15 大类 + 子行业，仅叶子码 |
| scale | list[FilterOption] | 7 项，映射 `companySize` |
| company_type | list[FilterOption] | 私有，11 项，映射 `companyType` |
| recruiter_activity | 字段存在，取值为未知 | 统一 schema 保留该字段；qiancheng 不提供取值，按未知处理，不拦截 |

约束：所有选项必须来自 `data/qiancheng_filter_options.json`；空选项或缺失时平台不可用于新任务。

## 3. 城市目录

### CityNode

| 字段 | 类型 | 说明 |
|---|---|---|
| code | string | 6 位官方码，如 `020000` |
| name | string | 如「上海」 |
| level | enum | country / city |
| children | list[CityNode] | 省级含城市；不存区县 |

首版只展示 country 与 city；区县不采集、不存快照、不展示。

## 4. 计划项（QianchengPlanItem）

| 字段 | 类型 | 说明 |
|---|---|---|
| keyword | string | 用户关键词 |
| city_code | string? | 6 位城市码；全国为 null，不传 `jobArea` |
| city_name | string | 展示名 |
| start_page | int | ≥1 |
| end_page | int | ≥start_page，≤50 |
| remote_params | dict | 官方参数快照（salary/workYear/degree/industry/companySize/companyType） |
| filter_snapshot | dict | 公共 + 私有筛选原值，用于复现与去重 |
| input_hash | string | 稳定 SHA-256（keyword+city+params+pages） |

## 5. 岗位行（QianchengJobRow）

| 字段 | 类型 | 说明 |
|---|---|---|
| platform | string | `qiancheng` |
| platform_job_id | string | 列表 `jobId` |
| title | string | `jobName` |
| company | string | `fullCompanyName` |
| salary_text | string | `provideSalaryString` |
| salary_min/max | int? | `jobSalaryMin/Max` |
| area | string | `jobAreaString` |
| area_detail | object | `jobAreaLevelDetail` |
| experience | string | `workYearString` |
| degree | string | `degreeString` |
| issue_date | string | `issueDateString` |
| company_size | string | `companySizeString` |
| company_type | string | `companyTypeString` |
| industry | string | `industryType1Str` |
| hr_name/hr_position | string | `hrName`/`hrPosition` |
| jd | string | `jobDescribe`，列表直取 |
| url | string | 归一后的 `jobs.51job.com/...` |
| tags | list | `jobTagsList` |
| welfare | list | `jobWelfareCodeDataList` |
| is_promotion | bool | 剔除计数 |
| is_expire | bool | 按不招聘处理 |
| extra | dict | 其他原始字段（白名单标准键） |

校验：`jobId` 必填且稳定；`jd` 为空时记“详情缺失”，不伪造；URL 非官方域名拒绝；结构缺失返回 `invalid_output`。

## 6. 结果契约（SourceOutcome）

沿用现有 `SourceOutcome`：
- `status`: success / empty / partial / failed / verification_required / paused
- `empty_evidence`: 空列表时的合法证据（关键词、城市、页码、响应摘要）
- `counts`: 抓取数、入库数、推广剔除数、过期数、重复数
- `reason`: 平台上限、验证拦截、结构异常、网络失败等

## 7. 快照

### qiancheng_city_codes.json
```json
{
  "version": 1,
  "source": "51job d_area",
  "verified_at": "2026-12-31",
  "provinces": [{"code": "020000", "name": "上海", "cities": [{"code": "020000", "name": "上海"}]}]
}
```

### qiancheng_filter_options.json
```json
{
  "version": 1,
  "source": "51job d_search_* + d_resume_industry_new",
  "verified_at": "2026-12-31",
  "salary": [{"code": "01", "label": "2千以下"}],
  "work_year": [{"code": "01", "label": "在校生/应届生"}],
  "degree": [{"code": "01", "label": "初中及以下"}],
  "company_size": [{"code": "01", "label": "少于50人"}],
  "company_type": [{"code": "04", "label": "国企"}],
  "industry": [{"code": "113", "label": "电子商务", "group": "互联网/IT/电子/通信"}]
}
```

## 8. 迁移 42

- 目标表：`flows.selection`、`flow_tracks.platform`
- 变更：CHECK 允许值追加 `qiancheng`
- 方式：表重建 + 数据复制 + 索引/外键重建
- 前置：一致性备份、存量行预检、迁移后行数与约束核对
- 回滚：迁移前备份可恢复；不修改历史迁移文件

## 9. 去重对手

| 当前平台 | 对手平台 |
|---|---|
| boss | zhilian（现状不变） |
| zhilian | boss（现状不变） |
| zhitong | boss, zhilian（现状不变） |
| qiancheng | boss, zhilian, zhitong |

约束：每个已知平台必须有对手配置；缺配置测试失败；禁止静默空对手。

## 10. 状态流转

```text
idle → preflight → list(page 1..N) → done
                  ↘ verification_required（登录墙/WAF/滑块）
                  ↘ failed（结构异常/网络失败）
                  ↘ paused（用户暂停，保留断点）
```

断点：已成功页、当前页、已入库 jobId 集合；恢复时跳过已完成页，按现有规则续跑。

## 11. 迁移备份

- `webui/migration_backup.py` 提供 `should_backup_before_migration(version)` 与 `migration_backup_target_version(version)`，阈值覆盖 41→42。
- `webui/store.py` 只改为引用通用模块；`webui/zhitong_migration.py` 只做备份判定抽取，不改智通抓取逻辑。
- 迁移前生成一致性备份；备份失败中止迁移；备份文件与 manifest 不入库。

## 12. 详情方法

- `fetch_detail(job_id)`：不发起网络请求，从已入库/本批列表行返回 `jobDescribe` 与标准字段；找不到返回空结果。
- `fetch_details_batch(job_ids)`：按 jobId 映射列表 JD，不发请求；缺失项返回空，不伪造。
- 目的：满足 `JobSource` 协议与 JD 精筛/重抓调用，不打开详情页、不增加风控暴露。
