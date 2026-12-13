import type { PreprocessReport } from '../../api/types'
import { Badge } from '../../shared/ui'

type LegalityReport = NonNullable<PreprocessReport['legality']>
export type LegalityWarning = LegalityReport['warnings'][number]

export function legalityStatus(legality: LegalityReport) {
  const { loop, warnings } = legality
  const label = loop?.status === 'closed' ? '循环可持续'
    : loop?.status === 'failed' ? '循环不可行'
    : loop?.status === 'undetermined' ? '长期未判定'
    : warnings.length ? '单轮' : '单轮施放校验通过'
  const color = loop?.status === 'failed' ? 'var(--danger)'
    : loop?.status === 'undetermined' || warnings.length ? 'var(--warn)' : 'var(--success)'
  const period = loop?.period_rounds
  const start = loop?.period_start_round
  const gap = warnings.find(w => w.code === 'incomplete_energy_data' || w.code === 'missing_skill_data')
  const detail = loop?.status === 'closed' && period != null && start != null
    ? period === 1 ? `第 ${start} 轮进入稳态` : `第 ${start}–${start + period - 1} 轮构成稳态周期`
    : loop?.status === 'undetermined'
      ? gap ? '冷却或回能数据不足' : `${loop.rounds_checked} 轮内未闭合`
      : ''
  return { label: `${label} · ${warnings.length} 条施放告警`, color,
    notes: [loop ? `已检查 ${loop.rounds_checked} / 5 轮` : '', detail].filter(Boolean) }
}

export function LegalityStatus({ legality }: { legality: LegalityReport }) {
  const { label, color, notes } = legalityStatus(legality)
  return <div className="rot-actions text-xs" role="status">
    <Badge color={color}>{label}</Badge>
    {notes.map(note => <span key={note} className="text-muted">{note}</span>)}
  </div>
}

export function warningLocation(warning: LegalityWarning, showStep = true) {
  return [
    warning.round != null ? `第 ${warning.round} 轮` : '',
    showStep && warning.original_step > 0 ? `原第 ${warning.original_step} 步` : '',
    warning.actor, warning.action,
  ].filter(Boolean).join(' · ')
}

export function LegalityWarnings({ warnings, showStep = false }: {
  warnings: LegalityWarning[]; showStep?: boolean;
}) {
  if (!warnings.length) return null
  return <ul className="rot-detail-list rot-legality-warnings">{warnings.map((warning, index) => {
    const location = warningLocation(warning, showStep)
    return <li key={index}>
      {location && <small>{location}</small>}
      <span>{warning.message}</span>
    </li>
  })}</ul>
}
