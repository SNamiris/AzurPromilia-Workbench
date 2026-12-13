import { ChevronDown, ChevronRight, Copy, ExternalLink, Trash2 } from 'lucide-react'
import { Fragment } from 'react'
import type { RotationSummary } from '../../api/types'
import { Badge, Button } from '../../shared/ui'
import { RotationDamageSummary } from '../rotation/RotationPass2Panel'
import { LegalityStatus, LegalityWarnings, legalityStatus, warningLocation } from '../rotation/RotationLegality'
import { percentDelta, type RunResult, type Scenario } from './compareModel'

const COLUMNS = ['基准', '轴预设', '整队预设', '目标', '总伤', 'Δ总伤 (%)', '实际轴长 (s)', 'Δ耗时 (s)',
  'DPS', 'ΔDPS (%)', '破韧次数 / 占比', '状态 / 提示']
const NUMBER = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })
const SIGNED = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const PERCENT = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2 })
const SIGNED_PERCENT = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero' })

export type RowView = {
  scenario: Scenario
  target: string
  differences: string[]
  poise: string
  poiseWithCombo: boolean
  issue: string
  stale: string
}

function metrics(summary: RotationSummary | undefined, baseline: RotationSummary | undefined) {
  if (!summary) return Array<null>(6).fill(null)
  const { total_damage, duration_sec, dps } = summary
  return [total_damage, percentDelta(total_damage, baseline?.total_damage ?? null), duration_sec,
    duration_sec != null && baseline?.duration_sec != null ? duration_sec - baseline.duration_sec : null,
    dps, percentDelta(dps, baseline?.dps ?? null)]
}

function breakText(summary: RotationSummary | undefined) {
  return summary ? `${summary.break_summary.break_count} / ${PERCENT.format(summary.break_summary.break_damage_ratio)}` : ''
}

function comboText(summary: RotationSummary | undefined) {
  return summary ? `合击触发 ${summary.break_summary.combo_insertions.length} 次，跳过 ${summary.break_summary.skipped_combos.length} 次` : ''
}

function statusText(row: RowView) {
  const { scenario } = row
  const error = row.issue || scenario.error
  if (error) return error
  if (scenario.status === 'queued') return '等待结算'
  if (scenario.status === 'running') return '结算中…'
  if (scenario.result) return comboText(scenario.result.summary)
  return scenario.rotation && scenario.team ? '待结算' : '请选择轴预设与整队预设'
}

function scopeWarning(row: RowView) {
  return row.differences.length ? `${row.differences.join('、')}与基准不同，结果仅供参考` : ''
}

function timingNote(result: RunResult) {
  return result.timingMode === 'step' ? '步进模式 · 告警来自独立计时回放' : '计时模式 · 失败施放已跳过收益'
}

function firstConflict(report: NonNullable<RunResult['legality']>) {
  const first = report.warnings.find(w => w.code === 'cooldown' || w.code === 'energy') ?? report.warnings[0]
  return first ? [first] : []
}

function legalityText(result: RunResult | undefined) {
  if (!result) return []
  if (!result.legality) return ['未校验']
  const { label, notes } = legalityStatus(result.legality)
  return [label, ...notes, ...result.legality.warnings.map(w => [warningLocation(w), w.message].filter(Boolean).join(' · ')),
    timingNote(result)]
}

export function comparisonText(rows: RowView[], baseId: number | null, baseline: RotationSummary | undefined, format: 'markdown' | 'tsv') {
  const values = rows.map(row => {
    const { scenario } = row
    const data = metrics(scenario.result?.summary, row.stale || row.issue ? undefined : baseline).map((value, index) => {
      if (value === null) return ''
      const ratio = index === 1 || index === 5
      return ratio ? `${(value * 100).toFixed(2)}%` : String(Number(value.toFixed(2)))
    })
    const status = [row.stale, statusText(row), ...legalityText(scenario.result),
      scopeWarning(row), row.poise, ...(scenario.result?.warnings ?? [])].filter(Boolean)
    return [scenario.id === baseId ? '基准' : '', scenario.rotation, scenario.team, row.target,
      ...data, breakText(scenario.result?.summary), status.join(' / ')]
  })
  if (format === 'tsv') return [COLUMNS, ...values].map(row => row.map(cell => cell.replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\n')
  return [COLUMNS, COLUMNS.map(() => '---'), ...values].map(row => `| ${row.map(cell =>
    cell.replaceAll('\\', '\\\\').replaceAll('|', '\\|').replace(/[\r\n]+/g, ' ')).join(' | ')} |`).join('\n')
}

function PresetSelect({ label, value, options, onChange }: {
  label: string; value: string; options: { name: string; label: string }[]; onChange: (name: string) => void;
}) {
  const matching = options.find(option => option.name.toLowerCase() === value.toLowerCase())
  return <label className="field compare-select">
    <select aria-label={label} value={matching?.name ?? value} onChange={event => onChange(event.target.value)}>
      <option value="">请选择</option>
      {value && !matching && <option value={value} disabled hidden>{value}（不可用）</option>}
      {options.map(option => <option value={option.name} key={option.name}>{option.label}</option>)}
    </select>
  </label>
}

export function CompareTable({ rows, baseId, baseline, rotations, teams, opening, onSelect, onBaseline, onCopy, onRemove,
  onDetails, onOpen }: {
  rows: RowView[]; baseId: number | null; baseline?: RotationSummary;
  rotations: { name: string; label: string }[]; teams: { name: string; label: string }[]; opening: number | null;
  onSelect: (id: number, field: 'rotation' | 'team', name: string) => void;
  onBaseline: (id: number) => void; onCopy: (row: Scenario) => void; onRemove: (id: number) => void;
  onDetails: (id: number) => void; onOpen: (row: Scenario) => void;
}) {
  return <div className="rot-table-scroll compare-scroll" tabIndex={0} role="region" aria-label="方案对比表">
    <table className="rot-table compare-table">
      <thead><tr>{COLUMNS.map((label, index) => <th scope="col" key={label} className={index >= 4 && index <= 10 ? 'rot-number' : ''}>
        {label}
      </th>)}<th scope="col">操作</th></tr></thead>
      <tbody>{rows.map((row, index) => {
        const { scenario } = row
        const { id, result } = scenario
        const isBase = id === baseId
        const name = `方案 ${index + 1}`
        const error = row.issue || scenario.error
        return <Fragment key={id}>
          <tr className={isBase ? 'compare-baseline' : undefined}>
            <th scope="row"><Button variant={isBase ? 'primary' : 'quiet'} aria-pressed={isBase}
              aria-label={isBase ? `${name}是基准` : `将${name}设为基准`} onClick={() => onBaseline(id)}>
              {isBase ? '基准' : '设为基准'}
            </Button></th>
            <td><PresetSelect label={`${name}轴预设`} value={scenario.rotation} options={rotations}
              onChange={value => onSelect(id, 'rotation', value)}/></td>
            <td><PresetSelect label={`${name}整队预设`} value={scenario.team} options={teams}
              onChange={value => onSelect(id, 'team', value)}/></td>
            <td className="compare-target">{row.target || '—'}</td>
            {metrics(result?.summary, row.stale || row.issue ? undefined : baseline).map((value, metric) => {
              const delta = metric === 1 || metric === 3 || metric === 5
              const format = metric === 1 || metric === 5 ? SIGNED_PERCENT : delta ? SIGNED : NUMBER
              const color = delta && value ? ((metric === 3 ? value < 0 : value > 0) ? 'positive' : 'negative') : ''
              return <td key={metric} className={`rot-number ${color}`}>
                {value === null ? '' : format.format(value)}
              </td>
            })}
            <td className="rot-number">{breakText(result?.summary)}</td>
            <td className="compare-status">
              {error ? <span className="compare-error" role="alert">{error}</span> : <span>{statusText(row)}</span>}
              {row.stale && <Badge color="var(--warn)">{row.stale}</Badge>}
              {result && (result.legality ? <>
                <LegalityStatus legality={result.legality}/>
                <LegalityWarnings warnings={firstConflict(result.legality)} showStep/>
                <small className="rot-cell-meta">{timingNote(result)}</small>
              </> : <Badge color="var(--warn)">未校验</Badge>)}
              {row.differences.length > 0 && <Badge color="var(--warn)">{scopeWarning(row)}</Badge>}
              {row.poise && (row.poiseWithCombo ? <p className="notice warning" role="alert">{row.poise}</p> :
                <Badge color="var(--warn)">{row.poise}</Badge>)}
              {result?.warnings.map((warning, index) => <p className="compare-poise-note" key={index}>{warning}</p>)}
              {scenario.openError && <span className="compare-error" role="alert">{scenario.openError}</span>}
            </td>
            <td><div className="compare-row-actions">
              <Button variant="quiet" className="icon-button" title="复制方案" aria-label={`复制${name}`} onClick={() => onCopy(scenario)}><Copy size={15}/></Button>
              <Button variant="quiet" className="icon-button" title="删除方案" aria-label={`删除${name}`} onClick={() => onRemove(id)}><Trash2 size={15}/></Button>
              {result && <Button variant="quiet" aria-expanded={!!scenario.expanded} onClick={() => onDetails(id)}>
                {scenario.expanded ? <ChevronDown size={15}/> : <ChevronRight size={15}/>}详情
              </Button>}
              <Button disabled={!!row.issue || !scenario.rotation || !scenario.team || opening !== null} onClick={() => onOpen(scenario)}>
                <ExternalLink size={14}/>{opening === id ? '正在载入…' : '在轴计算中打开'}
              </Button>
            </div></td>
          </tr>
          {result && scenario.expanded && <tr><td colSpan={COLUMNS.length + 1} className="rotation-step-detail">
            <div className="compare-detail">
              {result.legality && <LegalityWarnings warnings={result.legality.warnings} showStep/>}
              <RotationDamageSummary summary={result.summary} showTotals={false}/>
            </div>
          </td></tr>}
        </Fragment>
      })}</tbody>
    </table>
  </div>
}
