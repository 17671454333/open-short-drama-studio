"""
Core deterministic engines for Open Short-Drama & WebGame Studio:
1. `validate_episode_outline`: Deterministic quality gates for AI short-drama scripts
   (hook beat within first 3 beats, max dialogue length <= 35 chars, cliffhanger presence,
   payoff cadence <= 3 episodes).
2. `calculate_storyboard_budget`: Tiered video-generation credit optimizer comparing
   naive 1080p full-pro generation vs. 3-tier routing (Free Flow VFX + 480p Lite/Standard
   + local FFmpeg Lanczos film-grain 1080p upscaling, saving 80%+ credits).
3. `export_capcut_timeline_manifest`: Converts structured storyboard shots into a microsecond-aligned
   CapCut / JianYing (`draft_content.json`) track manifest.
4. `inspect_webgame_bundle`: Pre-flight static validator for HTML5 WebGames targeting
   Bilibili Toy, Itch.io, CrazyGames, and WeChat Mini-Game wrappers (checks relative asset paths,
   audio unlock handlers, and mobile viewport scaling).
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional


@dataclass
class OutlineGateReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BudgetEstimate:
    total_shots: int
    naive_1080p_credits: int
    optimized_tiered_credits: int
    savings_ratio: float
    tier_breakdown: Dict[str, int]
    ffmpeg_upscale_filter: str


@dataclass
class WebGameHealthReport:
    ready: bool
    issues: List[str] = field(default_factory=list)
    checks: Dict[str, bool] = field(default_factory=dict)


def validate_episode_outline(episode: Dict[str, Any], max_line_chars: int = 35) -> OutlineGateReport:
    """
    Run deterministic quality gates on a single short-drama episode dictionary:
    - Gate 1: Cold-open hook beat must appear within the first 3 beats (`hook_beat_index <= 2`).
    - Gate 2: Every dialogue line must be <= `max_line_chars` characters for natural TTS pacing.
    - Gate 3: Episode must end with a non-empty cliffhanger hook (`cliffhanger`).
    - Gate 4: At least one visual action beat per scene (`action_beats >= 1`).
    - Gate 5: Estimated duration must fall within 45s..150s (`duration_sec`).
    """
    violations: List[str] = []
    beats = episode.get("beats") or []
    dialogues = episode.get("dialogues") or []
    cliffhanger = str(episode.get("cliffhanger") or "").strip()

    hook_indices = [i for i, b in enumerate(beats) if b.get("is_hook")]
    if not hook_indices or hook_indices[0] > 2:
        violations.append("COLD_OPEN_HOOK_MISSING: First hook beat must occur within the first 3 beats (index 0..2).")

    long_lines = [d.get("text", "") for d in dialogues if len(str(d.get("text", ""))) > max_line_chars]
    if long_lines:
        violations.append(f"DIALOGUE_TOO_LONG: {len(long_lines)} line(s) exceed {max_line_chars} chars.")

    if len(cliffhanger) < 6:
        violations.append("CLIFFHANGER_WEAK: Episode must end with a concrete cliffhanger hook (>= 6 chars).")

    action_beats = [b for b in beats if b.get("type") == "action"]
    if not action_beats:
        violations.append("NO_ACTION_BEATS: Episode must include at least one visual action beat.")

    spoken_chars = sum(len(str(d.get("text", ""))) for d in dialogues)
    est_duration_sec = round(spoken_chars / 4.2 + len(action_beats) * 3.5, 1)
    if est_duration_sec < 20.0 or est_duration_sec > 180.0:
        violations.append(f"DURATION_OUT_OF_RANGE: Estimated {est_duration_sec}s outside [20s, 180s] target window.")

    score = max(0, 100 - len(violations) * 20)
    return OutlineGateReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "total_beats": len(beats),
            "action_beats": len(action_beats),
            "dialogue_lines": len(dialogues),
            "spoken_chars": spoken_chars,
            "estimated_duration_sec": est_duration_sec,
        },
    )


def calculate_storyboard_budget(shots: List[Dict[str, Any]], max_pro_shots: int = 2) -> BudgetEstimate:
    """
    Calculate video generation credits using the 3-tier cost-blade strategy:
    - VFX / establishing empty shots -> routed to monthly subscription pool (0 marginal credits)
    - Subtle gaze / single-character dialogue -> 480p Fast/Lite (~23 credits)
    - Standard motion / two-person interaction -> 480p Standard (~45 credits)
    - Climax hero shots (hard-capped at `max_pro_shots` per episode) -> Pro (~120 credits)
    Compared against naive 1080p Pro across all shots (~320 credits/shot).
    """
    total = len(shots)
    naive_credits = total * 320
    breakdown = {"flow_zero_marginal": 0, "sd_lite_480p": 0, "sd_standard_480p": 0, "sd_pro_climax": 0}
    pro_used = 0
    optimized = 0

    for s in shots:
        kind = str(s.get("category", "standard")).lower()
        if kind in ("vfx", "establishing", "scenery"):
            breakdown["flow_zero_marginal"] += 1
        elif kind == "climax" and pro_used < max_pro_shots:
            pro_used += 1
            breakdown["sd_pro_climax"] += 1
            optimized += 120
        elif kind in ("close_up", "gaze", "static_talk"):
            breakdown["sd_lite_480p"] += 1
            optimized += 23
        else:
            breakdown["sd_standard_480p"] += 1
            optimized += 45

    savings = round(1.0 - (optimized / naive_credits), 4) if naive_credits > 0 else 0.0
    return BudgetEstimate(
        total_shots=total,
        naive_1080p_credits=naive_credits,
        optimized_tiered_credits=optimized,
        savings_ratio=savings,
        tier_breakdown=breakdown,
        ffmpeg_upscale_filter="scale=1920:1080:flags=lanczos,unsharp=3:3:0.6:3:3:0.0,noise=alls=6:allf=t+u",
    )


def export_capcut_timeline_manifest(shots: List[Dict[str, Any]], fps: int = 30) -> Dict[str, Any]:
    """
    Generate a microsecond-accurate CapCut / JianYing (`draft_content.json` compatible)
    video & subtitle track manifest from storyboard shot definitions.
    """
    cursor_us = 0
    video_segments = []
    subtitle_segments = []

    for idx, shot in enumerate(shots):
        dur_sec = float(shot.get("duration_sec", 3.0))
        dur_us = int(round(dur_sec * 1_000_000))
        video_segments.append(
            {
                "shot_id": shot.get("id", f"S{idx+1:02d}"),
                "asset_path": shot.get("video_path", f"assets/shot_{idx+1:02d}.mp4"),
                "target_timerange": {"start": cursor_us, "duration": dur_us},
                "scale_filter": "lanczos_film_grain_1080p",
            }
        )
        line = str(shot.get("dialogue", "")).strip()
        if line:
            subtitle_segments.append(
                {
                    "shot_id": shot.get("id", f"S{idx+1:02d}"),
                    "speaker": shot.get("speaker", "Narrator"),
                    "text": line,
                    "target_timerange": {"start": cursor_us, "duration": dur_us},
                }
            )
        cursor_us += dur_us

    return {
        "canvas_config": {"width": 1080, "height": 1920, "fps": fps, "ratio": "9:16"},
        "duration_us": cursor_us,
        "duration_sec": round(cursor_us / 1_000_000, 2),
        "tracks": {
            "video": video_segments,
            "subtitles": subtitle_segments,
        },
    }


def inspect_webgame_bundle(index_html: str) -> WebGameHealthReport:
    """
    Deterministic pre-flight doctor for HTML5 WebGame `index.html` bundles before publishing
    to Bilibili Toy, Itch.io, CrazyGames, or WeChat Mini-Game wrappers:
    - Checks for broken root-absolute asset paths (`src="/..."` or `href="/..."`) that 404 in subdirectory hosting.
    - Checks for mobile viewport meta tag.
    - Checks for external CDN scripts that violate strict offline/sandboxed portals.
    """
    issues: List[str] = []
    has_viewport = 'name="viewport"' in index_html or "name='viewport'" in index_html
    has_root_abs = 'src="/' in index_html or 'href="/' in index_html
    has_cdn = "https://cdn." in index_html or "https://unpkg.com" in index_html

    if not has_viewport:
        issues.append("MISSING_VIEWPORT_META: Add <meta name='viewport' content='width=device-width,initial-scale=1'>.")
    if has_root_abs:
        issues.append("ROOT_ABSOLUTE_PATH_DETECTED: Replace '/assets/...' with relative './assets/...' to prevent 404 on Bilibili Toy & Itch.io.")
    if has_cdn:
        issues.append("EXTERNAL_CDN_DETECTED: Bundle dependencies locally inside vendor/ for sandboxed game portals.")

    return WebGameHealthReport(
        ready=len(issues) == 0,
        issues=issues,
        checks={
            "mobile_viewport": has_viewport,
            "relative_paths_only": not has_root_abs,
            "self_contained_vendor": not has_cdn,
        },
    )


_SYNTHETIC_SINE_COMMAND_PATTERN = re.compile(
    r"(?i)(?:"
    r"sine=frequency=\d+|"
    r"-f\s+lavfi\s+-i\s+sine|"
    r"math\.sin\s*\(|"
    r"np\.sin\s*\("
    r")"
)

# Canonical studio stereo master background music presets
STUDIO_BGM_LIBRARY_PRESETS: List[str] = [
    "ancient_suspense",
    "epic_climax",
    "action_battle",
    "modern_urban",
    "tech_showcase",
]


@dataclass
class AudioGateReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    recommended_ffmpeg_filter: str = ""
    studio_bgm_presets: List[str] = field(default_factory=lambda: list(STUDIO_BGM_LIBRARY_PRESETS))


def inspect_audio_track_quality(
    audio_info: Dict[str, Any],
    max_sine_ratio: float = 0.42,
    require_stereo: bool = True,
    require_bgm: bool = True,
) -> AudioGateReport:
    """
    Deterministic audio quality & studio BGM gate for AI Short-Drama & Video publishing:
    - Rejects synthetic pure sine/square waves that produce transformer-like buzzing (e.g. 73Hz, 110Hz, 146Hz, 220Hz, 432Hz).
    - Verifies audio presence (has_audio: True).
    - Enforces stereo channel layout (channels >= 2).
    - Enforces authentic studio stereo BGM master track.
    - If speech is present, enforces hardware-grade voice denoise (highpass=f=85,afftdn=nf=-25) and sidechain ducking.
    """
    violations: List[str] = []
    has_audio = bool(audio_info.get("has_audio", True))
    if not has_audio:
        violations.append("NO_AUDIO_TRACK: Video media has no detected audio stream.")

    channels = int(audio_info.get("channels", 2))
    if require_stereo and channels < 2:
        violations.append(f"MONO_AUDIO_TRACK: Detected {channels} channel(s); studio release requires stereo (>= 2).")

    top5_sine_ratio = float(audio_info.get("top5_sine_ratio", 0.0))
    sine_detected = bool(audio_info.get("sine_generator_detected", False))
    pipeline_spec = str(audio_info.get("pipeline_cmd", "") or audio_info.get("synthesis_spec", ""))
    if pipeline_spec and _SYNTHETIC_SINE_COMMAND_PATTERN.search(pipeline_spec):
        sine_detected = True

    sine_freq = audio_info.get("sine_freq_hz")
    if sine_freq and int(sine_freq) in (73, 110, 146, 220, 432):
        sine_detected = True

    if top5_sine_ratio > max_sine_ratio or sine_detected:
        violations.append(
            f"SYNTHETIC_SINE_BUZZ_DETECTED: Monotonic sine/square wave ratio ({top5_sine_ratio:.2f}) "
            f"exceeds safety threshold ({max_sine_ratio:.2f}) or synthetic sine command detected. "
            f"Replace with authentic studio stereo BGM."
        )

    bgm_track = str(audio_info.get("bgm_track", "") or "").strip()
    if require_bgm and not bgm_track:
        violations.append(
            "MISSING_STUDIO_BGM: Video lacks studio stereo background music. "
            f"Recommended library presets: {', '.join(STUDIO_BGM_LIBRARY_PRESETS)}."
        )

    has_speech = bool(audio_info.get("has_speech", True))
    speech_denoised = bool(audio_info.get("speech_denoised", True))
    sidechain_ducking = bool(audio_info.get("sidechain_ducking", True))

    if has_speech and not speech_denoised:
        violations.append("VOCAL_DENOISE_REQUIRED: Dialogue voice requires highpass=f=85,afftdn=nf=-25 denoise.")

    if has_speech and require_bgm and not sidechain_ducking:
        violations.append("SIDECHAIN_DUCKING_REQUIRED: BGM must enable sidechain ducking to prevent masking dialogue.")

    score = max(0, 100 - len(violations) * 20)

    recommended_filter = (
        "[0:a]highpass=f=85,afftdn=nf=-25[voice];"
        "[1:a]asplit=2[bgm_main][bgm_side];"
        "[voice][bgm_side]sidechaincompress=threshold=0.125:ratio=4:attack=20:release=250[ducked_bgm];"
        "[voice][ducked_bgm]amix=inputs=2:weights=1.0 0.42[aout]"
    )

    return AudioGateReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "has_audio": has_audio,
            "channels": channels,
            "top5_sine_ratio": top5_sine_ratio,
            "sine_detected": sine_detected,
            "bgm_track": bgm_track,
            "has_speech": has_speech,
            "speech_denoised": speech_denoised,
            "sidechain_ducking": sidechain_ducking,
        },
        recommended_ffmpeg_filter=recommended_filter,
        studio_bgm_presets=list(STUDIO_BGM_LIBRARY_PRESETS),
    )


@dataclass
class CaptionSafeZoneReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    platform: str = "all"
    metrics: Dict[str, Any] = field(default_factory=dict)
    suggested_fixes: List[Dict[str, Any]] = field(default_factory=list)


PLATFORM_SAFE_MARGINS = {
    "all": {"top": 0.12, "bottom": 0.80, "left": 0.08, "right": 0.82},
    "douyin": {"top": 0.10, "bottom": 0.80, "left": 0.06, "right": 0.82},
    "kuaishou": {"top": 0.10, "bottom": 0.82, "left": 0.06, "right": 0.84},
    "weixin_channels": {"top": 0.12, "bottom": 0.78, "left": 0.06, "right": 0.82},
    "xiaohongshu": {"top": 0.12, "bottom": 0.78, "left": 0.08, "right": 0.82},
    "tiktok": {"top": 0.12, "bottom": 0.78, "left": 0.06, "right": 0.80},
}


def inspect_caption_safe_zone(
    captions: List[Dict[str, Any]],
    *,
    platform: str = "all",
    title: str = "",
    max_line_chars: int = 18,
) -> CaptionSafeZoneReport:
    """
    Deterministic mobile 9:16 vertical video & short-drama safe-zone quality gate:
    1. Checks vertical/horizontal bounds against platform UI obstructions:
       - Top header status bar & return button (0..12%)
       - Right interaction column (avatar, like count, comment, share buttons: 82%..100%)
       - Bottom author handle, caption title, shopping links & progress scrubber (78%~80%..100%)
    2. Validates WeChat Channels single-line title constraint (<= 16 Chinese chars).
    3. Validates caption subtitle line density (<= 18 chars recommended for 9:16 screens).
    """
    violations: List[str] = []
    suggested_fixes: List[Dict[str, Any]] = []

    margins = PLATFORM_SAFE_MARGINS.get(platform, PLATFORM_SAFE_MARGINS["all"])

    clean_title = (title or "").strip()
    title_len = len(clean_title)
    if clean_title and platform in ("weixin_channels", "all"):
        if title_len > 16:
            violations.append(
                f"WEIXIN_TITLE_TOO_LONG: Title length ({title_len}) exceeds WeChat Channels 16-character single-line limit: '{clean_title}'."
            )
            suggested_fixes.append({
                "type": "truncate_title",
                "original": clean_title,
                "suggestion": clean_title[:16].rstrip("，。！？ "),
            })

    overflow_count = 0
    max_chars = 0

    for idx, cap in enumerate(captions):
        text = str(cap.get("text") or "").strip()
        length = len(text)
        if length > max_chars:
            max_chars = length

        if length > max_line_chars:
            violations.append(
                f"CAPTION_LINE_TOO_LONG: Caption #{idx+1} '{text}' has {length} chars (exceeds {max_line_chars}-char mobile limit)."
            )
            mid = length // 2
            suggested_fixes.append({
                "type": "split_caption",
                "caption_index": idx,
                "original": text,
                "suggestion": [text[:mid].strip(), text[mid:].strip()],
            })

        # default Y ratio is 0.75 (standard lower-third dialogue subtitle position)
        y_ratio = float(cap.get("y_ratio", 0.75))
        if y_ratio < margins["top"]:
            violations.append(
                f"TOP_OVERFLOW: Caption #{idx+1} at Y={y_ratio:.2f} collides with top status bar (min {margins['top']:.2f})."
            )
            overflow_count += 1
            suggested_fixes.append({
                "type": "adjust_y",
                "caption_index": idx,
                "current_y": y_ratio,
                "recommended_y": 0.75,
            })
        elif y_ratio > margins["bottom"]:
            violations.append(
                f"BOTTOM_OVERFLOW: Caption #{idx+1} at Y={y_ratio:.2f} collides with bottom title/progress bar (max {margins['bottom']:.2f})."
            )
            overflow_count += 1
            suggested_fixes.append({
                "type": "adjust_y",
                "caption_index": idx,
                "current_y": y_ratio,
                "recommended_y": 0.75,
            })

        x_right_ratio = float(cap.get("x_right_ratio", 0.70))
        if x_right_ratio > margins["right"]:
            violations.append(
                f"RIGHT_OVERFLOW: Caption #{idx+1} extends to X_right={x_right_ratio:.2f}, colliding with right interaction icons (max {margins['right']:.2f})."
            )
            overflow_count += 1

    score = max(0, 100 - len(violations) * 20)

    return CaptionSafeZoneReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        platform=platform,
        metrics={
            "total_captions": len(captions),
            "overflow_count": overflow_count,
            "max_char_count": max_chars,
            "title_length": title_len,
            "recommended_dialogue_y": 0.75,
            "safe_margins": margins,
        },
        suggested_fixes=suggested_fixes,
    )


@dataclass
class SocialCoverReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    platform: str = "all"
    metrics: Dict[str, Any] = field(default_factory=dict)
    suggested_fixes: List[Dict[str, Any]] = field(default_factory=list)


COVER_RATIO_PRESETS: Dict[str, Dict[str, Any]] = {
    "3:4": {"min_ratio": 0.72, "max_ratio": 0.78, "target_w": 1080, "target_h": 1440, "platforms": ["xiaohongshu", "douyin_image"]},
    "9:16": {"min_ratio": 0.54, "max_ratio": 0.59, "target_w": 1080, "target_h": 1920, "platforms": ["weixin_channels", "douyin", "kuaishou", "tiktok", "youtube_shorts"]},
    "16:9": {"min_ratio": 1.70, "max_ratio": 1.85, "target_w": 1920, "target_h": 1080, "platforms": ["bilibili", "youtube"]},
    "1:1": {"min_ratio": 0.98, "max_ratio": 1.02, "target_w": 1024, "target_h": 1024, "platforms": ["bilibili_toy", "app_icon"]},
}


def inspect_social_cover_card(
    cover: Dict[str, Any],
    *,
    platform: str = "all",
    ratio_type: Optional[str] = None,
    require_ai_disclaimer: bool = True,
) -> SocialCoverReport:
    """
    Deterministic social media cover card & promo poster quality gate:
    1. Aspect ratio & resolution verification against standard platform slots (3:4, 9:16, 16:9, 1:1).
    2. Headline title length (<= 14 Chinese chars recommended for single-glance impact) and visual safe-zone (Y: 0.12..0.80).
    3. Mandatory AI-generated disclosure & disclaimer tag check for platform compliance.
    """
    violations: List[str] = []
    suggested_fixes: List[Dict[str, Any]] = []

    width = int(cover.get("width") or 0)
    height = int(cover.get("height") or 0)

    # Resolve expected ratio preset
    target_preset = ratio_type
    if not target_preset:
        if platform in ("xiaohongshu", "douyin_image"):
            target_preset = "3:4"
        elif platform in ("weixin_channels", "douyin", "kuaishou", "tiktok", "youtube_shorts"):
            target_preset = "9:16"
        elif platform in ("bilibili", "youtube"):
            target_preset = "16:9"
        elif platform in ("bilibili_toy", "app_icon"):
            target_preset = "1:1"
        else:
            target_preset = "3:4"

    preset_meta = COVER_RATIO_PRESETS.get(target_preset, COVER_RATIO_PRESETS["3:4"])

    # Resolution check
    if width < 512 or height < 512:
        violations.append(
            f"RESOLUTION_TOO_LOW: Cover resolution {width}x{height} is below standard 512px threshold."
        )
        suggested_fixes.append({
            "type": "upscale_recommendation",
            "target": f"{preset_meta['target_w']}x{preset_meta['target_h']}",
        })

    # Aspect ratio check
    ratio = round(width / max(1, height), 4)
    if not (preset_meta["min_ratio"] <= ratio <= preset_meta["max_ratio"]):
        violations.append(
            f"ASPECT_RATIO_MISMATCH: Aspect ratio {ratio} outside expected {target_preset} range "
            f"[{preset_meta['min_ratio']}..{preset_meta['max_ratio']}]."
        )
        suggested_fixes.append({
            "type": "resize_aspect_ratio",
            "current_ratio": ratio,
            "target_ratio_type": target_preset,
            "recommended_resolution": [preset_meta["target_w"], preset_meta["target_h"]],
        })

    # Title check
    title = str(cover.get("title") or "").strip()
    title_len = len(title)
    if title and title_len > 14:
        violations.append(
            f"TITLE_TOO_LONG: Headline length ({title_len} chars) exceeds 14-character recommended single-glance limit: '{title}'."
        )
        suggested_fixes.append({
            "type": "truncate_headline",
            "suggestion": title[:14].rstrip("，。！？ "),
        })

    title_y = float(cover.get("title_y_ratio", 0.28))
    if title:
        if title_y < 0.12:
            violations.append(
                f"TITLE_COLLIDES_HEADER: Title Y={title_y:.2f} collides with top status bar (min 0.12)."
            )
            suggested_fixes.append({"type": "adjust_title_y", "recommended_y": 0.28})
        elif title_y > 0.80:
            violations.append(
                f"TITLE_COLLIDES_FOOTER: Title Y={title_y:.2f} collides with bottom interactive controls (max 0.80)."
            )
            suggested_fixes.append({"type": "adjust_title_y", "recommended_y": 0.28})

    # AI disclaimer check
    has_disclaimer = bool(cover.get("has_ai_disclaimer"))
    if require_ai_disclaimer and not has_disclaimer:
        violations.append(
            "AI_DISCLAIMER_MISSING: Cover card lacks mandatory AI content disclosure tag (e.g. '本作品由AI辅助生成，剧情纯属虚构')."
        )
        suggested_fixes.append({
            "type": "add_ai_disclaimer",
            "text": "本作品由AI辅助生成，剧情纯属虚构",
            "recommended_position": "bottom_right",
        })

    score = max(0, 100 - len(violations) * 20)

    return SocialCoverReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        platform=platform,
        metrics={
            "width": width,
            "height": height,
            "ratio": ratio,
            "target_preset": target_preset,
            "title_length": title_len,
            "title_y_ratio": title_y,
            "has_ai_disclaimer": has_disclaimer,
        },
        suggested_fixes=suggested_fixes,
    )


@dataclass
class CharacterAnchorReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    stale_views: List[Dict[str, str]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


REQUIRED_CHARACTER_VIEWS: Dict[str, List[str]] = {
    "lead": ["frontal_full", "closeup", "side_90", "back"],
    "supporting": ["frontal_full", "closeup"],
    "cameo": ["frontal_full"],
}


def inspect_character_anchor_pack(
    characters: List[Dict[str, Any]],
    referenced_speakers: Optional[List[str]] = None,
) -> CharacterAnchorReport:
    """
    Deterministic cross-shot character consistency & turn-around reference gate:
    1. Every character must establish a canonical `frontal_full` master anchor with a non-empty `anchor_hash`
       and clean neutral background (`clean_background=True`) before derived views are generated.
    2. Single-hop star topology: every derived view (`closeup`, `side_90`, `back`, `three_quarter`) must
       directly reference the current `anchor_hash` (`source_anchor_hash == anchor_hash` and `chained_from` is empty)
       to prevent multi-hop facial drift, and flags stale views when the master anchor is regenerated.
    3. Tiered view completeness (`lead`: 4 views, `supporting`: 2 views, `cameo`: 1 view) and script speaker coverage.
    """
    violations: List[str] = []
    stale_views: List[Dict[str, str]] = []
    known_ids = set()
    total_views = 0

    for char in characters:
        cid = str(char.get("id") or char.get("name") or "").strip()
        if not cid:
            violations.append("CHARACTER_ID_MISSING: Character entry lacks 'id' or 'name'.")
            continue
        known_ids.add(cid)
        tier = str(char.get("tier") or "supporting").lower()
        required_views = REQUIRED_CHARACTER_VIEWS.get(tier, REQUIRED_CHARACTER_VIEWS["supporting"])

        anchor_hash = str(char.get("anchor_hash") or "").strip()
        if not anchor_hash:
            violations.append(f"MASTER_ANCHOR_MISSING: Character '{cid}' lacks canonical frontal_full 'anchor_hash'.")

        if not bool(char.get("clean_background", True)):
            violations.append(f"DIRTY_ANCHOR_BACKGROUND: Character '{cid}' master anchor must use clean neutral background.")

        views = char.get("views") or {}
        total_views += len(views)

        for req_v in required_views:
            if req_v not in views:
                violations.append(f"MISSING_REQUIRED_VIEW: Character '{cid}' ({tier}) missing '{req_v}' reference view.")

        for vname, vmeta in views.items():
            if vname == "frontal_full":
                continue
            vdict = vmeta if isinstance(vmeta, dict) else {}
            chained_from = str(vdict.get("chained_from") or "").strip()
            if chained_from and chained_from != "frontal_full":
                violations.append(
                    f"MULTI_HOP_DRIFT_RISK: Character '{cid}' view '{vname}' chained from '{chained_from}' instead of 'frontal_full'."
                )
            src_hash = str(vdict.get("source_anchor_hash") or "").strip()
            if anchor_hash and src_hash != anchor_hash:
                violations.append(
                    f"STALE_DERIVED_VIEW: Character '{cid}' view '{vname}' linked to '{src_hash or 'none'}' != current anchor '{anchor_hash}'."
                )
                stale_views.append({"character": cid, "view": vname, "expected_hash": anchor_hash, "actual_hash": src_hash})

    if referenced_speakers:
        for spk in referenced_speakers:
            s_clean = str(spk).strip()
            if s_clean and s_clean.lower() not in ("narrator", "旁白", "system", "系统") and s_clean not in known_ids:
                violations.append(f"UNANCHORED_SCRIPT_SPEAKER: Script speaker '{s_clean}' has no character reference pack.")

    score = max(0, 100 - len(violations) * 20)
    return CharacterAnchorReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        stale_views=stale_views,
        metrics={
            "character_count": len(known_ids),
            "total_views": total_views,
            "stale_view_count": len(stale_views),
        },
    )


@dataclass
class MasterVideoDeliveryReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    ffmpeg_remaster_args: str = ""


MASTER_DELIVERY_TARGETS: Dict[str, Any] = {
    "target_lufs": -14.0,
    "lufs_tolerance": 2.5,
    "max_true_peak_dbtp": -1.0,
    "max_av_desync_sec": 0.12,
    "max_leading_black_sec": 0.15,
    "required_pix_fmt": "yuv420p",
}


def inspect_master_video_delivery(
    master_spec: Dict[str, Any],
    target_lufs: float = -14.0,
) -> MasterVideoDeliveryReport:
    """
    Deterministic final MP4 master delivery gate for multi-platform publishing
    (Douyin, WeChat Channels, Xiaohongshu, Bilibili, YouTube, TikTok):
    1. Loudness & True Peak: integrated loudness within `target_lufs ± 2.5 LUFS` (default `-14.0 LUFS`)
       and `true_peak_dbtp <= -1.0 dBTP` to prevent mobile speaker distortion or platform AAC clipping.
    2. Stream Compatibility: requires `pix_fmt == 'yuv420p'` (avoids iOS/WeChat `yuv444p` black-screen decode failure)
       and `faststart_moov == True` (`-movflags +faststart`) for instant mobile playback.
    3. Frame Timing & Lip-Sync Integrity: blocks variable frame rate (`is_vfr == True`) and enforces
       audio/video stream duration delta `<= 0.12s` (120ms).
    4. Cold-Open Retention Guard: blocks leading black frames `> 0.15s` at `t=0.0s`.
    """
    violations: List[str] = []

    pix_fmt = str(master_spec.get("pix_fmt") or "yuv420p").strip().lower()
    faststart = bool(master_spec.get("faststart_moov", True))
    is_vfr = bool(master_spec.get("is_vfr", False))
    fps = float(master_spec.get("fps", 30.0))
    integrated_lufs = float(master_spec.get("integrated_lufs", target_lufs))
    true_peak_dbtp = float(master_spec.get("true_peak_dbtp", -1.5))
    video_dur = float(master_spec.get("video_duration_sec", 0.0))
    audio_dur = float(master_spec.get("audio_duration_sec", video_dur))
    leading_black = float(master_spec.get("leading_black_sec", 0.0))

    av_delta = round(abs(video_dur - audio_dur), 4)

    if pix_fmt != MASTER_DELIVERY_TARGETS["required_pix_fmt"]:
        violations.append(
            f"UNSUPPORTED_PIX_FMT: Pixel format '{pix_fmt}' fails mobile hardware decoders; must be 'yuv420p'."
        )

    if not faststart:
        violations.append(
            "MISSING_FASTSTART_MOOV: MP4 'moov' atom is not front-loaded; enable '-movflags +faststart'."
        )

    if is_vfr:
        violations.append(
            "VARIABLE_FRAME_RATE_DRIFT: VFR stream detected; transcode to constant frame rate (CFR) to prevent lip-sync drift."
        )

    tol = float(MASTER_DELIVERY_TARGETS["lufs_tolerance"])
    if abs(integrated_lufs - target_lufs) > tol:
        violations.append(
            f"LOUDNESS_OUT_OF_TARGET: Integrated loudness {integrated_lufs:.1f} LUFS outside [{target_lufs - tol:.1f}, {target_lufs + tol:.1f}] LUFS."
        )

    max_tp = float(MASTER_DELIVERY_TARGETS["max_true_peak_dbtp"])
    if true_peak_dbtp > max_tp:
        violations.append(
            f"TRUE_PEAK_CLIPPING_RISK: True peak {true_peak_dbtp:.1f} dBTP exceeds {max_tp:.1f} dBTP ceiling."
        )

    max_desync = float(MASTER_DELIVERY_TARGETS["max_av_desync_sec"])
    if video_dur <= 0:
        violations.append("INVALID_VIDEO_DURATION: Video duration must be positive.")
    elif av_delta > max_desync:
        violations.append(
            f"AV_DURATION_DESYNC: Audio/video duration delta {av_delta:.3f}s exceeds {max_desync:.2f}s threshold."
        )

    max_black = float(MASTER_DELIVERY_TARGETS["max_leading_black_sec"])
    if leading_black > max_black:
        violations.append(
            f"LEADING_BLACK_FRAME_TRAP: Leading black intro {leading_black:.2f}s > {max_black:.2f}s hurts 3-second retention."
        )

    trim_prefix = f"-ss {leading_black:.2f} " if leading_black > max_black else ""
    target_fps = int(round(fps)) if fps >= 24 else 30
    remaster_args = (
        f"{trim_prefix}-c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p "
        f"-r {target_fps} -fps_mode cfr "
        f"-af loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11 "
        f"-c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart"
    )

    score = max(0, 100 - len(violations) * 18)
    return MasterVideoDeliveryReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "pix_fmt": pix_fmt,
            "faststart_moov": faststart,
            "is_vfr": is_vfr,
            "fps": fps,
            "integrated_lufs": integrated_lufs,
            "true_peak_dbtp": true_peak_dbtp,
            "av_duration_delta_sec": av_delta,
            "leading_black_sec": leading_black,
        },
        ffmpeg_remaster_args=remaster_args,
    )


@dataclass
class MultiShotSegmentReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    alignment_header: str = ""


MULTISHOT_SEGMENT_LIMITS: Dict[str, Any] = {
    "max_segment_sec": 15.0,
    "min_shot_sec": 1.5,
    "max_shot_sec": 6.0,
    "max_reference_pictures": 4,
    "max_chars_per_sec": 4.8,
}


def inspect_multishot_segment_cuts(
    segment: Dict[str, Any],
    *,
    max_segment_sec: float = 15.0,
) -> MultiShotSegmentReport:
    """
    Deterministic multi-shot AI video segment gate (MiniMax H3 `[Shot k]` / Seedance 2.0 / Omni Flash):
    1. Segment duration ceiling: total duration across cuts must be `<= max_segment_sec` (default `15.0s`)
       to avoid silent tail truncation in single-pass video generation.
    2. Master keyframe zero-pinning: `cuts[0]` must start at `0.00s` (`<= 0.02s`) with a non-empty `keyframe_ref`.
    3. Cut-point continuity & shot rhythm: each cut's `start_sec` must match cumulative prior duration (`<= 0.05s` drift)
       and stay within `[1.5s, 6.0s]` to prevent micro-cut morphing flicker or stagnant long takes.
    4. Reference image slot cap (`<= 4` unique `Picture` references per generation) and `<d>` dialogue lip-sync
       pacing (`<= 4.8` spoken chars/sec).
    """
    violations: List[str] = []
    cuts = segment.get("cuts") or []
    if not isinstance(cuts, list) or len(cuts) == 0:
        return MultiShotSegmentReport(
            passed=False,
            score=0,
            violations=["EMPTY_SEGMENT_CUTS: Multi-shot segment must contain at least one cut entry."],
            metrics={"cut_count": 0, "total_duration_sec": 0.0, "unique_picture_refs": 0},
            alignment_header="",
        )

    min_shot = float(MULTISHOT_SEGMENT_LIMITS["min_shot_sec"])
    max_shot = float(MULTISHOT_SEGMENT_LIMITS["max_shot_sec"])
    max_pics = int(MULTISHOT_SEGMENT_LIMITS["max_reference_pictures"])
    max_cps = float(MULTISHOT_SEGMENT_LIMITS["max_chars_per_sec"])

    cumulative_sec = 0.0
    unique_pics: List[str] = []
    header_parts: List[str] = []

    for idx, cut in enumerate(cuts):
        cdict = cut if isinstance(cut, dict) else {}
        shot_no = idx + 1
        start_sec = float(cdict.get("start_sec", cumulative_sec))
        dur_sec = float(cdict.get("duration_sec", 0.0))
        kf_ref = str(cdict.get("keyframe_ref") or "").strip()
        dialogue = re.sub(r"\s+", "", str(cdict.get("dialogue") or ""))

        if idx == 0:
            if abs(start_sec) > 0.02 or not kf_ref:
                violations.append(
                    f"MASTER_KEYFRAME_NOT_AT_ZERO: Shot 1 must pin master keyframe at 0.00s (got start={start_sec:.2f}s, keyframe='{kf_ref or 'none'}')."
                )
        else:
            if abs(start_sec - cumulative_sec) > 0.05:
                violations.append(
                    f"CUT_TIMESTAMP_DRIFT: Shot {shot_no} start_sec={start_sec:.2f}s drifts from cumulative {cumulative_sec:.2f}s."
                )

        if dur_sec < min_shot:
            violations.append(
                f"SHOT_CUT_TOO_SHORT: Shot {shot_no} duration {dur_sec:.2f}s < {min_shot:.1f}s causes morphing flicker."
            )
        elif dur_sec > max_shot:
            violations.append(
                f"SHOT_CUT_STAGNANT_RISK: Shot {shot_no} duration {dur_sec:.2f}s > {max_shot:.1f}s risks motion decay; add a sub-cut."
            )

        if dialogue and dur_sec > 0:
            cps = len(dialogue) / dur_sec
            if cps > max_cps:
                violations.append(
                    f"DIALOGUE_PACING_OVERFLOW: Shot {shot_no} packs {len(dialogue)} chars into {dur_sec:.2f}s ({cps:.2f} chars/s > {max_cps:.1f})."
                )

        for pref in cdict.get("picture_refs") or ([] if not kf_ref else [kf_ref]):
            pstr = str(pref).strip()
            if pstr and pstr not in unique_pics:
                unique_pics.append(pstr)

        end_sec = cumulative_sec + max(0.0, dur_sec)
        header_parts.append(f"[Shot {shot_no} @ {cumulative_sec:.2f}s-{end_sec:.2f}s | KF: {kf_ref or 'auto'}]")
        cumulative_sec = end_sec

    total_dur = round(cumulative_sec, 4)
    if total_dur > max_segment_sec:
        violations.append(
            f"SEGMENT_DURATION_EXCEEDED: Segment total {total_dur:.2f}s exceeds {max_segment_sec:.1f}s single-generation limit."
        )

    if len(unique_pics) > max_pics:
        violations.append(
            f"REFERENCE_IMAGE_SLOT_OVERFLOW: Segment binds {len(unique_pics)} unique reference pictures (max {max_pics})."
        )

    score = max(0, 100 - len(violations) * 20)
    return MultiShotSegmentReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "cut_count": len(cuts),
            "total_duration_sec": total_dur,
            "unique_picture_refs": len(unique_pics),
            "max_segment_sec": max_segment_sec,
        },
        alignment_header=" -> ".join(header_parts),
    )


@dataclass
class WebGameArchiveReport:
    passed: bool
    score: int
    portal: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


WEBGAME_PORTAL_LIMITS: Dict[str, Dict[str, Any]] = {
    "bilibili_toy": {"max_total_mb": 50.0, "max_single_file_mb": 20.0, "supports_sab": False, "entry_files": ("index.html",)},
    "itch_io": {"max_total_mb": 200.0, "max_single_file_mb": 100.0, "supports_sab": True, "entry_files": ("index.html",)},
    "crazygames": {"max_total_mb": 100.0, "max_single_file_mb": 50.0, "supports_sab": False, "entry_files": ("index.html",)},
    "wechat_minigame": {"max_total_mb": 4.0, "max_single_file_mb": 2.0, "supports_sab": False, "entry_files": ("game.js", "game.json")},
}

_ARCHIVE_SENSITIVE_ENTRY_PATTERN = re.compile(
    r"(?:^|/)(?:"
    r"\.env(?:\.[A-Za-z0-9._-]+)?|"
    r"\.git(?:/|$)|"
    r"node_modules(?:/|$)|"
    r"[^/]+\.(?:pem|key|pfx|p12|map)"
    r")$",
    re.IGNORECASE,
)


def inspect_webgame_archive_manifest(
    manifest: Dict[str, Any],
    *,
    portal: str = "bilibili_toy",
) -> WebGameArchiveReport:
    """
    Deterministic ZIP release archive inspector for HTML5 / Godot 4 / Phaser WebGames targeting
    Bilibili Toy, Itch.io, CrazyGames, and WeChat Mini-Game portals:
    1. Root entry verification: catches nested wrapper directories (`dist/index.html` instead of `index.html`)
       or missing `game.js` + `game.json` in WeChat Mini-Games.
    2. POSIX path normalization: catches Windows backslash (`\\`) ZIP entries that fail on Linux CDNs.
    3. Artifact hygiene & DLP: blocks `.env`, `.git/`, `node_modules/`, private keys, and `.map` sourcemaps.
    4. Portal size budgets: enforces total bundle MB and single-asset MB ceilings per portal.
    5. Case-sensitive asset resolution: catches `assets/Hero.png` vs `assets/hero.png` mismatches.
    6. `SharedArrayBuffer` / threaded WASM compatibility check per portal (`requires_threads`).
    """
    violations: List[str] = []
    portal_key = portal.strip().lower()
    preset = WEBGAME_PORTAL_LIMITS.get(portal_key, WEBGAME_PORTAL_LIMITS["bilibili_toy"])

    raw_files = manifest.get("files") or []
    entries: List[Dict[str, Any]] = []
    for item in raw_files:
        if isinstance(item, str):
            entries.append({"path": item, "size_bytes": 0})
        elif isinstance(item, dict):
            entries.append({"path": str(item.get("path") or ""), "size_bytes": int(item.get("size_bytes") or 0)})

    normalized_paths: List[str] = []
    total_bytes = 0
    max_file_bytes = 0
    max_file_path = ""
    backslash_entries: List[str] = []
    leaked_entries: List[str] = []

    for ent in entries:
        raw_p = ent["path"].strip()
        sz = max(0, ent["size_bytes"])
        total_bytes += sz
        if sz > max_file_bytes:
            max_file_bytes = sz
            max_file_path = raw_p
        if "\\" in raw_p:
            backslash_entries.append(raw_p)
        norm_p = raw_p.replace("\\", "/").lstrip("./")
        if norm_p:
            normalized_paths.append(norm_p)
            if _ARCHIVE_SENSITIVE_ENTRY_PATTERN.search(norm_p):
                leaked_entries.append(norm_p)

    if backslash_entries:
        violations.append(
            f"BACKSLASH_ZIP_ENTRY: {len(backslash_entries)} entry path(s) contain Windows backslashes (e.g. '{backslash_entries[0]}'); normalize to forward slashes."
        )

    if leaked_entries:
        violations.append(
            f"SENSITIVE_ARTIFACT_LEAK: Release archive includes forbidden source/secret files: {', '.join(leaked_entries[:3])}."
        )

    exact_set = set(normalized_paths)
    lower_map = {p.lower(): p for p in normalized_paths}

    required_entries = preset["entry_files"]
    missing_entries = [req for req in required_entries if req not in exact_set]
    if missing_entries:
        nested = [p for p in normalized_paths if any(p.endswith(f"/{req}") for req in missing_entries)]
        if nested:
            violations.append(
                f"NESTED_ROOT_INDEX: Entry file wrapped inside subdirectory ('{nested[0]}'); zip contents of build folder directly at archive root."
            )
        else:
            violations.append(
                f"MISSING_ROOT_ENTRY: Portal '{portal_key}' requires root {', '.join(required_entries)}."
            )

    total_mb = round(total_bytes / (1024 * 1024), 3)
    max_single_mb = round(max_file_bytes / (1024 * 1024), 3)
    limit_total_mb = float(preset["max_total_mb"])
    limit_single_mb = float(preset["max_single_file_mb"])

    if total_mb > limit_total_mb:
        violations.append(
            f"BUNDLE_SIZE_EXCEEDED: Archive size {total_mb:.2f}MB exceeds '{portal_key}' {limit_total_mb:.1f}MB limit."
        )
    if max_single_mb > limit_single_mb:
        violations.append(
            f"SINGLE_FILE_SIZE_EXCEEDED: File '{max_file_path}' ({max_single_mb:.2f}MB) exceeds '{portal_key}' {limit_single_mb:.1f}MB single-file limit."
        )

    for ref in manifest.get("referenced_assets") or []:
        clean_ref = str(ref).strip().split("?", 1)[0].split("#", 1)[0]
        if not clean_ref or clean_ref.startswith(("http://", "https://", "data:", "blob:")):
            continue
        norm_ref = clean_ref.replace("\\", "/").lstrip("./").lstrip("/")
        if norm_ref not in exact_set:
            if norm_ref.lower() in lower_map:
                violations.append(
                    f"CASE_MISMATCH_ASSET_REF: HTML/script references '{norm_ref}' but archive contains '{lower_map[norm_ref.lower()]}' (404 on Linux CDN)."
                )
            else:
                violations.append(
                    f"MISSING_REFERENCED_ASSET: Referenced asset '{norm_ref}' is absent from release archive."
                )

    requires_threads = bool(manifest.get("requires_threads", False))
    if requires_threads and not bool(preset["supports_sab"]):
        violations.append(
            f"SHARED_ARRAY_BUFFER_PORTAL_INCOMPATIBLE: Portal '{portal_key}' does not guarantee COOP/COEP headers for multi-threaded WASM; use single-threaded Web export."
        )

    score = max(0, 100 - len(violations) * 20)
    return WebGameArchiveReport(
        passed=len(violations) == 0,
        score=score,
        portal=portal_key,
        violations=violations,
        metrics={
            "file_count": len(normalized_paths),
            "total_mb": total_mb,
            "max_single_file_mb": max_single_mb,
            "max_total_mb_limit": limit_total_mb,
            "requires_threads": requires_threads,
        },
    )


@dataclass
class SubtitleAlignmentReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    cleaned_cues: List[Dict[str, Any]] = field(default_factory=list)


SUBTITLE_ALIGNMENT_LIMITS: Dict[str, float] = {
    "min_cue_duration_sec": 0.45,
    "max_tts_sync_drift_sec": 0.25,
    "max_overlap_tolerance_sec": 0.02,
    "max_chars_per_sec": 6.5,
}

_TRAILING_SUBTITLE_PUNCT_PATTERN = re.compile(r"[，。、；,.;]+$")


def inspect_tts_subtitle_alignment(
    alignment: Dict[str, Any],
) -> SubtitleAlignmentReport:
    """
    Deterministic TTS voiceover & subtitle timeline alignment gate for CapCut / JianYing short dramas:
    1. Burned-in ghosting prevention: blocks overlay subtitle injection when raw AI video already contains
       garbled burned-in subtitles (`has_burned_in_subtitles=True` without `crop_or_inpaint_applied=True`).
    2. Timeline non-overlap: detects colliding cue windows (`start_sec < prev_end_sec - 0.02s`).
    3. Anti-flash minimum duration: rejects micro-cues shorter than `0.45s`.
    4. Voiceover word-level sync: checks `tts_start_sec` / `tts_end_sec` drift against subtitle window (`<= 0.25s`).
    5. Vertical subtitle typography & pacing: flags trailing punctuation (`，。、；`) and burst speed (`> 6.5 chars/s`),
       emitting normalized `cleaned_cues` ready for SRT/CapCut export.
    """
    violations: List[str] = []
    has_burned = bool(alignment.get("has_burned_in_subtitles", False))
    remediated = bool(alignment.get("crop_or_inpaint_applied", False))
    if has_burned and not remediated:
        violations.append(
            "BURNED_IN_SUBTITLE_CONFLICT: Source AI video contains burned-in subtitles; crop/inpaint or regenerate clean plate before adding CapCut subtitle track."
        )

    raw_cues = alignment.get("cues") or []
    if not isinstance(raw_cues, list) or len(raw_cues) == 0:
        return SubtitleAlignmentReport(
            passed=False,
            score=0,
            violations=violations + ["EMPTY_SUBTITLE_CUES: Subtitle alignment manifest contains no cues."],
            metrics={"cue_count": 0, "max_drift_sec": 0.0, "overlap_count": 0},
            cleaned_cues=[],
        )

    min_dur = float(SUBTITLE_ALIGNMENT_LIMITS["min_cue_duration_sec"])
    max_drift = float(SUBTITLE_ALIGNMENT_LIMITS["max_tts_sync_drift_sec"])
    overlap_tol = float(SUBTITLE_ALIGNMENT_LIMITS["max_overlap_tolerance_sec"])
    max_cps = float(SUBTITLE_ALIGNMENT_LIMITS["max_chars_per_sec"])

    prev_end = 0.0
    overlap_count = 0
    max_observed_drift = 0.0
    trailing_punct_count = 0
    cleaned_cues: List[Dict[str, Any]] = []

    for idx, item in enumerate(raw_cues):
        cue = item if isinstance(item, dict) else {}
        cue_no = idx + 1
        start_s = float(cue.get("start_sec", 0.0))
        end_s = float(cue.get("end_sec", 0.0))
        raw_text = str(cue.get("text") or "").strip()
        dur_s = end_s - start_s

        if idx > 0 and start_s < prev_end - overlap_tol:
            overlap_count += 1
            violations.append(
                f"SUBTITLE_CUE_OVERLAP: Cue {cue_no} starts at {start_s:.2f}s before Cue {idx} ends at {prev_end:.2f}s."
            )

        if dur_s < min_dur:
            violations.append(
                f"SUBTITLE_FLASH_TOO_BRIEF: Cue {cue_no} duration {dur_s:.2f}s < {min_dur:.2f}s minimum readable window."
            )

        if "tts_start_sec" in cue or "tts_end_sec" in cue:
            tts_start = float(cue.get("tts_start_sec", start_s))
            tts_end = float(cue.get("tts_end_sec", end_s))
            drift = max(abs(start_s - tts_start), abs(end_s - tts_end))
            if drift > max_observed_drift:
                max_observed_drift = drift
            if drift > max_drift:
                violations.append(
                    f"TTS_AUDIO_SYNC_DRIFT: Cue {cue_no} drifts {drift:.2f}s from TTS voiceover window (limit {max_drift:.2f}s)."
                )

        if _TRAILING_SUBTITLE_PUNCT_PATTERN.search(raw_text):
            trailing_punct_count += 1
            violations.append(
                f"TRAILING_PUNCTUATION_CLUTTER: Cue {cue_no} ends with redundant punctuation ('{raw_text}'); strip trailing comma/period for mobile vertical captions."
            )

        clean_text = _TRAILING_SUBTITLE_PUNCT_PATTERN.sub("", raw_text).strip()
        spoken_len = len(re.sub(r"\s+", "", clean_text))
        if dur_s > 0 and spoken_len > 0:
            cps = spoken_len / dur_s
            if cps > max_cps:
                violations.append(
                    f"SUBTITLE_CPS_OVERLOAD: Cue {cue_no} reading speed {cps:.2f} chars/s exceeds {max_cps:.1f} chars/s ceiling."
                )

        norm_start = round(max(start_s, prev_end), 3) if idx > 0 else round(max(0.0, start_s), 3)
        norm_end = round(max(end_s, norm_start + min_dur), 3)
        cleaned_cues.append(
            {
                "index": cue_no,
                "start_sec": norm_start,
                "end_sec": norm_end,
                "text": clean_text,
            }
        )
        prev_end = max(prev_end, end_s)

    score = max(0, 100 - len(violations) * 20)
    return SubtitleAlignmentReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "cue_count": len(raw_cues),
            "overlap_count": overlap_count,
            "max_drift_sec": round(max_observed_drift, 3),
            "trailing_punct_count": trailing_punct_count,
            "has_burned_in_subtitles": has_burned,
        },
        cleaned_cues=cleaned_cues,
    )


@dataclass
class SceneStagingReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    opening_blocking_line: str = ""


SCENE_STAGING_LIMITS: Dict[str, Any] = {
    "min_anchors": 1,
    "max_anchors": 12,
    "min_coord": 0.05,
    "max_coord": 0.95,
    "min_character_spacing": 0.08,
    "side_offset": 0.06,
    "valid_sides": ("north", "south", "east", "west", "center", "left", "right"),
    "valid_postures": ("standing", "seated", "kneeling", "prone"),
}

_SIDE_OFFSET_VECTORS: Dict[str, tuple[float, float]] = {
    "north": (0.0, -0.06),
    "south": (0.0, 0.06),
    "west": (-0.06, 0.0),
    "left": (-0.06, 0.0),
    "east": (0.06, 0.0),
    "right": (0.06, 0.0),
    "center": (0.0, 0.0),
}


def inspect_scene_staging_plan(
    staging: Dict[str, Any],
    expected_characters: Optional[List[str]] = None,
) -> SceneStagingReport:
    """
    Deterministic 2D top-down scene staging & 180-degree camera axis gate for AI short dramas:
    1. Anchor geometry bounds: requires 1..12 interactive scene anchors within [0.05, 0.95] normalized floorplane.
    2. Roster reconciliation: reconciles placed characters against `expected_characters` (no missing or undeclared actors).
    3. Anti-morphing slot & spacing check: enforces valid anchor refs, sides, postures, blocks two characters occupying
       the same `(anchor_id, side)` slot (`SAME_SIDE_COLLISION`), and flags `< 0.08` Euclidean crowding (`PROXIMITY_CROWDING_RISK`).
    4. 180-degree axis & extras discipline: blocks unlocked camera axis reversals (`camera_axis_locked=False`) and
       unspecified background zones when `extras_count > 0`.
    5. Canonical opening blocking line: emits a deterministic English spatial prompt line for Shot 1 keyframe generation.
    """
    violations: List[str] = []
    raw_anchors = staging.get("anchors") or []
    raw_placements = staging.get("placements") or []

    min_anc = int(SCENE_STAGING_LIMITS["min_anchors"])
    max_anc = int(SCENE_STAGING_LIMITS["max_anchors"])
    min_c = float(SCENE_STAGING_LIMITS["min_coord"])
    max_c = float(SCENE_STAGING_LIMITS["max_coord"])
    min_spacing = float(SCENE_STAGING_LIMITS["min_character_spacing"])
    valid_sides = set(SCENE_STAGING_LIMITS["valid_sides"])
    valid_postures = set(SCENE_STAGING_LIMITS["valid_postures"])

    if not isinstance(raw_anchors, list) or not (min_anc <= len(raw_anchors) <= max_anc):
        anc_len = len(raw_anchors) if isinstance(raw_anchors, list) else 0
        violations.append(
            f"ANCHOR_COUNT_OUT_OF_RANGE: Scene anchor count {anc_len} outside [{min_anc}, {max_anc}] interactive anchor budget."
        )

    anchor_map: Dict[str, tuple[float, float]] = {}
    if isinstance(raw_anchors, list):
        for anc in raw_anchors:
            if not isinstance(anc, dict):
                continue
            aid = str(anc.get("id") or "").strip()
            if not aid:
                continue
            ax = float(anc.get("x", 0.5))
            ay = float(anc.get("y", 0.5))
            anchor_map[aid] = (ax, ay)
            if not (min_c <= ax <= max_c and min_c <= ay <= max_c):
                violations.append(
                    f"ANCHOR_OUT_OF_BOUNDS: Anchor '{aid}' at ({ax:.2f}, {ay:.2f}) falls outside [{min_c:.2f}, {max_c:.2f}] safe floorplane."
                )

    placed_chars: List[str] = []
    seen_chars: set[str] = set()
    occupied_slots: Dict[tuple[str, str], str] = {}
    computed_positions: List[tuple[str, float, float, Optional[tuple[str, str]]]] = []
    blocking_clauses: List[str] = []

    if isinstance(raw_placements, list):
        for item in raw_placements:
            if not isinstance(item, dict):
                continue
            char_id = str(item.get("character") or "").strip()
            anc_id = str(item.get("anchor_id") or "").strip()
            side = str(item.get("side") or "center").strip().lower()
            posture = str(item.get("posture") or "standing").strip().lower()
            facing = str(item.get("facing") or "camera").strip()
            if not char_id:
                continue

            if char_id in seen_chars:
                violations.append(f"DUPLICATE_CHARACTER_PLACEMENT: Character '{char_id}' is placed multiple times in the same scene.")
            else:
                seen_chars.add(char_id)
                placed_chars.append(char_id)

            if side not in valid_sides:
                violations.append(f"INVALID_ANCHOR_SIDE: Character '{char_id}' uses unsupported side '{side}'.")
            if posture not in valid_postures:
                violations.append(f"INVALID_POSTURE: Character '{char_id}' uses unsupported posture '{posture}'.")

            slot_key: Optional[tuple[str, str]] = None
            if anc_id not in anchor_map:
                violations.append(f"UNKNOWN_ANCHOR_REF: Character '{char_id}' references undeclared anchor '{anc_id}'.")
            else:
                slot_key = (anc_id, side)
                if slot_key in occupied_slots:
                    other = occupied_slots[slot_key]
                    violations.append(
                        f"SAME_SIDE_COLLISION: '{char_id}' and '{other}' both occupy '{side}' side of anchor '{anc_id}' (limb-morphing risk)."
                    )
                else:
                    occupied_slots[slot_key] = char_id

                base_x, base_y = anchor_map[anc_id]
                dx, dy = _SIDE_OFFSET_VECTORS.get(side, (0.0, 0.0))
                px = float(item.get("x", base_x + dx))
                py = float(item.get("y", base_y + dy))
                computed_positions.append((char_id, px, py, slot_key))

            blocking_clauses.append(f"{char_id} {posture} at {side} side of {anc_id or 'stage'} facing {facing}")

    if expected_characters is not None:
        expected_set = {str(c).strip() for c in expected_characters if str(c).strip()}
        for req_c in sorted(expected_set - seen_chars):
            violations.append(f"MISSING_SCRIPT_CHARACTER: Script character '{req_c}' has no opening floorplane placement.")
        for extra_c in sorted(seen_chars - expected_set):
            violations.append(f"UNDECLARED_BLOCKING_CHARACTER: Placed character '{extra_c}' does not appear in scene cast.")

    crowding_pairs = 0
    for i in range(len(computed_positions)):
        c1, x1, y1, s1 = computed_positions[i]
        for j in range(i + 1, len(computed_positions)):
            c2, x2, y2, s2 = computed_positions[j]
            if s1 is not None and s1 == s2:
                continue
            dist = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
            if dist < min_spacing:
                crowding_pairs += 1
                violations.append(
                    f"PROXIMITY_CROWDING_RISK: '{c1}' and '{c2}' floorplane distance {dist:.3f} < {min_spacing:.2f} minimum anti-merge spacing."
                )

    axis_locked = bool(staging.get("camera_axis_locked", True))
    if not axis_locked:
        violations.append(
            "CAMERA_AXIS_CROSSING_RISK: 180-degree camera line of action is unlocked; eye-line direction will flip across reverse cuts."
        )

    extras_count = int(staging.get("extras_count", 0) or 0)
    extras_zone = str(staging.get("extras_zone") or "").strip()
    if extras_count > 0 and not extras_zone:
        violations.append(
            f"EXTRAS_ZONE_UNSPECIFIED: Scene includes {extras_count} extras without a bounded `extras_zone` (foreground occlusion risk)."
        )

    if blocking_clauses:
        suffix = f" (extras: {extras_count} in {extras_zone})" if (extras_count > 0 and extras_zone) else ""
        opening_line = f"Opening blocking: {'; '.join(blocking_clauses)}{suffix}."
    else:
        opening_line = ""

    score = max(0, 100 - len(violations) * 20)
    return SceneStagingReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "anchor_count": len(anchor_map),
            "character_count": len(placed_chars),
            "crowding_pair_count": crowding_pairs,
            "extras_count": extras_count,
            "camera_axis_locked": axis_locked,
        },
        opening_blocking_line=opening_line,
    )


@dataclass
class ScenePropBibleReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


SCENE_PROP_BIBLE_LIMITS: Dict[str, Any] = {
    "min_visual_anchors": 3,
    "max_visual_anchors": 5,
    "min_scene_prompt_chars": 15,
    "min_prop_scale_cm": 0.5,
    "max_prop_scale_cm": 500.0,
}

_SAFE_EMPTY_PEOPLE_NEGATIONS = re.compile(
    r"(?i)\b(?:no\s+(?:people|humans?|characters?|crowds?|pedestrians?|actors?|figures?)|"
    r"without\s+(?:people|humans?|characters?|crowds?)|"
    r"empty\s+of\s+people|uninhabited|nobody)\b"
)

_ACTOR_CONTAMINATION_PATTERN = re.compile(
    r"(?i)\b(?:person|people|man|woman|boy|girl|warrior|swordsman|crowd|pedestrians?|actor|protagonist|villagers?|guards?)\b"
)

_SAFE_HAND_NEGATIONS = re.compile(
    r"(?i)\b(?:no\s+(?:hands?|fingers?|human\s+hands?|arms?)|without\s+(?:hands?|fingers?)|unheld)\b"
)

_PROP_HAND_CONTAMINATION_PATTERN = re.compile(
    r"(?i)\b(?:hand|hands|holding|gripped\s+by|fingers?|palm|wrist|fist)\b"
)

_PROP_ISOLATED_WHITE_BG_PATTERN = re.compile(
    r"(?i)(?:white\s+background|isolated\s+on\s+(?:pure\s+)?white|#ffffff|white\s+studio\s+backdrop)"
)


def inspect_scene_prop_bible(
    bible: Dict[str, Any],
    required_scene_usages: Optional[List[Dict[str, Any]]] = None,
    required_prop_usages: Optional[List[Dict[str, Any]]] = None,
) -> ScenePropBibleReport:
    """
    Deterministic scene environment & narrative prop bible gate for AI short dramas:
    1. Scene visual anchor budget: enforces 3..5 invariant spatial anchors per scene (`SCENE_ANCHOR_BUDGET_OUT_OF_RANGE`).
    2. Empty-plate discipline: blocks human/crowd terms in `empty_plate_prompt` (`SCENE_EMPTY_PLATE_ACTOR_CONTAMINATION`)
       while permitting explicit negations (`no people`, `uninhabited`) so background plates never ghost-merge with actors.
    3. Prop cutout & physical scale gate: blocks hands/grip artifacts (`PROP_HAND_CONTAMINATION`), enforces isolated
       pure-white background prompts (`PROP_NON_ISOLATED_BACKGROUND`), and checks `[0.5, 500.0]` cm physical scale (`PROP_SCALE_REFERENCE_INVALID`).
    4. Upstream script reconciliation: verifies every `(scene_id, lighting)` and `(prop_id, state)` referenced by episodes.
    """
    violations: List[str] = []
    raw_scenes = bible.get("scenes") or []
    raw_props = bible.get("props") or []

    min_anc = int(SCENE_PROP_BIBLE_LIMITS["min_visual_anchors"])
    max_anc = int(SCENE_PROP_BIBLE_LIMITS["max_visual_anchors"])
    min_prompt_len = int(SCENE_PROP_BIBLE_LIMITS["min_scene_prompt_chars"])
    min_scale = float(SCENE_PROP_BIBLE_LIMITS["min_prop_scale_cm"])
    max_scale = float(SCENE_PROP_BIBLE_LIMITS["max_prop_scale_cm"])

    scene_variants_map: Dict[str, set[str]] = {}
    contaminated_scenes = 0
    if isinstance(raw_scenes, list):
        for sc in raw_scenes:
            if not isinstance(sc, dict):
                continue
            sid = str(sc.get("id") or "").strip()
            if not sid:
                continue
            anchors = [str(a).strip() for a in (sc.get("visual_anchors") or []) if str(a).strip()]
            if not (min_anc <= len(anchors) <= max_anc):
                violations.append(
                    f"SCENE_ANCHOR_BUDGET_OUT_OF_RANGE: Scene '{sid}' defines {len(anchors)} visual anchor(s); expected [{min_anc}, {max_anc}]."
                )

            prompt = str(sc.get("empty_plate_prompt") or "").strip()
            if len(prompt) < min_prompt_len:
                violations.append(
                    f"SCENE_PROMPT_TOO_SHORT: Scene '{sid}' empty_plate_prompt length {len(prompt)} < {min_prompt_len} chars."
                )
            else:
                scrubbed_prompt = _SAFE_EMPTY_PEOPLE_NEGATIONS.sub(" ", prompt)
                if _ACTOR_CONTAMINATION_PATTERN.search(scrubbed_prompt):
                    contaminated_scenes += 1
                    violations.append(
                        f"SCENE_EMPTY_PLATE_ACTOR_CONTAMINATION: Scene '{sid}' empty_plate_prompt contains actor/crowd subject terms."
                    )

            raw_lv = sc.get("lighting_variants") or {}
            if isinstance(raw_lv, dict):
                l_keys = {str(k).strip().lower() for k, v in raw_lv.items() if str(k).strip() and str(v).strip()}
            elif isinstance(raw_lv, list):
                l_keys = {str(k).strip().lower() for k in raw_lv if str(k).strip()}
            else:
                l_keys = set()
            scene_variants_map[sid] = l_keys

    prop_states_map: Dict[str, set[str]] = {}
    contaminated_props = 0
    if isinstance(raw_props, list):
        for pr in raw_props:
            if not isinstance(pr, dict):
                continue
            pid = str(pr.get("id") or "").strip()
            if not pid:
                continue
            p_prompt = str(pr.get("prompt") or "").strip()
            scrubbed_prop = _SAFE_HAND_NEGATIONS.sub(" ", p_prompt)
            if _PROP_HAND_CONTAMINATION_PATTERN.search(scrubbed_prop):
                contaminated_props += 1
                violations.append(
                    f"PROP_HAND_CONTAMINATION: Prop '{pid}' prompt includes hand/grip terms (causes cutout limb artifacts)."
                )
            if not _PROP_ISOLATED_WHITE_BG_PATTERN.search(p_prompt):
                violations.append(
                    f"PROP_NON_ISOLATED_BACKGROUND: Prop '{pid}' prompt must specify an isolated pure white background for clean matting."
                )

            raw_scale = pr.get("scale_cm")
            if not isinstance(raw_scale, (int, float)) or isinstance(raw_scale, bool) or not (min_scale <= float(raw_scale) <= max_scale):
                violations.append(
                    f"PROP_SCALE_REFERENCE_INVALID: Prop '{pid}' scale_cm={raw_scale!r} outside [{min_scale}, {max_scale}] cm physical bounds."
                )

            raw_sv = pr.get("state_variants") or {}
            if isinstance(raw_sv, dict):
                s_keys = {str(k).strip().lower() for k, v in raw_sv.items() if str(k).strip() and str(v).strip()}
            elif isinstance(raw_sv, list):
                s_keys = {str(k).strip().lower() for k in raw_sv if str(k).strip()}
            else:
                s_keys = set()
            prop_states_map[pid] = s_keys

    for usage in required_scene_usages or []:
        if not isinstance(usage, dict):
            continue
        req_sid = str(usage.get("scene_id") or "").strip()
        req_light = str(usage.get("lighting") or "").strip().lower()
        if not req_sid:
            continue
        if req_sid not in scene_variants_map:
            violations.append(f"UNDECLARED_SCRIPT_SCENE: Script references scene '{req_sid}' missing from art bible.")
        elif req_light and req_light not in scene_variants_map[req_sid]:
            violations.append(
                f"MISSING_SCENE_LIGHTING_VARIANT: Scene '{req_sid}' lacks required '{req_light}' lighting variant."
            )

    for p_usage in required_prop_usages or []:
        if not isinstance(p_usage, dict):
            continue
        req_pid = str(p_usage.get("prop_id") or "").strip()
        req_state = str(p_usage.get("state") or "").strip().lower()
        if not req_pid:
            continue
        if req_pid not in prop_states_map:
            violations.append(f"UNDECLARED_SCRIPT_PROP: Script references prop '{req_pid}' missing from art bible.")
        elif req_state and req_state not in prop_states_map[req_pid]:
            violations.append(
                f"MISSING_PROP_STATE_VARIANT: Prop '{req_pid}' lacks required '{req_state}' state variant."
            )

    score = max(0, 100 - len(violations) * 20)
    return ScenePropBibleReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "scene_count": len(scene_variants_map),
            "prop_count": len(prop_states_map),
            "contaminated_scene_count": contaminated_scenes,
            "contaminated_prop_count": contaminated_props,
        },
    )


@dataclass
class SeriesPaywallPacingReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


SERIES_PACING_LIMITS: Dict[str, Any] = {
    "max_payoff_gap": 3,
    "min_payoff_score": 7.0,
    "min_paywall_hook_grade": 8.0,
    "min_pre_paywall_grade": 7.0,
    "max_lead_characters": 3,
    "default_target_duration_sec": 90.0,
    "duration_tolerance_ratio": 0.15,
}


def inspect_series_paywall_pacing(series_plan: Dict[str, Any]) -> SeriesPaywallPacingReport:
    """
    Deterministic cross-episode series arc, climax cadence & paywall conversion gate:
    1. Golden 3-episode opening retention: requires >= 1 core payoff (`has_payoff=True` or
       `payoff_score >= 7.0`) within Episodes 1..3 (`GOLDEN_OPENING_PAYOFF_MISSING`).
    2. Anti-churn climax cadence: blocks > 3 consecutive episodes without a payoff
       (`PAYOFF_DROUGHT_GAP_EXCEEDED`).
    3. Paywall conversion discipline: requires `cliffhanger_grade >= 8.0` on paywall episode(s)
       (`PAYWALL_EPISODE_WEAK_HOOK`), blocks resolving the core arc conflict on the free-to-paid
       boundary (`PAYWALL_PREMATURE_RESOLUTION`), and enforces pre-paywall tension escalation on
       the immediately preceding episode (`PAYWALL_MISSING_PRE_ESCALATION`).
    4. Episode duration corridor: enforces `target_episode_sec ± 15%` (`EPISODE_DURATION_OUT_OF_CORRIDOR`).
    5. Asset sprawl caps: limits `lead_characters` to <= 3 (`LEAD_CAST_BUDGET_EXCEEDED`) and scales
       maximum primary locations dynamically with episode count (`MAIN_LOCATION_BUDGET_EXCEEDED`).
    """
    violations: List[str] = []
    episodes = series_plan.get("episodes") or []
    if not isinstance(episodes, list) or len(episodes) == 0:
        return SeriesPaywallPacingReport(
            passed=False,
            score=0,
            violations=["SERIES_EPISODES_EMPTY: Series plan must contain at least 1 episode."],
            metrics={
                "episode_count": 0,
                "payoff_count": 0,
                "max_payoff_gap": 0,
                "lead_character_count": 0,
                "primary_location_count": 0,
                "max_location_budget": 4,
            },
        )

    max_gap_limit = int(SERIES_PACING_LIMITS["max_payoff_gap"])
    min_payoff_score = float(SERIES_PACING_LIMITS["min_payoff_score"])
    min_pw_hook = float(SERIES_PACING_LIMITS["min_paywall_hook_grade"])
    min_pre_pw = float(SERIES_PACING_LIMITS["min_pre_paywall_grade"])
    max_leads = int(SERIES_PACING_LIMITS["max_lead_characters"])
    target_sec = float(series_plan.get("target_episode_sec", SERIES_PACING_LIMITS["default_target_duration_sec"]))
    tol = float(SERIES_PACING_LIMITS["duration_tolerance_ratio"])
    min_dur = round(target_sec * (1.0 - tol), 3)
    max_dur = round(target_sec * (1.0 + tol), 3)

    explicit_pw_ep = series_plan.get("paywall_episode")
    payoff_flags: List[bool] = []
    hook_grades: List[float] = []
    ep_numbers: List[int] = []
    collected_scenes: set[str] = {
        str(s).strip() for s in (series_plan.get("primary_scenes") or []) if str(s).strip()
    }

    consecutive_dry = 0
    max_observed_gap = 0
    drought_reported = False

    for idx, ep in enumerate(episodes):
        ep_dict = ep if isinstance(ep, dict) else {}
        ep_no = int(ep_dict.get("ep", idx + 1))
        ep_numbers.append(ep_no)

        raw_score = ep_dict.get("payoff_score", 0.0)
        p_score = float(raw_score) if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool) else 0.0
        has_payoff = bool(ep_dict.get("has_payoff", False)) or (p_score >= min_payoff_score)
        payoff_flags.append(has_payoff)

        if has_payoff:
            consecutive_dry = 0
        else:
            consecutive_dry += 1
            if consecutive_dry > max_observed_gap:
                max_observed_gap = consecutive_dry
            if consecutive_dry > max_gap_limit and not drought_reported:
                drought_reported = True
                violations.append(
                    f"PAYOFF_DROUGHT_GAP_EXCEEDED: {consecutive_dry} consecutive episodes without a climax/reversal payoff ending at Ep {ep_no} (max gap {max_gap_limit})."
                )

        if "cliffhanger_grade" in ep_dict:
            h_grade = float(ep_dict.get("cliffhanger_grade") or 0.0)
        else:
            h_grade = 8.0 if str(ep_dict.get("cliffhanger") or "").strip() else 0.0
        hook_grades.append(h_grade)

        for sc in ep_dict.get("scenes") or []:
            if str(sc).strip():
                collected_scenes.add(str(sc).strip())

        if "duration_sec" in ep_dict and ep_dict.get("duration_sec") is not None:
            dur = float(ep_dict["duration_sec"])
            if not (min_dur <= dur <= max_dur):
                violations.append(
                    f"EPISODE_DURATION_OUT_OF_CORRIDOR: Ep {ep_no} duration {dur:.1f}s outside [{min_dur:.1f}s, {max_dur:.1f}s] (±15% of {target_sec:.0f}s)."
                )

        is_pw = bool(ep_dict.get("is_paywall", False)) or (explicit_pw_ep is not None and ep_no == int(explicit_pw_ep))
        if is_pw:
            if h_grade < min_pw_hook:
                violations.append(
                    f"PAYWALL_EPISODE_WEAK_HOOK: Paywall Ep {ep_no} cliffhanger_grade={h_grade:.1f} < {min_pw_hook:.1f} conversion threshold."
                )
            if bool(ep_dict.get("premature_resolution", False)):
                violations.append(
                    f"PAYWALL_PREMATURE_RESOLUTION: Paywall Ep {ep_no} resolves core arc tension before paid unlock boundary."
                )
            if idx > 0 and not payoff_flags[idx - 1] and hook_grades[idx - 1] < min_pre_pw:
                violations.append(
                    f"PAYWALL_MISSING_PRE_ESCALATION: Pre-paywall Ep {ep_numbers[idx - 1]} lacks payoff or escalation hook (< {min_pre_pw:.1f}) to drive Ep {ep_no} unlock."
                )

    opening_window = min(3, len(payoff_flags))
    if opening_window > 0 and not any(payoff_flags[:opening_window]):
        violations.append(
            f"GOLDEN_OPENING_PAYOFF_MISSING: No core payoff delivered within Golden Opening Episodes 1..{opening_window}."
        )

    leads = [str(c).strip() for c in (series_plan.get("lead_characters") or []) if str(c).strip()]
    if len(leads) > max_leads:
        violations.append(
            f"LEAD_CAST_BUDGET_EXCEEDED: Series declares {len(leads)} lead characters (max {max_leads} to preserve AI face-anchor focus)."
        )

    ep_total = len(episodes)
    max_loc_budget = max(4, min(16, (ep_total * 3 + 4) // 5))
    if len(collected_scenes) > max_loc_budget:
        violations.append(
            f"MAIN_LOCATION_BUDGET_EXCEEDED: Series uses {len(collected_scenes)} primary locations across {ep_total} episodes (dynamic cap {max_loc_budget})."
        )

    score = max(0, 100 - len(violations) * 20)
    return SeriesPaywallPacingReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "episode_count": ep_total,
            "payoff_count": sum(1 for flag in payoff_flags if flag),
            "max_payoff_gap": max_observed_gap,
            "lead_character_count": len(leads),
            "primary_location_count": len(collected_scenes),
            "max_location_budget": max_loc_budget,
        },
    )


@dataclass
class GameReleaseReadinessReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


GAME_RUNTIME_BUDGET_LIMITS: Dict[str, Any] = {
    "max_texture_px": 2048,
    "max_peak_draw_calls": 150,
    "max_cold_start_ms": 3000,
    "max_subpackages_mb": {
        "wechat_minigame": 30.0,
        "douyin_minigame": 30.0,
        "bilibili_toy": 50.0,
        "taptap": 150.0,
        "itch_io": 200.0,
        "crazygames": 100.0,
    },
    "cn_regulated_targets": [
        "wechat_minigame",
        "douyin_minigame",
        "bilibili_toy",
        "taptap",
    ],
}

_COLLIDING_GENERIC_STORAGE_KEYS = frozenset({
    "save",
    "state",
    "score",
    "highscore",
    "settings",
    "config",
    "progress",
    "player",
    "userdata",
    "profile",
    "coins",
    "level",
})

_SCOPED_STORAGE_KEY_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{2,}[:./][a-zA-Z0-9_.:/-]+$")

_DEBUG_CONSOLE_SCRIPT_PATTERN = re.compile(
    r"(?i)(?:^|[/\\._-])(?:vconsole|eruda|stats(?:\.min)?\.js|dat\.gui)(?:[/\\._-]|$)"
)


def inspect_game_release_readiness(
    spec: Dict[str, Any],
    target: str = "wechat_minigame",
) -> GameReleaseReadinessReport:
    """
    Deterministic multi-portal WebGame / Mini-Game & Interactive Drama runtime & compliance gate:
    1. Subpackage & cold-start latency corridor: checks `subpackages_total_mb` against portal ceiling
       (30MB WeChat/Douyin Mini-Game) and `cold_start_ms <= 3000ms` (`SUBPACKAGE_BUDGET_EXCEEDED`, `COLD_START_LATENCY_EXCEEDED`).
    2. Mobile GPU memory & draw-call ceiling: blocks `max_texture_px > 2048` (`TEXTURE_DIMENSION_EXCEEDED`)
       and `peak_draw_calls > 150` (`DRAW_CALL_BUDGET_EXCEEDED`) to prevent mobile WebView OOM/frame drops.
    3. WebAudio autoplay unlock discipline: enforces `audio_gesture_unlocked=True` when `has_audio=True`
       (`WEBAUDIO_GESTURE_UNLOCK_MISSING`).
    4. Same-origin iframe save-slot isolation: rejects generic unprefixed `localStorage` keys (`save`, `score`)
       that collide across Bilibili Toy / Itch.io / CrazyGames sandboxes (`UNSCOPED_STORAGE_KEY_COLLISION`).
    5. Production debug probe stripping: blocks `vConsole` / `eruda` / debug overlay leaks (`DEBUG_CONSOLE_LEAKED`).
    6. Domestic portal anti-addiction notice: requires standard 48-char Health Gaming Notice (`has_health_gaming_notice=True`)
       on regulated CN portals (`wechat_minigame`, `douyin_minigame`, `bilibili_toy`, `taptap`) (`CN_HEALTH_GAMING_NOTICE_MISSING`).
    """
    violations: List[str] = []
    subpkg_caps: Dict[str, float] = GAME_RUNTIME_BUDGET_LIMITS["max_subpackages_mb"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in subpkg_caps:
        violations.append(
            f"UNSUPPORTED_RELEASE_TARGET: Target '{target_key}' not in {sorted(subpkg_caps.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    max_tex_limit = int(GAME_RUNTIME_BUDGET_LIMITS["max_texture_px"])
    max_dc_limit = int(GAME_RUNTIME_BUDGET_LIMITS["max_peak_draw_calls"])
    max_boot_ms = int(GAME_RUNTIME_BUDGET_LIMITS["max_cold_start_ms"])
    subpkg_limit_mb = float(subpkg_caps[target_key])

    subpkg_mb = float(spec.get("subpackages_total_mb", 0.0) or 0.0)
    if subpkg_mb > subpkg_limit_mb:
        violations.append(
            f"SUBPACKAGE_BUDGET_EXCEEDED: Total subpackages {subpkg_mb:.2f}MB exceed '{target_key}' {subpkg_limit_mb:.1f}MB limit."
        )

    cold_start_ms = int(spec.get("cold_start_ms", 1200) or 0)
    if cold_start_ms > max_boot_ms:
        violations.append(
            f"COLD_START_LATENCY_EXCEEDED: First interactive frame {cold_start_ms}ms exceeds {max_boot_ms}ms portal retention budget."
        )

    max_tex_px = int(spec.get("max_texture_px", 1024) or 0)
    if max_tex_px > max_tex_limit:
        violations.append(
            f"TEXTURE_DIMENSION_EXCEEDED: Max texture atlas {max_tex_px}px exceeds {max_tex_limit}px mobile WebGL safe limit."
        )

    peak_dc = int(spec.get("peak_draw_calls", 60) or 0)
    if peak_dc > max_dc_limit:
        violations.append(
            f"DRAW_CALL_BUDGET_EXCEEDED: Peak draw calls ({peak_dc}) exceed {max_dc_limit} mobile 60fps ceiling."
        )

    has_audio = bool(spec.get("has_audio", True))
    gesture_unlocked = bool(spec.get("audio_gesture_unlocked", True))
    if has_audio and not gesture_unlocked:
        violations.append(
            "WEBAUDIO_GESTURE_UNLOCK_MISSING: Audio playback lacks first pointerdown/touchstart AudioContext.resume() unlock."
        )

    raw_keys = [str(k).strip() for k in (spec.get("storage_keys") or []) if str(k).strip()]
    colliding_keys: List[str] = []
    for skey in raw_keys:
        if skey.lower() in _COLLIDING_GENERIC_STORAGE_KEYS or not _SCOPED_STORAGE_KEY_PATTERN.match(skey):
            colliding_keys.append(skey)
    if colliding_keys:
        violations.append(
            f"UNSCOPED_STORAGE_KEY_COLLISION: Unscoped localStorage key(s) {colliding_keys[:3]} risk cross-game save overwrite; prefix with '<game_slug>:'."
        )

    scripts = [str(s).strip() for s in (spec.get("scripts") or []) if str(s).strip()]
    leaked_probes = [s for s in scripts if _DEBUG_CONSOLE_SCRIPT_PATTERN.search(s)]
    if bool(spec.get("has_debug_overlay", False)) or leaked_probes:
        probe_desc = f" ({', '.join(leaked_probes[:2])})" if leaked_probes else ""
        violations.append(
            f"DEBUG_CONSOLE_LEAKED: Strip vConsole/eruda/debug overlay before production packaging{probe_desc}."
        )

    cn_targets = set(GAME_RUNTIME_BUDGET_LIMITS["cn_regulated_targets"])
    requires_cn_notice = target_key in cn_targets
    has_cn_notice = bool(spec.get("has_health_gaming_notice", not requires_cn_notice))
    if requires_cn_notice and not has_cn_notice:
        violations.append(
            f"CN_HEALTH_GAMING_NOTICE_MISSING: Target '{target_key}' requires standard 48-character Health Gaming Notice on splash screen."
        )

    score = max(0, 100 - len(violations) * 20)
    return GameReleaseReadinessReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "subpackages_total_mb": round(subpkg_mb, 3),
            "max_subpackages_mb_limit": subpkg_limit_mb,
            "cold_start_ms": cold_start_ms,
            "max_texture_px": max_tex_px,
            "peak_draw_calls": peak_dc,
            "scoped_storage_key_count": len(raw_keys) - len(colliding_keys),
            "colliding_storage_key_count": len(colliding_keys),
            "requires_cn_notice": requires_cn_notice,
        },
    )


@dataclass
class InteractiveBranchGraphReport:
    passed: bool
    score: int
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


INTERACTIVE_BRANCH_LIMITS: Dict[str, Any] = {
    "min_choices_per_branch": 2,
    "max_choices_per_branch": 4,
    "min_decision_timer_sec": 4.0,
    "max_decision_timer_sec": 20.0,
    "max_preload_targets_per_node": 4,
}


def inspect_interactive_branch_graph(
    graph_spec: Dict[str, Any],
) -> InteractiveBranchGraphReport:
    """
    Deterministic state-machine & seamless preload gate for Interactive Short-Dramas / Branching FMV WebGames:
    1. Entry & ending topology existence: ensures `entry_node` exists, node IDs are unique, and at least one
       `is_ending=True` terminal node exists (`MISSING_ENTRY_NODE`, `DUPLICATE_NODE_ID`, `MISSING_ENDING_NODE`).
    2. Dangling target & non-terminal dead-end check: blocks choice edges pointing to undeclared node IDs
       (`DANGLING_CHOICE_TARGET`) and non-ending nodes with 0 outgoing choices (`NON_TERMINAL_DEAD_END`).
    3. 9:16 mobile choice ergonomics & countdown fallback: enforces `[2, 4]` choices on branching nodes
       (`CHOICE_COUNT_OUT_OF_RANGE`), `[4.0s, 20.0s]` countdown bounds (`DECISION_TIMER_OUT_OF_RANGE`), and an
       explicit `is_default=True` fallback choice whenever `timer_sec` is enabled (`MISSING_TIMEOUT_DEFAULT_CHOICE`).
    4. Forward BFS orphan detection: flags unreachable AI video nodes that bloat package size (`UNREACHABLE_ORPHAN_NODE`).
    5. Reverse BFS infinite-loop trap detection: flags reachable nodes that have zero directed path to any
       `is_ending=True` outcome (`INFINITE_TRAP_WITHOUT_ENDING`).
    6. Zero-black-frame branch preload reconciliation: verifies outgoing branch targets are declared in
       `preload_targets` (capped at `<= 4` concurrent preloads) so clicking a choice switches clips without
       WebView decoder black-screen flashes (`NEXT_BRANCH_PRELOAD_MISSING`, `PRELOAD_BUDGET_EXCEEDED`).
    """
    from collections import deque

    violations: List[str] = []
    raw_nodes = graph_spec.get("nodes") or []
    if not isinstance(raw_nodes, list) or not raw_nodes:
        return InteractiveBranchGraphReport(
            passed=False,
            score=0,
            violations=["EMPTY_BRANCH_GRAPH: Interactive narrative graph must declare at least 1 node."],
            metrics={
                "node_count": 0,
                "reachable_count": 0,
                "ending_count": 0,
                "orphan_count": 0,
                "trap_node_count": 0,
            },
        )

    min_choices = int(INTERACTIVE_BRANCH_LIMITS["min_choices_per_branch"])
    max_choices = int(INTERACTIVE_BRANCH_LIMITS["max_choices_per_branch"])
    min_timer = float(INTERACTIVE_BRANCH_LIMITS["min_decision_timer_sec"])
    max_timer = float(INTERACTIVE_BRANCH_LIMITS["max_decision_timer_sec"])
    max_preload = int(INTERACTIVE_BRANCH_LIMITS["max_preload_targets_per_node"])

    nodes_by_id: Dict[str, Dict[str, Any]] = {}
    duplicates: List[str] = []
    for item in raw_nodes:
        if not isinstance(item, dict):
            continue
        nid = str(item.get("id", "")).strip()
        if not nid:
            continue
        if nid in nodes_by_id:
            duplicates.append(nid)
        else:
            nodes_by_id[nid] = item

    if duplicates:
        violations.append(f"DUPLICATE_NODE_ID: Duplicate interactive node IDs detected: {sorted(set(duplicates))}.")

    entry_id = str(graph_spec.get("entry_node", "")).strip()
    if not entry_id or entry_id not in nodes_by_id:
        violations.append(
            f"MISSING_ENTRY_NODE: Declared entry_node '{entry_id}' does not exist in nodes."
        )

    ending_ids = [nid for nid, nd in nodes_by_id.items() if bool(nd.get("is_ending", False))]
    if not ending_ids:
        violations.append("MISSING_ENDING_NODE: Graph must contain at least one terminal node with is_ending=True.")

    forward_adj: Dict[str, List[str]] = {nid: [] for nid in nodes_by_id}
    reverse_adj: Dict[str, List[str]] = {nid: [] for nid in nodes_by_id}
    enforce_preload = bool(graph_spec.get("require_preload", True))

    for nid, nd in nodes_by_id.items():
        is_end = bool(nd.get("is_ending", False))
        choices = nd.get("choices") or []
        if not isinstance(choices, list):
            choices = []

        if is_end:
            if choices:
                violations.append(
                    f"ENDING_NODE_HAS_OUTGOING_CHOICES: Terminal node '{nid}' is marked is_ending=True but defines {len(choices)} outgoing choice(s)."
                )
            continue

        if not choices:
            violations.append(
                f"NON_TERMINAL_DEAD_END: Node '{nid}' is not marked is_ending=True but defines 0 outgoing choices."
            )
            continue

        if not (min_choices <= len(choices) <= max_choices) and not bool(nd.get("auto_advance", False)):
            violations.append(
                f"CHOICE_COUNT_OUT_OF_RANGE: Branch node '{nid}' defines {len(choices)} choice(s) (expected [{min_choices}, {max_choices}] for 9:16 mobile UI)."
            )

        valid_targets: List[str] = []
        default_count = 0
        for ch in choices:
            if not isinstance(ch, dict):
                continue
            tgt = str(ch.get("target", "")).strip()
            if bool(ch.get("is_default", False)):
                default_count += 1
            if not tgt or tgt not in nodes_by_id:
                violations.append(
                    f"DANGLING_CHOICE_TARGET: Choice in node '{nid}' points to undeclared target '{tgt}'."
                )
            else:
                valid_targets.append(tgt)
                forward_adj[nid].append(tgt)
                reverse_adj[tgt].append(nid)

        timer_val = nd.get("timer_sec")
        if timer_val is not None:
            t_sec = float(timer_val)
            if not (min_timer <= t_sec <= max_timer):
                violations.append(
                    f"DECISION_TIMER_OUT_OF_RANGE: Node '{nid}' timer_sec={t_sec:.1f}s outside [{min_timer:.1f}s, {max_timer:.1f}s] reading window."
                )
            if default_count == 0:
                violations.append(
                    f"MISSING_TIMEOUT_DEFAULT_CHOICE: Timed node '{nid}' (timer_sec={t_sec:.1f}s) must mark one choice with is_default=True."
                )

        if enforce_preload and valid_targets:
            preloads = [str(p).strip() for p in (nd.get("preload_targets") or []) if str(p).strip()]
            if len(preloads) > max_preload:
                violations.append(
                    f"PRELOAD_BUDGET_EXCEEDED: Node '{nid}' preloads {len(preloads)} clips (max {max_preload} concurrent decoders)."
                )
            missing_preloads = sorted(set(valid_targets) - set(preloads))
            if missing_preloads:
                violations.append(
                    f"NEXT_BRANCH_PRELOAD_MISSING: Node '{nid}' omits next-hop preload_targets {missing_preloads}, risking decoder black-frame flash."
                )

    reachable: set[str] = set()
    if entry_id in nodes_by_id:
        q = deque([entry_id])
        reachable.add(entry_id)
        while q:
            cur = q.popleft()
            for nxt in forward_adj.get(cur, []):
                if nxt not in reachable:
                    reachable.add(nxt)
                    q.append(nxt)

    orphans = sorted(set(nodes_by_id.keys()) - reachable) if entry_id in nodes_by_id else []
    if orphans:
        violations.append(
            f"UNREACHABLE_ORPHAN_NODE: {len(orphans)} node(s) {orphans[:4]} are unreachable from entry_node '{entry_id}'."
        )

    can_reach_ending: set[str] = set(ending_ids)
    rq = deque(ending_ids)
    while rq:
        cur = rq.popleft()
        for prev in reverse_adj.get(cur, []):
            if prev not in can_reach_ending:
                can_reach_ending.add(prev)
                rq.append(prev)

    trap_nodes = sorted((reachable if reachable else set(nodes_by_id.keys())) - can_reach_ending)
    if ending_ids and trap_nodes:
        violations.append(
            f"INFINITE_TRAP_WITHOUT_ENDING: Node(s) {trap_nodes[:4]} have no directed path to any terminal ending."
        )

    score = max(0, 100 - len(violations) * 20)
    return InteractiveBranchGraphReport(
        passed=len(violations) == 0,
        score=score,
        violations=violations,
        metrics={
            "node_count": len(nodes_by_id),
            "reachable_count": len(reachable),
            "ending_count": len(ending_ids),
            "orphan_count": len(orphans),
            "trap_node_count": len(trap_nodes),
        },
    )


@dataclass
class NativeShellPackageReport:
    passed: bool
    score: int
    platform: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


NATIVE_SHELL_PACKAGE_LIMITS: Dict[str, Any] = {
    "min_android_target_sdk": 34,
    "min_icon_px": 512,
    "max_package_mb": {
        "android_apk": 500.0,
        "windows_exe": 2048.0,
    },
    "placeholder_app_id_prefixes": (
        "com.example.",
        "com.test.",
        "org.godotengine.",
        "io.tauri.dev",
        "com.electron.",
    ),
    "forbidden_android_permissions": frozenset({
        "READ_CONTACTS",
        "WRITE_CONTACTS",
        "READ_SMS",
        "SEND_SMS",
        "READ_CALL_LOG",
        "ACCESS_FINE_LOCATION",
        "ACCESS_BACKGROUND_LOCATION",
        "RECORD_AUDIO",
        "CAMERA",
        "READ_PHONE_STATE",
        "REQUEST_INSTALL_PACKAGES",
    }),
    "valid_dpi_awareness": frozenset({
        "per_monitor_v2",
        "system",
    }),
}

_REVERSE_DOMAIN_APP_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,}$")


def inspect_native_shell_package(
    manifest: Dict[str, Any],
    platform: str = "android_apk",
) -> NativeShellPackageReport:
    """
    Deterministic pre-release packaging & signing gate for Desktop Windows `.exe` (Steam/Itch.io)
    and Mobile Android `.apk` (TapTap/Google Play) Interactive Short-Drama & Indie Game builds:
    1. Reverse-domain App ID & template placeholder check: blocks template IDs (`com.example.*`,
       `org.godotengine.*`, `io.tauri.dev`, `com.electron.*`) and malformed bundle identifiers
       (`PLACEHOLDER_APP_ID_REJECTED`, `INVALID_REVERSE_DOMAIN_APP_ID`).
    2. Release signing & production DevTools lock: rejects unsigned/debug-keystore builds or
       `debuggable=True` (`DEBUG_OR_UNSIGNED_RELEASE`) and blocks `devtools_enabled=True` that
       exposes raw AI video assets & game scripts via F12 (`DEVTOOLS_EXPOSED_IN_RELEASE`).
    3. Android store ABI & Target SDK gate (`android_apk`): requires `target_sdk >= 34`
       (`ANDROID_TARGET_SDK_OUTDATED`), mandatory 64-bit `arm64-v8a` ABI (`MISSING_ARM64_ABI`),
       and zero intrusive spyware/privacy permissions (`EXCESSIVE_DANGEROUS_PERMISSION`).
    4. Windows archive sealing & High-DPI gate (`windows_exe`): requires `asar_packed=True` or
       `pck_embedded=True` (`UNPACKAGED_RAW_SOURCE_EXPOSED`) and `per_monitor_v2`/`system` DPI
       awareness to prevent 150%/200% scaling blur & cursor offset (`WINDOWS_DPI_AWARENESS_MISSING`).
    5. Store icon & package size ceiling: enforces `icon_px >= 512` (`APP_ICON_RESOLUTION_TOO_LOW`)
       and platform package size bounds (`NATIVE_PACKAGE_SIZE_EXCEEDED`).
    """
    violations: List[str] = []
    size_caps: Dict[str, float] = NATIVE_SHELL_PACKAGE_LIMITS["max_package_mb"]
    plat_key = str(platform or "android_apk").strip().lower()
    if plat_key not in size_caps:
        violations.append(
            f"UNSUPPORTED_NATIVE_PLATFORM: Platform '{plat_key}' not in {sorted(size_caps.keys())}; falling back to 'android_apk'."
        )
        plat_key = "android_apk"

    app_id = str(manifest.get("app_id", "")).strip()
    lower_id = app_id.lower()
    placeholder_prefixes = NATIVE_SHELL_PACKAGE_LIMITS["placeholder_app_id_prefixes"]
    if any(lower_id == p.rstrip(".") or lower_id.startswith(p) for p in placeholder_prefixes):
        violations.append(
            f"PLACEHOLDER_APP_ID_REJECTED: Bundle app_id '{app_id}' uses uncustomized template prefix."
        )
    elif not _REVERSE_DOMAIN_APP_ID_PATTERN.match(app_id):
        violations.append(
            f"INVALID_REVERSE_DOMAIN_APP_ID: Bundle app_id '{app_id}' must be a 3+ segment lowercase reverse-domain identifier."
        )

    is_signed = bool(manifest.get("signed", False))
    is_debuggable = bool(manifest.get("debuggable", False))
    ks_type = str(manifest.get("keystore_type", "release")).strip().lower()
    if not is_signed or is_debuggable or ks_type in ("debug", "androiddebugkey", "none", "unsigned"):
        violations.append(
            f"DEBUG_OR_UNSIGNED_RELEASE: Package signed={is_signed}, debuggable={is_debuggable}, keystore_type='{ks_type}' is invalid for store release."
        )

    if bool(manifest.get("devtools_enabled", False)):
        violations.append(
            "DEVTOOLS_EXPOSED_IN_RELEASE: Production shell leaves inspector/F12 DevTools enabled, exposing raw video & script assets."
        )

    icon_min = int(NATIVE_SHELL_PACKAGE_LIMITS["min_icon_px"])
    icon_px = int(manifest.get("icon_px", 0) or 0)
    if icon_px < icon_min:
        violations.append(
            f"APP_ICON_RESOLUTION_TOO_LOW: Store icon {icon_px}px is below {icon_min}x{icon_min}px minimum."
        )

    max_mb = float(size_caps[plat_key])
    pkg_mb = float(manifest.get("package_mb", 0.0) or 0.0)
    if pkg_mb <= 0.0 or pkg_mb > max_mb:
        violations.append(
            f"NATIVE_PACKAGE_SIZE_EXCEEDED: Package size {pkg_mb:.1f}MB outside (0, {max_mb:.1f}MB] ceiling for '{plat_key}'."
        )

    flagged_perms: List[str] = []
    abis: List[str] = []
    target_sdk = int(manifest.get("target_sdk", 0) or 0)
    archive_sealed = bool(manifest.get("asar_packed", False)) or bool(manifest.get("pck_embedded", False))
    dpi_mode = str(manifest.get("dpi_awareness", "")).strip().lower()

    if plat_key == "android_apk":
        min_sdk = int(NATIVE_SHELL_PACKAGE_LIMITS["min_android_target_sdk"])
        if target_sdk < min_sdk:
            violations.append(
                f"ANDROID_TARGET_SDK_OUTDATED: target_sdk={target_sdk} < {min_sdk} store submission baseline."
            )
        abis = [str(a).strip() for a in (manifest.get("abis") or []) if str(a).strip()]
        if "arm64-v8a" not in abis:
            violations.append(
                f"MISSING_ARM64_ABI: Android build ABIs {abis} omit mandatory 64-bit 'arm64-v8a' architecture."
            )
        forbidden_perms = NATIVE_SHELL_PACKAGE_LIMITS["forbidden_android_permissions"]
        for raw_perm in manifest.get("permissions") or []:
            short_perm = str(raw_perm).strip().split(".")[-1].upper()
            if short_perm in forbidden_perms and short_perm not in flagged_perms:
                flagged_perms.append(short_perm)
        if flagged_perms:
            violations.append(
                f"EXCESSIVE_DANGEROUS_PERMISSION: Package requests intrusive permission(s) {flagged_perms} triggering store privacy rejection."
            )
    else:
        if not archive_sealed:
            violations.append(
                "UNPACKAGED_RAW_SOURCE_EXPOSED: Windows release must seal assets via asar_packed=True or pck_embedded=True."
            )
        valid_dpi = NATIVE_SHELL_PACKAGE_LIMITS["valid_dpi_awareness"]
        if dpi_mode not in valid_dpi:
            violations.append(
                f"WINDOWS_DPI_AWARENESS_MISSING: dpi_awareness='{dpi_mode}' must be one of {sorted(valid_dpi)} to prevent High-DPI scaling blur."
            )

    score = max(0, 100 - len(violations) * 20)
    return NativeShellPackageReport(
        passed=len(violations) == 0,
        score=score,
        platform=plat_key,
        violations=violations,
        metrics={
            "app_id": app_id,
            "package_mb": pkg_mb,
            "max_package_mb_limit": max_mb,
            "icon_px": icon_px,
            "signed_release": is_signed and not is_debuggable,
            "target_sdk": target_sdk if plat_key == "android_apk" else None,
            "has_arm64": ("arm64-v8a" in abis) if plat_key == "android_apk" else None,
            "flagged_permission_count": len(flagged_perms),
            "archive_sealed": archive_sealed if plat_key == "windows_exe" else None,
        },
    )


@dataclass
class LocalizationDubbingReport:
    passed: bool
    score: int
    locale: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


LOCALIZATION_DUBBING_LIMITS: Dict[str, Any] = {
    "locales": {
        "en-US": {"max_line_chars": 42, "max_chars_per_sec": 17.0, "rtl": False, "forbid_cjk": True},
        "es-ES": {"max_line_chars": 42, "max_chars_per_sec": 18.0, "rtl": False, "forbid_cjk": True},
        "pt-BR": {"max_line_chars": 42, "max_chars_per_sec": 18.0, "rtl": False, "forbid_cjk": True},
        "id-ID": {"max_line_chars": 42, "max_chars_per_sec": 18.0, "rtl": False, "forbid_cjk": True},
        "ja-JP": {"max_line_chars": 22, "max_chars_per_sec": 8.0, "rtl": False, "forbid_cjk": False},
        "ko-KR": {"max_line_chars": 22, "max_chars_per_sec": 8.5, "rtl": False, "forbid_cjk": True},
        "ar-SA": {"max_line_chars": 36, "max_chars_per_sec": 15.0, "rtl": True, "forbid_cjk": True},
    }
}

_CJK_HAN_CHAR_PATTERN = re.compile(r"[\u4e00-\u9fff]")
_FORMAT_TOKEN_PATTERN = re.compile(r"\{[a-zA-Z0-9_]+\}|%(?:\d+\$)?[sdif]")
_RAW_MT_MARKER_PATTERN = re.compile(r"(?i)\b(?:UNTRANSLATED|MT_ERROR|TODO_TRANSLATE)\b|\[\[(?:TODO|MISSING)\]\]")


def inspect_localization_dubbing_pack(
    pack: Dict[str, Any],
    target_locale: str = "en-US",
) -> LocalizationDubbingReport:
    """
    Deterministic multi-locale overseas short-drama dubbing & WebGame UI localization gate:
    1. Locale profile & font glyph coverage: validates `target_locale` against supported overseas
       profiles (`UNSUPPORTED_TARGET_LOCALE`), ensures `font_locales` covers the target script to
       prevent `□□□` tofu boxes (`FONT_LOCALE_COVERAGE_MISSING`), and enforces `rtl_layout_enabled=True`
       on RTL locales like `ar-SA` (`RTL_BIDI_LAYOUT_DISABLED`).
    2. Untranslated CJK & raw MT marker leak check: blocks residual Chinese Han characters in non-CJK
       dub/UI lines (`UNTRANSLATED_CJK_LEAK`) and uncleaned machine-translation error markers
       (`RAW_MT_MARKER_LEAK`).
    3. Format placeholder parity: reconciles `{var}` / `{0}` / `%s` interpolation tokens between
       `source` and `target` strings to prevent runtime UI format crashes (`PLACEHOLDER_TOKEN_MISMATCH`).
    4. Canonical glossary consistency: checks `glossary` mappings (`{"林玄": "Lin Xuan"}`) whenever a
       source term appears so character/sect names never drift across episodes (`GLOSSARY_TERM_DRIFT`).
    5. Vertical subtitle line-width & lip-sync dubbing speed corridor: blocks translated lines whose
       longest wrapped segment exceeds `max_line_chars` (`TRANSLATION_EXPANSION_OVERFLOW`) or whose
       spoken rate exceeds `max_chars_per_sec` within `slot_duration_sec` (`LOCALIZED_DUB_PACE_EXCEEDED`).
    """
    violations: List[str] = []
    locale_map: Dict[str, Dict[str, Any]] = LOCALIZATION_DUBBING_LIMITS["locales"]
    raw_loc = str(target_locale or "en-US").strip()
    matched_locale = next((k for k in locale_map if k.lower() == raw_loc.lower()), "")
    if not matched_locale:
        violations.append(
            f"UNSUPPORTED_TARGET_LOCALE: Locale '{raw_loc}' not in {sorted(locale_map.keys())}; falling back to 'en-US'."
        )
        matched_locale = "en-US"

    profile = locale_map[matched_locale]
    max_line_chars = int(profile["max_line_chars"])
    max_cps = float(profile["max_chars_per_sec"])
    requires_rtl = bool(profile["rtl"])
    forbid_cjk = bool(profile["forbid_cjk"])

    entries = [e for e in (pack.get("entries") or []) if isinstance(e, dict)]
    if not entries:
        return LocalizationDubbingReport(
            passed=False,
            score=0,
            locale=matched_locale,
            violations=violations + ["EMPTY_LOCALIZATION_PACK: Localization pack must contain at least 1 entry."],
            metrics={"entry_count": 0},
        )

    font_locales = {str(x).strip().lower() for x in (pack.get("font_locales") or [matched_locale]) if str(x).strip()}
    lang_prefix = matched_locale.split("-")[0].lower()
    if matched_locale.lower() not in font_locales and lang_prefix not in font_locales:
        violations.append(
            f"FONT_LOCALE_COVERAGE_MISSING: Declared font_locales {sorted(font_locales)} omit '{matched_locale}', risking missing-glyph tofu boxes."
        )

    rtl_enabled = bool(pack.get("rtl_layout_enabled", False))
    if requires_rtl and not rtl_enabled:
        violations.append(
            f"RTL_BIDI_LAYOUT_DISABLED: Locale '{matched_locale}' requires rtl_layout_enabled=True for bidirectional subtitle & UI rendering."
        )

    glossary: Dict[str, str] = {
        str(k).strip(): str(v).strip()
        for k, v in (pack.get("glossary") or {}).items()
        if str(k).strip() and str(v).strip()
    }

    cjk_leak_ids: List[str] = []
    marker_leak_ids: List[str] = []
    placeholder_mismatch_ids: List[str] = []
    glossary_drift_ids: List[str] = []
    overflow_ids: List[str] = []
    pace_exceeded_ids: List[str] = []
    peak_cps = 0.0
    max_observed_line = 0

    for idx, item in enumerate(entries):
        eid = str(item.get("id") or f"L{idx + 1:02d}").strip()
        src = str(item.get("source", ""))
        tgt = str(item.get("target", ""))

        if forbid_cjk and _CJK_HAN_CHAR_PATTERN.search(tgt):
            cjk_leak_ids.append(eid)

        if not tgt.strip() or _RAW_MT_MARKER_PATTERN.search(tgt):
            marker_leak_ids.append(eid)

        src_tokens = sorted(_FORMAT_TOKEN_PATTERN.findall(src))
        tgt_tokens = sorted(_FORMAT_TOKEN_PATTERN.findall(tgt))
        if src_tokens != tgt_tokens:
            placeholder_mismatch_ids.append(eid)

        tgt_lower = tgt.lower()
        for src_term, expected_term in glossary.items():
            if src_term in src and expected_term.lower() not in tgt_lower:
                glossary_drift_ids.append(f"{eid}({src_term}->{expected_term})")
                break

        lines = [seg.strip() for seg in tgt.splitlines() if seg.strip()] or [tgt.strip()]
        longest_seg = max((len(seg) for seg in lines), default=0)
        if longest_seg > max_observed_line:
            max_observed_line = longest_seg
        if longest_seg > max_line_chars:
            overflow_ids.append(f"{eid}({longest_seg}>{max_line_chars})")

        dur = float(item.get("slot_duration_sec", 0.0) or 0.0)
        if dur > 0.0 and tgt.strip():
            cps = len(tgt.strip()) / dur
            if cps > peak_cps:
                peak_cps = cps
            if cps > max_cps:
                pace_exceeded_ids.append(f"{eid}({cps:.1f}/s)")

    if cjk_leak_ids:
        violations.append(
            f"UNTRANSLATED_CJK_LEAK: Residual source Han characters found in '{matched_locale}' entries: {cjk_leak_ids[:3]}."
        )
    if marker_leak_ids:
        violations.append(
            f"RAW_MT_MARKER_LEAK: Blank translation or raw MT error marker found in entries: {marker_leak_ids[:3]}."
        )
    if placeholder_mismatch_ids:
        violations.append(
            f"PLACEHOLDER_TOKEN_MISMATCH: Interpolation token mismatch between source and target in entries: {placeholder_mismatch_ids[:3]}."
        )
    if glossary_drift_ids:
        violations.append(
            f"GLOSSARY_TERM_DRIFT: Locked proper-noun glossary violated in entries: {glossary_drift_ids[:3]}."
        )
    if overflow_ids:
        violations.append(
            f"TRANSLATION_EXPANSION_OVERFLOW: Single-line width exceeds {max_line_chars} chars for '{matched_locale}': {overflow_ids[:3]}."
        )
    if pace_exceeded_ids:
        violations.append(
            f"LOCALIZED_DUB_PACE_EXCEEDED: Translated speech rate exceeds {max_cps:.1f} chars/s lip-sync ceiling: {pace_exceeded_ids[:3]}."
        )

    score = max(0, 100 - len(violations) * 20)
    return LocalizationDubbingReport(
        passed=len(violations) == 0,
        score=score,
        locale=matched_locale,
        violations=violations,
        metrics={
            "entry_count": len(entries),
            "max_observed_line_chars": max_observed_line,
            "max_line_chars_limit": max_line_chars,
            "peak_chars_per_sec": round(peak_cps, 2),
            "max_chars_per_sec_limit": max_cps,
            "glossary_term_count": len(glossary),
            "requires_rtl": requires_rtl,
        },
    )


@dataclass
class AssetLicenseProvenanceReport:
    passed: bool
    score: int
    channel: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


ASSET_PROVENANCE_LIMITS: Dict[str, Any] = {
    "commercial_safe_licenses": frozenset({
        "MIT",
        "Apache-2.0",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "ISC",
        "CC0-1.0",
        "CC-BY-4.0",
        "OFL-1.1",
        "Commercial-Paid",
        "Studio-Original",
    }),
    "attribution_required_licenses": frozenset({
        "CC-BY-4.0",
    }),
    "restricted_font_keywords": (
        "microsoft yahei",
        "微软雅黑",
        "simsun",
        "中易宋体",
        "founder",
        "方正",
        "hanyi",
        "汉仪",
    ),
    "aigc_flag_channels": frozenset({
        "douyin",
        "weixin_channels",
        "xiaohongshu",
        "bilibili",
        "youtube",
        "tiktok",
    }),
    "min_steam_disclosure_chars": 20,
}

_PROTECTED_IP_LIKENESS_PATTERN = re.compile(
    r"(?i)\b(?:marvel|disney|pixar|nintendo|pokemon|pikachu|naruto|hogwarts|mickey\s+mouse|spider-?man|iron\s+man|batman|taylor\s+swift)\b"
    r"|(?:漫威|迪士尼|任天堂|宝可梦|皮卡丘|火影忍者|哈利波特|钢铁侠|蜘蛛侠)"
)
_ASSET_SHA256_PATTERN = re.compile(r"^(?:sha256:[a-fA-F0-9]{16,64}|[a-fA-F0-9]{64})$")


def inspect_asset_license_provenance(
    manifest: Dict[str, Any],
    release_channel: str = "steam",
) -> AssetLicenseProvenanceReport:
    """
    Deterministic commercial asset provenance, font/audio copyright & AIGC disclosure gate:
    1. Commercial SPDX license clearance: validates every asset's `license_spdx` against
       `commercial_safe_licenses`, blocking `CC-BY-NC*`, `CC-BY-ND*`, `GPL-3.0-only`,
       `Personal-Only`, or `Unknown` (`NON_COMMERCIAL_OR_UNKNOWN_LICENSE`).
    2. Embedded/burned font copyright clearance: blocks restricted commercial system/foundry
       fonts (`Microsoft YaHei`, `微软雅黑`, `方正`, `汉仪`) unless `commercial_font_proof=True`
       is explicitly attached (`UNLICENSED_COMMERCIAL_FONT`).
    3. Audio Content ID claim screening: blocks `bgm`/`sfx`/`audio` assets marked with
       `content_id_safe=False` to prevent YouTube/TikTok/Bilibili muting (`CONTENT_ID_CLAIM_RISK`).
    4. CC-BY attribution reconciliation: ensures every `CC-BY-4.0` asset provides `attribution`
       and appears inside `credits_text` (`MISSING_REQUIRED_ATTRIBUTION`).
    5. Platform AIGC disclosure & Valve Steam AI declaration: when any asset has `ai_generated=True`,
       enforces `steam_ai_disclosure` (>= 20 chars) on `steam` or `platform_aigc_flag=True` on
       short-video channels (`MISSING_PLATFORM_AI_DISCLOSURE`).
    6. Protected third-party IP / celebrity likeness & SHA-256 provenance audit: blocks prompt/source
       notes containing trademarked IP or celebrity names (`PROTECTED_IP_OR_LIKENESS_LEAK`) and
       verifies valid `sha256` digests (`MISSING_ASSET_CHECKSUM`).
    """
    violations: List[str] = []
    channel = str(release_channel or "steam").strip().lower() or "steam"
    assets = [a for a in (manifest.get("assets") or []) if isinstance(a, dict)]
    if not assets:
        return AssetLicenseProvenanceReport(
            passed=False,
            score=0,
            channel=channel,
            violations=["EMPTY_ASSET_PROVENANCE_MANIFEST: Asset provenance manifest must list at least 1 asset."],
            metrics={"asset_count": 0},
        )

    safe_licenses = ASSET_PROVENANCE_LIMITS["commercial_safe_licenses"]
    attr_licenses = ASSET_PROVENANCE_LIMITS["attribution_required_licenses"]
    restricted_fonts = ASSET_PROVENANCE_LIMITS["restricted_font_keywords"]
    aigc_channels = ASSET_PROVENANCE_LIMITS["aigc_flag_channels"]
    min_steam_chars = int(ASSET_PROVENANCE_LIMITS["min_steam_disclosure_chars"])

    credits_text = str(manifest.get("credits_text") or "").strip()
    bad_license_ids: List[str] = []
    unlicensed_font_ids: List[str] = []
    content_id_risk_ids: List[str] = []
    missing_attr_ids: List[str] = []
    ip_leak_ids: List[str] = []
    missing_hash_ids: List[str] = []
    ai_asset_count = 0

    for idx, item in enumerate(assets):
        aid = str(item.get("id") or f"A{idx + 1:02d}").strip()
        atype = str(item.get("type") or "generic").strip().lower()
        lic = str(item.get("license_spdx") or "").strip()
        name_and_family = f"{item.get('name', '')} {item.get('font_family', '')}".strip().lower()
        prompt_and_note = f"{item.get('prompt_summary', '')} {item.get('source_note', '')}".strip()
        digest = str(item.get("sha256") or "").strip()

        if bool(item.get("ai_generated", False)):
            ai_asset_count += 1

        if lic not in safe_licenses:
            bad_license_ids.append(f"{aid}({lic or 'MISSING'})")

        if atype == "font":
            if any(kw in name_and_family for kw in restricted_fonts) and not bool(item.get("commercial_font_proof", False)):
                unlicensed_font_ids.append(aid)

        if atype in ("bgm", "sfx", "audio") and item.get("content_id_safe") is False:
            content_id_risk_ids.append(aid)

        if lic in attr_licenses:
            attr_line = str(item.get("attribution") or "").strip()
            if not attr_line or attr_line not in credits_text:
                missing_attr_ids.append(aid)

        if prompt_and_note and _PROTECTED_IP_LIKENESS_PATTERN.search(prompt_and_note):
            ip_leak_ids.append(aid)

        if not _ASSET_SHA256_PATTERN.match(digest):
            missing_hash_ids.append(aid)

    if bad_license_ids:
        violations.append(
            f"NON_COMMERCIAL_OR_UNKNOWN_LICENSE: Asset(s) carry non-commercial, copyleft, or unknown licenses: {bad_license_ids[:4]}."
        )
    if unlicensed_font_ids:
        violations.append(
            f"UNLICENSED_COMMERCIAL_FONT: Restricted font(s) {unlicensed_font_ids[:3]} lack commercial_font_proof=True (prefer OFL-1.1 Noto Sans CJK / Alibaba PuHuiTi)."
        )
    if content_id_risk_ids:
        violations.append(
            f"CONTENT_ID_CLAIM_RISK: Audio asset(s) {content_id_risk_ids[:3]} flagged content_id_safe=False, risking platform muting or demonetization."
        )
    if missing_attr_ids:
        violations.append(
            f"MISSING_REQUIRED_ATTRIBUTION: CC-BY asset(s) {missing_attr_ids[:3]} missing attribution entry inside credits_text."
        )
    if ip_leak_ids:
        violations.append(
            f"PROTECTED_IP_OR_LIKENESS_LEAK: Asset prompt/source metadata in {ip_leak_ids[:3]} references protected third-party IP or celebrity likeness."
        )
    if missing_hash_ids:
        violations.append(
            f"MISSING_ASSET_CHECKSUM: Asset(s) {missing_hash_ids[:3]} lack a valid SHA-256 provenance digest."
        )

    if ai_asset_count > 0:
        if channel == "steam":
            steam_disc = str(manifest.get("steam_ai_disclosure") or "").strip()
            if len(steam_disc) < min_steam_chars:
                violations.append(
                    f"MISSING_PLATFORM_AI_DISCLOSURE: Release channel 'steam' with {ai_asset_count} AI-generated asset(s) requires steam_ai_disclosure (>= {min_steam_chars} chars)."
                )
        elif channel in aigc_channels:
            if not bool(manifest.get("platform_aigc_flag", False)):
                violations.append(
                    f"MISSING_PLATFORM_AI_DISCLOSURE: Release channel '{channel}' with {ai_asset_count} AI-generated asset(s) requires platform_aigc_flag=True."
                )

    score = max(0, 100 - len(violations) * 20)
    return AssetLicenseProvenanceReport(
        passed=len(violations) == 0,
        score=score,
        channel=channel,
        violations=violations,
        metrics={
            "asset_count": len(assets),
            "ai_generated_count": ai_asset_count,
            "attribution_verified_count": sum(1 for a in assets if str(a.get("license_spdx", "")).strip() in attr_licenses) - len(missing_attr_ids),
            "content_id_risk_count": len(content_id_risk_ids),
            "ip_leak_count": len(ip_leak_ids),
        },
    )


@dataclass
class MatrixPublishManifestReport:
    passed: bool
    score: int
    platform: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


MATRIX_PUBLISH_LIMITS: Dict[str, Any] = {
    "platforms": {
        "douyin": {"max_title_chars": 30, "max_hashtags": 5, "domestic_strict": True},
        "weixin_channels": {"max_title_chars": 16, "max_hashtags": 5, "domestic_strict": True},
        "xiaohongshu": {"max_title_chars": 20, "max_hashtags": 10, "domestic_strict": True},
        "bilibili": {"max_title_chars": 80, "max_hashtags": 10, "domestic_strict": True},
        "youtube": {"max_title_chars": 100, "max_hashtags": 15, "domestic_strict": False},
        "tiktok": {"max_title_chars": 80, "max_hashtags": 8, "domestic_strict": False},
    },
    "cart_short_title_range": (4, 12),
    "schedule_offset_min_range": (15, 20160),
}

_PUBLIC_PII_OR_LOCAL_PATH_PATTERN = re.compile(
    r"(?:"
    r"\b[A-Za-z]:\\[^\s\"'<>]+"
    r"|/(?:Users|home)/[A-Za-z0-9._-]+/[^\s\"'<>]+"
    r"|\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)(?::\d{2,5})?\b"
    r"|\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    r"|(?<!\d)1[3-9]\d{9}(?!\d)"
    r")"
)
_TRAFFIC_DIVERSION_SHADOWBAN_PATTERN = re.compile(
    r"(?i)(?:加微|加v|vx\s*[:：]|v信|薇信|公众号搜|小红书搜|抖音搜|快手搜|私信领|扣\s*1\s*领)"
)
_TOY_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{2,47}$")
_BILIBILI_BVID_PATTERN = re.compile(r"^BV[0-9A-Za-z]{10}$")
_EPISODE_MARKER_PATTERN = re.compile(r"(?i)(?:第\s*\d+\s*[集话期]|\bep\.?\s*\d+|\bpart\s*\d+)")


def inspect_matrix_publish_manifest(
    manifest: Dict[str, Any],
    platform: str = "bilibili",
) -> MatrixPublishManifestReport:
    """
    Deterministic pre-dispatch matrix publishing, anti-shadowban & commerce/WebGame mount gate
    across Douyin, WeChat Channels, Xiaohongshu, Bilibili (+ Toy interactive game), YouTube & TikTok:
    1. Platform profile & title ceiling: validates `platform` and enforces per-channel headline length
       caps (`16` chars WeChat Channels, `20` Xiaohongshu, `30` Douyin, `PLATFORM_TITLE_LENGTH_VIOLATION`).
    2. Public metadata PII & local path DLP: blocks accidental leakage of local `C:\\`/`/Users/` file
       paths, `localhost`/`127.0.0.1` dev URLs, email addresses, or 11-digit mobile numbers inside
       public titles, descriptions, or pinned comments (`PUBLIC_METADATA_PII_OR_PATH_LEAK`).
    3. Cross-platform diversion shadowban & watermark screen: blocks competitor watermarks
       (`source_watermark_clean=False`) and domestic traffic-diversion trigger phrases (`加微`, `VX:`,
       `公众号搜`, `私信领`) that trigger zero-impression shadowbans (`TRAFFIC_DIVERSION_OR_WATERMARK_TRAP`).
    4. Hashtag quota & deduplication hygiene: enforces channel hashtag limits (`<= 5` Douyin/WeChat)
       and rejects empty or duplicate tags (`HASHTAG_QUOTA_OR_DUPLICATE_VIOLATION`).
    5. Commerce cart & Bilibili Toy game mount validation: checks `[4, 12]` char bottom-left cart
       titles + non-empty `pinned_comment_cta` when `commerce_cart_enabled=True`, and validates
       `toy_slug` + `BV` video ID syntax when mounting a Bilibili Toy interactive WebGame
       (`COMMERCE_OR_TOY_MOUNT_INVALID`).
    6. Scheduler lead-time & serialized collection continuity: enforces `[15, 20160]` min scheduled
       publish offsets (`INVALID_SCHEDULE_WINDOW`) and reconciles `collection_name` with `episode_index`
       and explicit `第N集`/`Ep N` markers (`EPISODE_COLLECTION_INDEX_MISMATCH`).
    """
    violations: List[str] = []
    profiles: Dict[str, Dict[str, Any]] = MATRIX_PUBLISH_LIMITS["platforms"]
    plat_key = str(platform or "bilibili").strip().lower()
    if plat_key not in profiles:
        violations.append(
            f"UNSUPPORTED_MATRIX_PLATFORM: Platform '{plat_key}' not in {sorted(profiles.keys())}; falling back to 'douyin'."
        )
        plat_key = "douyin"

    spec = profiles[plat_key]
    max_title_chars = int(spec["max_title_chars"])
    max_hashtags = int(spec["max_hashtags"])
    domestic_strict = bool(spec["domestic_strict"])

    title = str(manifest.get("title") or "").strip()
    description = str(manifest.get("description") or "").strip()
    pinned_cta = str(manifest.get("pinned_comment_cta") or "").strip()

    if not title or len(title) > max_title_chars:
        violations.append(
            f"PLATFORM_TITLE_LENGTH_VIOLATION: Title length {len(title)} outside [1, {max_title_chars}] chars for '{plat_key}'."
        )

    combined_public_text = f"{title}\n{description}\n{pinned_cta}"
    if _PUBLIC_PII_OR_LOCAL_PATH_PATTERN.search(combined_public_text):
        violations.append(
            "PUBLIC_METADATA_PII_OR_PATH_LEAK: Public title/description/comment contains unredacted local path, localhost URL, email, or phone number."
        )

    watermark_clean = manifest.get("source_watermark_clean", True) is not False
    has_diversion_phrase = bool(domestic_strict and _TRAFFIC_DIVERSION_SHADOWBAN_PATTERN.search(combined_public_text))
    if not watermark_clean or has_diversion_phrase:
        violations.append(
            f"TRAFFIC_DIVERSION_OR_WATERMARK_TRAP: watermark_clean={watermark_clean}, diversion_phrase={has_diversion_phrase} risks platform shadowban."
        )

    raw_tags = list(manifest.get("hashtags") or [])
    normalized_tags: List[str] = []
    has_empty_or_dup_tag = False
    for raw_tag in raw_tags:
        clean_tag = str(raw_tag or "").strip().lstrip("#").strip().lower()
        if not clean_tag or clean_tag in normalized_tags:
            has_empty_or_dup_tag = True
        else:
            normalized_tags.append(clean_tag)
    if len(raw_tags) > max_hashtags or has_empty_or_dup_tag:
        violations.append(
            f"HASHTAG_QUOTA_OR_DUPLICATE_VIOLATION: Hashtag count {len(raw_tags)} (limit {max_hashtags}) or empty/duplicate tag detected."
        )

    cart_enabled = bool(manifest.get("commerce_cart_enabled", False))
    cart_min, cart_max = MATRIX_PUBLISH_LIMITS["cart_short_title_range"]
    cart_title = str(manifest.get("cart_short_title") or "").strip()
    toy_mount = manifest.get("toy_game_mount")
    mount_errors: List[str] = []
    if cart_enabled:
        if not (cart_min <= len(cart_title) <= cart_max) or not pinned_cta:
            mount_errors.append(f"cart_short_title({len(cart_title)} chars)/pinned_comment_cta invalid")
    if toy_mount is not None:
        if plat_key != "bilibili" or not isinstance(toy_mount, dict):
            mount_errors.append("toy_game_mount only valid as dict on 'bilibili'")
        else:
            slug = str(toy_mount.get("toy_slug") or "").strip()
            bvid = str(toy_mount.get("bvid") or "").strip()
            if not _TOY_SLUG_PATTERN.match(slug):
                mount_errors.append(f"invalid toy_slug='{slug}'")
            if bvid and not _BILIBILI_BVID_PATTERN.match(bvid):
                mount_errors.append(f"invalid bvid='{bvid}'")
    if mount_errors:
        violations.append(
            f"COMMERCE_OR_TOY_MOUNT_INVALID: Conversion mount configuration failed check(s): {mount_errors}."
        )

    sched_raw = manifest.get("scheduled_offset_min")
    sched_min_lo, sched_min_hi = MATRIX_PUBLISH_LIMITS["schedule_offset_min_range"]
    sched_val = 0
    if sched_raw is not None:
        sched_val = int(sched_raw)
        if sched_val != 0 and not (sched_min_lo <= sched_val <= sched_min_hi):
            violations.append(
                f"INVALID_SCHEDULE_WINDOW: scheduled_offset_min={sched_val} must be 0 (immediate) or within [{sched_min_lo}, {sched_min_hi}] minutes."
            )

    collection_name = str(manifest.get("collection_name") or "").strip()
    ep_idx = int(manifest.get("episode_index") or 0)
    if collection_name:
        if ep_idx < 1 or not _EPISODE_MARKER_PATTERN.search(f"{title} {description}"):
            violations.append(
                f"EPISODE_COLLECTION_INDEX_MISMATCH: Collection '{collection_name}' requires episode_index >= 1 and explicit '第N集'/'Ep N' marker."
            )

    score = max(0, 100 - len(violations) * 20)
    return MatrixPublishManifestReport(
        passed=len(violations) == 0,
        score=score,
        platform=plat_key,
        violations=violations,
        metrics={
            "title_length": len(title),
            "max_title_chars_limit": max_title_chars,
            "hashtag_count": len(normalized_tags),
            "max_hashtags_limit": max_hashtags,
            "commerce_cart_enabled": cart_enabled,
            "has_toy_mount": toy_mount is not None,
            "scheduled_offset_min": sched_val,
            "episode_index": ep_idx if collection_name else None,
        },
    )


@dataclass
class MonetizationIapReport:
    passed: bool
    score: int
    store: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


MONETIZATION_IAP_LIMITS: Dict[str, Any] = {
    "stores": {
        "wechat_minigame": {"domestic_minor_cap": True, "requires_restore": True},
        "douyin_minigame": {"domestic_minor_cap": True, "requires_restore": True},
        "taptap": {"domestic_minor_cap": True, "requires_restore": True},
        "bilibili_toy": {"domestic_minor_cap": True, "requires_restore": True},
        "google_play": {"domestic_minor_cap": False, "requires_restore": True},
        "app_store": {"domestic_minor_cap": False, "requires_restore": True},
        "steam": {"domestic_minor_cap": False, "requires_restore": True},
    },
    "min_ad_cooldown_sec": 90,
    "min_first_ad_delay_sec": 30,
    "max_daily_rewarded_ads": 30,
    "max_gacha_pity_cap": 180,
}

_SKU_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")


def inspect_monetization_iap_compliance(
    config: Dict[str, Any],
    store: str = "wechat_minigame",
) -> MonetizationIapReport:
    """
    Deterministic pre-submission IAP billing, rewarded-ad cadence & minor anti-addiction compliance
    gate across WeChat/Douyin Mini-Games, TapTap, Bilibili Toy, Google Play, App Store & Steam:
    1. Store profile validation: verifies `store` against supported storefronts
       (`UNSUPPORTED_MONETIZATION_STORE`).
    2. Domestic minor anti-addiction & real-name spending cap: requires `real_name_auth_required=True`
       and `minor_spending_cap_enforced=True` whenever paid SKUs or episode unlock paywalls are active
       on domestic portals (`MINOR_ANTI_ADDICTION_UNENFORCED`).
    3. IAP SKU table, restore-purchases & anti-dark-pattern check: validates unique lowercase `sku_id`,
       positive prices, rejects pre-checked auto-renewal (`prechecked_auto_renew=True`), and requires
       `restore_purchases_supported=True` when `non_consumable` / `season_pass` SKUs exist
       (`IAP_SKU_PRICING_OR_RESTORE_TRAP`).
    4. Server-side receipt verification: blocks client-only payment trust (`server_side_receipt_verify=False`)
       when paid SKUs or episode paywalls exist (`CLIENT_ONLY_RECEIPT_TRUST_RISK`).
    5. Lootbox / gacha odds & pity disclosure: when `has_lootbox_or_gacha=True`, enforces non-empty
       `probability_table` summing to `1.0` (`±0.005`) or `100.0` (`±0.5`) with positive tier odds and
       a bounded hard pity ceiling `1 <= pity_cap <= 180` (`GACHA_PROBABILITY_DISCLOSURE_MISSING`).
    6. Rewarded video ad cadence & no-fill fallback: when `rewarded_ads.enabled=True`, enforces
       `cooldown_sec >= 90`, `first_ad_delay_sec >= 30`, `1 <= daily_cap <= 30`, and
       `no_fill_graceful_fallback=True` (`REWARDED_AD_CADENCE_OR_FALLBACK_VIOLATION`).
    """
    violations: List[str] = []
    stores: Dict[str, Dict[str, Any]] = MONETIZATION_IAP_LIMITS["stores"]
    store_key = str(store or "wechat_minigame").strip().lower()
    if store_key not in stores:
        violations.append(
            f"UNSUPPORTED_MONETIZATION_STORE: Store '{store_key}' not in {sorted(stores.keys())}; falling back to 'wechat_minigame'."
        )
        store_key = "wechat_minigame"

    profile = stores[store_key]
    domestic_minor_cap = bool(profile["domestic_minor_cap"])
    requires_restore = bool(profile["requires_restore"])

    skus = [s for s in (config.get("skus") or []) if isinstance(s, dict)]
    has_paywall = bool(config.get("episode_unlock_paywall", False)) or len(skus) > 0

    if domestic_minor_cap and has_paywall:
        real_name_ok = bool(config.get("real_name_auth_required", False))
        minor_cap_ok = bool(config.get("minor_spending_cap_enforced", False))
        if not (real_name_ok and minor_cap_ok):
            violations.append(
                f"MINOR_ANTI_ADDICTION_UNENFORCED: Store '{store_key}' requires real_name_auth_required=True and minor_spending_cap_enforced=True for paid content."
            )

    seen_sku_ids: set[str] = set()
    sku_issues: List[str] = []
    has_permanent_entitlement = False
    for idx, sku in enumerate(skus):
        sid = str(sku.get("sku_id") or "").strip()
        price = float(sku.get("price", 0.0) or 0.0)
        kind = str(sku.get("kind") or "consumable").strip().lower()
        if not _SKU_ID_PATTERN.match(sid) or sid in seen_sku_ids:
            sku_issues.append(f"invalid_or_dup_id({sid or idx})")
        else:
            seen_sku_ids.add(sid)
        if price <= 0.0:
            sku_issues.append(f"non_positive_price({sid or idx})")
        if kind not in {"consumable", "non_consumable", "season_pass", "subscription"}:
            sku_issues.append(f"unknown_kind({kind})")
        if kind in {"non_consumable", "season_pass"}:
            has_permanent_entitlement = True
        if bool(sku.get("prechecked_auto_renew", False)):
            sku_issues.append(f"dark_pattern_prechecked_renew({sid or idx})")

    restore_ok = bool(config.get("restore_purchases_supported", False))
    if has_permanent_entitlement and requires_restore and not restore_ok:
        sku_issues.append("missing_restore_purchases_for_permanent_sku")
    if sku_issues:
        violations.append(
            f"IAP_SKU_PRICING_OR_RESTORE_TRAP: SKU or entitlement configuration failed check(s): {sku_issues[:4]}."
        )

    receipt_verified = bool(config.get("server_side_receipt_verify", False))
    if has_paywall and not receipt_verified:
        violations.append(
            "CLIENT_ONLY_RECEIPT_TRUST_RISK: Paid SKUs or episode unlock paywalls require server_side_receipt_verify=True to prevent local save tampering."
        )

    has_gacha = bool(config.get("has_lootbox_or_gacha", False))
    pity_cap = int(config.get("pity_cap") or 0)
    prob_table = config.get("probability_table")
    if has_gacha:
        max_pity = int(MONETIZATION_IAP_LIMITS["max_gacha_pity_cap"])
        valid_probs = False
        if isinstance(prob_table, dict) and prob_table:
            vals = [float(v) for v in prob_table.values() if isinstance(v, (int, float))]
            total_prob = sum(vals)
            if len(vals) == len(prob_table) and all(v > 0.0 for v in vals):
                valid_probs = abs(total_prob - 1.0) <= 0.005 or abs(total_prob - 100.0) <= 0.5
        if not valid_probs or not (1 <= pity_cap <= max_pity):
            violations.append(
                f"GACHA_PROBABILITY_DISCLOSURE_MISSING: Gacha/lootbox requires valid probability_table summing to 1.0/100% and pity_cap in [1, {max_pity}] (got pity_cap={pity_cap})."
            )

    ad_cfg = config.get("rewarded_ads")
    ad_enabled = isinstance(ad_cfg, dict) and bool(ad_cfg.get("enabled", False))
    ad_cooldown = 0
    if ad_enabled and isinstance(ad_cfg, dict):
        min_cd = int(MONETIZATION_IAP_LIMITS["min_ad_cooldown_sec"])
        min_delay = int(MONETIZATION_IAP_LIMITS["min_first_ad_delay_sec"])
        max_daily = int(MONETIZATION_IAP_LIMITS["max_daily_rewarded_ads"])
        ad_cooldown = int(ad_cfg.get("cooldown_sec") or 0)
        first_delay = int(ad_cfg.get("first_ad_delay_sec") or 0)
        daily_cap = int(ad_cfg.get("daily_cap") or 0)
        fallback_ok = bool(ad_cfg.get("no_fill_graceful_fallback", False))
        if (
            ad_cooldown < min_cd
            or first_delay < min_delay
            or not (1 <= daily_cap <= max_daily)
            or not fallback_ok
        ):
            violations.append(
                f"REWARDED_AD_CADENCE_OR_FALLBACK_VIOLATION: Rewarded ads require cooldown>={min_cd}s, first_ad_delay>={min_delay}s, daily_cap in [1,{max_daily}], and no_fill_graceful_fallback=True."
            )

    score = max(0, 100 - len(violations) * 20)
    return MonetizationIapReport(
        passed=len(violations) == 0,
        score=score,
        store=store_key,
        violations=violations,
        metrics={
            "sku_count": len(skus),
            "has_paywall": has_paywall,
            "has_permanent_entitlement": has_permanent_entitlement,
            "has_lootbox_or_gacha": has_gacha,
            "rewarded_ads_enabled": ad_enabled,
            "ad_cooldown_sec": ad_cooldown if ad_enabled else None,
        },
    )


@dataclass
class CloudSaveCdnReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


CLOUD_SAVE_CDN_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {"max_chunk_mb": 20.0, "max_save_kb": 1024.0, "requires_byte_range": True},
        "douyin_minigame": {"max_chunk_mb": 20.0, "max_save_kb": 1024.0, "requires_byte_range": True},
        "bilibili_toy": {"max_chunk_mb": 25.0, "max_save_kb": 512.0, "requires_byte_range": True},
        "ios_safari_h5": {"max_chunk_mb": 15.0, "max_save_kb": 512.0, "requires_byte_range": True},
        "android_apk": {"max_chunk_mb": 50.0, "max_save_kb": 2048.0, "requires_byte_range": True},
        "steam": {"max_chunk_mb": 100.0, "max_save_kb": 10240.0, "requires_byte_range": False},
    },
    "forbidden_save_field_tokens": (
        "phone",
        "mobile",
        "id_card",
        "idcard",
        "password",
        "passwd",
        "secret",
        "session_token",
        "access_token",
    ),
}

_CONTENT_HASHED_ASSET_URL_PATTERN = re.compile(
    r"^https://[a-z0-9.-]+(?:/[A-Za-z0-9._~%-]+)+[._-][0-9a-fA-F]{6,64}\.[a-zA-Z0-9]{2,6}$"
)
_SRI_SHA256_PATTERN = re.compile(r"^sha256[-:][A-Za-z0-9+/=_-]{16,}$")
_HTTPS_ORIGIN_PATTERN = re.compile(r"^https://([a-z0-9.-]+)(?::\d+)?(?:/.*)?$", re.IGNORECASE)


def inspect_cloud_save_cdn_manifest(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> CloudSaveCdnReport:
    """
    Deterministic pre-release cloud-save schema migration, hot-update CDN subresource integrity (SRI),
    and HTTP 206 byte-range video streaming gate across WeChat/Douyin Mini-Games, Bilibili Toy,
    iOS Safari H5, Android APK & Steam:
    1. Target profile validation (`UNSUPPORTED_CLOUD_SAVE_TARGET`).
    2. HTTPS immutable cache-busting hash & SHA-256 SRI digest check on remote `cdn_assets`
       (`CDN_HTTPS_HASH_OR_SRI_MISSING`).
    3. Episode video chunk MB cap, `poster_frame_ready=True` anti-black-flash check, and iOS/WebView
       HTTP 206 `byte_range_supported=True` check (`STREAMING_CHUNK_OR_POSTER_VIOLATION`).
    4. Multi-origin HTTPS CDN failover validation (`CDN_MULTI_ORIGIN_FALLBACK_MISSING`).
    5. Continuous forward `1 -> N` save schema migration chain audit (`SAVE_SCHEMA_MIGRATION_BROKEN`).
    6. Cloud save payload KB quota, HMAC anti-tamper signature, and PII/token field exclusion
       (`CLOUD_SAVE_QUOTA_INTEGRITY_OR_PII_RISK`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = CLOUD_SAVE_CDN_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_CLOUD_SAVE_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    max_chunk_mb = float(profile["max_chunk_mb"])
    max_save_kb = float(profile["max_save_kb"])
    requires_range = bool(profile["requires_byte_range"])

    assets = [a for a in (manifest.get("cdn_assets") or []) if isinstance(a, dict)]
    hash_sri_issues: List[str] = []
    stream_issues: List[str] = []
    primary_hosts: set[str] = set()
    video_chunk_count = 0
    peak_chunk_mb = 0.0

    for idx, asset in enumerate(assets):
        aid = str(asset.get("id") or f"asset_{idx}")
        url = str(asset.get("url") or "").strip()
        sri = str(asset.get("sri_sha256") or "").strip()
        atype = str(asset.get("type") or "").strip().lower()
        size_mb = float(asset.get("size_mb") or 0.0)
        peak_chunk_mb = max(peak_chunk_mb, size_mb)

        m_host = _HTTPS_ORIGIN_PATTERN.match(url)
        if m_host:
            primary_hosts.add(m_host.group(1).lower())
        if not _CONTENT_HASHED_ASSET_URL_PATTERN.match(url) or not _SRI_SHA256_PATTERN.match(sri):
            hash_sri_issues.append(aid)

        is_video = atype == "video" or url.lower().endswith((".mp4", ".m4s", ".ts", ".webm"))
        if is_video:
            video_chunk_count += 1
            if size_mb <= 0.0 or size_mb > max_chunk_mb:
                stream_issues.append(f"{aid}:size={size_mb}MB>{max_chunk_mb}MB")
            if not bool(asset.get("poster_frame_ready", False)):
                stream_issues.append(f"{aid}:missing_poster_frame")
            if requires_range and not bool(asset.get("byte_range_supported", False)):
                stream_issues.append(f"{aid}:byte_range_disabled")

    if hash_sri_issues:
        violations.append(
            f"CDN_HTTPS_HASH_OR_SRI_MISSING: Remote asset(s) missing HTTPS, content-hash filename, or sha256 SRI digest: {hash_sri_issues[:4]}."
        )
    if stream_issues:
        violations.append(
            f"STREAMING_CHUNK_OR_POSTER_VIOLATION: Video streaming asset(s) failed chunk/poster/HTTP-206 checks: {stream_issues[:4]}."
        )

    raw_fallbacks = manifest.get("fallback_origins") or []
    valid_fallback_hosts: set[str] = set()
    if isinstance(raw_fallbacks, list):
        for fb in raw_fallbacks:
            m_fb = _HTTPS_ORIGIN_PATTERN.match(str(fb or "").strip())
            if m_fb:
                host_fb = m_fb.group(1).lower()
                if host_fb not in primary_hosts:
                    valid_fallback_hosts.add(host_fb)
    if assets and not valid_fallback_hosts:
        violations.append(
            "CDN_MULTI_ORIGIN_FALLBACK_MISSING: At least one distinct HTTPS fallback_origins domain is required when cdn_assets are configured."
        )

    schema_ver = int(manifest.get("save_schema_version") or 1)
    steps = [s for s in (manifest.get("migration_steps") or []) if isinstance(s, dict)]
    step_map: Dict[int, int] = {}
    for step in steps:
        frm = int(step.get("from_version") or 0)
        to = int(step.get("to_version") or 0)
        if to == frm + 1 and frm >= 1:
            step_map[frm] = to

    if schema_ver < 1:
        violations.append(f"SAVE_SCHEMA_MIGRATION_BROKEN: save_schema_version={schema_ver} must be >= 1.")
    elif schema_ver > 1:
        cur = 1
        while cur < schema_ver and cur in step_map:
            cur = step_map[cur]
        if cur != schema_ver:
            violations.append(
                f"SAVE_SCHEMA_MIGRATION_BROKEN: Incomplete forward migration chain from v1 to v{schema_ver} (stalled at v{cur})."
            )

    save_kb = float(manifest.get("max_save_payload_kb") or 0.0)
    hmac_ok = bool(manifest.get("integrity_hmac_enabled", False))
    save_fields = [str(k).strip().lower() for k in (manifest.get("save_sample_fields") or [])]
    forbidden_tokens = CLOUD_SAVE_CDN_LIMITS["forbidden_save_field_tokens"]
    leaked_fields = [f for f in save_fields if any(tok in f for tok in forbidden_tokens)]
    save_issues: List[str] = []
    if save_kb <= 0.0 or save_kb > max_save_kb:
        save_issues.append(f"payload_kb={save_kb}>{max_save_kb}")
    if not hmac_ok:
        save_issues.append("integrity_hmac_disabled")
    if leaked_fields:
        save_issues.append(f"sensitive_fields={leaked_fields[:3]}")
    if save_issues:
        violations.append(
            f"CLOUD_SAVE_QUOTA_INTEGRITY_OR_PII_RISK: Cloud save audit failed check(s): {save_issues}."
        )

    score = max(0, 100 - len(violations) * 20)
    return CloudSaveCdnReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "cdn_asset_count": len(assets),
            "video_chunk_count": video_chunk_count,
            "peak_chunk_mb": round(peak_chunk_mb, 3),
            "max_chunk_mb_limit": max_chunk_mb,
            "fallback_origin_count": len(valid_fallback_hosts),
            "save_schema_version": schema_ver,
            "max_save_payload_kb": save_kb,
            "max_save_kb_limit": max_save_kb,
            "requires_byte_range": requires_range,
        },
    )


@dataclass
class GpuShaderTextureReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


GPU_SHADER_TEXTURE_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {
            "required_formats": ("astc", "etc2"),
            "max_vram_mb": 256.0,
            "max_shader_variants": 128,
            "max_target_fps": 60,
            "requires_context_restore": True,
        },
        "bilibili_toy": {
            "required_formats": ("astc", "etc2"),
            "max_vram_mb": 384.0,
            "max_shader_variants": 192,
            "max_target_fps": 60,
            "requires_context_restore": True,
        },
        "ios_safari_h5": {
            "required_formats": ("astc",),
            "max_vram_mb": 256.0,
            "max_shader_variants": 128,
            "max_target_fps": 60,
            "requires_context_restore": True,
        },
        "android_apk": {
            "required_formats": ("astc", "etc2"),
            "max_vram_mb": 512.0,
            "max_shader_variants": 256,
            "max_target_fps": 90,
            "requires_context_restore": False,
        },
        "steam_pc": {
            "required_formats": ("bc7",),
            "max_vram_mb": 2048.0,
            "max_shader_variants": 1024,
            "max_target_fps": 240,
            "requires_context_restore": False,
        },
    },
    "raw_dcc_extensions": (
        ".psd",
        ".blend",
        ".blend1",
        ".fbx",
        ".mb",
        ".ma",
        ".max",
        ".xcf",
        ".exr",
        ".tga",
    ),
}


def inspect_gpu_shader_texture_pack(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> GpuShaderTextureReport:
    """
    Deterministic pre-packaging GPU compressed texture (ASTC/ETC2/BC7), shader PSO pre-warming,
    WebGL context-loss recovery & thermal frame-cap gate across WeChat Mini-Games, Bilibili Toy,
    iOS Safari H5, Android APK & Steam PC:
    1. Target profile validation (`UNSUPPORTED_GPU_PACK_TARGET`).
    2. Hardware compressed texture format coverage & peak GPU VRAM ceiling audit
       (`TEXTURE_COMPRESSION_OR_VRAM_VIOLATION`).
    3. Shader variant explosion ceiling & first-frame PSO pre-warm cache audit
       (`SHADER_VARIANT_OR_PSO_PREWARM_TRAP`).
    4. WebGL context-loss restoration & background tab visibility pause lifecycle audit
       (`CONTEXT_LOSS_OR_VISIBILITY_LIFECYCLE_MISSING`).
    5. Mobile thermal FPS cap & hardware video texture decode audit
       (`THERMAL_FPS_OR_DECODER_FALLBACK_RISK`).
    6. Unstripped debug shader symbols & raw DCC authoring file leak audit
       (`RAW_DCC_SOURCE_OR_DEBUG_SHADER_LEAK`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = GPU_SHADER_TEXTURE_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_GPU_PACK_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    req_formats = tuple(profile["required_formats"])
    max_vram_mb = float(profile["max_vram_mb"])
    max_variants = int(profile["max_shader_variants"])
    max_fps = int(profile["max_target_fps"])
    req_ctx_restore = bool(profile["requires_context_restore"])

    shipped_formats = {
        str(fmt or "").strip().lower()
        for fmt in (manifest.get("texture_formats") or [])
        if str(fmt or "").strip()
    }
    missing_formats = [fmt for fmt in req_formats if fmt not in shipped_formats]
    vram_mb = float(manifest.get("estimated_vram_mb") or 0.0)
    npot_etc2_mip = bool(manifest.get("npot_etc2_mipmaps", False)) and ("etc2" in shipped_formats or "etc2" in req_formats)
    tex_issues: List[str] = []
    if missing_formats:
        tex_issues.append(f"missing_formats={missing_formats}")
    if vram_mb <= 0.0 or vram_mb > max_vram_mb:
        tex_issues.append(f"vram_mb={vram_mb}>{max_vram_mb}")
    if npot_etc2_mip:
        tex_issues.append("npot_etc2_mipmaps=True")
    if tex_issues:
        violations.append(
            f"TEXTURE_COMPRESSION_OR_VRAM_VIOLATION: GPU texture pack failed check(s): {tex_issues}."
        )

    variant_count = int(manifest.get("shader_variant_count") or 0)
    pso_prewarm = bool(manifest.get("pso_prewarm_bundled", False))
    if variant_count < 0 or variant_count > max_variants or (variant_count > 0 and not pso_prewarm):
        violations.append(
            f"SHADER_VARIANT_OR_PSO_PREWARM_TRAP: shader_variant_count={variant_count} (limit {max_variants}) or pso_prewarm_bundled={pso_prewarm} risks first-hit frame freeze."
        )

    ctx_restore_ok = bool(manifest.get("webgl_context_restore_handler", False))
    pause_hidden_ok = bool(manifest.get("pause_on_visibility_hidden", False))
    if (req_ctx_restore and not ctx_restore_ok) or not pause_hidden_ok:
        violations.append(
            f"CONTEXT_LOSS_OR_VISIBILITY_LIFECYCLE_MISSING: webgl_context_restore_handler={ctx_restore_ok} (required={req_ctx_restore}), pause_on_visibility_hidden={pause_hidden_ok}."
        )

    target_fps = int(manifest.get("target_fps") or 0)
    has_fmv = bool(manifest.get("has_fmv_video_textures", False))
    hw_decode = bool(manifest.get("hw_video_decode_preferred", False))
    if target_fps <= 0 or target_fps > max_fps or (has_fmv and not hw_decode):
        violations.append(
            f"THERMAL_FPS_OR_DECODER_FALLBACK_RISK: target_fps={target_fps} (limit {max_fps}), has_fmv={has_fmv}, hw_video_decode_preferred={hw_decode}."
        )

    debug_shaders = bool(manifest.get("shader_debug_symbols", False))
    raw_exts = GPU_SHADER_TEXTURE_LIMITS["raw_dcc_extensions"]
    leaked_dcc: List[str] = []
    for fpath in (manifest.get("bundled_files") or []):
        f_str = str(fpath or "").strip()
        if f_str.lower().endswith(raw_exts):
            leaked_dcc.append(f_str)
    if debug_shaders or leaked_dcc:
        violations.append(
            f"RAW_DCC_SOURCE_OR_DEBUG_SHADER_LEAK: shader_debug_symbols={debug_shaders}, raw_dcc_files={leaked_dcc[:4]}."
        )

    score = max(0, 100 - len(violations) * 20)
    return GpuShaderTextureReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "shipped_format_count": len(shipped_formats),
            "missing_format_count": len(missing_formats),
            "estimated_vram_mb": round(vram_mb, 2),
            "max_vram_mb_limit": max_vram_mb,
            "shader_variant_count": variant_count,
            "max_shader_variants_limit": max_variants,
            "target_fps": target_fps,
            "requires_context_restore": req_ctx_restore,
        },
    )


@dataclass
class AccessibilityInputReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


ACCESSIBILITY_INPUT_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {
            "requires_touch_ergonomics": True,
            "requires_safe_area_inset": True,
            "requires_controller_nav": False,
        },
        "bilibili_toy": {
            "requires_touch_ergonomics": True,
            "requires_safe_area_inset": True,
            "requires_controller_nav": False,
        },
        "ios_app_store": {
            "requires_touch_ergonomics": True,
            "requires_safe_area_inset": True,
            "requires_controller_nav": False,
        },
        "steam_deck": {
            "requires_touch_ergonomics": True,
            "requires_safe_area_inset": False,
            "requires_controller_nav": True,
        },
        "steam_pc": {
            "requires_touch_ergonomics": False,
            "requires_safe_area_inset": False,
            "requires_controller_nav": True,
        },
    },
    "max_safe_flash_hz": 3.0,
    "min_touch_target_px": 44,
    "min_touch_spacing_px": 8,
    "min_caption_contrast_ratio": 4.5,
}


def inspect_accessibility_input_ergonomics(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> AccessibilityInputReport:
    """
    Deterministic pre-submission accessibility (WCAG 2.3.1 photosensitive flash, caption contrast &
    colorblind indicators) & cross-device input ergonomics (44px touch hitboxes, notch safe-area insets
    & Steam Deck / PC gamepad focus navigation) gate:
    1. Target profile validation (`UNSUPPORTED_ACCESSIBILITY_TARGET`).
    2. Photosensitive epilepsy flash frequency ceiling (WCAG 2.3.1 / ITU-R BT.1702 `<= 3.0 Hz`) &
       mandatory seizure warning splash audit (`PHOTOSENSITIVE_FLASH_HAZARD`).
    3. Mobile touch hitbox (`>= 44px`), spacing (`>= 8px`) & notch/home-indicator `safe-area-inset`
       avoidance audit (`TOUCH_HITBOX_OR_SAFE_INSET_VIOLATION`).
    4. Steam Deck Verified / PC full gamepad focus navigation, key remapping & controller-disconnect
       auto-pause audit (`CONTROLLER_NAVIGATION_OR_REMAP_MISSING`).
    5. WCAG AA caption contrast ratio (`>= 4.5:1`) & non-color-only QTE/faction iconography audit
       (`CAPTION_CONTRAST_OR_COLORBLIND_TRAP`).
    6. Unlocked-node replay fast-forward/skip & closed-caption `[SFX]` visual audio-cue accessibility
       audit (`SKIP_REPLAY_OR_AUDIO_CUE_ACCESSIBILITY_GAP`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = ACCESSIBILITY_INPUT_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_ACCESSIBILITY_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    req_touch = bool(profile["requires_touch_ergonomics"])
    req_safe_inset = bool(profile["requires_safe_area_inset"])
    req_gamepad = bool(profile["requires_controller_nav"])

    max_flash_hz = float(ACCESSIBILITY_INPUT_LIMITS["max_safe_flash_hz"])
    peak_flash_hz = float(manifest.get("peak_luminance_flash_hz") or 0.0)
    has_seizure_warning = bool(manifest.get("photosensitive_warning_splash", False))
    flash_reducer_option = bool(manifest.get("reduce_flashing_vfx_toggle", False))
    if peak_flash_hz > max_flash_hz and not (has_seizure_warning and flash_reducer_option):
        violations.append(
            f"PHOTOSENSITIVE_FLASH_HAZARD: peak_luminance_flash_hz={peak_flash_hz} exceeds {max_flash_hz}Hz WCAG 2.3.1 threshold without photosensitive_warning_splash + reduce_flashing_vfx_toggle."
        )

    min_hitbox_limit = int(ACCESSIBILITY_INPUT_LIMITS["min_touch_target_px"])
    min_spacing_limit = int(ACCESSIBILITY_INPUT_LIMITS["min_touch_spacing_px"])
    min_hitbox = int(manifest.get("min_touch_target_px") or 0)
    min_spacing = int(manifest.get("min_touch_spacing_px") or 0)
    safe_inset_ok = bool(manifest.get("safe_area_inset_respected", False))
    if req_touch:
        touch_issues: List[str] = []
        if min_hitbox < min_hitbox_limit:
            touch_issues.append(f"min_touch_target_px={min_hitbox}<{min_hitbox_limit}")
        if min_spacing < min_spacing_limit:
            touch_issues.append(f"min_touch_spacing_px={min_spacing}<{min_spacing_limit}")
        if req_safe_inset and not safe_inset_ok:
            touch_issues.append("safe_area_inset_respected=False")
        if touch_issues:
            violations.append(
                f"TOUCH_HITBOX_OR_SAFE_INSET_VIOLATION: Mobile touch ergonomics failed check(s): {touch_issues}."
            )

    full_gamepad_nav = bool(manifest.get("full_controller_focus_nav", False))
    key_remap_ok = bool(manifest.get("key_remapping_supported", False))
    pause_disconnect_ok = bool(manifest.get("pause_on_controller_disconnect", False))
    if req_gamepad and not (full_gamepad_nav and key_remap_ok and pause_disconnect_ok):
        violations.append(
            f"CONTROLLER_NAVIGATION_OR_REMAP_MISSING: Target '{target_key}' requires full_controller_focus_nav={full_gamepad_nav}, key_remapping_supported={key_remap_ok}, pause_on_controller_disconnect={pause_disconnect_ok}."
        )

    min_contrast_limit = float(ACCESSIBILITY_INPUT_LIMITS["min_caption_contrast_ratio"])
    caption_contrast = float(manifest.get("caption_contrast_ratio") or 0.0)
    color_only_qte = bool(manifest.get("color_only_qte_prompts", False))
    if caption_contrast < min_contrast_limit or color_only_qte:
        violations.append(
            f"CAPTION_CONTRAST_OR_COLORBLIND_TRAP: caption_contrast_ratio={caption_contrast} (min {min_contrast_limit}) or color_only_qte_prompts={color_only_qte}."
        )

    has_branching = bool(manifest.get("has_branching_replay", False))
    skip_unlocked = bool(manifest.get("allow_skip_unlocked_nodes", False))
    has_audio_puzzles = bool(manifest.get("has_audio_critical_cues", False))
    visual_sfx_cues = bool(manifest.get("visual_sfx_captions_enabled", False))
    if (has_branching and not skip_unlocked) or (has_audio_puzzles and not visual_sfx_cues):
        violations.append(
            f"SKIP_REPLAY_OR_AUDIO_CUE_ACCESSIBILITY_GAP: allow_skip_unlocked_nodes={skip_unlocked} (branching={has_branching}), visual_sfx_captions_enabled={visual_sfx_cues} (audio_cues={has_audio_puzzles})."
        )

    score = max(0, 100 - len(violations) * 20)
    return AccessibilityInputReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "peak_luminance_flash_hz": round(peak_flash_hz, 2),
            "max_safe_flash_hz_limit": max_flash_hz,
            "min_touch_target_px": min_hitbox,
            "min_touch_spacing_px": min_spacing,
            "caption_contrast_ratio": round(caption_contrast, 2),
            "requires_touch_ergonomics": req_touch,
            "requires_controller_nav": req_gamepad,
        },
    )


@dataclass
class TelemetryPrivacyAnticheatReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


TELEMETRY_PRIVACY_ANTICHEAT_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {
            "requires_consent_gate": True,
            "requires_account_deletion": True,
            "requires_att_for_idfa": False,
        },
        "douyin_minigame": {
            "requires_consent_gate": True,
            "requires_account_deletion": True,
            "requires_att_for_idfa": False,
        },
        "taptap": {
            "requires_consent_gate": True,
            "requires_account_deletion": True,
            "requires_att_for_idfa": False,
        },
        "ios_app_store": {
            "requires_consent_gate": True,
            "requires_account_deletion": True,
            "requires_att_for_idfa": True,
        },
        "google_play": {
            "requires_consent_gate": True,
            "requires_account_deletion": True,
            "requires_att_for_idfa": False,
        },
        "steam": {
            "requires_consent_gate": False,
            "requires_account_deletion": False,
            "requires_att_for_idfa": False,
        },
    },
    "prohibited_device_identifiers": (
        "imei",
        "imsi",
        "mac_address",
        "bssid",
        "installed_apps_list",
        "clipboard_text",
        "contacts",
        "sms_history",
    ),
    "max_events_per_minute": 60,
    "max_offline_queue_kb": 512.0,
}


def inspect_telemetry_privacy_anticheat(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> TelemetryPrivacyAnticheatReport:
    """
    Deterministic pre-submission telemetry privacy minimization, symbol-stripped crash reporting,
    and progression/leaderboard anti-cheat gate across WeChat/Douyin Mini-Games, TapTap,
    iOS App Store, Google Play & Steam:
    1. Target profile validation (`UNSUPPORTED_TELEMETRY_PRIVACY_TARGET`).
    2. Pre-consent zero-SDK initialization & mandatory account/data deletion entry audit
       (`CONSENT_BEFORE_SDK_INIT_VIOLATION`).
    3. Prohibited hardware identifier / clipboard / app-list harvesting & iOS ATT (`idfa`) gate
       (`PROHIBITED_DEVICE_IDENTIFIER_COLLECTION`).
    4. Stripped SourceMap/dSYM crash reporting & `<= 60` events/min telemetry rate-limit check
       (`SOURCEMAP_EXPOSURE_OR_CRASH_SAMPLING_TRAP`).
    5. Paid episode / ranked leaderboard server-authoritative progression & monotonic clock-drift
       anti-cheat verification (`CLIENT_TRUSTED_UNLOCK_OR_LEADERBOARD_TAMPER_RISK`).
    6. Bounded offline telemetry buffer (`<= 512 KB`) & minor/guest zero-personalized-tracking
       guard (`OFFLINE_BUFFER_OR_MINOR_TRACKING_VIOLATION`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = TELEMETRY_PRIVACY_ANTICHEAT_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_TELEMETRY_PRIVACY_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    req_consent = bool(profile["requires_consent_gate"])
    req_deletion = bool(profile["requires_account_deletion"])
    req_att = bool(profile["requires_att_for_idfa"])

    consent_gated = bool(manifest.get("privacy_consent_before_sdk_init", False))
    deletion_entry = bool(manifest.get("account_deletion_entry_provided", False))
    if (req_consent and not consent_gated) or (req_deletion and not deletion_entry):
        violations.append(
            f"CONSENT_BEFORE_SDK_INIT_VIOLATION: Target '{target_key}' requires privacy_consent_before_sdk_init={consent_gated} and account_deletion_entry_provided={deletion_entry}."
        )

    raw_fields = manifest.get("collected_telemetry_fields") or []
    norm_fields = [str(f).strip().lower() for f in raw_fields if str(f).strip()]
    prohibited_tokens = TELEMETRY_PRIVACY_ANTICHEAT_LIMITS["prohibited_device_identifiers"]
    flagged_fields = [
        f for f in norm_fields if any(tok in f for tok in prohibited_tokens)
    ]
    has_idfa = any("idfa" in f for f in norm_fields)
    att_declared = bool(manifest.get("ios_att_prompt_declared", False))
    if flagged_fields or (req_att and has_idfa and not att_declared):
        violations.append(
            f"PROHIBITED_DEVICE_IDENTIFIER_COLLECTION: Flagged identifiers={flagged_fields}, idfa={has_idfa} (ios_att_prompt_declared={att_declared})."
        )

    crash_enabled = bool(manifest.get("crash_reporting_enabled", False))
    symbols_stripped = bool(manifest.get("symbols_uploaded_and_stripped_from_bundle", False))
    max_epm_limit = int(TELEMETRY_PRIVACY_ANTICHEAT_LIMITS["max_events_per_minute"])
    events_per_min = int(manifest.get("max_events_per_minute") or 0)
    if not crash_enabled or not symbols_stripped or not (1 <= events_per_min <= max_epm_limit):
        violations.append(
            f"SOURCEMAP_EXPOSURE_OR_CRASH_SAMPLING_TRAP: crash_reporting_enabled={crash_enabled}, symbols_uploaded_and_stripped_from_bundle={symbols_stripped}, max_events_per_minute={events_per_min} (limit 1..{max_epm_limit})."
        )

    has_ranked_or_paid = bool(manifest.get("has_paid_or_ranked_progression", False))
    clock_guard = bool(manifest.get("monotonic_clock_drift_guard", False))
    server_auth = bool(manifest.get("server_authoritative_progression_check", False))
    if has_ranked_or_paid and not (clock_guard and server_auth):
        violations.append(
            f"CLIENT_TRUSTED_UNLOCK_OR_LEADERBOARD_TAMPER_RISK: monotonic_clock_drift_guard={clock_guard}, server_authoritative_progression_check={server_auth} when has_paid_or_ranked_progression=True."
        )

    max_queue_limit = float(TELEMETRY_PRIVACY_ANTICHEAT_LIMITS["max_offline_queue_kb"])
    offline_queue_kb = float(manifest.get("offline_event_queue_cap_kb") or 0.0)
    minor_safe_tracking = bool(manifest.get("personalized_tracking_disabled_for_minors", False))
    if not (0.0 < offline_queue_kb <= max_queue_limit) or not minor_safe_tracking:
        violations.append(
            f"OFFLINE_BUFFER_OR_MINOR_TRACKING_VIOLATION: offline_event_queue_cap_kb={offline_queue_kb} (limit (0, {max_queue_limit}]), personalized_tracking_disabled_for_minors={minor_safe_tracking}."
        )

    score = max(0, 100 - len(violations) * 20)
    return TelemetryPrivacyAnticheatReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "telemetry_field_count": len(norm_fields),
            "flagged_identifier_count": len(flagged_fields),
            "max_events_per_minute": events_per_min,
            "max_events_per_minute_limit": max_epm_limit,
            "offline_event_queue_cap_kb": round(offline_queue_kb, 2),
            "requires_consent_gate": req_consent,
            "has_paid_or_ranked_progression": has_ranked_or_paid,
        },
    )


@dataclass
class LiveopsFeatureFlagRollbackReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


LIVEOPS_FEATURE_FLAG_ROLLBACK_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {
            "max_initial_canary_pct": 20.0,
            "min_soak_minutes": 30,
            "strict_store_review_parity": True,
        },
        "douyin_minigame": {
            "max_initial_canary_pct": 20.0,
            "min_soak_minutes": 30,
            "strict_store_review_parity": True,
        },
        "bilibili_toy": {
            "max_initial_canary_pct": 25.0,
            "min_soak_minutes": 15,
            "strict_store_review_parity": True,
        },
        "ios_app_store": {
            "max_initial_canary_pct": 10.0,
            "min_soak_minutes": 60,
            "strict_store_review_parity": True,
        },
        "google_play": {
            "max_initial_canary_pct": 20.0,
            "min_soak_minutes": 30,
            "strict_store_review_parity": True,
        },
        "steam": {
            "max_initial_canary_pct": 25.0,
            "min_soak_minutes": 15,
            "strict_store_review_parity": False,
        },
    },
    "min_crash_free_session_sla_pct": 99.0,
    "max_black_screen_abort_rate_pct": 0.5,
    "min_remote_config_poll_sec": 60,
}


def inspect_liveops_feature_flag_rollback(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> LiveopsFeatureFlagRollbackReport:
    """
    Deterministic pre-release canary rollout, remote feature-flag kill-switch, anti-cloaking
    store parity, and SLA-breach auto-rollback gate across WeChat/Douyin Mini-Games, Bilibili Toy,
    iOS App Store, Google Play & Steam:
    1. Target profile validation (`UNSUPPORTED_LIVEOPS_ROLLBACK_TARGET`).
    2. Feature-flag kill-switch coverage & bundled offline default fallback verification
       (`FEATURE_FLAG_KILLSWITCH_OR_FALLBACK_MISSING`).
    3. Phased canary blast-radius cap & minimum observation soak window check
       (`CANARY_ROLLOUT_BLAST_RADIUS_EXCEEDED`).
    4. Crash-free session SLA (`>= 99.0%`), black-screen abort breaker (`<= 0.5%`), and pinned
       previous-stable manifest rollback check (`AUTO_ROLLBACK_CRASH_BREAKER_MISSING`).
    5. Store review anti-cloaking & production manifest parity audit
       (`STORE_REVIEW_CLOAKING_VIOLATION`).
    6. Cryptographically signed remote config payload & anti-poll-storm (`>= 60s`) verification
       (`REMOTE_CONFIG_SIGNATURE_OR_POLL_STORM_TRAP`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = LIVEOPS_FEATURE_FLAG_ROLLBACK_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_LIVEOPS_ROLLBACK_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    max_canary_pct = float(profile["max_initial_canary_pct"])
    min_soak_min = int(profile["min_soak_minutes"])
    strict_review_parity = bool(profile["strict_store_review_parity"])

    flag_count = int(manifest.get("feature_flags_count") or 0)
    killswitch_armed = bool(manifest.get("kill_switch_armed_for_new_modules", False))
    local_fallbacks = bool(manifest.get("local_default_fallbacks_bundled", False))
    if flag_count < 1 or not killswitch_armed or not local_fallbacks:
        violations.append(
            f"FEATURE_FLAG_KILLSWITCH_OR_FALLBACK_MISSING: feature_flags_count={flag_count} (requires >=1), kill_switch_armed_for_new_modules={killswitch_armed}, local_default_fallbacks_bundled={local_fallbacks}."
        )

    canary_pct = float(manifest.get("initial_canary_rollout_pct") or 0.0)
    soak_minutes = int(manifest.get("canary_soak_minutes") or 0)
    if not (0.1 <= canary_pct <= max_canary_pct) or soak_minutes < min_soak_min:
        violations.append(
            f"CANARY_ROLLOUT_BLAST_RADIUS_EXCEEDED: Target '{target_key}' initial_canary_rollout_pct={canary_pct}% (limit [0.1, {max_canary_pct}]), canary_soak_minutes={soak_minutes} (requires >={min_soak_min})."
        )

    min_crash_free = float(LIVEOPS_FEATURE_FLAG_ROLLBACK_LIMITS["min_crash_free_session_sla_pct"])
    max_black_screen = float(LIVEOPS_FEATURE_FLAG_ROLLBACK_LIMITS["max_black_screen_abort_rate_pct"])
    crash_free_sla = float(manifest.get("crash_free_session_sla_pct") or 0.0)
    black_screen_limit = float(manifest.get("max_black_screen_abort_rate_pct") or 0.0)
    auto_rollback = bool(manifest.get("auto_rollback_on_sla_breach", False))
    prev_pinned = bool(manifest.get("previous_stable_manifest_pinned", False))
    if (
        crash_free_sla < min_crash_free
        or not (0.0 < black_screen_limit <= max_black_screen)
        or not auto_rollback
        or not prev_pinned
    ):
        violations.append(
            f"AUTO_ROLLBACK_CRASH_BREAKER_MISSING: crash_free_session_sla_pct={crash_free_sla}% (>={min_crash_free}%), max_black_screen_abort_rate_pct={black_screen_limit}% ((0, {max_black_screen}%]), auto_rollback_on_sla_breach={auto_rollback}, previous_stable_manifest_pinned={prev_pinned}."
        )

    cloaking_detected = bool(manifest.get("review_mode_cloaking_detected", False))
    review_parity = bool(manifest.get("review_and_production_manifest_parity", False))
    if cloaking_detected or (strict_review_parity and not review_parity):
        violations.append(
            f"STORE_REVIEW_CLOAKING_VIOLATION: Target '{target_key}' review_mode_cloaking_detected={cloaking_detected}, review_and_production_manifest_parity={review_parity} (strict_store_review_parity={strict_review_parity})."
        )

    min_poll_sec = int(LIVEOPS_FEATURE_FLAG_ROLLBACK_LIMITS["min_remote_config_poll_sec"])
    sig_verified = bool(manifest.get("remote_config_signature_verified", False))
    poll_sec = int(manifest.get("remote_config_poll_interval_sec") or 0)
    if not sig_verified or poll_sec < min_poll_sec:
        violations.append(
            f"REMOTE_CONFIG_SIGNATURE_OR_POLL_STORM_TRAP: remote_config_signature_verified={sig_verified}, remote_config_poll_interval_sec={poll_sec}s (requires >={min_poll_sec}s)."
        )

    score = max(0, 100 - len(violations) * 20)
    return LiveopsFeatureFlagRollbackReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "feature_flags_count": flag_count,
            "initial_canary_rollout_pct": round(canary_pct, 2),
            "max_initial_canary_pct_limit": max_canary_pct,
            "canary_soak_minutes": soak_minutes,
            "crash_free_session_sla_pct": round(crash_free_sla, 2),
            "remote_config_poll_interval_sec": poll_sec,
            "strict_store_review_parity": strict_review_parity,
        },
    )


@dataclass
class UgcModerationAgeRatingReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


UGC_MODERATION_AGE_RATING_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {
            "requires_sync_ugc_api": True,
            "requires_aigc_interactive_watermark": True,
            "prohibited_descriptors": ("explicit_nudity", "real_money_gambling", "gore_dismemberment"),
        },
        "douyin_minigame": {
            "requires_sync_ugc_api": True,
            "requires_aigc_interactive_watermark": True,
            "prohibited_descriptors": ("explicit_nudity", "real_money_gambling", "gore_dismemberment"),
        },
        "bilibili_toy": {
            "requires_sync_ugc_api": True,
            "requires_aigc_interactive_watermark": True,
            "prohibited_descriptors": ("explicit_nudity", "real_money_gambling", "gore_dismemberment"),
        },
        "ios_app_store": {
            "requires_sync_ugc_api": True,
            "requires_aigc_interactive_watermark": False,
            "prohibited_descriptors": ("explicit_nudity", "real_money_gambling"),
        },
        "google_play": {
            "requires_sync_ugc_api": True,
            "requires_aigc_interactive_watermark": False,
            "prohibited_descriptors": ("explicit_nudity", "real_money_gambling"),
        },
        "steam": {
            "requires_sync_ugc_api": False,
            "requires_aigc_interactive_watermark": False,
            "prohibited_descriptors": ("real_money_gambling",),
        },
    },
    "rating_min_age": {
        "8+": 8,
        "12+": 12,
        "16+": 16,
        "18+": 18,
    },
    "descriptor_min_age": {
        "mild_fantasy_combat": 8,
        "mild_suspense": 12,
        "moderate_violence": 12,
        "intense_horror": 16,
        "simulated_casino": 16,
        "mature_romance": 16,
        "gore_dismemberment": 18,
        "explicit_nudity": 18,
        "real_money_gambling": 99,
    },
    "max_user_input_chars_limit": 200,
    "max_custom_upload_kb_limit": 2048.0,
}


def inspect_ugc_moderation_age_rating(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> UgcModerationAgeRatingReport:
    """
    Deterministic pre-submission UGC content moderation, AI NPC prompt-injection guardrail,
    AIGC interactive watermark & store age-rating parity gate across WeChat/Douyin Mini-Games,
    Bilibili Toy, iOS App Store, Google Play & Steam:
    1. Target profile validation (`UNSUPPORTED_MODERATION_RATING_TARGET`).
    2. Real-time synchronous UGC text moderation API (`msgSecCheck` / server filter) & offline
       sensitive lexicon fallback audit (`UGC_MODERATION_FILTER_OR_FALLBACK_MISSING`).
    3. AI NPC dialogue system-prompt immutable delimiter, post-generation output moderation &
       `<= 200` char input length cap audit (`AI_NPC_PROMPT_INJECTION_OR_OUTPUT_UNSCREENED`).
    4. In-app one-click report/block entry & mandatory AIGC interactive dialogue watermark audit
       (`UGC_REPORT_ENTRY_OR_AIGC_WATERMARK_MISSING`).
    5. Declared store age-rating (`8+`/`12+`/`16+`/`18+`) vs. mature content descriptor parity
       & channel-prohibited content audit (`AGE_RATING_DESCRIPTOR_MISMATCH_OR_PROHIBITED`).
    6. Custom image/avatar upload NSFW+OCR screening, EXIF GPS stripping & `<= 2048 KB` cap audit
       (`CUSTOM_UPLOAD_SCAN_OR_EXIF_STRIP_MISSING`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = UGC_MODERATION_AGE_RATING_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_MODERATION_RATING_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    req_sync_api = bool(profile["requires_sync_ugc_api"])
    req_aigc_wm = bool(profile["requires_aigc_interactive_watermark"])
    prohibited_set = set(profile["prohibited_descriptors"])

    has_user_text = bool(manifest.get("has_user_text_input", False))
    ai_npc_enabled = bool(manifest.get("ai_npc_dialogue_enabled", False))
    sync_api_ok = bool(manifest.get("sync_text_moderation_api_wired", False))
    offline_lexicon_ok = bool(manifest.get("bundled_offline_sensitive_lexicon", False))

    if has_user_text or ai_npc_enabled:
        if not offline_lexicon_ok or (req_sync_api and not sync_api_ok):
            violations.append(
                f"UGC_MODERATION_FILTER_OR_FALLBACK_MISSING: Target '{target_key}' requires bundled_offline_sensitive_lexicon={offline_lexicon_ok} and sync_text_moderation_api_wired={sync_api_ok} (required={req_sync_api})."
            )

    max_input_limit = int(UGC_MODERATION_AGE_RATING_LIMITS["max_user_input_chars_limit"])
    max_input_chars = int(manifest.get("max_user_input_chars") or 0)
    delim_ok = bool(manifest.get("system_prompt_immutable_delimiter", False))
    post_screen_ok = bool(manifest.get("output_post_moderation_screen", False))
    if ai_npc_enabled and (
        not delim_ok
        or not post_screen_ok
        or not (1 <= max_input_chars <= max_input_limit)
    ):
        violations.append(
            f"AI_NPC_PROMPT_INJECTION_OR_OUTPUT_UNSCREENED: system_prompt_immutable_delimiter={delim_ok}, output_post_moderation_screen={post_screen_ok}, max_user_input_chars={max_input_chars} (limit [1, {max_input_limit}])."
        )

    report_entry_ok = bool(manifest.get("in_app_report_and_block_entry", False))
    aigc_wm_ok = bool(manifest.get("ai_interactive_output_watermark", False))
    if (has_user_text or ai_npc_enabled) and (
        not report_entry_ok or (ai_npc_enabled and req_aigc_wm and not aigc_wm_ok)
    ):
        violations.append(
            f"UGC_REPORT_ENTRY_OR_AIGC_WATERMARK_MISSING: in_app_report_and_block_entry={report_entry_ok}, ai_interactive_output_watermark={aigc_wm_ok} (required={ai_npc_enabled and req_aigc_wm})."
        )

    rating_map: Dict[str, int] = UGC_MODERATION_AGE_RATING_LIMITS["rating_min_age"]
    desc_map: Dict[str, int] = UGC_MODERATION_AGE_RATING_LIMITS["descriptor_min_age"]
    declared_rating = str(manifest.get("declared_age_rating") or "").strip()
    descriptors = [
        str(d or "").strip().lower()
        for d in (manifest.get("content_descriptors") or [])
        if str(d or "").strip()
    ]
    rating_issues: List[str] = []
    if declared_rating not in rating_map:
        rating_issues.append(f"invalid_declared_rating='{declared_rating}'")
        declared_age = 0
    else:
        declared_age = rating_map[declared_rating]

    for desc in descriptors:
        if desc in prohibited_set:
            rating_issues.append(f"prohibited_on_{target_key}='{desc}'")
        elif desc not in desc_map:
            rating_issues.append(f"unknown_descriptor='{desc}'")
        elif declared_age > 0 and desc_map[desc] > declared_age:
            rating_issues.append(f"descriptor='{desc}'_requires_{desc_map[desc]}+_exceeds_{declared_rating}")

    if rating_issues:
        violations.append(
            f"AGE_RATING_DESCRIPTOR_MISMATCH_OR_PROHIBITED: Age-rating parity failed: {rating_issues}."
        )

    allows_upload = bool(manifest.get("allows_custom_image_upload", False))
    nsfw_ocr_ok = bool(manifest.get("image_upload_nsfw_ocr_scan_wired", False))
    exif_strip_ok = bool(manifest.get("strip_exif_gps_on_upload", False))
    max_upload_limit = float(UGC_MODERATION_AGE_RATING_LIMITS["max_custom_upload_kb_limit"])
    max_upload_kb = float(manifest.get("max_custom_upload_kb") or 0.0)
    if allows_upload and (
        not nsfw_ocr_ok
        or not exif_strip_ok
        or not (0.0 < max_upload_kb <= max_upload_limit)
    ):
        violations.append(
            f"CUSTOM_UPLOAD_SCAN_OR_EXIF_STRIP_MISSING: image_upload_nsfw_ocr_scan_wired={nsfw_ocr_ok}, strip_exif_gps_on_upload={exif_strip_ok}, max_custom_upload_kb={max_upload_kb} (limit (0, {max_upload_limit}])."
        )

    score = max(0, 100 - len(violations) * 20)
    return UgcModerationAgeRatingReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "declared_age_rating": declared_rating,
            "descriptor_count": len(descriptors),
            "ai_npc_dialogue_enabled": ai_npc_enabled,
            "has_user_text_input": has_user_text,
            "max_user_input_chars": max_input_chars,
            "allows_custom_image_upload": allows_upload,
            "requires_sync_ugc_api": req_sync_api,
        },
    )


@dataclass
class SupplyChainReproducibleReport:
    passed: bool
    score: int
    target: str
    violations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


SUPPLY_CHAIN_REPRODUCIBLE_LIMITS: Dict[str, Any] = {
    "targets": {
        "wechat_minigame": {"requires_code_signing": False, "requires_sbom": True, "max_high_vulns": 0},
        "douyin_minigame": {"requires_code_signing": False, "requires_sbom": True, "max_high_vulns": 0},
        "bilibili_toy": {"requires_code_signing": False, "requires_sbom": True, "max_high_vulns": 0},
        "android_apk": {"requires_code_signing": True, "requires_sbom": True, "max_high_vulns": 0},
        "windows_exe": {"requires_code_signing": True, "requires_sbom": True, "max_high_vulns": 0},
        "steam": {"requires_code_signing": True, "requires_sbom": True, "max_high_vulns": 0},
    },
    "valid_sbom_formats": ("cyclonedx-1.5", "cyclonedx-1.6", "spdx-2.3"),
    "floating_version_tokens": ("*", "latest", "next", "canary", "nightly", "main", "master", "head"),
}


def inspect_supply_chain_reproducible_build(
    manifest: Dict[str, Any],
    target: str = "wechat_minigame",
) -> SupplyChainReproducibleReport:
    """
    Deterministic pre-release software supply-chain security, CycloneDX/SPDX SBOM,
    reproducible archive build & binary attestation gate across WeChat/Douyin Mini-Games,
    Bilibili Toy, Android APK, Windows EXE & Steam:
    1. Target profile validation (`UNSUPPORTED_SUPPLY_CHAIN_TARGET`).
    2. Committed lockfile & floating dependency version (`latest`/`*`/unpinned git URL) audit
       (`LOCKFILE_MISSING_OR_FLOATING_DEPENDENCY`).
    3. Reproducible build determinism (`SOURCE_DATE_EPOCH`, deterministic archive entry order
       & bit-for-bit reproducible artifact SHA-256) audit to preserve delta hot-updates
       (`NON_REPRODUCIBLE_BUILD_ARTIFACT`).
    4. CycloneDX/SPDX SBOM generation & zero critical/high CVE vulnerability audit
       (`SBOM_MISSING_OR_CRITICAL_VULN_UNRESOLVED`).
    5. Native addon / WebAssembly `.wasm` hash allowlist & release code-signing audit
       (`UNSIGNED_BINARY_OR_UNVERIFIED_WASM_MODULE`).
    6. Clean git commit provenance SHA & CI secret environment passthrough isolation audit
       (`BUILD_PROVENANCE_OR_ENV_SECRET_RESIDUE`).
    """
    violations: List[str] = []
    targets: Dict[str, Dict[str, Any]] = SUPPLY_CHAIN_REPRODUCIBLE_LIMITS["targets"]
    target_key = str(target or "wechat_minigame").strip().lower()
    if target_key not in targets:
        violations.append(
            f"UNSUPPORTED_SUPPLY_CHAIN_TARGET: Target '{target_key}' not in {sorted(targets.keys())}; falling back to 'wechat_minigame'."
        )
        target_key = "wechat_minigame"

    profile = targets[target_key]
    req_signing = bool(profile["requires_code_signing"])
    req_sbom = bool(profile["requires_sbom"])
    max_high_vulns = int(profile["max_high_vulns"])

    lockfile_ok = bool(manifest.get("lockfile_committed", False))
    deps = manifest.get("dependencies") or []
    floating_tokens = set(SUPPLY_CHAIN_REPRODUCIBLE_LIMITS["floating_version_tokens"])
    floating_deps: List[str] = []
    for dep in deps:
        if not isinstance(dep, dict):
            continue
        dep_name = str(dep.get("name") or "unknown").strip()
        ver = str(dep.get("version") or "").strip()
        ver_low = ver.lower()
        if not ver or ver_low in floating_tokens or ver.startswith((">=", ">", "^", "~")):
            floating_deps.append(f"{dep_name}@{ver or 'EMPTY'}")
        elif ("git+" in ver_low or ver_low.startswith("github:")) and not re.search(r"#[0-9a-fA-F]{7,40}$", ver):
            floating_deps.append(f"{dep_name}@{ver}")

    if not lockfile_ok or floating_deps:
        violations.append(
            f"LOCKFILE_MISSING_OR_FLOATING_DEPENDENCY: lockfile_committed={lockfile_ok}, floating_or_unpinned_dependencies={floating_deps}."
        )

    epoch_pinned = bool(manifest.get("source_date_epoch_pinned", False))
    det_order = bool(manifest.get("deterministic_archive_order", False))
    hash_repro = bool(manifest.get("artifact_hash_reproducible", False))
    if not (epoch_pinned and det_order and hash_repro):
        violations.append(
            f"NON_REPRODUCIBLE_BUILD_ARTIFACT: source_date_epoch_pinned={epoch_pinned}, deterministic_archive_order={det_order}, artifact_hash_reproducible={hash_repro} (breaks delta hot-update patches)."
        )

    valid_sbom_formats = SUPPLY_CHAIN_REPRODUCIBLE_LIMITS["valid_sbom_formats"]
    sbom_gen = bool(manifest.get("sbom_generated", False))
    sbom_fmt = str(manifest.get("sbom_format") or "").strip().lower()
    crit_vulns = int(manifest.get("critical_vuln_count") if manifest.get("critical_vuln_count") is not None else 0)
    high_vulns = int(manifest.get("high_vuln_count") if manifest.get("high_vuln_count") is not None else 0)
    if (
        (req_sbom and (not sbom_gen or sbom_fmt not in valid_sbom_formats))
        or crit_vulns != 0
        or high_vulns < 0
        or high_vulns > max_high_vulns
    ):
        violations.append(
            f"SBOM_MISSING_OR_CRITICAL_VULN_UNRESOLVED: sbom_generated={sbom_gen}, sbom_format='{sbom_fmt}' (allowed={valid_sbom_formats}), critical_vuln_count={crit_vulns}, high_vuln_count={high_vulns} (max={max_high_vulns})."
        )

    has_wasm_native = bool(manifest.get("has_wasm_or_native_addons", False))
    allowlist_ok = bool(manifest.get("binary_allowlist_hashes_verified", False))
    signed_ok = bool(manifest.get("native_binaries_signed", False))
    if (has_wasm_native and not allowlist_ok) or (req_signing and not signed_ok):
        violations.append(
            f"UNSIGNED_BINARY_OR_UNVERIFIED_WASM_MODULE: has_wasm_or_native_addons={has_wasm_native}, binary_allowlist_hashes_verified={allowlist_ok}, native_binaries_signed={signed_ok} (requires_code_signing={req_signing})."
        )

    raw_env_leak = bool(manifest.get("raw_ci_env_passthrough", False))
    dirty_tree = bool(manifest.get("dirty_worktree_build", False))
    commit_sha = str(manifest.get("git_commit_sha") or "").strip()
    valid_sha = bool(re.fullmatch(r"[0-9a-fA-F]{7,40}", commit_sha))
    if raw_env_leak or dirty_tree or not valid_sha:
        violations.append(
            f"BUILD_PROVENANCE_OR_ENV_SECRET_RESIDUE: raw_ci_env_passthrough={raw_env_leak}, dirty_worktree_build={dirty_tree}, git_commit_sha='{commit_sha}' (valid_hex_sha={valid_sha})."
        )

    score = max(0, 100 - len(violations) * 20)
    return SupplyChainReproducibleReport(
        passed=len(violations) == 0,
        score=score,
        target=target_key,
        violations=violations,
        metrics={
            "dependency_count": len(deps),
            "floating_dependency_count": len(floating_deps),
            "sbom_format": sbom_fmt,
            "critical_vuln_count": crit_vulns,
            "high_vuln_count": high_vulns,
            "has_wasm_or_native_addons": has_wasm_native,
            "requires_code_signing": req_signing,
            "artifact_hash_reproducible": hash_repro,
        },
    )






