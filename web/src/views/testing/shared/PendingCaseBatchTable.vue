<template>
  <n-data-table
    :columns="batchColumns"
    :data="batches"
    :row-key="batchRowKey"
    :bordered="false"
    :pagination="false"
    :expanded-row-keys="expandedRowKeys"
    @update:expanded-row-keys="onExpandedRowKeysUpdate"
  />
</template>

<script setup>
import { computed, h, reactive, ref, watch } from 'vue'
import { NButton, NDataTable, NPopconfirm, NSpace, NTag, NText } from 'naive-ui'
import { formatDateTime } from '@/utils'
import { caseTypeLabel } from '../api-test/shared/domain'
import { caseTypeOptions } from './domain'

const props = defineProps({
  batches: { type: Array, default: () => [] },
  /** requirement | api */
  mode: { type: String, default: 'requirement' },
})

const emit = defineEmits(['adopt', 'discard'])

const expandedRowKeys = ref([])
const checkedMap = reactive({})

function batchRowKey(row) {
  return row?.id || row?.batchId || ''
}

function onExpandedRowKeysUpdate(keys) {
  expandedRowKeys.value = Array.isArray(keys) ? [...keys] : []
}

function toggleBatchExpand(batch) {
  const key = batchRowKey(batch)
  if (!key) return
  const set = new Set(expandedRowKeys.value)
  if (set.has(key)) set.delete(key)
  else set.add(key)
  expandedRowKeys.value = [...set]
}

const typeLabelMap = computed(() => {
  if (props.mode === 'api') return caseTypeLabel
  return Object.fromEntries(caseTypeOptions.map((item) => [item.value, item.label]))
})

watch(
  () => props.batches,
  (list) => {
    const ids = (list || []).map((item) => batchRowKey(item)).filter(Boolean)
    expandedRowKeys.value = expandedRowKeys.value.filter((key) => ids.includes(key))
    ;(list || []).forEach((batch) => {
      const batchKey = batchRowKey(batch)
      if (!batchKey) return
      if (!checkedMap[batchKey]) {
        checkedMap[batchKey] = (batch.cases || []).map((item, index) => caseRowKey(item, index))
      }
    })
    Object.keys(checkedMap).forEach((id) => {
      if (!ids.includes(id)) delete checkedMap[id]
    })
  },
  { immediate: true },
)

function caseRowKey(item, index = 0) {
  return item.id || item._key || `${index}`
}

function getSelectedCases(batch) {
  const batchKey = batchRowKey(batch)
  const keys = new Set(checkedMap[batchKey] || [])
  return (batch.cases || []).filter((item, index) => keys.has(caseRowKey(item, index)))
}

function toggleBatchAll(batch, checked) {
  const batchKey = batchRowKey(batch)
  checkedMap[batchKey] = checked ? (batch.cases || []).map((item, index) => caseRowKey(item, index)) : []
}

function normalizeCoverageTags(row = {}) {
  const tags = row.coverageTags || row.expected?.meta?.coverageTags || []
  if (Array.isArray(tags)) return tags.map((item) => String(item)).filter(Boolean)
  if (typeof tags === 'string') return tags.split(',').map((item) => item.trim()).filter(Boolean)
  return []
}

function renderCoverageTags(row) {
  const tags = normalizeCoverageTags(row)
  if (!tags.length) return '-'
  const visible = tags.slice(0, 3)
  return h(NSpace, { size: 4, wrap: false }, () => [
    ...visible.map((tag) => h(NTag, { size: 'small', round: true }, () => tag)),
    tags.length > visible.length ? h(NText, { depth: 3 }, () => `+${tags.length - visible.length}`) : null,
  ])
}

function renderCaseTable(batch) {
  const columns =
    props.mode === 'api'
      ? [
          { type: 'selection' },
          { title: '用例名称', key: 'caseName', minWidth: 200, ellipsis: { tooltip: true } },
          { title: '测试点', key: 'testPoint', minWidth: 160, ellipsis: { tooltip: true } },
          {
            title: '覆盖',
            key: 'coverageTags',
            minWidth: 150,
            render: (row) => renderCoverageTags(row),
          },
          {
            title: '类型',
            key: 'caseType',
            width: 100,
            render: (row) => h(NTag, { size: 'small' }, () => typeLabelMap.value[row.caseType] || row.caseType || '-'),
          },
          { title: '优先级', key: 'priority', width: 80 },
          { title: '描述', key: 'description', minWidth: 180, ellipsis: { tooltip: true } },
        ]
      : [
          { type: 'selection' },
          { title: '用例标题', key: 'title', minWidth: 200, ellipsis: { tooltip: true } },
          { title: '测试点', key: 'testPoint', minWidth: 160, ellipsis: { tooltip: true } },
          {
            title: '覆盖',
            key: 'coverageTags',
            minWidth: 150,
            render: (row) => renderCoverageTags(row),
          },
          {
            title: '类型',
            key: 'type',
            width: 120,
            render: (row) => h(NTag, { size: 'small' }, () => typeLabelMap.value[row.type] || row.type || '-'),
          },
          { title: '前置条件', key: 'precondition', minWidth: 160, ellipsis: { tooltip: true } },
          { title: '测试步骤', key: 'steps', minWidth: 180, ellipsis: { tooltip: true } },
          { title: '预期结果', key: 'expectedResult', minWidth: 160, ellipsis: { tooltip: true } },
        ]

  return h('div', { class: 'pending-expand-panel' }, [
    h(
      NSpace,
      { align: 'center', justify: 'space-between', class: 'pending-expand-toolbar', wrap: true },
      {
        default: () => [
          h(NSpace, { size: 8, align: 'center' }, () => [
            h(NText, { depth: 3 }, () => `已选 ${(checkedMap[batchRowKey(batch)] || []).length} / ${batch.cases?.length || 0} 条`),
            h(NButton, { size: 'tiny', quaternary: true, onClick: () => toggleBatchAll(batch, true) }, () => '全选'),
            h(NButton, { size: 'tiny', quaternary: true, onClick: () => toggleBatchAll(batch, false) }, () => '清空'),
          ]),
          h(NSpace, { size: 8 }, () => [
            h(
              NButton,
              {
                size: 'small',
                type: 'primary',
                disabled: !(checkedMap[batchRowKey(batch)] || []).length,
                onClick: () => emitAdopt(batch, false),
              },
              () => `采纳选中 (${(checkedMap[batchRowKey(batch)] || []).length})`,
            ),
            h(NButton, { size: 'small', secondary: true, onClick: () => emitAdopt(batch, true) }, () => '采纳全部'),
          ]),
        ],
      },
    ),
    h(NDataTable, {
      size: 'small',
      bordered: false,
      columns,
      data: batch.cases || [],
      rowKey: (row, index) => caseRowKey(row, index),
      checkedRowKeys: checkedMap[batchRowKey(batch)] || [],
      'onUpdate:checkedRowKeys': (keys) => {
        checkedMap[batchRowKey(batch)] = keys
      },
    }),
  ])
}

function emitAdopt(batch, adoptAll) {
  const selected = adoptAll ? [...(batch.cases || [])] : getSelectedCases(batch)
  if (!selected.length) {
    window.$message?.warning('请先勾选要采纳的用例')
    return
  }
  emit('adopt', { batch, cases: selected, adoptAll })
}

const batchColumns = computed(() => [
  { type: 'expand', renderExpand: (row) => renderCaseTable(row) },
  {
    title: props.mode === 'api' ? '来源接口' : '来源需求',
    key: 'sourceTitle',
    minWidth: 220,
    render(row) {
      const title = row.sourceTitle || row.apiName || row.sourceId || row.apiId || '-'
      return h(
        'span',
        {
          class: 'pending-batch-title',
          onClick: (e) => {
            e.stopPropagation()
            toggleBatchExpand(row)
          },
        },
        title,
      )
    },
  },
  {
    title: '用例数量',
    key: 'caseCount',
    width: 110,
    render(row) {
      return h(NTag, { size: 'small', type: 'info' }, () => `${row.caseCount || row.cases?.length || 0} 条`)
    },
  },
  { title: '生成时间', key: 'createdAt', width: 180, render: (row) => formatDateTime(row.createdAt) },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render(row) {
      return h(
        NPopconfirm,
        { onPositiveClick: () => emit('discard', batchRowKey(row)) },
        {
          trigger: () => h(NButton, { size: 'small' }, () => '忽略'),
          default: () => '确定忽略该批 AI 生成结果？',
        },
      )
    },
  },
])
</script>

<style scoped>
:deep(.pending-expand-panel) {
  padding: 8px 4px 12px;
}

:deep(.pending-expand-toolbar) {
  margin-bottom: 8px;
}

:deep(.pending-batch-title) {
  cursor: pointer;
  color: var(--primary-color);
}

:deep(.pending-batch-title:hover) {
  text-decoration: underline;
}
</style>
