# Operating the MC_120_v2 calibration service

## Interface

The service accepts UTF-8 JSON. Use HTTPS and send the relevant private key in the X-API-Key header. Only /health is public. Do not send keys in a URL, a survey response or participant-side code. Do not log request bodies.

| Endpoint | Credential | Purpose |
|---|---|---|
| GET /health | Public | Checks version, database and all 96 installed lists. |
| POST /sample?layout=qualtrics | API_KEY | Returns a non-reserving example for a valid preferred/rare pair. |
| POST /assign?layout=qualtrics | API_KEY | Checks identity and reserves the lowest free list in that pair. |
| POST /finish | API_KEY | Optional marker before recording. Holds a PENDING place for reconciliation. |
| POST /complete | CONFIRM_KEY | Recorded-response callback. Checks the assignment and original response ID. |
| GET /admin | ADMIN_KEY | Read-only dashboard. For a browser use Basic authentication with username admin. |
| GET /admin/status | ADMIN_KEY | JSON snapshot of counts, placements and visits. |
| GET /admin/profiles.csv, /admin/visits.csv, /admin/articles.csv, /admin/history.csv | ADMIN_KEY | Private snapshots and event trace. |
| POST /admin/action | ADMIN_KEY in header only | Explicit operator decision about one assignment. |

The supplied Postman collection uses local environment variables `api_key`, `confirm_key`, `admin_key` and `base_url` without a trailing slash. Use only a test service. Never export an environment containing real credentials. Use requests 1, 2 and 6 for checks without a reservation. Request 6 checks the six revised TS slot 01 article IDs. Request 3 stores the synthetic assignment ID for request 4. Repeating request 3 before confirmation should return the same assignment. Once completed, a later attempt with that identity returns DUPLICATE.

## Quota and identity

Each ordered pair has exactly eight slots. Slots 01–06 provide initial coverage. Registration continues up to eight completions. No total screening budget, recruitment stop count or automatic payment rule is enforced by this service. A temporarily full profile can reopen when a holder exits. Monitor paid screening slots separately. At target, close recruitment on the platform.

A short PostgreSQL transaction serializes changes within each run. A partial unique index prevents two active holders of a slot. Allocation, clearing expired holds and the audit log commit together. The same still-reserved attempt returns the same list and expiry. PID, submission ID and response ID are individually unique within a run. Reusing an identity for another combination does not get a new list. A full, returned, expired or completed attempt is terminal for that person. Top-ups use new readers, even if they are from another allowed study. Keep the same run across batches. Exclude prior studies separately on Prolific if required by the protocol.

Raw platform IDs are transformed with a keyed HMAC in memory before database storage. The database contains pseudonymous identifiers, times and slot history. It stores no names or individual rating values. This is still research data. Limit access, configure backups and follow the study retention plan. Retain the identity key separately from database backups. The roster rejects a changed key or workbook for an existing run. A dashboard CSV excludes the HMAC identity values.

## State transitions and interruptions

- A valid reservation starts the hold timer. Refreshes cannot extend the timer. The service uses the database clock. Expired slots are reclaimed atomically before an allocation, state change or dashboard refresh. No separate cron service is required. Health checks do not change counts.
- A browser closing does not notify Railway automatically. Confirmed returns can be released manually. Otherwise expiry handles abandonment. Give the configured limit enough time for platform completion and delayed callbacks.
- Only a recorded-response callback or a verified manual confirmation marks a place COMPLETED. A repeated confirmation returns the existing result. A pending place blocks allocation and requires confirmation or operator release. Do not leave pending records unreviewed.
- A callback after release or expiry goes into late review. It cannot displace a replacement. Restore only if the original slot is still free and the saved record is verified. For occupied slots the server returns SLOT_OCCUPIED. Keep both records for documented adjudication and handle participant compensation independently.
- For an interrupted request, retry the same IDs and topics. Check for an existing hold before asking anyone to restart. A 400/401/403/413/415/500/503 error, blank output or timeout is a technical issue. Stop the affected route, verify variables and the database, and reconcile before continuing. Never equate a technical failure with a full quota.

## Review and replacement

Read the Qualtrics export and visit ledger together. Review against eligibility and quality criteria fixed in advance. Do not use the magnitude or direction of ratings to invalidate a participant. This service does not issue Prolific decisions or payments. The dashboard counts six scheduled placements per confirmed list. The export is the evidence for six actual ratings of each construct.

Use POST /admin/action with X-API-Key set to ADMIN_KEY. Supply exactly three JSON fields, Assignment_ID, action and reason. Each action is recorded. Use the actual UUID shown in visits.csv. After any change, inspect the history and coverage again.

| Action | Accepted reason | Result |
|---|---|---|
| release | RETURNED, WITHDRAWN, INCOMPLETE, TECHNICAL | Frees a reserved or pending slot. |
| invalidate | DUPLICATE, INCOMPLETE, WITHDRAWN, TECHNICAL, PROTOCOL_EXCLUSION | Removes a confirmed list from current coverage, retains historical events and reopens the exact slot. |
| confirm | VERIFIED_SUBMISSION | Counts a verified reserved or pending submission once. |
| restore | VERIFIED_SUBMISSION | Restores an expired or released submission only if its slot is free. |
| dismiss | REVIEWED_LATE | Clears the late review flag after adjudication. Keeps the roster unchanged. |

When several slots are open, the lowest vacant number is offered first. Neither a release nor an invalidation can change the six IDs at any slot. A replacement completing a reopened slot restores exactly its original six placements.

## Local cross-check

Download visits.csv from the private dashboard. Export a numeric CSV from Qualtrics with the existing question tags. Use a protected local directory outside the repository. The command creates a new file without overwriting existing output.

```sh
python reconcile.py survey.csv visits.csv review.csv
```

Append `--include-pid` only for an authorized local Prolific cross-check. The default omits participant IDs. Keep all exports private. Matching uses Assignment_ID. Include Material_Version in the numeric export. When the column is present, blank or different versions on assigned responses produce a MATERIAL_VERSION flag. For older CSV layouts without this column, verify the release separately. The tool checks the response completion flag, the main-path marker, the assigned profile/list, all six ordered IDs, repeated participant IDs, and presence of twelve legal scale values. It lists unmatched active ledger entries. Review CSV flags manually. An unmatched active record may still be in progress. The tool does not write to either service. It does not evaluate supervision, reading time or payment eligibility. Check timing fields separately. No-rare exits that bypass the service appear in the survey export. They cannot be counted from the dashboard alone.
