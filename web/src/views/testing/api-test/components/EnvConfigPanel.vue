<template>
  <n-space vertical :size="16">
    <n-form-item label="环境名称" label-placement="left" :show-feedback="false">
      <n-input v-model:value="model.name" placeholder="如：测试环境、正式环境" />
    </n-form-item>

    <n-form-item label="前置 URL" label-placement="left" :show-feedback="false">
      <n-input
        v-model:value="model.baseUrl"
        placeholder="http:// 或 https:// 起始的前置 URL，如 https://api.example.com"
      />
    </n-form-item>

    <n-form-item label="备注" label-placement="left" :show-feedback="false">
      <n-input
        v-model:value="model.description"
        type="textarea"
        placeholder="环境说明、账号提示、使用场景等"
        :autosize="{ minRows: 2, maxRows: 5 }"
      />
    </n-form-item>

    <div>
      <n-text strong>环境变量</n-text>
      <n-data-table
        class="env-table mt-8"
        :columns="variableColumns"
        :data="model.variableRows"
        :bordered="false"
        :row-key="(row) => row._key"
      />
      <n-button class="mt-8" dashed block @click="addVariable">添加变量</n-button>
    </div>
  </n-space>
</template>

<script setup>
import { h, reactive, watch } from 'vue'
import { NButton, NInput } from 'naive-ui'
import { createRowKey } from '../shared/env-config'

const props = defineProps({
  env: { type: Object, default: () => ({}) },
})

const model = reactive({
  name: '',
  baseUrl: '',
  description: '',
  variableRows: [],
})

watch(
  () => props.env,
  (env) => {
    model.name = env?.name || ''
    model.baseUrl = env?.baseUrl || ''
    model.description = env?.description || ''
    model.variableRows = (env?.variableRows || []).map((row) => ({ ...row }))
  },
  { immediate: true, deep: true },
)

function addVariable() {
  model.variableRows.push({
    _key: createRowKey('var'),
    name: '',
    value: '',
  })
}

function removeVariable(key) {
  const idx = model.variableRows.findIndex((r) => r._key === key)
  if (idx >= 0) model.variableRows.splice(idx, 1)
}

const variableColumns = [
  {
    title: '变量名',
    key: 'name',
    width: 160,
    render: (row) =>
      h(NInput, {
        value: row.name,
        placeholder: 'token',
        size: 'small',
        onUpdateValue: (v) => {
          row.name = v
        },
      }),
  },
  {
    title: '变量值',
    key: 'value',
    render: (row) =>
      h(NInput, {
        value: row.value,
        type: 'textarea',
        placeholder: '变量值',
        autosize: { minRows: 1, maxRows: 4 },
        size: 'small',
        onUpdateValue: (v) => {
          row.value = v
        },
      }),
  },
  {
    title: '',
    key: 'actions',
    width: 72,
    render: (row) =>
      h(
        NButton,
        { size: 'small', type: 'error', quaternary: true, onClick: () => removeVariable(row._key) },
        () => '删除',
      ),
  },
]

function getPayload() {
  return {
    name: model.name,
    baseUrl: model.baseUrl,
    description: model.description,
    variableRows: model.variableRows.map(({ _key, ...r }) => ({ ...r })),
  }
}

defineExpose({ getPayload })
</script>

<style scoped>
.env-table :deep(.n-data-table-th) {
  font-weight: 500;
}
.mt-8 {
  margin-top: 8px;
}
</style>
