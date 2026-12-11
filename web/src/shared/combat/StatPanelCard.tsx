import { Activity, ListTree } from 'lucide-react'
import { useState } from 'react'
import { ELEMENT_COLORS, ELEMENTS, STAT_LABELS, formatStat } from './theme'
import type { Catalog, Contribution, Panel, Stage1, Stats } from '../../api/types'
import { accentStyle, Badge, Card, Tabs } from '../ui'

type StatRow = { key: string; label: string; read: (stats: Stats) => number; ratio: boolean; color?: string }
type Scalar = Exclude<keyof Stats, 'elem_dmg_up' | 'elem_dmg_down' | 'other'>
const SCALARS: Scalar[] = [
  'atk', 'def_', 'max_hp', 'mastery', 'break_value', 'cri', 'cri_dmg', 'mastery_cr', 'dmg_up', 'sp_get_up', 'break_eff',
]
const EXTRA: Scalar[] = ['dmg_down', 'heal_up', 'def_pen_pct', 'skill_cd_down']

function makeRows(panel: Panel, elementIds: number[], catalog: Catalog, difference?: Stats): StatRow[] {
  const scalar = (key: Scalar): StatRow => ({
    key, label: STAT_LABELS[key], read: stats => stats[key], ratio: !SCALARS.slice(0, 5).includes(key),
  })
  const ids = [...new Set([...elementIds, ...Object.keys(panel.live.elem_dmg_up).map(Number),
    ...Object.keys(difference?.elem_dmg_up ?? {}).map(Number)])]
  const elementRows = (keys: number[], field: 'elem_dmg_up' | 'elem_dmg_down', suffix: string): StatRow[] => keys.map(id => ({
    key: `${field}${id}`, label: `${ELEMENTS[id] ?? id}${suffix}`,
    ratio: true, color: ELEMENT_COLORS[id], read: stats => stats[field][id] ?? 0,
  }))
  return [
    ...SCALARS.slice(0, 8).map(scalar), ...elementRows(ids, 'elem_dmg_up', '伤增幅'), ...SCALARS.slice(8).map(scalar),
    ...EXTRA.filter(key => panel.live[key] || difference?.[key]).map(scalar),
    ...elementRows(Object.keys(panel.live.elem_dmg_down).map(Number), 'elem_dmg_down', '抗性'),
    ...Object.keys(panel.live.other).map(key => ({
      key: `other-${key}`, label: STAT_LABELS[`other:${key}`] || catalog.battle_info[key]?.name || catalog.battle_info[key]?.attrID || key,
      ratio: !!catalog.battle_info[key]?.isRatio, read: (stats: Stats) => stats.other[key] ?? 0,
    })),
  ]
}

function sourceName(item: Contribution, catalog: Catalog) {
  const { source } = item
  const [kind, id, section, value] = source.split(':')
  const green = item.bucket === 'stage1_green' ? ' · 一阶 / 界面绿字' : ''
  const byId = (rows: { id: number; name: string }[]) => rows.find(row => row.id === Number(id))?.name ?? id
  if (kind === 'equip') return `${byId(catalog.equips)} · 装备品级主属性`
  if (kind === 'entry') return `${byId(catalog.entries)} · 词条累加 Lv ${section}`
  if (kind === 'set') return `${byId(catalog.sets)} · 2 件套`
  if (kind === 'soulessence') return `${byId(catalog.soulessence)} · ${section === 'curve' ? '灵子副词条' : '灵子被动'}`
  if (kind === 'kibo' && section === 'bond') return `${byId(catalog.kibos)} · 牵绊反哺`
  if (kind === 'kibo' && section === 'starsoul') return `${byId(catalog.kibos)} · 源脉第 ${value} 阶${green}`
  if (kind === 'dna') return `${byId(catalog.factors)} · 奇波因子`
  if (kind === 'hero' && section === 'favorability') return `好感 Lv ${value}`
  if (kind === 'hero' && section === 'grade') return `定弦第 ${value} 阶${green}`
  if (kind === 'totem') return `${catalog.globals.totems.find(row => row.build_id === Number(id))?.name ?? id} Lv ${section}${green}`
  if (kind === 'iconography' && id === 'single') {
    const rank = catalog.globals.iconography.level_labels[Number(value)]
    return `奇波图鉴 · 个体调查 Lv ${value}${rank ? `（${rank}）` : ''}`
  }
  if (kind === 'iconography' && id === 'element') return `奇波图鉴 · ${ELEMENTS[Number(section)]}元素收集`
  if (kind === 'global' && id === 'custom') return `自定义增益 · ${source.split(':').slice(3).join(':') || section}${green}`
  return source
}

export function StatPanelCard({ title, name, color, elementIds, panel, stage1, contributions = [], catalog,
  difference, stale, details }: {
  title: string; name?: string; color?: string; elementIds: number[]; panel?: Panel | null; stage1?: Stage1;
  contributions?: Contribution[]; catalog: Catalog; difference?: Stats; stale: boolean; details?: React.ReactNode;
}) {
  const [view, setView] = useState<'ui' | 'live'>('ui')
  const rows = panel ? makeRows(panel, elementIds, catalog, difference) : []
  const audit = [...(stage1?.display_green_contributions ?? []), ...contributions]
  return <Card title={title} icon={<Activity size={19}/>} className="stat-card"
    action={panel && <Badge color={stale ? 'var(--warn)' : 'var(--success)'}>{stale ? '上次有效' : '实时'}</Badge>}>
    {panel && stage1 ? <>
      <div className="stat-heading" style={accentStyle(color)}><h3>{name}</h3>
        <Tabs options={[{ value: 'ui', label: 'UI 拆解' }, { value: 'live', label: '精确浮点' }]}
          value={view} onChange={setView} label="面板数值视图"/>
      </div>
      <table className={`stats-table ${view}`}>
        <thead><tr><th scope="col">属性</th><th scope="col">{view === 'ui' ? '总计' : '二阶实时'}</th>
          <th scope="col">{view === 'ui' ? '白字' : '一阶'}</th>{view === 'ui' && <th scope="col">绿字</th>}
          {difference && <th scope="col" title="启用因子减停用因子">因子 Δ</th>}</tr></thead>
        <tbody>{rows.map(row => {
          const delta = difference ? row.read(difference) : 0
          return <tr key={row.key} style={accentStyle(row.color)}>
            <th scope="row">{row.label}</th>
            <td className="stat-total">{formatStat(row.read(view === 'ui' ? panel.ui_total : panel.live), row.ratio, view === 'ui')}</td>
            <td>{formatStat(row.read(view === 'ui' ? panel.ui_white : stage1), row.ratio, view === 'ui')}</td>
            {view === 'ui' && <td className={row.read(panel.ui_green) ? 'positive' : ''}>
              {formatStat(row.read(panel.ui_green), row.ratio, true, !!row.read(panel.ui_green))}</td>}
            {difference && <td className={delta > 0 ? 'positive' : delta < 0 ? 'negative' : ''}>
              {delta ? formatStat(delta, row.ratio, false, true) : '—'}</td>}
          </tr>
        })}</tbody>
      </table>
      {difference && <p className="hint">Δ 为启用与停用因子的二阶实时差值，比例属性以百分点表示。</p>}
      {details}
      <details className="fold audit">
        <summary><ListTree size={16}/>属性来源审计 <Badge>{audit.length}</Badge></summary>
        {audit.map((item, index) => {
          const attr = catalog.battle_info[item.attr_id]
          return <div className="audit-row" key={`${item.source}:${item.attr_id}:${index}`}>
            <span title={item.source}>{sourceName(item, catalog)}{item.tags.length > 0 && ` · ${item.tags.join(' / ')}`}</span>
            <span>{STAT_LABELS[`other:${item.attr_id}`] || attr?.name || attr?.attrID || item.attr_id} {formatStat(item.value, !!attr?.isRatio, false, true)}</span>
          </div>
        })}
        {!audit.length && <p className="hint">当前没有额外属性来源。</p>}
      </details>
    </> : <p className="empty">配置完成后显示实时面板。</p>}
  </Card>
}
