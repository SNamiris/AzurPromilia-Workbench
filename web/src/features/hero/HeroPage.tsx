import { BookOpen, CircleHelp, FolderOpen, Layers3, Package, Shirt, Sparkles, Swords, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, messageOf } from '../../api/client'
import { findHero, named, newHero, newPiece, uniqueConflictItems, type UniqueConflictItem } from '../team/defaults'
import { MAX_HERO_RANK, MAX_STAR_GIFTS, RANK_STAR_GIFT_POSITIONS, starGiftCount, starGiftRankSlots } from './starGifts'
import { ELEMENT_COLORS, ELEMENTS, QUALITY_COLORS, ROMAN, SLOT_NAMES, formatStat, tableAttr } from '../../shared/combat/theme'
import { useTeam } from '../team/teamStore'
import type {
  Catalog, EquipPieceResult, EquipRecord, EquipResult, HeroBuild, HeroRecord, HeroSkill, PartySlot, PieceBuild,
  SkillDetail, UnitSnapshot,
} from '../../api/types'
import { StatPanelCard } from '../../shared/combat/StatPanelCard'
import { TriggerListCard } from '../../shared/combat/TriggerListCard'
import { accentStyle, Badge, Button, Card, Modal, NumberField, SearchSelect, SelectField, Switch } from '../../shared/ui'

const STAR_GIFT_ATTR_LABELS: Record<string, string> = { 1: '攻', 3: '防', 5: '血', 229: '超限' }
// Rune indices follow the engine's bonus order, distinct from the catalog's skillSystem order.
const STAR_GIFT_SKILL_LABELS: Record<string, string> = { 0: '普攻', 1: '星鸣技', 2: '星携技', 3: '星决技' }

function StarGiftSlots({ catalog, hero, rank, positions, onToggle }: {
  catalog: Catalog; hero: HeroRecord; rank: number; positions: number[];
  onToggle: (slot: number) => void;
}) {
  return <div className="star-gift-slots" role="group" aria-label={`临阶 ${ROMAN[rank]} 星赐槽位`}>
    {starGiftRankSlots(rank).map((slot, index) => {
      const gift = hero.star_gifts[slot - 1]
      const position = index + 1
      const enabled = positions.includes(position)
      const attrs = Object.entries(gift?.attrs ?? {}).map(([id, value]) => {
        const attr = catalog.battle_info[id]
        return `${STAR_GIFT_ATTR_LABELS[id] ?? attr?.name ?? id} ${formatStat(value, !!attr?.isRatio, true, true)}`
      })
      const skills = Object.entries(gift?.skills ?? {}).map(([id, value]) =>
        `${STAR_GIFT_SKILL_LABELS[id]} ${formatStat(value, false, false, true)}`)
      return <button key={slot} type="button" className="star-gift-slot" aria-pressed={enabled} onClick={() => onToggle(position)}>
        <span className="star-gift-slot-header">
          <span className="star-gift-slot-number"><span className="sr-only">星赐槽 </span>{index + 1}</span>
          <span aria-hidden="true">{enabled ? '已开启' : '未开启'}</span>
        </span>
        <span className="star-gift-bonuses">
          {attrs.map(bonus => <span key={bonus}>{bonus}</span>)}
          {skills.map(bonus => <strong key={bonus}>{bonus}</strong>)}
        </span>
      </button>
    })}
  </div>
}

function SkillDialog({ hero, skill, level, onClose }: { hero: HeroRecord; skill: HeroSkill; level: number; onClose: () => void }) {
  const [state, setState] = useState<{ data?: SkillDetail; error?: string }>({})
  useEffect(() => {
    const controller = new AbortController()
    void api.skill(hero.hero_id, skill.id, level, controller.signal).then(data => setState({ data }), error => {
      if (!controller.signal.aborted) setState({ error: messageOf(error) })
    })
    return () => controller.abort()
  }, [hero.hero_id, skill.id, level])
  const { data, error } = state
  return <Modal open title={`${skill.name || skill.id} · Lv ${level}`} onClose={onClose}>
    {data ? <div className="skill-detail">
      <div className="inline-actions">{[...new Set([data.element, ...data.damage_elements])].map(element =>
        <Badge key={element} color={ELEMENT_COLORS[element]}>{ELEMENTS[element]}属性</Badge>)}</div>
      <p className="long-text">{data.description || data.detail || '实表暂无描述。'}</p>
      {data.display_multipliers.map((value, index) => <div className="audit-row" key={index}>
        <span>{data.display_names[index] || `参数 ${index + 1}`}</span><strong>{value}</strong>
      </div>)}
    </div> : <p className={error ? 'notice error' : 'muted'}>{error || '正在读取技能实表…'}</p>}
  </Modal>
}

function HeroGrowth({ catalog, hero, slot, snapshot, used, onChange, openPresets }: {
  catalog: Catalog; hero: HeroRecord; slot: PartySlot; snapshot?: UnitSnapshot; used: number[];
  onChange: (hero: HeroBuild) => void; openPresets: () => void;
}) {
  const [inspected, setInspected] = useState<{ skill: HeroSkill; level: number } | null>(null)
  const build = slot.hero
  const heroOption = (item: HeroRecord) => ({
    id: item.hero_id, label: item.name, meta: `${item.elements.map(id => ELEMENTS[id]).join(' / ')} · ${catalog.professions[item.profession_id]?.name} · ${item.rarity}★`,
    color: ELEMENT_COLORS[item.elements[0]], disabled: used.includes(item.hero_id) ? '已在队伍中' : undefined,
  })
  const count = starGiftCount(build.rank, build.rank_star_gifts)
  const maxFavorability = hero.has_favorability ? 10 : 0
  const growthMaxed = build.level === 100 && build.rank === MAX_HERO_RANK && build.favorability === maxFavorability &&
    count === MAX_STAR_GIFTS

  function toggleStarGift(position: number) {
    const active = build.rank_star_gifts.includes(position)
    const rank_star_gifts = RANK_STAR_GIFT_POSITIONS.filter(slot => slot === position ? !active : build.rank_star_gifts.includes(slot))
    onChange({ ...build, rank_star_gifts })
  }

  return <>
    <Card title="角色养成" icon={<Swords size={18}/>}
      action={<div className="inline-actions preset-card-actions">
        <Badge color={ELEMENT_COLORS[hero.elements[0]]}>{catalog.professions[hero.profession_id]?.name}</Badge>
        <Button className="preset-shortcut" onClick={openPresets}><FolderOpen size={16}/>角色预设</Button>
      </div>}>
      <SearchSelect label="选择角色" options={catalog.heroes.map(heroOption)} selected={heroOption(hero)}
        onSelect={id => {
          const next = findHero(catalog, id)
          if (next && next.hero_id !== hero.hero_id) onChange(newHero(next))
        }}/>
      <div className="field-grid three">
        <NumberField label="等级" value={build.level} min={1} max={100} suffix="/ 100" onChange={level => onChange({ ...build, level })}/>
        <SelectField label="临阶" value={build.rank} options={ROMAN.slice(1).map((label, index) => ({ label, value: index + 1 }))}
          onChange={value => onChange({
            ...build, rank: Number(value), rank_star_gifts: Number(value) < build.rank ? [...RANK_STAR_GIFT_POSITIONS] : [],
          })}/>
        <NumberField label="好感" value={hero.has_favorability ? build.favorability : 0} min={0} max={10} suffix="/ 10"
          disabled={!hero.has_favorability} onChange={favorability => onChange({ ...build, favorability })}/>
      </div>
      {!hero.has_favorability && <p className="hint">星临者的好感固定为 Lv 0。</p>}
      <div className="star-gift-meter">
        <div className="star-gift-progress">
          <div className="star-gift-heading"><h3>临阶 {ROMAN[build.rank]} 星赐</h3><strong>{count} / {MAX_STAR_GIFTS}</strong></div>
          <progress aria-label="星赐槽进度" value={count} max={MAX_STAR_GIFTS}/>
        </div>
        <Button disabled={growthMaxed} onClick={() => onChange({
          ...build, level: 100, rank: MAX_HERO_RANK, favorability: maxFavorability,
          rank_star_gifts: [...RANK_STAR_GIFT_POSITIONS],
        })}>一键拉满</Button>
      </div>
      <StarGiftSlots catalog={catalog} hero={hero} rank={build.rank} positions={build.rank_star_gifts} onToggle={toggleStarGift}/>
      <p className="hint">低于当前临阶的槽位自动全满，高于当前临阶的槽位尚未解锁。</p>
    </Card>
    <Card title="定弦与技能" icon={<Sparkles size={18}/>}>
      <div className="resonance" role="group" aria-label="定弦阶数">
        {[0, 1, 2, 3, 4, 5, 6].map(grade => <button key={grade} type="button" aria-pressed={build.grade === grade}
          className={grade <= build.grade ? 'lit' : ''} onClick={() => onChange({ ...build, grade })}>
          {grade === 0 ? '未开启' : `${grade} 阶`}
        </button>)}
      </div>
      <details className="fold resonance-details"><summary>查看六阶定弦文案</summary>
        {Object.entries(hero.grades).map(([grade, data]) => <article className="grade-row" key={grade}>
          <div className="inline-actions"><Badge color={Number(grade) <= build.grade ? 'var(--blue)' : undefined}>{grade} 阶</Badge>
            <strong>{data.title || `第 ${grade} 阶定弦`}</strong></div>
          {data.text && <p className="long-text">{data.text}</p>}
          {Object.keys(data.mainAttr).length > 0 && <p className="hint">
            {Object.entries(data.mainAttr).map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}</p>}
          {(grade === '3' || grade === '5') && <Badge color="var(--gold)">算入一阶白字 · 显示归 UI 绿字</Badge>}
        </article>)}
      </details>
      <h3 className="section-label">核心技能</h3>
      <div className="skill-grid">{hero.skills.map((skill, index) => {
        const level = build.skill_levels[skill.id] ?? snapshot?.hero.skill_levels[skill.id]
        const bonus = snapshot?.hero.skill_bonuses[skill.id]
        const role = ['普攻 / 重击', '星鸣技', '星决技', '星携技'][index]
        return <article className="skill-tile" key={skill.id}>
          <div className="tile-title"><span>{role}</span><strong>{skill.name || skill.id}</strong></div>
          <div className="skill-controls">
            <NumberField label={`${role}等级`} value={level ?? 1} min={1} max={12}
              onChange={value => onChange({ ...build, skill_levels: { ...build.skill_levels, [skill.id]: value } })}/>
            <Button className="icon-button" aria-label={`查看 ${skill.name || role} 详情`}
              onClick={() => setInspected({ skill, level: level ?? 1 })}><BookOpen size={16}/></Button>
          </div>
          <small>星赐 {bonus === undefined ? '—' : `+${bonus}`}</small>
          {build.skill_levels[skill.id] !== undefined && <button type="button" className="text-button" onClick={() => {
            const skill_levels = { ...build.skill_levels }; delete skill_levels[skill.id]
            onChange({ ...build, skill_levels })
          }}>恢复自动等级</button>}
        </article>
      })}</div>
    </Card>
    {inspected && <SkillDialog key={`${hero.hero_id}:${inspected.skill.id}:${inspected.level}`}
      hero={hero} {...inspected} onClose={() => setInspected(null)}/>}
  </>
}

function SoulConfig({ catalog, slot, hero, update }: {
  catalog: Catalog; slot: PartySlot; hero: HeroRecord; update: (slot: PartySlot) => void;
}) {
  const [compatibleOnly, setCompatibleOnly] = useState(false)
  const [rarity, setRarity] = useState('')
  const [profession, setProfession] = useState('')
  const config = slot.soulessence
  const soul = named(catalog.soulessence, config?.soulessence_id)
  const option = (item: Catalog['soulessence'][number]) => ({
    id: item.id, label: item.name, color: QUALITY_COLORS[item.rarity + 1],
    meta: `${item.rarity + 1}★ · ${catalog.professions[item.validProfession]?.name ?? '全职业'}`,
  })
  const compatible = (item: Catalog['soulessence'][number]) => !item.validProfession || item.validProfession === hero.profession_id
  const passive = soul && config ? soul.passives[config.grade] : null
  return <Card title="灵子" icon={<Layers3 size={18}/>} action={soul &&
    <Button variant="quiet" onClick={() => update({ ...slot, soulessence: null })}><Trash2 size={15}/>清空</Button>}>
    <SearchSelect label="选择灵子" selected={soul && option(soul)} placeholder="装配灵子"
      options={catalog.soulessence.filter(item => (!compatibleOnly || compatible(item)) &&
        (!rarity || item.rarity + 1 === Number(rarity)) && (!profession || item.validProfession === Number(profession))).map(option)}
      filters={<>
        <Switch label="仅看适配当前职业 / 通用" checked={compatibleOnly} onChange={setCompatibleOnly}/>
        <SelectField label="稀有度" value={rarity} onChange={setRarity} options={[
          { value: '', label: '全部' }, ...[3, 4, 5].map(value => ({ value, label: `${value}★` })),
        ]}/>
        <SelectField label="职业限定" value={profession} onChange={setProfession} options={[
          { value: '', label: '全部' }, { value: 0, label: '全职业' },
          ...Object.values(catalog.professions).map(item => ({ value: item.id, label: item.name })),
        ]}/>
      </>}
      onSelect={soulessence_id => update({ ...slot, soulessence: { soulessence_id, level: 100, grade: 1 } })}/>
    {soul && config && <>
      <div className="field-grid two">
        <NumberField label="灵子等级" min={1} max={100} value={config.level} onChange={level => update({ ...slot, soulessence: { ...config, level } })}/>
        <NumberField label="被动阶数" min={1} max={5} value={config.grade} onChange={grade => update({ ...slot, soulessence: { ...config, grade } })}/>
      </div>
      <p className="hint">副词条每 5 级阶跃。Lv 100 预览 {Object.entries(soul.level100).filter(([, value]) => value)
        .map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}</p>
      <p className={`notice ${compatible(soul) ? 'success' : 'warning'}`}>{compatible(soul)
        ? '职业门控通过 · 被动生效' : '跨职业：主副词条 100% 生效，被动禁用'}</p>
      {passive && <div className="passive-text">
        <p className="long-text">{passive.description || '该阶暂无被动文案。'}</p>
        {passive.display_multipliers.length > 0 && <p className="hint">{passive.display_multipliers.map((value, index) =>
          `${passive.display_names[index] ?? '实表参数'} ${value}`).join(' / ')}</p>}
      </div>}
    </>}
  </Card>
}

function EquipmentSlot({ catalog, type, piece, result, update, stale }: {
  catalog: Catalog; type: number; piece?: PieceBuild; result?: EquipPieceResult;
  update: (piece?: PieceBuild) => void; stale: boolean;
}) {
  const [set, setSet] = useState('')
  const [rarity, setRarity] = useState('4') // Catalog rarity 4 is displayed as 5★.
  const [entry, setEntry] = useState('')
  const equip = named(catalog.equips, piece?.equip_id)
  const items = catalog.equips.filter(item => item.type === type)
  const option = (item: EquipRecord) => ({
    id: item.id, label: item.name, meta: `${item.rarity + 1}★ · ${catalog.sets.find(set => set.id === item.setId)?.name ?? '无套装'}`,
    color: QUALITY_COLORS[item.rarity + 1],
    description: [item.main_preview, item.element_preview].flatMap(attr => attr ? [tableAttr(catalog, String(attr.attr_id), attr.value)] : []).join(' / '),
  })
  const activeColor = QUALITY_COLORS[piece?.quality ?? 0]
  const overrides = piece?.skill_entries
  const activeEntries = overrides ?? result?.skill_entries ?? {}
  return <article className={`equip-tile ${piece?.quality === 5 ? 'legendary' : ''}`} style={accentStyle(activeColor)}>
    <div className="equip-header"><h3>{type === 1 ? <Swords size={16}/> : type <= 3 ? <Shirt size={16}/> : <Package size={16}/>}
      {SLOT_NAMES[type]}</h3>{equip && <Button variant="quiet" aria-label={`清空${SLOT_NAMES[type]}`} className="icon-button"
        onClick={() => { setEntry(''); update() }}><Trash2 size={15}/></Button>}</div>
    <SearchSelect label={`选择${SLOT_NAMES[type]}`} placeholder={`装配${SLOT_NAMES[type]}`} selected={equip && option(equip)}
      options={items.filter(item => (!set || item.setId === Number(set)) && (!rarity || item.rarity === Number(rarity))).map(option)}
      filters={<>
        <SelectField label="套装" value={set} onChange={setSet} options={[{ value: '', label: '全部' }, { value: 0, label: '无套装' },
          ...catalog.sets.map(row => ({ value: row.id, label: row.name }))]}/>
        <SelectField label="稀有度" value={rarity} onChange={setRarity} options={[{ value: '', label: '全部' },
          ...[...new Set(items.map(row => row.rarity))].sort().map(value => ({ value, label: `${value + 1}★` }))]}/>
        <p className="hint">候选属性为满强化的实表基准值。</p>
      </>}
      onSelect={id => {
        const picked = named(items, id)
        if (picked && id !== equip?.id) { setEntry(''); update(newPiece(picked)) }
      }}/>
    {equip && piece && <>
      <div className="field-grid three">
        <SelectField label="品级" value={piece.quality} onChange={quality => update({ ...piece, quality: Number(quality) })}
          options={Object.entries(catalog.quality).map(([value, row]) =>
            ({ value, label: `${row.name} ${row.multiplier.toFixed(2)}×` }))}/>
        <NumberField label="强化" value={piece.level} min={0} max={equip.max_level} suffix={`/ ${equip.max_level}`}
          onChange={level => update({ ...piece, level })}/>
        <NumberField label="突破" value={piece.star} min={0} max={equip.max_star} suffix="★"
          onChange={star => update({ ...piece, star })}/>
      </div>
      {result && <p className="hint">{Object.entries(result.main_attrs).map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}</p>}
      <details className="fold equip-entries"><summary>单件词条 <Badge>{overrides ? '自定义' : '按突破星级'}</Badge></summary>
        <div className="inline-actions entry-actions">
          {overrides ? <Button onClick={() => update({ ...piece, skill_entries: null })}>恢复默认</Button> :
            <Button disabled={stale || !result} onClick={() => update({ ...piece, skill_entries: { ...activeEntries } })}>自定义词条</Button>}
        </div>
        {catalog.entries.filter(row => activeEntries[row.id] !== undefined).map(row => <div key={row.id} className="entry-edit">
          {overrides ? <>
            <NumberField label={row.name} min={1} max={Math.max(row.max_level, overrides[row.id])} value={overrides[row.id]}
              onChange={value => update({ ...piece, skill_entries: { ...overrides, [row.id]: value } })}/>
            <Button variant="quiet" className="icon-button" aria-label={`移除 ${row.name}`} onClick={() => {
              const skill_entries = { ...overrides }; delete skill_entries[row.id]
              update({ ...piece, skill_entries })
            }}><Trash2 size={14}/></Button>
          </> : <span>{row.name} · Lv {activeEntries[row.id]}</span>}
        </div>)}
        {overrides && <div className="entry-edit">
          <SelectField label="添加词条" value={entry} onChange={setEntry}
            options={[{ value: '', label: '选择词条' }, ...catalog.entries.filter(row => !overrides[row.id])
              .map(row => ({ value: row.id, label: row.name }))]}/>
          <Button disabled={!entry} onClick={() => { update({ ...piece, skill_entries: { ...overrides, [entry]: 1 } }); setEntry('') }}>添加</Button>
        </div>}
      </details>
    </>}
  </article>
}

function EquipmentSummary({ catalog, result, conflicts, stale }: {
  catalog: Catalog; result?: EquipResult; conflicts: UniqueConflictItem[]; stale: boolean;
}) {
  return <Card title="词条累加与套装" icon={<Package size={18}/>}
    action={result && stale && <Badge color="var(--warn)">上次有效</Badge>}>
    <div className="set-summary">
      <div className="section-head"><h3>套装激活</h3><span>武器不计入套装</span></div>
      {Object.entries(result?.sets ?? {}).map(([id, set]) => {
        const data = named(catalog.sets, Number(id))
        return <article className="set-row" key={id}>
          <div className="inline-actions"><strong>{set.name}</strong><Badge>{set.count} / 4</Badge>
            {set.two_piece && <Badge color="var(--blue)">2 件套</Badge>}
            {set.four_piece && <Badge color="var(--gold)">4 件套</Badge>}</div>
          {set.two_piece && <p>{data?.descriptions[2]}</p>}
          {set.four_piece && <p>{data?.descriptions[4]}</p>}
        </article>
      })}
      {!Object.keys(result?.sets ?? {}).length && <p className="hint">在上衣、下装、耳环或戒指栏装配套装件。</p>}
      {conflicts.map(item => <p key={item.key} className="notice warning">{item.name} 4 件套 · {item.slots.join('、')} 号位重复（同源唯一）</p>)}
    </div>
    <details open className="fold entry-summary">
      <summary>技能词条 <Badge>{Object.keys(result?.entries ?? {}).length} / {catalog.entries.length}</Badge></summary>
      <div className="entry-meter-grid">{[...catalog.entries].sort((left, right) =>
        Number(!!result?.entries[right.id]) - Number(!!result?.entries[left.id])).map(row => {
        const active = result?.entries[row.id]
        const unlocked = !!active && row.qualitative_level !== null && active.level >= row.qualitative_level
        return <article className={`entry-meter ${unlocked ? 'unlocked' : ''}`} key={row.id}>
          <div><span>{row.name}</span><strong>{active?.requested_level ?? 0} / {row.max_level}</strong></div>
          <progress aria-label={`${row.name}等级`} max={row.max_level} value={active?.level ?? 0}/>
          {active && <small>{row.levels[active.level]?.description}
            {Object.entries(active.attributes).length > 0 && ` · ${Object.entries(active.attributes)
              .map(([key, value]) => tableAttr(catalog, key, value)).join(' / ')}`}</small>}
          {unlocked && <Badge color="var(--gold)">质变解锁</Badge>}
        </article>
      })}</div>
    </details>
  </Card>
}

export function HeroPage() {
  const team = useTeam()
  const { catalog, config, active, snapshot, stale, comparison } = team
  if (!catalog || !config) return null
  const slot = config.slots[active]
  const hero = findHero(catalog, slot.hero.hero_id)
  if (!hero) return <p className="notice error"><CircleHelp size={17}/>当前角色缺少目录记录，请重新加载预设。</p>
  const matchingIndex = snapshot?.slots.findIndex(result => result.hero.hero_id === hero.hero_id) ?? -1
  const resultIndex = matchingIndex < 0 && stale ? active : matchingIndex
  const result = snapshot?.slots[resultIndex]
  const matching = snapshot?.slots[matchingIndex]
  const elements = result?.hero.elements ?? hero.elements
  const color = ELEMENT_COLORS[elements[0]]
  const used = config.slots.flatMap((item, index) =>
    index === active ? [] : [findHero(catalog, item.hero.hero_id)?.hero_id ?? -1])
  const update = (next: PartySlot) => team.setSlot(active, () => next)
  return <div className="split-layout">
    <div className="config-flow" key={hero.hero_id}>
      <HeroGrowth catalog={catalog} hero={hero} slot={slot} snapshot={matching} used={used}
        onChange={hero => update({ ...slot, hero })} openPresets={() => team.openPresets('heroes')}/>
      <SoulConfig catalog={catalog} slot={slot} hero={hero} update={update}/>
      <Card title="五部位装备" icon={<Shirt size={18}/>} action={<Badge>{slot.equips.pieces.length} / 5</Badge>}>
        <div className="equip-grid">{[1, 2, 3, 4, 5].map(type => {
          const piece = slot.equips.pieces.find(item => (item.slot ?? named(catalog.equips, item.equip_id)?.type) === type)
          const pieceResult = matching?.equips.pieces.find(item => item.slot === type && item.equip_id === named(catalog.equips, piece?.equip_id)?.id)
          return <EquipmentSlot key={type} type={type} catalog={catalog} piece={piece} result={pieceResult} stale={stale}
            update={next => {
              const pieces = slot.equips.pieces.filter(item => item !== piece)
              if (next) pieces.push(next)
              update({ ...slot, equips: { pieces } })
            }}/>
        })}</div>
      </Card>
      <EquipmentSummary catalog={catalog} result={matching?.equips}
        conflicts={uniqueConflictItems(snapshot).filter(item => item.isSet)} stale={stale}/>
    </div>
    <aside className="panel-stack">
      <StatPanelCard title="角色实时面板" name={result?.hero.name ?? hero.name} color={color} elementIds={elements} catalog={catalog}
        panel={result?.hero_panel} stage1={result?.stage1} stale={stale}
        difference={team.compare ? comparison?.panel_differences[resultIndex]?.hero : undefined}
        contributions={result?.hero_modifiers.contributions}/>
      <TriggerListCard slot={resultIndex >= 0 ? resultIndex + 1 : active + 1} unit={result}
        triggers={snapshot?.triggers ?? []} stale={stale}/>
      {!!snapshot?.warnings.length && <details className="fold site-warnings">
        <summary>计算提示 <Badge>{snapshot.warnings.length}</Badge></summary>
        <ul>{[...new Set(snapshot.warnings)].map(warning => <li key={warning}>{warning}</li>)}</ul>
      </details>}
    </aside>
  </div>
}
