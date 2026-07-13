import { isApiAutoApiMode } from './storage/config'
import { getApiTestingRuntimeAdapter, getApiTestingStorageAdapter } from './repositories'
import { API_TESTING_STORAGE_KEY, createId } from './repositories/utils'
import { lStorage } from '@/utils'
import { testingRepository } from '@/views/testing/shared/testing-repository'
import { AI_TASK_STATUS, AI_TASK_TYPE } from '@/views/testing/shared/domain'

const storage = () => getApiTestingStorageAdapter()
const runtime = () => getApiTestingRuntimeAdapter()
const pendingStorage = () => storage()

function persistRunToLocal(run) {
  const state = lStorage.get(API_TESTING_STORAGE_KEY)
  if (!state?.definitions) return
  state.runs = state.runs || []
  state.runs.unshift(run)
  lStorage.set(API_TESTING_STORAGE_KEY, state)
}

export const apiTestingRepository = {
  listEnvironments: () => storage().listEnvironments(),
  createEnvironment: (payload) => storage().createEnvironment(payload),
  updateEnvironment: (payload) => storage().updateEnvironment(payload),
  deleteEnvironment: (id) => storage().deleteEnvironment(id),

  listDefinitions: (params) => storage().listDefinitions(params),
  getDefinition: (id) => storage().getDefinition(id),
  createDefinition: (payload) => storage().createDefinition(payload),
  updateDefinition: (payload) => storage().updateDefinition(payload),
  deleteDefinition: (id) => storage().deleteDefinition(id),

  listCases: (params) => storage().listCases(params),
  getCase: (id) => storage().getCase(id),
  createCase: (payload) => storage().createCase(payload),
  async batchSaveCases(payload) {
    const cases = payload.cases || []
    const batchIds = new Set(cases.map((item) => item.batchId).filter(Boolean))
    const res = await storage().batchSaveCases({
      ...payload,
      cases: cases.map(({ _key, batchId, ...item }) => item),
    })
    if (isApiAutoApiMode()) return res
    for (const batchId of batchIds) {
      const adopted = cases.filter((item) => item.batchId === batchId)
      if (pendingStorage().prunePendingCaseBatch) {
        await pendingStorage().prunePendingCaseBatch(batchId, adopted)
      } else {
        await pendingStorage().deletePendingCaseBatch?.(batchId)
      }
    }
    return res
  },
  updateCase: (payload) => storage().updateCase(payload),
  deleteCase: (id) => storage().deleteCase(id),

  async generateCases(apiId, payload, options = {}) {
    const defRes = await storage().getDefinition(apiId)
    const definition = defRes?.data || {}
    const startedAt = Date.now()
    const batchId = createId('APIBATCH')
    let taskId = ''

    if (typeof testingRepository.createAiTask === 'function') {
      const taskRes = await testingRepository.createAiTask({
        taskType: AI_TASK_TYPE.API_CASE_GENERATE,
        sourceType: 'api',
        sourceId: apiId,
        sourceTitle: definition.name || definition.path || apiId,
        inputSnapshot: {
          apiId,
          name: definition.name,
          method: definition.method,
          path: definition.path,
          ...payload,
        },
      })
      taskId = taskRes.data?.id || ''
    }

    try {
      const res = await runtime().generateCases(apiId, payload, options)
      const generated = (res?.data || []).map((item, index) => ({
        ...item,
        _key: item._key || `${batchId}-${index}`,
        batchId,
        apiId,
      }))
      const coverageReport = buildApiCoverageReport(generated, payload)
      await pendingStorage().savePendingCaseBatch?.({
        batchId,
        taskId,
        apiId,
        apiName: definition.name || definition.path || apiId,
        cases: generated,
        coverageReport,
      })
      if (taskId && typeof testingRepository.updateAiTask === 'function') {
        await testingRepository.updateAiTask({
          id: taskId,
          status: AI_TASK_STATUS.SUCCESS,
          outputCount: generated.length,
          outputSnapshot: { batchId, caseCount: generated.length, coverageReport },
          durationMs: Date.now() - startedAt,
        })
      }
      return { ...(res || {}), data: { cases: generated, coverageReport, batchId } }
    } catch (error) {
      if (taskId && typeof testingRepository.updateAiTask === 'function') {
        await testingRepository.updateAiTask({
          id: taskId,
          status: AI_TASK_STATUS.FAILED,
          errorMessage: error?.message || String(error),
          durationMs: Date.now() - startedAt,
        })
      }
      throw error
    }
  },
  async executeCases(payload) {
    const res = await runtime().executeCases(payload)
    if (!isApiAutoApiMode() && res?.data) persistRunToLocal(res.data)
    return res
  },
  listRuns: (params) => storage().listRuns(params),
  getRun: (id) => storage().getRun(id),
  validateDefinition: (payload) => runtime().validateDefinition?.(payload) || storage().validateDefinition?.(payload),
  listPendingCaseBatches: (params) => pendingStorage().listPendingCaseBatches?.(params),
  deletePendingCaseBatch: (id) => pendingStorage().deletePendingCaseBatch?.(id),
  prunePendingCaseBatch: (batchId, adoptedCases) => pendingStorage().prunePendingCaseBatch?.(batchId, adoptedCases),
}

function buildApiCoverageReport(cases = [], payload = {}) {
  const expected = new Set(['assertion'])
  if (payload.includePositive !== false) expected.add('positive')
  if (payload.includeNegative) expected.add('negative')
  if (payload.includeBoundary) expected.add('boundary')
  if (payload.includeAuth) expected.add('auth')
  if (payload.includeBusiness) expected.add('business_rule')
  expected.add('required')
  expected.add('type')
  const covered = new Set()
  cases.forEach((item) => {
    const tags = item.coverageTags || item.expected?.meta?.coverageTags || []
    ;(Array.isArray(tags) ? tags : String(tags).split(',')).forEach((tag) => {
      if (String(tag).trim()) covered.add(String(tag).trim())
    })
    if (item.caseType) covered.add(item.caseType === 'business' ? 'business_rule' : item.caseType)
    if ((item.expected?.assertions || []).length) covered.add('assertion')
  })
  const missingTags = [...expected].filter((tag) => !covered.has(tag))
  return {
    score: Math.max(0, Math.min(100, 100 - missingTags.length * 8)),
    caseCount: cases.length,
    coveredTags: [...covered].sort(),
    missingTags,
    missingPoints: missingTags.map((tag) => `缺少 ${tag} 覆盖`),
  }
}
