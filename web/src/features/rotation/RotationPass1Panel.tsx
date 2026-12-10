import { Clipboard, CornerDownLeft, ListChecks, Play } from 'lucide-react'
import { useState } from 'react'
import type { ComboKind, PreprocessReport } from '../../api/types'
import { LegalityStatus, LegalityWarnings, type LegalityWarning } from './RotationLegality'
import { BuffList, EventList, Marks, PoiseMeter, TimeLabel } from './RotationTimeline'
import { Badge, Button, Card } from '../../shared/ui'

export function RotationPass1Panel({ report, stale, canInsert, canSettle, scriptLimit, thresholds, onInsert, onWriteBack, onSettle }: {
  report: PreprocessReport; stale: boolean; canInsert: boolean; canSettle: boolean; scriptLimit: number;
  thresholds: Record<ComboKind, number | null>;
  onInsert: (step: number) => void; onWriteBack: (script: string) => void; onSettle: () => void;
}) {
  const [copyState, setCopyState] = useState<{ script: string; done: boolean }>()
  const { expanded_script: script, annotated_steps: steps, combo_windows: windows, warnings, legality } = report
  const exceedsLimit = script.length > scriptLimit
  const warningsByStep = new Map<number, LegalityWarning[]>()
  const otherWarnings: LegalityWarning[] = []
  if (legality?.warnings.length) {
    const rowForStep = new Map<number, number>()
    const rowForAction = new Map<string, number>()
    for (const step of steps) {
      if (!rowForStep.has(step.original_step)) rowForStep.set(step.original_step, step.step)
      const key = `${step.original_step}:${step.action}`
      if (!rowForAction.has(key)) rowForAction.set(key, step.step)
    }
    for (const warning of legality.warnings) {
      const row = rowForAction.get(`${warning.original_step}:${warning.action}`) ?? rowForStep.get(warning.original_step)
      if (row === undefined) otherWarnings.push(warning)
      else {
        const grouped = warningsByStep.get(row)
        if (grouped) grouped.push(warning)
        else warningsByStep.set(row, [warning])
      }
    }
  }
  const showWarningColumn = warningsByStep.size > 0

  async function copy() {
    try {
      await navigator.clipboard.writeText(script)
      setCopyState({ script, done: true })
    } catch {
      setCopyState({ script, done: false })
    }
  }

  return <Card title="预处理结果" icon={<ListChecks size={19}/>} className="rotation-result"
    action={<Badge color={stale ? 'var(--warn)' : 'var(--success)'}>{stale ? '配置已变更，需重新运行' : '最新结果'}</Badge>}>
    <div className="rot-section-heading">
      <h3>展开脚本</h3>
      <span className="hint">{steps.length} 步 · {windows.length} 个合击窗口</span>
    </div>
    <pre className="rot-script">{script}</pre>
    <div className="rot-actions">
      <Button onClick={() => void copy()}><Clipboard size={15}/>复制脚本</Button>
      <Button disabled={stale || exceedsLimit} onClick={() => onWriteBack(script)}><CornerDownLeft size={15}/>写回编辑器</Button>
      {exceedsLimit && <span className="hint">展开脚本超过编辑器的 {scriptLimit} 字符上限。</span>}
      {copyState?.script === script && <span className="hint" role="status">{copyState.done ? '已复制' : '复制失败，可选中脚本文本复制'}</span>}
    </div>
    {warnings.length > 0 && <ul className="notice warning rot-warnings">
      {warnings.map((warning, index) => <li key={index}>{warning}</li>)}
    </ul>}
    {legality && <LegalityStatus legality={legality}/>}
    <LegalityWarnings warnings={otherWarnings} showStep/>

    <div className="rot-section-heading"><h3>合击触发窗口</h3></div>
    {windows.length === 0 && <p className="hint">当前时间轴无可插入的合击点。</p>}
    <div className="rot-windows">{windows.map(window => {
      const threshold = thresholds[window.kind]
      return <section className="rot-window" key={window.window_id}>
        <header className="rot-section-heading">
          <h4>窗口 {window.window_id} · {window.kind === 'CRITICAL_EXECUTE' ? '濒危斩杀' : '一阶段合击'}
            {threshold !== null && `（${threshold / 100}%）`}
          </h4>
          <span className="hint rot-number">合击耗时 {window.combo_duration_sec.toFixed(2)}s</span>
        </header>
        <ul>{window.insert_previews.map(preview => <li className="rot-preview" key={preview.after_step}>
          <div>
            <div className="rot-actions">
              <strong>原第 {preview.after_step} 步后</strong>
              {preview.triggers_break && <Badge color="var(--danger)">触发破韧</Badge>}
              {preview.break_window && <TimeLabel range={preview.break_window}/>}
            </div>
            {preview.broken_buffs_warning.length > 0 ?
              <ul className="rot-warnings rot-buff-warning">{preview.broken_buffs_warning.map(warning => <li key={warning}>{warning}</li>)}</ul> :
              <small className="rot-buff-safe">无断 Buff 预警</small>}
          </div>
          <Button disabled={!canInsert || stale} onClick={() => onInsert(preview.after_step)}>在此插入 f 并重算</Button>
        </li>)}</ul>
      </section>
    })}</div>
    <div className="rot-actions">
      <Button variant="primary" disabled={!canSettle || stale} onClick={onSettle}>
        <Play size={15}/>用当前定稿轴运行 Pass 2 伤害结算
      </Button>
    </div>

    <div className="rot-section-heading"><h3>预处理时间轴</h3></div>
    <div className="rot-table-scroll" tabIndex={0} role="region" aria-label="预处理时间轴">
      <table className="rot-table">
        <thead><tr><th>步序</th><th>时间窗</th><th>前台 / 动作</th>{showWarningColumn && <th>施放告警</th>}<th>剩余架势</th><th>遗留 Buff</th>
          <th>触发 Buff</th><th>元素印记</th><th>并行事件 / 机制日志</th></tr></thead>
        <tbody>{steps.map((step, index) => {
          const inserted = step.action === 'f' && steps[index - 1]?.original_step === step.original_step
          const stepWarnings = warningsByStep.get(step.step)
          return <tr key={step.step}>
            <td className="rot-number"><strong>{step.step}</strong>
              <small className="rot-cell-meta">原 {step.original_step}{inserted && ' 后插 f'}</small>
            </td>
            <td><TimeLabel range={step.time_range}/></td>
            <td>{step.actor} · <code>{step.action}</code><small className="rot-cell-meta">{step.duration_reason}</small></td>
            {showWarningColumn && <td>{stepWarnings ? <LegalityWarnings warnings={stepWarnings}/> : <span className="muted">—</span>}</td>}
            <td><PoiseMeter poise={step.enemy_poise_after}/></td>
            <td><BuffList buffs={step.carried_buffs}/></td>
            <td><BuffList buffs={step.triggered_buffs}/></td>
            <td><Marks marks={step.team_marks_after}/></td>
            <td><EventList events={step.parallel_events_settled} log={step.events_log}/></td>
          </tr>
        })}</tbody>
      </table>
    </div>
  </Card>
}
