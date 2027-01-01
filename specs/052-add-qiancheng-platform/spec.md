# Feature Specification: 接入第四平台前程无忧（052）

**Feature Branch**: `052-add-qiancheng-platform`

**Created**: 2026-12-31

**Status**: 需求已冻结；平台事实已完成真机核实

**Input**: 新增前程无忧（51job）平台，把其搜索抓取链路作为核心，接入 Career Scout 现有的筛选、进度、结果、历史、导出、岗位反馈、继续筛选、重抓、浏览器账号、数据库迁移、打包与文档等全部能力；与 BOSS、智联、智通平级，不干扰老平台任何既有行为。

## 已冻结的需求决策

1. **平台身份**：平台键 `qiancheng`，显示名「前程无忧」，界面短标签「前程」，官方域名 `51job.com`。
2. **「全部」模式**：BOSS、智联、智通、前程无忧四轨并行；同平台串行、跨平台并行；单轨暂停/继续/终止/失败重试与单轨异常隔离沿用现有机制。
3. **登录策略**：前程无忧列表在游客态即可返回完整数据，**不强制登录**；任务仍绑定独立浏览器账号与独立 profile/端口。遇到登录墙、WAF 滑块或访问验证时整轨停工并如实提示，不自动绕过。
4. **抓取边界**：只读。只取搜索列表与列表自带字段，不做投递、收藏、联系招聘者、获取联系方式等任何写操作。
5. **详情策略**：列表项已含 JD 正文（`jobDescribe`），**不打开详情页**；详情页不进入本期范围。
6. **私有筛选**：只纳入真机验证有完整选项的 `company_type`；`issue_date` 参数有效但平台网页端无官方标签，`function` 参数有效但平台不暴露完整选项，二者不纳入首版，避免假选项。
7. **地区能力**：只开放「全国 / 城市」。区县参数在结果充足时严格命中、结果稀疏时平台自动扩展到其他区，**不是严格过滤**，首版不展示区县选项。
8. **去重方向**：前程无忧单向对比 BOSS、智联、智通；三平台对手表保持不变，输出零变化。
9. **行数红线口径**：Vue 文件以 1200 行为参考线，**允许为挂载产生微弱超出，不作为硬性阻断**，也不需要逐次请示；业务逻辑仍优先放 `webui/src/qiancheng/`，只有成规模追加逻辑才需要另立拆分 Spec。
10. **迁移备份**：允许把 `zhitong_migration.py` 的备份阈值与判定抽取到通用 `webui/migration_backup.py`，属窄改动，行为必须等价；其余智通逻辑不动。
11. **推广/过期**：保留“为真时剔除/不招聘并计数”的条件规则，只用合成 fixture 验证，不作为已证实平台行为；不凭猜测扩大范围。
12. **实施前置**：先完成平台注册表收敛（[preconditions.md](./preconditions.md) 的 A 类），否则 052 不进入实施；收敛范围与验收见该文件。

## 平台事实（2026-12-31 真机核实）

- 列表接口：`GET https://we.51job.com/api/job/search-pc`，返回 `status:"1"` 表示成功，数据在 `resultbody.job.items[]`。
- 页内同源请求**不需要 `sign`、`partner`、`user-token` 等页面动态参数**；游客态（无 `accountId`）可返回完整列表。
- 分页：`pageSize=20`、`pageNum` 有效；`totalCount` 封顶 1000，最多 50 页；第 51 页返回空列表且 `totalCount=0`。
- URL 上的 `pageNum` 会被前端忽略；分页只能通过接口参数推进，不能靠点击分页控件。
- 列表项自带完整 JD：500 条样本 0 条空，长度最小 27、中位 359、最大 5352；短 JD 存在。
- 列表字段包含：`jobId`、`jobName`、`fullCompanyName`、`provideSalaryString`、`jobSalaryMin/Max`、`jobAreaString`、`jobAreaLevelDetail`、`workYearString`、`degreeString`、`issueDateString`、`companySizeString`、`companyTypeString`、`industryType1Str`、`hrName`、`hrPosition`、`jobHref`、`jobTagsList`、`jobWelfareCodeDataList`、`isPromotion`、`isExpire`、`isReprintJob`。
- 官方字典：薪资 12 项、工作年限 6 项、学历 7 项、公司规模 7 项、公司性质 11 项、工作类型 3 项、地区 37 个省级条目（含城市与区县）、行业 15 个大类及子行业；行业必须使用叶子码。
- 推广/过期：500 条样本中 `isPromotion`、`isExpire` 均为 0，字段存在但未观察到真值；`isReprintJob` 500/500 为真，语义不明，不使用。
- 风控：本轮未触发 WAF、无滑块；未观察到 `acw_sc__v2`，但它是已知 WAF 信号，识别逻辑用合成 fixture 验证，真实触发形态待真机；Cookie 名包含 `ssxmod_itna`、`sensorsdata2015jssdkcross` 等。

## 树叶清单（首版，逐项来源与核实日期）

| 树叶 | 内容 | 来源 | 核实日期 |
|---|---|---|---|
| 城市码 | 37 个省级条目；上海 `020000`；区县码不采集、不存快照 | 官方 `d_area` 字典 | 2026-12-31 |
| 薪资档位 | 12 项（01–12） | 官方 `d_search_providesalary` | 2026-12-31 |
| 年限档位 | 6 项（01–06） | 官方 `d_search_workyear` | 2026-12-31 |
| 学历档位 | 7 项（01–07） | 官方 `d_search_degreefrom` | 2026-12-31 |
| 公司规模 | 7 项（01–07） | 官方 `d_search_companysize` | 2026-12-31 |
| 公司性质 | 11 项（01–11） | 官方 `d_search_cottype` | 2026-12-31 |
| 行业 | 15 大类 + 子行业；仅叶子码有效 | 官方 `d_resume_industry_new` | 2026-12-31 |
| 字段名 | `jobDescribe`、`provideSalaryString`、`jobAreaLevelDetail`、`isPromotion` 等 | 真机列表响应 | 2026-12-31 |
| 能力有无 | 无区县严格过滤、无发布时间官方标签、无完整职能选项 | 真机筛选面板 + 参数实测 | 2026-12-31 |
| 判定口径 | `status:"1"` 成功、1000 条/50 页上限、页内请求免签名 | 真机接口实测 | 2026-12-31 |

以上树叶只属于 `qiancheng` 树枝，不得写入树干、公共 schema 或通用组件；BOSS、智联、智通的树叶各自维护，不复制、不横移。

## User Scenarios & Testing

### User Story 1 - 单独使用前程无忧跑通完整求职闭环 (Priority: P1)

用户把平台切换为「前程无忧」，输入关键词、选择城市、设置页数与筛选条件启动任务。系统在独立前程无忧浏览器环境中，用页面内同源请求拉取搜索列表，按页解析岗位、剔除无效项、读取列表内 JD 与字段、入库并进入现有筛选与展示流程。

**Why this priority**: 这是新平台能用的最小闭环，决定 052 是否成立。

**Independent Test**: 全 mock 的页内请求响应 fixture 下运行单平台任务，验证预检、分页、字段映射、空结果、平台上限与验证信号；游客态与登录态各跑一遍契约用例。

**Acceptance Scenarios**:
1. **Given** 前程无忧浏览器环境可用，**When** 用户单选前程无忧并启动任务，**Then** 系统按「关键词 × 城市」逐页拉取列表，岗位入库且平台标记为 `qiancheng`。
2. **Given** 游客态可返回列表，**When** 执行任务，**Then** 系统不因未登录拒绝任务；若页面出现登录墙或访问验证，则以对应原因停工并提示。
3. **Given** 第 50 页返回 17 条、第 51 页返回空列表且 `totalCount=0`，**When** 翻页，**Then** 系统按“平台结果上限”正常结束，不误判为“暂无岗位”。
4. **Given** 列表项含 `jobDescribe`、薪资、地区、经验、学历、公司、HR、标签与 `jobHref`，**When** 解析，**Then** 全部映射到统一岗位结构，JD 直接取自列表，不发起详情请求。
5. **Given** 页面出现 WAF 滑块或访问验证信号，**When** 适配器识别，**Then** 映射为现有验证错误码并整轨停工，不自动绕过。

### User Story 2 - 「全部」模式下四平台并行且互不干扰 (Priority: P1)

用户选择「全部」启动任务时，BOSS、智联、智通、前程无忧四条轨道并行执行；任意轨道暂停、继续、终止、失败重试或异常停工都不影响其他三轨。

**Why this priority**: 新平台必须真正接入统一调度，而不是孤立入口。

**Independent Test**: 构造四轨模拟 `JobSource`，其中前程无忧轨分别注入正常、游客态、验证拦截三类结果，验证调度、单轨控制作用域与异常隔离。

**Acceptance Scenarios**:
1. **Given** 四平台环境就绪，**When** 提交 `selection="all"`，**Then** 展开为四条轨道并行执行。
2. **Given** 四轨运行中，**When** 对前程无忧轨执行暂停/继续/终止/重试，**Then** 只作用于该轨。
3. **Given** 前程无忧轨触发验证，**When** 该轨停工，**Then** 其进度卡如实显示原因，其余三轨继续。
4. **Given** 四轨同时访问浏览器，**When** 连接 CDP，**Then** 各自使用独立端口与 profile（BOSS 9222、智联 9223、智通 9224、前程无忧 9225，目录后缀 `.qiancheng`），互不争用。

### User Story 3 - 前程无忧岗位打通结果、历史、导出与周边全部功能 (Priority: P1)

结果页、历史抽屉、继续筛选、重抓、岗位反馈、导出 CSV、搜索条件配置包、浏览器账号管理里都能正常使用前程无忧；旧的三平台配置包与草稿恢复后原样可用。

**Why this priority**: 用户要的是“接上全身”，不是“只能抓不能看”。

**Independent Test**: 构造四平台混合结果与历史轮，逐项验证结果筛选、合流、导出、历史切换、继续筛选、重抓、反馈保存、外链打开、账号弹窗与新旧配置包恢复。

**Acceptance Scenarios**:
1. **Given** 前程无忧轨已产出岗位，**When** 查看「全部」结果、切换到「前程无忧」筛选或导出 CSV，**Then** 岗位全部出现且带正确运行来源。
2. **Given** 历史抽屉/一键筛选切换到前程无忧页签，**When** 渲染，**Then** 展示前程无忧自己的记录与筛选值，不回退成 BOSS。
3. **Given** 对一条前程无忧岗位执行反馈或打开原链接，**When** 提交/跳转，**Then** 反馈接受 `qiancheng`，外链白名单放行 `51job.com` 官方域名并打开干净详情链接。
4. **Given** 保存含前程无忧筛选值的配置包并重新载入，**When** 恢复，**Then** 公共与私有筛选值完整恢复；旧三平台配置包恢复值不变。

### User Story 4 - 跨平台去重覆盖前程无忧且单向保护老平台 (Priority: P1)

跑前程无忧时，用 BOSS、智联、智通已收录岗位做跨平台去重；跑 BOSS、智联、智通时，仍只按各自原对手表去重，绝不拉取前程无忧数据反向污染。

**Why this priority**: 第四平台不能改变前三平台的结果口径。

**Independent Test**: 在模拟存储中放入四平台同名岗位，分别触发四个平台的去重，核对对手集合与结果。

**Acceptance Scenarios**:
1. **Given** 四平台库中都有同名岗位，**When** 执行 BOSS/智联/智通去重，**Then** 对手集合与接入前程无忧前完全一致。
2. **Given** 同上数据，**When** 执行前程无忧去重，**Then** 对手平台为 BOSS、智联、智通。
3. **Given** 任意已知平台缺少去重对手配置，**When** 执行去重，**Then** 测试必须失败（禁止静默空对手）。

### User Story 5 - 树枝边界清晰，对三平台零污染 (Priority: P1)

前程无忧所有私有规则、参数转换、字段解析、URL 归一、字典加载与信号识别都放在自己的模块里；通用主干只做注册与查表；BOSS、智联、智通抓取/筛选专属文件零改动（`zhitong_migration.py` 仅允许备份判定抽取）。

**Why this priority**: 这是 AGENTS.md 的树干/树枝硬约束，也是 051 已建立的验收基线。

**Independent Test**: import 边界扫描、老平台输出黄金等价、Git diff 核查、旧库迁移前后数据比对，全部离线自动执行。

**Acceptance Scenarios**:
1. **Given** 前程无忧模块落盘，**When** 运行 import 边界扫描，**Then** 对 BOSS/智联/智通专属模块与脚本的 import 次数为 0。
2. **Given** 接入完成，**When** 查看 Git 变更，**Then** 三平台抓取/筛选专属文件修改行数为 0；`zhitong_migration.py` 仅备份判定抽取。
3. **Given** 相同的老平台任务输入，**When** 对比接入前后计划项、profile、端口、筛选映射与快照输出，**Then** 完全一致。
4. **Given** 旧迁移版本正式库副本，**When** 升级到迁移 42，**Then** 存量三平台数据、索引、外键完整，升级前已生成一致性备份。

### Edge Cases

- **游客可用**：未登录也能拿列表；不把“未登录”当失败，但页面出现登录墙/验证时必须停工。
- **平台结果上限**：`totalCount` 观测在 994–1000，封顶约 1000，最多 50 页；第 51 页空列表 + `totalCount=0`，必须归因为“平台上限”，不能报“暂无岗位”。实现以“50 页”或“`totalCount >= 1000`”任一触发为准，997 只是本次观测值。
- **页码参数**：URL 上的 `pageNum` 被忽略，分页只能通过页内请求参数推进。
- **状态码口径**：接口 `status` 为字符串 `"1"` 表示成功，不能只按 HTTP 200 判定。
- **推广/过期字段无真样本**：`isPromotion`、`isExpire` 字段存在但未观察到为真；实现时按字段剔除并计数，但不得凭猜测扩大剔除范围。
- **JD 长度不均**：最短 27 字、中位 359 字、最长 5352 字；短 JD 如实保留，不伪造详情。
- **字段缺失/结构变化**：响应结构或关键字段缺失时返回 `invalid_output`，不静默当正常岗位入库。
- **字典缺失**：城市或筛选字典快照不可用时，平台 `enabled_for_new_tasks=false`，不展示空选项或伪选项。
- **CDP 端口冲突**：9225 被占用且无法确认归属时如实报错，不 kill 无关进程、不串连其他平台端口。
- **配置包/草稿兼容**：旧快照无 `qiancheng` 槽位时按空默认补齐；不得重写历史快照中三平台原值。
- **未知平台回退**：任何未知平台键不得静默变成 BOSS；`latest_round`、`ai_filters`、跨平台去重对手表三处静默回退点必须消除并加测试。
- **区县稀疏扩展**：区县参数在结果不足时平台会扩展到其他区；首版不展示区县，避免用户误以为结果严格限定。

## Requirements

### Functional Requirements

- **FR-001（平台注册）**：注册键 `qiancheng`、显示名「前程无忧」、短标签「前程」，提供筛选 schema、城市目录、URL 归一、登录空间解析与 source 工厂；未知平台显式报错，不回退 BOSS。
- **FR-002（四轨并行）**：平台总名单与 Flow 允许值包含 `qiancheng`；`selection="all"` 展开为四条轨道。
- **FR-003（独立进度与单轨控制）**：四轨进度区显示前程无忧独立进度卡；单轨暂停/继续/终止/重试只作用于本轨。
- **FR-004（单轨异常隔离）**：前程无忧轨异常不终止、不改写其他三轨状态。
- **FR-005（独立 profile 与端口）**：profile 目录为 `chrome-profile.qiancheng`，CDP 默认端口 9225；打开/关闭/删除保护、冲突检查、冻结身份核对必须覆盖该目录与端口。
- **FR-006（免登录与验证停工）**：任务不强制登录；检测到登录墙、WAF 滑块、`acw_sc__v2` 或访问验证时映射现有验证错误码并整轨停工，不实现任何绕过。`acw_sc__v2` 本轮未触发，识别逻辑用合成 fixture 验证，真实形态待真机。
- **FR-007（页内同源请求）**：列表请求必须在已打开的 `we.51job.com` 页面上下文内发起，携带浏览器 Cookie；不得伪造 `sign`、`user-token`、`partner`、`property`、`decode__1048` 等页面动态参数，不引入 Playwright、Selenium、Scrapy、BeautifulSoup 等新依赖。
- **FR-008（接口契约）**：请求 `GET https://we.51job.com/api/job/search-pc`，基础参数与响应结构以平台事实为准；`status:"1"` 为成功。
- **FR-009（分页与上限）**：`pageSize=20`、`pageNum` 从 `start_page` 起；满足目标页数、返回空列表、当前页全部 `jobId` 重复、或达到平台 50 页/1000 条上限时终止；第 51 页空列表必须归因为平台上限。
- **FR-010（断点续跑与停止响应）**：每页回调持久化断点；页间隔与取消检查响应暂停/停止信号，恢复时按现有断点规则续跑。
- **FR-011（列表字段映射）**：列表项必须映射 `jobId`、`jobName`、`fullCompanyName`、`provideSalaryString`、`jobSalaryMin/Max`、`jobAreaString`、`jobAreaLevelDetail`、`workYearString`、`degreeString`、`issueDateString`、`companySizeString`、`companyTypeString`、`industryType1Str`、`hrName`、`hrPosition`、`jobHref`、`jobTagsList`、`jobWelfareCodeDataList`、`isPromotion`、`isExpire` 到统一结构与 `extra` 标准键。
- **FR-012（JD 直取）**：JD 直接取列表 `jobDescribe`，不打开详情页；空正文如实记录为详情缺失。
- **FR-013（职位身份与 URL 归一）**：`platform_job_id` 使用 `jobId`；`jobHref` 归一为 `https://jobs.51job.com/<城市>/<id>.html`，剥离追踪 query/hash；只接受 `jobs.51job.com`、`we.51job.com` 官方域名，其他域名拒绝。
- **FR-014（推广与过期）**：`isPromotion=true` 的条目按推广剔除并计数；`isExpire=true` 按不招聘处理；两项在 500 条样本中均无真值，规则仅用合成 fixture 验证，不作为已证实平台行为；两项未观察到真样本前保留可观测计数，不得凭猜测扩大剔除范围；`isReprintJob` 语义不明，不使用。
- **FR-015（空结果契约）**：列表 0 条且声明成功时满足现有 `SourceOutcome` 契约并提供合法 `empty_evidence`，接入现有空结果二次确认。
- **FR-016（公共筛选映射）**：`salary`、`experience`→`workYear`、`degree`、`industry`（叶子码）、`scale`→`companySize` 映射为官方参数；`recruiter_activity` 字段在统一 schema 中保留，qiancheng 不提供取值，按“未知”处理且不拦截。
- **FR-017（私有专属筛选）**：仅注册 `company_type`→`companyType`，选项来自官方 11 项字典；`issue_date`、`function` 不进入 schema。
- **FR-018（字典快照）**：生成 `data/qiancheng_city_codes.json` 与 `data/qiancheng_filter_options.json`，覆盖城市、学历、经验、薪资、公司规模、公司性质、行业；随包分发，登记进 `pyproject.toml` 与两个 PyInstaller spec。
- **FR-019（筛选可用性门槛）**：字典缺失或关键选项为空时平台不可用于新任务，不展示伪选项。
- **FR-020（地区能力）**：只支持「全国 / 城市」；城市码来自官方地区字典；区县码不采集、不入快照；待平台提供严格过滤能力后再评估。
- **FR-021（去重对手表）**：`qiancheng` 对手为 `boss`、`zhilian`、`zhitong`；三平台对手表不变；新增“每个已知平台必须有对手配置”的测试，禁止静默空对手。
- **FR-022（未知平台不回退）**：`latest_round`、`ai_filters`、`store_runs` 等处的未知平台回退必须改为显式报错或测试拦截，确保前程无忧不会被当成 BOSS。
- **FR-023（前端类型与常量）**：`Platform` 联合、`PLATFORMS`、标签映射、结果筛选、Flow selection、草稿槽位、账号弹窗、历史抽屉、一键筛选、继续筛选、重抓与反馈白名单全部支持 `qiancheng`。
- **FR-024（平台列表扩散治理）**：新增平台后，所有硬编码平台字面量必须逐一盘点并纳入测试；本轮不要求收敛为单一真源，但禁止遗漏导致静默丢数据。
- **FR-025（结果合流与导出）**：结果合流、运行来源标识、导出 CSV 支持四平台，前程无忧结果不丢失。
- **FR-026（配置包兼容）**：`parallelFilterMapping`、草稿初始化、条件快照 `platformValues/overrides/exclusiveValues` 支持 `qiancheng`；旧三平台快照恢复值不变。
- **FR-027（外链与反馈）**：反馈白名单接受 `qiancheng`；外链只放行 `51job.com` 官方域名。
- **FR-028（数据库迁移）**：新增迁移 42 扩展 `flows.selection` 与 `flow_tracks.platform` CHECK 允许值；不改历史迁移文件；迁移前生成一致性备份并预检存量行。
- **FR-029（树枝隔离）**：所有前程无忧私有逻辑只存在于 `webui/qiancheng/`、`webui/platforms_qiancheng.py`、`scripts/qiancheng/`、`webui/qiancheng_migration.py`；不 import 任何其他平台专属模块或脚本；提供 AST import 扫描测试。
- **FR-030（老平台零改动）**：`platforms_boss.py`、`platforms_zhilian.py`、`platforms_zhitong.py`、各 source 专属文件与 `scripts/` 下三平台脚本 Git diff 为 0；三平台输出黄金等价测试通过。
- **FR-031（文件体量）**：新增 Python 文件 ≤800 行（目标 ≤600），Vue 不新增超限组件；门面文件只做组装与 re-export。
- **FR-032（模块地图）**：所有新增模块登记进 `.specify/memory/constitution.md` 模块地图（追加式）。
- **FR-033（测试边界）**：自动化测试全部 mock 与脱敏 fixture，不拉起真实浏览器、不连真实账号、不访问外网；真机验收作为独立步骤如实汇报。
- **FR-034（文档同步）**：README、账号说明与平台列表同步包含前程无忧；更新说明只写用户可感知变化。
- **FR-035（只读红线）**：严禁投递、收藏、联系招聘者、获取联系方式、绕过验证码或实现任何写接口。
- **FR-036（树叶清单与来源）**：实现前必须完成“树叶清单”；每项带来源与核实日期；无来源的取值不得进入代码或快照。
- **FR-037（载体公用、取值不公用）**：`qiancheng` 的码表、字段枚举与能力判定只存在于本平台树枝；公共 schema/组件只提供字段名与容器，不持有任何平台码值；禁止把 `qiancheng` 叶子给其他平台或反向复用。
- **FR-038（跨平台叶子隔离测试）**：测试必须证明 A 平台码值不出现在 B 平台的映射、选项或快照里；树干扫描不到平台码值；换掉 `qiancheng` 叶子，其他三平台输出不变。
- **FR-039（source 工厂显式分支）**：`webui/app.py` 的 `_make_cdp_source` 必须为 `qiancheng` 增加显式分支，禁止落入 BOSS 默认分支；`resolve_source("qiancheng")` 必须返回前程无忧 source。
- **FR-040（迁移备份通用化）**：迁移备份阈值与判定抽到 `webui/migration_backup.py`，41→42 必须触发一致性备份；`store.py` 不再从 `zhitong_migration.py` 读取硬编码阈值。
- **FR-041（详情方法只读）**：`fetch_detail` / `fetch_details_batch` 不发起网络请求，只返回列表已取得的 JD 与标准字段；缺失返回空，不伪造、不打开详情页。
- **FR-042（前端行数口径）**：Vue 文件以 1200 行为参考线，允许为挂载产生微弱超出，不作为硬性阻断；业务逻辑优先落 `webui/src/qiancheng/`；成规模追加逻辑时先立独立拆分 Spec。超 900 行的 TS 文件仍只做注册/查表。
- **FR-043（模块地图）**：`.specify/memory/constitution.md` 模块地图追加 qiancheng 条目，并保持门面只组装/re-export。
- **FR-044（老平台零改动核查）**：BOSS、智联、智通抓取/筛选专属文件 Git diff 行数为 0；`zhitong_migration.py` 仅允许备份判定抽取且行为等价；新增文件行数符合红线；两项写入自动检查。

### Key Entities

- **前程无忧平台注册项**：键 `qiancheng`，筛选 schema（公共 5 + 私有 1）、城市目录、URL 归一、登录空间与 source 工厂。
- **前程无忧登录空间**：独立 `.qiancheng` profile 与 9225 端口；登录态可选，Cookie 只留在浏览器。
- **搜索组合（Plan Item）**：关键词 × 城市，含城市码快照、起止页码、远端参数与私有筛选快照、稳定输入 hash。
- **岗位与列表详情**：`platform="qiancheng"`、`platform_job_id=jobId`、统一字段 + `extra`（公司规模/性质/行业、HR、标签、福利、`isPromotion`、`isExpire`、`jobAreaLevelDetail` 等）。
- **静态码表快照**：城市与筛选字典 JSON，随包分发。
- **去重对手白名单**：`qiancheng → (boss, zhilian, zhitong)`。

## Success Criteria

### Measurable Outcomes

- **SC-001**：单平台自动化用例覆盖正常、游客态、验证拦截、空列表、第 51 页平台上限、结构异常 6 类场景，通过率 100%。
- **SC-002**：分页用例覆盖 1~50 页推进、第 50 页末页、第 51 页空列表归因平台上限、重复页防死循环，通过率 100%。
- **SC-003**：字段映射用例覆盖列表全部关键字段与 JD 直取，缺失字段走 `invalid_output`，通过率 100%。
- **SC-004**：筛选参数映射用例覆盖 5 个公共字段与 1 个私有字段的真实码值，schema 选项非空，假选项数为 0。
- **SC-005**：四轨并行、单轨控制与单轨异常隔离通过率 100%；前程无忧结果在结果页与导出中保留率 100%。
- **SC-006**：去重方向测试通过率 100%；三平台接入前后输出差异为 0；缺对手配置测试必须失败。
- **SC-007**：树枝隔离指标全达成：三平台抓取/筛选专属文件 diff 行数 0、import 次数 0、未知平台静默回退点 0。
- **SC-008**：迁移 42 前后三平台存量数据、索引、外键变化为 0，升级前备份生成率 100%。
- **SC-009**：真机验收（独立执行）：在用户本人浏览器完成单平台与「全部」四轨各一轮真实任务，确认岗位出现在结果页、历史与导出中；自动化打桩不作为真机验收依据。
- **SC-010**：交付链收敛后完成一次干净的后端全量、前端测试、`npm run build` 与仓库卫生检查，全部通过。
- **SC-011**：树叶隔离测试通过率 100%：各平台码值互不出现在对方映射、选项或快照里；换掉 `qiancheng` 叶子，BOSS、智联、智通输出差异为 0。
- **SC-012**：41→42 升级前生成一致性备份，备份可恢复；迁移后老库行数、索引、外键一致。
- **SC-013**：`resolve_source("qiancheng")` 返回前程无忧 source；四轨运行时 qiancheng 不落入 BOSS 默认分支。
- **SC-014**：前端行数检查通过：`DiscoveryView.vue` 未追加业务逻辑（允许挂载导致微弱超线），新增逻辑全部在 `webui/src/qiancheng/`；三平台抓取/筛选专属文件 diff 行数为 0；`zhitong_migration.py` 备份判定抽取行为等价。

## Verification Scope

- 开发、调试和返修阶段只运行聚焦测试、原失败用例和直接受影响的必要相邻回归；禁止每次修改或每个子批次机械运行后端全量。
- 同一用户目标的前置拆分与功能实现视为一条交付链；全部收敛后才运行一次干净的后端全量、前端测试、`npm run build` 和仓库卫生检查。
- 全量失败后保存失败清单，先只重跑失败用例与受影响范围；没有相关改动不得重跑全量。修复并重新收敛后才允许下一次最终全量确认。
- 收口发布任务：默认只做卫生测试、hooks、`git diff --check`、`git status` 和 `scripts/release_check.ps1`（若存在）；不自动要求全量测试。
- 只有用户明确要求“全量/全部测试/完整验证”时，收口任务才执行全量测试。

## Assumptions

- 平台事实基于 2026-12-31 真机采集（登录态 + 游客无痕上下文），证据保存在系统临时目录，实现阶段转为脱敏 fixture。
- 前程无忧网页端当前不提供发布时间筛选入口，`function` 面板不暴露完整选项；首版不展示这两个筛选项，不伪造选项。
- 区县参数不是严格过滤；首版只做城市级，避免误导。
- `isPromotion`/`isExpire` 未观察到真值，首版只按字段剔除并保留计数，不作为主要过滤依据。
- 现有 BOSS、智联、智通的注册表、Flow、结果、历史、导出、账号与迁移能力可复用，不另起一套。
- `.specify/feature.json` 为本地指针，指向 `specs/052-add-qiancheng-platform`。
