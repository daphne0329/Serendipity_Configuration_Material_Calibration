# European news materials for MC_120_v2

## Scope and provenance

The frozen release of 15 December 2026 comes from the approved European pool after two rounds of additional sports and technology sourcing. The source has 800 English articles. Twenty single-topic articles in each of four categories supply 80 reference texts. Only the 720 cross-topic articles enter the rankings. The 120 selected articles have 67 publisher labels and 90–97 words each. The recorded publication dates span 28 July 2009 through 14 December 2026. The release preserves the selected dates without a recency filter.

The deployment workbook contains exactly the approved material and schedule. The manifest identifies the source workbook, vectors, selection files and 96-list research workbook by SHA-256. The service needs neither the research files nor an embedding model. Ratings never alter the selection or list order.

## Direction and distance

A is the preferred topic, B the rarely read topic. A profile starts with A and ends with B. Each displayed article has primary topic B and cross topic A. Codes 1, 2, 3 and 4 map to Politics, Sports, Entertainment and Technology. In question two only, 5 means no rarely read topic and yields no list.

Each input combined the trimmed headline, two line feeds and trimmed article text. R_04 used unit-normalized, 3,072-dimensional text-embedding-3-large vectors. For each cross-topic article, D equals one minus the mean of its 20 cosine similarities with the reference texts in A. All 60 eligible articles per profile were sorted by increasing D, with article ID breaking ties. The percentile equals 100 × (rank − 1) / 59.

| Band | Percentile | Rank | Pool per profile | Selected | Readers per article |
|---|---|---|---:|---:|---:|
| N | [0, 10] | 1–6 | 6 | 4 | 5 |
| M1 | (10, 50) | 7–30 | 24 | 1 | 4 |
| M2 | [50, 90) | 31–54 | 24 | 1 | 4 |
| F | [90, 100] | 55–60 | 6 | 4 | 5 |

The bands describe textual distance. The reader ratings will measure unexpectedness and interest match. The selected IDs are fixed within the bands.

## Fixed lists

| Lists | Profile | Lists | Profile | Lists | Profile |
|---|---|---|---|---|---|
| 1–8 | PS | 33–40 | SE | 65–72 | ET |
| 9–16 | PE | 41–48 | ST | 73–80 | TP |
| 17–24 | PT | 49–56 | EP | 81–88 | TS |
| 25–32 | SP | 57–64 | ES | 89–96 | TE |

The API uses the pair (Profile_ID, Slot_ID), with slots 01–08 in each profile. The global list number is the row number in the Lists sheet minus one in the original order. Join by profile and slot even if an analysis copy is sorted.

- Each odd slot has 3 N, 1 M2 and 2 F articles. Each even slot has 2 N, 1 M1 and 3 F articles. Every list has six distinct IDs. Adjacent positions have different publisher labels.
- Each of the 96 core articles has five planned readers. Each of the 24 middle articles has four. Each profile provides 48 placements, yielding 576 overall. The first six slots in each profile cover every article three or four times.
- Every article occupies different positions across its scheduled appearances. Each position contains 40 N, 8 M1, 8 M2 and 40 F articles. The Positions sheet records the six simulated bylines by display position, matching the survey.
- A replacement reuses the vacant slot and its exact original order. The service checks that the database grid matches the workbook on startup. The survey enforces a minimum of 15 seconds per page and collects two ratings per article.

## Technology preference and rare Sports reading

The TS selection is S874T, S835T, S631T and S827T for N, S818T for M1, S815T for M2, and S802T, S849T, S809T and S839T for F. S815T appears in lists 81, 83, 85 and 87 at positions 3, 2, 6 and 5 respectively. ST refers to the reverse reading profile.
