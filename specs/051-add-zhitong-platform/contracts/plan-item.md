# Contract: 智通 `plan_item` 与平台输入适配器（051）

**实现位置**: `webui/zhitong/input_adapter.py`；在 `webui/platform_input_adapter.py` 的 `_PLATFORM_INPUT_ADAPTERS` 中注册键 `"zhitong"`。

**上游既有调用方（零改动）**:
- `webui/pipeline_exec_search.py` 调 `plan_adapter.build_plan_item(keyword=..., city=..., location=..., combo_key=..., target_pages=..., start_page=..., list_output_path=..., source_filters=..., existing_jobs=...)`；
- `webui/platform_input_adapter.py` 的 `PlatformInputAdapter` 方法：`build_plan_item(...)`、`compute_input_hash(plan_item, target_pages)`、`apply_resume_fields(plan_item, start_page=..., existing_jobs=...)`；
- `webui/account_round_robin.py` 通过上述方法拆分子范围、重算 hash 并传递 `existing_jobs`。

---

## 1. 注册与适配器结构

- 导出工厂 `make_zhitong_input_adapter() -> PlatformInputAdapter` 或直接导出模块常量 `ZHITONG_INPUT_ADAPTER`（`PlatformInputAdapter` 实例），构造时传入：
  - `key="zhitong"`；
  - `_compute_input_hash=compute_zhitong_plan_hash`；
  - `_build_plan_item=build_zhitong_plan_item`；
  - `_apply_resume_fields=apply_zhitong_resume_fields`。
- `webui/platform_input_adapter.py` 中 `"zhitong"` 注册采用与现有 `"boss"`/`"zhilian"` 一致的显式映射方式；若顶层 import 引发循环依赖，在 `resolve_platform_input_adapter` 内对 `"zhitong"` 做函数内延迟 import（`from webui.zhitong.input_adapter import ZHITONG_INPUT_ADAPTER`），并在 `tests/` 写循环导入与工厂解析测试。

## 2. `build_zhitong_plan_item` 函数签名与输出

签名（关键字参数必须与 `PlatformInputAdapter.build_plan_item` 转发完全一致）：
`build_zhitong_plan_item(*, keyword, city, location, combo_key, target_pages, start_page, list_output_path, source_filters, existing_jobs) -> dict`

- `del source_filters`：不接受也不透传 BOSS `source_filters` 结构（避免把 `multiBusinessDistrict` 等外部键混入智通计划）；`existing_jobs` 原样以列表存入（供子范围去重，不拼进 hash）。
- `keyword`：`str(keyword or "").strip()`；为空抛 `ValueError("missing_keyword")`。
- `city`（入参为城市名字符串）：调用 `webui.platforms_checks.resolve_platform_city("zhitong", city)` 解析为 `CityEntry`（缺城抛 `ValueError("city_mapping_missing...")`，不回退 BOSS 城市码）。若 `city` 为空或 `"全国"` 则使用 `ZhitongCityCatalog` 的全国 `CityEntry`。
- `city` 快照 dict 结构：`{"name": entry.name, "label": entry.label, "platform_code": entry.platform_code, "mapping_version": entry.mapping_version}`。
- `location`（dict，来自 `location_scope.expand_location_combinations` 的规范化地点项，纯城市模式为 `{}`）：
  - `area_id = str((location or {}).get("district_code") or "")`（区/县/镇官方码；纯城市为空串）；
  - `district_name = str((location or {}).get("district_name") or "")`；
  - `route_city_code = str((location or {}).get("city_code") or "") or entry.platform_code`。
- `target_pages = max(1, int(target_pages))`，`start_page = max(1, int(start_page))`，`page_size = 20`。
- 返回 dict（键集合固定，不增不减）：

| 键 | 类型 | 值 |
|---|---|---|
| `platform` | str | `"zhitong"` |
| `keyword` | str | 去空白关键词 |
| `city` | dict | 上述城市快照 |
| `route_city_code` | str | 上级路由城市码 |
| `area_id` | str | 区/县/镇码或 `""` |
| `district_name` | str | 区/县/镇名或 `""` |
| `combo_key` | str | `str(combo_key or f"{keyword}|{city}")` |
| `target_pages` | int | 目标页数 |
| `start_page` | int | 起始页码 |
| `page_size` | int | `20` |
| `list_output_path` | str \| None | 透传 |
| `existing_jobs` | list | `list(existing_jobs or [])` |
| `input_hash` | str | `compute_zhitong_plan_hash(plan, target_pages)` |

## 3. `input_hash` 规则（`compute_zhitong_plan_hash(plan_item, target_pages)`）

- 计算对象（规范化后再序列化）：
  ```json
  {
    "platform": "zhitong",
    "keyword": "<strip>",
    "city": {"label": "...", "mapping_version": 1, "name": "...", "platform_code": "..."},
    "route_city_code": "...",
    "area_id": "...",
    "target_pages": 3
  }
  ```
- 序列化与摘要：`json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)` → UTF-8 → `hashlib.sha256(...).hexdigest()`。
- 不包含 `start_page`、`existing_jobs`、`list_output_path`、`input_hash` 本身，也不包含远端筛选参数（与智联 hash 只标识搜索范围的语义一致）。
- 子范围拆分/续跑时由编排层调用 `compute_input_hash` 重算，或调 `apply_resume_fields` 更新 `start_page`（`apply_zhitong_resume_fields` 只写 `plan_item["start_page"] = max(1, int(start_page))`，若有 `existing_jobs` 非空则替换 `plan_item["existing_jobs"] = list(existing_jobs)`，不破坏其他键，不重新生成无关键）。

## 4. `validate_zhitong_plan_item(plan_item) -> tuple[bool, str]`

供 `ZhitongCdpSource.fetch_list` 前置调用，纯函数不访问网络/磁盘：

1. `isinstance(plan_item, dict)`，否则 `(False, "plan_item_not_dict")`。
2. 未知键检查：`set(plan_item.keys()) <= ALLOWED_PLAN_KEYS`（`ALLOWED_PLAN_KEYS` = 上表 13 个键），否则 `(False, f"unexpected_key:{sorted(extra)[0]}")`。
3. 禁入键显式检查（即使未来白名单扩键也兜底拦截）：`{"source_filters", "filters", "screening_fields", "stage", "company_nature"}` 中任一键出现即返回 `(False, f"forbidden_key:{key}")`。
4. `platform == "zhitong"`，否则 `(False, "platform_mismatch")`。
5. `keyword` 为非空字符串，否则 `(False, "missing_keyword")`。
6. `city` 为 dict 且 `name` 非空、`platform_code` 非空、`mapping_version` 为正整数，否则 `(False, "city_snapshot_invalid")`。
7. `route_city_code` 为非空字符串；`area_id`、`district_name`、`list_output_path` 类型正确（`area_id` 非空时须为数字或官网码格式字符串，不含 `,`——单组合只传一个区/镇码）。
8. `target_pages` 为 `int` 且非 `bool` 且 `>=1`；`start_page` 同理 `>=1`；`page_size == 20`。
9. `existing_jobs` 为 list。
10. `input_hash` 非空，且等于 `compute_zhitong_plan_hash(plan_item, int(plan_item["target_pages"]))`，否则 `(False, "input_hash_mismatch")`。

**错误码映射（在 `ZhitongCdpSource.fetch_list` 中）**：
- 校验返回 `reason == "input_hash_mismatch"` → `SourceOutcome.failure(failed_code="source_input_drift", failed_reason="计划输入哈希不一致", safe_log=...)`；
- 其他校验失败 → `SourceOutcome.failure(failed_code="source_invalid_output", failed_reason=f"智通计划输入校验失败: {reason}", safe_log=...)`；
- 所有 `safe_log` 只写 `platform=zhitong stage=list failed_code=... reason=<白名单 reason 截断>`，不含关键词正文以外的用户隐私或任何路径/Cookie。
