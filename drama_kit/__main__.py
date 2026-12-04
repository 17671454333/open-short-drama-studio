"""CLI entrypoint for open-short-drama-studio (`python -m drama_kit`)."""
import argparse
import json
from .gates import (
    validate_episode_outline,
    calculate_storyboard_budget,
    export_capcut_timeline_manifest,
    inspect_webgame_bundle,
    inspect_webgame_archive_manifest,
    inspect_audio_track_quality,
    inspect_caption_safe_zone,
    inspect_social_cover_card,
    inspect_character_anchor_pack,
    inspect_master_video_delivery,
    inspect_multishot_segment_cuts,
    inspect_tts_subtitle_alignment,
    inspect_scene_staging_plan,
    inspect_scene_prop_bible,
    inspect_series_paywall_pacing,
    inspect_game_release_readiness,
    inspect_interactive_branch_graph,
    inspect_native_shell_package,
    inspect_localization_dubbing_pack,
    inspect_asset_license_provenance,
    inspect_matrix_publish_manifest,
    inspect_monetization_iap_compliance,
    inspect_cloud_save_cdn_manifest,
    inspect_gpu_shader_texture_pack,
    inspect_accessibility_input_ergonomics,
    inspect_telemetry_privacy_anticheat,
    inspect_liveops_feature_flag_rollback,
    inspect_ugc_moderation_age_rating,
    inspect_supply_chain_reproducible_build,
)
from .storyboard_prompt import (
    standardize_shot_prompt,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Open Short-Drama & WebGame Studio CLI (Lite)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="Run end-to-end deterministic short-drama, prompt standardizer, audio gate & budget optimization demo")

    args = parser.parse_args()
    if args.cmd == "demo":
        sample_ep = {
            "beats": [
                {"type": "action", "is_hook": True, "desc": "Golden scale shatters in heavy rain"},
                {"type": "dialogue", "desc": "Confrontation at palace gate"},
            ],
            "dialogues": [
                {"speaker": "Lin", "text": "三十年河东，今日这把剑归我了！"},
                {"speaker": "Elder", "text": "你竟敢毁掉护宗大阵？"},
            ],
            "cliffhanger": "天幕裂开，万丈炎龙自云端俯冲而下！",
        }
        gate = validate_episode_outline(sample_ep)
        shots = [
            {"id": "S01", "category": "vfx", "duration_sec": 3.5, "dialogue": ""},
            {"id": "S02", "category": "climax", "duration_sec": 4.0, "speaker": "Lin", "dialogue": "三十年河东，今日这把剑归我了！"},
            {"id": "S03", "category": "close_up", "duration_sec": 3.0, "speaker": "Elder", "dialogue": "你竟敢毁掉护宗大阵？"},
            {"id": "S04", "category": "standard", "duration_sec": 3.5, "dialogue": ""},
        ]
        budget = calculate_storyboard_budget(shots)
        timeline = export_capcut_timeline_manifest(shots)
        sample_audio = {
            "has_audio": True,
            "channels": 2,
            "top5_sine_ratio": 0.08,
            "bgm_track": "ancient_suspense.wav",
            "has_speech": True,
            "speech_denoised": True,
            "sidechain_ducking": True,
        }
        audio_report = inspect_audio_track_quality(sample_audio)

        sample_shot_spec = {
            "shot_type": "Low-angle dramatic slow dolly in",
            "subject_anchor": "Young swordsman Lin wearing battle-torn obsidian armor with silver phoenix embroidery",
            "action_beat": "gripping ancient rune sword with right hand, eyes burning with determined wrath",
            "environment_lighting": "ruined cliff fortress under stormy dusk sky, lightning illuminating flying ash and rain",
            "cinematic_style": "shot on 35mm anamorphic lens, shallow depth of field, photorealistic 8k, moody teal and gold color grade",
        }
        prompt_report = standardize_shot_prompt(sample_shot_spec, model_target="minimax_h3")

        sample_captions = [
            {"text": "三十年河东，今日这把剑归我了！", "y_ratio": 0.75, "x_right_ratio": 0.65},
            {"text": "你竟敢毁掉护宗大阵？", "y_ratio": 0.75, "x_right_ratio": 0.55},
        ]
        safe_zone_report = inspect_caption_safe_zone(
            sample_captions,
            platform="weixin_channels",
            title="【星途漫剧】第一集：剑破苍穹惊变",
        )

        sample_cover = {
            "width": 1080,
            "height": 1440,
            "title": "剑破苍穹：逆天崛起",
            "title_y_ratio": 0.28,
            "has_ai_disclaimer": True,
        }
        cover_report = inspect_social_cover_card(
            sample_cover,
            platform="xiaohongshu",
            ratio_type="3:4",
        )

        sample_characters = [
            {
                "id": "Lin",
                "tier": "lead",
                "anchor_hash": "sha256:lin_v2",
                "clean_background": True,
                "views": {
                    "frontal_full": {},
                    "closeup": {"source_anchor_hash": "sha256:lin_v2"},
                    "side_90": {"source_anchor_hash": "sha256:lin_v2"},
                    "back": {"source_anchor_hash": "sha256:lin_v2"},
                },
            },
            {
                "id": "Elder",
                "tier": "supporting",
                "anchor_hash": "sha256:elder_v1",
                "clean_background": True,
                "views": {
                    "frontal_full": {},
                    "closeup": {"source_anchor_hash": "sha256:elder_v1"},
                },
            },
        ]
        anchor_report = inspect_character_anchor_pack(sample_characters, referenced_speakers=["Lin", "Elder"])
        master_report = inspect_master_video_delivery(
            {
                "pix_fmt": "yuv420p",
                "faststart_moov": True,
                "is_vfr": False,
                "fps": 30.0,
                "integrated_lufs": -14.1,
                "true_peak_dbtp": -1.5,
                "video_duration_sec": 14.0,
                "audio_duration_sec": 14.02,
                "leading_black_sec": 0.0,
            }
        )
        segment_report = inspect_multishot_segment_cuts(
            {
                "cuts": [
                    {
                        "start_sec": 0.0,
                        "duration_sec": 3.5,
                        "keyframe_ref": "Picture_1_Lin_Master",
                        "picture_refs": ["Picture_1_Lin_Master", "Picture_2_Cliff_Scene"],
                        "dialogue": "",
                    },
                    {
                        "start_sec": 3.5,
                        "duration_sec": 4.5,
                        "keyframe_ref": "Picture_3_Lin_Closeup",
                        "picture_refs": ["Picture_1_Lin_Master", "Picture_3_Lin_Closeup"],
                        "dialogue": "三十年河东，今日这把剑归我了！",
                    },
                    {
                        "start_sec": 8.0,
                        "duration_sec": 4.0,
                        "keyframe_ref": "Picture_4_Elder_Reaction",
                        "picture_refs": ["Picture_4_Elder_Reaction"],
                        "dialogue": "你竟敢毁掉护宗大阵？",
                    },
                ]
            }
        )

        archive_report = inspect_webgame_archive_manifest(
            {
                "files": [
                    {"path": "index.html", "size_bytes": 18_432},
                    {"path": "assets/hero.png", "size_bytes": 420_000},
                    {"path": "audio/bgm_loop.ogg", "size_bytes": 1_250_000},
                    {"path": "vendor/phaser.min.js", "size_bytes": 980_000},
                ],
                "referenced_assets": ["./assets/hero.png", "./audio/bgm_loop.ogg", "./vendor/phaser.min.js"],
                "requires_threads": False,
            },
            portal="bilibili_toy",
        )

        subtitle_align_report = inspect_tts_subtitle_alignment(
            {
                "has_burned_in_subtitles": False,
                "cues": [
                    {
                        "start_sec": 3.50,
                        "end_sec": 7.80,
                        "tts_start_sec": 3.52,
                        "tts_end_sec": 7.76,
                        "text": "三十年河东，今日这把剑归我了！",
                    },
                    {
                        "start_sec": 8.00,
                        "end_sec": 11.60,
                        "tts_start_sec": 8.04,
                        "tts_end_sec": 11.55,
                        "text": "你竟敢毁掉护宗大阵？",
                    },
                ],
            }
        )

        staging_report = inspect_scene_staging_plan(
            {
                "anchors": [
                    {"id": "altar_sword_pedestal", "x": 0.50, "y": 0.48},
                    {"id": "fortress_pillared_gate", "x": 0.50, "y": 0.24},
                ],
                "placements": [
                    {
                        "character": "Lin",
                        "anchor_id": "altar_sword_pedestal",
                        "side": "south",
                        "posture": "standing",
                        "facing": "north",
                    },
                    {
                        "character": "Elder",
                        "anchor_id": "fortress_pillared_gate",
                        "side": "south",
                        "posture": "standing",
                        "facing": "south",
                    },
                ],
                "camera_axis_locked": True,
                "extras_count": 4,
                "extras_zone": "outer cliff stairway perimeter",
            },
            expected_characters=["Lin", "Elder"],
        )

        art_bible_report = inspect_scene_prop_bible(
            {
                "scenes": [
                    {
                        "id": "cliff_fortress",
                        "visual_anchors": [
                            "broken obsidian sword altar",
                            "twin dragon stone pillars",
                            "iron chain suspension bridge",
                            "jagged basalt cliff edge",
                        ],
                        "empty_plate_prompt": "Wide architectural establishing shot of ruined cliffside obsidian fortress, twin dragon stone pillars, broken sword altar, uninhabited, no people, cinematic 8k",
                        "lighting_variants": {
                            "stormy_dusk": "dark storm clouds, lightning rim light, wet basalt reflections",
                            "blood_moon": "crimson moonlight through fog, cold cyan shadows",
                        },
                    }
                ],
                "props": [
                    {
                        "id": "ancient_rune_sword",
                        "prompt": "Ancient obsidian broadsword etched with glowing silver phoenix runes, no hands, unheld, isolated on pure white background, studio product lighting",
                        "scale_cm": 118.0,
                        "state_variants": {
                            "intact": "blade gleaming with unbroken silver rune circuit",
                            "shattered": "cracked obsidian blade with fractured glowing shards",
                        },
                    }
                ],
            },
            required_scene_usages=[{"scene_id": "cliff_fortress", "lighting": "stormy_dusk"}],
            required_prop_usages=[{"prop_id": "ancient_rune_sword", "state": "intact"}],
        )

        series_pacing_report = inspect_series_paywall_pacing(
            {
                "target_episode_sec": 90.0,
                "paywall_episode": 6,
                "lead_characters": ["Lin", "Elder"],
                "primary_scenes": ["cliff_fortress", "imperial_study", "sect_arena"],
                "episodes": [
                    {"ep": 1, "has_payoff": True, "cliffhanger_grade": 8.5, "duration_sec": 88.0},
                    {"ep": 2, "has_payoff": False, "cliffhanger_grade": 7.5, "duration_sec": 92.0},
                    {"ep": 3, "has_payoff": True, "cliffhanger_grade": 8.0, "duration_sec": 85.0},
                    {"ep": 4, "has_payoff": False, "cliffhanger_grade": 7.2, "duration_sec": 90.0},
                    {"ep": 5, "has_payoff": True, "cliffhanger_grade": 8.4, "duration_sec": 94.0},
                    {"ep": 6, "has_payoff": False, "cliffhanger_grade": 9.2, "duration_sec": 96.0, "is_paywall": True},
                ],
            }
        )

        game_readiness_report = inspect_game_release_readiness(
            {
                "subpackages_total_mb": 14.5,
                "cold_start_ms": 1450,
                "max_texture_px": 2048,
                "peak_draw_calls": 82,
                "has_audio": True,
                "audio_gesture_unlocked": True,
                "storage_keys": ["sword_sect:save_v1", "sword_sect:audio_prefs"],
                "scripts": ["js/bundle.min.js", "js/runtime.js"],
                "has_debug_overlay": False,
                "has_health_gaming_notice": True,
            },
            target="wechat_minigame",
        )

        interactive_branch_report = inspect_interactive_branch_graph(
            {
                "entry_node": "N01_Cliff_Confrontation",
                "nodes": [
                    {
                        "id": "N01_Cliff_Confrontation",
                        "timer_sec": 8.0,
                        "preload_targets": ["N02_Draw_Sword", "N03_Seal_Array"],
                        "choices": [
                            {"label": "拔剑强破护宗大阵", "target": "N02_Draw_Sword", "is_default": True},
                            {"label": "催动玄冰印反客为主", "target": "N03_Seal_Array"},
                        ],
                    },
                    {
                        "id": "N02_Draw_Sword",
                        "is_ending": True,
                    },
                    {
                        "id": "N03_Seal_Array",
                        "is_ending": True,
                    },
                ],
            }
        )

        native_shell_report = inspect_native_shell_package(
            {
                "app_id": "studio.xingtu.sword_sect_fmv",
                "signed": True,
                "debuggable": False,
                "keystore_type": "release",
                "devtools_enabled": False,
                "target_sdk": 35,
                "abis": ["arm64-v8a"],
                "permissions": ["INTERNET", "VIBRATE"],
                "icon_px": 512,
                "package_mb": 128.5,
            },
            platform="android_apk",
        )

        localization_report = inspect_localization_dubbing_pack(
            {
                "font_locales": ["en-US", "es-ES"],
                "glossary": {"林玄": "Lin Xuan", "护宗大阵": "Guardian Array"},
                "entries": [
                    {
                        "id": "D01",
                        "source": "林玄，这把剑归你了！",
                        "target": "Lin Xuan, this blade is yours now!",
                        "slot_duration_sec": 2.8,
                    },
                    {
                        "id": "UI01",
                        "source": "第 {ep} 集：击破护宗大阵",
                        "target": "Ep {ep}: Shatter the Guardian Array",
                        "slot_duration_sec": 0.0,
                    },
                ],
            },
            target_locale="en-US",
        )

        provenance_report = inspect_asset_license_provenance(
            {
                "steam_ai_disclosure": "Pre-generated character portraits, cliffside backgrounds, and voiceover tracks were created with studio-licensed AI tools and reviewed for originality.",
                "credits_text": "Sword Clash SFX by StudioFoley (CC-BY-4.0)",
                "assets": [
                    {
                        "id": "FONT_SUBTITLE",
                        "type": "font",
                        "font_family": "Noto Sans CJK SC",
                        "license_spdx": "OFL-1.1",
                        "ai_generated": False,
                        "sha256": "sha256:8f4e2b9a1c3d5e7f0011223344556677",
                    },
                    {
                        "id": "SFX_CLASH_01",
                        "type": "sfx",
                        "license_spdx": "CC-BY-4.0",
                        "attribution": "Sword Clash SFX by StudioFoley (CC-BY-4.0)",
                        "content_id_safe": True,
                        "ai_generated": False,
                        "sha256": "sha256:1a2b3c4d5e6f77889900aabbccddeeff",
                    },
                    {
                        "id": "KF_LIN_MASTER",
                        "type": "image",
                        "license_spdx": "Studio-Original",
                        "ai_generated": True,
                        "prompt_summary": "Original dark obsidian armored swordsman standing on basalt cliff",
                        "sha256": "sha256:99887766554433221100ffeeddccbbaa",
                    },
                ],
            },
            release_channel="steam",
        )

        matrix_publish_report = inspect_matrix_publish_manifest(
            {
                "title": "第1集：断剑重铸之日，护宗大阵谁敢拦我！",
                "description": "原创国风仙侠互动短剧，点击下方试玩同款御剑抉择小游戏。",
                "hashtags": ["#AI短剧", "#国风仙侠", "#互动影游", "#原创动画"],
                "source_watermark_clean": True,
                "collection_name": "断剑重铸录",
                "episode_index": 1,
                "scheduled_offset_min": 60,
                "toy_game_mount": {
                    "toy_slug": "sword-sect-trial",
                    "bvid": "BV1xx411c7mD",
                },
            },
            platform="bilibili",
        )

        monetization_iap_report = inspect_monetization_iap_compliance(
            {
                "episode_unlock_paywall": True,
                "real_name_auth_required": True,
                "minor_spending_cap_enforced": True,
                "restore_purchases_supported": True,
                "server_side_receipt_verify": True,
                "skus": [
                    {"sku_id": "season1.full_unlock", "price": 18.0, "kind": "season_pass"},
                    {"sku_id": "spirit_jade.pack60", "price": 6.0, "kind": "consumable"},
                ],
                "has_lootbox_or_gacha": False,
                "rewarded_ads": {
                    "enabled": True,
                    "cooldown_sec": 120,
                    "first_ad_delay_sec": 45,
                    "daily_cap": 10,
                    "no_fill_graceful_fallback": True,
                },
            },
            store="wechat_minigame",
        )

        cloud_save_cdn_report = inspect_cloud_save_cdn_manifest(
            {
                "cdn_assets": [
                    {
                        "id": "EP01_SEG01",
                        "type": "video",
                        "url": "https://cdn-main.xingtu-drama.com/episodes/ep01_seg01.9f8a7b6c.mp4",
                        "sri_sha256": "sha256-9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c",
                        "size_mb": 11.4,
                        "poster_frame_ready": True,
                        "byte_range_supported": True,
                    },
                    {
                        "id": "BUNDLE_CORE",
                        "type": "script",
                        "url": "https://cdn-main.xingtu-drama.com/js/runtime.4a3b2c1d.js",
                        "sri_sha256": "sha256-4a3b2c1d0e9f8a7b6c5d4e3f2a1b0c9d",
                        "size_mb": 0.85,
                    },
                ],
                "fallback_origins": ["https://cdn-backup.xingtu-drama.com"],
                "save_schema_version": 3,
                "migration_steps": [
                    {"from_version": 1, "to_version": 2},
                    {"from_version": 2, "to_version": 3},
                ],
                "max_save_payload_kb": 64.0,
                "integrity_hmac_enabled": True,
                "save_sample_fields": ["chapter_id", "unlocked_nodes", "affection_scores", "updated_at"],
            },
            target="wechat_minigame",
        )
        gpu_shader_texture_report = inspect_gpu_shader_texture_pack(
            {
                "texture_formats": ["astc", "etc2"],
                "estimated_vram_mb": 148.0,
                "npot_etc2_mipmaps": False,
                "shader_variant_count": 64,
                "pso_prewarm_bundled": True,
                "webgl_context_restore_handler": True,
                "pause_on_visibility_hidden": True,
                "target_fps": 60,
                "has_fmv_video_textures": True,
                "hw_video_decode_preferred": True,
                "shader_debug_symbols": False,
                "bundled_files": ["index.html", "assets/hero.ktx2", "shaders/pso_cache.bin"],
            },
            target="wechat_minigame",
        )
        accessibility_input_report = inspect_accessibility_input_ergonomics(
            {
                "peak_luminance_flash_hz": 2.4,
                "photosensitive_warning_splash": True,
                "reduce_flashing_vfx_toggle": True,
                "min_touch_target_px": 48,
                "min_touch_spacing_px": 12,
                "safe_area_inset_respected": True,
                "caption_contrast_ratio": 7.2,
                "color_only_qte_prompts": False,
                "has_branching_replay": True,
                "allow_skip_unlocked_nodes": True,
                "has_audio_critical_cues": True,
                "visual_sfx_captions_enabled": True,
            },
            target="wechat_minigame",
        )
        telemetry_privacy_report = inspect_telemetry_privacy_anticheat(
            {
                "privacy_consent_before_sdk_init": True,
                "account_deletion_entry_provided": True,
                "collected_telemetry_fields": ["session_id", "episode_id", "fps_bucket", "crash_stack_hash"],
                "crash_reporting_enabled": True,
                "symbols_uploaded_and_stripped_from_bundle": True,
                "max_events_per_minute": 24,
                "has_paid_or_ranked_progression": True,
                "monotonic_clock_drift_guard": True,
                "server_authoritative_progression_check": True,
                "offline_event_queue_cap_kb": 128.0,
                "personalized_tracking_disabled_for_minors": True,
            },
            target="wechat_minigame",
        )
        liveops_rollback_report = inspect_liveops_feature_flag_rollback(
            {
                "feature_flags_count": 6,
                "kill_switch_armed_for_new_modules": True,
                "local_default_fallbacks_bundled": True,
                "initial_canary_rollout_pct": 10.0,
                "canary_soak_minutes": 45,
                "crash_free_session_sla_pct": 99.6,
                "max_black_screen_abort_rate_pct": 0.25,
                "auto_rollback_on_sla_breach": True,
                "previous_stable_manifest_pinned": True,
                "review_mode_cloaking_detected": False,
                "review_and_production_manifest_parity": True,
                "remote_config_signature_verified": True,
                "remote_config_poll_interval_sec": 300,
            },
            target="wechat_minigame",
        )
        ugc_moderation_report = inspect_ugc_moderation_age_rating(
            {
                "has_user_text_input": True,
                "ai_npc_dialogue_enabled": True,
                "sync_text_moderation_api_wired": True,
                "bundled_offline_sensitive_lexicon": True,
                "system_prompt_immutable_delimiter": True,
                "output_post_moderation_screen": True,
                "max_user_input_chars": 120,
                "in_app_report_and_block_entry": True,
                "ai_interactive_output_watermark": True,
                "declared_age_rating": "12+",
                "content_descriptors": ["mild_fantasy_combat", "mild_suspense"],
                "allows_custom_image_upload": False,
            },
            target="wechat_minigame",
        )
        supply_chain_report = inspect_supply_chain_reproducible_build(
            {
                "lockfile_committed": True,
                "dependencies": [
                    {"name": "pixi.js", "version": "8.4.1"},
                    {"name": "howler", "version": "2.2.4"},
                ],
                "source_date_epoch_pinned": True,
                "deterministic_archive_order": True,
                "artifact_hash_reproducible": True,
                "sbom_generated": True,
                "sbom_format": "cyclonedx-1.5",
                "critical_vuln_count": 0,
                "high_vuln_count": 0,
                "has_wasm_or_native_addons": True,
                "binary_allowlist_hashes_verified": True,
                "native_binaries_signed": False,
                "raw_ci_env_passthrough": False,
                "dirty_worktree_build": False,
                "git_commit_sha": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
            },
            target="wechat_minigame",
        )

        print(
            json.dumps(
                {
                    "outline_gate": gate.__dict__,
                    "budget_optimizer": budget.__dict__,
                    "capcut_timeline_summary": {
                        "duration_sec": timeline["duration_sec"],
                        "video_clips": len(timeline["tracks"]["video"]),
                        "subtitles": len(timeline["tracks"]["subtitles"]),
                    },
                    "audio_gate": {
                        "passed": audio_report.passed,
                        "score": audio_report.score,
                        "violations": audio_report.violations,
                        "metrics": audio_report.metrics,
                    },
                    "storyboard_prompt_standardizer": {
                        "passed": prompt_report.passed,
                        "score": prompt_report.score,
                        "violations": prompt_report.violations,
                        "model_target": prompt_report.model_target,
                        "prompt_en": prompt_report.prompt_en,
                        "prompt_zh": prompt_report.prompt_zh,
                    },
                    "caption_safe_zone_gate": {
                        "passed": safe_zone_report.passed,
                        "score": safe_zone_report.score,
                        "violations": safe_zone_report.violations,
                        "platform": safe_zone_report.platform,
                        "metrics": safe_zone_report.metrics,
                    },
                    "social_cover_gate": {
                        "passed": cover_report.passed,
                        "score": cover_report.score,
                        "violations": cover_report.violations,
                        "platform": cover_report.platform,
                        "metrics": cover_report.metrics,
                    },
                    "character_anchor_gate": {
                        "passed": anchor_report.passed,
                        "score": anchor_report.score,
                        "violations": anchor_report.violations,
                        "metrics": anchor_report.metrics,
                    },
                    "master_delivery_gate": {
                        "passed": master_report.passed,
                        "score": master_report.score,
                        "violations": master_report.violations,
                        "metrics": master_report.metrics,
                    },
                    "multishot_segment_gate": {
                        "passed": segment_report.passed,
                        "score": segment_report.score,
                        "violations": segment_report.violations,
                        "metrics": segment_report.metrics,
                        "alignment_header": segment_report.alignment_header,
                    },
                    "webgame_archive_gate": {
                        "passed": archive_report.passed,
                        "score": archive_report.score,
                        "portal": archive_report.portal,
                        "violations": archive_report.violations,
                        "metrics": archive_report.metrics,
                    },
                    "tts_subtitle_alignment_gate": {
                        "passed": subtitle_align_report.passed,
                        "score": subtitle_align_report.score,
                        "violations": subtitle_align_report.violations,
                        "metrics": subtitle_align_report.metrics,
                    },
                    "scene_staging_gate": {
                        "passed": staging_report.passed,
                        "score": staging_report.score,
                        "violations": staging_report.violations,
                        "metrics": staging_report.metrics,
                        "opening_blocking_line": staging_report.opening_blocking_line,
                    },
                    "scene_prop_bible_gate": {
                        "passed": art_bible_report.passed,
                        "score": art_bible_report.score,
                        "violations": art_bible_report.violations,
                        "metrics": art_bible_report.metrics,
                    },
                    "series_paywall_pacing_gate": {
                        "passed": series_pacing_report.passed,
                        "score": series_pacing_report.score,
                        "violations": series_pacing_report.violations,
                        "metrics": series_pacing_report.metrics,
                    },
                    "game_release_readiness_gate": {
                        "passed": game_readiness_report.passed,
                        "score": game_readiness_report.score,
                        "target": game_readiness_report.target,
                        "violations": game_readiness_report.violations,
                        "metrics": game_readiness_report.metrics,
                    },
                    "interactive_branch_gate": {
                        "passed": interactive_branch_report.passed,
                        "score": interactive_branch_report.score,
                        "violations": interactive_branch_report.violations,
                        "metrics": interactive_branch_report.metrics,
                    },
                    "native_shell_package_gate": {
                        "passed": native_shell_report.passed,
                        "score": native_shell_report.score,
                        "platform": native_shell_report.platform,
                        "violations": native_shell_report.violations,
                        "metrics": native_shell_report.metrics,
                    },
                    "localization_dubbing_gate": {
                        "passed": localization_report.passed,
                        "score": localization_report.score,
                        "locale": localization_report.locale,
                        "violations": localization_report.violations,
                        "metrics": localization_report.metrics,
                    },
                    "asset_license_provenance_gate": {
                        "passed": provenance_report.passed,
                        "score": provenance_report.score,
                        "channel": provenance_report.channel,
                        "violations": provenance_report.violations,
                        "metrics": provenance_report.metrics,
                    },
                    "matrix_publish_manifest_gate": {
                        "passed": matrix_publish_report.passed,
                        "score": matrix_publish_report.score,
                        "platform": matrix_publish_report.platform,
                        "violations": matrix_publish_report.violations,
                        "metrics": matrix_publish_report.metrics,
                    },
                    "monetization_iap_gate": {
                        "passed": monetization_iap_report.passed,
                        "score": monetization_iap_report.score,
                        "store": monetization_iap_report.store,
                        "violations": monetization_iap_report.violations,
                        "metrics": monetization_iap_report.metrics,
                    },
                    "cloud_save_cdn_gate": {
                        "passed": cloud_save_cdn_report.passed,
                        "score": cloud_save_cdn_report.score,
                        "target": cloud_save_cdn_report.target,
                        "violations": cloud_save_cdn_report.violations,
                        "metrics": cloud_save_cdn_report.metrics,
                    },
                    "gpu_shader_texture_gate": {
                        "passed": gpu_shader_texture_report.passed,
                        "score": gpu_shader_texture_report.score,
                        "target": gpu_shader_texture_report.target,
                        "violations": gpu_shader_texture_report.violations,
                        "metrics": gpu_shader_texture_report.metrics,
                    },
                    "accessibility_input_gate": {
                        "passed": accessibility_input_report.passed,
                        "score": accessibility_input_report.score,
                        "target": accessibility_input_report.target,
                        "violations": accessibility_input_report.violations,
                        "metrics": accessibility_input_report.metrics,
                    },
                    "telemetry_privacy_anticheat_gate": {
                        "passed": telemetry_privacy_report.passed,
                        "score": telemetry_privacy_report.score,
                        "target": telemetry_privacy_report.target,
                        "violations": telemetry_privacy_report.violations,
                        "metrics": telemetry_privacy_report.metrics,
                    },
                    "liveops_feature_flag_rollback_gate": {
                        "passed": liveops_rollback_report.passed,
                        "score": liveops_rollback_report.score,
                        "target": liveops_rollback_report.target,
                        "violations": liveops_rollback_report.violations,
                        "metrics": liveops_rollback_report.metrics,
                    },
                    "ugc_moderation_age_rating_gate": {
                        "passed": ugc_moderation_report.passed,
                        "score": ugc_moderation_report.score,
                        "target": ugc_moderation_report.target,
                        "violations": ugc_moderation_report.violations,
                        "metrics": ugc_moderation_report.metrics,
                    },
                    "supply_chain_reproducible_gate": {
                        "passed": supply_chain_report.passed,
                        "score": supply_chain_report.score,
                        "target": supply_chain_report.target,
                        "violations": supply_chain_report.violations,
                        "metrics": supply_chain_report.metrics,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
