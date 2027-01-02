# Research: 054 猎聘平台接入

**Date**: 2027-01-02

**Input**: [spec.md](./spec.md)

> 2027-01-02 已在用户本人手动登录的专用 Chrome profile（CDP 9226）中完成登录态真机核实；脱敏证据见 `tests/fixtures/liepin/`。前期游客态探测线索中与本次实测冲突的部分（固定 10 页/400 条、筛选结论等）已按实测修正。

## 决策 1：抓取通道

- **Decision**: 在已打开的 `www.liepin.com` 页面上下文内发起页内请求（`credentials: include`），携带浏览器现有 Cookie，只带页面公开客户端标识头；不逆向或伪造签名，不新增 Playwright/Selenium/Scrapy/BeautifulSoup 依赖。
- **Rationale**: 登录态实测在页面内 fetch 跨子域 `api-c.liepin.com` 成功（`flag:1`）；最小公开头为 `Content-Type`、`Accept`、`X-Client-Type`、`X-Requested-With`、`X-Fscp-Version`、`X-Fscp-Std-Info`、`X-Fscp-Trace-Id`；`X-XSRF-TOKEN` 与 `X-Fscp-Bi-Stat` 非必需。
- **Alternatives**: 独立 HTTP 客户端直连（缺页面 Cookie 与上下文）；逆向签名（脆弱且违反不绕过边界）；CDP 拦截页面响应（分页依赖页面交互）。

## 决策 2：登录策略

- **Decision**: 与 052 不同，猎聘真机核实与验收必须在用户本人已手动登录的专用浏览器窗口中进行；需要登录时直接请用户操作。运行时不假设游客可用；遇登录墙、人机验证、风控信号整轨停工并提示用户，不绕过验证码。
- **Rationale**: 前期游客态探测短时高频后触发 IP 级风控（登录墙/验证码、`flag:0`）；本次登录态下已完成列表、字典、城市、详情、分页与筛选核实，登录态可用。登录态探测期间未触发风控。
- **Alternatives**: 照抄 052 免登录策略（前期已观察到强风控，不可靠）；自动登录/保存密码（违反凭据边界）；自动处理验证码（违反不绕过红线）。

## 决策 3：详情策略（已真机核实）

- **Decision**: 列表卡片不含 JD，进入岗位详情页读取；详情在独立后台标签中直接以目标 URL 新建（`/json/new?url=`）并读取，读完关闭；不脚本二次跳转。字段作用域：`.job-apply-container .job-title/.salary/.job-properties`；JD：`.job-intro-container [data-selector="job-intro-content"]`；schema.org `JobPosting` JSON-LD 可作兜底。两类模板（`/job/`、`/a/`）均实测可用。
- **Rationale**: 登录态下两类详情页均可直接打开；JD 选择器实测 JD 长度 1492/278 字；页面底部 `.job-detail-box`/`.job-detail-header-box`/`.job-salary` 属于推荐岗位区，易串台，必须排除。
- **Alternatives**: 不读 JD（信息不足）；对已打开页面脚本跳转（会触发 `about:blank` 反调试）。

## 决策 4：分页与上限（已按实测修正）

- **Decision**: `currentPage` 0 基、`pageSize=40`；以响应 `pagination.totalPage` 为页索引上限（`0..totalPage-1`），禁止请求越界页；`hasNext` 恒 false 不可用；`passThroughData` 透传用于翻页（`scene:"search"`）或新建查询（`scene:"init"`/空上下文）。达到平台上限归因为「平台上限」。
- **Rationale**: 登录态 Java 全国查询实测 `totalCounts=807,totalPage=21`：`currentPage` 0/1/10 返回 42 卡，20 返回 9 卡，21（越界）异常返回全量 809 卡（约 1.4MB）；前期「最多 10 页/400 条」线索被推翻。
- **Alternatives**: 固定 10 页截断（会漏掉 11–21 页）；依赖 `hasNext`（恒 false）；请求越界页（触发异常全量响应）。

## 决策 5：地区能力（已真机核实）

- **Decision**: 只开放「全国 / 城市」，不采集/不存储/不展示区县；全国哨兵码 `410`；城市表来自官方 `get-all-dq`：34 个省级条目（31 个有下级城市；香港/澳门/台湾省级无下级城市）、370 个城市级选项（4 个直辖市 + 366 个地级/县级市条目）；hotCities 13 个非全国城市均在列。
- **Rationale**: 登录态官方 `get-all-dq` 页内 fetch 返回 `flag:1`；实测 `dq="020", city="020"` 首屏全为上海岗位。
- **Alternatives**: 使用前期不完整城市表（遗漏大量城市）；开放区县（未核实/无严格过滤）。

## 决策 6：筛选与私有字段（已真机核实）

- **Decision**:
  - 下发远端参数且实测有效/有收窄迹象：`workYearCode`、`eduLevel`、`industry`（叶子码）、`compScale`、城市 `dq`+`city`、`pubTime`；`jobKind` 请求有效但首版不开放筛选。
  - **不下发 `salaryCode`**：实测 `salaryCode="5$10"` 未收窄（totalCounts 807，仅 3/42 卡在 5-10k）；薪资首版只做本地硬筛。
  - **私有筛选首版只纳入 `finance_stage`（compStage）与 `publish_time`（pubTime，空码「不限」不作为筛选值）**；`company_nature`（compKind）请求被接受但卡片 `compNature` 恒 null、无法核验收窄，首版不进入 schema。
- **Rationale**: 052 已确立「没有完整选项/未确认收窄就不做，避免假选项」；登录态实测 `compStage="02"` 40/42 为 A轮、`compScale="030"` 41/42 为 100-499人、`pubTime="1"` totalCounts 509 等；`compKind` 与 `salaryCode` 未满足收窄确认标准。
- **Alternatives**: 把前期字典所有分组都做成筛选项（含未验证参数）；把 `salaryCode`/`compKind` 当作已生效（虚假过滤）。

## 决策 7：字典快照（已真机核实）

- **Decision**: 由登录态 `cond-init`（空 `{}` 请求体，`flag:1`）与官方 `get-all-dq` 生成 `data/liepin_filter_options.json` 与 `data/liepin_city_codes.json`；每项带来源与核实日期；随包分发并登记进 `pyproject.toml` 与两个 PyInstaller spec。快照缺失或关键选项为空时平台 `enabled_for_new_tasks=false`。
- **Rationale**: 字典完整结构已捕获（`tests/fixtures/liepin/cond_init.json`、`city_codes.json`）；静态快照可离线测试、可审计、可随包分发。
- **Alternatives**: 运行时在线请求字典（登录态/风控/网络不稳定）；硬编码少量码值。

## 决策 8：数据库迁移

- **Decision**: 新增迁移 43（`webui/store_migrations_v11.py` 平台无关薄壳 + `webui/liepin/migration.py` 树枝），扩展 `flows.selection` 与 `flow_tracks.platform` CHECK 允许值；不改历史迁移文件；迁移前一致性备份与存量预检沿用通用 `webui/migration_backup.py`；薄壳在树枝缺失时不写版本号。
- **Rationale**: SQLite CHECK 不能直接修改，需表重建；052 已用迁移 42 验证该模式。
- **Alternatives**: 新建映射表（过度设计）；不加 CHECK（失去约束）。

## 决策 9：跨平台去重

- **Decision**: `liepin → (boss, zhilian, zhitong, qiancheng)` 单向；四平台对手表保持不变；缺对手配置的已知平台测试必须失败。
- **Rationale**: 新平台吸收老平台数据，老平台输出零变化；防止总名单扩张污染。
- **Alternatives**: 双向去重（改变老平台结果）；不做去重（重复岗位）。

## 决策 10：树枝边界与树叶隔离

- **Decision**: 猎聘全部私有规则、码表、字段、能力判定、解析器与选择器仅存在于 `webui/liepin/`、`webui/platforms_liepin.py`、`scripts/liepin/`、`webui/liepin/migration.py`、`webui/src/liepin/`、`data/liepin_*.json`；树干只增加两个唯一注册点与 052 已验证的挂载载体；用 AST import 扫描、树干平台名/码值扫描、四平台黄金等价、跨平台叶子隔离与 053 平台覆盖矩阵兜底。
- **Rationale**: AGENTS.md 树干/树枝/树叶规则；052 已验证同一验收方式。
- **Alternatives**: 把平台差异塞进公共 schema（污染老平台）；每平台复制一套 UI（维护成本高）。

## 决策 11：风控信号与反调试

- **Decision**: 识别接口 `flag: 0`（无参数错误码）、登录墙、验证码页、限流文案、`about:blank` 等信号，映射现有验证/登录/限流错误码并整轨停工；页面用直接新建目标 URL 标签方式打开；不自动绕过验证码、不伪造登录态、不重试风暴。
- **Rationale**: 前期游客态曾观察到短时高频后接口风控与 `wow.liepin.com`/`safe.liepin.com` 跳转；脚本跳转页面变 `about:blank`；登录态本轮未触发，但信号识别与停工规则必须保留。
- **Alternatives**: 自动识别/绕过验证码（违反红线）；无上限重试（放大风控）；将 `about:blank` 当作正常空结果（掩盖异常）。

## 决策 12：证据状态与「不做虚假完成」

- **Decision**: 平台事实必须来自可追溯证据（登录态真机样本 + 官方字典），脱敏证据保存到 `tests/fixtures/liepin/`，每项标注来源与核实日期；自动化 mock/fixture 测试通过不等于真机验收；未执行的验收任务保持未勾选。
- **Rationale**: 上一轮 054 在未登录、未核实详情/筛选/城市表的情况下把任务全部勾完成并宣称收尾通过，属于虚假完成；本版以登录态核实与真实证据为准。
- **Alternatives**: 沿用前期记录直接实现并全勾完成（重蹈覆辙）；跳过证据留存（不可追溯）。

## NEEDS CLARIFICATION

- 需求层无阻塞性待澄清项（12 条需求决策已冻结）。
- 登录态真机核实已完成（2027-01-02）；剩余待用户确认项：Plan 中的树干窄挂载例外确认与进入实施授权（preconditions.md B5），以及 `salaryCode` / `company_nature` 是否后续再核实扩展（不影响首版范围）。
