# Research: 测试体系全面化与 CI/CD 工程改进

本文件记录实施前已验证的事实与关键决策依据。凡是标「实测」的，都是本轮实际跑过或扫描过；标「待实测」的，实施时必须现场测量再引用。

## 决策 1：模板库方案可行，收益 23 倍

**实测**（Python 3.11，Windows，三次取中位）：

| 方式 | 耗时 |
|---|---|
| 全新建库（跑满 42 步迁移） | 558.9 ms |
| 复制模板 + 打开 | 24.3 ms（其中复制本身 1.0~1.5 ms） |

模板特征：802,816 字节、65 张业务表、迁移表 42 行。

**结论与约束**：

1. 复制后能被正常打开读写，表数与 `db_meta` 全部正常。
2. **只复制 `.db` 文件是安全的**：`webui/store.py:156` 开了 WAL，但模板构造结束时会话已全部关闭，SQLite 已 checkpoint 并删除 `-wal` / `-shm`。稳妥做法仍是建完模板后显式 `PRAGMA wal_checkpoint(TRUNCATE)` 并断言无残留文件。
3. **坑一：权限继承**。若模板设为只读再用 `shutil.copy2`，副本会继承只读位，打开即报 `attempt to write a readonly database`。必须用 `copyfile` 后显式 `os.chmod(dst, 0o666)`（已实测可行）。
4. **坑二：环境标记被烤进模板**。`db_meta.env` 由路径与 `CAREER_SCOUT_ENV` 推断，且用 `INSERT OR IGNORE` 写入，副本不会重算。建模板时必须显式设 `CAREER_SCOUT_ENV=test`，否则临时路径会被判成 `live`。
5. **必须排除的用例**：迁移与回填类（`tests/webui_store/test_store_migrations.py` 等）走完整建库路径，验证方式为「删掉一条迁移语句后它们仍变红」。
6. 并发安全：模板只读、每用例复制到独立路径，实测两份副本互不可见。

## 决策 2：改变测试模块导入方式可行，且修掉一个现存问题

**实测**：

- 现状 `-t .` 直接报 `ImportError: Start directory is not importable`。
- 增加空的 `tests/__init__.py` 后，`-t .` 可正常收集。
- 用例收集数三组完全一致：默认 4089、有 `__init__` 默认 4089、有 `__init__` 加 `-t .` 4089。
- 无阻断风险：全仓无 `mock.patch("test_xxx.xxx")`，无 `import test_*`；`sys.modules` 命中的都是 `scripts.boss_cdp_raw`，与测试模块名无关。
- **顺带修掉一个现存问题**：当前无 `__init__.py` 时，`from tests.test_workbench_fixtures import ...` 会让同一文件以两个模块名各导入一次（实测 `sys.modules` 中同时存在 `test_workbench_fixtures` 与 `tests.test_workbench_fixtures`）。改 `-t .` 后统一。
- 子目录 `__init__.py` 齐全，包结构完整。
- `tests/__init__.py` 不被 `.gitignore` 忽略，必须随改动提交，否则卫生测试的未跟踪文件门禁失败。

**连带改动**（命令出现的位置）：`.github/workflows/ci.yml:50,99`、`.github/workflows/release-macos.yml:59`、`README.md:238`、`AGENTS.md:39`。

**兼容性**：`tests/test_public_assets.py:34-42` 用 `assertIn` 断言 `ci.yml` 含 `uv run python -m unittest discover -s tests`；加 `-t .` 后它仍是子串，断言不会挂。

## 决策 3：4,089 与 3,752 的 337 项差额必须查明

`unittest` 收集到 4,089 项，用户报告实际执行 3,752 项。差额 337 项不能略过，它本身就是「全盘审计」要回答的问题。已知可能来源（待逐个排除）：

- 条件跳过（15 处平台跳过，非 Windows 环境会跳，但本机是 Windows）
- 被装饰器或父类覆盖导致同名方法被吞
- 方法名不是 `test` 前缀
- 文件因缺少 `__init__.py` 或路径问题未被发现（改 `-t .` 后应已统一）
- 类未被继承或 `__test__` 标记

实施时以「收集数 − 执行数」逐类对账，写进交付报告。

## 决策 4：行数红线归位到仓库卫生检查

散落位置：`test_047_split_compat.py`、`test_047_runtime_boundaries.py`、`test_048_task_continue_split_compat.py`、`test_b096_final_review.py`、`test_zhitong_boundaries.py`。

**必须带棘轮**：实测当前只有 **2 个**文件真正超线——`scripts/maintenance/historical_recovery.py` 1043 行、`webui/pipeline_exec_details.py` 806 行。AGENTS.md 点名的其余文件实测未超（653 / 707 / 773 / 694 / 776 行，`DiscoveryView.vue` 1197 行仍在 1200 以内）。直接写「≤800」不会全红，但仍要登记这 2 个文件的当前行数作棘轮，防止继续恶化。

**同时要删掉一条比红线更严的历史基线**：`test_zhitong_boundaries.py` 里有一条按历史基线限制 `DiscoveryView.vue` 行数的断言，任何合法功能追加都会红。红线只认 1200。

## 决策 5：树干零平台名改为棘轮

**实测**：`webui/*.py` 中 95 个文件、636 次命中平台名，连迁移模块里的默认值 `DEFAULT 'boss'` 都在树干。

要求清零必须改产品代码，与「只动测试侧」冲突。改为基线棘轮：登记 636 与命中分布，此后只许减少；新增平台名直接红。

## 决策 6：迁移版本号唯一性只约束非零值

**实测**：两个平台的 `migration_version` 均为 0，表示「无需迁移」。若一律要求唯一，会报假冲突。规则改为：非零版本号必须全局唯一，0 不参与。

## 决策 7：打包数据文件确实缺两个，属真缺陷

**实测**：

- `data/` 下 8 个 json，`packaging/career_scout.spec:123-143` 收集 6 个。
- 缺 `zhilian_districts.json` 与 `boss_business_districts.json`。
- **运行时确实读取**：`webui/location_catalog.py:17-18` 定义了两个路径常量并加载。
- `051` Spec 的 research 已记录该问题但当时未修。

判定：真实打包缺陷。打包后区/商圈数据只能走运行时联网兜底。修法是在 spec 的 datas 里补两行，风险极低，属修缺陷而非扩范围。

## 决策 8：矩阵维度分三级，阻断项上线时必须全绿

- **阻断**：当前 4 个平台都能通过，红了就是真问题
- **报告**：当前先天不满足（例如某平台快照缺来源字段），只报告不阻断
- **棘轮**：允许存量，只许减少（树干平台名、超限文件行数）

理由：守卫上线时若一片红，会被当成噪音废弃。先天缺陷要暴露，但不能拦住所有工作。

## 决策 9：故障注入按类别抽样，不逐条执行

每处删除都注入一次故障需要 2×全量，数十处即数十小时，不可执行。改为按类别抽样：守字面、守存在性、一次性施工指令、已被行为测试覆盖，每类至少一次，结果登记。

## 决策 10：镜像沿用单主机多条目

现有客户端只认一个镜像地址（`webui/updater.py:73-74,363`），改双地址要动产品代码，与边界冲突。两个平台共用一个地址、一份清单、按平台键分条目即可满足「分别指向」。

## 决策 11：版本一致性检查已存在，只需前置

`tests/test_repo_hygiene.py:142-172` 已覆盖 pyproject、package.json、package-lock、uv.lock、README 等。需要补的是：标签版本与项目版本一致、产物文件名与版本一致、镜像清单条目与版本一致，并把整组检查提到发布流程构建之前。

## 决策 12：真实等待只替换等待本身

产品代码中的节流与退避（AI 重试、抓取翻页、冷却、预检重试）是反风控规则，不能连守卫一起删。做法是替换等待调用、保留「等待时长被正确计算」的断言。保留少量真实超时用例放慢层。

`tests/sc015_viewport_check.py` 里的 sleep 不算问题：该文件不匹配 `test*.py`，`unittest` 从不执行它，属手动脚本。
