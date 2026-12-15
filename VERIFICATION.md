# Release checks for MC_120_v2

Local checks used Python 3.13, PostgreSQL 17.12 and synthetic identifiers in a disposable database. No live survey traffic or participant records were used.

| Check | Result |
|---|---|
| Source | All 26 research file digests matched. The 800 vector IDs and input hashes matched. Recalculation from 80 reference vectors reproduced all 720 distances and their ranks. |
| Material conversion | All 120 article IDs, topics, titles, texts, dates, source labels and URLs matched the final source pool. All 96 six-article lists and 576 positions matched the approved research workbook. The 80 reference texts are excluded. |
| Workbook | All five sheets were editable in desktop Excel. Text, numbers and fonts changed on a disposable copy persisted after saving and reopening. The production workbook stayed unchanged. A modified workbook failed the digest check. |
| HTTP | All 12 sample profiles returned without reserving any slots. The test service processed 96 different synthetic assignments with the 6 request and 44 response fields. All 576 returned article IDs, titles, bodies, dates, topics and simulated bylines matched the source data in order. |
| Confirmation | 48 simulated submissions went through the pending marker and 48 directly to confirmation. The private dashboard reached 96 confirmed lists and 576 scheduled placements. All profiles finished at 8, core articles at 5 and middle articles at 4. |
| Concurrency | Two app instances returned one reservation on 12 simultaneous identical requests. In a separate race, 16 contenders for the last slot produced one assignment and 15 full responses. A restarted instance preserved assignments. |
| Recovery | Verified return, expiry, reuse of the exact slot, late review, occupied-slot protection, manual reversal, pending confirmation and repeated confirmation. |
| Routing and privacy | Checked malformed requests, no rarely read topic, duplicate IDs, full profiles, independent runs, test/live isolation, wrong credentials and a changed identity key. |
| Reconciliation | A synthetic export produced 93 matches plus four distinct flags for a missing rating, incorrect article order, wrong material version and no rarely read topic. |
| Packaging | The Railway configuration and Postman collection passed their JSON schemas. A Linux x86-64 dependency resolution check used the pinned Python 3.13 packages and Gunicorn. |

The local host did not build a Linux container. Verify the deployed service in test mode, the survey HTML, 15-second timers, completion codes, stored responses and confirmation delivery before opening recruitment. The checks above concern planned exposure and software behavior. Human ratings are still required to evaluate perceived unexpectedness and interest match.

The distributed files contain no real passwords, production study IDs, participant records or completion codes.
