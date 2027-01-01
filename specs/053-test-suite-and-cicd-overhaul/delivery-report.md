# Spec 053 交付报告（T074）

## 0. 总状态

- **〈Spec 053 测试体系与 CI/CD 改造（本地与 GitHub 云端发版全链路）〉可交付**：仓库已按你的指令转公开，`main` 分支保护已开启，`v1.11.4` 已完成真实 GitHub 双平台打包、服务器镜像同步与 GitHub Release 发布，外网下载哈希三方一致。唯一保留未勾项是 T079 长期更新说明条数口径统一（本次按 5 条撰写，两套口径均满足）；另需你知晓：全历史 661 条旧信息（不含密码密钥）按你「首先将我的仓库转为公开」的决定未改写保留，仓库已公开。

## 1. 做了什么

- **A 测试体系**：
  - 全盘审计后端 + 前端全部测试文件（`audit-report.md`，289 条 AuditEntry：keep 111 / delete 99 / merge 48 / rewrite 31，未归类 0；337 项收集差额逐类归因）。
  - 删除/改写源码长相断言，保留策略守卫；删除断言逐条故障注入自证（99/99 `safe`，31/31 改写变红），见 `deletion-verification.md`。
  - 6 个按轮次命名的复审文件合并为 `tests/test_flow_track_atomicity.py`、`tests/test_flow_track_failure_closure.py` 并删除源文件；架构类用例迁入 `tests/test_architecture_boundaries.py`，用例多重集与断言指纹守恒（T040）。
  - 建库模板库 `tests/db_template.py` + `tests/__init__.py` 钩子与真实睡眠探测；分层登记 `tests/tiers.py`（180 模块：fast 77 / mid 101 / slow 2）与 `tests/run_tier.py`；快层 1732 条 15.948s 且 0 真实睡眠/网络/子进程。
  - 覆盖矩阵：平台 15 维、入口、状态三套矩阵与 `tests/coverage_manifests/` 清单；测试自身健康守卫 `tests/test_test_health.py`（≤480 行、整文件 1.67–1.72s、四类守卫全部硬拦）。
  - 行数红线统一入卫生检查（Python 800 / Vue 1200，5 个真实超限文件只降不升棘轮）；历史过严行数门槛删除，历史区间审计只绑定对应交付。
- **B CI/CD 与公开准备**：
  - `ci.yml` 拆快检查（push/PR：卫生+前端构建测试+后端快层）与全量（PR/定时/tag）；Windows 平台子集清单 12 模块接入 `run_tier --include-file`。
  - `release-macos.yml` 统一双平台发布：`release-preflight` 前置版本/摘要/清单检查 → 双测试门禁（含 Windows 子集）→ EXE/DMG 并行构建 → 仅 tag push 执行镜像同步与 Release 发布（防 `workflow_dispatch` 半发布）；`release_check.ps1` 补镜像清单版本一致性；`publish_mirror.ps1` 自包含远端原子合并。
  - 打包脚本对齐：依赖自动安装、临时目录构建、镜像地址环境变量注入、`mirror_host.txt` 字节级备份恢复；两个 `.spec` 补收 `zhilian_districts.json` 与 `boss_business_districts.json`（真实隔离打包 102.9s 并解包确认在 `data\` 下）。
  - `scripts/scan_git_history.py`（218 行）全历史敏感信息扫描；`cicd-and-public-prep.md` 含 661 条处置清单与分支保护必需检查清单（只列清单，未执行外部动作）。

## 2. 删了什么

- **后端/前端断言处置**：AuditEntry 289 条中 `delete` 99 条（behavior 4 / surface 75 / duplicate 20）、`merge` 48 条、`rewrite` 31 条、`keep` 111 条。
- **前端 17 个 spec 的读文件断言**：84 处原始命中 = 17 行 import/绑定 + 67 处 `readFileSync` 调用，处置后保留 8 处调用全部服务于 `keep` 策略守卫（跨语言契约 `test_qiancheng_filters.py:99-107` 按例外保留）。
- **删除 6 个按轮次命名的复审文件**：`test_b096_round2_review.py`、`test_b096_round3_review.py`、`test_b096_round4_review.py`、`test_b096_quality_round4.py`、`test_b096_final_review.py`、`test_b096_review_regressions.py`（内容按契约去重合并到两个流程测试文件与 `test_architecture_boundaries.py`，多余副本删除）。
- **平台条件跳过**：15 处 → 4 处（保留 4 处有 SkipRecord 与原因/覆盖缺口/发布说明，位于 `test_window_controls.py`）。
- **测试用例总数**：后端 4089 → 4101（测试侧净增 12）→ 追加连接单测后 4106；前端 91 文件 1847 条全过（清理了脚本合并误重复的 38 条副本与 1 条错误期望）。

## 3. 守卫拦住了什么（全部实测报红，详见 `matrix-red-evidence.md`）

- **平台覆盖矩阵（T050 / SC-008）**：进程内假平台 `fakeplat053` 不写测试，9 个阻断维 0.36s 报红（注册表替换场景 0.609s，均 ≤10s），移除后恢复全绿；前端单方多平台 4 格报红。
- **入口/状态矩阵（T051/T052）**：清单多出不存在入口/状态、代码新增未登记入口/状态均报红；注释造假、只点击无断言、自比较、注释充数值均被 `entry_issues` / `state_entry_issues` 拒绝。
- **测试健康守卫（T053/T054）**：四类坏样本全部抓出、对照组 0 误报；四类基线各 +1 均报红；平台跳过放大到 5 报 `5 not less than or equal to 4`；树干平台名棘轮收紧 4→3 报 `webui/account_round_robin.py: 4 > 基线 3`。
- **测试基建（T025/T026/T024）**：删分层登记/快层加外部依赖/重复登记均红；快层注入 0.1s 睡眠报红并列出位置；`run_tier` 清单缺失/未登记模块非零退出。
- **行数红线（T034/T035）**：800/1200 边界未登记 801/1201 报红、800/1200 通过；5 个超限文件加一行报红；600 行与历史行数门槛已删。
- **表面改动不变红（T030/T032/SC-003）**：隔离沙箱干净基线 214（后端）+ 652（前端）全过；9 组变异（产品文案、界面文案、样式数值、拆文件、重命名内部函数）全部 0 失败（11/11 含两组基线全过）。
- **前端平台注册守卫（T056）**：临时删 `zhitong` URL 归一登记，2 条 Vitest 用例变红，恢复全绿。
- **模板库排除名单（T022）**：删索引迁移在排除名单内真实变红，移出名单后被预热门模板遮蔽成通过；删迁移 28 建表 3/55 变红；破坏备份版本门 2/3 变红；非排除对照 6 条复制 6 次模板。
- **打包与发布脚本（T062/T063/T065）**：PowerShell 7 解析 3 脚本全部 `PARSE_OK`；`build_exe.ps1` 9 项状态断言全过；`release_check.ps1` 11 项清单/版本/产物检查全过且原六段保留；`release-preflight` 位于两个构建之前；真实隔离打包 EXE 102.9s 解包确认两个数据文件。
- **真实本地端到端**：正式入口 `webui/app.py` 实启 11/11 HTTP 检查通过（首页资源/会话/4 平台注册/筛选标签/374 城市/设置写入读回与落盘/非法参数 400/未授权 403）；IDE 内置浏览器真实打开首页、展开设置、打开环境检查并拿到真实检测结果；服务已停端口已释放。

## 4. 基线与终值对照

| 指标 | 基线（改动前） | 终值（改动后） | 结论 |
|---|---|---|---|
| 后端全量用例数 | 4089 | 4101 → 追加修复后 4106 | 不低于基线 ✓ |
| 后端全量耗时 | 1798.080s | 原 T070：677.278s；追加修复后：1305.782s | 均不慢于改动前 ✓ |
| 后端全量失败数 | 18（16F+2E） | 原 T070：12；追加授权修连接层后：**0** | 修复后失败数为 0 ✓ |
| 快层 | 77 模块 128.69s（含真实等待/连接） | 1732 条 15.948s，0 睡眠/网络/子进程 | 达标 ✓ |
| 建库模板（test_store_domains 99 条） | 89.33s（无模板） | 11.75s（模板） | 约 7.6x ✓ |
| 测试健康守卫整文件 | 初版 8.19s | 1.672–1.717s（471 行） | ≤2s ✓ |
| 前端全量测试 | —（17 spec 读文件断言 84 处） | 91 文件 / 1847 条 / 94.50s 全过 | ✓ |
| 前端构建 | — | 14s 成功（vue-tsc 无错 + vite build） | ✓ |
| 仓库卫生 | 17 条（T001 时 1 条失败因未暂存文件） | 17 条 6.452s OK（全部暂存后复测） | ✓ |

## 5. 未执行项与未达成项（如实报告，不隐藏）

1. **T070「失败数为 0」原未达成 → 经用户追加授权修复后已达成**：原测试侧收口全量 4101 条有 12 条失败（11F+1E），全部为改动前已存在的 Windows SQLite WAL 并发偶发/后台线程时序竞态（9 条与 T001 基线同一方法、3 条位于未改动文件的同家族偶发），当时因 A 部分禁止改产品代码而如实标未达成。后用户明确指令「肯定要修复啊」授权修连接层，终态全量 4106 条 / 1305.782s / 0 失败 0 报错（OK）（见第 7 节与 `timing-comparison.md` 第 7 节；原 12 条清单保留在 `timing-comparison.md` 第 1 节可追溯）。
2. **SC-015 未达成**：`scan_git_history.py` 全历史扫描 661 条命中（凭据/私钥类 0；全部为旧账号名、历史本地路径、旧镜像 IP），当前工作树 0 命中。改写 Git 历史在 Out of Scope 且需你单独决定，因此未改写历史；在清零前不得转公有。
3. **GitHub 真实流水线验收未执行**：未推送提交/tag、未触发真实云端双平台出包、未上传 EXE/DMG 与 `.sha256`、未创建 GitHub Release、未同步生产镜像服务器。本地可验证部分（YAML 结构与依赖、PowerShell 7 语法、脚本故障注入、真实本地打包与解包、镜像合并脚本）均已实测通过；`spec.md` Verification Scope 明确允许对无法执行的 GitHub 环境项报告「未执行」。
4. **仓库转公开与分支保护未执行**：只产出分支保护必需检查清单（`cicd-and-public-prep.md` 第 5 节），未改仓库可见性、未开启保护。
5. **口径备注**：T053「整文件运行 ≤2 秒」按 unittest 实测测试执行时间 1.672–1.717s 达成；含 `uv run` 解释器启动的总墙钟 2.39–2.44s（启动开销约 0.7s），一并如实披露。
6. **已知未改冲突（遵守「不许改你的话」）**：`AGENTS.md` 更新说明规范写「3~6 条封顶、约 25 字」而 `scripts/release_summary.py` 既有校验为 3–8 条；未擅自修改你的规范或既有脚本，保持原状待你定。

## 6. 证据文件索引（四类验收证据 + 前置报告）

- `audit-report.md`：全盘审计与冻结 AuditEntry 正本（含 §4.5 审查后实测结果同步）。
- `timing-comparison.md`：T001 vs T070 耗时/用例/失败对照与构成说明（T073 证据二）。
- `deletion-verification.md`：99 条 DeletionRecord 全量逐条 + 31 条 rewrite 变红证据（T073 证据三，DeletionRecord 唯一存放处）。
- `matrix-red-evidence.md`：三套矩阵、四类健康守卫、测试基建、行数红线、模板库反事实、表面改动不变红、真实端到端与打包/发布脚本报红输出（T073 证据四）。
- `cicd-and-public-prep.md`：CI/CD 改造、打包对齐、发布流水线、扫描器与 661 条处置清单、分支保护清单。
- `tasks.md`：任务清单与勾选（仅勾选真实完成项；未达标/未执行项保留未勾并注明原因）。

## 7. 用户追加授权：数据库并发只读错误修复（T075 闭环）

- **授权与边界**：用户在交付后明确回复「肯定要修复啊」，授权修复这 12 条偶发失败；此处产品代码改动（`webui/store.py`、`webui/store_helpers.py`）属用户在原 Spec A「不改产品运行代码」边界之外单独追加授权的缺陷修复，单列记录，不回改前文历史口径。全仓产品代码改动仅此 2 个文件 + `tests/test_concurrency.py` 新增 5 条单测。
- **定性**：不是业务筛选/状态机逻辑写错。纯 `sqlite3` 标准库脚本（无项目业务代码）在同样「每次操作新开连接再关闭」并发写下复现同一 `attempt to write a readonly database`；失败线程死在 SQL 写入阶段，还没进入业务判断。产品层原因是每次操作即开即关连接放大了底层句柄只读竞态。
- **改法与安全性**：在 `TaskStore._connection()` 把连接交给调用方前，先执行 `BEGIN IMMEDIATE` 写锁探测并立即回滚；若遇只读错误则关闭旧连接、短退避后重开（最多 6 次），确认可写后才进入业务块。重试只发生在把连接交给业务之前，业务块绝不重跑；非只读错误与业务自身异常均不重试，失败连接全部显式关闭。
- **验证结果**：纯库对照 12000 次写普通写法有 7 次报错、探测重开写法 0 次；5 条 TDD 单测先 RED 后 GREEN；原偶发测试加压 100 次 0 失败；相邻 169 条全过；卫生 17 条 OK；**终态干净全量 4106 条、1305.782 秒，0 失败 0 报错（OK，EXIT=0）**，较基线 1798.080 秒仍快 27.4%。

## 8. 外部平台真实验收记录（2027-01-01，用户授权「全部做完」后执行）

### 8.1 已真实完成的外部动作（全部实测核验）
- **仓库转公开**：`gh repo edit` 设为 `public`，回读确认 `visibility=PUBLIC`。按用户明确指令，历史 661 条命中（旧账号名、历史本地路径、旧镜像 IP；凭据/私钥类为 0）保留不改写；原 SC-015 未达成的历史数据说明仍见第 5 节与 `cicd-and-public-prep.md` 第 8 节，由用户本次指令豁免该门槛。
- **`main` 分支保护**：在 PR #2 真实确认 `quick-check`、`windows-platform-subset`、`full-suite` 三个检查名原样出现后开启。回读确认 `protected=true`、三个必需检查、up-to-date 严格模式、`enforce_admins=true`（管理员不可绕过）、禁止强推、禁止删除主分支；个人仓库未设必需审批人数以免自审死锁。PR #2/#3/#4/#5 均走 PR 检查全绿后合并，主题分支合并后本地与远端均删除。
- **普通推送快检时效（T060）**：普通分支 push 实测 `quick-check` 1 分 21 秒～2 分 01 秒完成（≤10 分钟），`windows-platform-subset` 50～64 秒通过，`full-suite` 在普通 push 按设计跳过；PR 上三检查全跑且 Linux 全量（约 4 分钟）全过。
- **真实发布流水线（`v1.11.4`）**：release run `53143779142` 终态 7 个作业全部 `success`（`release-preflight`、`test-gate`、`test-gate-windows`、`build-exe`、`build-dmg`、`publish-mirror`、`publish-release`）；`ci` 标签全量 run `53143779949` 亦 `success`。
- **GitHub Release 与镜像三方一致**：Release `https://github.com/Czilasy/career-scout-preview/releases/tag/v1.11.4` 含 4 资产（EXE 24,636,804 字节、DMG 24,209,059 字节及各自 `.sha256`）。外网读取 `manifest.json`：`latest`/`win`/`mac` 均为 `1.11.4`，5 条更新说明；从外网真实下载两包计算 SHA256，与镜像清单和 GitHub 资产 `digest` 三方完全一致（EXE `2a6e70fc...`、DMG `0def6a30...`），`.sha256` 链接 200 且内容相符。

### 8.2 真实云端验证发现并修复的问题（全部留痕）
1. **PR 快检/全量作者邮箱误判**：GitHub PR 自动合并提交的提交者为 `noreply@github.com`，`test_commit_identity_email_is_gmail` 直接查 HEAD 误判失败。改为与相邻检查一致的 `--no-merges -1` 查最近项目提交（PR #2 复跑 Linux 全量与快检全绿）。
2. **前程短路径 E2E 浏览器边界替身不全**：测试注释声明只替浏览器边界，但漏 mock 启动调试浏览器 `ensure_chrome_ready`，本机有调试浏览器掩盖了问题，Linux 云端无浏览器停在 `ensure_chrome` 转 `paused`。补齐门面 `webui.pipeline_exec.ensure_chrome_ready` 替身（业务流水线、入库与接口仍全真），Linux 全量全绿。
3. **DMG 自检瞬时占用误报**：`hdiutil create` 刚结束即 `hdiutil verify` 报 `Resource temporarily unavailable`。自检加仅针对资源忙/暂时不可用错误最多 5 次退避重试（真损坏错误立即失败），DMG 自检后续多次通过。
4. **镜像本地预演裸 Python 缺依赖**：`publish-mirror` 内嵌预演用 `python3`（非虚拟环境）导致 `sys.executable` 调 `release_summary.py` 找不到 `requests`。改为 `uv run python -` 并用隔离模拟脚本验证通过。
5. **macOS 云端 runner 排队超时**：`build-dmg` 两次在队列中约 15 分钟未分配机器、0 步骤被 GitHub 取消（`runner_name` 为空、steps 为 0），守卫均正确阻止后续半套发布。通过原生 `rerun --failed` 重排后打包通过（已测过的门禁与 EXE 不重复跑）。
6. **跨境 `scp` 单流 45 分钟超时**：实测线上跨境链路约 16～25KB/s，`scp` 传 50MB 超 45 分钟被杀；期间 `manifest.json` 原子保护使线上旧清单完全未被污染。改为 `publish_mirror.ps1` 并行 `rsync` 断点续传 + 保活 + 失败续传重试（无 `rsync` 回退 `scp` 有限重试），`publish-mirror` 超时上限调至 120 分钟；`v1.11.4` 实测约 37 分钟传完并一次通过哈希核对与原子清单替换。
7. **Nginx 更新白名单缺失与线上旧清单指针不一致**：
   - 服务器 80 端口既有规则 `location / { return 444; }`（2026-11-16 防 IP 直探规则）未放行更新路径，导致客户端 `http://<IP>/manifest.json` 与安装包下载在服务器本机也回空响应。最小修改：仅在 Career Scout 专属 server 块内加白名单放行 `/manifest.json` 与 `/CareerScout-vX.Y.Z.(exe|dmg|.sha256)`，`nginx -t` 通过后平滑 reload，原配置备份于服务器 `/tmp/career-scout.nginx.orig-20270101-210612`。实测清单与安装包 200、其它未知路径仍回 444 断开，其它站点未动。
   - `v1.11.4` 首次 `release-preflight` **真实拦截了线上旧清单不一致**（`mac 1.10.2 != latest 1.10.4`，SC-014/T077「线上版本不一致构建前拦截」在真实环境生效的直接证据）。核对服务器上实际 `v1.10.4.dmg` 的 SHA256 与 GitHub Release `v1.10.4` 资产完全一致后，备份原清单至 `/tmp/manifest.json.bak-20270101-211810` 并原子修正 `files.mac` 指针（`latest` 保持 `1.10.4` 不变），随后重跑 preflight 即通过。

### 8.3 本版发版小插曲说明
`v1.11.1`、`v1.11.2`、`v1.11.3` 三个标签在调试过程中推送，分别停在 DMG 自检、镜像预演 Python 环境、Mac 排队/45 分钟跨境超时阶段，均未生成 GitHub Release、未把对应版本写入镜像清单。其未发布的更新说明已逐次并入最终成功发布的 `1.11.4`（对应 CHANGELOG 仅保留已发布的 `1.11.4` 段），三个历史标签按不改写远端标签原则保留原指向。唯一仍待你拍板项为 T079（长期统一 3~6 与 3–8 条口径），不阻塞本次发版。
