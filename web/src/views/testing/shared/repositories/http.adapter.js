import { request } from '@/utils'
import { ok } from './utils'

/** @type {import('./types').TestingStorageAdapter} */
export const httpTestingAdapter = {
  async getPromptTemplates() {
    const res = await request.get('/testing/prompt-templates')
    return ok(res.data)
  },

  async listRequirements(params = {}) {
    const res = await request.get('/testing/requirements', { params })
    return ok(res.data)
  },

  async getRequirement(id) {
    const res = await request.get(`/testing/requirements/${id}`)
    return ok(res.data)
  },

  async createRequirement(payload) {
    const res = await request.post('/testing/requirements', payload)
    return ok(res.data)
  },

  async updateRequirement(payload) {
    const res = await request.put('/testing/requirements', payload)
    return ok(res.data)
  },

  async deleteRequirement(id) {
    const res = await request.delete(`/testing/requirements/${id}`)
    return ok(res.data)
  },

  async listCases(params = {}) {
    const res = await request.get('/testing/cases', { params })
    return ok(res.data)
  },

  async adoptCases(payload) {
    const res = await request.post('/testing/cases/adopt', payload)
    return ok(res.data)
  },

  async updateCase(payload) {
    const res = await request.put('/testing/cases', payload)
    return ok(res.data)
  },

  async deleteCase(id) {
    const res = await request.delete(`/testing/cases/${id}`)
    return ok(res.data)
  },

  async reviewCase(payload) {
    const res = await request.post('/testing/cases/review', payload)
    return ok(res.data)
  },

  async listReviewRecords(caseId) {
    const res = await request.get(`/testing/cases/${caseId}/reviews`)
    return ok(res.data)
  },

  async saveFeedback(payload) {
    const res = await request.post('/testing/feedback', payload)
    return ok(res.data)
  },

  async listFeedback(params = {}) {
    const res = await request.get('/testing/feedback', { params })
    return ok(res.data)
  },

  async traceability() {
    const res = await request.get('/testing/traceability')
    return ok(res.data)
  },

  async savePendingCaseBatch(payload) {
    const res = await request.post('/testing/pending-case-batches', payload)
    return ok(res.data)
  },

  async listPendingCaseBatches(params = {}) {
    const res = await request.get('/testing/pending-case-batches', { params })
    return ok(res.data)
  },

  async deletePendingCaseBatch(id) {
    const res = await request.delete(`/testing/pending-case-batches/${id}`)
    return ok(res.data)
  },

  async createAiTask(payload) {
    const res = await request.post('/testing/ai-tasks', payload)
    return ok(res.data)
  },

  async updateAiTask(payload) {
    const res = await request.put('/testing/ai-tasks', payload)
    return ok(res.data)
  },

  async listAiTasks(params = {}) {
    const res = await request.get('/testing/ai-tasks', { params })
    return ok(res.data)
  },

  async persistRequirementAfterGenerate(requirement, pipelineData) {
    const updates = { id: requirement.id, status: 'generated' }
    if (pipelineData.functionPoints?.length) {
      updates.functionPoints = pipelineData.functionPoints.map((x) => `- ${x}`).join('\n')
    }
    if (pipelineData.businessRules?.length) {
      updates.businessRules = pipelineData.businessRules.map((x) => `- ${x}`).join('\n')
    }
    if (pipelineData.riskPoints?.length) {
      updates.riskPoints = pipelineData.riskPoints.map((x) => `- ${x}`).join('\n')
    }
    await request.put('/testing/requirements', updates)
  },
}
