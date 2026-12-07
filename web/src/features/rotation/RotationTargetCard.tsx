import { Crosshair } from 'lucide-react'
import { named } from '../team/defaults'
import { ELEMENT_COLORS, ELEMENTS, formatStat } from '../../shared/combat/theme'
import type { Catalog, EnemyBuildConfig, EnemyRecord, Evaluation, RotationConfig } from '../../api/types'
import { Badge, Button, Card, NumberField, SearchSelect, SelectField, Switch } from '../../shared/ui'

type EnemyElement = NonNullable<EnemyBuildConfig['elements_override']>[number]

const ENEMY_TYPES = { 1: '首领', 2: '精英', 3: '杂兵' } as const
const DUMMY_PRESETS = [
  { value: 'boss100', label: 'Lv 100 标准首领', enemy_type: 1, level: 100 },
  { value: 'boss85', label: 'Lv 85 标准首领', enemy_type: 1, level: 85 },
  { value: 'elite', label: 'Lv 100 标准精英', enemy_type: 2, level: 100 },
  { value: 'minor', label: 'Lv 100 杂兵（无架势）', enemy_type: 3, level: 100 },
] as const

function enemyOption(enemy: EnemyRecord) {
  const group = ENEMY_TYPES[enemy.enemy_type]
  return {
    id: enemy.id, label: enemy.name, group, color: ELEMENT_COLORS[enemy.elements[0]],
    meta: [`#${enemy.id}`, group, enemy.elements.map(element => ELEMENTS[element]).join(' / ')].join(' · '),
  }
}

function stackOptions(snapshot: Evaluation | null) {
  const options = new Map<string, { slot: number; name: string; max: number }>()
  for (const trigger of snapshot?.triggers ?? []) {
    const owner = /^slot:([1-3]):kibo:/.exec(trigger.id)
    if (!owner || !trigger.active || trigger.event !== 'on_hit') continue
    const slot = Number(owner[1])
    for (const effect of trigger.effects) {
      if ('max_stacks' in effect && effect.max_stacks > 1) {
        options.set(`${slot}:${effect.name}`, { slot, name: effect.name, max: effect.max_stacks })
      }
    }
  }
  return [...options.values()]
}

export function RotationTargetCard({ catalog, config, snapshot, onChange }: {
  catalog: Catalog; config: RotationConfig; snapshot: Evaluation | null;
  onChange: (config: RotationConfig) => void;
}) {
  const { enemy } = config
  const selectedEnemy = named(catalog.enemies, enemy.enemy_id)
  const preset = enemy.enemy_id === null && DUMMY_PRESETS.find(
    item => item.enemy_type === enemy.enemy_type && item.level === enemy.level,
  )
  const stackFields = config.kibo_auto_skill_mode === 'MANUAL' ? stackOptions(snapshot) : []

  const update = (fields: Partial<RotationConfig>) => onChange({ ...config, ...fields })
  const updateEnemy = (fields: Partial<EnemyBuildConfig>) => update({ enemy: { ...enemy, ...fields } })

  function setStacks(slot: number, name: string, count: number) {
    const overrides = { ...config.kibo_passive_overrides }
    const slotOverrides = { ...overrides[slot] }
    if (count > 0) slotOverrides[name] = count
    else delete slotOverrides[name]
    if (Object.keys(slotOverrides).length) overrides[slot] = slotOverrides
    else delete overrides[slot]
    update({ kibo_passive_overrides: overrides })
  }

  return <Card title="敌方配置" icon={<Crosshair size={19}/>}>
    <SelectField label="木桩预设" value={preset ? preset.value : ''} options={preset ? [...DUMMY_PRESETS] : [
      { value: '', label: selectedEnemy ? '选择标准木桩预设' : '自定义木桩' }, ...DUMMY_PRESETS,
    ]} onChange={value => {
      const selected = DUMMY_PRESETS.find(item => item.value === value)
      if (selected) updateEnemy({ enemy_id: null, enemy_type: selected.enemy_type, level: selected.level })
    }}/>
    <div className="field-grid">
      <SearchSelect label="选择实表敌人" placeholder="选择实表敌人" options={catalog.enemies.map(enemyOption)}
        selected={selectedEnemy && enemyOption(selectedEnemy)} onSelect={enemy_id => updateEnemy({ enemy_id })}/>
    </div>
    {selectedEnemy && <div className="inline-actions mt-2">
      <Badge>{selectedEnemy.has_poise ? `破韧 ${formatStat(selectedEnemy.break_duration_sec, false)}s` : '无架势'}</Badge>
      {selectedEnemy.has_poise && <>
        {selectedEnemy.stage1_combo_point_bp !== null && <Badge>
          一阶段合击 {formatStat(selectedEnemy.stage1_combo_point_bp, true, true)}
        </Badge>}
        <Badge>濒危 {formatStat(selectedEnemy.critical_break_point_bp, true, true)}</Badge>
        <Badge>架势倍率 {formatStat(selectedEnemy.poise_ratio, false)}×</Badge>
        {selectedEnemy.diminishing_returns && <Badge>削韧递减</Badge>}
      </>}
      <Button variant="quiet" onClick={() => updateEnemy({ enemy_id: null })}>切回标准木桩</Button>
    </div>}
    <div className="field-grid two">
      <NumberField label="等级" value={enemy.level} min={1} max={110} onChange={level => updateEnemy({ level })}/>
      <SelectField label="敌人类型" value={selectedEnemy?.enemy_type ?? enemy.enemy_type} disabled={!!selectedEnemy}
        options={Object.entries(ENEMY_TYPES).map(([value, label]) => ({ value, label }))}
        onChange={value => updateEnemy({ enemy_type: Number(value) as EnemyBuildConfig['enemy_type'] })}/>
      <SelectField label="属性覆写" value={enemy.elements_override?.[0] ?? ''} options={[
        { value: '', label: '无覆写' }, ...ELEMENTS.slice(1).map((label, index) => ({ value: index + 1, label })),
      ]} onChange={value => updateEnemy({ elements_override: value ? [Number(value) as EnemyElement] : null })}/>
    </div>
    <div className="inline-actions mt-3">
      <Switch label="动态韧性递增" checked={enemy.enable_dynamic_toughness ?? false}
        onChange={enable_dynamic_toughness => updateEnemy({ enable_dynamic_toughness })}/>
      <Switch label="取消等级压制" checked={enemy.cancel_level_pressure}
        onChange={cancel_level_pressure => updateEnemy({ cancel_level_pressure })}/>
    </div>
    <details className="fold">
      <summary>高级倍率</summary>
      <div className="field-grid two">
        <NumberField label="关卡架势倍率" value={enemy.stage_poise_mult} min={0} max={Number.MAX_SAFE_INTEGER}
          step={0.05} suffix="×" onChange={stage_poise_mult => updateEnemy({ stage_poise_mult })}/>
        <label className="field"><span>防御倍率覆写</span>
          <input type="number" min={0} step="any" placeholder={`默认 ${selectedEnemy?.def_ratio ?? 1}`}
            value={enemy.def_ratio_override ?? ''} onChange={({ currentTarget: input }) => {
              if (input.validity.valid) updateEnemy({ def_ratio_override: input.value ? input.valueAsNumber : null })
            }}/>
        </label>
        <SelectField label="联机人数" value={enemy.coop_players}
          options={[1, 2, 3].map(value => ({ value, label: `${value} 人` }))}
          onChange={value => updateEnemy({ coop_players: Number(value) as EnemyBuildConfig['coop_players'] })}/>
      </div>
    </details>

    <h3 className="section-label">排轴模拟规则</h3>
    <div className="field-grid two">
      <SelectField label="时间模式" value={config.timing_mode} options={[
        { value: 'timed', label: '标准计时' }, { value: 'step', label: '纯步进对表' },
      ]} onChange={value => update({ timing_mode: value as RotationConfig['timing_mode'] })}/>
      <SelectField label="暴击口径" value={config.crit_mode} options={[
        { value: 'expected', label: '数学期望' }, { value: 'crit', label: '必暴' },
        { value: 'non_crit', label: '不暴' }, { value: 'random', label: '随机' },
      ]} onChange={value => update({ crit_mode: value as RotationConfig['crit_mode'] })}/>
    </div>
    <div className="field-grid">
      <SelectField label="奇波伴战小技能" value={config.kibo_auto_skill_mode} options={[
        { value: 'AUTO_CD', label: '按 CD 自动触发' }, { value: 'OFF', label: '关闭' },
        { value: 'MANUAL', label: '手动 qs1 / qs2' },
      ]} onChange={value => update({ kibo_auto_skill_mode: value as RotationConfig['kibo_auto_skill_mode'] })}/>
    </div>
    {config.kibo_auto_skill_mode === 'AUTO_CD' && <div className="field-grid two">
      <NumberField label="奇波行动间隔" value={config.ai_gap_sec} min={0} max={Number.MAX_SAFE_INTEGER}
        step={0.05} suffix="s" onChange={ai_gap_sec => update({ ai_gap_sec })}/>
    </div>}
    {config.kibo_auto_skill_mode === 'MANUAL' && <details className="fold" open>
      <summary>常驻叠层覆写</summary>
      {stackFields.length ? <div className="field-grid two">{stackFields.map(({ slot, name, max }) =>
        <label key={`${slot}:${name}`} className="field"><span>{slot} 号位 · {name}（上限 {max}）</span>
          <input type="number" min={0} max={max} step={1} placeholder="0"
            value={config.kibo_passive_overrides[slot]?.[name] ?? ''} onChange={({ currentTarget: input }) => {
              if (input.validity.valid) setStacks(slot, name, input.value ? input.valueAsNumber : 0)
            }}/>
        </label>)}</div> : <p className="hint">当前编队无可覆写的奇波命中叠层。</p>}
    </details>}
    <div className="inline-actions mt-3">
      <Switch label="总伤计入奇波伤害" checked={config.include_kibo_damage}
        onChange={include_kibo_damage => update({ include_kibo_damage })}/>
    </div>
  </Card>
}
