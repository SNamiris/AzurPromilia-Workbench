import { Clipboard, Play, Plus, RefreshCw, Rows3 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, messageOf } from '../../api/client'
import type { EnemyBuildConfig, RotationEnemy, SlotCount } from '../../api/types'
import { Button, Card, Switch, Tabs } from '../../shared/ui'
import { named } from '../team/defaults'
import { presetKey, useTeam, type ComparePresetKind } from '../team/teamStore'
import { SLOT_COUNTS } from '../rotation/rotationConfig'
import { ENEMY_TYPES, RotationTargetCard } from '../rotation/RotationTargetCard'
import { comparisonText, CompareTable, type RowView } from './CompareTable'
import { differences, newGroup, newScenario, poiseWarning, readPreset, requireSize, runQueue, selectionIssue,
  staleReason, type Group, type Scenario } from './compareModel'
import './compare.css'

const GROUP_TABS = SLOT_COUNTS.map(size => ({ value: String(size), label: `${size} 人编队` }))
const fetchRotation = (name: string, signal: AbortSignal) =>
  readPreset(api.preset('rotations', name, signal), `轴预设「${name}」`)
const fetchTeam = (name: string, signal: AbortSignal) =>
  readPreset(api.preset('teams', name, signal), `整队预设「${name}」`)
const targetLabel = (name: string, level: number, type: EnemyBuildConfig['enemy_type'], dummy: boolean) =>
  `Lv ${level} ${name}${dummy ? ` · ${ENEMY_TYPES[type]}` : ''}`

function stopQueued(group: Group): Group {
  return { ...group, rows: group.rows.map(row => row.status === 'queued' || row.status === 'running' ?
    { ...row, status: 'idle' } : row) }
}

export function ComparePage({ active, onOpenRotation }: { active: boolean; onOpenRotation: () => void }) {
  const { catalog, presets: teamPresets, presetIssue, refreshPresets, rotationPresets, presetVersions,
    setConfig, setRotation } = useTeam()
  const { items: rotationItems, refresh: refreshRotations } = rotationPresets
  const [size, setSize] = useState<SlotCount>(3)
  const [groups, setGroups] = useState<Record<SlotCount, Group>>(() => ({ 3: newGroup(1), 2: newGroup(2), 1: newGroup(3) }))
  const [opening, setOpening] = useState<number | null>(null)
  const [copyStatus, setCopyStatus] = useState<{ text: string; error?: boolean }>()
  const [target, setTarget] = useState<{ enemy: EnemyBuildConfig; profile?: RotationEnemy; error?: string }>()
  const nextId = useRef(4)
  const runningRequest = useRef<AbortController>(null)
  const openingRequest = useRef<AbortController>(null)
  const group = groups[size]
  const environment = group.override ? group.environment : null
  const environmentKey = JSON.stringify(environment)
  const enemy = environment?.enemy

  useEffect(() => {
    if (active) {
      void refreshPresets()
      void refreshRotations()
    } else {
      setGroups(groups => ({ 3: stopQueued(groups[3]), 2: stopQueued(groups[2]), 1: stopQueued(groups[1]) }))
      setOpening(null)
    }
    return () => {
      runningRequest.current?.abort()
      openingRequest.current?.abort()
    }
  }, [active, refreshPresets, refreshRotations])

  useEffect(() => {
    if (!active || !enemy) return
    const controller = new AbortController()
    const { signal } = controller
    const timer = window.setTimeout(() => {
      void api.rotationEnemy(enemy, signal).then(profile => {
        if (!signal.aborted) setTarget({ enemy, profile })
      }, error => {
        if (!signal.aborted) setTarget({ enemy, error: messageOf(error) })
      })
    }, 120)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [active, enemy])

  function updateGroup(update: (group: Group) => Group) {
    setGroups(current => ({ ...current, [size]: update(current[size]) }))
  }

  function updateRow(id: number, update: (row: Scenario) => Scenario) {
    updateGroup(current => ({ ...current, rows: current.rows.map(row => row.id === id ? update(row) : row) }))
  }

  function cancelPending() {
    runningRequest.current?.abort()
    openingRequest.current?.abort()
    updateGroup(stopQueued)
    setOpening(null)
    setCopyStatus(undefined)
  }

  function addRow(source?: Scenario) {
    const row = { ...newScenario(nextId.current++), rotation: source?.rotation ?? '', team: source?.team ?? '' }
    setCopyStatus(undefined)
    updateGroup(current => {
      const rows = [...current.rows]
      const index = source ? rows.findIndex(candidate => candidate.id === source.id) + 1 : rows.length
      rows.splice(index, 0, row)
      return { ...current, rows, baseId: current.baseId ?? row.id }
    })
  }

  function removeRow(id: number) {
    cancelPending()
    updateGroup(current => {
      const rows = current.rows.filter(row => row.id !== id)
      return { ...current, rows, baseId: current.baseId === id ? rows[0]?.id ?? null : current.baseId }
    })
  }

  function presetVersion(row: Scenario) {
    const rotation = rotationIndex.get(row.rotation.toLowerCase())
    const team = teamIndex.get(row.team.toLowerCase())
    return JSON.stringify([
      presetVersions[presetKey('rotations', row.rotation)] ?? 0, rotation?.source, rotation?.updated_at,
      presetVersions[presetKey('teams', row.team)] ?? 0, team?.source, team?.updated_at,
    ])
  }

  async function run() {
    runningRequest.current?.abort()
    const controller = new AbortController()
    runningRequest.current = controller
    const { signal } = controller
    const selectedRows = group.rows.filter(row => row.rotation && row.team)
    setCopyStatus(undefined)
    updateGroup(current => ({ ...current, rows: current.rows.map(row => ({ ...row,
      status: row.rotation && row.team ? 'queued' : 'idle', result: undefined, error: undefined, openError: undefined,
      selectionChanged: false,
    })) }))

    const references = [...new Map<string, { kind: ComparePresetKind; name: string }>(selectedRows.flatMap(row => [
      [presetKey('rotations', row.rotation), { kind: 'rotations', name: row.rotation }],
      [presetKey('teams', row.team), { kind: 'teams', name: row.team }],
    ] as const))]
    const rotations = new Map<string, Awaited<ReturnType<typeof fetchRotation>>>()
    const teams = new Map<string, Awaited<ReturnType<typeof fetchTeam>>>()
    await runQueue(references, signal, async ([key, { kind, name }]) => {
      if (kind === 'rotations') rotations.set(key, await fetchRotation(name, signal))
      else teams.set(key, await fetchTeam(name, signal))
    })

    await runQueue(selectedRows, signal, async row => {
      try {
        const rotation = rotations.get(presetKey('rotations', row.rotation))!
        const team = teams.get(presetKey('teams', row.team))!
        if (!rotation.ok) throw new Error(rotation.error)
        if (!team.ok) throw new Error(team.error)
        requireSize(size, rotation.document.config.slot_count, team.document.config.slots.length)
        updateRow(row.id, row => ({ ...row, status: 'running' }))
        const config = { ...rotation.document.config, ...environment }
        const { summary, warnings, legality } = await api.simulateRotation({ team: team.document.config, config }, signal)
        if (!signal.aborted) updateRow(row.id, current => ({ ...current, status: 'done', result: {
          summary, warnings, legality, timingMode: config.timing_mode, environmentKey, presetVersion: presetVersion(row),
        } }))
      } catch (error) {
        if (!signal.aborted) updateRow(row.id, current => ({ ...current, status: 'error', error: messageOf(error) }))
      }
    })
    if (runningRequest.current === controller) runningRequest.current = null
  }

  async function openRotation(row: Scenario) {
    openingRequest.current?.abort()
    const controller = new AbortController()
    openingRequest.current = controller
    const { signal } = controller
    setOpening(row.id)
    updateRow(row.id, current => ({ ...current, openError: undefined }))
    try {
      const [rotation, team] = await Promise.all([fetchRotation(row.rotation, signal), fetchTeam(row.team, signal)])
      if (signal.aborted) return
      if (!rotation.ok) throw new Error(rotation.error)
      if (!team.ok) throw new Error(team.error)
      requireSize(size, rotation.document.config.slot_count, team.document.config.slots.length)
      setConfig(team.document.config)
      setRotation({ ...rotation.document.config, ...environment })
      onOpenRotation()
    } catch (error) {
      if (!signal.aborted) updateRow(row.id, current => ({ ...current, openError: messageOf(error) }))
    } finally {
      if (!signal.aborted) setOpening(null)
      if (openingRequest.current === controller) openingRequest.current = null
    }
  }

  if (!catalog) return null
  const rotationIndex = new Map(rotationItems.map(item => [item.name.toLowerCase(), item]))
  const teamIndex = new Map(teamPresets.map(item => [item.name.toLowerCase(), item]))
  const rotationOptions = rotationItems.filter(item => 'slot_count' in item && item.slot_count === size)
    .map(item => ({ name: item.name, label: item.name }))
  const teamOptions = teamPresets.flatMap(item => 'heroes' in item && item.heroes.length === size ? [
    { name: item.name, label: `${item.name}（${item.heroes.join(' / ')}）` },
  ] : [])
  const validRotation = (name: string) => {
    const item = rotationIndex.get(name.toLowerCase())
    return item && 'slot_count' in item && item.slot_count === size ? item : undefined
  }
  const base = group.rows.find(row => row.id === group.baseId)
  const basePreset = validRotation(base?.rotation ?? '')
  const activeTarget = target?.enemy === enemy ? target : undefined
  const overriddenEnemy = named(catalog.enemies, enemy?.enemy_id)
  const rows: RowView[] = group.rows.map(scenario => {
    const rotationItem = rotationIndex.get(scenario.rotation.toLowerCase())
    const teamItem = teamIndex.get(scenario.team.toLowerCase())
    const original = validRotation(scenario.rotation)
    const result = scenario.result
    const issue = [selectionIssue(scenario.rotation, '轴预设', rotationItem, size,
      rotationItem && 'slot_count' in rotationItem ? rotationItem.slot_count : undefined, rotationPresets.loaded && !rotationPresets.issue),
    selectionIssue(scenario.team, '整队预设', teamItem, size,
      teamItem && 'heroes' in teamItem ? teamItem.heroes.length : undefined, !presetIssue)].filter(Boolean).join(' / ')
    const actualPoise = result?.environmentKey === environmentKey ? result.summary.enemy_poise_profile : undefined
    return {
      scenario, issue,
      target: enemy && scenario.rotation ? targetLabel(
        activeTarget?.profile?.name ?? overriddenEnemy?.name ?? (enemy.enemy_id === null ? '标准木桩' : String(enemy.enemy_id)),
        enemy.level, activeTarget?.profile?.enemy_type ?? overriddenEnemy?.enemy_type ?? enemy.enemy_type, enemy.enemy_id === null,
      ) : original ? targetLabel(original.enemy_name, original.enemy_level, original.enemy_type, original.enemy_id === null) : '',
      differences: environment ? [] : differences(original, basePreset),
      poise: environment ? poiseWarning(original, actualPoise ?? activeTarget?.profile?.enemy_poise_profile) : '',
      poiseWithCombo: original?.has_combo ?? false,
      stale: scenario.selectionChanged ? '已更换预设，结果过期，待重算' :
        staleReason(result, issue, presetVersion(scenario), environmentKey),
    }
  })
  const baseline = rows.find(row => row.scenario.id === group.baseId && !row.stale && !row.issue)?.scenario.result?.summary
  const random = environment ? environment.crit_mode === 'random' : group.rows.some(row => validRotation(row.rotation)?.crit_mode === 'random')
  const inProgress = group.rows.some(row => row.status === 'queued' || row.status === 'running')
  const complete = group.rows.filter(row => row.status === 'done' || row.status === 'error').length
  const selected = group.rows.filter(row => row.rotation && row.team).length

  async function copy(format: 'markdown' | 'tsv') {
    try {
      await navigator.clipboard.writeText(comparisonText(rows, group.baseId, baseline, format))
      setCopyStatus({ text: `已复制${format === 'tsv' ? ' TSV' : ' Markdown'} 对比表` })
    } catch (error) {
      setCopyStatus({ text: messageOf(error), error: true })
    }
  }

  return <div className="config-flow">
    <div className="compare-controls">
      <Tabs label="对比编队规模" value={String(size)} options={GROUP_TABS} onChange={value => {
        const next = Number(value) as SlotCount
        if (next === size) return
        cancelPending()
        setSize(next)
      }}/>
      <Switch label="统一覆写测试环境" checked={group.override} onChange={override => {
        cancelPending()
        updateGroup(current => ({ ...current, override }))
      }}/>
    </div>
    {environment && <RotationTargetCard catalog={catalog} config={environment} onChange={fields => {
      cancelPending()
      updateGroup(current => ({ ...current, environment: { ...current.environment, ...fields } }))
    }}/>}
    {activeTarget?.error && <p className="notice warning" role="alert">读取目标架势失败 · {activeTarget.error}</p>}
    {random && <p className="notice warning" role="status">随机暴击会使结果随命中序列波动，可用数学期望或必暴统一对比口径。</p>}
    <Card title="对比方案" icon={<Rows3 size={19}/>} action={<Button variant="quiet"
      onClick={() => { void refreshPresets(); void refreshRotations() }}><RefreshCw size={15}/>刷新预设</Button>}>
      <div className="compare-toolbar">
        <div className="inline-actions">
          <Button onClick={() => addRow()}><Plus size={15}/>添加方案</Button>
          <Button variant="primary" disabled={!selected} onClick={() => void run()}><Play size={15}/>
            {inProgress ? '重新结算' : '一键结算'}
          </Button>
          <span className="muted" role="status">{inProgress || complete > 0 ? `已处理 ${complete} / ${selected} 份方案` : ''}</span>
        </div>
        <div className="inline-actions" role="group" aria-label="复制对比表">
          <Button disabled={!rows.length} onClick={() => void copy('markdown')}><Clipboard size={15}/>复制 Markdown</Button>
          <Button disabled={!rows.length} onClick={() => void copy('tsv')}>复制 TSV</Button>
        </div>
      </div>
      {copyStatus && <p className={`notice ${copyStatus.error ? 'error' : 'success'}`} role={copyStatus.error ? 'alert' : 'status'}>{copyStatus.text}</p>}
      {(presetIssue || rotationPresets.issue) && <p className="notice error" role="alert">
        {[presetIssue, rotationPresets.issue].filter(Boolean).join(' / ')}
      </p>}
      {rotationPresets.loading && !rotationPresets.loaded && <p className="hint" role="status">正在读取预设…</p>}
      {rotationPresets.loaded && (!rotationOptions.length || !teamOptions.length) && <p className="hint">
        {size} 人组缺少{!rotationOptions.length && !teamOptions.length ? '轴预设与整队预设' :
          !rotationOptions.length ? '轴预设' : '整队预设'}，可在预设方案中保存或导入。
      </p>}
      {!!rows.length && <CompareTable rows={rows} baseId={group.baseId} baseline={baseline} rotations={rotationOptions}
        teams={teamOptions} opening={opening} onBaseline={baseId => updateGroup(current => ({ ...current, baseId }))}
        onSelect={(id, field, name) => {
          cancelPending()
          updateRow(id, row => ({ ...newScenario(id), rotation: row.rotation, team: row.team, [field]: name,
            selectionChanged: !!row.result || row.selectionChanged }))
        }} onCopy={addRow} onRemove={removeRow}
        onDetails={id => updateRow(id, row => ({ ...row, expanded: !row.expanded }))}
        onOpen={row => void openRotation(row)}/>}
    </Card>
  </div>
}
