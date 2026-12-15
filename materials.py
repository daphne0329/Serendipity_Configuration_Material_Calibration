"""Read the frozen English workbook and verify the full assignment design."""

import hashlib
import itertools
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
TOPICS = {1: "Politics", 2: "Sports", 3: "Entertainment", 4: "Technology"}
PROFILES = {a[0] + b[0]: (a, b) for a, b in itertools.permutations(TOPICS.values(), 2)}
BYLINES = ("Jamie Ellis", "Taylor Bennett", "Jordan Hayes", "Casey Rowan", "Morgan Reed", "Riley Ashton")
CODES = {"N1", "N2", "N3", "N4", "M1", "M2", "F1", "F2", "F3", "F4"}
FIELDS = ("ID", "Title", "Date", "Topic", "Text", "Author")
STATUS_FIELDS = (
    "Allocation_Status",
    "Assignment_ID",
    "Profile_ID",
    "Slot_ID",
    "Expires_UTC",
    "Material_Version",
    "Returned_Count",
    "Error_Code",
)
ARTICLE_FIELDS = [f"Read_{i:02}_{f}" for i in range(1, 7) for f in FIELDS]


def check(ok, where):
    if not ok:
        raise ValueError(f"Calibration material check failed at {where}")


class Catalog:
    def __init__(self, base=ROOT):
        meta = json.loads((base / "manifest.json").read_text("utf8"))
        path = base / "Calibration.xlsx"
        self.sha = hashlib.sha256(path.read_bytes()).hexdigest()
        self.version = meta["release"]
        check(self.sha == meta["sha256"] and meta["workbook"] == path.name, "workbook digest")
        check(meta["topic_codes"] == {str(k): v for k, v in TOPICS.items()}, "topic codes")
        refs = meta["normal_references"]
        check(
            self.version == "MC_120_v2"
            and meta["source_articles"] == 800
            and meta["eligible"] == 720
            and set(refs) == set(TOPICS.values())
            and all(len(group) == 20 for group in refs.values())
            and len(set(itertools.chain(*refs.values()))) == 80,
            "source pool and references",
        )
        check(
            meta["counts"] == dict(articles=120, profiles=12, lists=96, positions=576,
                                   core=96, middle=24, minimum_seconds_per_page=15)
            and set(meta["profiles"]) == set(PROFILES)
            and all(x["ranked"] == 60 and x["pool_sizes"] == [6, 24, 24, 6]
                    for x in meta["profiles"].values()),
            "profiles and counts",
        )
        check(tuple(meta["byline_by_position"]) == BYLINES, "position bylines")
        book = load_workbook(path, read_only=True, data_only=False)
        try:
            check(
                book.sheetnames == ["Profiles", "Review", "Articles", "Lists", "Positions"],
                "worksheet names",
            )
            rows = {s.title: list(s.values) for s in book}
        finally:
            book.close()
        check([len(v) - 1 for v in rows.values()] == [12, 120, 120, 96, 576], "row counts")
        self.items = {}
        self.lists = {}
        self.by_profile = {p: {} for p in PROFILES}
        review = []
        for values in rows["Articles"][1:]:
            (
                p,
                code,
                aid,
                a,
                b,
                title,
                body,
                date,
                pub,
                url,
                nw,
                d,
                rank,
                n,
                pct,
                band,
                target,
            ) = values
            check(p in PROFILES and PROFILES[p] == (a, b), aid)
            check(code in CODES and aid not in self.items and code not in self.by_profile[p], aid)
            check(
                all(
                    isinstance(x, str)
                    and x.strip()
                    and not x.startswith("=")
                    and not any(y in x for y in ("<", ">", "$" + "{"))
                    for x in (aid, title, body, pub, url)
                ),
                aid,
            )
            check(
                isinstance(date, datetime)
                and len(body.split()) == nw
                and url.startswith(("https://", "http://")),
                aid,
            )
            check(
                0 <= d <= 2
                and 1 <= rank <= n == meta["profiles"][p]["ranked"]
                and math.isclose(pct, 100 * (rank - 1) / (n - 1), abs_tol=1e-10),
                aid,
            )
            expected = "N" if pct <= 10 else "M1" if pct < 50 else "M2" if pct < 90 else "F"
            check(
                expected == band
                and code.startswith(band)
                and target == (4 if code[0] == "M" else 5),
                aid,
            )
            self.items[aid] = dict(
                ID=aid,
                Title=title,
                Text=body,
                Date=date.date().isoformat(),
                Topic=b,
                band=band,
                profile=p,
                target=target,
                code=code,
            )
            self.by_profile[p][code] = aid
            review.append((p, code, aid, title, pub, date, nw, pct))
        check(rows["Review"][1:] == review, "review index")
        check(not set(self.items).intersection(itertools.chain(*refs.values())), "reference overlap")
        check(Counter(r[8] for r in rows["Articles"][1:]) == meta["publishers"], "publishers")
        for col in (5, 6, 9):
            check(
                len({r[col] for r in rows["Articles"][1:]}) == 120, "unique titles, texts and URLs"
            )
        layout = []
        for p, (a, b) in PROFILES.items():
            m = meta["profiles"][p]
            group = [r for r in rows["Articles"][1:] if r[0] == p]
            check(
                (m["preferred"], m["rarely_read"]) == (a, b)
                and len({r[12] for r in group}) == 10
                and len({r[8] for r in group}) == m["publishers"],
                p + " profile integrity",
            )
            layout.append((p, a, b, m["ranked"], *m["pool_sizes"], m["publishers"], 8, 48))
        check(layout == rows["Profiles"][1:], "profile overview")
        positions = []
        for row in rows["Lists"][1:]:
            p, slot, *rest = row
            ids, labels = tuple(rest[:6]), tuple(rest[6:])
            check(p in PROFILES and slot in range(1, 9) and (p, slot) not in self.lists, "slot key")
            check(
                len(set(ids)) == 6 and tuple(self.by_profile[p][x] for x in labels) == ids,
                "slot articles",
            )
            expected = Counter(N=3, M2=1, F=2) if slot % 2 else Counter(N=2, M1=1, F=3)
            check(Counter(self.items[z]["band"] for z in ids) == expected, "slot band balance")
            self.lists[p, slot] = ids
            for j, z in enumerate(ids, 1):
                art = self.items[z]
                positions.append((p, slot, j, z, art["code"], art["band"], *PROFILES[p], BYLINES[j - 1]))
        check(positions == rows["Positions"][1:], "long position map")
        check(len({frozenset(ids) for ids in self.lists.values()}) == 96, "distinct lists")
        for p in PROFILES:
            group = [self.lists[p, i] for i in range(1, 9)]
            check(set(self.by_profile[p]) == CODES, p)
            counts = Counter(itertools.chain(*group))
            early = Counter(itertools.chain(*group[:6]))
            for z in self.by_profile[p].values():
                check(counts[z] == self.items[z]["target"] and early[z] in (3, 4), z)
            check(all(len(set(col)) == 8 for col in zip(*group)), p + " position repeats")
        for col in zip(*self.lists.values()):
            check(
                Counter(self.items[z]["band"] for z in col) == Counter(N=40, F=40, M1=8, M2=8),
                "global position balance",
            )

    def fields(self, profile, slot):
        return {
            f"Read_{i:02}_{field}": BYLINES[i - 1] if field == "Author" else self.items[aid][field]
            for i, aid in enumerate(self.lists[profile, slot], 1)
            for field in FIELDS
        }


if __name__ == "__main__":
    pool = Catalog()
    print(
        pool.version,
        pool.sha,
        len(pool.items),
        "articles,",
        len(pool.lists),
        "lists, 576 placements validated",
    )
