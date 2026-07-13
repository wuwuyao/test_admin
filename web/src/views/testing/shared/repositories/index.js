import { isApiStorageMode } from '../storage/config'
import { httpTestingAdapter } from './http.adapter'
import { localTestingAdapter } from './local.adapter'

export function getTestingStorageAdapter() {
  return isApiStorageMode() ? httpTestingAdapter : localTestingAdapter
}

export { httpTestingAdapter, localTestingAdapter }
