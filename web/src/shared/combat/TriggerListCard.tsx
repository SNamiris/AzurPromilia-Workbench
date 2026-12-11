import { Zap } from 'lucide-react'
import type { Trigger, UnitSnapshot } from '../../api/types'
import { CD_SKILL_CHANNEL, ELEMENTS, STAT_LABELS, numberText } from './theme'
import { Badge, Card } from '../ui'

const SCOPES: Record<string, string> = {
  self: '自身', partner: '搭档', team: '全队', enemy: '敌方', elem_allies: '同属性友方',
  kibo: '奇波', target_ally: '目标友方',
  team_heroes: '全队角色', team_kibos: '全队奇波', all: '所有角色与奇波',
  slot_hero: '角色', slot_kibo: '奇波',
}

const CHANNEL_LABELS: Record<string, string> = {
  elem_dmg_up: '属性增伤', elem_dmg_down: '属性抗性', energy_restore: '星决蓄能',
  broken_damage_multiplier: '破韧易伤倍率', restraint_bonus: '克制增伤',
}
const RATIOS = new Set([
  'cri', 'cri_dmg', 'mastery_cr', 'sp_get_up', 'break_eff', 'dmg_up', 'dmg_down',
  'heal_up', 'def_pen_pct', 'skill_cd_down', 'elem_dmg_up', 'elem_dmg_down',
  'broken_damage_multiplier', 'restraint_bonus', CD_SKILL_CHANNEL,
])
const percent = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 4 })

export function TriggerRows({ triggers }: { triggers: Trigger[] }) {
  return triggers.map(trigger => <article className="trigger-row" key={trigger.id}>
    <header><strong>{trigger.name}</strong><Badge>{trigger.event}</Badge>
      <Badge color={trigger.active ? 'var(--success)' : 'var(--warn)'}>{trigger.active ? '已登记' : '停用'}</Badge>
      {trigger.id.startsWith('slot:') && <Badge>{trigger.id.split(':')[1]} 号位</Badge>}
      {trigger.source.startsWith('global:abyss:') && <Badge color="var(--gold)">深渊词条</Badge>}
      {trigger.source.startsWith('global:custom:') && <Badge color="var(--blue)">自定义增益</Badge>}
    </header>
    {trigger.effects.map(effect => {
      if (!('stat_channel' in effect)) return <p key={effect.id}>
        二阶转化 · {SCOPES[effect.source_owner]} {STAT_LABELS[effect.source_stat] || effect.source_stat}
        {' → '}{SCOPES[effect.target_owner]} {STAT_LABELS[effect.target_stat] || effect.target_stat}
        {' · 系数 '}{numberText.format(effect.slope)}{effect.notes && ` · ${effect.notes}`}
      </p>
      const [channel, element] = effect.stat_channel.split(':')
      const label = STAT_LABELS[effect.stat_channel] || CHANNEL_LABELS[channel] || channel
      const ratio = effect.stage === 'stage3_pct' || RATIOS.has(effect.stat_channel) || RATIOS.has(channel)
      return <p key={effect.id}>
        {effect.slot_index && `${effect.slot_index} 号位`}{SCOPES[effect.target_scope]} · {element && ELEMENTS[Number(element)]}{label}{' '}
        {ratio ? percent.format(effect.value) : numberText.format(effect.value)}
        {effect.tags.length > 0 && ` · ${effect.tags.join(' / ')}`}
        {effect.duration_sec !== null && ` · ${effect.duration_sec}s`}
        {effect.max_stacks > 1 && ` · ${effect.max_stacks} 层`}
        {effect.notes && ` · ${effect.notes}`}
      </p>
    })}
    {trigger.condition && <p>条件 {typeof trigger.condition === 'string' ? trigger.condition : JSON.stringify(trigger.condition)}</p>}
    {trigger.notes && <p>{trigger.notes.replace(/<[^>]*>/g, '').replaceAll('\\n', ' ')}</p>}
  </article>)
}

export function TriggerListCard({ triggers, unit, slot, stale }: {
  triggers: Trigger[]; unit?: UnitSnapshot; slot: number; stale?: boolean;
}) {
  const scoped = triggers.filter(trigger => trigger.id.startsWith(`slot:${slot}:`))
  const effects = triggers.filter(trigger => trigger.effects.some(effect =>
    ('stat_channel' in effect ? effect.target_scope : effect.target_owner) === 'team'))
  const crossProfession = unit?.soulessence && !unit.soulessence.passive_active

  return <Card title="三阶触发器" icon={<Zap size={17}/>} className="trigger-card"
    action={stale && <Badge color="var(--warn)">上次有效</Badge>}>
    <details className="fold">
      <summary>{slot} 号位 · 局部触发 <Badge>{scoped.length}</Badge></summary>
      {crossProfession && <p className="notice warning">跨职业佩戴，灵子职业被动停用。</p>}
      {scoped.length ? <TriggerRows triggers={scoped}/> : <p className="hint">当前槽位暂无已登记触发器。</p>}
    </details>
    <details className="fold">
      <summary>全队触发登记 <Badge>{triggers.length}</Badge></summary>
      {effects.length > 0 && <p className="hint">{effects.length} 项作用范围为全队。</p>}
      {triggers.length ? <TriggerRows triggers={triggers}/> : <p className="hint">编队暂无触发器。</p>}
    </details>
  </Card>
}
