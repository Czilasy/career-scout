# Spec 053 CI/CD 工程与公开前置准备报告（批次 5：T060–T069，含 T067 清单）

**外部动作边界声明**：本报告与配套代码只完成流水线、打包脚本、发布检查脚本与扫描脚本准备。未推送任何提交或 tag，未创建 GitHub Release，未上传任何产物，未改写 Git 历史，未修改仓库可见性，未开启分支保护。真实 GitHub 环境发布验收与真实推 tag 验收按 `spec.md` Verification Scope **明确记为「未执行」**。本文所有命中位置一律以 `path:line: 规则名` 与行哈希呈现，绝不写入命中原文，避免报告自身造成敏感扫描自命中（本文件生成前已用 `scan_text` 内存自扫验证 0 命中）。

## 1. T060/T061 `ci.yml` 改造（FR-031 / FR-032）

触发器：`push`（`branches: ['**']` 与 `tags: ['v*']` 同时声明）、`pull_request: branches: [main]`、`schedule`（`cron: '0 18 * * *'`，UTC 每日 18:00，即北京时间次日 02:00）。

| 作业 id | 作业显示名（= GitHub check 名） | 实际 `if` 运行条件（与 `ci.yml` 一致） | runner | timeout | 内容 |
|---|---|---|---|---|---|
| `quick-check` | `quick-check` | `github.event_name == 'pull_request' || (github.event_name == 'push' && !startsWith(github.ref, 'refs/tags/'))` | `ubuntu-latest` | 10 min | `fetch-depth: 0`、`git config core.hooksPath hooks`、前端 `npm ci`（`setup-node` 开启 `cache: npm` + `cache-dependency-path: webui/package-lock.json`）+ `npm run build` + `npm test`、卫生 `uv run python -m unittest tests.test_repo_hygiene`、快层 `uv run python -m tests.run_tier fast` |
| `windows-platform-subset` | `windows-platform-subset` | 无 `if`：全部触发事件均运行，但永远只跑 12 模块子集、不跑后端全量 | `windows-latest` | 30 min | 开启 npm 缓存并 `npm ci` + `npm run build` 后运行 `uv run python -m tests.run_tier --include-file tests/windows_platform_subset.txt` |
| `full-suite` | `full-suite` | `github.event_name == 'schedule' || github.event_name == 'pull_request' || (github.event_name == 'push' && startsWith(github.ref, 'refs/tags/'))` | `ubuntu-latest` | 60 min | `set -o pipefail` 下 `uv run python -m unittest discover -s tests -t .` tee 到 `$RUNNER_TEMP/backend_full.log`，失败步骤 `if: failure()` 把 `FAIL:`/`ERROR:` 行汇总进 `$GITHUB_STEP_SUMMARY`；并跑 `npm test` |

- 字符串契约保留：`ci.yml` 含 `pull_request`、`npm ci`、`npm test` 与 `uv run python -m unittest discover -s tests -t .`（含历史断言子串 `uv run python -m unittest discover -s tests`）。
- 向 `main` 的每个 PR 上 `quick-check`、`windows-platform-subset`、`full-suite` 三个作业都真实执行（不被 `if` 跳过成 skipped），与第 5 节分支保护必需检查清单一一对应。FR-031 要求「打版本标签时运行全量」，故 tag push 保留在 `ci.yml` `full-suite` 触发条件中（与发布流水线自身门禁并存是规格明确要求的口径）。
- 快层在 CI 先构建前端 `dist` 再跑：`test_public_assets` 等模块断言前端产物存在；`quick-check` 配置了 `fetch-depth: 0` 与 `core.hooksPath hooks` 满足历史边界与卫生用例。`run_tier fast` 结束自动调用 `db_template.assert_no_fast_sleeps()` 抓真实睡眠。
- Windows 子集清单：`tests/windows_platform_subset.txt`（12 个模块，全部已登记在 `tests/tiers.py`，`run_tier.build_suite` 对未登记模块直接 `SystemExit` 拒绝）。

## 2. T062 `build_exe.ps1`、`build_dmg.sh` 与打包配置对齐（FR-036 / FR-037 / FR-038）

两平台打包脚本最终行为严格对齐（4 处 FR-038 差异全部闭环）：

1. 打包依赖自动安装与复检：`import PyInstaller, webview` 检测失败时自动 `uv pip install pyinstaller pywebview`（macOS 另补 `pyobjc-framework-Cocoa`/`pyobjc-framework-WebKit`），安装后再次复检导入，失败非零退出，无需人工预装、无交互提示。
2. 打包器调用方式统一（含历史 `98fecf3` 仓库 `packaging/` 包遮蔽修复同步到 macOS）：两脚本都切到**各自唯一的系统临时工作目录**（Windows `$env:TEMP\career-scout-pyi-<GUID>`；macOS `mktemp -d ${TMPDIR:-/tmp}/career-scout-dmg.XXXXXX/pyi`）作为 cwd，统一执行 `uv run --project <项目根> --no-sync python -m PyInstaller <绝对路径 spec> --noconfirm --distpath <项目根>/dist --workpath <临时 build 目录>`（两份 spec 的 `Analysis`/`pathex`/`datas`/图标均基于 `SPECPATH` 绝对路径，不受 cwd 影响）。构建结束 `build/`、`dist/` 中间目录均清理。
3. 镜像地址去硬编码：删除写死的旧镜像 IP 字面量，改从 `CAREER_SCOUT_MIRROR_HOST`（兼容 `MIRROR_HOST`）读取；未设置时输出跳过提示且不报错。
4. `mirror_host.txt` 字节级备份与恢复（trap/finally 前置安装）：
   - 两份 `.spec` 均在文件存在时把 `webui/mirror_host.txt` 打包到包根（`webui/updater.py` 原生读取）。
   - `build_exe.ps1` 在写入注入文件前以 `,([System.IO.File]::ReadAllBytes(...))`（防管道解包逗号）读取原文件字节，在 `try/catch/finally` 的 `finally` 中以 `[byte[]]@($mirrorPrior)` `WriteAllBytes` 原样恢复（原文件不存在则删除；0/1/N 字节均原样恢复，已实测），不受编码或末尾换行影响。
   - `build_dmg.sh` 在创建临时目录后立即定义 `cleanup_all` 并安装 `trap cleanup_all EXIT`（早于写 `mirror_host.txt` 和图标生成）：备份用 `cp -p` 原文件副本到临时目录，恢复用 `cp` 回拷（字节级一致含换行），原本没有该文件则删除；`BUILD_TMP` 空值有判空保护。
5. 平台前置断言与覆盖保护：Windows 断言 Windows 主机、macOS 断言 `uname` 为 Darwin；无 `Read-Host`、无提权、无证书签名、无本机绝对路径硬编码；`build_exe.ps1` 同名产物覆盖仍需 `-Force`（AGENTS 契约保留）。
6. macOS `.icns` 卫生处理：`build_dmg.sh` 记录构建前 `career_scout.icns` 是否已存在；仅当本次 `iconutil` 新生成（原先不存在）时在 `cleanup_all` 中删除，避免本地 Mac 构建留下未跟踪未忽略文件导致卫生测试 `test_no_untracked_non_ignored_files` 误红；若原本就存在则保留用户原文件。
- 打包数据文件（T063）：`packaging/career_scout.spec` 与 `career_scout_macos.spec` 均纳入 `zhilian_districts.json` 与 `boss_business_districts.json`，静态 `missing_packaging_entries` 对真实平台返回 `[]`。

## 3. T064 双平台统一发布流水线 `release-macos.yml`（FR-033 / FR-034 / FR-035 / SC-012 / SC-013 / SC-014）

- 文件路径保留 `.github/workflows/release-macos.yml`，workflow 显示名为 `release`；触发：`push` `tags: ['v*']` 与 `workflow_dispatch`，`permissions: contents: write`。
- 最终 7 个作业 DAG（与 YAML 中 `needs` 逐字一致）：
  1. `release-preflight`（无 `needs` 最先执行）：核对 tag 版本 == `pyproject.toml` 版本（不一致输出 `::error file=pyproject.toml` 并 `exit 1`）；新增预跑 `uv run python scripts/release_summary.py --version <ver>` 确保 CHANGELOG 更新摘要在构建前就能合法生成（不达标构建前即失败）；按需拉取远端 `manifest.json` 快照（配置了 `vars.MIRROR_HOST` 但拉不到时写 `{}` 快照供格式检查，首次发布无清单可兼容）；在构建之前执行 `pwsh scripts/release_check.ps1 -Version <ver>`（非 `push` 事件自动追加 `-SkipTagCheck`；有快照路径时追加 `-MirrorManifestPath`，不加 `-RequireManifestVersion`，因发布前线上清单仍指向旧版本）。
  2. 测试门禁双轨并行（均 `needs: release-preflight`）：
     - `test-gate`（`ubuntu-latest`）：后端全量 `uv run python -m unittest discover -s tests -t .` 与 `npm test`。
     - `test-gate-windows`（`windows-latest`）：`npm ci`/`npm run build` 后运行 `uv run python -m tests.run_tier --include-file tests/windows_platform_subset.txt`，把在 Linux 被保留跳过的 Win32 原语/窗口钩子测试真正跑起来再放行发布构建。
  3. `build-exe`（`windows-latest`）与 `build-dmg`（`macos-latest`）均 `needs: [test-gate, test-gate-windows]`，双门禁全过后**并行**云端构建，均注入 `CAREER_SCOUT_MIRROR_HOST: ${{ vars.MIRROR_HOST }}` 并开启 `setup-node` npm 缓存：
     - `build-exe`：运行 `pwsh packaging/build_exe.ps1`，核对 EXE 与 `.sha256` 记录一致后上传 artifact `CareerScout-windows-exe`。
     - `build-dmg`：运行 `bash packaging/build_dmg.sh`，`hdiutil verify` + 只读挂载检查 `.app`/二进制/`lipo`/`CFBundleShortVersionString == pyproject 版本`，生成 `.sha256` 并上传 artifact `CareerScout-macos-dmg`。
  4. `publish-mirror`（`needs: [build-exe, build-dmg]`，**无 `continue-on-error`**，**`if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/')`** 仅 tag push 执行）：
     - 下载两个 artifact 到同一 `.release/`；本地用仓库 `update_manifest.merge_manifest` 配合 `release_summary.py` 预演合并 `win`/`mac` 两条目并断言版本一致。
     - 检查 `MIRROR_SSH_KEY`、`MIRROR_KNOWN_HOSTS`（secrets）与 `MIRROR_HOST`、`MIRROR_USER`、`MIRROR_PATH`（vars）五项非空，任一缺失即 `exit 1` 硬失败。
     - 执行 `pwsh scripts/publish_mirror.ps1 -Version "$VER" -RequireAllPlatforms`，随后 `curl` 回读线上 `http://<MIRROR_HOST>/manifest.json`，断言 `latest`、`files.win.name`、`files.mac.name` 全部指向本次版本。
  5. `publish-release`（`needs: publish-mirror`，同样带仅 tag push `if`，带 `actions/checkout@v4`）：下载两个 artifact 到 `.release/`，核对四个文件存在且 `sha256sum -c` 通过（`.sha256` 内均为裸文件名，无末尾换行也已实测 GNU `sha256sum -c` 通过）；新增步骤用 Python 从 `CHANGELOG.md` 精确截取 `## [<ver>]` 至下一版本标题前的正文写入 `$RUNNER_TEMP/release_notes.md`（非空断言），传给 `softprops/action-gh-release@v2` 的 `body_path: ${{ runner.temp }}/release_notes.md`，并显式传 `tag_name: ${{ github.ref_name }}` 与四个文件 glob，`draft: false`、`prerelease: false`。
- 手动触发防半发布：所有测试门禁与双平台构建在 `workflow_dispatch` 上正常跑作构建自检，但 `publish-mirror` 与 `publish-release` 因 `if` 不执行，不会写生产镜像也不会在分支 ref 上误调 Release 创建，杜绝「镜像已更新而 Release 失败」的跨渠道半发布。
- US6 #5 防旧平台包当新版推送的四层保护：① 两包未全部构建成功不进入同步与发布；② `-RequireAllPlatforms` 要求本地 EXE 与 DMG 同时在场且先远程逐个核对两包 SHA256；③ 服务端自包含单进程内存合并两平台后一次原子写盘，消除半套窗口；④ 客户端 `webui/updater.py` `_check_mirror` 遇 `files.<plat>.name` 版本与 `latest` 不符时返回 `None` 回退 GitHub（已由新增行为测试锁定）。

## 4. T065 `release_check.ps1` 与 `publish_mirror.ps1` / `update_manifest.py` 契约复核

`release_check.ps1` 原六段原样保留：① 标签纪律（`-SkipTagCheck` 豁免）；② 版本一致（`bump_version.py --check`）；③ 前端重建（`ensure_frontend_sync.py`，不带 `--check` 时缺 `dist` 会自动 `npm run build`）；④ 仓库卫生（`tests.test_repo_hygiene`）；⑤ 空白检查（`git diff --check`、`git diff --cached --check`、`git status --short`）；⑥ `-RequireArtifact` 产物存在检查。

新增段与开关（本轮未再改动该文件）：产物文件名正则反解版本必须等于目标版本；传 `-MirrorManifestPath`（或环境变量 `CAREER_SCOUT_MANIFEST_PATH`）时核对清单 JSON、`latest` 格式、已存在的 `files.win`/`files.mac` 文件名格式与版本等于 `latest`（不存在平台跳过、`{}` 快照兼容），传 `-RequireManifestVersion` 进一步要求等于 `-Version`；`-RequireAllArtifacts` 可选核对双包及 SHA256。失败 `throw` 消息均含清单路径与 `files.<plat>.name` / `latest` 字段名。

`publish_mirror.ps1` 最终契约（第 2 轮审查后改为完全不依赖服务器预置 `.py`）：
- 参数/环境变量：`-Version`（或 `MIRROR_RELEASE_VERSION` 或 pyproject 版本）、`-Host_`/`MIRROR_HOST`、`-User`/`MIRROR_USER`、`-RemoteDir`/`MIRROR_PATH`（默认 `/var/www/career-scout`）、`-KeyPath`/`MIRROR_KEY_PATH`，开关 `-RequireAllPlatforms`（或 `MIRROR_REQUIRE_ALL_PLATFORMS=1`）。已移除原 `-ManifestScript` 参数。
- 临时私钥与 `known_hosts` 用 `System.Text.UTF8Encoding($false)` **UTF-8 无 BOM** 写入，`MIRROR_KNOWN_HOSTS` 存在时启用 `-oStrictHostKeyChecking=yes -oUserKnownHostsFile=...`，CI/注入模式启用 `-oBatchMode=yes`，均在 `finally` 清理。
- 上传与远程哈希核对：先 `scp` 上传所有待同步平台安装包及 `.sha256`（本地存在才带 `.sha256`），再逐个 `ssh ... sha256sum` 比对远端哈希与本地 `Get-FileHash` 完全一致，任一失败立即退出、不动清单。
- 自包含远端原子合并：把 `manifest_path`（由 `$RemoteDir` 规范化末尾 `/` 后拼接 `/manifest.json`，保证清单与刚上传的安装包同目录）、版本、`summary_base64` 与全部平台条目编码为 Base64 JSON 作单个参数传给 `ssh ... "python3 - '<payloadB64>'"`，多行 Python 脚本经 stdin 管道输入远端 `python3 -`（PowerShell 7 单字符串管道保留内部换行，已实测）。远端脚本只用 Python 标准库（`base64/copy/datetime/json/os/re/sys/tempfile`）：先校验版本格式、摘要 `version` 一致、条目数 3–8、每个产物文件名版本与目标版本一致，再读现有清单 `deepcopy` 内存合并所有平台并写 `latest`/`released`/`release_notes_version`/`release_items`/`release_notes`（`• ` 圆点格式与 `update_manifest.py` 完全一致），在同目录 `tempfile.mkstemp` 写 JSON 后 `chmod 0o644` + 单次 `os.replace` 原子替换（异常清理临时文件），落盘后重读断言。已用临时目录纯逻辑实测：单次 `os.replace` 调用、结果与连续调用 `update_manifest.merge_manifest` 逐字段相等、坏参数失败前不写盘且无 `.tmp` 残留。
- 远端前置与权限要求：远端需 `python3`、`sha256sum`；`MIRROR_USER` 对 `RemoteDir` 有写权限；`MIRROR_PATH` 为 Nginx 站点根目录（使 `curl http://<MIRROR_HOST>/manifest.json` 回读的就是刚原子替换的文件）。本地 Windows 单平台不传 `-RequireAllPlatforms` 时只合并存在的平台条目，保留远端 `mac` 旧条目。

## 5. T067 公开后分支保护配置清单（只列清单，未开启）

仓库可见性当前未改；分支保护**未开启**。转公有与开启分支保护属外部不可逆动作，须用户单独授权后按下面清单执行：

1. 保护分支：**`main`**。
2. 必需状态检查（Require status checks to pass before merging，严格按 `ci.yml` 的 `jobs.<id>.name` 填写）：
   - `quick-check`（向 `main` 的 PR 必运行）
   - `windows-platform-subset`（所有事件运行，PR 上必出现）
   - `full-suite`（向 `main` 的 PR 必运行）
   - **不要**把 `release-macos.yml` 的作业（`release-preflight`、`test-gate`、`test-gate-windows`、`build-exe`、`build-dmg`、`publish-mirror`、`publish-release`）加为 PR 必需检查——它们只在 `v*` tag 或 `workflow_dispatch` 触发，在 PR 上永不出现，加入后会让所有 PR 永久卡在等待状态。
3. 建议配套勾选：Require branches to be up to date before merging；Block force pushes 与禁止删除 `main`；Do not allow bypassing the above settings；可选 1 人 PR review 与仅允许 Squash 合并（个人仓库可按需取舍）。
4. 前置条件：先获用户授权把仓库转 public（或套餐支持分支保护），并在一次真实 PR 上确认上述 3 个 check 名在 GitHub Checks 列表原样出现后再保存。

## 6. T066 全历史敏感信息扫描脚本与校准台账

`scripts/scan_git_history.py` 实测 **218 行**（上限 ≤220）：经 `git rev-list --objects --all` 与 `git cat-file --batch` 流式读取全历史唯一文本 blob（跳过二进制、媒体/构建后缀与 >5MB 对象，分批 100 个写 stdin 防管道死锁），stdout 每行严格 `path:line: 规则名`，不回显命中内容；`--worktree` 只扫 `git ls-files` 已跟踪文件的当前磁盘内容；`--json-out` 只写路径、行号、规则名、行 sha256 指纹、命中次数与 `in_head_path`/`in_head_line`/`in_worktree_line` 布尔位，不写原文；`--fail-on-hit` 在有命中时退出 1。

规则覆盖（FR-039）：
- 凭据：`credential_api_key`（`sk-`/`sk-proj-` 加 20 位以上字母数字）、`credential_aws_access_key`（`AKIA` 加 16 位大写字母数字）、`credential_assignment`（常见密钥/口令变量名后接 `:`/`=` 与 16 位以上引号字符串）。
- 私钥：`private_key_block`（`PRIVATE KEY-----` 块头，匹配串分片构造防自命中）。
- 本地绝对路径：`local_windows_user_path`（盘符 Users 目录，负向前瞻排除占位用户名）、`local_project_path`（盘符项目目录）、`local_mac_user_path`（`/Users/<用户>/`），以及 `local_env_marker`（同行已命中路径规则时去重不重复计，该行仍在路径规则中报告）。
- 旧账号：`old_account_name`（默认历史旧别名分片拼接防自命中，支持 `CAREER_SCOUT_OLD_ACCOUNTS` 追加）。
- 内网/镜像地址：`internal_private_ip`（RFC1918 与链路本地段，白名单豁免唯一 SSRF 测试入参 `192` + `.168.1.1` 文档测试地址）与 `mirror_host_ip`（旧镜像公网地址分片拼接防自命中，支持 `CAREER_SCOUT_SCAN_EXTRA_IPS`）。

占位过滤与去重键的交叉审查修正（公开台账）：
- 初版未校准全历史命中 716 条；首轮校准过滤 4 类误报/重复（合成 `sk-` 测试口令、`demo-user` 类占位用户目录、SSRF 固定测试内网 IP、路径行同行 `local_env_marker` 重复信号）后曾得 **537** 条。
- 第 1 轮子代理交叉审查指出两处真实缺陷并修复：
  1. 去重键由 `(规则, 路径, 行号)` 改为 `(规则, 路径, 行号, 行 sha256)`，还原出被折叠的 **124** 条不同历史行：`537 + 124 = 661` 条。
  2. `_PLACEHOLDER_MARKS` 去掉裸 `12345`/`0000`/`567890`，收窄为测试合成前缀 `sk-super-`/`sk-never-`/`sk-secret-`（配合原有占位标记，只作用于赋值右侧取值或 `sk-` 令牌本身），含 `12345` 的非占位密码照常命中（已由行为测试锁定）。
- 校准后最终全历史结果：**661 条**，其中凭据类（`credential_api_key`/`credential_aws_access_key`/`credential_assignment`）与私钥类（`private_key_block`）命中均为 **0**；全部为旧账号名、历史本地路径或旧镜像 IP。

## 7. T068 处置清单（覆盖最终校准后全部 661 条命中，逐条三选一）

三选一分类汇总（基于最终 218 行扫描器对全历史 `git rev-list --objects --all` 的输出与当前磁盘文件精确行指纹重新核对）：

- **改当前文件：0 条待改（此前 HEAD 仍含的 2 处行已在工作树改毕）** — 661 条的 `in_worktree_line` **全部为 False**（当前工作树文件中已不存在任何一条命中行的原始内容）。其中 HEAD 已提交内容仍含原行的 2 条（`packaging/build_exe.ps1:71` 的 `mirror_host_ip` 与 `specs/021-large-file-split/quickstart.md:8` 的 `local_project_path`）已在当前工作树分别改为环境变量注入与 `cd <项目根目录>` 占位；尚未形成新提交是因为提交须用户单独授权。
- **需用户决定是否改写历史：661 条** — 全部命中的原始行内容只存在于 Git 历史提交对象中（其中 2 条也仍在未提交新修复前的 HEAD 快照里）。要从「全历史」扫描归零只能改写 Git 历史，而改写历史在 `spec.md` Out of Scope 明确排除，必须用户单独决定。
- **判定为误报（本批 661 条最终清单内）：0 条** — 误报过滤已在 T066 规则层透明完成（见第 6 节），剩余 661 条逐条核对均为真实出现过的旧账号名/旧路径/旧镜像 IP 字符串（非活凭据）。

| # | rule（规则名） | 文件路径 | 历史行号 | 工作树仍含该行 | HEAD 仍含该行 | disposition | 理由 |
|---:|---|---|---:|---|---|---|---|
| 1 | mirror_host_ip | .github/workflows/release-macos.yml | 108 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 2 | mirror_host_ip | .github/workflows/release-macos.yml | 109 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 3 | mirror_host_ip | .github/workflows/release-macos.yml | 109 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 4 | mirror_host_ip | .github/workflows/release-macos.yml | 110 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 5 | mirror_host_ip | .github/workflows/release-macos.yml | 110 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 6 | mirror_host_ip | .github/workflows/release-macos.yml | 112 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 7 | mirror_host_ip | .github/workflows/release-macos.yml | 113 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 8 | mirror_host_ip | .github/workflows/release-macos.yml | 117 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 9 | mirror_host_ip | .github/workflows/release-macos.yml | 118 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 10 | mirror_host_ip | .github/workflows/release-macos.yml | 121 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 11 | mirror_host_ip | .github/workflows/release-macos.yml | 122 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 12 | old_account_name | AGENTS.md | 20 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 13 | old_account_name | AGENTS.md | 55 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 14 | old_account_name | AGENTS.md | 58 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 15 | old_account_name | CHANGELOG.md | 6 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 16 | old_account_name | CODE_OF_CONDUCT.md | 37 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 17 | local_project_path | CODE_REVIEW.md | 39 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 18 | local_project_path | CODE_REVIEW.md | 40 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 19 | local_project_path | CODE_REVIEW.md | 41 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 20 | local_project_path | CODE_REVIEW.md | 46 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 21 | local_project_path | CODE_REVIEW.md | 51 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 22 | local_project_path | CODE_REVIEW.md | 70 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 23 | local_project_path | CODE_REVIEW.md | 72 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 24 | local_project_path | CODE_REVIEW.md | 74 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 25 | local_project_path | CODE_REVIEW.md | 79 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 26 | local_project_path | CODE_REVIEW.md | 84 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 27 | local_project_path | CODE_REVIEW.md | 89 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 28 | local_project_path | CODE_REVIEW.md | 94 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 29 | local_project_path | CODE_REVIEW.md | 99 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 30 | local_project_path | CODE_REVIEW.md | 104 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 31 | local_project_path | CODE_REVIEW.md | 112 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 32 | local_project_path | CODE_REVIEW.md | 113 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 33 | local_project_path | CODE_REVIEW.md | 114 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 34 | local_project_path | CODE_REVIEW.md | 115 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 35 | local_project_path | CODE_REVIEW.md | 116 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 36 | local_project_path | CODE_REVIEW.md | 120 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 37 | local_project_path | CODE_REVIEW.md | 123 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 38 | local_project_path | CODE_REVIEW.md | 127 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 39 | local_project_path | CODE_REVIEW.md | 128 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 40 | local_project_path | CODE_REVIEW.md | 131 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 41 | local_project_path | CODE_REVIEW.md | 134 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 42 | local_project_path | CODE_REVIEW.md | 137 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 43 | local_project_path | CODE_REVIEW.md | 140 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 44 | local_project_path | CODE_REVIEW.md | 149 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 45 | local_project_path | CODE_REVIEW.md | 150 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 46 | local_project_path | CODE_REVIEW.md | 151 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 47 | local_project_path | CODE_REVIEW.md | 152 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 48 | local_project_path | CODE_REVIEW.md | 153 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 49 | local_project_path | CODE_REVIEW.md | 178 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 50 | local_project_path | CODE_REVIEW.md | 186 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 51 | local_project_path | CODE_REVIEW.md | 196 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 52 | local_project_path | CODE_REVIEW.md | 197 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 53 | local_project_path | CODE_REVIEW.md | 198 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 54 | local_project_path | CODE_REVIEW.md | 203 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 55 | local_project_path | CODE_REVIEW.md | 208 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 56 | local_project_path | CODE_REVIEW.md | 213 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 57 | local_project_path | CODE_REVIEW.md | 218 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 58 | local_project_path | CODE_REVIEW.md | 228 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 59 | local_project_path | CODE_REVIEW.md | 237 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 60 | local_project_path | CODE_REVIEW.md | 241 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 61 | local_project_path | CODE_REVIEW.md | 242 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 62 | local_project_path | CODE_REVIEW.md | 243 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 63 | local_project_path | CODE_REVIEW.md | 244 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 64 | local_project_path | CODE_REVIEW.md | 245 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 65 | local_project_path | CODE_REVIEW.md | 246 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 66 | local_project_path | CODE_REVIEW.md | 247 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 67 | local_project_path | CODE_REVIEW.md | 248 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 68 | local_project_path | CODE_REVIEW.md | 249 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 69 | local_project_path | CODE_REVIEW.md | 250 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 70 | local_project_path | CODE_REVIEW.md | 251 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 71 | local_project_path | CODE_REVIEW.md | 252 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 72 | local_project_path | CODE_REVIEW.md | 253 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 73 | local_project_path | CODE_REVIEW.md | 256 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 74 | local_project_path | CODE_REVIEW.md | 257 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 75 | local_project_path | CODE_REVIEW.md | 258 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 76 | local_project_path | CODE_REVIEW.md | 261 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 77 | local_project_path | CODE_REVIEW.md | 262 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 78 | local_project_path | CODE_REVIEW.md | 265 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 79 | local_project_path | CODE_REVIEW.md | 266 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 80 | local_project_path | CODE_REVIEW.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 81 | local_project_path | CODE_REVIEW.md | 269 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 82 | local_project_path | CODE_REVIEW.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 83 | local_project_path | CODE_REVIEW.md | 271 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 84 | local_project_path | CODE_REVIEW.md | 273 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 85 | local_project_path | CODE_REVIEW.md | 274 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 86 | local_project_path | CODE_REVIEW.md | 277 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 87 | local_project_path | CODE_REVIEW.md | 278 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 88 | local_project_path | CODE_REVIEW.md | 279 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 89 | local_project_path | CODE_REVIEW.md | 280 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 90 | local_project_path | CODE_REVIEW.md | 281 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 91 | local_project_path | CODE_REVIEW.md | 282 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 92 | local_project_path | CODE_REVIEW.md | 339 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 93 | local_project_path | CODE_REVIEW.md | 340 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 94 | local_project_path | CODE_REVIEW.md | 341 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 95 | local_project_path | CODE_REVIEW.md | 342 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 96 | local_project_path | CODE_REVIEW.md | 343 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 97 | local_project_path | CODE_REVIEW.md | 344 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 98 | local_project_path | CODE_REVIEW.md | 345 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 99 | local_project_path | CODE_REVIEW.md | 346 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 100 | local_project_path | CODE_REVIEW.md | 347 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 101 | local_project_path | CODE_REVIEW.md | 350 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 102 | local_project_path | CODE_REVIEW.md | 351 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 103 | local_project_path | CODE_REVIEW.md | 352 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 104 | local_project_path | CODE_REVIEW.md | 353 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 105 | local_project_path | CODE_REVIEW.md | 354 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 106 | local_project_path | CODE_REVIEW.md | 355 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 107 | local_project_path | CODE_REVIEW.md | 356 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 108 | local_project_path | CODE_REVIEW.md | 357 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 109 | local_project_path | CODE_REVIEW.md | 358 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 110 | local_project_path | CODE_REVIEW.md | 359 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 111 | local_project_path | CODE_REVIEW.md | 360 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 112 | local_project_path | CODE_REVIEW.md | 361 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 113 | local_project_path | CODE_REVIEW.md | 364 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 114 | local_project_path | CODE_REVIEW.md | 365 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 115 | local_project_path | CODE_REVIEW.md | 366 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 116 | local_project_path | CODE_REVIEW.md | 367 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 117 | local_project_path | CODE_REVIEW.md | 368 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 118 | local_project_path | CODE_REVIEW.md | 369 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 119 | local_project_path | CODE_REVIEW.md | 370 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 120 | old_account_name | CONTRIBUTING.md | 17 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 121 | local_project_path | EXPERIMENT_EXECUTION_PROMPT.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 122 | local_project_path | EXPERIMENT_EXECUTION_PROMPT.md | 13 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 123 | local_project_path | EXPERIMENT_EXECUTION_PROMPT.md | 16 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 124 | old_account_name | LICENSE | 3 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 125 | old_account_name | LICENSE | 3 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 126 | local_project_path | PERFORMANCE_EXPERIMENT_PLAN.md | 57 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 127 | old_account_name | README.en.md | 24 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 128 | old_account_name | README.en.md | 26 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 129 | old_account_name | README.en.md | 70 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 130 | old_account_name | README.en.md | 75 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 131 | old_account_name | README.en.md | 86 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 132 | old_account_name | README.en.md | 88 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 133 | old_account_name | README.en.md | 89 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 134 | old_account_name | README.en.md | 90 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 135 | old_account_name | README.en.md | 91 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 136 | old_account_name | README.en.md | 93 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 137 | old_account_name | README.en.md | 95 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 138 | old_account_name | README.en.md | 97 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 139 | old_account_name | README.en.md | 102 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 140 | old_account_name | README.en.md | 105 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 141 | old_account_name | README.en.md | 107 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 142 | old_account_name | README.en.md | 109 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 143 | old_account_name | README.en.md | 116 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 144 | old_account_name | README.en.md | 119 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 145 | old_account_name | README.en.md | 124 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 146 | old_account_name | README.en.md | 138 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 147 | old_account_name | README.en.md | 152 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 148 | old_account_name | README.en.md | 168 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 149 | old_account_name | README.en.md | 170 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 150 | old_account_name | README.en.md | 172 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 151 | old_account_name | README.en.md | 179 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 152 | old_account_name | README.en.md | 201 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 153 | old_account_name | README.en.md | 211 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 154 | old_account_name | README.en.md | 216 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 155 | old_account_name | README.en.md | 218 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 156 | old_account_name | README.en.md | 220 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 157 | old_account_name | README.en.md | 221 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 158 | old_account_name | README.en.md | 223 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 159 | old_account_name | README.en.md | 227 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 160 | old_account_name | README.en.md | 229 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 161 | old_account_name | README.en.md | 231 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 162 | old_account_name | README.en.md | 232 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 163 | old_account_name | README.en.md | 234 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 164 | old_account_name | README.en.md | 234 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 165 | old_account_name | README.en.md | 236 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 166 | old_account_name | README.en.md | 236 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 167 | old_account_name | README.en.md | 236 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 168 | old_account_name | README.en.md | 237 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 169 | old_account_name | README.en.md | 238 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 170 | old_account_name | README.en.md | 238 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 171 | old_account_name | README.en.md | 238 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 172 | old_account_name | README.en.md | 239 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 173 | old_account_name | README.en.md | 239 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 174 | old_account_name | README.en.md | 240 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 175 | old_account_name | README.en.md | 241 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 176 | old_account_name | README.en.md | 241 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 177 | old_account_name | README.en.md | 243 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 178 | old_account_name | README.en.md | 243 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 179 | old_account_name | README.en.md | 245 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 180 | old_account_name | README.en.md | 247 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 181 | old_account_name | README.en.md | 248 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 182 | old_account_name | README.en.md | 250 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 183 | old_account_name | README.en.md | 256 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 184 | old_account_name | README.en.md | 260 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 185 | old_account_name | README.en.md | 260 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 186 | old_account_name | README.en.md | 262 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 187 | old_account_name | README.en.md | 265 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 188 | old_account_name | README.en.md | 267 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 189 | old_account_name | README.en.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 190 | old_account_name | README.en.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 191 | old_account_name | README.en.md | 269 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 192 | old_account_name | README.en.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 193 | old_account_name | README.en.md | 272 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 194 | old_account_name | README.en.md | 273 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 195 | old_account_name | README.en.md | 274 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 196 | old_account_name | README.en.md | 275 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 197 | old_account_name | README.en.md | 276 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 198 | old_account_name | README.en.md | 279 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 199 | old_account_name | README.en.md | 280 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 200 | old_account_name | README.en.md | 281 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 201 | old_account_name | README.en.md | 283 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 202 | old_account_name | README.en.md | 284 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 203 | old_account_name | README.en.md | 285 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 204 | old_account_name | README.en.md | 286 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 205 | old_account_name | README.en.md | 286 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 206 | old_account_name | README.en.md | 287 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 207 | old_account_name | README.en.md | 288 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 208 | old_account_name | README.en.md | 288 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 209 | old_account_name | README.en.md | 288 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 210 | old_account_name | README.en.md | 288 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 211 | old_account_name | README.en.md | 289 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 212 | old_account_name | README.en.md | 289 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 213 | old_account_name | README.en.md | 290 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 214 | old_account_name | README.en.md | 290 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 215 | old_account_name | README.en.md | 290 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 216 | old_account_name | README.en.md | 291 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 217 | old_account_name | README.en.md | 291 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 218 | old_account_name | README.en.md | 291 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 219 | old_account_name | README.en.md | 292 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 220 | old_account_name | README.en.md | 292 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 221 | old_account_name | README.en.md | 292 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 222 | old_account_name | README.en.md | 292 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 223 | old_account_name | README.en.md | 293 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 224 | old_account_name | README.en.md | 293 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 225 | old_account_name | README.en.md | 294 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 226 | old_account_name | README.en.md | 294 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 227 | old_account_name | README.en.md | 295 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 228 | old_account_name | README.en.md | 295 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 229 | old_account_name | README.en.md | 295 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 230 | old_account_name | README.en.md | 296 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 231 | old_account_name | README.en.md | 297 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 232 | old_account_name | README.en.md | 297 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 233 | old_account_name | README.en.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 234 | old_account_name | README.en.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 235 | old_account_name | README.en.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 236 | old_account_name | README.en.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 237 | old_account_name | README.en.md | 300 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 238 | old_account_name | README.en.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 239 | old_account_name | README.en.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 240 | old_account_name | README.en.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 241 | old_account_name | README.en.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 242 | old_account_name | README.en.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 243 | old_account_name | README.en.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 244 | old_account_name | README.en.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 245 | old_account_name | README.en.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 246 | old_account_name | README.en.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 247 | old_account_name | README.en.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 248 | old_account_name | README.en.md | 304 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 249 | old_account_name | README.en.md | 304 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 250 | old_account_name | README.en.md | 304 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 251 | old_account_name | README.en.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 252 | old_account_name | README.en.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 253 | old_account_name | README.en.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 254 | old_account_name | README.en.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 255 | old_account_name | README.en.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 256 | old_account_name | README.en.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 257 | old_account_name | README.en.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 258 | old_account_name | README.en.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 259 | old_account_name | README.en.md | 307 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 260 | old_account_name | README.en.md | 307 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 261 | old_account_name | README.en.md | 307 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 262 | old_account_name | README.en.md | 308 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 263 | old_account_name | README.en.md | 308 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 264 | old_account_name | README.en.md | 308 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 265 | old_account_name | README.en.md | 308 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 266 | old_account_name | README.en.md | 308 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 267 | old_account_name | README.en.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 268 | old_account_name | README.en.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 269 | old_account_name | README.en.md | 310 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 270 | old_account_name | README.en.md | 310 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 271 | old_account_name | README.en.md | 310 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 272 | old_account_name | README.en.md | 311 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 273 | old_account_name | README.en.md | 312 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 274 | old_account_name | README.en.md | 312 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 275 | old_account_name | README.en.md | 313 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 276 | old_account_name | README.en.md | 314 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 277 | old_account_name | README.en.md | 315 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 278 | old_account_name | README.en.md | 315 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 279 | old_account_name | README.en.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 280 | old_account_name | README.en.md | 317 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 281 | old_account_name | README.en.md | 317 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 282 | old_account_name | README.en.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 283 | old_account_name | README.en.md | 319 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 284 | old_account_name | README.en.md | 321 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 285 | old_account_name | README.en.md | 322 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 286 | old_account_name | README.en.md | 323 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 287 | old_account_name | README.en.md | 324 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 288 | old_account_name | README.en.md | 325 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 289 | old_account_name | README.en.md | 328 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 290 | old_account_name | README.en.md | 330 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 291 | old_account_name | README.en.md | 332 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 292 | old_account_name | README.en.md | 334 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 293 | old_account_name | README.en.md | 335 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 294 | old_account_name | README.en.md | 336 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 295 | old_account_name | README.en.md | 337 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 296 | old_account_name | README.en.md | 338 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 297 | old_account_name | README.en.md | 339 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 298 | old_account_name | README.en.md | 340 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 299 | old_account_name | README.en.md | 341 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 300 | old_account_name | README.en.md | 346 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 301 | old_account_name | README.en.md | 405 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 302 | old_account_name | README.en.md | 417 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 303 | old_account_name | README.en.md | 419 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 304 | old_account_name | README.en.md | 421 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 305 | old_account_name | README.en.md | 422 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 306 | old_account_name | README.en.md | 424 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 307 | old_account_name | README.en.md | 469 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 308 | old_account_name | README.en.md | 477 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 309 | old_account_name | README.en.md | 478 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 310 | old_account_name | README.en.md | 497 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 311 | old_account_name | README.en.md | 499 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 312 | old_account_name | README.en.md | 500 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 313 | old_account_name | README.en.md | 501 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 314 | old_account_name | README.en.md | 504 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 315 | old_account_name | README.en.md | 508 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 316 | old_account_name | README.en.md | 510 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 317 | old_account_name | README.en.md | 512 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 318 | old_account_name | README.en.md | 513 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 319 | old_account_name | README.en.md | 514 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 320 | old_account_name | README.en.md | 515 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 321 | old_account_name | README.en.md | 516 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 322 | old_account_name | README.en.md | 517 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 323 | old_account_name | README.en.md | 518 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 324 | old_account_name | README.en.md | 521 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 325 | old_account_name | README.en.md | 525 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 326 | old_account_name | README.md | 24 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 327 | old_account_name | README.md | 28 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 328 | old_account_name | README.md | 72 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 329 | old_account_name | README.md | 77 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 330 | old_account_name | README.md | 88 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 331 | old_account_name | README.md | 90 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 332 | old_account_name | README.md | 92 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 333 | old_account_name | README.md | 93 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 334 | old_account_name | README.md | 95 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 335 | old_account_name | README.md | 97 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 336 | old_account_name | README.md | 99 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 337 | old_account_name | README.md | 99 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 338 | old_account_name | README.md | 104 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 339 | old_account_name | README.md | 115 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 340 | old_account_name | README.md | 117 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 341 | old_account_name | README.md | 119 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 342 | old_account_name | README.md | 121 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 343 | old_account_name | README.md | 126 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 344 | old_account_name | README.md | 126 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 345 | old_account_name | README.md | 148 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 346 | old_account_name | README.md | 162 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 347 | old_account_name | README.md | 178 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 348 | old_account_name | README.md | 180 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 349 | old_account_name | README.md | 182 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 350 | old_account_name | README.md | 189 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 351 | old_account_name | README.md | 211 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 352 | old_account_name | README.md | 221 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 353 | old_account_name | README.md | 226 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 354 | old_account_name | README.md | 228 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 355 | old_account_name | README.md | 230 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 356 | old_account_name | README.md | 231 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 357 | old_account_name | README.md | 233 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 358 | old_account_name | README.md | 237 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 359 | old_account_name | README.md | 239 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 360 | old_account_name | README.md | 241 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 361 | old_account_name | README.md | 242 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 362 | old_account_name | README.md | 244 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 363 | old_account_name | README.md | 244 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 364 | old_account_name | README.md | 246 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 365 | old_account_name | README.md | 246 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 366 | old_account_name | README.md | 246 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 367 | old_account_name | README.md | 247 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 368 | old_account_name | README.md | 248 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 369 | old_account_name | README.md | 248 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 370 | old_account_name | README.md | 248 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 371 | old_account_name | README.md | 249 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 372 | old_account_name | README.md | 249 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 373 | old_account_name | README.md | 250 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 374 | old_account_name | README.md | 251 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 375 | old_account_name | README.md | 251 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 376 | old_account_name | README.md | 253 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 377 | old_account_name | README.md | 253 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 378 | old_account_name | README.md | 255 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 379 | old_account_name | README.md | 257 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 380 | old_account_name | README.md | 258 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 381 | old_account_name | README.md | 260 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 382 | old_account_name | README.md | 261 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 383 | old_account_name | README.md | 263 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 384 | old_account_name | README.md | 269 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 385 | old_account_name | README.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 386 | old_account_name | README.md | 275 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 387 | old_account_name | README.md | 277 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 388 | old_account_name | README.md | 278 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 389 | old_account_name | README.md | 279 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 390 | old_account_name | README.md | 280 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 391 | old_account_name | README.md | 282 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 392 | old_account_name | README.md | 283 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 393 | old_account_name | README.md | 284 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 394 | old_account_name | README.md | 285 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 395 | old_account_name | README.md | 286 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 396 | old_account_name | README.md | 289 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 397 | old_account_name | README.md | 289 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 398 | old_account_name | README.md | 291 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 399 | old_account_name | README.md | 293 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 400 | old_account_name | README.md | 294 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 401 | old_account_name | README.md | 295 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 402 | old_account_name | README.md | 296 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 403 | old_account_name | README.md | 296 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 404 | old_account_name | README.md | 297 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 405 | old_account_name | README.md | 298 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 406 | old_account_name | README.md | 298 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 407 | old_account_name | README.md | 298 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 408 | old_account_name | README.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 409 | old_account_name | README.md | 299 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 410 | old_account_name | README.md | 300 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 411 | old_account_name | README.md | 300 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 412 | old_account_name | README.md | 300 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 413 | old_account_name | README.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 414 | old_account_name | README.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 415 | old_account_name | README.md | 301 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 416 | old_account_name | README.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 417 | old_account_name | README.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 418 | old_account_name | README.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 419 | old_account_name | README.md | 302 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 420 | old_account_name | README.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 421 | old_account_name | README.md | 303 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 422 | old_account_name | README.md | 304 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 423 | old_account_name | README.md | 304 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 424 | old_account_name | README.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 425 | old_account_name | README.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 426 | old_account_name | README.md | 305 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 427 | old_account_name | README.md | 306 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 428 | old_account_name | README.md | 307 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 429 | old_account_name | README.md | 307 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 430 | old_account_name | README.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 431 | old_account_name | README.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 432 | old_account_name | README.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 433 | old_account_name | README.md | 309 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 434 | old_account_name | README.md | 310 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 435 | old_account_name | README.md | 311 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 436 | old_account_name | README.md | 311 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 437 | old_account_name | README.md | 311 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 438 | old_account_name | README.md | 311 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 439 | old_account_name | README.md | 312 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 440 | old_account_name | README.md | 312 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 441 | old_account_name | README.md | 313 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 442 | old_account_name | README.md | 313 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 443 | old_account_name | README.md | 313 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 444 | old_account_name | README.md | 313 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 445 | old_account_name | README.md | 314 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 446 | old_account_name | README.md | 314 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 447 | old_account_name | README.md | 314 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 448 | old_account_name | README.md | 315 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 449 | old_account_name | README.md | 315 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 450 | old_account_name | README.md | 315 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 451 | old_account_name | README.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 452 | old_account_name | README.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 453 | old_account_name | README.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 454 | old_account_name | README.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 455 | old_account_name | README.md | 316 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 456 | old_account_name | README.md | 317 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 457 | old_account_name | README.md | 317 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 458 | old_account_name | README.md | 317 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 459 | old_account_name | README.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 460 | old_account_name | README.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 461 | old_account_name | README.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 462 | old_account_name | README.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 463 | old_account_name | README.md | 318 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 464 | old_account_name | README.md | 319 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 465 | old_account_name | README.md | 319 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 466 | old_account_name | README.md | 320 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 467 | old_account_name | README.md | 320 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 468 | old_account_name | README.md | 320 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 469 | old_account_name | README.md | 321 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 470 | old_account_name | README.md | 322 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 471 | old_account_name | README.md | 322 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 472 | old_account_name | README.md | 323 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 473 | old_account_name | README.md | 324 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 474 | old_account_name | README.md | 325 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 475 | old_account_name | README.md | 325 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 476 | old_account_name | README.md | 326 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 477 | old_account_name | README.md | 327 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 478 | old_account_name | README.md | 327 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 479 | old_account_name | README.md | 328 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 480 | old_account_name | README.md | 329 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 481 | old_account_name | README.md | 331 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 482 | old_account_name | README.md | 332 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 483 | old_account_name | README.md | 333 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 484 | old_account_name | README.md | 334 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 485 | old_account_name | README.md | 335 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 486 | old_account_name | README.md | 338 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 487 | old_account_name | README.md | 340 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 488 | old_account_name | README.md | 342 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 489 | old_account_name | README.md | 344 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 490 | old_account_name | README.md | 345 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 491 | old_account_name | README.md | 346 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 492 | old_account_name | README.md | 347 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 493 | old_account_name | README.md | 348 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 494 | old_account_name | README.md | 349 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 495 | old_account_name | README.md | 350 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 496 | old_account_name | README.md | 351 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 497 | old_account_name | README.md | 355 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 498 | old_account_name | README.md | 414 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 499 | old_account_name | README.md | 426 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 500 | old_account_name | README.md | 428 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 501 | old_account_name | README.md | 430 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 502 | old_account_name | README.md | 431 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 503 | old_account_name | README.md | 433 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 504 | old_account_name | README.md | 478 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 505 | old_account_name | README.md | 486 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 506 | old_account_name | README.md | 487 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 507 | old_account_name | README.md | 506 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 508 | old_account_name | README.md | 508 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 509 | old_account_name | README.md | 509 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 510 | old_account_name | README.md | 510 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 511 | old_account_name | README.md | 513 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 512 | old_account_name | README.md | 517 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 513 | old_account_name | README.md | 519 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 514 | old_account_name | README.md | 521 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 515 | old_account_name | README.md | 522 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 516 | old_account_name | README.md | 523 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 517 | old_account_name | README.md | 524 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 518 | old_account_name | README.md | 525 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 519 | old_account_name | README.md | 526 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 520 | old_account_name | README.md | 527 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 521 | old_account_name | README.md | 530 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 522 | old_account_name | README.md | 534 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 523 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 524 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 12 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 525 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 15 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 526 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 76 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 527 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 89 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 528 | local_project_path | ROUND2_EXECUTION_PROMPT.md | 150 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 529 | old_account_name | SECURITY.md | 9 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 530 | old_account_name | SECURITY.md | 11 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 531 | old_account_name | SKILL.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 532 | old_account_name | SKILL.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 533 | old_account_name | SKILL.md | 252 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 534 | old_account_name | SKILL.md | 254 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 535 | old_account_name | SKILL.md | 256 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 536 | old_account_name | SKILL.md | 263 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 537 | old_account_name | SKILL.md | 266 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 538 | old_account_name | SKILL.md | 266 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 539 | old_account_name | SKILL.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 540 | old_account_name | SKILL.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 541 | old_account_name | SKILL.md | 268 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 542 | old_account_name | SKILL.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 543 | old_account_name | SKILL.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 544 | old_account_name | SKILL.md | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 545 | old_account_name | SKILL.md | 272 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 546 | old_account_name | SKILL.md | 277 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 547 | old_account_name | SKILL.md | 279 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 548 | mirror_host_ip | packaging/build_exe.ps1 | 71 | 否 | 是 | 需用户决定是否改写历史 | 工作树已改为安全写法（待授权提交后 HEAD 亦消除），旧提交快照仍含该行；清历史须用户授权改写 Git 历史 |
| 549 | old_account_name | pyproject.toml | 9 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 550 | old_account_name | pyproject.toml | 9 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 551 | old_account_name | pyproject.toml | 35 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 552 | old_account_name | pyproject.toml | 36 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 553 | old_account_name | pyproject.toml | 37 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 554 | mirror_host_ip | scripts/publish_mirror.ps1 | 12 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 555 | mirror_host_ip | scripts/publish_mirror.ps1 | 14 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 556 | local_project_path | specs/004-resume-job-discovery/validation.md | 929 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 557 | local_project_path | specs/004-resume-job-discovery/validation.md | 930 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 558 | local_project_path | specs/004-resume-job-discovery/validation.md | 931 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 559 | old_account_name | specs/005-fast-resume-discovery/validation.md | 8 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 560 | local_project_path | specs/005-fast-resume-discovery/validation.md | 9 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 561 | local_project_path | specs/005-fast-resume-discovery/validation.md | 530 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 562 | local_project_path | specs/005-fast-resume-discovery/validation.md | 561 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 563 | local_project_path | specs/005-fast-resume-discovery/validation.md | 774 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 564 | local_project_path | specs/005-fast-resume-discovery/validation.md | 1120 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 565 | local_project_path | specs/005-fast-resume-discovery/validation.md | 1435 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 566 | local_project_path | specs/005-fast-resume-discovery/validation.md | 1664 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 567 | local_project_path | specs/006-discovery-card-grid/checklists/requirements.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 568 | local_project_path | specs/006-discovery-card-grid/plan.md | 3 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 569 | local_project_path | specs/006-discovery-card-grid/research.md | 15 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 570 | local_project_path | specs/006-discovery-card-grid/research.md | 16 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 571 | local_project_path | specs/006-discovery-card-grid/research.md | 17 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 572 | local_project_path | specs/006-discovery-card-grid/research.md | 28 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 573 | local_project_path | specs/006-discovery-card-grid/research.md | 37 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 574 | local_project_path | specs/006-discovery-card-grid/research.md | 38 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 575 | local_project_path | specs/006-discovery-card-grid/research.md | 39 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 576 | local_project_path | specs/006-discovery-card-grid/research.md | 48 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 577 | local_project_path | specs/006-discovery-card-grid/research.md | 49 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 578 | local_project_path | specs/006-discovery-card-grid/research.md | 58 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 579 | local_project_path | specs/006-discovery-card-grid/research.md | 59 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 580 | local_project_path | specs/006-discovery-card-grid/research.md | 60 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 581 | local_project_path | specs/006-discovery-card-grid/research.md | 61 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 582 | local_project_path | specs/006-discovery-card-grid/research.md | 69 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 583 | local_project_path | specs/006-discovery-card-grid/research.md | 71 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 584 | local_project_path | specs/006-discovery-card-grid/research.md | 77 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 585 | local_project_path | specs/006-discovery-card-grid/tasks.md | 5 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 586 | local_project_path | specs/006-discovery-card-grid/tasks.md | 6 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 587 | local_project_path | specs/006-discovery-card-grid/tasks.md | 14 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 588 | local_project_path | specs/006-discovery-card-grid/tasks.md | 15 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 589 | local_project_path | specs/006-discovery-card-grid/tasks.md | 16 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 590 | local_project_path | specs/006-discovery-card-grid/tasks.md | 17 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 591 | local_project_path | specs/006-discovery-card-grid/tasks.md | 18 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 592 | local_project_path | specs/006-discovery-card-grid/tasks.md | 19 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 593 | local_project_path | specs/006-discovery-card-grid/tasks.md | 28 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 594 | local_project_path | specs/006-discovery-card-grid/tasks.md | 29 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 595 | local_project_path | specs/006-discovery-card-grid/tasks.md | 30 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 596 | local_project_path | specs/006-discovery-card-grid/tasks.md | 38 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 597 | local_project_path | specs/006-discovery-card-grid/tasks.md | 39 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 598 | local_project_path | specs/006-discovery-card-grid/tasks.md | 40 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 599 | local_project_path | specs/006-discovery-card-grid/tasks.md | 48 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 600 | local_mac_user_path | specs/009-ai-screen-trust/v2/tasks.md | 196 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 601 | local_windows_user_path | specs/009-ai-screen-trust/v2/tasks.md | 196 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 602 | local_project_path | specs/009-code-review-remediation/quickstart.md | 15 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 603 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 13 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 604 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 17 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 605 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 22 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 606 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 23 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 607 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 24 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 608 | local_project_path | specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md | 25 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 609 | local_project_path | specs/021-large-file-split/quickstart.md | 8 | 否 | 是 | 需用户决定是否改写历史 | 工作树已改为安全写法（待授权提交后 HEAD 亦消除），旧提交快照仍含该行；清历史须用户授权改写 Git 历史 |
| 610 | local_windows_user_path | tests/test_chrome_setup.py | 259 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 611 | local_windows_user_path | tests/test_chrome_setup.py | 263 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 612 | local_windows_user_path | tests/test_chrome_setup.py | 270 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 613 | local_windows_user_path | tests/test_chrome_setup.py | 280 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 614 | local_windows_user_path | tests/test_chrome_setup.py | 286 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 615 | local_windows_user_path | tests/test_chrome_setup.py | 291 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 616 | local_windows_user_path | tests/test_chrome_setup.py | 354 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 617 | local_windows_user_path | tests/test_chrome_setup.py | 358 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 618 | local_windows_user_path | tests/test_chrome_setup.py | 365 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 619 | local_windows_user_path | tests/test_chrome_setup.py | 375 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 620 | local_windows_user_path | tests/test_chrome_setup.py | 381 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 621 | local_windows_user_path | tests/test_chrome_setup.py | 386 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 622 | local_windows_user_path | tests/test_chrome_setup.py | 433 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 623 | local_windows_user_path | tests/test_chrome_setup.py | 437 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 624 | local_windows_user_path | tests/test_chrome_setup.py | 444 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 625 | local_windows_user_path | tests/test_chrome_setup.py | 454 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 626 | local_windows_user_path | tests/test_chrome_setup.py | 460 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 627 | local_windows_user_path | tests/test_chrome_setup.py | 465 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 628 | local_windows_user_path | tests/test_chrome_setup.py | 705 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 629 | local_windows_user_path | tests/test_chrome_setup.py | 709 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 630 | local_windows_user_path | tests/test_chrome_setup.py | 716 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 631 | local_windows_user_path | tests/test_chrome_setup.py | 724 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 632 | local_windows_user_path | tests/test_chrome_setup.py | 726 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 633 | local_windows_user_path | tests/test_chrome_setup.py | 728 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 634 | local_windows_user_path | tests/test_chrome_setup.py | 732 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 635 | local_windows_user_path | tests/test_chrome_setup.py | 735 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 636 | local_windows_user_path | tests/test_chrome_setup.py | 737 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 637 | local_windows_user_path | tests/test_chrome_setup.py | 745 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 638 | local_windows_user_path | tests/test_chrome_setup.py | 751 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 639 | local_windows_user_path | tests/test_chrome_setup.py | 756 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 640 | local_windows_user_path | tests/test_chrome_setup.py | 787 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 641 | local_windows_user_path | tests/test_chrome_setup.py | 791 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 642 | local_windows_user_path | tests/test_chrome_setup.py | 798 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 643 | local_windows_user_path | tests/test_chrome_setup.py | 808 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 644 | local_windows_user_path | tests/test_chrome_setup.py | 809 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 645 | local_windows_user_path | tests/test_chrome_setup.py | 813 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 646 | local_windows_user_path | tests/test_chrome_setup.py | 814 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 647 | local_windows_user_path | tests/test_chrome_setup.py | 819 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 648 | local_windows_user_path | tests/test_chrome_setup.py | 820 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 649 | local_windows_user_path | tests/test_chrome_setup.py | 830 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 650 | local_windows_user_path | tests/test_chrome_setup.py | 836 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 651 | local_windows_user_path | tests/test_chrome_setup.py | 841 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 652 | old_account_name | tests/test_repo_hygiene.py | 104 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 653 | mirror_host_ip | tests/test_updater.py | 491 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 654 | mirror_host_ip | tests/test_updater.py | 494 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 655 | mirror_host_ip | tests/test_updater.py | 539 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 656 | mirror_host_ip | tests/test_updater.py | 541 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 657 | mirror_host_ip | tests/test_updater.py | 543 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 658 | mirror_host_ip | tests/test_updater.py | 545 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 659 | mirror_host_ip | tests/test_updater.py | 547 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 660 | mirror_host_ip | tests/test_updater.py | 560 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |
| 661 | mirror_host_ip | webui/updater.py | 47 | 否 | 否 | 需用户决定是否改写历史 | 仅存在于历史提交快照，当前工作树该行已无此内容；清全历史须用户授权改写 Git 历史 |

## 8. T069 处置后重扫与 SC-015 判定

### 8.1 已执行的处置

- 当前文件清理：`packaging/build_exe.ps1` 去掉硬编码镜像 IP（改环境变量注入）；`specs/021-large-file-split/quickstart.md` 第 8 行改为 `cd <项目根目录>` 占位（只改示例路径占位，不改 Spec 021 需求、范围与验收标准）。
- 报告自污染清理：旧版本报告正文曾因手写旧镜像 IP 字面量与本地盘符路径出现 3 处自命中；本次重写全部改用规则名/分片描述，并用 `scan_text` 对本文全文自扫断言 0 命中后才落盘。
- 未执行任何 Git 历史改写、提交或推送。

### 8.2 重扫实测结果

- 代码/审查阶段实跑命令：`uv run python scripts/scan_git_history.py --worktree --fail-on-hit` → 退出码 **0**，stdout **0 行**，stderr `扫描完成：去重命中 0 条（未回显命中内容）`。
- 交叉审查阶段独立复核：审查员用最终脚本对全历史 `--all`（6562 个文本 blob）独立重算，去重命中恰为 **661** 条，stdout 与第 8.4 节 661 行逐行同序完全一致；本次报告生成前又逐条用当前磁盘文件与 `git show HEAD:<path>` 行哈希重算了 `in_worktree_line`/`in_head_line` 标志，一致。
- **当前工作树已跟踪文件命中数：0 条（当前树已归零）**。全历史已提交对象去重命中：**661 条（未归零）**：`old_account_name` 430、`local_project_path` 164、`local_windows_user_path` 43、`mirror_host_ip` 23、`local_mac_user_path` 1。
- 注：验证阶段门禁收尾（T069/T073）会对当前最终文件再做一次 `--worktree` 复跑核对，结果记录在交付报告；不改变下方 SC-015 判定。

### 8.3 SC-015 结论：**未达成**（全历史命中数为 0 的条件未满足）

按 T069 原文「命中数归零方满足 SC-015；未归零必须明写『未达成』并列出剩余项，不得默认为通过」，此处明确判定 **SC-015 未达成**，绝不以「当前工作树已为 0」替代「全历史为 0」宣布通过。具体事实与原因：

1. 全历史剩余 **661** 条命中，全部来自已存在于 Git 历史对象库中的旧提交快照。按 `in_head_path`（文件路径仍在 HEAD 已跟踪列表）统计有 238 条路径仍存在，但按精确行内容哈希（`in_head_line`）只有 2 条原行仍在 HEAD，且这 2 条在工作树均已改掉。
2. 为什么不继续改到 0：当前工作树已经没有可删的这些原始行（编辑当前文件无法抹去历史提交）；唯一能让全历史扫描归零的手段是改写 Git 历史并强推，而「改写 Git 提交历史」明确列在 `spec.md` Out of Scope 且属于高风险外部动作，必须用户单独授权与决定。
3. 下一步给用户的决策选项（需用户拍板，不擅自执行）：
   - 方案 A（零改写、保留历史）：授权提交当前修复后，以「当前树扫描 `scripts/scan_git_history.py --worktree --fail-on-hit` 作为转公有阻断门禁（0 命中）+ 全历史 661 条留档知悉」作为公开安全口径——这等于把 SC-015 的「全历史 0」口径经用户确认调整为「当前树 0」，未经用户确认前本报告维持 **未达成**。
   - 方案 B（彻底清历史）：用户单独明确授权后，先用 `git filter-repo`（或 BFG）对全历史重写 blob 中的旧账号链接、本地路径与旧镜像 IP，再强推远端所有分支/tag，并在所有协作者重新克隆后重跑 `scan_git_history.py` 确认全历史归零。改写历史不在本次授权内，本次未做。

### 8.4 全历史剩余 661 条逐项清单（path:line: rule_name，与重扫 stdout 行格式一一对应）

```text
.github/workflows/release-macos.yml:108: mirror_host_ip
.github/workflows/release-macos.yml:109: mirror_host_ip
.github/workflows/release-macos.yml:109: mirror_host_ip
.github/workflows/release-macos.yml:110: mirror_host_ip
.github/workflows/release-macos.yml:110: mirror_host_ip
.github/workflows/release-macos.yml:112: mirror_host_ip
.github/workflows/release-macos.yml:113: mirror_host_ip
.github/workflows/release-macos.yml:117: mirror_host_ip
.github/workflows/release-macos.yml:118: mirror_host_ip
.github/workflows/release-macos.yml:121: mirror_host_ip
.github/workflows/release-macos.yml:122: mirror_host_ip
AGENTS.md:20: old_account_name
AGENTS.md:55: old_account_name
AGENTS.md:58: old_account_name
CHANGELOG.md:6: old_account_name
CODE_OF_CONDUCT.md:37: old_account_name
CODE_REVIEW.md:39: local_project_path
CODE_REVIEW.md:40: local_project_path
CODE_REVIEW.md:41: local_project_path
CODE_REVIEW.md:46: local_project_path
CODE_REVIEW.md:51: local_project_path
CODE_REVIEW.md:70: local_project_path
CODE_REVIEW.md:72: local_project_path
CODE_REVIEW.md:74: local_project_path
CODE_REVIEW.md:79: local_project_path
CODE_REVIEW.md:84: local_project_path
CODE_REVIEW.md:89: local_project_path
CODE_REVIEW.md:94: local_project_path
CODE_REVIEW.md:99: local_project_path
CODE_REVIEW.md:104: local_project_path
CODE_REVIEW.md:112: local_project_path
CODE_REVIEW.md:113: local_project_path
CODE_REVIEW.md:114: local_project_path
CODE_REVIEW.md:115: local_project_path
CODE_REVIEW.md:116: local_project_path
CODE_REVIEW.md:120: local_project_path
CODE_REVIEW.md:123: local_project_path
CODE_REVIEW.md:127: local_project_path
CODE_REVIEW.md:128: local_project_path
CODE_REVIEW.md:131: local_project_path
CODE_REVIEW.md:134: local_project_path
CODE_REVIEW.md:137: local_project_path
CODE_REVIEW.md:140: local_project_path
CODE_REVIEW.md:149: local_project_path
CODE_REVIEW.md:150: local_project_path
CODE_REVIEW.md:151: local_project_path
CODE_REVIEW.md:152: local_project_path
CODE_REVIEW.md:153: local_project_path
CODE_REVIEW.md:178: local_project_path
CODE_REVIEW.md:186: local_project_path
CODE_REVIEW.md:196: local_project_path
CODE_REVIEW.md:197: local_project_path
CODE_REVIEW.md:198: local_project_path
CODE_REVIEW.md:203: local_project_path
CODE_REVIEW.md:208: local_project_path
CODE_REVIEW.md:213: local_project_path
CODE_REVIEW.md:218: local_project_path
CODE_REVIEW.md:228: local_project_path
CODE_REVIEW.md:237: local_project_path
CODE_REVIEW.md:241: local_project_path
CODE_REVIEW.md:242: local_project_path
CODE_REVIEW.md:243: local_project_path
CODE_REVIEW.md:244: local_project_path
CODE_REVIEW.md:245: local_project_path
CODE_REVIEW.md:246: local_project_path
CODE_REVIEW.md:247: local_project_path
CODE_REVIEW.md:248: local_project_path
CODE_REVIEW.md:249: local_project_path
CODE_REVIEW.md:250: local_project_path
CODE_REVIEW.md:251: local_project_path
CODE_REVIEW.md:252: local_project_path
CODE_REVIEW.md:253: local_project_path
CODE_REVIEW.md:256: local_project_path
CODE_REVIEW.md:257: local_project_path
CODE_REVIEW.md:258: local_project_path
CODE_REVIEW.md:261: local_project_path
CODE_REVIEW.md:262: local_project_path
CODE_REVIEW.md:265: local_project_path
CODE_REVIEW.md:266: local_project_path
CODE_REVIEW.md:268: local_project_path
CODE_REVIEW.md:269: local_project_path
CODE_REVIEW.md:270: local_project_path
CODE_REVIEW.md:271: local_project_path
CODE_REVIEW.md:273: local_project_path
CODE_REVIEW.md:274: local_project_path
CODE_REVIEW.md:277: local_project_path
CODE_REVIEW.md:278: local_project_path
CODE_REVIEW.md:279: local_project_path
CODE_REVIEW.md:280: local_project_path
CODE_REVIEW.md:281: local_project_path
CODE_REVIEW.md:282: local_project_path
CODE_REVIEW.md:339: local_project_path
CODE_REVIEW.md:340: local_project_path
CODE_REVIEW.md:341: local_project_path
CODE_REVIEW.md:342: local_project_path
CODE_REVIEW.md:343: local_project_path
CODE_REVIEW.md:344: local_project_path
CODE_REVIEW.md:345: local_project_path
CODE_REVIEW.md:346: local_project_path
CODE_REVIEW.md:347: local_project_path
CODE_REVIEW.md:350: local_project_path
CODE_REVIEW.md:351: local_project_path
CODE_REVIEW.md:352: local_project_path
CODE_REVIEW.md:353: local_project_path
CODE_REVIEW.md:354: local_project_path
CODE_REVIEW.md:355: local_project_path
CODE_REVIEW.md:356: local_project_path
CODE_REVIEW.md:357: local_project_path
CODE_REVIEW.md:358: local_project_path
CODE_REVIEW.md:359: local_project_path
CODE_REVIEW.md:360: local_project_path
CODE_REVIEW.md:361: local_project_path
CODE_REVIEW.md:364: local_project_path
CODE_REVIEW.md:365: local_project_path
CODE_REVIEW.md:366: local_project_path
CODE_REVIEW.md:367: local_project_path
CODE_REVIEW.md:368: local_project_path
CODE_REVIEW.md:369: local_project_path
CODE_REVIEW.md:370: local_project_path
CONTRIBUTING.md:17: old_account_name
EXPERIMENT_EXECUTION_PROMPT.md:5: local_project_path
EXPERIMENT_EXECUTION_PROMPT.md:13: local_project_path
EXPERIMENT_EXECUTION_PROMPT.md:16: local_project_path
LICENSE:3: old_account_name
LICENSE:3: old_account_name
PERFORMANCE_EXPERIMENT_PLAN.md:57: local_project_path
README.en.md:24: old_account_name
README.en.md:26: old_account_name
README.en.md:70: old_account_name
README.en.md:75: old_account_name
README.en.md:86: old_account_name
README.en.md:88: old_account_name
README.en.md:89: old_account_name
README.en.md:90: old_account_name
README.en.md:91: old_account_name
README.en.md:93: old_account_name
README.en.md:95: old_account_name
README.en.md:97: old_account_name
README.en.md:102: old_account_name
README.en.md:105: old_account_name
README.en.md:107: old_account_name
README.en.md:109: old_account_name
README.en.md:116: old_account_name
README.en.md:119: old_account_name
README.en.md:124: old_account_name
README.en.md:138: old_account_name
README.en.md:152: old_account_name
README.en.md:168: old_account_name
README.en.md:170: old_account_name
README.en.md:172: old_account_name
README.en.md:179: old_account_name
README.en.md:201: old_account_name
README.en.md:211: old_account_name
README.en.md:216: old_account_name
README.en.md:218: old_account_name
README.en.md:220: old_account_name
README.en.md:221: old_account_name
README.en.md:223: old_account_name
README.en.md:227: old_account_name
README.en.md:229: old_account_name
README.en.md:231: old_account_name
README.en.md:232: old_account_name
README.en.md:234: old_account_name
README.en.md:234: old_account_name
README.en.md:236: old_account_name
README.en.md:236: old_account_name
README.en.md:236: old_account_name
README.en.md:237: old_account_name
README.en.md:238: old_account_name
README.en.md:238: old_account_name
README.en.md:238: old_account_name
README.en.md:239: old_account_name
README.en.md:239: old_account_name
README.en.md:240: old_account_name
README.en.md:241: old_account_name
README.en.md:241: old_account_name
README.en.md:243: old_account_name
README.en.md:243: old_account_name
README.en.md:245: old_account_name
README.en.md:247: old_account_name
README.en.md:248: old_account_name
README.en.md:250: old_account_name
README.en.md:256: old_account_name
README.en.md:260: old_account_name
README.en.md:260: old_account_name
README.en.md:262: old_account_name
README.en.md:265: old_account_name
README.en.md:267: old_account_name
README.en.md:268: old_account_name
README.en.md:268: old_account_name
README.en.md:269: old_account_name
README.en.md:270: old_account_name
README.en.md:272: old_account_name
README.en.md:273: old_account_name
README.en.md:274: old_account_name
README.en.md:275: old_account_name
README.en.md:276: old_account_name
README.en.md:279: old_account_name
README.en.md:280: old_account_name
README.en.md:281: old_account_name
README.en.md:283: old_account_name
README.en.md:284: old_account_name
README.en.md:285: old_account_name
README.en.md:286: old_account_name
README.en.md:286: old_account_name
README.en.md:287: old_account_name
README.en.md:288: old_account_name
README.en.md:288: old_account_name
README.en.md:288: old_account_name
README.en.md:288: old_account_name
README.en.md:289: old_account_name
README.en.md:289: old_account_name
README.en.md:290: old_account_name
README.en.md:290: old_account_name
README.en.md:290: old_account_name
README.en.md:291: old_account_name
README.en.md:291: old_account_name
README.en.md:291: old_account_name
README.en.md:292: old_account_name
README.en.md:292: old_account_name
README.en.md:292: old_account_name
README.en.md:292: old_account_name
README.en.md:293: old_account_name
README.en.md:293: old_account_name
README.en.md:294: old_account_name
README.en.md:294: old_account_name
README.en.md:295: old_account_name
README.en.md:295: old_account_name
README.en.md:295: old_account_name
README.en.md:296: old_account_name
README.en.md:297: old_account_name
README.en.md:297: old_account_name
README.en.md:299: old_account_name
README.en.md:299: old_account_name
README.en.md:299: old_account_name
README.en.md:299: old_account_name
README.en.md:300: old_account_name
README.en.md:301: old_account_name
README.en.md:301: old_account_name
README.en.md:301: old_account_name
README.en.md:301: old_account_name
README.en.md:302: old_account_name
README.en.md:302: old_account_name
README.en.md:303: old_account_name
README.en.md:303: old_account_name
README.en.md:303: old_account_name
README.en.md:303: old_account_name
README.en.md:304: old_account_name
README.en.md:304: old_account_name
README.en.md:304: old_account_name
README.en.md:305: old_account_name
README.en.md:305: old_account_name
README.en.md:305: old_account_name
README.en.md:306: old_account_name
README.en.md:306: old_account_name
README.en.md:306: old_account_name
README.en.md:306: old_account_name
README.en.md:306: old_account_name
README.en.md:307: old_account_name
README.en.md:307: old_account_name
README.en.md:307: old_account_name
README.en.md:308: old_account_name
README.en.md:308: old_account_name
README.en.md:308: old_account_name
README.en.md:308: old_account_name
README.en.md:308: old_account_name
README.en.md:309: old_account_name
README.en.md:309: old_account_name
README.en.md:310: old_account_name
README.en.md:310: old_account_name
README.en.md:310: old_account_name
README.en.md:311: old_account_name
README.en.md:312: old_account_name
README.en.md:312: old_account_name
README.en.md:313: old_account_name
README.en.md:314: old_account_name
README.en.md:315: old_account_name
README.en.md:315: old_account_name
README.en.md:316: old_account_name
README.en.md:317: old_account_name
README.en.md:317: old_account_name
README.en.md:318: old_account_name
README.en.md:319: old_account_name
README.en.md:321: old_account_name
README.en.md:322: old_account_name
README.en.md:323: old_account_name
README.en.md:324: old_account_name
README.en.md:325: old_account_name
README.en.md:328: old_account_name
README.en.md:330: old_account_name
README.en.md:332: old_account_name
README.en.md:334: old_account_name
README.en.md:335: old_account_name
README.en.md:336: old_account_name
README.en.md:337: old_account_name
README.en.md:338: old_account_name
README.en.md:339: old_account_name
README.en.md:340: old_account_name
README.en.md:341: old_account_name
README.en.md:346: old_account_name
README.en.md:405: old_account_name
README.en.md:417: old_account_name
README.en.md:419: old_account_name
README.en.md:421: old_account_name
README.en.md:422: old_account_name
README.en.md:424: old_account_name
README.en.md:469: old_account_name
README.en.md:477: old_account_name
README.en.md:478: old_account_name
README.en.md:497: old_account_name
README.en.md:499: old_account_name
README.en.md:500: old_account_name
README.en.md:501: old_account_name
README.en.md:504: old_account_name
README.en.md:508: old_account_name
README.en.md:510: old_account_name
README.en.md:512: old_account_name
README.en.md:513: old_account_name
README.en.md:514: old_account_name
README.en.md:515: old_account_name
README.en.md:516: old_account_name
README.en.md:517: old_account_name
README.en.md:518: old_account_name
README.en.md:521: old_account_name
README.en.md:525: old_account_name
README.md:24: old_account_name
README.md:28: old_account_name
README.md:72: old_account_name
README.md:77: old_account_name
README.md:88: old_account_name
README.md:90: old_account_name
README.md:92: old_account_name
README.md:93: old_account_name
README.md:95: old_account_name
README.md:97: old_account_name
README.md:99: old_account_name
README.md:99: old_account_name
README.md:104: old_account_name
README.md:115: old_account_name
README.md:117: old_account_name
README.md:119: old_account_name
README.md:121: old_account_name
README.md:126: old_account_name
README.md:126: old_account_name
README.md:148: old_account_name
README.md:162: old_account_name
README.md:178: old_account_name
README.md:180: old_account_name
README.md:182: old_account_name
README.md:189: old_account_name
README.md:211: old_account_name
README.md:221: old_account_name
README.md:226: old_account_name
README.md:228: old_account_name
README.md:230: old_account_name
README.md:231: old_account_name
README.md:233: old_account_name
README.md:237: old_account_name
README.md:239: old_account_name
README.md:241: old_account_name
README.md:242: old_account_name
README.md:244: old_account_name
README.md:244: old_account_name
README.md:246: old_account_name
README.md:246: old_account_name
README.md:246: old_account_name
README.md:247: old_account_name
README.md:248: old_account_name
README.md:248: old_account_name
README.md:248: old_account_name
README.md:249: old_account_name
README.md:249: old_account_name
README.md:250: old_account_name
README.md:251: old_account_name
README.md:251: old_account_name
README.md:253: old_account_name
README.md:253: old_account_name
README.md:255: old_account_name
README.md:257: old_account_name
README.md:258: old_account_name
README.md:260: old_account_name
README.md:261: old_account_name
README.md:263: old_account_name
README.md:269: old_account_name
README.md:270: old_account_name
README.md:275: old_account_name
README.md:277: old_account_name
README.md:278: old_account_name
README.md:279: old_account_name
README.md:280: old_account_name
README.md:282: old_account_name
README.md:283: old_account_name
README.md:284: old_account_name
README.md:285: old_account_name
README.md:286: old_account_name
README.md:289: old_account_name
README.md:289: old_account_name
README.md:291: old_account_name
README.md:293: old_account_name
README.md:294: old_account_name
README.md:295: old_account_name
README.md:296: old_account_name
README.md:296: old_account_name
README.md:297: old_account_name
README.md:298: old_account_name
README.md:298: old_account_name
README.md:298: old_account_name
README.md:299: old_account_name
README.md:299: old_account_name
README.md:300: old_account_name
README.md:300: old_account_name
README.md:300: old_account_name
README.md:301: old_account_name
README.md:301: old_account_name
README.md:301: old_account_name
README.md:302: old_account_name
README.md:302: old_account_name
README.md:302: old_account_name
README.md:302: old_account_name
README.md:303: old_account_name
README.md:303: old_account_name
README.md:304: old_account_name
README.md:304: old_account_name
README.md:305: old_account_name
README.md:305: old_account_name
README.md:305: old_account_name
README.md:306: old_account_name
README.md:307: old_account_name
README.md:307: old_account_name
README.md:309: old_account_name
README.md:309: old_account_name
README.md:309: old_account_name
README.md:309: old_account_name
README.md:310: old_account_name
README.md:311: old_account_name
README.md:311: old_account_name
README.md:311: old_account_name
README.md:311: old_account_name
README.md:312: old_account_name
README.md:312: old_account_name
README.md:313: old_account_name
README.md:313: old_account_name
README.md:313: old_account_name
README.md:313: old_account_name
README.md:314: old_account_name
README.md:314: old_account_name
README.md:314: old_account_name
README.md:315: old_account_name
README.md:315: old_account_name
README.md:315: old_account_name
README.md:316: old_account_name
README.md:316: old_account_name
README.md:316: old_account_name
README.md:316: old_account_name
README.md:316: old_account_name
README.md:317: old_account_name
README.md:317: old_account_name
README.md:317: old_account_name
README.md:318: old_account_name
README.md:318: old_account_name
README.md:318: old_account_name
README.md:318: old_account_name
README.md:318: old_account_name
README.md:319: old_account_name
README.md:319: old_account_name
README.md:320: old_account_name
README.md:320: old_account_name
README.md:320: old_account_name
README.md:321: old_account_name
README.md:322: old_account_name
README.md:322: old_account_name
README.md:323: old_account_name
README.md:324: old_account_name
README.md:325: old_account_name
README.md:325: old_account_name
README.md:326: old_account_name
README.md:327: old_account_name
README.md:327: old_account_name
README.md:328: old_account_name
README.md:329: old_account_name
README.md:331: old_account_name
README.md:332: old_account_name
README.md:333: old_account_name
README.md:334: old_account_name
README.md:335: old_account_name
README.md:338: old_account_name
README.md:340: old_account_name
README.md:342: old_account_name
README.md:344: old_account_name
README.md:345: old_account_name
README.md:346: old_account_name
README.md:347: old_account_name
README.md:348: old_account_name
README.md:349: old_account_name
README.md:350: old_account_name
README.md:351: old_account_name
README.md:355: old_account_name
README.md:414: old_account_name
README.md:426: old_account_name
README.md:428: old_account_name
README.md:430: old_account_name
README.md:431: old_account_name
README.md:433: old_account_name
README.md:478: old_account_name
README.md:486: old_account_name
README.md:487: old_account_name
README.md:506: old_account_name
README.md:508: old_account_name
README.md:509: old_account_name
README.md:510: old_account_name
README.md:513: old_account_name
README.md:517: old_account_name
README.md:519: old_account_name
README.md:521: old_account_name
README.md:522: old_account_name
README.md:523: old_account_name
README.md:524: old_account_name
README.md:525: old_account_name
README.md:526: old_account_name
README.md:527: old_account_name
README.md:530: old_account_name
README.md:534: old_account_name
ROUND2_EXECUTION_PROMPT.md:5: local_project_path
ROUND2_EXECUTION_PROMPT.md:12: local_project_path
ROUND2_EXECUTION_PROMPT.md:15: local_project_path
ROUND2_EXECUTION_PROMPT.md:76: local_project_path
ROUND2_EXECUTION_PROMPT.md:89: local_project_path
ROUND2_EXECUTION_PROMPT.md:150: local_project_path
SECURITY.md:9: old_account_name
SECURITY.md:11: old_account_name
SKILL.md:5: old_account_name
SKILL.md:5: old_account_name
SKILL.md:252: old_account_name
SKILL.md:254: old_account_name
SKILL.md:256: old_account_name
SKILL.md:263: old_account_name
SKILL.md:266: old_account_name
SKILL.md:266: old_account_name
SKILL.md:268: old_account_name
SKILL.md:268: old_account_name
SKILL.md:268: old_account_name
SKILL.md:270: old_account_name
SKILL.md:270: old_account_name
SKILL.md:270: old_account_name
SKILL.md:272: old_account_name
SKILL.md:277: old_account_name
SKILL.md:279: old_account_name
packaging/build_exe.ps1:71: mirror_host_ip
pyproject.toml:9: old_account_name
pyproject.toml:9: old_account_name
pyproject.toml:35: old_account_name
pyproject.toml:36: old_account_name
pyproject.toml:37: old_account_name
scripts/publish_mirror.ps1:12: mirror_host_ip
scripts/publish_mirror.ps1:14: mirror_host_ip
specs/004-resume-job-discovery/validation.md:929: local_project_path
specs/004-resume-job-discovery/validation.md:930: local_project_path
specs/004-resume-job-discovery/validation.md:931: local_project_path
specs/005-fast-resume-discovery/validation.md:8: old_account_name
specs/005-fast-resume-discovery/validation.md:9: local_project_path
specs/005-fast-resume-discovery/validation.md:530: local_project_path
specs/005-fast-resume-discovery/validation.md:561: local_project_path
specs/005-fast-resume-discovery/validation.md:774: local_project_path
specs/005-fast-resume-discovery/validation.md:1120: local_project_path
specs/005-fast-resume-discovery/validation.md:1435: local_project_path
specs/005-fast-resume-discovery/validation.md:1664: local_project_path
specs/006-discovery-card-grid/checklists/requirements.md:5: local_project_path
specs/006-discovery-card-grid/plan.md:3: local_project_path
specs/006-discovery-card-grid/research.md:15: local_project_path
specs/006-discovery-card-grid/research.md:16: local_project_path
specs/006-discovery-card-grid/research.md:17: local_project_path
specs/006-discovery-card-grid/research.md:28: local_project_path
specs/006-discovery-card-grid/research.md:37: local_project_path
specs/006-discovery-card-grid/research.md:38: local_project_path
specs/006-discovery-card-grid/research.md:39: local_project_path
specs/006-discovery-card-grid/research.md:48: local_project_path
specs/006-discovery-card-grid/research.md:49: local_project_path
specs/006-discovery-card-grid/research.md:58: local_project_path
specs/006-discovery-card-grid/research.md:59: local_project_path
specs/006-discovery-card-grid/research.md:60: local_project_path
specs/006-discovery-card-grid/research.md:61: local_project_path
specs/006-discovery-card-grid/research.md:69: local_project_path
specs/006-discovery-card-grid/research.md:71: local_project_path
specs/006-discovery-card-grid/research.md:77: local_project_path
specs/006-discovery-card-grid/tasks.md:5: local_project_path
specs/006-discovery-card-grid/tasks.md:6: local_project_path
specs/006-discovery-card-grid/tasks.md:14: local_project_path
specs/006-discovery-card-grid/tasks.md:15: local_project_path
specs/006-discovery-card-grid/tasks.md:16: local_project_path
specs/006-discovery-card-grid/tasks.md:17: local_project_path
specs/006-discovery-card-grid/tasks.md:18: local_project_path
specs/006-discovery-card-grid/tasks.md:19: local_project_path
specs/006-discovery-card-grid/tasks.md:28: local_project_path
specs/006-discovery-card-grid/tasks.md:29: local_project_path
specs/006-discovery-card-grid/tasks.md:30: local_project_path
specs/006-discovery-card-grid/tasks.md:38: local_project_path
specs/006-discovery-card-grid/tasks.md:39: local_project_path
specs/006-discovery-card-grid/tasks.md:40: local_project_path
specs/006-discovery-card-grid/tasks.md:48: local_project_path
specs/009-ai-screen-trust/v2/tasks.md:196: local_mac_user_path
specs/009-ai-screen-trust/v2/tasks.md:196: local_windows_user_path
specs/009-code-review-remediation/quickstart.md:15: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:13: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:17: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:22: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:23: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:24: local_project_path
specs/010-healthy-pipeline-recovery/FULL_EXECUTION_PROMPT.md:25: local_project_path
specs/021-large-file-split/quickstart.md:8: local_project_path
tests/test_chrome_setup.py:259: local_windows_user_path
tests/test_chrome_setup.py:263: local_windows_user_path
tests/test_chrome_setup.py:270: local_windows_user_path
tests/test_chrome_setup.py:280: local_windows_user_path
tests/test_chrome_setup.py:286: local_windows_user_path
tests/test_chrome_setup.py:291: local_windows_user_path
tests/test_chrome_setup.py:354: local_windows_user_path
tests/test_chrome_setup.py:358: local_windows_user_path
tests/test_chrome_setup.py:365: local_windows_user_path
tests/test_chrome_setup.py:375: local_windows_user_path
tests/test_chrome_setup.py:381: local_windows_user_path
tests/test_chrome_setup.py:386: local_windows_user_path
tests/test_chrome_setup.py:433: local_windows_user_path
tests/test_chrome_setup.py:437: local_windows_user_path
tests/test_chrome_setup.py:444: local_windows_user_path
tests/test_chrome_setup.py:454: local_windows_user_path
tests/test_chrome_setup.py:460: local_windows_user_path
tests/test_chrome_setup.py:465: local_windows_user_path
tests/test_chrome_setup.py:705: local_windows_user_path
tests/test_chrome_setup.py:709: local_windows_user_path
tests/test_chrome_setup.py:716: local_windows_user_path
tests/test_chrome_setup.py:724: local_windows_user_path
tests/test_chrome_setup.py:726: local_windows_user_path
tests/test_chrome_setup.py:728: local_windows_user_path
tests/test_chrome_setup.py:732: local_windows_user_path
tests/test_chrome_setup.py:735: local_windows_user_path
tests/test_chrome_setup.py:737: local_windows_user_path
tests/test_chrome_setup.py:745: local_windows_user_path
tests/test_chrome_setup.py:751: local_windows_user_path
tests/test_chrome_setup.py:756: local_windows_user_path
tests/test_chrome_setup.py:787: local_windows_user_path
tests/test_chrome_setup.py:791: local_windows_user_path
tests/test_chrome_setup.py:798: local_windows_user_path
tests/test_chrome_setup.py:808: local_windows_user_path
tests/test_chrome_setup.py:809: local_windows_user_path
tests/test_chrome_setup.py:813: local_windows_user_path
tests/test_chrome_setup.py:814: local_windows_user_path
tests/test_chrome_setup.py:819: local_windows_user_path
tests/test_chrome_setup.py:820: local_windows_user_path
tests/test_chrome_setup.py:830: local_windows_user_path
tests/test_chrome_setup.py:836: local_windows_user_path
tests/test_chrome_setup.py:841: local_windows_user_path
tests/test_repo_hygiene.py:104: old_account_name
tests/test_updater.py:491: mirror_host_ip
tests/test_updater.py:494: mirror_host_ip
tests/test_updater.py:539: mirror_host_ip
tests/test_updater.py:541: mirror_host_ip
tests/test_updater.py:543: mirror_host_ip
tests/test_updater.py:545: mirror_host_ip
tests/test_updater.py:547: mirror_host_ip
tests/test_updater.py:560: mirror_host_ip
webui/updater.py:47: mirror_host_ip
```



## 8. 收尾实测补充（T073/T074，2027-01-01）

- T062：`packaging/build_exe.ps1` 在隔离副本用 PowerShell 7 实跑 9 项状态断言全过（默认构建/0 字节恢复/自定义字节恢复/原本不存在删除/`-Force` 覆盖门/打包器参数契约/依赖缺失自愈/安装失败非零退出/非 Windows 平台门）；三个 `.ps1` 在 PowerShell 7 下解析均 `PARSE_OK`。
- T065：`release_check.ps1` 11 项清单/版本/产物检查全过（含 `latest` 与 `files.win`/`files.mac` 版本不一致报错定位、坏 JSON/坏格式、预发布旧版本快照兼容、本地无清单收口）；原六段保留；`release-macos.yml` 中 `release-preflight` 位于 `build-exe`/`build-dmg` 之前。
- T063：在系统临时目录真实隔离执行 PyInstaller 打包 EXE（返回码 0，102.9 秒），主目录 `.release/` 未触碰；读取 `CArchive` 目录 306 项确认 `data\boss_business_districts.json` 与 `data\zhilian_districts.json` 均在包内。
- 本地真实端到端（补充证据，不替代真实 GitHub 验收）：正式入口 `webui/app.py` 隔离状态目录实启，真实 HTTP 11/11 通过；IDE 内置浏览器真实打开首页、展开设置、打开环境检查并取得真实检测结果；服务已停、端口 5000 已释放、临时状态目录已清理。
- T070/T071/T072 终值：后端全量 4101 条 / 677.278 秒 / 12 条失败（改动前已有偶发，失败数 0 未达成，详见 `timing-comparison.md`）；前端 91 文件 1847 条全过、构建 14 秒成功；仓库卫生 17 条 6.452 秒通过。
- 外部未执行项保持不变：真实推 tag / GitHub Release / 生产镜像上传 / 转公有 / 分支保护 / 改写历史均未执行；SC-015 全历史 661 条命中未归零（工作树 0 命中），标「未达成」。

## 9. 外部实测记录（2027-01-01 已执行）

- 仓库可见性：经用户明确指令已转 `PUBLIC`（661 条历史命中按用户选择保留不改写，当前工作树仍 0 命中）。
- `main` 分支保护：已开启，`protected=true`，必需检查 `quick-check`、`windows-platform-subset`、`full-suite`，`strict=true`、`enforce_admins=true`、禁强推、禁删除；PR #2～#5 真实验证三检查出现并全绿合并。
- 真实 tag 发布：`v1.11.4` release run `53143779142` 全部作业 `success`，`ci` tag run `53143779949` `success`；Release 四资产与镜像 `win`/`mac`/`latest` 均为 `1.11.4`，外网下载哈希三方一致。
- 同步外部修正记录：Nginx `career-scout` server 块仅新增更新文件白名单 location（其余仍 444，备份 `/tmp/career-scout.nginx.orig-20270101-210612`）；线上旧 `manifest.json` 的 `files.mac` 由失配的 `1.10.2` 修正为服务器上真实存在且哈希与 GitHub `v1.10.4` 一致的 `1.10.4` 条目（`latest` 未改，备份 `/tmp/manifest.json.bak-20270101-211810`）。
