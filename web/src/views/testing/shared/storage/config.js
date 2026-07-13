/**
 * 测试平台存储策略
 * - local: 浏览器 localStorage（默认，与历史行为一致）
 * - api: 后端 REST + 仓储层（memory，后期可切 database）
 */
export const TESTING_STORAGE_MODE = (import.meta.env.VITE_TESTING_STORAGE || 'local').toLowerCase()

export function isApiStorageMode() {
  return TESTING_STORAGE_MODE === 'api'
}
