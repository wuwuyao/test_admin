<template>
  <AppPage :show-footer="false">
    <div flex-1>
      <n-card rounded-10>
        <div flex items-center justify-between>
          <div flex items-center>
            <img rounded-full width="60" :src="userStore.avatar" />
            <div ml-10>
              <p text-20 font-semibold>
                {{ $t('views.workbench.text_hello', { username: userStore.name }) }}
              </p>
              <p mt-5 text-14 op-60>{{ $t('views.workbench.text_welcome') }}</p>
            </div>
          </div>
          <n-space :size="12" :wrap="false">
            <n-statistic v-for="item in statisticData" :key="item.id" v-bind="item"></n-statistic>
          </n-space>
        </div>
      </n-card>

      <n-card title="AI 测试概览" mt-15 rounded-10 :bordered="false" class="ai-workbench-card">
        <div class="ai-metrics">
          <div v-for="item in aiMetrics" :key="item.label" class="ai-metric">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.desc }}</small>
          </div>
        </div>
        <div class="ai-quick">
          <n-button type="primary" @click="go('/testing/requirement-center')">功能测试</n-button>
          <n-button type="primary" secondary @click="go('/testing/api-test')">接口测试</n-button>
          <n-button @click="go('/testing/ai-task-center')">AI任务中心</n-button>
        </div>
      </n-card>

      <n-grid :cols="2" :x-gap="15" :y-gap="15" mt-15 responsive="screen">
        <n-grid-item>
          <n-card title="最近 AI 任务" rounded-10 :bordered="false" class="panel-card">
            <n-data-table
              :columns="taskColumns"
              :data="recentTasks"
              :bordered="false"
              :pagination="false"
              :row-key="(row) => row.id"
            />
          </n-card>
        </n-grid-item>
        <n-grid-item>
          <n-card title="待处理事项" rounded-10 :bordered="false" class="panel-card">
            <n-data-table
              :columns="todoColumns"
              :data="todoRows"
              :bordered="false"
              :pagination="false"
              :row-key="(row) => row.id"
            />
          </n-card>
        </n-grid-item>
      </n-grid>
    </div>
  </AppPage>
</template>

<script setup>
import { useUserStore } from '@/store'
import { useI18n } from 'vue-i18n'
import { computed, h, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NTag } from 'naive-ui'
import api from '@/api'
import { formatDateTime } from '@/utils'
import { REQUIREMENT_STATUS } from '@/views/testing/shared/domain'

const { t } = useI18n({ useScope: 'global' })
const router = useRouter()
const requirements = ref([])
const functionPending = ref([])
const apiPending = ref([])
const runs = ref([])
const recentTasks = ref([])

const statisticData = computed(() => [
  {
    id: 0,
    label: t('views.workbench.label_number_of_items'),
    value: '25',
  },
  {
    id: 1,
    label: t('views.workbench.label_upcoming'),
    value: '4/16',
  },
  {
    id: 2,
    label: t('views.workbench.label_information'),
    value: '12',
  },
])

const aiMetrics = computed(() => [
  {
    label: 'AI 待采纳',
    value: functionPending.value.length + apiPending.value.length,
    desc: '功能/接口生成结果',
  },
  {
    label: '失败报告',
    value: runs.value.filter((item) => Number(item.passed || 0) < Number(item.total || 0)).length,
    desc: '接口执行未全通过',
  },
  {
    label: 'AI 任务',
    value: recentTasks.value.length,
    desc: '最近任务记录',
  },
  {
    label: '待生成需求',
    value: requirements.value.filter((item) =>
      [REQUIREMENT_STATUS.DRAFT, REQUIREMENT_STATUS.PARSED].includes(item.status),
    ).length,
    desc: '草稿/已解析需求',
  },
])

const todoRows = computed(() => [
  ...functionPending.value.map((item) => ({
    id: item.id,
    type: '功能用例待采纳',
    title: item.sourceTitle || item.sourceId || '-',
    count: item.caseCount || item.cases?.length || 0,
    path: '/testing/requirement-center',
  })),
  ...apiPending.value.map((item) => ({
    id: item.id,
    type: '接口用例待确认',
    title: item.apiName || item.apiId || '-',
    count: item.caseCount || item.cases?.length || 0,
    path: '/testing/api-test',
  })),
])

const statusType = {
  running: 'info',
  success: 'success',
  failed: 'error',
  canceled: 'warning',
}

const statusLabel = {
  running: '运行中',
  success: '成功',
  failed: '失败',
  canceled: '已取消',
}

const taskTypeLabel = {
  function_case_generate: '功能用例生成',
  api_case_generate: '接口用例生成',
}

const taskColumns = [
  { title: '任务', key: 'taskType', minWidth: 150, render: (row) => taskTypeLabel[row.taskType] || row.taskType || '-' },
  {
    title: '状态',
    key: 'status',
    width: 90,
    render(row) {
      return h(NTag, { size: 'small', type: statusType[row.status] || 'default' }, () => statusLabel[row.status] || row.status || '-')
    },
  },
  { title: '输出', key: 'outputCount', width: 80, render: (row) => row.outputCount || 0 },
  { title: '时间', key: 'createdAt', width: 180, render: (row) => formatDateTime(row.createdAt) },
]

const todoColumns = [
  { title: '事项', key: 'type', width: 140 },
  { title: '对象', key: 'title', minWidth: 180, ellipsis: { tooltip: true } },
  { title: '数量', key: 'count', width: 80, render: (row) => `${row.count} 条` },
  {
    title: '操作',
    key: 'actions',
    width: 90,
    render(row) {
      return h(NButton, { size: 'small', type: 'primary', secondary: true, onClick: () => go(row.path) }, () => '处理')
    },
  },
]

onMounted(loadAiTestingData)

async function loadAiTestingData() {
  const [reqRes, functionPendingRes, apiPendingRes, taskRes, runRes] = await Promise.all([
    api.getTestingRequirements(),
    api.getTestingPendingCaseBatches(),
    api.getApiTestPendingCaseBatches(),
    api.getTestingAiTasks(),
    api.getApiTestRuns(),
  ])
  requirements.value = reqRes.data || []
  functionPending.value = functionPendingRes.data || []
  apiPending.value = apiPendingRes.data || []
  recentTasks.value = (taskRes.data || []).slice(0, 6)
  runs.value = runRes.data || []
}

function go(path) {
  router.push(path)
}

const userStore = useUserStore()
</script>

<style scoped>
.ai-workbench-card,
.panel-card {
  border: 1px solid var(--border-color);
}

.ai-metrics {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
}

.ai-metric {
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: rgba(31, 92, 180, 0.04);
}

.ai-metric span,
.ai-metric small {
  color: var(--text-color-3);
}

.ai-metric strong {
  display: block;
  margin: 8px 0;
  font-size: 26px;
  line-height: 1;
}

.ai-quick {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}

.panel-card {
  min-height: 310px;
}
</style>
