import type { paths } from './generated'

export type JsonResponse<Operation> = Operation extends {
  responses: { 200: { content: { 'application/json': infer Body } } }
} ? Body : never

export type JsonRequest<Operation> = Operation extends {
  requestBody: { content: { 'application/json': infer Body } }
} ? Body : never

export type Catalog = JsonResponse<paths['/api/catalog']['get']>
export type HeroRecord = Catalog['heroes'][number]
export type HeroSkill = HeroRecord['skills'][number]
export type EquipRecord = Catalog['equips'][number]
export type KiboRecord = Catalog['kibos'][number]
export type FactorRecord = Catalog['factors'][number]
export type EnemyRecord = Catalog['enemies'][number]
export type IconographySpecies = Catalog['globals']['iconography']['species'][number]
export type SkillDetail = JsonResponse<paths['/api/heroes/{hero_id}/skills/{skill_id}']['get']>
export type Named = Pick<EquipRecord, 'id' | 'name'>

export type Evaluation = JsonResponse<paths['/api/panel/evaluate']['post']>
export type Comparison = JsonResponse<paths['/api/panel/compare-factors']['post']>
export type TeamSnapshot = Comparison['enabled']
export type UnitSnapshot = TeamSnapshot['slots'][number]
export type EquipResult = UnitSnapshot['equips']
export type EquipPieceResult = EquipResult['pieces'][number]
export type Trigger = TeamSnapshot['triggers'][number]
export type Panel = UnitSnapshot['hero_panel']
export type Stage1 = UnitSnapshot['stage1']
export type Stats = Panel['live']
export type Contribution = Stage1['display_green_contributions'][number]
export type SlotExtras = Evaluation['slot_extras'][number]
export type Values = Stats['other']

type PresetListOperation = paths['/api/presets/{kind}']['get']
type PresetListItem = JsonResponse<PresetListOperation>[number]
type PresetResponse = JsonResponse<paths['/api/presets/{kind}/{name}']['get']>
type PresetError = Extract<PresetListItem, { error: string }>
export type PresetKind = PresetListOperation['parameters']['path']['kind']
export type PresetSummaryBase = Pick<PresetListItem, 'name' | 'updated_at' | 'source' | 'protected' | 'conflict'> & {
  error?: PresetError['error']
}
export type PresetSummaries = {
  teams: Extract<PresetListItem, { heroes: string[] }> | PresetError
  heroes: Extract<PresetListItem, { hero_id: number }> | PresetError
  kibos: Extract<PresetListItem, { pet_id: number }> | PresetError
  globals: Extract<PresetListItem, { iconography_summary: object }> | PresetError
  rotations: RotationPresetSummary | PresetError
}
export type PresetSummary = PresetSummaries['teams']
export type RotationPresetSummary = Extract<PresetListItem, { slot_count: number }>
export type RotationPreset = Extract<PresetResponse, { summary: RotationPresetSummary }>
export type Preset<Config> = Pick<PresetResponse, 'name' | 'yaml_text'> & { config: Config }
export type PresetConfigs = {
  teams: Extract<PresetResponse, { config: { slots: unknown } }>['config']
  heroes: Extract<PresetResponse, { config: { hero: unknown } }>['config']
  kibos: Extract<PresetResponse, { config: { pet_id: unknown } }>['config']
  globals: Extract<PresetResponse, { config: { kibo_iconography: unknown } }>['config']
  rotations: RotationPreset['config']
}
export type PresetDocument<K extends PresetKind> = K extends 'rotations' ? RotationPreset : Preset<PresetConfigs[K]>

// The form state uses complete, defaulted configurations returned by the preset API.
export type TeamConfig = PresetConfigs['teams']
export type HeroPresetConfig = PresetConfigs['heroes']
export type KiboBuild = PresetConfigs['kibos']
export type GlobalBonusConfig = PresetConfigs['globals']
export type PartySlot = TeamConfig['slots'][number]
export type HeroBuild = HeroPresetConfig['hero']
export type PieceBuild = HeroPresetConfig['equips']['pieces'][number]
export type Key = HeroBuild['hero_id']
export type Potential = Extract<KiboBuild['potentials'][string], string>
export type IconographyConfig = GlobalBonusConfig['kibo_iconography']
export type IconographyMode = IconographyConfig['mode']
export type IconographyElementTotals = IconographyConfig['element_totals'][string]
export type CustomModifier = GlobalBonusConfig['custom_modifiers'][number]
export type CustomStage = CustomModifier['stage']
export type CustomTarget = CustomModifier['target_scope']

type WireRotationRequest = JsonRequest<paths['/api/rotation/preprocess']['post']>
type WireRotationConfig = WireRotationRequest['config']
export type EnemyBuildConfig = Required<NonNullable<WireRotationConfig['enemy']>>
export type RotationConfig = Required<Omit<WireRotationConfig, 'enemy'>> & { enemy: EnemyBuildConfig }
export type SlotCount = NonNullable<RotationConfig['slot_count']>
export type RotationRequest = Omit<WireRotationRequest, 'team' | 'config'> & { team: TeamConfig; config: RotationConfig }
export type RotationReport = JsonResponse<paths['/api/rotation/validate']['post']>
export type PreprocessReport = JsonResponse<paths['/api/rotation/preprocess']['post']>
export type RotationResult = JsonResponse<paths['/api/rotation/simulate']['post']>
export type RotationFactorComparison = JsonResponse<paths['/api/rotation/compare-factors']['post']>
export type ComboKind = PreprocessReport['combo_windows'][number]['kind']
export type AnnotatedStep = PreprocessReport['annotated_steps'][number]
export type TimeRange = NonNullable<AnnotatedStep['time_range']>
export type ActiveBuffView = AnnotatedStep['carried_buffs'][number]
export type ParallelEventRecord = AnnotatedStep['parallel_events_settled'][number]
export type PoiseView = AnnotatedStep['enemy_poise_after']
export type StepSnapshot = RotationResult['steps'][number]
export type Stage3Stats = StepSnapshot['active_hero_state']['stage3_live']
export type DamageBreakdown = StepSnapshot['step_settlement']['breakdown'][number]
export type RotationSummary = RotationResult['summary']
export type EnemyPoiseProfile = RotationSummary['enemy_poise_profile']
export type RotationEnemy = JsonResponse<paths['/api/rotation/enemy-profile']['post']>
export type KiboAutoSkillMode = RotationConfig['kibo_auto_skill_mode']
