import { ref } from "vue";
import { useDiscoveryState } from "../useDiscoveryState";
import type { DiscoveryState } from "../useDiscoveryState";
import { useDiscoveryWorkflow } from "../useDiscoveryWorkflow";
import { useDiscoverySceneState } from "../useDiscoverySceneState";
import type { WorkflowNeeds } from "../discoveryDeps";

const WORKFLOW_KEY = "career-scout-workflow:perf-p";

function makeState(profileId: string, overrides: Partial<DiscoveryState> = {}): DiscoveryState {
  const state = useDiscoveryState({ profileId }, () => {});
  state.workflowStateRestored.value = true;
  return Object.assign(state, overrides);
}

function makeDeps(): WorkflowNeeds {
  return { emit: () => {} } as unknown as WorkflowNeeds;
}

describe("第 04 页会话存档只记书签（第 1 件）", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
  });

  it("持久化工作流时不写入整份岗位明细，只留书签与现场", () => {
    const bigJobs = Array.from({ length: 500 }, (_, i) => ({
      job_id: `job-${i}`, platform_job_id: `job-${i}`, jd: "长职位描述".repeat(400), verdict: "match",
    }));
    const state = makeState("perf-p", {
      activeStep: ref("results"),
      resultsPageSeen: ref(true),
      resultLoaded: ref(true),
      pipelineResultRunId: ref("run-bookmark-1"),
      currentRoundStatus: ref("screened"),
      pipelineResult: ref({ jobs: bigJobs, dropped: [], total_scraped: bigJobs.length }),
    });
    const workflow = useDiscoveryWorkflow(state, makeDeps());
    workflow.persistWorkflowState();

    const raw = sessionStorage.getItem(WORKFLOW_KEY) || "";
    const saved = JSON.parse(raw);
    expect(saved.pipelineResult).toBeFalsy();
    expect(saved.pipelineResultRunId).toBe("run-bookmark-1");
    expect(raw.length).toBeLessThan(20_000);
  });

  it("现场滚动保存不触碰工作流快照 key（拆成两份独立 key）", () => {
    const profileId = "perf-scene-split";
    const wfKey = `career-scout-workflow:${profileId}`;
    const sentinel = JSON.stringify({ marker: true, pipelineResultRunId: "keep-me" });
    sessionStorage.setItem(wfKey, sentinel);

    const scene = useDiscoverySceneState();
    scene.saveCurrent({ profileId, runEpoch: "e1", platform: "boss" }, { listScrollTop: 234 });

    expect(sessionStorage.getItem(wfKey)).toBe(sentinel);
    const sceneRaw = sessionStorage.getItem(`career-scout-page-scene:${profileId}`);
    expect(sceneRaw).not.toBeNull();
    expect(JSON.parse(String(sceneRaw)).current[`${profileId}::e1::boss`].listScrollTop).toBe(234);

    const restored = useDiscoverySceneState();
    restored.restoreFromSession(profileId);
    expect(restored.getCurrent({ profileId, runEpoch: "e1", platform: "boss" }).listScrollTop).toBe(234);
  });

  it("刷新后识别只含书签的完成态快照，等后端按书签补齐岗位并保留所选页签与筛选", () => {
    sessionStorage.setItem(WORKFLOW_KEY, JSON.stringify({
      version: 2, unfinished: false, completed: true, activeStep: "results", analysisReady: true,
      keywords: [], selectedKeywords: [], cityText: "", filterValues: { boss: {}, zhilian: {} },
      profileSummary: "", profileFacts: {}, scrapeTaskId: "scrape-1", screenTaskId: "screen-1",
      pausedRunId: "", interruptedRunId: "", recrawlTaskId: "", scrapeCompleted: true,
      scrapeSnapshot: { status: "completed" }, screenSnapshot: { status: "completed" },
      recrawlSnapshot: null, pipelineResultRunId: "run-bookmark-9", currentRoundStatus: "screened",
      resultLoaded: true, resultsPageSeen: true, activeCategory: "unmatched", resultPlatformFilter: "zhilian",
      platform: "boss", resultPlatform: "boss",
    }));

    const state = makeState("perf-p");
    useDiscoveryWorkflow(state, makeDeps()).restoreWorkflowState();

    expect(state.resultsPageSeen.value).toBe(true);
    expect(state.activeStep.value).toBe("results");
    expect(state.activeCategory.value).toBe("unmatched");
    expect(state.resultPlatformFilter.value).toBe("zhilian");
    expect(state.pipelineResultRunId.value).toBe("run-bookmark-9");
    expect(state.resultsBootstrapPending.value).toBe(true);
  });

  it("提供节流函数，连续滚动触发只执行首尾两次保存", async () => {
    const mod = await import("../useDiscoverySceneState");
    const createThrottle = (mod as Record<string, unknown>).createThrottle as
      | ((fn: () => void, ms: number) => () => void)
      | undefined;
    expect(typeof createThrottle).toBe("function");
    vi.useFakeTimers();
    try {
      const calls: number[] = [];
      const run = createThrottle!( () => calls.push(calls.length), 100 );
      for (let i = 0; i < 20; i++) run();
      expect(calls.length).toBe(1);
      vi.advanceTimersByTime(120);
      expect(calls.length).toBe(2);
    } finally {
      vi.useRealTimers();
    }
  });
});
