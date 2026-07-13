export const HTTP_METHODS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']

export const PARAM_IN_OPTIONS = [
  { label: 'Query', value: 'query' },
  { label: 'Path', value: 'path' },
  { label: 'Header', value: 'header' },
  { label: 'Body', value: 'body' },
]

export const PARAM_TYPE_OPTIONS = [
  { label: 'String', value: 'string' },
  { label: 'Number', value: 'number' },
  { label: 'Boolean', value: 'boolean' },
  { label: 'Object', value: 'object' },
  { label: 'Array', value: 'array' },
]

export const AUTH_TYPE_OPTIONS = [
  { label: '无', value: 'none' },
  { label: 'Bearer Token', value: 'bearer' },
  { label: 'API Key', value: 'api_key' },
  { label: 'Basic', value: 'basic' },
  { label: '自定义', value: 'custom' },
]

export const API_CASE_TYPE_OPTIONS = [
  { label: '正向', value: 'positive' },
  { label: '异常', value: 'negative' },
  { label: '边界', value: 'boundary' },
  { label: '鉴权', value: 'auth' },
  { label: '业务规则', value: 'business' },
]

export const ASSERTION_TYPE_OPTIONS = [
  { label: '状态码', value: 'status_code' },
  { label: 'JSON Path', value: 'json_path' },
  { label: '响应时间', value: 'response_time' },
  { label: '字段存在', value: 'field_exists' },
  { label: '字段类型', value: 'field_type' },
]

export const ASSERTION_OPERATOR_OPTIONS = [
  { label: '等于', value: 'equals' },
  { label: '不等于', value: 'not_equals' },
  { label: '包含', value: 'contains' },
  { label: '存在', value: 'exists' },
  { label: '不存在', value: 'not_exists' },
  { label: '大于', value: 'greater_than' },
  { label: '小于', value: 'less_than' },
]

export const methodTagType = {
  GET: 'success',
  POST: 'info',
  PUT: 'warning',
  DELETE: 'error',
  PATCH: 'default',
}

export const caseTypeLabel = Object.fromEntries(API_CASE_TYPE_OPTIONS.map((o) => [o.value, o.label]))
