<template>
  <AppPage :show-footer="true" bg-cover :style="{ backgroundImage: `url(${bgImg})` }">
    <div
      style="transform: translateY(25px)"
      class="m-auto max-w-1500 min-w-345 f-c-c rounded-10 bg-white bg-opacity-60 p-15 card-shadow"
      dark:bg-dark
    >
      <div hidden w-380 px-20 py-35 md:block>
        <icon-custom-front-page pt-10 text-300 color-primary></icon-custom-front-page>
      </div>

      <div w-320 flex-col px-20 py-35>
        <!-- <h5 f-c-c text-24 font-normal color="#6a6a6a">
          <icon-custom-logo mr-10 text-50 color-primary />{{ $t('app_name') }}
        </h5> -->
        <div v-if="isHybridMode" mt-10>
          <n-radio-group v-model:value="loginInfo.loginMode" name="login-mode">
            <n-space>
              <n-radio value="local">本地登录</n-radio>
              <n-radio value="proxy">总后台登录</n-radio>
            </n-space>
          </n-radio-group>
        </div>
        <div mt-30>
          <n-input
            v-model:value="loginInfo.username"
            autofocus
            class="h-50 items-center pl-10 text-16"
            placeholder="admin"
            :maxlength="20"
          />
        </div>
        <div mt-30>
          <n-input
            v-model:value="loginInfo.password"
            class="h-50 items-center pl-10 text-16"
            type="password"
            show-password-on="click"
            placeholder="123456"
            :maxlength="20"
            @keypress.enter="handleLogin"
          />
        </div>
        <div v-if="needGoogleCode" mt-30>
          <n-input
            v-model:value="loginInfo.googleCode"
            class="h-50 items-center pl-10 text-16"
            placeholder="Google Code"
            :maxlength="12"
            @keypress.enter="handleLogin"
          />
        </div>

        <div mt-20>
          <n-button
            h-50
            w-full
            rounded-5
            text-16
            type="primary"
            :loading="loading"
            @click="handleLogin"
          >
            {{ $t('views.login.text_login') }}
          </n-button>
        </div>
      </div>
    </div>
  </AppPage>
</template>


<script setup>
import { lStorage, setToken } from '@/utils'
import bgImg from '@/assets/images/login_bg.webp'
import api from '@/api'
import { addDynamicRoutes } from '@/router'
import { useI18n } from 'vue-i18n'

const router = useRouter()
const { query } = useRoute()
const { t } = useI18n({ useScope: 'global' })
const authMode = (import.meta.env.VITE_AUTH_MODE || 'local').toLowerCase()
const isHybridMode = computed(() => authMode === 'hybrid')
const needGoogleCode = computed(
  () => authMode === 'proxy' || (authMode === 'hybrid' && loginInfo.value.loginMode === 'proxy')
)

const loginInfo = ref({
  username: '',
  password: '',
  googleCode: '',
  loginMode: authMode === 'proxy' ? 'proxy' : 'local',
})

initLoginInfo()

function initLoginInfo() {
  const localLoginInfo = lStorage.get('loginInfo')
  if (localLoginInfo) {
    loginInfo.value.username = localLoginInfo.username || ''
    loginInfo.value.password = localLoginInfo.password || ''
  }
}

const loading = ref(false)
async function handleLogin() {
  const { username, password, googleCode, loginMode } = loginInfo.value
  if (!username || !password) {
    $message.warning(t('views.login.message_input_username_password'))
    return
  }
  if (needGoogleCode.value && !googleCode) {
    $message.warning('请输入谷歌验证码')
    return
  }
  try {
    loading.value = true
    $message.loading(t('views.login.message_verifying'))
    const res = await api.login({
      username,
      password: password.toString(),
      googleCode: googleCode?.toString().trim() || undefined,
      loginMode,
    })
    const accessToken = res?.data?.access_token
    if (!accessToken) {
      throw new Error('登录成功但响应中没有 access_token')
    }
    setToken(accessToken, res.data.refresh_token)
    await addDynamicRoutes()
    if (query.redirect) {
      const path = query.redirect
      console.log('path', { path, query })
      Reflect.deleteProperty(query, 'redirect')
      await router.replace({ path, query })
    } else {
      await router.replace('/')
    }
    $message.success(t('views.login.message_login_success'))
  } catch (e) {
    console.error('login error', e)
    $message.error(e?.message || e?.error?.msg || '登录后跳转失败，请检查用户菜单或路由配置')
  }
  loading.value = false
}
</script>
