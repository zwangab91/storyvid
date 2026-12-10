"""Before paying for clips: flag the storyboard's beats whose prompts ask for what Omni does badly (from Kuafu's 15
rounds; references/directing.md has the fixes). Free; reads a pulled project.json. A flag is a place to look, not a
verdict: read the beat, look at its keyframe, then write a "motion" or "visual" override only where it is needed.

    python3 -I .claude/skills/paperwing-long-film/scripts/audit_storyboard.py <pulled project dir> [--full]

--full prints every beat's narration, visual and motion prompts (to read the whole storyboard in one go).
"""
import json
import re
import sys
from pathlib import Path

TRAVEL = r"\b(walk|stride|strid|run|runn|chas|race|racing|sprint|march|journey|travel|cross|leap|jump|bound|hurr|rush)\w*"
DEPTH = r"(camera (tracks|follows|moves|glides|drifts) (sideways )?(along )?with|tracking|toward(s)? (us|the camera|the viewer)" \
        r"|away from (us|the camera|the viewer)|grow(s|ing)? smaller|shrink|into the distance|camera follows)"
ENDS = r"(halts|stops|comes to (a )?(rest|halt|stop)|settles|holds (still|the pose)|stands still|ends (in|on|with)|" \
       r"pauses|sinks down|kneels|sits down|lies)"
HELD = r"\b(hold|holds|holding|grip|grips|gripping|clutch|carr(y|ies|ying)|in (his|her|their|its) (hand|hands|paw|beak))\b"
SAME_HAND = r"(same hand|never changes hands|keeps hold|does not (fall|drop)|stays in (plain )?view)"
GROUP = r"\b(children|kids|elders|villagers|people|crowd|travel+ers|friends|brothers|sisters|tribe|family|soldiers|" \
        r"animals|birds|deer|herd|flock|群|们)\b"
VANISH = r"\b(vanish\w*|disappear\w*|fades? away|dissolves? (away|into nothing)|is gone)\b"
DREAM = r"\b(imagin\w*|dream\w*|thinks? (of|about)|remembers?|recall\w*|vision|memor(y|ies)|thought bubble)\b"
MIDACTION = r"\b(mid-(leap|air|jump|stride|swing|fall)|in mid|leaping|jumping|falling|flying through)\b"
FIGURES = ("冒烟", "如雨", "似火", "如火", "冒火", "燃烧", "似箭", "如箭", "心急", "心如", "眼冒", "飞也似", "汗如雨下",
           "on fire", "burning up", "smok", "rained", "flew by", "heart sank", "boiling", "melt")
SIDE = r"\b(in profile|from the side|side view|side-on|sideways)\b"


def flags(s):
    m = (s.get("motionPrompt") or "").lower()
    v = (s.get("visualPrompt") or "").lower()
    n = (s.get("narrationText") or "") + " " + (s.get("translationText") or "").lower()
    out = []
    if re.search(TRAVEL, m) and not re.search(DEPTH, m):
        out.append("travel with no tracking camera or depth: Omni walks him in place (treadmill)")
    if re.search(TRAVEL, m) and not re.search(ENDS, m):
        out.append("keeps moving to the end: a looping walk; end in a held pose")
    if re.search(r"\b(left|right) (hand|arm|paw)\b", m):
        out.append("names a hand: Omni swaps hands; say the prop 'stays in the same hand'")
    elif re.search(HELD, m + " " + v) and not re.search(SAME_HAND, m):
        out.append("a held prop with no 'stays in the same hand' / 'stays in plain view'")
    if re.search(GROUP, v + " " + m) and not re.search(r"(each|one|another|differ|distinct)", v):
        out.append("a group: copies of one sheet unless the visual names each one's distinct features")
    if re.search(VANISH, m + " " + n.lower()):
        out.append("something vanishes: show a transformation instead (Kuafu became the far ridge)")
    if re.search(DREAM, m + " " + v + " " + n.lower()):
        out.append("an imagined place: a mirage on the horizon, not a thought bubble")
    if re.search(MIDACTION, v):
        out.append("keyframe drawn mid-action: Omni may not open on it; draw the pose before the action")
    if len(re.findall(r"\b(then|and then|before|after that|finally)\b", m)) >= 2:
        out.append("several actions in one shot: Omni does one well; keep the main one")
    figs = [f for f in FIGURES if f in n]
    if figs:
        out.append(f"figure of speech ({', '.join(figs)}): Omni draws it literally; show the feeling instead")
    try:
        if float(s.get("durationSec") or 0) > 11:
            out.append(f"{s['durationSec']} s: long beats drift more, and Omni sometimes refuses >10 s (one re-run fills it)")
    except ValueError:
        pass
    return out


def main(d, full):
    p = json.loads(Path(d, "project.json").read_text(encoding="utf-8"))
    scenes = sorted(p["scenes"], key=lambda s: int(s["index"]))
    vis = [s.get("visualPrompt") or "" for s in scenes]
    m = re.match(r"^(.{0,140}?collage)", vis[0], re.I) if vis else None
    opening = m.group(1) if m else (vis[0][:90] if vis else "")
    print(f"{p.get('title')} ({p.get('nativeTitle')}): {len(scenes)} beats, {len(p.get('characters') or [])} characters")
    for c in p.get("characters") or []:
        print(f"  cast: {c.get('name')}: {(c.get('description') or '')[:140]}")
    print(f"style opening of the visual prompts: \"{opening}\" (an override copies it, without any artist's name)")
    flagged = []
    side_run = 0
    for s in scenes:
        f = flags(s)
        side_run = side_run + 1 if re.search(SIDE, (s.get("visualPrompt") or "").lower()) else 0
        if side_run >= 3:
            f.append(f"{side_run} side-on shots in a row: vary the framing (high shot, from behind, toward camera)")
        if full or f:
            print(f"\nb{s['index']} ({s.get('durationSec')} s) {s.get('narrationText')}")
            if full:
                print(f"   EN: {s.get('translationText')}\n   VISUAL: {s.get('visualPrompt')}\n   MOTION: {s.get('motionPrompt')}")
            else:
                print(f"   MOTION: {(s.get('motionPrompt') or '')[:220]}")
            for x in f:
                print(f"   ! {x}")
        if f:
            flagged.append(int(s["index"]))
    print(f"\nflagged {len(flagged)}/{len(scenes)} beats:", " ".join(map(str, flagged)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    main(a[0], "--full" in a)
