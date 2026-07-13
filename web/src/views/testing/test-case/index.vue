<template>
  <component :is="embedded ? 'div' : 'AppPage'">
    <PendingAdoptCasesLayout
      class="testing-page"
      :batches="pendingBatches"
      mode="requirement"
      @adopt="handlePendingAdopt"
      @discard="discardPendingBatch"
    >
      <template #toolbar>
        <n-space class="testing-filters" align="center" wrap>
          <n-input
            v-model:value="filters.keyword"
            clearable
            placeholder="请输入用例名称"
            style="width: 260px"
          />
          <n-select
            v-model:value="filters.requirementId"
            clearable
            filterable
            placeholder="按需求筛选"
            :options="requirementOptions"
            style="width: 220px"
          />
          <n-button type="primary" @click="loadCases">查询</n-button>
          <n-popconfirm @positive-click="removeSelectedCases">
            <template #trigger>
              <n-button type="error" :disabled="!checkedRowKeys.length">删除</n-button>
            </template>
            确定删除选中的用例？
          </n-popconfirm>
        </n-space>
        <n-space class="toolbar-actions" align="center">
          <n-button type="info" :disabled="!tableData.length" @click="exportJSON">导出JSON</n-button>
          <n-button :disabled="!tableData.length" @click="exportExcelPlaceholder">导出Excel(占位)</n-button>
        </n-space>
      </template>

      <n-data-table
        class="testing-table"
        :columns="columns"
        :data="tableViewData"
        :bordered="false"
        :scroll-x="1840"
        :pagination="pagination"
        :row-key="(row) => row.id"
        :checked-row-keys="checkedRowKeys"
        @update:checked-row-keys="(keys) => (checkedRowKeys = keys)"
      />
    </PendingAdoptCasesLayout>
  </component>

  <n-modal v-model:show="editVisible" preset="dialog" title="编辑用例" style="width: 760px">
    <n-form ref="editFormRef" :model="editModel" :rules="editRules" label-placement="left" :label-width="90">
      <n-form-item label="用例标题" path="title">
        <n-input v-model:value="editModel.title" />
      </n-form-item>
      <n-grid :cols="2" :x-gap="12">
        <n-form-item-gi label="需求ID">
          <n-select
            v-model:value="editModel.requirementId"
            filterable
            :options="requirementOptions"
          />
        </n-form-item-gi>
        <n-form-item-gi label="用例类型">
          <n-select
            v-model:value="editModel.type"
            :options="caseTypeOptions"
          />
        </n-form-item-gi>
      </n-grid>
      <n-form-item label="用例等级">
        <n-select
          v-model:value="editModel.caseLevel"
          clearable
          placeholder="请选择用例等级"
          :options="caseLevelOptions"
        />
      </n-form-item>
      <n-form-item label="测试结果">
        <n-select
          v-model:value="editModel.testResult"
          clearable
          placeholder="请选择测试结果"
          :options="testResultOptions"
        />
      </n-form-item>
      <n-form-item label="前置条件">
        <n-input v-model:value="editModel.precondition" type="textarea" :autosize="{ minRows: 2, maxRows: 6 }" />
      </n-form-item>
      <n-form-item label="执行步骤">
        <n-input v-model:value="editModel.steps" type="textarea" :autosize="{ minRows: 3, maxRows: 10 }" />
      </n-form-item>
      <n-form-item label="预期结果">
        <n-input
          v-model:value="editModel.expectedResult"
          type="textarea"
          :autosize="{ minRows: 3, maxRows: 10 }"
        />
      </n-form-item>
    </n-form>
    <template #action>
      <n-space>
        <n-button @click="editVisible = false">取消</n-button>
        <n-button type="primary" @click="saveCase">保存</n-button>
      </n-space>
    </template>
  </n-modal>

  <n-drawer v-model:show="detailVisible" width="520">
    <n-drawer-content title="用例详情">
      <n-space vertical>
        <n-descriptions bordered :column="1">
          <n-descriptions-item label="用例ID">{{ activeCase?.id }}</n-descriptions-item>
          <n-descriptions-item label="标题">{{ activeCase?.title }}</n-descriptions-item>
          <n-descriptions-item label="需求ID">{{ activeCase?.requirementId }}</n-descriptions-item>
          <n-descriptions-item label="类型">{{ caseTypeLabelMap[activeCase?.type] || '-' }}</n-descriptions-item>
          <n-descriptions-item label="前置条件">{{ activeCase?.precondition }}</n-descriptions-item>
          <n-descriptions-item label="步骤">{{ activeCase?.steps }}</n-descriptions-item>
          <n-descriptions-item label="预期">{{ activeCase?.expectedResult }}</n-descriptions-item>
        </n-descriptions>
      </n-space>
    </n-drawer-content>
  </n-drawer>
</template>

<script setup>
import { computed, h, onMounted, reactive, ref } from 'vue'
import { NButton, NPopconfirm, NSpace, NTag } from 'naive-ui'
import api from '@/api'
import PendingAdoptCasesLayout from '../shared/PendingAdoptCasesLayout.vue'
import { caseTypeOptions } from '../shared/domain'

defineProps({
  embedded: {
    type: Boolean,
    default: false,
  },
})

const checkedRowKeys = ref([])
const tableData = ref([])
const requirements = ref([])
const pendingBatches = ref([])
const currentPage = ref(1)

const editVisible = ref(false)
const detailVisible = ref(false)
const activeCase = ref(null)
const editFormRef = ref(null)

const filters = reactive({
  keyword: '',
  requirementId: null,
})

const editModel = reactive({
  id: '',
  title: '',
  requirementId: null,
  type: 'functional',
  caseLevel: null,
  testResult: null,
  precondition: '',
  steps: '',
  expectedResult: '',
})

const editRules = {
  title: { required: true, message: '请输入用例标题', trigger: ['input', 'blur'] },
}

const requirementOptions = computed(() =>
  requirements.value.map((item) => ({
    label: `${item.title}（${item.id}）`,
    value: item.id,
  }))
)

const requirementMap = computed(() => {
  const map = {}
  requirements.value.forEach((item) => {
    map[item.id] = item
  })
  return map
})

const caseTypeLabelMap = caseTypeOptions.reduce((acc, item) => {
  acc[item.value] = item.label
  return acc
}, {})

const testResultOptions = [
  { label: '通过', value: 'passed' },
  { label: '不通过', value: 'failed' },
]

const testResultLabelMap = {
  passed: '通过',
  failed: '不通过',
}

const caseLevelOptions = [
  { label: 'P0', value: 'P0' },
  { label: 'P1', value: 'P1' },
  { label: 'P2', value: 'P2' },
  { label: 'P3', value: 'P3' },
]

const tableViewData = computed(() =>
  tableData.value.map((row) => {
    const requirement = requirementMap.value[row.requirementId] || {}
    return {
      ...row,
      projectName: requirement.title || '-',
      module: requirement.module || '-',
      caseNo: row.id,
      caseName: row.title,
      caseLevel: row.caseLevel || row.priority || inferCaseLevel(row),
      testResult: testResultLabelMap[row.testResult] || '-',
    }
  })
)

const columns = [
  { type: 'selection' },
  { title: '项目名称', key: 'projectName', minWidth: 180 },
  { title: '模块', key: 'module', width: 120 },
  { title: '用例编号', key: 'caseNo', width: 180 },
  { title: '用例名称', key: 'caseName', minWidth: 220 },
  { title: '前置条件', key: 'precondition', minWidth: 180 },
  { title: '测试步骤', key: 'steps', minWidth: 220 },
  { title: '预期结果', key: 'expectedResult', minWidth: 220 },
  {
    title: '用例等级',
    key: 'caseLevel',
    width: 100,
    render(row) {
      return row.caseLevel || '-'
    },
  },
  { title: '测试结果', key: 'testResult', width: 100 },
  {
    title: '操作',
    key: 'actions',
    width: 260,
    render(row) {
      return h(NSpace, { size: 8 }, () => [
        h(
          NButton,
          { size: 'small', tertiary: true, type: 'info', onClick: () => openDetail(row) },
          { default: () => '详情' }
        ),
        h(
          NButton,
          { size: 'small', tertiary: true, type: 'primary', onClick: () => openEdit(row) },
          { default: () => '编辑' }
        ),
        h(
          NPopconfirm,
          { onPositiveClick: () => removeCase(row.id) },
          {
            trigger: () =>
              h(NButton, { size: 'small', tertiary: true, type: 'error' }, { default: () => '删除' }),
            default: () => '确定删除该用例？',
          }
        ),
      ])
    },
  },
]

const pagination = computed(() => ({
  page: currentPage.value,
  pageSize: 10,
  itemCount: tableViewData.value.length,
  showSizePicker: false,
  onUpdatePage: (page) => {
    currentPage.value = page
  },
}))

onMounted(() => {
  loadAll()
})

async function loadAll() {
  const [caseRes, reqRes, pendingRes] = await Promise.all([
    api.getTestingCases(filters),
    api.getTestingRequirements(),
    api.getTestingPendingCaseBatches(),
  ])
  tableData.value = caseRes.data || []
  requirements.value = reqRes.data || []
  pendingBatches.value = pendingRes.data || []
  currentPage.value = 1
}

async function loadCases() {
  const [{ data }, pendingRes] = await Promise.all([
    api.getTestingCases(filters),
    api.getTestingPendingCaseBatches(),
  ])
  tableData.value = data || []
  pendingBatches.value = pendingRes.data || []
  currentPage.value = 1
}

async function handlePendingAdopt({ batch, cases }) {
  await api.adoptTestingGeneratedCases({
    requirementId: batch.sourceId || batch.requirementId,
    cases,
    dedup: true,
  })
  window.$message?.success(`已采纳 ${cases.length} 条用例`)
  await loadCases()
}

async function discardPendingBatch(id) {
  await api.removeTestingPendingCaseBatch(id)
  window.$message?.success('已忽略该批生成结果')
  await loadCases()
}

function openEdit(row) {
  Object.assign(editModel, row)
  editVisible.value = true
}

async function saveCase() {
  await editFormRef.value?.validate()
  await api.updateTestingCase({ ...editModel })
  editVisible.value = false
  window.$message?.success('用例已更新')
  await loadCases()
}

async function openDetail(row) {
  activeCase.value = row
  detailVisible.value = true
}

async function removeCase(id) {
  await api.deleteTestingCase(id)
  window.$message?.success('删除成功')
  await loadCases()
}

async function removeSelectedCases() {
  if (!checkedRowKeys.value.length) return
  const ids = [...checkedRowKeys.value]
  for (const id of ids) {
    await api.deleteTestingCase(id)
  }
  checkedRowKeys.value = []
  window.$message?.success(`已删除 ${ids.length} 条用例`)
  await loadCases()
}

function exportJSON() {
  const blob = new Blob([JSON.stringify(tableData.value, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `test-cases-${Date.now()}.json`
  link.click()
  window.URL.revokeObjectURL(url)
}

function exportExcelPlaceholder() {
  window.$message?.info('Excel 导出将在后端接口接入后启用')
}

function inferCaseLevel(row) {
  if (row?.qualityScore >= 90) return 'P0'
  if (row?.qualityScore >= 75) return 'P1'
  return 'P2'
}
</script>

<style scoped>
.testing-page {
  width: 100%;
  max-width: none;
  box-sizing: border-box;
}

.testing-filters {
  flex: 1;
  min-width: 0;
  flex-wrap: wrap;
}

.toolbar-actions {
  flex: 0 0 auto;
}

.testing-table {
  width: 100%;
}
</style>
