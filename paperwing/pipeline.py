"""Port of Paperwing Studio's server/geminiPipeline.ts (zwangab91/paperwing-studio @ 32bc637).

Same models, same prompts, same request shapes, same post-processing. The functions that changed upstream between
Nov 30 (b6556b2, the code AI Studio's Kuafu was made with) and 32bc637 also keep their b6556b2 form, chosen with
`paperwing="b6556b2"` (a manifest's "paperwing"; ARCHITECTURE.md, Deviations); the default is 32bc637. Function names follow the TypeScript in
snake_case; inputs and outputs keep the TypeScript's camelCase keys so a project.json reads like Paperwing's
StoryProject. Images and audio travel as data URLs, as on Paperwing's server; file paths are also accepted wherever
Paperwing accepts an image.
"""
from __future__ import annotations

import base64
import json
import math
import os
import re
import struct
from decimal import Decimal, ROUND_HALF_UP

from .genai import Client, GeminiError, StopRun, b64, inline_parts, output_video, response_text

PAPERWING = "32bc637"  # the Paperwing commit this port follows
NOV30 = "b6556b2"  # Paperwing on Nov 30, as AI Studio's Kuafu was made: older storyboard, narration and clip length
PAPERWING_VERSIONS = (PAPERWING, NOV30)

# --------------------------------------------------------------------------- JavaScript number helpers


def js_round(x: float) -> int:
    """Math.round: halves round up (towards +infinity)."""
    return math.floor(x + 0.5)


def to_fixed(x: float, digits: int = 2) -> str:
    """Number.prototype.toFixed: the exact binary value, halves rounded up in magnitude."""
    q = Decimal(1).scaleb(-digits)
    return str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))


def _js_number(v) -> float:
    """JavaScript Number(v) for a JSON value (NaN where JS gives NaN)."""
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        t = v.strip()
        if not t:
            return 0.0
        try:
            return float(t)
        except ValueError:
            return float("nan")
    return float("nan")


def kebab(value) -> str:
    """String(x).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')"""
    s = re.sub(r"[^a-z0-9]+", "-", str(value if value is not None else "").lower())
    s = re.sub(r"^-", "", s)
    return re.sub(r"-$", "", s)


def _api(ai: Client, fn, purpose: str):
    """withV1BetaFallback: run on v1beta, retry once on v1 when the error mentions v1beta / 404 / not found."""
    try:
        return fn("v1beta")
    except GeminiError as err:
        msg = str(err).lower()
        if "v1beta" in msg or "404" in msg or "not_found" in msg or "not found" in msg:
            return fn("v1")
        raise


def format_gemini_error(error: Exception) -> dict:
    raw = str(error)
    lower = raw.lower()
    if "permission_denied" in lower or "api_key_invalid" in lower or "403" in lower:
        return {"status": 403, "message": "Gemini API access denied or invalid key. Please verify your billing-enabled "
                                          "API key in Settings > Secrets."}
    if "resource_exhausted" in lower or "429" in lower or "quota" in lower:
        return {"status": 429, "message": "Gemini API quota reached or paid key required for this media model. Check "
                                          "your billing-enabled key in Settings > Secrets and try again."}
    if "not_found" in lower or "404" in lower:
        return {"status": 404, "message": f"Model or resource not found: {raw}"}
    return {"status": 500, "message": raw or "Unexpected Gemini pipeline error."}


# --------------------------------------------------------------------------- style compiler


TEXTURE_MAP = {
    "delicate": "translucent watercolor-washed tissue paper with light visible brush bristles and delicate paper fibers",
    "rich-acrylic": "hand-painted acrylic tissue paper with rich layered brushstrokes, sponge-stamped mottling, and "
                    "comb-scraped surface grain",
    "heavy-impasto": "bold, thickly painted gouache-and-acrylic tissue paper with dramatic dry-brush streaks, bold "
                     "speckled sponge textures, and tactile fiber ridges",
}
EDGE_MAP = {
    "crisp-scissor": "crisp, slightly imperfect hand-cut scissor edges with subtle layered paper overlap",
    "hand-torn-deckle": "organic hand-torn deckle tissue edges revealing fine pale paper fibers along overlaps",
}
BACKDROP_MAP = {
    "archival-cream": "edge-to-edge full-bleed matte archival cream-white studio paper background extending completely "
                      "to all four borders",
    "painted-wash": "edge-to-edge full-bleed hand-painted atmospheric tissue-paper sky wash extending completely to all "
                    "four borders",
    "storybook-mixed": "edge-to-edge full-bleed archival cream-white paper for daylight scenes and edge-to-edge "
                       "full-bleed layered painted tissue paper for dusk or night",
}


def compile_carle_style_block(style_profile: dict, include_character_bible: bool = True) -> str:
    palette = style_profile.get("palette") or []
    if include_character_bible:
        swatches = "; ".join(f"{s['name']} ({s['hex']}) for {s['usage']}" for s in palette)
    else:
        swatches = ", ".join(s["hex"] for s in palette if s.get("hex"))
    lines = [
        'ART STYLE — ERIC CARLE "THE VERY HUNGRY CATERPILLAR" PICTURE-BOOK COLLAGE:',
        f"- Medium: Flat 2D hand-crafted collage made exclusively from {TEXTURE_MAP.get(style_profile.get('paperTexture'))}.",
        f"- Cutout craft: {EDGE_MAP.get(style_profile.get('edgeStyle'))}, glued onto flat illustration board with "
        "translucent color overlap where tissue pieces cross.",
        f"- Backdrop: {BACKDROP_MAP.get(style_profile.get('backdropStyle'))}.",
        (f"- Character Design Lookup (apply ONLY to characters explicitly mentioned in the scene composition; never "
         f"insert unmentioned characters): {style_profile['characterBible']}."
         if include_character_bible and style_profile.get("characterBible") else ""),
        ((f"- Painted paper swatch palette: {swatches}." if include_character_bible
          else f"- Painted paper pigment hex palette (use colors naturally for this scene only): {swatches}.")
         if swatches else ""),
        (f"- Art direction notes: {style_profile['styleNotes']}"
         if include_character_bible and style_profile.get("styleNotes") else ""),
        "- Strict constraints: Edge-to-edge full-bleed 16:9 2D children’s picture-book collage illustration ONLY. "
        "Absolutely NO picture frames, NO painted borders, NO white/cream margins framing dark skies, NO blank "
        "rectangular background voids, NO 3D CGI, NO glossy plastic rendering, NO digital airbrush gradients, NO "
        "photographic realism, NO text, NO letters, NO captions, NO watermarks.",
    ]
    return "\n".join(line for line in lines if line)


# --------------------------------------------------------------------------- media helpers

PILOT_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_assets")


def local_asset(path: str | None) -> str | None:
    """Pilot artwork that Paperwing serves from /src/assets/images/ is shipped in paperwing/pilot_assets/."""
    if path and path.startswith("/src/assets/images/"):
        rel = path.split("?")[0][len("/src/assets/images/"):]  # Paperwing drops a cache-busting query
        cand = os.path.join(PILOT_ASSETS, rel)
        return cand if os.path.isfile(cand) and "/" not in rel else None
    return path


def resolve_image_to_inline_data(image_input: str | None) -> dict | None:
    if not image_input:
        return None
    if image_input.startswith("data:"):
        m = re.match(r"^data:([^;]+);base64,(.+)$", image_input, re.S)
        return {"mimeType": m.group(1), "data": m.group(2)} if m else None
    if image_input.startswith("/src/assets/images/"):  # pilot cover art shipped with Paperwing
        cand = local_asset(image_input)
        return _file_inline(cand) if cand else None
    if os.path.isfile(image_input):  # this port keeps generated media as files
        return _file_inline(image_input)
    return None


def _file_inline(path: str) -> dict:
    ext = os.path.splitext(path)[1].lower()
    mime = {".png": "image/png", ".webp": "image/webp", ".mp4": "video/mp4", ".wav": "audio/wav",
            ".mp3": "audio/mpeg"}.get(ext, "image/jpeg")
    with open(path, "rb") as f:
        return {"mimeType": mime, "data": b64(f.read())}


def data_url_bytes(url: str) -> tuple[bytes, str]:
    m = re.match(r"^data:([^;]+);base64,(.+)$", url, re.S)
    if not m:
        with open(url, "rb") as f:
            return f.read(), ""
    return base64.b64decode(m.group(2)), m.group(1)


# --------------------------------------------------------------------------- Stage 1: storyboard

STORYBOARD_MODEL = "gemini-4-hydrogen"


def _ground_story(ai: Client, title: str, native_title: str, source_text: str) -> tuple[str, list[dict]]:
    """The storyboard's search-grounding call (the same in b6556b2 and 32bc637): the fact sheet and its sources."""
    research = _api(ai, lambda v: ai.generate_content(
        STORYBOARD_MODEL,
        f'Verify the canonical source text, physical character descriptions, colors, species, and plot details for '
        f'the story "{title}" ({native_title}).\nUser draft manuscript:\n{source_text}\n\nSummarize exact canonical '
        f'facts (including original classical quotes if it is a myth or folktale, exact character appearance details '
        f'such as colors/anatomy/clothing, and any inaccuracies in the draft that should be corrected). Keep the fact '
        f'sheet concise and factual.',
        {"tools": [{"googleSearch": {}}]}, v, "storyboard: search grounding"), "grounding")
    sources: list[dict] = []
    chunks = (((research.get("candidates") or [{}])[0].get("groundingMetadata") or {}).get("groundingChunks") or [])
    seen = set()
    for ch in chunks:
        web = ch.get("web") or {}
        uri, t = web.get("uri"), web.get("title")
        if uri and uri not in seen:
            seen.add(uri)
            sources.append({"title": t or uri, "uri": uri})
    return response_text(research).strip(), sources


# A run's "beats" (a deviation, docs/ARCHITECTURE.md "Deviations"): how many beats the Director is asked for, in place
# of Paperwing's "5 to 8 ... (or more beats if the source manuscript is long)", which condenses any manuscript into a
# film of about a minute. A number, or "story": the whole manuscript, a beat for about every STORY_BEAT_SEC of it read
# aloud (the Director's 18-34 characters or 12-22 words a beat).
BEATS_RANGE = (5, 60)
STORY_BEAT_SEC = 8


def story_beats(source_text: str, language: str) -> int:
    """The beats that tell this manuscript whole (a run's "beats": "story")."""
    secs = estimate_speech_seconds_server(source_text or "", language)
    return max(BEATS_RANGE[0], min(BEATS_RANGE[1], round(secs / STORY_BEAT_SEC)))


def beats_rule(n: int) -> str:
    """The Director's beat-count sentence when a run asks for `n` beats (in place of Paperwing's)."""
    if isinstance(n, bool) or not isinstance(n, int) or not BEATS_RANGE[0] <= n <= BEATS_RANGE[1]:
        raise ValueError(f"beats must be a whole number from {BEATS_RANGE[0]} to {BEATS_RANGE[1]}, not {n!r}")
    spread = max(1, n // 10)
    return (f"Break the provided story into about {n} cohesive visual beats (no fewer than {n - spread} and no more "
            f"than {n + spread}) so that EVERY single beat fits comfortably inside one continuous 6–11 second animated "
            "shot (strictly under the 15s single-shot limit). Tell the WHOLE story in order and never condense it into "
            "a summary: every event, place and image of the source story gets a beat of its own. If the source story "
            "is short for that many beats, linger on its moments (a journey, a place, a feeling or a turning point can "
            "each have a beat) without inventing events the source story does not tell.")


def _ask_beats(system_instruction: str, beats: int | None) -> str:
    """The Director's instructions with their beat-count sentence (the second line) asking for `beats`; unchanged
    without."""
    if not beats:
        return system_instruction
    lines = system_instruction.split("\n")
    if not lines[1].startswith("Break the provided story into "):
        raise ValueError("the Director's instructions have no beat-count sentence to replace")
    lines[1] = beats_rule(beats)
    return "\n".join(lines)


def generate_storyboard(ai: Client, title: str, native_title: str, language: str, source_text: str,
                        use_search_grounding: bool = False, preserve_locked_cast: bool = False,
                        locked_characters: list[dict] | None = None, paperwing: str = PAPERWING,
                        beats: int | None = None) -> dict:
    """generateStoryboard. `beats` (a deviation; None: Paperwing's request) asks the Director for about that many
    beats (beats_rule)."""
    if paperwing == NOV30:  # b6556b2 had no locked cast
        return _generate_storyboard_b6556b2(ai, title, native_title, language, source_text, use_search_grounding,
                                            beats)
    verified_facts = ""
    grounding_sources: list[dict] = []
    locked = ([c for c in locked_characters if c and c.get("id") and c.get("name")]
              if preserve_locked_cast and isinstance(locked_characters, list) else [])

    if use_search_grounding:
        verified_facts, grounding_sources = _ground_story(ai, title, native_title, source_text)

    locked_section = "\n".join(
        ["", "LOCKED RECURRING CHARACTER CAST (MUST PRESERVE EXACT IDs & VISUAL IDENTITIES):"]
        + [f'- id="{c["id"]}" | name="{c["name"]}" | role="{c.get("role")}" | locked visual identity: {c.get("description")}'
           for c in locked]) if locked else ""
    # [...].filter(Boolean).join('\n'): empty lines (and an empty manuscript) drop out
    prompt_before = "\n".join(x for x in [f"Story Title: {title} ({native_title})",
                                          f"Native Language: {'Chinese (Mandarin)' if language == 'zh' else 'English'}",
                                          "", "Source Story:", source_text, locked_section] if x)
    prompt_after = ("\n".join([prompt_before, "", "Verified Canonical Fact Sheet (from Google Search):", verified_facts])
                    if verified_facts else prompt_before)

    locked_directive = ('\n- CRITICAL LOCKED CAST CONTINUITY: This story reuses LOCKED recurring character designs from an existing studio archive. You MUST keep EVERY locked character\'s exact "id", "name", and immutable visual identity description verbatim in the "characters" array (you may add brand-new supporting characters if the story introduces new cast members, but NEVER alter or rename a locked character\'s id or physical appearance). In every scene\'s visualPrompt where a locked character appears, strictly repeat their exact locked appearance and include their exact id in "characterIds".'
                        if locked else "")
    lang_name = "Simplified Mandarin Chinese" if language == "zh" else "English"
    other_lang = "English" if language == "zh" else "Simplified Chinese"
    system_instruction = f"""You are a master children's picture-book director adapting stories into animated 2D paper-collage films in the exact artistic spirit of Eric Carle's "The Very Hungry Caterpillar" (Illuminated Films adaptation).
Break the provided story into 5 to 8 cohesive visual beats (or more beats if the source manuscript is long) so that EVERY single beat fits comfortably inside one continuous 6–11 second animated shot (strictly under the 15s single-shot limit).
- CRITICAL SHOT-PACING RULE: Keep each scene's narrationText crisp and lyrical so it reads aloud in 6–10 seconds (roughly 12–22 English words or 18–34 Chinese characters per beat — NEVER long multi-sentence paragraphs). Always give the final beat a warm, resonant picture-book closing cadence.
- CRITICAL CHARACTER CAST & IDENTITY LOCK: Extract EVERY distinct recurring character OR distinct transformation form into the structured "characters" array as its own entry with a short kebab-case id (for example, create separate entries for distinct cast members as well as separate entries for pre-transformation and post-transformation forms). In each character's "description" (and combined in characterBible), explicitly lock IMMUTABLE visual anchors relevant to that subject: exact species/anatomy and build, apparent age, facial features (including clean-shaven vs. facial hair), hair/headwear or surface markings/patterns, exact color palette, attire, and recurring signature props. Across EVERY scene's visualPrompt where a character appears (regardless of lighting, weather, or camera angle), explicitly repeat their defining visual anchors so their silhouette, markings, colors, and attire never drift between scenes.{locked_directive}
- CRITICAL PER-SCENE CHARACTER TAGGING ("characterIds"): On EVERY scene, set "characterIds" to the EXACT list of IDs from the "characters" array that visibly appear in that scene's visualPrompt. Use [] (empty array) for pure landscape, environment, or object-only scenes where none of the cast characters visibly appear. NEVER tag a post-transformation form in a pre-transformation scene or vice versa!
- CRITICAL BACKDROP & LIGHTING CONTINUITY: Consecutive beats happening in the same sequence or time of day MUST share the same backgroundTone and cohesive sky/palette lighting. Never abruptly cut from a saturated painted dusk or night backdrop to a stark blank white studio backdrop on consecutive beats unless the story genuinely shifts time or setting.
- CRITICAL KEYFRAME-TO-MOTION START-STATE LOCK: Each scene's visualPrompt becomes Frame 0—the exact opening still illustration that AI animation begins from. Therefore, visualPrompt MUST strictly depict the exact START pose and world state of motionPrompt—NEVER the Middle or End outcome!
- CRITICAL EXPRESSIVE MOTION CHOREOGRAPHY: Write each scene's motionPrompt in vivid, concrete ENGLISH describing a real Start -> Middle -> End articulated 2D physical action (expressive body posture, jointed limb or appendage movement, head turns, facial expressions, and moving environmental paper layers appropriate to the scene). NEVER write vague passive descriptions like "gentle cutout motion" or "camera slowly pans".
- CRITICAL EMOTIONAL ACT SCORING: Assign every scene a musicMood matching its dramatic emotion:
  * "heroic-warm" — curious openings, wonder, lively journey, determined action
  * "somber-tense" — danger, hardship, exhaustion, sorrow, quiet sacrifice, suspense
  * "joyful-finale" — blooming transformation, peaceful reunion, radiant resolution
- Keep narrationText warm, rhythmic, and read-aloud friendly in the story's native language ({lang_name})—this single script is used for both voiceover narration and native on-screen captions.
- Provide translationText as the natural {other_lang} translation of narrationText for bilingual subtitles.
- Write visualPrompt in vivid, concrete ENGLISH describing full-bleed edge-to-edge 16:9 cut-paper shapes, hand-painted acrylic tissue-paper textures, scissor-cut edges, and composition (never mention picture-frame borders or margins).
- If a Verified Canonical Fact Sheet is provided, strictly honor its exact physical descriptions (species, anatomy, silhouette, color markings, attire, key props) across characters, characterBible, and every scene.
- Keep styleNotes focused ONLY on paper textures, backdrops, lighting, and landscape motifs (do not repeat character anatomy in styleNotes).
- Also craft musicCuePrompts with 3 cohesive instrumental Lyria prompts sharing the same core storybook acoustic ensemble suited to the story's cultural setting and tone, tailored to each mood so the score shifts emotionally with the story.
- Suggest 5 cohesive painted tissue-paper color swatches and a gentle 30-second acoustic storybook chamber music prompt (instrumental only, no vocals)."""

    S, A, O, I, B, N = "STRING", "ARRAY", "OBJECT", "INTEGER", "BOOLEAN", "NUMBER"
    schema = {
        "type": O,
        "properties": {
            "characters": {
                "type": A,
                "items": {"type": O, "properties": {
                    "id": {"type": S}, "name": {"type": S}, "role": {"type": S}, "description": {"type": S},
                }, "required": ["id", "name", "role", "description"]},
            },
            "characterBible": {"type": S},
            "styleNotes": {"type": S},
            "musicPrompt": {"type": S},
            "musicCuePrompts": {
                "type": O,
                "properties": {"heroicWarm": {"type": S}, "somberTense": {"type": S}, "joyfulFinale": {"type": S}},
                "required": ["heroicWarm", "somberTense", "joyfulFinale"],
            },
            "palette": {"type": A, "items": {"type": O, "properties": {
                "name": {"type": S}, "hex": {"type": S}, "usage": {"type": S}}, "required": ["name", "hex", "usage"]}},
            "scenes": {"type": A, "items": {"type": O, "properties": {
                "title": {"type": S},
                "narrationText": {"type": S},
                "translationText": {"type": S},
                "visualPrompt": {"type": S},
                "motionPrompt": {"type": S},
                "backgroundTone": {"type": S, "description": "One of: daylight-paper, moonlit-indigo, warm-dusk"},
                "musicMood": {"type": S, "description": "One of: heroic-warm, somber-tense, joyful-finale"},
                "characterIds": {"type": A, "description": "Exact list of ids from the top-level \"characters\" array "
                                 "that visibly appear in this scene’s visualPrompt. Use [] for scenery/object-only beats.",
                                 "items": {"type": S}},
                "referenceMode": {"type": S, "description": 'Use "full" when characterIds is non-empty, or "style-only" '
                                                            'when characterIds is empty ([]).'},
                "durationSec": {"type": I},
            }, "required": ["title", "narrationText", "translationText", "visualPrompt", "motionPrompt",
                            "backgroundTone", "musicMood", "characterIds", "referenceMode", "durationSec"]}},
        },
        "required": ["characters", "characterBible", "styleNotes", "musicPrompt", "musicCuePrompts", "palette", "scenes"],
    }

    response = _api(ai, lambda v: ai.generate_content(
        STORYBOARD_MODEL, prompt_after,
        {"systemInstruction": _ask_beats(system_instruction, beats), "responseMimeType": "application/json",
         "responseSchema": schema},
        v, "storyboard"), "storyboard")
    raw = response_text(response).strip()
    if not raw:
        raise GeminiError("Story director returned an empty response.")
    parsed = json.loads(raw)

    parsed_characters = []
    if isinstance(parsed.get("characters"), list):
        for idx, c in enumerate(x for x in parsed["characters"] if isinstance(x, dict)):
            raw_id = kebab(c.get("id") or c.get("name") or f"character-{idx + 1}")
            parsed_characters.append({
                "id": raw_id or f"character-{idx + 1}",
                "name": str(c.get("name") or f"Character {idx + 1}").strip(),
                "role": str(c.get("role") or "Story character").strip(),
                "description": str(c.get("description") or "").strip(),
            })
    valid_ids = {c["id"] for c in parsed_characters}

    raw_scenes = []
    for scene in parsed.get("scenes") or []:
        ids = scene.get("characterIds")
        clean = list(dict.fromkeys(k for k in (kebab(x) for x in ids) if k in valid_ids)) if isinstance(ids, list) else []
        dur = _js_number(scene.get("durationSec"))  # Number(scene.durationSec) || 7
        raw_scenes.append({**scene, "characterIds": clean, "referenceMode": "full" if clean else "style-only",
                           "durationSec": max(3, min(15, dur if dur == dur and dur else 7))})

    # Automatically enforce the 15s single-shot ceiling right in Stage 1
    normalized = []
    for scene in raw_scenes:
        est = estimate_speech_seconds_server(scene.get("narrationText") or "", language)
        if est > 13.8:
            try:
                parts = max(2, min(5, math.ceil(est / 9.5)))
                split = split_story_beat(ai, story_title=title, language=language,
                                         character_bible=str(parsed.get("characterBible") or ""),
                                         characters=parsed_characters, target_parts=parts, scene={
                        "title": scene.get("title"), "narrationText": scene.get("narrationText"),
                        "translationText": scene.get("translationText") or "",
                        "visualPrompt": scene.get("visualPrompt"), "motionPrompt": scene.get("motionPrompt"),
                        "backgroundTone": scene.get("backgroundTone") if scene.get("backgroundTone") in (
                            "moonlit-indigo", "warm-dusk") else "daylight-paper",
                        "musicMood": scene.get("musicMood") if scene.get("musicMood") in (
                            "somber-tense", "joyful-finale") else "heroic-warm",
                        "characterIds": scene.get("characterIds")})
                if isinstance(split.get("beats"), list) and split["beats"]:
                    normalized.extend(split["beats"])
                    continue
            except StopRun:
                raise
            except Exception:
                pass  # keep the original scene if splitting fails
        normalized.append({**scene, "durationSec": max(3, min(15, math.ceil(est + 0.8)))})

    return {"characterBible": str(parsed.get("characterBible") or ""), "styleNotes": str(parsed.get("styleNotes") or ""),
            "musicPrompt": str(parsed.get("musicPrompt") or ""), "musicCuePrompts": parsed.get("musicCuePrompts"),
            "palette": parsed["palette"] if isinstance(parsed.get("palette"), list) else [],
            "characters": parsed_characters, "scenes": normalized, "groundingNotes": verified_facts,
            "groundingSources": grounding_sources, "promptBeforeGrounding": prompt_before,
            "promptAfterGrounding": prompt_after}


def _generate_storyboard_b6556b2(ai: Client, title: str, native_title: str, language: str, source_text: str,
                                 use_search_grounding: bool = False, beats: int | None = None) -> dict:
    """generateStoryboard as it was at b6556b2 (Nov 30): "as many beats as needed", 6–11 s narration, schema
    descriptions, no locked cast, the model's own durationSec, longer beats split in parts of ~10 s, and the raw
    response spread into the result. The search-grounding call is the same as 32bc637's."""
    verified_facts = ""
    grounding_sources: list[dict] = []
    if use_search_grounding:
        verified_facts, grounding_sources = _ground_story(ai, title, native_title, source_text)

    lang_name = "Simplified Mandarin Chinese" if language == "zh" else "English"
    other_lang = "English" if language == "zh" else "Simplified Chinese"
    system_instruction = f"""You are a master children's picture-book director adapting stories into animated 2D paper-collage films in the exact artistic spirit of Eric Carle's "The Very Hungry Caterpillar" (Illuminated Films adaptation).
Break the provided story into as many poetic, visually distinct beats as needed so that EVERY single beat fits comfortably inside one continuous 6–11 second animated shot (strictly under the 15s single-shot limit).
- CRITICAL SHOT-PACING RULE: Each beat becomes one animated shot. Keep each scene's narrationText crisp and lyrical so it reads aloud in 6–11 seconds (roughly 12–24 English words or 18–36 Chinese characters per beat — NEVER long multi-sentence paragraphs). Place scene cuts right at major story reveals, transformations, or location shifts so visual cuts sync naturally with the narration. Always give the final beat a warm, resonant picture-book closing cadence rather than ending abruptly mid-action.
- CRITICAL CHARACTER CAST & IDENTITY LOCK: Extract EVERY distinct recurring character OR distinct transformation form into the structured "characters" array as its own entry with a short kebab-case id (for example, create separate entries for distinct cast members as well as separate entries for pre-transformation and post-transformation forms). In each character's "description" (and combined in characterBible), explicitly lock IMMUTABLE visual anchors relevant to that subject: exact species/anatomy and build, apparent age, facial features, hair/headwear or surface markings/patterns, exact color palette, attire/garment cut, and recurring signature props. Across EVERY scene's visualPrompt where a character appears (regardless of lighting, weather, or camera angle), explicitly repeat their defining visual anchors so their silhouette, markings, colors, and attire never drift between scenes.
- CRITICAL PER-SCENE CHARACTER TAGGING ("characterIds"): On EVERY scene, set "characterIds" to the EXACT list of IDs from the "characters" array that visibly appear in that scene's visualPrompt. Use [] (empty array) for pure landscape, environment, or object-only scenes where none of the cast characters visibly appear. NEVER tag a post-transformation form in a pre-transformation scene or vice versa!
- CRITICAL BACKDROP & LIGHTING CONTINUITY: Consecutive beats happening in the same sequence or time of day MUST share the same backgroundTone and cohesive sky/palette lighting. Never abruptly cut from a saturated painted dusk or night backdrop to a stark blank white studio backdrop on consecutive beats unless the story genuinely shifts time or setting.
- CRITICAL KEYFRAME-TO-MOTION START-STATE LOCK: Each scene's visualPrompt becomes Frame 0—the exact opening still illustration that AI animation begins from. Therefore, visualPrompt MUST strictly depict the exact START pose and world state of motionPrompt—NEVER the Middle or End outcome! For example, if motionPrompt describes a subject starting in one pose/location, performing an action in the middle, and ending in a new state or transformation, visualPrompt MUST depict the exact opening pose and un-transformed starting state.
- CRITICAL EXPRESSIVE MOTION CHOREOGRAPHY: Write each scene's motionPrompt in vivid, concrete ENGLISH describing a real Start -> Middle -> End articulated 2D physical action (expressive body posture, jointed limb or appendage movement, head turns, facial expressions, and moving environmental paper layers appropriate to the scene) matching what narrationText describes. NEVER write vague passive descriptions like "gentle cutout motion" or "camera slowly pans".
- CRITICAL EMOTIONAL ACT SCORING: Assign every scene a musicMood matching its dramatic emotion:
  * "heroic-warm" — curious openings, wonder, lively journey, determined action
  * "somber-tense" — danger, hardship, exhaustion, sorrow, quiet sacrifice, suspense
  * "joyful-finale" — blooming transformation, peaceful reunion, radiant resolution
  Also craft musicCuePrompts with 3 cohesive instrumental Lyria prompts sharing the same core storybook acoustic ensemble suited to the story's cultural setting and tone, tailored to each mood so the score shifts emotionally with the story.
- Keep narrationText warm, rhythmic, and read-aloud friendly in the story's native language ({lang_name})—this single script is used for both voiceover narration and native on-screen captions.
- Provide translationText as the natural {other_lang} translation of narrationText for bilingual subtitles.
- Write visualPrompt in vivid, concrete ENGLISH describing full-bleed edge-to-edge 16:9 cut-paper shapes, hand-painted acrylic tissue-paper textures, scissor-cut edges, and composition (never mention picture-frame borders or margins).
- Keep styleNotes focused ONLY on paper textures, backdrops, lighting, and landscape motifs (do not repeat character anatomy in styleNotes).
- If a Verified Canonical Fact Sheet is provided below, strictly honor its exact physical descriptions (species, anatomy, silhouette, color markings, attire, key props) across narrationText, translationText, characters, characterBible, palette, and every visualPrompt—correcting any contradictions in the draft.
- Set referenceMode to "full" whenever characterIds is non-empty, and "style-only" whenever characterIds is empty ([]).
- Suggest 5 cohesive painted tissue-paper color swatches and a gentle 30-second acoustic storybook chamber music prompt (instrumental only, no vocals)."""

    # [...].join('\n'), no filter: the empty line stays
    prompt_before = "\n".join([f"Story Title: {title} ({native_title})",
                               f"Native Language: {'Chinese (Mandarin)' if language == 'zh' else 'English'}",
                               "", "Source Story:", source_text])
    prompt_after = ("\n".join([prompt_before, "", "Verified Canonical Fact Sheet (from Google Search):", verified_facts])
                    if verified_facts else prompt_before)

    S, A, O, I = "STRING", "ARRAY", "OBJECT", "INTEGER"
    schema = {
        "type": O,
        "properties": {
            "characters": {
                "type": A,
                "description": "List of distinct recurring characters or distinct transformation forms so each receives "
                               "its own dedicated cut-paper reference sheet.",
                "items": {"type": O, "properties": {
                    "id": {"type": S, "description": 'Short lowercase kebab-case identifier (e.g., "protagonist", '
                                                     '"companion", "transformed-form").'},
                    "name": {"type": S, "description": "Concise display name for this character or form."},
                    "role": {"type": S, "description": 'Brief story role (e.g., "Main protagonist", "Supporting '
                                                       'character", "Transformed form").'},
                    "description": {"type": S, "description": "Detailed immutable cut-paper construction guide for THIS "
                                    "character alone (exact species/anatomy, proportions, apparent age, facial features, "
                                    "color markings, hair/surface features, attire, and signature props)."},
                }, "required": ["id", "name", "role", "description"]},
            },
            "characterBible": {"type": S, "description": "Combined Eric Carle cut-paper character construction guide "
                                                         "summarizing all recurring characters."},
            "styleNotes": {"type": S, "description": "Concise art-direction notes for paper backdrops, lighting, and "
                                                     "signature visual motifs."},
            "musicPrompt": {"type": S, "description": "Instrumental 30-second gentle acoustic storybook chamber music "
                                                      "prompt for Lyria (no vocals)."},
            "musicCuePrompts": {
                "type": O,
                "description": "Three cohesive instrumental Lyria prompts sharing the same core storybook acoustic "
                               "ensemble for warm/adventurous beats, somber/tense beats, and joyful/uplifting finale beats.",
                "properties": {"heroicWarm": {"type": S}, "somberTense": {"type": S}, "joyfulFinale": {"type": S}},
                "required": ["heroicWarm", "somberTense", "joyfulFinale"],
            },
            "palette": {"type": A, "items": {"type": O, "properties": {
                "name": {"type": S}, "hex": {"type": S}, "usage": {"type": S}}, "required": ["name", "hex", "usage"]}},
            "scenes": {"type": A, "items": {"type": O, "properties": {
                "title": {"type": S},
                "narrationText": {"type": S},
                "translationText": {"type": S, "description": (
                    "Natural English translation of narrationText for bilingual subtitles." if language == "zh" else
                    "Natural Simplified Chinese translation of narrationText for bilingual subtitles.")},
                "visualPrompt": {"type": S},
                "motionPrompt": {"type": S},
                "backgroundTone": {"type": S, "description": "One of: daylight-paper, moonlit-indigo, warm-dusk"},
                "musicMood": {"type": S, "description": "One of: heroic-warm, somber-tense, joyful-finale"},
                "characterIds": {"type": A, "description": "Exact list of ids from the top-level \"characters\" array "
                                 "that visibly appear in this scene’s visualPrompt. Use [] for scenery/object-only beats.",
                                 "items": {"type": S}},
                "referenceMode": {"type": S, "description": 'Use "full" when characterIds is non-empty, or "style-only" '
                                                            'when characterIds is empty ([]).'},
                "durationSec": {"type": I},
            }, "required": ["title", "narrationText", "translationText", "visualPrompt", "motionPrompt",
                            "backgroundTone", "musicMood", "characterIds", "referenceMode", "durationSec"]}},
        },
        "required": ["characters", "characterBible", "styleNotes", "musicPrompt", "musicCuePrompts", "palette", "scenes"],
    }

    response = _api(ai, lambda v: ai.generate_content(
        STORYBOARD_MODEL, prompt_after,
        {"systemInstruction": _ask_beats(system_instruction, beats), "responseMimeType": "application/json",
         "responseSchema": schema},
        v, "storyboard"), "storyboard")
    raw = response_text(response).strip()
    if not raw:
        raise GeminiError("Story director returned an empty response.")
    parsed = json.loads(raw)

    parsed_characters = []
    if isinstance(parsed.get("characters"), list):
        for idx, c in enumerate(x for x in parsed["characters"] if isinstance(x, dict)):
            raw_id = kebab(c.get("id") or c.get("name") or f"character-{idx + 1}")
            parsed_characters.append({
                "id": raw_id or f"character-{idx + 1}",
                "name": str(c.get("name") or f"Character {idx + 1}").strip(),
                "role": str(c.get("role") or "Story character").strip(),
                "description": str(c.get("description") or "").strip(),
            })
    valid_ids = {c["id"] for c in parsed_characters}

    raw_scenes = []  # the model's durationSec is kept as it is
    for scene in parsed.get("scenes") if isinstance(parsed.get("scenes"), list) else []:
        ids = scene.get("characterIds")
        clean = list(dict.fromkeys(k for k in (kebab(x) for x in ids) if k in valid_ids)) if isinstance(ids, list) else []
        raw_scenes.append({**scene, "characterIds": clean, "referenceMode": "full" if clean else "style-only"})

    normalized = []
    for scene in raw_scenes:
        est = estimate_speech_seconds_server(scene.get("narrationText") or "", language)
        if est > 13.8:
            try:
                parts = max(2, min(5, math.ceil(est / 10)))
                split = split_story_beat(ai, story_title=title, language=language,
                                         character_bible=str(parsed.get("characterBible") or ""),
                                         characters=parsed_characters, target_parts=parts, scene={
                        "title": scene.get("title"), "narrationText": scene.get("narrationText"),
                        "translationText": scene.get("translationText") or "",
                        "visualPrompt": scene.get("visualPrompt"), "motionPrompt": scene.get("motionPrompt"),
                        "backgroundTone": scene.get("backgroundTone") if scene.get("backgroundTone") in (
                            "moonlit-indigo", "warm-dusk") else "daylight-paper",
                        "musicMood": scene.get("musicMood") if scene.get("musicMood") in (
                            "somber-tense", "joyful-finale") else "heroic-warm",
                        "characterIds": scene.get("characterIds")})
                normalized.extend(split["beats"])  # push(...split.beats): no check that it is not empty
                continue
            except StopRun:
                raise
            except Exception:
                pass  # keep the original scene if splitting fails
        normalized.append(scene)

    return {**parsed, "characters": parsed_characters, "scenes": normalized, "groundingNotes": verified_facts,
            "groundingSources": grounding_sources, "promptBeforeGrounding": prompt_before,
            "promptAfterGrounding": prompt_after}


def extract_story_cast(ai: Client, story_title: str, character_bible: str, scenes: list[dict]) -> dict:
    summary = "\n\n".join(
        f'Scene {i + 1} (sceneId="{s["id"]}"): {s["title"]}\n  Narration: {s["narrationText"]}\n  Visual Prompt: '
        f'{s["visualPrompt"]}' for i, s in enumerate(scenes))
    S, A, O = "STRING", "ARRAY", "OBJECT"
    response = _api(ai, lambda v: ai.generate_content(STORYBOARD_MODEL, f"""Analyze this picture-book storyboard for "{story_title}" and extract its structured Cast List + exact per-scene character tagging so every recurring character or distinct transformation form receives its own dedicated Eric Carle cut-paper reference sheet.

Existing Character Bible:
{character_bible or '(none)'}

Storyboard Scenes:
{summary}

Rules:
- Create a separate character entry for EVERY distinct recurring character OR distinct transformation form (e.g., separate entries for different cast members, as well as separate entries for pre-transformation and post-transformation forms).
- Give each character a concise kebab-case id, clear display name, brief role, and an immutable cut-paper construction description locking all defining visual anchors (species/anatomy, proportions, apparent age, facial features, hair/surface markings, exact colors, attire, and recurring props).
- For EVERY scene in the input, output its exact sceneId and the exact array of characterIds that visibly appear in that scene's visualPrompt (or [] if no cast character visibly appears).""", {
        "responseMimeType": "application/json",
        "responseSchema": {"type": O, "properties": {
            "characters": {"type": A, "items": {"type": O, "properties": {
                "id": {"type": S}, "name": {"type": S}, "role": {"type": S}, "description": {"type": S}},
                "required": ["id", "name", "role", "description"]}},
            "sceneTags": {"type": A, "items": {"type": O, "properties": {
                "sceneId": {"type": S}, "characterIds": {"type": A, "items": {"type": S}}},
                "required": ["sceneId", "characterIds"]}},
        }, "required": ["characters", "sceneTags"]}}, v, "extract cast"), "cast")
    raw = response_text(response).strip()
    if not raw:
        raise GeminiError("Could not extract cast list from storyboard.")
    parsed = json.loads(raw)
    characters = []
    for idx, c in enumerate(parsed.get("characters") or []):
        cid = kebab(c.get("id") or c.get("name") or f"character-{idx + 1}")
        characters.append({"id": cid or f"character-{idx + 1}", "name": str(c.get("name") or f"Character {idx + 1}").strip(),
                           "role": str(c.get("role") or "Story character").strip(),
                           "description": str(c.get("description") or "").strip()})
    valid = {c["id"] for c in characters}
    tags = {}
    for tag in parsed.get("sceneTags") or []:
        if not tag or not tag.get("sceneId"):
            continue
        ids = tag.get("characterIds")
        tags[tag["sceneId"]] = (list(dict.fromkeys(k for k in (kebab(x) for x in ids) if k in valid))
                                if isinstance(ids, list) else [])
    return {"characters": characters, "sceneTags": tags}


# --------------------------------------------------------------------------- Stage 2: reference sheets


# Image models a run may draw its sheets and keyframes with instead of Paperwing's (the manifest's "image_model", a
# deviation, off unless set): the same request, sent to another model. Absent, _image_model is Paperwing's choice.
IMAGE_MODELS = ("gemini-nano-banana-3",)


def _image_model(image_quality: str, image_model: str | None = None) -> str:
    if image_model:
        return image_model
    return "gemini-nano-banana-2.1" if image_quality == "high" else "gemini-3.1-flash-lite-image"


def _image_config(model: str) -> dict:
    cfg = {"aspectRatio": "16:9"}
    if model in ("gemini-nano-banana-2.1", "gemini-nano-banana-3"):  # 3 draws 1K by default too: sent as for 2.1
        cfg["imageSize"] = "1K"
    return {"imageConfig": cfg}


def _first_image(response: dict) -> str | None:
    for p in inline_parts(response):
        mime = p.get("mimeType") or "image/png"
        return f"data:{mime};base64,{p['data']}"
    return None


def generate_style_sheet(ai: Client, title: str, style_profile: dict, image_quality: str,
                         character: dict | None = None, style_anchor_image: str | None = None,
                         image_model: str | None = None) -> dict:
    model = _image_model(image_quality, image_model)
    dedicated = bool(character and character.get("description", "").strip())
    style_block = compile_carle_style_block(style_profile, include_character_bible=not dedicated)
    anchor = resolve_image_to_inline_data(style_anchor_image) if dedicated and style_anchor_image else None

    if dedicated:
        lines = [
            ("PAPER CRAFT STYLE ANCHOR ONLY: The attached reference plate is from another cast member in the SAME picture "
             "book. Match ONLY its exact hand-painted acrylic tissue-paper texture, brushstroke weight, scissor-cut edge "
             "craft, and archival cream paper tone. Do NOT copy the attached character’s species, face, clothing, or "
             "silhouette—illustrate ONLY the new character described below.") if anchor else "",
            f'Create a horizontal 16:9 picture-book character design & visual development reference sheet strictly for ONE '
            f'character — "{character["name"]}" ({character["role"]}) from "{title}" — laid out cleanly on matte archival '
            f'cream-white illustration paper.',
            f"CHARACTER SPECIFICATION (STRICTLY ILLUSTRATE ONLY THIS CHARACTER): {character['description']}",
            "On the left: a clear front-facing head-and-shoulders portrait of this exact character locking their exact "
            "head shape, facial features, apparent age, hair or surface markings, and exact color palette.",
            "In the center: a full-body standing pose of this exact character with their exact proportions, silhouette, "
            "attire or body markings, and signature props crafted as hand-painted acrylic tissue-paper cutouts.",
            "Along the right edge: five hand-painted rectangular acrylic tissue-paper texture swatches showing visible "
            "bristle strokes, sponge mottling, and comb-scraped paper grain matching the story palette.",
            "STRICT RULE: Show ONLY this single character (NEVER include any other characters, secondary figures, or "
            "alternate transformation forms from the story). No text labels, no letters, no numbers, no borders, no frames.",
            "",
            style_block,
        ]
        prompt = "\n".join(line for line in lines if line == "" or line.strip())
    else:
        prompt = f"""Create a horizontal 16:9 picture-book character design & visual development reference sheet for "{title}" laid out cleanly on matte archival cream-white illustration paper.
On the left: a clear front-facing head-and-shoulders portrait of the main protagonist locking exact head shape, facial features, apparent age, hair or surface markings, and exact color palette.
In the center: a full-body standing pose of the main protagonist with their exact proportions, silhouette, attire or body markings, and signature props crafted as hand-painted acrylic tissue-paper cutouts.
Along the right edge: five hand-painted rectangular acrylic tissue-paper texture swatches showing visible bristle strokes, sponge mottling, and comb-scraped paper grain matching the palette.
No text labels, no letters, no numbers, no borders, no frames.

{style_block}"""

    parts = []
    if anchor:
        parts.append({"inlineData": {"data": anchor["data"], "mimeType": anchor["mimeType"]}})
    parts.append({"text": prompt})
    response = _api(ai, lambda v: ai.generate_content(model, {"parts": parts}, _image_config(model), v,
                                                      f"style sheet: {character['id'] if dedicated else 'master'}"), "sheet")
    url = _first_image(response)
    if url:
        return {"imageDataUrl": url, "modelUsed": model, "prompt": prompt}
    raise GeminiError("No image was returned when generating the collage reference sheet.")


# --------------------------------------------------------------------------- Stage 3: keyframes


def decide_reference_mode(ai: Client, visual_prompt: str, character_bible: str, ref_data: dict | None) -> str:
    try:
        parts = []
        if ref_data:
            parts.append({"inlineData": {"data": ref_data["data"], "mimeType": ref_data["mimeType"]}})
        parts.append({"text": f"""You are deciding whether a storybook scene illustration should attach the character reference sheet and character bible, or use paper-texture-only mode to prevent unwanted character leakage.

{'Attached image: The project Character Reference Sheet.' if ref_data else 'No reference sheet image is attached.'}
Character Bible: {character_bible or '(none)'}

Current Scene Visual Prompt:
{visual_prompt}

Decision rules:
- Set useCharacterReference to TRUE ONLY if the specific character(s) / form visibly depicted on the reference sheet (and described in the Character Bible) explicitly appear as subjects in the Current Scene Visual Prompt.
- Set useCharacterReference to FALSE if the Current Scene Visual Prompt depicts:
  1. Only landscapes, weather, environments, buildings, or objects;
  2. A pre-transformation form different from the character form shown on the reference sheet;
  3. A post-transformation form different from the character form shown on the reference sheet;
  4. Different characters not depicted on the reference sheet."""})
        response = _api(ai, lambda v: ai.generate_content("gemini-3.1-flash-lite", {"parts": parts}, {
            "thinkingConfig": {"thinkingLevel": "MINIMAL"}, "responseMimeType": "application/json",
            "responseSchema": {"type": "OBJECT", "properties": {"useCharacterReference": {
                "type": "BOOLEAN", "description": "True ONLY if the exact character form shown on the reference sheet "
                                                 "explicitly appears in the scene visual prompt."}},
                "required": ["useCharacterReference"]}}, v, "reference mode"), "refmode")
        parsed = json.loads((response_text(response) or "{}").strip())
        return "full" if parsed.get("useCharacterReference") is True else "style-only"
    except StopRun:
        raise
    except Exception:
        return "full"


BACKDROP_CUES = {
    "moonlit-indigo": "Edge-to-edge full-bleed deep hand-painted midnight indigo and Prussian blue mottled tissue-paper sky "
                      "extending completely to all four frame borders (NEVER paint a white or cream picture-frame border "
                      "or margin around the dark sky).",
    "warm-dusk": "Edge-to-edge full-bleed warm translucent bands of amber, apricot, and rose painted tissue paper extending "
                 "completely to all four frame borders (NEVER draw a picture-frame margin or blank cutout box).",
    "daylight-paper": "Edge-to-edge full-bleed bright matte archival cream-white paper background extending evenly across "
                      "100% of the 16:9 canvas with zero borders, frames, or rectangular cutout voids.",
}


def generate_scene_keyframe(ai: Client, story_title: str, scene_title: str, visual_prompt: str, background_tone: str,
                            style_profile: dict, image_quality: str, use_cast_mode: bool = False,
                            character_references: list[dict] | None = None, reference_sheet_image: str | None = None,
                            previous_keyframe_image: str | None = None, reference_mode: str = "auto",
                            paperwing: str = PAPERWING, image_model: str | None = None) -> dict:
    model = _image_model(image_quality, image_model)
    backdrop_cue = BACKDROP_CUES.get(background_tone, BACKDROP_CUES["daylight-paper"])
    parts: list[dict] = []
    resolved = "full"

    if use_cast_mode:
        tagged = character_references or []
        has_cast = len(tagged) > 0
        resolved = "full" if has_cast else "style-only"
        sheet_lines, counter = [], 0
        for ref in tagged:
            if ref.get("image"):
                data = resolve_image_to_inline_data(ref["image"])
                if data:
                    counter += 1
                    parts.append({"inlineData": {"data": data["data"], "mimeType": data["mimeType"]}})
                    sheet_lines.append(f'Attached Image {counter} is the dedicated Stage 2 Character Reference Sheet for '
                                       f'"{ref["name"]}".')
        prev = resolve_image_to_inline_data(previous_keyframe_image) if previous_keyframe_image else None
        prev_index = None
        if prev:
            counter += 1
            prev_index = counter
            parts.append({"inlineData": {"data": prev["data"], "mimeType": prev["mimeType"]}})
        style_block = compile_carle_style_block(style_profile, include_character_bible=False)
        cast_lock = ("\n".join(["ACTIVE SCENE CAST SPECIFICATIONS (STRICTLY LOCK THESE CHARACTERS ONLY):"]
                               + [f"- {c['name']}: {c['description']}" for c in tagged]) if has_cast else "")
        if has_cast:
            ref_instr = " ".join(x for x in [
                (f"STRICT PER-CHARACTER IDENTITY LOCK: {' '.join(sheet_lines)} Every tagged subject MUST match their "
                 "dedicated reference sheet exactly: preserve their exact species/anatomy, proportions, apparent age, "
                 f"{'facial structure' if paperwing == NOV30 else 'facial features'}, surface markings/colors, hair or "
                 "headwear, attire, and signature props without "
                 "drifting or inventing unmentioned features.") if sheet_lines else
                ("STRICT PER-CHARACTER IDENTITY LOCK: Follow the exact Active Scene Cast Specifications below for every "
                 "tagged subject’s anatomy, proportions, apparent age, facial features, markings/colors, attire, and props."),
                (f"Attached Image {prev_index} is an earlier scene frame from this exact same film featuring overlapping "
                 "cast/craft. Match its painted tissue-paper brushwork, color harmony, and character likeness while "
                 "staging the NEW camera composition and action described below.") if prev_index is not None else "",
            ] if x)
        elif prev_index is not None:
            ref_instr = (f"SCENERY-ONLY PAPER CRAFT CONTINUITY: Attached Image {prev_index} is a reference frame for painted "
                         "tissue-paper texture and color craft ONLY. This scene has NO cast characters — do NOT copy or "
                         "insert any characters or creatures from the attached frame.")
        else:
            ref_instr = ""
        casting = (f"STRICT SUBJECT CASTING RULE: Illustrate ONLY the tagged cast character(s) "
                   f"({', '.join(c['name'] for c in tagged)}) and environment described in \"Scene composition\" below. "
                   "NEVER introduce any untagged characters, creatures, or alternate transformation forms from other scenes."
                   if has_cast else
                   "STRICT SUBJECT CASTING RULE (SCENERY ONLY): Illustrate ONLY the landscape, weather, objects, or natural "
                   "setting explicitly described in \"Scene composition\" below. Do NOT introduce any characters or creatures.")
        header = (f'Illustrate a full-bleed edge-to-edge 16:9 storybook scene from "{story_title}" — "{scene_title}" '
                  f"filling 100% of the canvas with no borders or margins." if has_cast else
                  f'Illustrate a full-bleed edge-to-edge 16:9 storybook scenery plate titled "{scene_title}" filling 100% '
                  f"of the canvas with no borders or margins.")
        lines = [ref_instr, casting, cast_lock, header, f"Scene composition: {visual_prompt}",
                 f"Backdrop guidance: {backdrop_cue}", "", style_block]
    else:
        requested = reference_mode if reference_mode in ("full", "style-only") else "auto"
        candidate = (resolve_image_to_inline_data(reference_sheet_image)
                     if requested != "style-only" and reference_sheet_image else None)
        resolved = (decide_reference_mode(ai, visual_prompt, (style_profile or {}).get("characterBible") or "", candidate)
                    if requested == "auto" else requested)
        style_only = resolved == "style-only"
        prev = resolve_image_to_inline_data(previous_keyframe_image) if previous_keyframe_image else None
        style_block = compile_carle_style_block(style_profile, include_character_bible=not style_only)
        ref = None if style_only else candidate
        if ref:
            parts.append({"inlineData": {"data": ref["data"], "mimeType": ref["mimeType"]}})
        if prev:
            parts.append({"inlineData": {"data": prev["data"], "mimeType": prev["mimeType"]}})
        if ref and prev:
            ref_instr = ("STRICT CHARACTER IDENTITY & CONTINUITY LOCK: Attached Image 1 is the Master Character Reference "
                         "Sheet and Attached Image 2 is an earlier scene frame from this exact same film. Every recurring "
                         "subject MUST remain identical across both images: preserve their exact species/anatomy, "
                         "proportions, apparent age, facial structure, surface markings/colors, hair or headwear, attire, "
                         "and signature props without drifting or inventing unmentioned features. Maintain visual palette "
                         "and tissue-paper craft continuity with Image 2 while staging the NEW camera composition and "
                         "action described below.")
        elif ref:
            ref_instr = ("STRICT CHARACTER IDENTITY LOCK: Use the attached Master Character Reference Sheet to preserve "
                         "the exact anatomy, proportions, apparent age, facial features, surface markings/colors, attire, "
                         "props, and painted tissue-paper texture for every subject explicitly named in \"Scene "
                         "composition\" below.")
        elif prev:
            ref_instr = ("STRICT VISUAL & CHARACTER CONTINUITY LOCK: Attached is an earlier scene frame from this exact "
                         "same film. Any recurring character appearing in BOTH the attached frame and \"Scene composition\" "
                         "below MUST remain identical—strictly preserve their exact anatomy, apparent age, facial features, "
                         "hair/markings, color palette, and attire while staging the NEW camera composition, lighting, and "
                         "action described below. Do NOT copy characters from the attached frame if they are NOT mentioned "
                         "in \"Scene composition\".")
        else:
            ref_instr = ""
        casting = ("STRICT SUBJECT CASTING RULE: Illustrate ONLY the characters, figures, and objects explicitly described "
                   "in \"Scene composition\" below. Do NOT introduce any unmentioned characters or creatures."
                   if style_only else
                   "STRICT SUBJECT CASTING RULE: Illustrate ONLY the characters, creatures, and objects explicitly "
                   "mentioned in \"Scene composition\" below. NEVER copy or insert unmentioned extra figures from the "
                   "reference images.")
        header = (f'Illustrate a full-bleed edge-to-edge 16:9 storybook scene titled "{scene_title}" filling 100% of the '
                  f"canvas with no borders or margins." if style_only else
                  f'Illustrate a full-bleed edge-to-edge 16:9 storybook scene from "{story_title}" — "{scene_title}" '
                  f"filling 100% of the canvas with no borders or margins.")
        lines = [ref_instr, casting, header, f"Scene composition: {visual_prompt}", f"Backdrop guidance: {backdrop_cue}",
                 "", style_block]

    prompt = "\n".join(line for line in lines if line == "" or line.strip())
    parts.append({"text": prompt})
    response = _api(ai, lambda v: ai.generate_content(model, {"parts": parts}, _image_config(model), v,
                                                      f"keyframe: {scene_title}"), "keyframe")
    url = _first_image(response)
    if url:
        return {"imageDataUrl": url, "modelUsed": model, "resolvedReferenceMode": resolved, "prompt": prompt}
    raise GeminiError("Image model did not return an illustration frame.")


# --------------------------------------------------------------------------- beat splitting


def estimate_speech_seconds_server(text: str, language: str) -> int:
    t = text.strip()
    if not t:
        return 5
    if language == "zh":
        return max(3, math.ceil(len(re.sub(r"\s+", "", t)) / 3.1 + 0.6))
    return max(3, math.ceil(len([w for w in re.split(r"\s+", t) if w]) / 2.15 + 0.6))


def split_story_beat(ai: Client, story_title: str, language: str, character_bible: str, scene: dict,
                     characters: list[dict] | None = None, target_parts=None) -> dict:
    try:
        tp = float(target_parts) if target_parts is not None else 0
    except (TypeError, ValueError):
        tp = 0
    parts_count = max(2, min(6, js_round(tp) if tp else 2))
    roster = "\n".join(f"- {c['id']} ({c['name']}): {c['description']}" for c in characters) if characters else ""
    lang = "Simplified Mandarin Chinese" if language == "zh" else "English"
    S, A, O, I = "STRING", "ARRAY", "OBJECT", "INTEGER"
    contents = f"""Split this single storybook scene from "{story_title}" into exactly {parts_count} consecutive cinematic picture-book beats so EVERY beat's narration reads cleanly in 6–11 seconds (roughly 18–34 Chinese characters or 12–22 English words, strictly under the 15s single-shot animation limit).

Original Beat Title: {scene['title']}
Original Narration ({lang}): {scene['narrationText']}
Original Translation: {scene.get('translationText') or '(none)'}
Original Visual Prompt: {scene['visualPrompt']}
Original Motion Prompt: {scene['motionPrompt']}
Original Backdrop Tone: {scene['backgroundTone']}
Original Music Mood: {scene.get('musicMood') or 'heroic-warm'}
Original Scene Cast IDs: {json.dumps(scene.get('characterIds') or [], separators=(',', ':'), ensure_ascii=False)}
Character Bible: {character_bible}
{f'Available Cast IDs:{chr(10)}{roster}' if roster else ''}

Rules:
- Split the narration cleanly into {parts_count} balanced segments at natural sentence, clause, or breath boundaries without dropping story meaning.
- Give each beat a complementary full-bleed edge-to-edge 16:9 camera framing/composition (no picture frames or borders) in Eric Carle hand-painted acrylic tissue-paper collage style so the cut between beats feels like turning a storybook page.
- CRITICAL KEYFRAME-TO-MOTION START-STATE LOCK: Every beat's visualPrompt MUST depict the exact START pose/state of its Start -> Middle -> End motionPrompt—NEVER the Middle or End outcome!
- Set characterIds on each split beat to the exact subset of available cast IDs who visibly appear in that beat's visualPrompt (or [] if none).
- Set referenceMode to "full" if characterIds is non-empty (or the primary character appears), otherwise "style-only".
- Set musicMood ("heroic-warm" | "somber-tense" | "joyful-finale") to fit each beat's exact emotional tone.
- Provide matching translationText, visualPrompt, motionPrompt, backgroundTone, musicMood, characterIds, referenceMode, and realistic durationSec (5–11) for all {parts_count} beats."""
    response = _api(ai, lambda v: ai.generate_content(STORYBOARD_MODEL, contents, {
        "responseMimeType": "application/json",
        "responseSchema": {"type": O, "properties": {"beats": {"type": A, "items": {"type": O, "properties": {
            "title": {"type": S}, "narrationText": {"type": S}, "translationText": {"type": S},
            "visualPrompt": {"type": S}, "motionPrompt": {"type": S},
            "backgroundTone": {"type": S, "description": "One of: daylight-paper, moonlit-indigo, warm-dusk"},
            "musicMood": {"type": S, "description": "One of: heroic-warm, somber-tense, joyful-finale"},
            "characterIds": {"type": A, "items": {"type": S}},
            "referenceMode": {"type": S, "description": "One of: full, style-only, auto"},
            "durationSec": {"type": I}},
            "required": ["title", "narrationText", "translationText", "visualPrompt", "motionPrompt", "backgroundTone",
                         "musicMood", "characterIds", "referenceMode", "durationSec"]}}},
            "required": ["beats"]}}, v, f"split beat: {scene['title']}"), "split")
    raw = response_text(response).strip()
    if not raw:
        raise GeminiError("Story director returned an empty split result.")
    parsed = json.loads(raw)
    if not isinstance(parsed.get("beats"), list) or len(parsed["beats"]) < 2:
        raise GeminiError("Could not split this beat into shot-sized scenes.")
    valid = {c["id"] for c in (characters or [])}
    beats = []
    for b in parsed["beats"][:parts_count]:
        if valid:
            src = b.get("characterIds") if isinstance(b.get("characterIds"), list) else (scene.get("characterIds") or [])
            b = {**b, "characterIds": list(dict.fromkeys(k for k in (kebab(x) for x in src) if k in valid))}
        beats.append(b)
    return {"beats": beats}


# --------------------------------------------------------------------------- Stage 4: Omni video


def normalize_omni_duration_sec(value) -> int:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return max(3, min(15, js_round(value)))
    if isinstance(value, str):
        digits = re.sub(r"[^0-9]", "", value)
        if digits:
            return max(3, min(15, int(digits)))
    return 6


# The clip request's "settle" option (a deviation; not Paperwing's text). Paperwing asks Omni to keep every subject
# moving for the whole clip, which runs ceil(voice + 0.9 s), often 10-13 s: once the motion prompt's action is done,
# Omni invents more, and it tends to turn the characters to face the viewer in their reference sheets' poses (a frontal
# bust, a second copy of a character). This asks for the action to finish early and the last pose to be held alive.
SETTLE_RULE = (
    "PACING (CRITICAL): Act out the choreography above at a natural, unhurried storybook pace so it reaches its final "
    "pose by about two thirds of the {dur} seconds, then hold that final pose alive until the clip ends with only gentle "
    "secondary motion (breathing, blinking, a small head tilt, drifting paper layers). Articulate jointed paper body "
    "parts, posture, gestures and facial expressions so the action visibly progresses from Start -> Middle -> End. "
    "Every subject appears exactly once and stays where the choreography puts it. STRICTLY FORBIDDEN: Do NOT merely "
    "pan, zoom, or slide a frozen still image! Do NOT add actions, poses, or characters the choreography does not ask "
    "for, do NOT turn a subject to face the viewer unless the choreography says so, do NOT loop, and do NOT cut to a "
    "different scene.")


# The clip request's "heroic" option (a deviation; not Paperwing's text): the owner found the clips' acting too small
# for myths (a giant drinking a river dry like a man sipping water), so this asks for the choreography to be played
# big. It goes after the articulation paragraph, which stays as it is.
HEROIC_RULE = (
    "HEROIC PERFORMANCE (CRITICAL): This is a myth told as a picture book, so play the choreography BIG. Give every "
    "action a clear wind-up, a full-body commitment (torso, shoulders, arms, head, hair and clothing all move) and a "
    "weighty follow-through; mighty characters move with the scale and power of their legend, and the world visibly "
    "answers each action (water surging, wind whipping, dust and paper scraps flying). STRICTLY FORBIDDEN: playing the "
    "beat's main action small, timid or ordinary, and any character standing frozen.")


def clip_prompt(motion_prompt: str, dur: int, visual_prompt: str | None = None, narration_text: str | None = None,
                translation_text: str | None = None, language: str = "en", active: list[dict] | None = None,
                sheets: list[str] | None = None, settle: bool = False, label=None, rest: str = "Image 2+",
                heroic: bool = False) -> str:
    """The text of Paperwing's Omni clip request for a clip of `dur` seconds. `active`: the tagged characters (at most
    four, as sent), `sheets`: the names of those whose reference sheet is attached, in order (Images 2, 3, ...).
    `label` (n -> how the n-th image is named, from 2) and `rest` (how the attached sheets are named together) are
    for another video model that names its reference images otherwise (fal.py); unset, Paperwing's "Image n".
    `heroic` (a deviation, off by default) adds HEROIC_RULE after the articulation paragraph."""
    label = label or (lambda n: f"Image {n}")
    narr = (narration_text or "").strip()
    trans = (translation_text or "").strip()
    context = (trans or narr) if language == "zh" else (narr or trans)
    context_line = (f'Story beat visual context (act out this physical moment purely through visual animation — NEVER '
                    f'generate spoken voiceover, narration, speech, or on-screen text/subtitles; the voiceover is recorded '
                    f'separately): "{context}"' if context else
                    "AUDIO & TEXT RULE: Generate purely visual animation with no spoken voiceover, dialogue, narration, "
                    "or on-screen text/subtitles (the voiceover is recorded separately).")
    active = active or []
    role_lines = [f'- {label(n)}: Character Model Reference Sheet for "{name}" (identity reference ONLY — '
                  f"match this subject's exact anatomy, proportions, colors, surface markings, facial features, "
                  f"attire, and cut-paper silhouette across every angle and pose)." for n, name in enumerate(sheets or [], 2)]
    roles = ("\n".join(["IMAGE ROLES (CRITICAL — DO NOT INTERPOLATE TO REFERENCE SHEETS):",
                        "- Image 1: The EXACT opening frame (Frame 0) of this continuous full-bleed 16:9 animated shot. "
                        "Stay inside Image 1’s painted scene, environment, and lighting for the entire clip."]
                       + role_lines +
                       [f"- NEVER cut to, fade into, interpolate toward, or morph the background into the blank cream "
                        f"paper layout or turnaround sheet of {rest}. Use {rest} strictly to keep each subject’s design "
                        f"100% faithful while moving inside Image 1’s world."]) if role_lines else "")
    if active:
        specs = "\n".join(["ACTIVE CHARACTER MODEL SPECIFICATIONS (LOCK EVERY DETAIL ACROSS THE ENTIRE CLIP):"] + [
            f"- {r['name']}: {(r.get('description') or '').strip() or 'Match exact visual design from Image 1 and its Character Model Sheet.'}"
            for r in active])
    elif visual_prompt:
        specs = f"Scene visual grounding (preserve exact character & prop design from Frame 0): {visual_prompt}"
    else:
        specs = ""
    return "\n".join(x for x in [
        f"Animate Image 1 (this exact hand-painted acrylic tissue-paper collage illustration) as ONE continuous, lively "
        f"{dur}-second animated 2D paper-cutout film shot in the handcrafted stop-motion spirit of classic 2D Eric Carle "
        f"cut-paper animation.",
        roles,
        specs,
        context_line,
        f"Primary physical action choreography: {motion_prompt}",
        SETTLE_RULE.format(dur=dur) if settle else
        f"DYNAMIC ARTICULATION REQUIREMENT (CRITICAL): Bring the cut-paper subjects and environment genuinely alive across "
        f"the full {dur} seconds! Articulate jointed paper body parts, posture, gestures, head turns, facial expressions, "
        f"and moving environmental paper layers appropriate to this scene so the action visibly progresses from Start -> "
        f"Middle -> End. STRICTLY FORBIDDEN: Do NOT merely pan, zoom, or slide a frozen still image! Do NOT freeze "
        f"subjects in place, do NOT snap back to the opening pose, do NOT loop, and do NOT cut to a different scene.",
        HEROIC_RULE if heroic else "",
        "STRICT IDENTITY & FORM CONSISTENCY ACROSS MOTION: Throughout every movement, pose change, angle shift, or "
        "direction reversal (including 180° turns), preserve 100% of each subject’s exact species, anatomy, proportions, "
        "apparent age, silhouette, facial features, color palette, surface markings, attire, and props from Image 1 and "
        "their Character Model Sheet. NEVER morph a character or creature into a different species, archetype, or altered "
        "appearance mid-shot, NEVER shift defining colors or markings during turns, NEVER switch to 3D CGI, and NEVER add "
        "text, captions, or watermarks.",
    ] if x)


def generate_scene_video(ai: Client, keyframe_image: str, motion_prompt: str, duration_sec, style_profile: dict,
                         visual_prompt: str | None = None, narration_text: str | None = None,
                         translation_text: str | None = None, language: str = "en",
                         character_references: list[dict] | None = None, settle: bool = False,
                         heroic: bool = False) -> dict:
    """Paperwing's Omni clip request. `settle` (a deviation, off by default: the manifest's "clips") replaces its
    "keep every subject moving for the full N seconds" paragraph with SETTLE_RULE: finish the action early and hold;
    `heroic` (likewise) adds HEROIC_RULE: play the action big."""
    kf = resolve_image_to_inline_data(keyframe_image)
    if not kf:
        raise GeminiError("A valid scene keyframe image is required before rendering AI video.")
    dur = normalize_omni_duration_sec(duration_sec)
    active = (character_references or [])[:4]
    inputs = [{"type": "image", "mime_type": kf["mimeType"], "data": kf["data"]}]
    sheets = []
    for ref in active:
        if not ref.get("image"):
            continue
        sheet = resolve_image_to_inline_data(ref["image"])
        if not sheet:
            continue
        inputs.append({"type": "image", "mime_type": sheet["mimeType"], "data": sheet["data"]})
        sheets.append(ref["name"])
    prompt = clip_prompt(motion_prompt, dur, visual_prompt, narration_text, translation_text, language, active, sheets,
                         settle, heroic=heroic)
    inputs.append({"type": "text", "text": prompt})
    body = {"model": "gemini-omni-1.2-flash", "input": inputs, "background": False, "store": False, "stream": False,
            "response_format": {"type": "video", "aspect_ratio": "16:9", "duration": f"{dur}s", "resolution": "720p"}}
    ai.ledger.check(dur * 5792 * 12.0 / 1e6, f"a {dur}s clip")
    interaction = ai.interactions_create(body, purpose=f"video ({dur}s)", timeout=300)
    part = output_video(interaction)
    if not part:
        raise GeminiError("Video generation completed without returning a video output.")
    if part.get("data"):
        mime = part.get("mime_type") or part.get("mimeType") or "video/mp4"
        url = f"data:{mime};base64,{part['data']}"
    elif part.get("uri"):
        raw, ctype = ai.fetch(part["uri"])
        mime = part.get("mime_type") or ctype or "video/mp4"
        url = f"data:{mime};base64,{b64(raw)}"
    else:
        raise GeminiError("Video output did not include data or a downloadable URI.")
    return {"videoDataUrl": url, "mimeType": mime, "interactionId": interaction.get("id"), "durationSec": dur,
            "prompt": prompt}


# --------------------------------------------------------------------------- narration

TTS_MODEL = "gemini-3.8-flash-tts"
SAFE_VOICES = ("Kore", "Zephyr", "Puck", "Charon", "Fenrir")


def apply_pronunciation_guide(text: str, guide: str | None) -> dict:
    spoken = text
    hints = []
    if guide and guide.strip():
        for entry in (s.strip() for s in re.split(r"[,，;；\n]+", guide)):
            if not entry:
                continue
            m = re.match(r"^(.+?)\s*(?:=|＝|->|→|⇒)\s*(.+)$", entry)
            if m:
                a, b = m.group(1).strip(), m.group(2).strip()
                if a and b:
                    spoken = b.join(spoken.split(a))
                continue
            hints.append(entry)
    return {"spokenText": spoken, "phoneticHint": "; ".join(hints)}


# b6556b2's storyteller (one steady storyteller timbre across the whole book so scenes never sound like vocal resets)
NOV30_STORYTELLER_ZH = ("One steady, warm, articulate standard Mandarin Chinese children’s picture-book storyteller with "
                        "consistent vocal timbre, natural unhurried pacing, and accurate standard tones (pay careful "
                        "attention to polyphones and literary characters)")
NOV30_STORYTELLER_EN = ("One steady, warm, articulate children’s picture-book storyteller in classic animated film style "
                        "with consistent vocal timbre and natural unhurried pacing")
NOV30_ONE_TAKE = ("Read the entire story continuously from start to finish as one unbroken, cohesive storybook performance "
                  "with natural breathing and sentence rhythm—do not insert artificial long pauses between sentences or "
                  "beats")


def build_storyteller_style_cue(language: str, mood: str | None = None, is_one_take: bool = False,
                                phonetic_hint: str = "", paperwing: str = PAPERWING) -> str:
    # ONE steady, unified warm bedtime storyteller timbre across the whole film (Illuminated Films pacing)
    base = ((NOV30_STORYTELLER_ZH if language == "zh" else NOV30_STORYTELLER_EN) if paperwing == NOV30 else
            "One steady, warm, articulate standard Mandarin Chinese children’s picture-book storyteller with consistent "
            "vocal timbre, a gently unhurried bedtime read-aloud cadence (relaxed, expressive, never rushed), subtle warmth "
            "on dialogue, and accurate standard tones (pay careful attention to polyphones and literary characters)"
            if language == "zh" else
            "One steady, warm, articulate children’s picture-book storyteller in classic Illuminated Films style with "
            "consistent vocal timbre, a gently unhurried bedtime read-aloud cadence (relaxed, expressive, never rushed), and "
            "subtle warmth on dialogue")
    if is_one_take and paperwing == NOV30:
        nuance = NOV30_ONE_TAKE
    elif is_one_take:
        nuance = ("Read this chapter continuously from start to finish as one unbroken, cohesive storybook performance "
                  "with natural breathing and expressive sentence rhythm—do not insert artificial dead-air gaps between "
                  "sentences")
    elif mood == "somber-tense":
        nuance = "with gently softer, tender emotional restraint while preserving the exact same baseline storyteller voice and pace"
    elif mood == "joyful-finale":
        nuance = "with a gently uplifted, warm closing cadence while preserving the exact same baseline storyteller voice and pace"
    else:
        nuance = "with warm, curious storytelling presence"
    parts = [f"{base}, {nuance}."]
    if phonetic_hint:
        parts.append(f"Pronunciation guidance (follow exact readings and tones): {phonetic_hint}.")
    return " ".join(parts)


def _tts(ai: Client, text: str, style: str, voice: str, purpose: str) -> str:
    response = _api(ai, lambda v: ai.generate_content(TTS_MODEL, [{"role": "user", "parts": [
        {"text": text, "speechMetadata": {"style": style}}]}], {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}, v, purpose), "tts")
    parts = inline_parts(response)
    if not parts:
        return ""
    data, mime = parts[0]["data"], (parts[0].get("mimeType") or "").lower()
    if data and not base64.b64decode(data[:8]).startswith(b"RIFF") and ("l16" in mime or "pcm" in mime):
        # Paperwing expects a RIFF WAV from unary TTS; should the API send bare PCM instead, wrap it in one.
        rate = re.search(r"rate=(\d+)", mime)
        data = b64(encode_pcm16_to_wav(_np_int16(base64.b64decode(data)), int(rate.group(1)) if rate else 24000))
    return data


def _np_int16(raw: bytes):
    import numpy as np
    return np.frombuffer(raw[:len(raw) // 2 * 2], dtype="<i2")


def generate_scene_narration(ai: Client, text: str, language: str, voice_name: str = "Kore", mood: str | None = None,
                             pronunciation_guide: str | None = None, paperwing: str = PAPERWING) -> dict:
    voice = voice_name if voice_name in SAFE_VOICES else "Kore"
    mood = mood if mood in ("somber-tense", "joyful-finale") else "heroic-warm"
    g = apply_pronunciation_guide(text, pronunciation_guide)
    style = build_storyteller_style_cue(language, mood, False, g["phoneticHint"], paperwing)
    audio = _tts(ai, g["spokenText"], style, voice, "narration (pickup)")
    if not audio:
        raise GeminiError("Text-to-speech model did not return audio data.")
    # Unary Gemini 3.8 TTS returns a complete RIFF WAV file (24kHz mono 16-bit)
    return {"audioDataUrl": f"data:audio/wav;base64,{audio}", "appliedSpokenText": g["spokenText"]}


# --------------------------------------------------------------------------- WAV DSP (One-Take session)


def parse_wav_pcm16(buf: bytes) -> dict:
    if len(buf) < 44 or buf[0:4] != b"RIFF" or buf[8:12] != b"WAVE":
        raise GeminiError("Invalid RIFF WAV buffer returned by TTS.")
    sample_rate, channels, bits = 24000, 1, 16
    data_off, data_size = -1, 0
    off = 12
    while off + 8 <= len(buf):
        cid = buf[off:off + 4]
        size = struct.unpack_from("<I", buf, off + 4)[0]
        body = off + 8
        if cid == b"fmt " and body + 16 <= len(buf):
            channels = struct.unpack_from("<H", buf, body + 2)[0]
            sample_rate = struct.unpack_from("<I", buf, body + 4)[0]
            bits = struct.unpack_from("<H", buf, body + 14)[0]
        elif cid == b"data":
            data_off = body
            data_size = min(size, len(buf) - body)
            break
        off = body + size + (size % 2)
    if data_off == -1 or data_size <= 0 or bits != 16:
        raise GeminiError("Unsupported WAV PCM structure returned by TTS.")
    import numpy as np
    n = data_size // 2
    samples = np.frombuffer(buf, dtype="<i2", count=n, offset=data_off).astype(np.int16)
    frames = n / max(1, channels)
    return {"sampleRate": sample_rate, "numChannels": channels, "samples": samples, "durationSec": frames / sample_rate}


def encode_pcm16_to_wav(samples, sample_rate: int, channels: int = 1) -> bytes:
    import numpy as np
    s = np.asarray(samples, dtype="<i2")
    size = s.size * 2
    hdr = b"RIFF" + struct.pack("<I", 36 + size) + b"WAVE" + b"fmt " + struct.pack(
        "<IHHIIHH", 16, 1, channels, sample_rate, sample_rate * channels * 2, channels * 2, 16) + b"data" + struct.pack("<I", size)
    return hdr + s.tobytes()


def detect_silence_valleys(pcm: dict) -> dict:
    import numpy as np
    frame_ms = 20
    step = max(1, js_round(pcm["sampleRate"] * frame_ms / 1000)) * pcm["numChannels"]
    x = pcm["samples"].astype(np.float64) / 32768
    rms = [math.sqrt(float(np.sum(x[i:i + step] ** 2)) / max(1, len(x[i:i + step]))) for i in range(0, len(x), step)]
    nonzero = sorted(v for v in rms if v > 0.004)
    median = nonzero[int(math.floor(len(nonzero) * 0.5))] if nonzero else 0.05
    thr = max(0.008, min(0.025, median * 0.14))
    valleys, run, min_frames = [], -1, 8

    def r3(v):
        return js_round(v * 1000) / 1000

    for f, v in enumerate(rms):
        if v <= thr:
            if run == -1:
                run = f
        elif run != -1:
            if f - run >= min_frames:
                a, b = run * frame_ms / 1000, f * frame_ms / 1000
                valleys.append({"startSec": r3(a), "endSec": r3(b), "midpointSec": r3((a + b) / 2), "durationSec": r3(b - a)})
            run = -1
    if run != -1 and len(rms) - run >= min_frames:
        a, b = run * frame_ms / 1000, pcm["durationSec"]
        valleys.append({"startSec": r3(a), "endSec": r3(b), "midpointSec": r3((a + b) / 2), "durationSec": r3(b - a)})
    return {"valleys": valleys, "speechRms": median}


def slice_pcm_with_fade(pcm: dict, start: float, end: float) -> dict:
    import numpy as np
    s0 = max(0.0, min(pcm["durationSec"], start))
    s1 = max(s0, min(pcm["durationSec"], end))
    a = math.floor(s0 * pcm["sampleRate"]) * pcm["numChannels"]
    b = min(len(pcm["samples"]), math.ceil(s1 * pcm["sampleRate"]) * pcm["numChannels"])
    sl = pcm["samples"][a:b].astype(np.float64)
    fade = min(math.floor(len(sl) / 4), js_round(pcm["sampleRate"] * 0.015) * pcm["numChannels"])
    out = sl.copy()
    for i in range(fade):
        g = 0.5 * (1 - math.cos(math.pi * i / max(1, fade)))
        out[i] = js_round(out[i] * g)
        tail = len(out) - 1 - i
        out[tail] = js_round(out[tail] * g)
    out16 = out.astype(np.int16)
    rms = math.sqrt(float(np.sum((out16.astype(np.float64) / 32768) ** 2)) / max(1, len(out16)))
    return {"samples": out16, "durationSec": len(out16) / max(1, pcm["numChannels"]) / pcm["sampleRate"], "rms": rms}


def align_chapter_audio_to_scenes(ai: Client, wav_b64: str, duration_sec: float, valleys: list[dict],
                                  scenes: list[dict]) -> list[dict]:
    transcript = "\n".join(f'{i + 1}. [sceneId="{s["id"]}"]: {s["text"]}' for i, s in enumerate(scenes))
    vlines = "\n".join(
        f"- {to_fixed(v['startSec'])}s to {to_fixed(v['endSec'])}s (mid {to_fixed(v['midpointSec'])}s, gap "
        f"{to_fixed(v['durationSec'])}s)" for v in valleys if v["startSec"] > 0.15 and v["endSec"] < duration_sec - 0.15)
    text = f"""Listen carefully to this continuous {to_fixed(duration_sec)}-second storybook narration WAV and determine the exact spoken startSec and endSec (in seconds, to 2 decimal places) for each numbered scene below.

Numbered Scene Scripts (in exact spoken order):
{transcript}

Detected quiet silence valleys in the waveform (use these to anchor inter-scene pauses precisely):
{vlines or '(none detected)'}

Rules:
- Output one entry per sceneId in the exact same order.
- startSec should be right as that scene's first word begins (never clipping the initial consonant).
- endSec should be right after that scene's final syllable completes (before the next scene starts).
- Timestamps must be strictly monotonic and within [0, {to_fixed(duration_sec)}]."""
    response = _api(ai, lambda v: ai.generate_content(STORYBOARD_MODEL, {"parts": [
        {"inlineData": {"mimeType": "audio/wav", "data": wav_b64}}, {"text": text}]}, {
        "thinkingConfig": {"thinkingLevel": "LOW"}, "responseMimeType": "application/json",
        "responseSchema": {"type": "OBJECT", "properties": {"segments": {"type": "ARRAY", "items": {
            "type": "OBJECT", "properties": {"sceneId": {"type": "STRING"}, "startSec": {"type": "NUMBER"},
                                             "endSec": {"type": "NUMBER"}},
            "required": ["sceneId", "startSec", "endSec"]}}}, "required": ["segments"]}}, v, "align one-take"), "align")
    parsed = json.loads((response_text(response) or "{}").strip())
    if not isinstance(parsed.get("segments"), list):
        return []
    return [{"sceneId": str(s.get("sceneId") or ""), "startSec": float(s.get("startSec") or 0),
             "endSec": float(s.get("endSec") or 0)} for s in parsed["segments"]]


def _wav_url(raw: bytes) -> str:
    return f"data:audio/wav;base64,{b64(raw)}"


def generate_one_take_story_narration(ai: Client, scenes: list[dict], language: str, voice_name: str = "Kore",
                                      pronunciation_guide: str | None = None, stamp: int | None = None,
                                      paperwing: str = PAPERWING) -> dict:
    import time as _time
    voice = voice_name if voice_name in SAFE_VOICES else "Kore"
    active = [s for s in scenes if s.get("narrationText") and s["narrationText"].strip()]
    if not active:
        raise GeminiError("At least one scene with narration text is required.")

    # chapters of <= 55 s estimated speech and <= 6 scenes, so each One-Take read stays natural and crisp
    # (b6556b2: <= ~65 s, with 1.0 s between beats)
    limit, gap = (65, 1.0) if paperwing == NOV30 else (55, 0.8)
    chapters, cur, est_sum = [], [], 0.0
    for s in active:
        est = estimate_speech_seconds_server(s["narrationText"], language)
        if cur and (est_sum + est > limit or len(cur) >= 6):
            chapters.append(cur)
            cur, est_sum = [], 0.0
        cur.append(s)
        est_sum += est + gap
    if cur:
        chapters.append(cur)

    masters, results = [], []
    stamp = stamp if stamp is not None else int(_time.time() * 1000)

    def guide_for(s):
        return "\n".join(x for x in [pronunciation_guide or "", s.get("pronunciationNotes") or ""] if x)

    def pickup(s, source="pickup-fallback"):
        fb = generate_scene_narration(ai, s["narrationText"].strip(), language, voice, s.get("musicMood"), guide_for(s),
                                      paperwing)
        pcm = parse_wav_pcm16(data_url_bytes(fb["audioDataUrl"])[0])
        return {"sceneId": s["id"], "audioDataUrl": fb["audioDataUrl"],
                "durationSec": js_round(pcm["durationSec"] * 100) / 100, "source": source}

    for ci, chapter in enumerate(chapters):
        track_id = f"onetake-{stamp}-ch{ci + 1}"
        combined = "\n".join(x for x in [pronunciation_guide or ""] + [s.get("pronunciationNotes") or "" for s in chapter] if x)
        prepared = [{"scene": s, "spokenText": apply_pronunciation_guide(s["narrationText"].strip(), guide_for(s))["spokenText"]}
                    for s in chapter]
        phonetic = apply_pronunciation_guide("", combined)["phoneticHint"]

        if len(prepared) == 1:
            results.append(pickup(prepared[0]["scene"], "one-take"))
            continue

        script = ("\n" if language == "zh" else " ").join(p["spokenText"] for p in prepared)
        style = build_storyteller_style_cue(language, None, True, phonetic, paperwing)
        try:
            chapter_b64 = _tts(ai, script, style, voice, f"one-take chapter {ci + 1}")
        except StopRun:
            raise
        except Exception:
            chapter_b64 = ""
        if not chapter_b64:
            for p in prepared:
                results.append(pickup(p["scene"]))
            continue

        wav = base64.b64decode(chapter_b64)
        pcm = parse_wav_pcm16(wav)
        dv = detect_silence_valleys(pcm)
        valleys, speech_rms = dv["valleys"], dv["speechRms"]
        try:
            aligned = align_chapter_audio_to_scenes(ai, chapter_b64, pcm["durationSec"], valleys,
                                                    [{"id": p["scene"]["id"], "text": p["spokenText"]} for p in prepared])
        except StopRun:
            raise
        except Exception:
            aligned = []

        by_id = {a["sceneId"]: a for a in aligned}
        splits, pauses = [0.0], []
        for i in range(len(prepared) - 1):
            cur_a = by_id.get(prepared[i]["scene"]["id"])
            nxt_a = by_id.get(prepared[i + 1]["scene"]["id"])
            if cur_a and nxt_a and cur_a["endSec"] > 0 and nxt_a["startSec"] >= cur_a["endSec"] - 0.3:
                raw_b = (cur_a["endSec"] + nxt_a["startSec"]) / 2
            elif cur_a and cur_a["endSec"] > 0:
                raw_b = cur_a["endSec"]
            elif nxt_a and nxt_a["startSec"] > 0:
                raw_b = nxt_a["startSec"]
            else:
                raw_b = -1
            snapped, pause = raw_b, None
            if raw_b > 0:
                cands = [v for v in valleys if v["midpointSec"] > splits[-1] + 0.8 and v["midpointSec"] < pcm["durationSec"] - 0.5
                         and abs(v["midpointSec"] - raw_b) <= 1.25]
                if cands:
                    cands.sort(key=lambda v: abs(v["midpointSec"] - raw_b) - v["durationSec"] * 0.25)
                    snapped = cands[0]["midpointSec"]
                    pause = max(0.45, min(1.5, js_round(cands[0]["durationSec"] * 100) / 100))
                elif cur_a and nxt_a and nxt_a["startSec"] > cur_a["endSec"]:
                    pause = max(0.45, min(1.5, js_round((nxt_a["startSec"] - cur_a["endSec"]) * 100) / 100))
            splits.append(snapped)
            pauses.append(pause)
        splits.append(pcm["durationSec"])
        pauses.append(None)

        import numpy as np
        amp = max(0.008, min(0.022, speech_rms * 0.14))
        loud = np.nonzero(np.abs(pcm["samples"].astype(np.float64) / 32768) >= amp)[0]
        first = int(loud[0]) if len(loud) else len(pcm["samples"])
        last = int(loud[-1]) if len(loud) else first
        if last > first:
            lead_in = max(0.0, first / pcm["numChannels"] / pcm["sampleRate"] - 0.08)
            tail_out = min(pcm["durationSec"], last / pcm["numChannels"] / pcm["sampleRate"] + 0.14)
        else:
            lead_in, tail_out = 0.0, pcm["durationSec"]
        if len(splits) >= 2:
            splits[0] = min(lead_in, max(0.0, splits[1] - 0.8))
            splits[-1] = max(tail_out, min(pcm["durationSec"], splits[-2] + 0.8))

        used = False
        for i, p in enumerate(prepared):
            s = p["scene"]
            m0 = js_round(max(0.0, splits[i]) * 1000) / 1000
            m1 = js_round(min(pcm["durationSec"], splits[i + 1]) * 1000) / 1000
            expected = estimate_speech_seconds_server(s["narrationText"], language)
            monotonic = m0 >= 0 and m1 > m0 + 0.8 and m1 <= pcm["durationSec"] + 0.05
            span = m1 - m0
            plausible = max(1.2, expected * 0.35) <= span <= max(16.5, expected * 2.4 + 2.5)
            ok = False
            if monotonic and plausible:
                sl = slice_pcm_with_fade(pcm, m0, m1)
                if sl["rms"] >= max(0.005, speech_rms * 0.12):
                    results.append({"sceneId": s["id"], "audioDataUrl": _wav_url(encode_pcm16_to_wav(
                        sl["samples"], pcm["sampleRate"], pcm["numChannels"])),
                        "durationSec": js_round(span * 100) / 100, "pauseAfterSec": pauses[i],
                        "masterTrackId": track_id, "masterStartSec": m0, "masterEndSec": m1, "source": "one-take"})
                    used = ok = True
            if not ok:
                results.append(pickup(s))
        if used:
            masters.append({"id": track_id, "audioDataUrl": f"data:audio/wav;base64,{chapter_b64}",
                            "durationSec": js_round(pcm["durationSec"] * 100) / 100})

    return {"chaptersCount": len(chapters), "masterTracks": masters, "segments": results}


# --------------------------------------------------------------------------- music


def generate_acoustic_music(ai: Client, music_prompt: str, mood: str | None = None) -> dict:
    if mood == "somber-tense":
        guidance = ("Strictly instrumental acoustic chamber arrangement, hushed tender minor-key phrasing, slow reflective "
                    "pulse, poignant and restrained beneath voice narration, no bouncy percussion, no singing or vocals.")
    elif mood == "joyful-finale":
        guidance = ("Strictly instrumental acoustic chamber arrangement, warm blooming major-key resolution, uplifting "
                    "gentle glow suitable beneath voice narration, no singing or vocals.")
    else:
        guidance = ("Strictly instrumental acoustic chamber arrangement, soft storybook dynamics suitable beneath voice "
                    "narration, no singing or vocals.")
    ai.ledger.check(0.04, "a music cue")
    chunks = ai.generate_content_stream("lyria-3-clip-preview", f"{music_prompt} {guidance}", None, "v1beta",
                                        f"music: {mood or 'default'}")
    audio, mime, notes = [], "audio/mpeg", ""
    for ch in chunks:
        parts = (((ch.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
        for p in parts:
            inline = p.get("inlineData") or p.get("inline_data")
            if inline and inline.get("data"):
                if not audio and (inline.get("mimeType") or inline.get("mime_type")):
                    mime = inline.get("mimeType") or inline.get("mime_type")
                audio.append(base64.b64decode(inline["data"]))
            if p.get("text"):
                notes += p["text"]
    if not audio:
        raise GeminiError("Lyria did not return an acoustic soundtrack stream.")
    return {"audioDataUrl": f"data:{mime};base64,{b64(b''.join(audio))}", "notes": notes.strip(),
            "prompt": f"{music_prompt} {guidance}"}
