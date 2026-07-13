export const TESTING_STORAGE_KEY = 'testing_platform_state'
export const SELECTED_REQUIREMENT_KEY = 'testing_selected_requirement'
export const PIPELINE_REQUEST_TIMEOUT_MS = 1_200_000

export { nowISO } from '@/utils'

export function createId(prefix) {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1000)}`
}

/** 统一 API 响应形状，页面始终使用 res.data */
export function ok(data) {
  return Promise.resolve({ code: 200, data, msg: 'ok' })
}

export function isCanceledError(error) {
  return error?.code === 'ERR_CANCELED' || error?.name === 'CanceledError' || error?.message?.includes?.('canceled')
}

export function splitFunctionPoints(text = '') {
  return String(text)
    .split(/\n/g)
    .map((line) => line.replace(/^\s*[-*]\s*/, '').trim())
    .filter(Boolean)
}
