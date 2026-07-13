/**
 * 测试平台统一仓储入口：页面与 api/index 只依赖本模块。
 * 切换 VITE_TESTING_STORAGE=api 即走后端 REST（后期后端 TESTING_STORAGE=database 即可落库）。
 */
import { lStorage } from '@/utils'
import {
  AI_TASK_STATUS,
  AI_TASK_TYPE,
  CASE_REVIEW_STATUS,
  CASE_TYPE,
  REQUIREMENT_STATUS,
} from './domain'
import { getTestingStorageAdapter } from './repositories'
import {
  generateCasesPipeline,
  isCanceledError,
  parseRequirementLlm,
  splitFunctionPoints,
} from './repositories/llm.client'
import { createId, nowISO, ok, SELECTED_REQUIREMENT_KEY } from './repositories/utils'

const storage = () => getTestingStorageAdapter()

export const testingRepository = {
  getPromptTemplates() {
    return storage().getPromptTemplates()
  },

  getSelectedRequirementId() {
    return lStorage.get(SELECTED_REQUIREMENT_KEY) || null
  },

  setSelectedRequirementId(requirementId) {
    lStorage.set(SELECTED_REQUIREMENT_KEY, requirementId || '')
    return ok(true)
  },

  getRequirements(params = {}) {
    return storage().listRequirements(params)
  },

  createRequirement(payload) {
    return storage().createRequirement(payload)
  },

  updateRequirement(payload) {
    return storage().updateRequirement(payload)
  },

  removeRequirement(id) {
    return storage().deleteRequirement(id)
  },

  markRequirementStatus(id, status) {
    return storage().updateRequirement({ id, status })
  },

  parseRequirement(payload = {}, options = {}) {
    return parseRequirementLlm(payload, options)
  },

  async generateCases(payload, options = {}) {
    const types = payload.types?.length
      ? payload.types
      : [CASE_TYPE.FUNCTIONAL, CASE_TYPE.EXCEPTION, CASE_TYPE.BOUNDARY, CASE_TYPE.PERMISSION]

    let requirement = null
    try {
      const reqRes = await storage().getRequirement(payload.requirementId)
      requirement = reqRes.data
    } catch {
      requirement = null
    }
    if (!requirement) {
      const listRes = await storage().listRequirements()
      requirement =
        (listRes.data || []).find((item) => item.id === payload.requirementId) || {
          id: payload.requirementId,
          title: payload.title || '未命名需求',
          module: payload.module || '',
          content: payload.content || '',
          functionPoints: payload.functionPoints || '',
          businessRules: payload.businessRules || '',
          riskPoints: payload.riskPoints || '',
        }
    }

    const timestamp = nowISO()
    const batchId = createId('BATCH')
    let generated = []
    let taskId = ''
    let coverageReport = null

    try {
      const taskRes = await storage().createAiTask?.({
        taskType: AI_TASK_TYPE.FUNCTION_CASE_GENERATE,
        sourceType: 'requirement',
        sourceId: requirement.id,
        sourceTitle: requirement.title,
        inputSnapshot: {
          requirementId: requirement.id,
          title: requirement.title,
          model: payload.model,
          types,
          supplementHints: payload.supplementHints || [],
        },
      })
      taskId = taskRes?.data?.id || ''
    } catch (error) {
      console.warn('[AI task] create failed:', error)
    }

    try {
      let functionPoints = requirement.functionPoints || payload.functionPoints || ''
      let businessRules = requirement.businessRules || payload.businessRules || ''
      let riskPoints = requirement.riskPoints || payload.riskPoints || ''
      const supplementHints = Array.isArray(payload.supplementHints) ? payload.supplementHints.filter(Boolean) : []

      if (!functionPoints && !businessRules && !riskPoints) {
        options.onProgress?.({ stage: 'parse_start', message: '解析中...' })
        const parseResult = await parseRequirementLlm(
          {
            title: requirement.title,
            module: requirement.module,
            content: requirement.content,
          },
          { signal: options.signal },
        )
        functionPoints = (parseResult.data?.functionPoints || []).join('\n')
        businessRules = (parseResult.data?.businessRules || []).join('\n')
        riskPoints = (parseResult.data?.riskPoints || []).join('\n')
      }

      options.onProgress?.({ stage: 'parse_start', message: '解析中...' })
      const pipelineData = await generateCasesPipeline(
        {
          requirementId: requirement.id,
          title: requirement.title,
          module: requirement.module,
          content: requirement.content,
          model: payload.model,
          functionPoints,
          businessRules,
          riskPoints: [riskPoints, supplementHints.length ? `补充生成缺口：\n${supplementHints.map((item) => `- ${item}`).join('\n')}` : '']
            .filter(Boolean)
            .join('\n'),
          templateId: payload.templateId,
          dedup: payload.dedup,
          caseCount: payload.caseCount,
          types,
          fromFeedback: payload.fromFeedback,
        },
        options,
      )

      const transcript = pipelineData.llmTranscript
      if (Array.isArray(transcript) && transcript.length) {
        console.groupCollapsed('[LLM] 每次请求发给模型的内容（system + user）')
        transcript.forEach((row, idx) => {
          const label = row.step || `round_${idx + 1}`
          console.groupCollapsed(`#${idx + 1} ${label}${row.model ? ` | model=${row.model}` : ''}`)
          console.log('system', row.system)
          console.log('user', row.user)
          console.groupEnd()
        })
        console.groupEnd()
      }

      const merged = pipelineData.cases || []
      coverageReport = pipelineData.coverageReport || null
      options.onProgress?.({
        stage: 'parse_done',
        functionPointCount: (pipelineData.functionPoints || []).length,
      })
      options.onProgress?.({
        stage: 'rules_done',
        ruleCount: (pipelineData.businessRules || []).length,
      })
      options.onProgress?.({ stage: 'generate_running', message: '正在生成测试用例...' })

      await storage().persistRequirementAfterGenerate(requirement, pipelineData, timestamp)

      generated = merged.map((item, index) => ({
        id: item.id || createId('TC'),
        batchId,
        requirementId: requirement.id,
        title: item.title || `${requirement.title} - ${types[index % types.length]} - ${index + 1}`,
        testPoint: item.testPoint || item.title || '',
        precondition: item.precondition || '系统服务正常，测试账号可用',
        steps: item.steps || `1. 根据需求“${requirement.title}”准备环境\n2. 执行场景操作`,
        expectedResult: item.expectedResult || '系统返回符合业务规则的结果',
        type: item.type || types[index % types.length],
        caseLevel: item.caseLevel || 'P1',
        coverageTags: item.coverageTags || [],
        coverRules: item.coverRules || [],
        reviewStatus: CASE_REVIEW_STATUS.PENDING,
        qualityScore: item.qualityScore ?? Math.max(60, 92 - index * 5),
        source: payload.fromFeedback ? 'feedback' : 'ai',
        createdAt: timestamp,
        updatedAt: timestamp,
      }))
      await storage().savePendingCaseBatch?.({
        batchId,
        taskId,
        sourceType: 'requirement',
        sourceId: requirement.id,
        sourceTitle: requirement.title,
        cases: generated,
        caseCount: generated.length,
          coverageReport,
        createdAt: timestamp,
      }).catch((error) => {
        console.warn('[pending case batch] save failed:', error)
      })
      if (taskId) {
        await storage().updateAiTask?.({
          id: taskId,
          status: AI_TASK_STATUS.SUCCESS,
          outputCount: generated.length,
          outputSnapshot: { batchId, caseCount: generated.length, coverageReport },
        })
      }
    } catch (error) {
      if (isCanceledError(error)) throw error
      if (taskId) {
        await storage().updateAiTask?.({
          id: taskId,
          status: AI_TASK_STATUS.FAILED,
          errorMessage: error?.message || String(error),
        })
      }
      console.error('[LLM][generate-cases] error:', error)
      throw error
    }

    return ok({
      cases: generated,
      coverageReport,
      batchId,
    })
  },

  adoptGeneratedCases(payload = {}) {
    return storage().adoptCases(payload)
  },

  getCases(params = {}) {
    return storage().listCases(params)
  },

  updateCase(payload) {
    return storage().updateCase(payload)
  },

  removeCase(id) {
    return storage().deleteCase(id)
  },

  reviewCase(payload) {
    return storage().reviewCase(payload)
  },

  getReviewRecords(caseId) {
    return storage().listReviewRecords(caseId)
  },

  saveExecutionFeedback(payload) {
    return storage().saveFeedback(payload)
  },

  getFeedbackItems(params = {}) {
    return storage().listFeedback(params)
  },

  getTraceability() {
    return storage().traceability()
  },

  getPendingCaseBatches(params = {}) {
    return storage().listPendingCaseBatches?.(params) || ok([])
  },

  removePendingCaseBatch(id) {
    return storage().deletePendingCaseBatch?.(id) || ok(true)
  },

  prunePendingCaseBatch(batchId, adoptedCases = []) {
    return storage().prunePendingCaseBatch?.(batchId, adoptedCases) || ok(null)
  },

  createAiTask(payload = {}) {
    return storage().createAiTask?.(payload) || ok(null)
  },

  updateAiTask(payload = {}) {
    return storage().updateAiTask?.(payload) || ok(null)
  },

  getAiTasks(params = {}) {
    return storage().listAiTasks?.(params) || ok([])
  },
}

/** @deprecated 请使用 testingRepository */
export const testingService = testingRepository
