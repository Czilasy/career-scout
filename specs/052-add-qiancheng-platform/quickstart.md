# Quickstart: 052 前程无忧平台接入

**Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

## 前置

- Python 依赖：`uv sync`
- 前端依赖：`cd webui; npm install`
- 不启动真实浏览器、不连真实账号；自动化全部使用脱敏 fixture
- 真机验收另开一步，使用用户已有登录态与独立 `.qiancheng` profile

## 1. 聚焦测试（开发期）

```powershell
uv run python -m unittest tests.test_qiancheng_platform
uv run python -m unittest tests.test_qiancheng_filters
uv run python -m unittest tests.test_qiancheng_urls
uv run python -m unittest tests.test_qiancheng_input_adapter
uv run python -m unittest tests.test_qiancheng_list_parser
uv run python -m unittest tests.test_qiancheng_ai_adapter
uv run python -m unittest tests.test_qiancheng_search_runner
uv run python -m unittest tests.test_qiancheng_source
uv run python -m unittest tests.test_qiancheng_app_wiring
uv run python -m unittest tests.test_qiancheng_migration
uv run python -m unittest tests.test_migration_backup
uv run python -m unittest tests.test_qiancheng_dedupe
uv run python -m unittest tests.test_qiancheng_parallel
uv run python -m unittest tests.test_qiancheng_packaging
uv run python -m unittest tests.test_qiancheng_integration
uv run python -m unittest tests.test_qiancheng_boundaries
```

预期：全部通过；新增用例覆盖正常、游客、验证拦截、真正 0 结果、整页重复、第 51 页平台上限、结构异常、跨平台叶子隔离。

## 2. 前端聚焦测试

```powershell
cd webui
npm test -- qiancheng
```

预期：平台标签、筛选、草稿、历史、导出、外链、配置包兼容、进度用例通过（含 `qianchengPlatform.spec.ts` 与 `qianchengProgress.spec.ts`）。

## 3. 最终门禁（交付链收敛后一次）

```powershell
uv run python -m unittest discover -s tests
cd webui
npm test
npm run build
cd ..
uv run python -m unittest tests.test_repo_hygiene
git diff --check
git status
```

## 4. 真机验收（独立执行）

1. 启动前程无忧独立浏览器：端口 9225，profile `chrome-profile.qiancheng`。
2. 打开 `https://we.51job.com/pc/search`，先不登录，确认游客态能返回列表。
3. 游客态单平台任务：关键词 + 上海，抓 1–2 页，确认岗位入库、JD 展示、结果页与导出正常。
4. 登录后再跑一次单平台任务，确认登录态结果与游客态同构。
5. 「全部」四轨任务：确认四轨并行、单轨暂停/继续/终止互不影响。
6. 打开历史抽屉、继续筛选、重抓、岗位反馈、原链接，确认前程无忧可用且老平台不变。
7. 执行一次 41→42 旧库升级，确认备份存在、历史数据可读。
8. 记录通过项、失败项、未执行项；自动化打桩不算真机验收。

## 5. 回滚

- 代码：回退本 Spec 提交；三平台专属文件未被修改，回退不影响老平台。
- 数据库：迁移 42 前已生成一致性备份；回滚时用备份恢复，不改历史迁移文件。
- 快照：删除 `data/qiancheng_*.json` 即可让平台不可用于新任务，不影响既有数据。

## 6. 验收对照

| 场景 | 预期 |
|---|---|
| 游客态单平台 | 正常入库，不要求登录 |
| 登录态单平台 | 结果与游客态同构，不因登录改变字段口径 |
| 真正 0 结果 | 归因“关键词/城市无结果”，不报平台上限 |
| 整页重复 | 触发“全重复页”终止，不死循环 |
| 第 50 页末页 | 17 条，正常结束 |
| 第 51 页 | 空列表归因“平台上限”，不报“暂无岗位” |
| 结构异常 | 返回 `invalid_output`，不静默入库 |
| WAF/滑块 | `verification_required`，整轨停工；合成 fixture 验证 |
| 推广/过期 | 字段为真时剔除/不招聘并计数；合成 fixture 验证 |
| 区县入口 | 不展示，只展示全国/城市；快照不存区县 |
| 私有筛选 | 只有公司性质，选项 11 项 |
| 去重 | 前程无忧对比三平台；三平台对手表不变 |
| source 工厂 | `resolve_source("qiancheng")` 返回前程无忧 source，不落入 BOSS |
| 迁移 42 | 老数据、索引、外键完整；41→42 备份存在且可恢复 |
| 跨平台叶子 | A 平台码值不出现在 B 平台 |
| 老平台零改动 | 三平台抓取/筛选专属文件 Git diff 行数为 0；`zhitong_migration.py` 备份判定抽取行为等价 |
