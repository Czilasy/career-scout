# Spec 053 矩阵与守卫报红证据（T073 证据四）

本文件汇总 T050–T056、T025/T026、T030–T032、T034/T035、T040、T022、T056、T062/T063/T065 与真实本地端到端（E2E）的实测报红输出与恢复结果。所有数据均来自真实运行进程（隔离沙箱、真实 `unittest`/`Vitest`、真实打包与真实本地服务），不是手写推演。

## 1. 覆盖矩阵报红与恢复（T050–T052 / SC-008）

### 1.1 干净基线（真实模块运行）

| 模块 | 运行用例数 | 结果 |
|---|---:|---|
| `tests.test_platform_coverage_matrix` | 5 | 全绿 |
| `tests.test_entry_coverage_matrix` | 3 | 全绿 |
| `tests.test_state_coverage_matrix` | 3 | 全绿 |
| 树干棘轮纯函数 `test_architecture_boundaries` 相关 | 3 | 全绿 |

### 1.2 T050 / SC-008：新增假平台不写测试，10 秒内报红并点名缺格

- 方式：用进程内替身把假平台 `fakeplat053` 注入平台注册表与覆盖矩阵上下文，**不修改任何产品文件**；跑完立即恢复。
- 耗时：`evaluate` 0.36s，`block_failures` 0.0s，总耗时 < 10s = `True`；进程内注册表替换场景 0.609s。
- 阻断格变红数：**9** 格（维度：02输入适配器可加载、03AI适配器可加载、04抓取源可构建、07去重对手存在且不指向自己、08快照专属键一致、09快照文件存在且可解析、10打包已收集该平台数据文件、11前后端平台列表一致、13新平台已登记URL规范化）；移除假平台后恢复全绿：`True`，`clean_block_failures = []`。
- 原始报错输出：

```text
fakeplat053 / 02输入适配器可加载 [fail]: UnknownPlatformError: 平台 fakeplat053 缺少输入适配器
fakeplat053 / 03AI适配器可加载 [fail]: UnknownPlatformError: 平台 fakeplat053 缺少 AI 适配器
fakeplat053 / 04抓取源可构建 [fail]: source_factory 为空，无法加载抓取源工厂
fakeplat053 / 07去重对手存在且不指向自己 [fail]: dedupe_peers=[] 非法对手=[]
fakeplat053 / 08快照专属键一致 [fail]: UnknownPlatformError: 未知平台键: fakeplat053
fakeplat053 / 09快照文件存在且可解析 [fail]: 城市码快照文件不存在: data/fakeplat053_city_codes.json
fakeplat053 / 10打包已收集该平台数据文件 [fail]: 应收集数据文件=['fakeplat053_city_codes.json']，未在两个 .spec 齐收集=['fakeplat053_city_codes.json']
fakeplat053 / 11前后端平台列表一致 [fail]: 后端平台列表=['boss', 'fakeplat053', 'qiancheng', 'zhilian', 'zhitong']，前端 PLATFORM_KEYS=['boss', 'zhilian', 'zhitong', 'qiancheng']
fakeplat053 / 13新平台已登记URL规范化 [fail]: 平台 fakeplat053 未在后端注册，前端 URL 归一登记=False
```

### 1.3 T050 维度 11 前后端平台列表一致性（前端单方多平台）

- 在前端 `PLATFORM_KEYS` 临时加入 `fake_ts_only_053`（后端仍 4 平台）→ 4 个平台各报红 1 格，共 4 格；`red = True`。原始消息：

```text
boss / 11前后端平台列表一致 [fail]: 后端平台列表=['boss', 'qiancheng', 'zhilian', 'zhitong']，前端 PLATFORM_KEYS=['boss', 'zhilian', 'zhitong', 'qiancheng', 'fake_ts_only_053']
zhilian / 11前后端平台列表一致 [fail]: 后端平台列表=['boss', 'qiancheng', 'zhilian', 'zhitong']，前端 PLATFORM_KEYS=['boss', 'zhilian', 'zhitong', 'qiancheng', 'fake_ts_only_053']
zhitong / 11前后端平台列表一致 [fail]: 后端平台列表=['boss', 'qiancheng', 'zhilian', 'zhitong']，前端 PLATFORM_KEYS=['boss', 'zhilian', 'zhitong', 'qiancheng', 'fake_ts_only_053']
qiancheng / 11前后端平台列表一致 [fail]: 后端平台列表=['boss', 'qiancheng', 'zhilian', 'zhitong']，前端 PLATFORM_KEYS=['boss', 'zhilian', 'zhitong', 'qiancheng', 'fake_ts_only_053']
```

### 1.4 T051 入口矩阵双向检查与防造假

- 清单与代码条目数：清单 16、代码 16；干净时双向缺口为空。
- 清单多出不存在入口：`[['__ghost_entry_053__', '清单已登记但代码中不存在该入口（须补代码或从清单移除）']]`
- 代码新增未登记入口：`[['__unregistered_code_route__', '代码中存在该入口但入口清单未登记']]`
- 测试文件不存在样本（入口 `button:history-trigger`）：`['测试文件不存在: webui/src/__tests__/App.spec.ts']`
- `entry_issues` 更多反造假样本（来自 `s2c_extra.json`，真实函数调用）：

```json
{
  "baseline_btn": {
    "key": "button:history-trigger",
    "issues": []
  },
  "baseline_comp": {
    "key": "component:webui/src/components/AiSettingsDialog.vue",
    "issues": []
  },
  "btn_none_file": [
    "测试文件不存在: webui/src/__tests__/App.spec.ts"
  ],
  "btn_comment_spoof": [
    "缺少可见性测试块（markers=['history-trigger']）",
    "缺少可点性点击测试块（markers=['history-trigger']）"
  ],
  "comp_click_without_expect": [
    "缺少可见性测试块（markers=['.ai-local-notice', 'form']）",
    "缺少可点性点击测试块（markers=['.ai-local-notice']）"
  ]
}
```

```json
{
  "button_key_markers": {
    "vm": "history-trigger",
    "ck": "history-trigger"
  },
  "only_click_missing_expected_single_issue": [
    "缺少可点性点击测试块（markers=['history-trigger']）"
  ],
  "click_without_expect_all": [
    "缺少可见性测试块（markers=['history-trigger']）",
    "缺少可点性点击测试块（markers=['history-trigger']）"
  ]
}
```

### 1.5 T052 状态矩阵双向检查与防造假

- 状态/分桶清单 20 项、代码状态 20 项，干净时双向缺口为空。
- 清单多出不存在状态：`[['__ghost_state_053__', '状态/分桶清单已登记但产品常量集合中不存在该值']]`
- 代码新增未登记状态：`[['__unregistered_state_053__', '产品状态/结果分桶常量新增了该值，但状态清单未登记']]`
- 空心/自比较造假样本报错：`['测试方法不存在或已被重命名/删除: test_succeeded_without_round_downgrades_to_failed']`、`["测试方法 test_succeeded_without_round_downgrades_to_failed 未包含值 'failed' 与有效断言"]`、`["测试方法 test_succeeded_without_round_downgrades_to_failed 未包含值 'failed' 与有效断言"]`
- 正常基线：`state_entry_issues` = `[]`

### 1.6 打包收集项缺失检查（T063 / 平台矩阵维度 10）

- 干净真实仓库调用 `missing_packaging_entries` = `[]`
- 故障 1（两个 `.spec` 去掉城市码快照文件名 `city_codes.json`）：缺失项 8 条，非空=`True`：
  - `career_scout.spec 缺 city_codes.json（平台 boss）`；`career_scout_macos.spec 缺 city_codes.json（平台 boss）`；`career_scout.spec 缺 zhilian_city_codes.json（平台 zhilian）`；`career_scout_macos.spec 缺 zhilian_city_codes.json（平台 zhilian）`；`career_scout.spec 缺 zhitong_city_codes.json（平台 zhitong）`；`career_scout_macos.spec 缺 zhitong_city_codes.json（平台 zhitong）`；`career_scout.spec 缺 qiancheng_city_codes.json（平台 qiancheng）`；`career_scout_macos.spec 缺 qiancheng_city_codes.json（平台 qiancheng）`
- 故障 2（两个 `.spec` 去掉懒加载模块 `webui.zhitong.input_adapter`）：`['career_scout.spec hiddenimports 缺 webui.zhitong.input_adapter', 'career_scout_macos.spec hiddenimports 缺 webui.zhitong.input_adapter']`，非空=`True`
- 故障 3（`pyproject.toml` 去掉筛选配置文件 `data/zhitong_filter_options.json`）：`['pyproject 缺 data/zhitong_filter_options.json']`，非空=`True`
- T063 真实隔离打包：返回码 `0`，耗时 `102.9s`，主目录 `.release/` 未触碰=`True`；解包读取器返回码 `0`，归档条目 306 项，两个区县数据文件均在 `data\` 下：`['data\\boss_business_districts.json', 'data\\zhilian_districts.json']`。

## 2. 测试自身健康守卫与棘轮（T053 / T054 / T040）

### 2.1 T053 四类样本真实解析器抓出 + 对照组零误报

- 真实 `_Resolver` 对内存样本抓出的四类键：

```json
{
  "orphan": [
    "test_real_sample::<module>::orphan:mod"
  ],
  "always_skipped": [
    "test_real_sample::BadHealth.test_b::skip:dec",
    "test_real_sample::BadHealth.test_d::skip:call",
    "test_real_sample::SkipMe::skip:dec"
  ],
  "hollow_assertion": [
    "test_real_sample::BadHealth.test_b::hollow:true",
    "test_real_sample::BadHealth.test_c::hollow:loop",
    "test_real_sample::BadHealth.test_c::hollow:self_cmp",
    "test_real_sample::BadHealth.test_c::hollow:swallow",
    "test_real_sample::BadHealth.test_d::hollow:no_assert",
    "test_real_sample::BadHealth.test_e::hollow:no_assert",
    "test_real_sample::SkipMe.test_a::hollow:self_cmp"
  ],
  "no_timeout_calls": [
    "test_real_sample::BadHealth.test_e::nt:network",
    "test_real_sample::BadHealth.test_e::nt:subprocess"
  ]
}
```

- 非空类别：`['orphan', 'always_skipped', 'hollow_assertion', 'no_timeout_calls']`；对照组（正常写法：带 timeout、`mock.call.wait()`、真实断言）扫描结果 = `{'orphan': {}, 'always_skipped': {}, 'hollow_assertion': {}, 'no_timeout_calls': {}}`（0 误报）。
- 终值扫描计数（与优化前快照逐键相等，见耗时报告）：`orphan 0`、`always_skipped 0`、`hollow_assertion 43`（43 键）、`no_timeout_calls` 20 次（17 键合计 20 次，单键最大 2）；平台条件跳过装饰器 = 4。

### 2.2 T054 任一基线变大必须红

- 四类健康基线各加 1 条合成项后的棘轮报错：

```json
{
  "orphan": [
    "__synthetic_new_item_053__: 当前 1 > 基线 0"
  ],
  "always_skipped": [
    "__synthetic_new_item_053__: 当前 1 > 基线 0"
  ],
  "hollow_assertion": [
    "__synthetic_new_item_053__: 当前 1 > 基线 0"
  ],
  "no_timeout_calls": [
    "__synthetic_new_item_053__: 当前 1 > 基线 0"
  ]
}
```

- 平台跳过装饰器放大到 5 后运行 `tests.test_test_health`：`ok=False`，报错 `AssertionError: 5 not less than or equal to 4`（断言 `assertLessEqual(cnt, 4)`）。
- T040 树干平台名棘轮：干净 `[]`；把 `webui/account_round_robin.py` 基线由 4 收紧到 3 后报红 `['webui/account_round_robin.py: 4 > 基线 3']`。

## 3. 测试基建守卫（T024 / T025 / T026）

- T025 分层归属检查：干净 `passed=True`；临时从 `tiers.py` 删模块 → `passed=False`（失败数 1）；快层模块加外部依赖标签 → `passed=False`（失败数 1）；重复登记模块 → `passed=False`（失败数 1）。
- T026 真实睡眠探测：干净 `rc=0`（睡眠记录 0）；在快层测试加 `time.sleep(0.1)` → `rc=1`，stderr 摘要：

```text
.............
----------------------------------------------------------------------
Ran 13 tests in 0.102s

OK
快层出现 1 次 >=0.05 秒真实睡眠（须移到 mid/slow 或改事件驱动）：
  0.100s at <TEMP>/cs053/s1_guards.py:87:sleeping_method
```

- 移除注入后 `rc=0`；探测钩子仍安装=`True`；直接探测样本：干净 `{'green_before_sleep': True, 'red_after_0_06s_sleep': True, 'green_after_reset': True}`。
- T024 分层运行入口：单模块清单 `rc=0`，`['Ran 13 tests in 0.002s', 'OK']`；清单缺失 `rc=1`，消息 `清单文件不存在: <TEMP>\t024_manifest_2n2mwear\one_module.txt.missing`；未登记模块 `rc=1`，消息 `以下模块未在 tests/tiers.py 登记，拒绝运行: ['tests.test_totally_unregistered_fake']`。

## 4. 行数红线与历史门槛（T034 / T035）

- 红线：Python 800 行 / Vue 1200 行（排除 `tests/**`）。
- 真实超限文件登记（只降不升）：`{'packaging/desktop.py': 931, 'scripts/maintenance/historical_recovery.py': 1161, 'webui/pipeline_exec_details.py': 826, 'webui/runners/recrawl_task.py': 807, 'webui/updater.py': 877}`（共 5 个，与实测一致）；`DiscoveryView.vue` 实测 1197 行未超线，登记=False。
- 边界：800 行未登记通过 `True`，801 行未登记报红 `False`（`+ [] : 行数红线或超限债务棘轮未通过`）；1200 行未登记通过 `True`，1201 行未登记报红 `False`（`+ [] : 行数红线或超限债务棘轮未通过`）。
- 5 个超限文件加一行测试：真实棘轮文件对照 `{'packaging/desktop.py': {'actual': 931, 'baseline': 931, 'ok': True}, 'scripts/maintenance/historical_recovery.py': {'actual': 1161, 'baseline': 1161, 'ok': True}, 'webui/pipeline_exec_details.py': {'actual': 826, 'baseline': 826, 'ok': True}, 'webui/runners/recrawl_task.py': {'actual': 807, 'baseline': 807, 'ok': True}, 'webui/updater.py': {'actual': 877, 'baseline': 877, 'ok': True}}`（基线=实测）。
- T035 历史门槛删除：`test_zhitong_boundaries.py` 现 222 行，无 600 行门槛=`False`、无 `git show` 行数锁=`False`；剩余 9 个用例聚焦运行 `rc=0`、`['Ran 9 tests in 0.394s', 'OK']`。

## 5. 模板库排除名单与遮蔽反事实（T022）

| 场景 | 运行数 | 结果 | 失败用例数 | 模板复制次数 | 说明 |
|---|---:|---|---:|---:|---|
| `index_clean_no_prewarm` | 1 | 通过 | 0 | 0 | 干净基线（无预热门，排除名单生效） |
| `index_drop_excluded` | 1 | 失败/报红 | 1 | 0 | 删掉一条索引迁移 + 保持排除名单 → 真实抓红（模板未遮蔽） |
| `index_drop_no_exclusion` | 1 | 通过 | 0 | 1 | 反事实：同一故障但把 `test_indexes` 移出排除名单 → 预热门模板把故障遮蔽成通过（证明排除名单必要） |
| `nonexcluded_control` | 6 | 通过 | 0 | 6 | 非排除模块 6 个用例各自建库 → 6 次复制模板，全过 |
| `m28_clean` | 55 | 通过 | 0 | 0 | 迁移 28 相关 55 条干净基线 |
| `m28_drop_excluded` | 55 | 失败/报红 | 3 | 0 | 删掉迁移 28 建表语句 → 3 条迁移用例变红 |
| `backup_clean` | 3 | 通过 | 0 | 0 | 迁移前备份门 3 条干净基线 |
| `backup_gate_fault` | 3 | 失败/报红 | 2 | 0 | 破坏备份版本门 → 2 条备份门用例变红 |

- 变红用例名：
  - `index_drop_excluded`: `['IndexExistenceTests.test_cleanup_expired_jobs_uses_index_on_expires_at']`
  - `m28_drop_excluded`: `['Migration28SchemaTests.test_migration_27_to_28_keeps_existing_rows_and_creates_no_history', 'Migration28SchemaTests.test_migration_28_adds_lifecycle_tables_column_and_indexes', 'Migration28SchemaTests.test_migration_28_is_idempotent_and_new_history_tables_enforce_foreign_keys']`
  - `backup_gate_fault`: `['MigrationBackupTests.test_backup_gate_uses_latest_registered_version', 'MigrationBackupTests.test_backup_target_naming_keeps_legacy_28']`

## 6. 只改表面不变红（T030 / T032 / SC-003）与前端平台注册守卫（T056）

在隔离沙箱中先跑未变异基线，再逐类修改真实产品/前端文件后运行测试，跑完逐字节恢复并断言恢复一致：

| 用例 | 类型 | 目标用例数 | 变红数 | 结果 | 耗时 |
|---|---|---:|---:|---|---:|
| `clean_be_baseline` | 后端干净基线 | 214 | 0 | 通过 | 15.27s |
| `clean_fe_baseline` | 前端干净基线 | 652 | 0 | 通过 | 63.078s |
| `be_product_copy` | 改产品文案（start.bat/pyproject/README） | 66 | 0 | 通过 | 12.67s |
| `be_frontend_copy_backend` | 改界面无障碍/标题文案（后端源码断言检查） | 6 | 0 | 通过 | 4.89s |
| `be_css_backend` | 改 styles.css 视觉数值（后端检查） | 3 | 0 | 通过 | 5.41s |
| `be_split` | 拆分后端文件（抽 helper 到新模块） | 27 | 0 | 通过 | 3.08s |
| `be_rename` | 重命名后端内部函数 | 125 | 0 | 通过 | 4.59s |
| `fe_copy` | 改界面文案（NoticeBar/AiSettingsDialog） | 56 | 0 | 通过 | 29.203s |
| `fe_css` | 改 styles.css/组件 scoped CSS/DiscoveryView.css 数值（17 个前端 spec） | 548 | 0 | 通过 | 82.953s |
| `fe_split` | 拆分前端文件（platformRegistry 样式表抽新文件） | 337 | 0 | 通过 | 49.406s |
| `fe_rename` | 重命名前端内部函数（jobFeedback 局部函数） | 48 | 0 | 通过 | 3.328s |

- 汇总：11/11 全部通过（`all_ok = True`）；干净基线 214（后端）+ 652（前端）全过，证明沙箱环境自身无假红。
- T056 前端平台 URL 规范化登记守卫：干净 `rc=0`（3 条通过）；临时删掉 `zhitong: normalizeZhitongUrl,` 后 `rc=1`，2 条用例变红：

```text
src/__tests__/platformCoverage.spec.ts::frontend platform registry consistency and URL normalizers (Spec 053 T056) > every platform URL case canonicalizes via safeCanonicalUrl (branch normalizer registration intact)
src/__tests__/platformCoverage.spec.ts::frontend platform registry consistency and URL normalizers (Spec 053 T056) > zhitong and qiancheng register branch URL normalizers explicitly
```

- 恢复后 `rc=0`（全绿）。

## 7. 打包与发布脚本实测（T062 / T063 / T065）

- PowerShell 7 解析校验（全部 `PARSE_OK`）：
  - `packaging/build_exe.ps1`: rc=0, PARSE_OK
  - `scripts/release_check.ps1`: rc=0, PARSE_OK
  - `scripts/publish_mirror.ps1`: rc=0, PARSE_OK
- T062 `build_exe.ps1` 隔离状态断言（9 项）：`{'default_clean': True, 'zero_byte_restore': True, 'custom_bytes_restore': True, 'created_then_removed': True, 'force_rule': True, 'pyi_invocation_contract': True, 'deps_self_heal': True, 'deps_install_failure': True, 'non_windows_platform_gate': True}`，全过=`True`。
- T065 `release_check.ps1` 11 项清单/版本/产物检查：全过=`True`；原六段保留：`{'tag_discipline': True, 'version_consistency': True, 'frontend_rebuild': True, 'repo_hygiene': True, 'whitespace': True, 'artifact_check': True}`；11 项检查明细：`{'valid_full_passes': True, 'win_stale_fails_with_path_and_field': True, 'mac_stale_fails_with_mac_field': True, 'win_ne_target_fails': True, 'latest_ne_target_fails_with_latest_field': True, 'bad_fmt_fails': True, 'bad_latest_format_fails': True, 'missing_file_fails_with_path': True, 'bad_json_fails': True, 'preflight_prev_snapshot_passes_without_flag': True, 'local_no_manifest_passes': True}`。
- 发布流水线任务依赖：`release-preflight` 位于 `build-exe` / `build-dmg` 之前（含传递依赖）：`{'build-exe_all_needs': ['release-preflight', 'test-gate', 'test-gate-windows'], 'build-dmg_all_needs': ['release-preflight', 'test-gate', 'test-gate-windows'], 'publish-mirror_all_needs': ['build-dmg', 'build-exe', 'release-preflight', 'test-gate', 'test-gate-windows'], 'publish-release_all_needs': ['build-dmg', 'build-exe', 'publish-mirror', 'release-preflight', 'test-gate', 'test-gate-windows'], 'preflight_reaches_build_exe': True, 'preflight_reaches_build_dmg': True}`。
- 说明：`s3_ps_results.json` 中 `T062_cases` 的中文文本输出断言因采集端 GBK 解码出现乱码（状态断言与文件字节断言不受影响且 9/9 全过）；中文错误消息已在真实 PowerShell 7 运行中逐项确认，`T062_all_pass` 字段按状态断言 `T062_state_all_pass=true` 为准，不虚报文本断言。

## 8. 真实本地端到端（真实入口 + 真实浏览器，补充证据）

- 启动方式：项目正式入口 `webui/app.py`（Flask 真实服务，监听 `127.0.0.1:5000`），状态目录通过 `CAREER_SCOUT_STATE_DIR` / `BOSS_WEBUI_STATE_DIR` 指向临时隔离目录（不触碰正式 `~/.career-scout/webui/webui.db`）。
- 真实 HTTP 接口检查：**11/11 通过**（`all_ok=True`）：
  - PASS `server_ready`: `"HTTP 200 /api/session"`
  - PASS `index_html_served_with_hashed_assets`: `{"status": 200, "has_js": true, "has_css": true, "no_remote": true}`
  - PASS `session_ok`: `{"status": 200, "session": {"status": "ok", "build_hash": "7c92a884d901", "version": "1.11.0", "runtime_mode": "source"}, "cookies": ["boss_local_session"]}`
  - PASS `platforms_registry`: `{"status": 200, "keys": ["boss", "zhilian", "zhitong", "qiancheng"]}`
  - PASS `filter_labels_boss`: `{"status": 200, "keys": ["ok", "platform", "schema_version", "enabled_for_new_tasks", "fields"]}`
  - PASS `options_boss_cities`: `{"status": 200, "city_count": 374}`
  - PASS `advanced_settings_get`: `{"status": 200, "selection": "custom"}`
  - PASS `advanced_settings_write_read_roundtrip`: `{"post_status": 200, "post_ok": true, "get_delay": 9.5}`
  - PASS `isolated_state_persisted`: `{"settings_file": "<TEMP>\\cs053\\e2e_state\\advanced_settings.json", "file_delay": 9.5, "db": {"db_meta": [[1, "live"]], "tables": 66, "config_tables": {"advanced_config_state": 1, "mode_`
  - PASS `invalid_custom_config_rejected`: `{"status": 400, "body": {"ok": false, "error_code": "invalid_request", "error": "缺少必填字段: ['detail_batch_size', 'detail_interval', 'detail_reset_every', 'detail_batch_cooldown', 'screen_batch_size', 'screen_concurrency', `
  - PASS `unauthenticated_write_rejected`: `{"status": 403, "body": "{\"error\":\"\\u7f3a\\u5c11\\u6709\\u6548\\u7684\\u672c\\u5730\\u4f1a\\u8bdd\\u4ee4\\u724c\"}\n"}`
- 真实浏览器（IDE 内置浏览器）用户视角：`all_ok=True`：
  - PASS `open_home`: Title=Career Scout 工作台; 22 interactive refs; 4 platform tabs (BOSS/智联/智通/前程); upload resume flow visible
  - PASS `open_settings_menu`: 点击 设置 后出现 6 个菜单项: AI 设置/浏览器与账号/环境检查/日志/检查更新/GitHub 仓库
  - PASS `open_env_check`: 点击 环境检查 打开弹窗，按钮由 检查中… 变为 重新检查，展示真实检测结果: 找到 Chrome/Edge、专用浏览器未启动、AI Key 未配置、~/.career-scout 可写、webui/dist 存在、Python 依赖 requests/websocket 可导入
  - PASS `close_dialog`: Escape 关闭环境检查弹窗，页面保持正常
- 清理：浏览器页签已关闭；服务进程已停止，端口 5000 已确认关闭；隔离状态目录随后整体清理。
- **未执行**（按 `spec.md` Verification Scope 明确报告）：真实 GitHub 推 tag / Release 上传 / 生产镜像 SSH 上传 / 转公有 / 分支保护 / 改写 Git 历史。
