/** API 自动化默认走后端（执行器在服务端） */
export const API_TESTING_STORAGE_MODE = (import.meta.env.VITE_API_TESTING_STORAGE || 'api').toLowerCase()

export function isApiAutoApiMode() {
  return API_TESTING_STORAGE_MODE === 'api'
}
