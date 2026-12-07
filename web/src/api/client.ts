import type {
  Catalog, JsonRequest, JsonResponse, PresetConfigs, PresetDocument, PresetKind, PresetSummaries, SkillDetail,
} from './types'
import type { paths } from './generated'

async function request<T>(path: string, { method = 'GET', body, signal }: {
  method?: string; body?: unknown; signal?: AbortSignal;
} = {}): Promise<T> {
  try {
    const response = await fetch(path, {
      method, signal, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (response.status === 204) return undefined as T
    const data = await response.json().catch(() => null)
    if (!response.ok || data === null) {
      const detail = data?.detail
      throw new Error(typeof detail === 'string' ? detail : `服务响应异常（${response.status}）`)
    }
    return data as T
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof TypeError) throw new Error('无法连接计算服务，请检查 FastAPI 是否已启动')
    throw error
  }
}

export const messageOf = (error: unknown) => error instanceof Error ? error.message : String(error)
const presetPath = (kind: PresetKind, name: string) => `/api/presets/${kind}/${encodeURIComponent(name)}`
type PresetInput<T> = { config: T; yaml_text?: never } | { yaml_text: string; config?: never }

function post<P extends keyof paths>(path: P) {
  type Operation = paths[P]['post']
  return (body: JsonRequest<Operation>, signal?: AbortSignal) => {
    return request<JsonResponse<Operation>>(path, { method: 'POST', body, signal })
  }
}

export const api = {
  catalog: (signal?: AbortSignal) => request<Catalog>('/api/catalog', { signal }),
  presets: <K extends PresetKind>(kind: K, signal?: AbortSignal) =>
    request<PresetSummaries[K][]>(`/api/presets/${kind}`, { signal }),
  preset: <K extends PresetKind>(kind: K, name: string, signal?: AbortSignal) =>
    request<PresetDocument<K>>(presetPath(kind, name), { signal }),
  savePreset: <K extends PresetKind>(kind: K, name: string, body: PresetInput<PresetConfigs[K]>,
    createOnly: NonNullable<paths['/api/presets/{kind}/{name}']['put']['parameters']['query']>['create_only']) => {
    const payload: JsonRequest<paths['/api/presets/{kind}/{name}']['put']> = body
    const path = presetPath(kind, name) + (createOnly ? '?create_only=true' : '')
    return request<PresetDocument<K>>(path, { method: 'PUT', body: payload })
  },
  deletePreset: (kind: PresetKind, name: string) => request<void>(presetPath(kind, name), { method: 'DELETE' }),
  evaluate: post('/api/panel/evaluate'),
  compare: post('/api/panel/compare-factors'),
  skill: (hero: number, skill: number, level: number, signal: AbortSignal) =>
    request<SkillDetail>(`/api/heroes/${hero}/skills/${skill}?level=${level}`, { signal }),
  rotation: post('/api/rotation/validate'),
  rotationEnemy: post('/api/rotation/enemy-profile'),
  preprocessRotation: post('/api/rotation/preprocess'),
  simulateRotation: post('/api/rotation/simulate'),
  compareRotationFactors: post('/api/rotation/compare-factors'),
}
