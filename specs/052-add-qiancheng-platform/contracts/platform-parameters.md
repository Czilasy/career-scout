# Platform Parameters: 前程无忧（qiancheng）

**Verified**: 2026-12-31 | **Source**: 真机 Chrome/CDP，登录态 + 游客无痕上下文

**归属**: 本文件所有码值、字段名、能力判定均为 `qiancheng` 树叶，只属于本平台树枝，不得写入树干、公共 schema 或通用组件。

## 1. 列表接口

```http
GET https://we.51job.com/api/job/search-pc
```

- 请求上下文：已打开的 `we.51job.com` 页面内同源 `fetch`，`credentials: 'include'`
- 不需要 `sign`、`partner`、`property`、`user-token`、`decode__1048`
- 游客态可请求；`accountId` 非必需
- 成功判定：响应 `status === "1"`，不能只看 HTTP 200

### 基础参数

| 参数 | 值/说明 |
|---|---|
| api_key | `51job` |
| timestamp | 毫秒时间戳 |
| keyword | 用户关键词，可空 |
| searchType | `2` |
| function | 空（首版不启用） |
| industry | 叶子码，如 `113` |
| jobArea | 6 位城市码，如 `020000` |
| jobArea2 | 空（实测不收窄） |
| landmark / metro | 空 |
| salary | 01–12 |
| workYear | 01–06 |
| degree | 01–07 |
| companyType | 01–11 |
| companySize | 01–07 |
| jobType / jobTerm | 空（实测不收窄） |
| issueDate | 空（首版不启用） |
| sortType | `0` |
| pageNum | 从 1 开始 |
| pageSize | `20` |
| requestId | 空 |
| keywordType | `2` |
| source | `1` |
| pageCode | `sou` |
| scene | `7` |

## 2. 响应结构

```json
{
  "status": "1",
  "resultbody": {
    "job": {
      "totalCount": 997,
      "items": [
        {
          "jobId": "153287833",
          "jobName": "Python开发工程师",
          "fullCompanyName": "某某公司",
          "provideSalaryString": "1.5-2.5万",
          "jobSalaryMin": 15000,
          "jobSalaryMax": 25000,
          "jobAreaString": "上海·浦东新区",
          "jobAreaLevelDetail": {
            "provinceCode": "020000",
            "provinceString": "上海",
            "cityCode": "020000",
            "cityString": "上海",
            "districtString": "浦东新区",
            "landMarkString": ""
          },
          "workYearString": "3-5年",
          "degreeString": "本科",
          "issueDateString": "2026-12-30",
          "companySizeString": "500-1000人",
          "companyTypeString": "民营",
          "industryType1Str": "互联网/IT/电子/通信",
          "hrName": "张女士",
          "hrPosition": "招聘经理",
          "jobHref": "https://jobs.51job.com/shanghai/153287833.html?...",
          "jobDescribe": "岗位职责……任职要求……",
          "jobTagsList": [],
          "jobWelfareCodeDataList": [],
          "isPromotion": 0,
          "isExpire": 0,
          "isReprintJob": 1
        }
      ]
    }
  }
}
```

## 3. 分页与上限

- `pageSize=20`，`pageNum` 1 起。
- `totalCount` 本次观测在 994–1000 之间，封顶约为 1000，最多 50 页。
- 第 50 页实测 17 条；第 51 页空列表且 `totalCount=0`，`status` 仍为 `"1"`。
- 997 是本次观测值，不能证明精确上限；实现以“50 页”或“`totalCount >= 1000`”任一触发作为平台上限。
- 第 51 页只用于边界 fixture/探测，不作为用户可选页；`end_page` 最大 50。
- URL 上的 `pageNum` 被 SPA 忽略；点击分页控件未触发请求；只能用接口参数推进。

## 4. 字段与 JD

- 列表 `jobDescribe` 为 JD 正文；500 条样本 0 条空，长度最小 27、中位 359、最大 5352。
- 短 JD 如实保留，不伪造详情；不打开详情页。
- 归一 URL：`https://jobs.51job.com/<城市>/<id>.html`，剥离 query/hash。
- 只接受 `jobs.51job.com`、`we.51job.com`；其他域名拒绝。

## 5. 官方字典

### 薪资（salary）

| code | label |
|---|---|
| 01 | 2千以下 |
| 02 | 2-3千 |
| 03 | 3-4.5千 |
| 04 | 4.5-6千 |
| 05 | 6-8千 |
| 06 | 0.8-1万 |
| 07 | 1-1.5万 |
| 08 | 1.5-2万 |
| 09 | 2-3万 |
| 10 | 3-4万 |
| 11 | 4-5万 |
| 12 | 5万以上 |

### 工作年限（workYear）

| code | label |
|---|---|
| 01 | 在校生/应届生 |
| 02 | 1-3年 |
| 03 | 3-5年 |
| 04 | 5-10年 |
| 05 | 10年以上 |
| 06 | 无需经验 |

### 学历（degree）

| code | label |
|---|---|
| 01 | 初中及以下 |
| 02 | 高中/中技/中专 |
| 03 | 大专 |
| 04 | 本科 |
| 05 | 硕士 |
| 06 | 博士 |
| 07 | 无学历要求 |

### 公司规模（companySize）

| code | label |
|---|---|
| 01 | 少于50人 |
| 02 | 50-150人 |
| 03 | 150-500人 |
| 04 | 500-1000人 |
| 05 | 1000-5000人 |
| 06 | 5000-10000人 |
| 07 | 10000人以上 |

### 公司性质（companyType，私有筛选）

| code | label |
|---|---|
| 01 | 外资（欧美） |
| 02 | 外资（非欧美） |
| 03 | 合资 |
| 04 | 国企 |
| 05 | 民营 |
| 06 | 外企代表处 |
| 07 | 政府机关 |
| 08 | 事业单位 |
| 09 | 非营利组织 |
| 10 | 已上市 |
| 11 | 创业公司 |

### 工作类型（jobTerm，首版不启用）

| code | label |
|---|---|
| 01 | 全职 |
| 02 | 兼职 |
| 03 | 实习 |

### 行业（industry）

- 15 个大类，子行业为叶子码。
- 必须传叶子码：`113`（电子商务）有效；`100`（大类）实测返回 0。

## 6. 城市码

- **全国 = 不传 `jobArea`**；不定义 `000000` 或其他哨兵码，避免未验证约定。
- 上海：`020000`
- 区县码存在，但首版不采集、不存快照、不进 UI；下表仅作事实记录。

| code | 区县 |
|---|---|
| 020100 | 黄浦区 |
| 020300 | 徐汇区 |
| 020400 | 长宁区 |
| 020500 | 静安区 |
| 020600 | 普陀区 |
| 020800 | 虹口区 |
| 020900 | 杨浦区 |
| 021000 | 浦东新区 |
| 021100 | 闵行区 |
| 021200 | 宝山区 |
| 021300 | 嘉定区 |
| 021400 | 金山区 |
| 021500 | 松江区 |
| 021600 | 青浦区 |
| 021800 | 奉贤区 |
| 021900 | 崇明区 |

区县码在平台存在，但首版不采集、不存快照、不展示：区县参数在结果充足时严格命中，结果稀疏时平台扩展到其他区。
注意：以上仅为事实记录，首版不采集、不展示、不进入配置包。

## 7. 能力边界

| 能力 | 结论 | 证据 |
|---|---|---|
| 强制登录 | 不需要 | 游客 997 条、20 条正常返回 |
| 详情页 | 不需要 | 列表 JD 0 空，中位 359 字 |
| 区县严格过滤 | 不支持 | 崇明前 20 条仅 5 条命中 |
| 发布时间筛选 | 不启用 | 参数 1/2/3/4 有效，但网页端无官方标签 |
| 职能筛选 | 不启用 | 7512 有效，但面板不暴露完整选项 |
| 详情页 | 不需要 | 列表 JD 0 空，中位 359 字；`fetch_detail` 不发请求 |
| 招聘者活跃 | 不提供取值 | 统一字段保留，按未知处理，不拦截 |
| 工作类型 | 不启用 | jobType/jobTerm 实测不收窄；不进快照 |

## 8. 推广/过期/风控

- `isPromotion`：字段存在；500 条样本 0 条为真；按 `true` 剔除并计数。
- `isExpire`：字段存在；500 条样本 0 条为真；按 `true` 不招聘处理。
- `isReprintJob`：500/500 为真，语义不明，不使用。
- WAF：本轮未触发、无滑块、无 `acw_sc__v2`；Cookie 名含 `ssxmod_itna`、`sensorsdata2015jssdkcross`。
- 命中登录墙/WAF/滑块：映射 `verification_required`，整轨停工，不自动绕过。
