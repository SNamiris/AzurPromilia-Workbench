import { Clipboard, Download, FileText, Save, Trash2, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, messageOf } from '../../api/client'
import { useTeam } from '../team/teamStore'
import type { Preset, PresetSummaryBase, PresetKind, SlotCount } from '../../api/types'
import { SLOT_COUNTS } from '../rotation/rotationConfig'
import { Badge, Button, Modal, Tabs } from '../../shared/ui'

const tabs: { value: PresetKind; label: string }[] = [
  { value: 'teams', label: '整队预设' }, { value: 'heroes', label: '角色预设' },
  { value: 'kibos', label: '奇波预设' }, { value: 'globals', label: '全局预设' },
  { value: 'rotations', label: '轴预设' },
]
const emptyDraft = { name: '', yaml: '', selected: '', notice: '', error: '' }
type PresetRow = PresetSummaryBase & { summary?: string; slot_count?: SlotCount }
type WriteMode = 'save' | 'import'
type OverwriteTarget = { name: string; mode: WriteMode }
type Library = {
  items: PresetRow[]; issue: string; loading?: boolean; refresh: () => Promise<void>;
  read: (name: string, load: boolean) => Promise<Preset<unknown>>;
  save?: (name: string, createOnly: boolean) => Promise<Preset<unknown>>;
  importYaml: (name: string, yaml_text: string, createOnly: boolean) => Promise<Preset<unknown>>;
  remove: (name: string) => Promise<void>;
  loadLabel: string; saveLabel: string; currentLabel: string; placeholder: string;
}

function presetReader<T>(get: (name: string) => Promise<Preset<T>>, apply: (config: T) => void) {
  return async (name: string, load: boolean) => {
    const preset = await get(name)
    if (load) apply(preset.config)
    return preset
  }
}

export function PresetDrawer() {
  const team = useTeam()
  const open = team.presetTab !== null
  const tab = team.presetTab ?? 'teams'
  const [drafts, setDrafts] = useState({
    teams: emptyDraft, heroes: emptyDraft, kibos: emptyDraft, globals: emptyDraft, rotations: emptyDraft,
  })
  const [rotationFilter, setRotationFilter] = useState('all')
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState('')
  const [overwriteTarget, setOverwriteTarget] = useState<OverwriteTarget | null>(null)
  const errorRef = useRef<HTMLParagraphElement>(null)
  const yamlRef = useRef<HTMLTextAreaElement>(null)
  const nameRef = useRef<HTMLInputElement>(null)
  const { name, yaml, selected, notice, error } = drafts[tab]
  const config = team.config
  const slot = config?.slots[team.active]
  const kibo = slot?.kibo
  const slotCount = config?.slots.length as SlotCount | undefined
  const rotationMismatch = team.rotation.slot_count !== null && team.rotation.slot_count !== slotCount

  const libraries: Record<PresetKind, Library> = {
    teams: {
      items: team.presets.map(preset => ({
        ...preset, summary: 'heroes' in preset ? preset.heroes.join(' / ') : undefined,
      })),
      issue: team.presetIssue, refresh: team.refreshPresets,
      read: presetReader(name => api.preset('teams', name), team.setConfig),
      save: config ? (name, createOnly) => api.savePreset('teams', name, { config }, createOnly) : undefined,
      importYaml: async (name, yaml_text, createOnly) => {
        const preset = await api.savePreset('teams', name, { yaml_text }, createOnly)
        team.setConfig(preset.config)
        return preset
      },
      remove: name => api.deletePreset('teams', name),
      loadLabel: '加载', saveLabel: '保存当前编队', currentLabel: '当前编队配置', placeholder: '例如：迅狼-超限配装',
    },
    heroes: {
      items: team.heroPresets.map(preset => 'error' in preset ? preset : ({
        ...preset, summary: [preset.hero_name, `Lv ${preset.level}`, `定弦 ${preset.grade} 阶`,
          `${preset.equip_count} 件装备`, preset.soulessence_name].filter(Boolean).join(' · '),
      })),
      issue: team.heroPresetIssue, loading: team.heroPresetsLoading, refresh: team.refreshHeroPresets,
      read: presetReader(name => api.preset('heroes', name), team.applyHeroPreset),
      save: slot ? (name, createOnly) => api.savePreset('heroes', name, {
        config: { hero: slot.hero, equips: slot.equips, soulessence: slot.soulessence },
      }, createOnly) : undefined,
      importYaml: (name, yaml_text, createOnly) => api.savePreset('heroes', name, { yaml_text }, createOnly),
      remove: name => api.deletePreset('heroes', name),
      loadLabel: '加载到当前槽位', saveLabel: '保存当前角色', currentLabel: `当前 ${team.active + 1} 号位角色配置`, placeholder: '例如：寒悠悠-超限配装',
    },
    kibos: {
      items: team.kiboPresets.map(preset => 'error' in preset ? preset : ({
        ...preset, summary: [preset.pet_name, `Lv ${preset.level}`, `源脉 ${preset.starsoul_stage} 阶`,
          `牵绊 Lv ${preset.favorability}`, `${preset.factor_count} 个因子`,
          `${preset.crown_aptitude.label}（${preset.crown_aptitude.score} 分）`].join(' · '),
      })),
      issue: team.kiboPresetIssue, loading: team.kiboPresetsLoading, refresh: team.refreshKiboPresets,
      read: presetReader(name => api.preset('kibos', name), kibo => team.setSlot(team.active, slot => ({ ...slot, kibo }))),
      save: kibo ? (name, createOnly) => api.savePreset('kibos', name, { config: kibo }, createOnly) : undefined,
      importYaml: (name, yaml_text, createOnly) => api.savePreset('kibos', name, { yaml_text }, createOnly),
      remove: name => api.deletePreset('kibos', name),
      loadLabel: '挂载到当前槽位', saveLabel: '保存当前奇波', currentLabel: `当前 ${team.active + 1} 号位奇波配置`, placeholder: '例如：迅狼-大力士',
    },
    globals: {
      items: team.globalPresets.items.map(preset => 'error' in preset ? preset : ({
        ...preset, summary: [preset.enabled ? '开启' : '已暂停', `图腾 ${preset.totem_count}`,
          preset.iconography_summary.mode === 'direct_totals'
            ? `图鉴直填 ${preset.iconography_summary.element_total_count} 元素 · 物种覆盖 ${preset.iconography_summary.pet_override_count} 项`
            : `图鉴默认 Lv ${preset.iconography_summary.default_level} · 元素 ${preset.iconography_summary.element_count} 项 · 物种覆盖 ${preset.iconography_summary.pet_override_count} 项`,
          `深渊 ${preset.abyss_count} · 自定义 ${preset.custom_count}`].join(' / '),
      })),
      issue: team.globalPresets.issue, loading: team.globalPresets.loading, refresh: team.globalPresets.refresh,
      read: presetReader(name => api.preset('globals', name), bonuses => team.setGlobalBonuses(() => bonuses)),
      save: config ? (name, createOnly) => api.savePreset('globals', name, { config: config.global_bonuses }, createOnly) : undefined,
      importYaml: (name, yaml_text, createOnly) => api.savePreset('globals', name, { yaml_text }, createOnly),
      remove: name => api.deletePreset('globals', name),
      loadLabel: '应用全局增益', saveLabel: '保存当前全局增益', currentLabel: '当前全局增益配置', placeholder: '例如：图腾全满-深渊',
    },
    rotations: {
      items: team.rotationPresets.items.map(preset => 'error' in preset ? preset : ({
        ...preset, summary: [
          `${preset.enemy_name} Lv ${preset.enemy_level}`, `${preset.step_count} 步`, `${preset.combo_count} 个合击位`, preset.script_preview,
        ].join(' · '),
      })),
      issue: team.rotationPresets.issue, loading: team.rotationPresets.loading, refresh: team.rotationPresets.refresh,
      read: presetReader(name => api.preset('rotations', name), team.applyRotationPreset),
      save: slotCount && !rotationMismatch ? (name, createOnly) => api.savePreset('rotations', name, {
        config: { ...team.rotation, slot_count: slotCount },
      }, createOnly) : undefined,
      importYaml: (name, yaml_text, createOnly) => api.savePreset('rotations', name, { yaml_text }, createOnly),
      remove: name => api.deletePreset('rotations', name),
      loadLabel: '载入轴', saveLabel: '保存当前轴', currentLabel: `当前 ${slotCount} 人轴`, placeholder: '例如：夏儿-首轮破韧轴',
    },
  }
  const library = libraries[tab]

  useEffect(() => {
    if (open && error) errorRef.current?.focus()
  }, [open, tab, error])

  useEffect(() => {
    if (!open || team.presetFocus !== 'save') return
    const frame = window.requestAnimationFrame(() => nameRef.current?.focus())
    return () => window.cancelAnimationFrame(frame)
  }, [open, team.presetFocus])

  function updateDraft(update: Partial<typeof emptyDraft>) {
    setDrafts(current => ({ ...current, [tab]: { ...current[tab], ...update } }))
  }

  function close() {
    setConfirm('')
    setOverwriteTarget(null)
    team.closePresets()
  }

  async function perform(action: () => Promise<void>) {
    updateDraft({ error: '', notice: '' })
    setBusy(true)
    try {
      await action()
    } catch (error) {
      updateDraft({ error: messageOf(error) })
    } finally {
      setBusy(false)
    }
  }

  function read(name: string, load: boolean) {
    void perform(async () => {
      const preset = await library.read(name, load)
      updateDraft({ selected: preset.name, yaml: preset.yaml_text })
      if (load) close()
      else yamlRef.current?.focus()
    })
  }

  async function writePreset(target: string, mode: WriteMode, overwrite = false) {
    const preset = mode === 'import'
      ? await library.importYaml(target, yaml, !overwrite)
      : await library.save?.(target, !overwrite)
    if (!preset) return
    team.markPresetChanged(tab, preset.name)
    const action = overwrite ? '覆盖' : mode === 'import' && tab === 'teams' ? '导入并加载' : '保存'
    updateDraft({ yaml: preset.yaml_text, selected: preset.name, notice: `已${action}「${preset.name}」` })
    await library.refresh()
  }

  function askOverwrite(name: string, mode: WriteMode) {
    setConfirm('')
    setOverwriteTarget({ name, mode })
  }

  function persist(mode: WriteMode) {
    if (busy || (mode === 'save' && !library.save)) return
    const target = name.trim()
    if (!target) { updateDraft({ error: '请输入预设名称', notice: '' }); return }
    if (!/^[A-Za-z0-9_\-\u4e00-\u9fa5]{1,64}$/.test(target)) {
      updateDraft({ error: '预设名称须为 1～64 位的中英文、数字、下划线或连字符', notice: '' })
      return
    }
    void perform(async () => {
      const items = await api.presets(tab)
      const existing = items.find(preset => preset.name.toLowerCase() === target.toLowerCase())
      if (existing?.protected) throw new Error(`「${existing.name}」是只读内置预设，请使用其他名称`)
      if (existing) {
        askOverwrite(existing.name, mode)
        return
      }
      await writePreset(target, mode)
    })
  }

  function overwrite() {
    if (!overwriteTarget || busy) return
    void perform(async () => {
      try {
        await writePreset(overwriteTarget.name, overwriteTarget.mode, true)
      } finally {
        setOverwriteTarget(null)
      }
    })
  }

  function remove(name: string) {
    void perform(async () => {
      await library.remove(name)
      team.markPresetChanged(tab, name)
      if (name === selected) updateDraft({ selected: '', yaml: '' })
      setConfirm('')
      updateDraft({ notice: `已删除「${name}」` })
      await library.refresh()
    })
  }

  const groups = tab === 'rotations' ? [
    ...SLOT_COUNTS.filter(size => rotationFilter === 'all' || rotationFilter === String(size))
      .map(size => ({ label: `${size} 人轴`, items: library.items.filter(preset => preset.slot_count === size) })),
    ...(rotationFilter === 'all' ? [{ label: '待修正的轴预设', items: library.items.filter(preset => !!preset.error) }] : []),
  ] : [{ label: '', items: library.items }]

  return <>
    <Modal open={open} title="预设方案" onClose={() => { if (!busy && !overwriteTarget) close() }} drawer>
      <div className="preset-library-tabs">
        <Tabs label="预设类型" options={tabs} value={tab} disabled={busy} onChange={next => {
          setConfirm('')
          setOverwriteTarget(null)
          team.openPresets(next)
        }}/>
        {(tab === 'heroes' || tab === 'kibos') && <span className="muted">当前 {team.active + 1} 号位</span>}
        {tab === 'rotations' && <span className="muted">当前 {slotCount} 人编队</span>}
      </div>
      {error && <p className="notice error" tabIndex={-1} ref={errorRef} role="alert">{error}</p>}
      {notice && <p className="notice success" role="status">{notice}</p>}
      <div className="drawer-section">
        <h3>已保存预设</h3>
        {tab === 'rotations' && <Tabs label="筛选轴人数" value={rotationFilter} onChange={setRotationFilter} options={[
          { value: 'all', label: '全部' }, ...SLOT_COUNTS.map(size => ({ value: String(size), label: `${size} 人` })),
        ]}/>}
        {library.issue && <p className="notice warning">{library.issue}{' '}
          <Button disabled={busy || library.loading} onClick={() => void library.refresh()}>重试</Button></p>}
        {library.loading && <p className="muted" role="status">正在读取预设…</p>}
        {!library.loading && !library.issue && groups.every(group => !group.items.length) && <p className="muted">暂无预设。</p>}
        {groups.filter(group => group.items.length).map(group => <div key={group.label}>
          {group.label && <h4 className="section-label">{group.label}</h4>}
          {group.items.map(preset => <div className="preset-row" key={preset.name}>
          <div className="min-w-0"><strong>{preset.name}</strong>
            <Badge>{preset.source === 'builtin' ? '内置' : '用户'}</Badge>
            {preset.conflict && <Badge color="var(--warn)">同名用户预设冲突</Badge>}
            <small>{preset.error || [preset.summary, new Date(preset.updated_at).toLocaleString('zh-CN')].filter(Boolean).join(' · ')}</small>
          </div>
          {confirm === preset.name ? <div className="inline-actions">
            <Button variant="danger" disabled={busy} onClick={() => remove(preset.name)}>确认删除</Button>
            <Button disabled={busy} onClick={() => setConfirm('')}>取消</Button>
          </div> : <div className="inline-actions">
            <Button disabled={busy || (tab !== 'kibos' && !!preset.error)} className="icon-button" aria-label={`预览 ${preset.name}`}
              title="预览 YAML" onClick={() => read(preset.name, false)}><FileText size={15}/></Button>
            <Button disabled={busy || !!preset.error} aria-label={`${library.loadLabel} ${preset.name}`}
              onClick={() => read(preset.name, true)}><Download size={15}/>{library.loadLabel}</Button>
            {!preset.protected && <Button disabled={busy || !library.save}
              aria-label={`覆盖预设 ${preset.name}`}
              title={library.save ? `以${library.currentLabel}覆盖「${preset.name}」` : '当前槽位无可保存的数据'}
              onClick={() => askOverwrite(preset.name, 'save')}><Save size={15}/>覆盖</Button>}
            {!preset.protected && <Button disabled={busy} variant="quiet" className="icon-button"
              aria-label={`删除 ${preset.name}`} title="删除预设"
              onClick={() => { setOverwriteTarget(null); setConfirm(preset.name) }}><Trash2 size={15}/></Button>}
          </div>}
          </div>)}
        </div>)}
      </div>
      <div className="drawer-section">
        <h3>保存与导入</h3>
        <label className="field"><span>预设名称</span><input ref={nameRef} value={name} onChange={event => updateDraft({ name: event.target.value })}
          disabled={busy} maxLength={64} placeholder={library.placeholder}/></label>
        <div className="inline-actions">
          <Button variant="primary" disabled={busy || !library.save} onClick={() => persist('save')}><Save size={16}/>{library.saveLabel}</Button>
          {tab === 'kibos' && !kibo && <small className="muted">当前槽位未挂载奇波</small>}
          {tab === 'rotations' && rotationMismatch && <small className="muted">当前轴与编队人数不符</small>}
        </div>
        <label className="field"><span>{selected ? `${selected}.yaml` : 'YAML 文本'}</span>
          <textarea ref={yamlRef} className="yaml-editor" spellCheck={false} value={yaml} readOnly={busy}
            onChange={event => updateDraft({ yaml: event.target.value, selected: '' })}
            placeholder="粘贴 YAML 配置以导入" rows={12}/></label>
        <div className="inline-actions">
          <Button disabled={busy || !yaml.trim()} onClick={() => persist('import')}><Upload size={16}/>导入并保存</Button>
          <Button disabled={busy || !yaml} onClick={() => void perform(async () => {
            await navigator.clipboard.writeText(yaml)
            updateDraft({ notice: '已复制 YAML' })
          })}><Clipboard size={16}/>复制 YAML</Button>
        </div>
      </div>
    </Modal>
    <Modal open={!!overwriteTarget} title="确认覆盖预设" className="confirm-modal"
      onClose={() => { if (!busy) setOverwriteTarget(null) }}>
      <p className="confirm-message">
        确定使用<strong>{overwriteTarget?.mode === 'import' ? '编辑框中的 YAML' : library.currentLabel}</strong>
        覆盖预设「<strong>{overwriteTarget?.name}</strong>」吗？原有预设内容将被替换。
      </p>
      <div className="inline-actions confirm-actions">
        <Button disabled={busy} onClick={() => setOverwriteTarget(null)}>取消</Button>
        <Button variant="primary" disabled={busy || (overwriteTarget?.mode === 'save' && !library.save)}
          onClick={overwrite}><Save size={15}/>确认覆盖</Button>
      </div>
    </Modal>
  </>
}
