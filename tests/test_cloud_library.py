"""Paperwing's Google Drive panel and Drive Library over the bucket (paperwing/webapp/cloud_library.py): Browse, each
scene's earlier takes and Restore, Lock as Golden Master, and Sync: its plan, a version in the film's own folder, and a
copy into a new folder that the story then opens as."""
from __future__ import annotations

import json

import pytest

from tests.site_fixtures import BUCKET, KEY, bucket, studio  # noqa: F401  (pytest fixtures)


def film_of(js, key=KEY):
    code, body = js("GET", "/api/ui/projects")
    assert code == 200, body
    return next(p for p in body["projects"] if p["storyvidFolder"] == key)


def edit(js, film, text="The hare naps under the oak."):
    film["scenes"][0]["narrationText"] = text
    st = film["storyvidStorage"]
    code, body = js("POST", "/api/ui/save", {"key": st["key"], "base": st["version"], "draftGen": st["draftGen"],
                                             "project": film})
    assert code == 200 and body["draft"], body
    return body


def test_browse_lists_every_film_with_its_folder_in_cloud_console(studio):
    s = studio(STUDIO_VIEW_PASSWORD="view-pass")
    js = s["json"]
    assert js("GET", "/api/ui/archives")[0] == 401
    js("POST", "/api/login", {"password": "view-pass"})
    code, body = js("GET", "/api/ui/archives")
    assert code == 200 and body["readOnly"], body
    (card,) = body["archives"]  # experiments are not cards: they are on the film's versions page
    assert card["archiveKey"] == f"films/{KEY}" and card["series"] == "films" and card["project"] == KEY
    assert card["folderUrl"].startswith(f"https://console.cloud.google.com/storage/browser/{BUCKET}/films/{KEY}")
    assert card["sceneCount"] >= 1 and card["version"] == 1 and card["locked"] is False and card["updatedAt"] > 0
    assert card["availableLocales"]
    # Browse lists the story on screen, not every story
    story = card["projectId"]
    assert [c["project"] for c in js("GET", f"/api/ui/archives?story={story}")[1]["archives"]] == [KEY]
    assert js("GET", "/api/ui/archives?story=another-story")[1]["archives"] == []
    # the panel's destination box: Cloud Storage / Paperwing / films / <film>, synced when the version was saved
    ref = film_of(js)["archiveRef"]
    assert ref["series"] == "films" and ref["project"] == KEY and ref["lastSyncedAt"] > 0
    # a viewer may look but not change anything
    assert js("POST", "/api/ui/lock", {"key": KEY, "locked": True})[0] == 403
    assert js("POST", "/api/ui/plan", {"key": KEY})[0] == 403


def test_nothing_is_read_without_a_sign_in(studio):
    """The API asks for a sign-in exactly when the pages do (middleware.ts: once any password is set). Load and plan
    answer whole films with signed links, so they are reads too: a POST that copies the site's Origin gets nothing."""
    for env in ({}, {"STUDIO_VIEW_PASSWORD": "view-pass"}):  # the studio password alone locks reading as well
        s = studio(**env)
        js = s["json"]
        for method, path, body in (("GET", "/api/ui/projects", None), ("GET", f"/api/ui/versions?key={KEY}", None),
                                   ("GET", f"/api/ui/project?key={KEY}&version=1", None),
                                   ("GET", f"/api/ui/takes?key={KEY}", None), ("GET", "/api/ui/archives", None),
                                   ("POST", "/api/ui/load", {"key": KEY}), ("POST", "/api/ui/plan", {"key": KEY}),
                                   ("POST", "/api/ui/save", {"key": KEY}), ("POST", "/api/ui/sync", {"key": KEY}),
                                   ("GET", "/api/films?area=films", None), ("GET", f"/api/projects/{KEY}/history", None)):
            code, err = js(method, path, body)
            assert code == 401 and err["login"] is True and "storage.googleapis.com" not in json.dumps(err), (env, path)
        s["login"]()
        code, got = js("POST", "/api/ui/load", {"key": KEY})
        assert code == 200 and got["project"]["storyvidStorage"]["key"] == KEY
    # with no password at all (a local preview) everything is open, as the pages are
    assert studio(STUDIO_PASSWORD="")["json"]("GET", "/api/ui/projects")[0] == 200


def test_history_lists_earlier_takes_and_restore_puts_one_back_as_a_new_version(studio, bucket):
    st = bucket["st"]
    st.push(bucket["folder"], "films", KEY, by="test")  # version 2: a new take of scene 2's clip
    s = studio()
    js = s["json"]
    s["login"]()
    code, body = js("GET", f"/api/ui/takes?key={KEY}")
    assert code == 200, body
    (take,) = body["takes"]  # only the earlier take: the one in the film now is not history
    assert take["kind"] == "clip" and take["version"] == "v001" and take["department"] == "Scene 2 · clip"
    assert take["webViewLink"].startswith("https://storage.googleapis.com/") and take["mediaKind"] == "video"
    before = json.loads(st.record("films", KEY)["records"]["project.json"])["scenes"][1]["videoClipUrl"]
    code, out = js("POST", "/api/ui/restore", {"key": KEY, "scene": take["scene"], "kind": "clip",
                                                "take": take["take"]})
    assert code == 200 and out["version"] == 3 and out["changed"], out
    rec = st.record("films", KEY)
    clip = json.loads(rec["records"]["project.json"])["scenes"][1]["videoClipUrl"]
    assert clip != before and rec["files"][clip]["sha256"].startswith(take["take"])
    code, body = js("GET", f"/api/ui/takes?key={KEY}")  # now the newer one is the earlier take
    assert [t["version"] for t in body["takes"]] == ["v002"]


def test_take_puts_back_the_clip_a_beat_had_in_an_earlier_version(bucket, capsys):
    """store take (the workflow's take task): the Library's Restore by beat and version, for a session that keeps the
    best clip each beat has had over rounds of retakes."""
    from paperwing import store as S
    st = bucket["st"]
    st.push(bucket["folder"], "films", KEY, by="test")  # version 2: a new take of scene 2's clip
    first = st.record("films", KEY, 1)
    clip1 = json.loads(first["records"]["project.json"])["scenes"][1]["videoClipUrl"]
    sha1 = first["files"][clip1]["sha256"]
    assert S.main(["take", f"films/{KEY}", "2@1", "--by", "Claude"], store=st) == 0
    rec = st.record("films", KEY)
    assert rec["version"] == 3
    clip = json.loads(rec["records"]["project.json"])["scenes"][1]["videoClipUrl"]
    assert rec["files"][clip]["sha256"] == sha1  # beat 2 plays version 1's clip again; nothing was uploaded
    h = st.history("films", KEY)[-1]
    assert h["by"] == "Claude" and h["what"] == "clips put back: beat 2 from v1", h
    edits = json.loads(rec["records"]["studio.json"])["edits"]
    assert edits[-1]["field"] == "take:clip" and edits[-1]["new"]["fromVersion"] == 1
    # the same pick again changes nothing; beat 1 already plays version 1's clip
    assert S.main(["take", f"films/{KEY}", "2@1", "1@1"], store=st) == 0
    assert st.latest_number("films", KEY) == 3 and "nothing saved" in capsys.readouterr().out
    # a pick that names nothing is refused, and nothing is saved
    for bad in (["9@1"], ["2@7"], ["2"], ["2@1", "2@2"]):
        assert S.main(["take", f"films/{KEY}", *bad], store=st) == 2, bad
    assert st.latest_number("films", KEY) == 3


def test_take_with_k_also_puts_back_the_keyframe_that_clip_opened_on(bucket):
    """2@1k: beat 2's clip and its keyframe as version 1 had them, so the free review compares the clip's opening with
    the picture it was made from; the beat's visual prompt stays, so no run draws it again."""
    import os
    from paperwing import store as S
    st = bucket["st"]
    with open(os.path.join(bucket["folder"], "media", "kf-2.jpg"), "wb") as f:
        f.write(b"\xff\xd8\xff a redrawn keyframe")
    st.push(bucket["folder"], "films", KEY, by="test")  # version 2: scene 2 redrawn and animated again
    first = st.record("films", KEY, 1)
    then = json.loads(first["records"]["project.json"])["scenes"][1]
    shas = {k: first["files"][then[k]]["sha256"] for k in ("videoClipUrl", "keyframeImage")}
    prompt = json.loads(st.record("films", KEY)["records"]["project.json"])["scenes"][1].get("visualPrompt")
    assert S.main(["take", f"films/{KEY}", "2@1k", "--by", "Claude"], store=st) == 0
    rec = st.record("films", KEY)
    scene = json.loads(rec["records"]["project.json"])["scenes"][1]
    assert {k: rec["files"][scene[k]]["sha256"] for k in shas} == shas
    assert scene.get("visualPrompt") == prompt
    h = st.history("films", KEY)[-1]
    assert h["what"] == "clips put back: beat 2 from v1 (with its keyframe)", h
    edits = json.loads(rec["records"]["studio.json"])["edits"]
    assert [e["field"] for e in edits[-2:]] == ["take:clip", "take:keyframe"]
    # 2@1 after 2@1k changes nothing; a "k" with no version is refused
    assert S.main(["take", f"films/{KEY}", "2@1"], store=st) == 0
    assert st.latest_number("films", KEY) == 3
    assert S.main(["take", f"films/{KEY}", "2@k"], store=st) == 2


def test_a_golden_master_refuses_sync_restore_and_promote_until_unlocked(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    film = film_of(js)
    saved = edit(js, film)
    code, out = js("POST", "/api/ui/lock", {"key": KEY, "locked": True})
    assert code == 200 and out["locked"], out
    assert js("GET", "/api/ui/archives")[1]["archives"][0]["locked"] is True
    code, plan = js("POST", "/api/ui/plan", {"key": KEY, "folder": KEY})
    assert code == 200 and plan["isLockedInDrive"], plan
    code, err = js("POST", "/api/ui/sync", {"key": KEY, "folder": KEY, "draftGen": saved["draftGen"]})
    assert code == 409 and "Golden Master" in err["error"], err
    code, err = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": saved["draftGen"]})  # the versions page too
    assert code == 409 and "Golden Master" in err["error"]
    code, err = js("POST", "/api/projects/exp~tortoise-try/promote", {"film": KEY})
    assert code == 409 and "Golden Master" in err["error"]
    assert bucket["st"].latest_number("films", KEY) == 1
    from paperwing import store as S  # the CLI (and the workflow's promote task) asks the same lock
    assert S.main(["promote", "experiments/tortoise-try", f"films/{KEY}", "--by", "test"], store=bucket["st"]) == 2
    assert S.main(["restore", f"films/{KEY}@1", "--by", "test"], store=bucket["st"]) == 2
    assert bucket["st"].latest_number("films", KEY) == 1
    js("POST", "/api/ui/lock", {"key": KEY, "locked": False})
    code, out = js("POST", "/api/ui/sync", {"key": KEY, "folder": KEY, "draftGen": saved["draftGen"]})
    assert code == 200 and out["version"] == 2, out
    assert S.main(["promote", "experiments/tortoise-try", f"films/{KEY}", "--by", "test"], store=bucket["st"]) == 0
    assert bucket["st"].latest_number("films", KEY) == 3


def test_a_golden_master_refuses_every_save_and_fails_closed_when_its_lock_cannot_be_read(studio, bucket,
                                                                                          monkeypatch):
    """The lock is asked by the store itself (cloud_library.lock_guard), so no way of saving from the site can go
    round it; and a lock that cannot be read refuses the save instead of letting it through."""
    from paperwing import store as S
    st = bucket["st"]
    s = studio()
    js = s["json"]
    s["login"]()
    saved = edit(js, film_of(js))
    assert js("POST", "/api/ui/commit", {"key": KEY, "draftGen": saved["draftGen"]})[0] == 200
    assert st.latest_number("films", KEY) == 2
    assert js("POST", "/api/ui/lock", {"key": KEY, "locked": True})[0] == 200
    saved = edit(js, film_of(js), "Locked words.")
    code, err = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": saved["draftGen"]})
    assert code == 409 and "Golden Master" in err["error"] and err.get("locked") is True, (code, err)
    code, err = js("POST", "/api/projects/exp~tortoise-try/promote", {})
    assert code == 409 and "Golden Master" in err["error"], (code, err)
    latest = st.record("films", KEY)
    with pytest.raises(S.Locked):  # the site's own store refuses, whatever calls it
        s["app"].st.save("films", KEY, {k: latest[k] for k in ("records", "files", "renders")}, 2, by="studio")
    assert st.latest_number("films", KEY) == 2
    js("POST", "/api/ui/discard", {"key": KEY})
    js("POST", "/api/ui/lock", {"key": KEY, "locked": False})

    # the lock object cannot be read (the bucket is unwell): nothing is saved, and the cards say "locked"
    working = S.Store.working

    def unreadable(self, name):
        if name.startswith("renders/locks/"):
            raise S.StoreError(500, "the bucket did not answer")
        return working(self, name)
    monkeypatch.setattr(S.Store, "working", unreadable)
    saved = edit(js, film_of(js), "Words while the lock is unreadable.")  # a draft is not a version: it is kept
    code, err = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": saved["draftGen"]})
    assert code == 503 and "Could not check" in err["error"], (code, err)
    assert js("GET", "/api/ui/archives")[1]["archives"][0]["locked"] is True
    assert st.latest_number("films", KEY) == 2
    monkeypatch.setattr(S.Store, "working", working)
    code, out = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": saved["draftGen"]})
    assert code == 200 and out["version"] == 3, out


def test_sync_plans_then_saves_the_draft_as_the_folders_next_version(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    film = film_of(js)
    code, plan = js("POST", "/api/ui/plan", {"key": KEY, "folder": KEY})
    assert code == 200 and plan["toCreate"] == [] and plan["toUpdate"] == [], plan  # nothing to sync: up to date
    assert plan["unchangedCount"] > 0 and plan["folderDisplayPath"] == f"Cloud Storage / Paperwing / films / {KEY}"
    saved = edit(js, film)
    code, plan = js("POST", "/api/ui/plan", {"key": KEY, "folder": KEY})
    assert [u["file"]["relPath"] for u in plan["toUpdate"]] == ["project.json"] and plan["toCreate"] == []
    assert not plan["copy"] and not plan["stale"] and plan["renderNotices"] == []
    code, out = js("POST", "/api/ui/sync", {"key": KEY, "folder": KEY, "draftGen": saved["draftGen"],
                                             "label": "nap"})
    assert code == 200 and out["version"] == 2 and out["project"] == KEY and out["syncedAt"] > 0, out
    assert out["folderUrl"].startswith("https://console.cloud.google.com/") and out["updatedCount"] == 1
    h = bucket["st"].history("films", KEY)[-1]
    assert h["label"] == "nap" and h["by"] == "studio"
    assert not film_of(js)["storyvidStorage"]["draft"]


def test_sync_to_a_new_folder_copies_the_story_there_and_it_opens_as_that_film(studio, bucket):
    st = bucket["st"]
    s = studio()
    js = s["json"]
    s["login"]()
    film = film_of(js)
    saved = edit(js, film, "A copy where the hare wins.")
    code, plan = js("POST", "/api/ui/plan", {"key": KEY, "folder": "pw_tortoise_alt"})
    assert code == 200 and plan["copy"] and plan["create"] and plan["toUpdate"] == [], plan
    names = [c["relPath"] for c in plan["toCreate"]]
    assert "project.json" in names and any(n.startswith("media/") for n in names)
    assert any("stays as it is" in n for n in plan["renderNotices"]) and plan["existingProjectFolderId"] is None
    code, out = js("POST", "/api/ui/sync", {"key": KEY, "folder": "pw_tortoise_alt", "draftGen": saved["draftGen"]})
    assert code == 200 and out["created"] and out["version"] == 1 and out["key"] == "pw_tortoise_alt", out
    assert out["loaded"]["storyvidStorage"]["key"] == "pw_tortoise_alt"
    rec = st.record("films", "pw_tortoise_alt")
    p = json.loads(rec["records"]["project.json"])
    assert p["scenes"][0]["narrationText"] == "A copy where the hare wins." and p["id"] == film["id"]
    assert rec["parent"] == {"area": "films", "film": KEY, "version": 1}
    assert all(e["object"].startswith("films/pw_tortoise_alt/") for e in rec["files"].values())
    # the film it came from is as it was, without the changes, and the story now opens as the copy
    assert st.latest_number("films", KEY) == 1
    assert js("GET", f"/api/ui/versions?key={KEY}")[1]["draft"] is None
    keys = [p["storyvidFolder"] for p in js("GET", "/api/ui/projects")[1]["projects"]]
    assert "pw_tortoise_alt" in keys and KEY not in keys
    # Load brings the other one back
    code, got = js("POST", "/api/ui/load", {"key": KEY})
    assert code == 200 and got["project"]["storyvidStorage"]["key"] == KEY
    keys = [p["storyvidFolder"] for p in js("GET", "/api/ui/projects")[1]["projects"]]
    assert KEY in keys and "pw_tortoise_alt" not in keys
    # a folder holding another story is refused; a name the site does not list is explained
    st.transfer("films", KEY, "films", "pw_other", by="test", new_only=True)
    other = json.loads(st.record("films", "pw_other")["records"]["project.json"])
    other["id"] = "someone-else"
    st.save("films", "pw_other", {"records": {"project.json": json.dumps(other)}, "files": {}, "renders": {}}, 1,
            by="test")
    code, err = js("POST", "/api/ui/plan", {"key": KEY, "folder": "pw_other"})
    assert code == 409 and "another story" in err["error"], err
    # Browse for this story: the film and its copy, not the other story's film
    shown = js("GET", f"/api/ui/archives?story={film['id']}")[1]["archives"]
    assert sorted(c["project"] for c in shown) == sorted([KEY, "pw_tortoise_alt"])
    code, err = js("POST", "/api/ui/plan", {"key": KEY, "folder": "bad/name"})
    assert code == 400


def test_sync_into_another_film_of_the_story_keeps_that_films_own_rendered_film(studio, bucket):
    st, fake = bucket["st"], bucket["fake"]
    s = studio()
    js = s["json"]
    s["login"]()
    # film B: a copy of the story in another folder, re-rendered (its own film)
    st.transfer("films", KEY, "films", "pw_tortoise_b", by="t", new_only=True)
    b = st.record("films", "pw_tortoise_b")
    name = next(n for n in b["renders"] if n.endswith(".mp4"))
    o = fake.put(b["renders"][name]["object"], b"B's own render")
    b2 = {k: b[k] for k in ("records", "files", "renders")}
    b2["renders"] = {**b2["renders"], name: {**b2["renders"][name], "generation": o["generation"],
                                             "sha256": "b" * 64, "bytes": len(o["data"])}}
    st.save("films", "pw_tortoise_b", b2, b["version"], by="t", what="B render")
    a_render = fake.objects[st.record("films", KEY)["renders"][name]["object"]]["data"]
    # a change to film A, synced into B's folder: B's next version, with B's renders
    saved = edit(js, film_of(js))
    code, out = js("POST", "/api/ui/sync", {"key": KEY, "folder": "pw_tortoise_b", "draftGen": saved["draftGen"]})
    assert code == 200 and out["version"] == 3, out
    e = st.record("films", "pw_tortoise_b")["renders"][name]
    cur = fake.objects[e["object"]]
    assert cur["generation"] == e["generation"] == o["generation"] and cur["data"] == b"B's own render"
    assert cur["data"] != a_render


def test_a_folder_name_outside_the_sites_list_is_refused(studio):
    s = studio(STUDIO_FOLDERS="pw_*")
    js = s["json"]
    s["login"]()
    code, err = js("POST", "/api/ui/plan", {"key": KEY, "folder": "tortoise-copy"})
    assert code == 400 and "pw_tortoise-copy" in err["error"], err
