"""Offline CSV cross-check only. Never contacts Prolific, Qualtrics or the deployment."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from materials import TOPICS, Catalog


def getcsv(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        rows = [{k: (v or "").strip() for k, v in row.items() if k} for row in reader]
        return rows, set(reader.fieldnames or [])


def safe(s):
    if s and s.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + s
    return s


def run(answers, visits, out, include_pid=False):
    catalog = Catalog()
    log, keys = getcsv(visits)
    if not {"assignment", "profile", "slot", "state"} <= keys:
        raise ValueError("Use the visits CSV export.")
    by_id = {r["assignment"]: r for r in log if r["slot"]}
    raw, names = getcsv(answers)
    rid = "ResponseId" if "ResponseId" in names else "ResponseID"
    required = {
        "Assignment_ID",
        "Allocation_Status",
        "Main_Done",
        "Profile_ID",
        "Slot_ID",
        "preferred",
        "rarely_read",
        "PROLIFIC_PID",
        rid,
        "Finished",
    }
    for i in range(1, 7):
        required.update({f"Read_{i:02}_ID", f"MC_U_{i:02}", f"MC_R_{i:02}"})
    if required - names:
        raise ValueError("Missing export columns: " + ", ".join(sorted(required - names)))
    rows = [r for r in raw if re.fullmatch(r"R_[A-Za-z0-9._:-]+", r[rid])]
    if not rows:
        raise ValueError("No Qualtrics responses found. Export numeric CSV with question tags.")
    seen = Counter(r["Assignment_ID"] for r in rows if r["Assignment_ID"])
    people = Counter(r["PROLIFIC_PID"] for r in rows if r["PROLIFIC_PID"])
    output = []
    for r in rows:
        aid = r["Assignment_ID"]
        v = by_id.get(aid, {})
        p = r["Profile_ID"]
        issues = []
        if not r["PROLIFIC_PID"]:
            issues.append("NO_PID")
        elif people[r["PROLIFIC_PID"]] > 1:
            issues.append("REPEATED_PID")
        if r["rarely_read"] == "5" and not aid:
            issues.append("NO_RARE")
        elif r["Allocation_Status"] != "ASSIGNED":
            issues.append(
                r["Allocation_Status"]
                if r["Allocation_Status"] in ("DUPLICATE", "QUOTA_FULL", "NO_RARE")
                else "CHECK_ROUTING"
            )
        else:
            if "Material_Version" in names and r["Material_Version"] != catalog.version:
                issues.append("MATERIAL_VERSION")
            if not v:
                issues.append("ASSIGNMENT_NOT_FOUND")
            if seen[aid] > 1:
                issues.append("REPEATED_ASSIGNMENT")
            if r["Finished"].lower() not in ("1", "true") or r["Main_Done"] != "1":
                issues.append("NOT_SUBMITTED")
            if v.get("state") != "COMPLETED":
                issues.append("VERIFY_STATE")
            try:
                slot = int(r["Slot_ID"])
                expected = catalog.lists[p, slot]
                if TOPICS[int(r["preferred"])][0] + TOPICS[int(r["rarely_read"])][0] != p:
                    issues.append("TOPICS")
                if v and (p != v["profile"] or slot != int(v["slot"])):
                    issues.append("SLOT")
                if tuple(r[f"Read_{i:02}_ID"] for i in range(1, 7)) != expected:
                    issues.append("ARTICLE_ORDER")
            except (KeyError, ValueError):
                issues.append("MAPPING")
            for i in range(1, 7):
                if not all(
                    re.fullmatch(r"[1-7](?:\.0+)?", r[f"MC_{k}_{i:02}"]) for k in ("U", "R")
                ):
                    issues.append(f"CHECK_RATINGS_{i:02}")
        output.append(
            [
                r[rid],
                aid,
                p,
                r["Slot_ID"],
                v.get("state", ""),
                "|".join(issues) or "MATCH",
                *([r["PROLIFIC_PID"]] if include_pid else []),
            ]
        )
    for aid, v in by_id.items():
        if aid not in seen and v["state"] in ("COMPLETED", "RESERVED", "PENDING"):
            output.append(
                [
                    "",
                    aid,
                    v["profile"],
                    v["slot"],
                    v["state"],
                    "MISSING_FROM_EXPORT",
                    *([""] if include_pid else []),
                ]
            )
    with out.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["ResponseID", "Assignment_ID", "Profile", "Slot", "Database state", "Checks"]
            + (["PROLIFIC_PID"] if include_pid else [])
        )
        writer.writerows([[safe(x) for x in row] for row in output])
    print("Review only:", dict(Counter(r[5] for r in output)))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("answers", "visits", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--include-pid", action="store_true", help="Include Prolific IDs in locally held output."
    )
    args = parser.parse_args()
    run(args.answers, args.visits, args.output, args.include_pid)
