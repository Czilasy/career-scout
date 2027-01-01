import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import NoticeBar from "../NoticeBar.vue";
import type { Notice } from "../../types";

function notice(overrides: Partial<Notice> = {}): Notice {
  return { message: "示例通知正文", tone: "info", ...overrides };
}

describe("NoticeBar status and dismiss behavior (Spec 053)", () => {
  it("renders nothing when notice is null", () => {
    const wrapper = mount(NoticeBar, { props: { notice: null } });
    expect(wrapper.find('[role="status"]').exists()).toBe(false);
  });

  it("exposes status live region, tone and message, and emits dismiss on button click", async () => {
    const wrapper = mount(NoticeBar, { props: { notice: notice({ tone: "warning" }) } });
    const bar = wrapper.get('[role="status"]');
    expect(bar.attributes("aria-live")).toBe("polite");
    expect(bar.attributes("data-tone")).toBe("warning");
    expect(bar.text()).toContain("示例通知正文");

    await bar.get("button").trigger("click");
    expect(wrapper.emitted("dismiss")).toHaveLength(1);

    await wrapper.setProps({ notice: notice({ tone: "success", message: "已保存" }) });
    expect(wrapper.get('[role="status"]').attributes("data-tone")).toBe("success");
    expect(wrapper.get('[role="status"]').text()).toContain("已保存");
  });
});
