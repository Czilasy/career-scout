# Career Scout v1.12.0 · 多平台职位搜索与 AI 筛选桌面工具

<div align="center">

[![Release](https://img.shields.io/github/v/release/Czilasy/career-scout)](https://github.com/Czilasy/career-scout/releases/latest)
[![License](https://img.shields.io/github/license/Czilasy/career-scout)](./LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS-blue)](#桌面版)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)](./pyproject.toml)
[![Vue](https://img.shields.io/badge/Vue-3-42B883)](./webui/package.json)
[![CI](https://img.shields.io/github/actions/workflow/status/Czilasy/career-scout/ci.yml?branch=main)](https://github.com/Czilasy/career-scout/actions/workflows/ci.yml)

</div>

**Career Scout 是一个本机运行的多平台职位搜索与 AI 筛选桌面工具**，支持 BOSS 直聘、智联招聘、智通直聘、前程无忧和猎聘。

- **复用真实登录态**：连接本机已登录的浏览器抓取职位列表与 JD 详情，不破解接口、不碰你的账号密码；
- **AI 只建议，你拍板**：简历驱动的两层筛选（硬规则 + AI 语义评估），每个判断带理由，拿不准的进"待确认"，绝不自动投递；
- **数据全部留在本机**：职位、简历、日志都在 `~/.career-scout`，AI Key 存系统凭据库，不写入任何项目文件。

> **免责声明**：使用前请阅读 [BOSS直聘用户协议](https://www.zhipin.com/about/protocol.html)、智联招聘、智通直聘、前程无忧与猎聘相关服务条款及相关法律法规，不要用于商业转售、恶意爬取或对目标网站造成负担。使用本项目产生的一切后果由使用者自行承担。

## 这个项目解决什么问题

- **信息分散**：同一份求职要开五个平台各搜一遍、各筛一遍，条件还不互通。Career Scout 用同一套界面和同一套筛选口径对齐五个平台，跨平台重复岗位自动去重，不重复消耗 AI 额度。
- **筛不准**：平台自带的筛选只有薪资、经验、学历这类粗条件，读不出"这个岗位和我的简历到底合不合适"。Career Scout 用简历画像做两层筛选：第一层按硬规则粗筛，第二层由 AI 对照画像逐条给出判断和理由，拿不准的进"待确认"，由人最终拍板。
- **全自动不放心**：市面上自动投递工具不可控也不合规。Career Scout 明确不做自动投递、不自动联系招聘者、不预测录用概率；程序和 AI 都不会替你改岗位状态。

## 界面与操作动线

一条动线走完一次完整使用。点击顶部明暗按钮切换亮色与暗色；长按同一按钮 1 秒打开主题选择，可选择万花筒主题，主题偏好会保留到下次启动。

1. **上传简历**：上传 TXT/PDF/DOCX 简历，生成可编辑的自然语言求职画像，作为后续筛选的对照基准；分析建议不替你做最终决定。

   ![上传简历，生成求职画像](docs/screenshots/setup-resume.png)

2. **确认关键词与城市**：输入关键词、选择城市（支持区/县级联），调整列表/JD 抓取与 AI 筛选参数；求职画像可手填或修改。

   ![确认关键词与城市](docs/screenshots/setup-keywords-filled.png)

3. **确认筛选条件**：薪资、经验、学历、行业、公司规模、招聘者活跃等业务条件（界面按七类业务条件组织）对照简历画像做粗筛与 AI 精筛；「招聘者上次活跃」为单选档位（近一周/近一个月/近三个月/近半年），超过所选档位的岗位自动判为不匹配，拿不到活跃数据的岗位标注未知且不拦截。

   ![确认筛选条件](docs/screenshots/setup-filters.png)

4. **一键筛选**：点一次"开始筛选并 AI 优化"，自动完成抓取、JD 提取与 AI 精筛；顶栏灵动岛（界面中的实时进度胶囊）显示"正在抓取 12/30""AI精筛 3/30"等中间态进度，报错泛红光，打断消息转盘轮播。

   ![灵动岛与打断消息](docs/screenshots/island-notification.png)

5. **逐条决策**：匹配、不匹配、待确认与已筛除分类展示，逐条看 AI 给出的判断理由后自己拍板；可导出 CSV。

   ![查看与整理岗位](docs/screenshots/results-workspace.png)

6. **看懂每个判断**：岗位详情里点开"AI 判断说明"可读完整理由；命中高危特征的岗位强制判为不匹配并带 ⚠ 标记。

   ![AI 判断说明](docs/screenshots/job-detail-verdict.png)

7. **标记投递与跟进**：在岗位详情中标记已读、已投递、已荒废，误操作可纠正；已投递满 30 天（精确 30 × 24 小时）且无跟进的岗位进入顶部提醒抽屉，逾期岗位集中提醒，记录跟进或标记已荒废后即时清除。

   ![投递过期提醒](docs/screenshots/delivery-reminder.png)

8. **历史回看**：每一轮结果按平台与轮次保留，可回看完整画像、导出或删除；重新上传简历时旧轮次自动归档，不删除。

   ![多轮历史回看](docs/screenshots/history-rounds.png)

<details>
<summary>更多界面：多账号、浏览器切换、主题</summary>

- **浏览器与账号**：每个账号独立浏览器 profile，登录态按平台隔离；支持 Chrome、Edge 及其他 Chromium 内核浏览器，可自动探测或手动指定路径；多账号轮询分摊抓取。

  ![浏览器与账号](docs/screenshots/accounts-browsers.png)

- **主题选择**：点击明暗按钮切换亮暗；长按 1 秒打开主题选择，含彩蛋主题"万花筒"。

  ![万花筒主题](docs/screenshots/theme-kaleido.png)
</details>

## 核心能力

### 找岗位 —— 五个平台，一套操作

顶栏一键切换平台；搜索条件、筛选字段、城市选项按各平台规则独立加载，但生命周期、提醒与 AI 建议规则五平台共用。可以单平台跑，也可以选"全部"让多个平台并行抓取、并行精筛——哪条线先做完就先进哪个页面，慢的在后台继续，完成时只在原位补上结果，不打断你正在看的内容。

<details>
<summary>多平台细节</summary>

- 一套共同条件（薪资、经验、学历、行业、公司规模、招聘者活跃）按人工维护的映射表即时投影到各平台的实际选项；平台页可继续单独微调且不会反过来改动"全部"；BOSS 的融资阶段、智联的公司性质、智通的更新时间与排序、前程无忧的公司性质、猎聘的融资阶段与发布时间只在各自平台页手动选择。
- 保存常用配置与运行历史时记录统一条件、各平台最终值与映射版本，恢复按当时原值，不按后来的映射重算。
- 各平台各自暂停、继续和结束保存；失败的一条平台线可以只重试它自己，其它平台的进度与已保存结果不重建。
- 一次点击主按钮即完成确认并启动，没有"我已确认"复选框或二次确认动作。
- 岗位入库时冻结来源平台身份，结果页按平台隔离展示；五个平台共用同一套岗位生命周期、提醒与 AI 建议规则。
- **跨平台去重**：另一平台近 30 天内已筛过的相同岗位（同公司、同职位、同城市，确定性指纹，不用 AI 不用模糊相似度）自动跳过，不重复消耗 AI 额度；合并结果里只显示一行并带「多平台在招」标记，详情可并排查看两个平台各自的薪资与岗位链接。
</details>

### 筛岗位 —— 简历驱动的两层筛选

简历分析产出自然语言求职画像（可编辑），隐藏的画像事实承载学历、技能、项目等结构化字段；第一层按平台搜索结果硬规则粗筛，第二层 AI 对照画像与硬性条件逐条语义评估。AI 不可用时自动降级：人工填筛、跳过简历或仅硬规则；抓取完成后也可以"直接查看结果"，想跑 AI 时再对历史轮次补筛，结果升级回同一轮次。

<details>
<summary>筛选细节</summary>

- **求职画像**：自然语言画像（3-5 句仅为长度上限，不固定字段），可编辑；简历未体现的维度不推断，禁止 AI 编造补全。
- **行业与领域**：行业按整组选项的实际业务理解（如「互联网/AI/软件/IT服务」整组都算），岗位是否相关看工作内容、所服务产品和公司实际主营业务；行业分类不同、职位名称是销售/运营/交付/行政等通用职能不会被直接剔除。选择多个行业组时任一相关即可。
- **结果分区**：符合/不符合为临时区，感兴趣/垃圾桶为持久区；结果按匹配、不匹配、待确认、已筛除分类展示。
- AI 返回坏格式自动守卫，空响应自动重试；匹配策略宁宽勿漏，拿不准的进人工确认。
</details>

### 管岗位 —— 生命周期与提醒

在岗位详情中标记已读、已投递、已荒废并可纠正误操作；已投递满 30 天且无跟进的岗位进入顶部导航的提醒徽标与抽屉，按最长未活动时间排序；记录跟进或标记已荒废后提醒即时清除。所有状态与时间操作追加不可覆盖的生命周期事件，与"感兴趣/不感兴趣"偏好反馈完全分离。

<details>
<summary>生命周期与历史细节</summary>

- **按需 AI 建议**：针对单个逾期岗位请求 AI 建议，输出仅限"跟进"或"复核"两类行动方向；AI 不可用时返回规则式兜底建议，AI 不会替用户改变岗位状态。
- **多轮历史**：每一轮生成过岗位的结果都按平台保留，可从任意步骤打开历史列表回看完整画像、导出或删除；历史流程及关联记录永久保留，不按数量或时间自动清理；仅用户在历史中确认删除时同步清除数据库记录，删除单平台轮次不影响其他平台；聚合流程可在历史中整条删除，收藏、投递资产保留。
- 一轮流程正常完成后，刷新或重启应用自动回到干净的上传简历页；运行中/暂停/中断的流程刷新后仍恢复现场继续。
</details>

### 防假岗位 —— 靠谱判定

精筛时按特征清单核对岗位可信度：命中高危特征（如收费培训、标题与描述不符、JD 留个人联系方式）的岗位强制判为不匹配，详情页 AI 判断说明标红并显示 ⚠，岗位列表标题前也有 ⚠ 标记；中危提醒（如销售话术、劳务派遣）进软性要求提醒。

这项能力由真实数据驱动改造：一次实测的 759 个 BOSS 岗位中混入 60+ 个明显不匹配的销售/客服/标注/文员岗，而当时的特征判断输出为 0——由此重做了画像双层结构与精筛输入通道，并为骗局话术岗位建立分级判定（specs/009）。

### 运行可靠性 —— 失败说真话，中断能接上

遇到验证码、登录过期、来源封禁或 AI 限流时会暂停并说明原因；服务重启后可从持久化断点继续，已抓列表、JD 和 AI 判定不会重复。失败状态如实展示，不会伪装成成功；任何一次失败，事后都能在日志里查到真实原因（specs/033 的日志白箱原则："不允许出事了但什么都没留下"）。

<details>
<summary>断点、暂停与恢复</summary>

- **断点续跑**：抓取被风控或验证码拦截时停止并保留已抓数据，提示停在第几页和原因；问题解除后从断点继续。
- **暂停体验**：JD 详情抓取批次中点暂停弹出二选一（立即停止将放弃当前批、下次继续时重新抓取这一批；或等这批抓完，数据完整）；粗筛/精筛阶段与批间间隙点暂停立即生效；已暂停任务再次暂停不报错。
- **放弃本轮**：可放弃当前轮次，系统停止任务并清空当前现场回到上传页；已保存的旧轮次仍可从历史轮次查看。
- **浏览器失联自动恢复**：抓取中浏览器/CDP 意外断开时自动重启一次并从断点继续；重启失败或重启后仍断开才暂停；验证码、登录失效和限流不会自动重试。
- **AI 自动重试**：限流、临时故障、超时或网络错误默认连续尝试 3 次，中间等待 30 秒；真正不可恢复的错误立即提示。
- **完成状态有证据才算数**：任务明确区分完整成功、空结果、部分完成、失败、无法确认和中断；"无法确认"会建议重新执行，历史数据不会被悄悄改写为新结论。
- **历史恢复**：可预演、准备并执行历史任务恢复；旧数据缺少具体失败原因时明确标注，不猜造分类。
</details>

<details>
<summary>浏览器与账号</summary>

- 默认账号不可删除，其余账号可删除；每个账号使用独立浏览器 profile，登录态持久化且按平台隔离，各平台登录窗口可分别打开。
- 支持 Chrome、Edge 及其他 Chromium 内核浏览器（Brave、Vivaldi、Opera、360 极速、QQ 浏览器、夸克等），可自动探测选择或手动指定路径；切换浏览器后各账号需重新登录一次。
- 多账号轮询分摊抓取：账号簿选择参与账号与配额，限流账号自动接力；任务续跑沿用任务自己冻结的账号身份。
</details>

<details>
<summary>执行模式与调参</summary>

- 高级设置里可选"稳定 / 平衡 / 极限 / 自定义"四档：稳定=求稳、平衡=兼顾、极限=求快，每档一套固定参数；自定义档完全由用户调整并保存，修改极限档预设不影响极限档本身。
- 选择极限档时固定显示黄色警示"极高概率限流封号"；任务规模过大（总页数超过 30）时任何档位都会追加"任务规模过大可能封号"警示。
- 档位参数（可调字段与三档默认值）：

  | 参数 | 稳定 | 平衡 | 极限 |
  | --- | --- | --- | --- |
  | 每组合翻页数 | 2 | 5 | 10 |
  | 组合间延迟（秒） | 20 | 13 | 10 |
  | 详情每批数量 | 15 | 20 | 30 |
  | 详情批次间隔（秒） | 15 | 10 | 2 |
  | 详情批间冷却 | 2 | 3 | 4 |
  | 并发 Tab 数 | 15 | 10 | 5 |
  | 粗筛每批 | 2 | 3 | 5 |
  | 粗筛并发 | 30 | 40 | 50 |
  | 精筛每批 | 3 | 4 | 5 |
  | 精筛并发 | 3 | 4 | 5 |

- 详情抓取按档位补全"像人"行为（加载随机等待、人形滚动、概率鼠标移动），稳定档最明显、极限档最弱；这些行为为内部配置，不显示在设置界面。
- 高级设置还可调整列表抓取、JD 抓取和 AI 筛选参数，提供实验与验证框架。
</details>

<details>
<summary>日志与排障</summary>

- 本地运行日志滚动保留（`~/.career-scout/logs/career-scout.log`），设置菜单"日志"可打开浮窗实时查看（旧到新、上滑加载更早、自动跟随最新）。
- 失败/暂停的任务可在界面复制诊断信息；诊断不包含 API Key、Cookie、简历原文或 JD 正文。
</details>

## 工程与方法论

| 维度 | 数据与做法 | 出处 |
| --- | --- | --- |
| Spec 驱动开发 | `specs/` 下 55 个 Spec（编号 001–054，047 为两个主题），全程走 specify → plan → tasks → implement → converge；代码注释保留 Spec 编号，需求可双向追溯 | `specs/` |
| 后端测试 | 165 个顶层测试文件、4207 个用例；分层归属唯一登记在 `tests/tiers.py`（fast 91 / mid 104 / slow 2），CI 只跑对应层 | `tests/`、`tests/tiers.py` |
| 前端测试 | 93 个测试文件、1855 个用例（Vitest + @vue/test-utils + jsdom） | `webui/src/` |
| CI 分层 | push/PR 只跑前端测试 + 卫生测试 + fast 快层（目标 10 分钟）；Windows 只跑平台差异子集；夜间/PR/标签跑全量并输出失败清单 | `.github/workflows/ci.yml` |
| 发布流水线 | preflight 核对版本与镜像清单 → Linux 全量 + Windows 子集双测试门禁并行 → EXE/DMG 双平台并行构建 → 镜像上传与远端原子替换（SHA256 校验、回读确认）→ 挂 Release；手工触发只自检不发布，发布权限收敛在 tag push | `.github/workflows/release-macos.yml` |
| 桌面打包 | PyInstaller onefile EXE 与 hdiutil DMG，版本同源自 `pyproject.toml`，SHA256 随包并在 CI 内回验；DMG 构建自检挂载、架构与版本号 | `packaging/` |
| 架构守卫 | 平台只登记在 `webui/platform_specs.py` 与 `webui/src/platformRegistry.ts` 两处；架构边界与历史边界有专门守卫测试在 CI 执行 | `tests/test_architecture_boundaries.py` |

测试策略：后端 4207 个用例全部 mock，不依赖真实 Chrome、网络或外部账号，保证可重复、可在 CI 稳定运行；分层的目的不是凑数——fast 层管纯单元逻辑（秒级反馈），mid 层管跨模块与数据库语义，slow 层只留确实需要真实进程的用例；测试可信度用"故意往产品代码埋同一故障，改动前后变红的测试集合必须完全一致"来验收（specs/040）。

### 树干与树枝：多平台如何不互相污染

五平台的公共能力（流程、状态、错误、历史、筛选框架、schema、快照格式）做在树干；每个平台的抓取、字段与页面细节只属于该平台的树枝；城市码、薪资档位、学历枚举等平台私有取值（树叶）必须逐平台查清来源与核实日期，不得共用或上移。方向始终是树枝适配树干，不是树干适配树枝。

```mermaid
flowchart LR
    subgraph trunk["树干（五平台共用）"]
        flow["发现流程<br/>抓取 → 粗筛 → JD → AI 精筛"]
        life["岗位生命周期<br/>已读/已投递/已荒废 + 提醒"]
        ui["筛选框架 / schema / 快照格式 / 错误码"]
    end
    subgraph branch["树枝（平台专属）"]
        b1["BOSS 适配"]
        b2["智联适配"]
        b3["智通适配"]
        b4["前程无忧适配"]
        b5["猎聘适配"]
    end
    leaf["树叶：城市码、薪资/学历档位、字段枚举<br/>逐平台查清来源，不共用"]
    b1 --> flow
    b2 --> flow
    b3 --> flow
    b4 --> flow
    b5 --> flow
    flow --> life
    ui --- flow
    leaf -.-> b1 & b2 & b3 & b4 & b5
```

<details>
<summary>架构检验标准</summary>

- 新增平台不改树干（001→051→052→054 四次平台接入与 046 并行流程均验证此约束）；
- 删掉任一树枝，树干仍能跑；
- 树干中找不到平台名；
- 换掉任一平台的树叶，其它平台输出不变。
- 测试须证明 A 平台码值不出现在 B 平台；新增平台必须附带树叶清单后才允许实现。
</details>

<details>
<summary>其他工程事实</summary>

- **错误码统一注册表**：前后端同源，未知错误码会让测试直接失败，运行时不静默吞成 internal_error（specs/011）。
- **文件规模红线**：Python ≤800 行、Vue ≤1200 行，超限文件先拆分才能加新逻辑；拆分用"清单对账"验收——逐条倒出全部用例"类名.方法名"清单，拆完 diff 必须一条不多不少不改名（specs/021、027：11 个业务文件、7 个约 3.1 万行的测试文件）。
- **还债 Spec**：一次性清偿 23 处反向 import、79 处静默吞异常补证据、132 处门面回溯替换等八类工程债（specs/031）。
- **验收口径**："用户看到的界面是唯一验收标准"——验收按模拟用户真实操作路径逐条走查，静态读码不能代替界面走查（specs/035）。
</details>

## 桌面版

Windows 与 macOS 用户可直接使用桌面版，无需安装 Python 或 Node.js（最新版本以 [Releases](https://github.com/Czilasy/career-scout/releases) 页为准）：

- 最新正式版：v1.12.0
- Windows 安装包：`CareerScout-v1.12.0.exe`，下载后双击运行
- macOS 安装包：`CareerScout-v1.12.0.dmg`，首次打开见下方 Gatekeeper 说明
- 应用内更新（桌面版）：启动时自动检查新版本，可一键下载、校验并重启完成更新；检查与下载优先走国内自建更新镜像（直连可达），镜像不可达时自动回退 GitHub，安装包均经 SHA256 校验后才替换

### 首次运行准备

- **浏览器**：支持 Chrome、Edge 及其他 Chromium 内核浏览器（Brave、Vivaldi、Opera、360 极速、QQ 浏览器、夸克等），可在应用「设置 → 浏览器与账号」中自动探测选择，或手动指定可执行文件路径；桌面版使用独立的专用浏览器 profile，不复制主浏览器 Cookie。首次使用请在专用 Chrome/浏览器账号中完成一次 BOSS 直聘 / 智联招聘登录，登录态会持久化保存。登录方式与源码版一致，见下方"启动专用 Chrome 并登录"与"浏览器账号"说明。
- **Windows WebView2**：Windows 11 预装 WebView2；Windows 10 如果缺失，桌面版可能无法显示界面，请到 Microsoft 官方页面安装 WebView2 运行时（[developer.microsoft.com/microsoft-edge/webview2](https://developer.microsoft.com/microsoft-edge/webview2/)）。
- **窗口记忆**：首次启动直接最大化打开；窗口四边和四角都能拖动调整大小，调整后的大小与位置会被记住（最大化关闭不丢失），任何情况下窗口都不会超出屏幕。
- **自绘标题栏（Windows）**：Windows 桌面版使用与主题融合的自绘标题栏，无系统白条；标题栏支持按住拖拽移动、拖到屏幕顶端最大化、最大化后向下拖拽还原、双击最大化/还原，右上角为最小化 / 最大化-还原 / 关闭按钮（macOS 保持系统原生标题栏）。
- **首次启动偏慢**：Windows 安装包为单文件解压模式，首次启动会先解压，等待时间较长属于正常现象，请勿在界面出现前关闭窗口。
- **数据目录**：所有本地数据（任务、结果、浏览器账号资料、更新包等）保存在 `~/.career-scout`，卸载或删除软件不会自动清空该目录。

### macOS Gatekeeper

macOS 安装包未签名，首次打开可能被 Gatekeeper 拦截，两种处理方式任选其一：

1. 在访达中**右键** `CareerScout.app` → 选择"打开" → 弹窗中再次点"打开"；
2. 或把应用拖入"应用程序"后，在终端执行 `xattr -d com.apple.quarantine /Applications/CareerScout.app` 再打开。

### 常见排错

- **杀毒软件误报**：PyInstaller 单文件产物可能被部分杀软误报，这是构建方式的外部特性，不影响源码安全性；可在 VirusTotal 校验自行构建产物，或改用源码模式运行。
- **界面空白或提示 WebView2**：确认已安装 WebView2 运行时并重启桌面版。
- **首次启动很久没反应**：多为 onefile 解压延迟，等待 1-2 分钟；若超过数分钟仍无界面，查看 `~/.career-scout/desktop.log`。
- **登录态失效或触发验证码**：在调试浏览器中重新登录对应平台后继续任务；具体说明见"运行可靠性"。

源码模式（`python webui/app.py`）不显示应用内更新提示；用 `git pull` 更新代码后重启 Web 工作台即可。

下载地址：[GitHub Releases](https://github.com/Czilasy/career-scout/releases)

## 快速开始

### 环境要求

- Python 3.10+
- Chrome 浏览器
- 可选：Node.js 20+（仅在修改 WebUI 前端源码时需要）

### 安装

```bash
git clone https://github.com/Czilasy/career-scout.git
cd career-scout
pip install -r requirements.txt
# 或使用 uv
uv sync
```

### 启动专用 Chrome 并登录

```bash
python scripts/boss_cdp_raw.py --setup-chrome
```

脚本会启动一个独立的 BOSS 专用 Chrome。请在弹出的窗口中登录 zhipin.com；登录态保存在独立 Chrome profile 中，只需登录一次。智联招聘、智通直聘、前程无忧与猎聘同样在 Web 工作台的"浏览器账号"中完成一次登录即可，登录态按平台隔离保存；前程无忧的列表在游客态也可抓取，不强制登录。猎聘使用独立 profile 与 9226 调试端口，在未登录、登录失效或触发安全验证时会如实停工并提示用户本人重新登录或完成验证，不会自动绕过。

### 抓取职位（BOSS CLI）

```bash
python scripts/boss_cdp_raw.py --keyword "AI Agent" --city 上海 --pages 3
```

结果默认写入 `~/.career-scout/job-result/boss_jobs_*.json`，使用 `--format csv` 可输出 CSV。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--keyword` | 搜索关键词，默认 `AI Agent` |
| `--city` | 城市名或城市码，默认上海 |
| `--pages` | 抓取页数 |
| `--start-page` | 从第几页开始，支持断点续抓 |
| `--detail` / `--no-detail` | 是否抓取 JD 详情，默认开启 |
| `--max-details` | 最多抓取多少个详情 |
| `--format` | 输出格式：`json` 或 `csv` |
| `--analysis` | 抓取后输出分析报告 |
| `--input` | 从已有 JSON 文件读取，跳过抓取 |
| `--check` | 环境诊断 |
| `--smoke-test` | 真实浏览器/API 冒烟测试，不写结果文件 |
| `--setup-chrome` / `--stop-chrome` | 启动 / 关闭专用 Chrome |
| `--list-cities` | 查看支持的城市列表 |

抓取被风控或验证码拦截时，脚本会停止并保留已抓数据，提示停在第几页和原因；问题解除后可使用 `--start-page` 从断点继续。

智联招聘的完整流程（搜索、抓取、JD 提取、AI 筛选）通过下方 Web 工作台的平台切换完成。

### 生成求职摘要与提示词

```bash
python scripts/job_summary.py
```

默认读取 `~/.career-scout/job-result` 下最新的 `boss_jobs_*.json`，输出岗位市场摘要和可复制的求职材料优化提示词；`--prompt-only` 只输出提示词。

### 启动 Web 工作台

```bash
python webui/app.py
```

浏览器访问 `http://127.0.0.1:5000`。Windows 用户也可以直接双击 `tools/start.bat`，脚本只关闭旧的 Career Scout 服务进程，并等待服务就绪后再打开浏览器；其它占用端口的程序不会被关闭。

## 隐私与安全边界

- 职位数据、简历和 AI Key 只在本地处理；AI Key 通过系统凭据库保存（Windows Credential Manager / macOS Keychain / Linux Secret Service），不写入 SQLite、日志或导出文件。
- 简历读取、AI 设置读写等接口使用本地会话令牌保护。
- 前端只打开岗位所属平台域名的 HTTPS 规范链接（BOSS 为 `zhipin.com`，智联为 `zhaopin.com`，智通为 `job5156.com`，前程无忧为 `51job.com`，猎聘为 `liepin.com` 的 `/job/` 与 `/a/` 职位页），链接必须通过平台规则校验，不接受任意外部地址。
- 项目不会自动投递、自动联系招聘者或预测录用概率；已荒废等状态只能由用户显式设置，程序和 AI 均不会自动改写。
- 失败状态如实展示：被风控、验证码、登录过期、限流等情况会区分原因，不会伪装成成功。

## 目录结构

```text
scripts/boss_cdp_raw.py      # BOSS CLI 抓取主入口
scripts/job_summary.py       # 抓取结果 → 求职摘要与提示词
scripts/release_check.ps1    # 发布收口验证（卫生、diff、前端重建、产物）
data/city_codes.json         # BOSS 城市码表
data/zhilian_city_codes.json # 智联城市码表
data/zhitong_city_codes.json # 智通城市码表
data/zhitong_filter_options.json # 智通筛选字典
data/qiancheng_city_codes.json # 前程无忧城市码表
data/qiancheng_filter_options.json # 前程无忧筛选字典
data/liepin_city_codes.json  # 猎聘城市码表（城市级）
data/liepin_filter_options.json # 猎聘筛选字典与行业叶子
webui/                       # Flask 后端 + Vue 3 前端源码
webui/platform_specs.py      # 平台注册表（后端唯一登记点）
webui/src/platformRegistry.ts # 平台注册表（前端唯一登记点）
webui/job_feedback*.py       # 生命周期、提醒与反馈 API
webui/job_advice.py          # 按需 AI 行动建议
webui/dist/                  # 前端构建产物（不入库，本地/发布时用最新源码现场构建）
tests/                       # unittest，全 mock，无需真实 Chrome/网络；分层归属见 tests/tiers.py
docs/screenshots/            # README 所用界面截图
packaging/                   # 桌面版打包配置与构建脚本
specs/                       # Spec Kit 全流程 Spec（001–054）
hooks/                       # 提交/推送门禁钩子
.github/workflows/           # GitHub Actions（push 快检查、夜间/PR/tag 全量、双平台云端发布）
tools/start.bat              # Windows 一键启动 Web 工作台
pyproject.toml               # 打包配置，入口 career-scout / career-summary
requirements.txt             # Python 依赖
```

## 开发与测试

```bash
python -m unittest discover -s tests -t .
cd webui
npm install
npm test
npm run build
```

后端测试按依赖分层登记在 `tests/tiers.py`，可按层运行：`uv run python -m tests.run_tier fast`（或 `mid` / `slow`）。

前端产物（`webui/dist`）不入库：修改前端源码后，本地运行、推送校验、发布打包都会用最新源码现场构建，无需手动提交产物。

发布收口默认不跑全量测试，只执行卫生测试、hooks、`git diff --check`、`git status` 与前端重建检查。构建完成后可用 `scripts/release_check.ps1 -Version <版本> -RequireArtifact` 做收口验证。

想参与贡献请先阅读 [CONTRIBUTING.md](./CONTRIBUTING.md)；发现安全问题请阅读 [SECURITY.md](./SECURITY.md)。

## License

GNU Affero General Public License v3.0（AGPL-3.0），详见 [LICENSE](./LICENSE) 与 [NOTICE](./NOTICE)。
