import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, messageOf } from '../../api/client'
import { DEFAULT_ROTATION } from '../rotation/rotationConfig'
import { findHero, newGlobalBonuses, newSlot } from './defaults'
import type { Catalog, Comparison, Evaluation, GlobalBonusConfig, HeroPresetConfig, PartySlot, PresetKind, PresetSummaries, PresetSummary, RotationConfig, TeamConfig } from '../../api/types'

type PanelResult = { config: TeamConfig; compare: boolean; snapshot: Evaluation; comparison: Comparison | null }
export type ComparePresetKind = 'teams' | 'rotations'
export const presetKey = (kind: ComparePresetKind, name: string) => `${kind}/${name.toLowerCase()}`

function usePresetList<K extends PresetKind>(kind: K, active: boolean) {
  const [items, setItems] = useState<PresetSummaries[K][]>([])
  const [issue, setIssue] = useState('')
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const refresh = useCallback(async () => {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    const { signal } = controller
    setLoading(true)
    try {
      const items = await api.presets(kind, signal)
      if (!signal.aborted) {
        setItems(items)
        setLoaded(true)
        setIssue('')
      }
    } catch (error) {
      if (!signal.aborted) setIssue(messageOf(error))
    } finally {
      if (!signal.aborted) setLoading(false)
    }
  }, [kind])

  useEffect(() => {
    if (active) void refresh()
  }, [active, refresh])
  useEffect(() => () => pending.current?.abort(), [])
  return { items, issue, loading, loaded, refresh }
}

function useTeamState() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [config, setConfig] = useState<TeamConfig | null>(null)
  const [presets, setPresets] = useState<PresetSummary[]>([])
  const [presetIssue, setPresetIssue] = useState('')
  const [presetTab, setPresetTab] = useState<PresetKind | null>(null)
  const [presetFocus, setPresetFocus] = useState<'save' | null>(null)
  const [rotation, setRotation] = useState(DEFAULT_ROTATION)
  const [presetVersions, setPresetVersions] = useState<Record<string, number>>({})
  const { items: heroPresets, issue: heroPresetIssue, loading: heroPresetsLoading, refresh: refreshHeroPresets } =
    usePresetList('heroes', presetTab === 'heroes')
  const { items: kiboPresets, issue: kiboPresetIssue, loading: kiboPresetsLoading, refresh: refreshKiboPresets } =
    usePresetList('kibos', presetTab === 'kibos')
  const globalPresets = usePresetList('globals', presetTab === 'globals')
  const rotationPresets = usePresetList('rotations', presetTab === 'rotations')
  const [active, setActive] = useState(0)
  const [compare, setCompare] = useState(false)
  const [bootError, setBootError] = useState('')
  const [bootAttempt, setBootAttempt] = useState(0)
  const [panelError, setPanelError] = useState<{ config: TeamConfig; compare: boolean; message: string } | null>(null)
  const [result, setResult] = useState<PanelResult | null>(null)
  const sequence = useRef(0)
  const teamPresetPending = useRef<AbortController | null>(null)
  useEffect(() => () => teamPresetPending.current?.abort(), [])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function load() {
      try {
        const [data, list] = await Promise.all([
          api.catalog(signal),
          api.presets('teams', signal).catch(error => {
            if (!signal.aborted) setPresetIssue(messageOf(error))
            return []
          }),
        ])
        if (signal.aborted) return
        let initial: TeamConfig = {
          slots: [newSlot(data.heroes[0])], global_bonuses: newGlobalBonuses(), enable_factors: null,
        }
        if (list.some(preset => preset.name === 'swift_wolf_bond_case')) {
          try {
            initial = (await api.preset('teams', 'swift_wolf_bond_case', signal)).config
          } catch (error) {
            if (!signal.aborted) setPresetIssue(messageOf(error))
          }
        }
        if (signal.aborted) return
        setCatalog(data)
        setPresets(list)
        setConfig(initial)
      } catch (error) {
        if (!signal.aborted) setBootError(messageOf(error))
      }
    }
    void load()
    return () => controller.abort()
  }, [bootAttempt])

  useEffect(() => {
    if (!config) return
    const id = ++sequence.current
    const controller = new AbortController()
    const { signal } = controller
    const timer = window.setTimeout(async () => {
      try {
        let snapshot: Evaluation
        let comparison: Comparison | null = null
        if (compare) {
          comparison = await api.compare(config, signal)
          const individuallyDisabled = config.enable_factors == null && config.slots.some(slot => slot.kibo?.enable_factors === false)
          snapshot = individuallyDisabled ? await api.evaluate(config, signal) : {
            ...(config.enable_factors === false ? comparison.disabled : comparison.enabled),
            slot_extras: comparison.slot_extras,
          }
        } else {
          snapshot = await api.evaluate(config, signal)
        }
        if (!signal.aborted && sequence.current === id) {
          setPanelError(null)
          setResult({ config, compare, snapshot, comparison })
        }
      } catch (error) {
        if (!signal.aborted && sequence.current === id) setPanelError({ config, compare, message: messageOf(error) })
      }
    }, 120)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [config, compare])

  const error = panelError?.config === config && panelError?.compare === compare ? panelError.message : ''
  const stale = result?.config !== config || result?.compare !== compare
  const busy = !!config && stale && !error

  function setSlot(index: number, update: (slot: PartySlot) => PartySlot) {
    setConfig(current => current && ({
      ...current, slots: current.slots.map((slot, i) => i === index ? update(slot) : slot),
    }))
  }

  function replaceConfig(next: TeamConfig) {
    setActive(0)
    setConfig(next)
  }

  function setGlobalBonuses(update: (config: GlobalBonusConfig) => GlobalBonusConfig) {
    setConfig(current => current && ({ ...current, global_bonuses: update(current.global_bonuses) }))
  }

  function applyHeroPreset(next: HeroPresetConfig) {
    if (!catalog || !config) return
    const hero = findHero(catalog, next.hero.hero_id)
    if (!hero) throw new Error('当前预设的角色缺少目录记录')
    const duplicate = config.slots.findIndex((slot, index) =>
      index !== active && findHero(catalog, slot.hero.hero_id)?.hero_id === hero.hero_id)
    if (duplicate !== -1) throw new Error(`角色已在 ${duplicate + 1} 号位，不可重复上阵`)
    setSlot(active, slot => ({ ...slot, hero: next.hero, equips: next.equips, soulessence: next.soulessence ?? null }))
  }

  const refreshPresets = useCallback(async () => {
    teamPresetPending.current?.abort()
    const controller = new AbortController()
    teamPresetPending.current = controller
    const { signal } = controller
    try {
      const list = await api.presets('teams', signal)
      if (!signal.aborted) {
        setPresets(list)
        setPresetIssue('')
      }
    } catch (error) {
      if (!signal.aborted) setPresetIssue(messageOf(error))
    }
  }, [])

  function markPresetChanged(kind: PresetKind, name: string) {
    if (kind !== 'teams' && kind !== 'rotations') return
    const key = presetKey(kind, name)
    setPresetVersions(versions => ({ ...versions, [key]: (versions[key] ?? 0) + 1 }))
  }

  function applyRotationPreset(next: RotationConfig) {
    if (config && next.slot_count !== config.slots.length) {
      throw new Error(`该轴为 ${next.slot_count} 人轴，与当前 ${config.slots.length} 人编队不匹配，请先切换为 ${next.slot_count} 人编队后再载入`)
    }
    setRotation(next)
  }

  function addSlot() {
    if (!catalog || !config || config.slots.length >= 3) return
    const hero = catalog.heroes.find(candidate => config.slots.every(slot =>
      findHero(catalog, slot.hero.hero_id)?.hero_id !== candidate.hero_id))
    if (!hero) return
    setActive(config.slots.length)
    setConfig({ ...config, slots: [...config.slots, newSlot(hero)] })
  }

  function removeSlot(index: number) {
    if (!config || config.slots.length <= 1) return
    const slots = config.slots.filter((_, i) => i !== index)
    setActive(active > index ? active - 1 : Math.min(active, slots.length - 1))
    setConfig({ ...config, slots })
  }

  function moveSlot(index: number, direction: number) {
    if (!config) return
    const target = index + direction
    if (target < 0 || target >= config.slots.length) return
    const slots = [...config.slots]
    ;[slots[index], slots[target]] = [slots[target], slots[index]]
    setActive(active === index ? target : active === target ? index : active)
    setConfig({ ...config, slots })
  }

  return {
    catalog, config, setConfig: replaceConfig, presets, presetIssue, refreshPresets, active, setActive, setSlot,
    heroPresets, heroPresetIssue, heroPresetsLoading, refreshHeroPresets, applyHeroPreset,
    kiboPresets, kiboPresetIssue, kiboPresetsLoading, refreshKiboPresets,
    globalPresets, setGlobalBonuses,
    rotation, setRotation, rotationPresets, applyRotationPreset, presetVersions, markPresetChanged,
    presetTab, presetFocus,
    openPresets: (tab: PresetKind = 'teams', focus: 'save' | null = null) => { setPresetTab(tab); setPresetFocus(focus) },
    closePresets: () => { setPresetTab(null); setPresetFocus(null) },
    addSlot, removeSlot, moveSlot, compare, setCompare,
    setFactors: (enable_factors: boolean) => setConfig(current => current && ({ ...current, enable_factors })),
    bootError, retry: () => { setBootError(''); setPresetIssue(''); setBootAttempt(value => value + 1) },
    error, stale, busy, snapshot: result?.snapshot, snapshotConfig: result?.config, comparison: result?.comparison,
  }
}

const TeamContext = createContext<ReturnType<typeof useTeamState> | null>(null)

export function TeamProvider({ children }: { children: ReactNode }) {
  const team = useTeamState()
  return <TeamContext.Provider value={team}>{children}</TeamContext.Provider>
}

export function useTeam() {
  const context = useContext(TeamContext)
  if (!context) throw new Error('编队状态尚未挂载')
  return context
}
