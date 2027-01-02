// 猎聘前端树枝：统一条件 → 猎聘官方标签映射、专属键与字段级不限制码。
// 只属于 liepin；公共映射表通过注册读取本文件，不反向依赖。

export const LIEPIN_EXCLUSIVE_KEYS = ["finance_stage", "publish_time"];

export const LIEPIN_EXCLUSIVE_DEFAULTS: Record<string, string[]> = {
  finance_stage: [],
  publish_time: [],
};

export const LIEPIN_MAPPING: Record<string, Record<string, string[]>> = {
  salary: {
    "5K 以下": ["3K以下"],
    "5K-10K": ["5K-10k"],
    "10K-20K": ["10K-20k"],
    "20K-50K": ["20K-40k"],
    "50K 以上": ["60K以上"],
  },
  experience: {
    "经验不限": [],
    "1年以下": ["1年以内"],
    "1-3年": ["1-3年"],
    "3-5年": ["3-5年"],
    "5-10年": ["5-10年"],
    "10年以上": ["10年以上"],
  },
  degree: {
    "初中及以下": ["初中及以下"],
    "高中": ["高中"],
    "中专/中技": ["中专/中技"],
    "大专": ["大专"],
    "本科": ["本科"],
    "硕士": ["硕士"],
    "博士": ["博士"],
  },
  industry: {
    "互联网/AI/软件/IT服务": ["AI/互联网/IT / 计算机软件"],
    "电子商务/零售贸易": ["AI/互联网/IT / 电子商务"],
    "金融": ["金融 / 银行"],
    "游戏/数字文娱": ["AI/互联网/IT / 游戏"],
    "企业/专业服务": ["专业服务 / 人力资源服务"],
    "教育培训": ["教育培训/科研 / 学校教育"],
    "社交网络": ["AI/互联网/IT / 在线社交/媒体"],
    "医疗健康": ["医疗健康 / 制药"],
    "生活服务": ["生活服务 / 餐饮业"],
    "广告营销/传媒": ["广告/传媒/文化/体育 / 广告/公关/会展"],
  },
  scale: {
    "20人以下": ["1-49人"],
    "20-99人": ["50-99人"],
    "100-499人": ["100-499人"],
    "500-999人": ["500-999人"],
    "1000-9999人": ["1000-2000人"],
    "10000人以上": ["10000人以上"],
  },
  // 猎聘不提供招聘者活跃时间：按「未知」处理，不拦截。
  recruiter_activity: {
    "近一周": [],
    "近一个月": [],
    "近三个月": [],
    "近半年": [],
  },
};

export const LIEPIN_FILTER_BRANCH = {
  exclusiveKeys: LIEPIN_EXCLUSIVE_KEYS,
  exclusiveDefaults: LIEPIN_EXCLUSIVE_DEFAULTS,
  mapping: LIEPIN_MAPPING,
  unrestrictedCodes: {} as Record<string, readonly string[]>,
};
