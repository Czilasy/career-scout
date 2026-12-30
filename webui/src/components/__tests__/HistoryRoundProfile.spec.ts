import { readFileSync } from "node:fs";
import path from "node:path";
import { mount } from "@vue/test-utils";
import HistoryRoundProfile from "../HistoryRoundProfile.vue";

const trigger = '[data-testid="history-round-profile-trigger"]';
const body = '[data-testid="history-round-profile-body"]';
const bridge = '[data-testid="history-round-profile-bridge"]';
const root = '[data-testid="history-round-profile"]';

function mountProfile(profileText = "3 年 Python 后端，上海") {
  return mount(HistoryRoundProfile, { props: { profileText } });
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("HistoryRoundProfile hover and focus continuity", () => {
  it("opens on trigger hover and keeps open while moving through the bridge and popover", async () => {
    const wrapper = mountProfile();
    await wrapper.get(root).trigger("mouseenter");
    expect(wrapper.find(body).exists()).toBe(true);

    await wrapper.get(bridge).trigger("mouseenter");
    await wrapper.get(body).trigger("mouseenter");
    vi.advanceTimersByTime(300);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(true);
  });

  it("closes 150ms after leaving the whole region and cancels when re-entering", async () => {
    const wrapper = mountProfile();
    await wrapper.get(root).trigger("mouseenter");
    await wrapper.get(root).trigger("mouseleave");
    vi.advanceTimersByTime(149);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(true);

    await wrapper.get(body).trigger("mouseenter");
    vi.advanceTimersByTime(200);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(true);

    await wrapper.get(body).trigger("mouseleave");
    vi.advanceTimersByTime(150);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(false);
  });

  it("opens on focus, stays open for focus inside the root, and closes after focusout delay", async () => {
    const wrapper = mountProfile();
    await wrapper.get(trigger).trigger("focusin");
    expect(wrapper.find(body).exists()).toBe(true);

    await wrapper.get(trigger).trigger("focusout", { relatedTarget: wrapper.get(body).element });
    vi.advanceTimersByTime(300);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(true);

    await wrapper.get(body).trigger("focusout", { relatedTarget: document.body });
    vi.advanceTimersByTime(149);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(true);
    vi.advanceTimersByTime(1);
    await wrapper.vm.$nextTick();
    expect(wrapper.find(body).exists()).toBe(false);
  });

  it("closes immediately on Escape", async () => {
    const wrapper = mountProfile();
    await wrapper.get(root).trigger("mouseenter");
    expect(wrapper.find(body).exists()).toBe(true);
    await wrapper.get(root).trigger("keydown", { key: "Escape" });
    expect(wrapper.find(body).exists()).toBe(false);
  });

  it("keeps the focusable scrollable popover and 8px bridge structure", async () => {
    const wrapper = mountProfile();
    await wrapper.get(root).trigger("mouseenter");
    expect(wrapper.get(body).attributes("tabindex")).toBe("0");
    expect(wrapper.find(bridge).exists()).toBe(true);

    const source = readFileSync(path.join(__dirname, "../HistoryRoundProfile.vue"), "utf8");
    const bridgeRule = source.match(/\.history-round-profile-bridge\s*\{[^}]*\}/s)?.[0] || "";
    const popoverRule = source.match(/\.history-round-profile-popover\s*\{[^}]*\}/s)?.[0] || "";
    expect(bridgeRule).toMatch(/height:\s*8px/);
    expect(popoverRule).toMatch(/top:\s*calc\(100%\s*\+\s*8px\)/);
    expect(popoverRule).toMatch(/overflow-y:\s*auto/);
    expect(source).not.toMatch(/@blur="[^"]*open\s*=\s*false/);
  });

  it("renders the profile text and empty fallback", async () => {
    const withText = mountProfile("画像内容");
    await withText.get(root).trigger("mouseenter");
    expect(withText.get(body).text()).toBe("画像内容");

    const empty = mountProfile("   ");
    await empty.get(root).trigger("mouseenter");
    expect(empty.get(body).text()).toBe("未记录完整画像");
  });
});
