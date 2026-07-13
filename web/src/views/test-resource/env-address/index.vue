<template>
  <AppPage>
    <div class="env-page">
      <n-card class="env-card" :bordered="false" rounded-10>
        <div class="page-head">
          <div>
            <div class="page-title">环境地址</div>
          </div>
        </div>

        <div class="toolbar">
          <n-space class="toolbar-filters">
            <n-input
              v-model:value="searchDraft"
              clearable
              placeholder="搜索环境名称、地址或备注"
              class="search-input"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <n-icon :depth="3"><icon-mdi-magnify /></n-icon>
              </template>
            </n-input>
            <n-button type="primary" @click="handleSearch">查询</n-button>
          </n-space>
          <n-button type="primary" class="toolbar-action" @click="openAddModal">
            <template #icon>
              <n-icon><icon-mdi-plus /></n-icon>
            </template>
            添加环境
          </n-button>
        </div>

        <n-spin :show="loading">
          <n-empty
            v-if="!filteredEnvironments.length"
            class="empty-state"
            :description="keyword.trim() ? '没有匹配的环境地址' : '暂无环境地址'"
          />

          <div v-else class="address-table">
            <div class="table-head">
              <span>环境</span>
              <span>访问地址</span>
              <span>备注</span>
              <span>操作</span>
            </div>
            <div v-for="env in filteredEnvironments" :key="env.id" class="table-row">
              <div class="env-cell">
                <strong>{{ env.name || '未命名环境' }}</strong>
              </div>

              <a
                class="address-link"
                :href="normalizeOpenUrl(displayUrl(env)) || undefined"
                target="_blank"
                rel="noopener noreferrer"
                :title="displayUrl(env)"
              >
                {{ displayUrl(env) || '未配置访问地址' }}
                <n-icon><icon-mdi-open-in-new /></n-icon>
              </a>

              <div class="desc-cell">
                <div v-if="env.description" class="desc-text">
                  {{ env.description }}
                </div>
                <n-text v-else depth="3">-</n-text>
              </div>

              <div class="address-actions">
                <n-button tertiary size="small" type="primary" @click="openUrl(env)">
                  打开
                </n-button>
                <n-button tertiary size="small" @click="copyUrl(env)">
                  复制
                </n-button>
                <n-button tertiary size="small" @click="openEditModal(env)">
                  编辑
                </n-button>
                <n-popconfirm @positive-click="removeEnvironment(env.id)">
                  <template #trigger>
                    <n-button tertiary size="small" type="error">
                      删除
                    </n-button>
                  </template>
                  确定删除「{{ env.name || '未命名环境' }}」？
                </n-popconfirm>
              </div>
            </div>
          </div>
        </n-spin>
      </n-card>
    </div>

    <n-modal
      v-model:show="modalVisible"
      preset="card"
      :title="modalTitle"
      class="env-modal"
      style="width: 520px"
      @after-leave="resetModal"
    >
      <n-form class="env-form" label-placement="top" :show-feedback="false">
        <n-form-item label="环境名称">
          <n-input v-model:value="form.name" placeholder="如：测试环境、预发布环境" />
        </n-form-item>
        <n-form-item label="访问地址">
          <n-input v-model:value="form.baseUrl" placeholder="https://example.com" />
        </n-form-item>
        <n-form-item label="备注">
          <n-input
            v-model:value="form.description"
            type="textarea"
            placeholder="用途说明、账号提示等"
            :autosize="{ minRows: 3, maxRows: 5 }"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-space justify="end" class="modal-actions">
          <n-button @click="modalVisible = false">取消</n-button>
          <n-button type="primary" :loading="saving" @click="saveModal">保存</n-button>
        </n-space>
      </template>
    </n-modal>
  </AppPage>
</template>

<script setup>
import { computed, h, onMounted, reactive, ref } from 'vue'
import { Icon as IconifyIcon } from '@iconify/vue'
import { NIcon } from 'naive-ui'

const IconMdiPlus = { render: () => h(IconifyIcon, { icon: 'mdi:plus' }) }
const IconMdiMagnify = { render: () => h(IconifyIcon, { icon: 'mdi:magnify' }) }
const IconMdiOpenInNew = { render: () => h(IconifyIcon, { icon: 'mdi:open-in-new' }) }

const ENV_ADDRESS_STORAGE_KEY = 'TEST_RESOURCE_ENV_ADDRESS_LIST'

const searchDraft = ref('')
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const environments = ref([])
const modalVisible = ref(false)
const modalMode = ref('add')
const editingId = ref(null)

const form = reactive({
  name: '',
  baseUrl: '',
  description: '',
})

const modalTitle = computed(() => (modalMode.value === 'add' ? '添加环境' : '编辑环境'))

const filteredEnvironments = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  const list = [...environments.value].sort((a, b) =>
    String(a.name || '').localeCompare(String(b.name || ''), 'zh-CN'),
  )
  if (!q) return list
  return list.filter((item) => {
    const name = String(item.name || '').toLowerCase()
    const url = String(displayUrl(item)).toLowerCase()
    const desc = String(item.description || '').toLowerCase()
    return name.includes(q) || url.includes(q) || desc.includes(q)
  })
})

onMounted(loadEnvironments)

function handleSearch() {
  keyword.value = searchDraft.value.trim()
}

function displayUrl(env) {
  return String(env?.baseUrl || '').trim()
}

function normalizeOpenUrl(url) {
  const raw = String(url || '').trim()
  if (!raw) return ''
  if (/^https?:\/\//i.test(raw)) return raw
  return `http://${raw}`
}

async function loadEnvironments() {
  loading.value = true
  try {
    environments.value = getStoredAddresses()
  } finally {
    loading.value = false
  }
}

function getStoredAddresses() {
  try {
    const data = JSON.parse(localStorage.getItem(ENV_ADDRESS_STORAGE_KEY) || '[]')
    return Array.isArray(data) ? data : []
  } catch {
    return []
  }
}

function saveStoredAddresses(list) {
  localStorage.setItem(ENV_ADDRESS_STORAGE_KEY, JSON.stringify(list))
}

function createAddressId() {
  return `ADDR-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`
}

function formatNow() {
  return new Date().toISOString()
}

function resetForm() {
  form.name = ''
  form.baseUrl = ''
  form.description = ''
}

function openAddModal() {
  modalMode.value = 'add'
  editingId.value = null
  resetForm()
  modalVisible.value = true
}

function openEditModal(row) {
  modalMode.value = 'edit'
  editingId.value = row.id
  form.name = row.name || ''
  form.baseUrl = displayUrl(row)
  form.description = row.description || ''
  modalVisible.value = true
}

function resetModal() {
  editingId.value = null
  resetForm()
}

async function copyUrl(env) {
  const url = displayUrl(env)
  if (!url) {
    window.$message?.warning('该环境未配置地址')
    return
  }
  try {
    await navigator.clipboard.writeText(url)
    window.$message?.success('地址已复制')
  } catch {
    window.$message?.error('复制失败，请手动复制')
  }
}

function openUrl(env) {
  const href = normalizeOpenUrl(displayUrl(env))
  if (!href) {
    window.$message?.warning('该环境未配置地址')
    return
  }
  window.open(href, '_blank', 'noopener,noreferrer')
}

async function saveModal() {
  const name = form.name.trim()
  const baseUrl = form.baseUrl.trim()
  const description = form.description.trim()

  if (!name) {
    window.$message?.warning('请填写环境名称')
    return
  }
  if (!baseUrl) {
    window.$message?.warning('请填写访问地址')
    return
  }
  const duplicateName = environments.value.some((e) => e.name === name && e.id !== editingId.value)
  if (duplicateName) {
    window.$message?.warning('已存在同名环境')
    return
  }

  saving.value = true
  try {
    const now = formatNow()
    const list = getStoredAddresses()
    if (modalMode.value === 'edit' && editingId.value) {
      const index = list.findIndex((item) => item.id === editingId.value)
      if (index >= 0) {
        list[index] = {
          ...list[index],
          name,
          baseUrl,
          description,
          updatedAt: now,
        }
      }
    } else {
      list.unshift({
        id: createAddressId(),
        name,
        baseUrl,
        description,
        createdAt: now,
        updatedAt: now,
      })
    }
    saveStoredAddresses(list)
    modalVisible.value = false
    window.$message?.success('已保存')
    await loadEnvironments()
  } finally {
    saving.value = false
  }
}

function removeEnvironment(id) {
  const nextList = getStoredAddresses().filter((item) => item.id !== id)
  saveStoredAddresses(nextList)
  environments.value = nextList
  window.$message?.success('已删除')
}
</script>

<style scoped>
.env-page {
  width: 100%;
  max-width: none;
  box-sizing: border-box;
}

.env-card {
  min-height: 520px;
}

.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 12px;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--text-color-1);
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 0 14px;
}

.toolbar-filters {
  flex: 1;
  min-width: 0;
  flex-wrap: wrap;
}

.search-input {
  width: 300px;
}

.toolbar-action {
  flex: 0 0 auto;
}

.empty-state {
  padding: 72px 0;
}

.address-table {
  overflow: hidden;
  display: grid;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--card-color);
}

.table-head,
.table-row {
  display: grid;
  grid-template-columns: minmax(180px, 220px) minmax(280px, 0.9fr) minmax(320px, 0.8fr) minmax(180px, auto);
  align-items: center;
  column-gap: 16px;
}

.table-head {
  padding: 10px 14px;
  color: var(--text-color-3);
  font-size: 12px;
  background: rgba(127, 127, 127, 0.06);
}

.table-row {
  min-height: 58px;
  padding: 10px 14px;
  border-top: 1px solid var(--border-color);
  transition: background 0.15s ease;
}

.table-row:hover {
  background: rgba(31, 92, 180, 0.04);
}

.env-cell {
  display: flex;
  align-items: center;
  min-width: 0;
}

.env-cell strong {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.desc-cell {
  min-width: 0;
}

.desc-text {
  display: inline-block;
  max-width: 100%;
  padding: 3px 8px;
  border-radius: 4px;
  color: var(--text-color-2);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  background: rgba(127, 127, 127, 0.08);
}

.address-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  margin-top: 4px;
  color: var(--primary-color);
  font-size: 13px;
  line-height: 1.5;
  text-decoration: none;
  word-break: break-all;
}

.address-link:hover {
  text-decoration: underline;
}

.address-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  justify-content: flex-end;
  white-space: nowrap;
}

.env-modal :deep(.n-card-header) {
  padding: 22px 24px 14px;
}

.env-modal :deep(.n-card-header__main) {
  font-size: 18px;
  font-weight: 600;
}

.env-modal :deep(.n-card__content) {
  padding: 0 24px 18px;
}

.env-modal :deep(.n-card__action) {
  padding: 14px 24px 18px;
  border-top: 1px solid var(--border-color);
}

.env-form {
  display: grid;
  gap: 14px;
}

.env-form :deep(.n-form-item) {
  margin-bottom: 0;
}

.env-form :deep(.n-form-item-label) {
  padding-bottom: 6px;
  font-weight: 500;
}

.modal-actions {
  width: 100%;
}

@media (max-width: 900px) {
  .page-head,
  .toolbar {
    align-items: stretch;
    flex-direction: column;
  }

  .search-input {
    width: 100%;
  }

  .toolbar-filters {
    width: 100%;
  }

  .toolbar-action {
    width: 100%;
  }

  .address-table {
    border: 0;
    background: transparent;
    gap: 8px;
  }

  .table-head {
    display: none;
  }

  .table-row {
    grid-template-columns: 1fr;
    gap: 8px;
    padding: 12px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background: var(--card-color);
  }

  .address-actions {
    justify-content: flex-start;
    flex-wrap: wrap;
  }
}
</style>
