# Preconditions: 052 前程无忧接入前置（平台注册表收敛）

**Status**: 未实施。完成本文件全部 A 类项并通过验收后，才允许开始 052 的 T001。

**依据**: 051 完成了智通平台，但没有完成“接下一个平台”的脚手架；按 AGENTS.md“树干、树枝与树叶”的检验，当前树干仍有多处平台特例。052 若直接照抄，会把同样的特例再复制一遍。

## 1. 事实清单（已复核）

### A 类：装配脚手架（必须收敛，052 不应再改）

| # | 位置 | 现状 | 问题 |
|---|---|---|---|
| A1 | `webui/platforms_schema.py:17` | `KNOWN_PLATFORM_KEYS = ("boss","zhilian","zhitong")` | 平台键硬编码 |
| A2 | `webui/execution_config.py:433` | `_KNOWN_PLATFORM_KEYS = ("boss","zhilian","zhitong")` | 第二份平台键硬编码 |
| A3 | `webui/store_flow_core.py:12` | `FLOW_PLATFORMS = ("boss","zhilian","zhitong")` | 第三份平台键硬编码 |
| A4 | `webui/platform_input_adapter.py:180` | `_LAZY_INPUT_ADAPTERS = {"zhitong": ...}` | 平台能力懒加载字典 |
| A5 | `webui/ai_platform_adapter.py:429` | `_LAZY_AI_ADAPTERS = {"zhitong": ...}` | 平台能力懒加载字典 |
| A6 | `webui/app.py:267-286` | `if platform == "zhitong"` 构造 source | source 工厂 if 分支 |
| A7 | `webui/store.py:198`、`webui/store_migrations_v9.py:7` | 直接 import `webui.zhitong_migration` | 树干反向 import 树枝；删树枝后迁移崩 |
| A8 | 前端 `webui/src/types.ts`、`discovery.ts`、`parallelFilterMapping.ts`、`jobFeedback.ts`、`App.vue`、`useSearchDraftSlots.ts`、`discoveryResultSource.ts`、`useLocationDraft.ts`、`themes/base/theme.css` | `Platform` 联合类型、`PLATFORMS` 清单、显示名、档位映射、反馈白名单、外链降级、草稿槽位、结果来源、地区草稿、平台色各自硬编码 | 前端平台字面量分散 |

### B 类：功能挂载（保留显式扩展点，不追求零改动）

| # | 位置 | 说明 |
|---|---|---|
| B1 | `cross_platform_dedupe.py` | 去重对手表 |
| B2 | `app_support.py`、`search_packages.py` | 平台容量、配置包槽位 |
| B3 | `latest_round.py`、`store_runs.py` | 平台归属与默认值 |
| B4 | `pipeline_exec_chrome.py`、`frozen_browser_identity.py`、`account_round_robin_sources.py`、`settings_api.py` | 端口、profile、冻结身份、删除保护 |
| B5 | `results_api.py`、`result_history_api.py`、`result_export.py`、`result_feedback_backfill.py` | 结果、历史、导出、反馈 |
| B6 | `flow_service.py`、`flow_track_operations.py` | 选择集与轨道操作 |

B 类通过统一扩展点接入；新增平台时允许改 B 类扩展点，但不允许再新增分散特例。

## 2. 目标形态

- 新增 `PlatformSpec` 注册表（建议 `webui/platforms_registry.py` 或独立 `webui/platform_specs.py`），每项包含：
  `key`、`display_name`、`short_label`、`filter_schema`、`city_catalog`、`input_adapter`、`ai_adapter`、`source_factory`、`migration`、`profile_suffix`、`cdp_port`、`dedupe_peers`、`config_snapshot_key`。
- `platform_keys()` 从注册表派生；`KNOWN_PLATFORM_KEYS`、`_KNOWN_PLATFORM_KEYS`、`FLOW_PLATFORMS` 全部改为派生，删除三份手写元组。
- 两个 `_LAZY_*` 字典合并为注册表内的能力加载器；保留懒加载，避免循环导入。
- 迁移注册表：每个平台登记迁移模块；加载时按需 import；分支缺失时跳过并记录，不启动崩溃、不迁移崩溃。
- `app.py` source 工厂改为查注册表，不再 if/elif。
- 前端新增 `webui/src/platformRegistry.ts`：平台元数据、`Platform` 类型、显示名、平台色、档位映射加载器；各平台自己的映射放在 `webui/src/<platform>/`，公共文件只查注册表。

## 3. 规则口径（需确认）

AGENTS.md 的“新增平台无需改树干”在工程上需要一个明确例外，否则任何注册表方案都不成立。建议改为：

> 新增平台只允许改“唯一注册点”（`PlatformSpec` 注册表）；除注册点外，树干文件零改动。注册点本身是唯一允许的例外。

如果坚持字面零改动，则必须做动态发现（扫描 `webui/platforms_*.py` 或 entry points），并接受导入顺序、启动开销与循环导入风险。**我的建议是“唯一注册点”例外**，更可控、可测试。

## 4. 验收

1. **假平台测试**：在测试注册表中加入 `fixture_platform`，除注册项外不改任何树干文件，所有测试通过。
2. **删树枝测试**：删除 `webui/zhitong/` 后，服务启动、迁移、结果读取均不崩；迁移注册表跳过缺失分支并记录。
3. **树干扫描**：除注册表与测试 fixture 外，树干中不出现平台名、平台元组、平台码值。
4. **派生一致性**：三处平台键元组全部来自 `platform_keys()`，无重复手写清单。
5. **前端注册**：`Platform` 类型、`PLATFORMS`、显示名、平台色、档位映射从注册表/平台分支取得；加平台只改注册表 + 平台分支。
6. **老平台等价**：收敛前后 BOSS、智联、智通输出黄金样本差异为 0。

## 5. 与 052 的关系

- 本文件是 052 的**实施前置**，不是 052 的实现内容。
- A 类收敛完成后，052 只写 `webui/qiancheng/`、`scripts/qiancheng/`、前端 `webui/src/qiancheng/` 与注册表一行；B 类仍按 052 的 tasks 挂载。
- 如果 A 类不收敛，052 仍可运行，但 AGENTS.md 的检验一、检验三不成立，欠账会留给第五个平台。
