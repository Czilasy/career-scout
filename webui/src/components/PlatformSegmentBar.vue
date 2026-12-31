<script setup lang="ts">
import { PLATFORMS, platformLabel, type Platform } from "../platformRegistry";

defineProps<{
  parallelMode: boolean;
  viewPlatform: Platform;
  platformLocked: boolean;
  platformLockReason: string;
  schemaPlatform: string;
  cityPlatform: string;
  selectedCount: number;
  showPicker: boolean;
}>();

const emit = defineEmits<{
  select: [platform: "all" | Platform];
  "open-picker": [];
}>();
</script>

<template>
  <div class="platform-segment-row">
    <div
      class="platform-segment"
      role="tablist"
      aria-label="新任务目标平台"
      :data-testid="`platform-current-${parallelMode ? 'all' : viewPlatform}`"
      :data-loaded-schema-platform="schemaPlatform"
      :data-loaded-city-platform="cityPlatform"
    >
      <button
        v-for="platform in (['all', ...PLATFORMS] as const)"
        :key="platform"
        type="button"
        role="tab"
        :aria-selected="platform === 'all' ? parallelMode : !parallelMode && viewPlatform === platform"
        :aria-label="`新任务目标：${platform === 'all' ? '全部' : platformLabel(platform)}`"
        :class="['platform-segment-btn', { active: platform === 'all' ? parallelMode : !parallelMode && viewPlatform === platform }]"
        :data-testid="`platform-segment-${platform}`"
        :disabled="platformLocked"
        :title="platformLockReason || '下一轮抓取的目标平台（当前结果平台筛选在结果列表内）'"
        @click="emit('select', platform)"
      >{{ platform === 'all' ? '全部' : platformLabel(platform) }}</button>
    </div>
    <button
      v-if="showPicker && parallelMode"
      type="button"
      class="button secondary small platform-picker-trigger"
      data-testid="parallel-platform-picker-trigger"
      :disabled="platformLocked"
      :title="platformLockReason || '选择本轮并行抓取的平台'"
      @click="emit('open-picker')"
    >选择平台 · {{ selectedCount }}</button>
  </div>
</template>
