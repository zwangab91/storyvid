import type { StoryProject } from '../types/studio';

export const PILOT_COVER_PATHS = {
  caterpillar: '/src/assets/images/pilot_caterpillar_collage_1795424788116.jpg',
  redRidingHood: '/src/assets/images/pilot_red_riding_hood_collage_1795424787023.jpg',
  jingwei: '/src/assets/images/pilot_jingwei_crow_collage_1795700804897.jpg',
  kuafu: '/src/assets/images/pilot_kuafu_collage_1795424786895.jpg',
} as const;

export function createInitialPilotProjects(): StoryProject[] {
  const now = Date.now();

  return [
    {
      id: 'pilot-caterpillar',
      slug: 'very-hungry-caterpillar',
      title: 'The Very Hungry Caterpillar',
      nativeTitle: 'The Very Hungry Caterpillar',
      subtitle: 'Reference benchmark — moonlit egg to painted butterfly',
      language: 'en',
      isPilot: true,
      coverImage: PILOT_COVER_PATHS.caterpillar,
      sourceText:
        'In the light of the moon a little egg lay on a big green leaf. One Sunday morning the warm sun came up and—pop!—out of the egg came a tiny and very hungry caterpillar. He started to look for some food. Across the week he nibbled straight through a crisp red apple, sweet green pears, purple plums, ripe strawberries, and bright oranges, growing bigger with every bite. At last he nibbled through one nice fresh green leaf, felt much better, and built a small cozy house called a cocoon around himself. After two quiet weeks, he nibbled a hole, pushed his way out, and unfolded into a magnificent painted butterfly.',
      voiceName: 'Kore',
      imageQuality: 'high',
      videoClipDuration: 'auto',
      styleProfile: {
        paperTexture: 'rich-acrylic',
        edgeStyle: 'crisp-scissor',
        backdropStyle: 'archival-cream',
        characterBible:
          'A cheerful segmented caterpillar made from overlapping oval cutouts of hand-painted emerald, lime, and moss green acrylic tissue paper with subtle yellow sponge dots, six tiny black cutout feet, a bright crimson-red circular head, yellow-rimmed emerald oval eyes, a tiny green nose dot, and two slender purple paper antennae.',
        palette: [
          { name: 'Crimson Head', hex: '#D63A2A', usage: 'Caterpillar head, apple, and butterfly accents' },
          { name: 'Orchard Emerald', hex: '#2E8B57', usage: 'Segmented body ovals and large garden leaf' },
          { name: 'Cadmium Sun', hex: '#F2B705', usage: 'Radiant sun rays, eye rings, and warm highlights' },
          { name: 'Midnight Indigo', hex: '#1E2A4A', usage: 'Opening moonlit night sky paper wash' },
          { name: 'Plum Violet', hex: '#7A3E82', usage: 'Antennae, fruit shadows, and wing ornaments' },
        ],
        styleNotes:
          'Preserve clean edge-to-edge full-bleed archival cream paper in daylight scenes, bold sponge-stamped acrylic grain, translucent overlapping tissue strips, and clean punched circular holes in fruit cutouts.',
      },
      characters: [
        {
          id: 'caterpillar',
          name: 'The Hungry Caterpillar',
          role: 'Main protagonist',
          description:
            'A cheerful segmented caterpillar made from overlapping oval cutouts of hand-painted emerald, lime, and moss green acrylic tissue paper with subtle yellow sponge dots, six tiny black cutout feet, a bright crimson-red circular head, yellow-rimmed emerald oval eyes, a tiny green nose dot, and two slender purple paper antennae.',
          referenceSheetStatus: 'idle',
        },
        {
          id: 'butterfly',
          name: 'Painted Butterfly',
          role: 'Transformed finale form',
          description:
            'A magnificent symmetrical giant butterfly with expansive wings assembled from dozens of vibrant overlapping acrylic tissue-paper cutouts in vermilion, turquoise, cadmium yellow, magenta, indigo, and emerald with visible brushstrokes and scalloped scissor-cut edges.',
          referenceSheetStatus: 'idle',
        },
      ],
      referenceSheetStatus: 'idle',
      musicPrompt:
        'Gentle acoustic children storybook chamber score inspired by The Very Hungry Caterpillar animated film, playful wooden glockenspiel, soft pizzicato strings, warm clarinet melody, light rhythmic charm, no vocals, 30 seconds loopable.',
      musicCues: {
        'heroic-warm': {
          prompt:
            'Gentle acoustic children storybook chamber score with playful wooden glockenspiel, soft pizzicato strings, and warm clarinet melody, light curious charm, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'somber-tense': {
          prompt:
            'Quiet, hushed evening storybook chamber variation with gentle solo clarinet, warm muted cello lullaby pulse, and soft harp harmonics for moonlit rest and cocoon slumber, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'joyful-finale': {
          prompt:
            'Radiant, blooming storybook acoustic chamber finale with soaring warm flute, shimmering glockenspiel arpeggios, and bright gentle strings celebrating the butterfly unfolding its wings, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
      },
      musicStatus: 'idle',
      musicVolume: 0.28,
      captionMode: 'bilingual',
      updatedAt: now,
      scenes: [
        {
          id: 'cat-s1',
          index: 1,
          title: 'Moonlight on the Leaf',
          narrationText: 'In the soft light of the moon, a tiny pearl-white egg rested quietly upon a broad green leaf.',
          translationText: '在柔和的月光下，一颗小小的珍珠白卵静静地躺在一片宽大的绿叶上。',
          visualPrompt:
            'A broad hand-painted emerald and lime green tissue-paper leaf resting on a dark textured indigo and cobalt acrylic night-sky paper backdrop, a single tiny cream-white oval paper egg glowing softly at the center of the leaf, a smiling crescent moon cut from pale yellow painted tissue paper in the upper corner.',
          motionPrompt:
            'Gentle 2D paper-cutout stop-motion animation: the broad green leaf sways delicately in a soft night breeze while tiny painted paper stars twinkle and the little egg gently shimmers.',
          backgroundTone: 'moonlit-indigo',
          musicMood: 'somber-tense',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 6,
          keyframeImage: PILOT_COVER_PATHS.caterpillar,
          keyframeStatus: 'ready',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'cat-s2',
          index: 2,
          title: 'Sunday Morning Sun',
          narrationText: 'One Sunday morning the warm golden sun rose high, and pop! Out of the egg wriggled a tiny, very hungry caterpillar.',
          translationText: '一个星期天的早晨，温暖的金色太阳高高升起，“啵”的一声，卵里钻出一条又小又饿的毛毛虫。',
          visualPrompt:
            'A radiant oversized sun crafted from layered cadmium-yellow, orange, and crimson brushed tissue-paper strips shining over a clean cream-white paper sky, while a tiny green-and-red segmented paper caterpillar lifts its red head curiously from a speckled green leaf below.',
          motionPrompt:
            'Gentle 2D paper-cutout stop-motion: radiating painted sunbeams slowly rotate like cut paper strips while the tiny caterpillar arches its segmented green body and wiggles its purple antennae.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['caterpillar'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'cat-s3',
          index: 3,
          title: 'Feast Through the Orchard',
          narrationText: 'Day after day he munched straight through a glossy red apple, sweet green pears, and juicy purple plums, leaving neat round holes behind.',
          translationText: '一天又一天，他啃穿了红苹果、甜绿梨和多汁的紫李子，留下一个个整齐的小圆洞。',
          visualPrompt:
            'A joyful horizontal lineup on clean archival cream-white paper featuring a hand-painted vermilion apple, two dappled chartreuse pears, and three rich violet plums—each cut from layered acrylic tissue paper with a neat circular hole punched through—as the green segmented caterpillar with its crimson head crawls cheerfully through the fruit.',
          motionPrompt:
            'Playful 2D paper-cutout stop-motion animation: the caterpillar inches steadily from left to right across the white page, popping its red head through the circular apple hole while cut-paper leaves bounce softly.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['caterpillar'],
          referenceMode: 'full',
          durationSec: 7,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'cat-s4',
          index: 4,
          title: 'The Cozy Cocoon',
          narrationText: 'Now plump and full after nibbling one fresh green leaf, he spun a warm earthy cocoon around himself and slept peacefully.',
          translationText: '啃完一片鲜嫩的绿叶后，他又胖又饱，为自己织了一个温暖的棕色茧，安静地睡着了。',
          visualPrompt:
            'A sturdy brown wood-grain painted tissue-paper twig stretching across clean archival cream-white paper, holding an oval cocoon crafted from layered burnt-umber, ochre, and raw-sienna combed tissue-paper strips surrounded by a few scalloped emerald leaves.',
          motionPrompt:
            'Calm 2D paper-cutout animation: the textured brown cocoon gently sways beneath the painted paper branch while subtle sunlight dapples shift softly across the cream paper background.',
          backgroundTone: 'daylight-paper',
          musicMood: 'somber-tense',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'cat-s5',
          index: 5,
          title: 'Wings of Painted Paper',
          narrationText: 'Two weeks later he pushed his way out—and spread two magnificent wings of crimson, turquoise, marigold, and violet!',
          translationText: '两周以后，他钻了出来，展开一对由绯红、青绿、金黄与紫罗兰绘成的绚丽彩翼！',
          visualPrompt:
            'A breathtaking, symmetrical giant butterfly filling a clean archival cream-white paper frame, its expansive wings assembled from dozens of vibrant overlapping acrylic tissue-paper cutouts in vermilion, turquoise, cadmium yellow, magenta, indigo, and emerald with visible brushstrokes and scalloped scissor-cut edges.',
          motionPrompt:
            'Graceful 2D tissue-paper cutout animation: the magnificent colorful butterfly slowly opens and flutters its layered painted paper wings upward across the bright cream-white page.',
          backgroundTone: 'daylight-paper',
          musicMood: 'joyful-finale',
          characterIds: ['butterfly'],
          referenceMode: 'full',
          durationSec: 7,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
      ],
    },
    {
      id: 'pilot-red-riding-hood',
      slug: 'little-red-riding-hood',
      title: 'Little Red Riding Hood',
      nativeTitle: 'Little Red Riding Hood',
      subtitle: 'Grimm fable — scarlet cloak, pine forest & cottage',
      language: 'en',
      isPilot: true,
      coverImage: PILOT_COVER_PATHS.redRidingHood,
      sourceText:
        'Once upon a time a cheerful little girl wore a bright scarlet hooded cloak stitched by her grandmother. One sunny morning her mother packed a woven basket of warm bread and honey for Grandmother’s woodland cottage. Along the winding pine path, Red Riding Hood met a clever grey wolf who raced ahead to the cottage. Reaching the porch, Red Riding Hood noticed Grandmother’s surprisingly large ears, bright eyes, and wide smile—just in time for a kind woodcutter passing by to chase the mischievous wolf back into the deep forest, leaving Grandmother and Red Riding Hood to share tea and cakes together.',
      voiceName: 'Zephyr',
      imageQuality: 'high',
      videoClipDuration: 'auto',
      styleProfile: {
        paperTexture: 'rich-acrylic',
        edgeStyle: 'crisp-scissor',
        backdropStyle: 'archival-cream',
        characterBible:
          'Little Red Riding Hood constructed from layered scarlet and vermilion hand-painted tissue-paper cloak triangles, warm peach paper face in profile, chestnut cutout hair, ochre woven paper basket, and brown boots. The Wolf built from jagged slate-grey, charcoal, and cream sponge-textured paper cutouts with bright amber oval eyes.',
        palette: [
          { name: 'Scarlet Cloak', hex: '#CF2F24', usage: 'Red Riding Hood cloak and woodland berries' },
          { name: 'Pine Forest', hex: '#1F5C4A', usage: 'Layered triangular evergreen trees' },
          { name: 'Basket Ochre', hex: '#D99B26', usage: 'Woven basket, cottage roof, and sunbeams' },
          { name: 'Wolf Slate', hex: '#4B5563', usage: 'Playful storybook wolf fur cutouts' },
          { name: 'Meadow Moss', hex: '#6B8E23', usage: 'Forest floor path and ferns' },
        ],
        styleNotes:
          'Keep the tone charming and storybook-friendly rather than scary, using tall layered triangular painted-paper pines, translucent yellow tissue sunbeams, and crisp matte cream-white negative space.',
      },
      characters: [
        {
          id: 'red-riding-hood',
          name: 'Little Red Riding Hood',
          role: 'Main protagonist',
          description:
            'Cheerful 8-year-old girl constructed from layered scarlet and vermilion hand-painted tissue-paper hooded cloak triangles, warm peach paper face with rosy cheeks, chestnut shoulder-length cutout hair peeking from her hood, golden-ochre woven paper basket, and brown cutout boots.',
          referenceSheetStatus: 'idle',
        },
        {
          id: 'wolf',
          name: 'The Grey Wolf',
          role: 'Clever woodland trickster',
          description:
            'Playful folkloric wolf built from jagged slate-grey, charcoal, and cream sponge-textured paper cutouts with long pointed cutout ears, expressive bright amber oval eyes, slender snout, and bushy brushstroke tail.',
          referenceSheetStatus: 'idle',
        },
        {
          id: 'grandmother',
          name: 'Grandmother',
          role: 'Kind woodland elder',
          description:
            'Warm smiling elderly grandmother crafted from soft silver-white cutout hair in a neat bun, round wire-rimmed paper spectacles, a lavender hand-painted tissue-paper knitted shawl, and a cream lace apron.',
          referenceSheetStatus: 'idle',
        },
      ],
      referenceSheetStatus: 'idle',
      musicPrompt:
        'Charming European fairytale acoustic chamber music, gentle flute melody with light harp arpeggios, soft pizzicato cello footsteps, warm whimsical storybook mood, no vocals, 30 seconds loopable.',
      musicCues: {
        'heroic-warm': {
          prompt:
            'Charming European fairytale acoustic chamber music, gentle flute melody with light harp arpeggios and soft pizzicato cello footsteps, warm whimsical storybook stroll, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'somber-tense': {
          prompt:
            'Playfully mysterious minor-key fairytale chamber cue with tiptoeing bassoon and pizzicato cello, hushed woodland flute suspense for the clever wolf encounter, storybook-friendly and restrained, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'joyful-finale': {
          prompt:
            'Warm, sunny European fairytale acoustic chamber finale with bright dancing flute, joyful harp flourishes, and cozy strings celebrating tea and cakes together, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
      },
      musicStatus: 'idle',
      musicVolume: 0.28,
      captionMode: 'bilingual',
      updatedAt: now - 1000,
      scenes: [
        {
          id: 'rrh-s1',
          index: 1,
          title: 'The Scarlet Cloak & Basket',
          narrationText: 'With a bright scarlet cloak on her shoulders and a basket of honey bread in hand, Little Red Riding Hood stepped onto the woodland path.',
          translationText: '披着鲜红的斗篷，提着装满蜂蜜面包的竹篮，小红帽踏上了林间小路。',
          visualPrompt:
            'Little Red Riding Hood in a layered crimson painted tissue-paper hooded cloak carrying a golden-ochre paper basket along a winding earth-toned paper path framed by tall textured evergreen pine trees and tiny cut-paper wildflowers on clean archival cream-white paper.',
          motionPrompt:
            'Gentle 2D paper-cutout animation: Red Riding Hood walks briskly along the winding paper path with her basket swinging lightly while tall cut-paper pine trees sway in dappled yellow tissue sunlight.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['red-riding-hood'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeImage: PILOT_COVER_PATHS.redRidingHood,
          keyframeStatus: 'ready',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'rrh-s2',
          index: 2,
          title: 'Meeting Beneath the Pines',
          narrationText: 'From behind a tall spruce stepped a curious grey wolf, bowing low as he asked where the sweet-smelling basket was bound.',
          translationText: '一只好奇的灰狼从高大的云杉树后走出来，深深鞠躬，问她这只香气扑鼻的篮子要送到哪里去。',
          visualPrompt:
            'In a sunlit clearing of layered dark-teal and moss-green painted tissue-paper pines on clean cream paper, Red Riding Hood in her scarlet cloak stands opposite a stylized folkloric slate-grey tissue-paper wolf with expressive amber oval eyes and spiky brushstroke fur cutouts.',
          motionPrompt:
            '2D cutout stop-motion animation: the painted paper wolf leans forward with twitching cutout ears and wagging tail while Red Riding Hood gestures cheerfully toward her basket.',
          backgroundTone: 'daylight-paper',
          musicMood: 'somber-tense',
          characterIds: ['red-riding-hood', 'wolf'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'rrh-s3',
          index: 3,
          title: 'The Cottage in the Clearing',
          narrationText: 'At the edge of the mossy glen stood Grandmother’s timber cottage, with golden windowpanes and smoke curling into the morning sky.',
          translationText: '在长满青苔的林间空地尽头，坐落着外婆的木屋，金色窗棂闪亮，炊烟袅袅升向晨空。',
          visualPrompt:
            'A charming storybook cottage assembled from warm sienna wood-grain tissue paper, a scalloped terracotta shingle roof, bright yellow cut-paper windows, and curling grey-white translucent tissue chimney smoke, nestled among cut-paper wildflowers on clean archival cream paper.',
          motionPrompt:
            'Gentle 2D paper-cutout animation: translucent tissue-paper curls of chimney smoke drift slowly upward while wildflowers nod along the cottage garden path.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'rrh-s4',
          index: 4,
          title: 'What Big Ears You Have',
          narrationText: 'Inside the quilt-lined room, Red Riding Hood tilted her head at the tall pointed ears poking out from Grandmother’s lace bonnet.',
          translationText: '走进铺着拼布被子的房间，小红帽歪着头，打量着外婆蕾丝睡帽下露出的尖尖大耳朵。',
          visualPrompt:
            'A playful flat 2D tissue-paper collage interior showing a patchwork quilt bed made of colorful painted paper squares, the slate-grey wolf hilariously wearing a ruffled white cut-paper bonnet and round spectacles, while Red Riding Hood leans forward curiously in her bright scarlet cloak.',
          motionPrompt:
            'Playful 2D paper-cutout stop-motion: the wolf’s oversized cut-paper ears wiggle beneath the ruffled bonnet as Red Riding Hood steps closer with wide surprised eyes.',
          backgroundTone: 'daylight-paper',
          musicMood: 'somber-tense',
          characterIds: ['red-riding-hood', 'wolf'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'rrh-s5',
          index: 5,
          title: 'Tea & Cakes Together',
          narrationText: 'With the mischievous wolf sent scurrying back to the woods by a friendly woodcutter, Grandmother and Red Riding Hood laughed over warm tea and honey bread.',
          translationText: '善良的伐木工把调皮的灰狼赶回森林后，外婆和小红帽欢笑着一起享用热茶和蜂蜜面包。',
          visualPrompt:
            'A joyful celebratory 2D tissue-paper collage on clean cream paper: Grandmother in a soft lavender shawl, Red Riding Hood in her scarlet cloak, and a smiling woodcutter gathered around a painted ochre table topped with a bright turquoise teapot, steaming cups, and golden honey bread slices.',
          motionPrompt:
            'Warm 2D paper-cutout animation: delicate paper-cut wisps of steam rise from the turquoise teapot while characters nod happily and colorful paper butterflies flutter near the open window.',
          backgroundTone: 'daylight-paper',
          musicMood: 'joyful-finale',
          characterIds: ['red-riding-hood', 'grandmother'],
          referenceMode: 'full',
          durationSec: 7,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
      ],
    },
    {
      id: 'pilot-jingwei',
      slug: 'jingwei-fills-the-sea',
      title: 'Jingwei Fills the Sea',
      nativeTitle: '精卫填海',
      subtitle: 'Chinese myth — crow-like patterned bird with white beak & red feet',
      language: 'zh',
      isPilot: true,
      coverImage: PILOT_COVER_PATHS.jingwei,
      sourceText:
        '《山海经·北山经》记载：炎帝的小女儿女娃非常喜爱大海。有一天，她去东海游玩，不幸溺水再也没有回来。女娃化作一只居住在发鸠山上的小鸟，名叫“精卫”——它形似乌鸦，头上有精致的花纹，长着洁白的尖喙和赤红的双足（其状如乌，文首，白喙，赤足），常发出清脆的“精卫、精卫”鸣声。为了不让东海再吞噬生灵，精卫每日飞往西山，用白喙衔起树枝与小石子，飞越辽阔海面投进东海。无论风浪多大，它始终振翅不息，立志将东海填平。',
      voiceName: 'Kore',
      imageQuality: 'high',
      videoClipDuration: 'auto',
      styleProfile: {
        paperTexture: 'rich-acrylic',
        edgeStyle: 'crisp-scissor',
        backdropStyle: 'archival-cream',
        characterBible:
          'Faithful to the Classic of Mountains and Seas ("shaped like a crow, patterned head, white beak, red feet"): Jingwei is a noble crow-shaped mythical bird built from layered hand-painted acrylic tissue-paper cutouts—sleek ink-black, deep charcoal, and midnight-indigo crow body, wings, and tail feathers with subtle sponge mottling; an ornate patterned head decorated with cream, golden-ochre, and umber geometric feather markings; a crisp pure ivory-white pointed beak (NEVER red); an expressive dark round eye; and vivid cinnabar-red feet and talons carrying a brown cut-paper twig and speckled pebble.',
        palette: [
          { name: 'Raven Ink', hex: '#1F2430', usage: 'Crow-like body, wings, and tail feathers' },
          { name: 'Ivory Beak & Crown', hex: '#F3EEE4', usage: 'Pure white pointed beak and patterned head markings' },
          { name: 'Cinnabar Talons', hex: '#D63A2A', usage: 'Vivid red feet/claws and Nüwa’s robe accents' },
          { name: 'Eastern Sea Indigo', hex: '#1B498A', usage: 'Layered comb-textured ocean waves' },
          { name: 'West Mountain Sienna', hex: '#B85D2A', usage: 'Distant Fajiu/West Mountain ridges, twigs, and pebbles' },
        ],
        styleNotes:
          'Blend Eric Carle’s unmistakable acrylic-painted tissue-paper collage craft with classical Chinese mountain-and-sea minimalism: sweeping blue comb-textured paper waves, warm sienna mountain silhouettes, layered sponge-mottled textures, and open archival cream-white sky space.',
      },
      characters: [
        {
          id: 'nuwa-girl',
          name: 'Nüwa (Young Girl · 女娃)',
          role: 'Pre-transformation human protagonist',
          description:
            'Nine-year-old ancient Chinese girl crafted from flat hand-painted tissue-paper cutouts: round cheerful warm-peach paper face, dark ink-black hair strictly tied in two neat high double hair buns secured with bright cinnabar-red paper ribbons (NEVER loose hair), wearing a flowing terracotta-red and golden-ochre traditional long-sleeved tunic over an off-white pleated skirt and cloth sandals.',
          referenceSheetStatus: 'idle',
        },
        {
          id: 'jingwei-bird',
          name: 'Jingwei Bird (精卫鸟)',
          role: 'Reborn mythical crow-like bird',
          description:
            'Faithful to the Classic of Mountains and Seas ("shaped like a crow, patterned head, white beak, red feet"): a noble crow-shaped mythical bird built from layered hand-painted acrylic tissue-paper cutouts—sleek ink-black, deep charcoal, and midnight-indigo crow body, wings, and tail feathers with subtle sponge mottling; an ornate patterned head decorated with cream, golden-ochre, and umber geometric feather markings; a crisp pure ivory-white pointed beak (NEVER red); an expressive dark round eye; and vivid cinnabar-red feet and talons carrying a brown cut-paper twig and speckled pebble.',
          referenceSheetStatus: 'idle',
        },
      ],
      referenceSheetStatus: 'idle',
      musicPrompt:
        'Poetic gentle storybook acoustic chamber piece blending delicate Chinese guzheng plucks, warm bamboo flute, and soft wooden glockenspiel, hopeful and resilient lullaby mood, no vocals, 30 seconds loopable.',
      musicCues: {
        'heroic-warm': {
          prompt:
            'Poetic storybook acoustic chamber score blending delicate Chinese guzheng plucks, warm bamboo flute, and gentle chamber strings, luminous coastal wonder and steady determination, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'somber-tense': {
          prompt:
            'Poignant, hushed Chinese myth acoustic chamber cue with slow mournful bamboo flute, deep sustained cello swells, and sparse reverberant guzheng notes evoking stormy ocean waves and quiet sorrow, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'joyful-finale': {
          prompt:
            'Uplifting, resolute poetic chamber finale with soaring bamboo flute, cascading bright guzheng harmonics, and shimmering wooden glockenspiel honoring unwavering courage over the sea, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
      },
      musicStatus: 'idle',
      musicVolume: 0.28,
      captionMode: 'bilingual',
      updatedAt: now - 2000,
      scenes: [
        {
          id: 'jw-s1',
          index: 1,
          title: '东海上的小船 · Boat on the Eastern Sea',
          narrationText: '很久很久以前，炎帝的小女儿女娃非常喜爱波光粼粼的大海，乘着一叶小舟驶向宽广的东海。',
          translationText: 'Long ago, Emperor Yan’s young daughter Nüwa loved the sparkling ocean and sailed a small boat onto the vast Eastern Sea.',
          visualPrompt:
            'A poetic 2D hand-painted tissue-paper collage on clean cream-white paper sky: young Nüwa in a flowing vermilion and golden-ochre cut-paper robe sailing a crescent painted-wood paper boat over calm layered cerulean and turquoise brushstroke ocean waves.',
          motionPrompt:
            'Gentle 2D paper-cutout animation: the crescent paper boat bobs softly across layered turquoise brushed-paper waves while a warm golden tissue-paper sun glows in the cream sky.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['nuwa-girl'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'jw-s2',
          index: 2,
          title: '狂风与巨浪 · The Rising Storm',
          narrationText: '忽然间乌云密布，狂风卷起层层深蓝色的巨浪，将小小的木船吞没在汹涌的波涛之中。',
          translationText: 'Suddenly dark clouds gathered, and fierce winds raised towering indigo waves that swallowed the little wooden boat.',
          visualPrompt:
            'Dramatic yet picture-book friendly Eric Carle tissue-paper collage: curling multi-layered waves of deep indigo, Prussian blue, and white-foamed acrylic tissue paper rising steeply against swirled charcoal-blue storm cloud cutouts, with a tiny tilted wooden paper boat cresting the wave.',
          motionPrompt:
            'Expressive 2D paper-cutout stop-motion: layered indigo painted-paper waves surge and curl in rhythmic stepped motion while textured paper clouds drift swiftly across the sky.',
          backgroundTone: 'moonlit-indigo',
          musicMood: 'somber-tense',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'jw-s3',
          index: 3,
          title: '化作精卫鸟 · Reborn as Jingwei',
          narrationText: '女娃化作一只形似乌鸦的精卫鸟——头有花纹、白喙赤足，展翅飞向天空。',
          translationText: 'Nüwa was reborn as the crow-like Jingwei bird—patterned crown, white beak, and red feet—soaring into the sky.',
          visualPrompt:
            'Close-up hero portrait in hand-painted acrylic tissue-paper collage on clean cream archival paper: the crow-shaped mythical Jingwei bird spreading wide layered ink-black, charcoal, and midnight-indigo painted paper wings, with ornate cream-and-ochre geometric patterned head feathers, a crisp pure ivory-white pointed beak, and vivid cinnabar-red feet rising above gentle blue waves.',
          motionPrompt:
            'Graceful 2D tissue-paper cutout animation: the crow-shaped Jingwei bird unfurls its dark textured cut-paper wings, lifting upward with gentle rhythmic wingbeats and tucked crimson talons against bright cream paper.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['jingwei-bird'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'jw-s4',
          index: 4,
          title: '西山衔木石 · Twigs from West Mountain',
          narrationText: '她飞往遥远的西山，小心翼翼地用洁白的尖喙衔起细树枝和花纹小石子，准备飞回东海。',
          translationText: 'She flew to distant West Mountain, carefully gathering slender twigs and speckled pebbles in her pure white beak to carry back to the sea.',
          visualPrompt:
            'Layered burnt-sienna, terracotta, and olive-green painted tissue-paper mountain peaks on clean archival cream paper, where the crow-shaped Jingwei bird (dark ink-black and indigo layered tissue wings, ornate cream-and-gold patterned head, crisp ivory-white pointed beak, and bright cinnabar-red feet) perches beside a stylized pine branch, delicately picking up a cut-paper brown twig and speckled pebble in its white beak.',
          motionPrompt:
            'Charming 2D cutout stop-motion: Jingwei hops lightly on her bright red talons along the painted sienna mountain ridge, tilts her patterned head, and lifts a cut-paper twig and speckled stone into her ivory-white beak.',
          backgroundTone: 'daylight-paper',
          musicMood: 'heroic-warm',
          characterIds: ['jingwei-bird'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'jw-s5',
          index: 5,
          title: '矢志填东海 · Never Giving Up',
          narrationText: '日复一日，白喙赤足的精卫鸟迎风飞翔，将木枝与石子投入东海，永不放弃。',
          translationText: 'Day after day, the white-beaked, red-footed Jingwei braved the wind, dropping twigs and pebbles into the Eastern Sea.',
          visualPrompt:
            'A courageous crow-shaped Jingwei bird with layered ink-black, charcoal, and midnight-blue painted tissue-paper wings, ornate cream-and-gold patterned head feathers, a crisp ivory-white pointed beak, and vivid cinnabar-red talons soaring steadily above rolling cobalt and indigo painted tissue-paper ocean waves while carrying a brown twig and speckled pebble, distant burnt-sienna West Mountain on the horizon against crisp archival cream sky.',
          motionPrompt:
            'Inspiring 2D tissue-paper cutout animation: Jingwei glides steadily across the frame with rhythmic painted-paper wingbeats as rolling indigo paper waves shimmer below and a tiny pebble drops toward the sea.',
          backgroundTone: 'daylight-paper',
          musicMood: 'joyful-finale',
          characterIds: ['jingwei-bird'],
          referenceMode: 'full',
          durationSec: 7,
          keyframeImage: PILOT_COVER_PATHS.jingwei,
          keyframeStatus: 'ready',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
      ],
    },
    {
      id: 'pilot-kuafu',
      slug: 'kuafu-chases-the-sun',
      title: 'Kuafu Chases the Sun',
      nativeTitle: '夸父逐日',
      subtitle: 'Chinese myth — racing the blazing sun into a peach grove',
      language: 'zh',
      isPilot: true,
      coverImage: PILOT_COVER_PATHS.kuafu,
      sourceText:
        '远古时候，北方住着一位身材高大、心地善良的巨人夸父。他看见太阳每天东升西落，让大地陷入寒冷的黑夜，便决心追上太阳，把光明永远留给人们。夸父手握木杖，迈开大步跨过层层高山与峡谷，一路迎着炽热的金光向西奔跑。跑得口渴难耐时，他一口气喝干了奔腾的黄河与渭河，仍未解渴，便继续向北方大泽前行。最终夸父力竭倒下，但他手中落地的木杖化作了一片繁茂绚丽的桃林，四季常绿、硕果累累，为后来所有的旅人遮风挡雨、带来甘甜与希望。',
      voiceName: 'Charon',
      imageQuality: 'high',
      videoClipDuration: 'auto',
      styleProfile: {
        paperTexture: 'rich-acrylic',
        edgeStyle: 'crisp-scissor',
        backdropStyle: 'archival-cream',
        characterBible:
          'Kuafu is a heroic, youthful-prime folkloric giant (always clean-shaven with smooth jawline, dark expressive eyes, bold black brows—never a beard, mustache, goatee, stubble, or elderly wrinkles) crafted from layered terracotta-sienna, burnt-umber, and indigo hand-painted tissue paper with thick wild dark-indigo cut-paper hair, a draped ochre tunic, and a tall wood-grain painted staff. The Sun is an oversized blazing disc of layered vermilion, tangerine, and cadmium-yellow painted tissue-paper strips.',
        palette: [
          { name: 'Blazing Vermilion', hex: '#E04322', usage: 'Oversized radiant sun core and rays' },
          { name: 'Solar Marigold', hex: '#F5B700', usage: 'Sunbeams and warm sky reflections' },
          { name: 'Giant Terracotta', hex: '#B85D3B', usage: 'Kuafu silhouette and desert hills' },
          { name: 'River Cerulean', hex: '#2874A6', usage: 'Sweeping Yellow and Wei River ribbons' },
          { name: 'Peach Blossom Pink', hex: '#E87A90', usage: 'Final blooming peach orchard petals' },
        ],
        styleNotes:
          'Bold Eric Carle painted tissue-paper landscape motifs: layered jagged mountain peaks in olive and umber, dramatic radiating cut-paper sun strips, swirling blue tissue river bands, and a joyful pastel-pink and emerald peach-grove finale.',
      },
      characters: [
        {
          id: 'kuafu',
          name: 'Kuafu (巨人夸父)',
          role: 'Heroic folkloric giant',
          description:
            'Heroic, youthful-prime folkloric giant (always clean-shaven with smooth jawline, dark expressive eyes, bold black brows—never a beard, mustache, goatee, stubble, or elderly wrinkles) crafted from layered terracotta-sienna, burnt-umber, and indigo hand-painted tissue paper with thick wild dark-indigo cut-paper hair, a draped ochre tunic, and a tall wood-grain painted staff.',
          referenceSheetStatus: 'idle',
        },
      ],
      referenceSheetStatus: 'idle',
      musicPrompt:
        'Uplifting cinematic storybook acoustic chamber score with light frame drum pulse, resonant Chinese guzheng, warm woodwinds, and bright glockenspiel finale, adventurous yet gentle picture-book tone, no vocals, 30 seconds loopable.',
      musicCues: {
        'heroic-warm': {
          prompt:
            'Adventurous storybook acoustic chamber score with resonant Chinese guzheng, warm bamboo flute, and light steady frame drum pulse capturing Kuafu striding heroically across ancient mountains, soft dynamics under narration, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'somber-tense': {
          prompt:
            'Hushed, deeply poignant Chinese myth acoustic chamber cue with slow sorrowful bamboo flute, sparse low guzheng notes, and gentle sustained cello expressing parched exhaustion and noble sacrifice at dusk, zero upbeat percussion, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
        'joyful-finale': {
          prompt:
            'Warm, radiant, blooming Chinese storybook acoustic finale with delicate shimmering guzheng arpeggios, peaceful bamboo flute, and gentle glockenspiel celebrating the blossoming peach grove and enduring hope, no vocals, 30 seconds loopable.',
          status: 'idle',
        },
      },
      musicStatus: 'idle',
      musicVolume: 0.28,
      captionMode: 'bilingual',
      updatedAt: now - 3000,
      scenes: [
        {
          id: 'kf-s1',
          index: 1,
          title: '誓留光明 · Vow to Keep the Light',
          narrationText: '远古群山间住着善良的巨人夸父，他望着西沉的红日，立志追上太阳留住光明。',
          translationText: 'Among ancient peaks lived the kind giant Kuafu, who vowed to chase the setting sun and keep its light on earth.',
          visualPrompt:
            'A noble folkloric giant crafted from terracotta, indigo, and ochre painted tissue paper standing atop layered olive-green mountain peaks holding a textured wooden staff, gazing determinedly toward a glowing orange-and-gold cut-paper sun on the horizon against crisp archival cream paper.',
          motionPrompt:
            'Start: Kuafu stands tall on the olive ridge gazing westward. Middle: He raises his wooden staff high overhead with both jointed arms as his dark cut-paper hair whips in the wind. End: The blazing layered sun pulses brighter on the horizon as he leans forward into a launch stance.',
          backgroundTone: 'warm-dusk',
          musicMood: 'heroic-warm',
          characterIds: ['kuafu'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'kf-s2',
          index: 2,
          title: '跨山逐日 · Striding Across the Peaks',
          narrationText: '夸父手握木杖，迈开大步飞跃一座又一座高山，迎着万丈光芒向着火红的太阳奋力奔跑！',
          translationText: 'Staff in hand, Kuafu leaped across towering mountain peaks, racing headlong into the golden rays toward the blazing sun!',
          visualPrompt:
            'Heroic clean-shaven giant Kuafu in terracotta and indigo painted tissue-paper cutouts striding energetically across stylized jagged olive-green and umber cut-paper mountain peaks holding a textured wooden staff, chasing a magnificent oversized sun built from radiating vermilion, tangerine, and yellow painted tissue-paper strips against a full-bleed warm sunset-wash paper sky.',
          motionPrompt:
            'Start: Kuafu pushes off the left peak with his bent front knee and swings his wooden staff forward. Middle: His jointed legs pump in full rhythmic running strides leaping from ridge to ridge while dust puffs rise behind his heels. End: The blazing sun rotates its cut-paper rays as Kuafu bounds ahead across the glowing skyline.',
          backgroundTone: 'warm-dusk',
          musicMood: 'heroic-warm',
          characterIds: ['kuafu'],
          referenceMode: 'full',
          durationSec: 7,
          keyframeImage: PILOT_COVER_PATHS.kuafu,
          keyframeStatus: 'ready',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'kf-s3',
          index: 3,
          title: '饮尽江河 · Drinking the Great Rivers',
          narrationText: '漫长的奔跑让夸父口渴难耐，他俯下身去，大口喝干了奔腾的黄河与渭河之水。',
          translationText: 'Parched by the long chase, Kuafu knelt down and drank the rushing waters of the Yellow and Wei Rivers dry.',
          visualPrompt:
            'A wide full-bleed 2D acrylic tissue-paper collage showing clean-shaven giant Kuafu kneeling beside sweeping, swirling ribbons of cerulean, cobalt, and ochre combed tissue-paper rivers winding between terraced brown-and-green cut-paper hills under a blazing marigold sun in a warm dusk-wash sky.',
          motionPrompt:
            'Start: Kuafu plants his wooden staff into the riverbank and drops onto one knee. Middle: He bends his torso low, scoops sparkling cerulean paper-cut water toward his mouth in big rhythmic arcs as the river ribbons surge and shrink. End: Shimmering cut-paper droplets scatter as the riverbed narrows and Kuafu lifts his head still gazing toward the glowing sun.',
          backgroundTone: 'warm-dusk',
          musicMood: 'somber-tense',
          characterIds: ['kuafu'],
          referenceMode: 'full',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'kf-s4',
          index: 4,
          title: '木杖落地 · The Staff Comes to Rest',
          narrationText: '在夕阳温柔的余晖里，精疲力竭的夸父缓缓躺下，他手中的木杖轻轻落在了温热的泥土上。',
          translationText: 'In the gentle glow of sunset, the exhausted giant lay down to rest as his wooden staff touched the warm earth.',
          visualPrompt:
            'Poetic quiet full-bleed 2D tissue-paper collage: soft edge-to-edge layered bands of amber, rose-coral, and dusk-violet translucent tissue paper glowing behind gentle rolling hills, where Kuafu’s textured painted wooden staff rests diagonally on the bare warm earth with closed dark bark before any leaves have opened.',
          motionPrompt:
            'Start: The warm sunset sky bands shimmer softly above the bare resting wooden staff on the dusk earth. Middle: Tiny cut-paper emerald leaf buds pop open one by one along the bark and curl upward into slender shoots. End: A soft golden breeze carries the first pink blossom petals drifting across the warm twilight horizon.',
          backgroundTone: 'warm-dusk',
          musicMood: 'somber-tense',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 6,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
        {
          id: 'kf-s5',
          index: 5,
          title: '十里桃林 · The Blooming Peach Grove',
          narrationText: '木杖化作一片绚丽桃林，粉红花瓣随风起舞，为后来旅人送去清凉与甘甜。',
          translationText: 'His staff bloomed into a lush peach grove—pink petals dancing in the wind, offering shade and sweet fruit to travelers.',
          visualPrompt:
            'A radiant celebratory full-bleed Eric Carle tissue-paper collage filling clean archival cream paper edge to edge: a lush grove of stylized blossoming peach trees crafted from textured brown paper trunks, vibrant emerald and lime layered leaves, soft coral-pink tissue-paper blossoms, and plump rosy-gold painted peaches with floating pink petals drifting through golden sunbeams.',
          motionPrompt:
            'Joyful 2D tissue-paper cutout animation: soft coral-pink cut-paper peach blossoms drift gently across the sunlit orchard while leafy branches sway peacefully in a spring breeze.',
          backgroundTone: 'daylight-paper',
          musicMood: 'joyful-finale',
          characterIds: [],
          referenceMode: 'style-only',
          durationSec: 7,
          keyframeStatus: 'idle',
          videoStatus: 'idle',
          motionMode: 'cutout-2d',
          narrationStatus: 'idle',
        },
      ],
    },
  ];
}
