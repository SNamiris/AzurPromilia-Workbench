import type {
  Catalog, EquipRecord, GlobalBonusConfig, HeroBuild, HeroRecord, Key, KiboBuild, KiboRecord,
  Named, PartySlot, PieceBuild, Potential, TeamSnapshot,
} from '../../api/types'

export const POTENTIAL_GRADES: Potential[] = ['F', 'E', 'D', 'C', 'B', 'A', 'S', 'SS', 'SSS']
export const POTENTIAL_FIELDS = [
  { id: 1, key: 'atk' }, { id: 3, key: 'def_' }, { id: 5, key: 'max_hp' },
  { id: 229, key: 'mastery' }, { id: 230, key: 'break_value' }, { id: 7, key: 'cri' },
] as const

export function allSssPotentials(): KiboBuild['potentials'] {
  return Object.fromEntries(POTENTIAL_FIELDS.map(({ key }) => [key, 'SSS' as const]))
}

export function named<T extends Named>(records: T[], key?: Key | null) {
  return records.find(item => String(item.id) === String(key) || item.name === key)
}
export function findHero(catalog: Catalog, key: Key) {
  const normalized = typeof key === 'string' ? key.replace('(女)', '（女）').replace('(男)', '（男）') : key
  return catalog.heroes.find(item => String(item.hero_id) === String(key) || item.name === normalized)
}
export function newHero(hero: HeroRecord): HeroBuild {
  return { hero_id: hero.hero_id, level: 100, rank: 12, rank_star_gifts: [1, 2, 3, 4, 5],
    grade: 0, favorability: hero.has_favorability ? 10 : 0, skill_levels: {} }
}
export function newSlot(hero: HeroRecord): PartySlot {
  return { hero: newHero(hero), equips: { pieces: [] }, soulessence: null, kibo: null }
}
export function newPiece(equip: EquipRecord): PieceBuild {
  return {
    equip_id: equip.id, slot: equip.type as PieceBuild['slot'], quality: 5,
    level: equip.max_level, star: equip.max_star, skill_entries: null,
  }
}
export function newKibo(kibo: KiboRecord): KiboBuild {
  return {
    pet_id: kibo.id, level: 100, potentials: allSssPotentials(),
    starsoul_stage: Math.min(6, kibo.starsoul_max_stage), favorability: 10, factors: {},
    enable_factors: true, in_party: kibo.playable, link_decay_ratio: 0,
  }
}

export function newGlobalBonuses(): GlobalBonusConfig {
  return {
    enabled: true, totems: {},
    kibo_iconography: { mode: 'by_species', default_level: 0, element_levels: {}, element_totals: {}, pet_overrides: {} },
    abyss_buff_ids: [], custom_modifiers: [],
  }
}

export interface UniqueConflictItem {
  key: string; name: string; slots: number[]; isSet: boolean;
}

export function uniqueConflictItems(snapshot?: TeamSnapshot | null): UniqueConflictItem[] {
  if (!snapshot) return []
  const names = new Map<string, string>()
  for (const trigger of snapshot.triggers) {
    for (const effect of trigger.effects) {
      if ('team_unique_key' in effect && effect.team_unique_key && !names.has(effect.team_unique_key)) {
        names.set(effect.team_unique_key, effect.name)
      }
    }
  }
  const seen = new Set<string>()
  const items: UniqueConflictItem[] = []
  for (const [key, slots] of Object.entries(snapshot.team_unique_conflicts)) {
    const name = names.get(key) ?? key
    const isSet = key.startsWith('set_')
    const dedupeKey = `${isSet ? 'set' : 'other'}:${name}:${slots.join(',')}`
    if (seen.has(dedupeKey)) continue
    seen.add(dedupeKey)
    items.push({ key, name, slots, isSet })
  }
  return items
}
