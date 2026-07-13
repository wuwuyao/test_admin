import { defineStore } from 'pinia'
import { shallowRef } from 'vue'
import { basicRoutes, vueModules } from '@/router/routes'
import Layout from '@/layout/index.vue'
import api from '@/api'

// * 鍚庣璺敱鐩稿叧鍑芥暟
// 鏍规嵁鍚庣浼犳潵鏁版嵁鏋勫缓鍑哄墠绔矾鐢?

function buildRoutes(routes = []) {
  return routes.map((e) => {
    const routePath = String(e.path || '').startsWith('/') ? e.path : `/${e.path || ''}`
    const route = {
      name: e.name,
      path: routePath,
      component: shallowRef(Layout),
      isHidden: e.is_hidden,
      redirect: e.redirect,
      meta: {
        title: e.name,
        icon: e.icon,
        order: e.order,
        keepAlive: e.keepalive,
      },
      children: [],
    }

    if (e.children && e.children.length > 0) {
      // 鏈夊瓙鑿滃崟
      route.children = e.children.map((e_child) => {
        // 鏋勫缓缁勪欢璺緞锛屾敮鎸佷笁绉嶅啓娉曪細
        // 1) /tool/future              -> /src/views/tool/future/index.vue
        // 2) /tool/future/mark-price  -> /src/views/tool/future/mark-price.vue
        // 3) /tool/future/mark-price.vue -> /src/views/tool/future/mark-price.vue
        let comp = e_child.component || ''
        // 鍘绘帀鍙€夌殑 .vue 鍚庣紑锛岄伩鍏嶉噸澶?.vue.vue
        comp = comp.replace(/\.vue$/i, '')

        const directPath = `/src/views${comp}.vue`
        const indexPath = `/src/views${comp}/index.vue`
        const component = vueModules[directPath] || vueModules[indexPath]

        // 璋冭瘯鏃ュ織锛氬鏋滅粍浠舵湭鎵惧埌锛岃緭鍑鸿鍛?
        if (!component) {
          console.warn(
            `[璺敱] 鏈壘鍒扮粍浠? ${e_child.name}`,
            `灏濊瘯璺緞: ${directPath} 鎴?${indexPath}`,
            `鍙敤璺緞:`,
            Object.keys(vueModules).filter((k) => k.includes('mark-price') || k.includes('future'))
          )
        }

        return {
          // 浣跨敤鑿滃崟 ID 淇濊瘉璺敱 name 鍏ㄥ眬鍞竴锛岄伩鍏嶄笌銆岃彍鍗曠鐞嗐€嶇瓑閲嶅悕鑿滃崟鍐茬獊
          name: e_child.id != null ? `Menu_${e_child.id}` : `Menu_${e_child.path}`,
          path: e_child.path,
          component: component, // 濡傛灉缁勪欢鏈壘鍒帮紝component 涓?undefined锛岃矾鐢变細澶辫触
          isHidden: e_child.is_hidden,
          meta: {
            title: e_child.name,
            icon: e_child.icon,
            order: e_child.order,
            keepAlive: e_child.keepalive,
          },
        }
      })
    } else {
      // 娌℃湁瀛愯彍鍗曪紝鍒涘缓涓€涓粯璁ょ殑瀛愯矾鐢?
      route.children.push({
        name: `${e.name}Default`,
        path: '',
        component: vueModules[`/src/views${e.component}/index.vue`],
        isHidden: true,
        meta: {
          title: e.name,
          icon: e.icon,
          order: e.order,
          keepAlive: e.keepalive,
        },
      })
    }

    return route
  })
}

/** 浠呭湪鍓嶇琛ュ叏璺敱鏃朵娇鐢紱鍥炬爣/鏍囬/鎺掑簭浠ョ郴缁熺鐞嗚彍鍗曢厤缃负鍑?*/
const testingRouteConfig = [
  { path: 'requirement-center', component: '/testing/requirement-center', fallbackTitle: '鍔熻兘娴嬭瘯' },
  { path: 'api-test', component: '/testing/api-test', fallbackTitle: '鎺ュ彛娴嬭瘯' },
  { path: 'ai-task-center', component: '/testing/ai-task-center', fallbackTitle: 'AI浠诲姟涓績' },
]

const testResourceRouteConfig = [
  { path: 'env-address', component: '/test-resource/env-address', fallbackTitle: '鐜鍦板潃' },
  { path: 'common-tools', component: '/test-resource/common-tools', fallbackTitle: '甯哥敤宸ュ叿' },
]

function resolveViewComponent(componentPath) {
  const comp = componentPath.replace(/\.vue$/i, '')
  return vueModules[`/src/views${comp}.vue`] || vueModules[`/src/views${comp}/index.vue`]
}

function buildInjectedChild(item) {
  return {
    name: `Menu_${item.path}`,
    path: item.path,
    component: resolveViewComponent(item.component),
    isHidden: false,
    meta: {
      title: item.fallbackTitle || item.path,
      icon: item.icon || '',
      order: item.order ?? 99,
      keepAlive: false,
    },
  }
}

function patchChildRouteComponent(existing, item) {
  if (!existing.component) {
    existing.component = resolveViewComponent(item.component)
  }
}

function ensureTestingRoutes(routes = []) {
  let testingRoute = routes.find((route) => route.path === '/testing' || route.name === 'AI娴嬭瘯涓績')
  if (!testingRoute) {
    testingRoute = {
      name: 'AI娴嬭瘯涓績',
      path: '/testing',
      component: shallowRef(Layout),
      redirect: '/testing/requirement-center',
      isHidden: false,
      meta: {
        title: 'AI娴嬭瘯涓績',
        icon: '',
        order: 20,
      },
      children: [],
    }
    routes.push(testingRoute)
  }

  if (!testingRoute.redirect) {
    testingRoute.redirect = '/testing/requirement-center'
  }
  testingRoute.children = (testingRoute.children || []).filter((child) => {
    const childPath = child.path.replace(/^\/testing\/?/, '')
    return !['workbench', 'test-case'].includes(childPath) && child.name !== '测试工作台'
  })
  const existingPaths = new Set(testingRoute.children.map((child) => child.path.replace(/^\/testing\/?/, '')))
  testingRouteConfig.forEach((item) => {
    const existing = testingRoute.children.find((child) => child.path.replace(/^\/testing\/?/, '') === item.path)
    if (existing) {
      patchChildRouteComponent(existing, item)
    } else if (!existingPaths.has(item.path)) {
      testingRoute.children.push(buildInjectedChild(item))
    }
  })
  testingRoute.children.sort((a, b) => (a.meta?.order ?? 99) - (b.meta?.order ?? 99))
  return routes
}

function ensureTestResourceRoutes(routes = []) {
  let resourceRoute = routes.find((route) => route.path === '/test-resource' || route.name === '娴嬭瘯璧勬簮')
  if (!resourceRoute) {
    resourceRoute = {
      name: '娴嬭瘯璧勬簮',
      path: '/test-resource',
      component: shallowRef(Layout),
      redirect: '/test-resource/env-address',
      isHidden: false,
      meta: {
        title: '娴嬭瘯璧勬簮',
        icon: '',
        order: 21,
      },
      children: [],
    }
    routes.push(resourceRoute)
  }

  if (!resourceRoute.redirect) {
    resourceRoute.redirect = '/test-resource/env-address'
  }

  const existingPaths = new Set(resourceRoute.children.map((child) => child.path.replace(/^\/test-resource\/?/, '')))
  testResourceRouteConfig.forEach((item) => {
    const existing = resourceRoute.children.find((child) => child.path.replace(/^\/test-resource\/?/, '') === item.path)
    if (existing) {
      patchChildRouteComponent(existing, item)
    } else if (!existingPaths.has(item.path)) {
      resourceRoute.children.push(buildInjectedChild(item))
    }
  })
  resourceRoute.children.sort((a, b) => (a.meta?.order ?? 99) - (b.meta?.order ?? 99))
  return routes
}

export const usePermissionStore = defineStore('permission', {
  state() {
    return {
      accessRoutes: [],
      accessApis: [],
    }
  },
  getters: {
    routes() {
      return basicRoutes.concat(this.accessRoutes)
    },
    menus() {
      return this.routes.filter((route) => route.name && !route.isHidden)
    },
    apis() {
      return this.accessApis
    },
  },
  actions: {
    async generateRoutes() {
      const res = await api.getUserMenu() // 璋冪敤鎺ュ彛鑾峰彇鍚庣浼犳潵鐨勮彍鍗曡矾鐢?
      this.accessRoutes = ensureTestResourceRoutes(ensureTestingRoutes(buildRoutes(res.data))) // 澶勭悊鎴愬墠绔矾鐢辨牸寮?
      return this.accessRoutes
    },
    async getAccessApis() {
      const res = await api.getUserApi()
      this.accessApis = res.data
      return this.accessApis
    },
    resetPermission() {
      this.$reset()
    },
  },
})
