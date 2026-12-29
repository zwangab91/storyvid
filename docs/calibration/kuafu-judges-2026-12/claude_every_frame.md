# Claude watching every frame of the same 42 clips (2026-12-29)

The owner's reading of the first blind test (`claude_blind.md`): 8 frames a clip is subsampling, so watch the whole
film. Claude takes still images only (no video, no sound), so six fresh Claude subagents, seven clips each, read
**every frame** of the final film's 42 clips in order: 8,494 frames, 8,486 of them distinct, 356 sheets of 25 at
512 x 288. All 42 clips match the judged files by sha256. Each clip was answered as the owner was asked, keep or
remake, with a likelihood; the answers are `claude_every_frame.json`. It spent nothing. (A few frames that differ from
the one before by almost nothing were left off the sheets; the inspectors checked the ones they noticed.)

| On the final film's 42 clips | Remakes | Owner's among them | Agreement | Precision | Recall |
|---|---|---|---|---|---|
| Owner | 7 | 7 | - | - | - |
| Claude, every frame | 11 | 5 (16, 19, 34, 35, 39) | 81 % | 45 % | 71 % |
| Claude, 8 frames a clip | 5 | 2 (26, 35) | 81 % | 40 % | 29 % |
| Clip judge, stored | 17 | 3 (26, 27, 35) | 57 % | 18 % | 43 % |
| Remake nothing | 0 | 0 | 83 % | - | 0 % |

- **What it gained:** the blue footprints that read as ponds (16), the staff's head and the trees that appear (19), the
  staff that jumps (34) and the traveller's staff (39), all missed at 8 frames a clip.
- **What it missed:** the staff passed awkwardly from hand to hand (26, given 42 %) and his face too far from the river
  (27, given 27 %).
- **What it would remake and the owner keeps:** 6, 12, 21, 25, 30, 40. All but 21 were given 52-60 %. The faults named
  are in the frames; the owner lets them pass.
- **The likelihoods carry signal:** a clip the owner remakes got a higher one than a clip the owner keeps 89 % of the
  time. At 65 % and up: five clips, four of them the owner's.

**Not fully blind, and small.** The subagents saw CLAUDE.md's summary of what the owner remakes for, and some a line
saying the owner remade 7 clips (never which). The brief was written by a Claude that knew what the first test missed:
it told them to follow the background, naming trees and footprints, and said the owner tolerates a prop changing hands,
which may have cost 26. More was changed than the frame count: seven clips an inspector instead of 76 questions, notes
as motion after each clip, a likelihood. One film, 42 clips.

**Reading.** Use it to find faults, not to decide: it finds more of what the owner minds, and about as many again that
the owner would pass. A fault it is sure of goes on the fix list; a close call goes to the owner with its time. How the
film plays and sounds is still the owner's to judge.
