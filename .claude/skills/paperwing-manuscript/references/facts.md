# The facts: every line of a manuscript can be traced

The owner's standard (2026-12-29): no fabricated facts, and everything about the story can be trusted, the characters
included. The first fifteen long films were researched, but only as a whole: their rows in stories.md list "ours" in a
sentence or two, one of the reader's nine scores asked about the sources, and nobody checked line by line or checked
the characters' looks (共工 came out as an anime hero; the owner caught it). From this batch on, each story has a file
of its facts, `docs/stories/<name>.md`, made **before** the draft and finished with it.

## The story file

Write it in English, with quotations in the source's own language. These sections, in this order:

1. `## Sources`: each text, its date and edition, its page (Wikisource title, Gutenberg number), read when. Say which
   one the film follows where they differ.
2. `## Facts`: a table. One row per event, person, place, object, number or line of speech the film uses, in the
   story's order.

   | id | fact | the book's words | where |
   |---|---|---|---|
   | F1 | The stone stands on the summit | 那座山正當頂上，有一塊仙石 | 西遊記 第一回 |

   The third column is copied from the source text exactly, no quotation marks round it; `…` marks a gap. No fact
   without a quotation. For Danish, German or classical Chinese, the fact column says what it means.
3. `## Characters`: a table, one row for each person, animal or group in the film: `who | age | look | clothes | who
   they are to the others`. Each cell gives the book's words with the fact's id, or `silent: <proposal>`: what the
   period and place would have (a named garment, a hairstyle, a material), never a studio version's look. The sheets
   and keyframes are drawn from this table and checked against it.
4. `## Places and things`: the same for places, buildings and props (size, material, colour, number).
5. `## Lines`: a table with every sentence of the manuscript, in order, copied exactly.

   | ¶ | sentence | from |
   |---|---|---|
   | 1 | 话说东海里，有一座花果山。 | F1 |
   | 1 | 山风一吹，草叶沙沙响。 | ours: sound for the opening picture |

   `from` is the ids it rests on, `ours: <why>`, or both (`F4; ours: the time of day`). Say `ours` for any detail the
   book does not give: a colour, a time of day, a gesture, a feeling, a spoken line. When unsure, it is ours.
6. `## Ours`: the additions that matter, one line each, for the owner to approve or strike out. An addition fills what
   the book leaves blank. It never changes an event, its cause, a character or the ending, never contradicts another
   passage, and never comes from a film, a TV series or a modern retelling.
7. `## Left out`: scenes and details of the book that the film does not tell, and why nothing that remains changes.
8. `## Not what people remember`: where the book differs from the popular version, with the book's words.
9. `## For the owner`: decisions that are the owner's (usually none).

Check it, and keep going until it prints no problem:

```bash
python3 -I .claude/skills/paperwing-manuscript/scripts/facts.py docs/stories/<name>.md \
  paperwing/runs/<name>_long_<lang>.txt --src <folder with the source texts>
```

It proves that every quotation is really in the source texts, that the Lines table is the manuscript word for word,
and that every id exists. It can't judge whether a quotation supports its line: that is the fact-checker's work.

## Looks: five rules (2026-12-30)

They come from a mistake the owner caught: 哪吒 was given a shaved head because reviewers said he looked like a girl, while
ch. 4 gives him a fringe and hair above the shoulder. A check of all 25 stories then found more of the same kind.

1. **Every description that reaches a picture model is taken from the story's file**: sheets, scene prompts, trials and
   tests too. Never written from memory.
2. **A reader's or reviewer's remark on a look is held against the book before anything is redrawn.** If the book has
   the look, the look stays.
3. **Search the whole book, not only the film's chapters**, for each character: a novel often describes them later (悟空's
   fur and face in ch. 58 and 75, 哪吒's robe in ch. 51, 燃燈's two hair-knots in 封神 ch. 50, which the file had as bald).
4. **Quote to the end of the sentence.** The half that was cut off is usually the one that matters ("... but after the
   second kiss she no longer looked like ice").
5. **"Hard to draw" and "too much for children" are the owner's calls.** Write such a departure under "For the owner", with
   the book's words, before the picture is made; never as a silent choice in a table.

## The fact-checker's brief

A fresh agent, not the writer and not the story's reader. Give it the source texts, the manuscript, its caption
translation and the story file, and this brief:

> Your only job is to find what the book does not support. Read the whole source first, in its original language, then
> the manuscript. Assume there are mistakes. For every sentence of the manuscript, and every cell of the Characters
> and Places tables, ask: does the book say this? Is it marked `ours` if not? Does the quotation really mean what the
> fact says? Then look for what a line-by-line check misses: events in another order, a changed cause, a cruel or odd
> detail quietly dropped, a character made kinder, wiser or younger, two people merged, a number or a relationship
> wrong, a thing that did not exist in that time and place, anything from a famous film or TV version, an ending
> turned. Check that the caption translation says the same facts as the manuscript. Judge no style.
>
> Report a table: the sentence, what is wrong, the book's words (exact, with where), how serious (**changes the
> story** / **unsupported, not marked** / **small**), and a corrected sentence in the manuscript's language and voice.
> Then list the additions marked `ours` that you would not allow, and why. If a part is clean, say so in one line.

**Check again after every rewrite, however small.** On 2026-12-30 all 25 scripts of the batch, already checked once, were held to their books again after the
owner asked for fidelity, and 24 had something to put back or take out: a reason of ours for what the book leaves unexplained, a softened scolding, a boast
drawn as fact, an episode dropped to save time. A clean check doesn't prove there is nothing left: later readers still found a few.

A finding that changes the story is always fixed. An unsupported detail is cut, corrected or marked `ours`.
