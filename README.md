# News material calibration · MC_120_v2

This folder is the deployable project root. It contains a fixed 120-article workbook, an API and a private read-only progress page. It uses a dedicated PostgreSQL database. The application never recalculates article distances or changes lists in response to ratings.

**Release 2026-12-15.** This package uses the European pool of 800 articles and the approved 96 reading lists. It includes the revised Technology × Sports lists 81–88. Use a new run for these materials. Do not mix data across versions.

## Deploy a test instance

1. Put the **contents** of this folder in a private repository. Keep the capitalization of `Calibration.xlsx`, the Dockerfile and the `templates` folder. If using a repository with other projects, set this folder as the service root and point the Railway config file to its `railway.json`. Keep the news text and the assignment grid private.
2. In a separate Railway project add a PostgreSQL service, then add an application service from the repository. Use a separate, persistent database for this experiment. Keep database networking internal. The application creates its own tables automatically. It needs permission to create tables and indexes. There are no manual SQL migrations for the first installation.
3. In the **application** service, use Variables to set the entries below. Use the reference picker for the Postgres service if its name differs. Generate the four private keys locally. Store them in the service's variable manager. Do not commit credentials, private response exports or a populated environment file.
4. Deploy the application. Railway reads [the Dockerfile](https://docs.railway.com/builds/dockerfiles) and [railway.json](https://docs.railway.com/config-as-code/reference). Gunicorn listens on the injected port. The image verifies the workbook before startup and connects to the database only at runtime. No root shell, web browser, separate scheduler, embeddings or OpenAI key are needed.
5. Generate a service domain. Verify `GET https://YOUR-DOMAIN/health` returns `ready`, mode `test`, release `MC_120_v2`, the SHA-256 in `manifest.json`, 120 articles, 96 lists and 576 placements. Open `/admin` with username `admin` and the private admin key as password. Keep this dashboard off participant pages.
6. Follow [QUALTRICS.md](QUALTRICS.md) to test both survey routes. A successful health check alone does not verify the survey. Use the [operations guide](OPERATIONS.md) for confirmations, replacements, exports and recovery.

## Application variables

| Variable | Value |
|---|---|
| DATABASE_URL | `${{Postgres.DATABASE_URL}}` via the [Railway PostgreSQL reference](https://docs.railway.com/databases/postgresql) |
| MODE | `test` by default. Change to `live` only after a full rehearsal. |
| RUN_ID | `mc120_v2` by default. Check for an inherited value when reusing an existing service. Use one stable ID across all recruitment batches. |
| HOLD_MINUTES | Test example 45. Before launch, explicitly set a time covering the platform's actual allowed duration plus a callback margin. The service measures from allocation. |
| PROLIFIC_STUDY_IDS | Blank in test. In live, specify one actual study ID or a comma-separated allowlist of study IDs including top-ups. |
| API_KEY | Private request key for the Survey Flow web service. |
| CONFIRM_KEY | Separate private workflow key for recorded submissions. |
| ADMIN_KEY | Private dashboard password and operator API key. Never send to the survey. |
| IDENTITY_KEY | Private server-only HMAC key. Keep stable for the entire run and across redeployments. |

In a private terminal, this command generates four independent keys. The output is sensitive.

```sh
python -c "import secrets; print('\n'.join(k+'='+secrets.token_urlsafe(36) for k in ('API_KEY','CONFIRM_KEY','ADMIN_KEY','IDENTITY_KEY')))"
```

All four keys must be distinct and contain 32–160 URL-safe characters. The service has no default passwords. `.env.example` is a template and is never loaded automatically. Explicitly set the live hold duration even if you previously used the test example. Keep the database, RUN_ID and IDENTITY_KEY stable. Changing RUN_ID creates a separate, empty roster. Switching MODE separates test and live ledgers, even with the same RUN_ID. Keep test credentials out of production.

## Verify the release before a survey test

Send a JSON POST to `/sample?layout=qualtrics` with `X-API-Key` set privately to API_KEY. Use `{"preferred":4,"rarely_read":2}`. This request reserves no slot. Expect `SAMPLE`, profile `TS`, slot `01`, version `MC_120_v2` and 44 fields. The six article IDs must be `S835T S839T S815T S874T S802T S631T` in order. Postman request 6 checks this example.

Switch to `/assign?layout=qualtrics` with the six dynamic inputs in [requests.json](requests.json) for the survey test. Keep test and live rosters separate. Confirm saved submissions with `/complete` or the documented pending review process. An allocation alone holds a slot temporarily.

## Design and source material

- The workbook is editable. The application checks its hash, sheet consistency, topic direction, targets and positional balance. Editing or resaving a workbook changes its digest. Preserve the frozen file throughout data collection. Version and revalidate any future revision separately.
- `Profiles` describes 12 ordered pairs. `Review` lists the 120 titles. `Articles` holds complete texts, source URLs, dates and ranks. `Lists` fixes all six positions of each of the 96 slots. `Positions` is the long-format lookup table for joining article IDs to ratings and contains the simulated byline for each display position.
- The [selection notes](MATERIALS.md) describe the R_04 distance calculation and allocation checks. The manifest includes source and vector digests, reference IDs, article counts and publisher counts.
- This is a separate calibration experiment. It does not import historical participant records, use the old 12-article response contract or deploy either earlier service. One reader supplies only a preferred topic and a primary rarely read topic.

## Verify locally

See [VERIFICATION.md](VERIFICATION.md) for completed local checks and remaining integration checks.

Python 3.13 and a disposable local PostgreSQL database are sufficient. Install dependencies in an isolated environment. The integration test makes short-lived HTTP test clients and writes randomly named test runs to the explicit local database. Use no participant data.

```sh
python -m pip install -r requirements.txt
python materials.py
# Set TEST_DATABASE_URL to a disposable local database in the current shell.
python test_service.py
```

To run the application locally set the actual application variables and start `python -m flask --app app:create_app run --host 127.0.0.1`. Production uses the Dockerfile. The [Postman collection](Calibration.postman_collection.json) contains placeholders and non-live test data only.
