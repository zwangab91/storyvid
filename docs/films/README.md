# Film ledgers

One file per long film: what every round of fixes tried on each beat, how it ended, and what is still open. Read a
film's ledger before you touch it (a new fix round, a retake, a put-back), so you don't send wording that already
failed. Add your round to it when you finish. The process is the long-film skill's
`.claude/skills/paperwing-long-film/references/fix-rounds.md`.

Each ledger has the same parts:

- **State**: the film's version in the bucket, its total spend, its fix manifest and the experiments behind it, and
  any beat whose manifest wording does not match the take on screen (after a put-back, the manifest keeps the later,
  failed wording: rewrite it before retaking that beat).
- **History**: the rounds in order, with the beats each one retook and redrew and what passed.
- **Beats fixed**: each defect, with its film time and severity, what each round tried and how it ended.
- **Still open**: what a viewer still sees, why it was left, the next fix to try and what not to repeat. The owner's
  calls are marked.
- **Lessons for this film**, which go into `references/directing.md` once they hold on a second film.
- **Listen**: the names and words to check by ear (the `paperwing-voice-fix` skill).

Times are the film's own seconds. They hold until the narration is recorded again, which happens when a fix
changes a line (`"lines"`) or the pronunciation guide.

## The films

The 14 films made with the long-film skill in December 2026, as of their last fix round (Dec 17–18). "Fixes" is
what the dense-inspection rounds added to the film's spend.

| film | story | version | total | fixes |
|---|---|---|---|---|
| [houyi](houyi.md) | 后羿射日 | films/pw_houyi v7 | $140.96 | +$25.90 |
| [change](change.md) | 嫦娥奔月 | films/pw_change v3 | $101.97 | +$18.45 |
| [nuwa](nuwa.md) | 女娲补天 | films/pw_nuwa v6 | $168.40 | +$37.81 |
| [yugong](yugong.md) | 愚公移山 | films/pw_yugong v3 | $136.37 | +$22.34 |
| [dayu](dayu.md) | 大禹治水 | films/pw_dayu v7 | $91.34 | +$20.80 |
| [niulang_zhinu](niulang_zhinu.md) | 牛郎织女 | films/pw_niulang_zhinu v3 | $132.03 | +$23.86 |
| [monkey_king](monkey_king.md) | 美猴王出世 | films/pw_monkey_king v6 | $170.72 | +$36.08 |
| [nightingale](nightingale.md) | The Nightingale | films/pw_nightingale v6 | $153.13 | +$26.14 |
| [thumbelina](thumbelina.md) | Thumbelina | films/pw_thumbelina v4 | $117.51 | +$19.13 |
| [ugly_duckling](ugly_duckling.md) | The Ugly Duckling | films/pw_ugly_duckling v4 | $132.51 | +$23.29 |
| [town_country_mouse](town_country_mouse.md) | The Town Mouse and the Country Mouse | films/pw_town_country_mouse v4 | $122.84 | +$22.95 |
| [jack_beanstalk](jack_beanstalk.md) | Jack and the Beanstalk | films/pw_jack_beanstalk v6 | $151.77 | +$39.38 |
| [elephants_child](elephants_child.md) | The Elephant's Child | films/pw_elephants_child v6 | $125.47 | +$25.55 |
| [fisherman_wife](fisherman_wife.md) | The Fisherman and His Wife | films/pw_fisherman_wife v7 | $124.91 | +$13.82 |

Kuafu (夸父逐日, `films/pw_kuafu_r3`) came before these ledgers: its rounds are the long-film skill's own record
(`experiments/kuafu-long`, and `references/directing.md`).

A film's current version and spend are in the bucket (`python -m paperwing.store --studio ... history
films/pw_<film>`, and its `spend.json`); when they move past the ledger's State line, the ledger is out of date.

## RedNote versions (Chinese only)

Each film also has a version for RedNote (小红书) with Chinese narration, Chinese captions and the Chinese title only
(Dec 27–28), recorded in the ledger's last section. They are experiments, never promoted: promoting one would replace
the bilingual film.

- The 7 Chinese films, and Kuafu (`experiments/kuafu-zh-only` v2, 5:26), are the film re-rendered with
  `"captions": "zh"` (`paperwing/runs/pw_<film>_zh_only.json`), $0.
- The 7 English films are Mandarin dubs (voice Kore) with their own lines written for each beat's clip
  (`paperwing/runs/pw_<film>_dub_zh.json`), $0.51–0.82 each. The manuscript skill's section 12 says how they were
  fitted, and why the last overrunning line of a dub is recorded alone (`"voice_takes"`) rather than the whole dub
  again.
