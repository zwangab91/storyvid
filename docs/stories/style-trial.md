# Style trial, 2026-12-30

The owner asked whether painted paper is the best look for batch 2, gave a list of looks to try, and a budget of **$50 for
character sheets and key pictures only** (no clips). This is what was looked at, what is drawn, and what came of it.

## The list, and what each look was read from

"Looked at" means still frames: twelve spread over a whole film where an open copy could be read, else three stills per
trailer or upload that YouTube shows. Nothing was kept, and no frame is ever sent to a picture model.

| `art_style` | the owner's words | looked at | what was taken from it |
|---|---|---|---|
| (none) | 彩纸 | our own films | the control: Paperwing's look as it is |
| `storybook` | 手绘绘本，带纹理 | the 26 video covers of the earlier look at what others post | gouache and crayon grain, shapes from paint, one colour mood |
| `ink-light` | 水墨淡彩, Chinese stories only | old originals (below) | wash, bleeding edges, light colour |
| `gongbi` | 工笔重彩, Chinese stories only | old originals (below) | even fine outline, mineral colour, silk |
| `ink` | 水墨, 《小蝌蚪找妈妈》 | 12 frames of the film; old originals (below) | no outline, solid soft ink shapes, two thirds empty, one small colour accent |
| `puppet` | 木偶, 《神笔》 | 9 stills | carved painted heads, sewn clothes, a small real set, painted sky |
| `paper-cut` | 剪纸, 《金色的海螺》 | 6 stills; 12 frames of 《猴子捞月》 | openwork patterns, flat ground, long-eyed oval faces, a few bold cut shapes |
| `temple` | 年画、庙宇建筑、佛像雕塑, 《大闹天宫》 | 12 frames of the film | flat pure colour in thin outline, misty green and blue skies, scroll clouds, dance-like poses |
| `shadow-puppet` | 皮影 | 9 stills; 12 frames of a modern shadow 《西游记》 | strict profile, stained translucent hide, backlit screen |
| `woodcut` | 版画, read as black-and-white woodcut | nothing found to look at: general knowledge | big black shapes, gouged white lines, one or two flat tints |
| `suzhou-print` | 版画 and 年画, read as an old New Year print | old originals (below) | black key-block line, a few flat inks, ridged water, round pale faces |
| `mural` | 九色鹿: 敦煌壁画 | 12 frames of the 1981 film | flat mineral colour, red-earth or clay plaster, rows of small hills, thin outline |
| `epic-3d` | 《哪吒之魔童降世》《大圣归来》 | 9 and 18 stills | exaggerated sculpted characters, saturated warm light on cool shadow |
| `mist-3d` | 《白蛇：缘起》 | 9 stills | porcelain skin, jade and rose light, misty hills |
| `feature-2d` | 《大鱼海棠》 | 18 stills | clean line and flat colour over deep painted skies, small figures, one red accent |
| `ink-comic` | 《中国奇谭》 (its first film) | 9 stills | thick wobbly line, dusty flat colour, loose green ink landscape. The anthology has several looks; its paper-cut one is near `paper-cut` |

The words are in `paperwing/art_style.toml`: tradition, material and manner of drawing, with no film title, studio or
artist, and none of those films' own character designs. Our characters keep the looks in their `docs/stories/` files.

## The old originals

Twenty Chinese prints and paintings were looked at in the Cleveland Museum of Art's open collection (all CC0, public
domain). Six go to the picture model as models of manner (`paperwing/style_refs/`), cropped to leave out most of the
writing and the mounts:

| file | the work | sent for |
|---|---|---|
| `suzhou-print-river.jpg` | *Fierce Battle at the Red Cliff*, colour woodblock print, 1736–95, 2025.97 | `suzhou-print` |
| `suzhou-print-children.jpg` | *Mother and Sons*, colour woodblock print, 1736–95, 2025.23 | `suzhou-print` |
| `silk-children-at-play.jpg` | *Children at Play*, ink and colour on silk, dated 1508, 1915.110 | `gongbi` |
| `song-ink-pine.jpg` | *Watching the Deer by a Pine Shaded Stream*, ink and light colour on silk, 1127–1279, 1997.88 | `ink-light` |
| `ink-lotus-fish-rock.jpg` | Bada Shanren (八大山人), *Fish and Rocks*, ink on paper, mid- to late 1600s, 1953.247 | `ink` (from round 3) |
| `ink-magpie.jpg` | Muqi (牧溪), *Willow and Magpie*, ink on paper, mid-1200s, 1982.53 | `ink` (from round 3) |

No open copy of an old mural, shadow puppet or paper-cut was found that could be fetched, so those three are asked for in
words alone.

## What is drawn

One set of scenes, so that the pictures can be laid side by side (`paperwing/runs/styles/`): 女娃 and the wave; 炎帝's
torch at night; 精卫 over the sea; 悟空 and 哪吒 with three heads and six arms; the deer of nine colours in the river, and
at evening. Six of the looks also draw two scenes of The Little Match Girl; the Chinese traditions do not.
`nine_colored_deer.md` forbade the Dunhuang look; the owner lifted that on 2026-12-30 ("因为我们是重新画"). The deer keeps
our nine colours, not the 1981 film's white coat.

Six of the looks are also drawn by OpenAI's GPT Image 2.6 (through fal.ai), the owner's idea of 2026-12-30: the same
characters, scenes and words, so that only the picture model differs (`pw_style_gpt_*.json`, about $1 each, estimated).
Then the same six by Kling Image 4, also the owner's idea (`pw_style_kling_*.json`, about $0.90 each).
GPT drew the Chinese media so much closer to the originals that it was given the owner's other five looks too (New
Year and temple, wooden puppets, woodcut, textured picture book, ink with light colour).

Three independent reviewers of the first sixteen sets (each shown the pictures only) found two faults that come from
our own character descriptions and not from any look: the deer's nine colours in broad patches read as a rainbow flag,
and 哪吒 with a fringe and long hair reads as a girl. `styles/cn_redesign` (the battle and the two deer scenes, four
sheets) gives both a new description: a fawn coat with rows of small dapples in eight more colours, and a boy's shaved
head with two tied tufts, as in old Chinese pictures of children (`pw_style_redesign_mural.json`,
`pw_style_gpt_redesign_*.json`).

Manifests: `paperwing/runs/pw_style_*.json`, each with its own small budget ($26.40 in all, at most). Estimated: $9.90.
