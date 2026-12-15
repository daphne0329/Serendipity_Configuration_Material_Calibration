# Qualtrics connection guide for MC_120_v2

Use the existing material-calibration survey draft. The two questions, the six reading blocks and the 15-second reading gate remain in Qualtrics. The backend has no access to the page timer.

## 1. Survey Flow before assignment

1. Keep PROLIFIC_PID, STUDY_ID and SESSION_ID at the top, populated by the Prolific URL. Use the built-in [ResponseID](https://www.qualtrics.com/support/survey-platform/survey-module/survey-flow/standard-elements/embedded-data/) for this Qualtrics attempt.
2. Keep the consent block first. The no-consent branch ends before any screening or database request. Do not send information from that branch to this service.
3. In the two-question preference block use 1 Politics, 2 Sports, 3 Entertainment and 4 Technology. Only the second question has 5 for None of the above. Exclude the preferred topic in question two. Force a response to each.
4. Keep the observed field bindings below. Insert the Selected Choices Recode values again from the menu if a copy of the survey changes question IDs.

| Variable | Binding in the current draft |
|---|---|
| preferred | `${q://QID4/SelectedChoicesRecode}` |
| rarely_read | `${q://QID5/SelectedChoicesRecode}` |

5. Keep the branch where None of the above is selected. Set `Allocation_Status` to `NO_RARE` inside the branch and end the paid screening path. Keep this response for reconciliation. This branch bypasses Railway. The API also handles code 5 defensively.
6. In a separate embedded data element just before the Web Service, set `Allocation_Status` to `ERROR`, `Main_Done` to `0` and `Returned_Count` to `0`. These defaults stop a failed request from falling through to blank reading pages.

## 2. Map the six articles

Place the [Web Service](https://www.qualtrics.com/support/survey-platform/survey-module/survey-flow/advanced-elements/web-service/) outside the preceding branch, before block 03. Use POST, body type JSON, a private `X-API-Key` header with API_KEY, and leave **Fire and Forget** unchecked. Configure secrets on the server side only.

**First map without reserving a place.** Use `https://YOUR-DOMAIN/sample?layout=qualtrics` with the two literal body values in the sample section of [requests.json](requests.json). Click Test. Save all 44 fields via Add Embedded Data. The fixture returns SAMPLE and a six-article list with no database reservation. It cannot admit a participant.

**Then switch to allocation.** Keep the same response mapping. Change the URL to `https://YOUR-DOMAIN/assign?layout=qualtrics` and replace the sample body with the six fields in the assign_qualtrics section. Use string values in the Qualtrics editor. Set each key exactly once. Use piped text for each value, without adding literal quotes in the value boxes.

| Key | Value |
|---|---|
| preferred | `${e://Field/preferred}` |
| rarely_read | `${e://Field/rarely_read}` |
| PROLIFIC_PID | `${e://Field/PROLIFIC_PID}` |
| STUDY_ID | `${e://Field/STUDY_ID}` |
| SESSION_ID | `${e://Field/SESSION_ID}` |
| ResponseID | `${e://Field/ResponseID}` |

The [field map](qualtrics_fields.tsv) lists all returned fields. The draft uses display names such as `${e://Field/__js_Read_01_Title}`. The query option `layout=qualtrics` returns the exact display names for Title, Date, Topic, Text and Author. The ID remains `Read_01_ID`. Standard API clients can omit the query option to receive plain Read_01_Title etc. Use the same layout in both requests.

Check all six sets of HTML placeholders against the field map. If the editor does not accept a prefixed name, use the standard layout on both endpoints and update the display placeholders to unprefixed field names in the HTML. Never insert an article into a JavaScript string. Render it in the HTML as piped text.

Each position has a fixed simulated byline. In order, the names are Jamie Ellis, Taylor Bennett, Jordan Hayes, Casey Rowan, Morgan Reed and Riley Ashton. Keep the existing six names if they already match. Dynamic Author fields return those same names by position. Display only one byline. Keep the title, date, primary topic and text dynamic. Save the IDs for analysis. Remove any test boxes and check that all reading instructions specify 15 seconds.

To verify the revision, run the sample with `preferred=4` and `rarely_read=2`. Confirm that `Material_Version` is `MC_120_v2`, profile is TS and `Read_03_ID` is S815T. No slot is reserved. The allocation request must use both actual answers and all four identifiers.

## 3. Branch explicitly after assignment

| Result | Route |
|---|---|
| ASSIGNED, count 6, nonempty assignment, `Material_Version` equal to `MC_120_v2`, all six IDs and article texts present | Show 03, then blocks 04 to 09 in numeric order. Set Main_Done to 1 after the last block and end on the full-completion path. |
| QUOTA_FULL or NO_RARE | Use the paid screening path. Move the existing 11_Screening_Completion block inside the screening branch if it is needed. It must not be a top-level block after 09. |
| DUPLICATE | Stop and review the existing attempt. Do not create another slot or issue the full code. |
| ERROR, SAMPLE, missing or unexpected output | Use a separate technical support exit. Do not treat it as a valid screen-out, full quota or completion. Check the original allocation before retrying. |

Place an explicit End of Survey node in every terminal branch. The default fallback should never expose a valid full completion code. Do not use Skip Logic to jump over assignment. Do not send 11 after the article blocks. Show the real Prolific full completion code only on the successful main ending. The study's own Prolific codes and URLs must be configured in Qualtrics, outside this package. Follow the [custom screening guide](https://researcher-help.prolific.com/en/articles/445155-how-to-use-custom-screening-to-recruit-specific-participants) for paid exits. Keep non-consent separate.

Each article block contains the article, MC_U_NN and MC_R_NN (required 1–7), and Time_NN on the same page. Confirm the final timer tag is Time_06. Use the 15-second minimum on each page. Avoid a second delay. Preserve the delivered order and record position. No response score is submitted to Railway.

## 4. Confirm a recorded response

Use **Workflows → Survey response event → newly created responses**. Exclude incomplete, imported and preview records. Add conditions for a normal recorded response, Main_Done equal to 1, Allocation_Status equal to ASSIGNED, Material_Version equal to MC_120_v2, a populated Assignment_ID and both required ratings for all six pages. Check presence only. Add a [Web Service Task](https://www.qualtrics.com/support/survey-platform/actions-module/web-service-task/) to POST JSON to `https://YOUR-DOMAIN/complete` with the **CONFIRM_KEY** in X-API-Key. For the [survey response event](https://www.qualtrics.com/support/survey-platform/actions-module/survey-response-events/) use the workflow's piped-text picker, including its response ID metadata.

| JSON field | Source |
|---|---|
| Assignment_ID | Embedded field returned by /assign |
| ResponseID | Same response ID used by /assign |
| Main_Done | Embedded completion marker, 1 |

A successful callback returns COMPLETED. A retry of the same callback cannot increment counts again. A late submission can return REVIEW_REQUIRED. Verify the review queue and compare assignments to the recorded survey data. A Qualtrics submission and a Prolific payment are separate events.

**If workflow access is unavailable**, immediately after 09 and Main_Done = 1, call POST /finish using API_KEY and those same three fields. This places the slot in PENDING for review. Reconcile against saved responses, then call the private confirm action for each verified submission. Never call /complete in Survey Flow before the survey has been recorded. PENDING places remain held until reviewed. A missing callback without a pending mark can expire. Reconcile before issuing replacements.

## 5. Rehearsal

Use a test service or test mode with synthetic IDs only. Use separate synthetic IDs for different readers. Supply them through a test preview link or temporary test flow values. Keep real IDs out of fixtures. Preview records are excluded from the production workflow. For an end-to-end rehearsal in test mode, use a test-only workflow or manually confirm the synthetic response with the Postman request. Verify the actual saved export against the ordered IDs.

Test no consent, no rare topic, a valid 2 × 4 reader, two simultaneous readers, full profile, refresh, technical failure, six pages and manual code display. In a fresh test run, Sports × Technology receives ST slot 01. Use Lists in Calibration.xlsx for the exact order. Change a test-only run name if a fresh test roster is needed. Check the current Qualtrics license and the real host allowlist before launch. The package does not publish or edit a survey.
