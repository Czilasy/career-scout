<script setup lang="ts">
import type { Platform } from "../types";
import { PLATFORMS, platformLabel } from "../platformRegistry";

defineProps<{
  guide: Partial<Record<Platform, boolean>>;
}>();

const emit = defineEmits<{
  choose: [platform: Platform];
  cancel: [];
}>();
</script>

<template>
  <div class="recrawl-guide" data-testid="continue-platform-guide" role="dialog" aria-label="选择继续筛选平台">
    <p class="recrawl-guide-title">选择要继续 AI 筛选的平台</p>
    <div class="recrawl-guide-actions">
      <button
        v-for="platform in PLATFORMS"
        :key="platform"
        type="button"
        class="button secondary small"
        :data-testid="`continue-choose-${platform}`"
        :disabled="!guide[platform]"
        @click="emit('choose', platform)"
      >继续 {{ platformLabel(platform) }}</button>
      <button type="button" class="button danger small" data-testid="continue-guide-cancel" @click="emit('cancel')">取消</button>
    </div>
  </div>
</template>
