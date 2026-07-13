<template>
  <n-card class="ai-workbench" :bordered="false">
    <n-space vertical :size="18">
      <section class="workbench-section">
        <div class="section-title">1. 选择需求</div>
        <n-select
          v-model:value="form.requirementId"
          filterable
          clearable
          :options="requirementOptions"
          placeholder="搜索并选择需求"
        />
        <div v-if="selectedRequirement" class="source-summary">
          <n-tag size="small">{{ selectedRequirement.module || '未分组' }}</n-tag>
          <strong>{{ selectedRequirement.title }}</strong>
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
            <n-checkbox-group v-model:value="form.types" class="coverage-group">
              <div class="coverage-row">
                <n-checkbox v-for="item in caseTypeOptions" :key="item.value" :value="item.value">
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
import { caseTypeOptions, llmModelOptions, promptTemplates } from './domain'

const props = defineProps({
  initialRequirementId: {
    type: [String, Number],
    default: null,
  },
  mode: {
    type: String,
    default: 'page',
  },
})

const emit = defineEmits(['generated'])

const generating = ref(false)
const generatingMessage = ref('')
const generateAbortController = ref(null)
const progressLines = ref([])
const requirements = ref([])
const latestGenerated = ref([])
const generateSucceeded = ref(false)
const lastGenerateCount = ref(0)
const coverageReport = ref(null)

const form = reactive({
  requirementId: null,
  templateId: promptTemplates[0].id,
  dedup: true,
  model: 'gpt-4o-mini',
  types: caseTypeOptions.map((item) => item.value),
})

const requirementOptions = computed(() =>
  requirements.value.map((item) => ({
    label: `${item.title}（${item.id}）`,
    value: item.id,
  })),
)

const selectedRequirement = computed(() =>
  requirements.value.find((item) => item.id === form.requirementId),
)

const canGenerate = computed(() => Boolean(form.requirementId) && form.types.length > 0 && !generating.value)
const coverageMissingPoints = computed(() => {
  const report = coverageReport.value || {}
  return [
    ...(report.missingPoints || []),
    ...(report.missingTags || []).map((item) => `缺少 ${item} 覆盖`),
    ...(report.missingRules || []).map((item) => `规则 ${item} 未覆盖`),
  ].filter(Boolean)
})
const canSupplementCoverage = computed(() => Boolean(form.requirementId) && coverageMissingPoints.value.length > 0 && !generating.value)

watch(
  () => props.initialRequirementId,
  (value) => {
    if (value) form.requirementId = value
  },
)

onMounted(loadPageData)

async function loadPageData() {
  const [reqRes, selectedId] = await Promise.all([api.getTestingRequirements(), api.getTestingSelectedRequirementId()])
  requirements.value = reqRes.data || []
  const preferred = props.initialRequirementId || selectedId
  if (preferred && requirementOptions.value.find((item) => item.value === preferred)) {
    form.requirementId = preferred
  } else if (!form.requirementId && requirements.value.length) {
    form.requirementId = requirements.value[0].id
  }
}

function logGenerateCaseContext(requirement, fromFeedback) {
  const template = promptTemplates.find((item) => item.id === form.templateId)
  console.groupCollapsed('%c[AI 生成测试用例] 输入上下文', 'color:#1a365d;font-weight:600')
  console.log({
    requirementId: form.requirementId,
    title: requirement.title || '',
    module: requirement.module || '',
    content: requirement.content || '',
    promptTemplateId: form.templateId,
    promptTemplateName: template?.name || '',
    dedup: form.dedup,
    model: form.model,
    caseTypes: [...form.types],
    fromFeedback,
  })
  console.groupEnd()
}

async function generate(fromFeedback = false, supplementHints = []) {
  if (!form.requirementId) {
    window.$message?.warning('请先选择需求')
    return
  }
  if (!form.types.length) {
    window.$message?.warning('请至少选择一个覆盖范围')
    return
  }
  const requirement = requirements.value.find((item) => item.id === form.requirementId) || {}
  latestGenerated.value = []
  generateSucceeded.value = false
  coverageReport.value = null
  generating.value = true
  generatingMessage.value = 'AI 正在生成用例，请稍候...'
  progressLines.value = ['AI 正在生成用例，请稍候...']
  const controller = new AbortController()
  generateAbortController.value = controller
  try {
    logGenerateCaseContext(requirement, fromFeedback)
    const { data } = await api.generateTestingCases(
      {
        requirementId: form.requirementId,
        title: requirement.title || '',
        module: requirement.module || '',
        content: requirement.content || '',
        functionPoints: requirement.functionPoints || '',
        businessRules: requirement.businessRules || '',
        riskPoints: requirement.riskPoints || '',
        templateId: form.templateId,
        dedup: form.dedup,
        model: form.model,
        types: form.types,
        fromFeedback,
        supplementHints,
      },
      {
        signal: controller.signal,
        onProgress: ({ current, total, point, message, stage, functionPointCount, ruleCount }) => {
          if (stage === 'parse_start') {
            progressLines.value = ['正在解析需求...']
            return
          }
          if (stage === 'parse_done') {
            progressLines.value = [...progressLines.value, `已识别 ${functionPointCount || 0} 个功能点`]
            return
          }
          if (stage === 'rules_done') {
            progressLines.value = [...progressLines.value, `已提取 ${ruleCount || 0} 条业务规则`]
            return
          }
          if (stage === 'generate_running') {
            progressLines.value = [...progressLines.value, '正在生成测试用例...']
            return
          }
          if (message) {
            generatingMessage.value = message
            progressLines.value = [message]
            return
          }
          generatingMessage.value = `AI 正在基于功能点 ${current}/${total} 生成：${point}`
          progressLines.value = [generatingMessage.value]
        },
      },
    )
    const result = Array.isArray(data) ? { cases: data, coverageReport: null } : data || {}
    latestGenerated.value = result.cases || []
    coverageReport.value = result.coverageReport || null
    lastGenerateCount.value = latestGenerated.value.length
    generateSucceeded.value = lastGenerateCount.value > 0
    await api.setTestingSelectedRequirementId(form.requirementId)
    emit('generated', { requirementId: form.requirementId, count: lastGenerateCount.value })
    window.$message?.success(`生成完成，${lastGenerateCount.value} 条用例已进入待采纳池`)
  } catch (error) {
    if (error?.code === 'ERR_CANCELED') {
      window.$message?.warning('已取消生成')
      return
    }
    throw error
  } finally {
    generating.value = false
    generatingMessage.value = ''
    progressLines.value = []
    generateAbortController.value = null
  }
}

function handleGenerate() {
  return generate(false)
}

function handleSupplementCoverage() {
  return generate(true, coverageMissingPoints.value)
}

function handleCancelGenerate() {
  generateAbortController.value?.abort()
}

function goPendingPool() {
  emit('generated', { requirementId: form.requirementId, count: lastGenerateCount.value, openPool: true })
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

.source-summary strong {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
  min-width: 280px;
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
