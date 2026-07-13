<template>
  <n-space align="center" :size="8" class="env-selector">
    <n-button quaternary circle size="small" title="新建环境" @click="emit('create')">+</n-button>
    <n-select
      :value="modelValue"
      filterable
      clearable
      placeholder="请选择环境"
      :options="envOptions"
      :render-label="renderLabel"
      :consistent-menu-width="false"
      style="min-width: 200px"
      @update:value="onSelect"
    >
      <template #action>
        <div class="env-select-footer" @mousedown.prevent @click="onManage">
          <TheIcon icon="material-symbols:settings-outline" :size="16" />
          <span>管理环境</span>
        </div>
      </template>
    </n-select>
  </n-space>
</template>

<script setup>
import { computed, h } from 'vue'
import TheIcon from '@/components/icon/TheIcon.vue'

const props = defineProps({
  modelValue: { type: String, default: null },
  environments: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'create', 'manage'])

const ENV_COLORS = ['#7c3aed', '#4f46e5', '#0891b2', '#059669', '#ea580c', '#be185d', '#475569']

/** 标准 label/value，避免 render-option 覆盖可点击节点导致无法切换 */
const envOptions = computed(() =>
  (props.environments || [])
    .filter((e) => e?.id)
    .map((e) => ({
      label: e.name || '未命名环境',
      value: String(e.id),
      env: e,
    })),
)

function badgeChar(name) {
  const text = String(name || '').trim()
  return text ? text[0] : '环'
}

function badgeColor(seed) {
  let hash = 0
  const s = String(seed || '')
  for (let i = 0; i < s.length; i += 1) hash = (hash + s.charCodeAt(i)) % ENV_COLORS.length
  return ENV_COLORS[hash]
}

function renderBadge(env, size = 20) {
  return h(
    'span',
    {
      style: {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: `${size}px`,
        height: `${size}px`,
        borderRadius: '4px',
        fontSize: '12px',
        fontWeight: '600',
        color: '#fff',
        background: badgeColor(env?.id || env?.name),
        flexShrink: '0',
      },
    },
    badgeChar(env?.name),
  )
}

/** 只改展示文案，保留选项节点自带的点击逻辑 */
function renderLabel(option) {
  const env = option?.env || props.environments.find((e) => String(e.id) === String(option?.value))
  const name = option?.label || env?.name || '未命名环境'
  return h('span', { style: 'display: inline-flex; align-items: center; gap: 8px' }, [
    env ? renderBadge(env) : null,
    h('span', null, name),
  ])
}

function onSelect(val) {
  emit('update:modelValue', val ?? null)
}

function onManage() {
  emit('manage')
}
</script>

<style scoped>
.env-select-footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 12px;
  cursor: pointer;
  border-top: 1px solid var(--n-divider-color);
  color: var(--n-text-color);
  font-size: 13px;
}
.env-select-footer:hover {
  background: var(--n-option-color-pending);
}
</style>
