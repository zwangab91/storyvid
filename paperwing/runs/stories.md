# Story texts

Fuller retellings for a film's story text ("Edit Story & Pronunciation" on the site), for Rebuild From Scratch.
`-f task=story -f film=pw_<name> -f story=paperwing/runs/<file>` (cloud-run.yml) saves one as the film's next
version; pasting it on the site does the same. Each is retold in our own words from public-domain sources (CLAUDE.md, "Stories must be free to use"). A
rebuild sends only this text to the Director, which writes the beats' narration from it.
New texts are written with the `paperwing-manuscript` skill (`.claude/skills/paperwing-manuscript/`), and their
rows add the independent reading's scores.

| File | Film | Sources | Our choices |
|---|---|---|---|
| `kuafu_zh.txt` | 夸父逐日 | 《山海经·海外北经》, 《山海经·大荒北经》, 《列子·汤问》 | The motive (to keep light and warmth for everyone) is ours; the classics give none. 邓林 told as a peach grove (the old gloss). Left out: 应龙 killing Kuafu (another version, too dark). |
| `kuafu_long_zh.txt` | 夸父逐日, about 5 min (43 beats with `"beats": "story"`; `pw_kuafu_long.json` gives it to an experiment; `pw_kuafu_long_fix.json` continues that film without a new storyboard, for retakes) | the same | As `kuafu_zh.txt`, told at more length: his people's cold nights, the chase across forest, grassland and desert (ours), nine days and nights (ours), reaching for the sun at 禺谷, the Yellow River and the Wei, the great marsh to the north, the staff's peach grove and the people who remember him. Left out: the mountain's name 成都载天 (the voice would read it as the city), 应龙. |
| `kuafu_long_zh.en_narration.txt` | 夸父逐日's English narration, one line per beat of `pw_kuafu_r3` v13, for its English dub (`pw_kuafu_dub_en.json`) | the film's own Chinese lines | Written for the ear to each beat's picture and clip length (about 305 s against the Chinese 311 s), not translated caption by caption. Ours: "never stopping" left out of beat 16 (he rests three beats later); his question "why must it leave us?" (the manuscript's 太阳为什么总要离开我们呢); his death said gently ("Kuafu never rose again", answered by "the sun rose as always"); the forest left unnamed (an English voice reads Deng as "dung"; the Chinese caption keeps 邓林). Independent readings: draft 2 scored 5 5 4 5 5 4 4 4 5, draft 3 scored 4 5 4 4 5 4 4 4 4 (spirit, sources, shape, ending, transitions, voice, music, pictures, audience); both readers' spirit sentences match; draft 4 takes their fixes. |
| `jingwei_zh.txt` | 精卫填海 | 《山海经·北山经》; the last lines quote 陶渊明《读山海经》 | Her wish that the sea take no one else is ours. Left out: later folk dialogues with the sea (20th-century retellings). |
| `red_riding_hood.txt` | Little Red Riding Hood | Grimm, *Rotkäppchen* (1812/1857), with Perrault's red hood (1697) | Milk instead of Grimm's wine. The wolf's end told gently ("never troubled anyone again"). Left out: Grimm's second wolf. |
| `tortoise_and_hare.txt` | The Tortoise and the Hare | Aesop | Already a full retelling (`pw_tortoise_r3`). |

Written by Claude from its own knowledge of these texts, then checked on 2026-12-09 against the originals on Chinese
Wikisource (山海經/海外北經, 大荒北經, 北山經; 列子/湯問篇; 陶淵明 讀《山海經》其十) and D. L. Ashliman's translation of
Grimm's 1857 text (sites.pitt.edu/~dash/grimm026.html): every detail the retellings take from them is there
(后土 → 信 → 夸父; 珥兩黃蛇、把兩黃蛇; 禺谷 in 大荒北經, 隅谷 in 列子; 河、渭; 大澤; 鄧林 彌廣數千里; 發鳩之山 多柘木;
其狀如烏、文首、白喙、赤足; 銜西山之木石，以堙于東海; Grimm's velvet cap, half an hour from the village, three oaks,
the latch, the four questions, scissors instead of shooting, the stones, her vow). Ours, on purpose: the motives, the
red hood, milk, "hug" (Hunt's 1884 word; Ashliman has "grab"), Grandmother "alive and well" (Grimm: hardly able to
breathe), and the wolf's gentle end. 鄧林 as a peach grove is a later commentators' reading, not in these texts.

Free estimates (`python -m paperwing make <custom manifest> --dry-run`, fresh rebuild, before the automatic check):
Kuafu and Jingwei about 8 beats, $7.45 (the current ~200-character texts: about 7 beats, $6.64); Red about 9 beats,
$8.26 (current text: $6.64). The Director condenses long texts, so films usually come in under these.
For the Chinese texts, check 禺谷 (Yúgǔ), 发鸠山 (Fājiū Shān) and 柘树 (zhèshù) by ear, or set them in the
Pronunciation Guide.

## Dramatic film drafts

These are development documents, **not narration texts for `task=story` or executable generation manifests**.
Their runtime comes from acted scenes and the edit, not the speech-length estimator. Owner review and a complete
budget precede paid production.

| Package | Film | Sources and choices | Independent reading |
| --- | --- | --- | --- |
| [Tianmu](tianmu/README.md): Mandarin screenplay, English captions, 90-second pilot plan | 《梦游天姥》, target 12:30; owner approval pending | Li Bai's complete poem checked 2026-12-13 against a [pinned anthology transcription](https://github.com/chinese-poetry/chinese-poetry/blob/b8594f81a89752241442f2ce267d6f66f96704ee/%E5%85%A8%E5%94%90%E8%AF%97/%E5%94%90%E8%AF%97%E4%B8%89%E7%99%BE%E9%A6%96.json). [Adaptation notes](tianmu/ADAPTATION_NOTES.md) list retained imagery, the invented court/friend/host scenes, and omissions. Three poem excerpts are spoken; action and dialogue carry the rest. | Three fresh readers; final scores 5/4/4/5/5/5/4/5/5 (spirit, sources, shape, ending, transitions, voice, music, pictures, audience). Inferred spirit matched. Continuity fixes incorporated; final caption pass included the time-change intertitle. Actual duration, acting, sound and synchronization await rehearsal/animatic. |
