/** 环境编辑模型（单前置 URL + 变量表） */

export function createRowKey(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
}

export function envToEditorModel(env = {}) {
  let baseUrl = env.baseUrl || ''
  if (!baseUrl && env.baseUrlModules?.length) {
    const def = env.baseUrlModules.find((m) => m.isDefault) || env.baseUrlModules[0]
    baseUrl = def?.baseUrl || ''
  }

  let variableRows = env.variableRows || []
  if (!variableRows.length && env.variables && typeof env.variables === 'object') {
    variableRows = Object.entries(env.variables).map(([name, value]) => ({
      name,
      value: String(value ?? ''),
    }))
  }
  variableRows = variableRows.map((row) => ({
    _key: row._key || createRowKey('var'),
    name: row.name || '',
    value: row.value ?? row.remoteValue ?? '',
  }))

  return {
    id: env.id || '',
    name: env.name || '',
    description: env.description || '',
    baseUrl,
    variableRows,
  }
}

export function editorModelToPayload(model) {
  const variableRows = (model.variableRows || [])
    .filter((r) => r.name?.trim())
    .map(({ _key, ...rest }) => ({ name: rest.name.trim(), value: rest.value ?? '' }))

  const variables = {}
  variableRows.forEach((row) => {
    variables[row.name] = row.value
  })

  return {
    id: model.id || undefined,
    name: model.name?.trim() || '未命名环境',
    description: model.description || '',
    baseUrl: (model.baseUrl || '').trim(),
    variableRows,
    variables,
    baseUrlModules: [],
  }
}

export function dedupeEnvironments(list = []) {
  const map = new Map()
  ;(list || []).forEach((env) => {
    if (env?.id) map.set(env.id, env)
  })
  return [...map.values()].sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : -1))
}

export const SELECTED_ENV_STORAGE_KEY = 'api_test_selected_env'
