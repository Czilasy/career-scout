import { ref } from "vue";
import { ApiError, apiRequest } from "../../api";
import {
  abandonUnfinishedFlow,
  createLatestRoundContextApplier,
  fetchLatestRound,
  latestOutcomeAllowsAutoStart,
  latestOutcomePreservesScene,
  latestOutcomeValue,
  latestRoundMode,
  type LatestRoundDescriptor,
} from "../useLatestRound";
import type { FetchLatestOutcome } from "../useDiscoveryState";

vi.mock("../../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api")>();
  return { ...actual, apiRequest: vi.fn() };
});
vi.mock("../useTheme", () => ({ setThemePlatform: vi.fn() }));

const apiRequestMock = apiRequest as unknown as ReturnType<typeof vi.fn>;

function descriptor(overrides: Partial<LatestRoundDescriptor> = {}): LatestRoundDescriptor {
  return {
    state: "completed",
    flow_id: "flow-1",
    selection: "all",
    mode: "all",
    legacy: false,
    status: "done",
    archived: false,
    result_run_ids: { boss: "run-b" },
    tracks: [{ platform: "boss", status: "done", stage: null, result_run_id: "run-b" }],
    ...overrides,
  };
}

beforeEach(() => {
  apiRequestMock.mockReset();
});

describe("fetchLatestRound", () => {
  it("reads the latest-round descriptor without falling back to the legacy endpoint", async () => {
    apiRequestMock.mockResolvedValueOnce({
      ok: true,
      profile_id: "profile-1",
      latest_round: {
        state: "completed",
        flow_id: "flow-1",
        selection: "all",
        mode: "all",
        legacy: false,
        status: "done",
        archived: true,
        result_run_ids: { boss: "run-b", zhilian: "run-z", unknown: "ignored" },
        tracks: [
          { platform: "boss", status: "done", stage: null, result_run_id: "run-b" },
          { platform: "other", status: "done", stage: null, result_run_id: "bad" },
        ],
      },
    });

    const result = await fetchLatestRound("profile-1");

    expect(apiRequestMock).toHaveBeenCalledTimes(1);
    expect(apiRequestMock.mock.calls[0][0]).toBe("/api/result-history/latest-round?profile_id=profile-1");
    expect(result.flow_id).toBe("flow-1");
    expect(result.archived).toBe(true);
    expect(result.result_run_ids).toEqual({ boss: "run-b", zhilian: "run-z" });
    expect(result.tracks).toHaveLength(1);
  });

  it("accepts an empty descriptor", async () => {
    apiRequestMock.mockResolvedValueOnce({
      ok: true,
      latest_round: {
        state: "empty", flow_id: null, selection: null, mode: null,
        legacy: false, status: null, archived: null, result_run_ids: {}, tracks: [],
      },
    });
    const result = await fetchLatestRound("profile-1");
    expect(result.state).toBe("empty");
    expect(result.flow_id).toBeNull();
    expect(result.selection).toBeNull();
  });

  it("rejects missing profile id before requesting", async () => {
    await expect(fetchLatestRound("  ")).rejects.toThrow("profile_id");
    expect(apiRequestMock).not.toHaveBeenCalled();
  });

  it.each([401, 403, 422, 500])("propagates HTTP %i errors", async (status) => {
    apiRequestMock.mockRejectedValueOnce(new ApiError(status, { message: "请求被拒绝" }));
    await expect(fetchLatestRound("profile-1")).rejects.toMatchObject({ status });
    expect(apiRequestMock).toHaveBeenCalledTimes(1);
  });

  it("propagates network failures", async () => {
    apiRequestMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(fetchLatestRound("profile-1")).rejects.toThrow("Failed to fetch");
  });

  it("rejects ok=false responses", async () => {
    apiRequestMock.mockResolvedValueOnce({ ok: false, message: "画像不存在" });
    await expect(fetchLatestRound("profile-1")).rejects.toThrow("画像不存在");
  });

  it.each([
    ["null payload", { ok: true, latest_round: null }],
    ["unknown state", { ok: true, latest_round: { state: "paused", flow_id: "f", selection: "all" } }],
    ["missing flow id", { ok: true, latest_round: { state: "completed", flow_id: "", selection: "all" } }],
    ["missing selection", { ok: true, latest_round: { state: "active", flow_id: "f", selection: null } }],
  ])("rejects malformed descriptor: %s", async (_name, payload) => {
    apiRequestMock.mockResolvedValueOnce(payload);
    await expect(fetchLatestRound("profile-1")).rejects.toThrow(/无效|profile_id/);
  });
});

describe("abandonUnfinishedFlow", () => {
  it("posts profile_id to the flow abandon route", async () => {
    apiRequestMock.mockResolvedValueOnce({ ok: true, flow: { id: "flow-1", status: "stopped" } });
    await abandonUnfinishedFlow(" flow-1 ", " profile-1 ");
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/api/flows/flow-1/abandon",
      { method: "POST", json: { profile_id: "profile-1" } },
    );
  });

  it("rejects incomplete identifiers without requesting", async () => {
    await expect(abandonUnfinishedFlow("", "p")).rejects.toThrow("缺少");
    await expect(abandonUnfinishedFlow("f", "")).rejects.toThrow("缺少");
    expect(apiRequestMock).not.toHaveBeenCalled();
  });

  it("propagates server and network failures", async () => {
    apiRequestMock.mockResolvedValueOnce({ ok: false, message: "仍有任务在跑" });
    await expect(abandonUnfinishedFlow("f", "p")).rejects.toThrow("仍有任务在跑");
    apiRequestMock.mockRejectedValueOnce(new ApiError(409, { error_code: "flow_has_active_tasks" }));
    await expect(abandonUnfinishedFlow("f", "p")).rejects.toMatchObject({ status: 409 });
    apiRequestMock.mockRejectedValueOnce(new TypeError("offline"));
    await expect(abandonUnfinishedFlow("f", "p")).rejects.toThrow("offline");
  });
});

describe("latestRoundMode", () => {
  it("maps selection to context mode", () => {
    expect(latestRoundMode(descriptor({ selection: "all" }))).toBe("all");
    expect(latestRoundMode(descriptor({ selection: "boss" }))).toBe("boss");
    expect(latestRoundMode(descriptor({ selection: "zhilian" }))).toBe("zhilian");
    expect(latestRoundMode(descriptor({ selection: null }))).toBeNull();
    expect(latestRoundMode(null)).toBeNull();
  });
});

function context() {
  const parallelMode = ref(true);
  const draftPlatform = ref<"boss" | "zhilian">("boss");
  const resultPlatformFilter = ref<"all" | "boss" | "zhilian">("zhilian");
  const flow = ref<{ id?: string; selection?: string } | null>({ id: "flow-1", selection: "all" });
  const ctx = {
    parallelMode,
    state: {
      draftPlatform,
      resultPlatformFilter,
      setParallelAllSelected: vi.fn(),
      platformState: { setResultPlatform: vi.fn() },
    },
    setDraftPlatform: vi.fn(),
    flow: { flow, restore: vi.fn(), refresh: vi.fn() },
  };
  return ctx;
}

describe("createLatestRoundContextApplier", () => {
  it("applies all-platform context and resets result filter without restoring category/scroll", async () => {
    const ctx = context();
    ctx.parallelMode.value = false;
    const apply = createLatestRoundContextApplier(ctx);
    await apply(descriptor({ selection: "all", flow_id: "flow-1" }));
    expect(ctx.state.resultPlatformFilter.value).toBe("all");
    expect(ctx.parallelMode.value).toBe(true);
    expect(ctx.state.setParallelAllSelected).toHaveBeenCalledWith(true);
    expect(ctx.state.platformState.setResultPlatform).toHaveBeenCalledWith(null);
    expect(ctx.setDraftPlatform).not.toHaveBeenCalled();
    expect(ctx.flow.refresh).not.toHaveBeenCalled();
  });

  it("applies single-platform context and syncs a different real flow", async () => {
    const ctx = context();
    const refreshed = { id: "flow-z", selection: "zhilian" };
    ctx.flow.refresh.mockResolvedValueOnce(refreshed);
    const apply = createLatestRoundContextApplier(ctx);
    await apply(descriptor({ selection: "zhilian", flow_id: "flow-z" }));
    expect(ctx.parallelMode.value).toBe(false);
    expect(ctx.setDraftPlatform).toHaveBeenCalledWith("zhilian");
    expect(ctx.state.setParallelAllSelected).toHaveBeenCalledWith(false);
    expect(ctx.state.platformState.setResultPlatform).toHaveBeenCalledWith("zhilian");
    expect(ctx.flow.refresh).toHaveBeenCalledTimes(1);
    expect(ctx.flow.restore).toHaveBeenCalledWith(refreshed);
  });

  it("restores null flow for legacy descriptors without refreshing", async () => {
    const ctx = context();
    const apply = createLatestRoundContextApplier(ctx);
    await apply(descriptor({ selection: "boss", flow_id: "run-legacy", legacy: true }));
    expect(ctx.parallelMode.value).toBe(false);
    expect(ctx.setDraftPlatform).toHaveBeenCalledWith("boss");
    expect(ctx.flow.restore).toHaveBeenCalledWith(null);
    expect(ctx.flow.refresh).not.toHaveBeenCalled();
  });

  it("keeps descriptor context when flow refresh rejects", async () => {
    const ctx = context();
    ctx.flow.refresh.mockRejectedValueOnce(new Error("offline"));
    const apply = createLatestRoundContextApplier(ctx);
    await expect(apply(descriptor({ selection: "boss", flow_id: "flow-b" }))).resolves.toBeUndefined();
    expect(ctx.parallelMode.value).toBe(false);
    expect(ctx.flow.restore).not.toHaveBeenCalled();
  });

  it("clears stale flow when refresh returns null", async () => {
    const ctx = context();
    ctx.flow.refresh.mockResolvedValueOnce(null);
    const apply = createLatestRoundContextApplier(ctx);
    await apply(descriptor({ selection: "all", flow_id: "flow-new" }));
    expect(ctx.flow.restore).toHaveBeenCalledWith(null);
  });
});

describe("latest outcome helpers", () => {
  const outcomes: FetchLatestOutcome[] = [
    { kind: "ok", value: {} as never },
    { kind: "active", descriptor: descriptor({ state: "active" }) },
    { kind: "empty", descriptor: descriptor({ state: "empty", flow_id: null, selection: null }) },
    { kind: "stale" },
    { kind: "failed" },
  ];

  it("classifies values, auto-start allowance and scene preservation", () => {
    expect(latestOutcomeValue(outcomes[0])).not.toBeNull();
    expect(latestOutcomeValue(outcomes[1])).toBeNull();
    expect(latestOutcomeAllowsAutoStart(outcomes[2], false)).toBe(true);
    expect(latestOutcomeAllowsAutoStart(outcomes[2], true)).toBe(false);
    expect(latestOutcomeAllowsAutoStart(outcomes[1], false)).toBe(false);
    expect(latestOutcomePreservesScene(outcomes[0])).toBe(true);
    expect(latestOutcomePreservesScene(outcomes[1])).toBe(true);
    expect(latestOutcomePreservesScene(outcomes[3])).toBe(false);
    expect(latestOutcomePreservesScene(outcomes[4])).toBe(false);
  });
});
