<template>
  <AppPage>
    <div class="account-factory">
      <div class="factory-layout">
        <n-card title="注册参数" :bordered="false" class="panel config-panel">
          <n-form label-placement="top" :show-feedback="false">
            <div class="form-section">
              <div class="form-section-title">基础配置</div>
              <div class="form-grid">
                <n-form-item label="任务名称" class="span-2">
                  <n-input v-model:value="form.name" placeholder="例如：C2C 回归测试账号" />
                </n-form-item>
                <n-form-item label="注册环境">
                  <n-select
                    v-model:value="form.env"
                    :options="envOptions"
                    label-field="label"
                    value-field="value"
                  />
                </n-form-item>
                <n-form-item label="执行模式">
                  <n-switch v-model:value="form.simulate">
                    <template #checked>模拟生成</template>
                    <template #unchecked>真实注册</template>
                  </n-switch>
                </n-form-item>
                <n-form-item label="注册数量">
                  <n-input-number v-model:value="form.batchSize" :min="1" :max="100000" class="full" />
                </n-form-item>
                <n-form-item label="并发数">
                  <n-input-number v-model:value="form.concurrency" :min="1" :max="50" class="full" />
                </n-form-item>
              </div>
            </div>

            <div class="form-section">
              <div class="form-section-title">注册接口</div>
              <div class="form-grid">
                <n-form-item label="当前 Base URL" class="span-2">
                  <n-input :value="selectedEnv.baseUrl" readonly />
                </n-form-item>
                <n-form-item label="注册接口 Path" class="span-2">
                  <n-input v-model:value="form.registerPath" placeholder="/uc/register/email" />
                </n-form-item>
              </div>
            </div>

            <div class="form-section">
              <div class="form-section-title">账号规则</div>
              <div class="form-grid">
                <n-form-item label="邮箱前缀">
                  <n-input v-model:value="form.emailPrefix" placeholder="hb_test" />
                </n-form-item>
                <n-form-item label="邮箱域名">
                  <n-input v-model:value="form.emailDomain" placeholder="163.com" />
                </n-form-item>
                <n-form-item label="起始编号">
                  <n-input-number v-model:value="form.startNumber" :min="0" class="full" />
                </n-form-item>
                <n-form-item label="编号宽度">
                  <n-input-number v-model:value="form.numberWidth" :min="1" :max="12" class="full" />
                </n-form-item>
                <n-form-item label="默认密码" class="span-2">
                  <n-input v-model:value="form.defaultPassword" type="password" show-password-on="click" />
                </n-form-item>
              </div>
            </div>

            <div class="form-actions">
              <n-button type="primary" size="large" :loading="creating" @click="createTask">开始注册</n-button>
            </div>
          </n-form>
        </n-card>

        <div class="status-column">
          <n-card title="注册进度" :bordered="false" class="panel">
            <div v-if="!currentTask" class="empty-hint">暂无注册任务</div>
            <template v-else>
              <div class="progress-head">
                <div>
                  <div class="task-title">{{ currentTask.name || '账号注册任务' }}</div>
                  <div class="muted">{{ envLabel(currentTask.env) }} / {{ currentTask.baseUrl }}</div>
                </div>
                <n-tag :type="statusType(currentTask.status)">{{ statusText(currentTask.status) }}</n-tag>
              </div>
              <n-progress
                class="task-progress"
                type="line"
                :percentage="taskProgress(currentTask)"
                :indicator-placement="'inside'"
                :processing="canCancel(currentTask)"
              />
              <div class="progress-meta">
                <span>已处理 {{ processedCount }} / {{ currentTask.totalCount || 0 }}</span>
                <span>成功 {{ currentTask.successCount || 0 }}</span>
                <span>失败 {{ currentTask.failedCount || 0 }}</span>
                <span>并发 {{ currentTask.concurrency || 1 }}</span>
              </div>
              <div class="progress-actions">
                <n-button size="small" @click="refreshCurrentTask">刷新</n-button>
                <n-button size="small" type="error" secondary :disabled="!canCancel(currentTask)" @click="cancelTask(currentTask.id)">
                  取消
                </n-button>
              </div>
            </template>
          </n-card>

          <n-card title="结果汇总" :bordered="false" class="panel">
            <div v-if="!currentTask" class="empty-hint">任务完成后展示本次注册结果汇总</div>
            <template v-else>
              <div class="summary-grid">
                <div v-for="item in summaryItems" :key="item.label" class="summary-item">
                  <span>{{ item.label }}</span>
                  <strong>{{ item.value }}</strong>
                </div>
              </div>
              <n-alert v-if="currentTask.errorMessage" class="summary-alert" type="error" :bordered="false">
                {{ currentTask.errorMessage }}
              </n-alert>
              <div class="summary-actions">
                <n-button type="primary" secondary :disabled="!currentTask?.id" @click="downloadCsv(currentTask.id)">
                  导出结果 CSV
                </n-button>
              </div>
            </template>
          </n-card>
        </div>
      </div>

    </div>
  </AppPage>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import api from '@/api'
import { formatDateTime } from '@/utils'

const envOptions = [
  { label: '测试环境', value: 'test', baseUrl: 'https://devapi.dev6688.me' },
  { label: '预发布', value: 'pre', baseUrl: 'https://api.alpha-ex.org' },
]

const creating = ref(false)
const currentTask = ref(null)
let timer = null

const form = reactive({
  name: '',
  env: 'test',
  registerPath: '/uc/register/email',
  emailPrefix: 'hb_test',
  emailDomain: '163.com',
  startNumber: 1,
  numberWidth: 4,
  batchSize: 10,
  concurrency: 1,
  defaultPassword: 'Test123456',
  simulate: false,
})

const selectedEnv = computed(() => envOptions.find((item) => item.value === form.env) || envOptions[0])
const processedCount = computed(() => (currentTask.value?.successCount || 0) + (currentTask.value?.failedCount || 0))

const summaryItems = computed(() => {
  const task = currentTask.value || {}
  return [
    { label: '任务状态', value: statusText(task.status) },
    { label: '计划注册', value: task.totalCount || 0 },
    { label: '注册成功', value: task.successCount || 0 },
    { label: '注册失败', value: task.failedCount || 0 },
    { label: '成功率', value: successRate(task) },
    { label: '创建时间', value: formatDateTime(task.createdAt) || '-' },
  ]
})

function taskPayload() {
  return {
    ...form,
    baseUrl: selectedEnv.value.baseUrl,
    batchSize: Number(form.batchSize || 1),
    concurrency: Number(form.concurrency || 1),
    startNumber: Number(form.startNumber || 0),
    numberWidth: Number(form.numberWidth || 4),
  }
}

async function createTask() {
  creating.value = true
  try {
    const { data } = await api.createAccountFactoryTask(taskPayload())
    currentTask.value = data
    startPolling()
    window.$message?.success('注册任务已创建')
  } finally {
    creating.value = false
  }
}

async function selectTask(id) {
  const { data } = await api.getAccountFactoryTask(id)
  currentTask.value = data
  if (canCancel(data)) startPolling()
}

async function refreshCurrentTask() {
  if (!currentTask.value?.id) return
  await selectTask(currentTask.value.id)
}

async function cancelTask(id) {
  await api.cancelAccountFactoryTask(id)
  window.$message?.success('已提交取消')
  await selectTask(id)
}

function downloadCsv(id) {
  window.open(api.getAccountFactoryExportUrl(id), '_blank')
}

function envLabel(env) {
  return envOptions.find((item) => item.value === env)?.label || env || '-'
}

function canCancel(row) {
  return row && ['pending', 'running'].includes(row.status)
}

function taskProgress(row) {
  if (!row?.totalCount) return 0
  return Math.min(100, Math.round((((row.successCount || 0) + (row.failedCount || 0)) / row.totalCount) * 100))
}

function successRate(row) {
  if (!row?.totalCount) return '0%'
  return `${Math.round(((row.successCount || 0) / row.totalCount) * 100)}%`
}

function statusText(status) {
  return {
    pending: '等待中',
    running: '执行中',
    success: '成功',
    partial_success: '部分成功',
    failed: '失败',
    cancelled: '已取消',
  }[status] || status || '-'
}

function statusType(status) {
  return {
    pending: 'default',
    running: 'info',
    success: 'success',
    partial_success: 'warning',
    failed: 'error',
    cancelled: 'default',
  }[status] || 'default'
}

function startPolling() {
  stopPolling()
  timer = window.setInterval(async () => {
    if (!currentTask.value?.id) return
    await refreshCurrentTask()
    if (!canCancel(currentTask.value)) stopPolling()
  }, 2000)
}

function stopPolling() {
  if (timer) window.clearInterval(timer)
  timer = null
}

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.account-factory {
  width: 100%;
}

.factory-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 420px;
  gap: 16px;
  align-items: start;
}

.status-column {
  display: grid;
  gap: 16px;
}

.panel :deep(.n-card-header) {
  padding: 18px 20px 10px;
}

.panel :deep(.n-card-header__main) {
  font-size: 17px;
  font-weight: 600;
}

.panel :deep(.n-card__content) {
  padding: 0 20px 18px;
}

.config-panel :deep(.n-card__content) {
  padding-bottom: 20px;
}

.form-section {
  padding: 14px 0 16px;
  border-bottom: 1px solid var(--border-color);
}

.form-section:first-child {
  padding-top: 0;
}

.form-section:last-of-type {
  border-bottom: 0;
}

.form-section-title {
  margin-bottom: 12px;
  color: var(--text-color-1);
  font-size: 14px;
  font-weight: 600;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 18px;
}

.span-2 {
  grid-column: span 2;
}

.full {
  width: 100%;
}

.form-grid :deep(.n-form-item) {
  margin-bottom: 0;
}

.form-grid :deep(.n-form-item-label) {
  padding-bottom: 6px;
  font-weight: 500;
}

.form-actions {
  display: flex;
  justify-content: flex-start;
  padding-top: 18px;
}

.progress-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.task-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 16px;
  font-weight: 600;
}

.muted {
  margin-top: 4px;
  color: var(--text-color-3);
}

.task-progress {
  margin-top: 18px;
}

.progress-meta {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
  color: var(--text-color-2);
  font-size: 13px;
}

.progress-meta span {
  padding: 8px 10px;
  border-radius: 6px;
  background: rgba(127, 127, 127, 0.06);
}

.progress-actions {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.summary-item {
  min-width: 0;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: rgba(127, 127, 127, 0.04);
}

.summary-item span {
  display: block;
  color: var(--text-color-3);
  font-size: 12px;
}

.summary-item strong {
  display: block;
  overflow: hidden;
  margin-top: 7px;
  color: var(--text-color-1);
  font-size: 18px;
  line-height: 1.2;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.summary-alert {
  margin-top: 14px;
}

.summary-actions {
  margin-top: 16px;
}

.empty-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 112px;
  border: 1px dashed var(--border-color);
  border-radius: 8px;
  color: var(--text-color-3);
  background: rgba(127, 127, 127, 0.03);
}

@media (max-width: 1200px) {
  .factory-layout {
    grid-template-columns: 1fr;
  }

  .status-column {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .status-column,
  .form-grid,
  .summary-grid {
    grid-template-columns: 1fr;
  }

  .span-2 {
    grid-column: span 1;
  }

  .progress-head {
    flex-direction: column;
  }
}
</style>
