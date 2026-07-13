<template>
  <AppPage>
    <n-tabs v-model:value="activeTab" type="line" animated class="testing-page">
      <n-tab-pane name="apis" tab="接口管理">
        <n-card title="接口定义" rounded-10 :bordered="false">
          <n-space justify="space-between" align="center" mb-12 class="api-toolbar">
            <n-space>
              <n-input v-model:value="apiKeyword" clearable placeholder="搜索接口名称/路径" style="width: 260px" />
              <n-button type="primary" @click="loadApis">查询</n-button>
            </n-space>
            <n-space align="center">
              <n-button type="primary" @click="openImportModal">导入接口</n-button>
              <n-button secondary @click="openApiModal()">手动新增</n-button>
            </n-space>
          </n-space>
          <n-data-table :columns="apiColumns" :data="apis" :bordered="false" />
        </n-card>
      </n-tab-pane>

      <n-tab-pane name="generate" tab="AI 生成用例">
        <ApiAIGenerateWorkbench :initial-api-id="aiGenerateApiId" mode="page" @generated="handleApiCasesGenerated" />
      </n-tab-pane>

      <n-tab-pane name="cases" tab="待采纳 / 已选用例库">
        <PendingAdoptCasesLayout
          :batches="pendingApiBatches"
          mode="api"
          @adopt="handlePendingApiAdopt"
          @discard="discardPendingApiBatch"
        >
          <template #toolbar>
            <n-space class="testing-filters" align="center" wrap>
              <n-input
                v-model:value="caseKeyword"
                clearable
                placeholder="请输入用例名称"
                style="width: 260px"
              />
              <n-select
                v-model:value="selectedApiId"
                filterable
                clearable
                placeholder="按接口筛选"
                :options="apiOptions"
                style="width: 220px"
              />
              <n-button type="primary" @click="loadCases">查询</n-button>
              <n-popconfirm @positive-click="removeSelectedCases">
                <template #trigger>
                  <n-button type="error" :disabled="!checkedCaseIds.length">删除</n-button>
                </template>
                确定删除选中的用例？
              </n-popconfirm>
            </n-space>
            <n-space class="toolbar-actions" align="center" wrap>
              <n-button type="success" :disabled="!cases.length" @click="exportCasesApifox">导出Apifox</n-button>
              <n-button :disabled="!cases.length" @click="exportCasesPostman">导出Postman执行</n-button>
              <n-button :disabled="!cases.length" @click="exportCasesExcel">导出Excel</n-button>
            </n-space>
          </template>

          <n-data-table
            class="testing-table"
            v-model:checked-row-keys="checkedCaseIds"
            :columns="caseColumns"
            :data="cases"
            :row-key="(row) => row.id"
            :bordered="false"
          />
        </PendingAdoptCasesLayout>
      </n-tab-pane>

      <n-tab-pane name="runs" tab="执行报告">
        <n-card title="执行记录" rounded-10 :bordered="false">
          <n-space mb-12>
            <n-select
              v-model:value="runFilterApiId"
              clearable
              filterable
              placeholder="筛选接口"
              :options="apiOptions"
              style="width: 280px"
            />
            <n-button type="primary" @click="loadRuns">刷新</n-button>
          </n-space>
          <n-data-table :columns="runColumns" :data="runs" :bordered="false" />
        </n-card>
      </n-tab-pane>
    </n-tabs>

    <n-modal v-model:show="importModalVisible" preset="card" title="导入接口" style="width: min(920px, 92vw)">
      <n-space vertical :size="14">
        <n-radio-group v-model:value="importType">
          <n-radio-button value="curl">cURL</n-radio-button>
          <n-radio-button value="json">JSON</n-radio-button>
          <n-radio-button value="openapi">OpenAPI</n-radio-button>
        </n-radio-group>
        <n-alert type="info" :bordered="false">{{ importHelpText }}</n-alert>
        <n-input
          v-model:value="importText"
          type="textarea"
          :placeholder="importPlaceholder"
          :autosize="{ minRows: 12, maxRows: 20 }"
        />
      </n-space>
      <template #action>
        <n-space>
          <n-button @click="importModalVisible = false">取消</n-button>
          <n-button type="primary" @click="handleImportApis">导入</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal
      v-model:show="apiModalVisible"
      preset="card"
      :title="apiForm.id ? '编辑接口' : '手动新增接口'"
      class="api-editor-modal"
      style="width: min(920px, 92vw)"
    >
      <n-form label-placement="top" :show-feedback="false">
        <div class="request-basic-grid">
          <n-form-item label="接口名称" class="api-name-field">
            <n-input v-model:value="apiForm.name" placeholder="例如：资产划转、获取首页配置" />
          </n-form-item>
          <n-form-item label="请求方法">
            <n-select v-model:value="apiForm.method" :options="methodOptions" />
          </n-form-item>
          <n-form-item label="Path">
            <n-input v-model:value="apiForm.path" placeholder="/uc/asset-transfer/transfer" />
          </n-form-item>
        </div>

        <div class="api-form-section compact">
          <div class="section-head">
            <div>
              <div class="section-title form-section-label">请求参数</div>
            </div>
            <n-button-group class="param-add-group">
              <n-button secondary @click="addParamRow({ in: 'query' })">Query</n-button>
              <n-button secondary @click="addParamRow({ in: 'path' })">Path</n-button>
              <n-button secondary @click="addParamRow({ in: 'header' })">Header</n-button>
              <n-button secondary @click="addParamRow({ in: 'body' })">Body</n-button>
            </n-button-group>
          </div>
          <div class="param-editor">
            <div v-for="(row, index) in apiForm.parameters" :key="row._key" class="param-row compact">
              <n-input v-model:value="row.name" placeholder="参数名" />
              <n-select v-model:value="row.in" :options="PARAM_IN_OPTIONS" placeholder="位置" />
              <n-input v-model:value="row.example" placeholder="示例值" />
              <n-input v-model:value="row.description" placeholder="说明（可选）" />
              <n-button tertiary type="error" @click="removeParamRow(index)">删除</n-button>
            </div>
          </div>
        </div>

        <div class="api-form-section compact">
          <div class="section-title form-section-label">Body 类型</div>
          <n-radio-group v-model:value="apiForm.bodyType" class="body-type-group">
            <n-radio-button v-for="item in bodyTypeOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </n-radio-button>
          </n-radio-group>
        </div>

        <n-collapse class="advanced-collapse" arrow-placement="right">
          <n-collapse-item title="高级设置" name="advanced">
            <div class="advanced-grid">
              <n-form-item label="鉴权方式">
                <n-select v-model:value="apiForm.authType" :options="AUTH_TYPE_OPTIONS" />
              </n-form-item>
              <n-form-item label="描述">
                <n-input v-model:value="apiForm.description" placeholder="接口用途、业务场景等" />
              </n-form-item>
              <n-form-item label="业务规则" class="advanced-full">
                <n-input
                  v-model:value="apiForm.businessRules"
                  type="textarea"
                  placeholder="用于 AI 生成用例，例如：验证码 5 分钟内有效；余额不足不能划转"
                  :autosize="{ minRows: 4, maxRows: 8 }"
                />
              </n-form-item>
            </div>
          </n-collapse-item>
        </n-collapse>
      </n-form>
      <template #action>
        <n-space justify="end">
          <n-button @click="apiModalVisible = false">取消</n-button>
          <n-button type="primary" @click="saveApi">保存</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal
      v-model:show="requestModalVisible"
      preset="card"
      title="接口调试"
      class="debug-modal"
      style="width: min(960px, 92vw)"
    >
      <n-space vertical :size="14">
        <div class="debug-panel">
          <div class="debug-head">
            <div>
              <div class="debug-title">{{ debugApi?.name || '接口调试' }}</div>
            </div>
            <EnvSelector
              :model-value="selectedEnvId"
              :environments="environments"
              @update:model-value="onEnvChange"
              @create="openAddEnvModal"
              @manage="openManageEnvModal"
            />
          </div>

          <div class="debug-request-card">
            <n-tag size="small" :type="methodTagType[debugApi?.method] || 'default'">{{ debugApi?.method || '-' }}</n-tag>
            <div class="request-url">{{ debugPreviewUrl }}</div>
            <n-button type="primary" :loading="sendingRequest" @click="sendDebugApiRequest">调试</n-button>
          </div>
        </div>

        <template v-if="requestResult">
          <div class="validate-summary">
            <n-tag :type="requestStatusType" size="large">HTTP {{ requestStatusCode }}</n-tag>
            <div class="validate-request-line">
              <n-tag size="small" :type="methodTagType[requestResult.requestSnapshot?.method] || 'default'">
                {{ requestResult.requestSnapshot?.method || '-' }}
              </n-tag>
              <span>{{ requestResult.requestSnapshot?.url || '-' }}</span>
            </div>
            <div class="validate-meta">
              <span>耗时 {{ requestResult.durationMs ?? 0 }} ms</span>
              <span>Body {{ requestResult.requestSnapshot?.bodyType || '-' }}</span>
            </div>
          </div>

          <n-alert v-if="requestResult.errorMessage || requestStatusCode >= 400" :type="requestStatusType" :bordered="false">
            {{ requestResult.errorMessage || requestStatusMessage }}
          </n-alert>

          <div class="response-grid">
            <n-card title="响应 Body" size="small" :bordered="false">
              <pre class="debug-block response-block">{{ formatDebugValue(requestResult.responseSnapshot?.body) }}</pre>
            </n-card>
            <n-card title="请求详情" size="small" :bordered="false">
              <pre class="debug-block">{{ formatDebugValue(requestResult.requestSnapshot) }}</pre>
            </n-card>
          </div>
        </template>
      </n-space>
    </n-modal>

    <n-modal
      v-model:show="envModalVisible"
      preset="card"
      :title="envModalTitle"
      style="width: 720px"
      @after-leave="resetEnvModal"
    >
      <EnvConfigPanel v-if="editingEnvModel" ref="envPanelRef" :env="editingEnvModel" />
      <template #action>
        <n-space>
          <n-button @click="envModalVisible = false">取消</n-button>
          <n-button
            v-if="envModalMode === 'edit' && editingEnvId"
            type="error"
            secondary
            @click="deleteCurrentEnv"
          >
            删除
          </n-button>
          <n-button type="primary" @click="saveEnvModal">保存</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal v-model:show="caseModalVisible" preset="card" title="编辑用例" style="width: 920px">
      <n-form label-placement="left" :label-width="90">
        <n-form-item label="用例名称">
          <n-input v-model:value="caseForm.caseName" />
        </n-form-item>
        <n-grid :cols="3" :x-gap="12">
          <n-form-item-gi label="类型">
            <n-select v-model:value="caseForm.caseType" :options="API_CASE_TYPE_OPTIONS" />
          </n-form-item-gi>
          <n-form-item-gi label="优先级">
            <n-input v-model:value="caseForm.priority" />
          </n-form-item-gi>
          <n-form-item-gi label="启用">
            <n-switch v-model:value="caseForm.enabled" />
          </n-form-item-gi>
        </n-grid>
        <n-form-item label="请求 JSON">
          <n-input v-model:value="caseRequestText" type="textarea" :autosize="{ minRows: 6, maxRows: 14 }" />
        </n-form-item>
        <n-form-item label="断言模板">
          <n-space align="center" wrap>
            <n-select
              v-model:value="selectedAssertionTemplate"
              :options="assertionTemplateOptions"
              style="width: 240px"
            />
            <n-button secondary @click="applyAssertionTemplate">应用模板</n-button>
            <n-button secondary type="primary" @click="recommendAssertionsForCase">推荐断言</n-button>
          </n-space>
        </n-form-item>
        <n-form-item label="预期 JSON">
          <n-input v-model:value="caseExpectedText" type="textarea" :autosize="{ minRows: 5, maxRows: 12 }" />
        </n-form-item>
      </n-form>
      <template #action>
        <n-space>
          <n-button @click="caseModalVisible = false">取消</n-button>
          <n-button type="primary" @click="saveCase">保存</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-drawer v-model:show="runDrawerVisible" :width="720" placement="right">
      <n-drawer-content :title="`执行报告 ${currentRun?.id || ''}`">
        <n-space v-if="currentRun" vertical :size="12">
          <n-descriptions :column="2" bordered size="small">
            <n-descriptions-item label="接口">{{ currentRun.apiName || '-' }}</n-descriptions-item>
            <n-descriptions-item label="环境">{{ currentRun.environmentName || '-' }}</n-descriptions-item>
            <n-descriptions-item label="总数">{{ currentRun.total }}</n-descriptions-item>
            <n-descriptions-item label="通过率">{{ currentRun.passRate }}%</n-descriptions-item>
          </n-descriptions>
          <n-collapse>
            <n-collapse-item
              v-for="item in currentRun.caseResults || []"
              :key="item.id"
              :title="`${item.caseName} - ${item.passed ? '通过' : '失败'}`"
              :name="item.id"
            >
              <n-text depth="3">耗时 {{ item.durationMs }} ms</n-text>
              <n-input
                type="textarea"
                readonly
                :value="JSON.stringify(item.assertionResults, null, 2)"
                mt-8
                :autosize="{ minRows: 4, maxRows: 12 }"
              />
            </n-collapse-item>
          </n-collapse>
        </n-space>
      </n-drawer-content>
    </n-drawer>
  </AppPage>
</template>

<script setup>
import { computed, h, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NTag, NSpace } from 'naive-ui'
import api from '@/api'
import ApiAIGenerateWorkbench from '../shared/ApiAIGenerateWorkbench.vue'
import PendingAdoptCasesLayout from '../shared/PendingAdoptCasesLayout.vue'
import EnvConfigPanel from './components/EnvConfigPanel.vue'
import EnvSelector from './components/EnvSelector.vue'
import {
  API_CASE_TYPE_OPTIONS,
  AUTH_TYPE_OPTIONS,
  HTTP_METHODS,
  PARAM_IN_OPTIONS,
  PARAM_TYPE_OPTIONS,
  caseTypeLabel,
  methodTagType,
} from './shared/domain'
import { dedupeEnvironments, editorModelToPayload, envToEditorModel, SELECTED_ENV_STORAGE_KEY } from './shared/env-config'
import { formatDateTime, lStorage } from '@/utils'

const route = useRoute()
const activeTab = ref('apis')
const aiGenerateApiId = ref(null)
const apiKeyword = ref('')
const apis = ref([])
const cases = ref([])
const pendingApiBatches = ref([])
const runs = ref([])
const environments = ref([])
const editingEnvId = ref(null)
const editingEnvModel = ref(null)
const envPanelRef = ref(null)
const envModalMode = ref('add')
const selectedApiId = ref(null)
const caseKeyword = ref('')
const runFilterApiId = ref(null)
const checkedCaseIds = ref([])
const executing = ref(false)
const selectedEnvId = ref(null)

const apiModalVisible = ref(false)
const importModalVisible = ref(false)
const importType = ref('curl')
const importText = ref('')
const envModalVisible = ref(false)
const caseModalVisible = ref(false)
const runDrawerVisible = ref(false)
const requestModalVisible = ref(false)
const sendingRequest = ref(false)
const debugApi = ref(null)
const requestResult = ref(null)
const currentRun = ref(null)

const apiForm = reactive({
  id: '',
  name: '',
  description: '',
  method: 'GET',
  path: '',
  headers: {},
  parameters: [],
  bodyType: 'json',
  bodySchema: null,
  authType: 'none',
  authConfig: {},
  businessRules: '',
})

const caseForm = reactive({
  id: '',
  caseName: '',
  caseType: 'positive',
  priority: 'P1',
  enabled: true,
  request: {},
  expected: {},
})
const caseRequestText = ref('{}')
const caseExpectedText = ref('{}')
const selectedAssertionTemplate = ref('business-code-0')

const methodOptions = HTTP_METHODS.map((m) => ({ label: m, value: m }))
const bodyTypeOptions = [
  { label: 'JSON', value: 'json' },
  { label: 'form-data', value: 'form-data' },
  { label: 'x-www-form-urlencoded', value: 'x-www-form-urlencoded' },
  { label: 'Text', value: 'text' },
  { label: '无', value: 'none' },
]
const apiOptions = computed(() => apis.value.map((a) => ({ label: `${a.name} (${a.method} ${a.path})`, value: a.id })))
const assertionTemplates = {
  'http-200': {
    label: 'HTTP 200',
    statusCode: 200,
    assertions: [
      { type: 'status_code', operator: 'equals', expected: 200 },
    ],
  },
  'business-code-0': {
    label: '业务成功 code=0',
    statusCode: 200,
    assertions: [
      { type: 'status_code', operator: 'equals', expected: 200 },
      { type: 'json_path', path: '$.code', operator: 'equals', expected: 0 },
    ],
  },
  'success-true': {
    label: 'success=true',
    statusCode: 200,
    assertions: [
      { type: 'status_code', operator: 'equals', expected: 200 },
      { type: 'json_path', path: '$.success', operator: 'equals', expected: true },
    ],
  },
  'data-exists': {
    label: 'data 存在',
    statusCode: 200,
    assertions: [
      { type: 'status_code', operator: 'equals', expected: 200 },
      { type: 'field_exists', path: '$.data', operator: 'exists', expected: true },
    ],
  },
  'list-data': {
    label: '列表返回 data=array',
    statusCode: 200,
    assertions: [
      { type: 'status_code', operator: 'equals', expected: 200 },
      { type: 'field_type', path: '$.data', operator: 'equals', expected: 'array' },
    ],
  },
}
const assertionTemplateOptions = Object.entries(assertionTemplates).map(([value, item]) => ({
  label: item.label,
  value,
}))
const importHelpText = computed(() => {
  if (importType.value === 'curl') return '推荐从 Apifox、Postman、浏览器 Network 复制 cURL，系统会识别方法、Path、Headers 和 Body 参数。'
  if (importType.value === 'json') return '可粘贴单个接口对象或接口数组。'
  return '可粘贴 Swagger/OpenAPI 3.x JSON，系统会从 paths 中批量生成接口定义。'
})
const importPlaceholder = computed(() => {
  if (importType.value === 'curl') {
    return 'curl --location --request POST "https://api.example.com/uc/asset-transfer/transfer" \\\n  -H "Authorization: Bearer {{token}}" \\\n  -F "unit=USDT" \\\n  -F "from=SPOT" \\\n  -F "to=SWAP" \\\n  -F "amount=10" \\\n  -F "langCode=zh_CN"'
  }
  if (importType.value === 'json') {
    return '[{"name":"划转","method":"POST","path":"/uc/asset-transfer/transfer","bodyType":"form-data","parameters":[{"name":"unit","in":"body","type":"string","example":"USDT"}]}]'
  }
  return '{\n  "openapi": "3.0.0",\n  "paths": {\n    "/api/v1/userinfo": {\n      "get": {\n        "summary": "获取用户信息",\n        "parameters": [{"name":"token","in":"header","schema":{"type":"string"}}],\n        "responses": {"200": {"description": "OK"}}\n      }\n    }\n  }\n}'
})
const debugPreviewUrl = computed(() => {
  if (!debugApi.value) return '-'
  const env = environments.value.find((item) => String(item.id) === String(selectedEnvId.value))
  const baseUrl = env?.baseUrl || ''
  const path = debugApi.value.path || ''
  const query = Object.fromEntries(
    (debugApi.value.parameters || [])
      .filter((item) => item.in === 'query' && item.name && item.example !== '')
      .map((item) => [item.name, item.example]),
  )
  const queryText = new URLSearchParams(query).toString()
  const url = `${baseUrl.replace(/\/$/, '')}${path.startsWith('/') ? path : `/${path}`}`
  return queryText ? `${url}?${queryText}` : url
})
const requestStatusCode = computed(() => Number(requestResult.value?.responseSnapshot?.statusCode || 0))
const requestStatusType = computed(() => {
  if (requestResult.value?.errorMessage || requestStatusCode.value >= 500 || requestStatusCode.value === 0) return 'error'
  if (requestStatusCode.value >= 400) return 'warning'
  return 'success'
})
const requestStatusMessage = computed(() => {
  if (requestStatusCode.value === 405) return `405 Method Not Allowed：当前发送的是 ${requestResult.value?.requestSnapshot?.method || '-'} ${requestResult.value?.requestSnapshot?.url || '-'}，请检查 Method 和 Path。`
  if (requestStatusCode.value === 404) return '404 Not Found：请检查环境 Base URL 和接口 Path。'
  if (requestStatusCode.value >= 400) return `接口返回 HTTP ${requestStatusCode.value}，请查看响应 Body。`
  return `请求完成：HTTP ${requestStatusCode.value}`
})
const envModalTitle = computed(() =>
  envModalMode.value === 'add' ? '新增环境' : `环境配置 - ${editingEnvModel.value?.name || ''}`,
)

const apiColumns = [
  { title: '名称', key: 'name', minWidth: 160 },
  {
    title: '方法',
    key: 'method',
    width: 90,
    render: (row) => h(NTag, { type: methodTagType[row.method] || 'default', size: 'small' }, () => row.method),
  },
  { title: 'Path', key: 'path', minWidth: 220 },
  {
    title: '操作',
    key: 'actions',
    width: 350,
    render: (row) =>
      h(NSpace, { size: 8 }, () => [
        h(NButton, { size: 'small', type: 'primary', secondary: true, onClick: () => openRequestModal(row) }, () => '调试'),
        h(NButton, { size: 'small', onClick: () => openApiModal(row) }, () => '编辑'),
        h(NButton, { size: 'small', tertiary: true, type: 'primary', onClick: () => openGenerateTab(row.id) }, () => '生成用例'),
        h(NButton, { size: 'small', onClick: () => viewCases(row.id) }, () => '用例'),
        h(NButton, { size: 'small', type: 'error', onClick: () => removeApi(row.id) }, () => '删除'),
      ]),
  },
]

const caseColumns = [
  { type: 'selection' },
  { title: '用例', key: 'caseName', minWidth: 200 },
  {
    title: '类型',
    key: 'caseType',
    width: 90,
    render: (row) => caseTypeLabel[row.caseType] || row.caseType,
  },
  { title: '优先级', key: 'priority', width: 70 },
  {
    title: '启用',
    key: 'enabled',
    width: 70,
    render: (row) => (row.enabled !== false ? '是' : '否'),
  },
  {
    title: '操作',
    key: 'actions',
    width: 200,
    render: (row) =>
      h(NSpace, { size: 8 }, () => [
        h(NButton, { size: 'small', onClick: () => openCaseModal(row) }, () => '编辑'),
        h(NButton, { size: 'small', type: 'error', onClick: () => removeCase(row.id) }, () => '删除'),
      ]),
  },
]

const runColumns = [
  { title: '执行ID', key: 'id', width: 160, ellipsis: true },
  { title: '接口', key: 'apiName', minWidth: 140 },
  { title: '环境', key: 'environmentName', width: 120 },
  { title: '通过/总数', key: 'rate', width: 100, render: (r) => `${r.passed}/${r.total}` },
  { title: '通过率', key: 'passRate', width: 90, render: (r) => `${r.passRate}%` },
  { title: '时间', key: 'startedAt', width: 180, render: (r) => formatDateTime(r.startedAt) },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render: (row) => h(NButton, { size: 'small', onClick: () => openRunDetail(row.id) }, () => '详情'),
  },
]

function applyRouteQuery() {
  const tab = route.query.tab
  if (typeof tab === 'string' && tab) activeTab.value = tab
  const apiId = route.query.apiId
  if (typeof apiId === 'string' && apiId) {
    aiGenerateApiId.value = apiId
    selectedApiId.value = apiId
  }
}

watch(
  () => route.query,
  () => applyRouteQuery(),
)

onMounted(async () => {
  applyRouteQuery()
  await Promise.all([loadApis(), loadEnvs(), loadCases(), loadPendingApiBatches(), loadRuns()])
  syncSelectedEnvAfterLoad()
})

function syncSelectedEnvAfterLoad() {
  if (!environments.value.length) {
    selectedEnvId.value = null
    lStorage.remove(SELECTED_ENV_STORAGE_KEY)
    return
  }
  const cached = lStorage.get(SELECTED_ENV_STORAGE_KEY)
  const cachedId = cached != null && cached !== '' ? String(cached) : null
  const currentOk =
    selectedEnvId.value && environments.value.some((e) => String(e.id) === String(selectedEnvId.value))
  if (currentOk) return
  if (cachedId && environments.value.some((e) => String(e.id) === cachedId)) {
    selectedEnvId.value = cachedId
  } else {
    selectedEnvId.value = String(environments.value[0].id)
    lStorage.set(SELECTED_ENV_STORAGE_KEY, selectedEnvId.value)
  }
}

function onEnvChange(id) {
  const next = id != null && id !== '' ? String(id) : null
  selectedEnvId.value = next
  if (next) {
    lStorage.set(SELECTED_ENV_STORAGE_KEY, next)
  } else {
    lStorage.remove(SELECTED_ENV_STORAGE_KEY)
  }
}

async function loadApis() {
  const { data } = await api.getApiDefinitions({ keyword: apiKeyword.value })
  apis.value = data || []
}

async function loadEnvs() {
  const { data } = await api.getApiTestEnvironments()
  environments.value = dedupeEnvironments(data || [])
}

async function loadCases() {
  const [caseRes, pendingRes] = await Promise.all([
    api.getApiTestCases({
      apiId: selectedApiId.value || undefined,
      keyword: caseKeyword.value || undefined,
    }),
    api.getApiTestPendingCaseBatches({ apiId: selectedApiId.value || undefined }),
  ])
  cases.value = caseRes.data || []
  pendingApiBatches.value = pendingRes.data || []
}

async function removeSelectedCases() {
  if (!checkedCaseIds.value.length) return
  const ids = [...checkedCaseIds.value]
  for (const id of ids) {
    await api.deleteApiTestCase(id)
  }
  checkedCaseIds.value = []
  window.$message?.success(`已删除 ${ids.length} 条用例`)
  await loadCases()
}

function exportCasesJSON() {
  exportCasesApifox()
}

function downloadJSONFile(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  window.URL.revokeObjectURL(url)
}

function downloadTextFile(text, filename, type = 'text/plain;charset=utf-8') {
  const blob = new Blob([text], { type })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  window.URL.revokeObjectURL(url)
}

function getExportCaseList() {
  return checkedCaseIds.value.length
    ? cases.value.filter((item) => checkedCaseIds.value.includes(item.id))
    : cases.value
}

function exportCasesApifox() {
  const collection = buildApifoxPostmanCollection(getExportCaseList())
  downloadJSONFile(collection, `api-test-apifox-${Date.now()}.postman_collection.json`)
}

function exportCasesPostman() {
  const collection = buildPostmanRunnerCollection(getExportCaseList())
  downloadJSONFile(collection, `api-test-postman-runner-${Date.now()}.postman_collection.json`)
}

function exportCasesExcel() {
  const rows = getExportCaseList().map((item) => {
    const request = item.request || {}
    const expected = item.expected || {}
    return [
      item.caseName || '',
      item.testPoint || item.expected?.meta?.testPoint || '',
      normalizeCoverageTags(item).join(', '),
      caseTypeLabel[item.caseType] || item.caseType || '',
      item.priority || '',
      request.method || '',
      request.url || '',
      JSON.stringify(request.headers || {}),
      JSON.stringify(request.query || {}),
      typeof request.body === 'string' ? request.body : JSON.stringify(request.body ?? {}),
      expected.statusCode ?? '',
      JSON.stringify(expected.assertions || []),
      item.description || '',
    ]
  })
  const headers = ['用例名称', '测试点', '覆盖标签', '类型', '优先级', 'Method', 'Path', 'Headers', 'Query', 'Body', 'HTTP状态码', '断言', '说明']
  const csv = [headers, ...rows].map((row) => row.map(csvCell).join(',')).join('\r\n')
  downloadTextFile(`\ufeff${csv}`, `api-test-cases-${Date.now()}.csv`, 'text/csv;charset=utf-8')
}

function normalizeCoverageTags(item = {}) {
  const tags = item.coverageTags || item.expected?.meta?.coverageTags || []
  if (Array.isArray(tags)) return tags.map((tag) => String(tag)).filter(Boolean)
  if (typeof tags === 'string') return tags.split(',').map((tag) => tag.trim()).filter(Boolean)
  return []
}

function csvCell(value) {
  const text = value == null ? '' : String(value)
  return `"${text.replace(/"/g, '""')}"`
}

function buildPostmanRunnerCollection(caseList = []) {
  const groups = new Map()
  for (const item of caseList) {
    const request = item.request || {}
    const key = `${request.method || 'GET'} ${request.url || '/'}`
    if (!groups.has(key)) {
      groups.set(key, {
        name: key,
        item: [],
      })
    }
    groups.get(key).item.push(buildPostmanRunnerItem(item))
  }
  return {
    info: {
      name: 'AI Generated API Test Cases - Postman Runner',
      description: 'One test case is exported as one executable Postman request.',
      schema: 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
    },
    item: [...groups.values()],
    variable: [
      { key: 'baseUrl', value: '', type: 'string' },
    ],
  }
}

function buildApifoxPostmanCollection(caseList = []) {
  const groups = new Map()
  for (const item of caseList) {
    const request = item.request || {}
    const key = String(item.apiId || request.apiId || request.url || '/')
    if (!groups.has(key)) {
      groups.set(key, {
        api: apis.value.find((apiItem) => String(apiItem.id) === String(item.apiId || request.apiId)),
        cases: [],
      })
    }
    groups.get(key).cases.push(item)
  }
  return {
    info: {
      name: 'AI Generated API Test Cases',
      description: 'Postman Collection exported from the testing platform. Examples are exported as executable debug cases for Apifox import.',
      schema: 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
    },
    item: [...groups.values()].map(buildPostmanInterfaceItem),
    variable: [
      { key: 'baseUrl', value: '', type: 'string' },
    ],
  }
}

function buildPostmanRunnerItem(testCase) {
  return {
    name: testCase.caseName || testCase.title || 'Unnamed Case',
    request: buildPostmanRequest({
      ...(testCase.request || {}),
      description: buildCaseDescription(testCase),
    }),
    event: [
      {
        listen: 'test',
        script: {
          type: 'text/javascript',
          exec: buildPostmanTestScript(testCase),
        },
      },
    ],
  }
}

function buildPostmanInterfaceItem(group) {
  const cases = group.cases || []
  const baseCase = cases.find((item) => item.caseType === 'positive') || cases[0] || {}
  const baseRequest = baseCase.request || {}
  const api = group.api || {}
  const method = String(api.method || baseRequest.method || 'GET').toUpperCase()
  const path = api.path || baseRequest.url || '/'
  const name = api.name || `${method} ${path}`
  return {
    name,
    request: buildPostmanRequest({
      ...baseRequest,
      method,
      url: path,
    }),
    response: cases.map(buildPostmanExample),
    event: [
      {
        listen: 'test',
        script: {
          type: 'text/javascript',
          exec: buildPostmanTestScript(baseCase),
        },
      },
    ],
  }
}

function buildPostmanExample(testCase) {
  const expected = testCase.expected || {}
  return {
    name: testCase.caseName || testCase.title || 'Unnamed Case',
    originalRequest: buildPostmanRequest({
      ...(testCase.request || {}),
      description: buildCaseDescription(testCase),
    }),
    status: String(expected.statusCode || 'OK'),
    code: Number(expected.statusCode || 200),
    header: [],
    body: expected.body == null ? '' : JSON.stringify(expected.body, null, 2),
  }
}

function buildPostmanRequest(request = {}) {
  const method = String(request.method || 'GET').toUpperCase()
  const rawUrl = buildPostmanRawUrl(request.url || '/', request.query || {})
  return {
    method,
    header: objectToPostmanHeaders(request.headers || {}),
    url: {
      raw: rawUrl,
      host: ['{{baseUrl}}'],
      path: splitUrlPath(request.url || '/'),
      query: objectToPostmanQuery(request.query || {}),
    },
    body: buildPostmanBody(request.body),
    description: request.description || '',
  }
}

function buildCaseDescription(testCase = {}) {
  const parts = []
  const testPoint = testCase.testPoint || testCase.expected?.meta?.testPoint
  const coverageTags = normalizeCoverageTags(testCase)
  if (testPoint) parts.push(`Test point: ${testPoint}`)
  if (coverageTags.length) parts.push(`Coverage: ${coverageTags.join(', ')}`)
  if (testCase.description) parts.push(String(testCase.description))
  return parts.join('\n')
}

function buildPostmanRawUrl(url, query = {}) {
  const path = String(url || '/').startsWith('/') ? String(url || '/') : `/${url}`
  const queryText = new URLSearchParams(
    Object.fromEntries(Object.entries(query || {}).filter(([, value]) => value !== undefined && value !== null)),
  ).toString()
  return `{{baseUrl}}${path}${queryText ? `?${queryText}` : ''}`
}

function splitUrlPath(url) {
  return String(url || '/').replace(/^\/+/, '').split('/').filter(Boolean)
}

function objectToPostmanHeaders(headers = {}) {
  return Object.entries(headers || {}).map(([key, value]) => ({
    key,
    value: value == null ? '' : String(value),
  }))
}

function objectToPostmanQuery(query = {}) {
  return Object.entries(query || {}).map(([key, value]) => ({
    key,
    value: value == null ? '' : String(value),
  }))
}

function buildPostmanBody(body) {
  if (body == null || body === '') return undefined
  if (typeof body === 'string') {
    return {
      mode: 'raw',
      raw: body,
      options: { raw: { language: 'json' } },
    }
  }
  return {
    mode: 'raw',
    raw: JSON.stringify(body, null, 2),
    options: { raw: { language: 'json' } },
  }
}

function buildPostmanTestScript(testCase) {
  const expected = testCase.expected || {}
  const assertions = Array.isArray(expected.assertions) ? expected.assertions : []
  const lines = [
    'let json = {};',
    'try { json = pm.response.json(); } catch (e) { json = {}; }',
    'function jsonPathValue(obj, path) {',
    "  if (!path || path === '$') return obj;",
    "  return String(path).replace(/^\\$\\./, '').split('.').filter(Boolean).reduce(function (acc, key) { return acc == null ? undefined : acc[key]; }, obj);",
    '}',
  ]
  if (expected.statusCode) {
    lines.push(`pm.test('HTTP status ${expected.statusCode}', function () { pm.response.to.have.status(${Number(expected.statusCode)}); });`)
  } else {
    lines.push("pm.test('HTTP status is not 5xx', function () { pm.expect(pm.response.code).to.be.below(500); });")
  }
  assertions.forEach((assertion, index) => {
    lines.push(...buildAssertionScript(assertion, index))
  })
  return lines
}

function buildAssertionScript(assertion = {}, index = 0) {
  const title = assertion.path ? `${assertion.type || 'assertion'} ${assertion.path}` : `${assertion.type || 'assertion'} ${index + 1}`
  const expected = assertion.expected ?? assertion.value
  if (assertion.type === 'response_time') {
    return [`pm.test(${JSON.stringify(title)}, function () { pm.expect(pm.response.responseTime).to.be.below(${Number(expected || 3000)}); });`]
  }
  if (assertion.type === 'field_exists' || assertion.operator === 'exists') {
    return [`pm.test(${JSON.stringify(title)}, function () { pm.expect(jsonPathValue(json, ${JSON.stringify(assertion.path || '$')})).to.not.equal(undefined); });`]
  }
  if (assertion.type === 'status_code') {
    return [`pm.test(${JSON.stringify(title)}, function () { pm.response.to.have.status(${Number(expected || 200)}); });`]
  }
  if (assertion.type === 'field_type') {
    return [
      `pm.test(${JSON.stringify(title)}, function () {`,
      `  const actual = jsonPathValue(json, ${JSON.stringify(assertion.path || '$')});`,
      `  const actualType = Array.isArray(actual) ? 'array' : actual === null ? 'null' : typeof actual;`,
      `  pm.expect(actualType).to.eql(${JSON.stringify(String(expected || ''))});`,
      '});',
    ]
  }
  if (assertion.operator === 'contains') {
    return [
      `pm.test(${JSON.stringify(title)}, function () {`,
      `  const actual = jsonPathValue(json, ${JSON.stringify(assertion.path || '$')});`,
      `  pm.expect(String(actual)).to.include(${JSON.stringify(String(expected ?? ''))});`,
      '});',
    ]
  }
  if (assertion.operator === 'not_equals') {
    return [
      `pm.test(${JSON.stringify(title)}, function () {`,
      `  const actual = jsonPathValue(json, ${JSON.stringify(assertion.path || '$')});`,
      `  pm.expect(actual).to.not.eql(${JSON.stringify(expected)});`,
      '});',
    ]
  }
  if (assertion.operator === 'greater_than' || assertion.operator === 'less_than') {
    const compare = assertion.operator === 'greater_than' ? 'above' : 'below'
    return [
      `pm.test(${JSON.stringify(title)}, function () {`,
      `  const actual = Number(jsonPathValue(json, ${JSON.stringify(assertion.path || '$')}));`,
      `  pm.expect(actual).to.be.${compare}(${Number(expected || 0)});`,
      '});',
    ]
  }
  return [
    `pm.test(${JSON.stringify(title)}, function () {`,
    `  const actual = jsonPathValue(json, ${JSON.stringify(assertion.path || '$')});`,
    `  pm.expect(actual).to.eql(${JSON.stringify(expected)});`,
    '});',
  ]
}

async function loadPendingApiBatches() {
  const { data } = await api.getApiTestPendingCaseBatches({ apiId: selectedApiId.value || undefined })
  pendingApiBatches.value = data || []
}

async function loadRuns() {
  const { data } = await api.getApiTestRuns({ apiId: runFilterApiId.value || undefined })
  runs.value = data || []
}

function openGenerateTab(apiId) {
  aiGenerateApiId.value = apiId
  activeTab.value = 'generate'
  window.$message?.success('已切换到 AI 生成用例')
}

async function handleApiCasesGenerated({ apiId, openPool } = {}) {
  if (apiId) selectedApiId.value = apiId
  await loadPendingApiBatches()
  if (openPool) activeTab.value = 'cases'
}

async function handlePendingApiAdopt({ batch, cases }) {
  await api.batchSaveApiTestCases({
    apiId: batch.apiId,
    cases: cases.map(({ _key, ...rest }) => rest),
  })
  if (batch.apiId) selectedApiId.value = batch.apiId
  window.$message?.success(`已采纳 ${cases.length} 条接口用例`)
  await Promise.all([loadCases(), loadPendingApiBatches()])
}

async function discardPendingApiBatch(id) {
  await api.deleteApiTestPendingCaseBatch(id)
  window.$message?.success('已忽略该批 AI 生成结果')
  await loadPendingApiBatches()
}

function createParamRow(row = {}) {
  return {
    _key: row._key || `param-${Date.now()}-${Math.random()}`,
    name: row.name || '',
    in: row.in || row.in_ || 'query',
    type: row.type || 'string',
    required: Boolean(row.required),
    example: row.example ?? '',
    description: row.description || '',
  }
}

function addParamRow(row = {}) {
  apiForm.parameters.push(createParamRow(row))
}

function removeParamRow(index) {
  apiForm.parameters.splice(index, 1)
}

function openImportModal() {
  importType.value = 'curl'
  importText.value = ''
  importModalVisible.value = true
}

function parseCurl(text) {
  const method = (text.match(/(?:-X|--request)\s+([A-Z]+)/i)?.[1] || (text.includes(' -F ') || text.includes('--form') || text.includes('--data') ? 'POST' : 'GET')).toUpperCase()
  const url = text.match(/curl\s+(?:--location\s+)?(?:--request\s+[A-Z]+\s+)?(['"])(.*?)\1/i)?.[2]
    || text.match(/(https?:\/\/[^\s'"]+)/i)?.[1]
    || ''
  let path = url || '/'
  try {
    path = new URL(url).pathname
  } catch {}
  const headers = {}
  Array.from(text.matchAll(/(?:-H|--header)\s+(['"])(.*?)\1/gi)).forEach((match) => {
    const [name, ...rest] = match[2].split(':')
    if (name?.trim()) headers[name.trim()] = rest.join(':').trim()
  })
  const formRows = Array.from(text.matchAll(/(?:-F|--form)\s+(['"])(.*?)\1/gi)).map((match) => match[2])
  const parameters = formRows.map((row) => {
    const [name, ...rest] = row.split('=')
    return {
      name: name?.trim(),
      in: 'body',
      type: 'string',
      required: true,
      example: rest.join('='),
      description: '',
    }
  })
  return {
    name: path.split('/').filter(Boolean).slice(-1)[0] || '导入接口',
    method,
    path,
    headers,
    parameters,
    bodyType: formRows.length ? 'form-data' : 'json',
    bodySchema: null,
    authType: headers.Authorization ? 'bearer' : 'none',
    authConfig: {},
    businessRules: '',
    description: '',
  }
}

function parseOpenApi(text) {
  const doc = JSON.parse(text)
  const paths = doc.paths || {}
  const rows = []
  Object.entries(paths).forEach(([path, pathItem]) => {
    const commonParams = Array.isArray(pathItem?.parameters) ? pathItem.parameters : []
    HTTP_METHODS.forEach((method) => {
      const operation = pathItem?.[method.toLowerCase()]
      if (!operation) return
      const parameters = [
        ...commonParams,
        ...(Array.isArray(operation.parameters) ? operation.parameters : []),
      ].map(openApiParameterToRow)
      const requestBody = parseOpenApiRequestBody(operation.requestBody)
      rows.push({
        name: operation.summary || operation.operationId || `${method} ${path}`,
        description: operation.description || '',
        method,
        path,
        headers: Object.fromEntries(
          parameters
            .filter((item) => item.in === 'header' && item.example !== undefined && item.example !== '')
            .map((item) => [item.name, item.example]),
        ),
        parameters: [...parameters, ...requestBody.parameters],
        bodyType: requestBody.bodyType,
        bodySchema: requestBody.bodySchema,
        authType: inferOpenApiAuthType(operation, doc),
        authConfig: {},
        businessRules: [
          operation.summary || '',
          operation.description || '',
          Array.isArray(operation.tags) && operation.tags.length ? `Tags: ${operation.tags.join(', ')}` : '',
        ].filter(Boolean).join('\n'),
      })
    })
  })
  return rows
}

function openApiParameterToRow(param = {}) {
  const schema = param.schema || {}
  return {
    name: param.name || '',
    in: param.in || 'query',
    type: normalizeParamType(schema.type),
    required: Boolean(param.required),
    example: param.example ?? schema.example ?? schema.default ?? '',
    description: param.description || '',
  }
}

function parseOpenApiRequestBody(requestBody = {}) {
  const content = requestBody.content || {}
  const contentType = Object.keys(content)[0] || ''
  const media = content[contentType] || {}
  const schema = media.schema || null
  if (!contentType || !schema) {
    return { bodyType: 'none', bodySchema: null, parameters: [] }
  }
  if (contentType.includes('multipart/form-data')) {
    return { bodyType: 'form-data', bodySchema: schema, parameters: schemaToBodyParameters(schema) }
  }
  if (contentType.includes('x-www-form-urlencoded')) {
    return { bodyType: 'x-www-form-urlencoded', bodySchema: schema, parameters: schemaToBodyParameters(schema) }
  }
  if (contentType.includes('text/plain')) {
    return { bodyType: 'text', bodySchema: schema, parameters: [] }
  }
  return { bodyType: 'json', bodySchema: schema, parameters: schemaToBodyParameters(schema) }
}

function schemaToBodyParameters(schema = {}) {
  const required = new Set(schema.required || [])
  const properties = schema.properties || {}
  return Object.entries(properties).map(([name, prop]) => ({
    name,
    in: 'body',
    type: normalizeParamType(prop?.type),
    required: required.has(name),
    example: prop?.example ?? prop?.default ?? '',
    description: prop?.description || '',
  }))
}

function normalizeParamType(type) {
  if (['string', 'number', 'boolean', 'object', 'array'].includes(type)) return type
  if (type === 'integer') return 'number'
  return 'string'
}

function inferOpenApiAuthType(operation = {}, doc = {}) {
  const security = operation.security || doc.security || []
  if (!Array.isArray(security) || !security.length) return 'none'
  const schemes = doc.components?.securitySchemes || {}
  const names = Object.keys(security[0] || {})
  const scheme = schemes[names[0]] || {}
  if (scheme.type === 'http' && String(scheme.scheme).toLowerCase() === 'bearer') return 'bearer'
  if (scheme.type === 'apiKey') return 'api_key'
  if (scheme.type === 'http' && String(scheme.scheme).toLowerCase() === 'basic') return 'basic'
  return 'custom'
}

function normalizeImportedApi(item = {}) {
  return {
    name: item.name || item.path || '导入接口',
    description: item.description || '',
    method: (item.method || 'GET').toUpperCase(),
    path: item.path || item.url || '/',
    headers: item.headers || {},
    parameters: (item.parameters || []).map(({ _key, ...row }) => row),
    bodyType: item.bodyType || 'json',
    bodySchema: item.bodySchema || null,
    authType: item.authType || 'none',
    authConfig: item.authConfig || {},
    businessRules: item.businessRules || '',
  }
}

async function handleImportApis() {
  if (!importText.value.trim()) {
    window.$message?.warning('请先粘贴接口内容')
    return
  }
  let rows = []
  try {
    if (importType.value === 'curl') rows = [parseCurl(importText.value)]
    else if (importType.value === 'openapi') rows = parseOpenApi(importText.value)
    else {
      const parsed = JSON.parse(importText.value)
      rows = Array.isArray(parsed) ? parsed : [parsed]
    }
  } catch {
    window.$message?.warning('导入内容解析失败，请检查格式')
    return
  }
  if (!rows.length) {
    window.$message?.warning('未识别到可导入接口')
    return
  }
  for (const row of rows) {
    await api.createApiDefinition(normalizeImportedApi(row))
  }
  importModalVisible.value = false
  await loadApis()
    window.$message?.success(`已导入 ${rows.length} 个接口`)
}

function openApiModal(row) {
  const parameters = (row?.parameters || []).map((item) => createParamRow(item))
  Object.assign(apiForm, {
    id: row?.id || '',
    name: row?.name || '',
    description: row?.description || '',
    method: row?.method || 'GET',
    path: row?.path || '',
    headers: row?.headers || {},
    parameters: parameters.length ? parameters : [createParamRow({ in: 'query' })],
    bodyType: row?.bodyType || 'json',
    bodySchema: row?.bodySchema || null,
    authType: row?.authType || 'none',
    authConfig: row?.authConfig || {},
    businessRules: row?.businessRules || '',
  })
  apiModalVisible.value = true
}

async function saveApi() {
  if (!apiForm.name || !apiForm.path) {
    window.$message?.warning('请填写接口名称和 Path')
    return
  }
  const payload = {
    ...apiForm,
    parameters: apiForm.parameters
      .filter((item) => item.name?.trim())
      .map(({ _key, ...item }) => ({ ...item, name: item.name.trim() })),
  }
  if (apiForm.id) await api.updateApiDefinition(payload)
  else await api.createApiDefinition(payload)
  apiModalVisible.value = false
  await loadApis()
  window.$message?.success('已保存')
}

function openRequestModal(row) {
  debugApi.value = row
  requestResult.value = null
  requestModalVisible.value = true
  if (!selectedEnvId.value && environments.value.length) {
    selectedEnvId.value = environments.value[0].id
    onEnvChange(selectedEnvId.value)
  }
}

async function sendDebugApiRequest() {
  if (!debugApi.value) return
  if (!selectedEnvId.value) {
    window.$message?.warning('请先在已选用例库列表中选择或新增测试环境')
    return
  }
  sendingRequest.value = true
  try {
    const { data } = await api.validateApiDefinition({
      environmentId: selectedEnvId.value,
      definition: debugApi.value,
    })
    requestResult.value = data
  } finally {
    sendingRequest.value = false
  }
}

function formatDebugValue(value) {
  if (value == null || value === '') return '-'
  if (typeof value === 'string') {
    try {
      return JSON.stringify(JSON.parse(value), null, 2)
    } catch {
      return value
    }
  }
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

async function removeApi(id) {
  await api.deleteApiDefinition(id)
  await loadApis()
  window.$message?.success('已删除')
}

function viewCases(apiId) {
  selectedApiId.value = apiId
  activeTab.value = 'cases'
  loadCases()
}

function openAddEnvModal() {
  envModalMode.value = 'add'
  editingEnvId.value = null
  editingEnvModel.value = envToEditorModel({
    name: '',
    baseUrl: 'http://127.0.0.1:10000',
    variableRows: [{ name: 'token', value: '' }],
  })
  envModalVisible.value = true
}

function openManageEnvModal() {
  if (!selectedEnvId.value) {
    window.$message?.warning('请先选择要管理的环境')
    return
  }
  const env = environments.value.find((e) => e.id === selectedEnvId.value)
  if (!env) return
  envModalMode.value = 'edit'
  editingEnvId.value = env.id
  editingEnvModel.value = envToEditorModel(env)
  envModalVisible.value = true
}

function resetEnvModal() {
  editingEnvModel.value = null
  editingEnvId.value = null
}

async function saveEnvModal() {
  const panel = envPanelRef.value
  if (!panel || !editingEnvModel.value) return
  const draft = panel.getPayload()
  const payload = editorModelToPayload({
    ...editingEnvModel.value,
    ...draft,
    id: editingEnvId.value,
  })
  if (!payload.name?.trim()) {
    window.$message?.warning('请填写环境名称')
    return
  }
  if (!payload.baseUrl?.trim()) {
    window.$message?.warning('请填写前缀 URL')
    return
  }
  const duplicateName = environments.value.some(
    (e) => e.name === payload.name && e.id !== editingEnvId.value,
  )
  if (duplicateName) {
    window.$message?.warning('已存在同名环境，建议修改名称或在列表中删除多余项')
  }
  if (envModalMode.value === 'edit' && editingEnvId.value) {
    await api.updateApiTestEnvironment(payload)
    selectedEnvId.value = editingEnvId.value
  } else {
    const { data } = await api.createApiTestEnvironment(payload)
    selectedEnvId.value = data.id
  }
  onEnvChange(selectedEnvId.value)
  await loadEnvs()
  envModalVisible.value = false
  window.$message?.success('环境已保存')
}

async function deleteCurrentEnv() {
  if (!editingEnvId.value) return
  await api.deleteApiTestEnvironment(editingEnvId.value)
  envModalVisible.value = false
  await loadEnvs()
  syncSelectedEnvAfterLoad()
  window.$message?.success('环境已删除')
}

function openCaseModal(row) {
  Object.assign(caseForm, row)
  caseRequestText.value = JSON.stringify(row.request || {}, null, 2)
  caseExpectedText.value = JSON.stringify(row.expected || {}, null, 2)
  selectedAssertionTemplate.value = guessAssertionTemplate(row.expected)
  caseModalVisible.value = true
}

function guessAssertionTemplate(expected = {}) {
  const assertions = expected?.assertions || []
  if (assertions.some((item) => item.path === '$.success')) return 'success-true'
  if (assertions.some((item) => item.path === '$.data' && item.type === 'field_type')) return 'list-data'
  if (assertions.some((item) => item.path === '$.data')) return 'data-exists'
  if (assertions.some((item) => item.path === '$.code')) return 'business-code-0'
  return 'http-200'
}

function parseCaseExpectedText() {
  try {
    return JSON.parse(caseExpectedText.value || '{}')
  } catch {
    return null
  }
}

function applyAssertionTemplate() {
  const template = assertionTemplates[selectedAssertionTemplate.value]
  if (!template) return
  const expected = parseCaseExpectedText() || {}
  expected.statusCode = template.statusCode
  expected.assertions = template.assertions.map((item) => ({ ...item }))
  caseExpectedText.value = JSON.stringify(expected, null, 2)
}

function recommendAssertionsForCase() {
  const expected = parseCaseExpectedText() || {}
  const sample = getExpectedBodySample(expected)
  const assertions = [{ type: 'status_code', operator: 'equals', expected: expected.statusCode || 200 }]
  if (sample && typeof sample === 'object' && !Array.isArray(sample)) {
    if (Object.prototype.hasOwnProperty.call(sample, 'code')) {
      assertions.push({ type: 'json_path', path: '$.code', operator: 'equals', expected: sample.code })
    }
    if (Object.prototype.hasOwnProperty.call(sample, 'success')) {
      assertions.push({ type: 'json_path', path: '$.success', operator: 'equals', expected: sample.success })
    }
    if (Object.prototype.hasOwnProperty.call(sample, 'data')) {
      assertions.push({ type: 'field_exists', path: '$.data', operator: 'exists', expected: true })
      if (Array.isArray(sample.data)) {
        assertions.push({ type: 'field_type', path: '$.data', operator: 'equals', expected: 'array' })
      }
    }
    if (Object.prototype.hasOwnProperty.call(sample, 'message')) {
      assertions.push({ type: 'field_exists', path: '$.message', operator: 'exists', expected: true })
    }
  } else {
    assertions.push({ type: 'field_exists', path: '$.data', operator: 'exists', expected: true })
  }
  expected.statusCode = expected.statusCode || 200
  expected.assertions = dedupeAssertions(assertions)
  caseExpectedText.value = JSON.stringify(expected, null, 2)
}

function getExpectedBodySample(expected = {}) {
  const body = expected.body ?? expected.responseBody ?? expected.response
  if (typeof body === 'string') {
    try {
      return JSON.parse(body)
    } catch {
      return null
    }
  }
  return body
}

function dedupeAssertions(assertions = []) {
  const seen = new Set()
  return assertions.filter((item) => {
    const key = `${item.type}:${item.path || ''}:${item.operator || ''}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

async function saveCase() {
  try {
    caseForm.request = JSON.parse(caseRequestText.value || '{}')
    caseForm.expected = JSON.parse(caseExpectedText.value || '{}')
  } catch {
    window.$message?.warning('请求/预期 JSON 格式错误')
    return
  }
  await api.updateApiTestCase({ ...caseForm })
  caseModalVisible.value = false
  await loadCases()
  window.$message?.success('用例已保存')
}

async function removeCase(id) {
  await api.deleteApiTestCase(id)
  window.$message?.success('删除成功')
  await loadCases()
}

async function runSelectedCases() {
  if (!selectedEnvId.value && environments.value.length) {
    selectedEnvId.value = environments.value[0].id
  }
  if (!selectedEnvId.value) {
    window.$message?.warning('请先在页面顶部选择或新建测试环境')
    openAddEnvModal()
    return
  }
  executing.value = true
  try {
    const { data } = await api.executeApiTestCases({
      caseIds: checkedCaseIds.value,
      environmentId: selectedEnvId.value,
      apiId: selectedApiId.value || undefined,
    })
    window.$message?.success(`执行完成：通过率 ${data.passRate}%`)
    checkedCaseIds.value = []
    activeTab.value = 'runs'
    await loadRuns()
    if (data?.id) openRunDetail(data.id)
  } finally {
    executing.value = false
  }
}

async function openRunDetail(runId) {
  const { data } = await api.getApiTestRun(runId)
  currentRun.value = data
  runDrawerVisible.value = true
}
</script>

<style scoped>
.testing-page {
  width: 100%;
  max-width: none;
  box-sizing: border-box;
}

.api-toolbar {
  width: 100%;
  gap: 12px;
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

.api-editor-modal :deep(.n-card-header) {
  padding: 22px 24px 10px;
}

.api-editor-modal :deep(.n-card__content) {
  padding: 0 24px 8px;
}

.api-editor-modal :deep(.n-card__action) {
  padding: 14px 24px 20px;
  border-top: 1px solid var(--border-color);
}

.api-editor-tip {
  margin-bottom: 16px;
  color: var(--text-color-3);
  font-size: 13px;
  line-height: 1.6;
}

.request-basic-grid {
  display: grid;
  grid-template-columns: 140px minmax(0, 1fr);
  gap: 12px;
}

.api-name-field {
  grid-column: 1 / -1;
}

.api-form-section {
  padding: 14px 0;
  border-bottom: 1px solid var(--border-color);
}

.api-form-section.compact {
  padding: 14px 0 12px;
}

.api-form-section:last-child {
  border-bottom: 0;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.section-title {
  margin-bottom: 6px;
  font-size: 15px;
  font-weight: 600;
}

.form-section-label {
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.25;
}

.section-desc {
  color: var(--text-color-3);
  font-size: 13px;
}

.param-editor {
  display: grid;
  gap: 8px;
}

.param-row {
  display: grid;
  grid-template-columns: minmax(120px, 1.2fr) 110px 110px minmax(120px, 1fr) minmax(150px, 1.2fr) auto;
  gap: 8px;
  align-items: center;
}

.param-row.compact {
  grid-template-columns: minmax(140px, 1fr) 110px minmax(160px, 1fr) minmax(180px, 1fr) auto;
  padding: 10px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: rgba(127, 127, 127, 0.03);
}

.param-add-group {
  flex-shrink: 0;
}

.body-type-group {
  margin-top: 8px;
}

.advanced-collapse {
  margin-top: 4px;
}

.advanced-collapse :deep(.n-collapse-item__header) {
  padding: 12px 0;
}

.advanced-collapse :deep(.n-collapse-item__content-inner) {
  padding-top: 0;
}

.advanced-grid {
  display: grid;
  grid-template-columns: minmax(180px, 240px) minmax(260px, 1fr);
  gap: 12px;
}

.advanced-full {
  grid-column: 1 / -1;
}

.debug-modal :deep(.n-card-header) {
  padding: 22px 24px 10px;
}

.debug-modal :deep(.n-card__content) {
  padding: 0 24px 22px;
}

.debug-panel {
  display: grid;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--card-color);
}

.debug-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.debug-title {
  font-size: 16px;
  font-weight: 600;
}

.debug-request-card {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: rgba(127, 127, 127, 0.04);
}

.request-url,
.validate-request-line span {
  min-width: 0;
  font-family: Consolas, Monaco, monospace;
  overflow-wrap: anywhere;
}

.validate-summary {
  display: grid;
  gap: 10px;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--card-color);
}

.validate-request-line {
  display: flex;
  align-items: center;
  gap: 8px;
}

.validate-meta {
  display: flex;
  gap: 16px;
  color: var(--text-color-3);
  font-size: 13px;
}

.response-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  gap: 12px;
}

.debug-block {
  max-height: 360px;
  margin: 0;
  padding: 10px 12px;
  overflow: auto;
  border-radius: 6px;
  background: rgba(127, 127, 127, 0.08);
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.response-block {
  min-height: 180px;
  max-height: 460px;
}

@media (max-width: 900px) {
  .api-toolbar,
  .debug-head {
    align-items: flex-start;
    flex-direction: column;
  }

  .request-basic-grid,
  .param-row,
  .param-row.compact,
  .advanced-grid,
  .debug-request-card,
  .response-grid {
    grid-template-columns: 1fr;
  }
}
</style>


