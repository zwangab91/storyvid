# Batch 2: the 25 approved scripts

**The owner approved all 25 scripts on 2026-12-30** (their words in the chat: 我批准全部 25 部剧本). What was approved is the
text of each script and its caption translation, as `paperwing/runs/<id>_long_*.txt` had them at commit `b882912`.
`approved.sha256` holds the checksum of each of the 50 files; this says whether any has changed since:

```bash
sha256sum -c --quiet docs/stories/approved.sha256   # prints nothing when every text is the approved one
```

A change to an approved text needs the owner's yes, and then a new line in `approved.sha256`. The Director's storyboard
retells the script, so its lines are checked against these texts before any clip (the manuscript skill's `fidelity.py`).

**The open questions are settled.** The reading page said "Unless you say otherwise" beside each one, and the owner
approved without changing any, so each stands as `docs/stories/reading/films.json` gives it (`ask` and `common`).

**Not approved by this:** any paid run. Each film's character sheets, storyboard and keyframes are shown to the owner
before its first clip (`CLAUDE.md`, Rules), and the caps are $80 a film and $130 for each part of 大闹天宫.

## The estimate (2026-12-30)

From a free dry run of each manifest, `paperwing/runs/pw_<id>.json`: once for the pictures (storyboard, voice, character
sheets, keyframes, music), once for the whole film with one clip for each beat and the automatic review. "Past prices" is the same
film at what the 14 films of December really paid (their `spend.json`): $0.0695 a second of clip, a clip 1.4 s longer
than its line, $0.11 a beat for everything else with the pictures drawn again before the first cut, and the review.

| | film | manifest | min | beats | pictures | whole film once | past prices | cap |
|---|---|---|---|---|---|---|---|---|
| 1 | 石猴拜师 | `pw_monkey_king_2` | 6.6 | 57 | $4.65 | $52.69 | $48 | $80 |
| 2 | 卖火柴的小女孩 | `pw_match_girl` | 5.6 | 48 | $3.98 | $44.44 | $40 | $80 |
| 3 | 龙宫借宝 | `pw_monkey_king_3` | 6.8 | 59 | $4.80 | $54.53 | $50 | $80 |
| 4 | 冰雪女王 | `pw_snow_queen` | 7.6 | 60 | $4.88 | $55.44 | $54 | $80 |
| 5 | 爆竹的来历 | `pw_firecrackers` | 6.2 | 54 | $4.42 | $49.94 | $46 | $80 |
| 6 | 五羊衔谷 | `pw_five_rams` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 7 | 齐天大圣 | `pw_monkey_king_4` | 6.8 | 59 | $4.80 | $54.53 | $50 | $80 |
| 8 | 灰姑娘 | `pw_cinderella` | 6.0 | 51 | $4.20 | $47.19 | $43 | $80 |
| 9 | 精卫填海 | `pw_jingwei` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 10 | 大闹天宫（上） | `pw_monkey_king_5` | 7.1 | 60 | $4.88 | $55.44 | $51 | $130 |
| 11 | 大闹天宫（下） | `pw_monkey_king_6` | 7.0 | 60 | $4.88 | $55.44 | $51 | $130 |
| 12 | 皇帝的新装 | `pw_emperors_clothes` | 6.0 | 52 | $4.28 | $48.11 | $44 | $80 |
| 13 | 五行山 | `pw_monkey_king_7` | 5.9 | 50 | $4.12 | $46.28 | $42 | $80 |
| 14 | 睡美人 | `pw_sleeping_beauty` | 6.3 | 54 | $4.42 | $49.94 | $46 | $80 |
| 15 | 哪吒闹海 | `pw_nezha` | 6.9 | 59 | $4.80 | $54.53 | $50 | $80 |
| 16 | 青蛙王子 | `pw_frog_prince` | 5.4 | 47 | $3.90 | $43.53 | $40 | $80 |
| 17 | 九色鹿 | `pw_nine_colored_deer` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 18 | 海的女儿 | `pw_little_mermaid` | 7.4 | 60 | $4.88 | $55.44 | $53 | $80 |
| 19 | 莴苣姑娘 | `pw_rapunzel` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 20 | 坚定的锡兵 | `pw_tin_soldier` | 6.2 | 54 | $4.42 | $49.94 | $46 | $80 |
| 21 | 神农尝百草 | `pw_shennong` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 22 | 伏羲画卦 | `pw_fuxi` | 6.2 | 53 | $4.35 | $49.03 | $45 | $80 |
| 23 | 燧人取火 | `pw_suiren` | 5.8 | 50 | $4.12 | $46.28 | $42 | $80 |
| 24 | 仓颉造字 | `pw_cangjie` | 5.9 | 51 | $4.20 | $47.19 | $43 | $80 |
| 25 | 白雪公主 | `pw_snow_white` | 7.3 | 60 | $4.88 | $55.44 | $52 | $80 |
| | **all 25** | | **158.5** | **1353** | **$111** | **$1,251** | **$1,150** | **$2,100** |

- **Fixes come on top, and they decide the total.** The 14 films averaged $134 each: about $35 to the first full cut, about
  $70 in judge-led rounds, which the owner has since stopped, and $25 ($14 to $39, `docs/films/README.md`) in the fixes after an
  inspection of every frame. If this batch needs only the last kind, at the same rate, it ends near $1,785. That is an assumption
  no film has tested yet. The caps hold it to $2,100 whatever happens. The longest, 冰雪女王 and 海的女儿, would end close to
  their $80.
- The picture model is `gemini-nano-banana-3`, as in the last batch. The style is settled for the six
  Monkey King films only (2026-12-30: 工笔重彩 on golden silk, pale blue under the mountain); for the other nineteen the owner is
  choosing from the trial ($48.46, `docs/stories/style-trial.md`). Another style on the same models costs the same; GPT 2.6 Image,
  which the trial proposes, adds about $1.4 to a film.
- Each manifest's `budget_usd` is 6: enough for the pictures, not for the clips. The clips come from a film's fix
  manifest, whose budget is set when the owner has approved its pictures.

## Before a film's pictures

- **九色鹿** names the house look `people` for now. Add the Indian one first (the text is in `nine_colored_deer.md`, Working
  notes) and show it with the first character sheets.
- **哪吒 in the Monkey King films** keeps the hair of the style trial's first pictures (the owner's choice, 2026-12-30, and the
  book's: two hair-knots, a fringe, hair above the shoulder). No shaved head.
- **Monkey King, Parts 2 to 7**: one body, a different dress at each stage (`monkey_king_series.md`, section 3): lock the cast,
  悟空 from `sheet-wukong-owners-look.png`. Part 7 changes its ground at ¶12, which one `"art_style"` for a whole run cannot do yet.
- **Every film in another style than painted paper**: `"art_style"` has to be saved with the film, and the storyboard step taught to
  write no paper words (`docs/ARCHITECTURE.md`, `"art_style"`). Neither is built.
- **神农 and 精卫**: one 炎帝 for both (locked cast), with an older look for the end of 神农.
- **哪吒**: two designs, six arms in Part 4 and eight in his own film.
- **白雪公主**: the seven dwarfs first, as a cheap test. The film is dropped if they can't be told apart.
- **Dates**: 爆竹的来历 for February 5 (New Year's Eve), 五羊衔谷 for February 6 (New Year's Day).

## Held against the books again (2026-12-30): what waits for the owner

Eight independent checkers read all 25 stories' looks against the originals, after 哪吒's shaved head. The pictures' side is corrected in
the story files. The approved scripts are unchanged; these lines are softer than their book, and change only with the owner's yes:

| film | now | the book's |
|---|---|---|
| 白雪公主 ¶9 | "… and she believed the child was dead." | "The cook had to boil them in salt, and the wicked woman ate them up, and thought she had eaten Snow White's." |
| 莴苣姑娘 ¶25 | "… and sings no more. You will never see her again." | "… and sings no more. The cat has got it, and will scratch your eyes out too. You will never see her again." |
| 大闹天宫（下） ¶6 | 灰鹤刚要啄，大圣就地一滚，滚下山崖 | 二郎神变回原样，一弹子打过来，大圣趁势滚下山崖 |
| 大闹天宫（下） ¶9 | 又用钩子锁住 | 又用钩刀穿了他的琵琶骨 (told; the picture shows only the ropes) |
| 九色鹿 ¶24 | 谁敢追赶这头鹿，重重地罚！ | 谁敢追赶这头鹿，全家都是死罪！ |
| 仓颉造字 ¶9 | 人们说，他准是长了四只眼睛。(drawn with two) | 他长着四只眼睛。(drawn with four: 「蒼頡四目」, 論衡, and both Han reliefs) |

Single words, the same way: 海的女儿 ¶20 "Who are you?" ("Til hvem kommer jeg!", To whom am I coming?), ¶21 "the sun" ("Guds Sol", God's sun), ¶7
"the stars" ("den himmelske Verden"), ¶23 "unkind" ("ondt", wicked); 卖火柴的小女孩 ¶22 "her and her matches" ("det lille Liig", the little body).
白雪公主 ¶26 "and the child became a young woman" is ours: the book never says she grows. Claude would keep it.

Looks where Claude keeps the film's way unless the owner says otherwise: 神农/炎帝 as a man, not 「人身牛首」 (both films); 山臊 on two legs (the
spine's text says human in form; other books' quotations give him one); the people of 楚庭 without the books' tattoos; Rapunzel's prince leaping
from the tower told, not drawn; the Emperor in a shirt and crown (as in the first illustrator's picture) and the woman of Finmark in a shift, where
their books have them naked or nearly; 悟空's face hairy, as the novel has it, where Part 1's film has a bare peach one.
