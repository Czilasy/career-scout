# Spec 054 猎聘真机验收记录（2027-01-02）

**环境**：Windows 本地；用户本人已手动登录的猎聘专用 Chrome profile（原始目录 `.chrome-profiles/liepin-verify`，CDP 9226）；未复制、读取或回显账号/Cookie 原文。为匹配产品派生的 `.liepin` profile 路径，在本机把 `.chrome-profiles/liepin-verify.liepin` 建为指向原始登录目录的目录联接（仅本机验收辅助，不入库、不修改原始 profile）。

## 已执行并通过

### 1. 真实 Source 单平台一轮（无 mock）

- 入口：`webui.liepin.source.LiepinCdpSource`（`cdp_port=9226`）。
- 预检：`ok`。
- 列表：关键词 `Python`，城市 `上海`，`target_pages=1`；返回 `signal=ok`，`jobs=42`，`stop_reason=target_pages_reached`，`page_raw=42`，`invalid_row_skipped=0`，`duplicate_filtered=0`。
- 详情补抓（企业 + 猎头各 1 条）：
  - 企业岗位 `86431387`：`ok`，JD 377 字，来源 DOM，链接 `https://www.liepin.com/job/1986431387.shtml`。
  - 猎头岗位 `83457331`：`ok`，JD 62 字，来源 DOM，链接 `https://www.liepin.com/a/83457331.shtml`。

### 2. 公开 HTTP 接口用户级一轮（真实浏览器，无搜索/详情 mock）

- `GET /api/platforms`：返回五平台顺序 `boss, zhilian, zhitong, qiancheng, liepin`。
- `POST /api/search-scope/preview`（`platform=liepin, keywords=[Python], scope_kind=cities, cities=[上海], pages_per_combination=1`）：200。
- `POST /api/execute-search`（同上范围，`auto_screen=false`）：200，返回任务 ID；轮询 `/api/search-progress/<id>` 到 `completed`，`total_scraped=42`、`jobs=42`。
- `GET /api/task-state/<id>`：200，可恢复本轮结果。
- `GET /api/result-history?platform=liepin`：200（本轮未做 AI 筛选，历史结果轮为空）。
- `POST /api/job-detail`（首条企业岗位，继承本轮冻结身份）：200，`platform=liepin`，真实提取 JD 377 字。

### 3. 真机过程中发现并已修复的问题

1. 新建详情后台标签最初短暂为 `about:blank`，原实现立即判为空白页失败 → 改为连续多次仍为空白才判 `about_blank`，并等待页面 `readyState=complete`。
2. 登录态首页水合前短暂出现“登录/注册”导航占位，原预检优先看文案而误判登录墙 → 有 `liepin_login_valid` 登录 Cookie 时不再用占位文案覆盖；验证词只扫描可见文本，不扫描原始 HTML 头部脚本。
3. 关闭浏览器后首次重新拉起 Chrome 时预检曾误报登录失效 → 上述修复后，用 `ensure_chrome_ready(9226)` + 立即 `preflight(9226)` 在真正冷启动下复测通过（`ok`，约 1.2s）。

## 未执行 / 不计为通过

- **「全部」五轨真机一轮**：本轮环境仅猎聘完成用户本人登录，BOSS/智联/智通/前程无忧未做登录态真机验证，故未执行；用户已于 2027-01-02 明确授权跳过多平台同轨真机测试，由五轨展开与单轨失败隔离的自动化测试覆盖（不声称为真机通过）。
- 浏览器中鼠标点击级 UI 走查、真实 CSV 导出、真实重抓/继续筛选/岗位反馈：本轮仅执行了上述单平台搜索、结果恢复、历史查询与真实 JD 详情接口；这些能力由 `tests/test_liepin_*`、`test_qiancheng_e2e` 及前端 1855 个 Vitest 用例覆盖，未声称为真机通过。
- 全国默认范围的真机重跑：真实接口轮次使用的是「上海」；修复后的「全国 → 410」解析由 `tests/test_liepin_integration.py` 与 `tests/test_liepin_filters.py` 验证，未额外增加真实请求。
