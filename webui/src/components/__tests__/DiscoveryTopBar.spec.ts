import { mount } from "@vue/test-utils";
import DiscoveryTopBar from "../DiscoveryTopBar.vue";

function mountBar(overrides: Record<string, unknown> = {}) {
  return mount(DiscoveryTopBar, {
    props: {
      parallelMode: true,
      viewPlatform: "boss",
      platformLocked: false,
      platformLockReason: "",
      schemaPlatform: "boss",
      cityPlatform: "boss",
      flowStatusNotice: "",
      showPicker: true,
      selected: ["boss", "zhilian"],
      flowTracks: [],
      hasUnfinishedRound: false,
      unavailable: [],
      ...overrides,
    },
  });
}

describe("DiscoveryTopBar 并行平台选择", () => {
  it("只在第一页的聚合模式显示选择入口并带已选数量", () => {
    const wrapper = mountBar();
    const trigger = wrapper.get('[data-testid="parallel-platform-picker-trigger"]');
    expect(trigger.text()).toContain("选择平台 · 2");
    expect(wrapper.find('[data-testid="platform-segment-all"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="platform-segment-boss"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="platform-segment-qiancheng"]').exists()).toBe(true);
  });

  it("单平台模式或非第一页不显示选择入口", () => {
    expect(mountBar({ parallelMode: false })
      .find('[data-testid="parallel-platform-picker-trigger"]').exists()).toBe(false);
    expect(mountBar({ showPicker: false })
      .find('[data-testid="parallel-platform-picker-trigger"]').exists()).toBe(false);
  });

  it("点开后可切换平台并回传", async () => {
    const wrapper = mountBar();
    await wrapper.get('[data-testid="parallel-platform-picker-trigger"]').trigger("click");
    const options = wrapper.get('[data-testid="parallel-platform-options"]');
    expect(options.text()).toContain("BOSS直聘");
    await wrapper.get('[data-testid="parallel-platform-option-qiancheng"]').trigger("click");
    expect(wrapper.emitted("toggle")?.[0]).toEqual(["qiancheng"]);
    await wrapper.get('[data-testid="parallel-platform-select-all"]').trigger("click");
    expect(wrapper.emitted("select-all")).toHaveLength(1);
  });

  it("少于两个平台时提示并禁用完成", async () => {
    const wrapper = mountBar({ selected: ["boss"] });
    await wrapper.get('[data-testid="parallel-platform-picker-trigger"]').trigger("click");
    expect(wrapper.get('[data-testid="parallel-platform-min-hint"]').text()).toContain("至少保留 2 个");
    expect(wrapper.get('[data-testid="parallel-platform-confirm"]').attributes("disabled")).toBeDefined();
  });

  it("运行中的轮次锁定为实际轨道且不可改选", async () => {
    const wrapper = mountBar({
      selected: ["boss", "zhilian", "qiancheng"],
      flowTracks: [{ platform: "boss" }, { platform: "zhilian" }],
      hasUnfinishedRound: true,
    });
    expect(wrapper.get('[data-testid="parallel-platform-picker-trigger"]').text())
      .toContain("选择平台 · 2");
    await wrapper.get('[data-testid="parallel-platform-picker-trigger"]').trigger("click");
    expect(wrapper.get('[data-testid="parallel-platform-option-boss"]').attributes("disabled")).toBeDefined();
    expect(wrapper.get('[data-testid="parallel-platform-select-all"]').attributes("disabled")).toBeDefined();
  });

  it("不可用平台显示提示且不可选", async () => {
    const wrapper = mountBar({ unavailable: ["zhitong"] });
    await wrapper.get('[data-testid="parallel-platform-picker-trigger"]').trigger("click");
    const option = wrapper.get('[data-testid="parallel-platform-option-zhitong"]');
    expect(option.text()).toContain("暂不可用");
    expect(option.attributes("disabled")).toBeDefined();
  });

  it("已选中的不可用平台仍可移除，不把用户锁死在无法启动的选择上", async () => {
    const wrapper = mountBar({ selected: ["boss", "zhitong"], unavailable: ["zhitong"] });
    await wrapper.get('[data-testid="parallel-platform-picker-trigger"]').trigger("click");
    const option = wrapper.get('[data-testid="parallel-platform-option-zhitong"]');
    expect(option.attributes("disabled")).toBeUndefined();
    await option.trigger("click");
    expect(wrapper.emitted("toggle")?.[0]).toEqual(["zhitong"]);
  });
});
