import { CD_SKILL_CHANNEL, ELEMENT_COLORS, ELEMENTS, STAT_LABELS, numberText } from '../../shared/combat/theme'
import type { ActiveBuffView, ParallelEventRecord, PoiseView, TimeRange, Values } from '../../api/types'
import { accentStyle, Badge } from '../../shared/ui'

const MARK_KEYS = ['fire', 'wind', 'earth', 'wood', 'ice', 'water', 'thunder', 'light', 'dark']
const POISE_STATES = {
  NORMAL: { label: '正常', color: 'var(--blue)' },
  STAGE1_COMBO: { label: '一阶段合击', color: 'var(--gold)' },
  CRITICAL_EXECUTE: { label: '濒危斩杀', color: 'var(--warn)' },
  BROKEN: { label: '破韧', color: 'var(--danger)' },
}
const BUFF_OPS = {
  CARRIED: '遗留', APPLY: '施加', REFRESH: '刷新', STACK: '叠层', CONSUME: '消耗', EXPIRE: '失效',
}
const EXTRA_CHANNELS: Record<string, string> = {
  def_pen_flat: '固定穿防', break_dmg_up: '破韧易伤', break_direct_dmg_up: '非超限破韧易伤',
  poise_taken_mult: '受削韧倍率', poise_damage_taken: '受削韧增幅', restraint_bonus: '克制增伤',
  all_elem_dmg_up: '全属伤', all_elem_dmg_down: '全属抗', elem_dmg_up: '伤', elem_dmg_down: '抗',
  broken_damage_multiplier: '破韧易伤倍率', energy_restore: '星决蓄能', energy_restore_ratio: '星决蓄能',
}
const RATIO_CHANNELS = new Set([
  'cri', 'cri_dmg', 'mastery_cr', 'sp_get_up', 'break_eff', 'dmg_up', 'dmg_down', 'heal_up',
  'def_pen_pct', 'skill_cd_down', 'elem_dmg_up', 'elem_dmg_down', 'all_elem_dmg_up', 'all_elem_dmg_down',
  'break_dmg_up', 'break_direct_dmg_up', 'poise_taken_mult', 'poise_damage_taken', 'restraint_bonus',
  'broken_damage_multiplier', 'energy_restore_ratio', CD_SKILL_CHANNEL,
])
const SIGNED_PCT = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const SIGNED_FLAT = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })

function formatBuffEffect(buff: ActiveBuffView) {
  const [channel, arg] = buff.stat_channel.split(':')
  const label = channel === 'elem_dmg_up' || channel === 'elem_dmg_down'
    ? `${ELEMENTS[Number(arg)] ?? arg}${EXTRA_CHANNELS[channel]}`
    : STAT_LABELS[buff.stat_channel] || EXTRA_CHANNELS[channel] || buff.stat_channel
  const total = buff.value * buff.stacks
  const ratio = buff.stage === 'stage3_pct' || RATIO_CHANNELS.has(buff.stat_channel) || RATIO_CHANNELS.has(channel)
  return `${label} ${ratio ? SIGNED_PCT.format(total) : SIGNED_FLAT.format(total)}`
}

export function TimeLabel({ range }: { range: TimeRange | null }) {
  return <span className="rot-number">{range ? `${range[0].toFixed(2)}–${range[1].toFixed(2)}s` : '—'}</span>
}

export function PoiseMeter({ poise }: { poise: PoiseView }) {
  const { current, max, pct, status, break_rem_sec: remaining } = poise
  const { label, color } = POISE_STATES[status]
  if (!max) return <span className="muted">无架势</span>
  return <div className="rot-poise" style={accentStyle(color)}>
    <div className="rot-poise-values rot-number">
      <span>{numberText.format(current)} / {numberText.format(max)}</span><span>{pct.toFixed(1)}%</span>
    </div>
    <div className="rot-meter" role="meter" aria-label="剩余架势" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}>
      <span style={{ width: `${pct}%` }}/>
    </div>
    <Badge color={color}>{label}{remaining !== null && ` · ${remaining.toFixed(2)}s`}</Badge>
  </div>
}

export function BuffList({ buffs }: { buffs: ActiveBuffView[] }) {
  if (!buffs.length) return <span className="muted">—</span>
  const groups = new Map<string, { head: ActiveBuffView; items: ActiveBuffView[] }>()
  for (const buff of buffs) {
    const key = `${buff.source}|${buff.name}|${buff.op}|${buff.stacks}|${buff.remaining_sec ?? ''}`
    const group = groups.get(key)
    if (group) group.items.push(buff)
    else groups.set(key, { head: buff, items: [buff] })
  }
  return <ul className="rot-detail-list">{[...groups.entries()].map(([key, { head, items }]) => <li key={key}>
    <strong title={head.source}>{head.name}</strong>
    <small>{[...new Set(items.map(formatBuffEffect))].join(' · ')}</small>
    <small>{BUFF_OPS[head.op]} · ×{head.stacks} · {head.remaining_sec === null ? '无计时' : `${head.remaining_sec.toFixed(2)}s`}</small>
  </li>)}</ul>
}

export function Marks({ marks, previous }: { marks: Values; previous?: Values }) {
  const pills = MARK_KEYS.flatMap((key, index) => {
    const count = marks[key] ?? 0
    const delta = previous ? count - (previous[key] ?? 0) : 0
    if (!count && !delta) return []
    return <Badge key={key} color={ELEMENT_COLORS[index + 1]}>
      {ELEMENTS[index + 1]} {count}{delta !== 0 && ` (${delta > 0 ? '+' : ''}${delta})`}
    </Badge>
  })
  return pills.length ? <div className="rot-marks">{pills}</div> : <span className="muted">—</span>
}

export function EventList({ events, log }: { events: ParallelEventRecord[]; log: string[] }) {
  if (!events.length && !log.length) return <span className="muted">—</span>
  return <ul className="rot-detail-list">{events.map((event, index) => <li key={index}>
    <strong>{event.source} · {event.action}</strong>
    <small>{event.t !== null && `${event.t.toFixed(2)}s · `}{event.slot} 号位 · {event.type}
      {event.dmg !== 0 && ` · ${numberText.format(event.dmg)} 伤害`}</small>
  </li>)}{log.map((entry, index) => <li key={`log:${index}`}>{entry}</li>)}</ul>
}
