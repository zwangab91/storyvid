# The studio (`/studio/`)

How to check a film and get it made, in the hosted studio at https://paperwing-studio.vercel.app/. ARCHITECTURE.md
section 8 ("The studio", "Reviews, takes and the Golden Master") says how it works.

Anyone with the view password can watch and download. You need the studio password (**Sign in**, top right) to
press the buttons.

## Two screens

**Your films.** One card per film. The line under the title says what it needs:

| It says | Meaning |
| --- | --- |
| Ready | Every scene is made and the film is up to date. |
| N scenes to check | Scenes nobody has looked at yet. |
| N scenes to remake | Scenes you pressed Try again on. |
| N scenes not made yet | Scenes with no clip yet. |
| Changes to finish | You changed something; the film needs putting together again. |
| Being made… | A run is going. |

**A film.** Open a card.

1. **Watch the film** at the top. **Download the film** saves the MP4.
2. **Check each scene** below it. Watch the clip, then press:
   - **Looks good** if it is right.
   - **Try again** to have the clip made again. Press it once more to undo.
3. **Make it.** When something needs making, a dark bar at the bottom says what (for example "Remake 2 scenes, then
   put the film together") and about how much it costs. Press **Make it**, then **Yes, spend about $…**. Nothing is
   spent until you press that second button.

   The bar says "Making your changes…" while it runs (about 10 to 20 minutes). You can close the page; it keeps
   going. When it is done the page shows the new film.

## More for this scene

Under each scene, **More for this scene** opens:

- **The picture, and the clip at four moments**: the still the clip starts from, then frames from the start, a third
  in, two thirds in and the end. The video model sometimes starts somewhere else or lets a character change late in
  a clip; this shows it at a glance.
- **The words** and **What happens in the clip**: change them and press **Save**. The scene is then made again on the
  next Make it.
- **Redraw the picture**: the still is drawn again, and the clip with it.
- **Earlier versions of this clip**: every clip this scene has had. **Use this one instead** puts it back in the
  film, free.

Nothing is ever lost: every change is kept as a version of the film.

## Costs

Each film has a budget (`budget_usd` in its manifest). The bar shows the price and, on a wide screen, what is left.
If the price is more than what is left, the bar says so and Make it is off: ask Claude to raise the budget. A clip
costs about $0.07 a second (about $0.50 for most scenes); redrawing a picture about $0.05 more. Putting the film
together again is free.

## Advanced view

The **Advanced view** link at the foot of every page opens everything else: the six-step track, approvals with notes
pinned to a frame, takes side by side, Paperwing's own Story & cast and Screening screens, the film's versions with
Restore, experiments with Promote, the three kinds of run, and publishing a Golden Master. The rest of this guide is
about it.

## The six steps (advanced view)

Every film page in the advanced view shows them as a track; the one that needs you is marked "your turn".

| Step | Who | What happens |
| --- | --- | --- |
| 1. Story | you | The tale in the film's manifest (`paperwing/runs/pw_<name>.json`), public domain only. Story & cast shows Paperwing's own story screen. |
| 2. Make pictures (~$0.80) | Run | Paperwing's storyboard, narration, cast sheets and keyframes, plus the music. |
| 3. Watch with stills | you | The Screening tab plays the whole film with each keyframe standing in for its clip. Fix the words or a picture now, while it is cheap. |
| 4. Make clips (~$5) | Run | One Omni clip per scene from its keyframe; the film is rendered when every scene has one. |
| 5. Approve takes | you | Each scene's clip: approve it or mark it for a retake. |
| 6. Publish | you | Publish a version as the Golden Master. |

## Words

- **Scene**: Paperwing's beat. One narration line, one keyframe, one clip.
- **Take**: one rendered keyframe or clip of a scene. A retake makes a new take; the old ones stay, and any of them can
  go back in the film.
- **Approved**: you have looked at this take and it is good.
- **Waiting for you**: a take nobody has reviewed.
- **Retake**: marked to be made again on the next Run.
- **Out of date**: made from words or a prompt that have changed since; the next Run makes it again.
- **Not made yet**: nothing to look at; the next Run makes it.
- **Golden Master**: the version people get. Publishing keeps a copy of its rendered film that later runs cannot
  change.

## Reviewing a scene

Open the film, then a scene on the left (**Waiting for you** filters to the ones that need you).

- The clip plays above a **frame strip**: the keyframe, then the clip at 0, 35, 65 and 97 %. Omni sometimes ignores the
  keyframe as frame 0, or drifts off-model late in a clip; the strip shows both at a glance.
- **Approve** marks the take good.
- **Retake…** asks what the retake should fix, then **Mark for retake** shows its price. Nothing is spent yet: the
  next Run clears the marked takes first, so the pipeline makes them again. A keyframe retake takes its clip with it.
- **Notes**: hover a frame and press **Note**, or pause the clip and press **Note at this point**, to pin a note to that
  moment. Notes and the retake note are saved with the review (**Save notes**).
- **Takes**: when a scene has more than one take, tabs show them all. **Side by side with the take in the film**
  plays an earlier take beside the current one; **Use this take** (or **Approve and use this take**) puts it back in
  the film as a new version, at no cost.
- **Details: words and prompts** edits the narration, translation and the visual and motion prompts. Each edit is
  saved as a version; the scene then reads **Out of date** until the next Run.

Reviews are their own records: approving never makes a version, and a run in progress cannot overwrite a review.

## Run

**Run…** on the film page is the only button that spends money. It offers three runs, each with its estimate, what is
marked for a retake, what the film has spent and the budget left:

- **Make pictures**: storyboard, narration, cast sheets, keyframes and music (Paperwing stages 01–03).
- **Make clips**: the clips (stage 04), then the render.
- **All the way**: Paperwing's Auto Produce as it is.

Each run is the film's manifest in GitHub Actions. It stops starting paid calls at the manifest's `budget_usd` or
`minutes`, saves what it made, and the next run continues without paying twice. The page follows the run; edits wait
until it finishes, reviews don't. To spend more than the budget, raise `budget_usd` in the manifest.

## Versions and publishing

The **Versions** tab lists every version of the film (each run and each edit is one), with **Restore** on any earlier
one; nothing is ever lost. The Golden Master panel shows what is published, with its downloads, and **Publish vN…**
publishes the latest version. The dialog warns when the render is older than some scenes, or when scenes are not
approved yet; you can still publish. Only films can be published; an experiment is promoted into its film first.

**Experiments** (film-wide tests of a prompt or a setting, started with `-f area=experiments`) are listed under their
film. Each has a verdict (pass / unsure / fail) and a note, and **Promote** makes it the film's next version.

## What the studio does not do

- Paperwing's own paid buttons (Generate Storyboard, Re-record, Re-compose Cue, Render Film in the Story & cast and
  Screening tabs) do not spend from here; they say to use Run. Scene-level fixes that call Gemini directly are
  Milestone 2 (CLAUDE.md, Next).
- Adding, splitting or removing scenes, or changing the cast, is a new storyboard: change the manifest and Make
  pictures.
- A free dry run of the workflow, and the films still only on the `generated-assets` branch (the hybrid pipeline's),
  are on the retired classic page, `/classic/`. Paperwing's own screens are at `/paperwing/`.
- Running it locally: `npm run dev:studio` in `paperwing/ui` (Vite, proxying `/api` to `PAPERWING_API`, default
  `http://127.0.0.1:8765`), against `python -m paperwing studio --github`.
