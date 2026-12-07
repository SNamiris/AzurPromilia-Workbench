import { BookOpen, FolderOpen, Landmark, Plus, RotateCcw, Search, SlidersHorizontal, Trash2, Zap } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { TriggerRows } from '../../shared/combat/TriggerListCard'
import { accentStyle, Badge, Button, Card, NumberField, SelectField, Switch, Tabs } from '../../shared/ui'
import { api, messageOf } from '../../api/client'
import { named, newGlobalBonuses } from '../team/defaults'
import { ELEMENT_COLORS, ELEMENTS, STAT_LABELS } from '../../shared/combat/theme'
import { useTeam } from '../team/teamStore'
import type {
  Catalog, CustomModifier, CustomStage, CustomTarget, Evaluation, GlobalBonusConfig,
  IconographyConfig, IconographyElementTotals, IconographyMode, IconographySpecies, PartySlot, Stats, TeamConfig, Values,
} from '../../api/types'

type Change = (update: (config: GlobalBonusConfig) => GlobalBonusConfig) => void
type ConfigCard = { catalog: Catalog; bonuses: GlobalBonusConfig; change: Change }
const ICONOGRAPHY_MODES: { value: IconographyMode; label: string }[] = [
  { value: 'by_species', label: '按物种段位' },
  { value: 'direct_totals', label: '照抄元素总览' },
]
const STAGES: { value: CustomStage; label: string }[] = [
  { value: 'stage1_white', label: '一阶底值（界面绿字）' },
  { value: 'stage2_pct', label: '二阶百分比' }, { value: 'stage2_flat', label: '二阶平值' },
  { value: 'stage3_pct', label: '三阶百分比' }, { value: 'stage3_flat', label: '三阶平值' },
]
const TARGETS: { value: CustomTarget; label: string }[] = [
  { value: 'team_heroes', label: '全队角色' }, { value: 'team_kibos', label: '全队奇波' },
  { value: 'all', label: '所有角色与奇波' }, { value: 'slot_hero', label: '指定槽位角色' },
  { value: 'slot_kibo', label: '指定槽位奇波' },
]
const ABYSS_KIND = { permanent: '常驻', triggered: '触发', enemy: '敌方环境' }
const ABYSS_GROUP = { map: '关卡', optional: '自选' }
const amount = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 4, signDisplay: 'exceptZero' })
const percent = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 4, signDisplay: 'exceptZero' })

function withLevel(levels: Values, key: number, level?: number) {
  const next = { ...levels }
  if (level === undefined) delete next[key]
  else next[key] = level
  return next
}

function TotemsCard({ catalog, bonuses, change }: ConfigCard) {
  const totems = [...catalog.globals.totems].sort((a, b) => a.element_id - b.element_id)
  return <Card title="家园图腾" icon={<Landmark size={18}/>} action={<div className="inline-actions">
    <Button onClick={() => change(current => ({ ...current,
      totems: Object.fromEntries(totems.map(totem => [totem.build_id, totem.max_level])),
    }))}>全满 Lv 15</Button>
    <Button variant="quiet" onClick={() => change(current => ({ ...current, totems: {} }))}>全部清零</Button>
  </div>}>
    <div className="global-totem-grid">{totems.map(totem => {
      const level = bonuses.totems[totem.build_id] ?? 0
      const value = totem.levels[level]?.value ?? 0
      return <div key={totem.build_id} className="global-totem" style={accentStyle(totem.color)} title={totem.desc}>
        <div><strong>{totem.name}</strong><small>{totem.element_id
          ? ELEMENTS[totem.element_id] + '属性伤害增幅'
          : '算入一阶底值 · 吃生命% · 界面归绿字'}</small></div>
        <NumberField label={totem.name + '等级'} value={level} min={0} max={totem.max_level} onChange={next =>
          change(current => ({ ...current, totems: withLevel(current.totems, totem.build_id, next || undefined) }))}/>
        <strong className="global-totem-value">{totem.element_id ? '+' + (value / 100).toFixed(2) + '%' : '+' + value + ' HP'}</strong>
      </div>
    })}</div>
  </Card>
}

function rankLabel(labels: string[], level: number) {
  const name = labels[level]
  return name ? `Lv ${level} · ${name}` : `Lv ${level}`
}

function speciesLevel(config: IconographyConfig, pet: IconographySpecies) {
  return config.pet_overrides[pet.pet_id] ?? config.element_levels[pet.first_element] ?? config.default_level
}

function singleLevel(config: IconographyConfig, pet: IconographySpecies) {
  if (config.mode === 'direct_totals') return config.pet_overrides[pet.pet_id] ?? config.default_level
  return speciesLevel(config, pet)
}

function elementTotalValues(totals?: IconographyElementTotals): Values {
  if (!totals) return {}
  return {
    ...(totals.atk ? { '2001': totals.atk } : {}),
    ...(totals.def_ ? { '2003': totals.def_ } : {}),
    ...(totals.max_hp ? { '2005': totals.max_hp } : {}),
  }
}

function rewards(levels: Record<string, Values>, level: number) {
  const result: Values = {}
  for (const [unlock, attrs] of Object.entries(levels)) {
    if (Number(unlock) > level) continue
    for (const [key, value] of Object.entries(attrs)) result[key] = (result[key] ?? 0) + value
  }
  return result
}

function rewardText(values: Values, decay = 1) {
  return [['2001', '攻'], ['2003', '防'], ['2005', '血']].map(([key, label]) =>
    '+' + amount.format((values[key] ?? 0) * decay).replace(/^\+/, '') + label).join(' / ')
}

function IconographyCard({ catalog, bonuses, change, slots, evaluated }: ConfigCard & {
  slots: PartySlot[]; evaluated?: Evaluation['global_summary']['kibo_iconography'];
}) {
  const [query, setQuery] = useState('')
  const [shown, setShown] = useState(24)
  const config = bonuses.kibo_iconography
  const { level_labels: levelLabels, elements, species } = catalog.globals.iconography
  const levelOptions = useMemo(
    () => Array.from({ length: 11 }, (_, value) => ({ value, label: rankLabel(levelLabels, value) })),
    [levelLabels],
  )
  const { bySpeciesCollected, levelSums } = useMemo(() => {
    const bySpeciesCollected: Record<number, Values> = {}
    const levelSums: Record<number, number> = {}
    for (const pet of species) {
      const level = speciesLevel(config, pet)
      levelSums[pet.first_element] = (levelSums[pet.first_element] ?? 0) + level
      const sum = bySpeciesCollected[pet.first_element] ??= {}
      for (const [attr, value] of Object.entries(rewards(pet.element_by_level, level))) {
        sum[attr] = (sum[attr] ?? 0) + value
      }
    }
    return { bySpeciesCollected, levelSums }
  }, [species, config])
  const activeElementAttrs = useMemo(() => {
    if (config.mode !== 'direct_totals') return bySpeciesCollected
    const result: Record<number, Values> = {}
    for (const element of Object.values(elements)) {
      result[element.element_id] = elementTotalValues(config.element_totals[element.element_id])
    }
    return result
  }, [config.mode, config.element_totals, elements, bySpeciesCollected])

  const update = (apply: (icon: IconographyConfig) => IconographyConfig) =>
    change(current => ({ ...current, kibo_iconography: apply(current.kibo_iconography) }))

  function setElementTotal(elementId: number, patch: Partial<IconographyElementTotals>) {
    update(current => {
      const prev = current.element_totals[elementId] ?? { atk: 0, def_: 0, max_hp: 0 }
      const next: IconographyElementTotals = {
        atk: Math.max(0, Math.trunc(patch.atk ?? prev.atk)),
        def_: Math.max(0, Math.trunc(patch.def_ ?? prev.def_)),
        max_hp: Math.max(0, Math.trunc(patch.max_hp ?? prev.max_hp)),
      }
      const element_totals = { ...current.element_totals }
      if (!next.atk && !next.def_ && !next.max_hp) delete element_totals[elementId]
      else element_totals[elementId] = next
      return { ...current, element_totals }
    })
  }

  function fillAllMaxTotals() {
    update(current => ({
      ...current,
      element_totals: Object.fromEntries(Object.values(elements).map(el => [el.element_id, {
        atk: el.max_element_attrs['2001'] ?? 0,
        def_: el.max_element_attrs['2003'] ?? 0,
        max_hp: el.max_element_attrs['2005'] ?? 0,
      }])),
    }))
  }

  function syncTotalsFromSpecies() {
    update(current => {
      const element_totals: Record<number, IconographyElementTotals> = {}
      for (const el of Object.values(elements)) {
        const vals = bySpeciesCollected[el.element_id] ?? {}
        const atk = vals['2001'] ?? 0
        const def_ = vals['2003'] ?? 0
        const max_hp = vals['2005'] ?? 0
        if (atk || def_ || max_hp) element_totals[el.element_id] = { atk, def_, max_hp }
      }
      return { ...current, element_totals }
    })
  }

  const matches = species.filter(pet => (pet.name + ' ' + pet.pet_id + ' ' + ELEMENTS[pet.first_element])
    .includes(query.trim()))

  function override(pet: IconographySpecies) {
    const inherited = config.mode === 'direct_totals'
      ? config.default_level
      : (config.element_levels[pet.first_element] ?? config.default_level)
    return <SelectField label={pet.name + '个体段位'} value={config.pet_overrides[pet.pet_id] ?? ''}
      options={[{ value: '', label: '沿用 ' + rankLabel(levelLabels, inherited) }, ...levelOptions]} onChange={value =>
        update(current => ({ ...current, pet_overrides: withLevel(current.pet_overrides, pet.pet_id, value === '' ? undefined : Number(value)) }))}/>
  }

  return <Card title="奇波图鉴调查加成" icon={<BookOpen size={18}/>}
    action={<Tabs label="图鉴录入方式" options={ICONOGRAPHY_MODES} value={config.mode}
      onChange={mode => update(current => ({ ...current, mode }))}/>}>
    {config.mode === 'by_species' ? <>
      <div className="global-icon-controls">
        <SelectField label="全局默认段位" value={config.default_level} options={levelOptions}
          onChange={value => update(current => ({ ...current, default_level: Number(value) }))}/>
        <div className="inline-actions">
          {[0, 4, 10].map(level => <Button key={level} variant={level === 0 ? 'quiet' : undefined} onClick={() =>
            update(current => ({ ...current, default_level: level, element_levels: {}, pet_overrides: {} }))}>
            {level === 0 ? '全清零' : level === 4 ? '全合星Ⅰ（元素满）' : '全结星（全满）'}
          </Button>)}
        </div>
      </div>
      <p className="hint top-hint">
        同元素共享加成在每只物种达到 <strong>合星Ⅰ（Lv 4）</strong> 时一次性解锁（按物种固定提供 +24 攻 / +6 防 / +120 血 之一）；其余偶档（新星Ⅱ / 合星Ⅲ / 伴星Ⅱ / 结星）仅作用于该物种自身。元素卡上的「调查等级」为该元素各物种等级之和。
      </p>
      <div className="global-element-grid">{Object.values(elements).map(element => {
        const id = element.element_id
        return <div className="global-element" key={id} style={accentStyle(ELEMENT_COLORS[id])}>
          <div className="global-element-head">
            <strong>{ELEMENTS[id]}元素 · {element.pet_count} 种</strong>
            <small title="该主元素下所有图鉴物种的调查等级总和">调查等级 {levelSums[id] ?? 0} / {element.pet_count * 10}</small>
          </div>
          <SelectField label={ELEMENTS[id] + '元素统一段位'} value={config.element_levels[id] ?? ''}
            options={[{ value: '', label: '沿用 ' + rankLabel(levelLabels, config.default_level) }, ...levelOptions]} onChange={value =>
              update(current => ({ ...current, element_levels: withLevel(current.element_levels, id, value === '' ? undefined : Number(value)) }))}/>
          <small>{rewardText(bySpeciesCollected[id] ?? {})}</small>
        </div>
      })}</div>
    </> : <>
      <div className="global-icon-controls">
        <SelectField label="出战奇波默认段位（个体）" value={config.default_level} options={levelOptions}
          onChange={value => update(current => ({ ...current, default_level: Number(value) }))}/>
        <div className="inline-actions">
          <Button onClick={fillAllMaxTotals}>元素全满编</Button>
          <Button onClick={syncTotalsFromSpecies}>从段位同步</Button>
          <Button variant="quiet" onClick={() => update(current => ({ ...current, element_totals: {} }))}>清空总览</Button>
        </div>
      </div>
      <p className="hint top-hint">
        直接照抄游戏「星临图志 → 属性加成总览」各元素显示的 +攻 / +防 / +血（每只合星Ⅰ分别加 24 攻 / 6 防 / 120 血）；下方再为当前出战奇波选择自身段位以计入个体加成（新星Ⅱ +16 攻 / 合星Ⅲ +4 防 / 伴星Ⅱ +4 防 / 结星 +80 血）。
      </p>
      <div className="global-element-grid">{Object.values(elements).map(element => {
        const id = element.element_id
        const current = config.element_totals[id] ?? { atk: 0, def_: 0, max_hp: 0 }
        const maxAtk = element.max_element_attrs['2001'] ?? 0
        const maxDef = element.max_element_attrs['2003'] ?? 0
        const maxHp = element.max_element_attrs['2005'] ?? 0
        const hasAny = !!(current.atk || current.def_ || current.max_hp)
        return <div className="global-element" key={id} style={accentStyle(ELEMENT_COLORS[id])}>
          <div className="global-element-head">
            <strong>{ELEMENTS[id]}元素</strong>
            <div className="inline-actions">
              <button type="button" className="text-button" onClick={() =>
                setElementTotal(id, { atk: maxAtk, def_: maxDef, max_hp: maxHp })}>填满</button>
              {hasAny && <button type="button" className="text-button" onClick={() =>
                setElementTotal(id, { atk: 0, def_: 0, max_hp: 0 })}>清零</button>}
            </div>
          </div>
          <div className="global-element-inputs">
            <NumberField label="攻" value={current.atk} min={0} max={99999} step={1}
              onChange={atk => setElementTotal(id, { atk })}/>
            <NumberField label="防" value={current.def_} min={0} max={99999} step={1}
              onChange={def_ => setElementTotal(id, { def_ })}/>
            <NumberField label="血" value={current.max_hp} min={0} max={999999} step={1}
              onChange={max_hp => setElementTotal(id, { max_hp })}/>
          </div>
          <small>满编上限 {rewardText(element.max_element_attrs)}</small>
        </div>
      })}</div>
    </>}
    <h3 className="section-label">当前编队奇波个体段位</h3>
    <div className="global-party-pets">
      {[0, 1, 2].map(index => {
        const build = slots[index]?.kibo
        const kibo = named(catalog.kibos, build?.pet_id)
        if (!build || !kibo) return <div className="global-pet-row muted" key={index}>{index + 1} 号位 · 无奇波</div>
        const pet = species.find(row => row.pet_id === kibo.id)
        const single = pet ? rewards(pet.single_by_level, singleLevel(config, pet)) : {}
        const element = activeElementAttrs[kibo.elements[0]] ?? {}
        const total = Object.fromEntries(['2001', '2003', '2005'].map(key => [key, (single[key] ?? 0) + (element[key] ?? 0)]))
        const decay = bonuses.enabled ? 1 - build.link_decay_ratio : 0
        const applied = evaluated?.[index + 1]?.effective_total
        return <div className="global-pet-row" key={index}>
          <div><strong>{index + 1} 号位 · {kibo.name}</strong>
            <p className="hint">个体 {rewardText(single, decay)} ＋ 元素 {rewardText(element, decay)} ＝ 实得 {applied
              ? rewardText(applied) : rewardText(total, decay)}</p>
          </div>
          {pet ? override(pet) : <small className="muted">仅有元素收集加成</small>}
        </div>
      })}
    </div>
    <details className="fold global-species">
      <summary>全部物种{config.mode === 'direct_totals' ? '个体段位' : '调查'}覆盖 <Badge>{species.length}</Badge></summary>
      <label className="search-field"><Search size={16}/><input type="search" aria-label="搜索图鉴物种"
        placeholder="搜索物种名称、元素或 ID" value={query} onChange={event => { setQuery(event.target.value); setShown(24) }}/></label>
      <div className="global-species-grid">{matches.slice(0, shown).map(pet => <div className="global-pet-row" key={pet.pet_id}>
        <span><Badge color={ELEMENT_COLORS[pet.first_element]}>{ELEMENTS[pet.first_element]}</Badge> {pet.name}</span>{override(pet)}
      </div>)}</div>
      {!matches.length && <p className="hint">没有符合条件的物种。</p>}
      {shown < matches.length && <Button onClick={() => setShown(count => count + 24)}>显示更多（{matches.length - shown}）</Button>}
    </details>
  </Card>
}

function AbyssCard({ catalog, bonuses, change }: ConfigCard) {
  const [query, setQuery] = useState('')
  const [group, setGroup] = useState('')
  const [kind, setKind] = useState('')
  const selected = new Set(bonuses.abyss_buff_ids)
  const list = catalog.globals.abyss_buffs.filter(buff => (!group || group === buff.group) && (!kind || kind === buff.kind)
    && (buff.name + ' ' + buff.description + ' ' + buff.id).includes(query.trim()))
  return <Card title="深渊环境词条" icon={<Zap size={18}/>} action={<div className="inline-actions">
    <Badge>已选 {selected.size}</Badge><Button variant="quiet" disabled={!selected.size}
      onClick={() => change(current => ({ ...current, abyss_buff_ids: [] }))}>清空词条</Button>
  </div>}>
    <p className="hint top-hint">三阶战斗内触发，不计入局外面板。</p>
    <div className="global-filters">
      <label className="search-field"><Search size={16}/><input type="search" aria-label="搜索深渊词条"
        placeholder="搜索名称、效果或 ID" value={query} onChange={event => setQuery(event.target.value)}/></label>
      <SelectField label="来源" value={group} onChange={setGroup}
        options={[{ value: '', label: '全部来源' }, ...Object.entries(ABYSS_GROUP).map(([value, label]) => ({ value, label }))]}/>
      <SelectField label="效果" value={kind} onChange={setKind}
        options={[{ value: '', label: '全部效果' }, ...Object.entries(ABYSS_KIND).map(([value, label]) => ({ value, label }))]}/>
    </div>
    <div className="global-abyss-grid">{list.map(buff => <button key={buff.id} type="button" className="global-abyss"
      aria-pressed={selected.has(buff.id)} onClick={() => change(current => ({ ...current,
        abyss_buff_ids: current.abyss_buff_ids.includes(buff.id) ? current.abyss_buff_ids.filter(id => id !== buff.id)
          : [...current.abyss_buff_ids, buff.id],
      }))}>
      <span><strong>{buff.name}</strong><small>{ABYSS_GROUP[buff.group]} · {ABYSS_KIND[buff.kind]}</small></span>
      <span>{buff.description.split(/(\d+(?:\.\d+)?(?:%|秒|点|层)?)/g).map((part, index) =>
        index % 2 ? <b key={index}>{part}</b> : part)}</span>
    </button>)}</div>
    {!list.length && <p className="hint">没有符合条件的词条。</p>}
  </Card>
}

function CustomCard({ catalog, bonuses, change }: ConfigCard) {
  const statOptions = (stage: CustomStage) => catalog.globals.custom_stats.filter(stat => stat.stages.includes(stage))
  const edit = (id: string, props: Partial<CustomModifier>) => change(current => ({ ...current,
    custom_modifiers: current.custom_modifiers.map(mod => mod.id === id ? { ...mod, ...props } : mod),
  }))
  function add() {
    const id = Array.from(crypto.getRandomValues(new Uint32Array(2)), value => value.toString(16)).join('-')
    change(current => ({ ...current, custom_modifiers: [...current.custom_modifiers, {
      id, name: '', enabled: true, target_scope: 'team_heroes', slot_index: null,
      stage: 'stage2_flat', stat: 'atk', value: 0, notes: '',
    }] }))
  }
  return <Card title="自定义额外属性" icon={<SlidersHorizontal size={18}/>} action={<Button onClick={add}><Plus size={16}/>新增条目</Button>}>
    {bonuses.custom_modifiers.map(mod => {
      const options = statOptions(mod.stage)
      const stat = options.find(option => option.stat === mod.stat)
      const ratio = !!stat?.is_ratio || mod.stage.endsWith('_pct')
      const limit = 3.402823466e38 * (ratio ? 100 : 1)
      return <article className="global-custom" key={mod.id}>
        <div className="global-custom-header">
          <label className="field"><span>增益名称</span><input value={mod.name} maxLength={64} placeholder="未命名增益"
            onChange={event => edit(mod.id, { name: event.target.value })}/></label>
          <Switch label="启用" checked={mod.enabled} onChange={enabled => edit(mod.id, { enabled })}/>
          <Button className="icon-button" variant="quiet" aria-label={'删除 ' + (mod.name || '自定义条目')}
            onClick={() => change(current => ({ ...current, custom_modifiers: current.custom_modifiers.filter(item => item.id !== mod.id) }))}>
            <Trash2 size={16}/>
          </Button>
        </div>
        <div className="field-grid three">
          <SelectField label="作用目标" value={mod.target_scope} options={TARGETS} onChange={value => edit(mod.id, {
            target_scope: value as CustomTarget, slot_index: value.startsWith('slot_') ? mod.slot_index ?? 1 : null,
          })}/>
          <SelectField label="结算位阶" value={mod.stage} options={STAGES} onChange={value => {
            const stage = value as CustomStage
            const next = statOptions(stage).find(option => option.stat === mod.stat)
            edit(mod.id, { stage, stat: next?.stat ?? 'atk', value: next && ratio === (next.is_ratio || stage.endsWith('_pct')) ? mod.value : 0 })
          }}/>
          <SelectField label="属性" value={mod.stat} options={options.map(option => ({
            value: option.stat, label: STAT_LABELS[option.stat] || option.name || option.stat,
          }))} onChange={value => {
            const next = options.find(option => option.stat === value)
            edit(mod.id, { stat: value, value: ratio === (!!next?.is_ratio || mod.stage.endsWith('_pct')) ? mod.value : 0 })
          }}/>
          {mod.target_scope.startsWith('slot_') && <SelectField label="槽位" value={mod.slot_index ?? 1}
            options={[1, 2, 3].map(value => ({ value, label: value + ' 号位' }))}
            onChange={value => edit(mod.id, { slot_index: Number(value) })}/>}
          <NumberField key={mod.stat + mod.stage} label="数值" value={Number((mod.value * (ratio ? 100 : 1)).toPrecision(8))}
            min={-limit} max={limit} step={0.01} suffix={ratio ? '%' : undefined}
            onChange={value => edit(mod.id, { value: value / (ratio ? 100 : 1) })}/>
          <label className="field"><span>备注</span><input value={mod.notes} onChange={event => edit(mod.id, { notes: event.target.value })}/></label>
        </div>
      </article>
    })}
    {!bonuses.custom_modifiers.length && <p className="muted">暂无自定义属性。</p>}
  </Card>
}

function panelChanges(catalog: Catalog, live: Stats, baseline: Stats) {
  const values: { key: string; label: string; delta: number; ratio: boolean }[] = []
  for (const definition of catalog.globals.custom_stats) {
    const [key, element] = definition.stat.split(':')
    const read = (stats: Stats) => key === 'elem_dmg_up' || key === 'elem_dmg_down'
      ? stats[key][element] ?? 0 : stats[key as keyof Stats] as number
    const delta = read(live) - read(baseline)
    if (Math.abs(delta) >= 0.000001) values.push({
      key: definition.stat, label: STAT_LABELS[definition.stat] || definition.name || definition.stat,
      delta, ratio: definition.is_ratio,
    })
  }
  return values
}

function GlobalSummary({ catalog, config, snapshot, stale, error }: {
  catalog: Catalog; config: TeamConfig; snapshot?: Evaluation; stale: boolean; error: string;
}) {
  const [base, setBase] = useState<{ config: TeamConfig; snapshot?: Evaluation; error?: string }>()
  const { global_bonuses: bonuses } = config
  const icon = bonuses.kibo_iconography
  const hasIconographyEffect = icon.default_level > 0
    || Object.values(icon.pet_overrides).some(Boolean)
    || (icon.mode === 'direct_totals'
      ? Object.values(icon.element_totals).some(item => item.atk > 0 || item.def_ > 0 || item.max_hp > 0)
      : Object.values(icon.element_levels).some(Boolean))
  const hasPanelEffect = bonuses.enabled && (Object.values(bonuses.totems).some(Boolean)
    || (config.slots.some(slot => !!slot.kibo) && hasIconographyEffect)
    || bonuses.custom_modifiers.some(mod => mod.enabled && !mod.stage.startsWith('stage3_')))

  useEffect(() => {
    if (!hasPanelEffect || stale) return
    const controller = new AbortController()
    void api.evaluate({ ...config, global_bonuses: { ...bonuses, enabled: false } }, controller.signal).then(
      value => { if (!controller.signal.aborted) setBase({ config, snapshot: value }) },
      error => { if (!controller.signal.aborted) setBase({ config, error: messageOf(error) }) },
    )
    return () => controller.abort()
  }, [bonuses, config, hasPanelEffect, stale])

  const baseline = base?.config === config ? base.snapshot : undefined
  const current = !stale && snapshot
  const triggers = current ? current.triggers.filter(trigger => trigger.source.startsWith('global:')) : []
  return <Card title="全局增益汇总" icon={<SlidersHorizontal size={18}/>}
    action={<Badge color={bonuses.enabled ? 'var(--success)' : 'var(--warn)'}>{bonuses.enabled ? '开启' : '已暂停'}</Badge>}>
    <h3 className="section-label">局外面板变化</h3>
    <p className="hint top-hint">与关闭全局增益时的二阶面板比较，包含牵绊和连结紊乱。</p>
    {hasPanelEffect ? current && baseline ? current.slots.map((slot, index) => {
      const previous = baseline.slots[index]
      const units = [
        { name: slot.hero.name, live: slot.hero_panel.live, baseline: previous.hero_panel.live },
        ...(slot.kibo && slot.kibo_panel && previous.kibo_panel ? [
          { name: slot.kibo.name, live: slot.kibo_panel.live, baseline: previous.kibo_panel.live },
        ] : []),
      ]
      return <section className="global-summary-slot" key={index}>
        <h4>{index + 1} 号位</h4>
        {units.map((unit, unitIndex) => {
          const values = panelChanges(catalog, unit.live, unit.baseline)
          return <div key={unitIndex}><strong>{unit.name}</strong>
            {values.length ? <dl>{values.map(row => <div className="audit-row" key={row.key}>
              <dt>{row.label}</dt><dd className={row.delta > 0 ? 'positive' : 'negative'}>
                {row.ratio ? percent.format(row.delta) : amount.format(row.delta)}
              </dd>
            </div>)}</dl> : <span className="muted"> · 无变化</span>}
          </div>
        })}
      </section>
    }) : <p className={error || (base?.config === config && base.error) ? 'notice error' : 'muted'} role="status">
      {error || (base?.config === config && base.error) || '正在计算面板变化…'}</p>
      : <p className="muted">{bonuses.enabled ? '当前没有改变局外面板的配置。' : '全局增益已暂停，配置仍保留。'}</p>}
    <h3 className="section-label">三阶触发器 <Badge>{triggers.length}</Badge></h3>
    {triggers.length ? <TriggerRows triggers={triggers}/> : <p className="muted">{stale ? '待同步' : '暂无全局触发器。'}</p>}
    {current && current.warnings.filter(warning => warning.startsWith('自定义增益')).map(warning =>
      <p className="notice warning" key={warning}>{warning}</p>)}
  </Card>
}

export function GlobalPage() {
  const team = useTeam()
  const { config, catalog } = team
  if (!config || !catalog) return null
  const bonuses = config.global_bonuses
  const props = { catalog, bonuses, change: team.setGlobalBonuses }
  return <div className="split-layout">
    <div className="config-flow">
      <div className="global-toolbar">
        <Switch label="全局增益总开关" checked={bonuses.enabled}
          onChange={enabled => team.setGlobalBonuses(current => ({ ...current, enabled }))}/>
        <div className="inline-actions">
          <Button onClick={() => team.openPresets('globals')}><FolderOpen size={16}/>全局预设</Button>
          <Button variant="quiet" onClick={() => team.setGlobalBonuses(newGlobalBonuses)}><RotateCcw size={15}/>重置全局增益</Button>
        </div>
      </div>
      <TotemsCard {...props}/>
      <IconographyCard {...props} slots={config.slots}
        evaluated={team.stale ? undefined : team.snapshot?.global_summary.kibo_iconography}/>
      <AbyssCard {...props}/>
      <CustomCard {...props}/>
    </div>
    <aside className="panel-stack">
      <GlobalSummary catalog={catalog} config={config} snapshot={team.snapshot} stale={team.stale} error={team.error}/>
    </aside>
  </div>
}
