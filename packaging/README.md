# Career Scout 桌面版打包（Windows EXE / macOS DMG）

本目录存放 Career Scout 桌面版的打包配置。
源码模式（`python webui/app.py`）不受影响，桌面版是新增的发行路径。
本目录是打包发布操作手册；发布卫生规则以根目录 `AGENTS.md` 为准。

用户首次运行指引（Chrome/Edge、WebView2、首次启动解压延迟、macOS Gatekeeper、数据目录与常见排错）以根目录 `README.md`「桌面版」为准，本手册不重复维护用户指引。

## 文件说明

| 文件 | 作用 |
|---|---|
| `desktop.py` | 桌面壳入口（跨平台：pywebview + Flask + 单实例 + 窗口记忆） |
| `career_scout.spec` | Windows PyInstaller 打包清单 |
| `build_exe.ps1` | Windows 一键构建脚本 |
| `career_scout_macos.spec` | macOS PyInstaller 打包清单（.app） |
| `build_dmg.sh` | macOS 一键构建脚本（.app → .dmg） |

## 构建前置

- **操作系统**：Windows 10/11（WebView2 运行时预装或可从系统更新获得）；`build_exe.ps1` 会断言 Windows 平台，`build_dmg.sh` 会断言 macOS 平台
- **Python**：≥ 3.10（本地实测 3.11.15）
- **Node.js**：≥ 20（构建前端）
- **uv**：Python 包管理器
- **打包依赖**：缺失时脚本自动执行 `uv pip install pyinstaller pywebview` 补齐
  （窗口状态记忆与关闭时任务取消依赖 pywebview 6.x 的事件 API）
- **更新镜像地址（可选）**：打包前设置环境变量 `CAREER_SCOUT_MIRROR_HOST`（或 `MIRROR_HOST`），脚本会临时写入 `webui/mirror_host.txt` 供安装包内更新器读取，构建结束恢复原状；未设置时跳过注入且不报错，镜像地址不再写死在脚本里

## 构建步骤

在项目根目录执行：

```powershell
pwsh packaging/build_exe.ps1
```

脚本会自动：

1. 断言 Windows 平台，并从 `pyproject.toml` 读取版本号
2. 使用最新源码现场构建前端（`npm ci` 仅依赖缺失时执行 + `npm run build`），产物不入库
3. 校验 `PyInstaller` 与 `pywebview` 可导入，缺失时自动安装
4. 按环境变量注入 `mirror_host.txt`（可选），执行 `uv run --project <项目根> --no-sync python -m PyInstaller` 按 `packaging/career_scout.spec` 构建（工作目录放在唯一系统临时目录，避免仓库内 `packaging/` 包名干扰）
5. 将 `dist/CareerScout.exe` 重命名为 `.release/CareerScout-v{version}.exe` 并生成 `.sha256`
6. 清理 `build/` 与 `dist/` 等中间目录并恢复 `mirror_host.txt` 原状

成功后输出产物绝对路径。同名产物已存在时需显式加 `-Force` 才允许覆盖。

## 产物位置

`.release/CareerScout-v{version}.exe`（如 `CareerScout-v2.4.0.exe`）

## 常见排错

### 杀毒软件误报

PyInstaller onefile 产物可能被部分杀软误报，属外部因素，本项目不处理。
如需验证，可自行构建后用 VirusTotal 比对，或改用源码模式运行。

### 打包依赖自动安装失败

脚本默认会自动安装缺失的 `pyinstaller` / `pywebview`；若因网络或镜像源失败，可手动执行后重试：

```powershell
uv pip install pyinstaller "pywebview>=6.0"
```

pywebview 必须 ≥ 6.0（窗口事件 API `window.events.closing` 自 6.0 引入；
旧版本下窗口状态记忆与关闭时任务取消会静默失效，desktop.log 会有提示）。

### WebView2 运行时缺失

Windows 11 预装；少数 Windows 10 设备可能未预装。

检测方法（注册表，`pv (REG_SZ)` 值存在且 > 0.0.0.0 即已安装）：

```
HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}
HKCU\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}
```

缺失时下载安装：<https://developer.microsoft.com/microsoft-edge/webview2/>

### 前端构建

发布脚本会用最新源码现场构建前端（产物不入库）；若需手动构建：

```powershell
cd webui
npm ci
npm run build
```

### 缺少 hiddenimports

实际构建若报 `ModuleNotFoundError`，在 `career_scout.spec` 的 `hiddenimports`
列表中补上缺失模块名，重新执行构建脚本。

## Release 发布流程

### 云端一键双平台发布（推荐）

推 `v{version}` tag 即触发 `.github/workflows/release-macos.yml`（工作流显示名 `release`），全程无人工操作；推 tag、上传与创建 Release 仍须先取得维护者明确授权。

1. `release-preflight`（**构建之前**最先执行）：核对标签版本与项目版本一致，预跑 `scripts/release_summary.py` 确认 CHANGELOG 本版本摘要可生成，按需拉取远端镜像清单快照（不可达时写 `{}` 快照），并运行 `scripts/release_check.ps1`（标签纪律、各文件版本一致、前端重建、仓库卫生、空白检查、镜像清单条目与产物文件名版本一致）。
2. 测试门禁（两门禁并行、全绿才放行构建）：`test-gate`（Linux 后端全量 `uv run python -m unittest discover -s tests -t .` + 前端测试）与 `test-gate-windows`（Windows 平台差异子集 `tests/windows_platform_subset.txt`，覆盖在 Linux 跳过的 Win32 专属用例）。
3. `build-exe`（Windows 云端）与 `build-dmg`（macOS 云端）均 `needs: [test-gate, test-gate-windows]` **并行构建**：各自注入 `vars.MIRROR_HOST` 作为包内镜像地址，生成安装包与 `.sha256` 并自检（两个打包脚本均切到临时工作目录运行 `uv run --project <项目根> --no-sync python -m PyInstaller`，避免仓库 `packaging/` 包遮蔽 PyPI `packaging`）。
4. `publish-mirror`（仅 `push` tag 触发且两个包都成功后、挂 Release **之前**执行）：先本地预演合并 `win`/`mac` 清单，再检查 `vars.MIRROR_HOST`/`vars.MIRROR_USER`/`vars.MIRROR_PATH` 与 `secrets.MIRROR_SSH_KEY`/`secrets.MIRROR_KNOWN_HOSTS` 五项镜像配置——任一缺失立即失败退出（不跳过、不 `continue-on-error`）。随后调用 `scripts/publish_mirror.ps1 -Version <v> -RequireAllPlatforms` 并行 `rsync` 断点续传上传两包（失败自动续传重试，远端无 `rsync` 回退 `scp` 有限重试）并逐个远程核对 SHA256，全部一致后在服务端单个 Python 进程内用自包含标准库脚本合并两平台条目并一次原子替换 `$MIRROR_PATH/manifest.json`，最后回读远端 `http://<MIRROR_HOST>/manifest.json` 确认 `latest` 与 `win`/`mac` 均指向本次版本（该作业超时上限 120 分钟）。
5. `publish-release`（仅 `push` tag 触发，`needs: publish-mirror`）：下载两包，核对四个文件齐全且 `sha256sum -c` 通过，从 `CHANGELOG.md` 对应版本提取正文作为 `body_path`，再把 EXE、DMG、各自 `.sha256` 与 CHANGELOG 正文说明**一次挂到同一个 GitHub Release**；任一平台构建失败或镜像同步失败都不会发布 Release 或半套资产。

手动触发 `workflow_dispatch` 只跑 `release-preflight`（含 `-SkipTagCheck`）、测试门禁与双平台构建自检，不推镜像、不建 Release，避免跨渠道半发布。

镜像凭据（Windows 与 macOS 共用同一套）：
- `vars.MIRROR_HOST` / `vars.MIRROR_USER` / `vars.MIRROR_PATH`
- `secrets.MIRROR_SSH_KEY` / `secrets.MIRROR_KNOWN_HOSTS`（固化主机指纹，非交互登录）

服务器侧前置（只要求标准系统工具，无需预置 Python 脚本）：远端已安装 `python3` 与 `sha256sum`；`MIRROR_USER` 对 `MIRROR_PATH` 目录有写权限（脚本在该目录做临时文件原子替换）；`MIRROR_PATH` 是 Nginx 对外以 `http://<MIRROR_HOST>/manifest.json` 提供的站点根目录。

GitHub Release 正文从 `CHANGELOG.md` 对应版本整段提取（与 CHANGELOG 条目文字一致）；镜像 `release_items` 摘要经 `scripts/release_summary.py` 从 CHANGELOG 提取（3～8 条、每条不超过 30 字硬把关）。注：当前 `AGENTS.md` 写作规范写「3～6 条封顶」而 `release_summary.py`/`.github/release-template.md` 用「3～8 条」，两套既有条数口径与 `CHANGELOG.md` 现有 1.11.0 条目（18 条）未在本次擅自改动，留待用户确认统一口径（已记入交付报告未决项）。

### 本地手动构建与收口（备用路径）

1. 本地构建 EXE：`pwsh packaging/build_exe.ps1`，确认 `.release/` 下产物可启动。
2. 本地收口验证：`pwsh scripts/release_check.ps1 -Version {version} -RequireArtifact`（不跑全量测试；如需同时校验本地镜像清单快照，加 `-MirrorManifestPath <manifest.json>`，加 `-RequireManifestVersion` 可要求清单 `latest` 与各平台条目都等于 `-Version`）。
3. 本地同步镜像：`pwsh scripts/publish_mirror.ps1 -Version {version} -Host_ <镜像地址> -User <账号>`（参数也可由同名环境变量 `MIRROR_HOST`/`MIRROR_USER`/`MIRROR_PATH` 替代；本地发 Windows 单平台不传 `-RequireAllPlatforms` 即可，只合并本地存在的平台条目并在服务端一次原子写入清单；临时私钥与 `known_hosts` 均以 UTF-8 无 BOM 写入并在 `finally` 清理）。

## 应用内更新（v2.5.0 起）

桌面版内置检查更新：启动时优先查国内更新镜像 manifest（未注入镜像地址时查 GitHub latest release），
发现新版顶栏提示 → 应用内下载（进度条 + SHA256 强制校验）→
点「立即重启完成更新」自动替换并拉起新版（quitAndInstall 模式）。

发布约束：

- Release 与镜像必须附各产物的 `.sha256` 文件，否则用户端拒绝自动安装（降级为引导浏览器下载）；
- 镜像清单中某平台包版本与 `latest` 不一致时，客户端会回退 GitHub 复核，不会把旧平台包当成新版本安装；
- 源码模式（`python webui/app.py`）不提供应用内更新提示；更新代码请用 `git pull`，顶栏 GitHub 链接保留。

## macOS DMG 打包

### 构建方式（二选一）

- **CI 自动构建（推荐，维护者无需 Mac）**：推 `v{version}` tag 即与 Windows EXE 并行自动构建，两包一起挂到同一 Release 并同步镜像。工作流定义在 `.github/workflows/release-macos.yml`。
- **本地 Mac 构建**：

  ```bash
  bash packaging/build_dmg.sh
  ```

  前置：macOS ≥ 11、Python ≥ 3.10、Node.js ≥ 20、uv。
  脚本自动：断言 macOS → 读版本 → 构建前端（现场构建）→ 安装打包依赖（缺时）→
  按环境变量 `CAREER_SCOUT_MIRROR_HOST`（可选）注入镜像地址 →
  PyInstaller 产出 `CareerScout.app` → `hdiutil` 打包为 `.release/CareerScout-v{version}.dmg` 并恢复原 `mirror_host.txt`。

### 产物形态

- `.app`（onedir）而非 onefile：macOS GUI 应用不支持 PyInstaller onefile。
- 架构跟随构建机（macos-latest = arm64，覆盖所有 Apple Silicon Mac）。
  PyPI 上部分依赖（如 markupsafe）只有单架构 wheel，无法构建
  universal2；如需 Intel Mac 版，在 x86_64 环境重跑同一脚本即可。

### 用户首次打开（未签名应用）

macOS 首次打开被 Gatekeeper 拦截时的处理方式、前置条件与数据目录，见根目录 `README.md`「桌面版」章节；本手册只保留构建与发布所需信息。

## 免责声明

本项目为学习研究用途的开源工具，EXE/DMG 仅为构建产物，不改变开源性质。
打包配置（壳源码、spec、构建脚本、CI 工作流、本文档）全部入库，
任何人可自行构建验证。
