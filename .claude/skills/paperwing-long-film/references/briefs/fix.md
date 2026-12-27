# Fixer brief: turn one film's findings into its next fix run

Give this file to a fixer subagent, with: the film, the findings to act on (the inspectors' `findings.md` files, the
owner's notes, or the rechecks' `recheck.md` files of the last round), your own decisions (which take precedence:
which beats to retake, which to redraw, the fallbacks), the film folder the run will start from (a pull of that
version), and the fix manifest. The fixer writes the manifest wording and dry-runs it; you review, commit, push and
dispatch. It runs nothing paid, dispatches nothing, commits nothing.

## Inputs

- The findings, and the evidence images beside them. A recheck's "retake again" row has proposed wording and says
  what went wrong this time.
- The film's ledger, `docs/films/<film>.md`: what earlier rounds tried on each beat and what failed. Don't repeat a
  wording that already failed; take a fix the ledger says worked.
- The prompt-writing catalogue, which you must follow: `.claude/skills/paperwing-long-film/references/directing.md`
  (read it whole: walking in place, props, vanishing, counts, crowds, figures of speech, extra things appearing).
- The fix manifest, `paperwing/runs/pw_<film>_long_fix.json`. Its `"motion"` and `"visual"` maps hold the beats
  already overridden.
- The film folder: `project.json` has `scenes[i]` with `index`, `narrationText`, `translationText`, `visualPrompt`,
  `motionPrompt`, `durationSec` for every beat. The manifest's overrides are already in it, so it is the current text
  of every beat (what the last run sent).

## How the manifest acts (docs/ARCHITECTURE.md, Deviations)

- `"motion": {"N": "..."}` replaces beat N's motion prompt. The clip is NOT remade by that alone: beat N must also be
  in the run's `retake` list.
- `"visual": {"N": "..."}` replaces beat N's picture prompt: the keyframe is redrawn and its clip remade from it, once,
  automatically (no retake needed; listing it does no harm). A changed visual redraws the beat even when it is not in
  the retake list, so add one only where the keyframe itself is wrong (the wrong thing, count, size or style), or
  where directing.md says the composition causes the failure (walking in place: change the shot). Start from the
  beat's current `visualPrompt` and change only what must change, keeping its style opening ("Full-bleed 16:9
  hand-painted ...") and the character descriptions word for word.
- `"cast": {"N": []}` sends no character sheets for beat N (use it when a sheet keeps being pasted in, or a sheet's
  creature hatches out of the action, as 后羿's 金乌 did).
- Never touch `"lines"`, `"pronunciation"`, `"locked_cast"`, `"recast"`, the house look or any other key unless your
  decisions say so: a changed line records the whole narration again. Never redraw or recast 后羿's sheet.

## Decide each finding

- **blocker** and **should-fix**: fix it, unless the evidence shows the finding is wrong (then say why).
- **minor**: fix it only if the beat is being retaken anyway (fold it into that beat's wording), or if the picture
  contradicts its own line in a way a viewer notices. Otherwise list it as accepted, with the reason.
- One beat gets one motion (and at most one visual): merge all of a beat's findings into it.
- When in doubt about a should-fix, fix it.
- Look at the evidence image of every blocker before you write its fix, so the wording targets what actually went
  wrong.
- For every beat, write its **fallback** before the run: which earlier take goes back if this one fails too.

## Writing a motion prompt (directing.md, and what failed in the 14 films)

- Start from the beat's current motion (the action the line needs) and keep the action the line describes.
- Order: the action, then the camera, then what must not change, then how it ends. About 60–90 words. One main action;
  never a sequence of three or more steps.
- Name what must not change in concrete words: "stays in the same hand the whole time and never changes hands",
  "there is only one X", "both keep their backs to us the whole time and neither turns around", "nobody walks",
  "every villager keeps the same face, clothes and size", "no cut", "the water stays calm: no waves", "stays in
  plain view to the very last frame".
- Never name a hand (left/right) for a prop. Never ask for something to vanish, fade, dissolve or disappear: show it
  leaving (flying away and growing smaller, going behind something) or keep it.
- A traveller who walked in place: directing.md's fix (the camera tracks sideways with them and the land glides past
  behind them; or they walk away from or toward the camera and shrink or grow). If the keyframe causes it, redraw it.
- A figure seen from behind must not be asked to turn their head toward someone (that is what twisted 嫦娥 round).
- A crowd must not be asked to dance, circle or mill about: they stand in place and clap, wave or sway.
- A stretch between two figures (a pulled nose, a rope) grows only as far as they move apart: decide the stretch by
  where the figures end, and check the next beat's keyframe draws the same layout.
- End on something still happening, so Omni does not cut back to the opening.
- The same fault twice is the request or the keyframe, not chance: change the wording or the picture, not only the
  draw.

## Output

1. Edit the fix manifest in place (Python `json.load` / `json.dump(..., ensure_ascii=False, indent=2)` plus a
   trailing newline, so the file keeps its layout). Add or replace only the beats you fix.
2. Set `"budget_usd"` to (the starting version's total + your dry run's estimate) × 1.15, rounded up to a whole
   dollar, and never lower than the manifest's current budget. The total is the `$` column of the last line of
   `python -m paperwing.store --studio https://paperwing-studio.vercel.app history <the ref the run starts from>`
   (retry once if the studio answers 500).
3. Dry-run on a copy, so the pulled film stays untouched:
   ```bash
   F=<film folder>; D=<a scratch folder>/dry; rm -rf $D; cp -rl $F $D; for j in $F/*.json; do cp --remove-destination $j $D/; done
   python -m paperwing make paperwing/runs/pw_<film>_long_fix.json --out $D --dry-run --retake "<beats>"
   ```
   It must plan exactly your clips and redrawn keyframes and nothing else (no narration recorded again, no sheets, no
   keyframe for a beat you did not mean to redraw). If it plans more, find out why and fix your edit. Then `rm -rf $D`.
   (The estimate's review line is for a paid review: runs from `queue.sh` use `review=free`.)
4. Write `<your output folder>/plan.md`: a table of every finding (beat, severity, decision: retake, redraw and
   retake, or accepted, with one line why), each beat's fallback, the retake list as one string ("7 10 13 17"), the
   dry run's plan and estimate lines, and the budget you set.
5. Return a short summary: beats retaken, beats redrawn, findings accepted, the retake string, the estimate, the
   budget. Do not commit, push or dispatch.
