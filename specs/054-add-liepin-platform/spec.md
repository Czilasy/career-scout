# Feature Specification: 接入第五平台猎聘（054）

**Feature Branch**: `054-add-liepin-platform`

**Created**: 2027-01-02

**Status**: 已完成收口（2027-01-02）：需求已冻结（12 条决策）；登录态真机核实与树叶清单已完成（2027-01-02）；用户已确认树干窄挂载例外并授权全量实施（preconditions.md B5 完成）；T001–T070 已实现，单平台真机一轮通过（见 e2e-evidence.md），「全部」五轨同轨真机测试经用户 2027-01-02 明确授权跳过，T072 最终门禁已完成

**Input**: 用户原话：「我要添加猎聘这个平台。」参考 `specs/052-add-qiancheng-platform/` 的接入流程与任务结构，遵守 `AGENTS.md` 的树干、树枝、树叶边界。

## 需求范围

给 Career Scout 新增猎聘（liepin）平台，与现有 BOSS 直聘、智联招聘、智通直聘、前程无忧平级，接入搜索抓取、筛选、结果、历史、导出、岗位反馈、继续筛选、重抓、浏览器账号、配置包、数据库迁移、打包与文档等全部能力；不干扰老四平台任何既有行为。

本 Spec 只描述需求与边界；实现前必须先完成前置条件（见 Tasks 的 Phase 0）与树叶清单核实，未完成不得进入实现。

## 已冻结的需求决策

1. **平台身份**：平台键 `liepin`，显示名「猎聘」，官方域名 `liepin.com`；CDP 默认端口 9226，独立浏览器 profile 后缀 `.liepin`（沿用现有四平台注册表递增约定）。
2. **「全部」模式**：BOSS、智联、智通、前程无忧、猎聘五轨并行；同平台串行、跨平台并行；单轨暂停/继续/终止/失败重试与单轨异常隔离沿用现有机制。
3. **登录前置**：猎聘真机核实与真机验收必须在用户本人已手动登录的猎聘专用浏览器窗口中进行；需要登录时由实施方直接请用户操作，不得假设未登录即可完成。产品运行时遇到登录墙、人机验证或风控拦截一律整轨停工并如实提示，不绕过验证码、不伪造登录态。
4. **抓取边界**：只读。只取搜索列表、岗位详情正文与列表/详情自带字段，不做投递、收藏、联系招聘者、获取联系方式等任何写操作。
5. **请求通道**：在已打开的猎聘页面上下文内用页内请求调用列表/字典接口，携带浏览器现有 Cookie；只使用页面客户端同款的公开标识头，不逆向或伪造签名、不伪造 `X-XSRF-TOKEN`；不引入 Playwright、Selenium、Scrapy、BeautifulSoup 等新依赖。前期线索接口位于 `api-c.liepin.com`，与页面域 `www.liepin.com` 为跨子域，CORS/credentials 行为必须登录态真机确认。
6. **详情策略**：前期线索显示列表卡片不含 JD 正文，需进入岗位详情读取 JD；详情页可能存在企业职位与猎头职位两类链接（均待真机核实）。详情须在独立后台标签中以直接新建 URL 的方式读取，读完关闭；取不到 JD 或遇验证时如实记录/停工，不伪造。详情页真实 DOM 与两类模板必须先经登录态真机核实。
7. **分页与上限**：登录态实测 `currentPage` 0 基、`pageSize=40`、`totalPage`/`totalCounts` 随查询变化（Java 全国查询 `totalCounts=807, totalPage=21`），`hasNext` 恒 false 不可依赖；页索引必须限制在 `0..totalPage-1`，禁止请求越界页（越界 `currentPage=21` 返回异常全量 809 条）。达到平台上限必须归因为「平台上限」而不是「暂无岗位」；不再采用前期「固定 10 页/400 条」线索。
8. **私有筛选与公共筛选边界**：首版私有筛选只纳入 `finance_stage`（compStage）与 `publish_time`（pubTime，字典项「不限」不单独作为筛选值）；`company_nature`（compKind）请求被接受但列表卡片 `comp.compNature` 恒为 null、无法从卡片核验收窄，首版不纳入；`jobKind` 不进入 schema。公共筛选里 `salaryCode` 实测未观察到收窄，首版不下发远端薪资参数，只保留本地硬筛；其余实测有效的城市、经验、学历、规模、行业按核实结果下发。
9. **地区能力**：只开放「全国 / 城市」；登录态核实全国哨兵码 `410`、官方 get-all-dq 城市表共 370 个城市级选项（4 个直辖市直接用省级码 + 366 个下级城市条目；香港/澳门/台湾为省级条目、无下级城市）；hotCities 13 个非全国城市均包含在 370 城市中；区县不进入首版。
10. **去重方向**：猎聘单向对比 BOSS、智联、智通、前程无忧；四平台对手表保持不变，输出零变化；缺对手配置必须测试失败。
11. **数据库迁移**：沿现有迁移链新增迁移 43，扩展 Flow/Track 的 CHECK 允许值；不改历史迁移文件；升级前一致性备份与存量预检沿用通用 `migration_backup`。
12. **树叶归属**：所有猎聘码值、字段、接口、能力判定与选择器只存在于猎聘树枝（`webui/liepin/`、`webui/platforms_liepin.py`、`scripts/liepin/`、`webui/liepin/migration.py`、`webui/src/liepin/`、`data/liepin_*.json` 等）；树干只加注册项与查表挂载。

## 平台事实（2027-01-02 登录态真机核实）

> 核实方式：用户本人在独立 Chrome profile（`.chrome-profiles/liepin-verify`，CDP 9226）手动登录后，在真实 Chrome 中通过页内请求与 DOM 读取采集；证据脱敏后保存在 `tests/fixtures/liepin/`（`cond_init.json`、`city_codes.json`、`search_job_page_0.json`、`detail_enterprise.json`、`detail_headhunter.json`、`observed_filter_probe.json`）。前期游客态探测线索已被本次登录态核实取代或修正。

- **登录态**：已确认登录（用户手动登录专用窗口；实施与测试代码不得读取、保存或回显 Cookie/账号/密码）。
- **列表接口**：`POST https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job`，在 `www.liepin.com` 页面上下文内以 `credentials: include` 调用成功（跨子域 CORS/credentials 实测可用）；成功 `flag === 1`；参数错误线索 `flag: 0, code: "-1400"`；风控/登录态异常为 `flag: 0` 且无错误码。
- **请求头**：页面实际请求包含 `Content-Type: application/json;charset=UTF-8`、`X-Client-Type: web`、`X-Requested-With: XMLHttpRequest`、`X-Fscp-Version: 1.1`、`X-Fscp-Std-Info: {"client_id": "40108"}`、`X-Fscp-Trace-Id: <随机 UUID>`、`X-Fscp-Bi-Stat`（可选）、`Referer`、`Accept` 等；登录态页内 fetch 实测不带 `X-XSRF-TOKEN`、不带 `X-Fscp-Bi-Stat` 也成功返回 `flag:1`。
- **请求体**：`{"data":{"mainSearchPcConditionForm":{key,dq,city,salaryCode,workYearCode,industry,jobKind,compScale,compKind,compStage,eduLevel,salaryLow,salaryHigh,currentPage,pageSize,hrActiveTimeCode,suggestTag},"passThroughForm":{sfrom,ckId,scene,skId,fkId}}}`。新建查询可用 `passThroughForm.scene="init"` 且 `skId/fkId/ckId=""`，返回新 `passThroughData`；翻页/上下文查询用 `scene="search"` 并回传 `passThroughData` 的 `ckId/skId/fkId`。
- **响应结构**：`{"flag":1,"data":{"data":{"jobCardList":[...],"jobSubscribeInfo":[...],"compList":[...]},"passThroughData":{...},"pagination":{...}}}`；卡片分组为 `comp` / `job` / `recruiter` 及 `dataParams` / `dataInfo`。实测卡片字段名：`job.jobId/title/salary/dq/requireWorkYears/requireEduLevel/refreshTime/labels/link/jobKind/topJob/advViewFlag/pcOuterLink/h5OuterLink/j/g/dataPromId`；`comp.compId/compName/compScale/compStage/compLogo/compIndustry/compNature/link`；`recruiter.recruiterName/recruiterTitle/imId/imShowText/imStatus/inDay/chatted/imUserType/recruiterId/recruiterPhoto`。`comp.compNature` 在列表中恒为 null（无法从卡片核验公司性质筛选）。
- **分页**：`currentPage` 0 基；`pageSize=40`；`totalPage`/`totalCounts` 随查询变化（Java 全国查询实测 `totalCounts=807, totalPage=21`）；`currentPage` 0/1/10 各返回 42 张卡片，`currentPage=20` 返回 9 张卡片，`currentPage=21`（超出 totalPage 上限）返回异常的全量 809 张卡片；`hasNext` 恒 false 不可依赖。实现必须以 `totalPage` 截断，不请求越界页；不再采用「固定 10 页/400 条」的旧线索。
- **链接**：企业职位（`jobKind="2"`）为 `https://www.liepin.com/job/19<jobId>.shtml`；猎头职位（`jobKind="1"`）为 `https://www.liepin.com/a/<jobId>.shtml`；实测样例如 `jobId=86597955 → /job/1986597955.shtml`、`jobId=83569753 → /a/83569753.shtml`。
- **详情**：`/job/`（企业职位）与 `/a/`（猎头职位）两类详情页登录态均可经直接新建标签打开并读取；当前岗位字段位于 `.job-apply-container .job-title`、`.salary`、`.job-properties`；JD 正文位于 `.job-intro-container [data-selector="job-intro-content"]`；页面还提供 `.recruiter-container`、`.company-intro-container` 与 schema.org `JobPosting` JSON-LD（title/description/datePosted）。注意 `.job-detail-box`、`.job-detail-header-box`、`.job-salary` 位于页面底部推荐岗位区，不能作为当前岗位字段选择器。两类模板实测 JD 长度 1492/278 字。
- **官方字典**（登录态 `POST .../pc-search-job-cond-init`，空 `{}` 请求体返回 `flag:1`）：`salaries` 7、`yearSalaries` 7、`jobKinds` 2、`workExperiences` 7、`compScales` 8、`dqs` 0、`industries` 15 大类 / 140 个 children（含 15 个「不限」+ 125 个子项）、`famousComps` 6、`hotCities` 14（含全国 410）、`pubTimes` 5、`educations` 7、`financeStages` 9、`compNatures` 8。完整码值见 `tests/fixtures/liepin/cond_init.json` 与 `contracts/platform-parameters.md`。
- **城市字典**：官方 `GET https://api-dok.liepin.com/api/com.liepin.bd.p.v4.get-all-dq?part=part_1,country,province&sc=0&from=component`（登录态页内 fetch `flag:1`）——34 个省级条目（31 个有下级城市；香港/澳门/台湾为省级条目、无下级城市）；370 个城市级选项（4 个直辖市直接使用省级码 + 366 个地级/县级市条目）；全国哨兵码 `410` 不入城市列表；hotCities 13 个非全国城市均包含在 370 城市中；不存区县。完整码表见 `tests/fixtures/liepin/city_codes.json`。
- **筛选收窄实测**（页内 fetch，以 Java 全国为基线 `totalCounts=807,totalPage=21`）：
  - 观察到有效/收窄：`dq`+`city="020"`（首屏全为上海）、`pubTime="1"`（totalCounts 509 / totalPage 13，刷新时间近两日）、`compScale="030"`（41/42 卡为 100-499人）、`compStage="02"`（40/42 卡为 A轮）、`eduLevel="040"`（40/42 为本科/统招本科，少量学历不限/大专）、`workYearCode="3$5"`（请求成功、返回集合变化，经验文案以 3-5 年及相邻区间为主）、`industry="H0009"`（请求成功、19/42 公司行业为人工智能，其余为相邻/其他行业；卡片展示公司行业，不等于岗位行业）；`jobKind="1"` 请求成功且返回猎头职位（首版不开放为筛选）。
  - **未观察到收窄**：`salaryCode="5$10"`（totalCounts 仍 807，仅 3/42 卡薪资位于 5-10k，样本仍包含 30-45k 等）；首版不下发 `salaryCode` 作为远端缩小条件，薪资仅保留本地硬筛（后续再核实 `salaryLow/salaryHigh` 等参数）。
  - **无法从卡片核实**：`compKind="030"` 请求 `flag:1` 且返回集合变化，但卡片 `comp.compNature` 恒为 null；按「未确认收窄不纳入首版」，`company_nature` 不进入首版私有筛选。
- **风控与登录墙**：本轮登录态探测期间未触发风控/登录墙/验证码；前期（2027-01-02 游客态）曾观察到短时高频后 `flag:0`、`wow.liepin.com` 登录墙、`safe.liepin.com` 验证码页与 `about:blank` 反调试；运行中遇任一信号一律整轨停工，不绕过。`/json/new?url=` 直接建标签读取的页面保持正常。

### 仍需实施的约束与待观察项

- `salaryCode` 首版不下发，避免把未收窄参数当过滤；`company_nature` 首版不进入 schema；`jobKind` 首版不进入 schema。
- 越界 `currentPage` 返回异常全量结果，实现必须以 `pagination.totalPage` 截断并在测试中覆盖，不请求越界页。
- 风控/登录墙/验证码信号本轮登录态未触发，前期游客态线索保留为信号设计依据；真机验收时如遇信号立即停工并如实记录。
- 详情页依赖 `.job-apply-container` 内当前岗位字段与 `.job-intro-container [data-selector="job-intro-content"]`；禁止使用页面底部推荐区的 `.job-detail-box`/`.job-salary` 等非当前岗位选择器。

## 树叶清单（已核实，2027-01-02）

| 树叶 | 核实内容 | 来源 | 核实日期 |
|---|---|---|---|
| 列表接口与请求头 | `POST .../pc-search-job`；`flag===1` 成功；`X-Client-Type`/`X-Requested-With`/`X-Fscp-Version`/`X-Fscp-Std-Info`/`X-Fscp-Trace-Id` 必需公开头；跨子域页内 fetch `credentials: include` 实测可用 | 登录态真机抓包 + `tests/fixtures/liepin/search_job_page_0.json` | 2027-01-02 |
| 列表字段与卡片结构 | `data.data.jobCardList`、42 张卡（满页）、`comp/job/recruiter/dataParams/dataInfo` 分组与全部字段名；`comp.compNature` 恒 null | 登录态真机响应 + `tests/fixtures/liepin/search_job_page_0.json` | 2027-01-02 |
| 分页与上限 | `currentPage` 0 基、`pageSize=40`、`totalPage`/`totalCounts` 动态（807 条/21 页）；0/1/10 页 42 卡、20 页 9 卡；越界 21 页异常返回全量 809 卡；`hasNext` 恒 false | 登录态真机实测 + `observed_filter_probe.json` | 2027-01-02 |
| 职位链接与身份 | 企业 `/job/19<jobId>.shtml`，猎头 `/a/<jobId>.shtml`；`jobKind` 1/2 | 登录态真机响应 + `search_job_page_0.json` | 2027-01-02 |
| 详情页 DOM / JD 字段 | `.job-apply-container .job-title/.salary/.job-properties`；`.job-intro-container [data-selector="job-intro-content"]`；`.recruiter-container`、`.company-intro-container`；schema.org `JobPosting` JSON-LD；推荐区选择器易混淆 | 登录态真机 `/job/` 与 `/a/` 详情页 + `detail_enterprise.json`、`detail_headhunter.json` | 2027-01-02 |
| 城市码表 | 官方 get-all-dq：34 省级条目（31 有下级城市；港澳台无下级城市）、370 城市级选项、全国 `410`、hotCities 13 城均在列；不存区县 | 登录态 `api-dok.liepin.com` `get-all-dq` + `city_codes.json` | 2027-01-02 |
| 筛选字典 | `salaries` 7、`yearSalaries` 7、`jobKinds` 2、`workExperiences` 7、`compScales` 8、`industries` 15 大类/140 children（125 子项 + 15 不限）、`famousComps` 6、`hotCities` 14、`pubTimes` 5、`educations` 7、`financeStages` 9、`compNatures` 8 | 登录态 `pc-search-job-cond-init` + `cond_init.json` | 2027-01-02 |
| 能力有无与筛选收窄 | 登录态可用；城市/`pubTime`/`compScale`/`compStage` 收窄有效；`eduLevel`/`workYearCode`/`industry` 有收窄迹象；`salaryCode` 未收窄（不下发）；`compKind` 无法从卡片核验（不纳入首版）；`jobKind` 不开放筛选 | 登录态真机实测 + `observed_filter_probe.json` | 2027-01-02 |
| 判定口径 | `flag===1` 成功；`flag:0` 无 code 为风控/登录态异常；`-1400` 参数错误；登录墙/验证码/`about:blank` 前期线索保留 | 登录态真机 + 前期游客态记录 | 2027-01-02 |

以上树叶只属于 `liepin` 树枝，不得写入树干、公共 schema 或通用组件；其余平台树叶各自维护，不复制、不横移。

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 单独使用猎聘跑通完整求职闭环 (Priority: P1)

用户在已登录猎聘的专用浏览器环境中，把平台切换为「猎聘」，输入关键词、选择城市、设置页数与筛选条件启动任务。系统在页内请求拉取搜索列表，按页解析岗位、读取详情 JD、入库并进入现有筛选与展示流程。

**Why this priority**: 这是新平台能成立的最小闭环，决定 054 是否交付。

**Independent Test**: 全 mock 的页内请求响应与详情 fixture 下运行单平台任务，验证登录态前置检查、分页、字段映射、详情读取、空结果、平台上限与登录墙/验证码信号；真机部分由用户登录后单独验收。

**Acceptance Scenarios**:
1. **Given** 用户已在猎聘专用浏览器窗口登录且页面可用，**When** 选择猎聘并启动任务，**Then** 系统按「关键词 × 城市」逐页拉取列表，岗位入库且平台标记为 `liepin`。
2. **Given** 页面出现登录墙、人机验证或风控拦截，**When** 适配器识别，**Then** 映射现有错误码并整轨停工，提示用户处理，不自动绕过。
3. **Given** 当前查询的 `pagination.totalPage` 为页索引上限，**When** 到达末页或继续翻页前，**Then** 系统按「平台上限」正常结束而不是「暂无岗位」，且不发送越界 `currentPage` 请求。
4. **Given** 列表卡片包含岗位关键字段与官方链接，**When** 解析，**Then** 映射到统一岗位结构并归一为官方详情 URL。
5. **Given** 任务进入详情阶段，**When** 后台标签读取详情页，**Then** 成功时写入 JD；详情不可读或遇验证时如实记录/停工，不伪造正文。

### User Story 2 - 「全部」模式下五平台并行且互不干扰 (Priority: P1)

用户选择「全部」启动任务时，BOSS、智联、智通、前程无忧、猎聘五条轨道并行执行；任意轨道暂停、继续、终止、失败重试或异常停工都不影响其他四轨。

**Why this priority**: 新平台必须真正接入统一调度，而不是孤立入口。

**Independent Test**: 构造五轨模拟 `JobSource`，其中猎聘轨分别注入正常、登录墙、验证码、风控四类结果，验证调度、单轨控制作用域与异常隔离。

**Acceptance Scenarios**:
1. **Given** 五平台环境就绪，**When** 提交 `selection="all"`，**Then** 展开为五条轨道并行执行。
2. **Given** 五轨运行中，**When** 对猎聘轨执行暂停/继续/终止/重试，**Then** 只作用于该轨。
3. **Given** 猎聘轨触发验证或风控，**When** 该轨停工，**Then** 其进度卡如实显示原因，其余四轨继续。
4. **Given** 五轨同时访问浏览器，**When** 连接 CDP，**Then** 各自使用独立端口与 profile，互不争用。

### User Story 3 - 猎聘岗位打通结果、历史、导出与周边全部功能 (Priority: P1)

结果页、历史抽屉、继续筛选、重抓、岗位反馈、导出 CSV、搜索条件配置包、浏览器账号管理里都能正常使用猎聘；旧四平台配置包与草稿恢复后原样可用。

**Why this priority**: 用户要的是「接上全身」，不是「只能抓不能看」。

**Independent Test**: 构造五平台混合结果与历史轮，逐项验证结果筛选、合流、导出、历史切换、继续筛选、重抓、反馈保存、外链打开、账号弹窗与新旧配置包恢复。

**Acceptance Scenarios**:
1. **Given** 猎聘轨已产出岗位，**When** 查看「全部」结果、切换到「猎聘」筛选或导出 CSV，**Then** 岗位全部出现且带正确运行来源。
2. **Given** 历史抽屉/一键筛选切换到猎聘页签，**When** 渲染，**Then** 展示猎聘自己的记录与筛选值，不回退成 BOSS。
3. **Given** 对一条猎聘岗位执行反馈或打开原链接，**When** 提交/跳转，**Then** 反馈接受 `liepin`，外链白名单只放行猎聘官方域名并打开干净详情链接。
4. **Given** 保存含猎聘筛选值的配置包并重新载入，**When** 恢复，**Then** 公共与私有筛选值完整恢复；旧四平台配置包恢复值不变。

### User Story 4 - 跨平台去重覆盖猎聘且单向保护老平台 (Priority: P1)

跑猎聘时，用 BOSS、智联、智通、前程无忧已收录岗位做跨平台去重；跑老平台时，仍只按各自原对手表去重，绝不拉取猎聘数据反向污染。

**Why this priority**: 第五平台不能改变前四平台的结果口径。

**Independent Test**: 在模拟存储中放入五平台同名岗位，分别触发五个平台的去重，核对对手集合与结果。

**Acceptance Scenarios**:
1. **Given** 五平台库中都有同名岗位，**When** 执行 BOSS/智联/智通/前程无忧去重，**Then** 对手集合与接入猎聘前完全一致。
2. **Given** 同上数据，**When** 执行猎聘去重，**Then** 对手平台为 BOSS、智联、智通、前程无忧。
3. **Given** 任意已知平台缺少去重对手配置，**When** 执行去重，**Then** 测试必须失败（禁止静默空对手）。

### User Story 5 - 树枝边界清晰，对四平台零污染 (Priority: P1)

猎聘所有私有规则、参数转换、字段解析、URL 归一、字典加载与信号识别都放在自己的模块里；通用主干只做注册与查表；BOSS、智联、智通、前程无忧抓取/筛选专属文件零改动。

**Why this priority**: 这是 AGENTS.md 的树干/树枝/树叶硬约束与既有平台接入基线。

**Independent Test**: import 边界扫描、老平台输出黄金等价、Git diff 核查、旧库迁移前后数据比对，全部离线自动执行；真机验收独立执行。

**Acceptance Scenarios**:
1. **Given** 猎聘模块落盘，**When** 运行 import 边界扫描，**Then** 对其他平台专属模块与脚本的 import 次数为 0。
2. **Given** 接入完成，**When** 查看 Git 变更，**Then** 四平台抓取/筛选专属文件修改行数为 0。
3. **Given** 相同的老平台任务输入，**When** 对比接入前后计划项、profile、端口、筛选映射与快照输出，**Then** 完全一致。
4. **Given** 旧迁移版本正式库副本，**When** 升级到下一迁移版本，**Then** 存量数据、索引、外键完整，升级前已生成一致性备份。

### Edge Cases

- **登录态失效/登录墙**：整轨停工并提示用户登录，不自动换号或重试风暴。
- **人机验证/风控**：接口或页面返回验证信号时映射现有错误码并停工，不绕过。
- **平台上限**：达到最大页数后的空数据必须归因为「平台上限」，不报「暂无岗位」。
- **分页字段异常**：分页标记不可靠时，以已核实的总页数、空页与重复页规则判定，需在实现前真机复核。
- **反调试空白页**：页面被置为 `about:blank` 时视为异常并提示重开账号窗口，不静默当空列表。
- **字段缺失/结构变化**：响应结构或关键字段缺失时返回 `invalid_output`，不静默入库。
- **字典缺失**：快照不可用时平台 `enabled_for_new_tasks=false`，不展示空选项或伪选项。
- **CDP 端口冲突**：默认端口被占用且无法确认归属时如实报错，不 kill 无关进程、不串连其他平台端口。
- **配置包/草稿兼容**：旧快照无 `liepin` 槽位时按空默认补齐；不得重写历史快照中四平台原值。
- **未知平台回退**：任何未知平台键不得静默变成 BOSS。

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001（平台注册）**：注册键 `liepin`、显示名「猎聘」，提供筛选 schema、城市目录、URL 归一、登录空间解析与 source 工厂；未知平台显式报错，不回退 BOSS。
- **FR-002（五轨并行）**：平台总名单与 Flow 允许值包含 `liepin`；`selection="all"` 展开为五条轨道。
- **FR-003（独立进度与单轨控制）**：五轨进度区显示猎聘独立进度卡；单轨暂停/继续/终止/重试只作用于本轨。
- **FR-004（单轨异常隔离）**：猎聘轨异常不终止、不改写其他四轨状态。
- **FR-005（独立 profile 与端口）**：猎聘使用独立 profile 与默认 CDP 端口；打开/关闭/删除保护、冲突检查、冻结身份核对覆盖该目录与端口。
- **FR-006（登录与验证停工）**：真机核实与验收前必须由用户本人登录猎聘账号；运行时检测到登录墙、人机验证、风控或限流信号时映射现有错误码并整轨停工，不实现任何绕过。
- **FR-007（页内请求）**：列表与字典请求在已打开的猎聘页面上下文内发起，携带页面 Cookie；只使用页面公开客户端标识头，不逆向或伪造签名，不新增浏览器自动化依赖；跨子域 CORS/credentials 行为必须经登录态真机确认。
- **FR-008（接口契约）**：列表接口与请求参数以登录态真机重新核实后的平台事实为准；成功判据按核实结果实现并覆盖异常返回。
- **FR-009（分页与上限）**：`currentPage` 从 `start_page - 1` 起（0 基）、`pageSize=40`；以 `pagination.totalPage` 为页索引上限，不请求越界页（越界页返回异常全量）；满足目标页数、返回空卡片、当前页全部重复、或达到平台上限时终止并正确归因「平台上限」；禁止依赖 `hasNext`。
- **FR-010（断点续跑与停止响应）**：每页回调持久化断点；页间隔与取消检查响应暂停/停止信号，恢复时按现有断点规则续跑。
- **FR-010a（反调试安全建页）**：猎聘页面必须采用直接以目标 URL 新建标签的方式打开，不得对已加载页面做脚本二次跳转；后台详情标签同理。
- **FR-011（列表字段映射）**：列表卡片字段按登录态真机样本映射到统一结构与 `extra` 标准键；缺失关键字段返回 `invalid_output`；不得凭猜测新增字段。
- **FR-012（详情 JD）**：详情页在独立后台标签读取，提取 JD 文本并回填岗位；失败/超时/遇验证按信号处理，空 JD 如实保留为缺失。
- **FR-013（职位身份与 URL 归一）**：`platform_job_id` 与两类职位链接按真机样本归一为官方 HTTPS 链接；剥离追踪 query/hash；只接受猎聘官方域名，其他域名拒绝。
- **FR-014（置顶/猎头标记）**：置顶/广告/猎头类字段按真机样本语义保留在 `extra` 并计数，是否剔除必须有真机证据，不凭猜测扩大范围。
- **FR-015（空结果契约）**：列表 0 条且声明成功时满足现有 `SourceOutcome` 契约并提供合法 `empty_evidence`，接入现有空结果二次确认。
- **FR-016（公共筛选映射）**：`experience`→`workYearCode`、`degree`→`eduLevel`、`industry`→`industry`（叶子码）、`scale`→`compScale`、城市→`dq`+`city`、`pubTime`→`pubTime`；`salary` 首版不下发 `salaryCode`（实测未观察到收窄），仅本地硬筛；`recruiter_activity` 保留占位、按未知处理且不拦截；实际下发键值以 `contracts/platform-parameters.md` 核实结果为准。
- **FR-017（私有专属筛选）**：首版只注册 `finance_stage`（`compStage`，9 项官方字典）与 `publish_time`（`pubTime`，5 项官方字典，过滤空码「不限」）；`company_nature`（`compKind` 无法从卡片核验收窄）与 `jobKind` 不进入 schema，不伪造选项。
- **FR-018（字典快照）**：生成猎聘筛选字典与城市码快照，覆盖真机确认的全部选项、来源与核实日期；随包分发并登记进 `pyproject.toml` 与两个 PyInstaller spec。
- **FR-019（筛选可用性门槛）**：字典缺失或关键选项为空时平台不可用于新任务，不展示伪选项。
- **FR-020（地区能力）**：只支持「全国 / 城市」；城市码来自重新采集的官方字典，区县不采集、不入快照。
- **FR-021（去重对手表）**：`liepin` 对手为 `boss`、`zhilian`、`zhitong`、`qiancheng`；四平台对手表不变；每个已知平台必须有对手配置。
- **FR-022（未知平台不回退）**：`latest_round`、`ai_filters`、`store_runs` 等未知平台回退必须改为显式报错或测试拦截。
- **FR-023（前端类型与常量）**：`Platform` 联合、`PLATFORMS`、标签映射、徽标色、URL 归一器、筛选分支、主题色变量全部支持 `liepin`。
- **FR-024（平台列表扩散治理）**：所有硬编码平台字面量逐一盘点并纳入覆盖矩阵测试。
- **FR-025（结果合流与导出）**：结果合流、运行来源标识、导出 CSV 支持五平台，猎聘结果不丢失。
- **FR-026（配置包兼容）**：条件快照、草稿初始化、平台槽位支持 `liepin`；旧四平台快照恢复值不变。
- **FR-027（外链与反馈）**：反馈白名单接受 `liepin`；外链只放行猎聘官方域名。
- **FR-028（数据库迁移）**：新增下一版迁移扩展 `flows.selection` 与 `flow_tracks.platform` CHECK 允许值；不改历史迁移文件；迁移前生成一致性备份并预检存量行。
- **FR-029（树枝隔离）**：所有猎聘私有逻辑只存在于猎聘专属模块与脚本；不 import 任何其他平台专属模块或脚本；提供 AST import 扫描测试。
- **FR-030（老平台零改动）**：BOSS、智联、智通、前程无忧抓取/筛选专属文件 Git diff 为 0；老平台输出黄金等价测试通过。
- **FR-031（文件体量）**：新增 Python 文件 ≤800 行（目标 ≤600），Vue 不新增超限组件；门面文件只做组装与 re-export。
- **FR-032（模块地图）**：所有新增模块登记进 `.specify/memory/constitution.md` 模块地图（追加式）。
- **FR-033（测试边界）**：自动化测试全部 mock 与脱敏 fixture，不拉起真实浏览器、不连真实账号、不访问外网；真机验收作为独立步骤如实汇报。
- **FR-034（文档同步）**：README、账号说明与平台列表同步包含猎聘；更新说明只写用户可感知变化。
- **FR-035（只读红线）**：严禁投递、收藏、联系招聘者、获取联系方式、绕过验证码或实现任何写接口。
- **FR-036（树叶清单与来源）**：实现前必须完成树叶清单；每项带来源与核实日期；无来源的取值不得进入代码或快照。
- **FR-037（载体公用、取值不公用）**：猎聘码表、字段枚举与能力判定只存在于本平台树枝；禁止把猎聘叶子给其他平台或反向复用。
- **FR-038（跨平台叶子隔离测试）**：测试必须证明 A 平台码值不出现在 B 平台的映射、选项或快照里；换掉猎聘叶子，其他四平台输出不变。
- **FR-039（source 工厂）**：注册表登记 `liepin` source 工厂；构造猎聘 source 不得落入 BOSS 默认分支。
- **FR-040（迁移备份）**：升级到新迁移版本前必须触发一致性备份；迁移薄壳在树枝缺失时不写版本号。
- **FR-041（登录态前置门禁）**：T001 实施前必须完成登录态真机核实与树叶清单确认；未核实项必须保持阻塞状态，不得以离线测试通过替代真机核实或真机验收。
- **FR-042（证据留存）**：真机核实的原始样本与脱敏 fixture 必须能对应到具体任务、来源与核实日期；被清理或未留存的探测记录只能作为待复核线索。

### Key Entities

- **猎聘平台注册项**：键 `liepin`，筛选 schema、城市目录、URL 归一、登录空间与 source 工厂。
- **猎聘登录空间**：独立 profile 与默认端口；登录态由用户本人维护，Cookie 只留在浏览器。
- **搜索组合（Plan Item）**：关键词 × 城市，含城市码快照、起止页码、远端参数与私有筛选快照、稳定输入 hash。
- **岗位与详情**：`platform="liepin"`、`platform_job_id`、统一字段 + 平台 `extra` 与详情 JD。
- **静态码表快照**：筛选字典与城市字典 JSON，随包分发。
- **去重对手白名单**：`liepin → (boss, zhilian, zhitong, qiancheng)`。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**：登录态真机核实完成：列表、字典、分页、详情页、筛选收窄、城市表与风控形态均有可追溯来源与核实日期；树叶清单无未核实项。
- **SC-002**：单平台自动化用例覆盖正常、登录墙、人机验证、风控/限流、空列表、平台上限、结构异常场景，通过率 100%。
- **SC-003**：分页用例覆盖起止页、最大页数上限、空页与重复页防死循环，通过率 100%。
- **SC-004**：字段映射与详情解析用例覆盖列表与两类详情模板，缺失关键字段走 `invalid_output`，通过率 100%。
- **SC-005**：五轨并行、单轨控制与单轨异常隔离通过率 100%；猎聘结果在结果页、历史与导出中保留率 100%。
- **SC-006**：去重方向测试通过率 100%；四平台接入前后输出差异为 0；缺对手配置测试必须失败。
- **SC-007**：树枝隔离指标全达成：四平台专属文件 diff 行数 0、import 次数 0、未知平台静默回退点 0。
- **SC-008**：新迁移版本前后四平台存量数据、索引、外键变化为 0，升级前备份生成率 100%。
- **SC-009**：真机验收（独立执行，必须在用户本人登录的猎聘专用浏览器环境中）：单平台一轮与「全部」五轨一轮真实任务，岗位出现在结果页、历史与导出中；自动化打桩不作为真机验收依据；若因平台风控/验证码未能执行，如实标注未执行并保持任务未完成。
- **SC-010**：交付链收敛后完成一次干净的后端全量、前端测试、`npm run build` 与仓库卫生检查，全部通过。
- **SC-011**：树叶隔离测试通过率 100%；换掉猎聘叶子，其余四平台输出差异为 0。

## Verification Scope *(mandatory)*

- 开发、调试和返修阶段只运行聚焦测试、原失败用例和直接受影响的必要相邻回归；禁止每次修改或每个子批次机械运行后端全量。
- 同一用户目标的前置拆分与功能实现视为一条交付链；全部收敛后才运行一次干净的后端全量、前端测试、`npm run build` 和仓库卫生检查。
- 全量失败后保存失败清单，先只重跑失败用例与受影响范围；没有相关改动不得重跑全量。修复并重新收敛后才允许下一次最终全量确认。
- 收口发布任务：默认只做卫生测试、hooks、`git diff --check`、`git status` 和 `scripts/release_check.ps1`（若存在）；不自动要求全量测试。
- 只有用户明确要求「全量/全部测试/完整验证」时，收口任务才执行全量测试。

## Assumptions

- 平台事实已于 2027-01-02 在用户本人手动登录的专用 Chrome profile（CDP 9226）中重新核实；前期游客态探测线索已被本次登录态结果取代或修正，原始证据脱敏后保存在 `tests/fixtures/liepin/`。
- 登录态探测期间未触发风控/登录墙/验证码；前期游客态曾观察到 `flag:0` 风控、登录墙、验证码与 `about:blank` 反调试，运行遇到任一信号仍按停工处理，不绕过。
- `salaryCode` 首版不下发远端收窄，仅保留本地硬筛；`company_nature`/`jobKind` 首版不进入 schema；以上范围由核实结果决定，后续如再核实可回 clarify 更新。
- `currentPage` 越界（如 21）返回异常全量结果；实现以 `pagination.totalPage` 截断，不请求越界页，并在分页 fixture/测试中固定该约束。
- 现有 BOSS、智联、智通、前程无忧的注册表、Flow、结果、历史、导出、账号与迁移能力可复用，不另起一套。
- `.specify/feature.json` 为本地指针，指向 `specs/054-add-liepin-platform`。
