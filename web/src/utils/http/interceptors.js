import axios from 'axios'
import { getRefreshToken, getToken, removeToken, setToken } from '@/utils'
import { resolveResError } from './helpers'
import { useUserStore } from '@/store'

let refreshPromise = null

export function reqResolve(config) {
  // 处理不需要token的请求
  if (config.noNeedToken) {
    return config
  }

  const token = getToken()
  if (token) {
    config.headers.token = config.headers.token || token
  }

  return config
}

export function reqReject(error) {
  return Promise.reject(error)
}

export function resResolve(response) {
  const { data, status, statusText } = response
  if (data?.code !== 200) {
    const code = data?.code ?? status
    /** 根据code处理对应的操作，并返回处理后的message */
    const message = resolveResError(code, data?.msg ?? statusText)
    window.$message?.error(message, { keepAliveOnHover: true })
    return Promise.reject({ code, message, error: data || response })
  }
  return Promise.resolve(data)
}

export async function resReject(error) {
  if (!error || !error.response) {
    const code = error?.code
    /** 根据code处理对应的操作，并返回处理后的message */
    const message = resolveResError(code, error.message)
    window.$message?.error(message)
    return Promise.reject({ code, message, error })
  }
  const { data, status, config } = error.response

  if (data?.code === 401 && !config?.noNeedToken && !config?._retry) {
    const refreshToken = getRefreshToken()
    if (refreshToken) {
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(
              `${import.meta.env.VITE_BASE_API}/base/refresh_token`,
              { refresh_token: refreshToken },
              { timeout: 12000 }
            )
            .then((res) => {
              if (res?.data?.code !== 200) throw new Error(res?.data?.msg || 'refresh failed')
              const payload = res.data.data
              setToken(payload.access_token, payload.refresh_token)
              return payload.access_token
            })
            .finally(() => {
              refreshPromise = null
            })
        }
        const newAccessToken = await refreshPromise
        config._retry = true
        config.headers = config.headers || {}
        config.headers.token = newAccessToken
        return axios(config)
      } catch (refreshError) {
        removeToken()
      }
    }
    try {
      const userStore = useUserStore()
      userStore.logout()
    } catch (error) {
      console.log('resReject error', error)
      return
    }
  }
  // 后端返回的response数据
  const code = data?.code ?? status
  const message = resolveResError(code, data?.msg ?? error.message)
  window.$message?.error(message, { keepAliveOnHover: true })
  return Promise.reject({ code, message, error: error.response?.data || error.response })
}
