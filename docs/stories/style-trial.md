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
| `gongbi-silk` | the golden silk of the `gongbi` battle, which the owner likes for looking like a real old painting (2026-12-30), with the open faces and firm outlines of `gongbi-bright` | our own `gongbi` pictures | warm golden silk, never a blue sky; white cloud or pale rock behind a figure near the silk's colour; every line sharp |
| `gongbi-bright` | 工笔重彩 for 西游记 (the owner likes the `gongbi` battle, 2026-12-30) | our own `gongbi` pictures | the same painting on fresh pale silk with a cool sky, firmer outlines round the main figures, open eyes: the first set's silk is as dark as Wukong's fur, so he sinks into it at phone size |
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
sheets) gives the deer a new description, a fawn coat with rows of small dapples in eight more colours
(`pw_style_redesign_mural.json`, `pw_style_gpt_redesign_*.json`). It also gave 哪吒 a shaved head with two tied tufts, and
the four sets are drawn that way. **That was a mistake, taken back on 2026-12-30:** the owner prefers the first 哪吒, and the
book agrees (ch. 4, 「總角才遮顖，披毛未蓋肩」, `monkey_king_4.md` F39: two small hair-knots, the hair not yet to the shoulders).
The folder has his first description again. A reader's "reads as a girl" is no reason to leave the book.

Manifests: `paperwing/runs/pw_style_*.json`, each with its own small budget.

## What came of it

Every set was looked at picture by picture (Claude, 2026-12-30). Two rounds of three independent readers (Claude agents
that saw only the pictures): the first scored Gemini's sixteen looks, the second compared the models with the letters
shuffled. The report for the owner is a private page, "画风试验报告". **The owner has not chosen yet.**

Second round, mean of three scores out of 10:

| Look | GPT 2.6 Image | Gemini | Kling Image 4 |
|---|---|---|---|
| puppet | **8.8** | 6.8 | |
| storybook (textured, by hand) | **8.7** | 6.7 | |
| temple (New Year prints, temple walls) | **8.7** | 6.5 | |
| paper-cut | **8.5** | 6.0 | 2.7 |
| shadow-puppet | **8.5** | 7.0 | 2.3 |
| mural (Dunhuang) | **8.0** | 6.8 | 2.7 |
| epic-3d | **8.0** | 7.2 | 3.5 |
| gongbi | 7.5 | 7.7 | 4.0 |
| ink-light | 5.7 | **7.0** | |
| woodcut | 5.5 | **7.3** | |
| ink | 5.3 | 5.3 | drawn too late to score |

First round, the looks only Gemini drew: feature-2d 9, 7, 7; paper (today's look) 6, 8, 8, from readers who may have
known it is ours; suzhou-print 6, 6, 6; ink-comic 6, 5, 5; mist-3d 5, 4, 5.

**Proposed to the owner** (all drawn by GPT 2.6 Image): gongbi-bright for the six Journey to the West films (first proposed
in temple; the owner likes the gongbi battle, 2026-12-30); temple for 哪吒闹海; storybook
for the Grimm and Andersen films except two; gongbi for 精卫填海, 神农尝百草, 伏羲画卦 and 仓颉造字; paper-cut for 爆竹的来历 and
五羊衔谷; puppet for 卖火柴的小女孩 and 坚定的锡兵; mural for 九色鹿; shadow-puppet for 燧人取火. Ink, ink-light and woodcut were
dropped by all three readers of the second round (the owner had asked to keep ink-light: it is their call).

**Faults to expect.** The Monkey King's six arms: of 28 battle pictures counted enlarged, most have four or five hands,
some seven, and only Gemini's shadow puppets have six and nothing else wrong. Count the hands in every picture of 大闹天宫.
GPT puts eyeliner and lipstick on children in the temple look, and its 3-D 女娃 looks like Disney's Moana. A drowning man
with three hands (GPT woodcut and epic-3d). Kling draws the finest materials and light but breaks bodies: a centaur for the
deer, human legs on 精卫, two joined bodies for 哪吒; its ink set is the exception, clean and the best of
the three inks (Claude's view). In nearly every set 精卫 still holds the pebble while the ripples spread.

**The redesign** (`paperwing/runs/styles/cn_redesign/`): the deer worked in all four sets and stays, a fawn deer with rows
of coloured petal dapples instead of a rainbow (nine colours and snow-white antlers, as the sutra has it). Checked against
the sutra afterwards: the brown face and legs made a tenth colour, now the same fawn; and the man sits astride
(「汝可騎我背上，捉我兩角」), where these pictures have him lying along its back. The shaved 哪吒 is dropped: he keeps his fringe, his two hair-knots and his hair cut above the shoulder.

**Cost.** $48.46 in all, the four gongbi sets for 西游记 ($0.36, $0.56 and twice $1.28) and two touch-ups (twice $0.20) included: Gemini $24.17 (474 pictures, by usage), GPT 2.6 Image $17.20 (230, estimated from fal's token
prices, not a bill), Kling $7.09 (78 pictures, list price; $1.79 of it is two runs whose requests were refused, which fal's
page says are not charged). A keyframe cost $0.052 with Gemini, $0.075 with GPT and $0.068 with Kling: GPT adds about $1.4 to
a film.

**Kling's limits for a reference picture:** at least 300 px a side, a width to height ratio of 0.4 to 2.5, 30 MB, ten of them.

**工笔 for 西游记** (`paperwing/runs/styles/xiyou/`, `pw_style_gongbi_bright.json` and `pw_style_gpt_gongbi_bright.json`):
three pictures from the novel, one of each kind the films need: the battle (Part 4), out of the furnace (Part 6, comic
and wild) and under the mountain (Part 7, two faces close). 悟空 and 哪吒 are drawn from what the novel says of them, later
chapters too: 「一身黃毛」 (ch. 75), 「毛臉雷公嘴 … 獠牙向外生」 (ch. 58), a staff of 「丈二長短」 (ch. 5); 哪吒's brocade robe,
breast mirror and flying ribbons (「繡帶舞風飛彩焰，錦袍映日放金花。環絛灼灼攀心鏡，寶甲輝輝襯戰靴」, ch. 51).
Result (experiments `style-gongbi-xiyou`, `style-gpt-gongbi-xiyou`; looked at by Claude only, no blind readers): the look holds in all
three. GPT's battle is right to the last hand: 悟空 six hands on three staffs, 哪吒 six hands with his six weapons. Gemini's shows
five of 悟空's hands. In the picture the owner liked (`style-gpt-gongbi-2`) he has four hands and more than three staffs. At
phone width the pale ground keeps both fighters clear, where the brown silk swallowed 悟空. Not tried: how the fine lines move.

**Golden silk or pale blue** (`paperwing/runs/styles/xiyou-8/`, `pw_style_gpt_xiyou_silk.json` and `pw_style_gpt_xiyou_bright.json`): the
owner likes the golden silk of the first battle and also the pale mountain picture, and asked for both grounds on the same,
and more, scenes, side by side. Eight scenes, one of each kind the six films need: a tiny monkey on a raft in an empty sea,
the iron pillar under the sea, the battle, the hall of Heaven, the peach garden, out of the furnace, the five pillars, under
the mountain. Same words, same six characters, same model for both, at 2048x1152 (the owner found the 1344x768 picture blurred).
Result (`style-gpt-xiyou-silk`, `style-gpt-xiyou-bright`; looked at by Claude only): both battles are right to the last hand and
weapon. Gold is the stronger for Heaven, the treasury, the fight and the furnace, and looks most like an old painting; pale blue
shows the figures best and suits the quiet scenes, but Heaven and the fire lose force. Proposed to the owner: gold for all six
films, and pale blue only for the last part of 五行山, under the mountain. To correct in the real pictures: the pillars are too red
(肉紅), the staffs in battle too short (about three of him), the boots left on in the peach garden, and the gold a little more
orange than the first battle's (200, 146, 81 against about 207, 142, 62). The pale set's character sheets grew mountains and
clouds of their own, which then came back in every scene: a pale film needs sheets on a bare ground first.

**The owner's choice for the battle** (2026-12-30): the first golden-silk picture (`style-gpt-gongbi-2`), not the later one. Asked
only to make it clearer, Claude had it drawn again from new words, and everything in it changed: the ground, the clouds and
hills, and the two designs (yellow fur, bared fangs and an open mouth for 悟空, a wide smile, brocade and a breast mirror for
哪吒). A picture the owner likes is changed in place from now on (`"touch_up"`, `paperwing/touchup.py`), never drawn again.
What was wrong in the picture is put right in place: 悟空 had four hands and more than three staffs, and has six hands on three
staffs now (「六隻手拿著三條棒架住」, ch. 4). Two touch-ups (`style-touch-battle`, `style-touch-battle-2`, three takes each) drew the
missing arms: the first, over one wide area, spoiled his mail and 哪吒's hand; the second, over tight areas, left the outlines of
the staffs it took away. Its third take is finished free from the picture's own pixels (`xiyou-battle/finish.py`): 4.75 % of the
picture changed, every other pixel is the original's. Looked at by Claude only, and not yet tried in motion. The picture, the
original and its two character sheets are in the bucket (`archive/stories/xiyou-battle/`, by `xiyou-battle/archive.sh`).
On golden silk the 西游记 films (the owner's choice of ground is at the end of this file) **start from this picture**, its
`[gongbi]` words and its two sheets, not from `gongbi-silk`.

**By the book** (the owner's wish, 2026-12-30: the yellow fur and the fangs of the mountain picture, `style-gpt-gongbi-xiyou`; and
their question whether his whole costume is the book's). Checked against chapters 2 to 4 (Wikisource): right are the crown with
phoenix wings (鳳翅紫金冠), the golden ring mail (鎖子黃金甲) and the staff (兩頭是兩個金箍，中間乃一段烏鐵). Wrong were the black boots: in
this fight he 「登上步雲鞋」 (ch. 4), the 藕絲步雲履 of ch. 3; 「一對烏靴」 are ch. 2's, before the armour. Our own words asked for the
cloud shoes and the picture model drew boots. The book is silent about what is under the mail here: the red robe and the yellow
sash are ch. 2's (「穿一領紅色衣，勒一條黃絛」), the white trousers ours. Not changed: 「兩耳過肩」 (ch. 4), ears past his shoulders.
Fur, fangs and shoes are put right in place and free (`xiyou-battle/by_the_book.py`; 2.9 % of the picture, nothing else touched):
`archive/stories/xiyou-battle/battle-by-the-book.png`. Looked at by Claude only. The mountain picture's monkey still has a
heavier brow and a broader face than this one: one sheet for all six films, from this picture, settles it, and that sheet needs
the yellow fur and the fangs too (`sheet-wukong.png` has neither; its black boots stay, the owner's choice below).

**The owner's look for 悟空** (2026-12-30, after seeing the version by the book, with a still from the television series): the black
boots back, no fangs, and the crown as the series has it, with plumes. `battle-plumes.png` (`xiyou-battle/plumes.py`) has the
yellow fur, the first picture's own boots and mouths, and two plumes with yellow tufts on each crown; the crown stays purple gold
because Part 3's narration names it so. 3.5 % of the six-hands picture changed, all of it on or above 悟空. The mountain picture
lost its two fangs to match (`mountain-no-fangs.png`, `mountain_mouth.py`, 0.07 %). Free; looked at by Claude only, and not yet
tried in motion. The choices are in
`monkey_king_series.md`, section 3, and go before the book's words there.

**What the owner settled on** (the same day): the fangs back, and the plumes off again. The standard now is `battle-owners-look.png`
(`by_the_book.py --black-boots`: the yellow fur, the small fangs, the black boots, the crown as first drawn; 2.4 % of the six-hands
picture changed) and the mountain picture as it was first drawn (`mountain.png`). The versions with plumes and without fangs stay
in the bucket as tried. **The owner approved it: 「就用现在这版吧」.** His sheet has the same fur and fangs now
(`sheet-wukong-owners-look.png`, `xiyou-battle/sheet.py`; in place, free; sent to the owner, who has not remarked on it).

**The ground, settled by the owner** (2026-12-30, 「可以 就这么定」): the six 西游记 films, Parts 2 to 7, are on **golden silk**
(`[gongbi]`, from `battle-owners-look.png`), and only the time under the mountain at the end of 五行山 is **pale blue**
(`[gongbi-bright]`, from `mountain.png`). Which pictures of Part 7 that is: `monkey_king_7.md`, Places and things. The looks of the
other nineteen films, the picture model and any test in motion are not settled.
