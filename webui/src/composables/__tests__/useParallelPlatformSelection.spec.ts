import { beforeEach, describe, expect, it } from "vitest";
import { PLATFORMS } from "../../platformRegistry";
import {
  ALL_PLATFORMS_SENTINEL,
  MIN_PARALLEL_PLATFORMS,
  PARALLEL_PLATFORMS_STORAGE_KEY,
  useParallelPlatformSelection,
} from "../useParallelPlatformSelection";

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => { data.set(key, value); },
    dump: () => Object.fromEntries(data),
  };
}

describe("useParallelPlatformSelection", () => {
  beforeEach(() => localStorage.clear());

  it("默认全选，保持现有全部并行行为", () => {
    const selection = useParallelPlatformSelection(memoryStorage());
    expect(selection.selected.value).toEqual([...PLATFORMS]);
    expect(selection.isAll.value).toBe(true);
    expect(selection.valid.value).toBe(true);
    expect(selection.count.value).toBe(PLATFORMS.length);
  });

  it("取消平台后只记明确列表，重新加载保持自选", () => {
    const storage = memoryStorage();
    const first = useParallelPlatformSelection(storage);
    first.toggle("zhitong");

    expect(first.isAll.value).toBe(false);
    expect(first.selected.value).toEqual(["boss", "zhilian", "qiancheng", "liepin"]);
    const second = useParallelPlatformSelection(storage);
    expect(second.selected.value).toEqual(["boss", "zhilian", "qiancheng", "liepin"]);
  });

  it("全选存哨兵，以后新增平台会自动进入全选", () => {
    const storage = memoryStorage();
    const selection = useParallelPlatformSelection(storage);
    selection.toggle("boss");
    selection.selectAll();

    expect(storage.dump()[PARALLEL_PLATFORMS_STORAGE_KEY])
      .toBe(JSON.stringify(ALL_PLATFORMS_SENTINEL));
    expect(useParallelPlatformSelection(storage).selected.value).toEqual([...PLATFORMS]);
  });

  it("持久化的未知平台会被裁掉，剩余不足两个时回到全选", () => {
    const partial = memoryStorage({
      [PARALLEL_PLATFORMS_STORAGE_KEY]: JSON.stringify(["boss", "lagou"]),
    });
    expect(useParallelPlatformSelection(partial).selected.value).toEqual([...PLATFORMS]);

    const enough = memoryStorage({
      [PARALLEL_PLATFORMS_STORAGE_KEY]: JSON.stringify(["boss", "lagou", "zhitong"]),
    });
    expect(useParallelPlatformSelection(enough).selected.value)
      .toEqual(["boss", "zhitong"]);
  });

  it("少于两个平台时判定为不可启动聚合轮", () => {
    const selection = useParallelPlatformSelection(memoryStorage());
    for (const platform of PLATFORMS.slice(MIN_PARALLEL_PLATFORMS - 1)) {
      selection.toggle(platform);
    }
    expect(selection.count.value).toBe(1);
    expect(selection.valid.value).toBe(false);
  });

  it("按注册表顺序保存选择，避免界面顺序漂移", () => {
    const selection = useParallelPlatformSelection(memoryStorage());
    selection.setSelected(["qiancheng", "boss"]);
    expect(selection.selected.value).toEqual(["boss", "qiancheng"]);
  });
});
