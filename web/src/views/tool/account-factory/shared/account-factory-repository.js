import { request } from '@/utils'

const base = '/testing/account-factory'

export const accountFactoryRepository = {
  preview: (data = {}) => request.post(`${base}/preview`, data),
  createTask: (data = {}) => request.post(`${base}/tasks`, data),
  listTasks: (params = {}) => request.get(`${base}/tasks`, { params }),
  getTask: (id) => request.get(`${base}/tasks/${id}`),
  cancelTask: (id) => request.post(`${base}/tasks/${id}/cancel`),
  listResults: (id, params = {}) => request.get(`${base}/tasks/${id}/results`, { params }),
  exportTaskCsvUrl: (id) => `${import.meta.env.VITE_BASE_API || '/api/v1'}${base}/tasks/${id}/export.csv`,
}
