import type { RotationConfig, SlotCount } from '../../api/types'

export const SLOT_COUNTS = [3, 2, 1] as const satisfies readonly SlotCount[]
export const SCRIPT_LIMIT = 16_000

export const DEFAULT_ENVIRONMENT = {
  enemy: {
    enemy_id: null, level: 100, difficulty_group: 1001, enemy_type: 1, pack_id: null,
    stage_atk_mult: 1, stage_hp_mult: 1, stage_poise_mult: 1, coop_players: 1, coop_tier: 'main',
    def_ratio_override: null, elements_override: null, cancel_level_pressure: false, enable_dynamic_toughness: null,
  },
  timing_mode: 'timed', kibo_auto_skill_mode: 'AUTO_CD', ai_gap_sec: 0.5, include_kibo_damage: true,
  crit_mode: 'expected',
} satisfies RotationEnvironment

export type RotationEnvironment = Pick<RotationConfig,
  'enemy' | 'timing_mode' | 'kibo_auto_skill_mode' | 'ai_gap_sec' | 'include_kibo_damage' | 'crit_mode'>

export const DEFAULT_ROTATION: RotationConfig = {
  ...DEFAULT_ENVIRONMENT, script: 'e q r a a a z2', initial_slot: 1, slot_count: null, combo_insertions: [],
}

const LEADING_TRIVIA = /^(?:\s|#[^\n]*(?=\n|$))*/
const PREFIX = /^@([^\s#@\[\]]*)/

export function scriptInitialSlot(script: string, fallback: number) {
  const leading = LEADING_TRIVIA.exec(script)![0]
  const prefix = PREFIX.exec(script.slice(leading.length))
  return prefix && /^[1-3]$/.test(prefix[1]) ? Number(prefix[1]) : fallback
}

export function setScriptInitialSlot(script: string, slot: number) {
  const leading = LEADING_TRIVIA.exec(script)![0]
  const rest = script.slice(leading.length)
  const prefix = PREFIX.exec(rest)
  const body = rest.slice(prefix?.[0].length ?? 0)
  const endOfComment = !rest && /#[^\n]*$/.test(leading) ? '\n' : ''
  return `${leading}${endOfComment}@${slot}${body && !/^\s/.test(body) ? ' ' : ''}${body}`
}
