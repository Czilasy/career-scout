# Platform Parameters: 猎聘（liepin）

**Verified**: 2027-01-02 | **Source**: 用户本人手动登录专用 Chrome profile（`.chrome-profiles/liepin-verify`，CDP 9226）后的登录态真机核实；脱敏证据见 `tests/fixtures/liepin/`

**归属**: 本文件所有码值、字段名、能力判定均为 `liepin` 树叶，只属于本平台树枝，不得写入树干、公共 schema 或通用组件。

## 1. 列表与字典接口

```http
POST https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job
POST https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job-cond-init
```

- **请求上下文**：在已打开的 `www.liepin.com` 页面上下文内发起页内请求，`credentials: include`，携带页面现有 Cookie（Cookie 不落盘、不回显）；实测跨子域请求可用；不单独构造登录态。
- **请求头**（登录态页内 fetch 实测成功的最小公开头集合）：
  - `Content-Type: application/json;charset=UTF-8`
  - `Accept: application/json, text/plain, */*`
  - `X-Client-Type: web`
  - `X-Requested-With: XMLHttpRequest`
  - `X-Fscp-Version: 1.1`
  - `X-Fscp-Std-Info: {"client_id": "40108"}`
  - `X-Fscp-Trace-Id: <每次请求随机 UUID>`
  - `X-XSRF-TOKEN`：页面自身请求未发送，登录态页内 fetch 不带也能成功 → 不需要
  - `X-Fscp-Bi-Stat`：页面实际请求会带（浏览器自动生成的 BI 信息），登录态页内 fetch 不带也能成功 → 可选
  - `Referer`、`Origin`、`sec-fetch-*` 由浏览器页内 fetch 自动提供
- **请求体结构**：

```json
{
  "data": {
    "mainSearchPcConditionForm": {
      "key": "Java", "dq": "410", "city": "410",
      "salaryCode": "", "workYearCode": "", "industry": "", "jobKind": "",
      "compScale": "", "compKind": "", "compStage": "", "eduLevel": "",
      "salaryLow": "", "salaryHigh": "",
      "currentPage": 0, "pageSize": 40,
      "hrActiveTimeCode": "", "suggestTag": ""
    },
    "passThroughForm": {
      "sfrom": "search_job_pc", "ckId": "<context>", "scene": "init", "skId": "", "fkId": ""
    }
  }
}
```

- `passThroughForm`：新建查询用 `scene: "init"` 且 `skId/fkId/ckId` 可为空字符串；响应返回新的 `passThroughData`（`ckId/skId/fkId/sfrom/scene`）。翻页/上下文查询使用返回的 `passThroughData` 字段并将 `scene` 设为 `"search"`，实测 `currentPage` 推进有效。
- **查询参数含义（已核实）**：`key` 关键词；`dq` + `city` 城市码（全国 `410`）；`currentPage` 0 基；`pageSize` 40；`salaryCode`/`workYearCode`/`industry`/`jobKind`/`compScale`/`compKind`/`compStage`/`eduLevel` 对应官方字典码；`salaryLow`/`salaryHigh`/`hrActiveTimeCode`/`suggestTag` 首版保持空串。
- **成功判据**：响应 `flag === 1`（数字）；参数错误 `flag: 0` 且带错误码（线索 `code: "-1400"`）；风控/登录态异常 `flag: 0` 且无错误码（前期游客态实测，运行遇到即停工）。

## 2. 响应结构

```json
{
  "flag": 1,
  "data": {
    "data": {
      "jobCardList": [
        {
          "comp": {
            "compId": 20000000, "compScale": "100-499人", "compStage": "不需要融资",
            "compLogo": "", "compName": "示例公司01", "compIndustry": "互联网",
            "compNature": null, "link": "https://www.liepin.com/company/20000000/"
          },
          "job": {
            "labels": [], "g": "", "topJob": true, "refreshTime": "20261231120000",
            "dq": "广州-白云区", "salary": "10-15k", "title": "示例岗位01",
            "jobKind": "2", "jobId": "90000000", "j": "",
            "pcOuterLink": "https://www.liepin.com/job/1990000000.shtml",
            "h5OuterLink": "https://www.liepin.com/job/1990000000.shtml",
            "link": "https://www.liepin.com/job/1990000000.shtml",
            "requireWorkYears": "4-7年", "requireEduLevel": "本科",
            "advViewFlag": true, "dataPromId": ""
          },
          "recruiter": {
            "chatted": false, "recruiterName": "招聘者01", "recruiterTitle": "招聘经理",
            "imId": "im-0001", "imShowText": "", "imStatus": "", "inDay": 1,
            "imUserType": 1, "recruiterId": "recruiter-0001", "recruiterPhoto": ""
          },
          "dataParams": {}, "dataInfo": {}
        }
      ],
      "jobSubscribeInfo": [],
      "compList": []
    },
    "passThroughData": {"ckId": "ctx-...", "scene": "input", "skId": "ctx-...", "fkId": "ctx-...", "sfrom": "search_job_pc"},
    "pagination": {"currentPage": 0, "pageSize": 40, "hasNext": false, "totalPage": 21, "totalCounts": 807}
  }
}
```

- 字段名以 `tests/fixtures/liepin/search_job_page_0.json`（真实登录态响应脱敏后的 42 张卡片）为准。
- `comp.compNature` 在列表中恒为 `null`；`recruiter` 字段含姓名/头像/IM 信息，入库前必须脱敏/按现有模型映射，不写入敏感信息。
- 满页 `jobCardList` 实测为 42 张（请求 `pageSize=40`），末页可为 9 张；禁止假设卡片数恒等于 `pageSize`。

## 3. 分页与上限

- `currentPage` 0 基，`pageSize=40`。
- Java 全国查询实测 `totalCounts=807, totalPage=21`；`currentPage` 0/1/10 返回 42 张卡片，`currentPage=20` 返回 9 张卡片。
- **越界异常**：`currentPage=21`（超出 `totalPage-1`）返回异常的全量 809 张卡片且响应体约 1.4 MB；实现必须以 `pagination.totalPage` 限制页索引（`0 <= currentPage < totalPage`），不请求越界页，并用 fixture/测试固定约束。
- `hasNext` 实测恒为 `false`，不可作为翻页依据；以 `totalPage` / 当前页卡片数 / 目标页数判断结束。
- 末页判定：`currentPage == totalPage - 1` 或返回卡片数 < 正常满页 42/空；归因为「平台上限」而不是「暂无岗位」。

## 4. 列表字段与链接

- **卡片字段（实测）**：
  - `job`：`jobId`、`title`、`salary`、`dq`、`requireWorkYears`、`requireEduLevel`、`refreshTime`（`yyyyMMddHHmmss`）、`labels`、`link`、`jobKind`、`topJob`、`advViewFlag`、`pcOuterLink`、`h5OuterLink`、`j`、`g`、`dataPromId`。
  - `comp`：`compId`、`compName`、`compScale`、`compStage`、`compLogo`、`compIndustry`、`compNature`（恒 null）、`link`。
  - `recruiter`：`recruiterName`、`recruiterTitle`、`recruiterId`、`imId`、`imShowText`、`imStatus`、`inDay`、`chatted`、`imUserType`、`recruiterPhoto`。
  - 卡片容器还含 `dataParams`、`dataInfo`。
- **链接形态**：
  - `jobKind="2"` 企业职位：`https://www.liepin.com/job/19<jobId>.shtml`（例：`jobId=86597955 → https://www.liepin.com/job/1986597955.shtml`）
  - `jobKind="1"` 猎头职位：`https://www.liepin.com/a/<jobId>.shtml`（例：`jobId=83569753 → https://www.liepin.com/a/83569753.shtml`）
  - 归一 URL 只接受 `www.liepin.com` / `liepin.com` 官方域名；剥离追踪 query/hash；其他域名拒绝。
- `topJob`、`advViewFlag` 样例中同时为 true；首版保留并计数，不凭空扩大剔除范围；`jobKind` 保留在 `extra`。

- **登录态预检（2027-01-02 实机核实）**：搜索页 URL 为 `liepin.com`、可见文本就绪且页面登录 Cookie `liepin_login_valid` 存在时判为已登录；缺少该 Cookie 或出现登录墙 URL/文案时分别按 `not_logged_in`/`login_wall` 如实停工。页面水合前短暂出现的“登录/注册”导航占位不得覆盖已登录 Cookie，也不得把原始 HTML 头部脚本里的 `captcha` 字样当成验证页。

## 5. 详情页（已核实）

- **两类模板**：`/job/` 企业职位与 `/a/` 猎头职位登录态均可直接以 `/json/new?url=<encoded>` 新建标签打开并读取（脚本二次跳转可能触发 `about:blank` 反调试，禁止脚本导航）。
- **当前岗位选择器（作用域防串台）**：
  - 职位名：`.job-apply-container .job-title`
  - 薪资：`.job-apply-container .salary`
  - 信息行：`.job-apply-container .job-properties`（地区 / 经验 / 学历 / 招聘人数 / 更新时间）
  - JD 正文：`.job-intro-container [data-selector="job-intro-content"]`
  - 招聘者容器：`.recruiter-container`；公司简介：`.company-intro-container`
  - 结构化数据：页面含 `script[type="application/ld+json"]` 的 schema.org `JobPosting`（title/description/datePosted；可作为 JD 提取兜底，但需去 HTML 标签）
- **警告**：`.job-detail-box`、`.job-detail-header-box`、`.job-title-box`、`.job-dq-box`、`.job-salary`、`.job-company-info-box` 等大量出现在页面底部推荐岗位区，**不能作为当前岗位选择器**；必须使用 `.job-apply-container` 作用域或上述 JD 专用选择器。
- 实测样本：企业职位 JD 1492 字、猎头职位 JD 278 字；两份脱敏样本见 `tests/fixtures/liepin/detail_enterprise.json`、`detail_headhunter.json`。
- 详情不可读、超时、空 JD 或遇验证/风控：按现有 `SourceOutcome` 信号处理并如实记录，不伪造正文。

## 6. 官方筛选字典（`cond-init`，实测）

请求：`POST .../pc-search-job-cond-init`，请求体 `{}` 即返回 `flag:1`。完整响应见 `tests/fixtures/liepin/cond_init.json`。

### 薪资（salaries，7 项）

| code | label |
|---|---|
| 0$3 | 3K以下 |
| 3$5 | 3K-5k |
| 5$10 | 5K-10k |
| 10$20 | 10K-20k |
| 20$40 | 20K-40k |
| 40$60 | 40K-60k |
| 60$999 | 60K以上 |

### 经验（workExperiences，7 项）

| code | label |
|---|---|
| 1 | 应届生 |
| 2 | 实习生 |
| 0$1 | 1年以内 |
| 1$3 | 1-3年 |
| 3$5 | 3-5年 |
| 5$10 | 5-10年 |
| 10$999 | 10年以上 |

### 学历（educations，7 项）

| code | label |
|---|---|
| 010 | 博士 |
| 030 | 硕士 |
| 040 | 本科 |
| 050 | 大专 |
| 060 | 中专/中技 |
| 080 | 高中 |
| 090 | 初中及以下 |

### 公司规模（compScales，8 项）

| code | label |
|---|---|
| 010 | 1-49人 |
| 020 | 50-99人 |
| 030 | 100-499人 |
| 040 | 500-999人 |
| 050 | 1000-2000人 |
| 060 | 2000-5000人 |
| 070 | 5000-10000人 |
| 080 | 10000人以上 |

### 公司性质（compNatures，8 项；首版不进入私有筛选）

| code | label |
|---|---|
| 010 | 外商独资·外企办事处 |
| 020 | 中外合营(合资·合作) |
| 030 | 私营·民营企业 |
| 040 | 国有企业 |
| 050 | 国内上市公司 |
| 060 | 政府机关/非盈利机构 |
| 070 | 事业单位 |
| 999 | 其他 |

> `compKind` 请求被接受（`flag:1`）但列表卡片 `comp.compNature` 恒为 null，无法核验收窄效果，首版不纳入 schema。

### 融资阶段（financeStages，9 项；首版私有筛选）

| code | label |
|---|---|
| 01 | 天使轮 |
| 02 | A轮 |
| 03 | B轮 |
| 04 | C轮 |
| 05 | D轮及以上 |
| 06 | 已上市 |
| 07 | 战略融资 |
| 08 | 融资未公开 |
| 99 | 其他 |

### 发布时间（pubTimes，5 项；首版私有筛选，空码「不限」不作为筛选值）

| code | label |
|---|---|
| （空） | 不限 |
| 1 | 一天以内 |
| 3 | 三天以内 |
| 7 | 一周以内 |
| 30 | 一个月以内 |

### 行业（industries，15 大类 / 140 children = 15 个「不限」+ 125 个子项）

- 大类：`H01` AI/互联网/IT、`H02` 电子/通信/半导体、`H03` 房地产/建筑、`H04` 金融、`H05` 消费品、`H06` 医疗健康、`H07` 汽车、`H08` 机械/制造、`H09` 教育培训/科研、`H10` 专业服务、`H11` 广告/传媒/文化/体育、`H12` 生活服务、`H13` 交通/物流/贸易/零售、`H14` 能源/化工/环保、`H15` 政府/非营利组织/其他。
- 每个大类自身有 `不限` 码（如 `H01`），子项为叶子码（如 `H0001` 游戏、`H0002` 电子商务、`H0009` 人工智能）；完整码表见 `tests/fixtures/liepin/cond_init.json`。首版只下发叶子码；实测 `industry="H0009"` 请求成功且返回结果变化（19/42 卡片公司行业为人工智能，其余为相邻/其他行业）。

### 其他字典组（首版不作为筛选项）

- `jobKinds` 2：`1` 猎头职位、`2` 企业职位（保留在卡片 `jobKind` 与 `extra`；首版不开放筛选）。
- `yearSalaries` 7：`1` 10万以下、`2` 10-15万、`3` 16-20万、`4` 21-30万、`5` 31-50万、`6` 51-100万、`7` 100万以上。
- `famousComps` 6：`qua_0004` 财富中国500强、`qua_0009` 创新企业100强、`qua_0005` 制造业500强、`qua_0003` 专精特新企业、`qua_0001` 高新技术企业、`qua_0008` 独角兽。
- `dqs` 实测为空数组。

## 7. 城市与地区（已核实）

- 数据源：`GET https://api-dok.liepin.com/api/com.liepin.bd.p.v4.get-all-dq?part=part_1,country,province&sc=0&from=component`（登录态页内 fetch `flag:1`）；归一化结果见 `tests/fixtures/liepin/city_codes.json`。
- **全国**：`410`（不入城市列表；请求时 `dq` 与 `city` 均传 `410`）。
- **省级**：34 个省级条目（31 个有下级城市；香港/澳门/台湾为省级条目、无下级城市）。
- **城市级**：370 个选项（4 个直辖市直接使用省级码 `010` 北京、`020` 上海、`030` 天津、`040` 重庆 + 366 个地级/县级市条目，如 `050020` 广州、`050090` 深圳、`070020` 杭州）；区县不采集、不存快照、不展示。
- **热门城市**（`hotCities`，14 项含全国）：`410` 全国、`010` 北京、`020` 上海、`030` 天津、`040` 重庆、`050020` 广州、`050090` 深圳、`060080` 苏州、`060020` 南京、`070020` 杭州、`210040` 大连、`280020` 成都、`170020` 武汉、`270020` 西安；13 个非全国城市全部包含在 370 城市级列表中。
- 实测 `dq="020", city="020"` 首屏全部为上海岗位（totalCounts 803 / totalPage 21）。

## 8. 筛选收窄实测（基线：Java 全国 `totalCounts=807, totalPage=21`）

| 参数 | 请求值 | 响应 totalCounts / totalPage | 卡片观察 | 结论 |
|---|---|---|---|---|
| `dq`+`city` | `020` | 803 / 21 | 首屏 3/3 为上海岗位 | 有效，下发 |
| `pubTime` | `1` | 509 / 13 | 刷新时间集中在近两日 | 有效，下发 |
| `compScale` | `030` | 801 / 21 | 41/42 为 100-499人 | 有效，下发 |
| `compStage` | `02` | 800 / 20 | 40/42 为 A轮 | 有效，下发 |
| `eduLevel` | `040` | 806 / 21 | 40/42 为本科/统招本科，少量学历不限/大专 | 有效，下发（平台口径含边界） |
| `workYearCode` | `3$5` | 801 / 21 | 经验文案以 3-5 年及相邻区间为主 | 有效，下发（区间口径较宽，需本地硬筛兜底） |
| `industry` | `H0009` | 800 / 20 | 19/42 公司行业为人工智能，其余为相邻/其他行业 | 有效，下发（叶子码） |
| `salaryCode` | `5$10` | 807 / 21 | 仅 3/42 卡薪资在 5-10k，样本仍含 30-45k 等 | **未观察到收窄，首版不下发**；本地硬筛 |
| `compKind` | `030` | 801 / 21 | 卡片 `comp.compNature` 全为 null | 无法核验，**首版不纳入 schema** |
| `jobKind` | `1` | 800 / 20 | 首位为 `/a/` 猎头职位 | 请求有效，但**首版不开放筛选** |

汇总证据见 `tests/fixtures/liepin/observed_filter_probe.json`。

## 9. 风控、登录墙与反调试

- 本轮登录态探测期间未触发风控/登录墙/验证码；前期游客态探测曾观察到：
  - 短时高频后接口返回 `{flag: 0}`（无错误码）；
  - 页面跳转登录/注册墙 `wow.liepin.com` 或验证码页 `safe.liepin.com/.../captchaPage...`；
  - 对已打开页面做脚本跳转（`Page.navigate`/`location.href=`）会被置为 `about:blank`，直接以 `/json/new?url=` 新建标签可保持页面。
- 运行边界：命中登录墙、验证码、`flag:0` 风控或限流文案时映射现有验证/登录错误码并整轨停工，不自动换号、不重试风暴、不绕过验证码；`about:blank` 视为异常并提示重开账号窗口。
- 登录态由用户本人手动维护；代码/日志/fixture 不得保存或回显 Cookie、账号、密码。
