export const REQUIREMENT_STATUS = {
  DRAFT: 'draft',
  PARSED: 'parsed',
  GENERATED: 'generated',
  REVIEWED: 'reviewed',
}

export const CASE_TYPE = {
  FUNCTIONAL: 'functional',
  EXCEPTION: 'exception',
  BOUNDARY: 'boundary',
  PERMISSION: 'permission',
}

export const CASE_REVIEW_STATUS = {
  PENDING: 'pending',
  PASSED: 'passed',
  REJECTED: 'rejected',
}

export const EXECUTION_RESULT = {
  PASSED: 'passed',
  FAILED: 'failed',
}

export const AI_TASK_STATUS = {
  RUNNING: 'running',
  SUCCESS: 'success',
  FAILED: 'failed',
  CANCELED: 'canceled',
}

export const AI_TASK_TYPE = {
  FUNCTION_CASE_GENERATE: 'function_case_generate',
  API_CASE_GENERATE: 'api_case_generate',
}

export const FEEDBACK_CATEGORY = {
  REQUIREMENT_GAP: 'requirement_gap',
  STEP_ERROR: 'step_error',
  ENV_ISSUE: 'env_issue',
  EXPECTATION_MISMATCH: 'expectation_mismatch',
}

export const requirementStatusOptions = [
  { label: '草稿', value: REQUIREMENT_STATUS.DRAFT },
  { label: '已解析', value: REQUIREMENT_STATUS.PARSED },
  { label: '已生成', value: REQUIREMENT_STATUS.GENERATED },
  { label: '已评审', value: REQUIREMENT_STATUS.REVIEWED },
]

export const caseTypeOptions = [
  { label: '功能用例', value: CASE_TYPE.FUNCTIONAL },
  { label: '异常用例', value: CASE_TYPE.EXCEPTION },
  { label: '边界用例', value: CASE_TYPE.BOUNDARY },
  { label: '权限/风控用例', value: CASE_TYPE.PERMISSION },
]

export const caseReviewStatusOptions = [
  { label: '待评审', value: CASE_REVIEW_STATUS.PENDING },
  { label: '已通过', value: CASE_REVIEW_STATUS.PASSED },
  { label: '已驳回', value: CASE_REVIEW_STATUS.REJECTED },
]

export const feedbackCategoryOptions = [
  { label: '需求缺失', value: FEEDBACK_CATEGORY.REQUIREMENT_GAP },
  { label: '步骤错误', value: FEEDBACK_CATEGORY.STEP_ERROR },
  { label: '环境问题', value: FEEDBACK_CATEGORY.ENV_ISSUE },
  { label: '预期不准', value: FEEDBACK_CATEGORY.EXPECTATION_MISMATCH },
]

export const aiTaskStatusOptions = [
  { label: '生成中', value: AI_TASK_STATUS.RUNNING },
  { label: '成功', value: AI_TASK_STATUS.SUCCESS },
  { label: '失败', value: AI_TASK_STATUS.FAILED },
  { label: '已取消', value: AI_TASK_STATUS.CANCELED },
]

export const promptTemplates = [
  {
    id: 'template-default-v1',
    name: '通用模板 v1',
    version: 'v1',
    description: '覆盖功能、异常、边界与权限场景',
  },
  {
    id: 'template-risk-v1',
    name: '风控模板 v1',
    version: 'v1',
    description: '增强权限与风控相关测试点',
  },
]

export const llmModelOptions = [
  { label: 'GPT-4o-mini', value: 'gpt-4o-mini' },
  { label: 'GPT-3.5-turbo', value: 'gpt-3.5-turbo' },
  { label: 'Gemini 2.0 Flash', value: 'gemini-2.0-flash' },
  { label: 'Gemini 1.5 Pro', value: 'gemini-1.5-pro' },
  { label: 'Qwen-Plus', value: 'qwen-plus' },
  { label: 'DeepSeek-Chat', value: 'deepseek-chat' },
]
