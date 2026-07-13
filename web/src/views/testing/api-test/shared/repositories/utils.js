export const API_TESTING_STORAGE_KEY = 'api_testing_state'

export { nowISO } from '@/utils'

export function createId(prefix) {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1000)}`
}

export function ok(data) {
  return Promise.resolve({ code: 200, data, msg: 'ok' })
}
