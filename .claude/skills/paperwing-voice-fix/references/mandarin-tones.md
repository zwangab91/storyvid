# Reading Mandarin tones from a pitch plot

The scripts plot pitch in **semitones from the narrator's median pitch** (0 is the voice's middle; +12 an octave up).
Judge a syllable by its **shape** first and its height second: pitch drifts down over a sentence (declination), the
first syllable after a pause starts high, and a phrase ends low whatever its tone.

## The four tones (and the neutral one), as this narrator reads them

| tone | shape inside one syllable | in Kuafu's voice |
|---|---|---|
| 1 (ā) | high and level: moves less than ~2 semitones | 夸 +5 → +4; 荫 (right) +8 → +9 |
| 2 (á) | rises, mostly in its second half; mid or low to high | 林 (right, sentence end) low −6, then up to about +8 |
| 3 (ǎ) | low, often creaky; a dip, and a rise only at a phrase end | before another syllable it is just low ("half third") |
| 4 (à) | falls from high, steeply: 8 to 18 semitones | 父 (right) +8 → −6; 邓 (right) +12 → −6; 树 +13 → +5.5 |
| neutral | short, its pitch set by the syllable before it | 的, 了, 子, the second 歇 in 歇一歇 |

How the Kuafu misreads looked against the right reading:

| word | wrong (the film's v12) | right (the take that went in) |
|---|---|---|
| 夸父 | 夸 level +3; 父 dips to +1 and rises to +3: **fú** | 夸 level +5; 父 falls +8 → −6: **fù** |
| 邓林 | 邓 level +11 for 0.3 s before dropping into 林: **dēng** | 邓 falls at once, +12 → −6: **dèng**; 林 rises |
| 树荫 | 树 and 荫 fall as one, +14 → +2, with no level stretch: **yìn** | 树 falls +13 → +5.5, then 荫 holds +8 → +9: **yīn** |

The tell is often the first 0.1 s: a 4th tone starts falling at once, a 1st holds. A 2nd tone can dip before it
rises (it looks like a 3rd at first); look at where the syllable ends.

## Where one syllable ends and the next begins

- A **voiceless consonant** (b p d t g k z c s zh ch sh j q x f h) leaves a gap in the pitch track. 夸 (k) and 父
  (f) each start after one, so `pick.py` prints them as separate stretches.
- **Voiced consonants** (m n l r), **glides** (y w) and **vowel starts** leave no gap. 邓林 (through l) and 树荫
  (through y) run together: `pick.py` prints one stretch for the pair. There, use `zoom.py`:
  - a dip in loudness (red) marks the boundary;
  - for a glide, the formants (dark bands in the spectrogram) jump.
- The jump in pitch from one syllable to the next is not part of either syllable's tone.

## Tone sandhi: what "right" sounds like in a sentence

The owner reports citation tones (deng4lin2). Before judging a take, work out how the sentence should actually
sound:

- **3 + 3 → 2 + 3**: 你好 ní hǎo, 老虎 láo hǔ. In a run of thirds, the phrasing decides which ones rise.
- **一**:
  - yī alone, at the end, in numbers and ordinals (第一);
  - yí before a 4th tone (一个 yí gè);
  - yì before tones 1, 2 and 3 (一天 yì tiān);
  - neutral between repeated verbs (歇一歇 xiē yi xiē).
- **不**: bú before a 4th tone (不要 bú yào), otherwise bù.
- **Repeated verbs** (看看, 解解渴 jiě jie kě): the second syllable is neutral. In 解解渴 the first 解 also takes the
  3+3 rise.
- **Literary or variant readings** that a TTS voice may pick: 父 fǔ (an honorific in old names) for fù; 荫 yìn
  (shade, as a verb) for yīn (shade, the noun). When a guide entry ("夸父 = 夸富") still does not hold, the takes
  do.

## What not to trust

- The **Gemini narration judge** reads the text and passes wrong tones.
- **Height alone**: a high-ish 3rd early in a sentence can sit above a 1st at its end. Compare shapes.
- **One automatic label per syllable**: a numpy classifier (loudness dips for syllable cuts, contour rules for
  tones) labelled Kuafu's three old lines correctly, but rejected the right take for 树荫, because the syllables
  joined at the glide. Use the plots, and the owner's ear for the final call.
