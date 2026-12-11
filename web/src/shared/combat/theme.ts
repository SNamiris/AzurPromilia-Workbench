import type { Catalog } from '../../api/types'

export const ELEMENTS = ['无', '火', '风', '地', '木', '冰', '水', '雷', '光', '暗']
export const ELEMENT_COLORS = [
  '#a3c3d0', '#ff6364', '#ff9537', '#ce8556', '#9ed948',
  '#59d7d4', '#60bbff', '#708bff', '#e2ca2a', '#8e65da',
]
export const QUALITY_COLORS = ['', '#94a3b8', '#4ade80', '#38bdf8', '#c084fc', '#facc15']
export const FACTOR_COLORS = ['', '#dc2626', '#f87171', '#cbd5e1', '#38bdf8', '#fbbf24', '#c084fc']
export const FACTOR_RARITIES = ['', '深红负面', '浅红负面', '1★ 普通', '2★ 优良', '3★ 卓越', '彩虹闪光']
export const SLOT_NAMES = ['', '武器', '上衣', '下装', '耳环', '戒指']
export const ROMAN = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
export const CD_SKILL_CHANNEL = 'other:115'
export const STAT_LABELS: Record<string, string> = {
  atk: '攻击', def_: '防御', max_hp: '生命', mastery: '超限强度', break_value: '破韧值',
  cri: '暴击率', cri_dmg: '暴击伤害', mastery_cr: '超限会心率', dmg_up: '通用增伤',
  sp_get_up: '能量回复', break_eff: '架势破坏效率', dmg_down: '伤害减免', heal_up: '治疗增幅',
  def_pen_pct: '防御穿透', skill_cd_down: '技能冷却缩减',
  [CD_SKILL_CHANNEL]: '通用冷却时间修正',
}
export const numberText = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 9 })

export function formatStat(value: number, ratio: boolean, ui = false, signed = false) {
  const display = ratio ? `${(ui ? value / 100 : value * 100).toFixed(ui ? 2 : 8).replace(/(\.\d*?[1-9])0+$|\.0+$/, '$1')}%`
    : numberText.format(value)
  return signed && value >= 0 ? `+${display}` : display
}

export function tableAttr(catalog: Catalog, id: string, value: number) {
  const attr = catalog.battle_info[id]
  return `${attr?.name || attr?.attrID || id} ${formatStat(value, !!attr?.isRatio, true, true)}`
}
