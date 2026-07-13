import { request } from '@/utils'
import { ok } from './utils'

const PREFIX = '/testing/api-auto'

export const httpApiTestingAdapter = {
  listEnvironments: () => request.get(`${PREFIX}/environments`).then((r) => ok(r.data)),
  createEnvironment: (payload) => request.post(`${PREFIX}/environments`, payload).then((r) => ok(r.data)),
  updateEnvironment: (payload) => request.put(`${PREFIX}/environments`, payload).then((r) => ok(r.data)),
  deleteEnvironment: (id) => request.delete(`${PREFIX}/environments/${id}`).then((r) => ok(r.data)),

  listDefinitions: (params) => request.get(`${PREFIX}/definitions`, { params }).then((r) => ok(r.data)),
  getDefinition: (id) => request.get(`${PREFIX}/definitions/${id}`).then((r) => ok(r.data)),
  createDefinition: (payload) => request.post(`${PREFIX}/definitions`, payload).then((r) => ok(r.data)),
  updateDefinition: (payload) => request.put(`${PREFIX}/definitions`, payload).then((r) => ok(r.data)),
  deleteDefinition: (id) => request.delete(`${PREFIX}/definitions/${id}`).then((r) => ok(r.data)),

  listCases: (params) => request.get(`${PREFIX}/cases`, { params }).then((r) => ok(r.data)),
  getCase: (id) => request.get(`${PREFIX}/cases/${id}`).then((r) => ok(r.data)),
  createCase: (payload) => request.post(`${PREFIX}/cases`, payload).then((r) => ok(r.data)),
  batchSaveCases: (payload) => request.post(`${PREFIX}/cases/batch-save`, payload).then((r) => ok(r.data)),
  savePendingCaseBatch: (payload) => request.post(`${PREFIX}/pending-case-batches`, payload).then((r) => ok(r.data)),
  listPendingCaseBatches: (params) => request.get(`${PREFIX}/pending-case-batches`, { params }).then((r) => ok(r.data)),
  deletePendingCaseBatch: (id) => request.delete(`${PREFIX}/pending-case-batches/${id}`).then((r) => ok(r.data)),
  updateCase: (payload) => request.put(`${PREFIX}/cases`, payload).then((r) => ok(r.data)),
  deleteCase: (id) => request.delete(`${PREFIX}/cases/${id}`).then((r) => ok(r.data)),

  generateCases: (apiId, payload, options = {}) =>
    request
      .post(`${PREFIX}/definitions/${apiId}/generate-cases`, payload, { timeout: 600000, ...options })
      .then((r) => ok(r.data)),
  validateDefinition: (payload) =>
    request.post(`${PREFIX}/definitions/validate`, payload, { timeout: 120000 }).then((r) => ok(r.data)),

  listRuns: (params) => request.get(`${PREFIX}/runs`, { params }).then((r) => ok(r.data)),
  getRun: (id) => request.get(`${PREFIX}/runs/${id}`).then((r) => ok(r.data)),
  executeCases: (payload) => request.post(`${PREFIX}/runs/execute`, payload, { timeout: 120000 }).then((r) => ok(r.data)),
}
