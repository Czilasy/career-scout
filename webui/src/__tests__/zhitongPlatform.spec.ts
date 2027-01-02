import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";

import ContinuePlatformGuide from "../components/ContinuePlatformGuide.vue";

import { platformLabel, roundScopeLabel } from "../discovery";
import {
  applyUnifiedToPlatforms,
  buildConditionSnapshot,
  MAPPING,
  projectResumeSemantic,
  resolveMappedValues,
  UNIFIED_FILTER_FIELDS,
  validateConditionSnapshot,
} from "../parallelFilterMapping";
import { buildJobIdentity, safeCanonicalUrl } from "../jobFeedback";
import { PLATFORMS, type PlatformFilterSchema } from "../types";

const ZHITONG_OPTIONS: Record<string, Array<[string, string]>> = {
  salary: [
    ["5K以下", "s_0_5000"], ["5K-10K", "s_5000_10000"], ["10K-20K", "s_10000_20000"],
    ["20K-50K", "s_20000_50000"], ["50K以上", "s_50000_inf"],
  ],
  experience: [
    ["不限", "exp_any"], ["1年以内", "exp_lt1"], ["1-3年", "exp_1_3"],
    ["3-5年", "exp_3_5"], ["5-10年", "exp_5_10"], ["10年以上", "exp_10plus"],
  ],
  degree: [
    ["初中及以下", "1,2"], ["高中", "3"], ["中专", "4"], ["大专", "5"],
    ["本科", "6"], ["硕士及以上", "7,8"],
  ],
  industry: [
    ["互联网/IT/电子/通信", "1"], ["消费品/批发/贸易/零售", "2"], ["金融", "3"],
    ["专业服务", "4"], ["教育/培训", "5"], ["制药/医疗", "6"], ["生活服务", "7"],
    ["广告/传媒/文化/体育", "8"],
  ],
  scale: [
    ["1-100人", "1"], ["100-200人", "2"], ["200-500人", "3"], ["500-1000人", "4"],
    ["1000-2000人", "5"], ["2000人以上", "6"],
  ],
  recruiter_activity: [["近一周", "1"], ["近一个月", "2"], ["近三个月", "3"], ["近半年", "4"]],
  company_property: [["民营", "1"], ["国企", "2"]],
  welfare_tags: [["双休", "双休"], ["五险一金", "五险一金"]],
  job_category: [["软件工程师", "1001"], ["销售", "1002"]],
  update_in: [["7天内", "7"], ["14天内", "14"], ["30天内", "30"], ["60天内", "60"], ["90天内", "90"]],
  urgent_only: [["只看急聘", "1"]],
  sort_by: [["智能匹配", "0"], ["最新", "8"], ["高薪", "6"]],
};

function zhitongSchema(): PlatformFilterSchema {
  return {
    ok: true,
    platform: "zhitong",
    schema_version: 1,
    enabled_for_new_tasks: true,
    fields: Object.entries(ZHITONG_OPTIONS).map(([key, options]) => ({
      key,
      label: key,
      multiple: !["recruiter_activity", "update_in", "urgent_only", "sort_by"].includes(key),
      options: options.map(([label, value]) => ({ label, value })),
    })),
  };
}

function bossSchema(): PlatformFilterSchema {
  return {
    ok: true,
    platform: "boss",
    schema_version: 1,
    enabled_for_new_tasks: true,
    fields: [
      ["salary", [["5-10K", "3"]]],
      ["experience", [["经验不限", "103"]]],
      ["degree", [["本科", "203"]]],
      ["industry", [["互联网", "100901"]]],
      ["scale", [["20-99人", "802"]]],
      ["recruiter_activity", [["近一周", "1"]]],
      ["stage", [["A轮", "802"]]],
    ].map(([key, options]) => ({
      key: key as string,
      label: key as string,
      multiple: true,
      options: (options as Array<[string, string]>).map(([label, value]) => ({ label, value })),
    })),
  };
}

function zhilianSchema(): PlatformFilterSchema {
  return {
    ok: true,
    platform: "zhilian",
    schema_version: 1,
    enabled_for_new_tasks: true,
    fields: [
      ["salary", [["4K-6K", "402"], ["6K-8K", "403"], ["8K-10K", "404"]]],
      ["experience", [["经验不限", "103"]]],
      ["degree", [["本科", "203"]]],
      ["industry", [["互联网/AI/软件/IT服务", "001"]]],
      ["scale", [["20-99人", "802"]]],
      ["recruiter_activity", [["近一周", "1"]]],
      ["company_nature", [["国企", "1"]]],
    ].map(([key, options]) => ({
      key: key as string,
      label: key as string,
      multiple: true,
      options: (options as Array<[string, string]>).map(([label, value]) => ({ label, value })),
    })),
  };
}

function schemas() {
  return {
    boss: bossSchema(),
    zhilian: zhilianSchema(),
    zhitong: zhitongSchema(),
  };
}

describe("智通平台基础契约", () => {
  it("PLATFORMS 按 BOSS、智联、智通、前程、猎聘顺序登记", () => {
    expect([...PLATFORMS]).toEqual(["boss", "zhilian", "zhitong", "qiancheng", "liepin"]);
  });

  it("平台短标签与轮次范围标签为智通，BOSS/智联文案不变", () => {
    expect(platformLabel("zhitong")).toBe("智通");
    expect(platformLabel("boss")).toBe("BOSS");
    expect(platformLabel("zhilian")).toBe("智联");
    expect(roundScopeLabel("all", "zhitong")).toBe("全部");
    expect(roundScopeLabel("zhitong", "zhitong")).toBe("智通");
  });

  it("六个统一字段的智通映射标签都能在 schema option 中找到且产出非空值", () => {
    const zhitong = zhitongSchema();
    for (const field of UNIFIED_FILTER_FIELDS) {
      const options = new Set(
        (zhitong.fields.find((item) => item.key === field)?.options || [])
          .map((option) => option.label),
      );
      const labels = Object.values(MAPPING[field].zhitong).flat();
      expect(labels.length).toBeGreaterThan(0);
      for (const label of labels) expect(options.has(label)).toBe(true);
      const firstLabel = Object.keys(MAPPING[field].zhitong)[0];
      const resolved = resolveMappedValues("zhitong", { [field]: [firstLabel] }, { zhitong });
      expect(resolved[field]?.length).toBeGreaterThan(0);
      expect(resolved[field].every((value) => Boolean(value) && value !== "不限")).toBe(true);
    }
  });

  it("统一条件覆盖公共字段时保留智通六个私有键，BOSS/智联输出不变", () => {
    const privateValues = {
      company_property: ["1"], welfare_tags: ["双休"], job_category: ["1001"],
      update_in: ["7"], urgent_only: ["1"], sort_by: ["8"],
    };
    const result = applyUnifiedToPlatforms(
      { salary: ["5K-10K"] },
      { boss: { stage: ["802"] }, zhitong: privateValues },
      schemas(),
    );
    expect(result.zhitong.salary).toEqual(["s_5000_10000"]);
    for (const [key, value] of Object.entries(privateValues)) {
      expect(result.zhitong[key]).toEqual(value);
    }
    expect(result.boss.salary).toEqual(["3"]);
    expect(result.boss.stage).toEqual(["802"]);
  });

  it("条件快照写出智通专属值，overrides 不包含私有键", () => {
    const snapshot = buildConditionSnapshot(
      {},
      { zhitong: { company_property: ["1"], update_in: ["7"] } },
      schemas(),
    );
    expect(snapshot.exclusiveValues.zhitong).toEqual({
      company_property: ["1"], welfare_tags: [], job_category: [],
      update_in: ["7"], urgent_only: [], sort_by: [],
    });
    expect(snapshot.overrides.zhitong).toEqual({});
  });

  it("旧两平台快照通过校验并补齐智通空默认，非法字段仍拒绝", () => {
    const legacy = {
      snapshotVersion: 2,
      mappingVersion: "b096-v2",
      unifiedValues: { salary: [], experience: [], degree: [], industry: [], scale: [], recruiter_activity: [] },
      platformValues: { boss: {}, zhilian: {} },
      overrides: { boss: {}, zhilian: {} },
      exclusiveValues: { boss: { stage: [] }, zhilian: { company_nature: [] } },
    };
    const validated = validateConditionSnapshot(legacy);
    expect(validated.platformValues.zhitong).toMatchObject({
      company_property: [], welfare_tags: [], job_category: [],
      update_in: [], urgent_only: [], sort_by: [],
    });
    expect(validated.overrides.zhitong).toEqual({});
    expect(validated.exclusiveValues.zhitong).toEqual({
      company_property: [], welfare_tags: [], job_category: [],
      update_in: [], urgent_only: [], sort_by: [],
    });

    expect(() => validateConditionSnapshot({
      ...legacy,
      platformValues: { boss: {}, zhilian: {}, zhitong: { salary: "not-array" } },
    })).toThrow("条件快照字段格式不正确");
  });

  it("简历语义投影包含智通私有键的默认层", () => {
    const projected = projectResumeSemantic({ salary: ["5K-10K"] }, schemas());
    expect(projected.unifiedValues.salary).toEqual(["5K-10K"]);
    expect(projected.platformValues.zhitong.salary).toEqual(["s_5000_10000"]);
    expect(projected.platformValues.zhitong.sort_by).toEqual([]);
  });

  it("智通岗位身份与规范链接只放行 job5156.com 详情页", () => {
    const identity = buildJobIdentity({
      platform: "zhitong",
      platform_job_id: "job_abc",
      canonical_url: "https://www.job5156.com/dongguan/job_abc",
    });
    expect(identity).toMatchObject({ platform: "zhitong", platform_job_id: "job_abc" });

    expect(safeCanonicalUrl(
      "zhitong",
      "https://www.job5156.com/dongguan/job_abc?from=search#top",
    )).toBe("https://www.job5156.com/dongguan/job_abc");
    expect(safeCanonicalUrl("zhitong", "https://m.job5156.com/dongguan/job_abc"))
      .toBe("https://m.job5156.com/dongguan/job_abc");
    expect(safeCanonicalUrl("zhitong", "https://www.zhipin.com/job_detail/abc.html")).toBeNull();
    expect(safeCanonicalUrl("zhitong", "https://eviljob5156.com/dongguan/job_abc")).toBeNull();
    expect(safeCanonicalUrl("zhitong", "https://www.job5156.com/s/result")).toBeNull();
  });

  it("继续筛选引导渲染智通入口并只在可用时发出智通事件", async () => {
    const wrapper = mount(ContinuePlatformGuide, {
      props: { guide: { boss: true, zhilian: false, zhitong: true } },
    });
    const button = wrapper.get('[data-testid="continue-choose-zhitong"]');
    expect(button.text()).toContain("智通");
    expect(button.attributes("disabled")).toBeUndefined();
    await button.trigger("click");
    expect(wrapper.emitted("choose")?.[0]).toEqual(["zhitong"]);
    expect(wrapper.get('[data-testid="continue-choose-boss"]').text()).toContain("BOSS");
    expect(wrapper.get('[data-testid="continue-choose-zhilian"]').text()).toContain("智联");

    const disabled = mount(ContinuePlatformGuide, {
      props: { guide: { boss: true, zhilian: false, zhitong: false } },
    });
    expect(disabled.get('[data-testid="continue-choose-zhitong"]').attributes("disabled")).toBeDefined();
  });
});
