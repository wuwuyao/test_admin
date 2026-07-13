import { lStorage } from '@/utils'
import { API_TESTING_STORAGE_KEY, createId, nowISO, ok } from './utils'

function seed() {
  const ts = nowISO()
  const envId = createId('ENV')
  const apiId = createId('API')
  return {
    environments: [
      {
        id: envId,
        name: '测试环境',
        description: '默认开发环境',
        baseUrl: 'http://127.0.0.1:10000',
        variableRows: [{ name: 'token', value: '' }],
        variables: { token: '' },
        createdAt: ts,
        updatedAt: ts,
      },
    ],
    definitions: [
      {
        id: apiId,
        name: '获取当前用户信息',
        description: '登录后获取 userinfo',
        method: 'GET',
        path: '/api/v1/base/userinfo',
        headers: { 'Content-Type': 'application/json' },
        parameters: [],
        authType: 'bearer',
        authConfig: { token: '{{token}}' },
        businessRules: '需携带有效 token',
        createdAt: ts,
        updatedAt: ts,
      },
    ],
    cases: [],
    pendingCaseBatches: [],
    runs: [],
  }
}

function getStore() {
  const s = lStorage.get(API_TESTING_STORAGE_KEY)
  if (s?.definitions) {
    s.pendingCaseBatches = s.pendingCaseBatches || []
    return s
  }
  const seedState = seed()
  lStorage.set(API_TESTING_STORAGE_KEY, seedState)
  return seedState
}

function saveStore(state) {
  lStorage.set(API_TESTING_STORAGE_KEY, state)
}

export const localApiTestingAdapter = {
  listEnvironments: async () => ok(getStore().environments),
  createEnvironment: async (payload) => {
    const ts = nowISO()
    const entity = { id: createId('ENV'), ...payload, createdAt: ts, updatedAt: ts }
    getStore().environments.push(entity)
    saveStore(getStore())
    return ok(entity)
  },
  updateEnvironment: async (payload) => {
    const item = getStore().environments.find((e) => e.id === payload.id)
    if (!item) return ok(null)
    Object.assign(item, payload, { updatedAt: nowISO() })
    saveStore(getStore())
    return ok(item)
  },
  deleteEnvironment: async (id) => {
    const s = getStore()
    s.environments = s.environments.filter((e) => e.id !== id)
    saveStore(s)
    return ok(true)
  },

  listDefinitions: async (params = {}) => {
    const { keyword = '' } = params
    const list = getStore().definitions.filter(
      (d) => !keyword || d.name?.includes(keyword) || d.path?.includes(keyword),
    )
    return ok(list)
  },
  getDefinition: async (id) => ok(getStore().definitions.find((d) => d.id === id) || null),
  createDefinition: async (payload) => {
    const ts = nowISO()
    const entity = { id: createId('API'), ...payload, createdAt: ts, updatedAt: ts }
    getStore().definitions.push(entity)
    saveStore(getStore())
    return ok(entity)
  },
  updateDefinition: async (payload) => {
    const item = getStore().definitions.find((d) => d.id === payload.id)
    if (!item) return ok(null)
    Object.assign(item, payload, { updatedAt: nowISO() })
    saveStore(getStore())
    return ok(item)
  },
  deleteDefinition: async (id) => {
    const s = getStore()
    s.definitions = s.definitions.filter((d) => d.id !== id)
    s.cases = s.cases.filter((c) => c.apiId !== id)
    saveStore(s)
    return ok(true)
  },

  validateDefinition: async ({ environmentId, definition }) => {
    const env = getStore().environments.find((e) => e.id === environmentId)
    if (!env) throw new Error('测试环境不存在')
    const baseUrl = (env.baseUrl || '').replace(/\/$/, '')
    const path = definition?.path?.startsWith('/') ? definition.path : `/${definition?.path || ''}`
    const query = Object.fromEntries(
      (definition?.parameters || [])
        .filter((p) => p.in === 'query' && p.name && p.example !== '' && p.example != null)
        .map((p) => [p.name, p.example]),
    )
    const qs = new URLSearchParams(query).toString()
    const url = `${baseUrl}${path}${qs ? `?${qs}` : ''}`
    return ok({
      passed: false,
      durationMs: 0,
      errorMessage: '本地模式请切换 VITE_API_TESTING_STORAGE=api 后发送真实请求',
      requestSnapshot: {
        method: definition?.method || 'GET',
        url,
        headers: definition?.headers || {},
        query,
        body: null,
        bodyType: definition?.bodyType || 'json',
      },
      responseSnapshot: { statusCode: 0, headers: {}, body: null },
      assertionResults: [],
    })
  },

  listCases: async (params = {}) => {
    const { apiId, keyword = '' } = params
    const list = getStore().cases.filter(
      (c) => (!apiId || c.apiId === apiId) && (!keyword || c.caseName?.includes(keyword)),
    )
    return ok(list)
  },
  getCase: async (id) => ok(getStore().cases.find((c) => c.id === id) || null),
  createCase: async (payload) => {
    const ts = nowISO()
    const entity = { id: createId('ATC'), ...payload, createdAt: ts, updatedAt: ts }
    getStore().cases.push(entity)
    saveStore(getStore())
    return ok(entity)
  },
  batchSaveCases: async ({ apiId, cases }) => {
    const saved = []
    for (const c of cases) {
      const res = await localApiTestingAdapter.createCase({ ...c, apiId })
      saved.push(res.data)
    }
    return ok(saved)
  },
  savePendingCaseBatch: async (payload = {}) => {
    const s = getStore()
    const ts = nowISO()
    const batch = {
      id: payload.batchId || createId('APIBATCH'),
      taskId: payload.taskId || '',
      apiId: payload.apiId,
      apiName: payload.apiName || '',
      cases: payload.cases || [],
      caseCount: payload.caseCount ?? payload.cases?.length ?? 0,
      createdAt: payload.createdAt || ts,
    }
    s.pendingCaseBatches = [batch, ...(s.pendingCaseBatches || []).filter((item) => item.id !== batch.id)]
    saveStore(s)
    return ok(batch)
  },
  listPendingCaseBatches: async (params = {}) => {
    const { apiId } = params
    const list = (getStore().pendingCaseBatches || [])
      .filter((item) => !apiId || item.apiId === apiId)
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1))
    return ok(list)
  },
  deletePendingCaseBatch: async (id) => {
    const s = getStore()
    s.pendingCaseBatches = (s.pendingCaseBatches || []).filter((item) => item.id !== id)
    saveStore(s)
    return ok(true)
  },
  prunePendingCaseBatch: async (batchId, adoptedCases = []) => {
    const s = getStore()
    const batch = (s.pendingCaseBatches || []).find((item) => item.id === batchId)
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
      s.pendingCaseBatches = s.pendingCaseBatches.filter((item) => item.id !== batchId)
    }
    saveStore(s)
    return ok(batch)
  },
  updateCase: async (payload) => {
    const item = getStore().cases.find((c) => c.id === payload.id)
    if (!item) return ok(null)
    Object.assign(item, payload, { updatedAt: nowISO() })
    saveStore(getStore())
    return ok(item)
  },
  deleteCase: async (id) => {
    const s = getStore()
    s.cases = s.cases.filter((c) => c.id !== id)
    saveStore(s)
    return ok(true)
  },

  listRuns: async (params = {}) => {
    const { apiId } = params
    const list = getStore().runs
      .filter((r) => !apiId || r.apiId === apiId)
      .map((r) => {
        const { caseResults, ...brief } = r
        return brief
      })
    return ok(list)
  },
  getRun: async (id) => ok(getStore().runs.find((r) => r.id === id) || null),
}
