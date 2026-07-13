<template>
  <n-space vertical :size="12" class="pending-adopt-layout">
    <n-card
      v-if="batches.length"
      title="AI 待采纳用例库"
      rounded-10
      :bordered="false"
      class="pending-adopt-card"
    >
      <PendingCaseBatchTable
        :batches="batches"
        :mode="mode"
        @adopt="$emit('adopt', $event)"
        @discard="$emit('discard', $event)"
      />
    </n-card>

    <n-card :title="adoptedTitle" rounded-10 :bordered="false" class="pending-adopt-card">
      <n-space
        v-if="$slots.toolbar"
        justify="space-between"
        align="center"
        wrap
        class="pending-adopt-toolbar"
        mb-12
      >
        <slot name="toolbar" />
      </n-space>
      <slot />
    </n-card>
  </n-space>
</template>

<script setup>
import PendingCaseBatchTable from './PendingCaseBatchTable.vue'

defineProps({
  /** 待采纳批次列表 */
  batches: { type: Array, default: () => [] },
  /** requirement | api */
  mode: {
    type: String,
    default: 'requirement',
    validator: (v) => ['requirement', 'api'].includes(v),
  },
  adoptedTitle: { type: String, default: '已选用例库列表' },
})

defineEmits(['adopt', 'discard'])
</script>

<style scoped>
.pending-adopt-layout {
  width: 100%;
}

.pending-adopt-card {
  width: 100%;
}

.pending-adopt-toolbar {
  width: 100%;
  gap: 12px;
}

@media (max-width: 900px) {
  .pending-adopt-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
