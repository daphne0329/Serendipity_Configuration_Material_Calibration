"""Integration suite. Uses an explicit local PostgreSQL database and isolated random run IDs."""

import os
import secrets
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
from urllib.parse import urlparse

from app import SECRETS, create_app
from materials import ARTICLE_FIELDS, STATUS_FIELDS, TOPICS, BYLINES


def run():
    url = os.environ["TEST_DATABASE_URL"]
    if urlparse(url).hostname not in ("localhost", "127.0.0.1", "::1") or not __debug__:
        raise RuntimeError("Run locally with assertions enabled and a private test database.")
    cfg = dict(
        DATABASE_URL=url,
        RUN_ID="check_" + uuid.uuid4().hex,
        MODE="test",
        HOLD_MINUTES="45",
        **{k: secrets.token_urlsafe(34) for k in SECRETS},
    )
    app = create_app(cfg)

    def post(path, data, key="API_KEY", expect=200, instance=None):
        with (instance or app).test_client() as client:
            resp = client.post(path, json=data, headers={"X-API-Key": cfg[key]})
        assert resp.status_code == expect, (path, resp.status_code, resp.json)
        return resp.json

    def status():
        return app.test_client().get("/admin/status", headers={"X-API-Key": cfg["ADMIN_KEY"]}).json

    def form(n, a=2, b=4):
        return dict(
            PROLIFIC_PID="person" + str(n),
            STUDY_ID="study1",
            SESSION_ID="s" + str(n),
            ResponseID="R_" + str(n),
            preferred=a,
            rarely_read=b,
        )

    def callback(res, req):
        return {
            "Assignment_ID": res["Assignment_ID"],
            "ResponseID": req["ResponseID"],
            "Main_Done": 1,
        }

    def admin(res, action, reason, code=200):
        return post(
            "/admin/action",
            dict(Assignment_ID=res["Assignment_ID"], action=action, reason=reason),
            "ADMIN_KEY",
            code,
        )["Review_Status"]

    def assign(req, instance=None):
        return post("/assign", req, instance=instance)

    def parallel(fn, items):
        with ThreadPoolExecutor(12) as executor:
            return list(executor.map(fn, items))

    c = app.test_client()
    health = c.get("/health").json
    assert health["release"] == "MC_120_v2" and health["status"] == "ready"
    assert (health["profiles"], health["articles"], health["lists"], health["placements"]) == (
        12, 120, 96, 576
    )
    assert c.post("/assign", json=form(0)).status_code == 401
    assert c.get("/assign").status_code == 405
    assert c.post("/assign", data="x", headers={"X-API-Key": cfg["API_KEY"]}).status_code == 415
    for route in ["", "/status", "/profiles.csv", "/history.csv", "/visits.csv", "/articles.csv"]:
        assert c.get("/admin" + route).status_code == 401
    post("/complete", {}, expect=401)
    post("/admin/action", {}, expect=401)
    for d in [
        form(0, 0),
        form(0, 5),
        form(0, 2, 2),
        form(0, True),
        form(0, 1.3),
        form(0, 2, "1, 3"),
        form(0, 2, 6),
        form(0, 2, None),
        form(0) | {"ResponseID": ""},
        form(0) | {"PROLIFIC_PID": "$" + "{e://Field/foo}"},
        form(0) | {"rating": 4},
        form(0) | {"PROLIFIC_PID": "a" * 150},
        {},
    ]:
        assert post("/assign", d, expect=400)["Allocation_Status"] == "ERROR"
    sample = post("/sample", {"preferred": "2.0", "rarely_read": 4})
    assert sample["Allocation_Status"] == "SAMPLE" and status()["available"] == 96
    assert set(sample) == set(STATUS_FIELDS) | set(ARTICLE_FIELDS)
    view = post("/sample?layout=qualtrics", {"preferred": 2, "rarely_read": 4})
    assert len(view) == 44 and all(
        view[k if k.endswith("_ID") else "__js_" + k] == sample[k] for k in ARTICLE_FIELDS
    )
    ts = post("/sample?layout=qualtrics", {"preferred": 4, "rarely_read": 2})
    assert ts["Profile_ID"] == "TS" and ts["Slot_ID"] == "01" and status()["available"] == 96
    assert [ts[f"Read_{i:02}_ID"] for i in range(1, 7)] == [
        "S835T", "S839T", "S815T", "S874T", "S802T", "S631T"
    ]
    post("/assign?layout=unknown", form(999), expect=400)
    none = assign(form("none", 2, 5))
    assert none["Allocation_Status"] == "NO_RARE" and status()["available"] == 96
    assert all(not none[k] for k in ARTICLE_FIELDS)
    print("PASS: readiness, permissions, malformed requests, sample, no rare topic")
    other = create_app(cfg)
    same = parallel(lambda i: assign(form(0), other if i % 2 else app), range(12))
    assert all(x == same[0] for x in same) and status()["available"] == 95
    first = same[0]
    assert first["Slot_ID"] == "01" and first["Profile_ID"] == "ST"
    q1 = post("/assign?layout=qualtrics", form(0))
    assert (
        q1["Assignment_ID"] == first["Assignment_ID"]
        and q1["__js_Read_06_Text"] == first["Read_06_Text"]
    )
    assert all(first[k] == sample[k] for k in ARTICLE_FIELDS)
    assert (
        assign(form("dup", 1, 3) | {"PROLIFIC_PID": "person0", "STUDY_ID": "study2"})[
            "Allocation_Status"
        ]
        == "DUPLICATE"
    )
    assert assign(form("dup") | {"SESSION_ID": "s0"})["Allocation_Status"] == "DUPLICATE"
    assert assign(form("dup") | {"ResponseID": "R_0"})["Allocation_Status"] == "DUPLICATE"
    post("/complete", callback(first, form("wrong")), "CONFIRM_KEY", 404)
    post("/complete", callback(first, form(0)) | {"Main_Done": 0}, "CONFIRM_KEY", 400)
    for i in range(1, 7):
        assert assign(form(i))["Slot_ID"] == f"{i + 1:02}"
    race = parallel(lambda i: assign(form(i), other if i % 2 else app), range(7, 23))
    assert Counter(r["Allocation_Status"] for r in race) == {"ASSIGNED": 1, "QUOTA_FULL": 15}
    loser = next(r for r in race if r["Allocation_Status"] == "QUOTA_FULL")
    assert loser["Returned_Count"] == 0 and not any(loser[k] for k in ARTICLE_FIELDS)
    assert status()["available"] == 88
    # A new worker must see prior state without reallocating.
    restarted = create_app(cfg)
    assert assign(form(0), restarted) == first
    print(
        "PASS: two app instances, 12 identical requests, cross-profile duplicates, 16 contenders for the final slot"
    )
    assert admin(first, "release", "RETURNED") == "RELEASED"
    replacement = assign(form(30))
    assert (
        all(replacement[k] == first[k] for k in ARTICLE_FIELDS)
        and replacement["Assignment_ID"] != first["Assignment_ID"]
    )
    assert (
        post("/complete", callback(first, form(0)), "CONFIRM_KEY")["Completion_Status"]
        == "REVIEW_REQUIRED"
    )
    assert status()["late"] == 1
    assert admin(first, "restore", "VERIFIED_SUBMISSION", 409) == "SLOT_OCCUPIED"
    assert admin(first, "dismiss", "REVIEWED_LATE") == "REVIEWED" and status()["late"] == 0
    store = app.extensions["calibration"]
    with store.connect() as conn:
        conn.execute(
            "UPDATE mc_visits SET expires_at=clock_timestamp()-interval '1 minute' WHERE assignment=%s",
            (uuid.UUID(replacement["Assignment_ID"]),),
        )
    assert status()["counts"]["EXPIRED"] == 1
    assert (
        post("/complete", callback(replacement, form(30)), "CONFIRM_KEY")["Completion_Status"]
        == "REVIEW_REQUIRED"
    )
    assert admin(replacement, "restore", "VERIFIED_SUBMISSION") == "COMPLETED"
    assert admin(replacement, "invalidate", "PROTOCOL_EXCLUSION") == "INVALIDATED"
    test = assign(form(31))
    assert test["Slot_ID"] == "01"
    cb = callback(test, form(31))
    assert post("/finish", cb)["Completion_Status"] == "PENDING"
    assert status()["placed"] == 0 and status()["counts"]["PENDING"] == 1
    for result in parallel(lambda _: post("/complete", cb, "CONFIRM_KEY"), range(6)):
        assert result["Completion_Status"] == "COMPLETED"
    assert status()["placed"] == 6
    assert assign(form(31))["Allocation_Status"] == "DUPLICATE"
    assert admin(test, "release", "INCOMPLETE", 409) == "CONFLICT"
    assert assign(form(38))["Allocation_Status"] == "QUOTA_FULL"
    print(
        "PASS: release, timeout, late review, exact replacement, invalidation, pending and repeated completion"
    )
    for a in ACTION_TESTS:
        try:
            create_app(cfg | a)
        except RuntimeError:
            pass
        else:
            raise AssertionError(a.keys())
    live = create_app(cfg | dict(MODE="live", PROLIFIC_STUDY_IDS="study1"))
    post("/assign", form(0) | {"STUDY_ID": "bad"}, expect=403, instance=live)
    post("/assign", form(0) | {"SESSION_ID": "test001"}, expect=403, instance=live)
    assert assign(form(0), live)["Allocation_Status"] == "ASSIGNED"
    app = create_app(cfg | dict(RUN_ID="testfull_" + uuid.uuid4().hex))

    def fill(ab):
        a, b = ab
        p = TOPICS[a][0] + TOPICS[b][0]
        for j in range(1, 9):
            req = form(p + str(j), str(a), b)
            res = assign(req)
            assert (
                res["Profile_ID"] == p
                and res["Slot_ID"] == f"{j:02}"
                and res["Returned_Count"] == 6
            )
            assert set(res) == set(STATUS_FIELDS) | set(ARTICLE_FIELDS)
            assert all(res[k] for k in ARTICLE_FIELDS)
            assert res["Material_Version"] == "MC_120_v2"
            assert tuple(res[f"Read_{i:02}_Author"] for i in range(1, 7)) == BYLINES
            replay = post("/assign?layout=qualtrics", req)
            assert len(replay) == 44 and replay == {
                k if k in STATUS_FIELDS or k.endswith("_ID") else "__js_" + k: v
                for k, v in res.items()
            }
            assert all(res[f"Read_{i:02}_Topic"] == TOPICS[b] for i in range(1, 7))
            assert (
                post("/complete", callback(res, req), "CONFIRM_KEY")["Completion_Status"]
                == "COMPLETED"
            )
        assert assign(form(p + "extra", a, b))["Allocation_Status"] == "QUOTA_FULL"

    parallel(fill, list(permutations(TOPICS, 2)))
    report = status()
    assert (
        report["available"] == 0
        and report["placed"] == 576
        and report["counts"] == dict(COMPLETED=96, QUOTA_FULL=12)
    )
    assert all(x["completed"] == 8 and x["free"] == 0 for x in report["profiles"])
    assert Counter(a["completed"] for a in report["articles"]) == {4: 24, 5: 96}
    assert all(a["remaining"] == 0 for a in report["articles"])
    import csv
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from reconcile import run as reconcile

    with TemporaryDirectory() as path:
        root = Path(path)
        vfile = root / "visits.csv"
        vfile.write_bytes(
            app.test_client().get("/admin/visits.csv", auth=("admin", cfg["ADMIN_KEY"])).data
        )
        exports = []
        for i, v in enumerate(report["visits"]):
            if v["state"] != "COMPLETED":
                continue
            p = v["profile"]
            a, b = [next(k for k, t in TOPICS.items() if t.startswith(x)) for x in p]
            f = form(i, a, b)
            f.update(
                Assignment_ID=v["assignment"],
                Allocation_Status="ASSIGNED",
                Material_Version="MC_120_v2",
                Profile_ID=p,
                Slot_ID=v["slot"],
                Finished=1,
                Main_Done=1,
            )
            for j, article in enumerate(app.extensions["calibration"].pool.lists[p, v["slot"]], 1):
                f[f"Read_{j:02}_ID"] = article
                f[f"MC_U_{j:02}"] = 1
                f[f"MC_R_{j:02}"] = 7
            exports.append(f)
        exports.append(
            exports[0]
            | dict(ResponseID="R_none", PROLIFIC_PID="none", Assignment_ID="", rarely_read=5)
        )
        exports[1]["MC_R_03"] = ""
        exports[2]["Read_05_ID"] = "bad"
        exports[3]["Material_Version"] = "another_release"
        with (root / "survey.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=exports[0].keys())
            writer.writeheader()
            writer.writerows(exports)
        matched = reconcile(root / "survey.csv", vfile, root / "review.csv")
        assert Counter(r[5] for r in matched) == dict(
            MATCH=93, NO_RARE=1, CHECK_RATINGS_03=1, ARTICLE_ORDER=1, MATERIAL_VERSION=1
        )
    for path in ["", "/profiles.csv", "/visits.csv", "/articles.csv", "/history.csv"]:
        resp = app.test_client().get("/admin" + path, auth=("admin", cfg["ADMIN_KEY"]))
        assert resp.status_code == 200 and len(resp.data) > 300 and b"personPS" not in resp.data
    print(
        "PASS: isolated modes and independent runs, all 12 profiles, 96 completions, 576 placements, 12 full exits, admin dashboard and exports"
    )


ACTION_TESTS = [
    dict(MODE="live", HOLD_MINUTES=""),
    dict(MODE="live"),
    dict(API_KEY=""),
    dict(IDENTITY_KEY=secrets.token_hex(32)),
]

if __name__ == "__main__":
    run()
