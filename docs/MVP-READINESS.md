# MVP readiness gate

[Issue #5](https://github.com/Prittstick22/NetFlow/issues/5) remains open. The initial integration baseline was commit `6157597` in [PR #25](https://github.com/Prittstick22/NetFlow/pull/25). Record the commit and environment for the final run and link the evidence on issue #5.

## Evidence to date

| Check | Evidence |
| --- | --- |
| Backend tests | 108 passed on `6157597`, including conservation, the fully offset case, invalid invoices, and fake-adapter pending, failure, replay, and reconciliation cases. |
| Frontend build | `npm ci` and `npm run build` passed on `6157597`. This revision's browser UI calls the preview endpoint. |
| Integrated settlement UI | On `91c5b56`, which adds the settlement UI, 107 backend tests passed and `npm run build` succeeded. The live browser-to-devnet checks below still require a run on this revision or its successor. |
| Docker and Vite proxy | On `6157597`, Compose reported the backend healthy and `GET /health` returned `{"status":"ok"}`. Preview through Vite returned 2,500,000¢ gross / 300,000¢ net for the primary fixture and 30,000¢ gross / 0¢ net with zero transfers for the fully offset fixture. The Cloud run used a local override for package-registry trust and unpublished ports. |
| Live backend settlement | The [team's API run](https://github.com/Prittstick22/NetFlow/issues/1#issuecomment-7438606767) on `9c93bcb` recorded explicit A/B/C approval and a 2,500¢ gross / 300¢ net plan (88% reduction). It reported exact chain balances, a stored result when replayed with the same idempotency key, and HTTP 409 with a new key. |
| Devnet explorer receipts from that API run | [A → B, 200¢](https://explorer.solana.com/tx/3m9SaMCcC3xtr5Mid2JdCZrFbdd9v2kD2TnK6pQ4T1YxgyNT6TUmLxky3os7iVFZsnZCQxHTzgiBQeZ7Q96HB4VS?cluster=devnet) and [A → C, 100¢](https://explorer.solana.com/tx/2EiDtHSXE2Jg7k6EyUmRLzTZV67NQDd8NHCxNJ69azwmL1LWLT5YCFEJhmnduw5s2EhrXCpKnmEiDUTctH8s8SVP?cluster=devnet). |

## Final run

Use [setup](SETUP.md), the [API contract](API.md), and the [judging checklist](JUDGING.md). Compare the UI and API output against the [synthetic invoices](../backend/tests/fixtures/demo_invoices.json) and [expected results](../backend/tests/fixtures/demo_expected_results.json).

- [ ] On the final candidate, record `docker compose ps`, a successful `GET /health`, and the frontend build output.
- [ ] Enter the three-company cycle in the browser and verify 2,500,000¢ gross, 300,000¢ net, and 88% volume reduction. Check each participant's balance against the fixture and confirm that the proposed transfers preserve all three balances.
- [ ] Create a separate persisted plan with the small-value fixture. Verify the 200¢ transfer to B and the 100¢ transfer to C before collecting explicit consent from A, B, and C. Capture the review and approval in the browser.
- [ ] Have the authorized demo-wallet operator settle that plan on Solana devnet. Check confirmed per-transfer status and matching explorer links from the UI. Record the plan ID, public mint, signatures, and observed amounts and recipients.
- [ ] Run the fully offset fixture through the browser and verify zero transfers. Try a duplicate invoice ID and verify the user sees a useful validation error.
- [ ] Exercise pending and failed outcomes against the fake adapter. Verify the UI explains the outcome, reconciles an unknown signature without another broadcast, and handles a repeat request without a duplicate transfer. Mark this evidence as simulated.
- [ ] Record any failed or unverified checks and link the run on [#5](https://github.com/Prittstick22/NetFlow/issues/5). Close the gate only after the checks pass and MVP dependencies #2–4, #8–16, and #20 are closed.
