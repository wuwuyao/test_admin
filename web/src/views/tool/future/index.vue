<script setup>
import { ref, reactive, onMounted } from 'vue'
import {
  NSelect,
  NButton,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NCard,
  NTag,
  NGrid,
  NGridItem,
  useMessage,
} from 'naive-ui'
import CommonPage from '@/components/page/CommonPage.vue'
import api from '@/api'

import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const selected = ref(null)
const modalFormRef = ref(null)
const message = useMessage()
const loading = ref(false)
const model = reactive({
  id: null,
  name: '',
  env: '',
  user_id: '', // 用户编号：'1' / '2'
  token: '', // 粘贴用的 Token 字符串，不参与下单
  symbol: '',
  side: null,
  interval_ms: null,
  price_min: null,
  price_max: null,
  amount: null,
  order_count: null,
  status: null,
})

// 环境选项：value 使用编码，和后端 settings.ROBOT_API_URLS / _FIXED_API_KEYS 对齐
const even_op = [
  { label: '测试环境', value: 'test' },
  { label: '预发布环境', value: 'pre' },
]
// 用户选项：value 对应后端 _FIXED_API_KEYS 里的用户编号
const user_op = [
  { label: '用户1', value: '1' },
  { label: '用户2', value: '2' },
]
const trad_op = [
  { label: 'BTC_USDT', value: 'btc_usdt' },
  { label: 'ETH_USDT', value: 'eth_usdt' },
  { label: 'SOL_USDT', value: 'sol_usdt' },
]
const side_op = [
  { label: '买', value: 1 },
  { label: '卖', value: 2 },
  { label: '买卖双向', value: 3 },
]

const rules = {
  env: [{ required: true, message: '请选择环境', trigger: ['blur', 'change'] }],
  user_id: [{ required: true, message: '请选择用户', trigger: ['blur', 'change'] }],
  symbol: [{ required: true, message: '请选择交易对', trigger: ['blur', 'change'] }],
  side: [
    { 
      required: true, 
      type: 'number',
      message: '请选择方向', 
      trigger: ['blur', 'change'] 
    }
  ],
  interval_ms: [
    { required: true, type: 'number', message: '请输入铺单间隔', trigger: ['blur', 'change'] },
  ],
  price_min: [
    { required: true, type: 'number', message: '请输入价格上限', trigger: ['blur', 'change'] },
  ],
  price_max: [
    { required: true, type: 'number', message: '请输入价格下限', trigger: ['blur', 'change'] },
  ],
  amount: [
    { required: true, type: 'number', message: '请输入数量', trigger: ['blur', 'change'] },
  ],
  order_count: [
    { required: true, type: 'number', message: '请输入挂单笔数', trigger: ['blur', 'change'] },
  ],
}

// 任务列表
const tasks = ref([])

// 加载任务列表
async function loadTasks() {
  try {
    loading.value = true
    const res = await api.getFutureOrderList({
      page: 1,
      page_size: 100, // 获取所有任务
    })
    if (res.data) {
      // 将后端数据转换为前端需要的格式
      tasks.value = res.data.map((item) => {
        // 转换 side 数字为文字显示（确保转换为数字类型）
        const sideNum = typeof item.side === 'string' ? parseInt(item.side, 10) : item.side
        let sideText = ''
        if (sideNum === 1) sideText = '买'
        else if (sideNum === 2) sideText = '卖'
        else if (sideNum === 3) sideText = '买卖双向'
        
        return {
          id: item.id,
          title: item.name || `任务 ${item.id}`,
          pair: item.symbol,
          side: sideText,
          status: item.status || 0,
          env: item.env,
          user_id: item.user_id,
          price_min: item.price_min,
          price_max: item.price_max,
          interval_ms: item.interval_ms,
          order_count: item.order_count,
        }
      })
    }
  } catch (error) {
    message.error('加载任务列表失败')
    console.error('加载任务列表失败:', error)
  } finally {
    loading.value = false
  }
}

function findTask(id) {
  return tasks.value.find((t) => t.id === id)
}

// 统一的任务操作方法
// taskId: 任务ID，所有操作都需要 taskId
// type: 'start' | 'stop' | 'revoke'
async function handleTaskAction(taskId, type) {
  try {
    // 所有操作都需要 taskId
    if (!taskId) {
      message.warning('任务ID不能为空')
      return
    }
    
    // 准备请求数据
    const requestData = {
      action_type: type,
      order_id: taskId,
    }
    
    // 调用后端API
    const res = await api.actionFutureOrder(requestData)
    
    // 响应拦截器已经处理了错误情况，这里 res 是成功的数据
    const actionText = type === 'start' ? '开始' : type === 'stop' ? '停止' : '撤单'
    message.success(`任务已${actionText}`)
    
    // 重新加载任务列表以同步后端状态
    await loadTasks()
  } catch (error) {
    console.error(`${type}操作失败:`, error)
    const actionText = type === 'start' ? '开始' : type === 'stop' ? '停止' : '撤单'
    message.error(error.message || `${actionText}失败，请重试`)
  }
}


// 处理 token 粘贴，自动去除换行符
function handleTokenPaste(e) {
  e.preventDefault()
  const pastedText = (e.clipboardData || window.clipboardData).getData('text')
  // 去除所有换行符和多余空白
  const cleanedToken = pastedText.replace(/\r\n/g, '').replace(/\n/g, '').replace(/\r/g, '').trim()
  model.token = cleanedToken
}

// 处理 token 输入，实时去除换行符
function handleTokenInput(value) {
  if (value) {
    // 去除所有换行符
    const cleanedToken = value.replace(/\r\n/g, '').replace(/\n/g, '').replace(/\r/g, '')
    if (cleanedToken !== value) {
      model.token = cleanedToken
    }
  }
}

async function handleDelete(id) {
  try {
    await api.deleteFutureOrder({ order_id: id })
    message.success('删除成功')
    // 重新加载任务列表
    await loadTasks()
  } catch (error) {
    console.error('删除失败:', error)
    message.error('删除失败，请重试')
  }
}

async function handleSave() {
  try {
    if (!modalFormRef.value) return
    await modalFormRef.value.validate()
    
    const submitData = {
      name: model.name || `任务 ${Date.now()}`,
      env: model.env,
      user_id: model.user_id,
      symbol: model.symbol,
      side: model.side,
      interval_ms: model.interval_ms,
      price_min: model.price_min,
      price_max: model.price_max,
      amount: model.amount,
      order_count: model.order_count,
      status: 0, // 初始状态
    }
    
    // 调用创建接口
    await api.createFutureOrder(submitData)
    message.success('新增成功')
    
    // 重置表单
    model.id = null
    model.name = ''
    model.env = ''
    model.user_id = ''
    model.token = ''
    model.symbol = ''
    model.side = null
    model.interval_ms = null
    model.price_min = null
    model.price_max = null
      model.amount = null
      model.order_count = null
      model.status = null
    
    // 重新加载任务列表
    await loadTasks()
  } catch (e) {
    console.error('保存失败:', e)
    if (e.message && e.message.includes('校验')) {
      message.error('表单校验未通过，请检查输入项')
    } else {
      message.error('保存失败，请重试')
    }
  }
}

function canStartFor(t) {
  // 数字 1 表示 运行/开始
  return t.status !== 1
}

function canStopFor(t) {
  // 只有运行中的任务(1)允许停止
  return t.status === 1
}

function statusClass(s) {
  if (s === 1) return 'status-running'
  if (s === 2) return 'status-stopped'
  if (s === 3) return 'status-cancelled'
  return 'status-init'
}

// 组件挂载时加载任务列表
onMounted(() => {
  loadTasks()
})

// 将数字或字符串状态规范为字符串用于展示
function normalizeStatus(s) {
  if (typeof s === 'number') {
    if (s === 1) return 'RUNNING'
    if (s === 2) return 'STOPPED'
    if (s === 3) return 'CANCELLED'
  }
  return s
}

// 获取展示用的状态文本：优先使用 model.status（如果存在且不是 RUNNING 则直接展示 model.status）；
// 若 model.status === 'RUNNING'，则退回显示任务自身的状态（task.status）
function getStatusText(task) {
  const m = normalizeStatus(model && model.status)
  if (m) {
    if (m === 'RUNNING') {
      return normalizeStatus(task.status) || 'RUNNING'
    }
    return m
  }
  return normalizeStatus(task.status) || task.status || 'INIT'
}

function getStatusType(statusText) {
  if (statusText === 'RUNNING') return 'success'
  if (statusText === 'PAUSED') return 'warning'
  if (statusText === 'STOPPED') return 'error'
  if (statusText === 'CANCELLED') return 'warning'
  return undefined
}
</script>

<template>
  <CommonPage :show-header="true">
    <div class="flex">
      <div class="flex-1">
     
        <NForm
          ref="modalFormRef"
          label-placement="left"
          label-align="left"
          :label-width="80"
          :model="model"
          :rules="rules"
        >
          <NFormItem path="env" class="mr-30" label="环境" >
            <NSelect
              v-model:value="model.env"
              :options="even_op"
              placeholder="请选择环境"
               class="w-420"
               
            />
          </NFormItem>
          <NFormItem path="user_id" class="mr-30" label="用户">
            <NSelect
              v-model:value="model.user_id"
              :options="user_op"
              placeholder="请选择用户"
              class="w-420"
            />
          </NFormItem>
          <!-- Token 暂时不用，先注释掉
          <NFormItem path="token" label="Token">
            <NInput
              v-model:value="model.token"
              type="textarea"
              placeholder="请输入token"
              :rows="3"
              class="w-420"
              style="width:420px;"
              clearable
              @paste="handleTokenPaste"
              @input="handleTokenInput"
            />
          </NFormItem>
          -->

          <p class="mb-20">铺单配置</p>

          <NFormItem path="symbol" class="mr-30" label="交易对">
            <NSelect
              v-model:value="model.symbol"
              :options="trad_op"
              placeholder="请选择交易对"
              class="w-420"
            />
          </NFormItem>
          <NFormItem path="side" class="mr-30" label="方向">
            <NSelect
              v-model:value="model.side"
              :options="side_op"
              placeholder="请选择方向"
              class="w-420"
            />
          </NFormItem>
          <NFormItem path="interval_ms" class="mr-30" label="频率(ms)">
            <NInputNumber
              v-model:value="model.interval_ms"
              :min="500"
              :precision="0"
              :step="500"
              clearable
              placeholder="请输入铺单间隔"
              class="w-420"
            />
          </NFormItem>

          <NFormItem path="price_min" class="mr-30" label="价格上限">
            <NInputNumber
              :min="0.00000001"
              v-model:value="model.price_min"
              clearable
              placeholder="请输入价格上限"
              class="w-420"
            />
          </NFormItem>
          <NFormItem path="price_max" class="mr-30" label="价格下限">
            <NInputNumber
              :min="0.00000001"
              v-model:value="model.price_max"
              clearable
              placeholder="请输入价格下限"
              class="w-420"
            />
          </NFormItem>

          <NFormItem path="amount" class="mr-30" label="数量">
            <NInputNumber
              :min="0.00000001"
              v-model:value="model.amount"
              clearable
              placeholder="请输入数量"
              class="w-420"
            />
          </NFormItem>

          <NFormItem path="order_count" class="mr-30" label="笔数">
            <NInputNumber
              :min="1"
              :precision="0"
              v-model:value="model.order_count"
              clearable
              placeholder="请输入挂单笔数"
              class="w-420"
            />
          </NFormItem>

          <NFormItem>
            <NButton type="primary" @click="handleSave">新增</NButton>
          </NFormItem>
        </NForm>
      </div>
      <div class="ml-20  right-panel">
        <div class="mb-20">
         
        </div>
        <NGrid :cols="2" x-gap="16" y-gap="16">
          <NGridItem v-for="task in tasks" :key="task.id">
            <NCard class="task-card" size="small">
              <template #header>
                <div class="task-card-header">
                  <div class="task-title">
                    {{ task.pair }} <span class="task-sub">| {{ task.side}}</span>
                  </div>
                  <div class="task-status-wrap">
                    <NTag :type="getStatusType(getStatusText(task))" size="small">{{
                      getStatusText(task)
                    }}</NTag>
                  </div>
                </div>
              </template>
              <NButton size="tiny" class="task-delete" @click="() => handleDelete(task.id)"
                >×</NButton
              >
              <div class="flex flex-col">
                <div class="task-meta">
                  {{ task.env }}-价格: {{ task.price_min || '-' }} -
                  {{ task.price_max || '-' }}-频率: {{ task.interval_ms || '-' }}ms-笔数:
                  {{ task.order_count || '-' }}
                </div>
                <div class="task-actions">
                  <NButton
                    size="medium"
                    @click="() => handleTaskAction(task.id, 'start')"
                    :disabled="!canStartFor(task)"
                    >▶ 开始</NButton
                  >
                  <NButton
                    size="medium"
                    class="ml-12"
                    type="error"
                    @click="() => handleTaskAction(task.id, 'stop')"
                    :disabled="!canStopFor(task)"
                    >■ 停止</NButton
                  >
                  <NButton
                    size="medium"
                    class="ml-12"
                    type="error"
                    @click="() => handleTaskAction(task.id, 'revoke')"
                    >■ 撤单</NButton
                  >
                </div>
              </div>
            </NCard>
          </NGridItem>
        </NGrid>
      </div>
    </div>
  </CommonPage>
</template>
<style scoped>
.right-panel {
  width: 800px;
}
.task-card {
  border: 1px solid #f0f0f0;
  border-radius: 10px;
  padding: 16px;
  background: #fff;
  margin-bottom: 14px;
  position: relative;
}
.task-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.task-title {
  font-weight: 700;
  font-size: 16px;
}
.task-sub {
  font-weight: 500;
  color: #888;
  margin-left: 8px;
  font-size: 13px;
}
.task-status-wrap {
  display: flex;
  align-items: center;
  font-size: 13px;
}
.task-status-text {
  margin-right: 8px;
  font-weight: 600;
}
.status-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}
.status-running {
  color: var(--success-color, #19be6b);
}
.status-running.status-dot {
  background: var(--success-color, #19be6b);
}
.status-paused {
  color: #f6a623;
}
.status-paused.status-dot {
  background: #f6a623;
}
.status-stopped {
  color: #f03e3e;
}
.status-stopped.status-dot {
  background: #f03e3e;
}
.status-init {
  color: #999;
}
.status-init.status-dot {
  background: #999;
}
.status-cancelled {
  color: #722ed1;
}
.status-cancelled.status-dot {
  background: #722ed1;
}
.task-actions {
  margin-top: 12px;
}
.task-meta {
  font-size: 13px;
  color: #666;
  flex: 0 0 auto;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
  word-break: break-all;
}


.task-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.task-delete {
  background: transparent;
  border: 0;
  color: #999;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  padding: 0;
  position: absolute;
  top: 8px;
  right: 8px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}
.task-delete:hover {
  color: #f03e3e;
  background: rgba(240, 62, 62, 0.06);
}
.n-form-item .n-form-item-label {
  text-align: left !important;
}
/* responsive grid */
@media (max-width: 900px) {
  .right-panel {
    width: 100%;
  }
  .n-grid {
    grid-template-columns: repeat(1, 1fr) !important;
  }
}
</style>
