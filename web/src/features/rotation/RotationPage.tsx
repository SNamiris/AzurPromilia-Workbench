import { AudioLines, FolderOpen, ListChecks, Play, Radar, Save } from 'lucide-react'
import { Fragment, useEffect, useRef, useState } from 'react'
import { RotationPass1Panel } from './RotationPass1Panel'
import { RotationPass2Panel } from './RotationPass2Panel'
import { RotationTargetCard } from './RotationTargetCard'
import { DEFAULT_ROTATION, SCRIPT_LIMIT, scriptInitialSlot, setScriptInitialSlot } from './rotationConfig'
import { api, messageOf } from '../../api/client'
import { findHero, named } from '../team/defaults'
import { ELEMENT_COLORS, formatStat } from '../../shared/combat/theme'
import { useTeam } from '../team/teamStore'
import type {
  PreprocessReport, RotationFactorComparison, RotationReport, RotationRequest, RotationResult,
} from '../../api/types'
import { accentStyle, Badge, Button, Card, SelectField } from '../../shared/ui'

const SHORTCUTS = ['1', '2', '3', 'a', 'z', 'e', 'r', 'q', 'f', 'w(1.0)', '[]']

function exampleScript(heroes: (number | undefined)[]) {
  switch (heroes.join(',')) {
    case '109002,112001,101014': return '3 e q r 2 e q r 1 q r z2 e z2 a a z2'
    case '109002,101014,108002': return '2 e q r 3 e z r q 1 q r z2 e z2 a a z2 a a z2'
    default: return heroes.length === 3 ? '3 e q r 2 e q r 1 q r a a a z2' :
      heroes.length === 2 ? '2 e q r 1 q r a a z2' : DEFAULT_ROTATION.script
  }
}

function useRotationRun<T>() {
  const [result, setResult] = useState<{ key: string; data: T; body: RotationRequest }>()
  const [issue, setIssue] = useState<{ key: string; message: string }>()
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController>(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function run(body: RotationRequest, calculate: (body: RotationRequest, signal: AbortSignal) => Promise<T>) {
    pending.current?.abort()
    const controller = new AbortController()
    const { signal } = controller
    const key = JSON.stringify(body)
    pending.current = controller
    setBusy(true)
    setIssue(undefined)
    try {
      const data = await calculate(body, signal)
      if (!signal.aborted) setResult({ key, data, body })
    } catch (error) {
      if (!signal.aborted) setIssue({ key, message: messageOf(error) })
    } finally {
      if (!signal.aborted) setBusy(false)
    }
  }

  return { result, issue, busy, run }
}

function BattleSummary() {
  const { config, catalog, snapshot, stale, error } = useTeam()
  if (!config || !catalog) return null
  const triggerCount = snapshot?.triggers.filter(trigger => trigger.active).length ?? 0
  return <Card title="入战编队" icon={<Radar size={19}/>}
    action={<Badge color={!stale ? 'var(--success)' : 'var(--warn)'}>
      {error ? '配置待修正' : stale ? '等待面板同步' : `${triggerCount} 个已登记触发器`}
    </Badge>}>
    <div className="battle-team">{config.slots.map((slot, index) => {
      const hero = findHero(catalog, slot.hero.hero_id)
      const kibo = named(catalog.kibos, slot.kibo?.pet_id)
      const unit = snapshot?.slots.find(unit => unit.hero.hero_id === hero?.hero_id)
      const color = ELEMENT_COLORS[hero?.elements[0] ?? 0]
      return <article key={index} className="battle-slot" style={accentStyle(color)}>
        <span className="slot-index">0{index + 1}</span><div><strong>{hero?.name ?? slot.hero.hero_id}</strong>
          <p>{unit ? `攻 ${formatStat(unit.hero_panel.live.atk, false)} · 破韧 ${formatStat(unit.hero_panel.live.break_value, false)}` : '等待二阶面板'}</p>
          <small>{kibo ? `${kibo.name}${slot.kibo?.in_party ? '' : '（离线）'}` : '无伴战奇波'}
            {unit?.kibo_panel && unit.kibo?.pet_id === kibo?.id && ` · 攻 ${formatStat(unit.kibo_panel.live.atk, false)} · 破韧 ${formatStat(unit.kibo_panel.live.break_value, false)}`}</small></div>
      </article>
    })}</div>
  </Card>
}

export function RotationPage() {
  const { config: team, catalog, rotation, setRotation, openPresets, error: teamError } = useTeam()
  const [validation, setValidation] = useState<{ key: string; report?: RotationReport; error?: string }>()
  const [editorIssue, setEditorIssue] = useState('')
  const pass1 = useRotationRun<PreprocessReport>()
  const pass2 = useRotationRun<RotationResult | RotationFactorComparison>()
  const editor = useRef<HTMLTextAreaElement>(null)
  const { script, combo_insertions: insertions } = rotation
  const count = team?.slots.length ?? 1
  const initialSlot = scriptInitialSlot(script, rotation.initial_slot)
  const key = JSON.stringify([script, initialSlot, count])
  const current = validation?.key === key ? validation : undefined
  const report = current?.report
  const hasTeam = !!team
  useEffect(() => {
    if (!hasTeam) return
    const controller = new AbortController()
    const { signal } = controller
    const timer = window.setTimeout(() => {
      void api.rotation({ script, slot_count: count, initial_slot: initialSlot }, signal).then(report => {
        if (!signal.aborted) setValidation({ key, report })
      }, error => {
        if (!signal.aborted) setValidation({ key, error: messageOf(error) })
      })
    }, 120)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [key, script, count, initialSlot, hasTeam])
  if (!team || !catalog) return null

  const body: RotationRequest = {
    team,
    config: { ...rotation, initial_slot: report?.initial_slot ?? initialSlot },
  }
  const requestKey = JSON.stringify(body)
  const wrongCount = rotation.slot_count !== null && rotation.slot_count !== count
  const canRun = !!report?.engine_ready && report.valid && report.summary.step_count > 0 && !teamError && !wrongCount
  const canSettle = canRun && !pass2.busy
  const plannedEnemy = pass1.result && named(catalog.enemies, pass1.result.body.config.enemy.enemy_id)

  function editScript(next: string, fallback?: number) {
    setEditorIssue('')
    setRotation(value => ({ ...value, script: next, combo_insertions: [],
      initial_slot: scriptInitialSlot(next, fallback ?? value.initial_slot),
      slot_count: wrongCount ? null : value.slot_count,
    }))
  }

  function changeInitialSlot(slot: number) {
    const next = setScriptInitialSlot(script, slot)
    if (next.length > SCRIPT_LIMIT) {
      setEditorIssue(`添加初始站场前缀后超过 ${SCRIPT_LIMIT} 字上限，请先缩短脚本。`)
      return
    }
    editScript(next, slot)
  }

  function updateInsertions(steps: number[]) {
    setRotation(value => ({ ...value, combo_insertions: steps }))
    void pass1.run({ ...body, config: { ...body.config, combo_insertions: steps } }, api.preprocessRotation)
  }

  function insert(token: string) {
    const input = editor.current
    if (!input) return
    const before = script.slice(0, input.selectionStart)
    const selection = script.slice(input.selectionStart, input.selectionEnd)
    const after = script.slice(input.selectionEnd)
    const leading = before && !/\s$/.test(before) ? ' ' : ''
    const loop = token === '[]'
    const piece = `${leading}${loop ? `[${selection}]` : token} `
    if (before.length + piece.length + after.length > input.maxLength) return
    editScript(before + piece + after)
    window.requestAnimationFrame(() => {
      input.focus()
      const pos = before.length + (loop && !selection ? leading.length + 1 : piece.length)
      input.setSelectionRange(pos, pos)
    })
  }

  function selectToken(start: number, end: number) {
    const input = editor.current
    if (!input) return
    // The parser offsets count code points. Textarea selections use UTF-16.
    const points = Array.from(script)
    input.focus()
    input.setSelectionRange(points.slice(0, start).join('').length, points.slice(0, end).join('').length)
  }

  return <div className="config-flow">
    <BattleSummary/>
    <div className="rotation-grid">
      <Card title="排轴编辑器" icon={<AudioLines size={20}/>} className="rotation-editor"
        action={<Badge color={!current ? 'var(--warn)' : report?.valid ? 'var(--success)' : 'var(--danger)'}>
          <span role="status">{!current ? '校验中' : report?.valid ? '语法通过' : current.error ? '校验失败' : '发现语法错误'}</span>
        </Badge>}>
        <div className="editor-options">
          <SelectField label="初始站场" value={body.config.initial_slot} onChange={value => changeInitialSlot(Number(value))}
            options={[...team.slots.map((slot, index) => ({
            value: index + 1, label: `${index + 1} 号位 · ${findHero(catalog, slot.hero.hero_id)?.name ?? slot.hero.hero_id}`,
          })), ...(body.config.initial_slot > count ? [{ value: body.config.initial_slot, label: `${body.config.initial_slot} 号位（超出编队）` }] : [])]}/>
          <Button onClick={() => editScript(exampleScript(team.slots.map(slot => findHero(catalog, slot.hero.hero_id)?.hero_id)), 1)}>
            加载示例轴
          </Button>
          <Button onClick={() => openPresets('rotations', 'save')}><Save size={15}/>保存轴预设</Button>
          <Button onClick={() => openPresets('rotations')}><FolderOpen size={15}/>载入轴预设</Button>
        </div>
        <div className="token-shortcuts" aria-label="快捷指令">{SHORTCUTS.map(token =>
          <Button key={token} disabled={/^[1-3]$/.test(token) && Number(token) > count} onClick={() => insert(token)}
            aria-label={token === '[]' ? '标记循环段' : `插入 ${token}`}>{token}</Button>
        )}</div>
        <label className="field"><span>排轴脚本</span><textarea ref={editor} aria-invalid={report ? !report.valid : undefined}
          value={script} maxLength={SCRIPT_LIMIT} rows={5} className="script-input" spellCheck={false}
          onChange={event => editScript(event.target.value)}/></label>
        {(editorIssue || current?.error) && <p className="notice error" role="alert">{editorIssue || current?.error}</p>}
        {!!report?.errors.length && <div className="rotation-errors" role="alert">{report.errors.map((error, index) =>
          <button key={index} type="button" onClick={() => selectToken(error.start, error.end)}>
            {error.step ? `第 ${error.step} 步` : '脚本'}（{error.line}:{error.column}） · {error.message}
          </button>)}</div>}
        {!!report?.tokens.length && <div className="parsed-tokens" aria-label="解析后的指令">
          {report.tokens.map(token => {
            const actor = team.slots[token.active_slot - 1]
            const color = actor ? ELEMENT_COLORS[findHero(catalog, actor.hero.hero_id)?.elements[0] ?? 0] : undefined
            const appended = insertions.includes(token.step)
            return <Fragment key={token.step}>
              {report.loop?.start_step === token.step && <span className="parsed-loop-edge" aria-label="循环段开始">[</span>}
              <button type="button" style={accentStyle(token.valid ? color : 'var(--danger)')}
                className={`parsed-token ${token.valid ? '' : 'invalid'} ${appended ? 'has-combo' : ''}`}
                onClick={() => selectToken(token.start, token.end)}>
                <small>{token.step}</small><strong>{token.text}</strong>
                {token.kind === 'kibo' && token.valid && <small>0.01s 并行</small>}
                {token.kind === 'combo' && <small>合击</small>}
                {appended && <small className="combo-marker">后插 f</small>}
                {token.cancel_intro && <small>截断入场</small>}
              </button>
              {report.loop?.end_step === token.step && <span className="parsed-loop-edge" aria-label="循环段结束">]</span>}
            </Fragment>
          })}
        </div>}
        {report && <p className="hint">{report.summary.step_count} 步 · {report.summary.swap_count} 次切人 ·
          {' '}{report.summary.q_count} 次奇波主动技 · {report.summary.combo_count} 次合击</p>}
        <details className="fold"><summary>指令速查</summary><p className="long-text hint">
          @1～@3 指定初始站场。1～3 切人，! 截断入场。a 普攻（a1～a6、a1-6、a*N），z 重击（z2、z*N），e 星鸣，r 星决，
          q 当前前台奇波主动技，f / F 合击，w(t) 等待。用 [ ] 标记循环段，最多校验 5 轮。以 # 开始行内注释。
        </p></details>
      </Card>
      <RotationTargetCard catalog={catalog} config={rotation} onChange={fields => setRotation(value => ({ ...value, ...fields }))}/>
    </div>
    {teamError && <p className="notice error" role="alert">{teamError}</p>}
    {wrongCount && <p className="notice error" role="alert">该轴为 {rotation.slot_count} 人轴，不能用于 {count} 人编队。编辑脚本可按当前编队重新排轴。</p>}
    {report && !report.engine_ready && <p className="notice warning" role="status">战斗数据未就绪，当前仅可校验语法。</p>}
    <div className="pass-grid">
      <Card title="Pass 1 · 合击规划与合法性校验" icon={<ListChecks size={18}/>}>
        <div className="rot-actions">
          <Button variant="primary" disabled={!canRun || pass1.busy}
            onClick={() => void pass1.run(body, api.preprocessRotation)}>
            <ListChecks size={15}/>{pass1.busy ? '正在预处理…' : '运行预处理'}
          </Button>
          {insertions.length > 0 && <Button disabled={!canRun || pass1.busy}
            onClick={() => updateInsertions([])}>清空插点并重算</Button>}
        </div>
        {insertions.length > 0 && <ul className="rot-insertions" aria-label="已选合击插点">
          {insertions.map(step => <li key={step}>
            <Badge color="var(--gold)">原第 {step} 步后</Badge>
            <Button variant="quiet" disabled={!canRun || pass1.busy} aria-label={`移除第 ${step} 步后的合击并重算`}
              onClick={() => updateInsertions(insertions.filter(value => value !== step))}>移除并重算</Button>
          </li>)}
        </ul>}
        {pass1.issue?.key === requestKey && <p className="notice error" role="alert">{pass1.issue.message}</p>}
      </Card>
      <Card title="Pass 2 · 伤害结算" icon={<Play size={18}/>}>
        <div className="rot-actions">
          <Button variant="primary" disabled={!canSettle} onClick={() => void pass2.run(body, api.simulateRotation)}>
            <Play size={15}/>运行伤害结算
          </Button>
          <Button disabled={!canSettle} onClick={() => void pass2.run(body, api.compareRotationFactors)}>有无因子对比</Button>
        </div>
        <p className="hint" role="status">{pass2.busy ? '正在结算…' : insertions.length ?
          `将结算含 ${insertions.length} 个已选合击插点的定稿轴。` : '将直接结算编辑器中的脚本。'}</p>
        {pass2.issue?.key === requestKey && <p className="notice error" role="alert">{pass2.issue.message}</p>}
      </Card>
    </div>
    {pass1.result && <RotationPass1Panel report={pass1.result.data} stale={pass1.result.key !== requestKey}
      canInsert={canRun && !pass1.busy} canSettle={canSettle && !pass1.busy} scriptLimit={SCRIPT_LIMIT}
      thresholds={{
        STAGE1_70PCT: plannedEnemy ? plannedEnemy.stage1_combo_point_bp : 7000,
        CRITICAL_EXECUTE: plannedEnemy?.critical_break_point_bp ?? (pass1.result.body.config.enemy.enemy_type === 1 ? 2750 : 2500),
      }}
      onInsert={step => updateInsertions([...insertions, step].sort((a, b) => a - b))}
      onWriteBack={next => { editScript(next); editor.current?.focus() }}
      onSettle={() => void pass2.run(body, api.simulateRotation)}/>}
    {pass2.result && <RotationPass2Panel result={pass2.result.data} stale={pass2.result.key !== requestKey}/>}
  </div>
}
