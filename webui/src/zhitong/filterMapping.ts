// 智通直聘前端树枝：统一条件 → 智通官方标签映射、专属键与字段级不限制码。
// 只属于 zhitong；公共映射表通过注册读取本文件，不反向依赖。

export const ZHITONG_EXCLUSIVE_KEYS = [
  "company_property", "welfare_tags", "job_category",
  "update_in", "urgent_only", "sort_by",
];

export const ZHITONG_EXCLUSIVE_DEFAULTS: Record<string, string[]> = {
  company_property: [],
  welfare_tags: [],
  job_category: [],
  update_in: [],
  urgent_only: [],
  sort_by: [],
};

export const ZHITONG_UNRESTRICTED_CODES: Record<string, readonly string[]> = {
  experience: ["exp_any"],
};

export const ZHITONG_MAPPING: Record<string, Record<string, string[]>> = {
  salary: {
    "5K 以下": ["5K以下"], "5K-10K": ["5K-10K"], "10K-20K": ["10K-20K"],
    "20K-50K": ["20K-50K"], "50K 以上": ["50K以上"],
  },
  experience: {
    "经验不限": ["不限"], "1年以下": ["1年以内"],
    "1-3年": ["1-3年"], "3-5年": ["3-5年"], "5-10年": ["5-10年"], "10年以上": ["10年以上"],
  },
  degree: {
    "初中及以下": ["初中及以下"], "高中": ["高中"], "中专/中技": ["中专"],
    "大专": ["大专"], "本科": ["本科"], "硕士": ["硕士及以上"], "博士": ["硕士及以上"],
  },
  industry: {
    "互联网/AI/软件/IT服务": ["互联网/IT/电子/通信"],
    "电子商务/零售贸易": ["消费品/批发/贸易/零售"],
    "金融": ["金融"],
    "游戏/数字文娱": ["互联网/IT/电子/通信", "广告/传媒/文化/体育"],
    "企业/专业服务": ["专业服务"], "教育培训": ["教育/培训"],
    "社交网络": ["互联网/IT/电子/通信"], "医疗健康": ["制药/医疗"],
    "生活服务": ["生活服务"], "广告营销/传媒": ["广告/传媒/文化/体育"],
  },
  scale: {
    "20人以下": ["1-100人"], "20-99人": ["1-100人"],
    "100-499人": ["100-200人", "200-500人"], "500-999人": ["500-1000人"],
    "1000-9999人": ["1000-2000人", "2000人以上"], "10000人以上": ["2000人以上"],
  },
  recruiter_activity: {
    "近一周": ["近一周"], "近一个月": ["近一个月"],
    "近三个月": ["近三个月"], "近半年": ["近半年"],
  },
};

export const ZHITONG_FILTER_BRANCH = {
  exclusiveKeys: ZHITONG_EXCLUSIVE_KEYS,
  exclusiveDefaults: ZHITONG_EXCLUSIVE_DEFAULTS,
  mapping: ZHITONG_MAPPING,
  unrestrictedCodes: ZHITONG_UNRESTRICTED_CODES,
};
