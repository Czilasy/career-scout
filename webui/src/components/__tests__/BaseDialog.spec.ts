import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it } from "vitest";
import BaseDialog from "../BaseDialog.vue";

let outsideBtn: HTMLButtonElement | null = null;

afterEach(() => {
  document.body.classList.remove("dialog-open");
  outsideBtn?.remove();
  outsideBtn = null;
});

describe("BaseDialog modal and keyboard behavior (Spec 053)", () => {
  it("renders role=dialog with aria-modal only while open and emits close from close button and Escape", async () => {
    const wrapper = mount(BaseDialog, {
      attachTo: document.body,
      props: { open: false, title: "对话框" },
      slots: { default: '<button type="button" class="inner-btn">动作</button>' },
    });
    try {
      expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
      await wrapper.setProps({ open: true });
      await nextTick();
      const dialog = wrapper.get('[role="dialog"]');
      expect(dialog.attributes("aria-modal")).toBe("true");
      expect(wrapper.text()).toContain("对话框");

      await wrapper.get(".dialog-header button").trigger("click");
      expect(wrapper.emitted("close")).toHaveLength(1);

      await dialog.trigger("keydown", { key: "Escape" });
      expect(wrapper.emitted("close")).toHaveLength(2);
    } finally {
      wrapper.unmount();
    }
  });

  it("traps Tab and Shift+Tab inside panel and restores previous focus on close", async () => {
    outsideBtn = document.createElement("button");
    outsideBtn.type = "button";
    document.body.appendChild(outsideBtn);
    outsideBtn.focus();

    const wrapper = mount(BaseDialog, {
      attachTo: document.body,
      props: { open: false, title: "焦点弹窗" },
      slots: {
        default: '<button type="button" id="inner-first">甲</button><button type="button" id="inner-last">乙</button>',
      },
    });
    try {
      outsideBtn.focus();
      await wrapper.setProps({ open: true });
      await nextTick();
      await nextTick();

      const panel = wrapper.get(".dialog-panel");
      const buttons = wrapper.findAll(".dialog-panel button:not([disabled])");
      expect(buttons.length).toBeGreaterThanOrEqual(3);
      const firstEl = buttons[0]!.element as HTMLElement;
      const lastEl = buttons[buttons.length - 1]!.element as HTMLElement;
      expect(document.activeElement).toBe(firstEl);
      expect(document.body.classList.contains("dialog-open")).toBe(true);

      lastEl.focus();
      await panel.trigger("keydown", { key: "Tab" });
      expect(document.activeElement).toBe(firstEl);

      firstEl.focus();
      await panel.trigger("keydown", { key: "Tab", shiftKey: true });
      expect(document.activeElement).toBe(lastEl);

      await wrapper.setProps({ open: false });
      await nextTick();
      expect(document.activeElement).toBe(outsideBtn);
      expect(document.body.classList.contains("dialog-open")).toBe(false);
    } finally {
      wrapper.unmount();
    }
  });
});
