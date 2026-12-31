// 聚合模式的平台选择（全局记忆，不按画像区分）。
// 全选用哨兵存储：以后新增平台自动进入“全选”；自选存明确列表，不会被扩张。
import { computed, ref } from "vue";
import { PLATFORMS, type Platform } from "../platformRegistry";

export const PARALLEL_PLATFORMS_STORAGE_KEY = "career-scout.parallel-platforms";
export const ALL_PLATFORMS_SENTINEL = "__all__";
export const MIN_PARALLEL_PLATFORMS = 2;

type StorageLike = Pick<Storage, "getItem" | "setItem">;

function registryOrder(keys: Iterable<Platform>): Platform[] {
  const selected = new Set(keys);
  return PLATFORMS.filter((platform) => selected.has(platform));
}

function knownSubset(value: unknown): Platform[] | null {
  if (!Array.isArray(value)) return null;
  const known = new Set<string>(PLATFORMS);
  const keys = value
    .map((item) => String(item ?? "").trim().toLowerCase())
    .filter((item): item is Platform => known.has(item));
  return registryOrder(keys);
}

function loadSelection(storage: StorageLike): Platform[] {
  try {
    const raw = storage.getItem(PARALLEL_PLATFORMS_STORAGE_KEY);
    if (!raw) return [...PLATFORMS];
    const parsed = JSON.parse(raw);
    if (parsed === ALL_PLATFORMS_SENTINEL) return [...PLATFORMS];
    const subset = knownSubset(parsed);
    // 已知平台被移除后不足两个时回到全选，避免留下无法启动的聚合状态。
    return subset && subset.length >= MIN_PARALLEL_PLATFORMS ? subset : [...PLATFORMS];
  } catch {
    return [...PLATFORMS];
  }
}

export function useParallelPlatformSelection(storage: StorageLike = localStorage) {
  const selected = ref<Platform[]>(loadSelection(storage));
  const count = computed(() => selected.value.length);
  const isAll = computed(() => count.value === PLATFORMS.length);
  const valid = computed(() => count.value >= MIN_PARALLEL_PLATFORMS);

  function persist(): void {
    try {
      storage.setItem(
        PARALLEL_PLATFORMS_STORAGE_KEY,
        JSON.stringify(isAll.value ? ALL_PLATFORMS_SENTINEL : selected.value),
      );
    } catch {
      // 存储不可用只影响记忆，不阻断本轮选择。
    }
  }

  function toggle(platform: Platform): void {
    if (!PLATFORMS.includes(platform)) return;
    selected.value = selected.value.includes(platform)
      ? selected.value.filter((item) => item !== platform)
      : registryOrder([...selected.value, platform]);
    persist();
  }

  function selectAll(): void {
    selected.value = [...PLATFORMS];
    persist();
  }

  function setSelected(platforms: Iterable<Platform>): void {
    selected.value = registryOrder(platforms);
    persist();
  }

  return { selected, count, isAll, valid, toggle, selectAll, setSelected };
}
