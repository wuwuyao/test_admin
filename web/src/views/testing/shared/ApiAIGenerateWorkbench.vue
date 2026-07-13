<template>
  <n-card class="ai-workbench" :bordered="false">
    <n-space vertical :size="18">
      <section class="workbench-section">
        <div class="section-title">1. 选择接口</div>
        <n-select
          v-model:value="form.apiId"
          filterable
          clearable
          :options="apiOptions"
          placeholder="搜索并选择接口"
          @update:value="loadSelectedApi"
        />
        <div v-if="selectedApi" class="source-summary">
          <n-tag size="small" :type="methodTagType[selectedApi.method] || 'default'">{{ selectedApi.method }}</n-tag>
          <strong>{{ selectedApi.name }}</strong>
          <span class="api-path">{{ selectedApi.path }}</span>
        </div>
      </section>

      <section class="workbench-section">
        <div class="section-title">2. 设置模型和覆盖范围</div>
        <div class="setting-action-row">
          <div class="setting-inline-row">
            <div class="setting-item">
              <span class="setting-label">LLM 模型</span>
              <n-select v-model:value="form.model" :options="llmModelOptions" style="width: 220px" />
            </div>
            <n-checkbox-group :value="selectedScenarios" class="coverage-group" @update:value="updateScenarios">
              <div class="coverage-row">
                <n-checkbox v-for="item in scenarioOptions" :key="item.key" :value="item.key">
                  {{ item.label }}
                </n-checkbox>
              </div>
            </n-checkbox-group>
          </div>
          <n-space class="generate-actions">
            <n-button type="primary" :loading="generating" :disabled="!canGenerate" @click="handleGenerate">
              {{ generateSucceeded ? '重新生成' : '生成用例' }}
            </n-button>
            <n-button v-if="generating" @click="handleCancelGenerate">取消</n-button>
            <n-button v-if="generateSucceeded" secondary type="primary" @click="goPendingPool">
              去待采纳池处理
            </n-button>
          </n-space>
        </div>

        <n-alert v-if="generating" type="info" :bordered="false" class="progress-box">
          <n-space vertical :size="4">
            <div v-for="(line, idx) in progressLines" :key="idx">{{ line }}</div>
          </n-space>
        </n-alert>

        <n-alert v-if="coverageReport" type="success" :bordered="false" class="coverage-report">
          <n-space vertical :size="10">
            <div class="coverage-head">
              <strong>覆盖率评分：{{ coverageReport.score ?? '-' }}</strong>
              <span>用例数：{{ coverageReport.caseCount ?? lastGenerateCount }}</span>
            </div>
            <div v-if="coverageReport.coveredTags?.length" class="tag-row">
              <span class="summary-label">已覆盖</span>
              <n-tag v-for="tag in coverageReport.coveredTags" :key="tag" size="small" round>{{ tag }}</n-tag>
            </div>
            <div v-if="coverageReport.missingTags?.length" class="tag-row">
              <span class="summary-label">缺失维度</span>
              <n-tag v-for="tag in coverageReport.missingTags" :key="tag" size="small" type="warning" round>{{ tag }}</n-tag>
            </div>
            <div v-if="coverageMissingPoints.length" class="missing-list">
              <div class="summary-label">缺口点</div>
              <div v-for="item in coverageMissingPoints" :key="item">- {{ item }}</div>
            </div>
            <n-button
              v-if="canSupplementCoverage"
              secondary
              type="primary"
              :loading="generating"
              @click="handleSupplementCoverage"
            >
              根据缺口补充生成
            </n-button>
          </n-space>
        </n-alert>
      </section>
    </n-space>
  </n-card>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import api from '@/api'
import { llmModelOptions } from './domain'
import { methodTagType } from '../api-test/shared/domain'

const props = defineProps({
  initialApiId: {
    type: [String, Number],
    default: null,
  },
  mode: {
    type: String,
    default: 'page',
  },
})

const emit = defineEmits(['generated'])

const apis = ref([])
const selectedApi = ref(null)
const generating = ref(false)
const generateAbortController = ref(null)
const progressLines = ref([])
const generateSucceeded = ref(false)
const lastGenerateCount = ref(0)
const coverageReport = ref(null)

const form = reactive({
  apiId: null,
  model: 'gpt-4o-mini',
  includeNegative: true,
  includeBoundary: true,
  includeAuth: true,
  includeBusiness: true,
})

const scenarioOptions = [
  { key: 'includeNegative', label: '异常用例' },
  { key: 'includeBoundary', label: '边界用例' },
  { key: 'includeAuth', label: '权限用例' },
  { key: 'includeBusiness', label: '业务规则' },
]

const apiOptions = computed(() =>
  apis.value.map((item) => ({
    label: `${item.name}（${item.method} ${item.path}）`,
    value: item.id,
  })),
)

const selectedScenarios = computed(() => scenarioOptions.filter((item) => form[item.key]).map((item) => item.key))
const canGenerate = computed(() => Boolean(form.apiId) && selectedScenarios.value.length > 0 && !generating.value)
const coverageMissingPoints = computed(() => {
  const report = coverageReport.value || {}
  return [
    ...(report.missingPoints || []),
    ...(report.missingTags || []).map((item) => `缺少 ${item} 覆盖`),
  ].filter(Boolean)
})
const canSupplementCoverage = computed(() => Boolean(form.apiId) && coverageMissingPoints.value.length > 0 && !generating.value)
watch(
  () => props.initialApiId,
  (value) => {
    if (value) {
      form.apiId = value
      loadSelectedApi()
    }
  },
)

onMounted(loadData)

async function loadData() {
  const { data } = await api.getApiDefinitions()
  apis.value = data || []
  if (props.initialApiId) form.apiId = props.initialApiId
  if (!form.apiId && apis.value.length) form.apiId = apis.value[0].id
  await loadSelectedApi()
}

async function loadSelectedApi() {
  if (!form.apiId) {
    selectedApi.value = null
    return
  }
  const { data } = await api.getApiDefinition(form.apiId)
  selectedApi.value = data
}

function updateScenarios(keys) {
  const selected = new Set(keys)
  scenarioOptions.forEach((item) => {
    form[item.key] = selected.has(item.key)
  })
}

function resolveCaseCount() {
  const selected = selectedScenarios.value.length || 1
  return Math.min(20, Math.max(4, selected * 2))
}

async function generate(supplementHints = []) {
  if (!form.apiId) {
    window.$message?.warning('请先选择接口')
    return
  }
  if (!selectedScenarios.value.length) {
    window.$message?.warning('请至少选择一个覆盖范围')
    return
  }

  generating.value = true
  generateSucceeded.value = false
  coverageReport.value = null
  progressLines.value = ['AI 正在生成接口测试用例，请稍候...']
  const controller = new AbortController()
  generateAbortController.value = controller

  try {
    const { data } = await api.generateApiTestCases(
      form.apiId,
      {
        apiId: form.apiId,
        model: form.model,
        caseCount: resolveCaseCount(),
        includePositive: false,
        includeNegative: form.includeNegative,
        includeBoundary: form.includeBoundary,
        includeAuth: form.includeAuth,
        includeBusiness: form.includeBusiness,
        supplementHints,
      },
      { signal: controller.signal },
    )
    const result = Array.isArray(data) ? { cases: data, coverageReport: null } : data || {}
    const generatedCases = result.cases || []
    coverageReport.value = result.coverageReport || null
    const count = generatedCases.length
    lastGenerateCount.value = count
    generateSucceeded.value = count > 0
    emit('generated', { apiId: form.apiId, count })
    window.$message?.success(`生成完成，${count} 条接口用例已进入待采纳池`)
  } catch (error) {
    if (error?.code === 'ERR_CANCELED') {
      window.$message?.warning('已取消生成')
      return
    }
    throw error
  } finally {
    generating.value = false
    progressLines.value = []
    generateAbortController.value = null
  }
}

function handleGenerate() {
  return generate([])
}

function handleSupplementCoverage() {
  return generate(coverageMissingPoints.value)
}

function handleCancelGenerate() {
  generateAbortController.value?.abort()
}

function goPendingPool() {
  emit('generated', { apiId: form.apiId, count: lastGenerateCount.value, openPool: true })
}
</script>

<style scoped>
.ai-workbench {
  width: 100%;
  max-width: none;
}

.ai-workbench :deep(.n-card__content) {
  padding-top: 8px;
}

.workbench-section {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.workbench-section:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.section-title {
  margin-bottom: 10px;
  font-size: 15px;
  font-weight: 600;
}

.source-summary {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: rgba(127, 127, 127, 0.06);
}

.source-summary strong,
.api-path {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.api-path {
  color: var(--text-color-3);
  font-family: Consolas, Monaco, monospace;
}

.setting-inline-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
  gap: 12px 28px;
}

.setting-action-row {
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  gap: 14px;
}

.coverage-group {
  flex: 1;
  min-width: 240px;
}

.coverage-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px 28px;
}

.setting-item {
  display: flex;
  align-items: center;
  gap: 10px;
}

.setting-label,
.summary-label {
  color: var(--text-color-2);
  white-space: nowrap;
}

.generate-actions {
  flex: 0 0 auto;
  justify-content: flex-start;
}

.progress-box {
  margin-top: 12px;
}

.coverage-report {
  margin-top: 12px;
}

.coverage-head,
.tag-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.missing-list {
  display: grid;
  gap: 4px;
  line-height: 1.5;
}

@media (max-width: 900px) {
  .setting-action-row {
    display: flex;
    align-items: flex-start;
    flex-direction: column;
  }

  .generate-actions {
    justify-content: flex-start;
  }
}
</style>
