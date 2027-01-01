<script setup lang="ts">
import BaseDialog from "./BaseDialog.vue";
import { PLATFORMS, platformFullLabel, type Platform } from "../platformRegistry";

const props = defineProps<{
  open: boolean;
  selected: Platform[];
  unavailable?: Platform[];
  locked?: boolean;
  valid: boolean;
}>();

const emit = defineEmits<{
  toggle: [platform: Platform];
  "select-all": [];
  close: [];
}>();

function unavailableText(platform: Platform): boolean {
  return (props.unavailable || []).includes(platform);
}

// 不可用平台不能再加入本轮，但已选中的必须允许移除——否则选择器会把用户锁死：
// 保留它本轮启动不了，又不给取消勾选。
function optionDisabled(platform: Platform): boolean {
  if (props.locked) return true;
  return unavailableText(platform) && !props.selected.includes(platform);
}
</script>

<template>
  <BaseDialog :open="open" title="选择并行平台" size="xs" @close="emit('close')">
    <p class="platform-picker-hint">聚合模式至少选择 2 个平台。</p>
    <div class="chip-grid compact" data-testid="parallel-platform-options">
      <button
        v-for="platform in PLATFORMS"
        :key="platform"
        type="button"
        class="choice-chip"
        :class="{ selected: selected.includes(platform) }"
        :aria-pressed="selected.includes(platform)"
        :disabled="optionDisabled(platform)"
        :data-testid="`parallel-platform-option-${platform}`"
        @click="emit('toggle', platform)"
      >{{ platformFullLabel(platform) }}<span v-if="unavailableText(platform)">（暂不可用）</span></button>
    </div>
    <p
      v-if="!valid"
      class="mode-warning-inline"
      data-testid="parallel-platform-min-hint"
      role="alert"
    >至少保留 2 个平台</p>
    <div class="dialog-actions">
      <button
        type="button"
        class="button secondary small"
        data-testid="parallel-platform-select-all"
        :disabled="locked"
        @click="emit('select-all')"
      >全选</button>
      <button
        type="button"
        class="button primary small"
        data-testid="parallel-platform-confirm"
        :disabled="!valid"
        @click="emit('close')"
      >完成</button>
    </div>
  </BaseDialog>
</template>
