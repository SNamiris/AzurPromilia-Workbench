// Generated from OpenAPI. Run pnpm gen:api to update.

export interface paths {
    "/api/catalog": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Catalog */
        get: operations["get_catalog_api_catalog_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/heroes/{hero_id}/skills/{skill_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Skill */
        get: operations["get_skill_api_heroes__hero_id__skills__skill_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/panel/compare-factors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Compare */
        post: operations["compare_api_panel_compare_factors_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/panel/evaluate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Evaluate */
        post: operations["evaluate_api_panel_evaluate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/presets/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Presets */
        get: operations["list_presets_api_presets__kind__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/presets/{kind}/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Preset */
        get: operations["get_preset_api_presets__kind___name__get"];
        /** Put Preset */
        put: operations["put_preset_api_presets__kind___name__put"];
        post?: never;
        /** Delete Preset */
        delete: operations["delete_preset_api_presets__kind___name__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rotation/compare-factors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Compare Rotation */
        post: operations["compare_rotation_api_rotation_compare_factors_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rotation/enemy-profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Rotation Enemy */
        post: operations["rotation_enemy_api_rotation_enemy_profile_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rotation/preprocess": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preprocess */
        post: operations["preprocess_api_rotation_preprocess_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rotation/simulate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Simulate */
        post: operations["simulate_api_rotation_simulate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rotation/validate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Validate */
        post: operations["validate_api_rotation_validate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AbyssBuffRecord */
        AbyssBuffRecord: {
            /** Buff Id */
            buff_id: number;
            /** Description */
            description: string;
            /**
             * Group
             * @enum {string}
             */
            group: "map" | "optional";
            /** Id */
            id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "permanent" | "triggered" | "enemy";
            /** Monster Buff Id */
            monster_buff_id: number;
            /** Name */
            name: string;
        };
        /** ActiveBuffView */
        ActiveBuffView: {
            /** Id */
            id: string;
            /** Name */
            name: string;
            /**
             * Op
             * @enum {string}
             */
            op: "CARRIED" | "APPLY" | "REFRESH" | "STACK" | "CONSUME" | "EXPIRE";
            /** Remaining Sec */
            remaining_sec: number | null;
            /** Source */
            source: string;
            /** Stacks */
            stacks: number;
            /**
             * Stage
             * @enum {string}
             */
            stage: "stage3_base" | "stage3_pct" | "stage3_flat" | "special";
            /** Stat Channel */
            stat_channel: string;
            /** Value */
            value: number;
        };
        /** AnnotatedStep */
        AnnotatedStep: {
            /** Action */
            action: string;
            /** Actor */
            actor: string;
            /** Carried Buffs */
            carried_buffs: components["schemas"]["ActiveBuffView"][];
            /** Duration Reason */
            duration_reason: string;
            enemy_poise_after: components["schemas"]["PoiseView"];
            /** Events Log */
            events_log: string[];
            /** Original Step */
            original_step: number;
            /** Parallel Events Settled */
            parallel_events_settled: components["schemas"]["ParallelEventRecord"][];
            /** Step */
            step: number;
            /** Team Marks After */
            team_marks_after: {
                [key: string]: number;
            };
            /** Time Range */
            time_range: [
                number,
                number
            ] | null;
            /** Triggered Buffs */
            triggered_buffs: components["schemas"]["ActiveBuffView"][];
        };
        /** AttributeRecord */
        AttributeRecord: {
            /** Attrgroup */
            attrGroup: number[];
            /** Attrid */
            attrID: string;
            /** Isratio */
            isRatio: boolean;
            /** Name */
            name: string;
        };
        /** AttributeValue */
        AttributeValue: {
            /** Attr Id */
            attr_id: number;
            /** Value */
            value: number;
        };
        /** BondLevel */
        BondLevel: {
            /** Desc */
            desc: string;
            /** Hero Attrs */
            hero_attrs: {
                [key: string]: number;
            };
            /** Rate */
            rate: number;
        };
        /** BreakSummary */
        BreakSummary: {
            /** Break Count */
            break_count: number;
            /** Break Damage */
            break_damage: number;
            /** Break Damage Ratio */
            break_damage_ratio: number;
            /** Combo Insertions */
            combo_insertions: number[];
            /** First Break Sec */
            first_break_sec: number | null;
            /** Skipped Combos */
            skipped_combos: components["schemas"]["SkippedCombo"][];
            /** Windows */
            windows: [
                number,
                number
            ][];
        };
        /** BuffSpec */
        BuffSpec: {
            /** Duration Sec */
            duration_sec: number | null;
            /** Id */
            id: string;
            /**
             * Independent Duration
             * @default false
             */
            independent_duration?: boolean;
            /**
             * Max Stacks
             * @default 1
             */
            max_stacks: number;
            /** Name */
            name: string;
            /**
             * Notes
             * @default
             */
            notes: string;
            /** Slot Index */
            slot_index?: number | null;
            /** Source */
            source: string;
            /**
             * Stack Rule
             * @default refresh
             * @enum {string}
             */
            stack_rule: "refresh" | "stack" | "unique_team_source";
            /**
             * Stage
             * @enum {string}
             */
            stage: "stage3_base" | "stage3_pct" | "stage3_flat" | "special";
            /** Stat Channel */
            stat_channel: string;
            /**
             * Tags
             * @default []
             */
            tags: string[];
            /**
             * Target Scope
             * @default self
             */
            target_scope: ("self" | "partner" | "team" | "enemy" | "elem_allies" | "active_hero") | ("team_heroes" | "team_kibos" | "all" | "slot_hero" | "slot_kibo");
            /** Team Unique Key */
            team_unique_key: string | null;
            /** Value */
            value: number;
        };
        /** CatalogResponse */
        CatalogResponse: {
            /** Battle Info */
            battle_info: {
                [key: string]: components["schemas"]["AttributeRecord"];
            };
            /** Bond Levels */
            bond_levels: {
                [key: string]: components["schemas"]["BondLevel"];
            };
            /** Elements */
            elements: {
                [key: string]: components["schemas"]["ElementRecord"];
            };
            /** Enemies */
            enemies: components["schemas"]["EnemyRecord"][];
            /** Entries */
            entries: components["schemas"]["EntryRecord"][];
            /** Equips */
            equips: components["schemas"]["EquipRecord"][];
            /** Factor Types */
            factor_types: {
                [key: string]: string;
            };
            /** Factors */
            factors: components["schemas"]["FactorRecord"][];
            globals: components["schemas"]["GlobalCatalog"];
            /** Heroes */
            heroes: components["schemas"]["HeroRecord"][];
            /** Kibos */
            kibos: components["schemas"]["KiboRecord"][];
            /** Potentials */
            potentials: {
                [key: string]: {
                    [key: string]: components["schemas"]["PotentialRecord"];
                };
            };
            /** Professions */
            professions: {
                [key: string]: components["schemas"]["ProfessionRecord"];
            };
            /** Quality */
            quality: {
                [key: string]: components["schemas"]["QualityRecord"];
            };
            /** Sets */
            sets: components["schemas"]["SetRecord"][];
            /** Skillentry */
            skillentry: {
                [key: string]: {
                    [key: string]: {
                        [key: string]: number;
                    };
                };
            };
            /** Soulessence */
            soulessence: components["schemas"]["SoulRecord"][];
            /** Star Gift Templates */
            star_gift_templates: {
                [key: string]: [
                    number,
                    number,
                    number,
                    number
                ];
            };
        };
        /** ComboInsertPreview */
        ComboInsertPreview: {
            /** After Step */
            after_step: number;
            /** Break Window */
            break_window: [
                number,
                number
            ] | null;
            /** Broken Buffs Warning */
            broken_buffs_warning: string[];
            /** Triggers Break */
            triggers_break: boolean;
        };
        /** ComboWindow */
        ComboWindow: {
            /** Combo Duration Sec */
            combo_duration_sec: number;
            /** Insert Previews */
            insert_previews: components["schemas"]["ComboInsertPreview"][];
            /**
             * Kind
             * @enum {string}
             */
            kind: "STAGE1_70PCT" | "CRITICAL_EXECUTE";
            /** Valid Insert After Steps */
            valid_insert_after_steps: number[];
            /** Window Id */
            window_id: number;
        };
        /** ComparisonResponse */
        ComparisonResponse: {
            /** Added Triggers */
            added_triggers: components["schemas"]["TriggerSpec"][];
            disabled: components["schemas"]["TeamStaticSnapshot"];
            enabled: components["schemas"]["TeamStaticSnapshot"];
            /** Panel Differences */
            panel_differences: components["schemas"]["PanelDifference"][];
            /** Removed Triggers */
            removed_triggers: components["schemas"]["TriggerSpec"][];
            /** Slot Extras */
            slot_extras: components["schemas"]["SlotExtras"][];
        };
        /** CompiledRuleResult */
        CompiledRuleResult: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "static" | "trigger" | "hybrid" | "noncombat";
            /** Static */
            static: components["schemas"]["CompiledStaticTerm"][];
            /** Triggers */
            triggers: {
                [key: string]: components["schemas"]["JsonValue"];
            }[];
        };
        /** CompiledStaticTerm */
        CompiledStaticTerm: {
            /** Attr Id */
            attr_id: number;
            /** Tags */
            tags: string[];
            /** Value */
            value: number;
        };
        /** ConfigPresetInput */
        ConfigPresetInput: {
            /** Config */
            config: components["schemas"]["TeamBuildConfig-Input"] | components["schemas"]["HeroPresetConfig-Input"] | components["schemas"]["KiboBuildConfig-Input"] | components["schemas"]["GlobalBonusConfig-Input"] | components["schemas"]["RotationConfig-Input"];
            /** Yaml Text */
            yaml_text?: null;
        };
        /** ContributionItem */
        ContributionItem: {
            /** Attr Id */
            attr_id: number;
            /**
             * Bucket
             * @enum {string}
             */
            bucket: "stage1_green" | "out_pct" | "out_flat" | "tagged";
            /** Source */
            source: string;
            /**
             * Tags
             * @default []
             */
            tags: string[];
            /** Value */
            value: number;
        };
        /** ConversionSpec */
        ConversionSpec: {
            /**
             * Base Offset
             * @default 0
             */
            base_offset: number;
            /** Cap */
            cap: number | null;
            /** Condition */
            condition: {
                [key: string]: unknown;
            } | string | null;
            /** Duration Sec */
            duration_sec?: number | null;
            /** Id */
            id: string;
            /**
             * Max Stacks
             * @default 1
             */
            max_stacks?: number;
            /** Name */
            name: string;
            /**
             * Notes
             * @default
             */
            notes: string;
            /** Slope */
            slope: number;
            /** Source */
            source: string;
            /**
             * Source Owner
             * @enum {string}
             */
            source_owner: "self" | "kibo" | "partner" | "target_ally";
            /**
             * Source Stage
             * @default stage2_live
             * @enum {string}
             */
            source_stage: "stage1_base" | "stage2_live";
            /** Source Stat */
            source_stat: string;
            /**
             * Target Owner
             * @enum {string}
             */
            target_owner: "self" | "kibo" | "partner" | "target_ally" | "team" | "team_heroes" | "enemy" | "active_hero";
            /**
             * Target Stage
             * @enum {string}
             */
            target_stage: "stage3_base" | "stage3_pct" | "stage3_flat" | "special";
            /** Target Stat */
            target_stat: string;
            /** Team Unique Key */
            team_unique_key?: string | null;
        };
        /** CrownAptitude */
        CrownAptitude: {
            /** Label */
            label: string;
            /** Score */
            score: number;
        };
        /** CustomModifier */
        "CustomModifier-Input": {
            /**
             * Enabled
             * @default true
             */
            enabled?: boolean;
            /** Id */
            id: string;
            /**
             * Name
             * @default
             */
            name?: string;
            /**
             * Notes
             * @default
             */
            notes?: string;
            /** Slot Index */
            slot_index?: number | null;
            /**
             * Stage
             * @default stage2_flat
             * @enum {string}
             */
            stage?: "stage1_white" | "stage2_pct" | "stage2_flat" | "stage3_pct" | "stage3_flat";
            /** Stat */
            stat: string;
            /**
             * Target Scope
             * @default team_heroes
             * @enum {string}
             */
            target_scope?: "team_heroes" | "team_kibos" | "all" | "slot_hero" | "slot_kibo";
            /** Value */
            value: number;
        };
        /** CustomModifier */
        "CustomModifier-Output": {
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Id */
            id: string;
            /**
             * Name
             * @default
             */
            name: string;
            /**
             * Notes
             * @default
             */
            notes: string;
            /** Slot Index */
            slot_index: number | null;
            /**
             * Stage
             * @default stage2_flat
             * @enum {string}
             */
            stage: "stage1_white" | "stage2_pct" | "stage2_flat" | "stage3_pct" | "stage3_flat";
            /** Stat */
            stat: string;
            /**
             * Target Scope
             * @default team_heroes
             * @enum {string}
             */
            target_scope: "team_heroes" | "team_kibos" | "all" | "slot_hero" | "slot_kibo";
            /** Value */
            value: number;
        };
        /** CustomStatRecord */
        CustomStatRecord: {
            /** Attr Id */
            attr_id: number;
            /** Is Ratio */
            is_ratio: boolean;
            /** Name */
            name: string;
            /** Stages */
            stages: ("stage1_white" | "stage2_pct" | "stage2_flat" | "stage3_pct" | "stage3_flat")[];
            /** Stat */
            stat: string;
        };
        /** DamageBreakdown */
        DamageBreakdown: {
            /** Base Damage */
            base_damage: number;
            /** Break Base Mult */
            break_base_mult: number;
            /**
             * Break Direct Mult
             * @default 1
             */
            break_direct_mult: number;
            /** Conflict Mult */
            conflict_mult: number;
            /**
             * Crit Mult
             * @default 1
             */
            crit_mult: number;
            /** Damage */
            damage: number;
            /**
             * Def Mult
             * @default 1
             */
            def_mult: number;
            /**
             * Eff Crit Dmg
             * @default 1
             */
            eff_crit_dmg: number;
            /**
             * Eff Crit Rate
             * @default 0
             */
            eff_crit_rate: number;
            /**
             * Effective Def
             * @default 0
             */
            effective_def: number;
            /**
             * Elem Mult
             * @default 1
             */
            elem_mult: number;
            /**
             * General Mult
             * @default 1
             */
            general_mult: number;
            /** Is Crit */
            is_crit: boolean | null;
            /**
             * K Lv
             * @default 0
             */
            k_lv: number;
            /**
             * Level Pressure
             * @default 1
             */
            level_pressure: number;
            /** Mastery Mult */
            mastery_mult: number;
            /** Mid Floored */
            mid_floored: number;
            /**
             * Part Mult
             * @default 1
             */
            part_mult: number;
            /** Raw Float */
            raw_float: number;
            /**
             * Restraint Mult
             * @default 1
             */
            restraint_mult: number;
            /**
             * Restraint Raw
             * @default 0
             */
            restraint_raw: number;
            /** Special Mult */
            special_mult: number;
            /**
             * Tags
             * @default []
             */
            tags: string[];
            /**
             * Track
             * @enum {string}
             */
            track: "normal" | "overlimit" | "true";
        };
        /**
         * Element
         * @enum {integer}
         */
        Element: 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9;
        /** ElementRecord */
        ElementRecord: {
            /** Abbrname */
            abbrName: string;
            /** Color */
            color: string;
            /** Id */
            id: number;
            /** Kiborestraint */
            kiboRestraint: {
                [key: string]: number;
            };
            /** Name */
            name: string;
            /** Restraint */
            restraint: {
                [key: string]: number;
            };
        };
        /** EnemyBuildConfig */
        "EnemyBuildConfig-Input": {
            /**
             * Cancel Level Pressure
             * @default false
             */
            cancel_level_pressure?: boolean;
            /**
             * Coop Players
             * @default 1
             * @enum {integer}
             */
            coop_players?: 1 | 2 | 3;
            /**
             * Coop Tier
             * @default main
             * @enum {string}
             */
            coop_tier?: "main" | "sub1" | "sub2";
            /** Def Ratio Override */
            def_ratio_override?: number | null;
            /**
             * Difficulty Group
             * @default 1001
             */
            difficulty_group?: number;
            /** Elements Override */
            elements_override?: components["schemas"]["Element"][] | null;
            /** Enable Dynamic Toughness */
            enable_dynamic_toughness?: boolean | null;
            /** Enemy Id */
            enemy_id?: number | string | null;
            /**
             * Enemy Type
             * @default 1
             * @enum {integer}
             */
            enemy_type?: 1 | 2 | 3;
            /**
             * Level
             * @default 100
             */
            level?: number;
            /** Pack Id */
            pack_id?: number | null;
            /**
             * Stage Atk Mult
             * @default 1
             */
            stage_atk_mult?: number;
            /**
             * Stage Hp Mult
             * @default 1
             */
            stage_hp_mult?: number;
            /**
             * Stage Poise Mult
             * @default 1
             */
            stage_poise_mult?: number;
        };
        /** EnemyBuildConfig */
        "EnemyBuildConfig-Output": {
            /**
             * Cancel Level Pressure
             * @default false
             */
            cancel_level_pressure: boolean;
            /**
             * Coop Players
             * @default 1
             * @enum {integer}
             */
            coop_players: 1 | 2 | 3;
            /**
             * Coop Tier
             * @default main
             * @enum {string}
             */
            coop_tier: "main" | "sub1" | "sub2";
            /** Def Ratio Override */
            def_ratio_override: number | null;
            /**
             * Difficulty Group
             * @default 1001
             */
            difficulty_group: number;
            /** Elements Override */
            elements_override: components["schemas"]["Element"][] | null;
            /** Enable Dynamic Toughness */
            enable_dynamic_toughness: boolean | null;
            /** Enemy Id */
            enemy_id: number | string | null;
            /**
             * Enemy Type
             * @default 1
             * @enum {integer}
             */
            enemy_type: 1 | 2 | 3;
            /**
             * Level
             * @default 100
             */
            level: number;
            /** Pack Id */
            pack_id: number | null;
            /**
             * Stage Atk Mult
             * @default 1
             */
            stage_atk_mult: number;
            /**
             * Stage Hp Mult
             * @default 1
             */
            stage_hp_mult: number;
            /**
             * Stage Poise Mult
             * @default 1
             */
            stage_poise_mult: number;
        };
        /** EnemyPoiseProfile */
        EnemyPoiseProfile: {
            /** Base Max Poise */
            base_max_poise: number;
            /** Break Duration Sec */
            break_duration_sec: number;
            /** Critical Break Ratio */
            critical_break_ratio: number;
            /** Diminishing Returns */
            diminishing_returns: boolean;
            /** Enable Dynamic Toughness */
            enable_dynamic_toughness: boolean;
            /** Has Poise */
            has_poise: boolean;
            /** Poise Taken Mult */
            poise_taken_mult: number;
            /** Stage1 Combo Ratio */
            stage1_combo_ratio: number | null;
        };
        /** EnemyRecord */
        EnemyRecord: {
            /** Break Duration Sec */
            break_duration_sec: number;
            /** Critical Break Point Bp */
            critical_break_point_bp: number;
            /** Def Ratio */
            def_ratio: number;
            /** Diminishing Returns */
            diminishing_returns: boolean;
            /** Elements */
            elements: components["schemas"]["Element"][];
            /**
             * Enemy Type
             * @enum {integer}
             */
            enemy_type: 1 | 2 | 3;
            /** Has Poise */
            has_poise: boolean;
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Poise Ratio */
            poise_ratio: number;
            /** Stage1 Combo Point Bp */
            stage1_combo_point_bp: number | null;
        };
        /** EnemyStepView */
        EnemyStepView: {
            /** Active Debuffs */
            active_debuffs: components["schemas"]["ActiveBuffView"][];
            /** Effective Def */
            effective_def: number;
            /** Freeze Remaining Sec */
            freeze_remaining_sec: number | null;
            /** Hp Damage Taken Total */
            hp_damage_taken_total: number;
            /** Name */
            name: string;
            /** Pending Burn Ticks */
            pending_burn_ticks: number;
            poise: components["schemas"]["PoiseView"];
            /** Pursuit Stacks */
            pursuit_stacks: number;
        };
        /** EntryLevel */
        EntryLevel: {
            /** Attrs */
            attrs: {
                [key: string]: number;
            };
            /** Description */
            description: string;
        };
        /** EntryRecord */
        EntryRecord: {
            /** Id */
            id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "static" | "trigger" | "hybrid" | "noncombat";
            /** Levels */
            levels: {
                [key: string]: components["schemas"]["EntryLevel"];
            };
            /** Max Level */
            max_level: number;
            /** Name */
            name: string;
            /** Qualitative Level */
            qualitative_level: number | null;
        };
        /** EquipEntryResult */
        EquipEntryResult: {
            /** Attributes */
            attributes: {
                [key: string]: number;
            };
            /** Description */
            description: string;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Requested Level */
            requested_level: number;
        };
        /** EquipLoadoutConfig */
        "EquipLoadoutConfig-Input": {
            /** Pieces */
            pieces?: components["schemas"]["EquipPieceConfig-Input"][];
        };
        /** EquipLoadoutConfig */
        "EquipLoadoutConfig-Output": {
            /** Pieces */
            pieces: components["schemas"]["EquipPieceConfig-Output"][];
        };
        /** EquipPieceConfig */
        "EquipPieceConfig-Input": {
            /** Equip Id */
            equip_id: number | string;
            /**
             * Level
             * @default 0
             */
            level?: number;
            /**
             * Quality
             * @default 5
             */
            quality?: number;
            /** Skill Entries */
            skill_entries?: {
                [key: string]: number;
            } | null;
            slot?: components["schemas"]["EquipSlot"] | null;
            /**
             * Star
             * @default 0
             */
            star?: number;
        };
        /** EquipPieceConfig */
        "EquipPieceConfig-Output": {
            /** Equip Id */
            equip_id: number | string;
            /**
             * Level
             * @default 0
             */
            level: number;
            /**
             * Quality
             * @default 5
             */
            quality: number;
            /** Skill Entries */
            skill_entries: {
                [key: string]: number;
            } | null;
            slot: components["schemas"]["EquipSlot"] | null;
            /**
             * Star
             * @default 0
             */
            star: number;
        };
        /** EquipPieceResult */
        EquipPieceResult: {
            /** Equip Id */
            equip_id: number;
            /** Level */
            level: number;
            /** Main Attrs */
            main_attrs: {
                [key: string]: number;
            };
            /** Name */
            name: string;
            /** Quality */
            quality: number;
            /** Set Id */
            set_id: number;
            /** Skill Entries */
            skill_entries: {
                [key: string]: number;
            };
            /**
             * Slot
             * @enum {integer}
             */
            slot: 1 | 2 | 3 | 4 | 5;
            /** Star */
            star: number;
        };
        /** EquipRecord */
        EquipRecord: {
            element_preview: components["schemas"]["AttributeValue"] | null;
            /** Elementattr */
            elementAttr: number;
            /** Id */
            id: number;
            main_preview: components["schemas"]["AttributeValue"] | null;
            /** Mainattr */
            mainAttr: number;
            /** Max Level */
            max_level: number;
            /** Max Star */
            max_star: number;
            /** Name */
            name: string;
            /** Rarity */
            rarity: number;
            /** Setid */
            setId: number;
            /** Subattr */
            subAttr: number;
            /** Type */
            type: number;
        };
        /** EquipSetResult */
        EquipSetResult: {
            /** Count */
            count: number;
            /** Four Piece */
            four_piece: boolean;
            /** Name */
            name: string;
            /** Two Piece */
            two_piece: boolean;
        };
        /**
         * EquipSlot
         * @enum {integer}
         */
        EquipSlot: 1 | 2 | 3 | 4 | 5;
        /** EquipStaticResult */
        EquipStaticResult: {
            /** Entries */
            entries: {
                [key: string]: components["schemas"]["EquipEntryResult"];
            };
            out_modifiers: components["schemas"]["Stage2Modifiers"];
            /** Pieces */
            pieces: components["schemas"]["EquipPieceResult"][];
            /** Sets */
            sets: {
                [key: string]: components["schemas"]["EquipSetResult"];
            };
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** ErrorResponse */
        ErrorResponse: {
            /** Detail */
            detail: string;
        };
        /** FactorRecord */
        FactorRecord: {
            /**
             * Classification
             * @enum {string}
             */
            classification: "static" | "trigger" | "hybrid" | "descriptive";
            /** Description */
            description: string;
            /** Family Root Id */
            family_root_id: number;
            /** Gradescore */
            gradeScore: number;
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Rarity */
            rarity: number;
            /**
             * Talentdnatype
             * @enum {integer}
             */
            talentDnaType: 1 | 2;
            /** Type */
            type: number;
            /** Type Name */
            type_name: string;
        };
        /** GlobalBonusConfig */
        "GlobalBonusConfig-Input": {
            /** Abyss Buff Ids */
            abyss_buff_ids?: number[];
            /** Custom Modifiers */
            custom_modifiers?: components["schemas"]["CustomModifier-Input"][];
            /**
             * Enabled
             * @default true
             */
            enabled?: boolean;
            kibo_iconography?: components["schemas"]["KiboIconographyConfig-Input"];
            /** Totems */
            totems?: {
                [key: string]: number;
            };
        };
        /** GlobalBonusConfig */
        "GlobalBonusConfig-Output": {
            /** Abyss Buff Ids */
            abyss_buff_ids: number[];
            /** Custom Modifiers */
            custom_modifiers: components["schemas"]["CustomModifier-Output"][];
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            kibo_iconography: components["schemas"]["KiboIconographyConfig-Output"];
            /** Totems */
            totems: {
                [key: string]: number;
            };
        };
        /** GlobalBonusSummary */
        GlobalBonusSummary: {
            /** Abyss Buff Ids */
            abyss_buff_ids: number[];
            /**
             * Custom Count
             * @default 0
             */
            custom_count: number;
            /** Enabled */
            enabled: boolean;
            /** Iconography Elements */
            iconography_elements: {
                [key: string]: {
                    [key: string]: number;
                };
            };
            /** Kibo Iconography */
            kibo_iconography: {
                [key: string]: components["schemas"]["KiboIconographyBonus"];
            };
            /** Totems */
            totems: components["schemas"]["TotemBonus"][];
        };
        /** GlobalCatalog */
        GlobalCatalog: {
            /** Abyss Buffs */
            abyss_buffs: components["schemas"]["AbyssBuffRecord"][];
            /** Custom Stats */
            custom_stats: components["schemas"]["CustomStatRecord"][];
            iconography: components["schemas"]["IconographyCatalog"];
            /** Totems */
            totems: components["schemas"]["TotemRecord"][];
        };
        /** GlobalPresetDocument */
        GlobalPresetDocument: {
            config: components["schemas"]["GlobalBonusConfig-Output"];
            /** Name */
            name: string;
            /** Yaml Text */
            yaml_text: string;
        };
        /** GlobalPresetSummary */
        GlobalPresetSummary: {
            /** Abyss Count */
            abyss_count: number;
            /** Conflict */
            conflict: boolean;
            /** Custom Count */
            custom_count: number;
            /** Enabled */
            enabled: boolean;
            iconography_summary: components["schemas"]["IconographySummary"];
            /** Name */
            name: string;
            /** Protected */
            protected: boolean;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /** Totem Count */
            totem_count: number;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** HealthResponse */
        HealthResponse: {
            /** Data Version */
            data_version: string | null;
            /** Frontend Built */
            frontend_built: boolean;
            /** Registry Ready */
            registry_ready: boolean;
            /** Schema Version */
            schema_version: string | null;
            /**
             * Status
             * @constant
             */
            status: "ok";
        };
        /** HeroBuildConfig */
        "HeroBuildConfig-Input": {
            /**
             * Favorability
             * @default 0
             */
            favorability?: number;
            /**
             * Grade
             * @default 0
             */
            grade?: number;
            /** Hero Id */
            hero_id: number | string;
            /**
             * Level
             * @default 100
             */
            level?: number;
            /**
             * Rank
             * @default 12
             */
            rank?: number;
            /** Rank Star Gifts */
            rank_star_gifts?: number[];
            /** Skill Levels */
            skill_levels?: {
                [key: string]: number;
            };
        };
        /** HeroBuildConfig */
        "HeroBuildConfig-Output": {
            /**
             * Favorability
             * @default 0
             */
            favorability: number;
            /**
             * Grade
             * @default 0
             */
            grade: number;
            /** Hero Id */
            hero_id: number | string;
            /**
             * Level
             * @default 100
             */
            level: number;
            /**
             * Rank
             * @default 12
             */
            rank: number;
            /** Rank Star Gifts */
            rank_star_gifts: number[];
            /** Skill Levels */
            skill_levels: {
                [key: string]: number;
            };
        };
        /** HeroGrade */
        HeroGrade: {
            /** Mainattr */
            mainAttr: {
                [key: string]: number;
            };
            /** Text */
            text: string;
            /** Title */
            title: string;
        };
        /** HeroGradeResult */
        HeroGradeResult: {
            /** Active */
            active: boolean;
            /** Grade */
            grade: number;
            /** Mainattr */
            mainAttr: {
                [key: string]: number;
            };
            /** Mainskill */
            mainSkill: number;
            /** Pictext1 */
            picText1: string;
            /** Pictext2 */
            picText2: string;
            /** Pictext3 */
            picText3: string;
            /** Pictext4 */
            picText4: string;
            rule: components["schemas"]["CompiledRuleResult"];
            /** Text */
            text: string;
            /** Title */
            title: string;
        };
        /** HeroPresetConfig */
        "HeroPresetConfig-Input": {
            equips?: components["schemas"]["EquipLoadoutConfig-Input"];
            hero: components["schemas"]["HeroBuildConfig-Input"];
            soulessence?: components["schemas"]["SoulessenceBuildConfig-Input"] | null;
        };
        /** HeroPresetConfig */
        "HeroPresetConfig-Output": {
            equips: components["schemas"]["EquipLoadoutConfig-Output"];
            hero: components["schemas"]["HeroBuildConfig-Output"];
            soulessence: components["schemas"]["SoulessenceBuildConfig-Output"] | null;
        };
        /** HeroPresetDocument */
        HeroPresetDocument: {
            config: components["schemas"]["HeroPresetConfig-Output"];
            /** Name */
            name: string;
            /** Yaml Text */
            yaml_text: string;
        };
        /** HeroPresetSummary */
        HeroPresetSummary: {
            /** Conflict */
            conflict: boolean;
            /** Equip Count */
            equip_count: number;
            /** Grade */
            grade: number;
            /** Hero Id */
            hero_id: number;
            /** Hero Name */
            hero_name: string;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Protected */
            protected: boolean;
            /** Soulessence Name */
            soulessence_name: string | null;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** HeroRecord */
        HeroRecord: {
            /**
             * Break Base
             * @enum {integer}
             */
            break_base: 375 | 560 | 770;
            /** Elements */
            elements: components["schemas"]["Element"][];
            /** Grades */
            grades: {
                [key: string]: components["schemas"]["HeroGrade"];
            };
            /** Has Favorability */
            has_favorability: boolean;
            /** Hero Id */
            hero_id: number;
            /** Name */
            name: string;
            /** Parry Ratio */
            parry_ratio: number;
            profession_id: components["schemas"]["Profession"];
            /**
             * Rarity
             * @enum {integer}
             */
            rarity: 4 | 5;
            /** Skills */
            skills: components["schemas"]["HeroSkill"][];
            /**
             * Star Gift Template
             * @enum {string}
             */
            star_gift_template: "A1" | "A2" | "A3" | "A4" | "B1" | "B2" | "B3";
            /** Star Gifts */
            star_gifts: components["schemas"]["StarGift"][];
        };
        /** HeroSkill */
        HeroSkill: {
            /** Element Code */
            element_code: number | null;
            /** Id */
            id: number;
            /** Levels */
            levels: {
                [key: string]: string;
            };
            /** Name */
            name: string;
        };
        /** HeroStaticResult */
        HeroStaticResult: {
            /** Elements */
            elements: components["schemas"]["Element"][];
            /** Grades */
            grades: components["schemas"]["HeroGradeResult"][];
            /** Hero Id */
            hero_id: number;
            /** Name */
            name: string;
            out_modifiers: components["schemas"]["Stage2Modifiers"];
            profession_id: components["schemas"]["Profession"];
            /** Skill Bonuses */
            skill_bonuses: {
                [key: string]: number;
            };
            /** Skill Levels */
            skill_levels: {
                [key: string]: number;
            };
            stage1: components["schemas"]["Stage1Bucket"];
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** HeroStepView */
        HeroStepView: {
            /** Carried Buffs */
            carried_buffs: components["schemas"]["ActiveBuffView"][];
            /** Name */
            name: string;
            stage1_base: components["schemas"]["Stage1Bucket"];
            stage2_panel: components["schemas"]["PanelStats"];
            stage3_live: components["schemas"]["Stage3Stats"];
            /** States */
            states: {
                [key: string]: number;
            };
            /** Triggered Buffs */
            triggered_buffs: components["schemas"]["ActiveBuffView"][];
        };
        /** IconographyCatalog */
        IconographyCatalog: {
            /** Elements */
            elements: {
                [key: string]: components["schemas"]["IconographyElement"];
            };
            /** Level Labels */
            level_labels: string[];
            /** Species */
            species: components["schemas"]["IconographySpecies"][];
        };
        /** IconographyElement */
        IconographyElement: {
            element_id: components["schemas"]["Element"];
            /** Max Element Attrs */
            max_element_attrs: {
                [key: string]: number;
            };
            /** Pet Count */
            pet_count: number;
            /** Pet Ids */
            pet_ids: number[];
        };
        /** IconographyElementTotals */
        "IconographyElementTotals-Input": {
            /**
             * Atk
             * @default 0
             */
            atk?: number;
            /**
             * Def
             * @default 0
             */
            def_?: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp?: number;
        };
        /** IconographyElementTotals */
        "IconographyElementTotals-Output": {
            /**
             * Atk
             * @default 0
             */
            atk: number;
            /**
             * Def
             * @default 0
             */
            def_: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp: number;
        };
        /** IconographySpecies */
        IconographySpecies: {
            /** Element By Level */
            element_by_level: {
                [key: string]: {
                    [key: string]: number;
                };
            };
            first_element: components["schemas"]["Element"];
            /** Max Level */
            max_level: number;
            /** Name */
            name: string;
            /** Pet Id */
            pet_id: number;
            /** Single By Level */
            single_by_level: {
                [key: string]: {
                    [key: string]: number;
                };
            };
        };
        /** IconographySummary */
        IconographySummary: {
            /** Default Level */
            default_level: number;
            /** Element Count */
            element_count: number;
            /** Element Total Count */
            element_total_count: number;
            /**
             * Mode
             * @enum {string}
             */
            mode: "by_species" | "direct_totals";
            /** Pet Override Count */
            pet_override_count: number;
        };
        JsonValue: unknown;
        /** KiboBuildConfig */
        "KiboBuildConfig-Input": {
            /**
             * Enable Factors
             * @default true
             */
            enable_factors?: boolean;
            /** Factors */
            factors?: {
                [key: string]: number | string;
            };
            /**
             * Favorability
             * @default 10
             */
            favorability?: number;
            /**
             * In Party
             * @default true
             */
            in_party?: boolean;
            /**
             * Level
             * @default 100
             */
            level?: number;
            /**
             * Link Decay Ratio
             * @default 0
             */
            link_decay_ratio?: number;
            /** Pet Id */
            pet_id: number | string;
            /** Potentials */
            potentials?: {
                [key: string]: ("F" | "E" | "D" | "C" | "B" | "A" | "S" | "SS" | "SSS") | number;
            };
            /**
             * Starsoul Stage
             * @default 0
             */
            starsoul_stage?: number;
        };
        /** KiboBuildConfig */
        "KiboBuildConfig-Output": {
            /**
             * Enable Factors
             * @default true
             */
            enable_factors: boolean;
            /** Factors */
            factors: {
                [key: string]: number | string;
            };
            /**
             * Favorability
             * @default 10
             */
            favorability: number;
            /**
             * In Party
             * @default true
             */
            in_party: boolean;
            /**
             * Level
             * @default 100
             */
            level: number;
            /**
             * Link Decay Ratio
             * @default 0
             */
            link_decay_ratio: number;
            /** Pet Id */
            pet_id: number | string;
            /** Potentials */
            potentials: {
                [key: string]: ("F" | "E" | "D" | "C" | "B" | "A" | "S" | "SS" | "SSS") | number;
            };
            /**
             * Starsoul Stage
             * @default 0
             */
            starsoul_stage: number;
        };
        /** KiboFactorResult */
        KiboFactorResult: {
            /**
             * Classification
             * @enum {string}
             */
            classification: "static" | "trigger" | "hybrid" | "descriptive";
            /** Description */
            description: string;
            /** Dna Id */
            dna_id: number;
            /** Family Root Id */
            family_root_id: number;
            /** Name */
            name: string;
        };
        /** KiboIconographyBonus */
        KiboIconographyBonus: {
            /** Effective Total */
            effective_total: {
                [key: string]: number;
            };
            /** Element */
            element: {
                [key: string]: number;
            };
            first_element: components["schemas"]["Element"];
            /** Level */
            level: number;
            /** Pet Id */
            pet_id: number;
            /** Single */
            single: {
                [key: string]: number;
            };
            /** Total */
            total: {
                [key: string]: number;
            };
        };
        /** KiboIconographyConfig */
        "KiboIconographyConfig-Input": {
            /**
             * Default Level
             * @default 0
             */
            default_level?: number;
            /** Element Levels */
            element_levels?: {
                [key: string]: number;
            };
            /** Element Totals */
            element_totals?: {
                [key: string]: components["schemas"]["IconographyElementTotals-Input"];
            };
            /**
             * Mode
             * @default by_species
             * @enum {string}
             */
            mode?: "by_species" | "direct_totals";
            /** Pet Overrides */
            pet_overrides?: {
                [key: string]: number;
            };
        };
        /** KiboIconographyConfig */
        "KiboIconographyConfig-Output": {
            /**
             * Default Level
             * @default 0
             */
            default_level: number;
            /** Element Levels */
            element_levels: {
                [key: string]: number;
            };
            /** Element Totals */
            element_totals: {
                [key: string]: components["schemas"]["IconographyElementTotals-Output"];
            };
            /**
             * Mode
             * @default by_species
             * @enum {string}
             */
            mode: "by_species" | "direct_totals";
            /** Pet Overrides */
            pet_overrides: {
                [key: string]: number;
            };
        };
        /** KiboPresetDocument */
        KiboPresetDocument: {
            config: components["schemas"]["KiboBuildConfig-Output"];
            /** Name */
            name: string;
            /** Yaml Text */
            yaml_text: string;
        };
        /** KiboPresetSummary */
        KiboPresetSummary: {
            /** Conflict */
            conflict: boolean;
            crown_aptitude: components["schemas"]["CrownAptitude"];
            /** Factor Count */
            factor_count: number;
            /** Favorability */
            favorability: number;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Pet Id */
            pet_id: number;
            /** Pet Name */
            pet_name: string;
            /** Protected */
            protected: boolean;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /** Starsoul Stage */
            starsoul_stage: number;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** KiboRecord */
        KiboRecord: {
            /** Attrrecommend */
            attrRecommend: number[];
            /** Elements */
            elements: components["schemas"]["Element"][];
            /** Has Species Template */
            has_species_template: boolean;
            /** Id */
            id: number;
            /** Isbattle */
            isBattle: boolean;
            /** Name */
            name: string;
            /** Petrare */
            petrare: number;
            /** Petstage */
            petStage: number;
            /** Playable */
            playable: boolean;
            /** Starsoul Max Stage */
            starsoul_max_stage: number;
            /** Starsoul Node Count */
            starsoul_node_count: number;
            /**
             * Starsoul Style
             * @enum {string}
             */
            starsoul_style: "" | "超限特化" | "暴击破韧";
            /** Starsoulid */
            starsoulId: number;
        };
        /** KiboStaticResult */
        KiboStaticResult: {
            /** Active Skill Bonus */
            active_skill_bonus: number;
            /** Factors */
            factors: {
                [key: string]: components["schemas"]["KiboFactorResult"];
            };
            /** Favorability */
            favorability: number;
            /** Hero Bonus */
            hero_bonus: {
                [key: string]: number;
            };
            /** In Party */
            in_party: boolean;
            /** Inheritance Ratio */
            inheritance_ratio: number;
            /** Name */
            name: string;
            out_modifiers: components["schemas"]["Stage2Modifiers"];
            /** Pet Id */
            pet_id: number;
            stage1: components["schemas"]["Stage1Bucket"];
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** KiboStepView */
        KiboStepView: {
            /** Active Factors And Skills */
            active_factors_and_skills: string[];
            /** Active Kibo */
            active_kibo: string;
            /** Auto Skill Cds */
            auto_skill_cds: {
                [key: string]: number;
            };
            /**
             * Auto Skill Mode
             * @enum {string}
             */
            auto_skill_mode: "AUTO_CD" | "OFF";
            /** Passive Stacks */
            passive_stacks: {
                [key: string]: number;
            };
            /** Pending Parallel Hits */
            pending_parallel_hits: number;
            stage3_live: components["schemas"]["Stage3Stats"];
        };
        /** LegalityWarning */
        LegalityWarning: {
            /** Action */
            action: string;
            /** Actor */
            actor: string;
            /** Code */
            code: string;
            /** Energy */
            energy: number | null;
            /** Energy Cost */
            energy_cost: number | null;
            /** Message */
            message: string;
            /** Original Step */
            original_step: number;
            /** Remaining Cd Sec */
            remaining_cd_sec: number | null;
            /** Round */
            round: number | null;
        };
        /** LoopLegality */
        LoopLegality: {
            /** Period Rounds */
            period_rounds: number | null;
            /** Period Start Round */
            period_start_round: number | null;
            /** Rounds Checked */
            rounds_checked: number;
            /**
             * Status
             * @enum {string}
             */
            status: "closed" | "failed" | "undetermined";
        };
        /** OutFlat */
        OutFlat: {
            /**
             * Break Eff
             * @default 0
             */
            break_eff: number;
            /**
             * Break Value
             * @default 0
             */
            break_value: number;
            /**
             * Cri
             * @default 0
             */
            cri: number;
            /**
             * Cri Dmg
             * @default 0
             */
            cri_dmg: number;
            /**
             * Def Pen Pct
             * @default 0
             */
            def_pen_pct: number;
            /**
             * Dmg Down
             * @default 0
             */
            dmg_down: number;
            /**
             * Dmg Up
             * @default 0
             */
            dmg_up: number;
            /** Elem Dmg Down */
            elem_dmg_down: {
                [key: string]: number;
            };
            /** Elem Dmg Up */
            elem_dmg_up: {
                [key: string]: number;
            };
            /**
             * Extra Atk
             * @default 0
             */
            extra_atk: number;
            /**
             * Extra Def
             * @default 0
             */
            extra_def: number;
            /**
             * Extra Mastery
             * @default 0
             */
            extra_mastery: number;
            /**
             * Extra Max Hp
             * @default 0
             */
            extra_max_hp: number;
            /**
             * Heal Up
             * @default 0
             */
            heal_up: number;
            /**
             * Mastery Cr
             * @default 0
             */
            mastery_cr: number;
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Skill Cd Down
             * @default 0
             */
            skill_cd_down: number;
            /**
             * Sp Get Up
             * @default 0
             */
            sp_get_up: number;
        };
        /** OutPercent */
        OutPercent: {
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Per Atk
             * @default 0
             */
            per_atk: number;
            /**
             * Per Def
             * @default 0
             */
            per_def: number;
            /**
             * Per Mastery
             * @default 0
             */
            per_mastery: number;
            /**
             * Per Max Hp
             * @default 0
             */
            per_max_hp: number;
        };
        /** PanelDifference */
        PanelDifference: {
            hero: components["schemas"]["PanelStats"];
            kibo: components["schemas"]["PanelStats"];
        };
        /**
         * PanelDisplay
         * @description Integer UI values. Ratio fields use basis points.
         */
        PanelDisplay: {
            /**
             * Atk
             * @default 0
             */
            atk: number;
            /**
             * Break Eff
             * @default 0
             */
            break_eff: number;
            /**
             * Break Value
             * @default 0
             */
            break_value: number;
            /**
             * Cri
             * @default 0
             */
            cri: number;
            /**
             * Cri Dmg
             * @default 0
             */
            cri_dmg: number;
            /**
             * Def
             * @default 0
             */
            def_: number;
            /**
             * Def Pen Pct
             * @default 0
             */
            def_pen_pct: number;
            /**
             * Dmg Down
             * @default 0
             */
            dmg_down: number;
            /**
             * Dmg Up
             * @default 0
             */
            dmg_up: number;
            /** Elem Dmg Down */
            elem_dmg_down: {
                [key: string]: number;
            };
            /** Elem Dmg Up */
            elem_dmg_up: {
                [key: string]: number;
            };
            /**
             * Heal Up
             * @default 0
             */
            heal_up: number;
            /**
             * Mastery
             * @default 0
             */
            mastery: number;
            /**
             * Mastery Cr
             * @default 0
             */
            mastery_cr: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp: number;
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Skill Cd Down
             * @default 0
             */
            skill_cd_down: number;
            /**
             * Sp Get Up
             * @default 0
             */
            sp_get_up: number;
        };
        /** PanelResponse */
        PanelResponse: {
            /** Conversions */
            conversions: components["schemas"]["ConversionSpec"][];
            global_summary: components["schemas"]["GlobalBonusSummary"];
            /** Slot Extras */
            slot_extras: components["schemas"]["SlotExtras"][];
            /** Slots */
            slots: components["schemas"]["UnitBuildSnapshot"][];
            /** Team Unique Conflicts */
            team_unique_conflicts: {
                [key: string]: number[];
            };
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** PanelStats */
        PanelStats: {
            /**
             * Atk
             * @default 0
             */
            atk: number;
            /**
             * Break Eff
             * @default 0
             */
            break_eff: number;
            /**
             * Break Value
             * @default 0
             */
            break_value: number;
            /**
             * Cri
             * @default 0
             */
            cri: number;
            /**
             * Cri Dmg
             * @default 0
             */
            cri_dmg: number;
            /**
             * Def
             * @default 0
             */
            def_: number;
            /**
             * Def Pen Pct
             * @default 0
             */
            def_pen_pct: number;
            /**
             * Dmg Down
             * @default 0
             */
            dmg_down: number;
            /**
             * Dmg Up
             * @default 0
             */
            dmg_up: number;
            /** Elem Dmg Down */
            elem_dmg_down: {
                [key: string]: number;
            };
            /** Elem Dmg Up */
            elem_dmg_up: {
                [key: string]: number;
            };
            /**
             * Heal Up
             * @default 0
             */
            heal_up: number;
            /**
             * Mastery
             * @default 0
             */
            mastery: number;
            /**
             * Mastery Cr
             * @default 0
             */
            mastery_cr: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp: number;
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Skill Cd Down
             * @default 0
             */
            skill_cd_down: number;
            /**
             * Sp Get Up
             * @default 0
             */
            sp_get_up: number;
        };
        /** ParallelEventRecord */
        ParallelEventRecord: {
            /** Action */
            action: string;
            /**
             * Dmg
             * @default 0
             */
            dmg: number;
            /** Slot */
            slot: number;
            /** Source */
            source: string;
            /** T */
            t: number | null;
            /** Type */
            type: string;
        };
        /** PartySlotConfig */
        "PartySlotConfig-Input": {
            equips?: components["schemas"]["EquipLoadoutConfig-Input"];
            hero: components["schemas"]["HeroBuildConfig-Input"];
            kibo?: components["schemas"]["KiboBuildConfig-Input"] | null;
            soulessence?: components["schemas"]["SoulessenceBuildConfig-Input"] | null;
        };
        /** PartySlotConfig */
        "PartySlotConfig-Output": {
            equips: components["schemas"]["EquipLoadoutConfig-Output"];
            hero: components["schemas"]["HeroBuildConfig-Output"];
            kibo: components["schemas"]["KiboBuildConfig-Output"] | null;
            soulessence: components["schemas"]["SoulessenceBuildConfig-Output"] | null;
        };
        /** PoiseView */
        PoiseView: {
            /** Break Count */
            break_count: number;
            /** Break Rem Sec */
            break_rem_sec: number | null;
            /** Current */
            current: number;
            /** Max */
            max: number;
            /** Pct */
            pct: number;
            /**
             * Status
             * @enum {string}
             */
            status: "NORMAL" | "STAGE1_COMBO" | "CRITICAL_EXECUTE" | "BROKEN";
        };
        /** PotentialRecord */
        PotentialRecord: {
            /** Intera */
            InterA: number;
            /** Interb */
            InterB: number;
            /** Kiboduelintera */
            kiboDuelInterA: number;
            /** Kiboduelinterb */
            kiboDuelInterB: number;
            /** Nextattrval */
            nextAttrVal: number;
            /** Nextexpval */
            nextExpVal: number;
        };
        /** PreprocessReport */
        PreprocessReport: {
            /** Annotated Steps */
            annotated_steps: components["schemas"]["AnnotatedStep"][];
            /** Combo Windows */
            combo_windows: components["schemas"]["ComboWindow"][];
            /** Expanded Script */
            expanded_script: string;
            legality: components["schemas"]["RotationLegality"] | null;
            /** Warnings */
            warnings: string[];
        };
        /** PresetErrorSummary */
        PresetErrorSummary: {
            /** Conflict */
            conflict: boolean;
            /** Error */
            error: string;
            /** Name */
            name: string;
            /** Protected */
            protected: boolean;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * Profession
         * @enum {integer}
         */
        Profession: 1 | 2 | 3 | 4 | 5;
        /** ProfessionRecord */
        ProfessionRecord: {
            /** Desc */
            desc: string;
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /** QualityRecord */
        QualityRecord: {
            /** Multiplier */
            multiplier: number;
            /** Name */
            name: string;
            /** Value */
            value: number;
        };
        /** RotationConfig */
        "RotationConfig-Input": {
            /**
             * Ai Gap Sec
             * @default 0.5
             */
            ai_gap_sec?: number;
            /** Combo Insertions */
            combo_insertions?: number[];
            /**
             * Crit Mode
             * @default expected
             * @enum {string}
             */
            crit_mode?: "expected" | "crit" | "non_crit" | "random";
            enemy?: components["schemas"]["EnemyBuildConfig-Input"];
            /**
             * Include Kibo Damage
             * @default true
             */
            include_kibo_damage?: boolean;
            /**
             * Initial Slot
             * @default 1
             */
            initial_slot?: number;
            /**
             * Kibo Auto Skill Mode
             * @default AUTO_CD
             * @enum {string}
             */
            kibo_auto_skill_mode?: "AUTO_CD" | "OFF";
            /** Script */
            script: string;
            /** Slot Count */
            slot_count?: (1 | 2 | 3) | null;
            /**
             * Timing Mode
             * @default timed
             * @enum {string}
             */
            timing_mode?: "timed" | "step";
        };
        /** RotationConfig */
        "RotationConfig-Output": {
            /**
             * Ai Gap Sec
             * @default 0.5
             */
            ai_gap_sec: number;
            /** Combo Insertions */
            combo_insertions: number[];
            /**
             * Crit Mode
             * @default expected
             * @enum {string}
             */
            crit_mode: "expected" | "crit" | "non_crit" | "random";
            enemy: components["schemas"]["EnemyBuildConfig-Output"];
            /**
             * Include Kibo Damage
             * @default true
             */
            include_kibo_damage: boolean;
            /**
             * Initial Slot
             * @default 1
             */
            initial_slot: number;
            /**
             * Kibo Auto Skill Mode
             * @default AUTO_CD
             * @enum {string}
             */
            kibo_auto_skill_mode: "AUTO_CD" | "OFF";
            /** Script */
            script: string;
            /** Slot Count */
            slot_count: (1 | 2 | 3) | null;
            /**
             * Timing Mode
             * @default timed
             * @enum {string}
             */
            timing_mode: "timed" | "step";
        };
        /** RotationEnemyResponse */
        RotationEnemyResponse: {
            enemy_poise_profile: components["schemas"]["EnemyPoiseProfile"];
            /**
             * Enemy Type
             * @enum {integer}
             */
            enemy_type: 1 | 2 | 3;
            /** Level */
            level: number;
            /** Name */
            name: string;
        };
        /** RotationFactorComparison */
        RotationFactorComparison: {
            disabled: components["schemas"]["RotationResult"];
            /** Dps Delta */
            dps_delta: number | null;
            enabled: components["schemas"]["RotationResult"];
            /** Total Damage Delta */
            total_damage_delta: number;
        };
        /** RotationInput */
        RotationInput: {
            /**
             * Initial Slot
             * @default 1
             */
            initial_slot?: number;
            /** Script */
            script: string;
            /**
             * Slot Count
             * @default 3
             */
            slot_count?: number;
        };
        /** RotationIssue */
        RotationIssue: {
            /** Column */
            column: number;
            /** End */
            end: number;
            /** Line */
            line: number;
            /** Message */
            message: string;
            /** Start */
            start: number;
            /** Step */
            step: number;
            /** Text */
            text: string;
        };
        /** RotationLegality */
        RotationLegality: {
            loop: components["schemas"]["LoopLegality"] | null;
            /** Warnings */
            warnings: components["schemas"]["LegalityWarning"][];
        };
        /** RotationLoop */
        RotationLoop: {
            /** End Step */
            end_step: number;
            /** Start Step */
            start_step: number;
        };
        /** RotationPresetDocument */
        RotationPresetDocument: {
            config: components["schemas"]["RotationConfig-Output"];
            /** Name */
            name: string;
            summary: components["schemas"]["RotationPresetSummary"];
            /** Yaml Text */
            yaml_text: string;
        };
        /** RotationPresetSummary */
        RotationPresetSummary: {
            /** Combo Count */
            combo_count: number;
            /** Conflict */
            conflict: boolean;
            /**
             * Crit Mode
             * @enum {string}
             */
            crit_mode: "expected" | "crit" | "non_crit" | "random";
            /** Enemy Id */
            enemy_id: number | null;
            /** Enemy Level */
            enemy_level: number;
            /** Enemy Name */
            enemy_name: string;
            enemy_poise_profile: components["schemas"]["EnemyPoiseProfile"];
            /**
             * Enemy Type
             * @enum {integer}
             */
            enemy_type: 1 | 2 | 3;
            /** Has Combo */
            has_combo: boolean;
            /** Include Kibo Damage */
            include_kibo_damage: boolean;
            /** Initial Slot */
            initial_slot: number;
            /**
             * Kibo Auto Skill Mode
             * @enum {string}
             */
            kibo_auto_skill_mode: "AUTO_CD" | "OFF";
            /** Name */
            name: string;
            /** Protected */
            protected: boolean;
            /** Script Preview */
            script_preview: string;
            /**
             * Slot Count
             * @enum {integer}
             */
            slot_count: 1 | 2 | 3;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /** Step Count */
            step_count: number;
            /**
             * Timing Mode
             * @enum {string}
             */
            timing_mode: "timed" | "step";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** RotationRequest */
        RotationRequest: {
            config: components["schemas"]["RotationConfig-Input"];
            team: components["schemas"]["TeamBuildConfig-Input"];
        };
        /** RotationResult */
        RotationResult: {
            /** Expanded Script */
            expanded_script: string;
            legality: components["schemas"]["RotationLegality"] | null;
            /** Steps */
            steps: components["schemas"]["StepSnapshot"][];
            summary: components["schemas"]["RotationSummary"];
            /** Warnings */
            warnings: string[];
        };
        /** RotationSegmentDps */
        RotationSegmentDps: {
            loop: components["schemas"]["SegmentDps"] | null;
            opening: components["schemas"]["SegmentDps"] | null;
            single_loop: components["schemas"]["SegmentDps"] | null;
        };
        /** RotationSummary */
        RotationSummary: {
            break_summary: components["schemas"]["BreakSummary"];
            /** Damage Shares */
            damage_shares: components["schemas"]["UnitDamageShare"][];
            /** Dps */
            dps: number | null;
            /** Duration Sec */
            duration_sec: number | null;
            enemy_poise_profile: components["schemas"]["EnemyPoiseProfile"];
            /** Kibo Dmg */
            kibo_dmg: number;
            /** Normal Dmg */
            normal_dmg: number;
            /** Overlimit Dmg */
            overlimit_dmg: number;
            segment_dps: components["schemas"]["RotationSegmentDps"] | null;
            /** Total Damage */
            total_damage: number;
            /** True Dmg */
            true_dmg: number;
        };
        /** RotationToken */
        RotationToken: {
            /** Active Slot */
            active_slot: number;
            /**
             * Cancel Intro
             * @default false
             */
            cancel_intro: boolean;
            /** Column */
            column: number;
            /** End */
            end: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "swap" | "attack" | "heavy" | "kibo" | "skill" | "combo" | "wait" | "unknown";
            /** Line */
            line: number;
            /** Seconds */
            seconds: number | null;
            /** Start */
            start: number;
            /** Step */
            step: number;
            /** Target Slot */
            target_slot: number | null;
            /** Text */
            text: string;
            /**
             * Valid
             * @default true
             */
            valid: boolean;
        };
        /** RotationValidationResponse */
        RotationValidationResponse: {
            /** Engine Ready */
            engine_ready: boolean;
            /** Errors */
            errors: components["schemas"]["RotationIssue"][];
            /** Initial Slot */
            initial_slot: number;
            loop: components["schemas"]["RotationLoop"] | null;
            summary: components["schemas"]["RotationValidationSummary"];
            /** Tokens */
            tokens: components["schemas"]["RotationToken"][];
            /** Valid */
            valid: boolean;
        };
        /** RotationValidationSummary */
        RotationValidationSummary: {
            /** Combo Count */
            combo_count: number;
            /** Q Count */
            q_count: number;
            /** Step Count */
            step_count: number;
            /** Swap Count */
            swap_count: number;
        };
        /** SegmentDps */
        SegmentDps: {
            /** Damage */
            damage: number;
            /** Dps */
            dps: number | null;
            /** Duration Sec */
            duration_sec: number;
        };
        /** SetRecord */
        SetRecord: {
            /** Descriptions */
            descriptions: {
                [key: string]: string;
            };
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Static */
            static: {
                [key: string]: number;
            };
        };
        /** SkillParameter */
        SkillParameter: {
            /** Element Id */
            element_id: number;
            /** Id */
            id: number;
            /** Override Duration */
            override_duration: number;
            /** Values */
            values: {
                [key: string]: number;
            };
        };
        /** SkillResponse */
        SkillResponse: {
            /** Damage Elements */
            damage_elements: components["schemas"]["Element"][];
            /** Description */
            description: string;
            /** Detail */
            detail: string;
            /** Display Multipliers */
            display_multipliers: string[];
            /** Display Names */
            display_names: string[];
            element: components["schemas"]["Element"];
            /** Element Code */
            element_code: number | null;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Parameters */
            parameters: components["schemas"]["SkillParameter"][];
            /** Skill Id */
            skill_id: number;
            /** Sub Skill Id */
            sub_skill_id: number;
        };
        /** SkillText */
        SkillText: {
            /** Description */
            description: string;
            /** Display Multipliers */
            display_multipliers: string[];
            /** Display Names */
            display_names: string[];
        };
        /** SkippedCombo */
        SkippedCombo: {
            /** Message */
            message: string;
            /** Original Step */
            original_step: number;
            /**
             * Reason
             * @enum {string}
             */
            reason: "f.skipped_no_poise" | "f.skipped_broken" | "f.skipped_normal" | "f.skipped_spent";
            /** Step Index */
            step_index: number;
        };
        /** SlotExtras */
        SlotExtras: {
            crown_aptitude: components["schemas"]["CrownAptitude"] | null;
            kibo_offline_stage1: components["schemas"]["Stage1Bucket"] | null;
        };
        /** SoulessenceBuildConfig */
        "SoulessenceBuildConfig-Input": {
            /**
             * Grade
             * @default 1
             */
            grade?: number;
            /**
             * Level
             * @default 100
             */
            level?: number;
            /** Soulessence Id */
            soulessence_id: number | string;
        };
        /** SoulessenceBuildConfig */
        "SoulessenceBuildConfig-Output": {
            /**
             * Grade
             * @default 1
             */
            grade: number;
            /**
             * Level
             * @default 100
             */
            level: number;
            /** Soulessence Id */
            soulessence_id: number | string;
        };
        /** SoulessencePassiveResult */
        SoulessencePassiveResult: {
            /** Description */
            description: string;
            /** Detail */
            detail: string;
            /** Display Multipliers */
            display_multipliers: string[];
            /** Display Names */
            display_names: string[];
            /** Name */
            name: string;
            /** Parameters */
            parameters: components["schemas"]["SkillParameter"][];
            /** Skill Id */
            skill_id: number;
            /** Skill Level */
            skill_level: number;
            /** Skilldesc */
            skillDesc: string;
            /** Skillparam */
            skillParam: string;
            /** Sub Skill Id */
            sub_skill_id: number;
        };
        /** SoulessenceStaticResult */
        SoulessenceStaticResult: {
            /** Name */
            name: string;
            out_modifiers: components["schemas"]["Stage2Modifiers"];
            /** Passive Active */
            passive_active: boolean;
            passive_parameters: components["schemas"]["SoulessencePassiveResult"];
            /** Soulessence Id */
            soulessence_id: number;
            stage1: components["schemas"]["Stage1Bucket"];
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** SoulRecord */
        SoulRecord: {
            /** Attribute */
            attribute: number;
            /** Id */
            id: number;
            /** Level100 */
            level100: {
                [key: string]: number;
            };
            /** Name */
            name: string;
            /** Passives */
            passives: {
                [key: string]: components["schemas"]["SkillText"];
            };
            /** Rarity */
            rarity: number;
            /** Validprofession */
            validProfession: number;
        };
        /** Stage1Bucket */
        Stage1Bucket: {
            /**
             * Atk
             * @default 0
             */
            atk: number;
            /**
             * Break Eff
             * @default 0
             */
            break_eff: number;
            /**
             * Break Value
             * @default 0
             */
            break_value: number;
            /**
             * Cri
             * @default 0
             */
            cri: number;
            /**
             * Cri Dmg
             * @default 0
             */
            cri_dmg: number;
            /**
             * Def
             * @default 0
             */
            def_: number;
            /**
             * Def Pen Pct
             * @default 0
             */
            def_pen_pct: number;
            /** Display Green Contributions */
            display_green_contributions: components["schemas"]["ContributionItem"][];
            /** Display Green Flat */
            display_green_flat: {
                [key: string]: number;
            };
            /**
             * Dmg Down
             * @default 0
             */
            dmg_down: number;
            /**
             * Dmg Up
             * @default 0
             */
            dmg_up: number;
            /** Elem Dmg Down */
            elem_dmg_down: {
                [key: string]: number;
            };
            /** Elem Dmg Up */
            elem_dmg_up: {
                [key: string]: number;
            };
            /**
             * Heal Up
             * @default 0
             */
            heal_up: number;
            /**
             * Mastery
             * @default 0
             */
            mastery: number;
            /**
             * Mastery Cr
             * @default 0
             */
            mastery_cr: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp: number;
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Skill Cd Down
             * @default 0
             */
            skill_cd_down: number;
            /**
             * Sp Get Up
             * @default 0
             */
            sp_get_up: number;
        };
        /** Stage2Modifiers */
        Stage2Modifiers: {
            /** Contributions */
            contributions: components["schemas"]["ContributionItem"][];
            out_flat: components["schemas"]["OutFlat"];
            out_pct: components["schemas"]["OutPercent"];
            /** Tagged Modifiers */
            tagged_modifiers: {
                [key: string]: {
                    [key: string]: number;
                };
            };
        };
        /** Stage2Panel */
        Stage2Panel: {
            live: components["schemas"]["PanelStats"];
            ui_green: components["schemas"]["PanelDisplay"];
            ui_total: components["schemas"]["PanelDisplay"];
            ui_white: components["schemas"]["PanelDisplay"];
        };
        /** Stage3Stats */
        Stage3Stats: {
            /**
             * Atk
             * @default 0
             */
            atk: number;
            /**
             * Be Restraint Bonus
             * @default 0
             */
            be_restraint_bonus: number;
            /**
             * Break Direct Dmg Up
             * @default 0
             */
            break_direct_dmg_up: number;
            /**
             * Break Dmg Up
             * @default 0
             */
            break_dmg_up: number;
            /**
             * Break Eff
             * @default 0
             */
            break_eff: number;
            /**
             * Break Value
             * @default 0
             */
            break_value: number;
            /**
             * Cri
             * @default 0
             */
            cri: number;
            /**
             * Cri Def
             * @default 0
             */
            cri_def: number;
            /**
             * Cri Dmg
             * @default 0
             */
            cri_dmg: number;
            /**
             * Cri Dmg Down
             * @default 0
             */
            cri_dmg_down: number;
            /**
             * Def
             * @default 0
             */
            def_: number;
            /**
             * Def Pen Flat
             * @default 0
             */
            def_pen_flat: number;
            /**
             * Def Pen Pct
             * @default 0
             */
            def_pen_pct: number;
            /**
             * Dmg Down
             * @default 0
             */
            dmg_down: number;
            /**
             * Dmg Up
             * @default 0
             */
            dmg_up: number;
            /** Elem Dmg Down */
            elem_dmg_down: {
                [key: string]: number;
            };
            /** Elem Dmg Up */
            elem_dmg_up: {
                [key: string]: number;
            };
            /** Elem Poise Taken Mult */
            elem_poise_taken_mult: {
                [key: string]: number;
            };
            /**
             * Heal Up
             * @default 0
             */
            heal_up: number;
            /**
             * Lifesteal
             * @default 0
             */
            lifesteal: number;
            /**
             * Mastery
             * @default 0
             */
            mastery: number;
            /**
             * Mastery Cr
             * @default 0
             */
            mastery_cr: number;
            /**
             * Max Hp
             * @default 0
             */
            max_hp: number;
            /** Other */
            other: {
                [key: string]: number;
            };
            /**
             * Poise Taken Mult
             * @default 1
             */
            poise_taken_mult: number;
            /**
             * Reflect
             * @default 0
             */
            reflect: number;
            /**
             * Restraint Bonus
             * @default 0
             */
            restraint_bonus: number;
            /**
             * Shield Strength
             * @default 0
             */
            shield_strength: number;
            /**
             * Skill Cd Down
             * @default 0
             */
            skill_cd_down: number;
            /**
             * Sp Get Up
             * @default 0
             */
            sp_get_up: number;
            /**
             * Suffer Heal Up
             * @default 0
             */
            suffer_heal_up: number;
        };
        /** StarGift */
        StarGift: {
            /** Attrs */
            attrs: {
                [key: string]: number;
            };
            /** Rank */
            rank: number;
            /** Rune Id */
            rune_id: number;
            /** Skills */
            skills: {
                [key: string]: number;
            };
        };
        /** StepSettlement */
        StepSettlement: {
            /** Breakdown */
            breakdown: components["schemas"]["DamageBreakdown"][];
            /**
             * Kibo Dmg
             * @default 0
             */
            kibo_dmg: number;
            /**
             * Normal Dmg
             * @default 0
             */
            normal_dmg: number;
            /**
             * Overlimit Dmg
             * @default 0
             */
            overlimit_dmg: number;
            /**
             * Poise Damage
             * @default 0
             */
            poise_damage: number;
            /**
             * Step Total Dmg
             * @default 0
             */
            step_total_dmg: number;
            /**
             * True Dmg
             * @default 0
             */
            true_dmg: number;
        };
        /** StepSnapshot */
        StepSnapshot: {
            /** Action */
            action: string;
            active_hero_state: components["schemas"]["HeroStepView"];
            /** Active Slot */
            active_slot: number;
            /** Combo Step After */
            combo_step_after: number;
            /** Duration Reason */
            duration_reason: string;
            enemy_state: components["schemas"]["EnemyStepView"];
            /** Events Log */
            events_log: string[];
            kibo_state: components["schemas"]["KiboStepView"] | null;
            /** Original Step */
            original_step: number;
            /** Parallel Events Settled */
            parallel_events_settled: components["schemas"]["ParallelEventRecord"][];
            /** Step Index */
            step_index: number;
            step_settlement: components["schemas"]["StepSettlement"];
            /** Team Marks After */
            team_marks_after: {
                [key: string]: number;
            };
            /** Time Range */
            time_range: [
                number,
                number
            ] | null;
        };
        /** TeamBuildConfig */
        "TeamBuildConfig-Input": {
            /** Enable Factors */
            enable_factors?: boolean | null;
            global_bonuses?: components["schemas"]["GlobalBonusConfig-Input"];
            /** Slots */
            slots: components["schemas"]["PartySlotConfig-Input"][];
        };
        /** TeamBuildConfig */
        "TeamBuildConfig-Output": {
            /** Enable Factors */
            enable_factors: boolean | null;
            global_bonuses: components["schemas"]["GlobalBonusConfig-Output"];
            /** Slots */
            slots: components["schemas"]["PartySlotConfig-Output"][];
        };
        /** TeamPresetDocument */
        TeamPresetDocument: {
            config: components["schemas"]["TeamBuildConfig-Output"];
            /** Name */
            name: string;
            /** Yaml Text */
            yaml_text: string;
        };
        /** TeamPresetSummary */
        TeamPresetSummary: {
            /** Conflict */
            conflict: boolean;
            /** Heroes */
            heroes: string[];
            /** Name */
            name: string;
            /** Protected */
            protected: boolean;
            /**
             * Source
             * @enum {string}
             */
            source: "builtin" | "user";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** TeamStaticSnapshot */
        TeamStaticSnapshot: {
            /** Conversions */
            conversions: components["schemas"]["ConversionSpec"][];
            global_summary: components["schemas"]["GlobalBonusSummary"];
            /** Slots */
            slots: components["schemas"]["UnitBuildSnapshot"][];
            /** Team Unique Conflicts */
            team_unique_conflicts: {
                [key: string]: number[];
            };
            /** Triggers */
            triggers: components["schemas"]["TriggerSpec"][];
            /** Warnings */
            warnings: string[];
        };
        /** TotemBonus */
        TotemBonus: {
            /** Attr Id */
            attr_id: number;
            /** Build Id */
            build_id: number;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Value */
            value: number;
        };
        /** TotemRecord */
        TotemRecord: {
            /** Build Id */
            build_id: number;
            /** Color */
            color: string;
            /** Desc */
            desc: string;
            element_id: components["schemas"]["Element"];
            /** Levels */
            levels: {
                [key: string]: components["schemas"]["AttributeValue"];
            };
            /** Max Level */
            max_level: number;
            /** Name */
            name: string;
        };
        /** TriggerSpec */
        TriggerSpec: {
            /**
             * Active
             * @default true
             */
            active: boolean;
            /** Condition */
            condition: {
                [key: string]: unknown;
            } | string | null;
            /** Effects */
            effects: (components["schemas"]["BuffSpec"] | components["schemas"]["ConversionSpec"])[];
            /**
             * Event
             * @enum {string}
             */
            event: "always_in_combat" | "on_enter" | "on_exit" | "on_cast" | "on_hit" | "on_crit" | "on_consume_mark" | "on_gain_mark" | "on_apply_mark" | "on_overlimit" | "on_break" | "on_heal" | "on_shield";
            /** Id */
            id: string;
            /** Name */
            name: string;
            /**
             * Notes
             * @default
             */
            notes: string;
            /** Source */
            source: string;
        };
        /** UnitBuildSnapshot */
        UnitBuildSnapshot: {
            equips: components["schemas"]["EquipStaticResult"];
            hero: components["schemas"]["HeroStaticResult"];
            hero_modifiers: components["schemas"]["Stage2Modifiers"];
            hero_panel: components["schemas"]["Stage2Panel"];
            hero_pre_kibo: components["schemas"]["Stage2Panel"];
            /** Inherited Live */
            inherited_live: {
                [key: string]: number;
            };
            /** Inherited Ui */
            inherited_ui: {
                [key: string]: number;
            };
            kibo: components["schemas"]["KiboStaticResult"] | null;
            kibo_panel: components["schemas"]["Stage2Panel"] | null;
            soulessence: components["schemas"]["SoulessenceStaticResult"] | null;
            stage1: components["schemas"]["Stage1Bucket"];
        };
        /** UnitDamageShare */
        UnitDamageShare: {
            /** Damage */
            damage: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "hero" | "kibo";
            /** Name */
            name: string;
            /** Ratio */
            ratio: number;
            /** Slot */
            slot: number;
        };
        /** YamlPresetInput */
        YamlPresetInput: {
            /** Config */
            config?: null;
            /** Yaml Text */
            yaml_text: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    get_catalog_api_catalog_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    health_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    get_skill_api_heroes__hero_id__skills__skill_id__get: {
        parameters: {
            query?: {
                level?: number;
            };
            header?: never;
            path: {
                hero_id: string;
                skill_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SkillResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_api_panel_compare_factors_post: {
        parameters: {
            query?: {
                include_offline?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeamBuildConfig-Input"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComparisonResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    evaluate_api_panel_evaluate_post: {
        parameters: {
            query?: {
                include_offline?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeamBuildConfig-Input"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PanelResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_presets_api_presets__kind__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                kind: "teams" | "heroes" | "kibos" | "globals" | "rotations";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": (components["schemas"]["TeamPresetSummary"] | components["schemas"]["HeroPresetSummary"] | components["schemas"]["KiboPresetSummary"] | components["schemas"]["GlobalPresetSummary"] | components["schemas"]["RotationPresetSummary"] | components["schemas"]["PresetErrorSummary"])[];
                };
            };
            /** @description Invalid or protected preset name */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_preset_api_presets__kind___name__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                kind: "teams" | "heroes" | "kibos" | "globals" | "rotations";
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeamPresetDocument"] | components["schemas"]["HeroPresetDocument"] | components["schemas"]["KiboPresetDocument"] | components["schemas"]["GlobalPresetDocument"] | components["schemas"]["RotationPresetDocument"];
                };
            };
            /** @description Invalid or protected preset name */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Preset not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    put_preset_api_presets__kind___name__put: {
        parameters: {
            query?: {
                create_only?: boolean;
            };
            header?: never;
            path: {
                kind: "teams" | "heroes" | "kibos" | "globals" | "rotations";
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ConfigPresetInput"] | components["schemas"]["YamlPresetInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeamPresetDocument"] | components["schemas"]["HeroPresetDocument"] | components["schemas"]["KiboPresetDocument"] | components["schemas"]["GlobalPresetDocument"] | components["schemas"]["RotationPresetDocument"];
                };
            };
            /** @description Invalid or protected preset name */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    delete_preset_api_presets__kind___name__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                kind: "teams" | "heroes" | "kibos" | "globals" | "rotations";
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Invalid or protected preset name */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Preset not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_rotation_api_rotation_compare_factors_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RotationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RotationFactorComparison"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    rotation_enemy_api_rotation_enemy_profile_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnemyBuildConfig-Input"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RotationEnemyResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    preprocess_api_rotation_preprocess_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RotationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PreprocessReport"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    simulate_api_rotation_simulate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RotationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RotationResult"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Registry or preset storage unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    validate_api_rotation_validate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RotationInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RotationValidationResponse"];
                };
            };
            /** @description Invalid input */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
}
