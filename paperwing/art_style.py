"""Another art style for a run's pictures and clips (a deviation, off by default; for trials: art_style.toml).

A manifest's "art_style" names an entry. pipeline.py builds Paperwing's requests exactly as it does for every film;
Styled is the Gemini client those requests go through, and restyle() changes their text on the way out: each phrase of
Paperwing's that says painted paper for the style's own words, and the ART STYLE block for the style's. Whatever still
speaks of paper craft then (a new phrase upstream, a character description written for paper) raises StyleError before
the call, so a style is never half asked for. A style's old originals (style_refs/) go along with each picture request,
after Paperwing's own images. Requests without a picture's or clip's prompt pass unchanged.
"""
from __future__ import annotations

import base64
import os
import re
import tomllib

from .genai import GeminiError

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art_style.toml")
REFS = os.path.join(os.path.dirname(PATH), "style_refs")
FIELDS = ("name", "medium", "line", "never", "daylight", "dusk", "night", "ground", "made", "swatch", "craft", "frame",
          "film", "limbs", "layers")
OPTIONAL = {"stage": "", "people": "", "view": "front-facing"}  # what a style without its own words for them has


class StyleError(GeminiError):
    """A style the file does not have or cannot use, or a request that would still ask for painted paper."""


def read(path: str = PATH) -> dict[str, dict[str, str]]:
    with open(path, "rb") as f:
        styles = tomllib.load(f)
    for n, s in styles.items():
        refs = s.pop("refs", []) if isinstance(s, dict) else []
        if not isinstance(s, dict) or set(s) - set(OPTIONAL) != set(FIELDS) \
                or not all(isinstance(v, str) and v.strip() for v in s.values()):
            raise StyleError(f"art_style.toml: [{n}] must have a text for each of {', '.join(FIELDS)}, and beside them "
                             f"only {', '.join(OPTIONAL)}, refs")
        for f in refs:
            if not os.path.isfile(os.path.join(REFS, f)):
                raise StyleError(f"art_style.toml: [{n}] names {f!r}, which is not in style_refs/")
        s["refs"] = refs
    return {n: {**OPTIONAL, **s} for n, s in styles.items()}


STYLES = read()

# Paperwing's phrases about paper -> what each says of a style ({field}). Matched against pipeline.py's text.
PHRASES = [(re.compile(a), b) for a, b in (
    # "picture book" itself: it draws every style back towards one Western illustrator's look
    (r"Create a horizontal 16:9 picture-book character design & visual development reference sheet",
     "Make a horizontal 16:9 character design reference sheet"),
    (r"Illustrate a full-bleed edge-to-edge 16:9 storybook scenery plate", "Make one full-bleed edge-to-edge 16:9 {frame}: "
     "a scenery plate"),
    (r"Illustrate a full-bleed edge-to-edge 16:9 storybook scene", "Make one full-bleed edge-to-edge 16:9 {frame}: a scene"),
    (r"in the SAME picture book", "in the SAME film"),
    # the character sheet (pipeline.generate_style_sheet)
    (r"PAPER CRAFT STYLE ANCHOR ONLY", "ART STYLE ANCHOR ONLY"),
    (r"Match ONLY its exact hand-painted acrylic tissue-paper texture, brushstroke weight, scissor-cut edge craft, and "
     r"archival cream paper tone", "Match ONLY its exact {craft} and background tone"),
    (r"matte archival cream-white illustration paper", "a {ground}"),
    (r"a clear front-facing head-and-shoulders portrait", "a clear {view} head-and-shoulders portrait"),
    (r"crafted as hand-painted acrylic tissue-paper cutouts", "{made}"),
    (r"five hand-painted rectangular acrylic tissue-paper texture swatches showing visible bristle strokes, sponge "
     r"mottling, and comb-scraped paper grain matching", "five small rectangular swatches of {swatch} matching"),
    # the keyframe (pipeline.generate_scene_keyframe)
    (r"Match its painted tissue-paper brushwork,", "Match its {craft},"),
    (r"SCENERY-ONLY PAPER CRAFT CONTINUITY", "SCENERY-ONLY STYLE CONTINUITY"),
    (r"painted tissue-paper texture and color craft ONLY", "{craft} ONLY"),
    (r"Backdrop guidance: [^\n]*midnight indigo[^\n]*", "Backdrop guidance: {night}, with no border or margin."),
    (r"Backdrop guidance: [^\n]*amber, apricot, and rose[^\n]*", "Backdrop guidance: {dusk}, with no border or margin."),
    (r"Backdrop guidance: [^\n]*archival cream-white paper[^\n]*",
     "Backdrop guidance: {daylight}, with no border or margin."),
    # the clip (pipeline.clip_prompt)
    (r"hand-painted acrylic tissue-paper collage illustration", "{frame}"),
    (r"animated 2D paper-cutout film shot in the handcrafted stop-motion spirit of classic 2D Eric Carle cut-paper "
     r"animation", "shot of {film}"),
    (r"attire, and cut-paper silhouette", "attire, and silhouette"),
    (r"blank cream paper layout", "blank layout"),
    (r"the cut-paper subjects", "the subjects"),
    (r"jointed paper body parts, posture", "{limbs}"),
    (r"moving environmental paper layers", "moving {layers}"),
    (r"NEVER switch to 3D CGI", "NEVER change the art style"),
    # the house look for people (house_look.toml)
    (r"picture-book people cut from hand-painted tissue paper", "picture-book people in this film's art style"),
)]
BLOCK = re.compile(r"ART STYLE — ERIC CARLE .*\Z", re.S)  # the style block ends every sheet and keyframe prompt
PEOPLE = re.compile(r"^- PEOPLE, [^\n]*\n?", re.M)  # the house look's line, for a style with its own way with people
KEPT = re.compile(r"^- (?:PEOPLE, |Painted paper (?:pigment hex|swatch) palette)[^\n]*", re.M)  # its lines a style keeps
LEFT = re.compile(r"[^.\n]*\b(?:tissue|collage|cut-?paper|paper-?cut|paper cut|cut-?outs?|acrylic|carle|scissor|"
                  r"paper craft|painted paper)\w*[^.\n]*", re.I)
PICTURES = ("Create a horizontal 16:9 picture-book character design", "Illustrate a full-bleed edge-to-edge 16:9")
CLIP = "Animate Image 1 ("
LEAD = ("THE MEDIUM COMES FIRST. This picture is a {frame}, and everything in it is made that way: figures, water, sky, "
        "land and light. The description below says WHO is there and WHAT happens; HOW it looks comes only from the "
        "medium, so set the scene as a master of this medium would.\n")
MODEL = ("OLD ORIGINALS, FOR THE MANNER ONLY: the {n} after this text {is_are} genuine old work in this medium. Learn from "
         "{it_them} how lines run, how colours sit, how faces, cloth, water, hills and empty space are done. NEVER copy "
         "what {it_they} show{s}: not the people, objects, places, composition, damage, writing, seals or edges.")


def block(style: dict, kept: str = "") -> str:
    """The style's own ART STYLE block, in the place of pipeline.compile_carle_style_block's."""
    kept = kept.replace("Painted paper pigment hex palette", "Color palette, hex").replace(
        "Painted paper swatch palette", "Color palette")
    if style["people"]:
        kept = (f"- PEOPLE: {style['people']}. Every person in a group is individually different in age, height, build, "
                "face and clothing colour: never two identical or mirrored people.\n" + PEOPLE.sub("", kept)).strip()
    return "\n".join(x for x in (
        "ART STYLE, THE SAME IN EVERY PICTURE OF THIS FILM:", f"- Medium: {style['medium']}.",
        f"- Line and form: {style['line']}.",
        f"- Water, hills, sky, night and distance: {style['stage']}." if style["stage"] else "", kept,
        "- Strict constraints: Edge-to-edge full-bleed 16:9 picture in this one medium ONLY. Absolutely NO picture "
        "frames, NO painted borders, NO blank margins or rectangular voids, NO mixing with another medium, "
        f"{style['never']}, NO text, NO letters, NO captions, NO watermarks.") if x)


def restyle(text: str, name: str) -> str:
    """A picture's or clip's prompt as Paperwing writes it -> the same request in the style `name`."""
    style = STYLES[name]
    got = BLOCK.search(text)
    head, tail = (text[:got.start()], block(style, "\n".join(KEPT.findall(got[0])))) if got else (text, "")
    marks = []  # what a style writes is not searched for paper: a style may well be on paper

    def put(words: str) -> str:
        marks.append(words)
        return f"\0{len(marks) - 1}\0"
    for pat, new in PHRASES:
        head = pat.sub(lambda m, new=new: put(new.format(**style)), head)
        tail = pat.sub(lambda m, new=new: new.format(**style), tail)
    if got:
        head = put(LEAD.format(**style)) + head
    left = LEFT.search(head) or LEFT.search("\n".join(KEPT.findall(tail)))
    if left:
        raise StyleError(f'"art_style" {name}: the request still asks for painted paper: "{left[0].strip()[:160]}"')
    return re.sub("\0(\\d+)\0", lambda m: marks[int(m[1])], head) + tail


def originals(name: str) -> list[dict]:
    """The style's old originals as request parts, to follow Paperwing's own parts; none for most styles."""
    refs = STYLES[name]["refs"]
    if not refs:
        return []
    one = len(refs) == 1
    words = MODEL.format(n="image" if one else f"{len(refs)} images", is_are="is a" if one else "are",
                         it_them="it" if one else "them", it_they="it" if one else "they", s="s" if one else "")
    out = [{"text": words}]
    for f in refs:
        with open(os.path.join(REFS, f), "rb") as fh:
            out.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(fh.read()).decode()}})
    return out


class Styled:
    """A Gemini client (or fal.ImageRouter) whose picture and clip requests ask for the style `name`."""

    def __init__(self, ai, name: str):
        self._ai, self.name = ai, name

    def __getattr__(self, k):
        return getattr(self._ai, k)

    def generate_content(self, model: str, contents, *args, **kwargs):
        parts = contents.get("parts") if isinstance(contents, dict) else None
        if parts and any(x in (p.get("text") or "") for p in parts for x in PICTURES):
            contents = {**contents, "parts": [{**p, "text": restyle(p["text"], self.name)} if p.get("text") else p
                                              for p in parts] + originals(self.name)}
        return self._ai.generate_content(model, contents, *args, **kwargs)

    def interactions_create(self, body: dict, *args, **kwargs):
        if isinstance(body.get("input"), list):
            body = {**body, "input": [{**p, "text": restyle(p["text"], self.name)}
                                      if (p.get("text") or "").startswith(CLIP) else p for p in body["input"]]}
        return self._ai.interactions_create(body, *args, **kwargs)


def style_from(m: dict) -> str | None:
    """-> the manifest's "art_style" (an entry of art_style.toml), or None: Paperwing's painted paper."""
    v = m.get("art_style")
    if v is not None and v not in STYLES:
        raise StyleError(f'"art_style" must be one of {", ".join(STYLES)} (art_style.toml), not {v!r}')
    return v
