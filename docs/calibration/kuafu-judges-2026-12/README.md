# Calibrating the automatic judges against the owner: Kuafu, 2026-12-11

The owner watched 76 clips from Kuafu (夸父逐日) blind and gave their verdict on each. The same clips went to the
automatic clip judge three times and to a new side-by-side judge twice. This folder keeps everything: why the test was
run, what the owner saw and answered, what each judge said, the analysis and its conclusions. `analyze.py` recomputes
every number below from the files here (`python3 analyze.py > results.md`); `results.md` has every table and a row for
every beat. The same report as a page: https://claude.ai/artifact/NnwS7RAkAc8vTKuDKrrN39 (private to the owner).
The questionnaire itself, its 76 clips and the owner's answers, frozen:
https://claude.ai/artifact/EQsoBBqrWwAcC7a61tYMuD (private to the owner; "The questionnaire, exactly" below says how it
can be rebuilt byte for byte).

## In short

- **The iteration worked.** On the 34 beats whose clip changed between the first build (kuafu-long v1) and the
  finished film (pw_kuafu_r3 v13), the owner preferred the final take on 26, the first on 4, and called 4 even. The
  review-driven rounds improved the clips, even though the film judge's score barely moved (31 to 32 of 40).
- **To pick the better of two takes, use the side-by-side judge.** It agreed with the owner on 22 of 30 decisive pairs
  and disagreed on 6. Where its two orders agreed, it was right on 19 of 23. The clip judge's verdicts could decide only
  18 of the 30 (it passed or failed both takes on the other 12) and were right on 14. On the 12 pairs where both judges
  decided the same way, they matched the owner on all 12.
- **Don't use the clip judge's "remake" verdict as a gate yet.** The owner would remake 7 of the final 42 clips. The
  clip judge would remake 17 (stored) to 24 (asked again), and only 3 to 5 of them are the owner's. That is about four
  clips the owner keeps for every one the owner would remake. Remaking nothing agrees with the owner on 83 % of clips;
  the clip judge on 50-57 %. Its direction score (1-5) averages 3.14 for both the clips the owner keeps and the ones
  the owner would remake, so it carries no signal.
- **The problem is bias more than noise.** The same clip asked twice afresh changed verdict on 4 of 42 (10 %), yet both
  rounds made the same wrong calls. The judge grades how closely the clip follows the motion prompt: stillness, a walk
  in place, which hand holds the staff. The owner tolerates all of those. The owner remakes for what a viewer sees as
  wrong: things appearing, jumping or moving by themselves, identical cloned people, a figure of speech drawn
  literally, a shot out of the film's style. The clip judge named none of the cloned people in v1's five beats that
  have them, and passed two of those beats (4 and 7). This supports the owner's position: fix the judge's prompt.
- **Cost:** $5.72 for both paid tests ($2.70 side by side, $3.02 asked again), against the ~$10 quoted.

## Why we ran it

On 2026-12-11 the owner asked whether storyboard quality belongs in skills or in automatic judges that a `/goal` loop
could climb. I proposed four things: (1) one storyboard skill, (2) judges before the money (a text-only storyboard
judge, a keyframe judge), (3) using the judges' findings as a to-do list rather than a score to maximise, and (4)
calibrating the judges against the owner's verdicts. The owner replied (verbatim):

> Agree with 4 - we need to calibrate the judges
>
> Disagree with 3 - I still prefer a score based approach, for better tracking the progress, and also for higher
> theoretical optimum in terms of film quality. If a judge is noisy etc., we should improve its prompt to improve the
> quality of the judge?
>
> Mixed about 2 - We definitely need to have judges after the money / clip generation, as a final guardrail of
> quality. [...] An independent reader that holistically reads the manuscript sounds fine to me. But anything more
> sophisticated than that, e.g., a text-based storyboard judge that judges purely based on text - I don't know how good
> of quality the judge will be without seeing the video.
>
> Unsure about 1 - We may need to do some AB testing to see how the updated skill impacts the generated video quality.
>
> [...] If something has ambiguity, feel free to do some ablation studies / experiments to decide based on actual data.

Free tests on Kuafu's 27 kuafu-long versions came first. They raised the question this test answers:

- The film judge scored v1 (before any fixes) 31 of 40, and the final 32. Every version in between scored 29-32.
- Remaking a failing beat with its prompts rewritten passed the clip judge no more often than remaking it unchanged
  (17 % vs 22 %). Of the beats the judge had passed, 11 came back failing after a rewrite.
- Either the rewrites made those clips worse, or the clip judge punishes them. A more demanding motion prompt gives it
  more to fail. Only the owner's eyes could settle which.
- Ten clips had been judged twice by chance; the verdict flipped on 2 of them.

So the test had three questions:
1. Does the clip judge agree with the owner on which take is better, and on what to remake?
2. How much does its verdict change if it is simply asked again?
3. Does a judge that watches two takes side by side do better?

The owner approved building the two judge tests and running them (~$10 quoted) with "yes, build both and run the two
tests".

## What was done

**The owner's page** (https://claude.ai/artifact/KYTGedPF1mWgmbKnYKdWyh, a copy in `page/`).
- Answers were saved to the page's own database as they were given, from 08:48 to 09:37 UTC.
- Part 1, 34 pairs: every beat whose clip differs between kuafu-long v1 and the final film. The two takes were shown
  side by side in random order (seed 20261211), each cut where its film cuts and silent. Question: "Pick the one that
  plays the beat better as a viewer would see it: acting, the character staying himself, props, the moment's size."
  Answers: left, about the same, right.
- Part 2: the final film's 42 clips, one at a time. Question: "Say whether you would remake each clip of the current
  film if remaking cost nothing." Answers: keep, unsure, remake.
- Each item showed the beat's Chinese line and English caption, and had an optional note box.
- The 76 clip files were 640 px wide, H.264 at CRF 27, with no sound. Their names hide which take they are.
  `page/clips.json` gives each file's source (version, beat, the source clip's sha256 in the bucket) and its own
  sha256. The 76 files are not in this repository (it is public, and they are unreleased film); they are in the two
  private pages above, and `page/build.py` rebuilds them byte for byte from the bucket (next section).
- `answers.json` holds the owner's 76 answers as saved. `items.json` holds the unblinded items: which side showed
  which take, the line and caption, the clip hashes and the clip judge's stored verdicts.

**The questionnaire, exactly.** Everything the owner saw can be put back as it was, three ways, each checked on
2026-12-11:
- The live page (https://claude.ai/artifact/KYTGedPF1mWgmbKnYKdWyh, version `1796977138-77d9`) serves `index.html`,
  `items.json` and 76 clips whose sha256 are those of `page/index.html`, `page/items.json` and `page/clips.json`. Its
  database still held the 76 answers of `answers.json`, unchanged since the last one at 09:37:49 UTC. That page still
  accepts answers, so it is not the record.
- The frozen record (https://claude.ai/artifact/EQsoBBqrWwAcC7a61tYMuD) holds the same 76 clip files (same sha256),
  the page unchanged as `asked.html` with its `items.json`, and `index.html`, which shows each item as it was asked
  (same clips, same sides, same order) with the owner's call and note, then which take was which and what each judge
  said, and a log of all 76. `record/` builds it: `python3 record/build.py <clips dir> <out dir>` checks every clip
  against `page/clips.json` and writes the page's files.
- From the bucket, byte for byte: pull the two versions (`python -m paperwing.store --studio
  https://paperwing-studio.vercel.app pull experiments/kuafu-long@1 <v1>` and `... pull films/pw_kuafu_r3@13
  <final>`), then `python3 page/build.py --v1 <v1> --final <final> --out <dir>`. It is the build that made the page,
  as one script: the pairs are the beats whose clip changed; each clip is cut at its `pageSeconds` and encoded with
  `ffmpeg -t <s> -an -vf scale=640:-2 -c:v libx264 -crf 27 -preset slow -pix_fmt yuv420p -movflags +faststart
  -threads 6`; `random.Random(20261211)` draws the sides and both shuffles; the names are
  `sha256("kuafu-calib-clips/a<beat>.mp4")[:10]` (v1) or `.../f<beat>.mp4` (final). On Ubuntu's ffmpeg
  6.1.1-3ubuntu5 it gave 76 of 76 clips and `items.json` byte-identical (1 min 16 s on 4 cores). The thread count
  matters: x264 with 4 threads gives other bytes; 6 is what it picked by itself on the 4-core machine that made the
  page. Another ffmpeg build may give other bytes for the same pictures; the script says so per clip.

**The judges** (all `gemini-4-hydrogen`, `paperwing/review.py`, run at commit `dab49a1` on the Cloud Run job):

| Judge | What it sees | What it answers | Source here |
|---|---|---|---|
| Clip judge, stored (`CLIP_JUDGE` 2) | the keyframe, the sheets, the cast's descriptions, the visual and motion prompts, the line, the clip at 4 fps | each problem (kind, minor or major, time); direction and motion scores; "remake" = any major problem in what the film shows | `items.json` `storedClipJudge`: the kuafu-long review that judged each clip (v1, and v27 for the final clips) |
| Clip judge, asked again (`review=again`) | the same, the final film's 42 clips, twice each, never reusing a stored answer | the same | `rejudge.json` (experiments/kuafu-judge-again v1, execution paperwing-run-b6q5q, $3.02) |
| Pair judge (`review=pairs`, new) | the sheets and descriptions, the lines before, of and after the beat (with the English caption), and the two takes, silent, each cut to what its film shows. No prompts, no keyframe. | which plays the beat better ("A, clearly" to "B, clearly"), whether a careful editor would keep each, why. Asked twice with the takes swapped. | `pairs.json` (experiments/kuafu-judge-pairs v1, execution paperwing-run-ld542, $2.70) |

Both runs are experiments from `films/pw_kuafu_r3@13` with `paperwing/runs/pw_kuafu_judge.json` (a $10 cap each).
They change nothing in the film. Their versions on the site carry the records above.

**Limits.**
- One film and one rater.
- Not fully blind: the owner had seen the finished film.
- The pairs are lopsided: the final take wins 26 of 34, so a judge that always picks the final take would also score
  well. The clip judge's errors are on the beats where it does not.
- The stored judgments and the page used the kuafu-long v27 cut. The fresh judgments used the current cut, where the
  seam pause shows up to 0.8 s more of 16 clips.
- On pair 20 the owner chose the first take, but the note praises the other clip ("Love the angle change in the right
  video"; the right was the final take). The answer stands as given; `results.md` shows what a misclick would change
  (pair judge 21 of 30, clip judge 15 of 18).

## Results

### Which take is better (30 pairs where the owner picked a side)

| Judge | Agrees | Disagrees | No preference |
|---|---|---|---|
| Pair judge, both orders averaged | **22** | 6 | 2 |
| Pair judge, only where both orders agreed | 19 | 4 | 7 |
| Pair judge, one call per beat | 21 | 9 | 0 |
| Clip judge, stored verdicts | 14 | 4 | 12 |
| Clip judge, stored direction score | 11 | 4 | 15 |
| Both judges decide and agree | **12** | **0** | 18 |

- The pair judge chose against the owner on beats 10, 12, 23, 25, 29 and 36:
  - On 25 it praised the smoke rising from Kuafu's throat, which the owner rejected as a figure of speech drawn
    literally.
  - On 29 it preferred v1's thought bubble for "remembered". The owner's note grants that point but preferred the
    final take as art.
  - 23 and 36 are beats where its two orders disagreed.
- The clip judge chose against the owner on 4, 7, 18 and 20. On 4 and 7 it passed v1's identical cloned children and
  elders.

### Would you remake this clip (the final film's 42; the owner: 7, beats 16 19 26 27 34 35 39)

| Judge | Remakes | Of them the owner's | Owner's it misses | Agreement | Precision | Recall |
|---|---|---|---|---|---|---|
| Clip judge, stored | 17 | 3 | 4 | 57 % | 18 % | 43 % |
| Clip judge, asked again (each round) | 24 | 5 | 2 | 50 % | 21 % | 71 % |
| Clip judge, majority of three | 22 | 4 | 3 | 50 % | 18 % | 57 % |
| Pair judge, "would not keep" in both calls (34 beats) | 19 | 6 | 1 | 59 % | 32 % | 86 % |
| Remake nothing | 0 | 0 | 7 | 83 % | - | 0 % |

The 14 clips the stored clip judge would remake and the owner keeps (4 7 10 11 12 14 15 21 23 24 25 31 33 41) fail for
prompt compliance:
- the children or the grandmother not doing every action asked;
- a walk or run in place;
- the staff in the other hand, or switching hands;
- the opening pose not quite the keyframe's.

The owner's remakes it passed (16, 19, 34, 39) are glitches and literal readings:
- 16: blue footprint "ponds" in the desert;
- 19: the staff's head appearing from nowhere;
- 34: the staff jumping in his hand;
- 39: a staff moving awkwardly between travellers.

### How steady the judges are

- **Clip judge, the same clip asked twice:** the verdict changed on 4 of 42 (8, 16, 34, 37). The direction score
  changed by one point on 12 of 42.
- **Clip judge, stored against fresh:** the verdict changed on 9 of 42. Across all three asks, 11 of 42 clips got both
  verdicts. Part of that is the longer cut. Fresh asks remade 24 clips, the stored ones 17.
- **Pair judge:** its two orders agreed on 26 of 34. Its slight lean toward the clip shown first (position bias -0.16
  on a -2..+2 scale) is why each pair is asked both ways.

### What the owner's notes say a judge must catch

| What the owner rejected | Beats (take) | Clip judge | Pair judge |
|---|---|---|---|
| Identical cloned people | 3, 4, 7, 40, 41 (v1) | named it on none; passed 4 and 7 | named it on all five |
| The character sheet or its colour swatches in the picture | 13, 21 (v1) | caught (with the free check) | caught |
| A figure of speech drawn literally | 15 lake in a footprint (v1), 25 smoke from the throat (v1), 16 blue ponds (final) | 15 ("liquid splashes"); 16 in one of three asks | called 15 a puddle; praised the smoke on 25 |
| A prop appearing, jumping, duplicating or moving by itself | 19, 22, 23, 24, 27, 28, 33, 34, 36 | flags props often, mostly hand switches the owner tolerates; passed 19, and 34 in two of three asks | named the teleports and duplicates on 22, 23, 24, 28, 33 |
| A sudden turn or flip, a morph | 14, 16, 17 (v1) | 14, 16 | 16, 17 |
| A character turning into something else | 34 (v1: Kuafu becomes a tree) | caught | caught |
| An unscripted figure | 42 (v1: a silhouette) | caught | caught |
| A shot out of the film's style | 35 (final) | remade it for another reason | preferred v1, for another reason |
| Not reaching the river to drink | 27 | caught | named it |

What the owner praised: a change of camera angle (18, 20), a picture that tells the line (20's nine days and nights),
and motion that reads as natural. Neither judge rewards a change of angle.

## Conclusions

1. **The kuafu-long iteration made the clips better** (26 of 34 by the owner's eye). My free-test finding that
   rewrites "regressed" 11 beats the judge had passed was mostly the judge's error. On 9 of those 11 beats
   (4 7 9 21 23 24 29 40 41) the owner prefers the final take and keeps it. On 27 the owner calls the takes even, and
   on 35 the owner prefers v1 for its style.
2. **Side by side is the better question.** Asking which of two takes plays the beat better, without the prompts,
   matches the owner far better than two separate pass/fail verdicts, at about $0.08 a beat (two calls).
   - Trust it where its two orders agree; elsewhere it's a coin toss.
   - Combining it with the clip judge gave 12 of 12.
3. **The clip judge's pass/fail is miscalibrated, not just noisy.** Asking twice or taking a majority does not fix it.
   Its precision stays near 20 % whatever the aggregation. It needs a different question.
4. **The film judge and the direction score cannot track this kind of progress.** The owner saw a clear improvement
   (26 to 4). The film score moved one point, and the direction score does not separate keeps from remakes.

## Recommendations (not adopted; the owner decides)

1. **Pick between takes with the pair judge**, both orders, trusting only answers where the orders agree. Use it
   wherever a run or the loop chooses between two takes of a beat (`"takes": 2`, put-backs with `task=take`).
2. **Rewrite the clip judge's prompt toward what a viewer sees**, as an opt-in `CLIP_JUDGE` 3, measured before adopting:
   - Minor, not major: a secondary action missing, stillness, a walk in place, which hand holds a prop (when the pass
     is visible), an opening pose near the keyframe's. Major only when the beat no longer shows what its line says.
   - Major, asked explicitly:
     - are any two people identical copies;
     - does anything appear, vanish, jump, duplicate or move by itself;
     - is anything in the narration a figure of speech that the picture shows literally (smoke from a throat, water in
       a footprint);
     - does the shot leave the film's style;
     - does anything turn into something else.
   - Judge without the motion prompt as its checklist, or score prompt compliance apart from the verdict. This stops a
     loop from raising the score by rewriting the prompt.
3. **Measure the new prompt on labels it was not written from.** Tuning on these 76 answers and testing on them would
   flatter it. Score it on a second film the owner labels the same way, or on half of these beats with the other half
   held out. Each round on Kuafu's 42 clips costs about $1.50 per ask.
4. **Add the same questions to the pair judge** (figures of speech above all; it praised the smoke).
5. **A score-maximising loop can use the pair judge's preference** as its score between successive takes of a beat. It
   is a relative score, so it does not stop at "4/5 everywhere". The loop should still keep each beat's best take.

## Files

| File | What it is |
|---|---|
| `README.md` | this report |
| `results.md` | the output of `analyze.py`: every table, and every beat with every judge's call and the owner's notes |
| `analyze.py` | recomputes every number from the four data files (Python 3, no dependencies) |
| `answers.json` | the owner's 76 answers (choice, note, time), as saved by the page |
| `items.json` | the 76 items unblinded: part, beat, line, caption, which take on which side, clip sha256, the seconds each showed, the clip judge's stored verdicts |
| `pairs.json` | the pair judge's record (both calls per beat, keep answers, reasons, summary) |
| `rejudge.json` | the clip judge asked again (every judgment, the issues, stability) |
| `page/index.html`, `page/items.json` | the calibration page as published, byte for byte (the clips are not in the repo: see "The questionnaire, exactly") |
| `page/clips.json` | each page clip: source version and beat, source and file sha256, seconds |
| `page/build.py` | rebuilds the page's 76 clips and `items.json` byte for byte from the two versions in the bucket, and checks them |
| `record/` | the frozen record page with the owner's answers (`index.html`) and what assembles it (`build.py`) |
| `report/` | the published report page (`index.html`) and what builds it from this folder (`python3 report/build.py . report/index.html`) |
