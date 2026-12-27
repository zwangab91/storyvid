# Recheck brief: watch every remade beat, whole, and judge the fix

Give this file and `inspect.md` (beside it) to each read-only recheck subagent, with: the film, the remade beats (up
to about 8 per agent), the new film folder and its sheets (`pull_render.sh` makes both), the previous film folder
(the version the run started from), the findings and the plan that caused each remake, and an output folder.

Read `inspect.md` first, whole: everything in it applies to you (spend nothing, change nothing; every sheet, every
glitch row; reason about every frame against the one before, the keyframe, the line and the story; the full list of
what does not make sense; severities). This page says only what is different.

## What happened since

Inspectors (or the owner) found defects; a fixer turned them into new prompts in the film's fix manifest, and a
Cloud Run run remade those beats: a new keyframe where the picture was wrong (a `"visual"`), and a new clip for every
beat in the retake list. Video models fix one thing and break another: a new take can lose the defect and grow a new
one (a prop that now melts, a second copy of someone, walking in place, a face that pops). Of 100 beats remade in six
films' first round on Dec 16, 59 passed, and about one new take in ten was worse than the one it replaced. **Your job
is to watch each remade beat in full and say whether it is now right.**

## How to watch

For each of your beats, in order:
1. Read the old finding(s) for the beat and the plan's decision, then the beat's new line, picture prompt and motion
   prompt (`project.json` in the new folder).
2. Read **every** sheet of the beat, tile by tile, exactly as `inspect.md` says: track every person and object,
   compare tile 1 with the keyframe, each tile with the one before. Check every glitch row of the beat at full frame
   rate with `filmzoom.py`.
3. **The cuts**: the beat's first sheet against the last sheet of the beat before it, and its last sheet against the
   first of the beat after it (those may be old clips: they are what the viewer sees next to yours). Sizes, who holds
   what, clothes, faces, place, light and time of day must carry across. A redrawn keyframe can break continuity with
   a neighbour that was not redrawn: look for that especially.
4. Decide:
   - **fixed?** Is every old defect of the beat gone? Look at the exact moment and the exact thing the finding named.
   - **new defects?** Anything in the new take that does not make sense, found the `inspect.md` way.
   - **better or worse than the old take?** Compare with the previous folder's clip of the same beat
     (`clipsheet.py <previous folder> <beat>`). If the new take is worse, say so: the old take can be put back free.

## Output

Write `<your output folder>/recheck.md`:

```
# <film> recheck, beats <list>
Beats watched: <list>, every sheet (N sheets), every glitch row (M rows), every cut in and out.
| beat | old defect fixed? | new defects (severity, film time, what, evidence file) | verdict | next step |
```
- **verdict**: `pass` (fixed and nothing new at should-fix or above), `retake again` (still wrong, or a new
  should-fix or blocker), `put back old take` (the new take is worse and the old one's defects were minor), or
  `accept` (a should-fix left only because every fix tried so far made it worse; say why).
- **next step** for `retake again`: the new motion wording (and visual wording if the keyframe is wrong), written the
  way `inspect.md` and `references/directing.md` say. Name what went wrong this time, so the wording targets it.

Then `## Looked at and judged fine`, one line per glitch row and suspicious moment you checked.

Your final message (your return value) is short: per beat, its verdict in one line (beat: verdict, why).
