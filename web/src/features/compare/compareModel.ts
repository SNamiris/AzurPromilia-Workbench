import { messageOf } from '../../api/client'
import type { EnemyPoiseProfile, RotationPresetSummary, RotationResult, SlotCount } from '../../api/types'
import { DEFAULT_ENVIRONMENT, type RotationEnvironment } from '../rotation/rotationConfig'

export type RunResult = Pick<RotationResult, 'summary' | 'warnings' | 'legality'> & {
  timingMode: RotationEnvironment['timing_mode']
  environmentKey: string
  presetVersion: string
}

export function staleReason(result: RunResult | undefined, issue: string, version: string, environmentKey: string) {
  if (!result) return ''
  if (issue || result.presetVersion !== version) return '预设已更新，结果过期，待重算'
  return result.environmentKey !== environmentKey ? '测试环境已更新，结果过期，待重算' : ''
}

export type Scenario = {
  id: number
  rotation: string
  team: string
  status: 'idle' | 'queued' | 'running' | 'done' | 'error'
  result?: RunResult
  error?: string
  openError?: string
  expanded?: boolean
  selectionChanged?: boolean
}

export type Group = {
  rows: Scenario[]
  baseId: number | null
  override: boolean
  environment: RotationEnvironment
}

export const newScenario = (id: number): Scenario => ({ id, rotation: '', team: '', status: 'idle' })
export const newGroup = (id: number): Group => ({
  rows: [newScenario(id)], baseId: id, override: false, environment: DEFAULT_ENVIRONMENT,
})

export function requireSize(size: SlotCount, rotationSize: SlotCount | null, teamSize: number) {
  if (rotationSize !== size) throw new Error(`轴预设人数不匹配，当前为 ${size} 人组，所选轴为 ${rotationSize} 人轴`)
  if (teamSize !== size) throw new Error(`整队预设人数不匹配，当前为 ${size} 人组，所选编队有 ${teamSize} 人`)
}

export async function runQueue<T>(items: T[], signal: AbortSignal, run: (item: T) => Promise<void>) {
  let index = 0
  async function worker() {
    while (!signal.aborted && index < items.length) await run(items[index++])
  }
  await Promise.all(Array.from({ length: Math.min(3, items.length) }, worker))
}

export async function readPreset<T>(request: Promise<T>, label: string) {
  try {
    return { ok: true, document: await request } as const
  } catch (error) {
    return { ok: false, error: `${label} · ${messageOf(error)}` } as const
  }
}

export function differences(candidate: RotationPresetSummary | undefined, baseline: RotationPresetSummary | undefined) {
  if (!candidate || !baseline) return []
  const labels: string[] = []
  if (candidate.enemy_id !== baseline.enemy_id || candidate.enemy_type !== baseline.enemy_type) labels.push('目标敌人')
  if (candidate.enemy_level !== baseline.enemy_level) labels.push('目标等级')
  if (candidate.timing_mode !== baseline.timing_mode) labels.push('计时模式')
  if (candidate.crit_mode !== baseline.crit_mode) labels.push('暴击口径')
  if (candidate.include_kibo_damage !== baseline.include_kibo_damage) labels.push('奇波伤害')
  return labels
}

export function poiseWarning(original: RotationPresetSummary | undefined, actual: EnemyPoiseProfile | undefined) {
  if (!original || !actual) return ''
  const profile = original.enemy_poise_profile
  const fields = Object.keys(profile) as (keyof EnemyPoiseProfile)[]
  if (fields.every(field => profile[field] === actual[field])) return ''
  return original.has_combo ? '目标架势条与原轴 Boss 不一致，原 f / 合击插点位置不能直接沿用，建议回到轴计算重新规划' :
    '目标架势条已变更，破韧节奏可能与原轴不同'
}

export const percentDelta = (value: number | null, baseline: number | null) =>
  value === null || baseline === null || baseline === 0 ? null : (value - baseline) / baseline

type PresetOption = { name: string; error?: string }
export function selectionIssue(name: string, label: string, preset: PresetOption | undefined,
  size: SlotCount, actualSize: number | undefined, loaded: boolean) {
  if (!name) return ''
  if (!preset) return loaded ? `${label}「${name}」已删除或不存在` : ''
  if (preset.error) return `${label}「${name}」已损坏 · ${preset.error}`
  return actualSize !== size ? `${label}「${name}」人数不匹配，当前为 ${size} 人组，预设为 ${actualSize} 人` : ''
}
