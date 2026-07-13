<template>
  <AppPage>
    <n-tabs v-model:value="functionalTab" type="line" animated class="testing-page">
      <n-tab-pane name="requirements" tab="需求管理">
        <n-card title="需求列表" rounded-10 class="testing-card">
          <n-space justify="space-between" align="center" class="testing-toolbar">
            <n-space class="testing-filters">
              <n-input
                v-model:value="filters.keyword"
                clearable
                placeholder="请输入需求标题/模块/内容关键字"
                style="width: 300px"
              />
              <n-select
                v-model:value="filters.status"
                clearable
                placeholder="请选择状态"
                :options="requirementStatusOptions"
                style="width: 180px"
              />
              <n-button type="primary" @click="loadRequirements">查询</n-button>
            </n-space>
            <n-button type="primary" class="toolbar-action" @click="openCreate">新增需求</n-button>
          </n-space>
          <n-data-table
            class="testing-table mt-12"
            :columns="columns"
            :data="tableData"
            :bordered="false"
            :scroll-x="1180"
          />
        </n-card>
      </n-tab-pane>

      <n-tab-pane name="generate" tab="AI 生成用例">
        <AIGenerateWorkbench :initial-requirement-id="aiRequirementId" mode="page" @generated="handleGeneratedCases" />
      </n-tab-pane>

      <n-tab-pane name="cases" tab="待采纳 / 已选用例库">
        <TestCasePanel embedded />
      </n-tab-pane>
    </n-tabs>
  </AppPage>

  <n-modal v-model:show="modalVisible" preset="card" :title="modalTitle" style="width: 920px">
    <n-form label-placement="left" :label-width="90">
      <n-form-item label="需求标题">
        <n-input v-model:value="editor.title" placeholder="请输入需求标题" />
      </n-form-item>
      <n-form-item label="所属模块">
        <n-input v-model:value="editor.module" placeholder="请输入所属模块" />
      </n-form-item>

      <n-form-item label="输入方式">
        <n-radio-group v-model:value="editor.sourceType">
          <n-space>
            <n-radio value="text">文本输入</n-radio>
            <n-radio value="upload">上传文档</n-radio>
          </n-space>
        </n-radio-group>
      </n-form-item>

      <n-form-item label="需求内容">
        <n-input
          v-if="editor.sourceType === 'text'"
          v-model:value="editor.content"
          type="textarea"
          :autosize="{ minRows: 6, maxRows: 12 }"
          placeholder="请输入需求内容"
        />
        <n-space v-else vertical style="width: 100%">
          <n-upload
            :file-list="uploadFileList"
            :default-upload="false"
            :max="1"
            accept=".txt,.md"
            @update:file-list="handleUploadChange"
          >
            <n-button>选择文档（txt / md）</n-button>
          </n-upload>
          <n-input
            v-model:value="editor.content"
            type="textarea"
            :autosize="{ minRows: 5, maxRows: 10 }"
            placeholder="上传后会自动回填到这里，可继续编辑"
          />
        </n-space>
      </n-form-item>
    </n-form>

    <template #action>
      <n-space>
        <n-button @click="handleCloseModal">取消</n-button>
        <n-button type="primary" @click="saveRequirement">
          {{ editor.id ? '更新需求' : '保存需求' }}
        </n-button>
      </n-space>
    </template>
  </n-modal>

  <n-drawer v-model:show="drawerVisible" width="520">
    <n-drawer-content title="需求详情">
      <n-descriptions bordered label-placement="left" :column="1">
        <n-descriptions-item label="需求ID">{{ currentRequirement?.id }}</n-descriptions-item>
        <n-descriptions-item label="需求标题">{{ currentRequirement?.title }}</n-descriptions-item>
        <n-descriptions-item label="模块">{{ currentRequirement?.module }}</n-descriptions-item>
        <n-descriptions-item label="状态">
          <n-tag size="small">{{ statusLabelMap[currentRequirement?.status] || '-' }}</n-tag>
        </n-descriptions-item>
        <n-descriptions-item label="功能点">{{ currentRequirement?.functionPoints || '-' }}</n-descriptions-item>
        <n-descriptions-item label="业务规则">{{ currentRequirement?.businessRules || '-' }}</n-descriptions-item>
        <n-descriptions-item label="风险点">{{ currentRequirement?.riskPoints || '-' }}</n-descriptions-item>
        <n-descriptions-item label="需求内容">{{ currentRequirement?.content || '-' }}</n-descriptions-item>
      </n-descriptions>
    </n-drawer-content>
  </n-drawer>
</template>

<script setup>
import { computed, h, onMounted, reactive, ref } from 'vue'
import { NButton, NPopconfirm, NSpace, NTag } from 'naive-ui'
import api from '@/api'
import { formatDateTime } from '@/utils'
import AIGenerateWorkbench from '../shared/AIGenerateWorkbench.vue'
import TestCasePanel from '../test-case/index.vue'
import { requirementStatusOptions, REQUIREMENT_STATUS } from '../shared/domain'

const modalVisible = ref(false)
const aiRequirementId = ref('')
const functionalTab = ref('requirements')
const tableData = ref([])
const drawerVisible = ref(false)
const currentRequirement = ref(null)
const uploadFileList = ref([])

const filters = reactive({
  keyword: '',
  status: null,
})

const editor = reactive({
  id: '',
  title: '',
  module: '',
  sourceType: 'text',
  content: '',
  functionPoints: '',
  businessRules: '',
  riskPoints: '',
  status: REQUIREMENT_STATUS.DRAFT,
})

const modalTitle = computed(() => (editor.id ? '编辑需求' : '新增需求'))

const statusLabelMap = {
  [REQUIREMENT_STATUS.DRAFT]: '草稿',
  [REQUIREMENT_STATUS.PARSED]: '已解析',
  [REQUIREMENT_STATUS.GENERATED]: '已生成',
  [REQUIREMENT_STATUS.REVIEWED]: '已评审',
}

const statusTypeMap = {
  [REQUIREMENT_STATUS.DRAFT]: 'default',
  [REQUIREMENT_STATUS.PARSED]: 'info',
  [REQUIREMENT_STATUS.GENERATED]: 'warning',
  [REQUIREMENT_STATUS.REVIEWED]: 'success',
}

const columns = [
  { title: '需求ID', key: 'id', width: 180 },
  { title: '需求标题', key: 'title', minWidth: 240 },
  { title: '所属模块', key: 'module', width: 120 },
  {
    title: '状态',
    key: 'status',
    width: 120,
    render(row) {
      return h(
        NTag,
        { type: statusTypeMap[row.status] || 'default', size: 'small' },
        { default: () => statusLabelMap[row.status] || '-' },
      )
    },
  },
  { title: '更新时间', key: 'updatedAt', width: 180, render: (row) => formatDateTime(row.updatedAt) },
  {
    title: '操作',
    key: 'actions',
    width: 340,
    fixed: 'right',
    render(row) {
      return h(NSpace, { size: 8 }, () => [
        h(NButton, { size: 'small', tertiary: true, type: 'info', onClick: () => openDetail(row) }, { default: () => '详情' }),
        h(NButton, { size: 'small', tertiary: true, type: 'primary', onClick: () => openEdit(row) }, { default: () => '编辑' }),
        h(
          NButton,
          { size: 'small', tertiary: true, type: 'primary', onClick: () => openGenerateCase(row) },
          { default: () => '生成用例' },
        ),
        h(
          NPopconfirm,
          { onPositiveClick: () => handleDelete(row.id) },
          {
            trigger: () => h(NButton, { size: 'small', tertiary: true, type: 'error' }, { default: () => '删除' }),
            default: () => '确定删除该需求？',
          },
        ),
      ])
    },
  },
]

onMounted(loadRequirements)

async function loadRequirements() {
  const { data } = await api.getTestingRequirements(filters)
  tableData.value = data || []
}

function openCreate() {
  resetEditor()
  modalVisible.value = true
}

function openEdit(row) {
  Object.assign(editor, {
    id: row.id,
    title: row.title,
    module: row.module,
    sourceType: row.sourceType || 'text',
    content: row.content || '',
    functionPoints: row.functionPoints || '',
    businessRules: row.businessRules || '',
    riskPoints: row.riskPoints || '',
    status: row.status || REQUIREMENT_STATUS.DRAFT,
  })
  modalVisible.value = true
}

async function saveRequirement() {
  if (!editor.title.trim() || !editor.module.trim() || !editor.content.trim()) {
    window.$message?.warning('需求标题、所属模块、需求内容不能为空')
    return
  }

  const payload = {
    title: editor.title,
    module: editor.module,
    sourceType: editor.sourceType,
    content: editor.content,
    functionPoints: editor.functionPoints,
    businessRules: editor.businessRules,
    riskPoints: editor.riskPoints,
    status: editor.status,
  }

  if (editor.id) {
    await api.updateTestingRequirement({ id: editor.id, ...payload })
    window.$message?.success('需求更新成功')
  } else {
    await api.createTestingRequirement(payload)
    window.$message?.success('需求创建成功')
  }
  modalVisible.value = false
  resetEditor()
  await loadRequirements()
}

function resetEditor() {
  Object.assign(editor, {
    id: '',
    title: '',
    module: '',
    sourceType: 'text',
    content: '',
    functionPoints: '',
    businessRules: '',
    riskPoints: '',
    status: REQUIREMENT_STATUS.DRAFT,
  })
  uploadFileList.value = []
}

function handleCloseModal() {
  modalVisible.value = false
  resetEditor()
}

function openDetail(row) {
  currentRequirement.value = row
  drawerVisible.value = true
}

async function handleDelete(id) {
  await api.deleteTestingRequirement(id)
  window.$message?.success('需求已删除')
  await loadRequirements()
}

async function openGenerateCase(row) {
  aiRequirementId.value = row.id
  await api.setTestingSelectedRequirementId(row.id)
  await api.markTestingRequirementStatus(row.id, REQUIREMENT_STATUS.PARSED)
  functionalTab.value = 'generate'
  window.$message?.success('已切换到 AI 生成用例')
  await loadRequirements()
}

function handleGeneratedCases(payload = {}) {
  if (payload.openPool) {
    functionalTab.value = 'cases'
  }
}

function handleUploadChange(fileList) {
  uploadFileList.value = fileList
  const last = fileList[fileList.length - 1]
  const rawFile = last?.file
  if (!rawFile) return
  const reader = new FileReader()
  reader.onload = () => {
    editor.content = typeof reader.result === 'string' ? reader.result : ''
    window.$message?.success('文档内容已加载，可继续编辑')
  }
  reader.readAsText(rawFile)
}
</script>

<style scoped>
.testing-page {
  width: 100%;
  max-width: none;
  box-sizing: border-box;
}

.testing-card {
  min-height: 320px;
}

.testing-toolbar {
  gap: 12px;
}

.testing-filters {
  flex: 1;
  min-width: 0;
  flex-wrap: wrap;
}

.toolbar-action {
  flex: 0 0 auto;
}

.testing-table {
  width: 100%;
}

@media (max-width: 900px) {
  .testing-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
