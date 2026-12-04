# 🎬 Open Short-Drama & WebGame Studio (`open-short-drama-studio`)

**English** · [简体中文](README.zh-CN.md)

[![CI](https://github.com/17671454333/open-short-drama-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/17671454333/open-short-drama-studio/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-success.svg)](pyproject.toml)

**Deterministic Quality Gates, Six-Segment Storyboard Prompt Standardizer, 85%-Credit-Saving Video Budget Optimizer, CapCut/JianYing Timeline Manifest Generator, HTML5 WebGame Pre-Flight Doctor & Studio BGM Audio Quality Gate for AI Creators.**

---

## ✨ Why `open-short-drama-studio`?

Most AI video & short-drama scripts fail before generation even starts: weak cold-open hooks, bloated 60-character dialogue lines that ruin TTS pacing, burning 100% of credits on 1080p Pro models for static talking heads, annoying synthetic sine-wave buzzer artifacts, unstructured chaotic prompts that morph character faces, and manual timeline dragging in CapCut/JianYing.

`open-short-drama-studio` provides **100% deterministic, zero-dependency Python engines** to validate scripts, structure 6-segment cinematic prompts, slash video generation costs by **80%+**, enforce studio audio standards, and generate microsecond-aligned CapCut track manifests.

### Core Modules (`drama_kit`)

1. **🎯 14-Point Episode Outline & Script Gate (`validate_episode_outline`)**:
   - Enforces **Cold-Open Hook within the first 3 beats** (`index 0..2`).
   - Enforces **$\le 35$ characters per dialogue line** for natural TTS lip-sync.
   - Verifies concrete episode cliffhangers and visual action beat density.
2. **🎨 Six-Segment Storyboard Prompt Standardizer (`standardize_shot_prompt`)**:
   - Standardizes raw scene descriptions into canonical 6-segment cinematic prompts: `[Shot Size & Movement] + [Subject Visual Anchor] + [Action & Micro-expression Beat] + [Environment & Lighting] + [Cinematic Style & Lens] + [Negative Exclusions]`.
   - Supports targeted presets for **MiniMax H3, Wan 2.1, Kling, and Midjourney**.
3. **💰 3-Tier Video Credit Blade Optimizer (`calculate_storyboard_budget`)**:
   - Routes VFX/empty scenery shots to monthly unlimited pools (`0` marginal credits), static gaze/dialogue to `480p Lite`, standard movement to `480p Standard`, and hard-caps expensive `Pro` models to $\le 2$ climax hero shots per episode.
   - Pairs `480p` cloud output with a deterministic **FFmpeg Lanczos + Unsharp + Dynamic Film-Grain (`noise=alls=6:allf=t+u`)** 1080p upscaling filter, cutting credit costs by **80%~86%**.
4. **✂️ CapCut / JianYing Microsecond Track Manifest (`export_capcut_timeline_manifest`)**:
   - Converts storyboard shots and speaker lines into microsecond-aligned (`1,000,000 us = 1s`) 9:16 vertical video & subtitle tracks ready for draft injection.
5. **🎮 HTML5 WebGame Portal Doctor (`inspect_webgame_bundle`)**:
   - Static pre-flight checker for AI-generated HTML5/Three.js games targeting **Bilibili Toy, Itch.io, CrazyGames, and WeChat Mini-Games** (blocks root-absolute `/assets/...` 404 traps, external CDN leaks, and missing mobile viewport tags).
6. **🎵 Studio Stereo Audio & Anti-Buzzer BGM Quality Gate (`inspect_audio_track_quality`)**:
   - Rejects synthetic pure sine/square-wave buzzer noise (73Hz, 110Hz, 146Hz, 220Hz, 432Hz) with monotonic ratios $> 0.42$.
   - Enforces stereo channel layouts and studio background music master tracks (`ancient_suspense`, `epic_climax`, `action_battle`, `modern_urban`, `tech_showcase`).
   - Generates production-grade vocal denoise (`highpass=f=85,afftdn=nf=-25`) and sidechain ducking filter chain to keep dialogues crystal clear over BGM.
7. **📱 Mobile 9:16 Caption & Title Safe-Zone Inspector (`inspect_caption_safe_zone`)**:
   - Enforces platform UI obstacle avoidance for vertical video across **Douyin, Kuaishou, WeChat Channels, Xiaohongshu, and TikTok** (top status bar `0..12%`, bottom title/progress scrubber `78%~80%..100%`, and right action buttons `82%..100%`).
   - Validates WeChat Channels 16-character single-line title constraint and subtitle line density ($\le 18$ characters) with automated title truncation and caption-splitting repair suggestions.
8. **🖼️ Multi-Platform Social Cover Compliance Gate (`inspect_social_cover_card`)**:
   - Validates aspect ratio & minimum resolution across `3:4` (Xiaohongshu), `9:16` (WeChat Channels/Douyin/TikTok), `16:9` (Bilibili/YouTube), and `1:1` (Bilibili Toy), plus headline length ($\le 14$ chars) and mandatory AI-generated content disclosure tags.
9. **🎭 Cross-Shot Character Anchor & Stale-View Gate (`inspect_character_anchor_pack`)**:
   - Enforces single-hop star reference topology (`frontal_full` master anchor $\to$ `closeup`, `side_90`, `back`) to eliminate multi-hop facial drift, detects stale derived views when master anchors are regenerated, and audits script speaker coverage.
10. **🎞️ Multi-Platform `-14 LUFS` MP4 Master Delivery Gate (`inspect_master_video_delivery`)**:
    - Pre-publish stream & loudness audit enforcing `-14.0 ± 2.5 LUFS` integrated loudness, `<= -1.0 dBTP` true-peak ceiling, `yuv420p` mobile decoder compatibility, front-loaded `+faststart` `moov` atom, constant frame rate (CFR) lip-sync integrity, A/V duration alignment (`<= 120ms`), and zero cold-open black frames (`<= 0.15s`), complete with one-click FFmpeg remastering arguments.
11. **🎬 Multi-Shot `<= 15s` Segment & Keyframe Cut-Point Gate (`inspect_multishot_segment_cuts`)**:
    - Deterministic pre-generation validator for MiniMax H3 `[Shot k]`, Seedance 2.0, and Omni Flash multi-cut segments: enforces `0.00s` master keyframe pinning, monotonic cut-point continuity, `[1.5s, 6.0s]` per-cut rhythm bounds, `<= 15.0s` single-pass duration ceiling, `<= 4` reference `Picture` slots, and `<= 4.8 chars/s` `<d>` lip-sync pacing.
12. **📦 Multi-Portal WebGame ZIP Release Archive Gate (`inspect_webgame_archive_manifest`)**:
    - Pre-upload ZIP manifest auditor for **Bilibili Toy, Itch.io, CrazyGames, and WeChat Mini-Games**: blocks nested wrapper directories (`dist/index.html`), Windows backslash ZIP entries, `.env` / `.git` / `.map` artifact leaks, portal MB ceilings (`4MB` WeChat main package, `50MB` Toy), Linux CDN case-mismatch asset 404s, and incompatible `SharedArrayBuffer` threaded WASM builds.
13. **🗣️ TTS Voiceover & Burned-In Subtitle Alignment Gate (`inspect_tts_subtitle_alignment`)**:
    - Pre-synthesis subtitle & audio sync auditor for CapCut/JianYing pipelines: blocks double-subtitle ghosting on raw AI plates with burned-in text (`has_burned_in_subtitles`), detects overlapping cue windows, `< 0.45s` flash cues, `> 0.25s` TTS voiceover drift, trailing vertical-caption punctuation (`，。、；`), and `> 6.5 chars/s` burst speed while emitting sanitized `cleaned_cues`.
14. **🧭 2D Top-Down Scene Staging & 180-Degree Axis Gate (`inspect_scene_staging_plan`)**:
    - Spatial blocking & anti-morphing auditor prior to storyboard keyframing: validates `[0.05, 0.95]` floorplane anchor coordinates, reconciles placed actors against script cast (`expected_characters`), blocks same-side slot collisions (`SAME_SIDE_COLLISION`) and `< 0.08` crowding (`PROXIMITY_CROWDING_RISK`), enforces 180-degree camera line-of-action locking and bounded `extras_zone` placement, and emits canonical `opening_blocking_line` prompts.
15. **🏛️ Empty-Plate Scene & Cutout Prop Art Bible Gate (`inspect_scene_prop_bible`)**:
    - Pre-generation environment & narrative prop consistency auditor: enforces `[3, 5]` invariant spatial visual anchors per scene, blocks human/crowd contamination in `empty_plate_prompt` (preventing frozen background ghost figures), blocks hand/grip limb artifacts on prop cutouts while requiring isolated pure-white backgrounds and `[0.5, 500.0]` cm physical scale references, and reconciles episode `(scene_id, lighting)` and `(prop_id, state)` dependencies.
16. **📈 Cross-Episode Series Paywall & Climax Pacing Gate (`inspect_series_paywall_pacing`)**:
    - Season-level retention & monetization auditor: enforces Golden 3-Episode Opening payoff delivery (`Ep 1..3`), blocks `> 3` consecutive climax-drought episodes (`PAYOFF_DROUGHT_GAP_EXCEEDED`), validates paywall conversion episodes (`cliffhanger_grade >= 8.0`, pre-paywall escalation on `Ep N-1`, zero premature arc resolution), enforces `target_episode_sec ± 15%` duration corridors, and caps lead cast (`<= 3`) and dynamic primary location sprawl.
17. **🕹️ Multi-Portal Game Runtime Performance & Compliance Gate (`inspect_game_release_readiness`)**:
    - Pre-release runtime & compliance auditor for **WeChat Mini-Games, Douyin Mini-Games, Bilibili Toy, TapTap, Itch.io, and CrazyGames**: enforces portal subpackage budgets (`30MB` WeChat/Douyin) and `<= 3000ms` cold-start latency, mobile WebGL `<= 2048px` texture & `<= 150` draw-call ceilings, `AudioContext.resume()` user-gesture unlock, `<game_slug>:` namespaced `localStorage` save keys (preventing cross-game iframe overwrite), `vConsole`/`eruda` debug probe stripping, and domestic 48-character Health Gaming Notice splash compliance.
18. **🔀 Interactive Drama & FMV Branching Narrative DAG Gate (`inspect_interactive_branch_graph`)**:
    - Pre-packaging state-machine & seamless video preload auditor for **Bilibili Interactive Video, Bilibili Toy, Steam/WeChat Interactive FMV Dramas, and Branching WebGames**: runs forward BFS to catch unreachable orphan clips (`UNREACHABLE_ORPHAN_NODE`), reverse BFS from `is_ending=True` nodes to catch inescapable loop traps (`INFINITE_TRAP_WITHOUT_ENDING`), blocks dangling choice targets & non-terminal dead ends, enforces `[2, 4]` 9:16 mobile choice bounds, `[4.0s, 20.0s]` countdown timers with `is_default=True` timeout fallbacks, and next-hop `preload_targets` coverage to prevent WebView decoder black-frame flashes.
19. **📱🖥️ Native Desktop `.exe` & Android `.apk` Shell Packaging Gate (`inspect_native_shell_package`)**:
    - Pre-submission build & signing auditor for **TapTap, Google Play, Steam, and Itch.io** native wrappers: blocks template bundle IDs (`com.example.*`, `org.godotengine.*`, `io.tauri.dev`), unsigned/debug keystores (`DEBUG_OR_UNSIGNED_RELEASE`), exposed production F12 DevTools (`DEVTOOLS_EXPOSED_IN_RELEASE`), outdated Android `target_sdk < 34`, missing 64-bit `arm64-v8a` ABIs, intrusive privacy permissions (`READ_CONTACTS`/`READ_SMS`/`ACCESS_FINE_LOCATION`), unsealed Windows `asar`/`pck` raw asset folders, missing `per_monitor_v2` High-DPI scaling manifests, and `< 512x512` store icons.
20. **🌍 Multi-Locale Overseas Short-Drama Dubbing & Game Localization Gate (`inspect_localization_dubbing_pack`)**:
    - Pre-synthesis localization & lip-sync auditor across `en-US`, `es-ES`, `pt-BR`, `id-ID`, `ja-JP`, `ko-KR`, and `ar-SA` for **ReelShort, DramaBox, TikTok, YouTube Shorts, and Steam**: blocks residual untranslated CJK Han leaks (`UNTRANSLATED_CJK_LEAK`), broken `{var}`/`%s` format placeholders (`PLACEHOLDER_TOKEN_MISMATCH`), cross-episode proper-noun glossary drift (`GLOSSARY_TERM_DRIFT`), single-line expansion overflow (`TRANSLATION_EXPANSION_OVERFLOW`), dubbing speed exceeding lip-sync windows (`LOCALIZED_DUB_PACE_EXCEEDED`), missing font glyph coverage (`FONT_LOCALE_COVERAGE_MISSING`), and disabled Arabic RTL layout (`RTL_BIDI_LAYOUT_DISABLED`).
21. **🛡️ Commercial Asset License Provenance & Steam/Platform AIGC Disclosure Gate (`inspect_asset_license_provenance`)**:
    - Pre-submission IP clearance & store compliance auditor for **Steam, YouTube, TikTok, ReelShort, Douyin, WeChat Channels, and TapTap**: blocks non-commercial or copyleft asset licenses (`CC-BY-NC`, `CC-BY-ND`, `GPL-3.0-only`, `NON_COMMERCIAL_OR_UNKNOWN_LICENSE`), unlicensed commercial system/foundry fonts (`Microsoft YaHei`, `方正`, `汉仪` without `commercial_font_proof=True`), YouTube/TikTok Content ID audio claim risks (`CONTENT_ID_CLAIM_RISK`), missing `CC-BY-4.0` credits attribution (`MISSING_REQUIRED_ATTRIBUTION`), residual trademarked IP or celebrity likeness prompt leaks (`PROTECTED_IP_OR_LIKENESS_LEAK`), missing SHA-256 asset checksums (`MISSING_ASSET_CHECKSUM`), and missing Valve `steam_ai_disclosure` or `platform_aigc_flag` declarations (`MISSING_PLATFORM_AI_DISCLOSURE`).
22. **🚀 Multi-Platform Matrix Publishing, Anti-Shadowban & Toy/Commerce Mount Gate (`inspect_matrix_publish_manifest`)**:
    - Pre-dispatch submission auditor across **Douyin, WeChat Channels, Xiaohongshu, Bilibili (+ Toy WebGame mount), YouTube, and TikTok**: enforces per-channel headline limits (`16` chars WeChat Channels, `20` Xiaohongshu, `30` Douyin), blocks unredacted local paths (`C:\...`, `/Users/...`), `localhost` URLs, emails, and phone numbers in public copy (`PUBLIC_METADATA_PII_OR_PATH_LEAK`), blocks competitor watermarks & cross-platform diversion shadowban words (`TRAFFIC_DIVERSION_OR_WATERMARK_TRAP`), checks hashtag ceilings & duplicates (`HASHTAG_QUOTA_OR_DUPLICATE_VIOLATION`), validates `[4, 12]` char WeChat commerce cart titles & Bilibili `toy_slug`/`BV` interactive WebGame bindings (`COMMERCE_OR_TOY_MOUNT_INVALID`), and reconciles `[15, 20160]` min scheduled offsets & serialized `第N集`/`Ep N` playlist continuity (`EPISODE_COLLECTION_INDEX_MISMATCH`).
23. **💳 IAP Monetization, Rewarded-Ad Cadence & Minor Anti-Addiction Compliance Gate (`inspect_monetization_iap_compliance`)**:
    - Pre-submission billing & ad-monetization auditor across **WeChat/Douyin Mini-Games, TapTap, Bilibili Toy, Google Play, App Store, and Steam**: enforces domestic real-name auth & minor spending caps (`MINOR_ANTI_ADDICTION_UNENFORCED`), validates SKU pricing, `restore_purchases_supported` for `non_consumable`/`season_pass` bundles, and rejects pre-checked auto-renew dark patterns (`IAP_SKU_PRICING_OR_RESTORE_TRAP`), blocks client-only receipt trust (`CLIENT_ONLY_RECEIPT_TRUST_RISK`), verifies `100%` lootbox/gacha odds tables & `<= 180` hard pity ceilings (`GACHA_PROBABILITY_DISCLOSURE_MISSING`), and enforces `>= 90s` rewarded-ad cooldowns, `>= 30s` cold-open ad-free windows, & no-fill graceful fallbacks (`REWARDED_AD_CADENCE_OR_FALLBACK_VIOLATION`).
24. **☁️ Cloud Save Schema Migration, Hot-Update CDN SRI & Byte-Range Streaming Gate (`inspect_cloud_save_cdn_manifest`)**:
    - Pre-release OTA & state-persistence auditor across **WeChat/Douyin Mini-Games, Bilibili Toy, iOS Safari H5, Android APK, and Steam**: enforces HTTPS immutable content-hashed URLs & SHA-256 Subresource Integrity digests (`CDN_HTTPS_HASH_OR_SRI_MISSING`), validates per-portal video chunk ceilings (`15MB~25MB`), `poster_frame_ready` anti-black-flash placeholders, & iOS WebKit / WebView HTTP `206` `byte_range_supported` compliance (`STREAMING_CHUNK_OR_POSTER_VIOLATION`), requires distinct multi-origin HTTPS CDN failover (`CDN_MULTI_ORIGIN_FALLBACK_MISSING`), verifies unbroken `v1 -> vN` forward save schema migrations (`SAVE_SCHEMA_MIGRATION_BROKEN`), and enforces cloud save KB quotas, HMAC anti-tamper signing, & PII/token field exclusion (`CLOUD_SAVE_QUOTA_INTEGRITY_OR_PII_RISK`).
25. **🎛️ Compressed Texture (ASTC/ETC2/BC7), Shader PSO Pre-Warm & WebGL Context-Loss Packaging Gate (`inspect_gpu_shader_texture_pack`)**:
    - Pre-packaging GPU memory, shader compilation & mobile lifecycle auditor across **WeChat Mini-Games, Bilibili Toy, iOS Safari H5, Android APK, and Steam PC**: enforces target hardware compressed texture formats (`astc` + `etc2` on mobile, `bc7` on Steam) & peak GPU VRAM ceilings (`TEXTURE_COMPRESSION_OR_VRAM_VIOLATION`), blocks shader variant explosions & missing PSO pre-warm caches that cause first-hit combat/cutscene freezes (`SHADER_VARIANT_OR_PSO_PREWARM_TRAP`), requires WebGL context-loss restoration & `visibilitychange` background pause handlers (`CONTEXT_LOSS_OR_VISIBILITY_LIFECYCLE_MISSING`), checks mobile thermal FPS caps & hardware FMV video decode (`THERMAL_FPS_OR_DECODER_FALLBACK_RISK`), and strips debug shader symbols & raw `.psd`/`.blend`/`.fbx` DCC authoring files (`RAW_DCC_SOURCE_OR_DEBUG_SHADER_LEAK`).
26. **♿ Photosensitive Flash Safety, 44px Touch Hitbox & Steam Deck Gamepad Accessibility Gate (`inspect_accessibility_input_ergonomics`)**:
    - Pre-submission accessibility & cross-device input ergonomics auditor across **WeChat Mini-Games, Bilibili Toy, iOS App Store, Steam Deck, and Steam PC**: enforces WCAG 2.3.1 / ITU-R BT.1702 `<= 3.0 Hz` photosensitive epilepsy flash limits or mandatory seizure warnings + VFX flash-reduction toggles (`PHOTOSENSITIVE_FLASH_HAZARD`), validates `>= 44px` mobile QTE/choice touch targets, `>= 8px` spacing & notch/home-indicator `safe-area-inset` avoidance (`TOUCH_HITBOX_OR_SAFE_INSET_VIOLATION`), requires full gamepad focus navigation, key remapping & controller-disconnect auto-pause on Steam Deck / PC (`CONTROLLER_NAVIGATION_OR_REMAP_MISSING`), checks `>= 4.5:1` WCAG AA caption contrast & non-color-only QTE prompts (`CAPTION_CONTRAST_OR_COLORBLIND_TRAP`), and enforces unlocked-node replay skip & visual `[SFX]` closed captions (`SKIP_REPLAY_OR_AUDIO_CUE_ACCESSIBILITY_GAP`).
27. **🔒 Telemetry Privacy Minimization, Stripped Crash Symbols & Anti-Cheat Gate (`inspect_telemetry_privacy_anticheat`)**:
    - Pre-submission privacy compliance, crash observability & progression anti-cheat auditor across **WeChat/Douyin Mini-Games, TapTap, iOS App Store, Google Play, and Steam**: enforces pre-consent zero-SDK initialization & mandatory account/save deletion entries (`CONSENT_BEFORE_SDK_INIT_VIOLATION`), blocks prohibited hardware identifier/clipboard/app-list harvesting (`imei`/`mac_address`/`installed_apps_list`) & undeclared iOS `idfa` ATT collection (`PROHIBITED_DEVICE_IDENTIFIER_COLLECTION`), requires out-of-bundle SourceMap/dSYM symbol stripping & `<= 60` events/min rate-limiting (`SOURCEMAP_EXPOSURE_OR_CRASH_SAMPLING_TRAP`), enforces monotonic clock-drift guards & server-authoritative paid/ranked progression checks (`CLIENT_TRUSTED_UNLOCK_OR_LEADERBOARD_TAMPER_RISK`), and caps offline telemetry buffers (`<= 512 KB`) while disabling minor personalized tracking (`OFFLINE_BUFFER_OR_MINOR_TRACKING_VIOLATION`).
28. **🚦 Canary Rollout, Feature-Flag Kill-Switch & Anti-Cloaking Auto-Rollback Gate (`inspect_liveops_feature_flag_rollback`)**:
    - Pre-release progressive delivery, remote kill-switch & SLA rollback auditor across **WeChat/Douyin Mini-Games, Bilibili Toy, iOS App Store, Google Play, and Steam**: enforces remote feature-flag kill-switches & bundled offline default fallbacks (`FEATURE_FLAG_KILLSWITCH_OR_FALLBACK_MISSING`), caps initial canary rollout blast radius (`<= 10%~25%`) & minimum observation soak windows (`CANARY_ROLLOUT_BLAST_RADIUS_EXCEEDED`), requires `>= 99.0%` crash-free session SLAs, `<= 0.5%` black-screen abort breakers & pinned previous-stable hot-update manifests (`AUTO_ROLLBACK_CRASH_BREAKER_MISSING`), blocks store-review cloaking / hidden post-review paywall toggles (`STORE_REVIEW_CLOAKING_VIOLATION`), and enforces cryptographically signed remote configs & `>= 60s` anti-poll-storm intervals (`REMOTE_CONFIG_SIGNATURE_OR_POLL_STORM_TRAP`).
29. **🛡️ AI NPC Prompt-Injection, UGC Moderation & Store Age-Rating Gate (`inspect_ugc_moderation_age_rating`)**:
    - Pre-submission UGC safety, AI character dialogue guardrail & age-rating parity auditor across **WeChat/Douyin Mini-Games, Bilibili Toy, iOS App Store, Google Play, and Steam**: enforces synchronous text moderation APIs (`msgSecCheck`) & bundled offline sensitive lexicons (`UGC_MODERATION_FILTER_OR_FALLBACK_MISSING`), requires immutable system-prompt delimiters, post-generation output moderation & `<= 200` char input caps for AI NPC dialogues (`AI_NPC_PROMPT_INJECTION_OR_OUTPUT_UNSCREENED`), mandates one-click in-app report/block entries & AIGC interactive output watermarks (`UGC_REPORT_ENTRY_OR_AIGC_WATERMARK_MISSING`), reconciles declared `8+`/`12+`/`16+`/`18+` age ratings against mature content descriptors & channel-prohibited tags (`AGE_RATING_DESCRIPTOR_MISMATCH_OR_PROHIBITED`), and enforces NSFW+OCR upload scanning, EXIF GPS stripping & `<= 2048 KB` caps on custom avatar/image uploads (`CUSTOM_UPLOAD_SCAN_OR_EXIF_STRIP_MISSING`).
30. **🔐 Reproducible Build, CycloneDX SBOM & Binary Attestation Supply-Chain Gate (`inspect_supply_chain_reproducible_build`)**:
    - Pre-release software supply-chain & deterministic packaging auditor across **WeChat/Douyin Mini-Games, Bilibili Toy, Android APK, Windows EXE, and Steam**: blocks missing lockfiles, `latest`/`*` ranges & unpinned `git+` dependencies (`LOCKFILE_MISSING_OR_FLOATING_DEPENDENCY`), enforces `SOURCE_DATE_EPOCH`, deterministic archive ordering & bit-for-bit reproducible artifact hashes to preserve delta hot-updates (`NON_REPRODUCIBLE_BUILD_ARTIFACT`), requires CycloneDX/SPDX SBOM manifests with zero critical/high CVEs (`SBOM_MISSING_OR_CRITICAL_VULN_UNRESOLVED`), verifies `.wasm`/native binary SHA-256 allowlists & release code signing (`UNSIGNED_BINARY_OR_UNVERIFIED_WASM_MODULE`), and blocks CI environment secret passthrough or dirty worktree provenance (`BUILD_PROVENANCE_OR_ENV_SECRET_RESIDUE`).

---

## 🚀 Quick Start (Zero Dependencies)

```bash
git clone https://github.com/17671454333/open-short-drama-studio.git
cd open-short-drama-studio
python -m drama_kit demo
python -m unittest discover -s tests -v
```

---

## 💎 Pro Edition & Commercial Workflow (Open-Core Comparison)

`open-short-drama-studio` follows an **Open-Core** model. The deterministic validation, prompt standardization, budget planning, and timeline calculation core is 100% free and MIT-licensed. For studios and full-time creators seeking end-to-end automation:

| Feature / Module | Community Core (This Repo · MIT) | Studio Pro Edition (Commercial / Sponsors) |
| :--- | :---: | :---: |
| **Deterministic Script & Hook Quality Gates** | ✅ Included | ✅ Included + Multi-Episode Arc Matrix |
| **6-Segment Storyboard Prompt Standardizer** | ✅ Included (`standardize_shot_prompt`) | ✅ + Character Visual Anchor Library |
| **3-Tier Credit Optimizer & FFmpeg Grain Formula** | ✅ Included | ✅ + Automated Batch FFmpeg Render Pipeline |
| **CapCut / JianYing Timeline Manifest** | ✅ JSON Manifest | 🚀 **Direct `D:\CapCut Drafts` One-Click Writer (`pyJianYingDraft`)** |
| **Studio Audio Denoise & Anti-Buzzer BGM Gate** | ✅ Included (`inspect_audio_track_quality`) | 🚀 **Automated Sidechain Ducking & Mastering Engine** |
| **Mobile 9:16 Safe-Zone & Title Gate** | ✅ Included (`inspect_caption_safe_zone`) | 🚀 **Automated Dynamic UI Overlay & Crop Preview Engine** |
| **Cross-Shot Facial Consistency Anchoring** | — | 🚀 **Frontal Anchor + 6-View Multi-Angle Generation Pipeline** |
| **HTML5 WebGame Pre-Flight Doctor** | ✅ Included (`inspect_webgame_bundle`) | 🚀 **6-Platform Build Automation (HTML5, EXE, APK, WeChat, Toy)** |
| **8-Platform Zero-Popup Matrix Publisher** | — | 🚀 **One-Click Multi-Platform Publishing (Chrome M144+ Live CDP)** |

> 🔗 **Underlying Infrastructure**: Check our cognitive agent security runtime & Chrome M144+ live CDP MCP server 👉 **[`17671454333/jev-cognitive-mcp`](https://github.com/17671454333/jev-cognitive-mcp)**
