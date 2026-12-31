<script setup lang="ts">
import { computed, ref } from "vue";
import PlatformSegmentBar from "./PlatformSegmentBar.vue";
import ParallelPlatformPicker from "./ParallelPlatformPicker.vue";
import type { Platform } from "../platformRegistry";

const props = defineProps<{
  parallelMode: boolean;
  viewPlatform: Platform;
  platformLocked: boolean;
  platformLockReason: string;
  schemaPlatform: string;
  cityPlatform: string;
  flowStatusNotice: string;
  showPicker: boolean;
  selected: Platform[];
  flowTracks: Array<{ platform?: string }>;
  hasUnfinishedRound: boolean;
  unavailable: Platform[];
}>();

const emit = defineEmits<{
  select: [platform: "all" | Platform];
  toggle: [platform: Platform];
  "select-all": [];
}>();

const pickerOpen = ref(false);
const activePlatforms = computed<Platform[]>(() =>
  (props.flowTracks || []).map((track) => track.platform as Platform));
const selectionLocked = computed(() =>
  Boolean(activePlatforms.value.length) && props.hasUnfinishedRound);
const effectiveSelected = computed(() =>
  selectionLocked.value ? activePlatforms.value : props.selected);
const valid = computed(() => effectiveSelected.value.length >= 2);
</script>

<template>
  <div class="discovery-topbar">
    <PlatformSegmentBar
      :parallel-mode="parallelMode"
      :view-platform="viewPlatform"
      :platform-locked="platformLocked"
      :platform-lock-reason="platformLockReason"
      :schema-platform="schemaPlatform"
      :city-platform="cityPlatform"
      :selected-count="effectiveSelected.length"
      :show-picker="showPicker"
      @select="emit('select', $event)"
      @open-picker="pickerOpen = true"
    />
    <p v-if="flowStatusNotice" class="mode-warning-inline" data-testid="parallel-flow-error" role="alert" aria-live="polite">
      {{ flowStatusNotice }}
    </p>
    <ParallelPlatformPicker
      :open="pickerOpen"
      :selected="effectiveSelected"
      :unavailable="unavailable"
      :locked="selectionLocked"
      :valid="valid"
      @toggle="emit('toggle', $event)"
      @select-all="emit('select-all')"
      @close="pickerOpen = false"
    />
  </div>
</template>
