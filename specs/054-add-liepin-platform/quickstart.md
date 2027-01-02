# Quickstart: 054 猎聘平台接入

**Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

## 前置

- 先完成 [preconditions.md](./preconditions.md) 的 B 类：用户本人登录猎聘专用浏览器窗口（profile 后缀 `.liepin`，CDP 9226），并在登录态重新采集平台事实、补齐树叶清单与脱敏 fixture；未完成前不得进入实现。
- Python 依赖：`uv sync`
- 前端依赖：`cd webui; npm install`
- 自动化测试不启动真实浏览器、不连真实账号；真机验收另开一步，使用用户本人已登录的独立 `.liepin` profile。

## 1. 聚焦测试（实施后、开发期）

```powershell
uv run python -m unittest tests.test_liepin_platform
uv run python -m unittest tests.test_liepin_filters
uv run python -m unittest tests.test_liepin_urls
uv run python -m unittest tests.test_liepin_input_adapter
uv run python -m unittest tests.test_liepin_list_parser
uv run python -m unittest tests.test_liepin_detail_parser
uv run python -m unittest tests.test_liepin_ai_adapter
uv run python -m unittest tests.test_liepin_search_runner
uv run python -m unittest tests.test_liepin_detail_runner
uv run python -m unittest tests.test_liepin_source
uv run python -m unittest tests.test_liepin_app_wiring
uv run python -m unittest tests.test_liepin_migration
uv run python -m unittest tests.test_migration_backup
uv run python -m unittest tests.test_liepin_dedupe
uv run python -m unittest tests.test_liepin_parallel
uv run python -m unittest tests.test_liepin_packaging
uv run python -m unittest tests.test_liepin_integration
uv run python -m unittest tests.test_liepin_boundaries
```

预期：全部通过；覆盖正常、登录墙、验证码、风控 `flag:0`、真正 0 结果、整页重复、平台上限、结构异常、详情两类模板、跨平台叶子隔离；同时 `tests.test_platform_coverage_matrix` 的猎聘 15 维阻断项全部通过。

## 2. 前端聚焦测试

```powershell
cd webui
npm test -- liepin
```

预期：平台标签、筛选映射（导出 `LIEPIN_MAPPING`）、URL 归一、草稿、历史、导出、外链、配置包兼容、五轨进度用例通过（含 `liepinFilterMapping.spec.ts`、`liepinProgress.spec.ts` 与相应平台覆盖测试）。

## 3. 最终门禁（交付链收敛后一次）

```powershell
uv run python -m unittest discover -s tests -t .
cd webui
npm test
npm run build
cd ..
uv run python -m unittest tests.test_repo_hygiene
git diff --check
git status
```

同时确认 `uv run python -m unittest tests.test_platform_coverage_matrix` 的猎聘 15 维阻断项全部通过。

## 4. 真机验收（独立执行，必须先登录）

1. 启动猎聘独立浏览器：CDP 端口 9226，独立 user-data-dir / profile 后缀 `.liepin`（不使用个人日常 Chrome profile）。
2. **由用户本人手动登录猎聘账号**（扫码或账号密码由用户操作，不索要、不保存、不回显凭据）；确认能打开猎聘搜索页与至少一个岗位详情页。因 054 尚未实现时产品 UI 暂无猎聘入口，可用独立 Chrome user-data-dir 直接打开 `https://www.liepin.com/` 登录，或在 T008 后通过产品「浏览器账号」入口创建猎聘账号。
3. 记录登录态下的列表接口、字典接口、分页与平台上限、详情页 DOM 样本，核对 `contracts/platform-parameters.md` 并补齐脱敏 fixture。
4. 单平台任务：关键词 + 城市，抓 1–2 页，确认岗位入库、JD 展示、结果页、历史与导出正常。
5. 「全部」五轨任务：确认 BOSS、智联、智通、前程无忧、猎聘五轨并行，单轨暂停/继续/终止/互不影响；猎聘轨使用独立端口与 profile。
6. 打开历史抽屉、继续筛选、重抓、岗位反馈、原链接，确认猎聘可用且老四平台结果不变。
7. 执行一次 42→43 旧库升级，确认备份存在、历史四平台数据可读。
8. 记录通过项、失败项、未执行项；**自动化打桩与全 mock 测试不算真机验收**。
9. 若遇登录墙、验证码、风控或无法访问详情页：立即停工并如实报告，不绕过验证码、不自动换号、不反复重试；相应任务保持未完成。

## 5. 回滚

- 代码：回退本 Spec 对应提交；四平台专属文件未被修改，回退不影响老平台。
- 数据库：迁移 43 前已生成一致性备份；回滚时用备份恢复，不改历史迁移文件。
- 快照：删除 `data/liepin_*.json` 即可让平台不可用于新任务，不影响既有数据。

## 6. 验收对照

| 场景 | 预期 |
|---|---|
| 未登录 | 不作为验收依据；遇登录墙/验证停工并提示用户登录 |
| 登录态单平台 | 岗位入库、详情 JD 正常、结果/历史/导出可用 |
| 真正 0 结果 | 归因「关键词/城市无结果」，不报平台上限 |
| 整页重复 | 触发「全重复页」终止，不死循环 |
| 达到平台上限 | 按核实后的上限归因「平台上限」，不报「暂无岗位」 |
| 结构异常 | 返回 `invalid_output`，不静默入库 |
| 登录墙/验证码/风控 | 映射现有错误码并整轨停工，不绕过 |
| 详情不可读/超时 | 如实记缺失或按信号停工，不伪造正文 |
| 区县入口 | 不展示，只展示全国/城市；快照不存区县 |
| 私有筛选 | 只展示登录态真机确认有效的字段与官方选项 |
| 去重 | 猎聘对比四平台；四平台对手表不变 |
| source 工厂 | 构造猎聘 source 不落入 BOSS 默认分支 |
| 迁移 43 | 老数据、索引、外键完整；42→43 备份存在且可恢复 |
| 跨平台叶子 | A 平台码值不出现在 B 平台 |
| 老平台零改动 | 四平台抓取/筛选专属文件 Git diff 行数为 0 |
