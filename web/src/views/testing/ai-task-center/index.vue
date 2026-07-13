<template>
  <AppPage>
    <n-space vertical :size="16" class="task-center">
      <n-card :bordered="false" class="summary-card">
        <n-space justify="space-between" align="center" class="toolbar">
          <div>
            <h2>AI 任务中心</h2>
          </div>
          <n-button type="primary" @click="loadTasks">刷新</n-button>
        </n-space>
      </n-card>

      <n-card :bordered="false" class="filter-card">
        <n-space class="filters">
          <n-select
            v-model:value="filters.taskType"
            clearable
            placeholder="任务类型"
            :options="taskTypeOptions"
            style="width: 180px"
          />
          <n-select
            v-model:value="filters.status"
            clearable
            placeholder="任务状态"
            :options="aiTaskStatusOptions"
            style="width: 160px"
          />
          <n-button type="primary" @click="loadTasks">查询</n-button>
        </n-space>
      </n-card>

      <n-card title="任务记录" :bordered="false" class="table-card">
        <n-data-table
          :columns="columns"
          :data="tasks"
          :bordered="false"
          :row-key="(row) => row.id"
          :pagination="{ pageSize: 10 }"
        />
      </n-card>
    </n-space>

    <n-drawer v-model:show="drawerVisible" width="720">
      <n-drawer-content title="任务详情">
        <n-space v-if="currentTask" vertical :size="12">
          <n-descriptions :column="2" bordered size="small">
            <n-descriptions-item label="任务类型">{{ taskTypeLabel[currentTask.taskType] || currentTask.taskType }}</n-descriptions-item>
            <n-descriptions-item label="状态">{{ statusLabel[currentTask.status] || currentTask.status }}</n-descriptions-item>
            <n-descriptions-item label="来源">{{ currentTask.sourceTitle || currentTask.sourceId || '-' }}</n-descriptions-item>
            <n-descriptions-item label="输出数量">{{ currentTask.outputCount || 0 }}</n-descriptions-item>
            <n-descriptions-item label="耗时">{{ currentTask.durationMs ? `${currentTask.durationMs} ms` : '-' }}</n-descriptions-item>
            <n-descriptions-item label="创建时间">{{ formatDateTime(currentTask.createdAt) }}</n-descriptions-item>
          </n-descriptions>
          <n-alert v-if="currentTask.errorMessage" type="error" :bordered="false">
            {{ currentTask.errorMessage }}
          </n-alert>
          <n-collapse>
            <n-collapse-item title="输入快照" name="input">
              <n-input type="textarea" readonly :value="formatJson(currentTask.inputSnapshot)" :autosize="{ minRows: 6, maxRows: 16 }" />
            </n-collapse-item>
            <n-collapse-item title="输出快照" name="output">
              <n-input type="textarea" readonly :value="formatJson(currentTask.outputSnapshot)" :autosize="{ minRows: 6, maxRows: 16 }" />
            </n-collapse-item>
          </n-collapse>
        </n-space>
      </n-drawer-content>
    </n-drawer>
  </AppPage>
</template>

<script setup>
import { h, onMounted, reactive, ref } from 'vue'
import { NButton, NTag } from 'naive-ui'
import api from '@/api'
import { formatDateTime } from '@/utils'
import { AI_TASK_TYPE, aiTaskStatusOptions } from '../shared/domain'

const tasks = ref([])
const drawerVisible = ref(false)
const currentTask = ref(null)
const filters = reactive({
  taskType: null,
  status: null,
})

const taskTypeOptions = [
  { label: '功能用例生成', value: AI_TASK_TYPE.FUNCTION_CASE_GENERATE },
  { label: '接口用例生成', value: AI_TASK_TYPE.API_CASE_GENERATE },
]

const taskTypeLabel = taskTypeOptions.reduce((acc, item) => {
  acc[item.value] = item.label
  return acc
}, {})

const statusLabel = aiTaskStatusOptions.reduce((acc, item) => {
  acc[item.value] = item.label
  return acc
}, {})

const statusType = {
  running: 'info',
  success: 'success',
  failed: 'error',
  canceled: 'warning',
}

const columns = [
  { title: '任务ID', key: 'id', width: 180, ellipsis: { tooltip: true } },
  { title: '任务类型', key: 'taskType', minWidth: 150, render: (row) => taskTypeLabel[row.taskType] || row.taskType || '-' },
  { title: '来源', key: 'sourceTitle', minWidth: 220, ellipsis: { tooltip: true } },
  {
    title: '状态',
    key: 'status',
    width: 100,
    render(row) {
      return h(NTag, { size: 'small', type: statusType[row.status] || 'default' }, () => statusLabel[row.status] || row.status || '-')
    },
  },
  { title: '输出', key: 'outputCount', width: 80, render: (row) => row.outputCount || 0 },
  { title: '耗时', key: 'durationMs', width: 110, render: (row) => (row.durationMs ? `${row.durationMs} ms` : '-') },
  { title: '时间', key: 'createdAt', width: 180, render: (row) => formatDateTime(row.createdAt) },
  {
    title: '操作',
    key: 'actions',
    width: 90,
    render(row) {
      return h(NButton, { size: 'small', onClick: () => openDetail(row) }, () => '详情')
    },
  },
]

onMounted(loadTasks)

async function loadTasks() {
  const { data } = await api.getTestingAiTasks(filters)
  tasks.value = data || []
}

function openDetail(row) {
  currentTask.value = row
  drawerVisible.value = true
}

function formatJson(value) {
  if (!value) return '{}'
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
</script>

<style scoped>
.task-center {
  width: 100%;
}

.summary-card,
.filter-card,
.table-card {
  border: 1px solid var(--border-color);
  border-radius: 8px;
}

.summary-card :deep(.n-card__content) {
  padding: 18px 20px;
}

.filter-card :deep(.n-card__content) {
  padding: 16px 20px;
}

.table-card :deep(.n-card-header) {
  padding: 18px 20px 12px;
}

.table-card :deep(.n-card__content) {
  padding: 0 20px 20px;
}

.toolbar {
  min-height: 34px;
}

.summary-card h2 {
  margin: 0;
  font-size: 22px;
  line-height: 1.35;
}

.filters {
  align-items: center;
  flex-wrap: wrap;
}

@media (max-width: 900px) {
  .toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
