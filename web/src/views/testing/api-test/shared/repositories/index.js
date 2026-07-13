import { isApiAutoApiMode } from '../storage/config'
import { httpApiTestingAdapter } from './http.adapter'
import { localApiTestingAdapter } from './local.adapter'

export function getApiTestingStorageAdapter() {
  return isApiAutoApiMode() ? httpApiTestingAdapter : localApiTestingAdapter
}

/** 生成与执行始终走后端 */
export function getApiTestingRuntimeAdapter() {
  return httpApiTestingAdapter
}
