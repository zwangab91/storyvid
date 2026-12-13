# Tianmu: dramatic fantasy film brief

**Direction: a 10–15-minute Chinese fantasy drama inspired by Li Bai's 《梦游天姥吟留别》.** The target is the
dramatic and audiovisual discipline of a major studio film: characters pursuing something, scenes that change
their situation, convincing performances, coherent action, purposeful editing, and expressive sound. Photorealistic
CGI blends tangible historical surroundings with an increasingly extraordinary dream world.

This brief supersedes narration-led planning for the Tianmu project. The poem supplies its imagery, emotional
movement, and final assertion of freedom. It does not impose a spoken line on every shot or require a continuous
recital of every verse. This is a creative direction and proposed dramatic structure, not a finished screenplay,
historical reconstruction, or approved generation plan. The accompanying
[screenplay and pilot package](../paperwing/runs/tianmu/README.md) develops this proposal into a first dramatic draft.
Existing Paperwing film defaults remain unchanged.

## What the reference establishes

In the privately supplied reference prelude, sampled images and subtitles establish:

- Around 0:10–0:20, Li Bai stands upright amid a bowed court. The composition expresses his separation from power.
- Around 0:30–0:40, an imperial dismissal and his departure give that separation a concrete consequence.
- Around 0:50–1:10, a farewell gathering introduces friends, the prospect of separation, and an invitation to hear
  his dream. The fantasy is attached to a person and a relationship before the title appears around 1:20.

These observations come from sampled visuals and readable subtitles. The reference's soundtrack was not auditioned.
The useful principle is to establish a dramatic situation before entering the dream, then sustain dramatic scenes
throughout the film. A dramatic prelude followed by a long illustrated recital would not satisfy the brief.

The owner-approved concept keyframes establish the visual direction: a weathered traveler beside warm lanterns,
a moonlit boat on a cold misty lake, a tactile mountain stairway, and a luminous celestial world emerging from rock
and cloud. Keep their balance of physical credibility and wonder. Approval of those stills establishes a visual
reference; moving performances, continuity, and sound still need their own review.

## Dramatic spine

**Proposed interpretation:** dismissed from the earthly court, Li Bai is drawn toward a realm that seems to promise
unbounded freedom. Its splendor tests what he actually wants. Waking strips away the spectacle, but leaves him able
to choose his own departure and refuse a life of submission.

The opening and ending should rhyme: first he leaves because others dismiss him; finally he leaves by his own
choice. The dream must change how the ending feels. Celestial beauty can echo the temptation of rank and grandeur
without introducing a generic villain or an unrelated battle plot.

This dramatic interpretation, any court confrontation, and new dialogue are adaptation choices. Do not present
invented scenes or dialogue as events or words documented in the poem. Preserve the poem's mountain journey,
fear and awe, opening of the immortal realm, abrupt awakening, transience, and refusal to serve the powerful.

## Working sequence shape

The following 12:30 structure is an editorial starting point within the requested 10–15-minute range. It is not a
fixed shot count or a requirement to pad generated clips to particular lengths.

| Sequence | Working time | Dramatic function |
| --- | --- | --- |
| Court and departure | 0:00–1:40 | Establish Li Bai's character through a consequential encounter. Use looks, restraint, behavior, and a concrete departure rather than explaining his personality. |
| Farewell and falling asleep | 1:40–3:20 | Give the journey a human relationship and an unresolved question. Dialogue creates a reason to enter the dream. |
| Moonlit crossing and ascent | 3:20–6:35 | Turn movement through water and mountain into discovery, effort, and changing expectations. Alternate intimate action with landscape scale. |
| Storm and threshold | 6:35–8:15 | Build uncertainty and physical danger with clear geography. A sound, action, or revelation changes the apparent rules of the world. |
| The celestial assembly and its loss | 8:15–10:30 | Deliver wonder, then an emotional complication and abrupt waking. Li Bai responds and acts; the sequence does more than display palaces and immortals. |
| Awakening and chosen departure | 10:30–12:30 | Let the disappearance of the dream have an emotional cost. Resolve the human question through a decision, an image, and, if earned, a selected line of the poem. |

Write scene objectives and turns before expanding this into a screenplay. A scene needs an entry state, an action
or encounter, and an exit state that changes what follows. Dialogue, gesture, silence, and action may carry that
change; a narrator is optional. The climax should arise from the same question established in the opening.

## Performance, poetry, and sound

- Use Mandarin dialogue with distinct, stable character voices and concise acting direction. Characters can conceal,
  challenge, hesitate, interrupt, or change their minds. Avoid dialogue that merely describes the visible image.
- Use selected poem lines as dialogue, recollection, or poetic voiceover at meaningful turns. There is no compulsory
  recitation quota. A sequence must remain dramatically legible when voiceover is absent.
- Preserve listening and reaction shots, pauses, and nonverbal decisions. Silence is intentional screen time, not a
  gap to fill with more text or a looping score.
- Plan dialogue coverage and eyelines. For visible speech, require convincing facial performance and synchronization;
  a face with mechanically moving lips is not sufficient. Approve how each speaking shot will be produced before
  generating its final footage.
- Give score, ambience, and effects separate functions and editable tracks. A traditional Chinese orchestral palette
  can develop recurring motifs across departure, wonder, and awakening; instrumentation alone does not create a
  dramatic score. Cue entrances, rests, builds, and endings against the edit.
- Design concrete sound events: cloth and footsteps, a cup on wood, an oar and its water, wind across stone, distant
  thunder, and the change in acoustic space at the celestial threshold. The score can leave these events exposed.

## Visual and motion direction

Keep skin, fabric, wood, stone, water, and lantern light physically credible. Carry the same material and lighting
logic into the fantasy: clouds have depth, immense structures have scale, and luminous effects interact with faces
and surrounding surfaces. Use warm human interiors, cold moonlit travel, and celestial radiance as related parts of
one visual language, not unrelated image presets.

Build camera coverage around the scene: establishing geography, shared action, over-the-shoulder exchanges,
close reactions, inserts, and motivated reveals. Camera movement should reveal information or follow a decision.
Vary shot lengths with the dramatic beat. Avoid making every shot a slow push toward a static tableau.

Recurring characters need consistent face, age, hair, costume, body proportions, and props across angles. Track
screen direction, eyelines, hand/prop state, entrances/exits, and the starting and ending poses of adjacent shots.
Physical actions should complete visibly and have consequences. Motion quality is judged independently from the
beauty of the keyframe; drifting faces, sliding feet, frozen crowds, and discontinuous props require revision.

## Production consequences

Use an explicit `dramatic_film` story mode in the proposed
[pipeline design](MULTIMODEL_PIPELINE_DESIGN.md). Build scenes, performance beats, shot coverage, and a sound plan;
then assemble an animatic with temporary performances. The edit establishes intended pacing. Final dialogue and
action durations constrain that edit, and mismatches are resolved before dependent final shots are generated.

The four provider routes remain useful, but they are execution choices beneath the film plan. Speech generation
serves multiple characters and optional voiceover. Video generation needs appropriate motion and, for speaking
close-ups, a verified performance/synchronization path. Sound effects and ambience are required editorial assets;
they need not introduce another generative-model router.

Review the film at two levels:

1. **Scene:** clear geography and intentions, an understandable turn, credible acting, continuity, and an edit that
   gives the audience time to register what changed.
2. **Film:** an emotional progression through reality and fantasy, purposeful escalation, restrained use of poetry,
   coherent visual and musical motifs, and an ending earned by the opening.

Automated quality checks can flag technical defects; they cannot certify the studio-quality ambition. Use human
review of performance, the assembled scenes, and the final sound mix. The
[screenplay draft](../paperwing/runs/tianmu/SCREENPLAY_ZH.md) and
[pilot plan](../paperwing/runs/tianmu/PILOT_PLAN.md) are available for editorial review. The next step is a timed
performance and animatic, followed by a complete, separately budgeted production plan.
