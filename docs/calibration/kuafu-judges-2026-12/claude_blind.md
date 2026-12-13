# A blind Claude inspector on the same 76 clips (2026-12-13)

The owner asked whether Claude inspecting the films could replace the automatic judges. A fresh Claude subagent
answered the owner's 76 questions on the rebuilt clips (`page/build.py`), without the owner's answers or this folder's
analysis: 8 frames of each clip plus the first and last frames blended, denser frames around anything suspect, about
128 images in all. Its answers and reasons are `claude_answers.json`. It spent nothing.

**Not fully blind.** It saw two things that favour agreement: CLAUDE.md's summary of what the owner remakes for (in
every session's context), and which take of each pair was the final film's (each single reuses one of its pair's clips
in `page/items.json`).

| On the final film's 42 clips | Remakes | Owner's among them | Agreement | Precision | Recall |
|---|---|---|---|---|---|
| Owner | 7 | 7 | - | - | - |
| Claude, blind | 5 | 2 (26, 35) | 81 % | 40 % | 29 % |
| Clip judge, stored | 17 | 3 | 57 % | 18 % | 43 % |
| Claude and the clip judge both | 4 | 2 | 83 % | 50 % | 29 % |
| Remake nothing | 0 | 0 | 83 % | - | 0 % |

On the 30 pairs where the owner chose a side, Claude agreed on 22 and disagreed on 8 (the pair judge: 22 and 6, with
2 undecided). Always choosing the later take would agree on 26.

What Claude missed of the owner's remakes: a staff head that suddenly appears and glitching trees (19), a staff that
jumps a little (34), another traveller's awkward staff (39), blue footprints that read as ponds (16), his face not close
enough to the river (27). What it remade that the owner keeps: a staff changing hands (8, 25) and a climax played small
(23).

**Reading.** Claude makes fewer false remakes than the clip judge but finds no more of the owner's: from frames it
misses brief prop pops and things that "don't make sense", and it is stricter than the owner on hand changes. Neither
it nor the judges replace the owner's eye for what the owner remakes. One film, 42 clips: small numbers.
