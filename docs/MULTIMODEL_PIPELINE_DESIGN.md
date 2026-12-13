# Multi-model film pipeline design

**Status: proposed; documentation only.** This document records the routing design for a 10–15-minute film of
Li Bai's 《梦游天姥吟留别》 with photorealistic CGI, cinematic lighting, Mandarin dialogue, selected poetic voiceover,
and traditional Chinese orchestral scoring. The [Tianmu creative brief](TIANMU_CREATIVE_BRIEF.md) defines the dramatic
film direction: scenes, performances, and editing determine its structure and pacing. This document also describes
reusable extensions to StoryVid. It does not implement adapters, change production defaults, deploy services, or
authorize paid generation.

The implementation baseline is StoryVid commit
[`109ee66c`](https://github.com/zwangab91/storyvid/tree/109ee66c04ba0da72d57513956399214c16f19cd).
[ARCHITECTURE.md](ARCHITECTURE.md) describes the working system; this document describes the proposed additions.

## 1. Decisions

- Keep one pipeline with four independently selectable routes: `image_model`, `clip_model`, `speech_model`, and
  `music_model`. A route identifies both the provider and the model or tool: `provider:model`.
- Add an explicit `dramatic_film` story mode for this project. Plan scenes, character objectives, actions, dialogue,
  coverage, and sound before generation. Silent shots are first-class; a verse or narration line is not required
  for each shot. Preserve the existing narration-led Paperwing mode when this option is absent.
- Extend the existing registry and image router. Share asset storage, job records, budget accounting, and resume
  behavior, while giving images, video, speech, and music their own request types.
- Keep dialogue, optional poetic voiceover, score, ambience, and effects on separate tracks. Gemini TTS and Qwen3-TTS
  serve character performances and voiceover; Lyria composes music. Voice bindings are per character.
- Use `chatgpt:built-in-image` as the preferred image route for this project's agent-assisted workflow. It requires
  an agent session with that tool; it is not a public API model identifier or an unattended Cloud Run backend.
- Preserve Paperwing's existing defaults and requests when no new option is selected. The ChatGPT preference applies
  to this project's explicitly selected workflow, not to every StoryVid film.
- Keep one project default per capability. Use the existing retake and version-selection workflow for deliberate
  exceptions; never silently switch models after an error.
- Treat models from different providers as distinct routes even when their advertised family and variant match.
  Record requested and reported model identities separately; leave unreported revisions unknown.

## 2. Build on the existing code

| Existing component | Role in the extension |
| --- | --- |
| [`paperwing/models.toml`](../paperwing/models.toml) and [`models.py`](../paperwing/models.py) | Keep the `[pictures]` and `[clips]` registry; add speech and music entries and validate capabilities. |
| [`paperwing/choices.py`](../paperwing/choices.py) | Resolve explicit choices and legacy names, connect adapters, and supply estimates. |
| [`paperwing/fal.py`](../paperwing/fal.py) | Reuse the fal client and `ImageRouter`; generalize dispatch without changing the default Gemini path. |
| [`paperwing/pipeline.py`](../paperwing/pipeline.py) | Preserve the existing native requests and parity boundary; add explicit hooks for new routes and styles. |
| [`paperwing/genai.py`](../paperwing/genai.py) | Extend the existing ledger's reservations and accepted-call accounting instead of creating an unrelated billing system. |
| [`paperwing/studio.py`](../paperwing/studio.py), [`manifest.py`](../paperwing/manifest.py), and storage | Keep project versions, accepted assets, retakes, checkpoints, and exports. |

The [Cinema reference implementation](https://github.com/zwangab91/cinema/tree/claude/hopeful-brahmagupta-b7oely)
provides examples of local FLUX and Qwen3 workers, take selection, and a timeline built from measured speech.
Those workers are not currently part of StoryVid. Adapt their interfaces rather than introducing a second film
orchestrator. Keep local model dependencies isolated from the existing service environment.

## 3. Route catalog and evidence

These are canonical names for the proposed router. A repository entry or connector catalog is evidence of an
integration or advertised model, not proof of current account access. Validate availability in the actual execution
environment before enabling a route for generation.

| Capability | Canonical route | Current evidence / implementation work |
| --- | --- | --- |
| Image | `chatgpt:built-in-image` | Built-in image tool used for the concept board; proposed agent-only route. Exact backend model/version is unreported. |
| Image | `gemini:gemini-nano-banana-2.1` | StoryVid's current high-quality native image choice; add canonical prefix handling. |
| Image | `gemini:gemini-nano-banana-3` | Already registered as `gemini-nano-banana-3`; retain that legacy name. |
| Image | `fal:gpt-image-2.6` | Already registered; maps to fal's GPT Image 2.6 Sunburst endpoints. This does not identify the built-in ChatGPT tool's backend. |
| Image | `fal:flux-3.1` | Already registered in StoryVid. |
| Image | `local:flux-2-klein-4b` | Proposed alias for Cinema's `black-forest-labs/FLUX.2-klein-4B` worker, with a pinned weights revision. |
| Video | `gemini:gemini-omni-1.2-flash` | Native StoryVid video model; route through the existing request path. |
| Video | `fal:seedance-2.5` | Existing `seedance-2.5` override, normalized to an explicit provider. |
| Video | `runway:seedance-2.5` | Listed by the Runway connector; standalone API transport, access, and billing need verification. |
| Speech | `gemini:gemini-3.8-flash-tts` | Native StoryVid narration model; extract an explicit choice without changing default requests. |
| Speech | `runway:gemini-3.8-flash-tts` | Listed by the Runway speech connector; adapter pending. |
| Speech | `local:qwen3-tts-customvoice` | Proposed alias for Cinema's Qwen3-TTS 1.7B CustomVoice worker; its narrator preset is `Uncle_Fu`. |
| Music | `gemini:lyria-3-clip-preview` | Native StoryVid music model. |
| Music | `gemini:lyria-3-pro-preview` | Listed in Google's model catalog example; direct integration and account access need validation. |
| Music | `runway:lyria-3-clip` | Listed by the Runway music connector; adapter pending. |
| Music | `runway:lyria-3-pro` | Listed by the Runway music connector; adapter pending. |

Other already registered image and clip models remain supported; this table focuses on the routes discussed for
the film. Local aliases resolve to concrete weights and revisions in the registry. Do not add ambiguous aliases
such as `gemini:lyria-3-clip-pro`. Google's documented Pro identifier is `lyria-3-pro-preview`.

Gemini and Runway's Lyria Clip/Pro names describe corresponding advertised variants. Their exact backend revisions,
parameters, limits, outputs, and billing are not established as identical. Likewise, hosted FLUX 3.1 and local
FLUX.2 klein 4B are different models. A family label is useful for display, not for deduplicating routes or billing.

## 4. Configuration and execution modes

The following JSON is an illustrative routing fragment, **not a runnable manifest today**. Required story, budget,
time-limit, and character voice bindings are omitted; the new keys and prefixed native routes require implementation.
Choices shown for speech and music are examples, not approved production selections.

```json
{
  "story_mode": "dramatic_film",
  "execution_mode": "agent-assisted",
  "image_model": "chatgpt:built-in-image",
  "clip_model": "gemini:gemini-omni-1.2-flash",
  "speech_model": "gemini:gemini-3.8-flash-tts",
  "music_model": "gemini:lyria-3-pro-preview",
  "visual_style": "cinematic_photoreal"
}
```

An unattended run would explicitly select an API-backed or local image route, for example:

```json
{
  "story_mode": "dramatic_film",
  "execution_mode": "unattended",
  "image_model": "gemini:gemini-nano-banana-2.1",
  "visual_style": "cinematic_photoreal"
}
```

| Execution mode | Image generation | Remaining pipeline |
| --- | --- | --- |
| Agent-assisted | An agent with the built-in image tool reads prepared requests and returns generated assets. | API stages and editing can run externally after accepted assets are imported. |
| Unattended | A verified API adapter or provisioned local worker generates images. | Runs without an interactive ChatGPT session. |
| Reuse accepted images | Matching assets are already stored; no image generation is required. | Can run externally even if the images originally came from ChatGPT. |

For the built-in route, export an image job manifest containing request IDs, prompts, reference asset IDs/hashes,
and dimensions. Mark the stage `waiting_for_asset`. An agent performs generation and supplies an import manifest
mapping each request ID to its output and available provenance. Validate the files and mappings before continuing.
This handoff is proposed work, not an existing API bridge. Do not automate a ChatGPT login or pretend a Python
adapter can call the built-in tool directly. Unattended preflight must report `agent_required` if uncached images
need that route, before starting paid dependent work.

Compatibility rules:

- An omitted route preserves today's Paperwing behavior. Do not move native defaults out of the parity boundary as
  a prerequisite for routing.
- Existing `seedance-2.5` continues to mean fal; existing bare Gemini image names keep their meaning.
- New files prefer canonical `provider:model` names. Resolve legacy names once and record the canonical choice.
- Existing `budget_usd` and `minutes` retain their semantics. Additional billing-unit limits are explicit additions.
- `story_mode` selects narrative planning, `visual_style` selects art direction, and `execution_mode` selects how
  generation runs. These are independent. Existing narration-led planning remains the default when no story mode
  is selected; a photorealistic style or a different image model does not itself produce a dramatic film.
- Every path that spends, including stage buttons and Auto Produce, must use the same choice resolution and validation.

## 5. Workflow and adapter contract

For `dramatic_film`, use a scene plan as the source of truth. Each scene records its location/time, character
objectives, dramatic turn, blocking, continuity state, dialogue and optional poem excerpts, shot coverage, and sound
cues. Each shot has a stable ID, action/reaction purpose, framing and camera intention, target editorial duration,
reference assets, continuity in/out, and any visible-speech synchronization requirement. Speech events have stable
line and speaker IDs and may span several shots. Shots may contain no speech at all.

Build an animatic from storyboard/keyframe assets, temporary performances, and a sound sketch. Review the scene
rhythm before final generation. Final performances are measured and conformed to the edit; if a delivery or physical
action needs more time, revise the edit or performance before generating dependent footage. Do not derive every shot
length from the duration of a poem line, stretch speech to fill screen time, or add narration merely to extend runtime.

The diagram shows this proposed dramatic mode. Existing Paperwing narration-led orchestration remains unchanged.

```mermaid
flowchart TD
    Brief[Creative brief and source poem] --> Script[Screenplay and scene plan]
    Script --> Coverage[Blocking coverage and sound plan]
    Coverage --> Images[Image route]
    References[Character references and visual style] --> Images
    Images --> Frames[Accepted versioned keyframes]
    Coverage --> Scratch[Temporary performances]
    Frames --> Animatic[Animatic and scene review]
    Scratch --> Animatic
    Animatic --> Timeline[Editorial timing and cue plan]
    Timeline --> Speech[Final dialogue and poetic voiceover]
    Speech --> Performance[Selected measured performances]
    Frames --> Clips[Video route]
    Timeline --> Clips
    Performance -->|when synchronization is required| Clips
    Timeline --> Music[Music route]
    Coverage --> Sound[Ambience and effects]
    Performance --> Edit[Edit and mix]
    Clips --> Edit
    Music --> Edit
    Sound --> Edit
    Edit --> Review[Scene and film review then export]
```

Independent asset preparation can proceed in parallel. Final clip duration and cue placement follow the accepted
edit. Dialogue, optional poetic voiceover, score, ambience, and effects remain separately editable. Score and effects
can carry an entire passage without speech. Recorded, licensed, procedural, or generated effects can enter as audio
assets; adding a fifth model router is not a prerequisite for sound design.

Use four small typed entry points, backed by provider adapters:

```python
def render_image(request: ImageRequest) -> ImageAsset: ...
def render_video(request: VideoRequest) -> VideoAsset: ...
def synthesize_speech(request: SpeechRequest) -> AudioAsset: ...
def generate_music(request: MusicRequest) -> AudioAsset: ...
```

| Request | Inputs that matter |
| --- | --- |
| Image | Prompt; generation or edit operation; ordered, labeled character/style/source references; requested dimensions; optional supported edit controls. |
| Video | Accepted first frame; action and camera direction; requested duration, dimensions, and frame rate; optional supported references; approved performance audio and synchronization requirement where needed; native-audio policy. |
| Speech | Stable line and speaker IDs; exact dialogue or selected voiceover text; language; provider-specific voice; acting intention and context; pronunciation guidance; take identity. |
| Music | Musical brief, instrumentation, mood, motif description, instrumental intent, desired cue length, and planned entrances, dramatic turns, rests, and exits. |

Provider adapters own authentication, request translation, upload, submit/poll/download, and response decoding.
Orchestration owns scene structure, blocking/coverage, reference selection, take selection, timing, and editing.
Add typed capabilities and a small validated provider-options section only where a real model requires it; do not accept an unchecked
dictionary of arbitrary API arguments.

All assets carry an ID, durable location, content hash, input fingerprint, requested route, provider-reported model
and revision when available, effective settings, source job ID, and cost evidence. Media-specific fields include
actual dimensions/frame rate or measured duration/sample rate. Preserve the original output as well as any normalized
editing copy. Signed download URLs are transport details, not permanent asset identifiers or committed credentials.

Extend `models.toml` and its validator with the capability, execution kind (`api`, `local`, or `agent`), native model
or endpoint, supported operations, reference limit, sizes/durations, output formats, audio controls, pricing unit,
and evidence date. Share one provider client across capabilities where appropriate; the request types remain separate.
Preflight checks the selected runtime's credentials/access, supported inputs, and remaining budget. A connector listing
in ChatGPT does not establish that a standalone SDK offers the same endpoint or uses the same credit balance.

## 6. Jobs, resume, and cost

Reuse the existing project and storage structure. Add a durable attempt record for each new-route job:

```text
planned -> submitted -> running -> succeeded
                   \-> failed
planned/submitting -> outcome_unknown
agent job          -> waiting_for_asset -> succeeded
```

Write intent and reserve estimated cost before submission. Persist an accepted remote job ID as soon as it is
available, before polling. If acceptance is ambiguous, reconcile through a provider lookup/idempotency key when
supported; otherwise stop with `outcome_unknown`. Do not assume a timed-out submission failed or was free. Without
provider idempotency or reconciliation, exactly-once submission cannot be guaranteed.

On resume, reuse matching accepted assets, poll known jobs, or retrieve their existing outputs. A poll, download, or
expired URL failure must not trigger a new paid generation. Explicit retakes create new attempts and preserve old
assets. Do not introduce automatic paid retry loops or cross-model fallback. The improved recovery behavior is an
opt-in extension; legacy parity behavior remains as documented in ARCHITECTURE.md until deliberately migrated.

The input fingerprint includes canonical route, resolved revision when known, prompt, effective settings, ordered
reference hashes, style profile version, and relevant scene/text/pronunciation/timing inputs. Synchronized shots also
include the selected performance audio's content hash and synchronization settings. Unknown backend versions stay
unknown; a seed or identical prompt does not guarantee identical outputs across providers or future revisions.

Keep separate accounting for direct API USD charges, fal USD charges, Runway credits, and local compute. Reserve and
settle each in its native unit, recording estimates versus confirmed usage. Never add credits to dollars without an
explicit dated conversion. An uncertain charge stays reserved/unconfirmed until reconciled. ChatGPT tool usage has
no verified API price here; record that as unknown rather than zero, and bound the number of requested takes.

Paid remote API work retains the repository's Cloud Run, dry-run, budget, and owner-estimate workflow. Agent image
generation is a separately selected handoff outside that job; its usage must be explicitly bounded. Publishing this
design does not grant a generation budget or establish shared billing between ChatGPT, Runway, and API accounts.

## 7. Film continuity and timing

**Dramatic structure.** The [creative brief](TIANMU_CREATIVE_BRIEF.md) governs Tianmu's screenplay and scene review.
The [development package](../paperwing/runs/tianmu/README.md) contains the draft screenplay, bilingual lines, and
pilot shot worksheet. Its times and quantities are planning data, not an executable legacy manifest.
The poem supplies imagery, emotional movement, and selected words; it is not a mandatory continuous narration track.
Scenes must develop character and change the situation through dialogue, action, reaction, or revelation. Assess the
whole sequence and its cuts, not just whether each generated clip depicts a verse attractively.

**Visual direction.** `cinematic_photoreal` is an explicit style profile. It supplies materials, lighting, lens and
composition guidance, historical costume, and palette consistently across sheets, keyframes, and video prompts.
StoryVid's current picture-book/paper-cut directions are embedded in several prompt builders; changing only the
image model will not remove them. Keep the existing profile unchanged when the new profile is not selected.

Create accepted character and costume references before recurring-character shots. Keep reference order and role
stable across adapters. Validate required reference counts before generation: the current fal adapter slices to
`max_refs`, which can silently lose references. New routes should fail clearly or use an explicitly chosen subset.
Validate actual output dimensions and apply a declared crop/pad/resize policy; do not silently distort an image.
Store accepted keyframes independently so changing the video model does not regenerate them.

**Dialogue and poetic voiceover.** Bind each character and any voiceover role to a route, voice, delivery profile,
and reference asset when used. Voice IDs are provider-specific; a similar description does not preserve identity
after switching TTS models. Separate acting direction from spoken text so directions are not read aloud. Subtitles
follow the performed dialogue and selected poem excerpts, retaining their original written text independently of
pronunciation substitutions. Do not subtitle unspoken verses as though they were dialogue.

Keep existing chapter generation and line pickups for the legacy narration mode; the dramatic mode supports
utterance/scene takes, exchanges between characters, pauses, and silent action. Validate model input limits instead
of imposing one universal chunk size. Cinema's Qwen example generates couplets, which is an adapter reference rather
than the required dramatic structure for this film.

Use measured accepted performances and alignment to place dialogue and subtitles within the editorial timeline.
Reaction shots and physical action retain their own timing. Cinema's voice checker assumes 24 kHz input; generalize
resampling from the actual file header before reusing it. It compares toneless pinyin and accepts alternate readings,
so it cannot certify literary pronunciation or tones. Listening review is required for words such as 天姥 and 剡溪.
Normalize editing audio to a declared rate, such as 48 kHz, while retaining source rates and files.

**Video performance.** Validate duration limits before submitting a shot; plan splits, coverage, or edits when a
requested duration is unsupported. Speaking close-ups require a verified audio-conditioned or synchronization path
and convincing acting. Pass approved performance audio only where the selected model supports it; otherwise choose
an explicit synchronization stage or suitable off-screen/reaction coverage. Do not assume generic image-to-video
generation can reproduce a separately generated performance. Inspect facial acting, eyelines, body weight, contact,
prop handling, screen direction, and completed actions. A beautiful still or a moving camera is not sufficient.

**Score and sound.** Keep the approved dialogue/performance stem authoritative; disable or omit duplicate generated
video audio in the final mix. Plan score cues across scenes with recurring musical briefs, instrumentation, and
specific dramatic entrances and exits. Leave room for ambience, foley, and silence. Runway's Lyria models expose
fixed model-dependent lengths; desired cue length is an editing target, not a guaranteed native parameter. Fit,
fade, or loop suitable material deliberately and listen for unintended vocals. A 10–15-minute film does not imply
a single 10–15-minute generation request or continuous background music.

Invalidate only dependent artifacts: replacing a keyframe affects its dependent clips and render; a performance
change affects alignment/subtitles/mix and any shots synchronized to that performance, even when its duration stays
the same. Other clips need revision only when their own timing or scene inputs change. Replacing a music cue affects
the mix and render. Never discard unrelated accepted assets merely because a provider selection changed.

## 8. Implementation sequence and acceptance

1. **Dramatic planning:** add the explicit story mode, scene/shot/performance plan, sound cues, and animatic review.
   Support scenes without narration and dialogue spanning multiple shots; preserve legacy narration-led planning.
2. **Registry and choices:** add canonical resolution, speech/music selections, capability validation, execution-mode
   checks, and legacy aliases. Keep existing defaults and requests identical.
3. **Assets and attempts:** extend the current ledger/checkpoints with native billing units, job reconciliation,
   fingerprints, explicit retakes, and the agent image export/import handoff.
4. **Remote adapters:** wrap existing Gemini/fal calls and add the verified Runway transports. Check standalone API
   availability and billing separately from connector access before exposing unattended routes.
5. **Local workers:** adapt FLUX.2 klein and Qwen3-TTS in isolated environments, pin weights/dependencies, and validate
   worker resources. No API fee does not mean no compute cost or adequate throughput on every machine.
6. **Film profile and review:** add the photorealistic profile and performance-aware audio/video integration. Evaluate
   a bounded, explicitly budgeted dramatic scene, including dialogue, silent reaction, motion, and sound, before
   selecting production routes. Judge the assembled scene as well as individual assets.

Acceptance checks for implementation:

- Legacy manifests, default requests, and both existing parity modes remain unchanged. Run the repository's required
  parity/archive checks whenever their covered files change.
- Invalid capability/model pairs and unsupported references, durations, or operations fail before spending.
- Dramatic scenes can contain silent shots and multiple speakers without fabricated narration. Scene timing retains
  action and reaction beats; selected speech is aligned without imposing one spoken line per shot.
- Visible-speech shots validate their synchronization requirements and retain the selected character performance.
- An agent-only image job reports its handoff requirement; importing matching assets allows an external run to resume.
- A restart after job acceptance resumes the same attempt; an ambiguous acceptance cannot silently resubmit.
- Budgets remain separate by billing unit, and unknown costs are never treated as free.
- Voice processing uses actual sample rates and measured durations; original subtitles survive pronunciation edits.
- Image/clip/voice/music replacements invalidate the correct dependent assets and retain previous takes.
- Human scene/film review covers acting, dramatic progression, continuity, sound, and the opening/ending relationship;
  passing a model judge or technical checks alone does not establish the studio-quality target.

Use offline adapter fixtures for these failure and resume cases. Paid pilots require their own approved budget and
estimate. This documentation change needs link/example checks; it does not require media generation, deployment,
model benchmarks, or changes to the existing test suite.

## 9. Source pointers and unresolved integration details

- StoryVid: [`pipeline.py`](../paperwing/pipeline.py), [`models.toml`](../paperwing/models.toml),
  [`choices.py`](../paperwing/choices.py), and [`fal.py`](../paperwing/fal.py).
- Cinema: [README](https://github.com/zwangab91/cinema/blob/claude/hopeful-brahmagupta-b7oely/README.md),
  [stills](https://github.com/zwangab91/cinema/blob/claude/hopeful-brahmagupta-b7oely/studio/stills.py),
  [voice](https://github.com/zwangab91/cinema/blob/claude/hopeful-brahmagupta-b7oely/studio/voice.py),
  [voice checks](https://github.com/zwangab91/cinema/blob/claude/hopeful-brahmagupta-b7oely/studio/voicecheck.py), and
  [timeline](https://github.com/zwangab91/cinema/blob/claude/hopeful-brahmagupta-b7oely/studio/timeline.py).
- Google: [published model catalog example](https://github.com/google-gemini/cookbook/blob/6f2a1942ed3abebb33f8cb74824c38646af01575/quickstarts/rest/Models_REST.ipynb)
  lists `lyria-3-clip-preview` and `lyria-3-pro-preview`; it is not an authenticated account-availability check.
- Runway route names were observed in the connected tool catalog. Exact standalone endpoints, accessible model
  revisions, credit-pool sharing, and idempotency behavior remain implementation checks.
- The built-in ChatGPT image tool's exact backend identity was not reported. Preserve that uncertainty in provenance.
  Account access, model pricing, worker resources, and film-generation budgets must be checked when executing work.
