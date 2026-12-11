import { Activity, ChevronRight, Download } from 'lucide-react'
import { useId, useState } from 'react'
import { ELEMENTS, STAT_LABELS, formatStat, numberText } from '../../shared/combat/theme'
import type {
  DamageBreakdown, KiboAutoSkillMode, RotationFactorComparison, RotationResult, RotationSummary,
  Stage3Stats, Stats, StepSnapshot, Values,
} from '../../api/types'
import { LegalityStatus, LegalityWarnings } from './RotationLegality'
import { BuffList, EventList, Marks, PoiseMeter, TimeLabel } from './RotationTimeline'
import { Badge, Button, Card, Tabs } from '../../shared/ui'

const TRACKS = {
  normal_dmg: { label: '常规', color: 'var(--blue)' },
  overlimit_dmg: { label: '超限', color: '#c084fc' },
  true_dmg: { label: '真伤', color: 'var(--gold)' },
  kibo_dmg: { label: '奇波', color: '#59d7d4' },
}
const TRACK_KEYS = Object.keys(TRACKS) as (keyof typeof TRACKS)[]
const KIBO_MODES: Record<KiboAutoSkillMode, string> = { AUTO_CD: '自动触发', OFF: '关闭' }
const FACTOR_VIEWS = [{ value: 'enabled', label: '启用因子' }, { value: 'disabled', label: '停用因子' }] as const
const NUMBER = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })
const SIGNED = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const PERCENT = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2 })
const SIGNED_PERCENT = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const flat = (value: number) => numberText.format(value)
const mult = (value: number) => `×${flat(value)}`
const seconds = (value: number | null) => value === null ? '—' : `${NUMBER.format(value)} s`
const dps = (value: number | null) => value === null ? '—' : NUMBER.format(value)

function exportResult(result: RotationResult | RotationFactorComparison) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'enabled' in result ? 'rotation-factors.json' : 'rotation-result.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

function FactorComparison({ result }: { result: RotationFactorComparison }) {
  const baseline = result.disabled.summary.total_damage
  const deltaColor = result.total_damage_delta > 0 ? 'positive' : result.total_damage_delta < 0 ? 'negative' : ''
  const dpsColor = (result.dps_delta ?? 0) > 0 ? 'positive' : (result.dps_delta ?? 0) < 0 ? 'negative' : ''

  return <section>
    <div className="section-head">
      <h3>有无奇波因子对照</h3>
      <span>伤害变化 <strong className={deltaColor}>{SIGNED.format(result.total_damage_delta)}
        {' '}({baseline > 0 ? SIGNED_PERCENT.format(result.total_damage_delta / baseline) : '—'})</strong>
        {' · '}DPS 变化 <strong className={dpsColor}>{result.dps_delta === null ? '—' : SIGNED.format(result.dps_delta)}</strong>
      </span>
    </div>
    <div className="grid gap-3 sm:grid-cols-2">
      {FACTOR_VIEWS.map(({ value, label }) => {
        const summary = result[value].summary
        return <div className="rounded-md border border-line bg-canvas p-3" key={value}>
          <h4 className="mb-2 font-medium text-star">{label}</h4>
          <dl className="workflow-data !mb-0">
            <div><dt>总伤害</dt><dd>{flat(summary.total_damage)}</dd></div>
            <div><dt>DPS</dt><dd>{dps(summary.dps)}</dd></div>
            {TRACK_KEYS.map(key => <div key={key}><dt style={{ color: TRACKS[key].color }}>{TRACKS[key].label}</dt>
              <dd>{flat(summary[key])}</dd></div>)}
          </dl>
        </div>
      })}
    </div>
  </section>
}

export function RotationDamageSummary({ summary, showTotals = true }: { summary: RotationSummary; showTotals?: boolean }) {
  const breaks = summary.break_summary
  const metrics = [
    ['总伤害', flat(summary.total_damage)], ['轴总耗时', seconds(summary.duration_sec)],
    ...(summary.segment_dps ? [] : [['整轴 DPS', dps(summary.dps)]]), ['首次破韧', seconds(breaks.first_break_sec)],
    ['破韧次数', flat(breaks.break_count)],
    ['破韧窗内伤害', `${flat(breaks.break_damage)} (${PERCENT.format(breaks.break_damage_ratio)})`],
  ]
  const shares = TRACK_KEYS.map(key => ({
    ...TRACKS[key], damage: summary[key], ratio: summary.total_damage ? summary[key] / summary.total_damage : 0,
  }))

  return <>
    <section>
      {showTotals && <><h3 className="section-label !mt-0">整轴汇总</h3>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {metrics.map(([label, value]) => <div className="rounded-md border border-line bg-canvas px-3 py-2" key={label}>
          <dt className="text-xs text-muted">{label}</dt><dd className="mt-1 text-base font-semibold">{value}</dd>
        </div>)}
      </dl></>}
      <div className="inline-actions mt-2 text-xs text-muted">
        <span>定稿轴合击步位</span>
        {breaks.combo_insertions.length ? breaks.combo_insertions.map(step => <Badge key={step}>#{step}</Badge>) : <span>—</span>}
      </div>
      {breaks.windows.length > 0 && <div className="inline-actions mt-2 text-xs text-muted">
        <span>破韧时间窗</span>{breaks.windows.map((range, index) => <Badge key={index}><TimeLabel range={range}/></Badge>)}
      </div>}
      {breaks.skipped_combos.length > 0 && <div className="notice warning mt-2">
        <strong>合击跳过</strong>
        <ul>{breaks.skipped_combos.map(combo => <li key={combo.step_index}>
          第 {combo.step_index} 步（原第 {combo.original_step} 步） · {combo.message}
        </li>)}</ul>
      </div>}
    </section>
    <section>
      <h3 className="section-label !mt-0">四轨伤害构成</h3>
      <div className="flex h-2 overflow-hidden rounded-sm bg-line" aria-hidden="true">
        {shares.map(share => <span key={share.label} style={{ width: `${share.ratio * 100}%`, backgroundColor: share.color }}/>)}
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
        {shares.map(share => <div key={share.label}>
          <dt style={{ color: share.color }}>{share.label}</dt>
          <dd>{flat(share.damage)} <span className="text-muted">{PERCENT.format(share.ratio)}</span></dd>
        </div>)}
      </dl>
    </section>
    <section>
      <h3 className="section-label !mt-0">角色与奇波伤害归因</h3>
      <div className="rot-table-scroll"><table className="rot-table">
        <thead><tr><th scope="col">单位</th><th scope="col">伤害</th><th scope="col">整轴占比</th></tr></thead>
        <tbody>{summary.damage_shares.map(share => <tr key={`${share.slot}:${share.kind}`}>
          <th scope="row"><span className="text-muted">{share.slot} 号位 {share.kind === 'hero' ? '角色' : '奇波'}</span> {share.name}</th>
          <td className="rot-number">{flat(share.damage)}</td>
          <td><div className="flex min-w-25 items-center gap-2">
            <progress className="min-w-12 max-w-40" aria-label={`${share.name} 伤害占比`} value={share.ratio}
              style={{ color: share.kind === 'hero' ? 'var(--blue)' : TRACKS.kibo_dmg.color }}/>
            <span className="rot-number">{PERCENT.format(share.ratio)}</span>
          </div></td>
        </tr>)}</tbody>
      </table></div>
    </section>
  </>
}

function SegmentDpsTable({ segments, loop }: {
  segments: NonNullable<RotationSummary['segment_dps']>;
  loop?: NonNullable<RotationResult['legality']>['loop'];
}) {
  const rows = [
    { label: '一次性段', values: segments.opening },
    {
      label: '循环段', values: segments.loop,
      note: loop?.status === 'failed' ? '循环不可行' :
        loop?.status === 'undetermined' && segments.loop ? '第 2–5 轮观察值' : undefined,
    },
    { label: '一次性段 + 一次循环段', values: segments.single_loop },
  ]
  return <section>
    <h3 className="section-label !mt-0">分段 DPS</h3>
    <div className="rot-table-scroll"><table className="rot-table">
      <thead><tr><th scope="col">区间</th><th scope="col" className="rot-number">伤害</th>
        <th scope="col" className="rot-number">耗时</th><th scope="col" className="rot-number">DPS</th></tr></thead>
      <tbody>{rows.map(({ label, values, note }) => <tr key={label}>
        <th scope="row">{label}{note && <small className="rot-cell-meta">{note}</small>}</th>
        <td className="rot-number">{values ? flat(values.damage) : '—'}</td>
        <td className="rot-number">{seconds(values?.duration_sec ?? null)}</td>
        <td className="rot-number"><strong>{dps(values?.dps ?? null)}</strong></td>
      </tr>)}</tbody>
    </table></div>
  </section>
}

const CORE_STATS = [
  'atk', 'def_', 'max_hp', 'mastery', 'break_value', 'cri', 'cri_dmg', 'mastery_cr', 'sp_get_up',
  'break_eff', 'dmg_up', 'dmg_down', 'heal_up', 'def_pen_pct', 'skill_cd_down',
] as const
const LIVE_STATS = [
  ['def_pen_flat', '固定穿防', flat], ['cri_def', '抗暴率', PERCENT.format],
  ['cri_dmg_down', '受暴伤减免', PERCENT.format], ['suffer_heal_up', '受治疗加成', PERCENT.format],
  ['restraint_bonus', '克制伤害加成', PERCENT.format], ['be_restraint_bonus', '受击克制伤害加成', PERCENT.format],
  ['break_dmg_up', '基础破韧易伤', PERCENT.format], ['break_direct_dmg_up', '非超限破韧易伤', PERCENT.format],
  ['poise_taken_mult', '受削韧倍率', mult], ['shield_strength', '护盾强效', PERCENT.format],
  ['lifesteal', '吸血', PERCENT.format], ['reflect', '反伤', PERCENT.format],
] as const

function StageStatsTable({ live, earlier = [] }: { live: Stage3Stats; earlier?: Stats[] }) {
  const stages = [...earlier, live]
  const blanks = earlier.map(() => '—')
  const stageTitle = earlier.length ? ['一阶', '二阶', '三阶'] : ['三阶']
  const rows = CORE_STATS.map((stat, index) => [STAT_LABELS[stat], ...stages.map(stage => formatStat(stage[stat], index >= 5))])
  for (const [stat, label, format] of LIVE_STATS) rows.push([label, ...blanks, format(live[stat])])
  for (const [field, suffix] of [['elem_dmg_up', '伤增幅'], ['elem_dmg_down', '抗性'], ['other', '']] as const) {
    const ids = new Set(stages.flatMap(stage => Object.keys(stage[field])))
    for (const id of ids) {
      const named = STAT_LABELS[`other:${id}`]
      const label = field === 'other' ? named ?? `属性 #${id}` : `${ELEMENTS[Number(id)]}${suffix}`
      rows.push([label, ...stages.map(stage => formatStat(stage[field][id] ?? 0, field !== 'other' || !!named))])
    }
  }
  for (const [id, value] of Object.entries(live.elem_poise_taken_mult)) {
    rows.push([`${ELEMENTS[Number(id)]}受削韧倍率`, ...blanks, mult(value)])
  }
  return <div className="rot-table-scroll"><table className="stats-table compact">
    <thead><tr><th scope="col">属性</th>{stageTitle.map(title => <th scope="col" key={title}>{title}</th>)}</tr></thead>
    <tbody>{rows.map(([label, ...values]) => <tr key={label}>
      <th scope="row">{label}</th>{values.map((value, index) => <td key={index}>{value}</td>)}
    </tr>)}</tbody>
  </table></div>
}

function ValueList({ values, format = flat }: { values: Values; format?: (value: number) => string }) {
  const entries = Object.entries(values)
  return entries.length ? <dl className="workflow-data !mb-0">
    {entries.map(([name, value]) => <div key={name}><dt>{STAT_LABELS[name] ?? name}</dt><dd>{format(value)}</dd></div>)}
  </dl> : <p className="hint">—</p>
}

function BreakdownTable({ hits }: { hits: DamageBreakdown[] }) {
  if (!hits.length) return <p className="hint">本步无伤害段。</p>
  return <div className="rot-table-scroll"><table className="rot-table">
    <thead><tr>{['段 / 轨道', '标签', '基础伤害', '冲突', '防御', '属伤', '通伤', '精通 / 超限强度', '部位',
      '暴击', '等级压制', '克制', '中段伤害', '特殊', '破韧易伤', '最终浮点', '舍入伤害'].map(label =>
      <th scope="col" key={label}>{label}</th>)}</tr></thead>
    <tbody>{hits.map((hit, index) => {
      const track = TRACKS[`${hit.track}_dmg`]
      return <tr key={index}>
        <th scope="row">{index + 1} <Badge color={track.color}>{track.label}</Badge></th>
        <td>{hit.tags.join(' / ') || '—'}</td><td>{flat(hit.base_damage)}</td><td>{mult(hit.conflict_mult)}</td>
        <td>{mult(hit.def_mult)}<small className="block text-muted">有效防御 {flat(hit.effective_def)} / K {flat(hit.k_lv)}</small></td>
        <td>{mult(hit.elem_mult)}</td><td>{mult(hit.general_mult)}</td><td>{mult(hit.mastery_mult)}</td><td>{mult(hit.part_mult)}</td>
        <td>{mult(hit.crit_mult)}{hit.is_crit !== null && ` ${hit.is_crit ? '暴击' : '未暴击'}`}
          <small className="block text-muted">暴率 {PERCENT.format(hit.eff_crit_rate)} / 暴伤 {mult(hit.eff_crit_dmg)}</small></td>
        <td>{mult(hit.level_pressure)}</td>
        <td>{mult(hit.restraint_mult)}<small className="block text-muted">原始 {PERCENT.format(hit.restraint_raw)}</small></td>
        <td>{flat(hit.mid_floored)}</td><td>{mult(hit.special_mult)}</td>
        <td>{mult(hit.break_base_mult)} · {mult(hit.break_direct_mult)}<small className="block text-muted">基础 × 非超限</small></td>
        <td>{flat(hit.raw_float)}</td><td><strong>{flat(hit.damage)}</strong></td>
      </tr>
    })}</tbody>
  </table></div>
}

function StepDetail({ step }: { step: StepSnapshot }) {
  const { active_hero_state: hero, kibo_state: kibo, enemy_state: enemy } = step
  return <div className="grid gap-3">
    <section className="min-w-0 rounded-md border border-line bg-canvas p-3">
      <div className="section-head"><h3>前台角色 · {step.active_slot} 号位 {hero.name}</h3></div>
      <div className="grid min-w-0 items-start gap-3 lg:grid-cols-2">
        <div className="min-w-0">
          <StageStatsTable live={hero.stage3_live} earlier={[hero.stage1_base, hero.stage2_panel]}/>
          <details className="fold">
            <summary>一阶绿字与贡献来源</summary>
            <ValueList values={hero.stage1_base.display_green_flat}/>
            {hero.stage1_base.display_green_contributions.map((item, index) => <div className="audit-row" key={index}>
              <span>{item.source}{item.tags.length > 0 && ` · ${item.tags.join(' / ')}`}</span>
              <span>#{item.attr_id} {flat(item.value)}</span>
            </div>)}
          </details>
        </div>
        <div className="grid min-w-0 gap-3 sm:grid-cols-2">
          <div><h4 className="font-medium">遗留 Buff</h4><BuffList buffs={hero.carried_buffs}/></div>
          <div><h4 className="font-medium">本步触发 Buff</h4><BuffList buffs={hero.triggered_buffs}/></div>
          <div className="sm:col-span-2"><h4 className="font-medium">角色内部状态</h4><ValueList values={hero.states}/></div>
        </div>
      </div>
    </section>
    <div className="grid min-w-0 gap-3 md:grid-cols-2">
      <section className="min-w-0 rounded-md border border-line bg-canvas p-3">
        <div className="section-head"><h3>伴战奇波{kibo && ` · ${kibo.active_kibo}`}</h3></div>
        {kibo ? <>
          <dl className="workflow-data">
            <div><dt>伴战模式</dt><dd>{KIBO_MODES[kibo.auto_skill_mode]}</dd></div>
            <div><dt>待落地并行段</dt><dd>{kibo.pending_parallel_hits}</dd></div>
            <div><dt>三阶攻击 / 破韧值</dt><dd>{flat(kibo.stage3_live.atk)} / {flat(kibo.stage3_live.break_value)}</dd></div>
            <div><dt>暴击率 / 暴击伤害</dt><dd>{PERCENT.format(kibo.stage3_live.cri)} / {PERCENT.format(kibo.stage3_live.cri_dmg)}</dd></div>
            <div><dt>超限强度</dt><dd>{flat(kibo.stage3_live.mastery)}</dd></div>
          </dl>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><h4 className="font-medium">小技能剩余 CD</h4><ValueList values={kibo.auto_skill_cds} format={seconds}/></div>
            <div><h4 className="font-medium">常驻层数</h4><ValueList values={kibo.passive_stacks}/></div>
          </div>
          <h4 className="mt-3 font-medium">生效因子与技能</h4>
          <div className="inline-actions mt-1">
            {kibo.active_factors_and_skills.length ? kibo.active_factors_and_skills.map((name, index) =>
              <Badge key={index}>{name}</Badge>) : <span className="muted">—</span>}
          </div>
          <details className="fold"><summary>三阶实战属性</summary><StageStatsTable live={kibo.stage3_live}/></details>
        </> : <p className="hint">本步无在场奇波。</p>}
      </section>
      <section className="min-w-0 rounded-md border border-line bg-canvas p-3">
        <div className="section-head"><h3>敌方状态 · {enemy.name}</h3></div>
        <PoiseMeter poise={enemy.poise}/>
        <dl className="workflow-data">
          <div><dt>累计承伤</dt><dd>{flat(enemy.hp_damage_taken_total)}</dd></div>
          <div><dt>有效防御</dt><dd>{flat(enemy.effective_def)}</dd></div>
          <div><dt>破韧次数 / 剩余</dt><dd>{enemy.poise.break_count} / {seconds(enemy.poise.break_rem_sec)}</dd></div>
          <div><dt>乘胜追击</dt><dd>{enemy.pursuit_stacks} 层</dd></div>
          <div><dt>冻结剩余</dt><dd>{seconds(enemy.freeze_remaining_sec)}</dd></div>
          <div><dt>灼烧待跳数</dt><dd>{enemy.pending_burn_ticks}</dd></div>
        </dl>
        <h4 className="font-medium">当前 Debuff</h4><BuffList buffs={enemy.active_debuffs}/>
      </section>
    </div>
    <section className="min-w-0 rounded-md border border-line bg-canvas p-3">
      <div className="section-head"><h3>并行事件与机制日志</h3></div>
      <EventList events={step.parallel_events_settled} log={step.events_log}/>
      <h4 className="section-label">逐段伤害乘区</h4>
      <BreakdownTable hits={step.step_settlement.breakdown}/>
    </section>
  </div>
}

function StepTable({ steps }: { steps: StepSnapshot[] }) {
  const [openStep, setOpenStep] = useState<number | null>(null)
  const detailId = useId()
  return <section>
    <div className="section-head"><h3>逐步骤伤害与快照</h3><span>共 {steps.length} 步</span></div>
    <div className="rot-table-scroll [container-type:inline-size]"><table className="rot-table">
      <thead><tr><th scope="col">步序</th><th scope="col">时间窗</th><th scope="col">前台 / 动作</th>
        {TRACK_KEYS.map(key => <th scope="col" className="rot-number" key={key}>{TRACKS[key].label}</th>)}
        <th scope="col" className="rot-number">本步合计</th><th scope="col" className="rot-number">削韧</th>
        <th scope="col">剩余架势</th><th scope="col">印记变化</th></tr></thead>
      {steps.map((step, index) => {
        const previous = steps[index - 1]
        const inserted = step.action === 'f' && previous?.original_step === step.original_step
        const expanded = openStep === step.step_index
        const settlement = step.step_settlement
        return <tbody key={step.step_index}>
          <tr className="rotation-step-row" data-expanded={expanded} onClick={() => setOpenStep(expanded ? null : step.step_index)}>
            <th scope="row"><button type="button" className="inline-flex items-center gap-1 text-star" aria-expanded={expanded}
              aria-controls={expanded ? detailId : undefined} aria-label={`第 ${step.step_index} 步快照`}>
              <ChevronRight size={14} className={expanded ? 'rotate-90' : undefined}/>#{step.step_index}
            </button></th>
            <td><TimeLabel range={step.time_range}/><small className="block text-muted">{step.duration_reason}</small></td>
            <td><span>{step.active_slot} 号位 {step.active_hero_state.name} · <code>{step.action}</code></span>
              <small className="block text-muted">原步 #{step.original_step} · 普攻段 {step.combo_step_after}{inserted && ' · 后插 f'}</small></td>
            {TRACK_KEYS.map(key => <td className="rot-number" key={key}>{flat(settlement[key])}</td>)}
            <td className="rot-number"><strong>{flat(settlement.step_total_dmg)}</strong></td>
            <td className="rot-number">{flat(settlement.poise_damage)}</td>
            <td>{step.enemy_state.poise.max ? `${NUMBER.format(step.enemy_state.poise.pct)}%` : '无架势'}</td>
            <td><Marks marks={step.team_marks_after} previous={previous?.team_marks_after ?? {}}/></td>
          </tr>
          {expanded && <tr><td id={detailId} className="rotation-step-detail" colSpan={11}>
            <div className="sticky left-0 w-[calc(100cqi-1rem)] max-w-full"><StepDetail step={step}/></div>
          </td></tr>}
        </tbody>
      })}
    </table></div>
  </section>
}

export function RotationPass2Panel({ result, stale }: { result: RotationResult | RotationFactorComparison; stale: boolean }) {
  const [variant, setVariant] = useState<'enabled' | 'disabled'>('enabled')
  const compare = 'enabled' in result
  const current = compare ? result[variant] : result
  return <Card title="Pass 2 · 伤害结算结果" icon={<Activity size={19}/>} action={<div className="inline-actions justify-end">
    <Badge color={stale ? 'var(--warn)' : 'var(--success)'}>{stale ? '配置已变更，需重新运行' : '最新'}</Badge>
    <Button onClick={() => exportResult(result)}><Download size={15}/>导出结算 JSON</Button>
  </div>}>
    <div className="grid min-w-0 gap-4">
      {compare && <>
        <FactorComparison result={result}/>
        <div className="inline-actions"><span className="muted">查看结算明细</span>
          <Tabs options={[...FACTOR_VIEWS]} value={variant} onChange={setVariant} label="奇波因子结算明细"/>
        </div>
      </>}
      <div className="rounded-md border border-line bg-canvas px-3 py-2">
        <span className="mr-2 text-xs text-muted">定稿轴</span><code className="wrap-anywhere">{current.expanded_script}</code>
      </div>
      {current.warnings.length > 0 && <div className="notice warning" role="status">
        <ul className="list-disc pl-4">{current.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
      </div>}
      {current.legality && <>
        <LegalityStatus legality={current.legality}/>
        {current.legality.warnings.length > 0 && <details className="fold">
          <summary>施放告警（{current.legality.warnings.length} 条）</summary>
          <LegalityWarnings warnings={current.legality.warnings} showStep/>
        </details>}
      </>}
      {current.summary.segment_dps && <SegmentDpsTable segments={current.summary.segment_dps} loop={current.legality?.loop}/>}
      <RotationDamageSummary summary={current.summary}/>
      <StepTable key={compare ? variant : 'single'} steps={current.steps}/>
    </div>
  </Card>
}
