# Story texts

Fuller retellings for a film's story text ("Edit Story & Pronunciation" on the site), for Rebuild From Scratch.
`-f task=story -f film=pw_<name> -f story=paperwing/runs/<file>` (cloud-run.yml) saves one as the film's next
version; pasting it on the site does the same. Each is retold in our own words from public-domain sources (CLAUDE.md, "Stories must be free to use"). A
rebuild sends only this text to the Director, which writes the beats' narration from it.

| File | Film | Sources | Our choices |
|---|---|---|---|
| `kuafu_zh.txt` | 夸父逐日 | 《山海经·海外北经》, 《山海经·大荒北经》, 《列子·汤问》 | The motive (to keep light and warmth for everyone) is ours; the classics give none. 邓林 told as a peach grove (the old gloss). Left out: 应龙 killing Kuafu (another version, too dark). |
| `jingwei_zh.txt` | 精卫填海 | 《山海经·北山经》; the last lines quote 陶渊明《读山海经》 | Her wish that the sea take no one else is ours. Left out: later folk dialogues with the sea (20th-century retellings). |
| `red_riding_hood.txt` | Little Red Riding Hood | Grimm, *Rotkäppchen* (1812/1857), with Perrault's red hood (1697) | Milk instead of Grimm's wine. The wolf's end told gently ("never troubled anyone again"). Left out: Grimm's second wolf. |
| `tortoise_and_hare.txt` | The Tortoise and the Hare | Aesop | Already a full retelling (`pw_tortoise_r3`). |

Free estimates (`python -m paperwing make <custom manifest> --dry-run`, fresh rebuild, before the automatic check):
Kuafu and Jingwei about 8 beats, $7.45 (the current ~200-character texts: about 7 beats, $6.64); Red about 9 beats,
$8.26 (current text: $6.64). The Director condenses long texts, so films usually come in under these.
For the Chinese texts, check 禺谷 (Yúgǔ), 发鸠山 (Fājiū Shān) and 柘树 (zhèshù) by ear, or set them in the
Pronunciation Guide.
