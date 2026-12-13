"""The studio's Gemini service (paperwing/service.py), its tickets (paperwing/ticket.py) and the fix budget
(paperwing/fixes.py), offline: tests/gcs_fake.py for the bucket, tests/paperwing_fake.py for Gemini, and an RSA key
made here for the storage account's signatures."""
from __future__ import annotations

import base64
import hashlib
import json
import math
import random
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from paperwing import fixes, ticket
from paperwing import pipeline as P
from paperwing import service as V
from paperwing.genai import Client, Ledger
from tests.paperwing_fake import FakeGemini, png
from tests.site_fixtures import BUCKET, CFG, KEY, PILOT_ART, SA, bucket, jpg, signed, studio  # noqa: F401

RAW = "https://raw.githubusercontent.com/owner/storyvid/abc123/paperwing/pilot_assets/"


# ---------------------------------------------------------------------------------------------- an RSA key
def _probable_prime(n: int, rng) -> bool:
    if n < 4:
        return n in (2, 3)
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d, r = d // 2, r + 1
    for _ in range(24):
        x = pow(rng.randrange(2, n - 1), d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def rsa_key(seed: int, bits: int = 1024):
    rng = random.Random(seed)
    e = 65537

    def prime():
        while True:
            c = rng.getrandbits(bits // 2) | (1 << bits // 2 - 1) | 1
            if _probable_prime(c, rng):
                return c
    while True:
        p, q = prime(), prime()
        phi = (p - 1) * (q - 1)
        if p != q and math.gcd(e, phi) == 1:
            break
    n, d = p * q, pow(e, -1, phi)

    def sign(msg: bytes) -> bytes:
        k = (n.bit_length() + 7) // 8
        t = ticket.SHA256_INFO + hashlib.sha256(msg).digest()
        em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
        return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")

    jwk = {"kty": "RSA", "alg": "RS256", "kid": f"k{seed}", "n": ticket.b64url(n.to_bytes((n.bit_length() + 7) // 8, "big")),
           "e": ticket.b64url(e.to_bytes(3, "big"))}
    return sign, jwk


KEY_A, KEY_B = rsa_key(1), rsa_key(2)


def keys(*jwks):
    fetched = []

    def fetch():
        fetched.append(1)
        return list(jwks)
    return ticket.PublicKeys(SA, fetch=fetch), fetched


# ---------------------------------------------------------------------------------------------- tickets
def test_a_ticket_says_which_film_and_only_the_storage_accounts_key_makes_one():
    sign, jwk = KEY_A
    tok, exp = ticket.issue(sign, SA, "films", KEY, now=1_000_000)
    assert exp == 1_000_000 + ticket.LIFETIME
    ks, _ = keys(jwk)
    claims = ticket.verify(tok, ks, SA, now=1_000_100)
    assert (claims["area"], claims["film"], claims["role"], claims["aud"]) == ("films", KEY, "edit", "paperwing-api")

    with pytest.raises(ticket.TicketError, match="expired"):
        ticket.verify(tok, ks, SA, now=exp + ticket.SKEW + 1)
    with pytest.raises(ticket.TicketError, match="not for this service"):
        ticket.verify(tok, ks, "someone@else", now=1_000_100)
    head, body, sig = tok.split(".")
    forged = json.loads(ticket.unb64url(body))
    forged["film"] = "pw_other"
    with pytest.raises(ticket.TicketError, match="signature"):
        ticket.verify(f"{head}.{ticket.b64url(json.dumps(forged).encode())}.{sig}", ks, SA, now=1_000_100)
    other, _ = ticket.issue(KEY_B[0], SA, "films", KEY, now=1_000_000)  # someone else's key
    with pytest.raises(ticket.TicketError, match="signature"):
        ticket.verify(other, ks, SA, now=1_000_100)
    with pytest.raises(ticket.TicketError, match="not a ticket"):
        ticket.verify("abc", ks, SA)
    viewer, _ = ticket.issue(sign, SA, "films", KEY, now=1_000_000, role="view")
    with pytest.raises(ticket.TicketError, match="make anything"):
        ticket.verify(viewer, ks, SA, now=1_000_100)


def test_a_key_google_added_since_the_keys_were_fetched_is_fetched_once():
    calls = []

    def fetch():
        calls.append(1)
        return [KEY_A[1]] if len(calls) == 1 else [KEY_A[1], KEY_B[1]]
    ks = ticket.PublicKeys(SA, fetch=fetch, min_refresh=0)
    tok_a, _ = ticket.issue(KEY_A[0], SA, "films", KEY, now=1_000_000)
    ticket.verify(tok_a, ks, SA, now=1_000_001)
    tok_b, _ = ticket.issue(KEY_B[0], SA, "films", KEY, now=1_000_000)
    ticket.verify(tok_b, ks, SA, now=1_000_001)
    assert len(calls) == 2
    ticket.verify(tok_b, ks, SA, now=1_000_002)
    assert len(calls) == 2


# ---------------------------------------------------------------------------------------------- the fix budget
def test_fixes_are_counted_at_their_estimate_then_at_their_price_and_the_cap_holds(bucket):
    b = bucket["st"].b
    led, gen = fixes.read(b, "films", KEY)
    assert gen == "0" and led["capUsd"] == fixes.DEFAULT_CAP
    room = fixes.reserve(b, "films", KEY, "r1", 0.5, "clip")
    assert room == fixes.DEFAULT_CAP
    assert fixes.reserve(b, "films", KEY, "r2", 1.0, "clip") == fixes.DEFAULT_CAP - 0.5
    s = fixes.summary(fixes.read(b, "films", KEY)[0])
    assert (s["spentUsd"], s["runningUsd"]) == (0, 1.5)
    fixes.settle(b, "films", KEY, "r1", [{"model": "omni", "usd": 0.42, "purpose": "clip"}], "clip")
    s = fixes.summary(fixes.read(b, "films", KEY)[0])
    assert (s["spentUsd"], s["runningUsd"], s["fixes"]) == (0.42, 1.0, 1)
    with pytest.raises(fixes.OverBudget, match=r"\$3\.58 of their \$5\.00"):
        fixes.reserve(b, "films", KEY, "r3", 4.0, "clip")
    fixes.set_cap(b, "films", KEY, 10, by="studio")
    fixes.reserve(b, "films", KEY, "r3", 4.0, "clip")
    with pytest.raises(ValueError):
        fixes.set_cap(b, "films", KEY, 500)
    led = fixes.read(b, "films", KEY)[0]
    assert set(led["open"]) == {"r2", "r3"} and led["capBy"] == "studio"
    assert fixes.ledger_object("films", KEY) in bucket["fake"].objects


# ---------------------------------------------------------------------------------------------- the service
def make_service(bucket, gemini=None):
    gemini = gemini or FakeGemini()
    ks, _ = keys(KEY_A[1])
    svc = V.Service(bucket["st"].b, CFG, keys=ks, api_key="test",
                    client=lambda ledger: Client(api_key="test", ledger=ledger, session=gemini, log=lambda *a: None),
                    log=lambda *a: None)
    return svc, gemini


def claims():
    return {"area": "films", "film": KEY, "role": "edit"}


def film_file(bucket, rel):
    return bucket["st"].record("films", KEY)["files"][rel]["object"]


def project(bucket):
    return json.loads(bucket["st"].record("films", KEY)["records"]["project.json"])


def test_a_keyframe_sends_what_paperwing_sends_and_comes_back_as_the_films_file(bucket):
    svc, gem = make_service(bucket)
    st = bucket["st"]
    sheet_url = st.b.signed_url(film_file(bucket, "media/sheet-tortoise.jpg"))
    p = project(bucket)
    pilot = PILOT_ART.rsplit("/", 1)[1]
    body = {"storyTitle": p["title"], "sceneTitle": "Beat 1", "visualPrompt": "Visual 1",
            "backgroundTone": "daylight-paper", "styleProfile": p["styleProfile"], "imageQuality": "standard",
            "useCastMode": True, "referenceMode": "full", "previousKeyframeImage": RAW + pilot,
            "characterReferences": [{"id": "tortoise", "name": "Tortoise", "description": "Slow, steady.",
                                     "image": sheet_url}]}
    status, out = svc.handle("keyframe", body, claims())
    assert status == 200, out
    assert set(out) == {"imageDataUrl", "modelUsed", "resolvedReferenceMode"}  # Paperwing's answer, no "prompt"
    assert signed(out["imageDataUrl"], f"films/{KEY}/media/studio-keyframe-")
    obj = out["imageDataUrl"].split(f"/{BUCKET}/", 1)[1].split("?")[0]
    saved = bucket["fake"].objects[obj]
    rel = saved["metadata"]["rel"]
    assert rel.startswith("media/studio-keyframe-") and rel.endswith(".png")
    assert saved["metadata"]["sha256"] == hashlib.sha256(saved["data"]).hexdigest()

    # the same request as the port makes with the pictures Paperwing would hold (a data URL, its pilot art)
    direct = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(), session=direct, log=lambda *a: None)
    P.generate_scene_keyframe(ai, p["title"], "Beat 1", "Visual 1", "daylight-paper", p["styleProfile"], "standard",
                              use_cast_mode=True, reference_mode="full", previous_keyframe_image=PILOT_ART,
                              character_references=[{"id": "tortoise", "name": "Tortoise",
                                                     "description": "Slow, steady.",
                                                     "image": "data:image/jpeg;base64," +
                                                              base64.b64encode(jpg("sheet")).decode()}])
    assert [c[1:] for c in gem.calls] == [c[1:] for c in direct.calls]

    led = fixes.read(st.b, "films", KEY)[0]
    assert led["open"] == {} and len(led["calls"]) == len(gem.calls)
    assert all(c["what"] == "keyframe" and c["request"] for c in led["calls"])


def test_a_generate_button_draws_with_the_films_house_look(bucket):
    """The film's house look for people (a manifest's "house_look", saved in its styleProfile) reaches the site's
    Generate buttons as part of the styleProfile they send: a sheet and a keyframe carry it in their style block."""
    from paperwing import house_look as H
    svc, gem = make_service(bucket)
    p = project(bucket)
    style = {**p["styleProfile"], "houseLook": H.text("chinese"), "houseLookName": "chinese"}
    status, out = svc.handle("style-sheet", {"title": p["title"], "styleProfile": style, "imageQuality": "high",
                                             "character": {"id": "kuafu", "name": "夸父", "role": "Hero",
                                                           "description": "A giant in a hemp tunic"}}, claims())
    assert status == 200, out
    status, out = svc.handle("keyframe", {"storyTitle": p["title"], "sceneTitle": "Beat 1", "visualPrompt": "Visual 1",
                                          "backgroundTone": "daylight-paper", "styleProfile": style,
                                          "imageQuality": "high", "useCastMode": True}, claims())
    assert status == 200, out
    texts = [part["text"] for _, _, body in gem.calls for part in body["contents"][0]["parts"] if "text" in part]
    assert len(texts) == 2 and all("\n- " + H.text("chinese") + "\n- Strict constraints:" in t for t in texts)


def test_pictures_that_are_not_the_studios_files_are_refused_before_anything_is_spent(bucket):
    svc, gem = make_service(bucket)
    p = project(bucket)
    for image in ("/etc/passwd", "media/kf-1.jpg", "https://example.com/x.png", "/src/assets/images/../../x.png",
                  f"https://storage.googleapis.com/other-bucket/films/{KEY}/media/kf-1.jpg",
                  RAW + "no-such-picture.jpg"):
        status, out = svc.handle("animate", {"keyframeImage": image, "styleProfile": p["styleProfile"],
                                             "durationSec": 6}, claims())
        assert status == 400, (image, out)
    status, out = svc.handle("animate", {"styleProfile": p["styleProfile"]}, claims())
    assert (status, out["error"]) == (400, "Generate a scene keyframe before rendering AI video.")
    assert gem.calls == []
    assert fixes.ledger_object("films", KEY) not in bucket["fake"].objects


def test_a_clip_past_the_fix_budget_is_refused_and_one_within_it_is_saved(bucket):
    svc, gem = make_service(bucket)
    p = project(bucket)
    kf = bucket["st"].b.signed_url(film_file(bucket, "media/kf-1.jpg"))
    fixes.set_cap(bucket["st"].b, "films", KEY, 0.2)
    body = {"keyframeImage": kf, "motionPrompt": "The hare hops", "styleProfile": p["styleProfile"], "durationSec": 6,
            "language": "en", "narrationText": "The hare laughs."}
    status, out = svc.handle("animate", body, claims())
    assert status == 402 and "fixes have $0.20 of their $0.20 budget left" in out["error"]
    assert gem.calls == []
    fixes.set_cap(bucket["st"].b, "films", KEY, 5)
    status, out = svc.handle("animate", body, claims())
    assert status == 200, out
    assert set(out) == {"videoDataUrl", "mimeType", "interactionId", "durationSec"}
    assert signed(out["videoDataUrl"], f"films/{KEY}/media/studio-clip-") and out["videoDataUrl"].split("?")[0].endswith(".mp4")
    s = fixes.summary(fixes.read(bucket["st"].b, "films", KEY)[0])
    assert s["runningUsd"] == 0 and 0.3 < s["spentUsd"] < 0.6


def test_a_one_take_session_and_a_cue_come_back_as_links(bucket):
    svc, gem = make_service(bucket)
    scenes = [{"id": "a", "title": "A", "narrationText": "The hare laughs at the slow tortoise.",
               "musicMood": "heroic-warm"},
              {"id": "b", "title": "B", "narrationText": "The tortoise crosses the line first.", "musicMood": "x"}]
    status, out = svc.handle("narration-session", {"scenes": scenes, "language": "en", "voiceName": "Kore"}, claims())
    assert status == 200, out
    assert [s["sceneId"] for s in out["segments"]] == ["a", "b"]
    for s in out["segments"]:
        assert signed(s["audioDataUrl"], f"films/{KEY}/media/studio-voice-")
    for t in out["masterTracks"]:
        assert signed(t["audioDataUrl"], f"films/{KEY}/media/studio-take-")
    status, out = svc.handle("music", {"musicPrompt": "  warm glockenspiel ", "mood": "joyful-finale"}, claims())
    assert status == 200 and set(out) == {"audioDataUrl", "notes"}
    assert signed(out["audioDataUrl"], f"films/{KEY}/media/studio-cue-")
    assert svc.handle("music", {"musicPrompt": " "}, claims()) == (400, {"error": "Music prompt is required."})


def test_over_http_only_the_sites_pages_with_a_ticket_get_an_answer(bucket):
    svc, gem = make_service(bucket)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), V.make_handler(svc, {"https://site.test"}))
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    try:
        code, h, _ = call("OPTIONS", "/api/pipeline/music", headers={"Origin": "https://site.test",
                                                                    "Access-Control-Request-Method": "POST"})
        assert code == 204 and h["Access-Control-Allow-Origin"] == "https://site.test"
        assert "authorization" in h["Access-Control-Allow-Headers"]
        code, h, _ = call("OPTIONS", "/api/pipeline/music", headers={"Origin": "https://evil.test"})
        assert code == 403 and "Access-Control-Allow-Origin" not in h
        code, _, raw = call("GET", "/api/health")
        assert code == 200 and json.loads(raw)["hasKey"] is True
        site = {"Origin": "https://site.test", "Content-Type": "application/json"}
        code, h, raw = call("POST", "/api/pipeline/music", {"musicPrompt": "m"}, site)
        assert code == 401 and "no ticket" in json.loads(raw)["error"]
        assert h["Access-Control-Allow-Origin"] == "https://site.test"
        tok, _ = ticket.issue(KEY_A[0], SA, "films", KEY)
        code, _, raw = call("POST", "/api/pipeline/music", {"musicPrompt": "m"},
                            {"Origin": "https://evil.test", "Authorization": f"Bearer {tok}"})
        assert code == 403
        code, _, raw = call("POST", "/api/pipeline/music", {"musicPrompt": "m"}, {**site, "Authorization": f"Bearer {tok}"})
        assert code == 200 and signed(json.loads(raw)["audioDataUrl"], f"films/{KEY}/media/studio-cue-")
        old, _ = ticket.issue(KEY_A[0], SA, "films", KEY, now=1_000_000)
        code, _, raw = call("POST", "/api/pipeline/music", {"musicPrompt": "m"}, {**site, "Authorization": f"Bearer {old}"})
        assert code == 401 and "expired" in json.loads(raw)["error"]
        code, _, _ = call("POST", "/api/pipeline/nothing", {}, {**site, "Authorization": f"Bearer {tok}"})
        assert code == 404
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------------------------- the site keeps it
def test_the_site_keeps_a_file_a_generate_button_made_and_refuses_a_forged_one(studio, bucket):
    svc, _ = make_service(bucket)
    made = svc.keep("films", KEY, "data:image/png;base64," + base64.b64encode(png(seed=7)).decode(), "keyframe")
    h = studio()
    h["login"]()
    js = h["json"]

    def film():
        return next(p for p in js("GET", "/api/ui/projects")[1]["projects"] if p["storyvidFolder"] == KEY)

    f = film()
    f["scenes"][0]["keyframeImage"] = made
    sv = f["storyvidStorage"]
    code, out = js("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                            "project": f})
    assert code == 200, out
    code, out = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": out["draftGen"]})
    assert code == 200, out
    rec = bucket["st"].record("films", KEY)
    rel = json.loads(rec["records"]["project.json"])["scenes"][0]["keyframeImage"]
    assert rel.startswith("media/studio-keyframe-") and rec["files"][rel]["object"] in made
    assert rec["files"][rel]["sha256"] == hashlib.sha256(png(seed=7)).hexdigest()
    assert signed(film()["scenes"][0]["keyframeImage"], f"films/{KEY}/media/studio-keyframe-")

    # a file whose name in the project does not match its content, and another film's file, are refused
    fake = bucket["fake"]
    data = png(seed=8)
    sha = hashlib.sha256(data).hexdigest()
    forged = f"films/{KEY}/media/studio-keyframe-{sha[:12]}.{sha[:8]}.png"
    fake.put(forged, data, {"rel": "media/sheet-tortoise.jpg", "sha256": sha})
    other = f"films/pw_other/media/studio-keyframe-{sha[:12]}.{sha[:8]}.png"
    fake.put(other, data, {"rel": f"media/studio-keyframe-{sha[:12]}.png", "sha256": sha})
    for obj in (forged, other):
        f = film()
        f["scenes"][1]["keyframeImage"] = bucket["st"].b.signed_url(obj)
        sv = f["storyvidStorage"]
        code, out = js("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                                "project": f})
        assert code == 400 and "is not one of this film's files" in out["error"], out


def test_a_storyboard_asks_for_the_beats_the_film_length_says_and_otherwise_sends_paperwings_request(bucket):
    text = "夸父追赶太阳，" * 160  # ~1120 characters read aloud: ~362 s, so about 45 beats from the story text
    base = {"title": "Kuafu", "nativeTitle": "夸父逐日", "language": "zh", "sourceText": text}
    n = P.story_beats(text, "zh")
    assert n == 45

    def direct(beats=None):
        gem = FakeGemini()
        ai = Client(api_key="test", ledger=Ledger(), session=gem, log=lambda *a: None)
        P.generate_storyboard(ai, "Kuafu", "夸父逐日", "zh", text, False, **({"beats": beats} if beats else {}))
        return [c[1:] for c in gem.calls]

    for beats, asked in ((None, None), ("paperwing", None), ("story", n), (12, 12)):
        svc, gem = make_service(bucket)
        status, out = svc.handle("storyboard", {**base, **({"beats": beats} if beats else {})}, claims())
        assert status == 200, (beats, out)
        assert [c[1:] for c in gem.calls] == direct(asked), beats
        instruction = gem.calls[0][2]["systemInstruction"]["parts"][0]["text"]
        assert ("Break the provided story into 5 to 8 cohesive visual beats" in instruction) == (asked is None)
        if asked:
            assert f"Break the provided story into about {asked} cohesive visual beats" in instruction
    led = fixes.read(bucket["st"].b, "films", KEY)[0]
    assert led["open"] == {}

    for bad in ("Story", 4, 61, 12.5, True, "35"):
        svc, gem = make_service(bucket)
        status, out = svc.handle("storyboard", {**base, "beats": bad}, claims())
        assert status == 400 and out["error"].startswith('beats is "story", "paperwing" or a whole number'), bad
        assert gem.calls == []


def test_a_long_storyboard_is_held_against_the_fix_budget_at_more_than_a_short_one():
    from paperwing.estimate import STORYBOARD_USD, storyboard_usd
    assert storyboard_usd() == storyboard_usd(7) == storyboard_usd(20) == STORYBOARD_USD
    assert storyboard_usd(40) == round(2 * STORYBOARD_USD, 4) and storyboard_usd(60) == round(3 * STORYBOARD_USD, 4)
