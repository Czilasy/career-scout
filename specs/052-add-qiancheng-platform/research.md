# Research: 052 前程无忧平台接入

**Date**: 2026-12-31

**Input**: [spec.md](./spec.md)

## 决策 1：抓取通道

- **Decision**: 在已打开的 `we.51job.com` 页面上下文内发起同源 `fetch`，携带浏览器 Cookie。
- **Rationale**: 真机实测基础参数即可返回 `status:"1"` 与 20 条数据；页面请求虽带 `sign`/`partner`/`user-token`，但列表接口不强制这些头。页内请求最接近用户真实行为，不新增依赖。
- **Alternatives**: CDP 拦截页面响应（可行但依赖页面交互触发，分页更绕）；逆向 `sign`（脆弱、违反不绕过边界）；Playwright/Selenium（新增运行时，违反项目约束）。

## 决策 2：登录策略

- **Decision**: 不强制登录；游客态可跑，遇登录墙/WAF/滑块整轨停工。
- **Rationale**: 游客无痕上下文实测返回 `totalCount:997`、20 条，与登录态同构；`accountId` 非必需。强制登录只会增加摩擦，不增加数据。
- **Alternatives**: 强制登录（照搬智通）——无必要；完全不绑定账号——失去独立 profile/端口隔离。

## 决策 3：详情策略

- **Decision**: 列表即入库，不打开详情页。
- **Rationale**: 500 条样本 0 条空 JD，中位 359 字、最长 5352 字；列表已带薪资、地区、经验、学历、公司、HR、标签与 `jobHref`。
- **Alternatives**: 逐条详情（增加请求与风控暴露，收益低）；只抓摘要（丢 JD，影响 AI 筛选）。

## 决策 4：地区能力

- **Decision**: 只开放「全国 / 城市」，不展示区县。
- **Rationale**: 黄浦区前 20 条全部命中，但崇明区前 20 条只有 5 条命中，平台会自动扩展到其他区；区县不是严格过滤，展示会误导用户。
- **Alternatives**: 开放区县并提示“可能扩展”——用户难以理解；只做区县不做城市——与产品习惯不符。

## 决策 5：私有筛选

- **Decision**: 只做 `company_type`（11 项官方字典）。
- **Rationale**: `company_type` 实测收窄有效（国企 603 条）；`issue_date` 参数 1/2/3/4 有效但网页端无官方标签；`function` 的 7512 有效但面板不暴露完整选项。没有完整选项就不做，避免假选项。
- **Alternatives**: 用推断标签做 `issue_date`（不诚实）；做半套 `function`（用户无法选全）；全都不做（丢失已验证的公司性质）。

## 决策 6：分页与上限

- **Decision**: 用接口 `pageNum` 推进，`pageSize=20`；达到目标页数、空列表、全重复或 50 页/1000 条上限时终止；第 51 页空列表归因为平台上限。
- **Rationale**: URL `pageNum` 被 SPA 忽略，点击分页控件未触发请求；接口参数稳定有效。
- **Alternatives**: 驱动分页控件（实测无效）；无限翻页（平台封顶，必然空转）。

## 决策 7：字典快照

- **Decision**: 用页面自身加载的官方字典生成静态 JSON：城市（不采区县）、薪资、年限、学历、规模、性质、行业；工作类型不写入快照。
- **Rationale**: 字典接口需要页面签名，直接请求返回“鉴权失败”；页面加载时已成功取回完整响应，可离线固化、随包分发。
- **Alternatives**: 运行时再请求（签名/CORS 不稳定）；硬编码少量码值（不完整）。

## 决策 8：数据库迁移

- **Decision**: 迁移 42 放宽 `flows.selection` 与 `flow_tracks.platform` 的 CHECK；不改历史迁移；迁移前一致性备份与存量预检。
- **Rationale**: SQLite CHECK 不能直接修改，需表重建；051 迁移 41 已验证同一模式。
- **Alternatives**: 新建映射表（过度设计）；不加 CHECK（失去约束）。

## 决策 9：跨平台去重

- **Decision**: `qiancheng → (boss, zhilian, zhitong)` 单向；三平台对手表不变。
- **Rationale**: 新平台吸收老平台数据，老平台输出零变化；避免总名单扩张污染。
- **Alternatives**: 双向去重（改变老平台结果）；不做去重（重复岗位）。

## 决策 10：树枝边界与树叶隔离

- **Decision**: 所有 51job 码表、字段、能力判定只在 `webui/qiancheng/` 与 `data/qiancheng_*.json`；树干只加键与查表；用 AST import 扫描、树干平台名/码值扫描、三平台黄金等价、跨平台叶子隔离测试兜底。
- **Rationale**: AGENTS.md 树干/树枝/树叶规则；051 已验证同一验收方式。
- **Alternatives**: 把平台差异塞进公共 schema（污染三平台）；每平台复制一套 UI（维护成本高）。

## 决策 11：推广/过期字段

- **Decision**: 字段存在但未观察到真值；只按 `isPromotion=true` 剔除并计数，`isExpire=true` 按不招聘处理，不凭猜测扩大范围；`isReprintJob` 不使用。
- **Rationale**: 500 条样本两项均为 0；`isReprintJob` 500/500 为真，语义不明。
- **Alternatives**: 把字段当主要过滤依据（可能误杀）；完全忽略（可能漏推广）。

## 决策 12：风控处理

- **Decision**: 识别登录墙、WAF 滑块、`acw_sc__v2`/访问验证信号，映射现有验证错误码并整轨停工；不自动绕过。
- **Rationale**: 本轮未触发，但外部项目与页面存在该风险；项目红线是遇验证即停。
- **Alternatives**: 自动过滑块（违反边界）；遇到就重试（放大风险）。

## NEEDS CLARIFICATION

无。所有影响实现的平台事实已由真机核实；未核实项已明确不纳入首版。
