# Contract: 智通 `ZhitongCdpSource` 与信号/错误码映射（051）

**实现位置**:
- 进程内适配器：`webui/zhitong/source.py`（`ZhitongCdpSource` 类 + `make_zhitong_cdp_source` 工厂）；
- 列表/详情解析：`webui/zhitong/list_parser.py`、`webui/zhitong/detail_parser.py`；
- 浏览器侧脚本（纯 CDP 客户端，不 import `scripts.boss*` / `scripts.zhilian*`）：
  - `scripts/zhitong/cdp.py`（最小 CDP 连接、`Runtime.evaluate`、`Target.createTarget`/`Target.closeTarget` 或等价页内执行封装）；
  - `scripts/zhitong/search.py`（预检、分页列表 runner）；
  - `scripts/zhitong/detail.py`（单条/批量详情 runner，后台标签读取）。

**通用契约来源（直接复用，不修改）**: `webui/source_breaker.py` 的 `SourceOutcome`、`SourceCircuitBreaker`、`JobSource` Protocol、`PageEventPersistenceError`。`ZhitongCdpSource` 必须满足 `isinstance(source, JobSource)`（`runtime_checkable` Protocol 结构检查）且 `platform == "zhitong"`。

---

## 1. 构造器与公开接口

### 1.1 构造器

`ZhitongCdpSource(*, cdp_port=None, browser_account=None, profile_key=None, run_id="", cancel_event=None, breaker=None, coarse_filter_provider=None, preflight_runner=None, list_runner=None, detail_runner=None, sleeper=None, on_detail_extra=None, min_page_interval=..., min_detail_interval=...)`

- `cdp_port`：缺省时取 `get_platform("zhitong").default_cdp_port`（`ZHITONG_DEFAULT_CDP_PORT`，默认 9224）；若显式传入非整数或 `<=0` 构造抛 `ValueError`（不静默回退 9222）。
- `breaker`：默认新建 `SourceCircuitBreaker()`；`cancel_event`：默认新建 `threading.Event()`。
- `sleeper`：默认使用项目自有的可中断睡眠封装（每秒检查 `cancel_event` 与外部 `stop_event`，收到停止立即返回，不睡死长间隔）；测试注入假 `sleeper` 断言调用间隔与取消响应，不真实 sleep。
- 限速/超时/重试/熔断参数（Q5 决策）：全部复用项目自有体系——熔断用 `SourceCircuitBreaker`；限速间隔沿用编排层传入的高级设置参数（如 `fetch_details_batch` 收到的 `gap_min`/`gap_max`/`reset_every`/`tab_pool_size`）以及项目默认页间隔常量（定义在智通私有配置常量模块或 `constants.py` 通用数值区，不采用外部脚本的 3~8s/每日 20 条等自定义数值）。

### 1.2 编排层鸭子类型公开成员（必须齐全）

| 成员 | 类型/签名 | 消费方依据 |
|---|---|---|
| `platform` | 类属性/实例属性 `"zhitong"` | `pipeline_exec_details.py` L412/170、`BrowserRecovery` |
| `cdp_port` / `browser_account` / `profile_key` / `run_id` | 实例属性 | `pipeline_exec_details.py` L411、`app_support.py` L465 等 |
| `breaker` | `SourceCircuitBreaker` | `pipeline_exec_details.py` L436 检查 `is_open()` / `open_failure_code()` |
| `cancel_event` | `threading.Event` | `fetch_details_batch` 循环取消检查（对齐智联 L504） |
| `preflight()` | `-> SourceOutcome` | `pipeline_search_preflight.py` L99、`pipeline_exec_search.py` L353、`core_api.py` L257 |
| `recheck_login()` | `-> SourceOutcome` | 绕登录缓存重查登录态 |
| `preflight_after_profile_switch()` | `-> SourceOutcome` | `account_round_robin.py` L337/L512 `getattr` 调用，切号后预检（实现为调 `self.recheck_login()`） |
| `fetch_list(plan_item, *, on_page_completed=None)` | `-> SourceOutcome` | `JobSource` Protocol / `pipeline_exec_search.py` L322 |
| `fetch_detail(job, *, detail_output_path=None)` | `-> SourceOutcome` | `JobSource` Protocol / `pipeline_jobs_api.py` L240 |
| `fetch_details_batch(jobs, *, detail_output_path=None, event_callback=None, on_item_done=None, **bounded_options)` | `-> dict[str, SourceOutcome]` | `pipeline_exec_details.py` L418-429 |
| `cancel()` / `close()` | 幂等方法 | 设置 `cancel_event`、关闭自开详情标签；绝不关闭用户原有 Chrome 窗口（除非主干显式调浏览器关闭函数） |

- 不实现 `_try_breaker_recovery`（`pipeline_exec_details.py` L442 用 `callable(getattr(src, "_try_breaker_recovery", None))` 判空，安全跳过）。

---

## 2. `preflight` / `recheck_login` 契约

1. 若 `self.breaker.is_open()` 且冷却未过：预检失败返回 `SourceOutcome.failure(failed_code=self.breaker.open_failure_code(), ...)`（不硬打接口）；若冷却已过且 `recheck_login()` 成功则调 `self.breaker.try_reset(True)` 复位。
2. 调用 `self._preflight_runner(cdp_port=self.cdp_port, sleeper=self._sleeper, cancel_check=...)`（默认 `scripts/zhitong/search.py` 的 `preflight`）返回 signal 字符串。
3. signal 映射：

| preflight signal | failed_code / 结果 | 说明 |
|---|---|---|
| `ok` / `logged_in` | `SourceOutcome.success(safe_log="platform=zhitong stage=preflight ready=1")` | 登录态有效，写登录缓存 `(browser_account, "zhitong")`（有 `browser_account` 时） |
| `not_logged_in` / `login_wall` | `source_login_required` | 预检缓存命中 `not_logged_in` 可直接复用；运行中缓存不得掩盖 fresh recheck 结果 |
| `verification` | `source_verification_required` | 极验滑块或验证页 |
| `rate_limited` | `source_rate_limited` | `code=600` 或 `/limit/access/third` |
| `blocked` | `source_blocked` | 明确封禁信号 |
| `cdp_unreachable` / `unreachable` | `source_cdp_unavailable` | 端口不可达/Chrome 未开/页面域不符（`error_registry` 已注册 `source_cdp_unavailable`） |
| `timeout` | `source_timeout` | 超时 |
| 其他非空 signal | `source_unknown_error` | 兜底可读原因，不伪装成功 |

4. 返回 `failed_code` 属于 `SourceCircuitBreaker.SIGNAL_CODES`（`source_login_required`、`source_verification_required`、`source_rate_limited`、`source_blocked`）时，调 `self.breaker.record_signal(failed_code)`；成功时调 `self.breaker.record_success()`。失败 reason 使用智通私有 `_FAILED_REASONS` 中文可读文案（含「请前往智通直聘浏览器窗口登录后重试」等引导，不出现 Cookie/账号明文密码/绝对路径）。

---

## 3. `fetch_list` 契约

### 3.1 输入与粗筛参数组装

1. 先调 `validate_zhitong_plan_item`（见 `plan-item.md`），失败按 `input_hash_mismatch → source_input_drift`、其余 → `source_invalid_output` 立即返回，不调用 runner。
2. 计算本组合远端粗筛参数：
   - 调 `values = self._coarse_filter_provider(self.run_id)`（若未注入或抛异常则 `values = {}`；provider 内部异常在工厂回调内捕获并记安全日志返回 `{}`，绝不让筛选读取故障把列表任务搞崩）；
   - 经 `validate_filter_values("zhitong", schema_version=ZHITONG_FILTER_SCHEMA_VERSION, screening_fields=values)` 过滤非法值（非法值丢弃并记录，不让脏值拼进 URL）；`recruiter_activity` 从远端映射中剔除（纯本地）；
   - 调 `to_remote_params(clean_values)` 得到 `remote_params`（仅 `REMOTE_PARAM_KEYS` 白名单键）。
3. 组装 runner `plan` 入参：`{**plan_item, "cdp_port": self.cdp_port, "remote_params": remote_params, "existing_jobs": list(plan_item.get("existing_jobs") or [])}`。

### 3.2 runner 输出约定（`scripts/zhitong/search.py::run_search_plan`）

返回 dict（或对齐三元组包装为 dict）：`{"signal": str, "jobs": list[dict], "page_evidence": list[dict], "quality_counts": dict, "stop_reason": str, "source_exhausted": bool, "scope_complete": bool}`。
- `run_search_plan` 内部职责：对每个 `pn` 在已登录页面上下文发 `fetch` → 风控/登录信号检查 → 解析 `posData` → 调 `list_parser.filter_page_items(pos_items, keyword, ...)`（剔除推广、剔除完全无词根噪音、跨页 `positionKey` 去重并合并 `existing_jobs` 的 `positionKey`）→ 组装本页页事件（含 `page`、`resume_page`、`target_pages`、`jobs_count`、`jobs_snapshot`、`has_more`、`stop_reason`）→ 立即调 `on_page_completed(event)`（回调抛 `PageEventPersistenceError` 原样向上抛，source 不得捕获吞掉）→ 判断是否触发四类终止条件 → 未终止则 `sleeper(interval, cancel_check)` 睡眠后翻下一页。

### 3.3 `SourceOutcome` 映射

| 情况 | 返回 |
|---|---|
| `signal == "ok"` 且最终 `jobs` 非空 | `SourceOutcome.success(jobs=jobs, input_hash=plan_item["input_hash"], safe_log=..., scope_complete=..., source_exhausted=..., stop_reason=..., page_evidence=..., quality_counts={"promotion_filtered": p, "irrelevant_filtered": r, ...})`，并 `breaker.record_success()` |
| `signal in ("ok", "empty")` 且最终 `jobs` 为空（原始接口空，或页内全部被过滤致最终为空） | `SourceOutcome.reported_empty(empty_evidence={"kind": "api_pos_items_empty" 或 "filtered_to_empty", "fixture_version": "zhitong-list-v1", "marker": "<固定脱敏标记>"}, input_hash=..., scope_complete=..., source_exhausted=..., stop_reason=..., page_evidence=..., quality_counts=...)`。返回 `ok=True, empty_result=True, jobs=[]`，交 `pipeline_exec_search.py` L426 现有二次确认机制；**页内过滤剩 0 条但未到终止条件时绝不提前返回空，必须继续翻页** |
| `signal` 为 `not_logged_in` / `verification` / `rate_limited` / `blocked` / `cdp_unreachable` / `timeout` / `invalid_output` | `SourceOutcome.failure(failed_code=<按第 2 节映射表，结构异常用 source_invalid_output>, failed_reason=<智通私有可读原因>, safe_log=...)`；属于 `SIGNAL_CODES` 时调 `breaker.record_signal` |
| runner 抛未预期异常 | `SourceOutcome.failure(failed_code="source_unknown_error", failed_reason="智通列表抓取异常", safe_log=...)`（异常细节用项目 `get_logger(__name__).exception` 留痕并脱敏，不把堆栈/正文塞给用户 reason） |

**翻页页内计数说明**: 翻页停止条件（FR-013）判断基于接口原始 `posItems` 与页码，**绝不基于过滤后剩余条数**；`positionKey` 跨页去重（防止接口末页循环返回相同岗位）与「整页 `positionKey` 均已见过」判据同时生效。

---

## 4. `fetch_detail` / `fetch_details_batch` 契约

### 4.1 输入校验

- `job` 为 dict、`job["platform"] == "zhitong"`、`platform_job_id` 非空、`canonical_url`（或 `source_url`）非空且经 `normalize_zhitong_job_url` 归一非空（host 必须属于 `job5156.com` 及子域，path 匹配 `^/[^/]+/job_[^/]+$` 或已固化的官方详情 path 规则）；任一不符返回 `SourceOutcome.failure(failed_code="source_invalid_output", failed_reason="详情输入校验失败: ...")`，不请求页面。
- runner 入参 `{**job, "canonical_url": 归一URL, "cdp_port": self.cdp_port}`。

### 4.2 页面信号优先级与状态机（`detail_parser.py` + `detail.py`）

在后台标签加载完成后，按以下优先级判定：

1. 页面级平台信号（最高优先级）：
   - 当前 URL 或 DOM 出现极验滑块（`.geetest_panel`/`geetest_challenge` 等官网实测标志）→ signal `verification` → `source_verification_required`；
   - URL 路径含 `/limit/access/third` 或响应/页面命中 `code=600` 限流文案 → signal `rate_limited` → `source_rate_limited`（出现明确封禁字样优先 `blocked`）；
   - 跳登录页（URL path 为登录页或页面 `data-login` 明确非 true 且详情主体缺失）→ signal `not_logged_in` → `source_login_required`。
2. 详情容器判定（读 `input#pcDetail` 的 `data-state` 与 `pre.pos-desc` innerText）：
   - `data-state == "正常招聘"`：`pre.pos-desc` 非空 → `("ok", detail_dict)`；`pre.pos-desc` 为空 → `("invalid_output", {"_failure_reason": "empty_jd_body"})`。
   - `data-state in ("停止招聘", "已过期")` → `("not_found", {"_failure_reason": "stopped_or_expired"})`，**忽略残留正文**。
   - `data-state` 为其他未知文字、`#pcDetail` 缺失、`data-state` 属性缺失、或页面结构完全未渲染但非上述平台信号 → `("invalid_output", {"_failure_reason": "unknown_state" 或 "missing_pc_detail"})`。

### 4.3 `SourceOutcome` 映射（单条）

| parser signal | `SourceOutcome` | 是否触发 `breaker.record_signal` |
|---|---|---|
| `ok` | `SourceOutcome.success(detail=detail_dict, safe_log=...)`，`detail_dict` 必须含 FR-022 全部标准键（`platform`、`platform_job_id`、`title`、`company`、`salary`、`location`、`experience`、`degree`、非空 `jd`、`canonical_url`、`source_url`）及 `recruiter_activity_text`、合并后 `extra`（含 `welfare_list`、`company_scale`、`company_industry`、`keyword_tags`、`refresh_time_text`） | 否，`record_success()` |
| `not_found` | `SourceOutcome.failure(failed_code="source_not_found", failed_reason="岗位已停止招聘或已过期", safe_log=...)` | 否（不在 `SIGNAL_CODES`，不切号不熔断） |
| `invalid_output` | `SourceOutcome.failure(failed_code="source_invalid_output", failed_reason="智通详情状态未知或页面结构异常", safe_log=...)` | 否（结构异常不得赖成风控） |
| `not_logged_in` / `verification` / `rate_limited` / `blocked` | `SourceOutcome.failure(failed_code=<对应墙码>, failed_reason=..., safe_log=...)` | 是（调 `record_signal`，连续 2 次同类墙信号开闸） |
| `cdp_unreachable` / `timeout` | `source_cdp_unavailable` / `source_timeout` | 否（由 `BrowserRecovery` 现有失联恢复处理） |

### 4.4 字段合并与持久化（实现 FR-022，不动 `pipeline_exec_details.py`）

`fetch_detail` 在 runner 返回 `"ok"` 且 `detail_dict` 有效后，立即调智通私有函数 `merge_detail_into_job(job, detail_dict)`：
- 组装标准 `detail_dict` 全部 FR-022 键（`platform`、`platform_job_id`、`title`、`company`、`salary`、`location`、`experience`、`degree`、`jd`、`canonical_url`、`source_url`），详情非空值优先，缺失项用 `job` 列表原值补齐；
- 合并 `job` 与 `detail_dict` 的 `extra`：`welfare_list`（列表福利数组）与 `keyword_tags`（详情 `ul.keyword-tags li` 关键词标签数组）各自去重保序、互不混淆；`company_property`/`company_scale`/`company_industry`/`recruiter_activity_text` 等取非空复核值，`numeric_id` 保留，`refresh_time_text` 存刷新时间原文；
- 将合并结果同步写回传入的 `job` dict（`job["extra"] = merged_extra`，补齐顶层空字段），保证 `pipeline_exec_details.py` L800 `e = dict(job)` 拿到已合并详情字段的岗位；
- 若注入了 `self._on_detail_extra`：调 `self._on_detail_extra("zhitong", platform_job_id, merged_extra)`（工厂默认用 `store.update_job_extra` 写入 `jobs.extra_json`，回调异常用 `logger.debug` 留痕不阻断）。

### 4.5 `fetch_details_batch` 批语义（FR-023：对齐智联执行/限速/超时/重试/熔断与中止规则）

- 返回 `dict[str, SourceOutcome]`：键为每条输入的 `platform_job_id`（非 dict 或缺 `platform_job_id` 的输入用 `f"idx{i}"` 键并给 `source_invalid_output`），**每个输入恰有一个终态 outcome**。编码前只读查看 `source_zhilian_cdp.py` 批量方法与对应测试，保持返回容器形状和取消键完整性规则一致。
- **参数来源与策略（Q5 / FR-023）**：执行、限速、超时、重试与熔断全部使用项目自有配置与公共机制（`breaker` 用 `SourceCircuitBreaker`；间隔用调用方传入的 `gap_min`/`gap_max`/`reset_every` 与项目自有默认节奏；重试用项目自有重试次数上限），**不采用外部脚本数值**。
- **平台级硬阻断信号整批中止**：批次内任一条返回 `not_logged_in`/`verification`/`rate_limited`/`blocked` 对应 signal 时，立即 `breaker.record_signal` 并**中止整批循环不再发任何新请求**；已完成项保留各自终态，尚未处理的剩余项统一以该阻断 `failed_code` 返回 `SourceOutcome.failure`（与智联批量在硬阻断下对未处理项的返回策略保持一致，使 `pipeline_exec_details` 进入现有暂停/换号/恢复流程而非把未抓岗位当普通失败丢弃）。`breaker.is_open()` 时同样直接对全部剩余项返回 `breaker.open_failure_code()` 并不发请求。
- **单条普通网络失败有限重试**：单条因 `timeout`/`cdp_unreachable` 失败时，按项目既有有限重试次数（默认与现有智联详情重试次数一致的常量，私有常量定义在 `zhitong/source.py`，测试注入 fake `sleeper` 断言重试间隔）在**关闭并重开干净后台标签**后重试；重试仍失败则记录该项 `source_timeout`/`source_cdp_unavailable` 终态并继续下一条（不静默吞错、不触发账号风控误报）；批次条间用 `gap_min`/`gap_max` 间隔（可中断 `sleeper`）与 `reset_every` 重置导航。
- **取消语义**：每次循环检查 `self.cancel_event.is_set()`，置位则停止抓取剩余项；未处理的剩余项返回与智联批量取消测试完全相同的 `failed_code`（实施前读取现有智联批量取消测试断言的常量值写入智通私有常量，保证编排层 `attempt_tracker` 契约一致），并照常触发完成回调。
- **回调**：`on_item_done(completed_count)`（1 起递增）与 `event_callback()`（无参心跳）在每条处理完成时调用（含失败项），回调自身异常用 `logger.debug` 留痕不阻断（对齐智联 L484-493）。

### 4.6 严格只读边界（FR-024）

- 智通模块与 `scripts/zhitong/` **只执行两类网络读取**：① 页内同源 `GET https://www.job5156.com/s/result?...` 列表接口；② 浏览器后台标签对智通官方详情页 URL（`job5156.com/.../job_...`）的普通页面打开读取。
- **严禁**调用、拼接或模拟调用智通平台的投递/批量投递/申请、收藏岗位（官网收藏接口）、联系招聘者/打招呼、获取手机号/微信等联系方式等写操作或隐私接口；`scripts/zhitong` 与 `webui/zhitong` 中禁止出现 `method: "POST"`/`"PUT"`/`"DELETE"` 的业务接口调用（`fetch` 只允许 GET）。
- **严禁自动绕过验证码**：不实现滑块轨迹生成、模拟拖动破解、打码平台对接、OCR 识别验证码或 Cookie 伪造；检测到极验/滑块只返回 `source_verification_required` 如实停工并引导用户手动处理。
- 产品内「岗位反馈」（如标记想投）只写**本项目本地 SQLite**，绝不向智通官网发送任何写请求。

---

## 5. 单轨异常隔离验证点（US2 / FR-004）

- `ZhitongCdpSource` 不持有任何全局队列、不调用 `store` 去改其他平台 track/run 状态、不调用 `os.kill`、不重启其他端口 Chrome。
- 熔断器 `self.breaker` 为实例级（或同账号同平台轮询会话内共享，由 `clone_source` 明确传递，绝不与 BOSS/智联共享同一个 breaker 实例）。
- 智通轨硬停只由其 `SourceOutcome.failed_code` 经现有 `PipelineGuard`/`flow` 轨道状态机记录在本轨道；自动化集成测试用 3 个 `JobSource` 替身（其中智通分别注入 `source_verification_required`/`source_login_required`）验证 BOSS、智联轨跑到正常完成。
