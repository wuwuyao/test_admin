import { request } from '@/utils'
import { PIPELINE_REQUEST_TIMEOUT_MS, isCanceledError, ok, splitFunctionPoints } from './utils'

export { isCanceledError, splitFunctionPoints }

export async function parseRequirementLlm(payload = {}, options = {}) {
  const res = await request.post('/testing/parse-requirement', payload, {
    timeout: 180000,
    signal: options.signal,
  })
  return ok(res.data || { functionPoints: [], businessRules: [], riskPoints: [] })
}

export async function generateCasesPipeline(payload, options = {}) {
  const pointList = splitFunctionPoints(payload.functionPoints || '')
  const points = pointList.length ? pointList : ['整体功能']
  const res = await request.post(
    '/testing/generate-cases-pipeline',
    {
      requirementId: payload.requirementId,
      title: payload.title,
      module: payload.module,
      content: payload.content,
      model: payload.model,
      functionPoints: points.join('\n'),
      businessRules: payload.businessRules,
      riskPoints: payload.riskPoints,
      templateId: payload.templateId,
      dedup: payload.dedup,
      caseCount: payload.caseCount,
      types: payload.types,
      fromFeedback: payload.fromFeedback,
    },
    { timeout: PIPELINE_REQUEST_TIMEOUT_MS, signal: options.signal },
  )
  return res.data != null && typeof res.data === 'object' ? res.data : res || {}
}
