"""Paperwing's own screens over the bucket (paperwing/webapp/paperwing_ui.py): the Library in Paperwing's order with the
caterpillar pilot as Paperwing ships it, a story's versions, an older version opened read-only, changes kept in the
film's draft, and Save Version, Discard and Continue from version N."""
from __future__ import annotations

import json

from paperwing.studio import pilot_projects
from tests.site_fixtures import KEY, PILOT_ART, bucket, studio  # noqa: F401  (pytest fixtures)


def stories(js):
    code, body = js("GET", "/api/ui/projects")
    assert code == 200, body
    return body["projects"]


def test_the_library_is_paperwings_pilots_in_order_then_the_other_films(studio):
    s = studio(STUDIO_VIEW_PASSWORD="view-pass")
    js = s["json"]
    assert js("GET", "/api/ui/projects")[0] == 401
    js("POST", "/api/login", {"password": "view-pass"})
    ps = stories(js)
    pilots = [p["id"] for p in pilot_projects()]
    assert [p["id"] for p in ps[:len(pilots)]] == pilots  # no film of a pilot here: each as Paperwing ships it
    assert ps[0]["id"] == "pilot-caterpillar" and ps[0]["storyvidStorage"]["where"] == "template"
    assert ps[0]["coverImage"].startswith("https://raw.githubusercontent.com/")
    film = ps[-1]
    assert film["storyvidFolder"] == KEY
    st = film["storyvidStorage"]
    assert st["key"] == KEY and st["version"] == st["latest"] == 1 and st["readOnly"] and not st["canSave"]
    assert film["scenes"][0]["keyframeImage"].startswith("https://storage.googleapis.com/")


def test_changes_are_kept_in_the_draft_and_save_version_makes_the_next_version(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    film = stories(js)[-1]
    assert film["storyvidStorage"]["canSave"] and film["storyvidStorage"]["draftGen"] == "0"
    film["scenes"][0]["narrationText"] = "The hare laughs, and laughs."
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film,
                                             "session": "tab-1"})
    assert code == 200 and body["draft"] and body["base"] == 1 and body["what"] == "scene 1: words", body
    film["scenes"][0]["motionPrompt"] = "Ears flop."
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": body["draftGen"], "project": film})
    assert code == 200 and body["what"] == "scene 1: motion prompt, words"
    assert st.latest_number("films", KEY) == 1  # changes are not versions
    # the Library, the editor and the versions page all show the draft
    lib = stories(js)[-1]
    assert lib["storyvidStorage"]["draft"] and lib["scenes"][0]["motionPrompt"] == "Ears flop."
    assert lib["scenes"][0]["keyframeImage"].startswith("https://storage.googleapis.com/")
    code, v = js("GET", f"/api/ui/versions?key={KEY}")
    assert v["draft"]["base"] == 1 and v["draft"]["what"] == "scene 1: motion prompt, words"
    assert not v["draft"]["stale"]
    code, latest = js("GET", f"/api/ui/project?key={KEY}&version=1")  # the saved version itself: read-only now
    assert latest["project"]["storyvidStorage"]["readOnly"] and latest["project"]["storyvidStorage"]["hasDraft"]
    gen = body["draftGen"]
    code, body = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen, "label": "first cut"})
    assert code == 200 and body["version"] == 2 and body["label"] == "first cut", body
    rec = st.record("films", KEY)
    p = json.loads(rec["records"]["project.json"])
    assert p["scenes"][0]["narrationText"] == "The hare laughs, and laughs."
    assert p["scenes"][0]["keyframeImage"] == "media/kf-1.jpg"  # links went back to references
    assert p["referenceSheetImage"] == PILOT_ART and p["id"] == "custom-1"
    assert "storyvidStorage" not in p and "storyvidFolder" not in p
    h = st.history("films", KEY)[-1]
    assert h["what"] == "scene 1: motion prompt, words" and h["label"] == "first cut" and h["by"] == "studio"
    assert h["session"] == "tab-1"
    assert not stories(js)[-1]["storyvidStorage"]["draft"]
    # nothing unsaved: Save Version makes nothing
    code, body = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": body["draftGen"]})
    assert code == 200 and body["changed"] is False and body["version"] == 2
    # a change undone is no draft
    film = stories(js)[-1]
    gen = film["storyvidStorage"]["draftGen"]
    film["sourceText"] = "Changed."
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": gen, "project": film})
    assert body["draft"]
    film["sourceText"] = stories(js)[-1]["sourceText"] = p["sourceText"]
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": body["draftGen"], "project": film})
    assert code == 200 and body["draft"] is False and js("GET", f"/api/ui/versions?key={KEY}")[1]["draft"] is None


def test_the_films_house_look_stays_in_its_style_through_a_draft_and_a_version(studio, bucket):
    """A key the screens do not know in the film's styleProfile (the house look a manifest saved: "houseLook",
    "houseLookName") is served with the film and kept by every change saved from the screens."""
    s = studio()
    js = s["json"]
    s["login"]()
    film = stories(js)[-1]
    film["styleProfile"] = {**film["styleProfile"], "houseLook": "PEOPLE, THE PAPERWING HOUSE LOOK: round faces.",
                            "houseLookName": "people"}
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})
    assert code == 200 and body["draft"], body
    film = stories(js)[-1]
    assert film["styleProfile"]["houseLookName"] == "people"
    film["scenes"][0]["narrationText"] = "The hare laughs."  # another change, made on top
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": body["draftGen"], "project": film})
    assert code == 200, body
    code, body = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": body["draftGen"]})
    assert code == 200 and body["version"] == 2, body
    p = json.loads(bucket["st"].record("films", KEY)["records"]["project.json"])
    assert p["styleProfile"]["houseLook"] == "PEOPLE, THE PAPERWING HOUSE LOOK: round faces."
    assert p["styleProfile"]["houseLookName"] == "people" and p["scenes"][0]["narrationText"] == "The hare laughs."
    assert stories(js)[-1]["styleProfile"]["houseLookName"] == "people"


def test_discard_continue_from_a_version_and_a_draft_a_run_overtook(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    film = stories(js)[-1]
    film["sourceText"] = "Version two's telling."
    gen = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})[1]["draftGen"]
    gen = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen})[1]["draftGen"]
    film["sourceText"] = "Abandoned."
    gen = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": gen, "project": film})[1]["draftGen"]
    code, body = js("POST", "/api/ui/discard", {"key": KEY, "draftGen": gen})
    assert code == 200 and not body["draft"]
    code, cur = js("GET", f"/api/ui/project?key={KEY}")
    assert cur["project"]["sourceText"] == "Version two's telling." and not cur["project"]["storyvidStorage"]["draft"]
    # Continue from version 1: a draft holding version 1, no version until Save Version
    code, body = js("POST", "/api/ui/continue", {"key": KEY, "version": 1})
    assert code == 200 and body["draft"] and body["base"] == 2 and st.latest_number("films", KEY) == 2
    code, cur = js("GET", f"/api/ui/project?key={KEY}")
    sv = cur["project"]["storyvidStorage"]
    assert sv["draft"] and sv["restoredFrom"] == 1 and sv["canSave"]
    assert cur["project"]["sourceText"] != "Version two's telling."
    assert cur["project"]["scenes"][0]["keyframeImage"].startswith("https://storage.googleapis.com/")
    assert js("POST", "/api/ui/continue", {"key": KEY, "version": 2})[1].get("draftOpen")  # asks first
    # a run saves version 3 meanwhile: Save Version asks before putting the draft on top
    st.restore("films", KEY, 2, by="workflow")
    code, body = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": sv["draftGen"]})
    assert code == 409 and body["stale"] and body["latest"] == 3 and body["base"] == 2
    code, body = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": sv["draftGen"], "force": True})
    assert code == 200 and body["version"] == 4
    h = st.history("films", KEY)[-1]
    assert h["what"] == "on version 2: from version 1" and h["restoredFrom"] == "1"


def test_a_draft_a_run_overtook_still_says_every_change_since_its_own_version(studio, bucket):
    """A draft started on version 1 and a run then saved version 2: each further change is measured against version
    1 (the draft's base), not against the draft itself, so the note keeps every change and sending the same content
    again does not close the draft as "back to version 1"."""
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    film = stories(js)[-1]
    film["scenes"][0]["narrationText"] = "Change A."
    code, b = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})
    assert code == 200 and b["what"] == "scene 1: words", b
    rec = st.record("films", KEY)  # a run saves version 2 meanwhile
    st.save("films", KEY, {k: rec[k] for k in ("records", "files", "renders")}, 1, by="run", what="run")
    film["scenes"][1]["narrationText"] = "Change B."
    code, b = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": b["draftGen"], "project": film})
    assert code == 200 and b["stale"] and b["what"] == "scene 1: words; scene 2: words", b
    assert js("GET", f"/api/ui/versions?key={KEY}")[1]["draft"]["what"] == "scene 1: words; scene 2: words"
    code, again = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": b["draftGen"], "project": film})
    assert code == 200 and again["draft"] and again["changed"], again
    draft = js("GET", f"/api/ui/versions?key={KEY}")[1]["draft"]
    assert draft and draft["what"] == "scene 1: words; scene 2: words", draft
    code, out = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": again["draftGen"], "force": True})
    assert code == 200 and out["version"] == 3
    assert st.history("films", KEY)[-1]["what"] == "on version 1: scene 1: words; scene 2: words"


def test_two_windows_and_a_viewer_and_a_browser_made_file_are_refused(studio):
    s = studio(STUDIO_VIEW_PASSWORD="view-pass")
    js = s["json"]
    js("POST", "/api/login", {"password": "view-pass"})
    film = stories(js)[-1]
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})
    assert code in (401, 403)
    assert js("POST", "/api/ui/commit", {"key": KEY})[0] in (401, 403)
    s["login"]()
    film["scenes"][1]["motionPrompt"] = "Faster"
    assert js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})[0] == 200
    film["scenes"][1]["motionPrompt"] = "Slower"  # another window that read the film before the draft existed
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})
    assert code == 409 and body["conflict"]
    gen = body["draftGen"]
    film["scenes"][1]["keyframeImage"] = "data:image/png;base64,AAAA"
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": gen, "project": film})
    assert code == 400 and "browser" in body["error"]


def test_versions_newest_first_with_experiments_and_an_old_one_opens_read_only(studio):
    s = studio()
    js = s["json"]
    s["login"]()
    film = stories(js)[-1]
    film["sourceText"] = "A new telling."
    gen = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "draftGen": "0", "project": film})[1]["draftGen"]
    js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen})
    code, v = js("GET", f"/api/ui/versions?key={KEY}")
    assert code == 200 and v["latest"] == 2
    assert [x["version"] for x in v["versions"]] == [2, 1] and v["versions"][0]["what"] == "story"
    assert [e["film"] for e in v["experiments"]] == ["tortoise-try"]
    assert v["experiments"][0]["note"] == "new motion prompt"
    e = v["experiments"][0]  # each of its versions, newest first: the page draws a row for each
    assert [x["version"] for x in e["history"]] == list(range(e["versions"], 0, -1))
    assert e["history"][0]["note"] == e["note"] and e["history"][0]["version"] == e["version"]
    code, old = js("GET", f"/api/ui/project?key={KEY}&version=1")
    assert code == 200
    st = old["project"]["storyvidStorage"]
    assert st["version"] == 1 and st["latest"] == 2 and st["readOnly"] and not st["canSave"] and st["canEdit"]
    assert old["project"]["sourceText"] != "A new telling."
    code, new = js("GET", f"/api/ui/project?key={KEY}")
    assert new["project"]["storyvidStorage"]["canSave"] and new["project"]["sourceText"] == "A new telling."
    code, exp = js("GET", f"/api/ui/project?key={v['experiments'][0]['key']}")
    assert code == 200 and exp["project"]["storyvidStorage"]["readOnly"]  # promote an experiment; never save into it


def test_the_first_save_of_a_pilot_without_a_film_creates_the_film(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    cat = stories(js)[0]
    cat["scenes"][0]["narrationText"] = "A little egg on a leaf."
    code, body = js("POST", "/api/ui/save", {"key": None, "base": 0, "project": cat, "session": "t"})
    assert code == 200 and body["created"] and body["version"] == 1 and body["draft"], body
    film = body["key"]
    assert film == "pw_very_hungry_caterpillar"
    p = json.loads(bucket["st"].record("films", film)["records"]["project.json"])  # version 1: the pilot as shipped
    assert p["id"] == "pilot-caterpillar" and p["coverImage"].startswith("/src/assets/images/pilot_caterpillar_")
    assert p["scenes"][0]["narrationText"] != "A little egg on a leaf."
    assert bucket["st"].history("films", film)[0]["what"] == "the pilot as Paperwing ships it"
    assert js("POST", "/api/ui/save", {"key": None, "base": 0, "project": cat})[0] == 409
    ps = stories(js)
    assert ps[0]["storyvidFolder"] == film and ps[0]["storyvidStorage"]["where"] == "bucket"
    assert ps[0]["storyvidStorage"]["draft"] and ps[0]["scenes"][0]["narrationText"] == "A little egg on a leaf."


def test_a_pilot_without_a_film_names_the_film_its_first_change_creates(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    cat = stories(js)[0]
    # the Google Cloud panel's destination is the film the first save creates, never synced; the pilot's own
    # archiveRef (none) is what a save puts back
    assert cat["storyvidStorage"]["where"] == "template"
    assert cat["archiveRef"] == {"series": "films", "project": "pw_very_hungry_caterpillar", "autoSave": False}
    assert "archiveRef" in cat["storyvidStorage"] and cat["storyvidStorage"]["archiveRef"] is None
    cat["scenes"][0]["narrationText"] = "A little egg on a leaf."
    code, body = js("POST", "/api/ui/save", {"key": None, "base": 0, "project": cat, "session": "t"})
    assert code == 200 and body["created"] and body["key"] == cat["archiveRef"]["project"], body
    assert "archive" not in body["what"].lower()  # the panel's box is not a change to the story
    d = json.loads(bucket["st"].working(bucket["st"].draft_object("films", body["key"]))[0]["records"]["project.json"])
    assert "archiveRef" not in d
    ps = stories(js)
    assert ps[0]["archiveRef"]["project"] == body["key"] and ps[0]["archiveRef"]["lastSyncedAt"]
    assert ps[0]["storyvidStorage"]["syncedBy"] == "studio"  # the version the draft started from, saved here


def test_the_panel_says_who_saved_the_version_on_screen(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    film = stories(js)[-1]
    rec = bucket["st"].record("films", KEY)
    assert film["storyvidStorage"]["syncedBy"] == rec.get("by")
    assert film["archiveRef"]["lastSyncedAt"]


def test_versions_show_branches_experiments_from_experiments_and_promotions(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    st.transfer("experiments", "tortoise-try", "experiments", "tortoise-try-b", by="t", new_only=True)  # a branch of it
    st.transfer("experiments", "tortoise-try", "films", KEY, by="t")  # promoted: film version 2
    code, v = js("GET", f"/api/ui/versions?key={KEY}")
    assert code == 200, v
    exps = {e["film"]: e for e in v["experiments"]}
    assert exps["tortoise-try"]["from"] == {"area": "films", "film": KEY, "version": 1}
    assert exps["tortoise-try"]["promotedAs"] == [{"version": 2, "from": exps["tortoise-try"]["version"]}]
    assert exps["tortoise-try-b"]["from"]["area"] == "experiments"
    assert exps["tortoise-try-b"]["from"]["film"] == "tortoise-try" and exps["tortoise-try-b"]["promotedAs"] == []
    assert exps["tortoise-try"]["promoted"] == 2 and exps["tortoise-try-b"]["promoted"] is None
    st.mark("experiments", "tortoise-try", "t", verdict="pass")  # a verdict after the promotion: still promoted
    exps = {e["film"]: e for e in js("GET", f"/api/ui/versions?key={KEY}")[1]["experiments"]}
    assert exps["tortoise-try"]["promoted"] == 2 and exps["tortoise-try"]["promotedAs"][0]["from"] < exps["tortoise-try"]["version"]
    assert v["versions"][0]["parent"].startswith("experiments/tortoise-try@")
    # a draft overtaken by a newer version and saved anyway records the version it started from
    film = stories(js)[-1]
    gen = film["storyvidStorage"]["draftGen"]
    film["sourceText"] = "Mine."
    gen = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": gen, "project": film})[1]["draftGen"]
    st.restore("films", KEY, 1, by="workflow")  # version 3
    assert js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen, "force": True})[1]["version"] == 4
    top = js("GET", f"/api/ui/versions?key={KEY}")[1]["versions"]
    assert top[0]["basedOn"] == "2" and top[1]["restoredFrom"] == "1"


def test_a_dub_language_the_film_is_not_set_to_plays_from_signed_links_and_saves_back_to_references(studio, bucket):
    """Kuafu v14: the film is set to Chinese and its English dub lives only in audioLocales.en. Switching to English
    in the Screening Room plays those voices and masters, so they need links like the active language's."""
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    rec = st.record("films", KEY)
    p = json.loads(rec["records"]["project.json"])
    voice = p["scenes"][0]["narrationAudio"]
    files = dict(rec["files"])
    for rel in ("media/voice-1-en.wav", "media/master-ch1-en.wav"):  # the dub's own files (each name its own object)
        files[rel] = {**files[voice], "object": files[voice]["object"].replace(".wav", "-" + rel[6:-4] + ".wav")}
    first = p["scenes"][0]["id"]
    p["activeAudioLocale"] = p.get("language") or "zh"
    p["audioLocales"] = {"en": {"language": "en", "masterNarrationTracks": {"onetake-ch1": "media/master-ch1-en.wav"},
                                "scenes": {first: {"narrationText": "Long ago.", "narrationAudio": "media/voice-1-en.wav"}}}}
    new = {"records": {**rec["records"], "project.json": json.dumps(p)}, "files": files, "renders": rec["renders"]}
    st.save("films", KEY, new, rec["version"], by="t", what="dubbed")
    film = next(x for x in stories(js) if x["storyvidStorage"]["key"] == KEY)
    en = film["audioLocales"]["en"]
    assert en["scenes"][first]["narrationAudio"].startswith("https://storage.googleapis.com/")
    assert en["masterNarrationTracks"]["onetake-ch1"].startswith("https://storage.googleapis.com/")
    film["sourceText"] = "Changed."
    code, r = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": film["storyvidStorage"]["draftGen"],
                                          "project": film})
    assert code == 200, r
    code, c = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": r["draftGen"]})
    assert code == 200, c
    saved = json.loads(st.record("films", KEY)["records"]["project.json"])["audioLocales"]["en"]
    assert saved["scenes"][first]["narrationAudio"] == "media/voice-1-en.wav"
    assert saved["masterNarrationTracks"] == {"onetake-ch1": "media/master-ch1-en.wav"}


def test_links_anywhere_in_the_project_go_back_to_references_and_a_stray_signed_link_is_refused(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    st = bucket["st"]
    rec = st.record("films", KEY)
    p = json.loads(rec["records"]["project.json"])
    # the active language's own copy, as locales.snapshot_current_audio_locale (and Paperwing) keep it: the same
    # references a second time, outside the media fields
    p["activeAudioLocale"] = "en"
    p["audioLocales"] = {"en": {"language": "en", "scenes": {sc["id"]: {"narrationAudio": sc.get("narrationAudio")}
                                                              for sc in p["scenes"]}}}
    new = {k: rec[k] for k in ("records", "files", "renders")}
    new["records"] = {**new["records"], "project.json": json.dumps(p)}
    st.save("films", KEY, new, rec["version"], by="t", what="dubbed")
    film = next(x for x in stories(js) if x["storyvidStorage"]["key"] == KEY)
    first = film["scenes"][0]["id"]
    assert p["scenes"][0]["narrationAudio"]
    assert film["audioLocales"]["en"]["scenes"][first]["narrationAudio"].startswith("https://storage.googleapis.com/")
    film["scenes"][0]["narrationText"] = "Changed."
    code, r = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "draftGen": film["storyvidStorage"]["draftGen"],
                                          "project": film})
    assert code == 200, r
    code, c = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": r["draftGen"]})
    assert code == 200 and c["version"] == 3, c
    saved = st.record("films", KEY)["records"]["project.json"]
    assert "X-Goog-Signature" not in saved and "storage.googleapis.com" not in saved
    assert json.loads(saved)["audioLocales"]["en"]["scenes"][first]["narrationAudio"] == p["scenes"][0]["narrationAudio"]
    # a signed link to anything else (another bucket, an expired copy pasted in) is refused rather than kept
    film = stories(js)[-1]
    film["audioLocales"]["en"]["scenes"][first]["narrationAudio"] = (
        "https://storage.googleapis.com/another-bucket/x.wav?X-Goog-Algorithm=GOOG4-RSA-SHA256&X-Goog-Signature=ab")
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 3, "draftGen": film["storyvidStorage"]["draftGen"],
                                             "project": film})
    assert code == 400 and "audioLocales.en.scenes" in body["error"], body
    # a link into this bucket that is not one of the film's files is refused too
    film["audioLocales"]["en"]["scenes"][first]["narrationAudio"] = \
        f"https://storage.googleapis.com/{st.b.name}/films/other/media/x.wav?X-Goog-Signature=ab"
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 3, "draftGen": film["storyvidStorage"]["draftGen"],
                                             "project": film})
    assert code == 400, body


def test_a_verdict_shows_on_the_version_it_was_given_on():
    from paperwing.webapp.paperwing_ui import PaperwingUI
    h = [{"version": 1, "what": "run"},
         {"version": 2, "what": "verdict: pass; note", "verdict": "pass", "verdictBy": "Claude"},
         {"version": 3, "what": "3 clips", "verdict": "pass", "verdictBy": "Claude"},  # a later run carries it
         {"version": 4, "what": "verdict: pass", "verdict": "pass", "verdictBy": "Claude"},  # marked again
         {"version": 5, "what": "2 clips", "verdict": "pass", "verdictBy": "Claude"},
         {"version": 6, "what": "verdict: fail", "verdict": "fail", "verdictBy": "owner"}]
    assert PaperwingUI.verdict_on(h) == [None, 2, 2, 4, 4, 6]
