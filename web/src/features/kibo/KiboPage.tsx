import { ArrowLeft, ArrowRight, Crown, Dna, FolderOpen, Orbit, Unlink } from 'lucide-react'
import { useState } from 'react'
import { allSssPotentials, findHero, named, newKibo, POTENTIAL_FIELDS, POTENTIAL_GRADES } from '../team/defaults'
import { ELEMENT_COLORS, ELEMENTS, FACTOR_COLORS, FACTOR_RARITIES, STAT_LABELS, formatStat, tableAttr } from '../../shared/combat/theme'
import { useTeam } from '../team/teamStore'
import type { Catalog, FactorRecord, KiboBuild, KiboRecord, SlotExtras, UnitSnapshot } from '../../api/types'
import { StatPanelCard } from '../../shared/combat/StatPanelCard'
import { TriggerListCard } from '../../shared/combat/TriggerListCard'
import { accentStyle, Badge, Button, Card, NumberField, SearchSelect, SelectField, Switch, Tabs } from '../../shared/ui'

const SHINY_FACTOR_RARITY = 6
const FACTOR_SEARCH_ALIASES = [
  ['暴击伤害', '暴伤 爆伤'],
  ['暴击率', '暴率 爆率'],
  ['架势', '破韧'],
  ['防御穿透', '穿防'],
  ['生命', '血量'],
  ['友方', '全队'],
  ['冷却', 'cd'],
] as const

function SpeciesConfig({ catalog, pet, build, unit, update, openPresets }: {
  catalog: Catalog; pet?: KiboRecord; build?: KiboBuild | null; unit?: UnitSnapshot;
  update: (next?: KiboBuild) => void; openPresets: () => void;
}) {
  const [showAll, setShowAll] = useState(false)
  const option = (item: KiboRecord) => ({
    id: item.id, label: item.name, color: ELEMENT_COLORS[item.elements[0]],
    meta: [item.elements.map(id => ELEMENTS[id]).join(' / '), item.petStage ? `${item.petStage} 星阶` : '',
      item.starsoul_style, item.playable ? '' : '仅查阅 / 离线'].filter(Boolean).join(' · '),
    description: item.attrRecommend.map(id => catalog.battle_info[id]?.name).filter(Boolean).join(' / '),
    disabled: !item.has_species_template ? '缺少物种模板' : undefined,
  })
  const bond = build ? catalog.bond_levels[build.favorability] : undefined
  return <Card title="伴战物种与源脉" icon={<Orbit size={19}/>}
    action={<div className="inline-actions preset-card-actions">
      {build && <Button variant="quiet" onClick={() => update()}><Unlink size={16}/>卸下</Button>}
      <Button className="preset-shortcut" onClick={openPresets}><FolderOpen size={16}/>奇波预设</Button>
    </div>}>
    <SearchSelect label="选择奇波物种" placeholder="挂载奇波" selected={pet && option(pet)}
      options={catalog.kibos.filter(item => showAll || item.playable).map(option)}
      filters={<Switch label={`显示全部 ${catalog.kibos.length} 条物种记录`} checked={showAll} onChange={setShowAll}/>}
      onSelect={id => {
        const picked = named(catalog.kibos, id)
        if (picked && id !== pet?.id) update(newKibo(picked))
      }}/>
    {build && pet && <>
      <div className="field-grid three">
        <NumberField label="奇波等级" min={1} max={100} value={build.level}
          onChange={level => update({ ...build, level })}/>
        <SelectField label="源脉阶数" value={build.starsoul_stage}
          disabled={pet.starsoul_max_stage === 0}
          options={Array.from({ length: pet.starsoul_max_stage + 1 }, (_, i) => ({ value: i, label: `${i} 阶` }))}
          onChange={value => update({ ...build, starsoul_stage: Number(value) })}/>
        <NumberField label="牵绊等级" min={1} max={10} value={build.favorability}
          onChange={favorability => update({ ...build, favorability })}/>
      </div>
      <div className="bond-preview">
        <span>{pet.starsoul_style || '无源脉'} · {pet.starsoul_node_count} 节点</span>
        {unit?.kibo && <Badge color="var(--blue)">主动技 +{unit.kibo.active_skill_bonus}</Badge>}
      </div>
      <div className="party-mode">
        <Tabs value={build.in_party ? 'in' : 'out'} label="奇波计算模式"
          options={pet.playable ? [{ value: 'in', label: '入队态' }, { value: 'out', label: '奇波盒离线' }] :
            [{ value: 'out', label: '奇波盒离线' }]} onChange={value => update({ ...build, in_party: value === 'in' })}/>
        <NumberField label="连结紊乱衰减" value={Number((build.link_decay_ratio * 100).toFixed(4))} min={0} max={100} step={0.1}
          suffix="%" onChange={value => update({ ...build, link_decay_ratio: value / 100 })}/>
      </div>
      {bond && <div className="bond-bands">
        <div><ArrowRight size={17}/><span>角色给奇波</span><strong>{formatStat(bond.rate, true, true)} 攻防血继承</strong></div>
        <div><ArrowLeft size={17}/><span>奇波给角色</span><strong>
          {Object.entries(bond.hero_attrs).map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}
        </strong></div>
      </div>}
    </>}
  </Card>
}

function Potentials({ catalog, pet, build, extra, update }: {
  catalog: Catalog; pet: KiboRecord; build: KiboBuild; extra?: SlotExtras;
  update: (next: KiboBuild) => void;
}) {
  const crown = extra?.crown_aptitude
  return <Card title="六维潜能" icon={<Crown size={19}/>}
    action={crown && <Badge color="var(--gold)">{crown.label} {formatStat(crown.score, false, false, true)}</Badge>}>
    <div className="section-head potential-tools">
      <span><span className="gold">★</span> 物种推荐潜能</span>
      <div className="inline-actions">
        <Button title="基础五维 D，暴击率 F" onClick={() => update({ ...build, potentials: {} })}>常规 D 档</Button>
        <Button onClick={() => update({ ...build, potentials: allSssPotentials() })}>全 SSS</Button>
      </div>
    </div>
    {POTENTIAL_FIELDS.map(({ id, key }) => {
      const value = build.potentials[key] ?? build.potentials[id] ?? (id === 7 ? 'F' : 'D')
      const selected = typeof value === 'number' ? POTENTIAL_GRADES[value - 1] : value
      return <div className="potential-row" key={key}>
        <strong>{STAT_LABELS[key]} {pet.attrRecommend.includes(id) && <span className="gold" aria-label="推荐">★</span>}</strong>
        <div className="potential-options" role="group" aria-label={`${STAT_LABELS[key]}潜能`}>
          {POTENTIAL_GRADES.map((grade, index) => {
            const raw = catalog.potentials[id]?.[index + 1]?.InterA
            const display = id === 7 ? formatStat(raw ?? 0, true, true, true) : `${((raw ?? 0) / 100).toFixed(2)}×`
            return <button type="button" key={grade} aria-pressed={selected === grade} title={display}
              onClick={() => {
                const potentials = { ...build.potentials }
                delete potentials[id]
                update({ ...build, potentials: { ...potentials, [key]: grade } })
              }}>{grade}</button>
          })}
        </div>
      </div>
    })}
  </Card>
}

function FactorSlot({ catalog, index, build, update }: {
  catalog: Catalog; index: number; build: KiboBuild; update: (next: KiboBuild) => void;
}) {
  const [category, setCategory] = useState('')
  const [rarity, setRarity] = useState('')
  const current = named(catalog.factors, build.factors[index])
  const innate = index === 1
  const equippedElsewhere = Object.entries(build.factors).flatMap(([slot, id]) => {
    if (Number(slot) === index) return []
    const item = named(catalog.factors, id)
    return item ? [item] : []
  })
  const used = new Set(equippedElsewhere.map(item => item.id))
  const hasShinyElsewhere = equippedElsewhere.some(item => item.rarity === SHINY_FACTOR_RARITY)
  const option = (item: FactorRecord) => ({
    id: item.id, label: item.name, color: FACTOR_COLORS[item.rarity], rainbow: item.rarity === SHINY_FACTOR_RARITY,
    meta: `${FACTOR_RARITIES[item.rarity]} · ${item.type_name}`,
    keywords: FACTOR_SEARCH_ALIASES.filter(([effect]) => item.description.includes(effect))
      .map(([, alias]) => alias).join(' '),
    description: item.description,
    disabled: used.has(item.id) ? '已装配' :
      hasShinyElsewhere && item.rarity === SHINY_FACTOR_RARITY ? '每只奇波限一个闪光因子' : undefined,
    group: item.rarity <= 2 ? '负面因子' : '正面因子',
  })
  return <article className={`factor-slot ${innate ? 'innate' : ''} ${current?.rarity === SHINY_FACTOR_RARITY ? 'rainbow' : ''}`}
    style={accentStyle(current ? FACTOR_COLORS[current.rarity] : undefined)}>
    <div className="equip-header">
      <h3><span className="factor-slot-number">0{index}</span>{innate ? '先天槽' : '自由槽'}</h3>
      {current && <Button variant="quiet" className="icon-button" aria-label={`清空因子 ${index} 号槽`} onClick={() => {
        const factors = { ...build.factors }; delete factors[index]
        update({ ...build, factors })
      }}><Unlink size={15}/></Button>}
    </div>
    <SearchSelect label={`选择 ${index} 号槽因子`} placeholder="选择因子" selected={current && option(current)}
      options={catalog.factors.filter(item => item.talentDnaType === (innate ? 1 : 2) &&
        (!category || item.type === Number(category)) && (!rarity || item.rarity === Number(rarity)))
        .sort((left, right) => Number(left.rarity <= 2) - Number(right.rarity <= 2)).map(option)}
      filters={<>
        <SelectField label="功能分类" value={category} onChange={setCategory} options={[
          { value: '', label: '全部' }, ...Object.entries(catalog.factor_types).map(([value, label]) => ({ value, label })),
        ]}/>
        <SelectField label="稀有度" value={rarity} onChange={setRarity} options={[
          { value: '', label: '全部' }, ...FACTOR_RARITIES.slice(1).map((label, i) => ({ value: i + 1, label })),
        ]}/>
      </>}
      onSelect={id => update({ ...build, factors: { ...build.factors, [index]: id } })}/>
    {current && <p className="hint long-text">{current.description || '实表暂无说明。'}</p>}
  </article>
}

function BondDetails({ unit, extra, catalog }: { unit: UnitSnapshot; extra?: SlotExtras; catalog: Catalog }) {
  if (!unit.kibo) return null
  return <details className="fold bond-details" open>
    <summary>双向牵绊拆解 <Badge>{unit.kibo.in_party ? '入队态' : '盒内预览'}</Badge></summary>
    {unit.kibo.in_party ? <>
      <p className="hint">继承读取角色反哺前的二阶面板。</p>
      <table className="stats-table compact"><thead><tr><th scope="col">属性</th><th scope="col">反哺前</th>
        <th scope="col">继承实时</th><th scope="col">继承 UI</th></tr></thead>
        <tbody>{(['atk', 'def_', 'max_hp'] as const).map(key => <tr key={key}>
          <th scope="row">{STAT_LABELS[key]}</th><td>{formatStat(unit.hero_pre_kibo.live[key], false)}</td>
          <td>{formatStat(unit.inherited_live[key] ?? 0, false)}</td><td>{unit.inherited_ui[key] ?? 0}</td>
        </tr>)}</tbody></table>
      <div className="bond-gains"><strong>反哺角色</strong><span>
        {Object.entries(unit.kibo.hero_bonus).map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}
      </span></div>
    </> : <p className="hint">盒内预览停用双向牵绊与伴战触发器。</p>}
    {extra?.kibo_offline_stage1 && <div className="bond-gains">
      <strong>盒内一阶对照</strong><span>{(['break_value', 'mastery'] as const).map(stat =>
        `${STAT_LABELS[stat]} ${formatStat(unit.kibo!.stage1[stat], false)} / ${formatStat(extra.kibo_offline_stage1![stat], false)}`).join(' · ')}</span>
      <small>数值顺序为入队 / 盒内。</small>
    </div>}
  </details>
}

export function KiboPage() {
  const team = useTeam()
  const { catalog, config, active, snapshot, stale, comparison } = team
  if (!catalog || !config) return null
  const slot = config.slots[active]
  const hero = findHero(catalog, slot.hero.hero_id)
  const pet = named(catalog.kibos, slot.kibo?.pet_id)
  const matchingIndex = snapshot?.slots.findIndex(result => result.hero.hero_id === hero?.hero_id) ?? -1
  const index = matchingIndex < 0 && stale ? active : matchingIndex
  const result = snapshot?.slots[index]
  const matches = result?.kibo?.pet_id === pet?.id && matchingIndex >= 0
  const unit = result?.kibo && (matches || stale) ? result : undefined
  const panelPet = named(catalog.kibos, unit?.kibo?.pet_id) ?? pet
  const extra = unit ? snapshot?.slot_extras[index] : undefined
  const update = (kibo?: KiboBuild) => team.setSlot(active, previous => ({ ...previous, kibo: kibo ?? null }))

  return <div className="split-layout">
    <div className="config-flow" key={hero?.hero_id ?? active}>
      <SpeciesConfig catalog={catalog} pet={pet} build={slot.kibo} unit={matches ? unit : undefined} update={update}
        openPresets={() => team.openPresets('kibos')}/>
      {pet && slot.kibo && <>
        <Potentials catalog={catalog} pet={pet} build={slot.kibo} extra={matches ? extra : undefined} update={update}/>
        <Card title="八槽因子矩阵" icon={<Dna size={19}/>}
          action={<Badge>{Object.keys(slot.kibo.factors).length} / 8</Badge>}>
          <p className="hint top-hint">1 号槽限先天因子，2～8 号槽限自由因子。每只奇波最多装配一个闪光因子。同一因子不可重复装配。</p>
          <div className="factor-grid">{Array.from({ length: 8 }, (_, i) => <FactorSlot
            key={i + 1} catalog={catalog} index={i + 1} build={slot.kibo!} update={update}/>)}</div>
        </Card>
      </>}
    </div>
    <aside className="panel-stack">
      <StatPanelCard title="奇波实时面板" name={panelPet?.name} color={ELEMENT_COLORS[panelPet?.elements[0] ?? 0]}
        elementIds={panelPet?.elements ?? []} panel={unit?.kibo_panel} stage1={unit?.kibo?.stage1} catalog={catalog} stale={stale}
        contributions={unit?.kibo?.out_modifiers.contributions}
        difference={unit && team.compare ? comparison?.panel_differences[index]?.kibo : undefined}
        details={unit && <BondDetails catalog={catalog} unit={unit} extra={extra}/>}/>
      <TriggerListCard triggers={snapshot?.triggers ?? []} slot={index >= 0 ? index + 1 : active + 1} unit={result} stale={stale}/>
    </aside>
  </div>
}
