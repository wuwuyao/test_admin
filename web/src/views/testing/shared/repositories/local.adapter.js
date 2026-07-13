import { lStorage } from '@/utils'
import {
  CASE_REVIEW_STATUS,
  CASE_TYPE,
  EXECUTION_RESULT,
  FEEDBACK_CATEGORY,
  REQUIREMENT_STATUS,
} from '../domain'
import { createId, nowISO, ok, TESTING_STORAGE_KEY } from './utils'

function prunePendingBatchesAfterAdopt(state, adoptedCases = []) {
  const byBatch = new Map()
  adoptedCases.forEach((item) => {
    const batchId = item.batchId
    if (!batchId) return
    if (!byBatch.has(batchId)) byBatch.set(batchId, [])
    byBatch.get(batchId).push(item)
  })
  for (const [batchId, adopted] of byBatch.entries()) {
    const batch = (state.pendingCaseBatches || []).find((entry) => entry.id === batchId)
    if (!batch) continue
    const adoptedIds = new Set(adopted.map((item) => item.id).filter(Boolean))
    const adoptedKeys = new Set(adopted.map((item) => item._key).filter(Boolean))
    batch.cases = (batch.cases || []).filter((caseItem) => {
      if (caseItem.id && adoptedIds.has(caseItem.id)) return false
      if (caseItem._key && adoptedKeys.has(caseItem._key)) return false
      return true
    })
    batch.caseCount = batch.cases.length
  }
  state.pendingCaseBatches = (state.pendingCaseBatches || []).filter((batch) => (batch.cases || []).length > 0)
}

function createSeedState() {
  const createdAt = nowISO()
  const requirementId = createId('REQ')
  const caseId = createId('TC')
  return {
    requirements: [
      {
        id: requirementId,
        title: '登录支持双因子认证',
        module: '认证模块',
        sourceType: 'text',
        content: '用户登录需要支持账号密码 + 验证码，连续失败5次需触发风控拦截。',
        businessRules: '验证码5分钟有效；连续失败5次锁定30分钟。',
        riskPoints: '验证码重放；并发登录；权限绕过。',
        status: REQUIREMENT_STATUS.PARSED,
        promptTemplateId: 'template-default-v1',
        createdAt,
        updatedAt: createdAt,
      },
    ],
    cases: [
      {
        id: caseId,
        batchId: createId('BATCH'),
        requirementId,
        title: '登录成功应返回token',
        precondition: '用户账号可用且未锁定',
        steps: '1. 输入正确账号密码与验证码\n2. 点击登录',
        expectedResult: '返回token并跳转首页',
        type: CASE_TYPE.FUNCTIONAL,
        reviewStatus: CASE_REVIEW_STATUS.PENDING,
        qualityScore: 85,
        source: 'ai',
        createdAt,
        updatedAt: createdAt,
      },
    ],
    pendingCaseBatches: [],
    aiTasks: [],
    reviewRecords: [],
    feedbackItems: [],
    executionRecords: [
      {
        id: createId('EXEC'),
        caseId,
        requirementId,
        result: EXECUTION_RESULT.PASSED,
        category: FEEDBACK_CATEGORY.STEP_ERROR,
        remark: '初始样例数据',
        createdAt,
      },
    ],
  }
}

function normalizeState(state) {
  if (!state) return state
  if (state.generatedCases && !state.cases) {
    state.cases = state.generatedCases
  }
  state.pendingCaseBatches = state.pendingCaseBatches || []
  state.aiTasks = state.aiTasks || []
  return state
}

function getState() {
  const raw = lStorage.get(TESTING_STORAGE_KEY)
  if (raw?.requirements) return normalizeState(raw)
  const seedState = createSeedState()
  lStorage.set(TESTING_STORAGE_KEY, seedState)
  return seedState
}

function saveState(state) {
  lStorage.set(TESTING_STORAGE_KEY, state)
}

/** @type {import('./types').TestingStorageAdapter} */
export const localTestingAdapter = {
  async getPromptTemplates() {
    const { promptTemplates } = await import('../domain')
    return ok(promptTemplates)
  },

  async listRequirements(params = {}) {
    const state = getState()
    const { keyword = '', status = null } = params
    const list = state.requirements
      .filter((item) => {
        const hitKeyword =
          !keyword ||
          item.title.includes(keyword) ||
          item.module.includes(keyword) ||
          item.content.includes(keyword)
        const hitStatus = !status || item.status === status
        return hitKeyword && hitStatus
      })
      .sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : -1))
    return ok(list)
  },

  async getRequirement(id) {
    const state = getState()
    const item = state.requirements.find((r) => r.id === id)
    return ok(item || null)
  },

  async createRequirement(payload) {
    const state = getState()
    const timestamp = nowISO()
    const entity = {
      id: createId('REQ'),
      status: REQUIREMENT_STATUS.DRAFT,
      promptTemplateId: 'template-default-v1',
      ...payload,
      createdAt: timestamp,
      updatedAt: timestamp,
    }
    state.requirements.push(entity)
    saveState(state)
    return ok(entity)
  },

  async updateRequirement(payload) {
    const state = getState()
    const idx = state.requirements.findIndex((item) => item.id === payload.id)
    if (idx < 0) return ok(null)
    state.requirements[idx] = {
      ...state.requirements[idx],
      ...payload,
      updatedAt: nowISO(),
    }
    saveState(state)
    return ok(state.requirements[idx])
  },

  async deleteRequirement(id) {
    const state = getState()
    state.requirements = state.requirements.filter((item) => item.id !== id)
    saveState(state)
    return ok(true)
  },

  async listCases(params = {}) {
    const state = getState()
    const { keyword = '', reviewStatus = null, requirementId = null } = params
    const list = (state.cases || state.generatedCases || [])
      .filter((item) => {
        const hitKeyword = !keyword || item.title.includes(keyword)
        const hitStatus = !reviewStatus || item.reviewStatus === reviewStatus
        const hitRequirement = !requirementId || item.requirementId === requirementId
        return hitKeyword && hitStatus && hitRequirement
      })
      .sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : -1))
    return ok(list)
  },

  async adoptCases(payload = {}) {
    const state = getState()
    const { requirementId, cases = [], dedup = true } = payload
    if (!cases.length) return ok([])
    const timestamp = nowISO()
    const batchId = createId('BATCH')
    if (!state.cases) state.cases = state.generatedCases || []
    const normalized = cases.map((item, index) => ({
      id: item.id || createId('TC'),
      batchId,
      requirementId: item.requirementId || requirementId,
      title: item.title || `未命名用例-${index + 1}`,
      precondition: item.precondition || '',
      steps: item.steps || '',
      expectedResult: item.expectedResult || '',
      type: item.type || CASE_TYPE.FUNCTIONAL,
      caseLevel: item.caseLevel || 'P1',
      reviewStatus: item.reviewStatus || CASE_REVIEW_STATUS.PENDING,
      qualityScore: item.qualityScore ?? 80,
      testResult: item.testResult ?? null,
      source: item.source || 'ai',
      createdAt: timestamp,
      updatedAt: timestamp,
    }))
    state.cases = dedup
      ? state.cases.concat(normalized.filter((item) => !state.cases.find((e) => e.title === item.title)))
      : state.cases.concat(normalized)
    state.generatedCases = state.cases
    prunePendingBatchesAfterAdopt(state, cases)
    saveState(state)
    return ok(normalized)
  },

  async savePendingCaseBatch(payload = {}) {
    const state = getState()
    const timestamp = nowISO()
    const batch = {
      id: payload.batchId || createId('BATCH'),
      taskId: payload.taskId || '',
      sourceType: payload.sourceType || 'requirement',
      sourceId: payload.sourceId || payload.requirementId,
      sourceTitle: payload.sourceTitle || '',
      cases: payload.cases || [],
      caseCount: payload.caseCount ?? payload.cases?.length ?? 0,
      createdAt: payload.createdAt || timestamp,
    }
    state.pendingCaseBatches = [batch, ...(state.pendingCaseBatches || []).filter((item) => item.id !== batch.id)]
    saveState(state)
    return ok(batch)
  },

  async listPendingCaseBatches(params = {}) {
    const state = getState()
    const { requirementId } = params
    const list = (state.pendingCaseBatches || [])
      .filter((item) => !requirementId || item.sourceId === requirementId)
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1))
    return ok(list)
  },

  async deletePendingCaseBatch(id) {
    const state = getState()
    state.pendingCaseBatches = (state.pendingCaseBatches || []).filter((item) => item.id !== id)
    saveState(state)
    return ok(true)
  },

  async prunePendingCaseBatch(batchId, adoptedCases = []) {
    const state = getState()
    const batch = (state.pendingCaseBatches || []).find((item) => item.id === batchId)
    if (!batch) return ok(null)
    const adoptedIds = new Set(adoptedCases.map((item) => item.id).filter(Boolean))
    const adoptedKeys = new Set(adoptedCases.map((item) => item._key).filter(Boolean))
    batch.cases = (batch.cases || []).filter((item) => {
      if (item.id && adoptedIds.has(item.id)) return false
      if (item._key && adoptedKeys.has(item._key)) return false
      return true
    })
    batch.caseCount = batch.cases.length
    if (!batch.cases.length) {
      state.pendingCaseBatches = state.pendingCaseBatches.filter((item) => item.id !== batchId)
    }
    saveState(state)
    return ok(batch)
  },

  async createAiTask(payload = {}) {
    const state = getState()
    const timestamp = nowISO()
    const task = {
      id: createId('AITASK'),
      status: 'running',
      outputCount: 0,
      durationMs: 0,
      ...payload,
      createdAt: timestamp,
      updatedAt: timestamp,
    }
    state.aiTasks = [task, ...(state.aiTasks || [])]
    saveState(state)
    return ok(task)
  },

  async updateAiTask(payload = {}) {
    const state = getState()
    const idx = (state.aiTasks || []).findIndex((item) => item.id === payload.id)
    if (idx < 0) return ok(null)
    state.aiTasks[idx] = { ...state.aiTasks[idx], ...payload, updatedAt: nowISO() }
    saveState(state)
    return ok(state.aiTasks[idx])
  },

  async listAiTasks(params = {}) {
    const state = getState()
    const { status = null, taskType = null } = params
    const list = (state.aiTasks || [])
      .filter((item) => (!status || item.status === status) && (!taskType || item.taskType === taskType))
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1))
    return ok(list)
  },

  async updateCase(payload) {
    const state = getState()
    const cases = state.cases || state.generatedCases || []
    const idx = cases.findIndex((item) => item.id === payload.id)
    if (idx < 0) return ok(null)
    cases[idx] = { ...cases[idx], ...payload, updatedAt: nowISO() }
    state.cases = cases
    state.generatedCases = cases
    saveState(state)
    return ok(cases[idx])
  },

  async deleteCase(id) {
    const state = getState()
    const cases = state.cases || state.generatedCases || []
    state.cases = cases.filter((item) => item.id !== id)
    state.generatedCases = state.cases
    saveState(state)
    return ok(true)
  },

  async reviewCase(payload) {
    const state = getState()
    const cases = state.cases || state.generatedCases || []
    const idx = cases.findIndex((item) => item.id === payload.caseId)
    if (idx < 0) return ok(null)
    cases[idx].reviewStatus = payload.status
    cases[idx].updatedAt = nowISO()
    state.reviewRecords = state.reviewRecords || []
    state.reviewRecords.push({
      id: createId('RVW'),
      caseId: payload.caseId,
      status: payload.status,
      reviewer: payload.reviewer || '当前用户',
      comment: payload.comment || '',
      createdAt: nowISO(),
    })
    state.cases = cases
    state.generatedCases = cases
    saveState(state)
    return ok(cases[idx])
  },

  async listReviewRecords(caseId) {
    const state = getState()
    const list = (state.reviewRecords || []).filter((item) => item.caseId === caseId)
    return ok(list)
  },

  async saveFeedback(payload) {
    const state = getState()
    const item = { id: createId('FB'), createdAt: nowISO(), ...payload }
    state.feedbackItems = state.feedbackItems || []
    state.feedbackItems.push(item)
    state.executionRecords = state.executionRecords || []
    state.executionRecords.push({
      id: createId('EXEC'),
      createdAt: nowISO(),
      caseId: payload.caseId,
      requirementId: payload.requirementId,
      result: payload.result,
      category: payload.category,
      remark: payload.remark,
    })
    saveState(state)
    return ok(item)
  },

  async listFeedback(params = {}) {
    const state = getState()
    const list = params.requirementId
      ? (state.feedbackItems || []).filter((item) => item.requirementId === params.requirementId)
      : state.feedbackItems || []
    return ok([...list].sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1)))
  },

  async traceability() {
    const state = getState()
    const cases = state.cases || state.generatedCases || []
    const rows = state.requirements.map((req) => {
      const reqCases = cases.filter((item) => item.requirementId === req.id)
      const reviewed = reqCases.filter((item) => item.reviewStatus !== CASE_REVIEW_STATUS.PENDING)
      const feedbacks = (state.feedbackItems || []).filter((item) => item.requirementId === req.id)
      return {
        requirementId: req.id,
        requirementTitle: req.title,
        requirementStatus: req.status,
        caseCount: reqCases.length,
        reviewedCount: reviewed.length,
        feedbackCount: feedbacks.length,
        latestUpdatedAt: req.updatedAt,
      }
    })
    return ok(rows)
  },

  /** 生成流程写回需求解析结果与状态 */
  async persistRequirementAfterGenerate(requirement, pipelineData, timestamp) {
    const state = getState()
    const idx = state.requirements.findIndex((item) => item.id === requirement.id)
    if (idx < 0) return
    if (pipelineData.functionPoints?.length) {
      state.requirements[idx].functionPoints = pipelineData.functionPoints.map((x) => `- ${x}`).join('\n')
    }
    if (pipelineData.businessRules?.length) {
      state.requirements[idx].businessRules = pipelineData.businessRules.map((x) => `- ${x}`).join('\n')
    }
    if (pipelineData.riskPoints?.length) {
      state.requirements[idx].riskPoints = pipelineData.riskPoints.map((x) => `- ${x}`).join('\n')
    }
    state.requirements[idx].status = REQUIREMENT_STATUS.GENERATED
    state.requirements[idx].updatedAt = timestamp
    saveState(state)
  },
}
