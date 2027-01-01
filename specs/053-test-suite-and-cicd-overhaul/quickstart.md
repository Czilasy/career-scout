# Quickstart: 运行与验证命令

命令分两类：**当前可用**（实施前就能跑）与 **实施后可用**（本 Spec 交付后才存在）。不要在执行前假设后者已存在。

## 一、当前可用

### 记录基线耗时（全 Spec 只跑一次）

```powershell
$env:TEMP\full_before.txt   # 输出到系统临时目录，不要写项目根目录
uv run python -m unittest discover -s tests 2>&1 | Tee-Object -FilePath "$env:TEMP\full_before.txt"
```

跑完记下：总耗时、用例总数、失败数。这份数据是改动前后对比的唯一基线，后续不再重跑。

### 按模块计时（定位慢点，不跑全量）

```powershell
uv run python -m unittest tests.webui_app.test_webui_app_taskrun -v
```

### 前端测试与构建

```powershell
cd webui
npm test
npm run build
```

### 仓库卫生检查

```powershell
uv run python -m unittest tests.test_repo_hygiene
```

### 查数据库身份（避免误操作正式库）

```powershell
uv run python scripts/db_info.py
```

## 二、实施后可用

### 按层运行

```powershell
uv run python -m tests.run_tier fast    # 目标 ≤ 5 分钟，不碰库/浏览器/子进程/端口/真实等待
uv run python -m tests.run_tier mid
uv run python -m tests.run_tier slow
```

### 全量（导入方式已改为包内导入）

```powershell
uv run python -m unittest discover -s tests -t .
```

注意：`-t .` 必须配合 `tests/__init__.py` 使用，二者缺一不可。改动前 `-t .` 会报 `Start directory is not importable`。

### 三轴覆盖矩阵

```powershell
uv run python -m unittest tests.test_platform_coverage_matrix -v
uv run python -m unittest tests.test_entry_coverage_matrix -v
uv run python -m unittest tests.test_state_coverage_matrix -v
```

### 测试自身守卫

```powershell
uv run python -m unittest tests.test_test_health -v
```

### 架构边界（树干零平台名棘轮）

```powershell
uv run python -m unittest tests.test_architecture_boundaries -v
```

### 历史敏感信息扫描

```powershell
uv run python scripts/scan_git_history.py
uv run python scripts/scan_git_history.py --since HEAD~50   # 只扫最近提交
```

输出只含文件、行号、规则名，不回显命中内容。

### 版本一致性（发布前置）

```powershell
pwsh scripts/release_check.ps1 -Version 1.10.4
```

检查项：各版本文件互相一致、标签版本与项目版本一致、产物文件名与版本一致、镜像清单条目与版本一致。

### 本地打包验证（Windows）

```powershell
$env:CAREER_SCOUT_MIRROR_HOST = "镜像地址"
pwsh packaging/build_exe.ps1
```

镜像地址由环境变量注入；不设则跳过注入，包内不含镜像配置，走 GitHub 兜底。

## 三、验收时需要产出的四类证据

1. **全盘审计报告**：五类条目数量与文件清单；4,089 与 3,752 差额的逐类归因。
2. **改动前后耗时对照**：同一机器、同一命令、干净全量，两次记录。
3. **删除自证记录**：每类删除至少一次故障注入，记录注入前后变红集合。
4. **矩阵报红证据**：故意制造一格缺失，保存报红输出。

## 四、注意事项

- 测试日志与临时产物一律写系统临时目录，禁止写项目根目录。
- 不要为了拿计时数据反复跑全量；本 Spec 只允许两次干净全量：改动前基线、链末确认。
- 发布流水线验收必须在真实 GitHub 环境执行，本地模拟不算。
- 转公有与分支保护是外部不可逆动作，需用户单独授权；本 Spec 只准备扫描脚本与配置。
