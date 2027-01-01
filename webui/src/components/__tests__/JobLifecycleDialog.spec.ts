import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import JobLifecycleDialog from "../JobLifecycleDialog.vue";
import type { JobItem } from "../../types";

function job(): JobItem {
  return {
    job_id: "job-life-1",
    title: "后端工程师",
    company: "示例公司",
    salary: "20-30K",
    location: "上海",
    platform: "boss",
  };
}

function mountDialog(props: { open: boolean; job: JobItem | null }) {
  return mount(JobLifecycleDialog, {
    props: { ...props, profileId: "profile-1" },
    global: { stubs: { JobLifecycleActions: true } },
  });
}

describe("JobLifecycleDialog visibility and close behavior (Spec 053)", () => {
  it("renders modal dialog only when open and job present", () => {
    const closed = mountDialog({ open: false, job: job() });
    expect(closed.find('[data-testid="lifecycle-dialog"]').exists()).toBe(false);
    closed.unmount();

    const noJob = mountDialog({ open: true, job: null });
    expect(noJob.find('[data-testid="lifecycle-dialog"]').exists()).toBe(false);
    noJob.unmount();

    const open = mountDialog({ open: true, job: job() });
    const dialog = open.get('[role="dialog"]');
    expect(dialog.attributes("aria-modal")).toBe("true");
    open.unmount();
  });

  it("emits close from close button and backdrop click", async () => {
    const wrapper = mountDialog({ open: true, job: job() });
    await wrapper.get('[data-testid="lifecycle-dialog-close"]').trigger("click");
    expect(wrapper.emitted("close")).toHaveLength(1);
    await wrapper.get('[data-testid="lifecycle-dialog"]').trigger("click");
    expect(wrapper.emitted("close")).toHaveLength(2);
    wrapper.unmount();
  });
});
