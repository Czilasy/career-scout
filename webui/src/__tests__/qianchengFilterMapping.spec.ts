import { QIANCHENG_MAPPING } from "../qiancheng/filterMapping";
import { resolveMappedValues } from "../parallelFilterMapping";
import type { PlatformFilterSchema } from "../types";

describe("前程无忧统一筛选映射", () => {
  it("每个官方筛选参数只落一个档位，避免后端按首档截断", () => {
    for (const field of ["salary", "experience", "degree", "industry", "scale"] as const) {
      for (const [unified, labels] of Object.entries(QIANCHENG_MAPPING[field])) {
        expect(labels.length, `${field}:${unified}`).toBeLessThanOrEqual(1);
      }
    }
  });

  it("薪资按统一区间取中点最接近的官方档", () => {
    expect(QIANCHENG_MAPPING.salary["5K 以下"]).toEqual(["2-3千"]);
    expect(QIANCHENG_MAPPING.salary["5K-10K"]).toEqual(["6-8千"]);
    expect(QIANCHENG_MAPPING.salary["10K-20K"]).toEqual(["1-1.5万"]);
    expect(QIANCHENG_MAPPING.salary["20K-50K"]).toEqual(["3-4万"]);
    expect(QIANCHENG_MAPPING.salary["50K 以上"]).toEqual(["5万以上"]);
  });

  it("行业只给叶子，标签使用「大类 / 叶子」完整形式", () => {
    const industry = QIANCHENG_MAPPING.industry;
    expect(Object.keys(industry)).toHaveLength(10);
    for (const [unified, labels] of Object.entries(industry)) {
      expect(labels, unified).toHaveLength(1);
      expect(labels[0], unified).toMatch(/^.+ \/ .+$/);
    }
  });

  it("统一条件多选时，前程单值字段只落第一个码", () => {
    const labels = [...new Set(Object.values(QIANCHENG_MAPPING.salary).flat())];
    const schema = {
      platform: "qiancheng",
      schema_version: 1,
      enabled_for_new_tasks: true,
      fields: [{
        key: "salary",
        label: "薪资",
        multiple: false,
        options: labels.map((label) => ({ label, value: `code-${label}` })),
      }],
    } as unknown as PlatformFilterSchema;
    const resolved = resolveMappedValues(
      "qiancheng",
      { salary: ["5K 以下", "5K-10K"] },
      { qiancheng: schema },
    );
    expect(resolved.salary).toEqual(["code-2-3千"]);
  });
});
